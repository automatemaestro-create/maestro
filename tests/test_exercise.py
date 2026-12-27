"""The built exercise: its verbs, its readout, and the oracle written before playing (#1569).

`maestro.scenarios.exercise` plays on the real stack, through the real front door; these
tests play it against an **API double** (`ApiDouble`) that replays only the decisions
the verbs depend on — a project proposed then accepted in the chat, a question then a
tooling item, a proposed team, a granted run that settles —, without network, without
a model and without real waiting. What is checked on the real stack, a played exercise
checks (docs/10 §6).
"""

from __future__ import annotations

import io
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from maestro import menage
from maestro.controltower.donnees import DEPOTS, ORIGINE_BANC, Donnees
from maestro.controltower.state import (
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    EXECUTION_EN_COURS,
    EXECUTION_TERMINEE,
    QUESTION_EN_ATTENTE,
    QUESTION_REPONDUE,
    VALIDATION_APPROUVEE,
    VALIDATION_EN_ATTENTE,
    VALIDATION_REFUSEE,
)
from maestro.espace import Espace
from maestro.outillage.questionnaire import PROPOSITION_RETENUE
from maestro.scenarios import bench_state
from maestro.scenarios import exercise as ex
from maestro.scenarios.api import ORCHESTRATION_CHAT, APIClient, APIError, Response
from maestro.scenarios.judge import ModelJudge
from maestro.scenarios.projects import KEPT_TRIALS_VARIABLE, WORKSHOP_VARIABLE

BENCH_NAMESPACE = "copie.banc"


@dataclass
class RunDouble:
    """A run of the double: the statuses it serves, read after read, then the last one."""

    run_id: str
    project_id: str
    statuses: list[str] = field(default_factory=lambda: [EXECUTION_TERMINEE])
    cost_usd: float = 0.25
    reads: int = 0

    def detail(self) -> dict[str, Any]:
        status = self.statuses[min(self.reads, len(self.statuses) - 1)]
        self.reads += 1
        return {
            "run_id": self.run_id,
            "statut": status,
            "cause": "",
            "cout_usd": self.cost_usd,
            "nb_taches": 1,
            "evenements": [{"statut": status, "detail": "…"}],
        }


class ApiDouble:
    """The verbs' `Transport`, on top of a minimal model of the product.

    `question` is the tooling question that accepting the project opens (none if
    `None`), followed by an item, `AGENTS.md`, that the "write" action puts on disk.
    `statuses` is what each granted run serves, read after read; a run in
    `en_attente_arbitrage` carries an approval request, a run that has `agent_question`
    a free question to the person.
    """

    def __init__(
        self,
        *,
        namespace: str = BENCH_NAMESPACE,
        healthy: bool = True,
        question: Mapping[str, Any] | None = None,
        statuses: Sequence[str] = (EXECUTION_TERMINEE,),
        agent_question: str = "",
        refused: str = "",
    ) -> None:
        self._namespace = namespace
        self._healthy = healthy
        self._question = dict(question) if question is not None else None
        self._statuses = list(statuses)
        self._agent_question = agent_question
        self._refused = refused
        self.chat: list[dict[str, Any]] = []
        self.projects: dict[str, dict[str, Any]] = {}
        self.teams: dict[str, int] = {}
        self.runs: list[RunDouble] = []
        self.approvals: list[dict[str, Any]] = []
        self.questions: list[dict[str, Any]] = []
        self.tooling_answers: list[dict[str, Any]] = []
        self.agent_answers: list[str] = []
        self.decisions: list[tuple[str, bool]] = []
        self._proposed: dict[str, Any] | None = None
        self._item_served = False

    # --- The transport ----------------------------------------------------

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
        params = dict(params or {})
        if self._refused and path == self._refused:
            return Response(status=500, body={}, text="panne (test)")
        if path == "/api/sante":
            if not self._healthy:
                raise APIError("API injoignable (test)", path=path)
            return Response(status=200, body={"statut": "ok", "espace": self._namespace})
        routes = {
            ("POST", f"{ORCHESTRATION_CHAT}/conversations"): lambda: Response(
                status=201, body={"conversation": {"id": "conv-1"}}
            ),
            ("GET", ORCHESTRATION_CHAT): lambda: Response(
                status=200, body={"messages": list(self.chat)}
            ),
            ("POST", f"{ORCHESTRATION_CHAT}/messages"): lambda: self._message(payload),
            ("POST", f"{ORCHESTRATION_CHAT}/projet"): lambda: self._accept(),
            ("POST", f"{ORCHESTRATION_CHAT}/outillage"): lambda: self._answer(payload),
            ("POST", f"{ORCHESTRATION_CHAT}/outillage/piece"): lambda: self._decide_item(payload),
            ("POST", f"{ORCHESTRATION_CHAT}/recrutement"): lambda: self._recruit(payload),
            ("POST", f"{ORCHESTRATION_CHAT}/cadrage"): lambda: self._frame(payload),
            ("POST", "/api/projets"): lambda: self._declare(payload),
            ("GET", "/api/projets"): lambda: Response(
                status=200, body=list(self.projects.values())
            ),
            ("GET", "/api/validations"): lambda: Response(status=200, body=self.approvals),
            ("GET", "/api/questions"): lambda: Response(status=200, body=self.questions),
            ("GET", "/api/taches"): lambda: Response(
                status=200, body=[{"id": "t1", "titre": "Écrire", "statut": "terminee"}]
            ),
            ("GET", "/api/analytics/couts"): lambda: self._costs(params),
        }
        if (method, path) in routes:
            return routes[(method, path)]()
        parts = path.strip("/").split("/")
        if path.endswith("/equipe/proposition"):
            return Response(status=200, body={"id": "prop-1", "roles": [_role()]})
        if path.endswith("/equipe") and method == "POST":
            self.teams[parts[2]] = len(payload.get("roles") or [])
            return Response(status=201, body={"cree": True})
        if path.endswith("/versionner"):
            self.projects[parts[2]]["vcs"] = "git"
            return Response(status=200, body=self.projects[parts[2]])
        if path.startswith("/api/executions/"):
            return self._run(parts[2])
        if path.startswith("/api/validations/"):
            return self._decide(parts[2], bool(payload.get("approuve")))
        if path.startswith("/api/questions/"):
            return self._answer_agent(parts[2], str(payload.get("reponse") or ""))
        raise AssertionError(f"le double ne connaît pas {method} {path}")

    def stream(self, path: str, **_: Any) -> Any:  # pragma: no cover - no verb streams
        raise AssertionError(f"le double ne diffuse pas {path}")

    # --- The decisions ----------------------------------------------------

    def _pair(self, said: str, reply: Mapping[str, Any]) -> Response:
        messages = [
            {"auteur": "utilisateur", "contenu": said, "run_id": ""},
            {"auteur": "orchestrateur", "run_id": "", **dict(reply)},
        ]
        self.chat.extend(messages)
        return Response(status=201, body={"messages": messages})

    def _message(self, body: Mapping[str, Any]) -> Response:
        project_id = str(body.get("projet_id") or "")
        content = str(body.get("contenu") or "")
        if not project_id:
            marker = "dans le dossier "
            root = (
                content.split(marker, 1)[1].split()[0].rstrip(".")
                if marker in content
                else "/ailleurs/projet"
            )
            self._proposed = {"nom": Path(root).name, "racine": root, "origine": "nouveau"}
            return self._pair(
                content, {"contenu": "Je vous le propose.", "projet_propose": self._proposed}
            )
        if not self.teams.get(project_id):
            return self._pair(
                content, {"contenu": "Il faut une équipe.", "recrutement": {"objectif": content}}
            )
        return self._pair(content, {"contenu": "Je lance ?", "proposition": content})

    def _accept(self) -> Response:
        assert self._proposed is not None
        root = Path(str(self._proposed["racine"]))
        root.mkdir(parents=True, exist_ok=True)
        project = {"id": "prj-1", "nom": root.name, "racine": root.as_posix()}
        self.projects["prj-1"] = project
        return self._pair(
            "Oui, crée ce projet.",
            {"contenu": "C'est fait.", "projet_cree": project, **self._next()},
        )

    def _next(self) -> dict[str, Any]:
        if self._question is not None:
            return {"question": self._question}
        if not self._item_served:
            self._item_served = True
            return {"piece": {"chemin": "AGENTS.md", "empreinte": "emp-1", "rang": 1, "total": 1}}
        return {}

    def _answer(self, body: Mapping[str, Any]) -> Response:
        self.tooling_answers.append(dict(body))
        self._question = None
        return self._pair(str(body.get("valeur")), {"contenu": "Compris.", **self._next()})

    def _decide_item(self, body: Mapping[str, Any]) -> Response:
        root = Path(str(self.projects["prj-1"]["racine"]))
        (root / "AGENTS.md").write_text("# Instructions\n", encoding="utf-8")
        written = {"chemin": "AGENTS.md", "etat": "ecrit", "ecrite": True}
        return self._pair("Écris-la.", {"contenu": "C'est écrit.", "piece_ecrite": written})

    def _recruit(self, body: Mapping[str, Any]) -> Response:
        self.teams["prj-1"] = len(body.get("roles") or [])
        return self._pair(
            "équipe validée", {"contenu": "Je reprends.", "proposition": "la demande"}
        )

    def _frame(self, body: Mapping[str, Any]) -> Response:
        run = RunDouble(f"run-{len(self.runs) + 1}", str(body["projet_id"]), list(self._statuses))
        self.runs.append(run)
        if EXECUTION_EN_ATTENTE_ARBITRAGE in run.statuses:
            self.approvals.append(
                {
                    "tache_id": "t1",
                    "run_id": run.run_id,
                    "statut": VALIDATION_EN_ATTENTE,
                    "titre": "Écrire dans le projet",
                    "outil": "Bash",
                    "arguments": {"command": "npm install"},
                    "horodatage": "h1",
                }
            )
        if self._agent_question:
            self.questions.append(
                {
                    "question_id": "q1",
                    "run_id": run.run_id,
                    "statut": QUESTION_EN_ATTENTE,
                    "agent": "dev",
                    "tache_id": "t1",
                    "question": self._agent_question,
                }
            )
        return self._pair("oui", {"contenu": f"Run {run.run_id} ouvert.", "run_id": run.run_id})

    def _declare(self, body: Mapping[str, Any]) -> Response:
        identifier = f"prj-{len(self.projects) + 1}"
        project = {"id": identifier, "nom": body["nom"], "racine": body["racine"]}
        self.projects[identifier] = project
        return Response(status=201, body=project)

    def _run(self, run_id: str) -> Response:
        run = next(r for r in self.runs if r.run_id == run_id)
        return Response(status=200, body=run.detail())

    def _decide(self, task_id: str, approved: bool) -> Response:
        self.decisions.append((task_id, approved))
        for approval in self.approvals:
            if approval["tache_id"] == task_id:
                approval["statut"] = VALIDATION_APPROUVEE if approved else VALIDATION_REFUSEE
        return Response(status=200, body={})

    def _answer_agent(self, question_id: str, answer: str) -> Response:
        self.agent_answers.append(answer)
        for question in self.questions:
            if question["question_id"] == question_id:
                question["statut"] = QUESTION_REPONDUE
                question["reponse"] = answer
        return Response(status=200, body={})

    def _costs(self, params: Mapping[str, str]) -> Response:
        total = sum(r.cost_usd for r in self.runs if r.project_id == params.get("projet"))
        return Response(
            status=200,
            body={
                "total": {"cout_usd": total + 0.05},
                "fil": {"usage": {"cout_usd": 0.05}},
            },
        )


def _role() -> dict[str, Any]:
    return {
        "nom": "dev",
        "role": "Développeur",
        "competences": ["python"],
        "playbook": "# playbook\n",
        "instances": 1,
        "gabarit": "developpeur",
        "skills": [],
        "politique": {},
    }


class Clock:
    """A clock that sleeping moves forward — no real waiting."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds


class FakeRedis:
    """What `bench_state.save` reads from Redis: the log of the bench namespace."""

    def lrange(self, _name: str, _start: int, _end: int) -> list[str]:
        return ['{"type": "execution.statut"}']


@dataclass
class Workstation:
    """A throwaway workstation: the exercises folder, the workshop, the doubled stack."""

    root: Path
    workshop: Path
    api: ApiDouble
    clock: Clock = field(default_factory=Clock)
    out: io.StringIO = field(default_factory=io.StringIO)
    err: io.StringIO = field(default_factory=io.StringIO)

    def play(self, *argv: str, **rest: Any) -> int:
        return ex.main(
            list(argv),
            client=APIClient(self.api),
            judge=ModelJudge(),
            root=self.root,
            workshop=self.workshop,
            clock=self.clock,
            sleep=self.clock.sleep,
            out=self.out,
            err=self.err,
            **rest,
        )

    def write(self, name: str, text: str) -> str:
        path = self.root.parent / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    @property
    def folder(self) -> Path:
        (folder,) = [d for d in self.root.iterdir() if d.is_dir()]
        return folder

    def state(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads((self.folder / ex.STATE_FILE).read_text(encoding="utf-8"))
        return data


def _workstation(tmp_path: Path, **api: Any) -> Workstation:
    return Workstation(tmp_path / "exercices", tmp_path / "ateliers", ApiDouble(**api))


def _open(workstation: Workstation, *, person: str = "") -> None:
    args = ["ouvrir", "--oracle", workstation.write("oracle.md", "Le run se solde « terminee ».")]
    if person:
        args += ["--personne", workstation.write("personne.md", person)]
    assert workstation.play(*args) == ex.CODE_DONE, workstation.err.getvalue()


# --- C1: an exercise made of verbs, and its readout ----------------------------


def test_an_exercise_made_of_verbs_leaves_a_complete_readout(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    _open(workstation, person="Je veux un carnet de chants.\nJe ne sais pas programmer.")
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet de chants.")) == 0
    assert workstation.play("dire", workstation.write("travail.md", "Ajoute trois chants.")) == 0
    assert workstation.play("suivre") == 0
    assert (
        workstation.play(
            "conclure", "vert", workstation.write("motif.md", "Run soldé, AGENTS.md écrit.")
        )
        == 0
    )

    folder = workstation.folder
    for name in (
        ex.ORACLE_FILE,
        ex.PERSON_SHEET_FILE,
        ex.PROMPT_FILE,
        ex.TRANSCRIPT_FILE,
        ex.FACTS_FILE,
        ex.READABLE_FACTS_FILE,
        ex.VERDICT_FILE,
    ):
        assert (folder / name).is_file(), name
    prompt = (folder / ex.PROMPT_FILE).read_text(encoding="utf-8")
    assert "Un carnet de chants." in prompt and "Ajoute trois chants." in prompt
    facts = json.loads((folder / ex.FACTS_FILE).read_text(encoding="utf-8"))
    assert facts["run_ids"] == ["run-1"]
    assert facts["runs"][0]["statut"] == EXECUTION_TERMINEE
    # The cost is the project's ledger — chat included —, not the run's alone.
    assert facts["cout"] == {
        "usd": pytest.approx(0.30),
        "source": "grand livre du projet (Coûts & analytics)",
        "postes": {"fil": 0.05},
    }
    assert "AGENTS.md" in [file["chemin"] for file in facts["fichiers"]]
    verdict = (folder / ex.VERDICT_FILE).read_text(encoding="utf-8")
    assert "Le run se solde « terminee »." in verdict and "vert" in verdict
    ex_state = workstation.state()
    assert ex_state["runs"] == ["run-1"] and ex_state["conclusion"]["verdict"] == "vert"
    assert [a["verbe"] for a in ex_state["gestes"]] == [
        "ouvrir",
        "naitre",
        "dire",
        "suivre",
        "conclure",
    ]


def test_the_project_is_born_in_the_exercise_workshop(tmp_path: Path) -> None:
    """The chat proposes elsewhere; the person puts it in the workshop, and only there."""
    workstation = _workstation(tmp_path)
    _open(workstation)
    assert (
        workstation.play("naitre", workstation.write("demande.md", "Un carnet."), "--nom", "carnet")
        == 0
    )
    root = Path(workstation.state()["racine"])
    assert root.parent == Path(workstation.state()["atelier"]) and root.name == "carnet"
    assert (root / "AGENTS.md").is_file()


def test_seed_copies_the_project_into_the_workshop_and_declares_it(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "node_modules").mkdir(parents=True)
    (source / "app.py").write_text("print('ok')\n", encoding="utf-8")
    workstation = _workstation(tmp_path)
    _open(workstation)
    assert workstation.play("semer", str(source), "--equipe", "--versionner") == 0
    root = Path(workstation.state()["racine"])
    assert (root / "app.py").is_file() and not (root / "node_modules").exists()
    assert workstation.api.projects["prj-1"]["vcs"] == "git" and workstation.api.teams["prj-1"] == 1
    # A second project is another exercise.
    assert workstation.play("semer", str(source)) == ex.CODE_MISSING


# --- The oracle is written before playing --------------------------------------


def test_open_refuses_an_exercise_without_an_oracle(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    assert (
        workstation.play("ouvrir", "--oracle", workstation.write("vide.md", "  \n"))
        == ex.CODE_USAGE
    )
    assert workstation.play("ouvrir") == ex.CODE_USAGE
    assert not workstation.root.exists()


def test_an_oracle_edited_after_opening_makes_every_verb_refuse(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    _open(workstation)
    (workstation.folder / ex.ORACLE_FILE).write_text(
        "Ce que le produit a fait.\n", encoding="utf-8"
    )
    assert (
        workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == ex.CODE_REFUSED
    )
    assert (
        workstation.play("conclure", "vert", workstation.write("motif.md", "…")) == ex.CODE_REFUSED
    )
    assert "oracle" in workstation.err.getvalue()
    assert not (workstation.folder / ex.VERDICT_FILE).exists()


# --- The person -----------------------------------------------------------------

QUESTION = {
    "cle": "pile",
    "intitule": "Avec quoi ?",
    "options": [{"valeur": "texte"}, {"valeur": "latex"}],
    "recommande": "texte",
}


def test_the_person_answers_with_their_whole_sheet(tmp_path: Path) -> None:
    sheet = "Des fichiers texte, c'est très bien.\nJe veux pouvoir l'imprimer."
    workstation = _workstation(tmp_path, question=QUESTION, agent_question="Quel format de page ?")
    _open(workstation, person=sheet)
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == 0
    # The whole sheet, in its own words — never the line that would seem to fit.
    assert workstation.api.tooling_answers == [
        {"valeur": sheet, "libre": True, "conversation": "conv-1"}
    ]
    assert workstation.play("dire", workstation.write("travail.md", "Ajoute un chant.")) == 0
    assert workstation.play("repondre") == 0
    assert workstation.api.agent_answers == [sheet]


def test_without_a_sheet_the_person_keeps_the_recommendation_and_does_not_answer_the_agents(
    tmp_path: Path,
) -> None:
    workstation = _workstation(tmp_path, question=QUESTION, agent_question="Quel format de page ?")
    _open(workstation)
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == 0
    assert workstation.api.tooling_answers[0]["valeur"] == "texte"
    assert workstation.play("dire", workstation.write("travail.md", "Ajoute un chant.")) == 0
    assert workstation.play("repondre") == 0
    assert workstation.api.agent_answers == []
    assert "laissée sans réponse" in (workstation.folder / ex.TRANSCRIPT_FILE).read_text(
        encoding="utf-8"
    )


def test_the_whole_tooling_proposal_is_kept_without_a_sheet(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, question={"cle": "tout", "proposition": True})
    _open(workstation)
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == 0
    assert workstation.api.tooling_answers[0]["valeur"] == PROPOSITION_RETENUE


# --- Approve and follow -------------------------------------------------------

AWAITING_APPROVAL = (
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    EXECUTION_TERMINEE,
)


def _up_to_the_run(workstation: Workstation, *, person: str = "") -> None:
    _open(workstation, person=person)
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == 0
    assert workstation.play("dire", workstation.write("travail.md", "Ajoute un chant.")) == 0


def test_by_default_the_person_approves_what_their_run_requests(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, statuses=AWAITING_APPROVAL)
    _up_to_the_run(workstation)
    assert workstation.play("suivre") == 0
    assert workstation.api.decisions == [("t1", True)]


def test_approve_refuse_decides_what_waits_that_way(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, statuses=AWAITING_APPROVAL)
    _up_to_the_run(workstation)
    assert workstation.play("arbitrer", "refuser") == 0
    assert workstation.api.decisions == [("t1", False)]
    assert workstation.state()["consigne"] == "refuser"


def test_letting_it_wait_decides_nothing_and_hands_back_on_the_request(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, statuses=AWAITING_APPROVAL)
    _up_to_the_run(workstation)
    assert workstation.play("arbitrer", "attendre") == 0
    assert workstation.play("suivre", "--jusqu-a", "demande") == 0
    assert workstation.api.decisions == []
    assert "en_attente_arbitrage" in workstation.out.getvalue()


def test_follow_returns_6_when_the_timeout_passes_before_the_outcome(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, statuses=(EXECUTION_EN_COURS,))
    _up_to_the_run(workstation)
    assert workstation.play("suivre", "--delai", "30") == ex.CODE_IN_FLIGHT
    assert workstation.clock.t >= 30
    assert "rejouer `suivre`" in workstation.out.getvalue()


def test_follow_hands_back_when_an_agent_waits_for_the_person(tmp_path: Path) -> None:
    workstation = _workstation(
        tmp_path, statuses=(EXECUTION_EN_COURS,), agent_question="Quel format de page ?"
    )
    _up_to_the_run(workstation, person="A4, s'il vous plaît.")
    assert workstation.play("suivre", "--jusqu-a", "question") == 0
    # At the named stop point, the question is still waiting: it is up to the session to see it.
    assert workstation.api.agent_answers == []


def test_follow_until_a_named_status(tmp_path: Path) -> None:
    workstation = _workstation(
        tmp_path, statuses=(EXECUTION_EN_COURS, "suspendu", EXECUTION_TERMINEE)
    )
    _up_to_the_run(workstation)
    assert workstation.play("suivre", "--jusqu-a", "statut=suspendu") == 0
    assert "statut « suspendu »" in workstation.out.getvalue()
    assert workstation.play("suivre", "--jusqu-a", "plus-tard") == ex.CODE_USAGE


def test_the_default_timeout_fits_under_the_cap_of_a_bash_call() -> None:
    assert ex.FOLLOW_TIMEOUT_S < 600


# --- C2: the saved state, which start.sh --etat-banc reopens --------------------


def _bench(tmp_path: Path) -> Donnees:
    base = tmp_path / "banc"
    return Donnees(
        espace=Espace(BENCH_NAMESPACE, ORIGINE_BANC),
        racines={depot.nom: base / depot.nom for depot in DEPOTS},
    )


def test_save_stores_the_state_that_start_sh_reopens(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    _up_to_the_run(workstation)
    assert workstation.play("suivre") == 0
    code = workstation.play("sauver", redis_client=FakeRedis(), bench_data=_bench(tmp_path))
    assert code == ex.CODE_DONE, workstation.err.getvalue()
    snapshot = bench_state.latest(workstation.workshop)
    assert snapshot is not None
    assert snapshot.trial == workstation.state()["identifiant"]
    assert snapshot.scenarios == (("exercice", "non conclu"),)
    assert bench_state.REOPEN_ACTION in workstation.out.getvalue()
    # The state carries the namespace of the bench that saved it: the copy reopens its own.
    assert snapshot.namespace == BENCH_NAMESPACE
    assert bench_state.choose(BENCH_NAMESPACE, workstation.workshop) == (snapshot, False)


def test_save_refuses_an_api_that_does_not_serve_the_copy_bench(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, namespace="commun")
    _up_to_the_run(workstation)
    code = workstation.play("sauver", redis_client=FakeRedis(), bench_data=_bench(tmp_path))
    assert code == ex.CODE_REFUSED
    assert bench_state.latest(workstation.workshop) is None
    assert ex.STACK_ACTION in workstation.err.getvalue()


def test_open_without_an_injected_workshop_runs_the_workstation_retention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The workshop retention (#1457) runs when a trial reserves its own: when an exercise
    opens. The trials beyond the last ones kept go, the one that opens stays, and the line
    says so. An injected workshop does no cleanup."""
    home = tmp_path / "maison"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    workshops = tmp_path / "ateliers-du-poste"
    for name in ("20261001-100000", "20261002-100000"):
        (workshops / name / "carnet").mkdir(parents=True)
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setenv(WORKSHOP_VARIABLE, str(workshops))
    monkeypatch.setenv(KEPT_TRIALS_VARIABLE, "1")
    monkeypatch.setenv("TMPDIR", str(temp))
    monkeypatch.setattr(menage, "depots_de_declarations", lambda: ((), ""))
    workstation = _workstation(tmp_path)

    code = ex.main(
        ["ouvrir", "--oracle", workstation.write("oracle.md", "Le run se solde « terminee ».")],
        client=APIClient(workstation.api),
        judge=ModelJudge(),
        root=workstation.root,
        clock=workstation.clock,
        sleep=workstation.clock.sleep,
        out=workstation.out,
        err=workstation.err,
    )

    assert code == ex.CODE_DONE, workstation.err.getvalue()
    assert [d.name for d in workshops.iterdir()] == [workstation.folder.name], "seul l'ouvert reste"
    out = workstation.out.getvalue()
    assert "Ateliers des passages : 2 passage(s) retiré(s) au-delà des 1 derniers gardés" in out

    # The injected workshop of the other tests: nothing is removed from it, nothing is said.
    injected = _workstation(tmp_path / "injecte")
    for name in ("20261001-100000", "20261002-100000"):
        (injected.workshop / name).mkdir(parents=True)
    _open(injected)
    assert len(list(injected.workshop.iterdir())) == 3
    assert "Ateliers des passages" not in injected.out.getvalue()


# --- The refusals ---------------------------------------------------------------


def test_a_silent_api_returns_3(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, healthy=False)
    assert (
        workstation.play("ouvrir", "--oracle", workstation.write("o.md", "…")) == ex.CODE_API_SILENT
    )


def test_without_an_open_exercise_a_verb_returns_4(tmp_path: Path) -> None:
    assert _workstation(tmp_path).play("relever") == ex.CODE_MISSING


def test_say_without_a_project_returns_4(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    _open(workstation)
    assert workstation.play("dire", workstation.write("m.md", "Bonjour.")) == ex.CODE_MISSING


def test_an_api_refusal_returns_1_and_is_recorded(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path, refused=f"{ORCHESTRATION_CHAT}/cadrage")
    _open(workstation)
    assert workstation.play("naitre", workstation.write("demande.md", "Un carnet.")) == 0
    assert (
        workstation.play("dire", workstation.write("travail.md", "Ajoute un chant."))
        == ex.CODE_ACTION
    )
    transcript = (workstation.folder / ex.TRANSCRIPT_FILE).read_text(encoding="utf-8")
    assert "refusé par l'API" in transcript and "code 1" in transcript
    last = workstation.state()["gestes"][-1]
    assert (last["verbe"], last["code"]) == ("dire", ex.CODE_ACTION)


def test_the_targeted_exercise_is_the_last_opened_or_the_named_one(tmp_path: Path) -> None:
    workstation = _workstation(tmp_path)
    _open(workstation)
    first = workstation.state()["identifiant"]
    _open(workstation)
    folders = sorted(d.name for d in workstation.root.iterdir())
    assert folders[0] == first and len(folders) == 2
    assert workstation.play("arbitrer", "refuser", "--exercice", first) == 0
    read = json.loads((workstation.root / first / ex.STATE_FILE).read_text(encoding="utf-8"))
    assert read["consigne"] == "refuser"
    last = json.loads((workstation.root / folders[1] / ex.STATE_FILE).read_text(encoding="utf-8"))
    assert last["consigne"] == "approuver"


_WORKFLOW_DOC = Path(__file__).resolve().parents[1] / "docs" / "10-workflow-git.md"


def test_docs_10_gives_the_command_of_every_verb_and_of_no_other() -> None:
    """docs/10 §6.2 follows the CLI: one command line per verb, no verb that does not exist.

    `ouvrir` is not in `VERBS`: it creates the exercise that the others take up.
    """
    doc = _WORKFLOW_DOC.read_text(encoding="utf-8")
    documented = set(re.findall(r"-m maestro\.scenarios\.exercise (\w+)", doc))
    assert documented == {"ouvrir", *ex.VERBS}
