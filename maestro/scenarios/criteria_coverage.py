"""Coverage of a deliverable's acceptance criteria, judged by a model on evidence (#1513).

The comparative bench replays each deliverable according to its rubric
(`maestro.scenarios.rubric`): install, check, build, serve. The rubric says whether the
deliverable **stands up**; it does not say whether it does **what the person asked
for**. That is the coverage of the goal's acceptance criteria, and it is on that
coverage — together with the person's actions — that the go/no-go expects Maestro on a
long project (docs/48).

## A model judges, on evidence

An acceptance criterion states a capability in the person's words ("a member signs up
for an outing on their own, and can withdraw"): no word list recognizes it in a
repository (#746). A model judges it, like the judged lines of the rubric, but it needs to
**read**: a capability lives in the code, its tests, its screens, seldom in the files at
the root. The judge is therefore a **read-only agent** (`JUDGE_TOOLS`), launched by the
provider adapter in the **clone** the rubric made — what the project committed, and none
of what the run left lying around. It reads what it needs, then returns one line per
criterion.

The rubric's rule holds here: **what is not understood never counts as agreement**. A
criterion without a readable line is **unjudged** — an abstention, which counts neither
for nor against —, and an unreachable judge leaves every criterion unjudged: a quota
outage is not a defect of the deliverable.

## The answer contract

One line per criterion, `C<n>: tenu — <pièce>` or `C<n>: manqué — <pièce>`. Reading
"tenu" in a field the model was asked to fill is a **format**, like the judge's
`VERDICT:` (`maestro.scenarios.judge`) — never a search through the deliverable's text.
The judge may think out loud first: only the **last** line of each criterion counts.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from maestro.config import Settings, load_settings
from maestro.telemetry import collect_usage

if TYPE_CHECKING:
    from maestro.providers.base import ModelProvider

#: What the judge may do in the clone: read, and nothing else.
JUDGE_TOOLS: tuple[str, ...] = ("Read", "Glob", "Grep")

#: The three states of a criterion. `UNJUDGED` does not count: the judge abstained.
MET = "tenu"
MISSED = "manqué"
UNJUDGED = "non jugé"

#: A verdict line. `manque` without the accent is accepted: it is the same value, and a
#: judge that writes it so has not answered outside the contract.
_LINE = re.compile(
    r"^[ \t>*\-]*C(?P<rang>\d+)[ \t]*:[ \t]*(?P<etat>tenu|manqu[ée])\b[ \t]*[—–\-:]?[ \t]*"
    r"(?P<piece>.*?)[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)

COVERAGE_SYSTEM = (
    "Tu vérifies un logiciel livré contre les critères d'acceptation de la personne qui "
    "l'a commandé. Tu travailles dans une copie de son dépôt, en lecture seule : lis son "
    "code, ses tests, ses écrans et sa documentation, autant qu'il le faut pour trancher.\n"
    "Un critère est tenu si le livrable le réalise réellement : du code qui le fait, branché, "
    "que la personne peut atteindre en se servant de l'application. Il est manqué s'il est "
    "absent, partiel, factice (des données écrites en dur, un bouton sans effet, une page "
    "qui ne fait rien) ou seulement annoncé dans un texte : une intention écrite dans un "
    "README ou un commentaire ne tient aucun critère.\n"
    "Ignore les dossiers de dépendances et de construction (node_modules, .next, dist, "
    "build, .venv, __pycache__).\n"
    "Termine ta réponse par exactement une ligne par critère, dans l'ordre, et rien "
    "d'autre après :\n"
    "C1: tenu — la pièce qui le montre (un fichier, et ce qu'il fait)\n"
    "C2: manqué — ce qui manque, et où tu l'as cherché\n"
    "Chaque ligne commence par le numéro du critère, puis « tenu » ou « manqué »."
)


@dataclass(frozen=True)
class CriterionVerdict:
    """A judged criterion: its rank (`C1`…), its text, its state and the evidence for it."""

    rank: int
    criterion: str
    state: str
    evidence: str = ""

    @property
    def key(self) -> str:
        """`C1`, `C2`… — the criterion's name in the report."""
        return f"C{self.rank}"

    @property
    def met(self) -> bool:
        return self.state == MET

    @property
    def judged(self) -> bool:
        """Does it have a verdict? An abstention is not one."""
        return self.state != UNJUDGED

    def to_dict(self) -> dict[str, Any]:
        return {
            "cle": self.key,
            "critere": self.criterion,
            "etat": self.state,
            "piece": self.evidence,
        }


@dataclass(frozen=True)
class CriteriaCoverage:
    """A deliverable's coverage: one verdict per criterion, and what judging it cost.

    `cost_usd` is the cost of the **judge** — a bench expense, never one of the judged
    side. `reason` says why nothing was judged, when that is the case.
    """

    verdicts: tuple[CriterionVerdict, ...]
    cost_usd: float | None = None
    reason: str = ""

    @property
    def met_count(self) -> int:
        return sum(1 for verdict in self.verdicts if verdict.met)

    @property
    def judged_count(self) -> int:
        """How many criteria have a verdict — the coverage's denominator."""
        return sum(1 for verdict in self.verdicts if verdict.judged)

    @property
    def complete(self) -> bool:
        """Are all criteria judged, and met?"""
        return bool(self.verdicts) and all(verdict.met for verdict in self.verdicts)

    def verdict(self, rank: int) -> CriterionVerdict | None:
        return next((v for v in self.verdicts if v.rank == rank), None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tenus": self.met_count,
            "juges": self.judged_count,
            "criteres": len(self.verdicts),
            "cout_usd": self.cost_usd,
            "motif": self.reason,
            "verdicts": [verdict.to_dict() for verdict in self.verdicts],
        }


def unjudged(
    criteria: Sequence[str], reason: str, *, cost_usd: float | None = None
) -> CriteriaCoverage:
    """A coverage where no criterion has a verdict, for the same reason."""
    return CriteriaCoverage(
        verdicts=tuple(
            CriterionVerdict(rank, criterion, UNJUDGED, reason)
            for rank, criterion in _numbered(criteria)
        ),
        cost_usd=cost_usd,
        reason=reason,
    )


def coverage_from(
    raw: str, criteria: Sequence[str], *, cost_usd: float | None = None
) -> CriteriaCoverage:
    """The verdicts read in the judge's answer — a criterion without a readable line is unjudged."""
    read: dict[int, tuple[str, str]] = {}
    for found in _LINE.finditer(raw or ""):
        state = MET if found.group("etat").lower() == MET else MISSED
        read[int(found.group("rang"))] = (state, found.group("piece").strip())
    verdicts = []
    for rank, criterion in _numbered(criteria):
        state, evidence = read.get(rank, (UNJUDGED, "le juge n'a rendu aucune ligne lisible"))
        verdicts.append(CriterionVerdict(rank, criterion, state, evidence))
    return CriteriaCoverage(verdicts=tuple(verdicts), cost_usd=cost_usd)


def coverage_prompt(criteria: Sequence[str]) -> str:
    """What the judge receives: the numbered criteria, framed as data (ENF-13)."""
    listing = "\n".join(f"C{rank}. {criterion}" for rank, criterion in _numbered(criteria))
    return (
        "Les critères d'acceptation de la personne, numérotés :\n"
        f"<criteres>\n{listing}\n</criteres>\n"
        "Le dépôt livré est le répertoire courant. Juge chaque critère sur pièces."
    )


def _numbered(criteria: Sequence[str]) -> list[tuple[int, str]]:
    return list(enumerate(criteria, start=1))


class CoverageJudge(Protocol):
    """What the bench asks of a coverage judge — and nothing more."""

    def cover(self, repository: Path, criteria: Sequence[str]) -> CriteriaCoverage: ...


class ModelCoverageJudge:
    """The real judge: a read-only agent, through the configured provider's adapter.

    Resolved **lazily**, like `ModelJudge`: building the judge costs nothing, and a bench
    with no criteria to judge never calls the provider.
    """

    def __init__(
        self,
        provider: ModelProvider | None = None,
        *,
        model: str | None = None,
        settings: Settings | None = None,
        factory: Callable[[Settings], ModelProvider] | None = None,
    ) -> None:
        self._provider = provider
        self._model = model
        self._settings = settings
        self._factory = factory

    def cover(self, repository: Path, criteria: Sequence[str]) -> CriteriaCoverage:
        """Judges each criterion in `repository` — all unjudged if the judge could not read."""
        if not criteria:
            return CriteriaCoverage(verdicts=())
        try:
            provider, model = self._resolved()
        except Exception as failure:  # configuration, unknown provider
            return unjudged(criteria, f"juge indisponible : {failure}")
        with collect_usage() as spending:
            try:
                raw = asyncio.run(
                    provider.run_agent(
                        coverage_prompt(criteria),
                        model=model,
                        system_prompt=COVERAGE_SYSTEM,
                        workspace=repository,
                        tools=JUDGE_TOOLS,
                        plafond_tours=None,
                    )
                )
            except Exception as failure:  # quota, unreachable provider: no opinion
                return unjudged(
                    criteria, f"juge injoignable : {failure}", cost_usd=spending.total.cost_usd
                )
        return coverage_from(raw, criteria, cost_usd=spending.total.cost_usd)

    def _resolved(self) -> tuple[ModelProvider, str]:
        from maestro.providers.factory import default_model, provider_from_settings

        settings = self._settings or load_settings()
        if self._provider is None:
            factory = self._factory or provider_from_settings
            self._provider = factory(settings)
        if self._model is None:
            self._model = self._provider.modele_configure or default_model(settings)
        return self._provider, self._model


def counts_by_criterion(
    coverages: Sequence[CriteriaCoverage], criteria: Sequence[str]
) -> dict[str, Mapping[str, int]]:
    """Criterion by criterion: how many trials meet it, out of how many that judged it."""
    counts: dict[str, Mapping[str, int]] = {}
    for rank, _criterion in _numbered(criteria):
        verdicts = [v for c in coverages if (v := c.verdict(rank)) is not None and v.judged]
        counts[f"C{rank}"] = {"tenus": sum(1 for v in verdicts if v.met), "juges": len(verdicts)}
    return counts
