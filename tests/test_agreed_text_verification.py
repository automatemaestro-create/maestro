"""A text deliverable the person agreed to is judged as a text, and left to report (#1764).

Since #1759, an action task on a provider that cannot act asks the person before falling
back on a text deliverable. Once agreed, the verification used to read
"(aucun fichier produit)" and fail the task. Now:

- the verifier, its re-reading and its counter-expertise are told the text **is** the
  deliverable and no file is expected (`Livraison.text_by_agreement`), and so is the run's
  acceptance for the texts it does not find in the project (`Livraison.agreed_texts`);
- a good text gets a verdict apart, "rendu en texte, à reporter dans le projet", never
  "tenu"; a bad text stays "non tenu" and goes back to the model;
- the journal, the task's issue, the projection and the bilan say it in words, with the
  text that remains to report.

The text path by design (no agreement asked) does not change.
"""

from __future__ import annotations

import asyncio
import json

from maestro.controltower.bilan import FAMILLE_CHECKLIST, FAMILLE_USAGE, assembler_les_pieces
from maestro.controltower.bridge import evenements_depuis_step
from maestro.controltower.events import (
    ACTEUR_RUN,
    EVENEMENT_EXECUTION_STATUT,
    EVENEMENT_TACHE_STATUT,
    Event,
)
from maestro.controltower.journal import ServiceJournal
from maestro.controltower.portee import PorteeRun
from maestro.controltower.state import ControlTowerState
from maestro.engine import OrchestrationEngine
from maestro.engine.executor import (
    STATUT_TERMINEE,
    TaskResult,
    _agreed_texts_du_run,
    _compte_rendu_du_run,
)
from maestro.engine.recette import (
    STATUT_RECETTE_TENUE,
    STATUT_RECETTE_TEXT_TO_REPORT,
    RecetteDuRun,
    recetter,
)
from maestro.engine.verification import (
    STATUT_VERIFICATION_NON_TENUE,
    STATUT_VERIFICATION_TENUE,
    STATUT_VERIFICATION_TEXT_TO_REPORT,
    SUFFIXE_ETAPE_VERIFICATION,
    SYSTEME,
    Livraison,
    VerificateurTaches,
)
from maestro.orchestrator import Orchestrator
from maestro.providers.base import ModelProvider
from maestro.telemetry import RunJournal
from tests.agreed_text_fallback import AGREED

TASK_ID = "presentation"


def _plan(title: str = "Rédiger la présentation") -> str:
    return json.dumps(
        [
            {
                "id": TASK_ID,
                "titre": title,
                "description": (
                    "Rédiger un paragraphe de présentation du projet, dans PRESENTATION.md.\n\n"
                    "Critères de réussite : le paragraphe présente le projet en français."
                ),
                "competences_requises": ["python", "api"],
                "format_sortie": "Un fichier PRESENTATION.md",
                "dependances": [],
            }
        ],
        ensure_ascii=False,
    )


PLAN = _plan()

GOOD = "Maestro orchestre des agents pour livrer un projet vérifié."
BAD = "Maestro orchestrates agents."
NO_FILE = "(aucun fichier produit)"


class _Planner(ModelProvider):
    name = "planner"

    def __init__(self, plan: str = PLAN) -> None:
        self._plan = plan

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        return self._plan


class _TextAgentAndVerifier(ModelProvider):
    """A provider without `run_agent`: the agent writes text, the verifier reads it.

    The verifier holds the criterion when the text is in French — what it read in the
    deliverable, not in a file.
    """

    name = "openai"

    def __init__(self, deliverables: list[str]) -> None:
        self._deliverables = deliverables
        self.deliveries: list[str] = []
        self.verifications: list[str] = []

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        if system_prompt == SYSTEME:
            self.verifications.append(prompt)
            held = GOOD in prompt.split("<compte_rendu>")[-1].split("</compte_rendu>")[0]
            proof = "« orchestre des agents »" if held else "le texte est en anglais"
            if len(self.verifications) == 1:
                return json.dumps(
                    {
                        "controles": [
                            {
                                "critere": "le paragraphe présente le projet en français",
                                "lecture": "le texte est un paragraphe en français",
                                "tenu": held,
                                "preuve": proof,
                            }
                        ]
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                {"lectures": [{"n": 1, "tenu": held, "preuve": proof}]}, ensure_ascii=False
            )
        self.deliveries.append(prompt)
        return self._deliverables[min(len(self.deliveries), len(self._deliverables)) - 1]


def _run(provider: _TextAgentAndVerifier, run_id: str, *, by_design: bool = False, title: str = ""):
    engine = OrchestrationEngine(
        provider,
        Orchestrator(_Planner(_plan(title) if title else PLAN), model="claude-opus-4-8"),
        guardrails=AGREED,
        verificateur=VerificateurTaches(provider),
        # By design, the agent has no runtime: no fallback, nothing agreed.
        **({"runtimes": {}} if by_design else {}),
    )
    journal = RunJournal(run_id=run_id)
    report = asyncio.run(engine.run("Présenter le projet", journal=journal))
    return report, journal


def _verifications(journal: RunJournal):
    return [r for r in journal.records if r.etape == f"{TASK_ID}{SUFFIXE_ETAPE_VERIFICATION}"]


# --------------------------------------------------------------------------- #
# C1, C2 — the task's verification
# --------------------------------------------------------------------------- #


def test_an_agreed_text_is_judged_on_the_text_and_never_fails_for_want_of_a_file():
    provider = _TextAgentAndVerifier([GOOD])

    report, journal = _run(provider, "run-1764-good")

    (result,) = report.resultats
    # C1: no failure "aucun fichier produit" — the task is not a failure.
    assert result.ok, result.erreur
    assert result.sortie == GOOD
    assert result.fichiers == ()
    # C2: the verifier was told the text is the deliverable and no file is expected.
    (prompt,) = provider.verifications
    assert NO_FILE not in prompt
    assert "aucun fichier attendu" in prompt
    assert "EST le livrable" in prompt


def test_a_good_agreed_text_is_to_report_in_the_project_never_held():
    provider = _TextAgentAndVerifier([GOOD])

    report, journal = _run(provider, "run-1764-verdict")

    (result,) = report.resultats
    assert result.text_to_report
    (step,) = _verifications(journal)
    # The verdict apart: neither held nor a failure, in the journal and its words.
    assert step.statut == STATUT_VERIFICATION_TEXT_TO_REPORT
    assert step.statut not in (STATUT_VERIFICATION_TENUE, STATUT_VERIFICATION_NON_TENUE)
    assert step.sortie.startswith("rendu en texte, à reporter dans le projet")
    assert "tenu" not in step.sortie
    assert step.verification["statut"] == STATUT_VERIFICATION_TEXT_TO_REPORT
    # What remains to report travels with the verdict: the text itself.
    assert step.verification["text_to_report"] == GOOD
    # The task's issue carries the same verdict, so that « terminée » never reads alone.
    (issue,) = [r for r in journal.records if r.etape == TASK_ID and r.statut == STATUT_TERMINEE]
    assert issue.verification["statut"] == STATUT_VERIFICATION_TEXT_TO_REPORT


def test_a_bad_agreed_text_stays_not_held_and_goes_back_to_the_model():
    provider = _TextAgentAndVerifier([BAD, BAD])

    report, journal = _run(provider, "run-1764-bad")

    (result,) = report.resultats
    assert not result.ok
    assert not result.text_to_report
    # It went back to the model with the proof, then stopped without progress.
    assert len(provider.deliveries) == 2
    assert "le texte est en anglais" in provider.deliveries[1]
    assert [s.statut for s in _verifications(journal)] == [STATUT_VERIFICATION_NON_TENUE] * 2
    assert "aucun fichier produit" not in (result.erreur or "")


def test_the_text_path_by_design_does_not_change():
    provider = _TextAgentAndVerifier([GOOD])

    report, journal = _run(provider, "run-1764-design", by_design=True)

    (result,) = report.resultats
    assert result.ok
    assert not result.text_to_report
    (prompt,) = provider.verifications
    assert NO_FILE in prompt
    assert "aucun fichier attendu" not in prompt
    assert [s.statut for s in _verifications(journal)] == [STATUT_VERIFICATION_TENUE]
    (issue,) = [r for r in journal.records if r.etape == TASK_ID and r.statut == STATUT_TERMINEE]
    assert issue.verification is None


def test_the_task_result_keeps_its_text_to_report_across_the_queue():
    result = TaskResult(
        task_id="t",
        titre="T",
        agent="a",
        role="r",
        competences_requises=(),
        score=1,
        statut=STATUT_TERMINEE,
        sortie=GOOD,
        text_to_report=True,
    )

    assert TaskResult.from_dict(result.to_dict()).text_to_report
    assert not TaskResult.from_dict({**result.to_dict(), "text_to_report": None}).text_to_report


# --------------------------------------------------------------------------- #
# C2 — the run's acceptance
# --------------------------------------------------------------------------- #


class _Acceptance(ModelProvider):
    name = "recette"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        self.prompts.append(prompt)
        return json.dumps(
            {
                "controles": [
                    {
                        "critere": "C1 — le projet a une présentation en français",
                        "lecture": "la présentation est en français",
                        "tenu": True,
                        "preuve": "« orchestre des agents »",
                    }
                ]
            },
            ensure_ascii=False,
        )


def _results() -> list[TaskResult]:
    commun = {"agent": "redacteur", "role": "Rédaction", "competences_requises": (), "score": 1}
    return [
        TaskResult(
            task_id=TASK_ID,
            titre="Rédiger la présentation",
            statut=STATUT_TERMINEE,
            sortie=GOOD,
            text_to_report=True,
            **commun,
        ),
        TaskResult(task_id="autre", titre="Autre", statut=STATUT_TERMINEE, sortie="fait", **commun),
    ]


def test_the_run_acceptance_reads_the_agreed_texts_and_says_they_remain_to_report():
    resultats = _results()
    livraison = Livraison(
        sortie=_compte_rendu_du_run(resultats),
        agreed_texts=_agreed_texts_du_run(resultats),
    )
    verifier = _Acceptance()

    recette = asyncio.run(
        recetter(
            VerificateurTaches(verifier),
            ["le projet a une présentation en français"],
            livraison,
            modele="double",
        )
    )

    (prompt,) = verifier.prompts
    assert GOOD in prompt
    assert "restent des textes" in prompt
    assert "rendue en texte par accord, à reporter dans le projet" in prompt
    assert recette.statut == STATUT_RECETTE_TEXT_TO_REPORT
    assert recette.text_to_report == ("Rédiger la présentation",)
    assert "à reporter dans le projet : « Rédiger la présentation »" in recette.resume()
    assert RecetteDuRun.depuis(recette.to_dict()).statut == STATUT_RECETTE_TEXT_TO_REPORT


def test_without_agreed_text_the_run_acceptance_is_held_as_before():
    recette = asyncio.run(
        recetter(
            VerificateurTaches(_Acceptance()),
            ["le projet a une présentation en français"],
            Livraison(sortie="Les tâches du run sont soldées."),
            modele="double",
        )
    )

    assert recette.statut == STATUT_RECETTE_TENUE
    assert "à reporter" not in recette.resume()


# --------------------------------------------------------------------------- #
# C3 — the projection and the bilan say it in words
# --------------------------------------------------------------------------- #

RUN = "run-1764-bilan"


def _replay(journal: RunJournal) -> tuple[ControlTowerState, ServiceJournal]:
    state, service = ControlTowerState(), ServiceJournal()
    for rang, record in enumerate(journal.records):
        donnees = {**record.to_dict(), "horodatage": f"2026-12-07T12:00:{rang:02d}+00:00"}
        for event in evenements_depuis_step(donnees):
            state.appliquer(event)
            service.consigner(state.au_projet_de_son_run(event))
    fin = Event(
        type=EVENEMENT_EXECUTION_STATUT,
        run_id=RUN,
        agent=ACTEUR_RUN,
        statut="terminee",
        detail="1/1",
        horodatage="2026-12-07T12:59:00+00:00",
    )
    state.appliquer(fin)
    service.consigner(state.au_projet_de_son_run(fin))
    return state, service


def test_the_projection_and_the_bilan_say_to_report_with_the_text_never_done():
    _, journal = _run(_TextAgentAndVerifier([GOOD]), RUN)

    state, service = _replay(journal)

    (tache,) = state.taches(run=PorteeRun.run(RUN))
    assert tache.verification is not None
    assert tache.verification["statut"] == STATUT_VERIFICATION_TEXT_TO_REPORT
    # The journal keeps the verdict code of the task's issue, for its phrase.
    (issue,) = [
        e.to_dict()
        for e in service.entrees_du_run(RUN)
        if e.type == EVENEMENT_TACHE_STATUT and e.statut == "terminee"
    ]
    assert issue["verdict"] == STATUT_VERIFICATION_TEXT_TO_REPORT
    execution = state.execution(RUN)
    assert execution is not None
    dossier = assembler_les_pieces(
        execution, service.entrees_du_run(RUN), state.taches(run=PorteeRun.run(RUN))
    )
    checklist = next(p for p in dossier.pieces if p.famille == FAMILLE_CHECKLIST)
    usage = next(p for p in dossier.pieces if p.famille == FAMILLE_USAGE and p.tache_id)
    for piece in (checklist, usage):
        assert "issue : rendue en texte, à reporter dans le projet" in piece.texte
        assert "Terminée" not in piece.texte and "Échec" not in piece.texte
    # What remains to report: the text, said to the model and to the person, in a
    # piece of its own so the steps and the verdict never push it out of the bound.
    (a_reporter,) = [
        p for p in dossier.pieces if p.famille == FAMILLE_CHECKLIST and GOOD in p.texte
    ]
    assert a_reporter is not checklist
    assert "à reporter dans le projet" in a_reporter.texte
    assert f"Reste à reporter dans le projet le texte rendu par « {tache.titre} » : « {GOOD} »" in (
        a_reporter.libelle
    )


def test_the_text_to_report_survives_a_long_checklist_in_the_bilan():
    # The run 8f56784bffe6 case: a real title, and a text that the checklist's steps
    # and verdict pushed out of the piece bound.
    title = "Rédiger la phrase qui présente le projet comme un herbier de plantes"
    text = (
        GOOD
        + " Chaque agent rend son livrable, et chaque livrable est relu"
        + " avant d'être intégré au projet."
    )
    assert len(text) > 140
    _, journal = _run(_TextAgentAndVerifier([text]), RUN, title=title)

    state, service = _replay(journal)

    execution = state.execution(RUN)
    assert execution is not None
    dossier = assembler_les_pieces(
        execution, service.entrees_du_run(RUN), state.taches(run=PorteeRun.run(RUN))
    )
    assert any(f"« {text} »" in p.libelle for p in dossier.pieces if p.famille == FAMILLE_CHECKLIST)
