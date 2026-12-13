"""What a trial on the real stack produces: one verdict per check, and what it takes to reread it.

A trial is a saved exercise (`maestro.scenarios.exercice`, whose state reopens through
`start.sh --etat-banc`) or a trial of the comparative bench. Inert objects — they describe and
serialize, they touch neither the disk nor the API. That is what lets a report's shape be judged
without playing anything.

**Two verdicts, not three.** A check that could not be played is not green, just like a check that
failed. What tells them apart must still not be lost, because they are not repaired the same way:
`ScenarioResult.impeded` carries it next to the reason, and the report says it in words. A grey
zone in the **verdict** would let a "neither green nor red" pass for a green.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from maestro.lecture import OUTIL_SHELL

#: The scenario did what it was asked to do, and its oracle observed it.
VERDICT_GREEN = "vert"
#: It did not, or the bench could not carry it as far as its oracle.
VERDICT_RED = "rouge"


def timestamp() -> str:
    """A trial's timestamp — the format of a tooling run identifier.

    `20260922-143012`: sortable in lexical order, with no separator a folder name
    would refuse on Windows. It is the same convention as `RUN_ID` in
    `scripts/orchestrate/run.sh`, because both name the same thing — a dated trial
    found again at a glance.
    """
    return datetime.now().strftime("%Y%m%d-%H%M%S")


@dataclass(frozen=True)
class Step:
    """A step of the run-through: what the bench did, and what it saw.

    It is the verdict's evidence. A red without its run-through would force replaying
    the bench to learn where it stopped — that is, paying the model again.
    """

    label: str
    detail: str = ""

    def to_dict(self) -> dict[str, str]:
        """The step as JSON — the report's shape."""
        return {"libelle": self.label, "detail": self.detail}


@dataclass
class Journal:
    """A scenario's run-through, as it is being written."""

    steps: list[Step] = field(default_factory=list)
    #: Who sees each step **as it is written** — the bench's output.
    #: The report is written only at the end: a killed trial leaves none, and its
    #: run-through, settled approvals included, survives only on screen (#1365).
    echo: Callable[[Step], None] | None = field(default=None, compare=False, repr=False)

    def note(self, label: str, detail: str = "") -> None:
        """Records a step."""
        step = Step(label=label, detail=detail)
        self.steps.append(step)
        if self.echo is not None:
            self.echo(step)


@dataclass(frozen=True)
class Outcome:
    """What a scenario returns at the end of its run-through.

    `reason` says **why** — why it is green, why it is red — and it is mandatory
    both ways: a green without a reason cannot be disputed, which is exactly what
    is wrong with a review ticked without evidence.
    """

    verdict: str
    reason: str
    run_id: str = ""
    cost_usd: float | None = None
    impeded: bool = False

    @property
    def green(self) -> bool:
        """Is the oracle satisfied?"""
        return self.verdict == VERDICT_GREEN


def green(reason: str, **rest: Any) -> Outcome:
    """A scenario whose oracle is satisfied."""
    return Outcome(verdict=VERDICT_GREEN, reason=reason, **rest)


def red(reason: str, **rest: Any) -> Outcome:
    """A scenario whose oracle is not satisfied."""
    return Outcome(verdict=VERDICT_RED, reason=reason, **rest)


def impeded(reason: str, **rest: Any) -> Outcome:
    """A scenario the bench could not carry as far as its oracle.

    Red, because it is not green — and flagged, because an unreachable API is not
    repaired like a product that gets it wrong.
    """
    return Outcome(verdict=VERDICT_RED, reason=reason, impeded=True, **rest)


#: The tool that turns an approval request into a **command approval**.
#: Taken from `maestro.lecture`, never rewritten: the bench counts what the
#: provider's hook suspends, and two spellings of the same tool would make a count
#: that never falls back to zero.
COMMAND_TOOL = OUTIL_SHELL


@dataclass(frozen=True)
class ScenarioResult:
    """A scenario's result: verdict, cost, duration, `run_id` — and its run-through.

    `approvals` (#1226) carries the **tool** of each request the bench settled on
    the person's behalf, in order. It belongs to the report because it is a
    **measurement**: a scenario can be green and have cost someone a dozen
    interruptions. The run-through names them one by one; counting them is what
    makes them a fact that can be compared from one trial to the next.
    """

    identifier: str
    title: str
    verdict: str
    reason: str
    duration_s: float
    run_id: str = ""
    project_id: str = ""
    root: str = ""
    cost_usd: float | None = None
    replayed: bool = False
    impeded: bool = False
    steps: tuple[Step, ...] = ()
    approvals: tuple[str, ...] = ()

    @property
    def green(self) -> bool:
        """Is this scenario green?"""
        return self.verdict == VERDICT_GREEN

    @property
    def command_approvals(self) -> int:
        """How many times a **command** was submitted to the person (#1226)."""
        return sum(1 for tool in self.approvals if tool == COMMAND_TOOL)

    def to_dict(self) -> dict[str, Any]:
        """The result as JSON — the shape `/milestone-bilan` reads (#1152)."""
        return {
            "id": self.identifier,
            "titre": self.title,
            "verdict": self.verdict,
            "motif": self.reason,
            "duree_s": round(self.duration_s, 3),
            "run_id": self.run_id,
            "projet_id": self.project_id,
            "racine": self.root,
            "cout_usd": self.cost_usd,
            "rejoue": self.replayed,
            "empechement": self.impeded,
            "arbitrages": list(self.approvals),
            "validations_de_commande": self.command_approvals,
            "etapes": [s.to_dict() for s in self.steps],
        }


@dataclass(frozen=True)
class Report:
    """A bench trial: its timestamp, and its results in the order played."""

    timestamp: str
    results: tuple[ScenarioResult, ...]

    @property
    def green(self) -> bool:
        """Are all the scenarios played green?

        A trial **without any scenario** is not green: nothing was checked, and
        answering "all is well" on an empty list is the surest way to close a
        milestone on nothing.
        """
        return bool(self.results) and all(r.green for r in self.results)

    @property
    def cost_usd(self) -> float | None:
        """What the trial cost — `None` if no run reported an amount."""
        known = [r.cost_usd for r in self.results if r.cost_usd is not None]
        return sum(known) if known else None

    @property
    def duration_s(self) -> float:
        """The sum of the scenarios' durations — the trial being sequential."""
        return sum(r.duration_s for r in self.results)

    def to_dict(self) -> dict[str, Any]:
        """The trial as JSON."""
        return {
            "horodatage": self.timestamp,
            "vert": self.green,
            "cout_usd": self.cost_usd,
            "duree_s": round(self.duration_s, 3),
            "scenarios": [r.to_dict() for r in self.results],
        }
