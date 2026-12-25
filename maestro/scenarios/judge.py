"""What is judged on a **sentence** or on **relevance**: a model judges (#746, #1512).

The comparative bench judges this way the end of a session (is it waiting for someone? has it
finished?) and three lines of its rubric — CI, commit convention, followed tooling
(`maestro.scenarios.rubric`): the caller writes its question (`ModelJudge.judge`), this
module holds its shape and its asymmetry. None of these questions is settled by a
list of words.

That is rule #746, applied literally here. Looking for « plafond » or « budget »
in an answer would say green to *« je ne sais pas si c'est un plafond »* and red to
*« il s'est arrêté parce qu'il avait dépensé tout ce qu'on lui avait alloué »* —
whereas the second names the cause and the first does not. A lexicon recognizes
words, never a meaning, and it errs **both ways** (#585, #749).

Hence a judge that is a model call, with the asymmetry of every judgment in the
repository: **what is not understood is never worth an agreement** (`orchestration`).
An unreachable or out-of-contract judge does not answer "no" — it answers "I could
not judge", which the bench files as an impediment. Confusing the two would pass a
quota outage off as a product defect.

## The answer contract: two headers, not JSON

`VERDICT:` then `POURQUOI:`. It is the stance of `generation_agent` (#487) and its
argument holds as is here: the repository already carries three parsers of JSON
objects produced by a model, and adding a fourth for **two flat fields** would mean
paying for a parser in exchange for a more fragile format.

⚠ Reading « oui » in a field the model was asked to fill is not a lexicon: it is a
**shape** — the same as reading `verdict` in a JSON object. What would be a lexicon
is looking for these words in the **product's** answer, and that is precisely what
this module exists not to do.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from maestro.config import Settings, load_settings
from maestro.providers.base import ModelProvider

#: The header that carries the verdict, and the one that carries its reason.
VERDICT_MARKER = "VERDICT:"
WHY_MARKER = "POURQUOI:"

#: The two allowed verdict values. A third value, or none, counts as
#: "unreadable": the judge abstains instead of deciding at random.
VERDICT_YES = "oui"
VERDICT_NO = "non"

_VERDICT_LINE = re.compile(rf"^\s*{VERDICT_MARKER}\s*(?P<value>\S+)", re.MULTILINE)
_WHY_LINE = re.compile(rf"^\s*{WHY_MARKER}\s*(?P<text>.*)$", re.MULTILINE)

#: The answer format, shared by every judgment: two lines, and nothing else.
#: Written once, because a second template would end up drifting from the
#: first — and `opinion_from` reads them all.
ANSWER_FORMAT = (
    f"Réponds par exactement deux lignes :\n"
    f"{VERDICT_MARKER} {VERDICT_YES} ou {VERDICT_NO}\n"
    f"{WHY_MARKER} une phrase qui dit ce qui te fait trancher."
)


@dataclass(frozen=True)
class Opinion:
    """What the judge returns: its verdict, its reason, and whether it could judge.

    `readable` at `False` covers the three ways of having no opinion — unreachable
    provider, silent provider, out-of-contract answer. `affirmed` is then `False`
    without meaning "no": the bench is what translates the abstention into an
    impediment.
    """

    affirmed: bool
    why: str
    readable: bool = True


class Judge(Protocol):
    """What the bench asks of a judge — and nothing more."""

    def judge(self, system: str, prompt: str) -> Opinion: ...


class ModelJudge:
    """The real judge: one call to the configured provider, one opinion back.

    The provider is resolved **lazily**, as in `RepondeurModele` and
    `RepondeurOrchestration`: building the judge costs nothing and raises no
    configuration error, which a trial with no judgment to make depends on.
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

    def judge(self, system: str, prompt: str) -> Opinion:
        """A judgment whose question the caller writes, in the module's shape (#1512).

        The comparative bench judges three lines of its rubric this way — CI, commit
        convention, followed tooling (`maestro.scenarios.rubric`) —, with the same
        asymmetry: an unreachable judge abstains.
        """
        return self._judge(system, prompt)

    def draft(self, system: str, prompt: str) -> str:
        """A free answer from the judgment model — raises if the provider does not answer (#1512).

        What the comparative bench asks for to read, in a deliverable, the commands
        it declares (`maestro.scenarios.rubric`). The caller reads the answer and is
        accountable for it: nothing is interpreted here.
        """
        provider, model = self._resolved()
        return asyncio.run(provider.generate(prompt, model=model, system_prompt=system))

    def _judge(self, system: str, prompt: str) -> Opinion:
        """The call, and the two ways of having **no** opinion.

        Written once for every judgment: the distinction that matters — an
        unreachable judge abstains instead of answering "no" — must not depend on
        the question asked. It is the module's asymmetry, and two copies would end
        up keeping it in only one.
        """
        try:
            provider, model = self._resolved()
        except Exception as failure:  # configuration, quota, unknown provider
            return Opinion(affirmed=False, why=f"juge indisponible : {failure}", readable=False)
        try:
            text = asyncio.run(provider.generate(prompt, model=model, system_prompt=system))
        except Exception as failure:
            return Opinion(affirmed=False, why=f"juge injoignable : {failure}", readable=False)
        return opinion_from(text)

    def _resolved(self) -> tuple[ModelProvider, str]:
        """The judgment's provider and model — those of the workstation configuration."""
        from maestro.providers.factory import default_model, provider_from_settings

        settings = self._settings or load_settings()
        if self._provider is None:
            factory = self._factory or provider_from_settings
            self._provider = factory(settings)
        if self._model is None:
            self._model = self._provider.modele_configure or default_model(settings)
        return self._provider, self._model


def opinion_from(text: str) -> Opinion:
    """The opinion read in the judge's answer — out of contract means **abstention**.

    Neither « oui » nor « non » by default: a judge that did not answer in the
    requested shape did not judge, and lending its silence a verdict is exactly what
    the module's asymmetry forbids.
    """
    found = _VERDICT_LINE.search(text or "")
    if found is None:
        return Opinion(
            affirmed=False,
            why=f"verdict illisible : {(text or '').strip()[:200]}",
            readable=False,
        )
    value = found.group("value").strip().strip(".,;:").lower()
    if value not in (VERDICT_YES, VERDICT_NO):
        return Opinion(
            affirmed=False,
            why=f"verdict hors contrat : {value!r}",
            readable=False,
        )
    reason = _WHY_LINE.search(text or "")
    return Opinion(
        affirmed=value == VERDICT_YES,
        why=(reason.group("text").strip() if reason is not None else "").strip()
        or "sans raison donnée",
    )
