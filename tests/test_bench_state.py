"""The state an exercise left reopens on a real stack (#1164, #1572).

The criterion: the state an exercise saved (`maestro.scenarios.exercice sauver`)
**reopens** on a real stack, **through the real API**, **without replaying anything**,
**its age is told**, and a copy reopens **its own** before the workstation's. This file
proves it in five steps, without a model or the network:

① **The whole cycle** — a trial leaves a run and a project on the bench, the state is
   saved, the bench reset, the state reopened: a real API (`create_app` on the
   production Redis objects) that starts on the bench serves them. No model is
   called — the conftest guard (#782) would turn the test red.

② **What the state holds** — the bench and only the bench: neither the copy's data
   nor the heartbeats, and a half-written state never reopens.

③ **What is said** — the age, the namespace, the verdicts, the action to make a new one.

④ **The command line** that `start.sh --etat-banc` runs: its refusals (nothing to
   reopen, something alive on the bench), its actions, and **which** state it
   reopens — the copy's first, the workstation's otherwise, saying so.

⑤ **The trials the workshop keeps** (#1457) — the last ones, and the one whose state
   reopens whatever its rank; a removed trial takes along the worktrees its tasks
   left under the disposable root; the legacy workshop (`~/maestro-scenarios`) is
   taken over by the same rule, then removed.

A shared fake Redis (`tests/redis_factice.py`) stands in for the instance; the file
repositories live under `tmp_path`, never under the `core/` of the repository running
the suite.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis_factice import ClientSynchrone, ServeurFactice, brancher

from maestro import menage
from maestro.agents.rangement import SEGMENT_PROJETS
from maestro.controltower.app import create_app
from maestro.controltower.battement import RegistreBattementsRedis, batteur_redis
from maestro.controltower.bridge import publieur_redis
from maestro.controltower.donnees import DEPOTS, Donnees, donnees_du_banc
from maestro.controltower.events import (
    ACTEUR_RUN,
    EVENEMENT_EXECUTION_STATUT,
    ROLE_RUN,
    Event,
    RedisEventBus,
)
from maestro.controltower.persistence import RedisEventLog
from maestro.controltower.state import ControlTowerState
from maestro.emplacements import TEMOIN_PID, occupant
from maestro.espace import COMMUN, VARIABLE_ESPACE, Espace
from maestro.messaging.mailbox import RedisMailbox
from maestro.projects.store import ProjectStore
from maestro.sandbox.ramassage import porte_un_worktree
from maestro.scenarios import bench_state
from maestro.scenarios.projects import (
    KEPT_TRIALS_VARIABLE,
    WORKSHOP_VARIABLE,
    Workshop,
    leftover_worktrees,
    retain,
    retain_on_workstation,
)
from maestro.scenarios.report import Report, ScenarioResult

TRIAL = "20260922-100639"
GIT = shutil.which("git")
needs_git = pytest.mark.skipif(GIT is None, reason="git introuvable")


@pytest.fixture()
def server(monkeypatch: pytest.MonkeyPatch) -> ServeurFactice:
    return brancher(monkeypatch)


@pytest.fixture()
def client(server: ServeurFactice) -> ClientSynchrone:
    return ClientSynchrone(server)


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fake user folder: under Windows, `tmp_path` lives in `AppData`, which
    declaring a project rightly refuses (same isolation as `test_projets.py`)."""
    folder = tmp_path / "maison"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: folder))
    return folder


@pytest.fixture()
def workshops(home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Where the trials' workshops are born — and so their saved states.

    A **configured** workshop, neither the default nor the legacy one
    (`~/maestro-scenarios`, #1457): those are tested without the variable."""
    root = home / "ateliers-du-banc"
    monkeypatch.setenv(WORKSHOP_VARIABLE, str(root))
    return root


@pytest.fixture()
def copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working copy: its repositories under `core/`, its bench under `.maestro/banc/`.

    Its repositories are set in the environment, as an API would read them: that is
    the configuration `--vider` copies onto the bench.
    """
    root = tmp_path / "copie"
    for repository in DEPOTS:
        monkeypatch.setenv(repository.variable, str(root / "core" / repository.nom))
    return root


@pytest.fixture()
def bench(copy: Path) -> Donnees:
    return donnees_du_banc(racine=copy)


def place_on(monkeypatch: pytest.MonkeyPatch, data: Donnees) -> None:
    """Puts the test on this data — what `maestro-api --etat-banc` sets on its process."""
    for variable, value in data.environnement().items():
        monkeypatch.setenv(variable, value)


def status_event(run_id: str, value: str = "reussie") -> Event:
    return Event(
        type=EVENEMENT_EXECUTION_STATUT,
        run_id=run_id,
        agent=ACTEUR_RUN,
        role=ROLE_RUN,
        statut=value,
    )


def report(*verdicts: tuple[str, str], timestamp: str = TRIAL) -> Report:
    return Report(
        timestamp=timestamp,
        results=tuple(
            ScenarioResult(
                identifier=ident,
                title=f"scénario {ident}",
                verdict=verdict,
                reason="…",
                duration_s=600.0,
                run_id=f"run-{ident.lower()}",
                cost_usd=0.25,
            )
            for ident, verdict in verdicts
        ),
    )


def play_a_trial(
    monkeypatch: pytest.MonkeyPatch, bench: Donnees, home: Path, run_id: str = "run-s2"
) -> str:
    """What a trial leaves on the bench: a declared project, a run published by its host."""
    place_on(monkeypatch, bench)
    project = ProjectStore.default().create("dépensio", home / "s2", origin="nouveau")
    publieur_redis()(status_event(run_id))
    return project.id


def api_on(monkeypatch: pytest.MonkeyPatch, data: Donnees) -> Any:
    """A real API — the production Redis objects — placed on this data."""
    place_on(monkeypatch, data)
    return create_app(
        bus=RedisEventBus(),
        mailbox=RedisMailbox(),
        event_log=RedisEventLog(),
        battements=RegistreBattementsRedis(),
        state=ControlTowerState(),
    )


def what_is_served(app: Any) -> tuple[set[str], set[str]]:
    """The runs and projects the API returns — what the screen would show."""
    with TestClient(app) as api:
        runs = api.get("/api/executions?projet=tous")
        projects = api.get("/api/projets")
        assert runs.status_code == 200, runs.text
        assert projects.status_code == 200, projects.text
        return (
            {r["run_id"] for r in runs.json()},
            {p["nom"] for p in projects.json()},
        )


# ── ① The whole cycle ────────────────────────────────────────────────────────


def test_a_trial_reopens_on_the_real_api_without_replaying_anything(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    home: Path,
    workshops: Path,
) -> None:
    # The copy's data lives alongside, in its own namespace: never reopened.
    monkeypatch.setenv(VARIABLE_ESPACE, COMMUN)
    publieur_redis()(status_event("run-du-poste"))

    play_a_trial(monkeypatch, bench, home)
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    bench_state.save(report(("S2", "vert")), workshop, bench, client)

    copy_data = Donnees(
        espace=Espace(COMMUN, "clone principal"),
        racines={d.nom: copy / "core" / d.nom for d in DEPOTS},
    )
    bench_state.clear(bench, copy_data, client)
    assert what_is_served(api_on(monkeypatch, bench)) == (set(), set()), "reset to fresh"

    snapshot = bench_state.latest(workshops)
    assert snapshot is not None and snapshot.trial == TRIAL
    bench_state.reopen(snapshot, bench, client)

    assert what_is_served(api_on(monkeypatch, bench)) == ({"run-s2"}, {"dépensio"})
    # Reopening twice gives the same state: each opening starts again from the save.
    bench_state.reopen(snapshot, bench, client)
    assert what_is_served(api_on(monkeypatch, bench)) == ({"run-s2"}, {"dépensio"})


# ── ② What the state holds ───────────────────────────────────────────────────


def test_the_state_holds_only_the_bench_and_not_its_heartbeats(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    home: Path,
    workshops: Path,
) -> None:
    monkeypatch.setenv(VARIABLE_ESPACE, COMMUN)
    publieur_redis()(status_event("run-du-poste"))
    play_a_trial(monkeypatch, bench, home)
    batteur_redis()("run-s2")  # a run the trial leaves in flight

    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    snapshot = bench_state.save(report(("S2", "vert")), workshop, bench, client)

    lines = (snapshot.folder / bench_state.JOURNAL_FILE).read_text(encoding="utf-8").splitlines()
    runs = {json.loads(json.loads(line))["run_id"] for line in lines}
    assert runs == {"run-s2"}, "the workstation journal is not part of the bench state"
    assert snapshot.events == len(lines) == 1
    assert snapshot.projects == 1

    bench_state.reopen(snapshot, bench, client)
    heartbeats = bench_state.bench_keys(bench)[1]
    assert client.hgetall(heartbeats) == {}, "a heartbeat is a liveness signal, not state"


def test_a_half_written_state_never_reopens(
    client: ClientSynchrone, bench: Donnees, workshops: Path
) -> None:
    """Saving writes alongside then renames: a trial cut off leaves only a `.partiel`."""
    cut = workshops / TRIAL / f"{bench_state.STATE_DIR}.partiel"
    cut.mkdir(parents=True)
    (cut / bench_state.META_FILE).write_text('{"version": 1}', encoding="utf-8")
    assert bench_state.latest(workshops) is None


def test_saving_twice_replaces_the_trial_state(
    client: ClientSynchrone, bench: Donnees, workshops: Path
) -> None:
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    bench_state.save(report(("S1", "rouge")), workshop, bench, client)
    bench_state.save(report(("S1", "vert")), workshop, bench, client)
    snapshot = bench_state.latest(workshops)
    assert snapshot is not None and snapshot.scenarios == (("S1", "vert"),)
    assert not (workshop / f"{bench_state.STATE_DIR}.partiel").exists()


def test_the_latest_state_is_the_most_recent_and_another_format_is_ignored(
    client: ClientSynchrone, bench: Donnees, workshops: Path
) -> None:
    now = datetime(2026, 9, 22, 12, 0, tzinfo=UTC)
    for trial, offset in (("20260920-090000", 48), ("20260922-100000", 2)):
        workshop = workshops / trial
        workshop.mkdir(parents=True)
        bench_state.save(
            report(("S1", "vert"), timestamp=trial),
            workshop,
            bench,
            client,
            now=now - timedelta(hours=offset),
        )
    # A state in a future format is not reopened askew: it is ignored.
    future = workshops / "20260923-000000" / bench_state.STATE_DIR
    future.mkdir(parents=True)
    (future / bench_state.META_FILE).write_text(
        json.dumps({"version": 99, "passage": "x", "sauve_le": now.isoformat()}),
        encoding="utf-8",
    )
    (workshops / "passage-sans-etat").mkdir()

    snapshot = bench_state.latest(workshops)
    assert snapshot is not None and snapshot.trial == "20260922-100000"


def test_clear_keeps_the_copy_configuration_without_its_projects(
    client: ClientSynchrone, bench: Donnees, copy: Path
) -> None:
    """A fresh bench: the copy's configuration, nothing its projects have set."""
    core = copy / "core"
    (core / "permissions" / SEGMENT_PROJETS / "prj-abcd1234").mkdir(parents=True)
    (core / "permissions" / "qa.json").write_text("{}", encoding="utf-8")
    (core / "permissions" / SEGMENT_PROJETS / "prj-abcd1234" / "qa.json").write_text(
        "{}", encoding="utf-8"
    )
    (core / "chat").mkdir(parents=True)
    (core / "chat" / "orchestrateur.jsonl").write_text("{}\n", encoding="utf-8")
    client.rpush(bench_state.bench_keys(bench)[0], "vieux")
    copy_data = Donnees(
        espace=Espace(COMMUN, "clone principal"),
        racines={d.nom: core / d.nom for d in DEPOTS},
    )

    bench_state.clear(bench, copy_data, client)

    permissions = bench.racines["permissions"]
    assert (permissions / "qa.json").is_file()
    assert not (permissions / SEGMENT_PROJETS).exists()
    assert list(bench.racines["chat"].iterdir()) == [], "no chat"
    assert client.lrange(bench_state.bench_keys(bench)[0], 0, -1) == [], "no run"


# ── ③ What is said ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (2, "à l'instant"),
        (45, "il y a 45 s"),
        (12 * 60 + 5, "il y a 12 min"),
        (3 * 3600 + 5 * 60, "il y a 3 h 05 min"),
        (2 * 86400 + 4 * 3600 + 59, "il y a 2 j 4 h"),
    ],
)
def test_the_age_is_told_at_the_precision_that_matters(seconds: float, expected: str) -> None:
    assert bench_state.readable_age(seconds) == expected


def test_reopening_tells_the_trial_its_age_its_verdicts_and_how_to_redo_it(
    client: ClientSynchrone, bench: Donnees, workshops: Path
) -> None:
    saved_at = datetime(2026, 9, 22, 10, 44, tzinfo=UTC)
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    snapshot = bench_state.save(
        report(("S1", "rouge"), ("S2", "vert")), workshop, bench, client, now=saved_at
    )

    lines = bench_state.announcement(snapshot, now=saved_at + timedelta(hours=2, minutes=13))
    text = "\n".join(lines)

    assert f"passage {TRIAL}" in lines[0]
    assert "il y a 2 h 13 min" in lines[0]
    assert "2026-09-22 10:44 UTC" in lines[0]
    assert "S1 rouge · S2 vert" in text
    assert f"espace     {snapshot.namespace}" in text and snapshot.namespace
    assert bench_state.EXERCISE_ACTION in text, "a state is redone by a fresh exercise"
    assert "--rejouer" not in text, "no frozen walkthrough is replayed"
    assert "20 min, 0,50 $" in text, "the price is what this trial cost"


# ── ④ The command line ───────────────────────────────────────────────────────


def command(
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    *,
    client: ClientSynchrone,
    copy: Path,
    workshops: Path,
    api_probe: bool = False,
) -> tuple[int, str, str]:
    """`python -m maestro.scenarios.bench_state …`, without a real Redis or API.

    `--verifier` places the process on the bench: `monkeypatch` undoes what it sets,
    so that the next test starts from the environment as it was.
    """
    for variable in donnees_du_banc(racine=copy).environnement():
        monkeypatch.setenv(variable, os.environ.get(variable, ""))
    out, err = io.StringIO(), io.StringIO()
    code = bench_state.main(
        args,
        client=client,
        check_redis=lambda: 0,
        api_probe=lambda: api_probe,
        copy=copy,
        workshops_root=workshops,
        out=out,
        err=err,
    )
    return code, out.getvalue(), err.getvalue()


def test_nothing_to_reopen_is_a_refusal_that_gives_the_action(
    monkeypatch: pytest.MonkeyPatch, client: ClientSynchrone, copy: Path, workshops: Path
) -> None:
    code, _out, err = command(
        monkeypatch, ["--verifier"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_NO_STATE
    assert bench_state.EXERCISE_ACTION in err


def test_the_preflight_tells_the_age_of_the_state_to_reopen(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    workshops: Path,
) -> None:
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    bench_state.save(report(("S4", "vert")), workshop, bench, client)

    code, out, _err = command(
        monkeypatch, ["--verifier"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_DONE
    assert f"passage {TRIAL}, sauvé à l'instant" in out


def test_a_fresh_stack_needs_no_state_and_promises_no_trial(
    monkeypatch: pytest.MonkeyPatch, client: ClientSynchrone, copy: Path, workshops: Path
) -> None:
    """`start.sh --etat-neuf` (#1165): the bench cleared and served as is. Nothing to
    reopen is not a refusal here, and the announcement does not speak of a trial that
    will not happen."""
    code, out, _err = command(
        monkeypatch, ["--verifier", "--neuf"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_DONE
    assert "stack neuve" in out
    assert "rejoue" not in out, "no trial follows a fresh stack"


def test_a_run_in_flight_on_the_bench_is_refused(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    workshops: Path,
) -> None:
    """It would publish again into the journal being rewritten: same rule as the purge."""
    client.hset(bench_state.bench_keys(bench)[1], "run-vivant", datetime.now(UTC).isoformat())
    for args in (["--rouvrir"], ["--vider"], ["--verifier"], ["--verifier", "--neuf"]):
        code, _out, err = command(monkeypatch, args, client=client, copy=copy, workshops=workshops)
        assert code == bench_state.CODE_REFUSED, args
        assert "run-vivant" in err


def test_an_api_serving_the_bench_is_refused(
    monkeypatch: pytest.MonkeyPatch, client: ClientSynchrone, copy: Path, workshops: Path
) -> None:
    code, _out, err = command(
        monkeypatch, ["--vider"], client=client, copy=copy, workshops=workshops, api_probe=True
    )
    assert code == bench_state.CODE_REFUSED
    assert bench_state.STOP_ACTION in err


def test_reopening_by_command_restores_the_latest_trial_state(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    home: Path,
    workshops: Path,
) -> None:
    play_a_trial(monkeypatch, bench, home)
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    bench_state.save(report(("S2", "vert")), workshop, bench, client)
    client.delete(*bench_state.bench_keys(bench))

    code, out, _err = command(
        monkeypatch, ["--rouvrir"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_DONE
    assert "rien n'est rejoué" in out
    assert len(client.lrange(bench_state.bench_keys(bench)[0], 0, -1)) == 1


class ForbiddenRedis:
    """A Redis client nobody may touch: any access turns the test red."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"--decrire a demandé Redis ({name}) : il ne lit que le disque")


def test_describe_returns_the_state_to_reopen_without_touching_redis(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    workshops: Path,
) -> None:
    """What a milestone presentation says of what it shows (#1166): the trial, its date,
    its age, its verdicts — read back as JSON, with no Redis or bench to query."""
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    saved = datetime(2026, 9, 22, 10, 44, tzinfo=UTC)
    bench_state.save(report(("S1", "rouge"), ("S2", "vert")), workshop, bench, client, now=saved)

    out, err = io.StringIO(), io.StringIO()
    code = bench_state.main(
        ["--decrire"],
        client=ForbiddenRedis(),  # type: ignore[arg-type]
        copy=copy,
        workshops_root=workshops,
        now=saved + timedelta(hours=3),
        out=out,
        err=err,
    )

    assert code == bench_state.CODE_DONE, err.getvalue()
    lines = out.getvalue().splitlines()
    assert len(lines) == 1, "one line: it redirects as is to a file"
    described = json.loads(lines[0])
    assert described["passage"] == TRIAL
    assert datetime.fromisoformat(described["sauve_le"]) == saved
    assert described["age_s"] == 3 * 3600
    assert described["scenarios"] == [
        {"id": "S1", "verdict": "rouge"},
        {"id": "S2", "verdict": "vert"},
    ]


def test_describe_without_state_is_the_same_refusal_as_reopen(copy: Path, workshops: Path) -> None:
    out, err = io.StringIO(), io.StringIO()
    code = bench_state.main(
        ["--decrire"],
        client=ForbiddenRedis(),  # type: ignore[arg-type]
        copy=copy,
        workshops_root=workshops,
        out=out,
        err=err,
    )
    assert code == bench_state.CODE_NO_STATE
    assert out.getvalue() == "", "nothing on stdout: a redirected file would stay empty"
    assert bench_state.EXERCISE_ACTION in err.getvalue()


def state_of_another_copy(
    client: ClientSynchrone, workshops: Path, tmp_path: Path, trial: str, *, saved: datetime
) -> bench_state.Snapshot:
    """A state that **another** copy's bench saved in the workstation's workshop."""
    other = Donnees(
        espace=Espace("autre-copie.banc", "banc d'une autre copie"),
        racines={d.nom: tmp_path / "autre" / d.nom for d in DEPOTS},
    )
    workshop = workshops / trial
    workshop.mkdir(parents=True)
    return bench_state.save(
        report(("S9", "vert"), timestamp=trial), workshop, other, client, now=saved
    )


def test_a_copy_reopens_its_own_state_before_the_workstation_one(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    tmp_path: Path,
    workshops: Path,
) -> None:
    """The workshop belongs to the workstation: another copy saved a **more recent** state
    there, on another change. `--etat-banc` still reopens this copy's, and says nothing about
    it — it is the nominal case. `--decrire`, which presentations read, points to the same."""
    now = datetime.now(UTC)
    workshop = workshops / TRIAL
    workshop.mkdir(parents=True)
    own = bench_state.save(
        report(("S2", "vert")), workshop, bench, client, now=now - timedelta(hours=5)
    )
    state_of_another_copy(client, workshops, tmp_path, "20260923-080000", saved=now)
    workstation = bench_state.latest(workshops)
    assert workstation is not None and workstation.trial == "20260923-080000", "most recent"

    code, out, _err = command(
        monkeypatch, ["--rouvrir"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_DONE
    assert f"Banc rouvert sur le passage {TRIAL}" in out
    assert "Aucun état sauvé par cette copie" not in out

    described = io.StringIO()
    code = bench_state.main(
        ["--decrire"],
        client=ForbiddenRedis(),  # type: ignore[arg-type]
        copy=copy,
        workshops_root=workshops,
        out=described,
        err=io.StringIO(),
    )
    assert code == bench_state.CODE_DONE
    assert json.loads(described.getvalue())["passage"] == TRIAL
    assert json.loads(described.getvalue())["espace"] == own.namespace == bench.espace.nom


def test_without_its_own_state_the_copy_reopens_the_workstation_one_and_says_so(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    copy: Path,
    tmp_path: Path,
    workshops: Path,
) -> None:
    """A copy that has saved nothing yet is not a refusal: it reopens the workstation's
    latest state — and says so, with the namespace that saved it, since it is not its change."""
    state_of_another_copy(client, workshops, tmp_path, "20260923-080000", saved=datetime.now(UTC))

    code, out, _err = command(
        monkeypatch, ["--verifier"], client=client, copy=copy, workshops=workshops
    )
    assert code == bench_state.CODE_DONE
    assert (
        f"Aucun état sauvé par cette copie (espace « {bench.espace.nom} ») : celui du poste, "
        "sauvé par l'espace « autre-copie.banc »" in out
    )
    assert "passage 20260923-080000" in out


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--rouvrir", "--vider"],
        # Replaying a frozen walkthrough is not an action (#1572).
        ["--verifier", "--rejouer"],
        ["--rouvrir", "--rejouer"],
        ["--verifier", "--x"],
        ["--vider", "--neuf"],
        ["--verifier", "--rejouer", "--neuf"],
        ["--decrire", "--rejouer"],
        ["--decrire", "--rouvrir"],
        ["--decrire", "--neuf"],
    ],
)
def test_a_malformed_action_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    client: ClientSynchrone,
    copy: Path,
    workshops: Path,
) -> None:
    code, _out, _err = command(monkeypatch, args, client=client, copy=copy, workshops=workshops)
    assert code == bench_state.CODE_USAGE


# ── ⑤ The trials the workshop keeps (#1457) ──────────────────────────────────


@pytest.fixture()
def temp_dir(tmp_path: Path) -> Path:
    """The workstation's temporary folder, set apart: the disposable root lives under it."""
    folder = tmp_path / "temp"
    folder.mkdir()
    return folder


def retention_env(workshops: Path | None, temp_dir: Path, kept: int) -> dict[str, str]:
    """A retention's environment: its workshop (or the default workshop), its temporary."""
    env = {KEPT_TRIALS_VARIABLE: str(kept), "TMPDIR": str(temp_dir)}
    if workshops is not None:
        env[WORKSHOP_VARIABLE] = str(workshops)
    return env


def a_trial(root: Path, name: str) -> Path:
    """A trial as an exercise leaves it: one folder per project it declared."""
    folder = root / name
    (folder / "s1-vider").mkdir(parents=True)
    return folder


def dead_pid() -> int:
    """The pid of a process that just finished — nobody holds it any more."""
    finished = subprocess.Popen([sys.executable, "-c", "pass"])
    finished.wait()
    return finished.pid


def git(root: Path, *arguments: str) -> None:
    assert GIT is not None
    subprocess.run(  # noqa: S603 - git, on a test repository
        [GIT, "-c", "user.email=t@t", "-c", "user.name=T", "-c", "core.hooksPath=", *arguments],
        cwd=root,
        check=True,
        capture_output=True,
    )


def versioned_project(root: Path) -> Path:
    """A trial's project under Git, as an exercise declares one."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "app.py").write_text("print('salut')\n", encoding="utf-8")
    git(root, "init", "--quiet")
    git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "-m", "socle")
    return root


def test_the_bench_keeps_only_its_last_trials_and_the_reopened_one(
    client: ClientSynchrone, bench: Donnees, workshops: Path, temp_dir: Path
) -> None:
    """The criterion: the last trials, and **never** the one `start.sh --etat-banc`
    reopens — redoing it costs a real model. What does not have a trial's shape (an attempt
    put there by hand) is not subject to retention."""
    names = [f"2026100{day}-100000" for day in range(1, 9)]
    for name in names:
        a_trial(workshops, name)
    bench_state.save(
        report(("S2", "vert"), timestamp=names[1]), workshops / names[1], bench, client
    )
    (workshops / "essai-1158").mkdir()
    reopened = bench_state.latest(workshops)
    assert reopened is not None and reopened.trial == names[1]

    retention = retain(
        reopened=reopened.folder.parent, environment=retention_env(workshops, temp_dir, 3)
    )

    assert sorted(d.name for d in workshops.iterdir()) == sorted(
        [names[1], *names[-3:], "essai-1158"]
    )
    assert set(retention.removed) == {names[0], names[2], names[3], names[4]}
    assert retention.reopened == names[1]
    after = bench_state.latest(workshops)
    assert after is not None and after.trial == names[1], (
        "still reopenable without replaying anything"
    )
    text = "\n".join(retention.lines())
    assert "4 passage(s) retiré(s) au-delà des 3 derniers gardés" in text
    assert f"{names[1]} gardé pour start.sh --etat-banc" in text


def test_trials_are_ordered_by_rank_not_by_text(workshops: Path, temp_dir: Path) -> None:
    """`…-10` comes after `…-9`: lexical order would swap them, and keep the wrong one."""
    for name in ("20261009-100000-9", "20261009-100000-10"):
        a_trial(workshops, name)
    retention = retain(environment=retention_env(workshops, temp_dir, 1))
    assert retention.removed == ("20261009-100000-9",)
    assert [d.name for d in workshops.iterdir()] == ["20261009-100000-10"]


def test_a_trial_in_progress_is_never_removed(workshops: Path, temp_dir: Path) -> None:
    """The workshop belongs to the workstation: another copy may run a trial older than the
    last ones. The trial names itself in the workshop it reserves, and that name keeps it."""
    reserved = Workshop.reserve(
        "20261001-100000", environment=retention_env(workshops, temp_dir, 1)
    )
    assert occupant(reserved.root) == os.getpid(), "the trial named itself in its workshop"
    abandoned = a_trial(workshops, "20261002-100000")
    (abandoned / TEMOIN_PID).write_text(str(dead_pid()), encoding="utf-8")
    a_trial(workshops, "20261003-100000")

    retention = retain(environment=retention_env(workshops, temp_dir, 1))

    assert retention.in_use == ("20261001-100000",)
    assert retention.removed == ("20261002-100000",), "its process is dead: it goes"
    assert reserved.root.is_dir()
    assert "1 encore en cours, gardé(s)" in "\n".join(retention.lines())


def test_a_disabled_retention_removes_nothing(workshops: Path, temp_dir: Path) -> None:
    for day in range(1, 4):
        a_trial(workshops, f"2026100{day}-100000")
    retention = retain(environment=retention_env(workshops, temp_dir, 0))
    assert retention.removed == () and retention.lines() == []
    assert len(list(workshops.iterdir())) == 3


@needs_git
def test_removing_a_trial_removes_the_worktrees_its_tasks_left(
    tmp_path: Path, workshops: Path, temp_dir: Path
) -> None:
    """The sweep keeps a worktree **as long as its repository exists**, and the repository is a
    project of the trial, kept as long as the trial: its tasks' namespaces would stay under the
    disposable root for good. The removed trial takes them along; a namespace a live task holds
    keeps its trial, and a worktree the person opened elsewhere is never touched."""
    env = retention_env(workshops, temp_dir, 1)
    disposable = temp_dir / "maestro"

    old = a_trial(workshops, "20261001-100000")
    repository = versioned_project(old / "s12-reprise")
    left = disposable / f"maestro-dev-pid{dead_pid()}-abcd1234" / "t-1"
    left.parent.mkdir(parents=True)
    git(repository, "worktree", "add", "--quiet", "-b", "maestro/t-1", str(left))
    elsewhere = tmp_path / "mes-worktrees" / "essai"
    git(repository, "worktree", "add", "--quiet", "-b", "essai", str(elsewhere))

    in_flight = a_trial(workshops, "20261002-100000")
    in_flight_repository = versioned_project(in_flight / "s12-reprise")
    held = disposable / f"maestro-dev-pid{os.getpid()}-ffff0000" / "t-2"
    held.parent.mkdir(parents=True)
    git(in_flight_repository, "worktree", "add", "--quiet", "-b", "maestro/t-2", str(held))
    a_trial(workshops, "20261003-100000")

    assert porte_un_worktree(left.parent), "the sweep would keep it: its repository exists"
    assert leftover_worktrees(old, env) == (left.parent,)

    retention = retain(environment=env)

    assert retention.removed == ("20261001-100000",)
    assert retention.worktrees == 1
    assert not old.exists()
    assert not left.parent.exists(), "the task workspace goes with its trial"
    assert elsewhere.is_dir(), (
        "a worktree opened outside the disposable root does not belong to the trial"
    )
    assert retention.in_use == ("20261002-100000",), "a task still works there"
    assert held.is_dir() and in_flight.is_dir()
    assert "avec 1 worktree(s) de tâches sous la racine jetable" in "\n".join(retention.lines())


def test_the_legacy_workshop_is_taken_over_then_removed_when_it_holds_nothing(
    monkeypatch: pytest.MonkeyPatch,
    client: ClientSynchrone,
    bench: Donnees,
    home: Path,
    temp_dir: Path,
) -> None:
    """`~/maestro-scenarios` is taken over by the same rule — its most recent trials count
    among the last ones, its state stays reopenable without replaying anything —, what is not
    a trial there is named without being touched, and it disappears once it holds nothing.
    The trial says so, every time."""
    monkeypatch.delenv(WORKSHOP_VARIABLE, raising=False)
    legacy = home / "maestro-scenarios"
    new = home / ".maestro" / "ateliers" / "scenarios"
    for name in (TRIAL, "20260923-100000", "20260924-100000"):
        a_trial(legacy, name)
    bench_state.save(report(("S2", "vert")), legacy / TRIAL, bench, client)
    (legacy / "essai-1158").mkdir()
    reopened = bench_state.latest()
    assert reopened is not None and reopened.trial == TRIAL, "the previous state still reopens"

    env = retention_env(None, temp_dir, 2)
    workshop = Workshop.reserve("20261009-100000", environment=env)
    assert workshop.root.parent == new, "the fresh trial is born under ~/.maestro/ateliers"
    retention = retain(reopened=reopened.folder.parent, environment=env)

    assert retention.removed == ("20260923-100000",)
    assert sorted(d.name for d in legacy.iterdir()) == [
        TRIAL,
        "20260924-100000",
        "essai-1158",
    ]
    text = "\n".join(retention.lines())
    assert f"Ancien atelier {legacy} : repris par la rétention" in text
    assert "2 de ses passages restent parmi les gardés" in text
    assert "jamais touchés (à retirer à la main) : essai-1158" in text

    # The next trial saves its state: the legacy workshop is no longer the reopened one, and goes.
    (legacy / "essai-1158").rmdir()
    bench_state.save(report(("S2", "vert"), timestamp=workshop.trial), workshop.root, bench, client)
    Workshop.reserve("20261009-110000", environment=env)
    reopened = bench_state.latest()
    assert reopened is not None and reopened.trial == workshop.trial
    retention = retain(reopened=reopened.folder.parent, environment=env)

    assert retention.legacy_removed and not legacy.exists()
    assert sorted(d.name for d in new.iterdir()) == ["20261009-100000", "20261009-110000"]
    assert f"Ancien atelier {legacy} retiré : il ne portait plus rien." in retention.lines()


def test_a_removed_trial_takes_its_project_declarations_along(
    home: Path, workshops: Path, temp_dir: Path
) -> None:
    """A removed trial takes along the declarations of its projects (#1477), in the
    `core/projets/` of the copy that ran the trial as in another copy's bench set — otherwise
    their gone roots would pin the workshop to the cleanup. It does so through the product's
    verb and in every repository named to it; those of an already gone trial too. Nothing else
    is touched: neither a kept trial, nor a project outside the trials — even gone, judging it
    is the cleanup's job, on a "yes"."""
    env = retention_env(workshops, temp_dir, 2)
    copy, other_bench = home / "copie" / "projets", home / "autre" / "banc-projets"
    old = a_trial(workshops, "20261001-100000")
    (old / "s2-application").mkdir()
    a_trial(workshops, "20261002-100000")
    kept = a_trial(workshops, "20261003-100000")
    legacy = a_trial(workshops, "20260922-100639")
    outside_trials = workshops / "essai-1158" / "brouillon"
    outside_trials.mkdir(parents=True)
    elsewhere = home / "mon-projet"
    elsewhere.mkdir()

    def declare(repository: Path, root: Path) -> str:
        return ProjectStore(repository).create(root.name, root).id

    forgotten = {
        declare(copy, old / "s1-vider"),
        declare(other_bench, old / "s2-application"),
        declare(copy, legacy / "s1-vider"),
    }
    remaining = {
        declare(copy, kept / "s1-vider"),
        declare(copy, outside_trials),
        declare(copy, elsewhere),
    }
    shutil.rmtree(legacy)  # a trial already gone, its declarations left behind
    shutil.rmtree(outside_trials)  # gone, but outside the trials: the cleanup's job

    retention = retain(environment=env, declarations=(copy, other_bench))

    assert retention.removed == ("20261001-100000",)
    assert retention.declarations == len(forgotten)
    assert set(ProjectStore(copy).ids()) | set(ProjectStore(other_bench).ids()) == remaining
    assert elsewhere.is_dir() and kept.is_dir(), "forgetting a project does not touch the disk"
    assert "3 déclaration(s) de projet oubliée(s) : leur passage n'existe plus" in "\n".join(
        retention.lines()
    )


def test_without_a_gone_trial_no_declaration_is_touched(
    home: Path, workshops: Path, temp_dir: Path
) -> None:
    """A retention that removes nothing forgets nothing, and says nothing; disabled, it does
    not even read the declarations."""
    repository = home / "copie" / "projets"
    trial = a_trial(workshops, "20261001-100000")
    alive = ProjectStore(repository).create("s1", trial / "s1-vider").id
    retention = retain(
        environment=retention_env(workshops, temp_dir, 3), declarations=(repository,)
    )
    assert retention.declarations == 0 and retention.lines() == []
    shutil.rmtree(trial)
    disabled = retain(environment=retention_env(workshops, temp_dir, 0), declarations=(repository,))
    assert disabled.declarations == 0
    assert ProjectStore(repository).ids() == (alive,)


def test_the_workstation_retention_forgets_in_the_workstation_repositories(
    monkeypatch: pytest.MonkeyPatch, home: Path, workshops: Path
) -> None:
    """The wiring: the retention an exercise or the comparison runs when reserving its
    workshop (`retain_on_workstation`) receives the workstation's declaration repositories
    (`maestro.menage.depots_de_declarations`) — and, disabled, does not even ask for them."""
    repository = home / "copie" / "projets"
    gone = a_trial(workshops, "20261001-100000")
    forgotten = ProjectStore(repository).create("s1", gone / "s1-vider").id
    shutil.rmtree(gone)
    requests: list[str] = []

    def workstation_repositories() -> tuple[tuple[Path, ...], str]:
        requests.append("depots")
        return (repository,), ""

    monkeypatch.setattr(menage, "depots_de_declarations", workstation_repositories)
    lines: list[str] = []

    monkeypatch.setenv(KEPT_TRIALS_VARIABLE, "0")
    retain_on_workstation(lines.append)
    assert requests == [] and ProjectStore(repository).ids() == (forgotten,)

    monkeypatch.setenv(KEPT_TRIALS_VARIABLE, "3")
    retain_on_workstation(lines.append)
    assert requests == ["depots"] and ProjectStore(repository).ids() == ()
    assert "1 déclaration(s) de projet oubliée(s)" in "\n".join(lines)


def test_a_configured_workshop_neither_reads_nor_removes_the_legacy_one(
    home: Path, workshops: Path, temp_dir: Path
) -> None:
    """Whoever sets `MAESTRO_SCENARIOS_ATELIER` chose where their workshop lives: the legacy
    default is no longer theirs, and nothing there is read or removed."""
    legacy = home / "maestro-scenarios"
    for day in range(1, 4):
        a_trial(legacy, f"2026092{day}-100000")
    a_trial(workshops, "20261009-100000")
    retention = retain(environment=retention_env(workshops, temp_dir, 1))
    assert retention.removed == () and retention.legacy is None
    assert len(list(legacy.iterdir())) == 3
    assert bench_state.latest() is None, "no state saved under the configured workshop"
