"""Tests du `projet_id` porté par la tâche et le run (#222, EF-35).

Lot final de la Phase 7 (#220, parent #219) — le lot 2 avait livré sans tests
(convention de découpage, [docs/10 §5.1](../docs/10-workflow-git.md)). Le fil
qui relie un **travail** à un projet traverse modèle → journal → événements →
projection → vues ; ces tests le suivent d'un bout à l'autre.

① la **normalisation** (`maestro.appartenance`) : tout ce qui vient de
   l'extérieur passe par `projet_id_valide`, qui rend `None` plutôt que de
   lever — l'appartenance est une donnée de rattachement, pas une donnée dont
   dépend l'exécution. C'est aussi un garde-fou : l'identifiant sert de nom de
   fichier au dépôt (#221), donc rien de non conforme ne doit voyager jusque-là ;
② le **modèle** (`Task`) et l'**événement** (`Event`) : aller-retour fidèle, clé
   **omise** quand il n'y a pas de projet (un plan sans projet reste
   sérialisable tel quel), et normalisation à la relecture ;
③ la **projection** (`ControlTowerState`) : la tâche hérite du projet porté par
   ses événements, le run le tient de son lancement — ou, à défaut, de sa
   première étape (un run publié hors de l'API n'émet aucun lancement) — et un
   champ absent n'efface jamais celui déjà posé ;
④ le **moteur** : `run(projet_id=…)` fait hériter chaque tâche du plan, sauf
   celle qui en porte déjà un, et l'étape de **planification** le porte elle
   aussi — c'est une dépense du projet, l'omettre creuserait un écart entre le
   total d'un projet et la somme de ses runs ;
⑤ les **vues filtrées** — reprises par #277, qui remplace le filtre optionnel de
   #222 par un **contrat unique** (`maestro.controltower.portee`) : `?projet=`
   est obligatoire, vaut `<id>` | `tous` | `aucun`, et son absence est refusée
   (« rien plutôt qu'un mélange ») comme l'est un projet non déclaré. Le
   contrat de #222 que ces tests mesuraient — sans filtre, tout sort ; un
   identifiant inconnu rend une vue vide — a donc été **remplacé**, pas oublié ;
⑥ le **journal requêtable**, ajouté par le lot 6 de #276 (#282) : servi par les
   fixtures et par elles seules, il échappait aux tests d'au-dessus, qui
   tournent sur une projection réelle — jusqu'à #478, qui le sert pour de bon,
   si bien qu'il se cadre désormais par les événements qu'on lui consigne. C'est
   la vue où un mélange se voit le moins — un fil d'activité ne dit pas de quel
   projet il est le fil ;
⑦ le **contrat de portée pris pour lui-même** (#282) : jusqu'ici mesuré
   uniquement à travers l'API, donc jamais sur ses branches sans HTTP — le
   libellé rappelé dans les réponses, les mots réservés résolus sans dépôt, et
   le **dépôt injoignable**, qui accorde la portée plutôt que de ressortir un
   « projet inconnu » faux ;
⑧ **un projet naît sans agent** (#1042) : le parc d'un projet déclaré est vide
   tant que son équipe n'a pas été validée, les **gabarits** de rôle restent
   lisibles hors projet, et la fiche d'un gabarit répond comme la liste. Mesuré
   ici parce qu'une liste vide ne prouve quelque chose que sur un projet dont on
   sait qu'il est déclaré ;
⑨ **la fin d'un run atteint la vue de son projet** (#1290) : l'issue, la pause,
   la reprise et le récit de fin partent sans projet, et la pompe les rattache
   au projet de leur run avant de les diffuser et de les consigner — au rejeu
   aussi. Un run sans projet ne s'en voit pas prêter un.

Ni réseau ni Redis : bus mémoire, fournisseurs factices, TestClient de Starlette,
dépôt de projets jetable (la portée exige des projets réellement déclarés).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from maestro.agents.catalog import GABARITS_DU_CODE
from maestro.agents.store import AgentStore
from maestro.appartenance import LONGUEUR_MAX_ID, projet_id_valide
from maestro.controltower import (
    EVENEMENT_CHAT_MESSAGE,
    EVENEMENT_EXECUTION_STATUT,
    EVENEMENT_TACHE_STATUT,
    EXECUTION_ANNULEE,
    EXECUTION_ECHEC,
    EXECUTION_TERMINEE,
    ControlTowerState,
    Event,
    InMemoryEventBus,
    InMemoryEventLog,
    ServiceJournal,
    create_app,
)
from maestro.controltower.analytics import agrege_couts
from maestro.controltower.portee import PorteeProjet, PorteeRefusee, resoudre_portee
from maestro.controltower.projets import ServiceProjets
from maestro.controltower.state import ORDRE_PAUSE, ORDRE_REPRISE
from maestro.engine import OrchestrationEngine
from maestro.orchestrator import Orchestrator
from maestro.orchestrator.schema import Task
from maestro.projects import ProjectStore
from maestro.providers.base import ModelProvider
from maestro.telemetry import RunJournal, StepUsage

PROJET = "prj-depensio"
AUTRE = "prj-autre"


class _Constant(ModelProvider):
    """Fournisseur factice : rend toujours la même réponse (planificateur ou exécutant)."""

    name = "constant"

    def __init__(self, reponse: str) -> None:
        self._reponse = reponse

    def supports(self, model: str) -> bool:
        return True

    async def generate(self, prompt, *, model, system_prompt=None):
        return self._reponse


def _plan_json(*taches: dict) -> str:
    """Un plan JSON minimal — la sortie que le planificateur factice rendra."""
    return json.dumps(list(taches), ensure_ascii=False)


def _tache(id_: str, **extra) -> dict:
    """Une tâche de plan bien formée et **routable** (compétences du catalogue)."""
    return {
        "id": id_,
        "titre": f"Tâche {id_}",
        "description": f"Faire {id_}.",
        "competences_requises": ["backend", "api"],
        "format_sortie": "markdown",
        "dependances": [],
        **extra,
    }


def _moteur(plan: str) -> OrchestrationEngine:
    """Un moteur dont la planification comme l'exécution sont factices."""
    return OrchestrationEngine(
        _Constant("LIVRABLE"), Orchestrator(_Constant(plan), model="m"), runtimes={}
    )


def _evenement(**champs) -> Event:
    """Un événement de statut de tâche, du type que la projection applique."""
    base = {"type": EVENEMENT_TACHE_STATUT, "statut": "terminee", "agent": "developpeur"}
    return Event(**{**base, **champs})


# --- ① La normalisation de ce qui vient de l'extérieur -----------------------


@pytest.mark.parametrize(
    "brut",
    ["prj-depensio", "prj-1", "a", "projet_avec_underscore", "  prj-espaces  "],
)
def test_un_identifiant_conforme_est_retenu_et_normalise(brut: str) -> None:
    assert projet_id_valide(brut) == brut.strip()


@pytest.mark.parametrize(
    "brut",
    [
        None,
        "",
        "   ",
        42,
        ["prj-liste"],
        "PRJ-MAJUSCULES",
        "-commence-par-un-tiret",
        "avec/slash",
        "avec\\antislash",
        "avec.point",
        "prj avec espace",
        "a" * (LONGUEUR_MAX_ID + 1),
    ],
)
def test_un_identifiant_douteux_vaut_aucun_projet(brut: object) -> None:
    """Ne lève jamais : faire échouer un run sur un identifiant mal formé coûterait plus cher."""
    assert projet_id_valide(brut) is None


def test_le_motif_interdit_toute_traversee_de_chemin() -> None:
    """L'identifiant sert de nom de fichier au dépôt (#221) : le garde-fou est là."""
    for evasion in ("../../etc/passwd", "..", "prj/../autre", "C:/Windows"):
        assert projet_id_valide(evasion) is None


# --- ② Le modèle et l'événement ---------------------------------------------


def test_la_tache_omet_la_cle_quand_elle_ne_releve_d_aucun_projet() -> None:
    """Un plan sans projet doit rester sérialisable tel quel (le schéma refuse `null`)."""
    tache = Task.from_dict(_tache("t1"))

    assert tache.project_id is None
    assert "projet_id" not in tache.to_dict()


def test_la_tache_transporte_le_projet_en_aller_retour() -> None:
    tache = Task.from_dict(_tache("t1", projet_id=PROJET))

    assert tache.project_id == PROJET
    assert tache.to_dict()["projet_id"] == PROJET
    assert Task.from_dict(tache.to_dict()).project_id == PROJET


def test_un_projet_mal_forme_dans_un_plan_est_ecarte_sans_faire_echouer_le_plan() -> None:
    tache = Task.from_dict(_tache("t1", projet_id="../evasion"))

    assert tache.project_id is None


def test_l_evenement_transporte_le_projet_et_le_normalise_au_retour() -> None:
    event = _evenement(tache_id="t1", projet_id=PROJET)

    assert event.to_dict()["projet_id"] == PROJET
    assert Event.from_dict(event.to_dict()).projet_id == PROJET
    assert Event.from_dict({**event.to_dict(), "projet_id": "../evasion"}).projet_id is None
    assert Event.from_dict({**event.to_dict(), "projet_id": None}).projet_id is None


# --- ③ La projection ---------------------------------------------------------


def test_la_tache_projetee_porte_le_projet_de_son_evenement() -> None:
    state = ControlTowerState()

    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))

    assert state.tache("t1").projet_id == PROJET
    assert state.tache("t1").to_dict()["projet_id"] == PROJET


def test_un_evenement_sans_projet_n_efface_pas_celui_deja_pose() -> None:
    """Inconnu ≠ absent : un événement muet sur le projet ne détache pas la tâche."""
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))

    state.appliquer(_evenement(tache_id="t1", run_id="run-1", statut="terminee"))

    assert state.tache("t1").projet_id == PROJET


def test_le_run_herite_du_projet_de_sa_premiere_etape() -> None:
    """Un run publié hors de l'API n'émet aucun lancement : ses étapes font foi."""
    state = ControlTowerState()

    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))
    state.appliquer(_evenement(tache_id="t2", run_id="run-1", projet_id=AUTRE))

    # Le premier vu fait foi : un run n'appartient pas à deux projets.
    assert state.execution("run-1").projet_id == PROJET
    assert state.execution("run-1").resume()["projet_id"] == PROJET


def test_les_vues_de_la_projection_se_filtrent_par_portee() -> None:
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))
    state.appliquer(_evenement(tache_id="t2", run_id="run-2", projet_id=AUTRE))
    state.appliquer(_evenement(tache_id="t3", run_id="run-3"))  # aucun projet

    assert [t.id for t in state.taches()] == ["t1", "t2", "t3"]
    assert [t.id for t in state.taches(PorteeProjet.tous())] == ["t1", "t2", "t3"]
    assert [t.id for t in state.taches(PorteeProjet.projet(PROJET))] == ["t1"]
    assert [e.run_id for e in state.executions(PorteeProjet.projet(PROJET))] == ["run-1"]
    # Une tâche sans projet n'apparaît dans aucune vue de projet : on ne devine
    # pas — et `aucun` (#277) est la seule vue qui la montre pour elle-même.
    assert [t.id for t in state.taches(PorteeProjet.projet(AUTRE))] == ["t2"]
    assert [t.id for t in state.taches(PorteeProjet.aucun())] == ["t3"]
    assert state.taches(PorteeProjet.projet("prj-inconnu")) == []


def test_une_validation_herite_du_projet_de_sa_tache() -> None:
    """`validation.demande` ne porte pas de projet : la projection le recolle (#277)."""
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))
    state.appliquer(
        Event(type="validation.demande", tache_id="t1", agent="developpeur", titre="Publier")
    )

    assert state.validation("t1").projet_id == PROJET
    assert state.validation("t1").to_dict()["projet_id"] == PROJET
    assert [v.tache_id for v in state.validations(PorteeProjet.projet(PROJET))] == ["t1"]
    assert state.validations(PorteeProjet.projet(AUTRE)) == []


def test_une_validation_deposee_avant_que_la_tache_ait_son_projet_le_rattrape() -> None:
    """L'ordre des événements ne doit pas sortir une validation de son propre projet."""
    state = ControlTowerState()
    state.appliquer(
        Event(type="validation.demande", tache_id="t1", agent="developpeur", titre="Publier")
    )
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))

    assert state.validation("t1").projet_id == PROJET


def test_le_grand_livre_recolle_le_projet_sur_les_lignes_de_tache() -> None:
    """Le projet n'a pas de coût : il arrive aussi sur des événements sans usage."""
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=PROJET))
    state.appliquer(
        _evenement(tache_id="t1", run_id="run-1", usage=StepUsage(cost_usd=0.5))
    )

    livre = state.execution("run-1").cout
    ligne = next(e for e in livre.tasks if e.task_id == "t1")

    assert ligne.project_id == PROJET


# --- ④ Le moteur --------------------------------------------------------------


def test_le_run_fait_heriter_son_projet_a_chaque_tache_du_plan() -> None:
    journal = RunJournal()

    asyncio.run(_moteur(_plan_json(_tache("t1"), _tache("t2"))).run(
        "Objectif", journal=journal, projet_id=PROJET
    ))

    portes = {ligne.projet_id for ligne in journal.records if ligne.etape != "planification"}
    assert portes == {PROJET}


def test_une_tache_qui_porte_deja_un_projet_garde_le_sien() -> None:
    """Le plus précis gagne — même régime que la référence de ticket externe (#187)."""
    journal = RunJournal()
    plan = _plan_json(_tache("t1", projet_id=AUTRE), _tache("t2"))

    asyncio.run(_moteur(plan).run("Objectif", journal=journal, projet_id=PROJET))

    par_tache = {ligne.etape: ligne.projet_id for ligne in journal.records}
    assert par_tache["t1"] == AUTRE
    assert par_tache["t2"] == PROJET


def test_la_planification_est_une_depense_du_projet() -> None:
    """Sinon le total d'un projet et la somme de ses runs divergeraient (convention #57)."""
    journal = RunJournal()

    asyncio.run(_moteur(_plan_json(_tache("t1"))).run(
        "Objectif", journal=journal, projet_id=PROJET
    ))

    planification = [ligne for ligne in journal.records if ligne.etape == "planification"]
    assert planification
    assert all(ligne.projet_id == PROJET for ligne in planification)


def test_un_run_sans_projet_se_deroule_a_l_identique() -> None:
    """`None` est le comportement d'avant ce lot : rien ne doit en dépendre."""
    journal = RunJournal()

    rapport = asyncio.run(_moteur(_plan_json(_tache("t1"))).run("Objectif", journal=journal))

    assert len(rapport.reussies) == 1
    assert all(ligne.projet_id is None for ligne in journal.records)


# --- ⑤ Les vues filtrées de l'API --------------------------------------------


@pytest.fixture()
def maison(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Un dossier utilisateur factice — même raison qu'en #221/#223.

    Sous Windows le `tmp_path` de pytest vit dans `AppData/Local/Temp`, que la
    validation de racine refuse à raison : sans cette isolation, déclarer un
    projet échouerait pour une bonne raison, mais pas celle qu'on mesure ici.
    """
    maison = tmp_path / "maison"
    maison.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: maison))
    return maison


@pytest.fixture()
def projets(maison: Path, tmp_path: Path) -> ServiceProjets:
    """Deux projets réellement **déclarés** : la portée n'accepte qu'eux (#277)."""
    service = ServiceProjets(ProjectStore(tmp_path / "depot"))
    for nom in ("depensio", "autre"):
        (maison / nom).mkdir()
        service.creer(nom, str(maison / nom))
    return service


@pytest.fixture()
def ids(projets: ServiceProjets) -> tuple[str, str]:
    """Les identifiants **engendrés** des deux projets déclarés (`prj-<empreinte>`)."""
    declares = projets.lister()
    return declares[0]["id"], declares[1]["id"]


@pytest.fixture()
def client(projets: ServiceProjets, ids: tuple[str, str]) -> TestClient:
    """TestClient sur bus mémoire, avec deux projets et un travail sans projet."""
    projet, autre = ids
    state = ControlTowerState()
    state.appliquer(
        _evenement(
            tache_id="t1", run_id="run-1", projet_id=projet, usage=StepUsage(cost_usd=1.0)
        )
    )
    state.appliquer(
        _evenement(
            tache_id="t2", run_id="run-2", projet_id=autre, usage=StepUsage(cost_usd=2.0)
        )
    )
    state.appliquer(_evenement(tache_id="t3", run_id="run-3", usage=StepUsage(cost_usd=4.0)))
    with TestClient(
        create_app(bus=InMemoryEventBus(), state=state, projets=projets)
    ) as client:
        yield client


@pytest.mark.parametrize(
    "route",
    ["/api/taches", "/api/executions", "/api/analytics/couts", "/api/validations"],
)
def test_une_lecture_sans_projet_est_refusee_avec_son_motif(
    client: TestClient, route: str
) -> None:
    """« Rien plutôt qu'un mélange » (#277) : l'API ne devine plus le périmètre.

    Un refus se diagnostique ; une liste vide se confondrait avec un projet sans
    activité, et la vue transverse d'avant se confondait avec un seul projet.
    """
    reponse = client.get(route)

    assert reponse.status_code == 422, reponse.text
    assert reponse.json()["detail"]["motif"] == "projet-requis"


def test_un_projet_inconnu_est_refuse_comme_le_refuse_le_service_des_projets(
    client: TestClient,
) -> None:
    """404 motivé, par la même porte que `GET /api/projets/{id}` — pas une vue vide."""
    reponse = client.get("/api/taches", params={"projet": "prj-jamais-vu"})

    assert reponse.status_code == 404
    assert reponse.json()["detail"]["motif"] == "projet-inconnu"


def test_un_identifiant_mal_forme_est_refuse_comme_un_projet_inconnu(
    client: TestClient,
) -> None:
    """Il ne peut désigner aucun projet du dépôt (#221) : même refus, même code."""
    reponse = client.get("/api/taches", params={"projet": "../evasion"})

    assert reponse.status_code == 404
    assert reponse.json()["detail"]["motif"] == "projet-inconnu"


def test_le_kanban_transverse_se_demande_explicitement(client: TestClient) -> None:
    """`?projet=tous` rend ce que rendait l'absence de paramètre — en le disant."""
    taches = client.get("/api/taches", params={"projet": "tous"}).json()

    assert [t["id"] for t in taches] == ["t1", "t2", "t3"]


def test_le_kanban_d_un_projet_ne_montre_que_ses_taches(
    client: TestClient, ids: tuple[str, str]
) -> None:
    projet, _ = ids
    taches = client.get("/api/taches", params={"projet": projet}).json()

    assert [t["id"] for t in taches] == ["t1"]
    assert taches[0]["projet_id"] == projet


def test_le_kanban_hors_projet_montre_ce_qui_echappe_au_cadre(client: TestClient) -> None:
    """`?projet=aucun` (#277) : la vue qu'aucun paramètre ne permettait d'atteindre."""
    taches = client.get("/api/taches", params={"projet": "aucun"}).json()

    assert [t["id"] for t in taches] == ["t3"]
    assert taches[0]["projet_id"] is None


def test_les_executions_se_filtrent_par_projet(
    client: TestClient, ids: tuple[str, str]
) -> None:
    projet, _ = ids
    assert len(client.get("/api/executions", params={"projet": "tous"}).json()) == 3
    filtrees = client.get("/api/executions", params={"projet": projet}).json()
    assert [e["run_id"] for e in filtrees] == ["run-1"]
    assert filtrees[0]["projet_id"] == projet


def test_la_depense_d_un_projet_ignore_ce_qui_ne_lui_appartient_pas(
    client: TestClient, ids: tuple[str, str]
) -> None:
    projet, _ = ids
    tout = client.get("/api/analytics/couts", params={"projet": "tous"}).json()
    du_projet = client.get("/api/analytics/couts", params={"projet": projet}).json()

    assert tout["projet"] is None
    assert tout["portee"] == "tous"
    assert tout["total"]["cout_usd"] == pytest.approx(7.0)
    assert du_projet["projet"] == projet
    assert du_projet["portee"] == projet
    assert du_projet["total"]["cout_usd"] == pytest.approx(1.0)


def test_un_travail_sans_projet_n_entre_dans_le_total_d_aucun() -> None:
    state = ControlTowerState()
    state.appliquer(
        _evenement(
            tache_id="t1", run_id="run-1", projet_id=PROJET, usage=StepUsage(cost_usd=1.0)
        )
    )
    state.appliquer(_evenement(tache_id="t3", run_id="run-1", usage=StepUsage(cost_usd=4.0)))

    agrege = agrege_couts(state.executions(), portee=PorteeProjet.projet(PROJET))

    assert agrege.total.cost_usd == pytest.approx(1.0)
    assert [t.tache_id for t in agrege.taches] == ["t1"]


def test_le_flux_temps_reel_ne_livre_pas_l_evenement_d_un_autre_projet(
    client: TestClient, ids: tuple[str, str]
) -> None:
    """Troisième critère #277 : le WebSocket suit exactement la règle du REST."""
    projet, autre = ids
    with client.websocket_connect(f"/ws/evenements?projet={projet}") as socket:
        client.post("/api/taches/t2/reassigner", json={"agent": "developpeur"})
        client.post("/api/taches/t1/reassigner", json={"agent": "developpeur"})

        # t2 appartient à `autre` : la socket ne doit voir que t1, sans quoi
        # elle bloquerait ici sur l'événement suivant plutôt que de le sauter.
        recu = socket.receive_json()

    assert recu["tache_id"] == "t1"
    assert recu["projet_id"] == projet
    assert autre != projet


def test_le_flux_temps_reel_refuse_une_portee_absente_en_le_disant(
    client: TestClient,
) -> None:
    """Le motif part **sur la socket** : un échec de poignée de main serait muet."""
    with client.websocket_connect("/ws/evenements") as socket:
        assert socket.receive_json()["erreur"]["motif"] == "projet-requis"


def test_le_lancement_d_un_run_accepte_un_projet_et_ecarte_un_identifiant_douteux(
    client: TestClient,
) -> None:
    """Un `projet_id` mal formé n'échoue pas le lancement : le run part sans projet."""
    corps = {"objectif": "Faire quelque chose", "projet_id": "../evasion"}

    reponse = client.post("/api/executions", json=corps)

    # Le lancement est accepté (202) : l'appartenance n'est pas une condition d'exécution.
    assert reponse.status_code == 202, reponse.text


def test_les_validations_d_un_projet_ne_montrent_que_les_siennes(
    projets: ServiceProjets, ids: tuple[str, str]
) -> None:
    """La file de validation est cadrée comme le reste — pas seulement son refus.

    Les tests d'au-dessus vérifient qu'une lecture **sans** projet est refusée
    sur cette route ; celui-ci vérifie ce qu'elle rend **avec**. La distinction
    compte : une validation est une demande d'action sur le projet de quelqu'un,
    et la voir depuis un autre projet serait la faute la plus coûteuse de la
    vague — on décide sur ce qu'on voit.
    """
    projet, autre = ids
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=projet))
    state.appliquer(_evenement(tache_id="t2", run_id="run-2", projet_id=autre))
    for tache in ("t1", "t2"):
        state.appliquer(
            Event(type="validation.demande", tache_id=tache, agent="devops", titre="Publier")
        )

    with TestClient(
        create_app(bus=InMemoryEventBus(), state=state, projets=projets)
    ) as client:
        vues = client.get("/api/validations", params={"projet": projet}).json()

    assert [v["tache_id"] for v in vues] == ["t1"]
    assert vues[0]["projet_id"] == projet


def test_les_questions_d_un_projet_ne_montrent_que_les_siennes(
    projets: ServiceProjets, ids: tuple[str, str]
) -> None:
    """La file des **questions d'agents** (#1023) se cadre comme sa voisine (#1027).

    Elle est arrivée après la vague #277 et par une autre porte — un canal du
    moteur, pas une vue —, si bien que son `?projet=` obligatoire n'avait aucun
    lecteur ici. La raison est celle des validations, et elle est même plus
    directe : répondre à une question fait **reprendre un agent**, et répondre
    pour un travail qu'on ne pilote pas est la faute que cette vague existe pour
    empêcher.

    Le **repli sur la tâche** est éprouvé positivement au passage : la question
    retenue ne porte **aucun** `projet_id` et hérite de celui de sa tâche, déjà
    projetée — c'est le cas courant, puisqu'un `tache.statut` précède toujours la
    question d'une tâche en vol.
    """
    projet, autre = ids
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=projet))
    state.appliquer(_evenement(tache_id="t2", run_id="run-2", projet_id=autre))
    # `t1` hérite (aucun projet sur l'événement), `t2` porte le sien.
    for tache, porte in (("t1", None), ("t2", autre)):
        state.appliquer(
            Event(
                type="question.demande",
                tache_id=tache,
                agent="bdd",
                titre="Rédiger le schéma",
                description="Postgres ou SQLite ?",
                hypothese="je pars sur SQLite",
                question_id=f"{tache}:9f1c",
                projet_id=porte,
            )
        )

    with TestClient(
        create_app(bus=InMemoryEventBus(), state=state, projets=projets)
    ) as client:
        vues = client.get("/api/questions", params={"projet": projet}).json()

    assert [q["question_id"] for q in vues] == ["t1:9f1c"]
    assert vues[0]["projet_id"] == projet


# --- ⑥ Le journal requêtable, cadré comme les autres vues (#277) --------------
#
# Le journal n'était servi que par les **fixtures** jusqu'à #478 — sans elles il
# répondait 501 avant même de regarder la portée —, si bien qu'il échappait aux
# tests d'au-dessus, qui tournent sur une projection réelle. Il est désormais
# servi pour de vrai (`maestro.controltower.journal`) et se cadre donc comme le
# reste : par les événements qu'on lui consigne. C'est la vue la plus exposée au
# mélange — un fil d'activité qui montre le travail d'un autre projet se lit « il
# se passe quelque chose ici ».


@pytest.fixture()
def client_journal(projets: ServiceProjets, ids: tuple[str, str]) -> TestClient:
    """App réelle dont le journal durable porte déjà des entrées des deux bords."""
    projet, autre = ids
    log = InMemoryEventLog()
    # Un run par projet : l'entrée sans projet est celle d'un run qui n'en a pas.
    # Posée dans un run qui en a un, le rejeu la rattacherait à ce projet
    # (#1290) — ce qui n'est pas ce que mesure « hors projet ».
    for run_id, projet_id in (("r1", projet), ("r1", projet), ("r2", autre), ("r3", None)):
        asyncio.run(
            log.consigner(
                Event(
                    type=EVENEMENT_TACHE_STATUT,
                    run_id=run_id,
                    tache_id="t1",
                    statut="en_cours",
                    projet_id=projet_id,
                )
            )
        )
    app = create_app(
        bus=InMemoryEventBus(),
        state=ControlTowerState(),
        projets=projets,
        event_log=log,
    )
    with TestClient(app) as client:
        yield client


def test_le_journal_refuse_lui_aussi_une_lecture_sans_projet(
    client_journal: TestClient,
) -> None:
    """Même contrat, même motif que les quatre autres vues qui agrègent."""
    reponse = client_journal.get("/api/journal")

    assert reponse.status_code == 422
    assert reponse.json()["detail"]["motif"] == "projet-requis"


def test_le_journal_separe_transverse_projet_et_hors_projet(
    client_journal: TestClient,
    ids: tuple[str, str],
) -> None:
    """Les trois portées sur le même jeu : la règle est bien appliquée aux entrées.

    Le journal porte quatre entrées — deux du projet, une d'un autre, une sans
    projet. `tous` les rend toutes, une portée de projet **seulement les
    siennes** (jamais celles qui n'ont pas de projet, #222), et `aucun` rend une
    page **vide mais valide** de tout ce qui appartient à quelqu'un — pas un
    refus, pas la liste entière. C'est la différence que #277 a rendue
    observable.
    """
    projet, _ = ids
    transverse = client_journal.get("/api/journal", params={"projet": "tous"}).json()
    du_projet = client_journal.get("/api/journal", params={"projet": projet}).json()
    hors_projet = client_journal.get("/api/journal", params={"projet": "aucun"}).json()

    assert transverse["total"] == 4
    assert du_projet["total"] == 2
    assert {e["projet_id"] for e in du_projet["entrees"]} == {projet}
    assert hors_projet["total"] == 1
    assert hors_projet["entrees"][0]["projet_id"] is None


def test_le_journal_filtre_ses_entrees_sur_la_portee_demandee() -> None:
    """La règle elle-même, mesurée sans HTTP : `portee.retient` décide, entrée par entrée.

    Le passer par l'API demanderait de **déclarer** chaque projet dans le dépôt
    (la portée n'accepte qu'un projet existant), alors que ce qu'on mesure est le
    filtre, pas la résolution.
    """
    journal = ServiceJournal()
    for projet_id in (PROJET, AUTRE, None):
        journal.consigner(Event(type=EVENEMENT_TACHE_STATUT, projet_id=projet_id))

    assert journal.page(portee=PorteeProjet.tous())["total"] == 3
    assert journal.page(portee=PorteeProjet.projet(PROJET))["total"] == 1
    assert journal.page(portee=PorteeProjet.projet("prj-fantome"))["total"] == 0
    assert journal.page(portee=PorteeProjet.aucun())["total"] == 1


# --- ⑦ Le contrat de portée pris pour lui-même (#277) -------------------------


def test_la_portee_rappelle_ce_qui_a_ete_demande() -> None:
    """`libelle` est ce que les réponses renvoient : la portée servie, jamais déduite.

    Sans lui, un client devrait deviner le périmètre d'une réponse à partir de
    son contenu — et une liste vide ne dit rien du périmètre qui l'a produite.
    """
    assert PorteeProjet.tous().libelle == "tous"
    assert PorteeProjet.aucun().libelle == "aucun"
    assert PorteeProjet.projet(PROJET).libelle == PROJET


def test_les_mots_reserves_ne_consultent_pas_le_depot() -> None:
    """`tous` et `aucun` sont résolus sans dépôt : aucun projet ne peut les masquer."""

    class _DepotQuiDitNon:
        def existe(self, _identifiant: str) -> bool:
            return False

    depot = _DepotQuiDitNon()

    assert resoudre_portee("tous", projet_connu=depot).transverse is True
    assert resoudre_portee("aucun", projet_connu=depot).projet_id is None


@pytest.mark.parametrize("brut", [None, "", "   "])
def test_une_portee_vide_est_refusee_et_le_message_donne_les_trois_formes(
    brut: str | None,
) -> None:
    """Le refus doit être **actionnable** : il nomme les trois valeurs acceptées."""
    with pytest.raises(PorteeRefusee) as capture:
        resoudre_portee(brut)

    assert capture.value.motif == "projet-requis"
    assert "tous" in str(capture.value) and "aucun" in str(capture.value)


def test_un_depot_injoignable_n_invente_pas_un_projet_inconnu() -> None:
    """Un incident de stockage ne doit pas ressortir en diagnostic faux.

    Refuser ici dirait « ce projet n'existe pas » d'un projet qui existe
    peut-être : la vue est accordée sur la seule forme de l'identifiant et
    ressortira vide si rien ne lui correspond, ce qui est vrai et vérifiable.
    """

    class _DepotEnPanne:
        def existe(self, _identifiant: str) -> bool:
            raise OSError("dépôt illisible")

    portee = resoudre_portee(PROJET, projet_connu=_DepotEnPanne())

    assert portee.projet_id == PROJET


def test_un_identifiant_mal_forme_est_refuse_meme_sans_depot_pour_le_dire() -> None:
    """Il ne peut désigner aucun projet (#221) : le refus ne dépend d'aucune lecture."""
    with pytest.raises(PorteeRefusee) as capture:
        resoudre_portee("../evasion")

    assert capture.value.motif == "projet-inconnu"


# --- ⑧ Un projet naît sans agent (#1042) -----------------------------------------------
#
# Le critère se lit sur les deux vues du parc, et il se lit en creux : une liste
# **vide**. C'est pour cela qu'il est mesuré ici, où les projets sont réellement
# déclarés — une liste vide parce qu'un projet est inconnu ne prouverait rien.


@pytest.fixture()
def client_parc(projets: ServiceProjets, tmp_path: Path) -> TestClient:
    """TestClient sur un dépôt d'agents **vide** : l'état d'un poste qui vient de naître."""
    with TestClient(
        create_app(
            bus=InMemoryEventBus(),
            state=ControlTowerState(),
            projets=projets,
            agents_store=AgentStore(tmp_path / "agents"),
        )
    ) as client:
        yield client


def test_un_projet_neuf_n_a_aucun_agent(
    client_parc: TestClient, ids: tuple[str, str]
) -> None:
    """Le critère de #1042 : créer ou importer un projet n'instancie **aucun** agent."""
    projet, _ = ids

    assert client_parc.get("/api/catalogue", params={"projet": projet}).json() == []
    assert client_parc.get("/api/agents", params={"projet": projet}).json() == []


def test_les_gabarits_restent_lisibles_hors_projet(client_parc: TestClient) -> None:
    """Ce que #1042 retire est l'instanciation, pas la matière.

    Au niveau gabarit — `?projet=` omis — les cinq rôles du code sont là, dans
    leur ordre : c'est ce que l'analyse d'équipe consulte (#1039), et c'est là que
    leurs réglages s'éditent.
    """
    fiches = client_parc.get("/api/catalogue").json()

    assert [f["nom"] for f in fiches] == [a.nom for a in GABARITS_DU_CODE]


def test_un_gabarit_n_est_pas_une_fiche_du_projet(
    client_parc: TestClient, ids: tuple[str, str]
) -> None:
    """La fiche d'un gabarit répond comme la liste : 404 sur un projet.

    Sans cette symétrie, `GET /api/catalogue/{nom}?projet=` servirait un agent que
    `GET /api/catalogue?projet=` ne liste pas — et l'écran du projet montrerait un
    membre d'équipe que le projet n'a pas.
    """
    projet, _ = ids
    nom = GABARITS_DU_CODE[0].nom

    assert client_parc.get(f"/api/catalogue/{nom}").status_code == 200
    reponse = client_parc.get(f"/api/catalogue/{nom}", params={"projet": projet})
    assert reponse.status_code == 404


# --- ⑦ Le chat direct avec un agent d'équipe (#1175) ---------------------------


@pytest.fixture()
def client_chat_equipe(projets: ServiceProjets, tmp_path: Path) -> TestClient:
    """Un poste neuf dont le chat répond sans modèle, en nommant le rôle qui parle."""
    from maestro.controltower.chat import ChatStore, RepondeurScripte

    with TestClient(
        create_app(
            bus=InMemoryEventBus(),
            state=ControlTowerState(),
            projets=projets,
            agents_store=AgentStore(tmp_path / "agents"),
            chat_store=ChatStore(tmp_path / "chat"),
            chat_repondeur=RepondeurScripte(),
        )
    ) as client:
        yield client


def _recrute(client: TestClient, projet: str, nom: str, role: str) -> None:
    corps = {
        "nom": nom,
        "role": role,
        "competences": ["python"],
        "playbook": f"Tu es {role}.",
    }
    reponse = client.post("/api/catalogue", params={"projet": projet}, json=corps)
    assert reponse.status_code == 201, reponse.text


def test_le_chat_d_un_agent_d_equipe_repond_dans_son_projet(
    client_chat_equipe: TestClient, ids: tuple[str, str]
) -> None:
    """Le critère 1 : `developpeur-2` rendait 404, faute de chercher dans son projet."""
    projet, _ = ids
    _recrute(client_chat_equipe, projet, "developpeur-2", "Développeur de Depensio")

    # Hors projet, ce n'est pas un gabarit : 404, comme avant.
    assert client_chat_equipe.get("/api/chat/developpeur-2").status_code == 404
    assert (
        client_chat_equipe.get("/api/chat/developpeur-2", params={"projet": projet}).status_code
        == 200
    )
    envoi = client_chat_equipe.post(
        "/api/chat/developpeur-2/messages",
        params={"projet": projet},
        json={"contenu": "Salut"},
    )
    assert envoi.status_code == 201
    # C'est **sa** fiche qui répond, rôle du projet compris.
    assert "Développeur de Depensio" in envoi.json()["messages"][1]["contenu"]


def test_deux_projets_ne_melent_pas_les_conversations_d_agents_homonymes(
    client_chat_equipe: TestClient, ids: tuple[str, str]
) -> None:
    """Le critère 2 : deux équipes ont chacune leur `developpeur-2`, et leur fil à elles.

    Le dépôt de chat était unique et rangé par nom d'agent : un agent de projet y
    aurait partagé ses conversations avec son homonyme de l'autre projet.
    """
    depensio, autre = ids
    _recrute(client_chat_equipe, depensio, "developpeur-2", "Développeur de Depensio")
    _recrute(client_chat_equipe, autre, "developpeur-2", "Développeur de l'autre projet")

    client_chat_equipe.post(
        "/api/chat/developpeur-2/messages",
        params={"projet": depensio},
        json={"contenu": "Message pour Depensio"},
    )
    fil_autre = client_chat_equipe.get(
        "/api/chat/developpeur-2", params={"projet": autre}
    ).json()

    assert all("Depensio" not in m["contenu"] for m in fil_autre["messages"])
    reponse = client_chat_equipe.post(
        "/api/chat/developpeur-2/messages",
        params={"projet": autre},
        json={"contenu": "Et toi ?"},
    ).json()
    assert "Développeur de l'autre projet" in reponse["messages"][1]["contenu"]


def test_l_assistance_ignore_le_projet_de_configuration(
    client_chat_equipe: TestClient, ids: tuple[str, str]
) -> None:
    """Les fils système restent hors de tout projet : l'écran peut cadrer tous ses appels."""
    projet, _ = ids
    assert (
        client_chat_equipe.get("/api/chat/assistance", params={"projet": projet}).status_code
        == 200
    )


# --- ⑨ La fin d'un run atteint la vue de son projet (#1290) -------------------
#
# Le retex du 2026-09-24 : un run fini depuis quinze minutes en base restait
# « En cours » à l'écran. Son issue part **sans projet** — c'est ce que publie un
# hôte détaché qui solde son run (`bridge.solder_le_run`), et l'hôte en process
# aussi —, si bien que la connexion d'une vue de projet, qui ne retient que
# l'égalité stricte (`PorteeProjet.retient`), ne la recevait jamais. La pompe
# rattache désormais un événement sans projet au projet **de son run**, lu dans
# la projection avant de diffuser : un seul endroit pour tous les émetteurs.


def _cycle_de_vie(run_id: str, statut: str) -> Event:
    """L'issue d'un run telle qu'un hôte la publie : sans `projet_id`."""
    return Event(type=EVENEMENT_EXECUTION_STATUT, run_id=run_id, statut=statut)


@pytest.fixture()
def flux(projets: ServiceProjets, ids: tuple[str, str]):
    """App réelle sur bus mémoire : `run-1` est au premier projet, `run-2` à l'autre.

    Chaque run tient son projet de sa première étape, comme un run lancé depuis
    la Control Tower le tient de son lancement. Rend le client **et** le bus, sur
    lequel le test publie ce qu'un hôte de run publierait.
    """
    projet, autre = ids
    bus = InMemoryEventBus()
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t1", run_id="run-1", projet_id=projet))
    state.appliquer(_evenement(tache_id="t2", run_id="run-2", projet_id=autre))
    with TestClient(create_app(bus=bus, state=state, projets=projets)) as client:
        yield client, bus


@pytest.mark.parametrize(
    "statut",
    [EXECUTION_TERMINEE, EXECUTION_ECHEC, EXECUTION_ANNULEE, ORDRE_PAUSE, ORDRE_REPRISE],
)
def test_le_cycle_de_vie_d_un_run_atteint_la_vue_de_son_projet_sans_porter_de_projet(
    flux, ids: tuple[str, str], statut: str
) -> None:
    """Le critère 1 : fin, pause, reprise et annulation, quel que soit l'hôte.

    Un **témoin** qui porte son projet suit l'issue sur le bus : sans le
    rattachement, c'est lui qui arrive le premier — le test échoue au lieu de
    bloquer sur une trame qui ne viendra jamais.
    """
    client, bus = flux
    projet, _ = ids
    with client.websocket_connect(f"/ws/evenements?projet={projet}") as socket:
        client.portal.call(bus.publish, _cycle_de_vie("run-1", statut))
        client.portal.call(
            bus.publish, _evenement(tache_id="t1", run_id="run-1", projet_id=projet)
        )
        recu = socket.receive_json()

    assert recu["type"] == EVENEMENT_EXECUTION_STATUT
    assert recu["statut"] == statut
    assert recu["projet_id"] == projet


def test_le_recit_de_fin_atteint_lui_aussi_la_vue_du_projet(
    flux, ids: tuple[str, str]
) -> None:
    """Le message du fil qui raconte la fin (#1224) porte le run, pas le projet.

    C'est lui qui fait relire l'état à la vue du projet quand l'issue et le récit
    se suivent : le rattacher par le même geste couvre « les messages du chat »
    que le ticket nomme.
    """
    client, bus = flux
    projet, _ = ids
    recit = Event(
        type=EVENEMENT_CHAT_MESSAGE, run_id="run-1", agent="orchestration", statut="agent"
    )
    with client.websocket_connect(f"/ws/evenements?projet={projet}") as socket:
        client.portal.call(bus.publish, recit)
        client.portal.call(
            bus.publish, _evenement(tache_id="t1", run_id="run-1", projet_id=projet)
        )
        recu = socket.receive_json()

    assert recu["type"] == EVENEMENT_CHAT_MESSAGE
    assert recu["projet_id"] == projet


def test_la_fin_d_un_run_n_atteint_pas_la_vue_d_un_autre_projet(
    flux, ids: tuple[str, str]
) -> None:
    """Le rattachement lit le projet **du run**, il n'élargit rien (#277)."""
    client, bus = flux
    _, autre = ids
    with client.websocket_connect(f"/ws/evenements?projet={autre}") as socket:
        client.portal.call(bus.publish, _cycle_de_vie("run-1", EXECUTION_TERMINEE))
        client.portal.call(
            bus.publish, _evenement(tache_id="t2", run_id="run-2", projet_id=autre)
        )
        recu = socket.receive_json()

    assert recu["type"] == EVENEMENT_TACHE_STATUT
    assert recu["run_id"] == "run-2"


def test_un_run_sans_projet_reste_hors_de_toute_vue_de_projet(
    projets: ServiceProjets, ids: tuple[str, str]
) -> None:
    """Rien n'est deviné : un run qui ne relève d'aucun projet ne s'en voit pas prêter un."""
    projet, _ = ids
    bus = InMemoryEventBus()
    state = ControlTowerState()
    state.appliquer(_evenement(tache_id="t3", run_id="run-3"))
    with TestClient(create_app(bus=bus, state=state, projets=projets)) as client:
        with client.websocket_connect("/ws/evenements?projet=aucun") as socket:
            client.portal.call(bus.publish, _cycle_de_vie("run-3", EXECUTION_TERMINEE))
            recu = socket.receive_json()

    assert recu["run_id"] == "run-3"
    assert recu["projet_id"] is None


def test_la_fin_d_un_run_se_relit_dans_le_journal_de_son_projet(
    flux, ids: tuple[str, str]
) -> None:
    """Le journal requêtable consigne l'événement **rattaché** (#478).

    Un client qui recharge sur une trame qu'il vient de recevoir doit la
    retrouver dans l'historique de sa vue : diffuser l'issue au projet sans la
    consigner au projet ferait mentir cette promesse de la pompe.
    """
    client, bus = flux
    projet, _ = ids
    with client.websocket_connect(f"/ws/evenements?projet={projet}") as socket:
        client.portal.call(bus.publish, _cycle_de_vie("run-1", EXECUTION_TERMINEE))
        # Le témoin garantit qu'une trame arrive, rattachement ou non : la pompe
        # traite dans l'ordre, donc l'issue est consignée quand elle la reçoit.
        client.portal.call(
            bus.publish, _evenement(tache_id="t1", run_id="run-1", projet_id=projet)
        )
        socket.receive_json()

    page = client.get(
        "/api/journal", params={"projet": projet, "type": EVENEMENT_EXECUTION_STATUT}
    ).json()
    assert [(e["run_id"], e["statut"]) for e in page["entrees"]] == [
        ("run-1", EXECUTION_TERMINEE)
    ]


def test_le_rejeu_rattache_aussi_la_fin_d_un_run_a_son_projet(
    projets: ServiceProjets, ids: tuple[str, str]
) -> None:
    """Après un redémarrage, le journal d'un projet porte encore la fin de ses runs.

    Le journal durable garde l'événement tel qu'il a été publié — sans projet —,
    et c'est au rejeu que la projection, qui a déjà vu le lancement, le rattache.
    """
    projet, _ = ids
    log = InMemoryEventLog()
    for event in (
        _evenement(tache_id="t1", run_id="run-1", projet_id=projet),
        _cycle_de_vie("run-1", EXECUTION_ECHEC),
    ):
        asyncio.run(log.consigner(event))
    app = create_app(
        bus=InMemoryEventBus(), state=ControlTowerState(), projets=projets, event_log=log
    )
    with TestClient(app) as client:
        page = client.get(
            "/api/journal", params={"projet": projet, "type": EVENEMENT_EXECUTION_STATUT}
        ).json()

    assert [(e["run_id"], e["projet_id"]) for e in page["entrees"]] == [("run-1", projet)]
