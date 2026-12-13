"""The state an exercise left on its copy's bench: saved, then reopened (#1164).

    .venv/Scripts/python.exe -m maestro.scenarios.bench_state --verifier [--neuf]
    .venv/Scripts/python.exe -m maestro.scenarios.bench_state --rouvrir
    .venv/Scripts/python.exe -m maestro.scenarios.bench_state --vider
    .venv/Scripts/python.exe -m maestro.scenarios.bench_state --decrire

Nobody runs this module by hand: `scripts/controltower/start.sh --etat-banc`
calls it, and that is the command to remember (see below). The milestone
presentation captures (`scripts/presentation/captures.sh`, #1166) call it too,
to run on that same state.

## Why

The populated screen that the visual review and the captures look at comes from
**the real state an exercise left** (`maestro.scenarios.exercice`, #1569), served
by the real API (#1156). Nothing is fabricated. An exercise costs real model
calls, so it is not replayed for every look: what it left is **reopened**, and
its age is stated. A fresh state comes from running a fresh exercise, never a
scripted walkthrough (#1568).

## The bench data set

An exercise that must leave a state runs on **the copy's bench**: a Redis
namespace and file repositories of its own (`maestro.controltower.donnees.
donnees_du_banc`), never the copy's. The reopened state holds only what the
exercise did, and reopening it overwrites neither a worktree in progress nor the
workstation's data.

- **`--vider`** resets the bench: no run, no chat, no project; the copy's
  **configuration** (agents, permissions, playbooks, MCP servers, capabilities)
  copied without its `_projets/` storage, which belongs to projects.
- The exercise runs against the API served on this bench (`start.sh --etat-neuf`),
  then **saves** the state (`exercice sauver`): the namespace's durable journal and
  every repository, under `<exercise workshop>/_etat/`, next to its throwaway
  projects, which the saved declarations point to. The workshop retention (#1457)
  **never** removes the trial whose state is reopened.
- **`--rouvrir`** puts the bench back in the saved state (see "Which one"): the
  journal rewritten into the bench namespace, the repositories copied back. The API
  that starts next replays this journal as after any restart. **Nothing is
  replayed** on the model side, and every reopening starts from the same state.
- **`--verifier`** is the launcher's preflight: Redis reachable, nothing in flight
  on the bench, and, unless `--neuf`, a state to reopen, whose **age it states**.
- **`--decrire`** prints, as one line of JSON, the state `--rouvrir` would reopen:
  trial, namespace, date, age, verdicts, content. It reads only the disk, neither
  Redis nor the bench, and it is what a milestone presentation says about what it
  shows (#1166).

## Which one

The workshop belongs to the **workstation**: every copy saves its states there,
and the workstation's latest may come from another copy, saved a minute earlier on
an entirely different change. Each state carries the namespace that saved it, so
the copy reopens **the latest it saved itself**, and the workstation's latest only
when it has none, saying so along with the namespace it comes from (`choose`).

## A fresh stack (#1165)

`start.sh --etat-neuf` serves the bench **reset, without running anything**: no
run, no chat, no project, the copy's configuration. That is the "empty" state the
visual review looks at (a real fresh stack), and the one an exercise runs on.
`--verifier --neuf` requires no saved state. Clearing the bench loses nothing: an
exercise's state lives in its workshop, and `--rouvrir` takes it from there.

## What must not be undone

**Heartbeats are not saved**: they are signs of life, not state. A run the
exercise left in flight reopens as the API judges it without a host, which is
what the product would do with that run.

**Refuse while something lives on the bench**: a detached host that beats, or an
API serving the bench namespace. Either would republish into the journal being
rewritten. Same rule as the purge (#853), and same prior action.

Exit codes: `0` done · `1` Redis unreachable · `2` usage · `3` refused
(something lives on the bench) · `4` no bench state to reopen.
"""

from __future__ import annotations

import json
import shutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, TextIO
from urllib.error import URLError
from urllib.request import Request, urlopen

from maestro.agents.rangement import SEGMENT_PROJETS
from maestro.config import load_settings
from maestro.controltower.acces import entetes_client
from maestro.controltower.battement import CLE_BATTEMENTS
from maestro.controltower.donnees import (
    DEPOTS,
    Donnees,
    donnees_de_la_stack,
    donnees_du_banc,
    poser_sur_le_process,
)
from maestro.controltower.events import REDIS_URL_DEFAUT
from maestro.controltower.persistence import CLE_JOURNAL_EVENEMENTS
from maestro.controltower.purge import ClientRedis as ClientRedisPurge
from maestro.controltower.purge import hotes_vivants, port_api
from maestro.fichiers import retirer_arbre
from maestro.projects.model import ID_PROJET
from maestro.queue.celery_app import TASKS_QUEUE
from maestro.scenarios.projects import trial_roots, workshop_root
from maestro.scenarios.report import Report

#: The name this module is invoked under: derived, never written (#830).
MODULE = __spec__.name if __spec__ is not None else __name__

#: Where a trial's state is stored, in the trial's workshop. The leading underscore
#: keeps it out of reach of a project folder.
STATE_DIR = "_etat"
META_FILE = "etat.json"
JOURNAL_FILE = "journal.jsonl"
REPOSITORIES_DIR = "depots"

#: The shape of `etat.json`. Bumped when it changes, so that an old state is
#: refused instead of being reopened wrongly.
FORMAT_VERSION = 1

#: The actions, named in announcements and refusals.
REOPEN_ACTION = "bash scripts/controltower/start.sh --etat-banc"
EXERCISE_ACTION = ".venv/Scripts/python.exe -m maestro.scenarios.exercice"
STOP_ACTION = "bash scripts/controltower/start.sh --stop"

#: The journal is rewritten in batches: one `RPUSH` per event would cost one round
#: trip per event, and a single huge `RPUSH` would block the shared instance.
BATCH_SIZE = 500

CODE_DONE = 0
CODE_REDIS_UNREACHABLE = 1
CODE_USAGE = 2
CODE_REFUSED = 3
CODE_NO_STATE = 4

_USAGE = f"Usage : python -m {MODULE} --verifier [--neuf] | --rouvrir | --vider | --decrire"

#: The actions the command line accepts, one per call.
ACTIONS = ("--verifier", "--rouvrir", "--vider", "--decrire")

#: What goes with `--verifier`, and with it alone.
CHECK_MODES = ("--neuf",)


class RedisClient(ClientRedisPurge, Protocol):
    """What this module asks of a **synchronous** Redis client: the purge's client,
    whose refusal it shares (`hotes_vivants`), plus what it takes to read and rewrite a journal."""

    def lrange(self, name: str, start: int, end: int) -> Any: ...

    def rpush(self, name: str, *values: str) -> Any: ...


# ── The saved state ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Snapshot:
    """The state a trial left, as it is stored on disk."""

    folder: Path
    trial: str
    saved_at: datetime
    events: int
    projects: int
    #: `(identifier, verdict)` of what the trial ran: `exercice` for an exercise.
    scenarios: tuple[tuple[str, str], ...]
    duration_s: float
    cost_usd: float | None
    #: The namespace of the copy that saved it: `""` for a state that does not say.
    namespace: str = ""

    @classmethod
    def read(cls, folder: Path) -> Snapshot | None:
        """The state stored in `folder`, or None if missing, unreadable or of another shape."""
        try:
            meta = json.loads((folder / META_FILE).read_text(encoding="utf-8"))
            if meta.get("version") != FORMAT_VERSION:
                return None
            cost = meta.get("cout_usd")
            return cls(
                folder=folder,
                trial=str(meta["passage"]),
                saved_at=datetime.fromisoformat(meta["sauve_le"]),
                events=int(meta["evenements"]),
                projects=int(meta["projets"]),
                scenarios=tuple((str(s["id"]), str(s["verdict"])) for s in meta["scenarios"]),
                duration_s=float(meta.get("duree_s") or 0.0),
                cost_usd=None if cost is None else float(cost),
                namespace=str(meta.get("espace") or ""),
            )
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def age_s(self, now: datetime | None = None) -> float:
        """The state's age, in seconds: never negative (a clock that goes back)."""
        now = now or datetime.now(UTC)
        return max(0.0, (now - self.saved_at).total_seconds())


def bench_keys(data: Donnees) -> tuple[str, str, str]:
    """The namespace's journal, heartbeats and queue: what a state replaces."""
    namespace = data.espace
    return (
        namespace.nommer(CLE_JOURNAL_EVENEMENTS),
        namespace.nommer(CLE_BATTEMENTS),
        namespace.nommer(TASKS_QUEUE),
    )


def _as_text(value: Any) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def _count_projects(root: Path) -> int:
    if not root.is_dir():
        return 0
    return sum(1 for path in root.glob("*.json") if ID_PROJET.match(path.stem))


def save(
    report: Report,
    workshop: Path,
    data: Donnees,
    client: RedisClient,
    *,
    now: datetime | None = None,
) -> Snapshot:
    """Store the state of the `data` stack under `<workshop>/_etat/` and return it.

    Written alongside, then renamed: a trial cut off while saving leaves the
    previous state intact, never a half-written state that would be reopened.
    """
    partial = workshop / f"{STATE_DIR}.partiel"
    retirer_arbre(partial)
    partial.mkdir(parents=True)

    journal = bench_keys(data)[0]
    raw_events = client.lrange(journal, 0, -1) or []
    # One JSON string per line: an event cannot break the splitting, whatever it
    # contains.
    lines = [json.dumps(_as_text(raw), ensure_ascii=False) for raw in raw_events]
    (partial / JOURNAL_FILE).write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")

    for repository in DEPOTS:
        source = data.racines[repository.nom]
        if source.is_dir():
            shutil.copytree(source, partial / REPOSITORIES_DIR / repository.nom)

    meta = {
        "version": FORMAT_VERSION,
        "passage": report.timestamp,
        "sauve_le": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "espace": data.espace.nom,
        "evenements": len(lines),
        "projets": _count_projects(partial / REPOSITORIES_DIR / "projets"),
        "scenarios": [
            {"id": r.identifier, "verdict": r.verdict, "run_id": r.run_id} for r in report.results
        ],
        "duree_s": report.duration_s,
        "cout_usd": report.cost_usd,
    }
    (partial / META_FILE).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    final = workshop / STATE_DIR
    retirer_arbre(final)
    partial.rename(final)
    snapshot = Snapshot.read(final)
    if snapshot is None:  # pragma: no cover - just written
        raise OSError(f"état écrit mais illisible : {final}")
    return snapshot


def latest(root: Path | None = None, *, namespace: str | None = None) -> Snapshot | None:
    """The latest saved state (by `namespace` when named, otherwise the workstation's), or None.

    Without `root`: the workshop **and** the legacy one (`~/maestro-scenarios`, #1457)
    while it exists. An updated workstation reopens the state it had without replaying
    anything, and retention keeps the workstation's latest
    (`maestro.scenarios.projects.retain_on_workstation`).
    """
    roots = (root,) if root is not None else trial_roots()
    states = [
        state
        for folder in roots
        if folder.is_dir()
        for trial in folder.iterdir()
        if (state := Snapshot.read(trial / STATE_DIR)) is not None
        and (namespace is None or state.namespace == namespace)
    ]
    return max(states, key=lambda s: s.saved_at, default=None)


def choose(namespace: str, root: Path | None = None) -> tuple[Snapshot | None, bool]:
    """The state a copy reopens, and whether it comes from **another** copy (see "Which one").

    The latest saved by `namespace` first; failing that, the workstation's latest, and
    the second item is then True so that the caller says so.
    """
    own = latest(root, namespace=namespace)
    if own is not None:
        return own, False
    other = latest(root)
    return other, other is not None


# ── The bench: clear, reopen ──────────────────────────────────────────────────


def clear(bench: Donnees, copy: Donnees, client: RedisClient) -> None:
    """Reset the bench: no run, no chat, no project; the copy's configuration."""
    client.delete(*bench_keys(bench))
    for repository in DEPOTS:
        target = bench.racines[repository.nom]
        retirer_arbre(target)
        source = copy.racines[repository.nom]
        if not repository.etat and source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(SEGMENT_PROJETS))
        else:
            target.mkdir(parents=True, exist_ok=True)


def reopen(snapshot: Snapshot, bench: Donnees, client: RedisClient) -> None:
    """Put the bench back in the saved state: journal rewritten, repositories copied back."""
    journal = bench_keys(bench)[0]
    client.delete(*bench_keys(bench))
    text = (snapshot.folder / JOURNAL_FILE).read_text(encoding="utf-8")
    events = [json.loads(line) for line in text.splitlines() if line.strip()]
    for start in range(0, len(events), BATCH_SIZE):
        client.rpush(journal, *events[start : start + BATCH_SIZE])
    for repository in DEPOTS:
        target = bench.racines[repository.nom]
        retirer_arbre(target)
        source = snapshot.folder / REPOSITORIES_DIR / repository.nom
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            target.mkdir(parents=True, exist_ok=True)


# ── What is said ──────────────────────────────────────────────────────────────


def readable_age(seconds: float) -> str:
    """« il y a 3 h 05 min »: a state's age, at the precision that matters to judge it."""
    s = int(seconds)
    if s < 60:
        return "à l'instant" if s < 5 else f"il y a {s} s"
    minutes, hours, days = s // 60, s // 3600, s // 86400
    if hours == 0:
        return f"il y a {minutes} min"
    if days == 0:
        return f"il y a {hours} h {minutes % 60:02d} min"
    return f"il y a {days} j {hours % 24} h"


def _readable_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes} min" if minutes else f"{round(seconds)} s"


def announcement(snapshot: Snapshot, *, now: datetime | None = None) -> list[str]:
    """What reopening says: which trial, **how old**, from where, what it holds, its price."""
    saved = snapshot.saved_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    verdicts = " · ".join(f"{i} {v}" for i, v in snapshot.scenarios) or "aucun"
    price = _readable_duration(snapshot.duration_s)
    if snapshot.cost_usd is not None:
        price += f", {snapshot.cost_usd:.2f} $".replace(".", ",")
    return [
        f"État du banc — passage {snapshot.trial}, sauvé "
        f"{readable_age(snapshot.age_s(now))} ({saved})",
        f"  espace     {snapshot.namespace or 'non dit'}",
        f"  verdicts   {verdicts}",
        f"  contenu    {snapshot.events} événement(s) · {snapshot.projects} projet(s)",
        f"  refaire    un exercice neuf ({EXERCISE_ACTION} ouvrir … sauver) — vrai modèle, "
        f"ce passage : {price}",
    ]


def provenance(snapshot: Snapshot, namespace: str) -> str:
    """The line saying that a reopened state comes from a copy other than `namespace`."""
    return (
        f"Aucun état sauvé par cette copie (espace « {namespace} ») : celui du poste, sauvé par "
        f"l'espace « {snapshot.namespace or 'non dit'} » — un autre changement que le tien."
    )


def description(snapshot: Snapshot, *, now: datetime | None = None) -> dict[str, Any]:
    """The state to reopen, as another tool reads it back: what `announcement` says in prose."""
    return {
        "passage": snapshot.trial,
        "espace": snapshot.namespace,
        "sauve_le": snapshot.saved_at.isoformat(timespec="seconds"),
        "age_s": round(snapshot.age_s(now)),
        "scenarios": [{"id": i, "verdict": v} for i, v in snapshot.scenarios],
        "evenements": snapshot.events,
        "projets": snapshot.projects,
    }


# ── The refusals ──────────────────────────────────────────────────────────────


def bench_api_running(bench: Donnees, port: int) -> bool:
    """True if an API serves **the bench namespace** on this port: it would replay the old state.

    The request carries the **local token** (#638): the API serves hardened, and a
    `401` read as "nobody answers" would clear the bench under a running stack,
    exactly what this refusal exists to prevent.
    """
    request = Request(  # noqa: S310 - the URL is local and built here
        f"http://127.0.0.1:{port}/api/sante", headers=entetes_client()
    )
    try:
        with urlopen(request, timeout=2.0) as response:  # noqa: S310
            body = json.loads(response.read().decode("utf-8") or "{}")
    except (URLError, OSError, ValueError):
        return False
    return isinstance(body, dict) and body.get("espace") == bench.espace.nom


def _refuse_if_alive(
    bench: Donnees, client: RedisClient, api_probe: Callable[[], bool], err: TextIO
) -> bool:
    """Say so and return True if something lives on the bench (see the module header)."""
    if api_probe():
        print(
            f"Refusé : une API sert encore le banc (espace « {bench.espace.nom} ») — elle "
            f"garderait l'ancien état en mémoire.\n  L'arrêter d'abord : {STOP_ACTION}",
            file=err,
        )
        return True
    alive = hotes_vivants(client, bench_keys(bench)[1])
    if alive:
        print(
            f"Refusé : des runs du banc sont encore en vol ({', '.join(alive)}) — ils "
            f"republieraient dans le journal réécrit.\n  Les solder d'abord : {STOP_ACTION}",
            file=err,
        )
        return True
    return False


def _no_state(err: TextIO) -> int:
    print(
        f"Aucun état du banc à rouvrir sous {workshop_root()} — aucun exercice n'en a "
        f"sauvé (ou son atelier a été retiré).\n  En laisser un : jouer un exercice sur "
        f"le banc ({EXERCISE_ACTION} ouvrir …), puis `sauver`.",
        file=err,
    )
    return CODE_NO_STATE


# ── The command line ──────────────────────────────────────────────────────────


def redis_client() -> RedisClient:
    """The configuration's synchronous Redis client: the bench's and this module's."""
    import redis

    client: RedisClient = redis.Redis.from_url(load_settings().redis_url or REDIS_URL_DEFAUT)
    return client


def _check_bench_redis() -> int:
    """The API's Redis preflight, on the bench: ping, then the announcement of its data."""
    from maestro.controltower.cli import verifier_redis

    return verifier_redis()


def main(  # noqa: C901
    argv: Sequence[str] | None = None,
    *,
    client: RedisClient | None = None,
    check_redis: Callable[[], int] | None = None,
    api_probe: Callable[[], bool] | None = None,
    copy: Path | None = None,
    workshops_root: Path | None = None,
    now: datetime | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Entry point: see the module header. The keyword parameters serve the tests."""
    out = out or sys.stdout
    err = err or sys.stderr
    args = list(sys.argv[1:] if argv is None else argv)
    actions = [a for a in args if a in ACTIONS]
    modes = [a for a in args if a in CHECK_MODES]
    rest = [a for a in args if a not in (*ACTIONS, *CHECK_MODES)]
    if len(actions) != 1 or rest or len(modes) > 1 or (modes and actions != ["--verifier"]):
        print(_USAGE, file=err)
        return CODE_USAGE
    action = actions[0]
    fresh = modes == ["--neuf"]

    # The copy is taken before the process is placed on the bench: "the stack's
    # data" would otherwise be the bench's. Neither call reads anything.
    copy_data = donnees_de_la_stack()
    bench = donnees_du_banc(racine=copy)

    # Describing reads only the disk: neither Redis nor the bench has to answer to
    # say what would be reopened. The bench namespace only serves to choose which.
    if action == "--decrire":
        snapshot, _ = choose(bench.espace.nom, workshops_root)
        if snapshot is None:
            return _no_state(err)
        # Escaped ASCII: the line is meant to be redirected to a file, and a Windows
        # pipe would otherwise write it in cp1252 (#141).
        print(json.dumps(description(snapshot, now=now)), file=out)
        return CODE_DONE

    if action == "--verifier":
        poser_sur_le_process(bench)
        code = (check_redis or _check_bench_redis)()
        if code != CODE_DONE:
            return CODE_REDIS_UNREACHABLE
    client = client or redis_client()
    try:
        client.ping()
    except Exception as exc:  # the real client raises its own family of exceptions
        print(f"Redis injoignable ({exc}) — le banc vit sur Redis.", file=err)
        return CODE_REDIS_UNREACHABLE

    probe = api_probe or (lambda: bench_api_running(bench, port_api()))
    if _refuse_if_alive(bench, client, probe, err):
        return CODE_REFUSED

    if action == "--vider" or (action == "--verifier" and fresh):
        if action == "--vider":
            clear(bench, copy_data, client)
            print(
                "Banc remis à neuf : aucun run, aucun fil, aucun projet — la configuration "
                "de la copie, sans ses rangements de projets.",
                file=out,
            )
        else:
            print(
                "Une stack neuve : le banc repart à neuf et se sert tel quel, sans rien "
                "jouer ni rouvrir — aucun run, aucun fil, aucun projet.",
                file=out,
            )
        return CODE_DONE

    snapshot, from_elsewhere = choose(bench.espace.nom, workshops_root)
    if snapshot is None:
        return _no_state(err)
    if from_elsewhere:
        print(provenance(snapshot, bench.espace.nom), file=out)
    if action == "--rouvrir":
        reopen(snapshot, bench, client)
        print(
            f"Banc rouvert sur le passage {snapshot.trial} — "
            f"{snapshot.events} événement(s), {snapshot.projects} projet(s), "
            "rien n'est rejoué.",
            file=out,
        )
    else:
        print("\n".join(announcement(snapshot, now=now)), file=out)
    return CODE_DONE


if __name__ == "__main__":
    raise SystemExit(main())
