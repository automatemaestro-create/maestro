"""The comparison bench: one goal played on Maestro and on a solo agent, and each deliverable
replayed on a clean clone (#1512).

What is guarded here, with neither network nor model:

① the goal — p5 carries the message of C3 and the person's choices, and the person answers
   the tooling questions with their choices, in their own words;
② the Maestro side — the goal goes through the chat, every action of the person is counted,
   and the one the bench makes for itself is not; the cost comes from the project's
   ledger; a usage limit is an impediment, a failed run a loss;
③ the solo agent side — the same message, through the adapter, in a workbench of the
   workshop, its cost reported by the adapter;
④ the rubric — a deliverable is replayed on a **clone**, by the commands it declares;
⑤ what is compared — medians and spread, without the impediments;
⑥ the command — the cost announced before playing, the sides alternated, the report
   written, the refusals and `--rejouer`;
⑦ the long project (#1513) — told without any technical choice, with its criteria and the
   person's sheet; Maestro spends the night shut down then resumes its run, the person
   answers the agents' questions; the solo session is closed in the evening then reopened,
   the person reads each ending and answers; the criteria are judged on the clone, and an
   unversioned folder is replayed minus what it ignores.

The doubles: a fake chat API (`FakeChat`), a fake provider (`FakeProvider`), a fake reader of
commands and verdicts (`FakeReader`), a workstation that launches nothing (`BenchWorkstation`
with doubled actions). The repositories are real throwaway git repositories: a clone is not
doubled.
"""

from __future__ import annotations

import asyncio
import io
import json
import re
import shutil
import socket
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from maestro.agents.runtime import DEFAULT_TOOLS
from maestro.controltower.causes import CAUSE_LIMITE_USAGE, CAUSE_TACHES_EN_ECHEC
from maestro.controltower.state import (
    EXECUTION_ECHEC,
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    EXECUTION_EN_COURS,
    EXECUTION_TERMINEE,
    VALIDATION_EN_ATTENTE,
)
from maestro.machine import ABSENT, NON_SONDE, PRESENT, Programme
from maestro.providers.base import LimiteUsageAtteinte, SessionAgent
from maestro.sandbox import verification as execution
from maestro.sandbox.verification import Execution
from maestro.scenarios import comparison as cmp
from maestro.scenarios import criteria_coverage as cv
from maestro.scenarios import rubric as gr
from maestro.scenarios.actions import SERVE_PORT, TOOLING_ANSWER, serve, serve_port
from maestro.scenarios.api import ORCHESTRATION_CHAT, APIError, Response
from maestro.scenarios.judge import ModelJudge, Opinion
from maestro.scenarios.projects import Workshop
from maestro.scenarios.report import Journal
from maestro.telemetry import StepUsage, report_usage

WITH_GIT = pytest.mark.skipif(shutil.which("git") is None, reason="git absent du poste")

#: The commit identity of the throwaway repositories — that of a workstation without a git
#: identity (#333).
_GIT_IDENTITY = (
    "-c",
    "user.name=banc",
    "-c",
    "user.email=banc@exemple.invalid",
    "-c",
    "commit.gpgsign=false",
)


def _git(root: Path, *arguments: str) -> str:
    finished = subprocess.run(
        ["git", *_GIT_IDENTITY, "-C", str(root), *arguments],
        capture_output=True,
        text=True,
        check=True,
    )
    return finished.stdout.strip()


def _repo(root: Path, message: str = "feat: socle", **files: str) -> Path:
    """A throwaway git repository, its files committed under `message`."""
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").exists():
        _git(root, "init", "-q", "-b", "main")
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "--allow-empty", "-q", "-m", message)
    return root


def _history(root: Path, subjects: Sequence[str]) -> None:
    """Empty commits at the tip of `main`, in a single `git fast-import`.

    A long history is built in one process: one `git commit` per subject would cost
    a second per ten under Windows.
    """
    stream = bytearray()
    for rank, subject in enumerate(subjects):
        message = subject.encode("utf-8")
        stream += (
            f"commit refs/heads/main\n"
            f"committer banc <banc@exemple.invalid> {1_700_000_000 + rank} +0000\n"
            f"data {len(message)}\n"
        ).encode()
        stream += message + b"\n"
        if rank == 0:
            stream += b"from refs/heads/main^0\n"
        stream += b"\n"
    subprocess.run(
        ["git", "-C", str(root), "fast-import", "--quiet"], input=bytes(stream), check=True
    )


class Clock:
    """A clock that sleeping moves forward: no real wait."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


# =================================================================================================
# ① The goal
# =================================================================================================


def test_goal_p5_carries_the_c3_message_and_the_person_s_choices() -> None:
    goal = cmp.load_goal("p5")
    assert goal.name == "p5"
    assert "livre de recette moderne" in goal.message
    assert "Construis l'application entière." in goal.message
    assert "messages de commit : Conventional Commits" in goal.message
    # The message names no folder: each side receives it as is, where it works.
    assert "p5-seule" not in goal.message and "Ce dossier" not in goal.message
    assert len(goal.choices) == 9
    assert goal.versioning is True
    assert goal.axes == gr.AXES
    assert goal.work_request == goal.message
    assert set(goal.estimated_cost_usd) == {cmp.SIDE_MAESTRO, cmp.SIDE_SOLO}
    assert "p5" in cmp.known_goals()


def test_the_person_answers_tooling_questions_with_their_choices_in_their_words() -> None:
    """Not an option of the card, nor an option searched for by its words (#746): their
    choices."""
    goal = cmp.load_goal("p5")
    value, free_form = goal.answer({"cle": "tests", "options": [{"valeur": "jest"}]})
    assert free_form is True
    for one in goal.choices:
        assert one in value
    without_choices = cmp.Goal(name="x", title="x", message="Fais-le.")
    assert without_choices.answer({"cle": "pile"}) == (TOOLING_ANSWER, True)


@pytest.mark.parametrize(
    "data, reason",
    [
        ({}, "message"),
        ({"message": "  "}, "message"),
        ({"message": "ok", "choix": "TypeScript"}, "choix"),
        ({"message": "ok", "axes": ["installation", "vitesse"]}, "axes"),
        ({"message": "ok", "cout_estime_usd": {"seul": "cher"}}, "cout_estime_usd"),
    ],
)
def test_a_malformed_goal_is_refused(data: dict[str, Any], reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        cmp.goal_from("x", data)


def test_an_unknown_goal_names_those_that_exist() -> None:
    with pytest.raises(ValueError, match="connus : .*p5"):
        cmp.load_goal("inexistant")


def test_a_goal_narrows_the_rubric_in_its_order() -> None:
    goal = cmp.goal_from("x", {"message": "ok", "axes": ["tests", "installation"]})
    assert goal.axes == (gr.AXIS_INSTALLATION, gr.AXIS_TESTS)


# =================================================================================================
# ② The Maestro side
# =================================================================================================


def _role() -> dict[str, Any]:
    return {
        "nom": "dev-nextjs",
        "role": "Développeur",
        "competences": ["typescript"],
        "playbook": "# playbook\n",
        "instances": 1,
        "gabarit": "developpeur",
        "skills": [],
        "politique": {"Bash": "auto"},
    }


class FakeChat:
    """The orchestrator's chat, reduced to what the Maestro side of the bench walks through.

    A project is born there from a sentence — proposed elsewhere first, then moved by a
    correction in words —, gets its tooling from a question then an item, gets a team, then
    the run starts, asks for an approval, and settles as the test wants. `engine` is what
    the run does on disk. `project_costs` is the total of the project's ledger (`None`: the
    view answers 404).
    """

    def __init__(
        self,
        elsewhere: Path,
        *,
        clock: Clock,
        status: str = EXECUTION_TERMINEE,
        cause: str = "",
        run_cost: float | None = 10.0,
        project_costs: float | None = 12.5,
        run_duration_s: float = 600.0,
        engine: Callable[[Path], None] | None = None,
    ) -> None:
        self._elsewhere = elsewhere
        self._clock = clock
        self._status, self._cause = status, cause
        self._run_cost, self._project_costs = run_cost, project_costs
        self._run_duration_s = run_duration_s
        self._engine = engine
        self.without_project: list[str] = []
        self.on_project: list[str] = []
        self.answers: list[dict[str, Any]] = []
        self.items: list[str] = []
        self.decisions: list[str] = []
        self._new_conversation()

    def _new_conversation(self) -> None:
        """A fresh conversation: a project to bring to life, with neither team nor run."""
        self.root: Path | None = None
        self._team = False
        self._run_reads = 0
        self._question = True
        self._item = True
        self._approved = False
        self._chat: list[dict[str, Any]] = []

    def request(  # noqa: C901
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, str] | None = None,
        timeout_s: float | None = None,
    ) -> Response:
        payload = dict(body or {})
        if path == "/api/sante":
            return Response(200, {"statut": "ok", "espace": "commun"})
        if path == f"{ORCHESTRATION_CHAT}/conversations":
            self._new_conversation()
            return Response(201, {"conversation": {"id": "conv-1"}})
        if path == f"{ORCHESTRATION_CHAT}/messages":
            return self._message(payload)
        if path == f"{ORCHESTRATION_CHAT}/projet":
            assert self.root is not None
            self.root.mkdir(parents=True, exist_ok=True)
            created = {"id": "prj-1", "racine": self.root.as_posix(), "versionne": True}
            return self._pair({"projet_cree": created, **self._next()})
        if path == f"{ORCHESTRATION_CHAT}/outillage":
            self.answers.append({"valeur": payload.get("valeur"), "libre": payload.get("libre")})
            self._question = False
            return self._pair(self._next())
        if path == f"{ORCHESTRATION_CHAT}/outillage/piece":
            assert self.root is not None
            (self.root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
            self.items.append(str(payload.get("piece")))
            self._item = False
            written = {"chemin": "AGENTS.md", "etat": "ecrit", "ecrite": True}
            return self._pair({"piece_ecrite": written})
        if path == "/api/projets/prj-1/equipe/proposition":
            return Response(200, {"id": "prop-1", "roles": [_role()]})
        if path == f"{ORCHESTRATION_CHAT}/recrutement":
            self._team = True
            return self._pair({"proposition": "l'objectif"})
        if path == f"{ORCHESTRATION_CHAT}/cadrage":
            if self._engine is not None and self.root is not None:
                self._engine(self.root)
            return self._pair({"run_id": "run-1"})
        if path == "/api/executions/run-1":
            return Response(200, self._run())
        if path == "/api/validations":
            request = {
                "tache_id": "socle",
                "run_id": "run-1",
                "statut": "approuvee" if self._approved else VALIDATION_EN_ATTENTE,
                "outil": "Bash",
                "arguments": {"command": "npm install"},
                "titre": "Socle",
                "horodatage": "h1",
            }
            return Response(200, [request])
        if path == "/api/validations/socle/decision":
            self.decisions.append("socle")
            self._approved = True
            return Response(200, {})
        if path == ORCHESTRATION_CHAT:
            return Response(200, {"messages": list(self._chat)})
        if path == "/api/analytics/couts":
            if self._project_costs is None:
                return Response(404, {}, "inconnu")
            assert params == {"projet": "prj-1"}
            # The shape of the view since #1534: the chat has its own entry, apart from the
            # orchestration.
            return Response(
                200,
                {
                    "total": {"cout_usd": self._project_costs},
                    "orchestration": {"agent": "maestro", "usage": {"cout_usd": 0.9}},
                    "fil": {"agent": "fil", "usage": {"cout_usd": 1.6}},
                    "agents": [],
                },
            )
        raise AssertionError(f"le fil factice ne connaît pas {method} {path}")

    def stream(self, path: str, **_: Any) -> Any:
        raise AssertionError(f"le côté Maestro ne lit pas le flux : {path}")

    def _message(self, payload: Mapping[str, Any]) -> Response:
        content = str(payload.get("contenu") or "")
        if not payload.get("projet_id"):
            self.without_project.append(content)
            named = re.search(r"dans le dossier (.+)\.$", content)
            root = Path(named.group(1)) if named else self._elsewhere
            if named:
                self.root = root
            proposed = {"nom": "recettes", "racine": root.as_posix(), "versionner": True}
            return self._pair({"projet_propose": proposed})
        self.on_project.append(content)
        if not self._team:
            return self._pair({"recrutement": {"objectif": content}, "proposition": ""})
        return self._pair({"proposition": content})

    def _next(self) -> dict[str, Any]:
        if self._question:
            return {"question": {"cle": "tests", "intitule": "Quels tests ?", "options": []}}
        if self._item:
            return {"piece": {"chemin": "AGENTS.md", "empreinte": "emp-1", "rang": 1, "total": 1}}
        return {}

    def _run(self) -> dict[str, Any]:
        self._run_reads += 1
        if self._run_reads == 1:
            return {"statut": EXECUTION_EN_ATTENTE_ARBITRAGE, "cout_usd": None}
        self._clock.now += self._run_duration_s
        if not self._chat:
            self._chat.append({"auteur": "orchestrateur", "run_id": "run-1", "contenu": "lancé"})
            self._chat.append({"auteur": "orchestrateur", "run_id": "run-1", "contenu": "fini"})
        return {
            "statut": self._status,
            "cause": self._cause,
            "cout_usd": self._run_cost,
            "nb_taches": 3,
        }

    def _pair(self, reply: Mapping[str, Any]) -> Response:
        message = {"auteur": "orchestrateur", "contenu": "…", "run_id": "", **dict(reply)}
        return Response(201, {"messages": [{"auteur": "utilisateur"}, message]})


def _maestro(tmp_path: Path, **settings: Any) -> tuple[cmp.Trial, FakeChat, Workshop, cmp.Goal]:
    clock = Clock()
    chat = FakeChat(tmp_path / "Maestro" / "recettes", clock=clock, **settings)
    workshop = Workshop(tmp_path / "atelier")
    goal = cmp.load_goal("p5")
    trial = cmp.play_maestro(
        goal,
        rank=1,
        client=cmp.CountingClient(chat),
        workshop=workshop,
        judge=ModelJudge(),
        journal=Journal(),
        clock=clock,
        sleep=clock.sleep,
    )
    return trial, chat, workshop, goal


def test_maestro_side_hands_the_goal_over_through_the_chat_and_counts_the_actions(
    tmp_path: Path,
) -> None:
    trial, chat, workshop, goal = _maestro(tmp_path)

    assert trial.outcome == cmp.COMPLETED and trial.counts
    # The message goes as is into the chat without a project, then asked again once the
    # project is born.
    assert chat.without_project[0] == goal.message
    assert chat.on_project == [goal.message]
    # The project is put in the bench's workshop: that is the correction, made for it.
    assert chat.root == workshop.root / "maestro-1"
    assert trial.deliverable == str(workshop.root / "maestro-1")
    # The tooling question receives the person's choices, in their words.
    assert chat.answers == [{"valeur": goal.tooling_answer, "libre": True}]
    # Every action of the person, in order — and not the bench's correction.
    assert trial.actions == (
        cmp.ACTION_MESSAGE,
        cmp.ACTION_PROJECT,
        cmp.ACTION_QUESTION,
        cmp.ACTION_ITEM,
        cmp.ACTION_MESSAGE,
        cmp.ACTION_TEAM,
        cmp.ACTION_RUN,
        cmp.ACTION_APPROVAL,
    )
    assert chat.decisions == ["socle"]
    assert trial.run_id == "run-1" and trial.project_id == "prj-1"
    # The cost of the project's ledger, not that of the run alone.
    assert trial.cost_usd == 12.5
    assert trial.cost_source.startswith("grand livre du projet")
    # And its entries outside the agents: what the chat and the conduct of the run cost
    # (#1534).
    assert dict(trial.cost_entries) == {"orchestration": 0.9, "fil": 1.6}
    # The duration runs until the run is settled, on the bench's clock.
    assert trial.duration_s is not None and trial.duration_s >= 600.0
    assert any(step.label == "run soldé" for step in trial.steps)


def test_maestro_cost_falls_back_on_the_run_without_a_project_ledger(
    tmp_path: Path,
) -> None:
    trial, *_ = _maestro(tmp_path, project_costs=None)
    assert trial.cost_usd == 10.0
    assert trial.cost_source == "grand livre du run"
    assert dict(trial.cost_entries) == {}


def test_a_run_cut_by_the_usage_limit_is_an_impediment(tmp_path: Path) -> None:
    """Read in the run's `cause`, a typed field — never in a text (docs/44)."""
    trial, *_ = _maestro(tmp_path, status=EXECUTION_ECHEC, cause=CAUSE_LIMITE_USAGE)
    assert trial.outcome == cmp.IMPEDED
    assert not trial.counts


def test_a_failed_run_is_a_counted_loss(tmp_path: Path) -> None:
    trial, *_ = _maestro(tmp_path, status=EXECUTION_ECHEC, cause=CAUSE_TACHES_EN_ECHEC)
    assert trial.outcome == cmp.NOT_COMPLETED
    assert trial.counts
    assert CAUSE_TACHES_EN_ECHEC in trial.reason
    assert trial.cost_usd == 12.5


def test_the_counter_does_not_count_what_the_bench_does_for_itself() -> None:
    client = cmp.CountingClient(FakeChat(Path("ailleurs"), clock=Clock()))
    with client.mount():
        client.send("range-le", project_id="", conversation="conv-1")
    client.send("bonjour", project_id="", conversation="conv-1")
    assert client.actions == [cmp.ACTION_MESSAGE]


# =================================================================================================
# ③ The solo agent side
# =================================================================================================


class FakeProvider:
    """The adapter, reduced to `run_agent`: it writes the deliverable and reports its usage."""

    def __init__(
        self,
        *,
        raises: BaseException | None = None,
        duration_s: float = 0.0,
        deliver: Callable[[Path], None] | None = None,
        cost_usd: float | None = 7.5,
    ) -> None:
        self._raises, self._duration_s, self._deliver, self._cost = (
            raises,
            duration_s,
            deliver,
            cost_usd,
        )
        self.calls: list[dict[str, Any]] = []
        self.modele_configure = None

    async def run_agent(self, prompt: str, **settings: Any) -> str:
        self.calls.append({"prompt": prompt, **settings})
        report_usage(StepUsage(calls=1, output_tokens=100, cost_usd=self._cost))
        if self._duration_s:
            await asyncio.sleep(self._duration_s)
        if self._raises is not None:
            raise self._raises
        if self._deliver is not None:
            self._deliver(Path(settings["workspace"]))
        return "L'application est construite."


def _solo(
    tmp_path: Path, provider: FakeProvider, *, timeout_s: float = 60.0
) -> tuple[cmp.Trial, Workshop]:
    workshop = Workshop(tmp_path / "atelier")
    trial = cmp.play_solo(
        cmp.load_goal("p5"),
        rank=1,
        workshop=workshop,
        provider=provider,
        model="claude-opus-5-5",
        journal=Journal(),
        timeout_s=timeout_s,
    )
    return trial, workshop


def test_the_solo_agent_receives_the_same_message_through_the_adapter(tmp_path: Path) -> None:
    provider = FakeProvider()
    trial, workshop = _solo(tmp_path, provider)

    assert trial.outcome == cmp.COMPLETED
    (call,) = provider.calls
    assert call["prompt"] == cmp.load_goal("p5").message
    assert call["model"] == "claude-opus-5-5"
    assert tuple(call["tools"]) == DEFAULT_TOOLS
    # No system prompt, no policy, no channel, no turn cap: the agent alone.
    assert call["plafond_tours"] is None
    assert not {"system_prompt", "politique", "on_arbitrage_acte"} & set(call)
    # Its workbench is a folder of the bench's workshop, under the declared roots.
    assert Path(call["workspace"]) == workshop.root / "seul-1"
    assert trial.deliverable == str(workshop.root / "seul-1")
    assert trial.cost_usd == 7.5 and trial.cost_source == "rapporté par l'adaptateur"
    assert trial.actions == (cmp.ACTION_MESSAGE,)
    assert trial.model == "claude-opus-5-5"


def test_the_solo_agent_stopped_by_the_usage_limit_is_impeded(tmp_path: Path) -> None:
    """The product's classification (`cause_de`), not a reason read again here."""
    trial, _ = _solo(tmp_path, FakeProvider(raises=LimiteUsageAtteinte("limite atteinte")))
    assert trial.outcome == cmp.IMPEDED
    assert not trial.counts


def test_a_failed_solo_agent_is_a_counted_loss_with_its_cost(tmp_path: Path) -> None:
    trial, _ = _solo(tmp_path, FakeProvider(raises=ValueError("le CLI s'est arrêté")))
    assert trial.outcome == cmp.NOT_COMPLETED
    assert "ValueError" in trial.reason
    assert trial.cost_usd == 7.5


def test_a_solo_agent_that_exceeds_the_timeout_is_a_loss(tmp_path: Path) -> None:
    trial, _ = _solo(tmp_path, FakeProvider(duration_s=5.0), timeout_s=0.05)
    assert trial.outcome == cmp.NOT_COMPLETED
    assert "n'a pas fini" in trial.reason


# =================================================================================================
# ④ The rubric
# =================================================================================================

_COMMANDS = """\
INSTALLATION: npm ci
LINT: npm run lint
FORMATAGE: `npx prettier --check .`
TYPES: npm run typecheck
TESTS: npm test
BUILD: npm run build
SERVIR: npm start
PAGES: /, /recettes, recettes-sans-barre, /recettes/crepes
ABSENTES: /recettes/inconnue
"""


class FakeReader:
    """The rubric's model: the commands it reads, the lines the person excludes, the verdict
    of each judged line."""

    def __init__(
        self,
        *,
        commands: str = _COMMANDS,
        named: str = "",
        excluded: str = "ECARTEES: aucune\nPOURQUOI: aucun choix n'écarte de vérification",
        verdicts: Mapping[str, Opinion] | None = None,
        unreachable: bool = False,
    ) -> None:
        self._commands, self._named, self._unreachable = commands, named, unreachable
        self._excluded = excluded
        self._verdicts = dict(verdicts or {})
        self.reads: list[str] = []
        self.nominations: list[str] = []
        self.exclusions: list[str] = []
        self.judged: list[str] = []

    def draft(self, system: str, prompt: str) -> str:
        if self._unreachable:
            raise RuntimeError("fournisseur injoignable")
        if system == gr.READINGS_SYSTEM:
            self.nominations.append(prompt)
            return self._named
        if system == gr.EXCLUDED_SYSTEM:
            self.exclusions.append(prompt)
            return self._excluded
        self.reads.append(prompt)
        return self._commands

    def judge(self, system: str, prompt: str) -> Opinion:
        axis = {
            gr.CI_SYSTEM: gr.AXIS_CI,
            gr.COMMITS_SYSTEM: gr.AXIS_COMMITS,
            gr.TOOLING_SYSTEM: gr.AXIS_TOOLING,
        }[system]
        self.judged.append(prompt)
        return self._verdicts.get(axis, Opinion(affirmed=True, why=f"{axis} tenu"))


class Runner:
    """Plays a command without launching anything, and remembers where: one code per command,
    `0` otherwise.

    `server_s` makes the server (`export PORT=…`) **hold** for that real time before handing
    back, as a real server holds its window: the probe then has time to come round again.
    `timed_out` are the commands that do not hand back within their timeout, and `timeouts`
    remembers the timeout given to each.
    """

    def __init__(
        self,
        codes: Mapping[str, int] | None = None,
        *,
        server_s: float = 0.0,
        timed_out: Sequence[str] = (),
    ) -> None:
        self.codes = dict(codes or {})
        self.server_s = server_s
        self.timed_out = tuple(timed_out)
        self.played: list[tuple[str, Path]] = []
        self.timeouts: dict[str, float] = {}

    def __call__(self, command: str, folder: Path, timeout_s: float) -> Execution:
        self.played.append((command, folder))
        if command.startswith("export PORT=") and self.server_s:
            time.sleep(self.server_s)
        bare = re.sub(r"^(CI=1 |export PORT=\d+; )", "", command)
        self.timeouts[bare] = timeout_s
        if bare in self.timed_out:
            return Execution(code=None, sortie="", duree_s=timeout_s, expiree=True)
        code = self.codes.get(bare, 0)
        return Execution(code=code, sortie="ok" if code == 0 else "échec", duree_s=0.5)


def _workstation(
    runner: Runner, statuses: Mapping[str, int | None] | None = None
) -> gr.BenchWorkstation:
    clock = Clock()

    def probe(url: str) -> int | None:
        path = "/" + url.split("/", 3)[3] if url.count("/") >= 3 else "/"
        if statuses is not None and path in statuses:
            return statuses[path]
        return 404 if "inconnue" in path or path == gr.BENCH_ABSENT_PAGE else 200

    return gr.BenchWorkstation(runner=runner, probe=probe, clock=clock, sleep=clock.sleep)


def _deliverable(tmp_path: Path) -> Path:
    root = _repo(
        tmp_path / "livrable",
        "feat: socle Next.js",
        **{
            "package.json": '{"scripts": {"lint": "eslint .", "test": "vitest run"}}\n',
            "README.md": "# Recettes\n",
            ".github/workflows/ci.yml": "jobs: {}\n",
        },
    )
    # What the run left without committing it is not the deliverable.
    (root / "non-commite.txt").write_text("brouillon\n", encoding="utf-8")
    return root


def _replay(
    tmp_path: Path,
    reader: FakeReader,
    runner: Runner,
    *,
    statuses: Mapping[str, int | None] | None = None,
    choices: tuple[str, ...] = ("tests : Vitest",),
    repo: Path | None = None,
) -> gr.Rubric:
    return gr.replay(
        repo or _deliverable(tmp_path),
        tmp_path / "clone",
        choices=choices,
        reader=reader,
        workstation=_workstation(runner, statuses),
    )


@WITH_GIT
def test_the_rubric_plays_on_a_clone_the_commands_the_deliverable_declares(
    tmp_path: Path,
) -> None:
    reader, runner = FakeReader(), Runner()
    rubric = _replay(tmp_path, reader, runner)

    assert [line.axis for line in rubric.lines] == list(gr.AXES)
    assert rubric.met_count == len(gr.AXES) == rubric.judged_count
    copy = tmp_path / "clone"
    # Everything is played in the clone, and the clone only carries what is committed.
    assert {folder for _, folder in runner.played} == {copy}
    assert (copy / "package.json").is_file() and not (copy / "non-commite.txt").exists()
    played = [command for command, _ in runner.played]
    assert played[:6] == [
        "CI=1 npm ci",
        "CI=1 npm run lint",
        "CI=1 npx prettier --check .",
        "CI=1 npm run typecheck",
        "CI=1 npm test",
        "CI=1 npm run build",
    ]
    assert re.fullmatch(r"export PORT=\d+; npm start", played[6])
    # The reader saw the committed repository: its files, its continuous integration.
    assert ".github/workflows/ci.yml" in reader.reads[0] and "non-commite" not in reader.reads[0]
    assert "jobs: {}" in reader.reads[0]
    # The commits judge reads their subjects, and the tooling judge the choices.
    assert any("feat: socle Next.js" in prompt for prompt in reader.judged)
    assert all("tests : Vitest" in prompt for prompt in reader.judged)
    pages = rubric.line(gr.AXIS_PAGES)
    assert pages is not None and "/recettes/inconnue → 404" in pages.detail
    assert gr.BENCH_ABSENT_PAGE in pages.detail
    # A path that does not start with "/" is not a page.
    assert "recettes-sans-barre" not in pages.detail


@WITH_GIT
def test_the_judge_reads_the_continuous_integration_even_under_a_crowded_root(
    tmp_path: Path,
) -> None:
    """Measured at the first real trial (2026-10-15): a root of twenty files exhausted the
    reading, and the solo agent's CI was judged absent "for lack of having read its
    content"."""
    root = {f"config-{rank:02d}.json": "{}\n" for rank in range(25)}
    repo = _repo(
        tmp_path / "chargee",
        "feat: socle",
        **root,
        **{".github/workflows/ci.yml": "jobs:\n  verifier:\n    steps: [npm test]\n"},
    )
    reader = FakeReader()
    _replay(tmp_path, reader, Runner(), repo=repo)
    ci = next(prompt for prompt in reader.judged if "steps: [npm test]" in prompt)
    assert '<fichier chemin=".github/workflows/ci.yml">' in ci


def _repo_with_long_history(root: Path) -> tuple[Path, str]:
    """The replay of #1505 in the Maestro repository (docs/51 § 3.2), in small: more files
    than the list shows, configuration folders that exhaust their quota before the CI,
    dozens of squash titles of other tickets — then a deliverable of a single commit.

    Returns the repository and its base: the commit the deliverable starts from.
    """
    files = {f"src/module_{rank:03d}.py": "x = 1\n" for rank in range(gr.FILES_LISTED + 10)}
    files |= {
        f".claude/commands/c{rank:02d}.md": "# commande\n"
        for rank in range(gr.CONFIG_FILES_READ + 2)
    }
    repo = _repo(
        root,
        "chore: socle",
        **files,
        **{
            "CLAUDE.md": "Python : `.venv/Scripts/python.exe` sous Windows, "
            "`.venv/bin/python` sous Unix.\n",
            "src/portee.py": "def portee():\n    return None\n",
            ".github/workflows/ci.yml": "jobs:\n  pytest:\n    steps: [pytest maestro]\n",
        },
    )
    _history(repo, [f"Titre du squash d'un autre ticket ({rank})" for rank in range(70)])
    base = _git(repo, "rev-parse", "HEAD")
    _repo(
        repo,
        "fix(portee): rendre le rm sur motif à une personne (Closes #1505)",
        **{"src/portee.py": "def portee():\n    return 'personne'\n"},
    )
    return repo, base


@WITH_GIT
def test_a_deliverable_replayed_against_its_base_is_judged_on_what_it_changes(
    tmp_path: Path,
) -> None:
    """#1544: the rubric gave 1/8 to the chain's deliverable, judged on the repository's
    history, on a file list where the CI did not appear, and by the Unix variant of a
    command on a Windows workstation."""
    repo, base = _repo_with_long_history(tmp_path / "depot")
    reader = FakeReader(named="COMMANDES: aucun\nCI: .github/workflows/*\nOUTILLAGE: aucun")
    workstation = replace(_workstation(Runner()), system="Windows 11 (10.0.26300, AMD64)")

    rubric = gr.replay(
        repo,
        tmp_path / "clone",
        choices=("tests : pytest",),
        reader=reader,
        workstation=workstation,
        base=base[:8],
    )

    assert rubric.base == base
    # The list shown is truncated, the CI is not in it and the quota of configuration
    # folders does not reach it: it is the line that named it, and it is read.
    (nomination,) = reader.nominations
    assert "… et" in nomination and "\n.github/workflows/ci.yml\n" not in nomination
    assert '<fichier chemin=".github/workflows/ci.yml">' not in nomination
    ci = next(prompt for prompt in reader.judged if "intégration continue écrite ?" in prompt)
    assert '<fichier chemin=".github/workflows/ci.yml">' in ci and "pytest maestro" in ci
    # The judged commits are those of the deliverable since its base, not those of the
    # repository.
    commits = next(prompt for prompt in reader.judged if "<commits>" in prompt)
    assert "fix(portee)" in commits
    assert "autre ticket" not in commits and "chore: socle" not in commits
    # What the deliverable changes since its base is shown, and read.
    tooling = next(prompt for prompt in reader.judged if "chacun de ces choix" in prompt)
    assert "src/portee.py" in tooling.split("Fichiers lus")[0]
    assert '<fichier chemin="src/portee.py">' in tooling and "'personne'" in tooling
    # The commands reader knows on which system the clone is replayed.
    assert "Windows 11 (10.0.26300, AMD64)" in reader.reads[0]


@WITH_GIT
def test_without_a_base_the_judged_commits_are_the_last_ones_of_the_repo(tmp_path: Path) -> None:
    """A new project (p5, #1512) has no base: its whole history is the deliverable."""
    repo, _base = _repo_with_long_history(tmp_path / "depot")
    reader = FakeReader()
    rubric = _replay(tmp_path, reader, Runner(), repo=repo)
    assert rubric.base == ""
    commits = next(prompt for prompt in reader.judged if "<commits>" in prompt)
    assert "fix(portee)" in commits and "autre ticket (69)" in commits


@WITH_GIT
def test_a_base_the_deliverable_does_not_carry_makes_the_rubric_unplayable(
    tmp_path: Path,
) -> None:
    runner = Runner()
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=(),
        reader=FakeReader(),
        workstation=_workstation(runner),
        base="0123456789abcdef0123456789abcdef01234567",
    )
    assert all(line.state == gr.UNPLAYABLE for line in rubric.lines)
    assert "0123456789ab" in rubric.lines[0].detail
    assert runner.played == []


@WITH_GIT
def test_a_failed_installation_leaves_the_following_lines_unplayed(tmp_path: Path) -> None:
    rubric = _replay(tmp_path, FakeReader(), Runner({"npm ci": 1}))
    states = {line.axis: line.state for line in rubric.lines}
    assert states[gr.AXIS_INSTALLATION] == gr.MISSED
    for axis in (*gr.PLAYED_AXES[1:], gr.AXIS_PAGES):
        assert states[axis] == gr.UNPLAYED, axis
    # An unplayed line counts as missed: it has a verdict.
    assert rubric.judged_count == len(gr.AXES)
    assert rubric.met_count == len(gr.JUDGED_AXES)


@WITH_GIT
def test_an_installation_without_a_command_does_not_block_the_following_ones(
    tmp_path: Path,
) -> None:
    """#1744: without an installation command, the rubric left everything else unplayed,
    pages included. An unplayed line already counts as missed: playing the following ones
    gains nothing for a deliverable that fails, and gives the deliverable that holds what it
    holds."""
    commands = _COMMANDS.replace("INSTALLATION: npm ci", "INSTALLATION: aucune")
    runner = Runner()
    rubric = _replay(tmp_path, FakeReader(commands=commands), runner)

    installation = rubric.line(gr.AXIS_INSTALLATION)
    assert installation is not None and installation.state == gr.MISSED
    assert "ne déclare aucune commande" in installation.detail
    played = [command for command, _ in runner.played]
    assert played[:5] == [
        "CI=1 npm run lint",
        "CI=1 npx prettier --check .",
        "CI=1 npm run typecheck",
        "CI=1 npm test",
        "CI=1 npm run build",
    ]
    assert re.fullmatch(r"export PORT=\d+; npm start", played[5])
    states = {line.axis: line.state for line in rubric.lines}
    assert gr.UNPLAYED not in states.values()
    assert rubric.met_count == len(gr.AXES) - 1


#: The solo agent's deliverable at trial `20261118-125220` (#1744), in small: Python without
#: dependencies, tests, and a `LISEZ-MOI.md` longer than what the items show of it, which
#: declares at its end that there is nothing to install and how to play the tests.
_LONG_README = (
    "# Les Sentiers du Vexin\n\n"
    + "Double-cliquez sur « Lancer l'application » : elle s'ouvre dans le navigateur.\n" * 60
    + "\n## Pour les techniciens\n\n"
    "- Python 3.10 ou plus récent, aucune bibliothèque à installer. "
    "Lancement : `python lancer.py`\n"
    "- Tests automatiques : `python -m unittest discover tests`\n"
)


class ReaderThatReads:
    """A reader that only answers from what it is shown, as the model is asked to: it names
    the test file and the `LISEZ-MOI.md`, then reads the commands in the prompt."""

    def __init__(self) -> None:
        self.nominations: list[str] = []
        self.reads: list[str] = []

    def draft(self, system: str, prompt: str) -> str:
        if system == gr.READINGS_SYSTEM:
            self.nominations.append(prompt)
            return "COMMANDES: tests/test_appli.py, LISEZ-MOI.md"
        self.reads.append(prompt)
        tests = "python -m unittest discover tests"
        none = "aucune bibliothèque à installer"
        return (
            f"INSTALLATION: aucune\nTESTS: {tests if tests in prompt else 'aucune'}\n"
            'SERVIR: py -3 lancer.py --port "$PORT" --sans-navigateur\nPAGES: /\n'
            f"UNNEEDED: {f'INSTALLATION={none} (LISEZ-MOI.md)' if none in prompt else 'aucune'}\n"
        )

    def judge(self, system: str, prompt: str) -> Opinion:
        return Opinion(affirmed=True, why="tenu")


@WITH_GIT
def test_a_deliverable_with_nothing_to_install_plays_its_tests_and_its_pages(
    tmp_path: Path,
) -> None:
    """#1744: 54 criteria out of 54, and 0/7 on the rubric. The `LISEZ-MOI.md` shown truncated
    hid the test command and "aucune bibliothèque à installer". The reader named it: it is
    read beyond its beginning. The deliverable says it has nothing to install: the line is
    met, and its tests and its pages are played."""
    assert len(_LONG_README) > gr.CHARS_PER_FILE
    repo = _repo(
        tmp_path / "seul",
        "feat: l'application du club",
        **{
            "LISEZ-MOI.md": _LONG_README,
            "lancer.py": "import argparse\n",
            "tests/test_appli.py": "import unittest\n",
        },
    )
    reader, runner = ReaderThatReads(), Runner()
    rubric = gr.replay(
        repo,
        tmp_path / "clone",
        choices=(),
        reader=reader,
        workstation=_workstation(runner),
        axes=(*gr.PLAYED_AXES, gr.AXIS_PAGES),
    )

    # The file shown in part says so, and the reader that names it receives it whole, once.
    (nomination,) = reader.nominations
    readme = nomination.split('<fichier chemin="LISEZ-MOI.md">')[1].split("</fichier>")[0]
    assert "tronqué" in readme and "Tests automatiques" not in readme
    (commands,) = reader.reads
    assert "Tests automatiques" in commands
    assert commands.count("# Les Sentiers du Vexin") == 1
    installation = rubric.line(gr.AXIS_INSTALLATION)
    assert installation is not None and installation.state == gr.MET
    assert "aucune bibliothèque à installer" in installation.detail
    assert "LISEZ-MOI.md" in installation.detail
    tests = rubric.line(gr.AXIS_TESTS)
    assert tests is not None and tests.state == gr.MET
    assert "CI=1 python -m unittest discover tests" in [command for command, _ in runner.played]
    assert rubric.line(gr.AXIS_PAGES).state == gr.MET
    # What the deliverable does not declare, it always misses: nothing is guessed for it.
    assert rubric.line(gr.AXIS_TYPES).state == gr.MISSED
    assert gr.UNPLAYED not in {line.state for line in rubric.lines}


def test_nothing_to_do_only_applies_to_preparing_the_deliverable() -> None:
    """A project may have nothing to install nor to build. It always has code to check:
    lint, formatting, types and tests are not excused that way."""
    commands = gr.commands_from(
        "INSTALLATION: aucune\nBUILD: npm run build\nTESTS: aucune\n"
        f"{gr.FIELD_UNNEEDED}: INSTALLATION=aucune dépendance (README), "
        "BUILD=se sert tel quel (README), TESTS=pas de tests (README), "
        "INSTALLATION=second\n"
    )
    assert set(commands.unneeded) == {gr.AXIS_INSTALLATION, gr.AXIS_BUILD}
    installation = commands.unneeded[gr.AXIS_INSTALLATION]
    assert (installation.says, installation.origin) == ("aucune dépendance", "README")
    assert commands.to_dict()["unneeded"]["installation"] == {
        "says": "aucune dépendance",
        "origin": "README",
    }
    assert gr.commands_from(f"{gr.FIELD_UNNEEDED}: aucune\n").unneeded == {}
    assert "rien à faire : Installation" in gr._commands_in_words(commands)
    assert f"{gr.FIELD_UNNEEDED}:" in gr.COMMANDS_SYSTEM


@WITH_GIT
def test_a_declared_command_wins_over_nothing_to_do(tmp_path: Path) -> None:
    """The declared build is played, and its failure leaves the pages unplayed, even if the
    reader also says there is nothing to build: the deliverable's command prevails."""
    commands = _COMMANDS + f"{gr.FIELD_UNNEEDED}: BUILD=rien à construire (README)\n"
    rubric = _replay(tmp_path, FakeReader(commands=commands), Runner({"npm run build": 2}))
    assert rubric.line(gr.AXIS_BUILD).state == gr.MISSED
    assert rubric.line(gr.AXIS_PAGES).state == gr.UNPLAYED


#: The Windows launcher of the solo deliverable of `20261118-125220` (#1746): it calls Python
#: through `py -3`, and through `python` failing that. Its `LISEZ-MOI.md` only says `python`.
_WINDOWS_LAUNCHER = (
    "@echo off\r\nwhere py >nul 2>nul\r\nif %errorlevel%==0 (\r\n  py -3 lancer.py %*\r\n"
    "  goto fin\r\n)\r\npython lancer.py %*\r\n:fin\r\n"
)


class WorkstationAwareReader:
    """A reader that only answers from what it is shown. At the first reading, it keeps the
    command of the `LISEZ-MOI.md`. When told that the workstation does not launch `python`, it
    keeps the way of calling Python that the project's launcher declares for Windows."""

    def __init__(self) -> None:
        self.reads: list[str] = []

    def draft(self, system: str, prompt: str) -> str:
        if system != gr.COMMANDS_SYSTEM:
            return "COMMANDES: aucun\nECARTEES: aucune\nPOURQUOI: aucun choix"
        self.reads.append(prompt)
        said_of_workstation = (
            prompt.split("<poste>")[1].split("</poste>")[0] if "<poste>" in prompt else ""
        )
        reread = "`python`" in said_of_workstation and "code 49" in said_of_workstation
        interpreter = "py -3" if reread and "py -3 lancer.py" in prompt else "python"
        return (
            f"INSTALLATION: aucune\nTESTS: {interpreter} -m unittest discover tests\n"
            f'SERVIR: {interpreter} lancer.py --port "$PORT"\nPAGES: /\n'
            "UNNEEDED: INSTALLATION=aucune bibliothèque à installer (LISEZ-MOI.md)\n"
        )

    def judge(self, system: str, prompt: str) -> Opinion:
        return Opinion(affirmed=True, why="tenu")


class Findings:
    """The findings on the programs, doubled: what the workstation answers about each — not
    probed outside the table —, and what it was asked."""

    def __init__(self, *answers: Programme) -> None:
        self.answers = {program.nom: program for program in answers}
        self.requests: list[tuple[str, ...]] = []

    def __call__(self, names: Sequence[str]) -> tuple[Programme, ...]:
        self.requests.append(tuple(names))
        return tuple(self.answers.get(name, Programme(name, NON_SONDE)) for name in names)


@WITH_GIT
def test_a_program_the_workstation_does_not_launch_plays_the_variant_the_project_declares(
    tmp_path: Path,
) -> None:
    """#1746: the reader had kept `python`, which the workstation does not launch (code 49,
    the Store alias), and Tests and Served pages were missed. The deliverable's Windows
    launcher calls Python through `py -3`, and through `py -3` its 27 tests passed. The bench
    tells the reader what the workstation answers about the programs called. The reader
    reads again, and the variant the project declares for this system is played."""
    repo = _repo(
        tmp_path / "seul",
        "feat: l'application du club",
        **{
            "LISEZ-MOI.md": "# Les Sentiers\n\n- Tests : `python -m unittest discover tests`\n",
            "Lancer l'application.bat": _WINDOWS_LAUNCHER,
            "lancer.py": "import argparse\n",
            "tests/test_appli.py": "import unittest\n",
        },
    )
    reader = WorkstationAwareReader()
    runner = Runner(
        {"python -m unittest discover tests": 49, 'python lancer.py --port "$PORT"': 49}
    )
    findings = Findings(
        Programme("python", PRESENT, None, code_version=49),
        Programme("py", PRESENT, "3.13.5", code_version=0),
    )
    workstation = replace(
        _workstation(runner), system="Windows 11 (10.0.26300, AMD64)", findings=findings
    )
    traces: list[tuple[str, str]] = []

    rubric = gr.replay(
        repo,
        tmp_path / "clone",
        choices=(),
        reader=reader,
        workstation=workstation,
        axes=(*gr.PLAYED_AXES, gr.AXIS_PAGES),
        trace=lambda label, detail: traces.append((label, detail)),
    )

    tests = rubric.line(gr.AXIS_TESTS)
    assert tests is not None and tests.state == gr.MET, tests
    assert tests.command == "py -3 -m unittest discover tests"
    pages = rubric.line(gr.AXIS_PAGES)
    assert pages is not None and pages.state == gr.MET, pages
    played = [command for command, _ in runner.played]
    assert not any("python" in command for command in played)
    # The workstation is only asked about what the kept commands call.
    assert findings.requests == [("python",)]
    first, reread = reader.reads
    assert "<poste>" not in first
    # The second reading receives what the workstation answers, and what the reader had kept
    # first.
    assert "`python`" in reread.split("<poste>")[1] and "code 49" in reread.split("</poste>")[0]
    assert "python -m unittest discover tests" in reread.split("<retenues>")[1]
    assert rubric.commands is not None
    report = rubric.commands.to_dict()
    assert any("code 49" in fact for fact in report["host"])
    assert "TESTS: python -m unittest discover tests" in report["first_reading"]
    labels = [label for label, _ in traces]
    assert labels.index("ce que le poste répond des programmes appelés") < labels.index(
        "commandes relues selon le poste"
    )


@WITH_GIT
@pytest.mark.parametrize(
    "answers",
    [
        pytest.param(
            (
                Programme("npm", PRESENT, "10.9.2", code_version=0),
                Programme("npx", PRESENT, None, code_version=0),
            ),
            id="chaque-programme-se-lance",
        ),
        pytest.param(
            (Programme("npm", NON_SONDE), Programme("npx", PRESENT, None, code_version=None)),
            id="ne-pas-savoir-n-est-pas-absent",
        ),
    ],
)
def test_a_workstation_that_reports_no_failure_makes_nothing_reread(
    tmp_path: Path, answers: tuple[Programme, ...]
) -> None:
    """Reading again costs a model call: nothing is read again as long as the workstation
    launches each program called. A program the workstation did not answer about, or whose
    `--version` did not hand back, is not a program that does not launch."""
    findings = Findings(*answers)
    reader, runner = FakeReader(), Runner()
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=("tests : Vitest",),
        reader=reader,
        workstation=replace(_workstation(runner), findings=findings),
    )
    assert findings.requests == [("npm", "npx")]
    assert len(reader.reads) == 1
    assert rubric.met_count == len(gr.AXES)
    assert rubric.commands is not None and rubric.commands.to_dict()["host"] == []


class ReaderThatFails(FakeReader):
    """A reader whose provider fails after the first reading of the commands."""

    def draft(self, system: str, prompt: str) -> str:
        if system == gr.COMMANDS_SYSTEM and self.reads:
            raise RuntimeError("fournisseur injoignable")
        return super().draft(system, prompt)


@WITH_GIT
def test_an_unreachable_second_reading_plays_the_commands_read_first(tmp_path: Path) -> None:
    """A program absent from the workstation makes the reader read again. If the second
    reading does not happen, the commands read first are played, and the transcript says so:
    the provider's failure takes nothing away from the deliverable."""
    findings = Findings(
        Programme("npm", ABSENT), Programme("npx", PRESENT, "10.9.2", code_version=0)
    )
    reader, runner = ReaderThatFails(), Runner()
    traces: list[tuple[str, str]] = []
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=("tests : Vitest",),
        reader=reader,
        workstation=replace(_workstation(runner), findings=findings),
        trace=lambda label, detail: traces.append((label, detail)),
    )
    assert len(reader.reads) == 1
    assert [command for command, _ in runner.played][0] == "CI=1 npm ci"
    second_reading = dict(traces)["commandes relues selon le poste"]
    assert "fournisseur injoignable" in second_reading and "lues d'abord" in second_reading
    assert "`npm` : absent" in dict(traces)["ce que le poste répond des programmes appelés"]
    assert rubric.commands is not None and rubric.commands.to_dict()["first_reading"] == ""


@WITH_GIT
def test_a_command_without_a_return_within_its_timeout_is_worth_no_verdict(
    tmp_path: Path,
) -> None:
    """#1681: cut at 300 s, the installation of the Maestro repository was a miss and left
    lint, types and tests unplayed; the whole suite, without a return, was missed too."""
    runner = Runner({"npm run lint": 1}, timed_out=("npm ci", "npm test"))
    rubric = _replay(tmp_path, FakeReader(), runner)

    installation = rubric.line(gr.AXIS_INSTALLATION)
    assert installation is not None and installation.state == gr.UNDECIDED
    assert "ne dit pas combien de temps" in installation.detail
    # The following lines are played anyway: a success is met, and a failure behind an
    # unfinished installation says nothing of the deliverable.
    assert [command for command, _ in runner.played][:6] == [
        "CI=1 npm ci",
        "CI=1 npm run lint",
        "CI=1 npx prettier --check .",
        "CI=1 npm run typecheck",
        "CI=1 npm test",
        "CI=1 npm run build",
    ]
    states = {line.axis: line.state for line in rubric.lines}
    assert states[gr.AXIS_LINT] == gr.UNDECIDED
    assert "installation" in rubric.line(gr.AXIS_LINT).detail
    assert states[gr.AXIS_FORMATTING] == states[gr.AXIS_TYPES] == states[gr.AXIS_BUILD] == gr.MET
    assert states[gr.AXIS_TESTS] == gr.UNDECIDED
    assert states[gr.AXIS_PAGES] == gr.MET
    # No duration is a verdict: neither a miss nor an unplayed line, and the score does not
    # count them.
    assert gr.MISSED not in states.values() and gr.UNPLAYED not in states.values()
    assert rubric.judged_count == rubric.met_count == len(gr.AXES) - 3


@WITH_GIT
def test_a_command_s_timeout_is_taken_from_the_deliverable(tmp_path: Path) -> None:
    """#1681: a command's timeout is the one the deliverable gives it (its CI, its
    instructions); with nothing declared, the bench gives it its own, and says so."""
    commands = _COMMANDS + (
        "DELAIS: INSTALLATION=1800 (ci.yml, timeout-minutes: 30 du job), "
        "TESTS=21600 (ci.yml, aucune limite posée : 360 min par défaut chez GitHub Actions), "
        "LINT=0 (rien), PAGES=60\n"
    )
    runner = Runner(timed_out=("npm test",))
    rubric = _replay(tmp_path, FakeReader(commands=commands), runner)

    assert runner.timeouts["npm ci"] == 1800
    assert runner.timeouts["npm test"] == 21600
    # A zero timeout is not one, and a field outside the played lines applies to nothing.
    assert runner.timeouts["npm run lint"] == gr.BENCH_TIMEOUT_S
    assert runner.timeouts["npm run typecheck"] == gr.BENCH_TIMEOUT_S
    tests = rubric.line(gr.AXIS_TESTS)
    assert tests is not None and tests.state == gr.UNDECIDED
    assert "21600 s" in tests.detail and "360 min par défaut chez GitHub Actions" in tests.detail
    assert rubric.line(gr.AXIS_INSTALLATION).state == gr.MET


#: What the Maestro repository declares of its suite (#1695): its verdict is given under Linux,
#: and nothing of what the reader keeps plays it there from the workstation.
_ELSEWHERE_LINUX = (
    "ELSEWHERE: TESTS=Linux (CLAUDE.md : le job pytest joue dans un conteneur Linux, "
    "l'OS du verdict), LINT=Linux (même source), PAGES=Linux, TESTS=macOS (second)\n"
)


@WITH_GIT
def test_a_failure_whose_verdict_the_deliverable_gives_elsewhere_does_not_decide(
    tmp_path: Path,
) -> None:
    """#1695: the Maestro suite, played natively under Windows, failed on four tests of the
    workstation, and the Tests line said "missed" when it was the workstation speaking. The
    deliverable declares that this verdict is given under Linux: a failure here says nothing
    of it, a success is met, and a line for which it declares nothing of the kind remains
    judged."""
    commands = _COMMANDS + _ELSEWHERE_LINUX
    runner = Runner({"npm test": 1, "npm run typecheck": 1})
    rubric = _replay(tmp_path, FakeReader(commands=commands), runner)

    tests = rubric.line(gr.AXIS_TESTS)
    assert tests is not None and tests.state == gr.UNDECIDED
    assert "code 1" in tests.detail
    assert "Linux" in tests.detail and "l'OS du verdict" in tests.detail
    assert "macOS" not in tests.detail  # the first of each line prevails
    # A success, for its part, is met: nothing contradicts it where the deliverable gives its
    # verdict.
    assert rubric.line(gr.AXIS_LINT).state == gr.MET
    # The deliverable says nothing of the kind about its typing: its failure on the
    # workstation remains a miss.
    assert rubric.line(gr.AXIS_TYPES).state == gr.MISSED
    assert rubric.judged_count == len(gr.AXES) - 1


@WITH_GIT
def test_without_a_verdict_declared_elsewhere_a_failure_on_the_workstation_remains_a_miss(
    tmp_path: Path,
) -> None:
    """The hosting of the CI is not a declaration (#1695): without `ELSEWHERE`, the line
    that fails on the workstation is missed — that is what the bench exists to see (p5
    review)."""
    rubric = _replay(tmp_path, FakeReader(), Runner({"npm test": 1}))
    assert rubric.line(gr.AXIS_TESTS).state == gr.MISSED


@WITH_GIT
def test_an_installation_failing_outside_its_verdict_lets_the_following_ones_play(
    tmp_path: Path,
) -> None:
    """An installation the deliverable only does under Linux, failed under Windows, blocks
    nothing: the following lines are played, a success is met, a failure does not decide."""
    commands = _COMMANDS + "ELSEWHERE: INSTALLATION=Linux (README : « sous Linux seulement »)\n"
    runner = Runner({"npm ci": 1, "npm run lint": 1})
    rubric = _replay(tmp_path, FakeReader(commands=commands), runner)

    states = {line.axis: line.state for line in rubric.lines}
    assert states[gr.AXIS_INSTALLATION] == gr.UNDECIDED
    assert "Linux" in rubric.line(gr.AXIS_INSTALLATION).detail
    assert len([command for command, _ in runner.played]) == len(gr.PLAYED_AXES) + 1
    assert states[gr.AXIS_LINT] == gr.UNDECIDED
    assert "installation" in rubric.line(gr.AXIS_LINT).detail
    assert states[gr.AXIS_FORMATTING] == states[gr.AXIS_TESTS] == states[gr.AXIS_BUILD] == gr.MET
    assert gr.MISSED not in states.values() and gr.UNPLAYED not in states.values()


@WITH_GIT
def test_the_command_that_plays_the_check_where_its_verdict_is_given_is_played(
    tmp_path: Path,
) -> None:
    """#1695: the reader is tasked with keeping the command the project gives to play a check
    where it gives its verdict (a script that launches its container), and with naming that
    verdict under its field when nothing plays it there; the bench plays what it keeps, as
    is."""
    commands = _COMMANDS.replace("TESTS: npm test", "TESTS: bash scripts/ci/pytest.sh")
    runner = Runner()
    reader = FakeReader(commands=commands)
    traces: list[tuple[str, str]] = []
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=("tests : pytest",),
        reader=reader,
        workstation=_workstation(runner),
        trace=lambda label, detail: traces.append((label, detail)),
    )

    assert "CI=1 bash scripts/ci/pytest.sh" in [command for command, _ in runner.played]
    assert rubric.line(gr.AXIS_TESTS).state == gr.MET
    assert f"{gr.FIELD_ELSEWHERE}:" in gr.COMMANDS_SYSTEM
    # Without a verdict given elsewhere, the transcript says so.
    read = dict(traces)["commandes lues dans le livrable"]
    assert "verdicts rendus ailleurs : aucun" in read


def test_the_verdict_given_elsewhere_is_read_in_its_field() -> None:
    commands = gr.commands_from(_COMMANDS + _ELSEWHERE_LINUX + "ELSEWHERE: BUILD=Linux\n")
    assert set(commands.elsewhere) == {gr.AXIS_TESTS, gr.AXIS_LINT}  # PAGES is not a command
    tests = commands.elsewhere[gr.AXIS_TESTS]
    assert tests.system == "Linux"
    assert tests.origin.startswith("CLAUDE.md : le job pytest joue dans un conteneur Linux")
    assert commands.elsewhere[gr.AXIS_LINT].origin == "même source"
    assert commands.to_dict()["elsewhere"]["tests"] == {
        "system": "Linux",
        "origin": tests.origin,
    }
    assert gr.commands_from(_COMMANDS + "ELSEWHERE: aucune\n").elsewhere == {}
    assert "Tests sous Linux" in gr._commands_in_words(commands)


@WITH_GIT
def test_a_line_the_person_excluded_is_not_applicable(tmp_path: Path) -> None:
    """#1681: "aucun formateur appliqué au dépôt", and the formatting line was missed on both
    sides. An excluded line is neither played nor judged: it counts neither for nor
    against."""
    commands = _COMMANDS.replace("FORMATAGE: `npx prettier --check .`", "FORMATAGE: aucune")
    reader = FakeReader(
        commands=commands,
        excluded=(
            "ECARTEES: FORMATAGE, CI, OUTILLAGE, VITESSE\n"
            "POURQUOI: « aucun formateur appliqué » écarte le formatage, « pas d'intégration "
            "continue » la CI."
        ),
    )
    runner = Runner()
    choices = ("formatage : aucun formateur appliqué au dépôt", "pas d'intégration continue")
    rubric = _replay(tmp_path, reader, runner, choices=choices)

    (request,) = reader.exclusions
    assert all(one in request for one in choices)
    formatting, ci = rubric.line(gr.AXIS_FORMATTING), rubric.line(gr.AXIS_CI)
    assert formatting is not None and formatting.state == gr.NOT_APPLICABLE
    assert "aucun formateur appliqué" in formatting.detail
    assert ci is not None and ci.state == gr.NOT_APPLICABLE
    assert not any("intégration continue écrite ?" in prompt for prompt in reader.judged)
    # The chosen tooling is not excluded: it is the choices themselves.
    assert rubric.line(gr.AXIS_TOOLING).state == gr.MET
    assert rubric.judged_count == rubric.met_count == len(gr.AXES) - 2


@WITH_GIT
def test_without_reading_the_choices_no_line_is_excluded(tmp_path: Path) -> None:
    """An answer outside the contract excludes nothing: each line is played, as before."""
    reader = FakeReader(excluded="Je pense que le formatage n'est pas demandé.")
    rubric = _replay(tmp_path, reader, Runner())
    assert gr.NOT_APPLICABLE not in {line.state for line in rubric.lines}
    assert rubric.met_count == len(gr.AXES)


@WITH_GIT
def test_the_commit_convention_is_judged_on_whole_messages(tmp_path: Path) -> None:
    """#1681: the repository requires `Refs #<iid>` in the message, and the judge only saw
    the subjects ("seul le sujet est fourni, donc on ne peut pas vérifier la mention")."""
    repo = _repo(tmp_path / "depot", "chore: socle")
    base = _git(repo, "rev-parse", "HEAD")
    _repo(
        repo,
        "fix(fil): une seule ponctuation\n\nLa cause est ponctuée une fois.\n\nRefs #1592",
        **{"a.py": "x = 1\n"},
    )
    long = "docs: un long corps\n\n" + "détail. " * 800 + "\n\nRefs #7"
    _repo(repo, long, **{"b.py": "y = 1\n"})
    _repo(repo, "Maestro : intégrer la tâche", **{"c.py": "z = 1\n"})
    reader = FakeReader()

    gr.replay(
        repo,
        tmp_path / "clone",
        choices=("messages de commit : Conventional Commits, avec Refs #<iid> ou Closes #<iid>",),
        reader=reader,
        workstation=_workstation(Runner()),
        axes=(gr.AXIS_COMMITS,),
        base=base,
    )

    (commits,) = [prompt for prompt in reader.judged if "<commits>" in prompt]
    assert commits.count("<commit>") == 3 and "chore: socle" not in commits
    assert "La cause est ponctuée une fois.\n\nRefs #1592" in commits
    assert "Maestro : intégrer la tâche" in commits
    # A message too long keeps its beginning and its end: the reference lives in the footer.
    assert "docs: un long corps" in commits and "Refs #7" in commits
    assert len(commits) < len(long) + 2000


@WITH_GIT
def test_a_failed_build_leaves_the_pages_unplayed(tmp_path: Path) -> None:
    rubric = _replay(tmp_path, FakeReader(), Runner({"npm run build": 2}))
    assert rubric.line(gr.AXIS_BUILD).state == gr.MISSED
    pages = rubric.line(gr.AXIS_PAGES)
    assert pages is not None and pages.state == gr.UNPLAYED and "build" in pages.detail


@WITH_GIT
def test_a_line_the_deliverable_does_not_declare_is_missed(tmp_path: Path) -> None:
    commands = _COMMANDS.replace("TYPES: npm run typecheck", "TYPES: aucune")
    rubric = _replay(tmp_path, FakeReader(commands=commands), Runner())
    types = rubric.line(gr.AXIS_TYPES)
    assert types is not None and types.state == gr.MISSED
    assert "ne déclare aucune commande" in types.detail


@WITH_GIT
def test_a_false_404_misses_the_pages_line(tmp_path: Path) -> None:
    """The defect of C3: an unknown record served with `200`."""
    rubric = _replay(tmp_path, FakeReader(), Runner(), statuses={"/recettes/inconnue": 200})
    pages = rubric.line(gr.AXIS_PAGES)
    assert pages is not None and pages.state == gr.MISSED
    assert "/recettes/inconnue (200 au lieu de 404)" in pages.detail


@WITH_GIT
def test_a_false_404_that_corrects_itself_afterwards_remains_a_false_404(tmp_path: Path) -> None:
    """Measured at the replay of C3 (2026-10-15): an unknown record returns `200` on the
    first visit, then `404` once cached. The person sees the first answer."""
    visits: dict[str, int] = {}

    def probe(url: str) -> int | None:
        path = "/" + url.split("/", 3)[3]
        visits[path] = visits.get(path, 0) + 1
        if path == "/recettes/inconnue":
            return 200 if visits[path] == 1 else 404
        return 404 if path == gr.BENCH_ABSENT_PAGE else 200

    clock = Clock()
    workstation = gr.BenchWorkstation(
        runner=Runner(server_s=0.5), probe=probe, clock=clock, sleep=clock.sleep
    )
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=(),
        reader=FakeReader(),
        workstation=workstation,
    )
    pages = rubric.line(gr.AXIS_PAGES)
    assert pages is not None and pages.state == gr.MISSED
    assert "/recettes/inconnue (200 au lieu de 404)" in pages.detail
    assert visits["/recettes/inconnue"] == 1


@WITH_GIT
def test_a_judge_that_abstains_counts_neither_for_nor_against(tmp_path: Path) -> None:
    verdicts = {
        gr.AXIS_CI: Opinion(affirmed=False, why="juge injoignable", readable=False),
        gr.AXIS_COMMITS: Opinion(affirmed=False, why="« Maestro : … » n'est pas la convention"),
    }
    rubric = _replay(tmp_path, FakeReader(verdicts=verdicts), Runner())
    assert rubric.line(gr.AXIS_CI).state == gr.UNJUDGED
    assert rubric.line(gr.AXIS_COMMITS).state == gr.MISSED
    assert rubric.judged_count == len(gr.AXES) - 1
    assert rubric.met_count == len(gr.AXES) - 2


@WITH_GIT
def test_without_choices_the_lines_that_depend_on_them_are_not_judged(tmp_path: Path) -> None:
    reader = FakeReader()
    rubric = _replay(tmp_path, reader, Runner(), choices=())
    assert reader.exclusions == []  # without choices, nothing is excluded
    assert rubric.line(gr.AXIS_COMMITS).state == gr.UNJUDGED
    assert rubric.line(gr.AXIS_TOOLING).state == gr.UNJUDGED
    assert rubric.line(gr.AXIS_CI).state == gr.MET


@WITH_GIT
def test_an_unreachable_reader_leaves_the_commands_unplayed(tmp_path: Path) -> None:
    runner = Runner()
    rubric = _replay(tmp_path, FakeReader(unreachable=True), runner)
    for axis in (*gr.PLAYED_AXES, gr.AXIS_PAGES):
        line = rubric.line(axis)
        assert line is not None and line.state == gr.UNPLAYED, axis
        assert "n'ont pas pu être lues" in line.detail
    assert runner.played == []


def test_a_deliverable_that_does_not_clone_misses_all_its_lines(tmp_path: Path) -> None:
    not_a_repo = tmp_path / "vide"
    not_a_repo.mkdir()
    runner = Runner()
    rubric = _replay(tmp_path, FakeReader(), runner, repo=not_a_repo)
    assert all(line.state == gr.MISSED for line in rubric.lines)
    assert "pas un dépôt" in rubric.lines[0].detail
    assert runner.played == []


@WITH_GIT
def test_a_clone_that_fails_on_a_repo_makes_the_rubric_unplayable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Measured at the replay of 2026-10-15: the workstation refused to create `git`
    (0xC0000142), and the solo agent's deliverable was counted 0/10. A failure of the
    workstation is not a defect."""

    def refuse(_repo: Path, _target: Path) -> None:
        raise OSError("`git clone` du projet refusé : code 3221225794")

    monkeypatch.setattr(gr, "clone", refuse)
    rubric = _replay(tmp_path, FakeReader(), Runner())
    assert all(line.state == gr.UNPLAYABLE for line in rubric.lines)
    assert rubric.judged_count == 0 and rubric.met_count == 0


@WITH_GIT
def test_the_rubric_only_plays_its_lines(tmp_path: Path) -> None:
    runner = Runner()
    rubric = gr.replay(
        _deliverable(tmp_path),
        tmp_path / "clone",
        choices=(),
        reader=FakeReader(),
        workstation=_workstation(runner),
        axes=(gr.AXIS_INSTALLATION, gr.AXIS_TESTS, gr.AXIS_CI),
    )
    assert [line.axis for line in rubric.lines] == [
        gr.AXIS_INSTALLATION,
        gr.AXIS_TESTS,
        gr.AXIS_CI,
    ]
    assert [command for command, _ in runner.played] == ["CI=1 npm ci", "CI=1 npm test"]


def _dual_stack_listener() -> socket.socket | None:
    """A server listening on `::` in dual stack, like `next start` — `None` without IPv6."""
    try:
        sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        sock.bind(("::", 0))
        sock.listen()
    except (OSError, AttributeError):
        return None
    return sock


def test_the_deliverable_is_not_served_on_a_port_an_ipv6_server_holds(tmp_path: Path) -> None:
    """Measured at the replay of C3 (2026-10-15): `next start` hit `EADDRINUSE :::4600`.

    The port had been judged free on 127.0.0.1, and the probe queried someone else's server.
    """
    server = _dual_stack_listener()
    if server is None:
        pytest.skip("le poste n'écoute pas en IPv6")
    with server:
        held = server.getsockname()[1]
        assert serve_port(held) != held


@pytest.mark.commandes_jouees
def test_the_command_that_serves_the_deliverable_reads_its_port_in_its_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`py -3 lancer.py --port "$PORT"` received `--port ''` (#1746), through the real bash.

    Measured at the replay `20261118-150451`: `lancer.py: error: argument --port: invalid int
    value: ''`. A prefix assignment (`PORT=4600 command`) only enters the command's
    environment, and `"$PORT"` is expanded before, empty. It is also finding 5 of #1513:
    `manage.py runserver "$PORT"` served on 8000, which the bench did not probe.
    """
    if execution.interprete() is None:  # pragma: no cover — workstation without bash
        pytest.skip("aucun bash sur ce poste")
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")  # what `run_command` would set
    workstation = gr.BenchWorkstation(probe=lambda url: None)
    command = """echo "argument=$PORT"; bash -c 'echo "environnement=$PORT"'"""
    _, output = serve(workstation, tmp_path, command=command, expected={"/": 200})
    read = re.search(r"argument=(\d+) environnement=(\d+)", output)
    assert read is not None, output
    assert read[1] == read[2] and int(read[1]) >= SERVE_PORT


def test_the_commands_are_read_in_their_fields() -> None:
    commands = gr.commands_from(
        "Voici :\nINSTALLATION: `npm ci`\nLINT: aucune.\nTYPES:   \nSERVIR: npm start\n"
        "PAGES: /, /a, b, /a\nABSENTES: aucune\nINSTALLATION: npm install\n"
    )
    assert commands.by_axis[gr.AXIS_INSTALLATION] == "npm ci"  # the first field prevails
    assert commands.by_axis[gr.AXIS_LINT] == ""
    assert commands.by_axis[gr.AXIS_TYPES] == "" and commands.by_axis[gr.AXIS_BUILD] == ""
    assert commands.serve == "npm start"
    assert commands.pages == ("/", "/a")
    assert commands.absent == ()
    too_many = gr.commands_from("PAGES: " + ", ".join(f"/p{n}" for n in range(20)))
    assert len(too_many.pages) == gr.PAGES_MAX


# =================================================================================================
# ⑤ What is compared
# =================================================================================================


def _trial(side: str, rank: int, **fields: Any) -> cmp.Trial:
    settings: dict[str, Any] = {"outcome": cmp.COMPLETED, "reason": "fait", "actions": ("message",)}
    settings.update(fields)
    return cmp.Trial(side=side, rank=rank, **settings)


def test_medians_and_spread_do_not_count_the_impediments() -> None:
    comparison = cmp.Comparison(
        "20261015-120000",
        cmp.load_goal("p5"),
        (
            _trial("maestro", 1, duration_s=3000.0, cost_usd=16.0, actions=("a",) * 20),
            _trial("seul", 1, duration_s=1500.0, cost_usd=8.0),
            _trial("maestro", 2, duration_s=4000.0, cost_usd=12.0, actions=("a",) * 14),
            _trial("seul", 2, outcome=cmp.IMPEDED, duration_s=10.0, cost_usd=0.1),
            _trial("maestro", 3, duration_s=3500.0, cost_usd=None, actions=("a",) * 16),
        ),
    )
    maestro = comparison.measures("maestro")
    solo = comparison.measures("seul")
    duration = maestro[cmp.QUANTITY_DURATION]
    assert duration is not None and duration.median == 3500.0
    assert (duration.minimum, duration.maximum) == (3000.0, 4000.0)
    assert duration.spread == pytest.approx(1000.0 / 3500.0)
    cost = maestro[cmp.QUANTITY_COST]
    assert cost is not None and cost.values == (16.0, 12.0)  # an unknown cost is not zero
    assert maestro[cmp.QUANTITY_ACTIONS].median == 16
    # The solo agent's impediment enters no median.
    alone = solo[cmp.QUANTITY_DURATION]
    assert alone is not None and alone.values == (1500.0,) and alone.spread is None
    assert solo[cmp.QUANTITY_LINES_MET] is None  # no rubric: nothing measured
    ratios = comparison.to_dict()["rapports"]
    assert ratios[cmp.QUANTITY_DURATION] == pytest.approx(3500.0 / 1500.0, abs=1e-4)
    assert ratios[cmp.QUANTITY_COST] == pytest.approx(14.0 / 8.0)
    assert comparison.to_dict()["cotes"]["seul"]["comptes"] == 1


def test_the_report_puts_both_sides_side_by_side(tmp_path: Path) -> None:
    rubric = gr.Rubric(
        repo="d",
        copy="c",
        lines=(
            gr.RubricLine(gr.AXIS_INSTALLATION, gr.MET, "code 0", command="npm ci"),
            gr.RubricLine(gr.AXIS_FORMATTING, gr.MISSED, "50 fichiers | hors format"),
        ),
    )
    comparison = cmp.Comparison(
        "20261015-120000",
        cmp.load_goal("p5"),
        (
            _trial(
                "maestro",
                1,
                duration_s=3864.0,
                cost_usd=15.97,
                cost_entries={"orchestration": 0.88, "fil": 1.55},
                rubric=rubric,
            ),
            _trial("seul", 1, duration_s=1557.0, cost_usd=8.02, rubric=rubric),
        ),
    )
    folder = cmp.write(comparison, root=tmp_path / "rapports")
    assert folder == tmp_path / "rapports" / "20261015-120000"
    text = (folder / cmp.MARKDOWN_FILE).read_text(encoding="utf-8")
    assert "| | maestro | seul | maestro / seul |" in text
    assert "| Durée | 64 min 24 s | 25 min 57 s | 2.48 |" in text
    assert "| Coût | 15.97 $ | 8.02 $ | 1.99 |" in text
    assert "| Installation | 1/1 | 1/1 |" in text
    assert "| Formatage | 0/1 | 0/1 |" in text
    assert "| Lint | non jugée | non jugée |" in text
    # A vertical bar in a detail does not break the table.
    assert "50 fichiers \\| hors format" in text
    assert "15.97 $ (—), dont orchestration 0.88 $, fil 1.55 $" in text
    data = json.loads((folder / cmp.JSON_FILE).read_text(encoding="utf-8"))
    assert data["objectif"]["nom"] == "p5"
    assert data["cotes"]["maestro"]["grille"]["installation"] == {"tenues": 1, "jugees": 1}
    assert data["passages"][0]["grille"]["lignes"][1]["etat"] == gr.MISSED


# =================================================================================================
# ⑥ The command
# =================================================================================================


def _engine_that_commits(root: Path) -> None:
    _repo(root, "feat: application", **{"package.json": "{}\n"})


def _deliver_solo(workbench: Path) -> None:
    _repo(workbench, "feat: application", **{"package.json": "{}\n"})


def _main(
    tmp_path: Path,
    *arguments: str,
    chat: FakeChat | None = None,
    provider: FakeProvider | None = None,
    reader: FakeReader | None = None,
    coverage_judge: Any = None,
    clock: Clock | None = None,
) -> tuple[int, str, str, Path]:
    clock = clock or Clock()
    chat = chat or FakeChat(
        tmp_path / "Maestro" / "recettes", clock=clock, engine=_engine_that_commits
    )
    out, err = io.StringIO(), io.StringIO()
    reports = tmp_path / "rapports"
    code = cmp.main(
        list(arguments),
        client=cmp.CountingClient(chat),
        provider=provider or FakeProvider(deliver=_deliver_solo),
        model="claude-opus-5-5",
        reader=reader or FakeReader(),
        coverage_judge=coverage_judge,
        restart=lambda: "API rallumée (banc)",
        workshop=Workshop(tmp_path / "atelier" / "20261015-120000"),
        workstation=_workstation(Runner()),
        reports_root=reports,
        clock=clock,
        sleep=clock.sleep,
        out=out,
        err=err,
    )
    return code, out.getvalue(), err.getvalue(), reports


@WITH_GIT
def test_the_bench_announces_its_cost_alternates_the_sides_and_writes_its_report(
    tmp_path: Path,
) -> None:
    code, out, err, reports = _main(tmp_path, "--passages", "2")

    assert code == cmp.CODE_WRITTEN, err
    first = out.splitlines()[1]
    assert "~16 $ par passage côté maestro et ~8 $ par passage côté seul" in first
    assert "soit ~48 $ pour 2 passage(s)" in first
    order = re.findall(r"^— (\w+) · passage (\d)/2$", out, re.MULTILINE)
    assert order == [("maestro", "1"), ("seul", "1"), ("maestro", "2"), ("seul", "2")]
    data = json.loads((reports / "20261015-120000" / cmp.JSON_FILE).read_text("utf-8"))
    assert [(p["cote"], p["rang"]) for p in data["passages"]] == [
        ("maestro", 1),
        ("seul", 1),
        ("maestro", 2),
        ("seul", 2),
    ]
    # Each deliverable was replayed on a clean clone, on both sides.
    for trial in data["passages"]:
        assert trial["grille"]["tenues"] == len(gr.AXES)
        assert trial["grille"]["copie"].endswith(f"{trial['cote']}-{trial['rang']}-clone")
    assert data["cotes"]["seul"]["mesures"]["gestes"]["mediane"] == 1


@WITH_GIT
def test_what_is_measured_survives_a_bench_killed_on_the_way(tmp_path: Path) -> None:
    """The solo agent has no safeguard: if it kills the bench, Maestro's trial stays
    written."""

    class Killer(FakeProvider):
        async def run_agent(self, prompt: str, **settings: Any) -> str:
            raise SystemExit("taskkill //IM python.exe //F")

    with pytest.raises(SystemExit):
        _main(tmp_path, provider=Killer())
    data = json.loads(
        (tmp_path / "rapports" / "20261015-120000" / cmp.JSON_FILE).read_text("utf-8")
    )
    assert [(p["cote"], p["issue"]) for p in data["passages"]] == [("maestro", cmp.COMPLETED)]


def test_the_bench_refuses_the_maestro_side_without_an_api(tmp_path: Path) -> None:
    class Silent(FakeChat):
        def request(self, method: str, path: str, **settings: Any) -> Response:
            if path == "/api/sante":
                raise APIError("injoignable", path=path)
            return super().request(method, path, **settings)

    code, _, err, reports = _main(tmp_path, chat=Silent(tmp_path / "x", clock=Clock()))
    assert code == cmp.CODE_API_SILENT
    assert "start.sh" in err
    assert not reports.exists()


@WITH_GIT
def test_the_solo_agent_is_played_without_an_api(tmp_path: Path) -> None:
    class Silent(FakeChat):
        def request(self, method: str, path: str, **settings: Any) -> Response:
            raise AssertionError(f"l'agent seul n'appelle aucune API : {path}")

    code, out, err, _ = _main(
        tmp_path, "--cote", "seul", chat=Silent(tmp_path / "x", clock=Clock())
    )
    assert code == cmp.CODE_WRITTEN, err
    assert "~8 $ par passage côté seul, soit ~8 $" in out


def test_all_trials_impeded_are_an_abstention(tmp_path: Path) -> None:
    provider = FakeProvider(raises=LimiteUsageAtteinte("limite atteinte"))
    code, _, _, reports = _main(tmp_path, "--cote", "seul", provider=provider)
    assert code == cmp.CODE_NO_TRIAL
    data = json.loads((reports / "20261015-120000" / cmp.JSON_FILE).read_text("utf-8"))
    (trial,) = data["passages"]
    assert trial["issue"] == cmp.IMPEDED and trial["grille"] is None


@WITH_GIT
def test_replay_puts_existing_deliverables_side_by_side(tmp_path: Path) -> None:
    c2 = _repo(tmp_path / "p5-bilan", "Maestro : socle-projet", **{"package.json": "{}\n"})
    c3 = _repo(tmp_path / "p5-seule", "feat: socle", **{"package.json": "{}\n"})

    class Silent(FakeChat):
        def request(self, method: str, path: str, **settings: Any) -> Response:
            raise AssertionError(f"le rejeu n'appelle aucune API : {path}")

    code, _, err, reports = _main(
        tmp_path,
        "--rejouer",
        f"maestro={c2}",
        "--rejouer",
        f"seul={c3}",
        "--axes",
        "installation,commits",
        chat=Silent(tmp_path / "x", clock=Clock()),
    )
    assert code == cmp.CODE_WRITTEN, err
    folder = reports / "20261015-120000"
    data = json.loads((folder / cmp.JSON_FILE).read_text("utf-8"))
    assert data["rejeu"] is True
    assert [(p["cote"], p["livrable"]) for p in data["passages"]] == [
        ("maestro", str(c2)),
        ("seul", str(c3)),
    ]
    assert [line["axe"] for line in data["passages"][0]["grille"]["lignes"]] == [
        "installation",
        "commits",
    ]
    text = (folder / cmp.MARKDOWN_FILE).read_text("utf-8")
    assert "livrables rejoués seulement" in text


@WITH_GIT
def test_excluded_lines_are_read_once_for_both_sides(tmp_path: Path) -> None:
    """The lines the person excludes depend on their choices, not on the deliverable: a
    single reading holds for both sides, and the report does not count them in what is
    met."""
    maestro = _repo(tmp_path / "maestro", "feat: socle", **{"package.json": "{}\n"})
    chain = _repo(tmp_path / "chaine", "feat: socle", **{"package.json": "{}\n"})
    reader = FakeReader(
        excluded="ECARTEES: FORMATAGE\nPOURQUOI: la personne n'applique aucun formateur."
    )
    code, out, err, reports = _main(
        tmp_path,
        "--rejouer",
        f"maestro={maestro}",
        "--rejouer",
        f"chaine={chain}",
        reader=reader,
    )
    assert code == cmp.CODE_WRITTEN, err
    assert len(reader.exclusions) == 1
    assert "lignes écartées par la personne" in out
    folder = reports / "20261015-120000"
    data = json.loads((folder / cmp.JSON_FILE).read_text("utf-8"))
    for trial in data["passages"]:
        states = {line["axe"]: line["etat"] for line in trial["grille"]["lignes"]}
        assert states[gr.AXIS_FORMATTING] == gr.NOT_APPLICABLE
        assert trial["grille"]["jugees"] == trial["grille"]["tenues"] == len(gr.AXES) - 1
    text = (folder / cmp.MARKDOWN_FILE).read_text("utf-8")
    assert f"| Lignes tenues (sur {len(gr.AXES) - 1}) |" in text
    assert "| Formatage | sans objet | sans objet |" in text


@WITH_GIT
def test_replay_judges_each_side_from_its_base(tmp_path: Path) -> None:
    """The two deliverables of a ticket (#1522): each starts from its own base (docs/51
    § 3.1)."""
    chain, base = _repo_with_long_history(tmp_path / "chaine")
    maestro = _repo(tmp_path / "maestro", "Maestro : socle", **{"README.md": "# m\n"})

    code, out, err, reports = _main(
        tmp_path,
        "--rejouer",
        f"maestro={maestro}",
        "--rejouer",
        f"chaine={chain}",
        f"--base=chaine={base[:10]}",
        "--axes",
        "commits",
    )
    assert code == cmp.CODE_WRITTEN, err
    assert f"chaine · livrable {chain} depuis {base[:10]}" in out
    folder = reports / "20261015-120000"
    data = json.loads((folder / cmp.JSON_FILE).read_text("utf-8"))
    bases = {p["cote"]: p["grille"]["base"] for p in data["passages"]}
    assert bases == {"maestro": "", "chaine": base}
    text = (folder / cmp.MARKDOWN_FILE).read_text("utf-8")
    assert f"depuis la base `{base[:12]}`" in text


@pytest.mark.parametrize(
    "arguments, reason",
    [
        (["--passages", "0"], "≥ 1"),
        (["--passages"], "attend une valeur"),
        (["--cote", "les-deux"], "--cote attend"),
        (["--delai=-3"], "> 0"),
        (["--jour", "0"], "--jour doit être > 0"),
        (["--axes", "vitesse"], "--axes"),
        (["--rejouer", "c2"], "<côté>=<dépôt>"),
        (["--rejouer", "chaine=d", "--base", "de9564ce"], "<côté>=<commit>"),
        (["--rejouer", "chaine=d", "--base", "seul=de9564ce"], "aucun --rejouer pour seul"),
        (["--objectif", "inexistant"], "objectif inconnu"),
        (["--verbeux"], "argument inconnu"),
    ],
)
def test_a_wrong_usage_is_refused_with_its_reason(
    tmp_path: Path, arguments: list[str], reason: str
) -> None:
    code, _, err, _ = _main(tmp_path, *arguments)
    assert code == cmp.CODE_USAGE
    assert reason in err


def test_list_names_the_goals(tmp_path: Path) -> None:
    code, out, _, _ = _main(tmp_path, "--liste")
    assert code == cmp.CODE_WRITTEN
    assert out.splitlines() == [
        "club  L'application du club de randonnée (projet long)",
        "club-season  L'application du club de randonnée, toute la saison (terrain du go/no-go)",
        "p5  Livre de recettes Next.js (p5)",
    ]


# =================================================================================================
# ⑦ The long project, resumed the next day (#1513)
# =================================================================================================

#: The tooling choices of p5: a person who does not code names none of them.
_P5_CHOICES = ("TypeScript", "Next.js", "npm", "Vitest", "ESLint", "Prettier", "GitHub")


def test_the_long_project_is_told_without_technical_choice_with_its_criteria_and_sheet() -> None:
    goal = cmp.load_goal("club")
    assert goal.choices == ()
    assert not [word for word in _P5_CHOICES if word in goal.message]
    assert "Construisez l'application entière." in goal.message
    assert len(goal.criteria) == 20 and len(set(goal.criteria)) == 20
    assert goal.answers and goal.converse
    # One day of active work, then the night; the timeout covers the whole trial.
    assert goal.day_s == 1800 and goal.timeout_s == 21600
    # Nobody asked for a versioned repository, nor for choices checked against the
    # deliverable.
    assert goal.versioning is False
    assert not {gr.AXIS_CI, gr.AXIS_COMMITS, gr.AXIS_TOOLING} & set(goal.axes)
    assert set(goal.estimated_cost_usd) == {cmp.SIDE_MAESTRO, cmp.SIDE_SOLO}


def test_the_go_no_go_ground_is_club_enlarged_never_a_shortened_day() -> None:
    """The go/no-go ground (#1736): `club`, which a session completed in one go, enlarged.

    Told by the same treasurer, without any technical choice, with its acceptance criteria
    and its sheet. The project grows, the day never shrinks: a shorter day would make any
    project exceed a session.
    """
    club = cmp.load_goal("club")
    ground = cmp.load_goal("club-season")
    assert ground.choices == ()
    assert not [word for word in _P5_CHOICES if word in ground.message]
    assert "Les Sentiers du Vexin" in ground.message
    assert "Construisez l'application entière." in ground.message
    assert len(ground.criteria) == 54 and len(set(ground.criteria)) == 54
    assert len(ground.criteria) >= 2.5 * len(club.criteria)
    assert len(ground.message) >= 2.5 * len(club.message)
    assert ground.answers and ground.converse
    assert ground.day_s == club.day_s and ground.timeout_s == club.timeout_s
    assert ground.versioning is False and ground.axes == club.axes
    assert set(ground.estimated_cost_usd) == {cmp.SIDE_MAESTRO, cmp.SIDE_SOLO}


def test_the_person_answers_any_question_with_their_sheet() -> None:
    """The whole sheet, on both sides — never the line that would seem to answer (#746)."""
    goal = cmp.load_goal("club")
    sheet = goal.person_answer
    for answer in goal.answers:
        assert answer in sheet
    assert goal.answer({"cle": "pile"}) == (sheet, True)
    assert goal.answer_agent({"question": "Quelle base de données ?"}) == sheet
    # p5 has no sheet: the person does not follow the conversation there.
    assert cmp.load_goal("p5").converse is False


@pytest.mark.parametrize(
    "data, reason",
    [
        ({"message": "ok", "criteres": "tout"}, "criteres"),
        ({"message": "ok", "reponses": ["", "oui"]}, "reponses"),
        ({"message": "ok", "jour_s": 0}, "jour_s"),
        ({"message": "ok", "delai_s": True}, "delai_s"),
    ],
)
def test_a_malformed_long_project_is_refused(data: dict[str, Any], reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        cmp.goal_from("x", data)


# --- Maestro side: the night, and the agents' questions --------------------------------------


class LongChat(FakeChat):
    """The chat, with a run that lasts more than a day: it runs, shuts down, resumes,
    completes.

    An agent of the run asks the person a question. `other_runs` are runs of other projects
    in flight on the stack, which the shutdown would settle too.
    """

    def __init__(self, elsewhere: Path, *, clock: Clock, other_runs: tuple[str, ...] = ()) -> None:
        super().__init__(elsewhere, clock=clock)
        self.step_s = 600.0
        self.shut_down = False
        self.resumed = False
        self.other_runs = other_runs
        self.shutdowns = 0
        self.answers_to_agents: list[str] = []

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, str] | None = None,
        timeout_s: float | None = None,
    ) -> Response:
        if path == "/api/executions":
            in_flight = [] if self.shut_down and not self.resumed else [{"run_id": "run-1"}]
            in_flight += [{"run_id": other} for other in self.other_runs]
            return Response(200, [{**r, "statut": EXECUTION_EN_COURS} for r in in_flight])
        if path == "/api/extinction":
            self.shutdowns += 1
            self.shut_down = True
            return Response(200, {"runs": [{"run_id": "run-1"}]})
        if path == "/api/executions/run-1/reprendre":
            assert self.shut_down, "« Reprendre » ne vient qu'après l'extinction"
            self.resumed = True
            return Response(200, {"run_id": "run-1", "statut": EXECUTION_EN_COURS})
        if path == "/api/questions":
            answered = bool(self.answers_to_agents)
            question = {
                "question_id": "q-1",
                "run_id": "run-1",
                "tache_id": "adherents",
                "agent": "dev",
                "question": "Le tarif famille couvre-t-il les enfants ?",
                "statut": "repondue" if answered else "en_attente",
            }
            return Response(200, [question])
        if path == "/api/questions/q-1/reponse":
            self.answers_to_agents.append(str((body or {}).get("reponse")))
            return Response(200, {})
        return super().request(method, path, body=body, params=params, timeout_s=timeout_s)

    def _run(self) -> dict[str, Any]:
        if self.resumed:
            self._clock.now += 300.0
            if not self._chat:
                self._chat.append({"auteur": "orchestrateur", "run_id": "run-1", "contenu": "fini"})
            return {"statut": EXECUTION_TERMINEE, "cout_usd": 30.0, "nb_taches": 6}
        if self.shut_down:
            return {"statut": EXECUTION_ECHEC, "cause": "extinction", "cout_usd": 8.0}
        self._clock.now += self.step_s
        return {"statut": EXECUTION_EN_COURS, "cout_usd": 8.0}


def _long_maestro(
    tmp_path: Path,
    *,
    other_runs: tuple[str, ...] = (),
    restart: Callable[[], str] | None = None,
    day_s: float = 1800.0,
    timeout_s: float = 21600.0,
) -> tuple[cmp.Trial, LongChat, cmp.Goal, list[str]]:
    clock = Clock()
    chat = LongChat(tmp_path / "Maestro" / "club", clock=clock, other_runs=other_runs)
    restarts: list[str] = []

    def turn_back_on() -> str:
        restarts.append("rallumée")
        clock.now += 45.0  # what the night takes from the bench: cut, turn back on
        return "API coupée puis rallumée"

    goal = replace(cmp.load_goal("club"), day_s=day_s)
    trial = cmp.play_maestro(
        goal,
        rank=1,
        client=cmp.CountingClient(chat),
        workshop=Workshop(tmp_path / "atelier"),
        judge=ModelJudge(),
        journal=Journal(),
        timeout_s=timeout_s,
        clock=clock,
        sleep=clock.sleep,
        restart=restart or turn_back_on,
    )
    return trial, chat, goal, restarts


def test_maestro_spends_the_night_shut_down_then_resumes_its_run(tmp_path: Path) -> None:
    trial, chat, _, restarts = _long_maestro(tmp_path)

    assert trial.outcome == cmp.COMPLETED, trial.reason
    # In the evening: Maestro shut down as when one closes it, once; the next day, turned
    # back on.
    assert chat.shutdowns == 1 and restarts == ["rallumée"]
    assert chat.resumed
    assert "éteint" in trial.night and "le même run a continué" in trial.night
    # The resume is an action of the person, the only one of the night; shutting down is
    # not one.
    assert trial.actions is not None and trial.actions.count(cmp.ACTION_RESUME) == 1
    # The night does not enter the active duration.
    assert trial.night_s == pytest.approx(45.0)
    labels = [step.label for step in trial.steps]
    assert labels.index("fin du jour") < labels.index("le soir : Maestro éteint")
    assert labels.index("le lendemain : run repris") < labels.index("run soldé")


def test_maestro_has_the_person_answer_the_agents_questions(tmp_path: Path) -> None:
    trial, chat, goal, _ = _long_maestro(tmp_path)
    # One question, one answer — their sheet —, and once answered, it does not come back.
    assert chat.answers_to_agents == [goal.person_answer]
    assert trial.actions is not None and trial.actions.count(cmp.ACTION_ANSWER) == 1
    assert any(s.label.startswith("question d'un agent") for s in trial.steps)


def test_a_day_longer_than_the_trial_spends_no_night(tmp_path: Path) -> None:
    trial, chat, _, restarts = _long_maestro(tmp_path, day_s=100_000.0, timeout_s=3000.0)
    assert chat.shutdowns == 0 and not restarts
    assert trial.night == "" and trial.night_s is None
    assert trial.outcome == cmp.NOT_COMPLETED


def test_other_runs_in_flight_skip_the_night(tmp_path: Path) -> None:
    """The shutdown would settle them too: the bench does not shut Maestro down under them."""
    trial, chat, _, restarts = _long_maestro(tmp_path, other_runs=("run-autre",))
    assert chat.shutdowns == 0 and not restarts
    assert "run-autre" in trial.night and "n'a pas été éteint" in trial.night


def test_maestro_that_does_not_turn_back_on_makes_the_trial_impeded(tmp_path: Path) -> None:
    def refuse() -> str:
        raise OSError("le port :8013 ne se libère pas")

    trial, chat, _, _ = _long_maestro(tmp_path, restart=refuse)
    assert chat.shutdowns == 1
    assert trial.outcome == cmp.IMPEDED and not trial.counts
    assert "rallumer Maestro" in trial.reason
    assert trial.night.startswith("manquée")


# --- Solo agent side: the conversation, and the night ------------------------------------------


class ScriptedSession(FakeProvider):
    """The adapter, which plays a sequence of sessions: each sleeps, then returns a text.

    Each ending carries a marker that the fake reader reads (`EndingReader`): it is the
    double of the model's judgement, not a lexicon of the bench.
    """

    def __init__(
        self, script: list[tuple[float, str]], *, deliver: Callable[[Path], None] | None = None
    ) -> None:
        super().__init__(cost_usd=7.5, deliver=deliver)
        self._script = list(script)

    async def run_agent(self, prompt: str, **settings: Any) -> str:
        self.calls.append({"prompt": prompt, **settings})
        report_usage(StepUsage(calls=1, output_tokens=100, cost_usd=7.5))
        sleeps, text = self._script.pop(0)
        if sleeps:
            await asyncio.sleep(sleeps)
        if self._deliver is not None:
            self._deliver(Path(settings["workspace"]))
        return text


class EndingReader(FakeReader):
    """The model that reads an ending for the person — it reads the marker the session put.

    Its reading costs, and that cost must not enter the solo agent's.
    """

    def __init__(self, *, slow_s: float = 0.0) -> None:
        super().__init__()
        self._slow_s = slow_s

    def judge(self, system: str, prompt: str) -> Opinion:
        report_usage(StepUsage(calls=1, output_tokens=10, cost_usd=100.0))
        if self._slow_s:
            time.sleep(self._slow_s)
        if system == cmp.SYSTEM_WAITS:
            return Opinion(affirmed="[QUESTION]" in prompt, why="lu")
        if system == cmp.SYSTEM_DONE:
            return Opinion(affirmed="[FINI]" in prompt, why="lu")
        return super().judge(system, prompt)


def _long_solo(
    tmp_path: Path, script: list[tuple[float, str]], *, day_s: float, reader: EndingReader
) -> tuple[cmp.Trial, ScriptedSession, cmp.Goal]:
    provider = ScriptedSession(script)
    goal = replace(cmp.load_goal("club"), day_s=day_s)
    trial = cmp.play_solo(
        goal,
        rank=1,
        workshop=Workshop(tmp_path / "atelier"),
        provider=provider,
        model="claude-opus-5-5",
        journal=Journal(),
        timeout_s=30.0,
        reader=reader,
    )
    return trial, provider, goal


def test_the_solo_session_is_closed_in_the_evening_then_reopened_the_next_day(
    tmp_path: Path,
) -> None:
    trial, provider, goal = _long_solo(
        tmp_path,
        [
            (10.0, "jamais rendu : la nuit tombe avant"),
            (0.0, "Les adhérents sont faits. [QUESTION] Le tarif famille couvre-t-il qui ?"),
            (0.0, "Il reste les comptes et le covoiturage."),
            (0.0, "[FINI] Tout est livré."),
        ],
        day_s=0.3,
        reader=EndingReader(),
    )

    assert trial.outcome == cmp.COMPLETED, trial.reason
    # A single conversation, reopened from one session to the next — never a new one.
    sessions = {id(call["session"]) for call in provider.calls}
    assert len(sessions) == 1 and isinstance(provider.calls[0]["session"], SessionAgent)
    # What the person said: their message, "Continue." the next day, their sheet to the
    # question, "Continue." to a session stopped on the way — never technical help.
    assert [call["prompt"] for call in provider.calls] == [
        goal.message,
        cmp.NUDGE,
        goal.person_answer,
        cmp.NUDGE,
    ]
    assert trial.actions == (
        cmp.ACTION_MESSAGE,
        cmp.ACTION_RESUME,
        cmp.ACTION_ANSWER,
        cmp.ACTION_NUDGE,
    )
    assert [(s.day, s.ending, s.reading) for s in trial.sessions] == [
        (1, cmp.ENDING_NIGHT, ""),
        (2, cmp.ENDING_RETURNED, cmp.READING_QUESTION),
        (2, cmp.ENDING_RETURNED, cmp.READING_UNDER_WAY),
        (2, cmp.ENDING_RETURNED, cmp.READING_DONE),
    ]
    assert "en plein travail" in trial.night
    # The first session was cut: the project was not completed in one go.
    assert trial.in_one_go is False
    # The solo agent's cost is that of its sessions; the reading is the bench's expense.
    assert trial.cost_usd == pytest.approx(4 * 7.5)


class SessionPricedAtResult(ScriptedSession):
    """The adapter as it prices: the tokens of a turn without a price, the price at the
    result.

    A turn reports its tokens as soon as it passes, without a cost; the result, if it comes,
    carries the session's price and covers its turns (`claude._CompteurTours`). A session cut
    before its result therefore keeps its tokens without a price (#1280).
    """

    TOKENS_PER_SESSION = 1000

    async def run_agent(self, prompt: str, **settings: Any) -> str:
        self.calls.append({"prompt": prompt, **settings})
        report_usage(StepUsage(output_tokens=self.TOKENS_PER_SESSION))
        sleeps, text = self._script.pop(0)
        if sleeps:
            await asyncio.sleep(sleeps)
        report_usage(StepUsage(calls=1, cost_usd=2.0, unpriced_tokens=-self.TOKENS_PER_SESSION))
        return text


def test_a_session_closed_in_the_evening_leaves_a_floor_cost(tmp_path: Path) -> None:
    """The bench does not invent the price of the first day: it says the cost is a floor."""
    provider = SessionPricedAtResult(
        [(10.0, "jamais rendu : la nuit tombe avant"), (0.0, "[FINI] Tout est livré.")]
    )
    trial = cmp.play_solo(
        replace(cmp.load_goal("club-season"), day_s=0.3),
        rank=1,
        workshop=Workshop(tmp_path / "atelier"),
        provider=provider,
        model="claude-opus-5-5",
        journal=Journal(),
        timeout_s=30.0,
        reader=EndingReader(),
    )

    # Only the next day returned its result, hence its price; the day before stays unpriced.
    assert trial.cost_usd == pytest.approx(2.0)
    assert trial.unpriced_tokens == SessionPricedAtResult.TOKENS_PER_SESSION
    assert trial.floor_cost
    assert trial.to_dict()["unpriced_tokens"] == SessionPricedAtResult.TOKENS_PER_SESSION
    text = cmp.to_markdown(cmp.Comparison("20261118-120000", cmp.load_goal("club"), (trial,)))
    assert "| Coût | ≥ 2.00 $ |" in text
    assert "- **coût** : ≥ 2.00 $ (rapporté par l'adaptateur) — un plancher : 1000 tokens" in text
    assert "Un coût précédé de « ≥ » est un plancher" in text
    # A session that returns its result covers its tokens: its cost is not a floor.
    whole = _trial(cmp.SIDE_SOLO, 1, cost_usd=2.0)
    assert not whole.floor_cost
    assert "≥" not in cmp.to_markdown(
        cmp.Comparison("20261118-120000", cmp.load_goal("club"), (whole,))
    )


def test_a_session_that_hands_back_in_the_evening_gets_its_answer_the_next_day(
    tmp_path: Path,
) -> None:
    trial, provider, goal = _long_solo(
        tmp_path,
        [(0.0, "[QUESTION] Quelles couleurs ?"), (0.0, "[FINI] Livré.")],
        day_s=0.1,
        reader=EndingReader(slow_s=0.2),
    )
    assert trial.outcome == cmp.COMPLETED
    assert [call["prompt"] for call in provider.calls] == [
        goal.message,
        goal.person_answer,
    ]
    assert trial.actions == (cmp.ACTION_MESSAGE, cmp.ACTION_RESUME)
    assert "après avoir rendu la main" in trial.night


def test_a_session_that_finishes_within_the_day_spends_no_night(tmp_path: Path) -> None:
    trial, provider, _ = _long_solo(
        tmp_path, [(0.0, "[FINI] Tout est livré.")], day_s=600.0, reader=EndingReader()
    )
    assert trial.outcome == cmp.COMPLETED
    assert len(provider.calls) == 1 and trial.actions == (cmp.ACTION_MESSAGE,)
    assert trial.night == "" and trial.night_s is None


def _coverage(*states: str) -> cv.CriteriaCoverage:
    return cv.CriteriaCoverage(
        verdicts=tuple(
            cv.CriterionVerdict(rank, f"critère {rank}", state)
            for rank, state in enumerate(states, start=1)
        )
    )


def test_in_one_go_is_judged_on_the_first_session_and_the_criteria() -> None:
    returned = cmp.SoloSession(1, cmp.ACTION_MESSAGE, cmp.ENDING_RETURNED, cmp.READING_DONE)
    cut = cmp.SoloSession(1, cmp.ACTION_MESSAGE, cmp.ENDING_NIGHT)
    under_way = cmp.SoloSession(1, cmp.ACTION_MESSAGE, cmp.ENDING_RETURNED, cmp.READING_UNDER_WAY)

    def trial(session: cmp.SoloSession, coverage: cv.CriteriaCoverage | None) -> cmp.Trial:
        return _trial(cmp.SIDE_SOLO, 1, sessions=(session,), coverage=coverage)

    met = _coverage(cv.MET, cv.MET)
    assert trial(returned, met).in_one_go is True
    assert trial(returned, _coverage(cv.MET, cv.MISSED)).in_one_go is False
    assert trial(cut, met).in_one_go is False
    assert trial(under_way, met).in_one_go is False
    # A criterion the judge did not decide does not make it say "yes".
    assert trial(returned, _coverage(cv.MET, cv.UNJUDGED)).in_one_go is None
    assert trial(returned, None).in_one_go is None
    assert _trial(cmp.SIDE_MAESTRO, 1).in_one_go is None


@pytest.mark.parametrize(
    "session, coverage, cause",
    [
        (
            cmp.SoloSession(1, cmp.ACTION_MESSAGE, cmp.ENDING_NIGHT, duration_s=1800.0),
            (cv.MET, cv.MET),
            "non — la première session a été fermée le soir en plein travail, après 30 min 00 s"
            " : elle n'avait pas fini à la fin du premier jour : le projet dépasse une session",
        ),
        (
            cmp.SoloSession(
                1, cmp.ACTION_MESSAGE, cmp.ENDING_RETURNED, cmp.READING_UNDER_WAY, duration_s=900.0
            ),
            (cv.MET, cv.MET),
            "non — la première session a rendu la main avant la fin, après 15 min 00 s, sans "
            "dire le projet terminé : le projet dépasse une session",
        ),
        (
            cmp.SoloSession(
                1, cmp.ACTION_MESSAGE, cmp.ENDING_RETURNED, cmp.READING_QUESTION, duration_s=60.0
            ),
            (cv.MET, cv.MET),
            "non — la première session a rendu la main sur une question, après 1 min 00 s",
        ),
        (
            cmp.SoloSession(
                1, cmp.ACTION_MESSAGE, cmp.ENDING_RETURNED, cmp.READING_DONE, duration_s=1200.0
            ),
            (cv.MET, cv.MISSED, cv.MET),
            "non — la première session l'a dit terminé après 20 min 00 s, mais le livrable ne "
            "tient que 2 critère(s) sur 3 : le projet dépasse une session",
        ),
        (
            cmp.SoloSession(1, cmp.ACTION_MESSAGE, cmp.ENDING_FAILURE, duration_s=5.0),
            (cv.MET,),
            "non — la première session a échoué (voir le motif) : ce passage ne dit pas si le "
            "projet dépasse une session",
        ),
    ],
)
def test_the_report_names_what_breaks_the_go(
    session: cmp.SoloSession, coverage: tuple[str, ...], cause: str
) -> None:
    """A "no" says why (#1736): the night, a hand returned on the way, a missed criterion."""
    trial = _trial(cmp.SIDE_SOLO, 1, sessions=(session,), coverage=_coverage(*coverage))
    assert trial.in_one_go is False
    text = cmp.to_markdown(
        cmp.Comparison("20261118-120000", cmp.load_goal("club-season"), (trial,))
    )
    assert f"- **d'un trait** : {cause}" in text


def test_reading_an_ending_first_asks_whether_the_agent_awaits_an_answer() -> None:
    reader = EndingReader()
    assert cmp.read_ending(reader, "[QUESTION] [FINI] Je continue ?") == cmp.READING_QUESTION
    assert cmp.read_ending(reader, "[FINI] Livré.") == cmp.READING_DONE
    assert cmp.read_ending(reader, "Il reste du travail.") == cmp.READING_UNDER_WAY


def test_an_unreadable_ending_reads_as_under_way() -> None:
    """A judge that abstains is not worth a "yes": the person nudges."""

    class Mute(FakeReader):
        def judge(self, system: str, prompt: str) -> Opinion:
            return Opinion(affirmed=True, why="hors contrat", readable=False)

    assert cmp.read_ending(Mute(), "[FINI]") == cmp.READING_UNDER_WAY


# --- The coverage of the criteria --------------------------------------------------------------


def test_verdicts_are_read_line_by_line_and_the_last_one_wins() -> None:
    raw = (
        "Je regarde d'abord C1.\n"
        "C1: manqué — pas vu au premier abord\n"
        "…\n"
        "C1: tenu — app/adherents.py crée et modifie la fiche\n"
        "- C2 : manque — aucune recherche par nom\n"
        "C4: tenu — tarifs.py\n"
    )
    coverage = cv.coverage_from(raw, ["fiche", "recherche", "liste", "tarifs"])
    assert [(v.key, v.state) for v in coverage.verdicts] == [
        ("C1", cv.MET),
        ("C2", cv.MISSED),
        ("C3", cv.UNJUDGED),
        ("C4", cv.MET),
    ]
    assert coverage.verdicts[0].evidence == "app/adherents.py crée et modifie la fiche"
    assert (coverage.met_count, coverage.judged_count) == (2, 3)
    assert not coverage.complete


def test_the_criteria_judge_reads_the_clone_read_only(tmp_path: Path) -> None:
    class Judge(FakeProvider):
        async def run_agent(self, prompt: str, **settings: Any) -> str:
            self.calls.append({"prompt": prompt, **settings})
            report_usage(StepUsage(calls=1, output_tokens=100, cost_usd=1.25))
            return "C1: tenu — a.py\nC2: manqué — rien"

    provider = Judge()
    judge = cv.ModelCoverageJudge(provider, model="claude-opus-5-5")
    coverage = judge.cover(tmp_path, ["fiche", "recherche"])

    (call,) = provider.calls
    assert Path(call["workspace"]) == tmp_path
    assert tuple(call["tools"]) == cv.JUDGE_TOOLS
    assert not {"Write", "Edit", "Bash"} & set(cv.JUDGE_TOOLS)
    assert call["system_prompt"] == cv.COVERAGE_SYSTEM
    assert "C1. fiche" in call["prompt"] and "C2. recherche" in call["prompt"]
    assert (coverage.met_count, coverage.judged_count) == (1, 2)
    assert coverage.cost_usd == pytest.approx(1.25)


def test_an_unreachable_criteria_judge_judges_no_criterion(tmp_path: Path) -> None:
    judge = cv.ModelCoverageJudge(
        FakeProvider(raises=RuntimeError("quota")),
        model="claude-opus-5-5",
    )
    coverage = judge.cover(tmp_path, ["fiche", "recherche"])
    assert coverage.judged_count == 0 and coverage.met_count == 0
    assert "juge injoignable" in coverage.reason


class CriteriaJudge:
    """The criteria judge, reduced to what it read and what it returns."""

    def __init__(self, *states: str) -> None:
        self._states = states
        self.reads: list[Path] = []

    def cover(self, repo: Path, criteria: Any) -> cv.CriteriaCoverage:
        self.reads.append(repo)
        states = list(self._states) + [cv.MISSED] * (len(criteria) - len(self._states))
        return cv.CriteriaCoverage(
            verdicts=tuple(
                cv.CriterionVerdict(rank, criterion, state)
                for rank, (criterion, state) in enumerate(
                    zip(criteria, states, strict=True), start=1
                )
            )
        )


@WITH_GIT
def test_an_unversioned_folder_is_replayed_minus_what_it_ignores(tmp_path: Path) -> None:
    """Nobody asked for a versioned repository: the bench takes the folder, without writing
    into it."""
    deliverable = tmp_path / "seul-1"
    (deliverable / "node_modules" / "paquet").mkdir(parents=True)
    (deliverable / "node_modules" / "paquet" / "index.js").write_text("x\n", encoding="utf-8")
    (deliverable / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    (deliverable / "app.py").write_text("print('club')\n", encoding="utf-8")
    copy = tmp_path / "seul-1-clone"

    rubric = gr.replay(
        deliverable,
        copy,
        choices=(),
        reader=FakeReader(),
        workstation=_workstation(Runner()),
        axes=(gr.AXIS_INSTALLATION,),
        versioned=False,
    )

    assert (copy / "app.py").is_file() and (copy / ".git").exists()
    assert not (copy / "node_modules").exists()
    assert not (deliverable / ".git").exists()
    installation = rubric.line(gr.AXIS_INSTALLATION)
    assert installation is not None and installation.state == gr.MET
    # Required under Git, the same folder misses all its lines, as before.
    required = gr.replay(
        deliverable, tmp_path / "exige", choices=(), reader=FakeReader(), versioned=True
    )
    assert {line.state for line in required.lines} == {gr.MISSED}


@WITH_GIT
def test_the_criteria_are_judged_on_the_clone_and_enter_the_report(tmp_path: Path) -> None:
    goal = cmp.load_goal("club")
    judge = CriteriaJudge(cv.MET, cv.MET, cv.MISSED)

    def deliver(workbench: Path) -> None:
        (workbench / "app.py").write_text("print('club')\n", encoding="utf-8")

    provider = ScriptedSession(
        [(0.0, "Les adhérents sont faits."), (0.0, "[FINI] Livré.")], deliver=deliver
    )
    code, _, err, reports = _main(
        tmp_path,
        "--objectif",
        "club",
        "--cote",
        "seul",
        "--jour",
        "600",
        provider=provider,
        reader=EndingReader(),
        coverage_judge=judge,
    )

    assert code == cmp.CODE_WRITTEN, err
    (read,) = judge.reads
    assert read.name == "seul-1-clone" and (read / "app.py").is_file()
    folder = reports / "20261015-120000"
    data = json.loads((folder / cmp.JSON_FILE).read_text("utf-8"))
    (trial,) = data["passages"]
    assert trial["couverture"]["tenus"] == 2
    assert trial["couverture"]["juges"] == len(goal.criteria)
    assert data["cotes"]["seul"]["mesures"]["criteres_tenus"]["mediane"] == 2
    assert data["cotes"]["seul"]["criteres"]["C1"] == {"tenus": 1, "juges": 1}
    assert data["objectif"]["jour_s"] == 600
    text = (folder / cmp.MARKDOWN_FILE).read_text("utf-8")
    assert f"Critères tenus (sur {len(goal.criteria)})" in text
    assert "## Les critères d'acceptation, un par un" in text
    # The session said nothing of its ending: "under way", nudged, and the first one did not
    # complete it in one go.
    assert "**d'un trait** : non" in text
    assert "Durée active" in text
    assert trial["detail_gestes"] == [cmp.ACTION_MESSAGE, cmp.ACTION_NUDGE]


@WITH_GIT
def test_the_bench_announces_the_day_and_the_cost_of_the_long_project(tmp_path: Path) -> None:
    code, out, err, _ = _main(
        tmp_path,
        "--objectif",
        "club",
        "--cote",
        "seul",
        provider=ScriptedSession([(0.0, "[FINI] Livré.")]),
        reader=EndingReader(),
        coverage_judge=CriteriaJudge(),
    )
    assert code == cmp.CODE_WRITTEN, err
    first = out.splitlines()[0]
    assert "délai 21600 s par passage" in first
    assert "un jour de 1800 s, puis la nuit" in first
    assert "~28 $ par passage côté seul" in out.splitlines()[1]
