"""A task that cannot act on its provider is announced, and falls back only on consent (#1759).

A provider that does not serve `run_agent` (an OpenAI-compatible endpoint: text only) cannot
read or write the project's files, run commands or mount MCP servers. Before this lot, the
executor fell back on `generate` without a word, and the task "succeeded" with a text
deliverable. Now:

- the run asks **before** executing the task, through the human validation channel (the
  card the thread and the run view show), with what it proposes;
- the text fallback only happens when that request is approved, and it is named in the
  journal (`STATUT_TEXT_FALLBACK`);
- a refusal, or no one to ask (the guardrail's fail-safe), stops the task before any model
  call;
- a tooled provider changes nothing: no request.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from maestro.engine import OrchestrationEngine
from maestro.engine.executor import STATUT_TEXT_FALLBACK, LocalExecutor
from maestro.engine.guardrails import DemandeValidation, Guardrails
from maestro.orchestrator import Orchestrator
from maestro.orchestrator.schema import Task
from maestro.providers.base import ModelProvider
from maestro.telemetry import RunJournal

PLAN = json.dumps(
    [
        {
            "id": "ecrire-module",
            "titre": "Écrire le module",
            "description": "Créer le fichier calcul.py avec la fonction somme.",
            "competences_requises": ["python", "api"],
            "format_sortie": "Fichier Python",
            "dependances": [],
        }
    ]
)


class _Planner(ModelProvider):
    name = "planner"

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        return PLAN


class _TextOnly(ModelProvider):
    """A text-only provider (no `run_agent`), recording every call and the order of events."""

    name = "texte-seul"

    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls = 0

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        self.calls += 1
        self.events.append("generate")
        return "LIVRABLE TEXTE"


class _Tooled(_TextOnly):
    """The same provider, able to act: `run_agent` writes a file in the workspace."""

    name = "outille"

    async def run_agent(self, prompt, *, model, workspace, tools, **_kwargs):
        self.events.append("run_agent")
        (Path(workspace) / "calcul.py").write_text("def somme(a, b):\n    return a + b\n")
        return "fait"


class _Validator:
    def __init__(self, events: list[str], decision: bool) -> None:
        self.events = events
        self.decision = decision
        self.requests: list[DemandeValidation] = []

    def __call__(self, demande: DemandeValidation) -> bool:
        self.events.append("demande")
        self.requests.append(demande)
        return self.decision


def _run(provider: ModelProvider, guardrails: Guardrails, run_id: str):
    engine = OrchestrationEngine(
        provider,
        Orchestrator(_Planner(), model="claude-opus-4-8"),
        guardrails=guardrails,
    )
    journal = RunJournal(run_id=run_id)
    report = asyncio.run(engine.run("Écrire calcul.py", journal=journal))
    return report, journal


def test_a_text_only_provider_asks_before_executing_and_says_what_it_proposes():
    events: list[str] = []
    provider = _TextOnly(events)
    validator = _Validator(events, decision=True)

    report, _ = _run(provider, Guardrails(validateur=validator), "run-1759-ask")

    # One request, and it comes before the provider is called at all.
    assert len(validator.requests) == 1
    assert events.index("demande") < events.index("generate")
    (request,) = validator.requests
    assert request.task_id == "ecrire-module"
    assert request.run_id == "run-1759-ask"
    # It names the provider that cannot act, what it cannot do, and what is proposed.
    assert "texte-seul" in request.raison
    assert "fichiers" in request.raison
    assert "livrable texte" in request.raison
    assert "fournisseur outillé" in request.raison
    assert report.resultats[0].ok


def test_the_text_fallback_happens_on_consent_and_is_named_in_the_journal():
    events: list[str] = []
    provider = _TextOnly(events)

    report, journal = _run(
        provider, Guardrails(validateur=_Validator(events, decision=True)), "run-1759-yes"
    )

    assert provider.calls == 1
    (result,) = report.resultats
    assert result.ok
    assert result.fichiers == ()
    fallbacks = [r for r in journal.records if r.statut == STATUT_TEXT_FALLBACK]
    assert len(fallbacks) == 1
    assert fallbacks[0].etape == "ecrire-module:activite"
    assert "texte-seul" in fallbacks[0].sortie
    assert "Repli texte" in fallbacks[0].sortie
    # The decision itself is journaled too, under the task's validation step.
    decisions = [r for r in journal.records if r.etape == "ecrire-module:validation"]
    assert [r.statut for r in decisions] == ["approuve"]
    assert decisions[0].nom.startswith("Repli texte")


def test_a_refused_fallback_stops_the_task_before_any_model_call():
    events: list[str] = []
    provider = _TextOnly(events)

    report, journal = _run(
        provider, Guardrails(validateur=_Validator(events, decision=False)), "run-1759-no"
    )

    assert provider.calls == 0
    (result,) = report.resultats
    assert not result.ok
    assert "Repli texte refusé" in (result.erreur or "")
    assert "fournisseur outillé" in (result.erreur or "")
    assert not [r for r in journal.records if r.statut == STATUT_TEXT_FALLBACK]


def test_without_anyone_to_ask_the_fallback_is_refused_not_silent():
    events: list[str] = []
    provider = _TextOnly(events)

    report, _ = _run(provider, Guardrails(), "run-1759-nobody")

    assert provider.calls == 0
    assert not report.resultats[0].ok


def test_a_tooled_provider_asks_nothing_and_acts():
    events: list[str] = []
    provider = _Tooled(events)
    validator = _Validator(events, decision=False)

    report, journal = _run(provider, Guardrails(validateur=validator), "run-1759-tooled")

    assert validator.requests == []
    assert "run_agent" in events
    (result,) = report.resultats
    assert result.ok
    assert [f.chemin for f in result.fichiers] == ["calcul.py"]
    assert not [r for r in journal.records if r.statut == STATUT_TEXT_FALLBACK]


def test_an_agreement_holds_for_the_task_retries_in_its_run():
    events: list[str] = []
    provider = _TextOnly(events)
    validator = _Validator(events, decision=True)
    executor = LocalExecutor(provider, guardrails=Guardrails(validateur=validator))
    task = Task.from_dict(json.loads(PLAN)[0])
    journal = RunJournal(run_id="run-1759-retry")

    asyncio.run(executor.execute(task, [], journal))
    asyncio.run(executor.execute(task, [], journal))

    assert len(validator.requests) == 1
    assert provider.calls == 2
    fallbacks = [r for r in journal.records if r.statut == STATUT_TEXT_FALLBACK]
    assert len(fallbacks) == 2

    # Another run asks again: the agreement is the person's, for that run.
    asyncio.run(executor.execute(task, [], RunJournal(run_id="run-1759-other")))
    assert len(validator.requests) == 2
