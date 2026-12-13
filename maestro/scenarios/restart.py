"""Cut the API under the bench, then bring it back up on the same data (#1408).

S12 interrupts a run the way a person does: they pause it, close Maestro, then
reopen it. The bench talks to the API over HTTP (`maestro.scenarios.api`) and does
not own its process — `start.sh` or the product launcher started it. This module is
the bench's only seam that touches the API **process**, and it rewrites no action:

- **shutting down** is the API's route (`POST /api/extinction`,
  `APIClient.shut_down`), the one the stop actions push before freeing the ports.
  The scenario calls it itself: it is what settles the runs in flight, and it is
  what the scenario measures;
- **cutting the process** is the action of `start.sh --couper-api`: the API its
  witness file designates, then the pids still listening on its port, killed
  outright, and an action that exits in error as long as it answers (#1579). Once the
  runs are settled, `--stop` does nothing else (`arreter_session` → `liberer_port`).
  That inventory lives there, once, and is not rewritten here;
- **bringing it back up** is `start.sh`'s start line — `python -m
  maestro.controltower.cli --port <port> [--etat-banc]` —, detached the way the
  product launcher detaches its services (`Systeme.demarrer`). It inherits the
  bench's environment, which `start.sh` launched: the restarted API therefore records
  its pid in the same witness file (`MAESTRO_API_FICHIER_PID`), and the following
  `--stop` finds it.

⚠ **Bringing it back up does not go through the whole of `start.sh`.** On the bench
state, the launcher would first rewrite the journal
(`maestro.scenarios.bench_state --rouvrir`): the API would restart on the state of the
last **saved** trial, and the resumption being measured would happen on a journal
that is no longer the one where the run was interrupted. Only the API restarts, on
the live journal — exactly what a Maestro restart replays (docs/28 §11). The UI,
which the bench does not use, stays served.

The **data set** is read from the API before cutting it: if it serves the bench
namespace of the copy, it comes back up on it (`--etat-banc`), the way `banc.py` reads
it before saving a state; otherwise on the copy's own.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from maestro.controltower.donnees import donnees_du_banc
from maestro.controltower.purge import port_api
from maestro.espace import racine_de_la_copie
from maestro.lanceur.lanceur import DELAI_API, DELAI_LIBERATION, HOTE_DEFAUT
from maestro.lanceur.systeme import Systeme
from maestro.sandbox import verification as execution
from maestro.scenarios.api import APIClient

#: The module `start.sh` starts to serve the API — and the option that puts it on
#: the bench data set (`maestro.controltower.cli`).
API_MODULE = "maestro.controltower.cli"
BENCH_OPTION = "--etat-banc"

#: The development launcher, whose `--couper-api` terminates the API through its
#: witness file, then the pids listening on its port (#1165, #1579).
LAUNCHER = Path("scripts") / "controltower" / "start.sh"
CUT_ACTION = "--couper-api"

#: How long the cut action has to return: it lists pids and terminates one or
#: two, nothing more.
CUT_TIMEOUT_S = 60.0

#: The interval between two probes while waiting for the API (dead, then alive).
PROBE_INTERVAL_S = 0.5

#: The encoding Maestro's stack runs under — the one `start.sh` exports (#141) and
#: the bench already sets to replay a project's commands.
ENCODING = ("PYTHONIOENCODING", "utf-8")


def restart_api(
    client: APIClient,
    *,
    log: Path,
    environment: Mapping[str, str] | None = None,
    system: Systeme | None = None,
    cut: Callable[[int], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """Cuts the API serving the bench and brings it back up on the same data — returns what it did.

    Raises `OSError` when an action does not succeed: an API that does not cut, a
    port that does not free, a restarted API that does not answer. A bench that could
    not bring Maestro back up measures nothing of the resumption — it is an
    impediment, never a product red.

    `system`, `cut`, `clock` and `sleep` are injectable for the suite: the
    run-through must be testable without killing or launching any process.
    """
    env = dict(os.environ if environment is None else environment)
    env.setdefault(*ENCODING)
    system = system or Systeme()
    port = port_api(env)
    bench = client.namespace() == donnees_du_banc(environnement=env).espace.nom

    (cut or cut_api)(port)
    if not _wait(lambda: not client.health(), DELAI_LIBERATION, clock, sleep):
        raise OSError(f"l'API répond encore sur :{port} une fois coupée")
    if not _wait(lambda: system.attachable(HOTE_DEFAUT, port), DELAI_LIBERATION, clock, sleep):
        raise OSError(f"le port :{port} ne se libère pas une fois l'API coupée")

    argv = [sys.executable, "-m", API_MODULE, "--port", str(port)]
    if bench:
        argv.append(BENCH_OPTION)
    system.demarrer(argv, cwd=racine_de_la_copie(), journal=log, environ=env)
    if not _wait(client.health, DELAI_API, clock, sleep):
        raise OSError(f"l'API rallumée ne répond pas sur :{port} en {DELAI_API:g} s — voir {log}")
    data = "l'état du banc" if bench else "les données de la copie"
    return f"API coupée puis rallumée sur :{port}, sur {data} — journal {log}"


def cut_api(port: int) -> None:
    """`start.sh --couper-api` on this port, through the agents' bash — raises `OSError` on failure.

    Played the way the bench already plays a project's commands (`maestro.sandbox.
    verification.jouer`): Git Bash on Windows, never WSL's `bash.exe` — that is where
    `start.sh` finds its tools (`taskkill` and `netstat`, or `lsof`) —, and the
    tree stopped if the action does not return.
    """
    interpreter = execution.interprete()
    if interpreter is None:
        raise OSError(f"aucun bash sur ce poste pour couper l'API (`start.sh {CUT_ACTION}`)")
    command = f"MAESTRO_PORT_API={port} bash {LAUNCHER.as_posix()} {CUT_ACTION}"
    done = execution.jouer(
        command, racine_de_la_copie(), interprete=interpreter, delai_s=CUT_TIMEOUT_S
    )
    if done.expiree:
        raise OSError(f"`start.sh {CUT_ACTION}` n'a pas rendu la main en {CUT_TIMEOUT_S:g} s")
    if done.code != 0:
        raise OSError(f"`start.sh {CUT_ACTION}` sort en {done.code} : {done.sortie[-400:]}")


def _wait(
    condition: Callable[[], bool],
    timeout_s: float,
    clock: Callable[[], float],
    sleep: Callable[[float], None],
) -> bool:
    """True as soon as `condition` is, false if it has not become so within `timeout_s`."""
    deadline = clock() + timeout_s
    while True:
        if condition():
            return True
        if clock() >= deadline:
            return False
        sleep(PROBE_INTERVAL_S)
