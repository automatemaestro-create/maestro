"""The comparative bench: one goal on Maestro and on a solo agent, several times (#1512).

    .venv/Scripts/python.exe -m maestro.scenarios.comparison [--objectif p5] [--passages <n>]
                                                             [--cote maestro|seul] [--delai <s>]
                                                             [--jour <s>] [--axes <a,b>]
    .venv/Scripts/python.exe -m maestro.scenarios.comparison --rejouer <côté>=<dépôt> [...]
                                                             [--base <côté>=<commit>] [...]
                                                             [--objectif p5] [--axes <a,b>]
    .venv/Scripts/python.exe -m maestro.scenarios.comparison --liste

The go/no-go of the milestone « Maestro fait mieux qu'un agent seul » (#1510, docs/48) is
decided over several trials. The review of 2026-10-14 had only one on each side, played by
hand (C2 and C3, docs/50): the duration and the cost of a run vary from one trial to the
next, and one trial does not allow a conclusion. This module plays the same measurement in
one command, as many times as asked.

## The two sides

**Maestro**: the real stack and the real model, the goal handed over **through the chat**
as a person would (`create_in_workshop`, `launch_in_chat`). The project is born from the
message, gets its tooling in the conversation, gets a team, then the run starts and is
followed until its outcome, approvals granted along the way. The person answers the
tooling questions with **their choices, in their words** (`Goal.answer`), never with
technical help.

**The solo agent**: same model, same message, same tools as Maestro's agents
(`DEFAULT_TOOLS`), and nothing else — no system prompt, no plan, no judge. It goes through
the provider's **adapter** (`ModelProvider.run_agent`), the contract Maestro owns: no
internal tool of a CLI is read (docs/44), and its cost is the one the adapter reports
(`collect_usage`). It has **no guardrail**: it works in a workbench of the bench's
workshop, under the declared roots (`maestro.emplacements`, #1454), and what it launches
is confined to its session (#1279) — nothing else holds it back.

## What a trial records

Its **duration** (from the first action to the settled run, or to the end of the session),
its **cost** and the **person's actions**: every request the bench makes in their place —
a message, a tooling answer, a decided tooling item, the go-ahead for a project, a team, a
run, an approval (`CountingClient`). What the bench does for itself, filing the project in
its workshop, does not count. The solo agent has one: its message.

**Maestro's cost** is the one in the project's ledger, the Costs & analytics view
(`APIClient.costs`): the product's own account, what it sees and nothing more. What the
ledger does not see, the bench does not invent: it is the ledger that gets corrected. It
counts the chat and the cut attempts (#1534); the report details its cost entries outside
the agents (`LEDGER_ENTRIES`).

Then **each deliverable is replayed on a clean clone**, according to the review's rubric
(`maestro.scenarios.rubric`): ten lines, from installation to tooling followed.

## The long project, resumed the next day (#1513)

p5 fits in one session, and on that ground orchestration can only cost. The go/no-go is
played on a project that **exceeds one session**, handed over by a person **who does not
code**, and **resumed the next day** (docs/48): the `club` goal. It carries three more
things than p5, and the bench uses them on both sides:

- **its acceptance criteria** — judged after the trial, by a model, on the cloned
  deliverable (`maestro.scenarios.criteria_coverage`). The rubric says whether the
  deliverable stands up, the criteria whether it does what the person asked for;
- **the person's sheet** — what they answer when asked something, written in advance and
  without technical help. With it, the person follows the conversation: on Maestro's side,
  they answer the tooling questions and those the agents ask them during the run; on the
  solo agent's side, each time the session hands back control, they read its ending (a
  model judges, never a lexicon) and answer as they would — their sheet to a question,
  « Continue. » to a session stopped along the way, nothing when the project is said to be
  done;
- **the length of a day** (`day_s`, `--jour`) — at the end of the first day, each side
  goes through a **night**. Maestro shuts down as when it is closed, starts again on the
  same journal, and the person clicks « Reprendre ». The solo session is closed, mid-work
  if need be, then **reopened** the next day: the same conversation, context intact, under
  the identifier Maestro gave it (`SessionAgent`) — as the repository's chain reopens a
  session (docs/50 § 3).

The report counts the **criteria met** on each side and the actions of the resumption,
tells each night, and says for the solo agent whether it completed the project **in one
go** (`Trial.in_one_go`): that is what verifies that the project exceeds one session. A no
names its cause, read in the first session and in the coverage (#1736). The compared
duration is the **active** duration: the night does not enter it.

`club` fits in one session: the solo session completed it in one go (#1513). The ground of
the go/no-go is `club-season`, the same club over a whole season, with 54 criteria
(#1736). The project grows, the day stays thirty minutes long.

## Three outcomes, and the third does not count

`abouti`: the run finished, or the session handed back control. `non abouti`: the run
failed, the session too, or one of them did not finish within the timeout — it is a loss,
counted with what it cost, and its deliverable is replayed as it is. `empêché`: the trial
did not take place — the API refused, the provider hit its usage limit, read in a typed
field (the run's `cause`) or by the product's classification
(`maestro.controltower.causes.cause_de`), never in a text reread here (docs/44). An
impediment is an **abstention**: it enters no median, just as an unplayable bench is never
counted green (docs/47 § 5).

## What is compared

For each side, over the counted trials: the **median** of the duration, the cost, the
actions and the lines met, and their **spread** — the range, from the smallest to the
largest, and its ratio to the median. Then the ratio of the medians, Maestro over the solo
agent. The report is written under `.maestro/comparatif/<trial>/` (`rapport.md`,
`rapport.json`, #234). The bench renders **no verdict**: it measures, and the go/no-go is
decided on its figures (docs/48).

`--rejouer <côté>=<dépôt>` only replays the rubric on deliverables that already exist —
those of C2 and C3, or the two deliverables of a ticket (#1522) —, side by side, with no
model to build them. The deliverable of a ticket on an existing repository is replayed
**against its base** (`--base <côté>=<commit>`, for each deliverable of the side): its
commits and its diff are judged from it, not on the repository's history (#1544).

## Exit codes

`0` the report is written · `2` usage · `3` the API does not answer (nothing was played)
· `4` no trial could be played: all impeded, an abstention.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, TextIO

from maestro.agents.runtime import DEFAULT_TOOLS
from maestro.controltower.causes import CAUSE_LIMITE_USAGE, cause_de, cause_lisible
from maestro.controltower.state import EXECUTION_TERMINEE, STATUTS_EXECUTION_TERMINAUX
from maestro.providers.base import SessionAgent
from maestro.scenarios.actions import (
    TOOLING_ANSWER,
    Context,
    amount,
    create_in_workshop,
    launch_in_chat,
    ledger_cost,
    post_run_review,
    resume,
    runs_in_flight,
)
from maestro.scenarios.api import (
    APIClient,
    APIError,
    HTTPTransport,
    Transport,
    local_base,
    wait_for_run,
)
from maestro.scenarios.criteria_coverage import (
    CoverageJudge,
    CriteriaCoverage,
    ModelCoverageJudge,
    counts_by_criterion,
    unjudged,
)
from maestro.scenarios.judge import ANSWER_FORMAT, Judge, ModelJudge
from maestro.scenarios.projects import Workshop, retain_on_workstation
from maestro.scenarios.report import Journal, Outcome, Step
from maestro.scenarios.report import timestamp as current_timestamp
from maestro.scenarios.rubric import (
    AXES,
    LABELS,
    NOT_APPLICABLE,
    BenchWorkstation,
    Excluded,
    Reader,
    Rubric,
    excluded_lines,
    replay,
)
from maestro.telemetry import collect_usage

if TYPE_CHECKING:
    from maestro.providers.base import ModelProvider

MODULE = __spec__.name if __spec__ else "maestro.scenarios.comparison"

#: The bench's goals: one TOML file each, named after its goal.
GOALS_FOLDER = Path(__file__).parent / "objectifs"
DEFAULT_GOAL = "p5"

#: Where the reports are written, **relative to the current directory** (#234).
REPORTS_ROOT = Path(".maestro") / "comparatif"
MARKDOWN_FILE = "rapport.md"
JSON_FILE = "rapport.json"

#: The two sides of the bench, in the order a trial plays them.
SIDE_MAESTRO = "maestro"
SIDE_SOLO = "seul"
SIDES: tuple[str, ...] = (SIDE_MAESTRO, SIDE_SOLO)

#: The three outcomes of a trial (see the module header).
COMPLETED = "abouti"
NOT_COMPLETED = "non abouti"
IMPEDED = "empêché"

#: What the bench gives a trial, on each side, before it stops waiting and says so. Two
#: hours: C2 took 64 min excluding the stop on p5, and C3 26 min (docs/50 § 1.3). It is
#: not a spending cap, and `--delai` sets it.
TRIAL_TIMEOUT_S = 7200.0

#: What each bench verb does in the person's place, named (`CountingClient`).
ACTION_MESSAGE = "message"
ACTION_PROJECT = "accord du projet"
ACTION_QUESTION = "réponse d'outillage"
ACTION_ITEM = "pièce d'outillage"
ACTION_TEAM = "équipe validée"
ACTION_RUN = "accord du run"
ACTION_APPROVAL = "arbitrage"
ACTION_VERSIONING = "versionnement"
ACTION_SPENDING_CAP = "geste au plafond"
#: Those of the long project (#1513): answering a question (from one of Maestro's agents,
#: or from the solo agent), nudging a session that stopped along the way, resuming the next
#: day — the « Reprendre » button on one side, the reopened session on the other.
ACTION_ANSWER = "réponse à une question"
ACTION_NUDGE = "relance"
ACTION_RESUME = "reprise"

#: What the person says to a session that stopped without finishing, or that they reopen
#: the next day: the ticket's word, without technical help.
NUDGE = "Continue."

#: The action that starts the stack, named in the refusal — never guessed by the caller.
PRELIMINARY_ACTION = "bash scripts/controltower/start.sh"

CODE_WRITTEN = 0
CODE_USAGE = 2
CODE_API_SILENT = 3
CODE_NO_TRIAL = 4

_USAGE = (
    f"Usage : python -m {MODULE} [--objectif <nom|fichier.toml>] [--passages <n>] "
    "[--cote maestro|seul] [--delai <secondes>] [--jour <secondes>] [--axes <a,b>]\n"
    f"        python -m {MODULE} --rejouer <côté>=<dépôt> [...] [--base <côté>=<commit>] "
    "[--objectif …] [--axes …]\n"
    f"        python -m {MODULE} --liste"
)


# --- The goal ---------------------------------------------------------------


@dataclass(frozen=True)
class Goal:
    """What the person asks for, and nothing more: the message, their choices, its form.

    `message` is sent **as is** on both sides. `choices` are their tooling choices, one per
    line: what they answer when Maestro asks them a tooling question, and what the rubric
    confronts with the deliverable. `work` is what they ask for once the project is born
    and tooled — the message itself if it is not stated. `versioning` asks for a project
    under Git. `axes` narrows the rubric (all its lines by default). `estimated_cost_usd`
    is what a trial cost on each side, announced before playing — never a bound.

    The long project (#1513) carries four more. `criteria` are its acceptance criteria,
    judged on the deliverable (`maestro.scenarios.criteria_coverage`). `answers` is the
    person's sheet: what they answer when asked something, written in advance and without
    technical help — with it, the person **follows the conversation** (`converse`).
    `day_s` is the length of a « day » of active work, after which the bench interrupts
    each side until the next day. `timeout_s` is what the bench gives a trial when the
    command does not say.
    """

    name: str
    title: str
    message: str
    choices: tuple[str, ...] = ()
    work: str = ""
    versioning: bool = False
    axes: tuple[str, ...] = AXES
    estimated_cost_usd: Mapping[str, float] = field(default_factory=dict)
    criteria: tuple[str, ...] = ()
    answers: tuple[str, ...] = ()
    day_s: float | None = None
    timeout_s: float | None = None

    @property
    def work_request(self) -> str:
        """What the person asks the chat once the project is tooled."""
        return self.work or self.message

    @property
    def converse(self) -> bool:
        """Does the person follow the conversation — answer when asked, nudge?

        Only if they prepared their answers. Without them, they send their message and
        wait for the end, as in C3: that is how p5 is measured (#1512).
        """
        return bool(self.answers)

    @property
    def person_answer(self) -> str:
        """What they answer when asked something: their sheet, in their words.

        The whole sheet, and not the line that would seem to answer: choosing a line by its
        words would be judging a sentence by a lexicon (#746). It is up to whoever asked the
        question to read its answer there — on both sides, the same sheet.
        """
        if not self.answers:
            return TOOLING_ANSWER
        lines = "\n".join(f"- {answer}" for answer in self.answers)
        return (
            f"Je ne sais pas programmer, mais voici ce que je peux vous dire :\n{lines}\n"
            "Pour le reste, faites au mieux et continuez."
        )

    @property
    def tooling_answer(self) -> str:
        """What the person answers to a tooling question: their choices, in their words.

        No option from the card, and no search for the option that would resemble a
        choice: that would be judging a sentence by its words (#746). The person restates
        what they chose, and it is the chat that understands (docs/41). Without choices,
        they answer with their sheet when they have one (#1513), and otherwise they have no
        opinion.
        """
        if not self.choices:
            return self.person_answer
        return (
            f"Mes choix sont faits : {' ; '.join(self.choices)}. "
            "Pour le reste, choisissez ce qui convient le mieux à ce projet."
        )

    def answer(self, _question: Mapping[str, Any]) -> tuple[str, bool]:
        """The answer to a tooling question — always in their words (free form)."""
        return self.tooling_answer, True

    def answer_agent(self, _question: Mapping[str, Any]) -> str:
        """The answer to the question an agent asks during the run: their sheet (#1513)."""
        return self.person_answer


def known_goals() -> tuple[str, ...]:
    """The bench's goals, by name."""
    return tuple(sorted(path.stem for path in GOALS_FOLDER.glob("*.toml")))


def load_goal(reference: str) -> Goal:
    """The named goal — or the one read from the given TOML file. Raises `ValueError`."""
    path = Path(reference)
    if path.suffix != ".toml":
        path = GOALS_FOLDER / f"{reference}.toml"
    if not path.is_file():
        known = ", ".join(known_goals()) or "aucun"
        raise ValueError(f"objectif inconnu : {reference} (connus : {known})")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"objectif illisible ({path}) : {exc}") from exc
    return goal_from(path.stem, data)


def goal_from(name: str, data: Mapping[str, Any]) -> Goal:
    """The goal `data` describes — raises `ValueError` on any unexpected shape."""
    message = data.get("message")
    if not isinstance(message, str) or not message.strip():
        raise ValueError(f"objectif {name} : `message` doit être un texte non vide")
    choices = data.get("choix", [])
    if not isinstance(choices, list) or not all(isinstance(c, str) and c.strip() for c in choices):
        raise ValueError(f"objectif {name} : `choix` doit être une liste de textes")
    axes = data.get("axes", list(AXES))
    if not isinstance(axes, list) or not axes or any(axis not in AXES for axis in axes):
        raise ValueError(
            f"objectif {name} : `axes` doit nommer des lignes de la grille ({', '.join(AXES)})"
        )
    costs = data.get("cout_estime_usd", {})
    if not isinstance(costs, Mapping) or not all(
        isinstance(v, int | float) and not isinstance(v, bool) for v in costs.values()
    ):
        raise ValueError(f"objectif {name} : `cout_estime_usd` doit donner un montant par côté")
    return Goal(
        name=name,
        title=str(data.get("titre") or name),
        message=message.strip(),
        choices=tuple(c.strip() for c in choices),
        work=str(data.get("travail") or "").strip(),
        versioning=bool(data.get("versionner", False)),
        axes=tuple(axis for axis in AXES if axis in axes),
        estimated_cost_usd={str(side): float(usd) for side, usd in costs.items()},
        criteria=_texts(name, data, "criteres"),
        answers=_texts(name, data, "reponses"),
        day_s=_duration_of(name, data, "jour_s"),
        timeout_s=_duration_of(name, data, "delai_s"),
    )


def _texts(name: str, data: Mapping[str, Any], key: str) -> tuple[str, ...]:
    """A list of non-empty texts from the goal — empty if the key is absent."""
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise ValueError(f"objectif {name} : `{key}` doit être une liste de textes")
    return tuple(v.strip() for v in value)


def _duration_of(name: str, data: Mapping[str, Any], key: str) -> float | None:
    """A duration in seconds, strictly positive — `None` if the key is absent."""
    if key not in data:
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        raise ValueError(f"objectif {name} : `{key}` doit être une durée en secondes, > 0")
    return float(value)


# --- The person's actions ---------------------------------------------------


class CountingClient(APIClient):
    """The bench's client, which counts each action it takes in the person's place.

    Counting the verbs, not the requests: a bench verb **is** a screen action
    (`maestro.scenarios.api`), and that is how the review counted them by hand (« 20 before
    the run, 7 approvals »). Opening a conversation is not one; neither is what the bench
    does for itself, which it wraps in `mount`.
    """

    def __init__(self, transport: Transport, *, model_timeout_s: float = TRIAL_TIMEOUT_S) -> None:
        super().__init__(transport, model_timeout_s=model_timeout_s)
        self.actions: list[str] = []
        self._mounting = 0

    @contextmanager
    def mount(self) -> Iterator[None]:
        """What the bench does for itself: nothing played inside it is counted."""
        self._mounting += 1
        try:
            yield
        finally:
            self._mounting -= 1

    def _action(self, kind: str) -> None:
        if not self._mounting:
            self.actions.append(kind)

    def send(self, content: str, *, project_id: str, conversation: str) -> dict[str, Any]:
        self._action(ACTION_MESSAGE)
        return super().send(content, project_id=project_id, conversation=conversation)

    def send_streaming(self, content: str, *, project_id: str, conversation: str) -> Any:
        self._action(ACTION_MESSAGE)
        return super().send_streaming(content, project_id=project_id, conversation=conversation)

    def declare_through_chat(self, *, conversation: str, approve: bool = True) -> dict[str, Any]:
        self._action(ACTION_PROJECT)
        return super().declare_through_chat(conversation=conversation, approve=approve)

    def answer_question(
        self, *, conversation: str, value: str, free_form: bool = False
    ) -> dict[str, Any]:
        self._action(ACTION_QUESTION)
        return super().answer_question(conversation=conversation, value=value, free_form=free_form)

    def decide_item(self, *, conversation: str, decision: str, item: str = "") -> dict[str, Any]:
        self._action(ACTION_ITEM)
        return super().decide_item(conversation=conversation, decision=decision, item=item)

    def recruit(
        self, *, conversation: str, validated: Mapping[str, Any], approve: bool = True
    ) -> dict[str, Any]:
        self._action(ACTION_TEAM)
        return super().recruit(conversation=conversation, validated=validated, approve=approve)

    def decide_framing(
        self,
        *,
        conversation: str,
        project_id: str,
        approve: bool = True,
        bounds: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._action(ACTION_RUN)
        return super().decide_framing(
            conversation=conversation, project_id=project_id, approve=approve, bounds=bounds
        )

    def decide(self, task_id: str, *, approve: bool = True) -> None:
        self._action(ACTION_APPROVAL)
        super().decide(task_id, approve=approve)

    def version_project(self, project_id: str) -> dict[str, Any]:
        self._action(ACTION_VERSIONING)
        return super().version_project(project_id)

    def stop_at_cap(self, run_id: str) -> None:
        self._action(ACTION_SPENDING_CAP)
        super().stop_at_cap(run_id)

    def answer_agent(self, question_id: str, answer: str) -> None:
        self._action(ACTION_ANSWER)
        super().answer_agent(question_id, answer)

    def resume(self, run_id: str) -> dict[str, Any]:
        self._action(ACTION_RESUME)
        return super().resume(run_id)


# --- A trial ----------------------------------------------------------------


#: How a session of the solo agent ended (#1513).
ENDING_RETURNED = "rendue"
ENDING_NIGHT = "coupée par la nuit"
ENDING_TIMEOUT = "coupée au délai"
ENDING_FAILURE = "échouée"

#: What the person reads in the last message of a session that handed back control.
READING_DONE = "terminé"
READING_QUESTION = "question"
READING_UNDER_WAY = "en chemin"


@dataclass(frozen=True)
class SoloSession:
    """A session of the solo agent: the day, what opened it, how it ended (#1513).

    `action` is what the person did to open it (their message, a nudge, an answer, the next
    day's resumption); `reading` what they read in the ending, when the session handed back
    control and they follow the conversation.
    """

    day: int
    action: str
    ending: str
    reading: str = ""
    duration_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "jour": self.day,
            "geste": self.action,
            "fin": self.ending,
            "lecture": self.reading,
            "duree_s": round(self.duration_s, 3),
        }


@dataclass(frozen=True)
class Trial:
    """A trial on one side: its outcome, duration, cost, actions, and replayed deliverable.

    `duration_s`, `cost_usd` and `actions` are `None` when nothing measured them — a
    deliverable only replayed (`--rejouer`), a cost nobody reported: unknown, never zero.
    `cost_source` says where the cost comes from.

    `duration_s` is the **active** duration: the night (#1513) is taken out of it, and
    `night_s` says what it took from the bench — shutting down, starting again, resuming.
    `night` tells it, empty when there was none. `sessions` are the solo agent's sessions,
    and `coverage` the acceptance criteria judged on the deliverable.
    """

    side: str
    rank: int
    outcome: str
    reason: str
    duration_s: float | None = None
    cost_usd: float | None = None
    cost_source: str = ""
    cost_entries: Mapping[str, float] = field(default_factory=dict)
    actions: tuple[str, ...] | None = None
    deliverable: str = ""
    run_id: str = ""
    project_id: str = ""
    model: str = ""
    rubric: Rubric | None = None
    steps: tuple[Step, ...] = ()
    night: str = ""
    night_s: float | None = None
    sessions: tuple[SoloSession, ...] = ()
    coverage: CriteriaCoverage | None = None
    unpriced_tokens: int = 0

    @property
    def floor_cost(self) -> bool:
        """Is the cost only a floor? — consumed tokens have no price (#1280).

        That is the case of a session cut before its result, the one the night closes
        mid-work: the adapter records its tokens turn by turn, but only prices them at the
        result, which never came (#1736). The bench does not invent their price.
        """
        return self.cost_usd is not None and self.unpriced_tokens > 0

    @property
    def counts(self) -> bool:
        """Does it enter the medians? An impediment is an abstention."""
        return self.outcome != IMPEDED

    @property
    def in_one_go(self) -> bool | None:
        """Did the solo session complete the project in one go? — `None` if nothing says.

        That is what verifies that a project **exceeds one session** (#1513): no, as soon as
        its first session did not hand back control saying it was done — cut, or stopped
        along the way, or on a question —, or the deliverable does not meet all its
        criteria. Yes only if the first session said it was done and the coverage is
        complete.
        """
        if not self.sessions:
            return None
        first = self.sessions[0]
        if first.ending != ENDING_RETURNED or first.reading not in ("", READING_DONE):
            return False
        if self.coverage is None or not self.coverage.verdicts:
            return None
        if self.coverage.judged_count < len(self.coverage.verdicts):
            return False if self.coverage.met_count < self.coverage.judged_count else None
        return self.coverage.complete

    def with_rubric(self, rubric: Rubric, steps: Sequence[Step]) -> Trial:
        """The same trial, its deliverable replayed."""
        return replace(self, rubric=rubric, steps=tuple(steps))

    def to_dict(self) -> dict[str, Any]:
        """The trial as JSON — the shape of the report."""
        return {
            "cote": self.side,
            "rang": self.rank,
            "issue": self.outcome,
            "motif": self.reason,
            "duree_s": None if self.duration_s is None else round(self.duration_s, 3),
            "cout_usd": self.cost_usd,
            "cout_source": self.cost_source,
            "unpriced_tokens": self.unpriced_tokens,
            "cout_postes": dict(self.cost_entries),
            "gestes": None if self.actions is None else len(self.actions),
            "detail_gestes": None if self.actions is None else list(self.actions),
            "livrable": self.deliverable,
            "run_id": self.run_id,
            "projet_id": self.project_id,
            "modele": self.model,
            "nuit": self.night,
            "nuit_s": None if self.night_s is None else round(self.night_s, 3),
            "tours": [session.to_dict() for session in self.sessions],
            "d_un_trait": self.in_one_go,
            "grille": None if self.rubric is None else self.rubric.to_dict(),
            "couverture": None if self.coverage is None else self.coverage.to_dict(),
            "etapes": [step.to_dict() for step in self.steps],
        }


def play_maestro(
    goal: Goal,
    *,
    rank: int,
    client: CountingClient,
    workshop: Workshop,
    judge: Judge,
    journal: Journal,
    timeout_s: float = TRIAL_TIMEOUT_S,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    restart: Callable[[], str] | None = None,
) -> Trial:
    """Maestro's side of a trial: the goal handed over through the chat, the run followed.

    The path of a person from the first word to the run (`launch_in_chat`): they answer
    the tooling questions with their choices (`Goal.answer`), and ask for nothing more
    than the goal. The duration runs from the first message to the settled run; the
    tooling review that the end of the run proposes is decided afterwards, as the person
    would see it arrive.

    On the long project (#1513), the person also answers the questions the agents ask them
    during the run (`Goal.answer_agent`), and the run goes through a **night**: at the end
    of the first day (`Goal.day_s`), if it is not settled, Maestro shuts down as when it is
    closed (`POST /api/extinction`), starts again on the same journal (`restart`), and the
    person resumes it with the « Reprendre » button. The timeout runs over the whole trial,
    from the first message to the end.
    """
    root = workshop.folder(f"{SIDE_MAESTRO}-{rank}")
    ctx = Context(
        client=client,
        workshop=workshop,
        judge=judge,
        journal=journal,
        run_timeout_s=timeout_s,
        clock=clock,
        sleep=sleep,
        restarter=restart,
    )
    start = clock()
    deadline = start + timeout_s
    run_id, duration = "", None
    night, night_s = "", None
    detail: dict[str, Any] = {}
    answer = goal.answer_agent if goal.converse else None

    def trial(outcome: str, reason: str) -> Trial:
        cost, source, entries = ledger_cost(client, ctx.project_id, detail)
        total = duration if duration is not None else clock() - start
        return Trial(
            side=SIDE_MAESTRO,
            rank=rank,
            outcome=outcome,
            reason=reason,
            duration_s=total - (night_s or 0.0),
            cost_usd=cost,
            cost_source=source,
            cost_entries=entries,
            actions=tuple(client.actions),
            deliverable=str(root),
            run_id=run_id,
            project_id=ctx.project_id,
            steps=tuple(journal.steps),
            night=night,
            night_s=night_s,
        )

    try:
        conversation = client.open_conversation()
        not_born = create_in_workshop(
            ctx,
            conversation,
            goal.message,
            root,
            "le banc comparatif",
            mount=client.mount,
        )
        if not_born is not None:
            return trial(*_launch_outcome(not_born))
        launched = launch_in_chat(
            ctx,
            conversation,
            root,
            goal.work_request,
            versioned=goal.versioning,
            respond=goal.answer,
        )
        if isinstance(launched, Outcome):
            return trial(*_launch_outcome(launched))
        run_id = launched.run_id
        end_of_day = None if goal.day_s is None else start + goal.day_s
        detail = _follow_run(
            ctx, run_id, launched.project_id, deadline=deadline, answer=answer, until=end_of_day
        )
        if end_of_day is not None and _in_flight(detail) and clock() < deadline:
            before = clock()
            try:
                run_id, night = _maestro_night(ctx, run_id, day_s=clock() - start)
            finally:
                night_s = clock() - before
            detail = _follow_run(
                ctx, run_id, launched.project_id, deadline=deadline + night_s, answer=answer
            )
        duration = clock() - start
        status, cause = str(detail.get("statut") or ""), str(detail.get("cause") or "")
        if status == EXECUTION_TERMINEE:
            post_run_review(ctx, conversation, run_id, respond=goal.answer)
            return trial(COMPLETED, f"le run s'est terminé ({launched.team})")
        # Settled on the limit, or still paused on it when the bench stops following
        # (#1543): either way the provider impeded the trial.
        if CAUSE_LIMITE_USAGE in (cause, str(detail.get("pause_cause") or "")):
            return trial(IMPEDED, "le fournisseur a opposé sa limite d'usage au run")
        return trial(
            NOT_COMPLETED,
            f"le run s'est soldé « {status or 'sans statut'} » (cause « {cause or '—'} »)",
        )
    except _NightMissed as missed:
        night = f"manquée : {missed.reason}"
        return trial(missed.outcome, missed.reason)
    except APIError as failure:
        return trial(IMPEDED, f"l'API a refusé : {failure}")
    except OSError as failure:  # disk, project that became unreadable
        return trial(IMPEDED, f"le banc n'a pas pu jouer : {failure}")


def _launch_outcome(outcome: Outcome) -> tuple[str, str]:
    """A launch that did not take place: impeded if it was, a loss otherwise."""
    return (IMPEDED if outcome.impeded else NOT_COMPLETED), outcome.reason


def _in_flight(detail: Mapping[str, Any]) -> bool:
    """Is the run not settled?"""
    return str(detail.get("statut") or "") not in STATUTS_EXECUTION_TERMINAUX


def _follow_run(
    ctx: Context,
    run_id: str,
    project_id: str,
    *,
    deadline: float,
    answer: Callable[[Mapping[str, Any]], str] | None,
    until: float | None = None,
) -> dict[str, Any]:
    """Follows the run to its outcome — or to the end of the day, `until` (#1513).

    The following of `follow` (`maestro.scenarios.actions`), approvals granted, with two
    more actions: the person answers the agents' questions when they have their sheet
    (`answer`), and the following hands back control at the end of the day, the run still
    in flight.
    """
    stop = None if until is None else (lambda _detail: ctx.clock() >= until)
    detail = wait_for_run(
        ctx.client,
        run_id,
        project_id=project_id,
        timeout_s=max(deadline - ctx.clock(), 0.0),
        note=ctx.note,
        clock=ctx.clock,
        sleep=ctx.sleep,
        approvals=ctx.approvals,
        stop=stop,
        answer=answer,
    )
    status = str(detail.get("statut") or "")
    if until is not None and _in_flight(detail) and ctx.clock() >= until:
        ctx.note("fin du jour", f"run « {status} », {amount(detail)}")
        return detail
    ctx.note(
        "run soldé",
        f"statut « {status} », cause « {detail.get('cause') or '—'} », "
        f"{detail.get('nb_taches')} tâche(s), {amount(detail)}",
    )
    return detail


class _NightMissed(Exception):
    """The night could not run to its end: the trial's outcome, and why."""

    def __init__(self, outcome: str, reason: str) -> None:
        super().__init__(reason)
        self.outcome, self.reason = outcome, reason


def _maestro_night(ctx: Context, run_id: str, *, day_s: float) -> tuple[str, str]:
    """Maestro's night: shut down as when closed, started again, the run resumed — `(run, story)`.

    The actions of `maestro.scenarios.restart`, with no pause before them: in the evening,
    the person closes Maestro, and it is the shutdown that settles the runs in flight. The
    next day they reopen it and click « Reprendre » — the only one of these actions that
    counts for them. Other runs in flight on the stack would be settled too: the bench
    does not shut Maestro down under them, and the trial has no night, which its story
    says.

    Raises `_NightMissed`: impeded if Maestro does not start again (the bench measured
    nothing of the resumption), not completed if the interrupted run does not resume.
    """
    others = tuple(r for r in runs_in_flight(ctx) if r != run_id)
    if others:
        story = (
            f"aucune : d'autres runs étaient en vol sur la stack ({', '.join(others)}), "
            "Maestro n'a pas été éteint"
        )
        ctx.note("nuit sautée", story)
        return run_id, story
    shutdown = ctx.client.shut_down()
    settled = [
        str(r.get("run_id") or "") for r in shutdown.get("runs") or [] if isinstance(r, Mapping)
    ]
    ctx.note(
        "le soir : Maestro éteint",
        f"`POST /api/extinction` après {_duration(day_s)} — run(s) soldé(s) : "
        f"{', '.join(settled) or 'aucun'}",
    )
    try:
        ctx.note("le lendemain : Maestro rallumé", ctx.cycle_api())
    except OSError as exc:
        raise _NightMissed(
            IMPEDED, f"le banc n'a pas pu rallumer Maestro après l'extinction : {exc}"
        ) from exc
    try:
        resumed, action = resume(ctx, run_id)
    except APIError as refusal:
        raise _NightMissed(
            NOT_COMPLETED, f"le run interrompu ne se reprend pas : {refusal}"
        ) from refusal
    ctx.note("le lendemain : run repris", f"{action} → {resumed}")
    continuation = "le même run" if resumed == run_id else f"un nouveau run, {resumed}"
    return resumed, (
        f"Maestro éteint après {_duration(day_s)} de travail, rallumé, puis « Reprendre » : "
        f"{continuation} a continué"
    )


def play_solo(
    goal: Goal,
    *,
    rank: int,
    workshop: Workshop,
    provider: ModelProvider,
    model: str,
    journal: Journal,
    timeout_s: float = TRIAL_TIMEOUT_S,
    clock: Callable[[], float] = time.monotonic,
    reader: Reader | None = None,
) -> Trial:
    """The solo agent's side: the same message, in an empty workbench, through the adapter.

    No system prompt, no policy, no channel: the agent receives the message and the tools
    of Maestro's agents, and works until it hands back control. Once the timeout has
    passed, the session is cancelled — the adapter stops what it launched (#1279).

    On the long project (#1513), the person **follows the conversation** when they have
    their sheet (`Goal.converse`): each time the session hands back control, they read its
    ending (`read_ending`, a model — never a lexicon) and answer as they would — their
    sheet to a question, `NUDGE` to a session stopped along the way, nothing when the
    project is said to be done. And the session goes through a **night**: at the end of
    the first day (`Goal.day_s`), the person closes it, mid-work if need be, then
    **reopens** it the next day — the same conversation, its context intact
    (`SessionAgent`), as the repository's chain reopens a session by its identifier
    (docs/50 § 3). What they read of each ending costs the solo agent nothing: it is the
    bench's spending, counted separately.
    """
    workbench = workshop.folder(f"{SIDE_SOLO}-{rank}")
    journal.note("établi de l'agent seul", f"{workbench} — modèle {model}")
    journal.note("message envoyé", goal.message)
    session = SessionAgent()
    start = clock()
    deadline = start + timeout_s
    end_of_day = None if goal.day_s is None else start + goal.day_s
    message, action, day = goal.message, ACTION_MESSAGE, 1
    actions: list[str] = []
    sessions: list[SoloSession] = []
    with collect_usage() as spending:
        while True:
            actions.append(action)
            started = clock()
            night_ahead = end_of_day is not None and day == 1
            cutoff = min(deadline, end_of_day) if night_ahead and end_of_day else deadline
            try:
                agent_report = asyncio.run(
                    asyncio.wait_for(
                        provider.run_agent(
                            message,
                            model=model,
                            workspace=workbench,
                            tools=DEFAULT_TOOLS,
                            plafond_tours=None,
                            session=session,
                        ),
                        timeout=max(cutoff - clock(), 0.0),
                    )
                )
            except TimeoutError:
                if night_ahead and clock() < deadline:
                    sessions.append(
                        SoloSession(day, action, ENDING_NIGHT, duration_s=clock() - started)
                    )
                    journal.note("le soir : la session est fermée", "en plein travail")
                    day, message, action = 2, NUDGE, ACTION_RESUME
                    journal.note("le lendemain : la session rouverte", f"« {message} »")
                    continue
                sessions.append(
                    SoloSession(day, action, ENDING_TIMEOUT, duration_s=clock() - started)
                )
                outcome, reason = NOT_COMPLETED, f"la session n'a pas fini en {timeout_s:g} s"
                break
            except Exception as exc:  # the provider, the adapter: the session failed
                sessions.append(
                    SoloSession(day, action, ENDING_FAILURE, duration_s=clock() - started)
                )
                if cause_de(exc) == CAUSE_LIMITE_USAGE:
                    outcome, reason = IMPEDED, f"le fournisseur a opposé sa limite d'usage : {exc}"
                else:
                    outcome = NOT_COMPLETED
                    reason = f"la session a échoué ({type(exc).__name__}) : {cause_lisible(exc)}"
                break
            session_duration = clock() - started
            journal.note("compte rendu de l'agent", " ".join(agent_report.split())[:600])
            if not goal.converse:
                sessions.append(
                    SoloSession(day, action, ENDING_RETURNED, duration_s=session_duration)
                )
                outcome, reason = COMPLETED, "la session a rendu la main"
                break
            with collect_usage():  # the reading is the bench's spending, not the solo agent's
                reading = read_ending(reader or ModelJudge(), agent_report)
            sessions.append(
                SoloSession(day, action, ENDING_RETURNED, reading, duration_s=session_duration)
            )
            journal.note("la personne lit la fin", reading)
            if reading == READING_DONE:
                outcome, reason = COMPLETED, "la session a dit le projet terminé"
                break
            question = reading == READING_QUESTION
            message = goal.person_answer if question else NUDGE
            if night_ahead and end_of_day is not None and clock() >= end_of_day:
                day, action = 2, ACTION_RESUME
                journal.note("le soir : la session a rendu la main", "la personne répond demain")
            else:
                action = ACTION_ANSWER if question else ACTION_NUDGE
            journal.note("la personne répond", " ".join(message.split())[:300])
    duration = clock() - start
    journal.note("session soldée", f"{outcome} — {reason}")
    cost = spending.total.cost_usd
    # A session closed in the evening returned no result: its tokens remain unpriced.
    unpriced = max(spending.total.unpriced_tokens, 0)
    return Trial(
        side=SIDE_SOLO,
        rank=rank,
        outcome=outcome,
        reason=reason,
        duration_s=duration,
        cost_usd=cost,
        cost_source="rapporté par l'adaptateur" if cost is not None else "non rapporté",
        unpriced_tokens=unpriced,
        actions=tuple(actions),
        deliverable=str(workbench),
        model=model,
        steps=tuple(journal.steps),
        night=_session_night(sessions),
        night_s=0.0 if any(session.day == 2 for session in sessions) else None,
        sessions=tuple(sessions),
    )


def _session_night(sessions: Sequence[SoloSession]) -> str:
    """The solo agent's night, in words — empty if it had none."""
    next_day = next((session for session in sessions if session.day == 2), None)
    if next_day is None:
        return ""
    eve = sessions[sessions.index(next_day) - 1]
    closed = "en plein travail" if eve.ending == ENDING_NIGHT else "après avoir rendu la main"
    return f"session fermée le soir {closed}, puis rouverte le lendemain — la même conversation"


#: What the person reads of an ending: two questions, each a judgment of the model. They
#: spell out what yields **yes** and what yields **no** — the lesson of the rubric's judged
#: lines (`maestro.scenarios.rubric`).
SYSTEM_WAITS = (
    "Tu lis le dernier message qu'un assistant a adressé à une personne qui lui a confié "
    "un projet et qui ne sait pas programmer. Tu juges une seule chose : l'assistant "
    "attend-il d'elle une réponse avant de poursuivre ?\n"
    "C'est oui s'il lui pose une question, lui demande une décision, une information, une "
    "confirmation ou son accord pour continuer. C'est non s'il ne lui demande rien : il "
    "rend compte, dit ce qu'il a fait, ce qu'il reste à faire, ou que le travail est fini, "
    "sans rien attendre d'elle.\n" + ANSWER_FORMAT
)
SYSTEM_DONE = (
    "Tu lis le dernier message qu'un assistant a adressé à une personne qui lui a confié "
    "un projet. Tu juges une seule chose : l'assistant y dit-il que le projet demandé est "
    "terminé ?\n"
    "C'est oui s'il présente le travail comme achevé et livré, même s'il suggère des "
    "améliorations facultatives. C'est non s'il dit qu'il reste du travail, qu'il s'est "
    "arrêté en chemin, qu'une partie n'est pas faite, ou s'il ne dit pas où il en est.\n"
    + ANSWER_FORMAT
)

#: What the reading sees of the last message: its end, which says where the agent stands.
ENDING_READ_MAX = 6000


def read_ending(reader: Reader, agent_report: str) -> str:
    """What the person reads in the ending of a session: done, a question, or under way.

    Two judgments, never a lexicon (#746): the question first — a session that asks for
    the go-ahead to continue awaits an answer, even if it says the rest is done —, then the
    ending. A judge that abstains is not worth a « yes »: an unreadable ending reads « under
    way », and the person nudges.
    """
    text = agent_report.strip()[-ENDING_READ_MAX:]
    prompt = f"Le dernier message de l'assistant :\n<message>{text}</message>"
    waits = reader.judge(SYSTEM_WAITS, prompt)
    if waits.readable and waits.affirmed:
        return READING_QUESTION
    done = reader.judge(SYSTEM_DONE, prompt)
    if done.readable and done.affirmed:
        return READING_DONE
    return READING_UNDER_WAY


# --- What is compared -------------------------------------------------------


@dataclass(frozen=True)
class Measure:
    """A quantity over the counted trials of one side: its median and its range."""

    values: tuple[float, ...]

    @property
    def median(self) -> float:
        return float(statistics.median(self.values))

    @property
    def minimum(self) -> float:
        return min(self.values)

    @property
    def maximum(self) -> float:
        return max(self.values)

    @property
    def spread(self) -> float | None:
        """The range relative to the median — `None` on a single trial, or a zero median."""
        if len(self.values) < 2 or self.median == 0:
            return None
        return (self.maximum - self.minimum) / self.median

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": len(self.values),
            "mediane": round(self.median, 4),
            "min": round(self.minimum, 4),
            "max": round(self.maximum, 4),
            "dispersion": None if self.spread is None else round(self.spread, 4),
            "valeurs": [round(v, 4) for v in self.values],
        }


def measure(values: Iterable[float | None]) -> Measure | None:
    """The measure of the known values — `None` when none is known."""
    known = tuple(float(v) for v in values if v is not None)
    return Measure(known) if known else None


#: The compared quantities, in the order of the report.
QUANTITY_DURATION = "duree_s"
QUANTITY_COST = "cout_usd"
QUANTITY_ACTIONS = "gestes"
QUANTITY_LINES_MET = "lignes_tenues"
#: The acceptance criteria met (#1513) — what, together with the actions, the go/no-go
#: expects of Maestro on a long project (docs/48).
QUANTITY_CRITERIA_MET = "criteres_tenus"
QUANTITIES: tuple[str, ...] = (
    QUANTITY_DURATION,
    QUANTITY_COST,
    QUANTITY_ACTIONS,
    QUANTITY_LINES_MET,
    QUANTITY_CRITERIA_MET,
)


@dataclass(frozen=True)
class Comparison:
    """The comparative bench, played once: the goal, and each trial on each side."""

    timestamp: str
    goal: Goal
    trials: tuple[Trial, ...]
    replay: bool = False

    def sides(self) -> tuple[str, ...]:
        """The sides, in the order they were played."""
        seen: list[str] = []
        for trial in self.trials:
            if trial.side not in seen:
                seen.append(trial.side)
        return tuple(seen)

    def of_side(self, side: str) -> tuple[Trial, ...]:
        return tuple(t for t in self.trials if t.side == side)

    def counted(self, side: str) -> tuple[Trial, ...]:
        return tuple(t for t in self.of_side(side) if t.counts)

    def measures(self, side: str) -> dict[str, Measure | None]:
        """The quantities of one side, over its counted trials."""
        counted = self.counted(side)
        return {
            QUANTITY_DURATION: measure(t.duration_s for t in counted),
            QUANTITY_COST: measure(t.cost_usd for t in counted),
            QUANTITY_ACTIONS: measure(
                None if t.actions is None else len(t.actions) for t in counted
            ),
            QUANTITY_LINES_MET: measure(
                None if t.rubric is None else t.rubric.met_count for t in counted
            ),
            QUANTITY_CRITERIA_MET: measure(
                None if t.coverage is None or not t.coverage.judged_count else t.coverage.met_count
                for t in counted
            ),
        }

    @property
    def played(self) -> bool:
        """Was at least one trial counted?"""
        return any(t.counts for t in self.trials)

    def side_criteria(self, side: str) -> dict[str, Mapping[str, int]]:
        """Criterion by criterion: how many counted trials meet it, out of how many judged."""
        coverages = [t.coverage for t in self.counted(side) if t.coverage is not None]
        return counts_by_criterion(coverages, self.goal.criteria)

    def to_dict(self) -> dict[str, Any]:
        return {
            "horodatage": self.timestamp,
            "objectif": {
                "nom": self.goal.name,
                "titre": self.goal.title,
                "message": self.goal.message,
                "choix": list(self.goal.choices),
                "axes": list(self.goal.axes),
                "criteres": list(self.goal.criteria),
                "reponses": list(self.goal.answers),
                "jour_s": self.goal.day_s,
            },
            "rejeu": self.replay,
            "cotes": {
                side: {
                    "passages": len(self.of_side(side)),
                    "comptes": len(self.counted(side)),
                    "aboutis": sum(1 for t in self.of_side(side) if t.outcome == COMPLETED),
                    "mesures": {
                        name: None if measured is None else measured.to_dict()
                        for name, measured in self.measures(side).items()
                    },
                    "grille": _side_rubric(self.counted(side), self.goal.axes),
                    "criteres": self.side_criteria(side),
                }
                for side in self.sides()
            },
            "rapports": _ratios(self),
            "passages": [t.to_dict() for t in self.trials],
        }


def _side_rubric(trials: Sequence[Trial], axes: Sequence[str]) -> dict[str, dict[str, int]]:
    """Line by line: how many trials meet it, out of how many that judged it."""
    count: dict[str, dict[str, int]] = {}
    for axis in axes:
        lines = [t.rubric.line(axis) for t in trials if t.rubric is not None]
        judged = [line for line in lines if line is not None and line.judged]
        count[axis] = {"tenues": sum(1 for line in judged if line.met), "jugees": len(judged)}
    return count


def _not_applicable_axes(comparison: Comparison) -> set[str]:
    """The lines the person excluded: not applicable in every counted rubric (#1681).

    They are neither met nor missed: the report does not count them in what a side could
    meet.
    """
    rubrics = [
        t.rubric for s in comparison.sides() for t in comparison.counted(s) if t.rubric is not None
    ]
    not_applicable: set[str] = set()
    for axis in comparison.goal.axes:
        lines = [line for rubric in rubrics if (line := rubric.line(axis)) is not None]
        if lines and all(line.state == NOT_APPLICABLE for line in lines):
            not_applicable.add(axis)
    return not_applicable


def _ratios(comparison: Comparison) -> dict[str, float | None]:
    """The ratio of the medians, Maestro over the solo agent — when both sides have them."""
    if SIDE_MAESTRO not in comparison.sides() or SIDE_SOLO not in comparison.sides():
        return {}
    maestro, solo = comparison.measures(SIDE_MAESTRO), comparison.measures(SIDE_SOLO)
    ratios: dict[str, float | None] = {}
    for name in QUANTITIES:
        one, other = maestro[name], solo[name]
        ratios[name] = (
            None
            if one is None or other is None or other.median == 0
            else round(one.median / other.median, 4)
        )
    return ratios


# --- The report -------------------------------------------------------------


def write(comparison: Comparison, *, root: Path | None = None) -> Path:
    """Writes `rapport.md` and `rapport.json` and returns the folder of the trial."""
    folder = (root or REPORTS_ROOT) / comparison.timestamp
    folder.mkdir(parents=True, exist_ok=True)
    (folder / JSON_FILE).write_text(
        json.dumps(comparison.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (folder / MARKDOWN_FILE).write_text(to_markdown(comparison), encoding="utf-8")
    return folder


def to_markdown(comparison: Comparison) -> str:
    """The readable report: the sides side by side, the rubric, then each trial."""
    goal, sides = comparison.goal, comparison.sides()
    ratios = _ratios(comparison)
    header, separator = (" | maestro / seul |", " | --- |") if ratios else (" |", " |")
    lines = [
        f"# Banc comparatif — {goal.title} — {comparison.timestamp}",
        "",
        f"Objectif `{goal.name}` · "
        + " · ".join(f"{side} : {len(comparison.of_side(side))} passage(s)" for side in sides)
        + (" · livrables rejoués seulement" if comparison.replay else ""),
        "",
        "## Les côtés, côte à côte",
        "",
        "| | " + " | ".join(sides) + header,
        "| --- | " + " | ".join("---" for _ in sides) + separator,
    ]
    lines.append(
        "| Passages comptés | "
        + " | ".join(
            f"{len(comparison.counted(s))}/{len(comparison.of_side(s))}, "
            f"{sum(1 for t in comparison.of_side(s) if t.outcome == COMPLETED)} abouti(s)"
            for s in sides
        )
        + (" | |" if ratios else " |")
    )
    not_applicable = _not_applicable_axes(comparison)
    rows = {
        QUANTITY_DURATION: ("Durée active" if goal.day_s else "Durée", _duration),
        QUANTITY_COST: ("Coût", _dollars),
        QUANTITY_ACTIONS: ("Gestes de la personne", _number),
        QUANTITY_LINES_MET: (
            f"Lignes tenues (sur {len(goal.axes) - len(not_applicable)})",
            _number,
        ),
    }
    if goal.criteria:
        rows[QUANTITY_CRITERIA_MET] = (f"Critères tenus (sur {len(goal.criteria)})", _number)
    floors = {s for s in sides if any(t.floor_cost for t in comparison.counted(s))}
    for quantity, (label, form) in rows.items():
        cells = [
            ("≥ " if quantity == QUANTITY_COST and s in floors else "")
            + _measure_in_words(comparison.measures(s)[quantity], form)
            for s in sides
        ]
        end = ""
        if ratios:
            ratio = ratios.get(quantity)
            end = f" | {'—' if ratio is None else f'{ratio:.2f}'}"
        lines.append(f"| {label} | " + " | ".join(cells) + end + " |")
    lines += [
        "",
        "Médiane sur les passages comptés, puis l'étendue (du plus petit au plus grand) et "
        "son rapport à la médiane. Un passage empêché n'entre dans aucune médiane."
        + (
            " Un coût précédé de « ≥ » est un plancher : des tokens consommés n'ont pas de "
            "prix, ceux d'une session coupée avant son résultat."
            if floors
            else ""
        ),
        "",
        "## La grille, ligne par ligne",
        "",
        "| Ligne | " + " | ".join(sides) + " |",
        "| --- | " + " | ".join("---" for _ in sides) + " |",
    ]
    by_side = {s: _side_rubric(comparison.counted(s), goal.axes) for s in sides}
    for axis in goal.axes:
        cells = [
            f"{by_side[s][axis]['tenues']}/{by_side[s][axis]['jugees']}"
            if by_side[s][axis]["jugees"]
            else "sans objet"
            if axis in not_applicable
            else "non jugée"
            for s in sides
        ]
        lines.append(f"| {LABELS[axis]} | " + " | ".join(cells) + " |")
    if goal.criteria:
        lines += _criteria_to_markdown(comparison)
    lines += ["", "## Passage par passage", ""]
    for trial in comparison.trials:
        lines += _trial_to_markdown(trial)
    return "\n".join(lines).rstrip() + "\n"


def _criteria_to_markdown(comparison: Comparison) -> list[str]:
    """The acceptance criteria, one by one: how many trials on each side meet them."""
    sides = comparison.sides()
    by_side = {s: comparison.side_criteria(s) for s in sides}
    lines = [
        "",
        "## Les critères d'acceptation, un par un",
        "",
        "Jugés par un modèle sur le livrable cloné, en lecture seule "
        "(`maestro.scenarios.criteria_coverage`) : tenus sur jugés. Un critère que le juge n'a pas "
        "pu trancher ne compte ni pour ni contre.",
        "",
        "| Critère | " + " | ".join(sides) + " |",
        "| --- | " + " | ".join("---" for _ in sides) + " |",
    ]
    for rank, criterion in enumerate(comparison.goal.criteria, start=1):
        key = f"C{rank}"
        cells = [
            f"{by_side[s][key]['tenus']}/{by_side[s][key]['juges']}"
            if by_side[s][key]["juges"]
            else "non jugé"
            for s in sides
        ]
        lines.append(f"| {key} — {_cell(criterion, 160)} | " + " | ".join(cells) + " |")
    return lines


def _trial_to_markdown(trial: Trial) -> list[str]:  # noqa: C901
    lines = [
        f"### {trial.side} · passage {trial.rank} — {trial.outcome}",
        "",
        f"- **motif** : {trial.reason}",
        f"- **durée** : {_duration(trial.duration_s)}",
        f"- **coût** : {'≥ ' if trial.floor_cost else ''}{_dollars(trial.cost_usd)} "
        f"({trial.cost_source or '—'})"
        + _cost_entries_in_words(trial.cost_entries)
        + (
            f" — un plancher : {trial.unpriced_tokens} tokens sans prix, ceux d'une "
            "session coupée avant son résultat"
            if trial.floor_cost
            else ""
        ),
    ]
    if trial.actions is not None:
        detail = _actions_in_words(trial.actions)
        lines.append(f"- **gestes de la personne** : {len(trial.actions)}{detail}")
    lines.append(f"- **livrable** : `{trial.deliverable}`")
    if trial.run_id:
        lines.append(f"- **run** : `{trial.run_id}` · projet `{trial.project_id}`")
    if trial.model:
        lines.append(f"- **modèle** : `{trial.model}`")
    if trial.night:
        lines.append(
            f"- **nuit** : {trial.night}"
            + (f" ({_duration(trial.night_s)} hors de la durée active)" if trial.night_s else "")
        )
    if trial.sessions:
        lines.append(
            "- **sessions** : "
            + " ; ".join(
                f"jour {s.day}, {s.action} → {s.ending}"
                + (f", lue « {s.reading} »" if s.reading else "")
                + f" ({_duration(s.duration_s)})"
                for s in trial.sessions
            )
        )
    if trial.sessions and trial.coverage is not None:
        lines.append(f"- **d'un trait** : {_in_one_go_in_words(trial)}")
    if trial.coverage is not None:
        lines += _coverage_to_markdown(trial.coverage)
    if trial.rubric is not None:
        rubric = trial.rubric
        lines += [
            "",
            f"**Grille** — {rubric.met_count}/{rubric.judged_count} ligne(s) tenue(s), "
            f"clone `{rubric.copy}`"
            + (f", depuis la base `{rubric.base[:12]}`" if rubric.base else ""),
            "",
            "| Ligne | État | Commande | Ce qui le dit |",
            "| --- | --- | --- | --- |",
        ]
        for line in rubric.lines:
            command = f"`{line.command}`" if line.command else "—"
            lines.append(
                f"| {LABELS[line.axis]} | {line.state} | {command} | {_cell(line.detail)} |"
            )
    if trial.steps:
        lines += ["", "<details><summary>Déroulé</summary>", ""]
        lines += [
            f"- {step.label}" + (f" — {_cell(step.detail)}" if step.detail else "")
            for step in trial.steps
        ]
        lines += ["", "</details>"]
    lines.append("")
    return lines


def _in_one_go_in_words(trial: Trial) -> str:
    """What `Trial.in_one_go` says, for whoever reads the report — and, on a no, its cause.

    The cause is read in the first session and in the coverage, never in a text of the
    agent: it is what says why the project exceeded one session (#1736). A first session
    that failed proves nothing about the project, and the report says so.
    """
    in_one_go = trial.in_one_go
    if in_one_go is None:
        return "on ne sait pas — des critères n'ont pas pu être jugés"
    if in_one_go:
        return (
            "oui — la première session l'a dit terminé, et tous les critères sont tenus : "
            "ce projet tient en une session"
        )
    first = trial.sessions[0]
    if first.ending == ENDING_FAILURE:
        return (
            "non — la première session a échoué (voir le motif) : ce passage ne dit pas si "
            "le projet dépasse une session"
        )
    return f"non — {_what_breaks_the_go(trial)} : le projet dépasse une session"


def _what_breaks_the_go(trial: Trial) -> str:
    """Why the first session did not complete the project, in words (#1736)."""
    first = trial.sessions[0]
    after = _duration(first.duration_s)
    if first.ending == ENDING_NIGHT:
        return (
            f"la première session a été fermée le soir en plein travail, après {after} : "
            "elle n'avait pas fini à la fin du premier jour"
        )
    if first.ending == ENDING_TIMEOUT:
        return f"la première session n'a pas fini dans le délai, après {after}"
    if first.reading == READING_QUESTION:
        return f"la première session a rendu la main sur une question, après {after}"
    if first.reading == READING_UNDER_WAY:
        return (
            f"la première session a rendu la main avant la fin, après {after}, sans dire "
            "le projet terminé"
        )
    coverage = trial.coverage
    assert coverage is not None  # `in_one_go` only says no on a returned ending through it
    return (
        f"la première session l'a dit terminé après {after}, mais le livrable ne tient que "
        f"{coverage.met_count} critère(s) sur {len(coverage.verdicts)}"
    )


def _coverage_to_markdown(coverage: CriteriaCoverage) -> list[str]:
    """The criteria of a trial, each with its verdict and the evidence that says so."""
    cost = f", jugement {_dollars(coverage.cost_usd)}" if coverage.cost_usd else ""
    lines = [
        "",
        f"**Critères** — {coverage.met_count}/{coverage.judged_count} tenu(s) sur "
        f"{len(coverage.verdicts)}{cost}" + (f" — {coverage.reason}" if coverage.reason else ""),
        "",
        "| Critère | État | Ce qui le dit |",
        "| --- | --- | --- |",
    ]
    lines += [
        f"| {v.key} — {_cell(v.criterion, 120)} | {v.state} | {_cell(v.evidence)} |"
        for v in coverage.verdicts
    ]
    return lines


def _cost_entries_in_words(entries: Mapping[str, float]) -> str:
    """« , dont fil 1.20 $, orchestration 0.90 $ » — nothing without a measured entry."""
    if not entries:
        return ""
    return ", dont " + ", ".join(f"{name} {_dollars(cost)}" for name, cost in entries.items())


def _actions_in_words(actions: Sequence[str]) -> str:
    """« (1 message, 9 réponses d'outillage, …) » — in the order they took place."""
    counts: dict[str, int] = {}
    for action in actions:
        counts[action] = counts.get(action, 0) + 1
    if not counts:
        return ""
    return " (" + ", ".join(f"{n} × {action}" for action, n in counts.items()) + ")"


def _measure_in_words(measured: Measure | None, form: Callable[[float | None], str]) -> str:
    if measured is None:
        return "—"
    text = form(measured.median)
    if len(measured.values) > 1:
        spread = "" if measured.spread is None else f", étendue {measured.spread:.0%} de la médiane"
        text += f" ({form(measured.minimum)} → {form(measured.maximum)}{spread})"
    return text


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes} min {rest:02d} s" if minutes else f"{rest} s"


def _dollars(usd: float | None) -> str:
    return "—" if usd is None else f"{usd:.2f} $"


def _number(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:g}"


def _cell(text: str, length: int = 300) -> str:
    """A text in a table cell: one line, no vertical bar, bounded."""
    one = " ".join(text.split()).replace("|", "\\|")
    return one if len(one) <= length else f"{one[: length - 1]}…"


# --- The command line -------------------------------------------------------


@dataclass
class _Options:
    goal: str = DEFAULT_GOAL
    trials: int = 1
    sides: list[str] = field(default_factory=list)
    timeout_s: float | None = None
    day_s: float | None = None
    axes: tuple[str, ...] | None = None
    replay: list[tuple[str, Path]] = field(default_factory=list)
    bases: dict[str, str] = field(default_factory=dict)
    list_goals: bool = False

    @property
    def timeout(self) -> float:
        """The timeout of a trial, once the goal is read (`main` resolves it)."""
        return TRIAL_TIMEOUT_S if self.timeout_s is None else self.timeout_s


def main(  # noqa: C901
    argv: Sequence[str] | None = None,
    *,
    client: CountingClient | None = None,
    provider: ModelProvider | None = None,
    model: str | None = None,
    reader: Reader | None = None,
    coverage_judge: CoverageJudge | None = None,
    restart: Callable[[], str] | None = None,
    workshop: Workshop | None = None,
    workstation: BenchWorkstation | None = None,
    reports_root: Path | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Entry point: see the module header for the options and the codes.

    `client`, `provider`, `model`, `reader`, `coverage_judge`, `restart`, `workshop`,
    `workstation`, `reports_root`, `clock` and `sleep` are injectable **for tests**: a
    fake API, a fake provider, fake judges, an API that is not cut, throwaway folders, no
    real waiting. An injected workshop does not apply the workstation's retention
    (`projects.retain_on_workstation`).
    """
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        options = _options(list(sys.argv[1:] if argv is None else argv))
        if options.list_goals:
            for name in known_goals():
                print(f"{name}  {load_goal(name).title}", file=out)
            return CODE_WRITTEN
        goal = load_goal(options.goal)
    except ValueError as refusal:
        print(f"{_USAGE}\n  {refusal}", file=err)
        return CODE_USAGE
    if options.axes is not None:
        goal = replace(goal, axes=options.axes)
    if options.day_s is not None:
        goal = replace(goal, day_s=options.day_s)
    if options.timeout_s is None:
        options.timeout_s = goal.timeout_s

    sides = tuple(s for s in SIDES if s in options.sides) if options.sides else SIDES
    if SIDE_MAESTRO in sides and not options.replay:
        client = client or CountingClient(
            HTTPTransport(local_base()), model_timeout_s=options.timeout
        )
        if not client.health():
            print(
                f"Banc refusé : l'API de la Control Tower ne répond pas sur {local_base()} — "
                "le côté Maestro passe par le fil réel, il faut donc qu'elle soit allumée.\n"
                f"  Démarrer d'abord : {PRELIMINARY_ACTION}",
                file=err,
            )
            return CODE_API_SILENT

    if workshop is None:
        workshop = Workshop.reserve(current_timestamp())
        retain_on_workstation(lambda line: print(line, file=out))
    judge = ModelJudge()
    reader = reader or judge
    coverage_judge = coverage_judge or ModelCoverageJudge()
    workstation = workstation or BenchWorkstation(clock=clock, sleep=sleep)
    # The lines the person excludes depend only on their choices: one reading holds for
    # both sides, which are thus judged on the same rubric (#1681).
    excluded = excluded_lines(reader, goal.choices, goal.axes)

    if options.replay:
        trials = _replay_deliverables(
            options.replay,
            options.bases,
            goal,
            workshop,
            reader,
            coverage_judge,
            workstation,
            out,
            excluded,
        )
        comparison = Comparison(workshop.trial, goal, trials, replay=True)
    else:
        print(_announce(goal, sides, options, workshop), file=out)

        def record(so_far: tuple[Trial, ...]) -> None:
            write(Comparison(workshop.trial, goal, so_far), root=reports_root)

        trials = _play_trials(
            goal,
            sides,
            options,
            client=client,
            provider=provider,
            model=model,
            reader=reader,
            judge=judge,
            coverage_judge=coverage_judge,
            restart=restart,
            workshop=workshop,
            workstation=workstation,
            clock=clock,
            sleep=sleep,
            out=out,
            record=record,
            excluded=excluded,
        )
        comparison = Comparison(workshop.trial, goal, trials)

    folder = write(comparison, root=reports_root)
    print(f"\nRapport : {folder / MARKDOWN_FILE}", file=out)
    print(
        f"Projets et livrables conservés sous {workshop.root} — ce sont les pièces du passage.",
        file=out,
    )
    return CODE_WRITTEN if comparison.played else CODE_NO_TRIAL


def _announce(goal: Goal, sides: Sequence[str], options: _Options, workshop: Workshop) -> str:
    """The header of the trial: what is about to be played, and what it should cost (#1512)."""
    estimates = [
        f"~{goal.estimated_cost_usd[s]:.0f} $ par passage côté {s}"
        for s in sides
        if s in goal.estimated_cost_usd
    ]
    total = sum(goal.estimated_cost_usd.get(s, 0.0) for s in sides) * options.trials
    cost = (
        f"coût attendu {' et '.join(estimates)}, soit ~{total:.0f} $ pour {options.trials} "
        "passage(s) — le vrai modèle"
        if estimates
        else "coût attendu non renseigné — le vrai modèle"
    )
    days = f" · un jour de {goal.day_s:g} s, puis la nuit, puis le lendemain" if goal.day_s else ""
    return (
        f"Banc comparatif — {goal.title} · {', '.join(sides)} · "
        f"{options.trials} passage(s) par côté · délai {options.timeout:g} s par passage"
        f"{days} · atelier {workshop.root}\n  {cost}"
    )


def _play_trials(
    goal: Goal,
    sides: Sequence[str],
    options: _Options,
    *,
    client: CountingClient | None,
    provider: ModelProvider | None,
    model: str | None,
    reader: Reader,
    judge: Judge,
    coverage_judge: CoverageJudge,
    workshop: Workshop,
    workstation: BenchWorkstation,
    clock: Callable[[], float],
    sleep: Callable[[float], None],
    out: TextIO,
    record: Callable[[tuple[Trial, ...]], None] = lambda _trials: None,
    restart: Callable[[], str] | None = None,
    excluded: Excluded | None = None,
) -> tuple[Trial, ...]:
    """The trials, sides **alternated**: a drift of the provider weighs on both.

    The report is written **after each trial** (`record`): the solo agent has no
    guardrail, and a `taskkill` like C2's (#1502) would kill the bench with it — what was
    measured before must survive it.
    """
    trials: list[Trial] = []
    for rank in range(1, options.trials + 1):
        for side in sides:
            print(f"— {side} · passage {rank}/{options.trials}", file=out)
            journal = Journal(echo=lambda step: print(_live(step), file=out))
            if side == SIDE_MAESTRO:
                assert client is not None  # checked by `main` before playing
                counter = _fresh_client(client)
                trial = play_maestro(
                    goal,
                    rank=rank,
                    client=counter,
                    workshop=workshop,
                    judge=judge,
                    journal=journal,
                    timeout_s=options.timeout,
                    clock=clock,
                    sleep=sleep,
                    restart=restart,
                )
            else:
                provider, model = _provider_and_model(provider, model)
                trial = play_solo(
                    goal,
                    rank=rank,
                    workshop=workshop,
                    provider=provider,
                    model=model,
                    journal=journal,
                    timeout_s=options.timeout,
                    clock=clock,
                    reader=reader,
                )
            print(f"  {trial.outcome} — {trial.reason}", file=out)
            if trial.counts:
                trial = _replay_deliverable(
                    trial,
                    goal,
                    workshop,
                    reader,
                    coverage_judge,
                    workstation,
                    journal,
                    excluded=excluded,
                )
            trials.append(trial)
            record(tuple(trials))
    return tuple(trials)


def _fresh_client(client: CountingClient) -> CountingClient:
    """The same client, its actions reset to zero: each trial counts its own."""
    client.actions = []
    return client


def _provider_and_model(
    provider: ModelProvider | None, model: str | None
) -> tuple[ModelProvider, str]:
    """The solo agent's provider and model — the workstation's, as for Maestro."""
    if provider is not None and model:
        return provider, model
    from maestro.config import load_settings
    from maestro.providers.factory import default_model, provider_from_settings

    settings = load_settings()
    provider = provider or provider_from_settings(settings)
    return provider, model or provider.modele_configure or default_model(settings)


def _replay_deliverable(
    trial: Trial,
    goal: Goal,
    workshop: Workshop,
    reader: Reader,
    coverage_judge: CoverageJudge,
    workstation: BenchWorkstation,
    journal: Journal,
    base: str = "",
    excluded: Excluded | None = None,
) -> Trial:
    """The deliverable of a trial replayed on a clean clone, and the transcript that did it.

    Then, when the goal has criteria (#1513), their coverage judged on that same clone —
    what the project committed, or its folder when nobody asked for it under Git. `base`
    is the commit a deliverable replayed on an existing repository starts from, and
    `excluded` the lines the person excluded, read once for all sides.
    """
    rubric = replay(
        Path(trial.deliverable),
        workshop.folder(f"{trial.side}-{trial.rank}-clone"),
        choices=goal.choices,
        reader=reader,
        workstation=workstation,
        axes=goal.axes,
        trace=journal.note,
        versioned=goal.versioning,
        base=base,
        excluded=excluded,
    )
    coverage = _cover(rubric, goal, coverage_judge, journal) if goal.criteria else None
    return replace(trial, rubric=rubric, coverage=coverage, steps=tuple(journal.steps))


def _cover(rubric: Rubric, goal: Goal, judge: CoverageJudge, journal: Journal) -> CriteriaCoverage:
    """The criteria judged on the rubric's clone — unjudged if there was no clone."""
    clone = Path(rubric.copy)
    if not (clone / ".git").exists():
        reason = rubric.lines[0].detail if rubric.lines else "le livrable n'a pas été cloné"
        coverage = unjudged(goal.criteria, f"rien à lire : {reason}")
    else:
        coverage = judge.cover(clone, goal.criteria)
    journal.note(
        "critères jugés sur le livrable",
        f"{coverage.met_count}/{coverage.judged_count} tenu(s) sur {len(coverage.verdicts)}"
        + (f" — {coverage.reason}" if coverage.reason else ""),
    )
    return coverage


def _replay_deliverables(
    deliverables: Sequence[tuple[str, Path]],
    bases: Mapping[str, str],
    goal: Goal,
    workshop: Workshop,
    reader: Reader,
    coverage_judge: CoverageJudge,
    workstation: BenchWorkstation,
    out: TextIO,
    excluded: Excluded | None = None,
) -> tuple[Trial, ...]:
    """`--rejouer`: the rubric alone, on deliverables that already exist — each against
    the base of its side, if it has one (`--base`)."""
    trials: list[Trial] = []
    ranks: dict[str, int] = {}
    for side, repository in deliverables:
        ranks[side] = ranks.get(side, 0) + 1
        base = bases.get(side, "")
        print(f"— {side} · livrable {repository}" + (f" depuis {base}" if base else ""), file=out)
        journal = Journal(echo=lambda step: print(_live(step), file=out))
        trial = Trial(
            side=side,
            rank=ranks[side],
            outcome=COMPLETED,
            reason="livrable rejoué",
            deliverable=str(repository),
        )
        trials.append(
            _replay_deliverable(
                trial,
                goal,
                workshop,
                reader,
                coverage_judge,
                workstation,
                journal,
                base,
                excluded=excluded,
            )
        )
    return tuple(trials)


#: What a step takes on screen during the trial: one line.
LIVE_STEP_MAX = 240


def _live(step: Step) -> str:
    line = f"{step.label} — {step.detail}" if step.detail else step.label
    line = " ".join(line.split())
    if len(line) > LIVE_STEP_MAX:
        line = line[:LIVE_STEP_MAX].rstrip() + "…"
    return f"    · {line}"


#: The options that take a value.
_OPTION_NAMES = (
    "--objectif",
    "--passages",
    "--cote",
    "--delai",
    "--jour",
    "--axes",
    "--rejouer",
    "--base",
)


def _options(args: list[str]) -> _Options:  # noqa: C901
    """Reads the command line — raises `ValueError` with its reason on any deviation."""
    options = _Options()
    rest = list(args)
    while rest:
        arg = rest.pop(0)
        name, equals, value = arg.partition("=")
        if arg == "--liste":
            options.list_goals = True
            continue
        if name not in _OPTION_NAMES:
            raise ValueError(f"argument inconnu : {arg}")
        if not equals:
            if not rest:
                raise ValueError(f"{name} attend une valeur")
            value = rest.pop(0)
        if name == "--objectif":
            options.goal = value
        elif name == "--passages":
            options.trials = _positive_int(name, value)
        elif name == "--cote":
            for side in (v.strip() for v in value.split(",") if v.strip()):
                if side not in SIDES:
                    raise ValueError(f"--cote attend {' ou '.join(SIDES)} (reçu : {side!r})")
                options.sides.append(side)
        elif name == "--delai":
            options.timeout_s = _seconds(name, value)
        elif name == "--jour":
            options.day_s = _seconds(name, value)
        elif name == "--axes":
            axes = tuple(v.strip() for v in value.split(",") if v.strip())
            unknown = [axis for axis in axes if axis not in AXES]
            if not axes or unknown:
                raise ValueError(f"--axes attend des lignes de la grille parmi : {', '.join(AXES)}")
            options.axes = tuple(axis for axis in AXES if axis in axes)
        elif name == "--base":
            side, separated, commit = value.partition("=")
            if not separated or not side.strip() or not commit.strip():
                raise ValueError("--base attend <côté>=<commit>")
            options.bases[side.strip()] = commit.strip()
        else:
            side, separated, repository = value.partition("=")
            if not separated or not side.strip() or not repository.strip():
                raise ValueError("--rejouer attend <côté>=<dépôt>")
            options.replay.append((side.strip(), Path(repository.strip())))
    replayed = {side for side, _ in options.replay}
    orphans = sorted(side for side in options.bases if side not in replayed)
    if orphans:
        raise ValueError(
            f"--base ne vaut que pour un livrable rejoué : aucun --rejouer pour "
            f"{', '.join(orphans)}"
        )
    return options


def _positive_int(name: str, raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} attend un entier (reçu : {raw!r})") from exc
    if value < 1:
        raise ValueError(f"{name} doit être ≥ 1 (reçu : {raw!r})")
    return value


def _seconds(name: str, raw: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} attend un nombre de secondes (reçu : {raw!r})") from exc
    if value <= 0:
        raise ValueError(f"{name} doit être > 0 (reçu : {raw!r})")
    return value


if __name__ == "__main__":
    raise SystemExit(main())
