"""`/idee` et les trois verbes qui ordonnent la file (#1013, docs/10 §5.2).

Une idée exposée en conversation se transforme en tickets **et** fait sa place dans la file. Deux
ordres décident de ce qui se traite en premier, et aucun n'est une liste tenue à part :

- **entre jalons, l'échéance** — `current-milestone` trie par `DUE_DATE` : la date EST l'ordre ;
- **dans un jalon, `prio::`** — `queue.sh` trie par priorité puis par iid.

`/idee` les écrit par trois verbes de `lib.sh` — `milestone-echeance`, `milestone-cree`,
`prio-pose` —, parce que les écritures de forge sont interdites sous `.claude/commands/**`. Cette
suite garde les verbes sur le dépôt jetable du harnais partagé (ni réseau ni compte), puis les
règles du prompt qui décident de ce que la commande fait seule et de ce qu'elle demande.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from harnais_forge import (
    BASH,
    GIT,
    RACINE,
    Depot,
    corps_ticket,
    ecritures,
    ferme,
    jalon,
    monte_depot,
)

pytestmark = [
    pytest.mark.skipif(BASH is None, reason="bash introuvable"),
    pytest.mark.skipif(GIT is None, reason="git introuvable"),
]

LIB = RACINE / "scripts" / "gitlab" / "lib.sh"
IDEE = RACINE / ".claude" / "commands" / "idee.md"
DOCS_10 = RACINE / "docs" / "10-workflow-git.md"
CLAUDE_MD = RACINE / "CLAUDE.md"

JALON = "Continuité & multi-projet"
AUTRE = "Outillage de la forge"


@pytest.fixture
def depot(tmp_path: Path) -> Depot:
    return monte_depot(tmp_path)


@pytest.fixture
def file(tmp_path: Path) -> Depot:
    """Deux jalons actifs : l'un échu au 2027-11-09, l'autre (d'outillage) sans échéance."""
    depot = monte_depot(tmp_path)
    depot.pose_etat(jalons=[
        jalon(JALON, "", ouverts=3, numero=21, echeance="2027-11-09"),
        jalon(AUTRE, "rail: outillage\n", ouverts=2, numero=17),
    ])
    return depot


def jalon_du_double(depot: Depot, titre: str) -> dict:
    """Le jalon tel que l'état du double le porte APRÈS d'éventuelles écritures."""
    etat = json.loads(depot.etat_json.read_text(encoding="utf-8"))
    for entree in etat.get("jalons", []):
        if entree["title"] == titre:
            return entree
    raise AssertionError(f"aucun jalon « {titre} » dans l'état du double")


def prose(chemin: Path) -> str:
    """Le texte d'un fichier, blancs repliés — pour asserter sur une phrase, pas sur sa coupe."""
    return re.sub(r"\s+", " ", chemin.read_text(encoding="utf-8"))


def blocs_de_code(chemin: Path) -> list[str]:
    """Les blocs de code d'un prompt — c'est là que vit une commande QU'IL JOUE."""
    texte = chemin.read_text(encoding="utf-8")
    return re.findall(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", texte, re.M | re.S)


# =================================================================================================
# milestone-echeance — lire ou poser la place d'un jalon dans la file
# =================================================================================================


def test_l_echeance_se_lit_puis_se_pose_et_se_relit(file: Depot) -> None:
    """L'aller-retour : c'est cette relecture que `current-milestone` trie."""
    lue = file.lib("milestone-echeance", JALON)
    assert lue.returncode == 0, lue.stderr
    assert lue.stdout == "2027-11-09\n"

    posee = file.lib("milestone-echeance", JALON, "2027-10-01")
    assert posee.returncode == 0, posee.stderr
    assert "2027-11-09 → 2027-10-01" in posee.stdout
    # Minuit UTC, comme les échéances déjà posées sur le dépôt.
    assert jalon_du_double(file, JALON)["due_on"] == "2027-10-01T00:00:00Z"
    assert file.lib("milestone-echeance", JALON).stdout == "2027-10-01\n"


def test_reposer_la_meme_echeance_n_ecrit_rien(file: Depot) -> None:
    rejoue = file.lib("milestone-echeance", JALON, "2027-11-09")
    assert rejoue.returncode == 0, rejoue.stderr
    assert "rien à écrire" in rejoue.stdout
    assert not ecritures(file)


def test_un_jalon_sans_echeance_est_une_abstention_muette(file: Depot) -> None:
    """Code 3, rien sur stdout — il se range dernier de son rail : une place, pas une panne."""
    absente = file.lib("milestone-echeance", AUTRE)
    assert absente.returncode == 3
    assert absente.stdout == ""
    # Contre-exemple : le verbe sait parler, sans quoi le silence ne prouverait rien.
    file.lib("milestone-echeance", AUTRE, "2027-09-15")
    assert file.lib("milestone-echeance", AUTRE).stdout == "2027-09-15\n"


def test_un_jalon_inconnu_est_nomme(file: Depot) -> None:
    inconnu = file.lib("milestone-echeance", "Phase 42")
    assert inconnu.returncode == 1
    assert "aucun jalon intitulé « Phase 42 »" in inconnu.stderr


@pytest.mark.parametrize("date", ["2027-02-30", "2027-9-1", "demain", "01/10/2027"])
def test_une_date_invalide_est_refusee_avant_la_forge(depot: Depot, date: str) -> None:
    """Le refus gratuit tombe avant tout aller : rien n'est demandé à personne."""
    refus = depot.lib("milestone-echeance", JALON, date)
    assert refus.returncode == 2
    assert "AAAA-MM-JJ" in refus.stderr
    assert not depot.appels(), "une date mal formée se voit sans la forge"


# =================================================================================================
# milestone-cree — un jalon naît avec sa place
# =================================================================================================


def test_un_jalon_produit_nait_avec_son_echeance_et_sans_marqueur(file: Depot) -> None:
    cree = file.lib("milestone-cree", "Projet d'abord", "2027-10-15")
    assert cree.returncode == 0, cree.stderr
    assert "échéance 2027-10-15 (relue), rail produit" in cree.stdout
    neuf = jalon_du_double(file, "Projet d'abord")
    assert neuf["due_on"] == "2027-10-15T00:00:00Z"
    assert neuf["description"] == "", "« produit » est l'absence du marqueur"
    assert file.lib("milestone-echeance", "Projet d'abord").stdout == "2027-10-15\n"


def test_un_jalon_d_outillage_porte_son_marqueur_en_tete(file: Depot) -> None:
    cree = file.lib("milestone-cree", "Forge v2", "2027-12-01", "outillage")
    assert cree.returncode == 0, cree.stderr
    assert jalon_du_double(file, "Forge v2")["description"] == "rail: outillage"


# ─── #1018 : GitHub enregistre la veille d'une échéance envoyée à la création ────────────────────


def test_le_double_enregistre_la_veille_d_une_echeance_postee(file: Depot) -> None:
    """L'échantillon fautif : la forme de #1013 — l'échéance DANS le POST — rend la veille.

    Sans cette moitié, le double serait fidèle à ce qu'on lui envoie, et la suite resterait verte
    sur le verbe qui a rangé le jalon n° 21 un jour trop tôt (2026-09-19).
    """
    (file.racine / "essai-post.sh").write_text(
        'gh api --method POST "repos/equipe-test/maestro/milestones" --raw-field title="Neuf" '
        '--raw-field due_on="2028-01-05T00:00:00Z" >/dev/null\n',
        encoding="utf-8",
        newline="\n",
    )
    assert file._bash("essai-post.sh", cwd=None).returncode == 0
    assert jalon_du_double(file, "Neuf")["due_on"] == "2028-01-04T00:00:00Z"


def test_l_echeance_ne_voyage_pas_dans_le_post_et_se_pose_par_patch(file: Depot) -> None:
    """La correction : le jalon naît sans échéance, le PATCH la pose, puis la fiche est relue."""
    cree = file.lib("milestone-cree", "L'équipe sur mesure", "2028-01-05")
    assert cree.returncode == 0, cree.stderr

    ecrites = [ligne for ligne in ecritures(file) if "/milestones" in ligne]
    creation, pose = ecrites
    assert "--method\tPOST" in creation and "due_on" not in creation
    assert "--method\tPATCH" in pose and "due_on=2028-01-05T00:00:00Z" in pose
    assert jalon_du_double(file, "L'équipe sur mesure")["due_on"] == "2028-01-05T00:00:00Z"


def test_un_titre_deja_pris_est_un_refus_et_rien_n_est_cree(file: Depot) -> None:
    """Pas un succès idempotent : le jalon qui le porte peut être un autre, fermé, d'une phase
    passée — « déjà là » y rangerait des tickets sans que personne l'ait vu."""
    refus = file.lib("milestone-cree", AUTRE, "2027-12-01", "outillage")
    assert refus.returncode == 4
    assert "déjà « Outillage de la forge » (n° 17)" in refus.stderr
    assert "milestone-echeance" in refus.stderr, "le geste d'après est nommé"
    assert not ecritures(file)


@pytest.mark.parametrize(
    "arguments",
    [("Sans date",), ("Date fausse", "2027-13-01"), ("Rail faux", "2027-12-01", "moteur")],
)
def test_la_creation_refuse_avant_la_forge(depot: Depot, arguments: tuple[str, ...]) -> None:
    """L'échéance est obligatoire : un jalon sans date se range dernier, personne ne l'y a mis."""
    refus = depot.lib("milestone-cree", *arguments)
    assert refus.returncode == 2
    assert not depot.appels()


# =================================================================================================
# prio-pose — l'ordre dans un jalon
# =================================================================================================


def pose_ticket(depot: Depot, labels: str, iid: str = "7") -> None:
    depot.pose_etat(issues={iid: corps_ticket("Un ticket", labels, "Corps.")})


def ecritures_de_labels(depot: Depot) -> list[str]:
    return [ligne for ligne in ecritures(depot) if "/labels" in ligne]


def test_la_priorite_est_remplacee_et_l_ajout_precede_le_retrait(depot: Depot) -> None:
    """Une panne entre les deux laisse deux priorités, visibles — jamais un ticket sans priorité."""
    pose_ticket(depot, "type::feature, prio::moyenne")
    posee = depot.lib("prio-pose", "7", "haute")
    assert posee.returncode == 0, posee.stderr
    assert posee.stdout == "#7 : prio::moyenne → prio::haute.\n"

    ajout, retrait = ecritures_de_labels(depot)
    assert "-X\tPOST" in ajout and "labels[]=prio::haute" in ajout
    assert "-X\tDELETE" in retrait and retrait.endswith("issues/7/labels/prio%3A%3Amoyenne")


def test_la_meme_priorite_n_ecrit_rien(depot: Depot) -> None:
    pose_ticket(depot, "prio::haute, type::infra")
    rejoue = depot.lib("prio-pose", "7", "haute")
    assert rejoue.returncode == 0
    assert "déjà prio::haute" in rejoue.stdout
    assert not ecritures(depot)


def test_deux_priorites_sont_reparees_sans_reposer_la_bonne(depot: Depot) -> None:
    """Un ticket qui en porte deux est justement celui qu'il faut réparer : les autres partent."""
    pose_ticket(depot, "prio::basse, prio::haute")
    repare = depot.lib("prio-pose", "7", "haute")
    assert repare.returncode == 0, repare.stderr
    (seule,) = ecritures_de_labels(depot)
    assert "-X\tDELETE" in seule and seule.endswith("prio%3A%3Abasse")


def test_un_ticket_sans_priorite_la_recoit(depot: Depot) -> None:
    pose_ticket(depot, "type::bug")
    posee = depot.lib("prio-pose", "7", "basse")
    assert posee.stdout == "#7 : aucune priorité → prio::basse.\n"
    (seule,) = ecritures_de_labels(depot)
    assert "labels[]=prio::basse" in seule


def test_un_niveau_inconnu_est_refuse_avant_la_forge(depot: Depot) -> None:
    refus = depot.lib("prio-pose", "7", "urgente")
    assert refus.returncode == 2
    assert "haute | moyenne | basse" in refus.stderr
    assert not depot.appels()


# =================================================================================================
# Le double rejoue la fiche d'un jalon : ce qu'il ne peut pas garder lui-même
# =================================================================================================


def test_le_double_rejoue_le_programme_de_la_fiche() -> None:
    """Le `gh` factice n'exécute pas jq : il refait la fiche en Python.

    Toute la suite serait donc verte sur une sélection PÉRIMÉE si le verbe changeait la sienne. Ce
    contrôle épingle le programme que `jalons_rest` reproduit, à l'endroit où il vit.
    """
    texte = LIB.read_text(encoding="utf-8")
    assert (
        "GL_MS_FICHE_JQ='map(select(.title == env.GL_MS_TITRE)) | if length == 0 then empty else "
        '"\\(.[0].number)\\t\\((.[0].due_on // "-")[0:10])\\t\\(.[0].state)" end\''
    ) in texte, "le programme de la fiche a bougé — `jalons_rest` rejoue encore l'ancien"
    assert "milestones?state=all&per_page=100" in texte, "la fiche lit les jalons fermés compris"


# =================================================================================================
# Le prompt de `/idee`
# =================================================================================================


GH_EN_ECRITURE = re.compile(
    r"gh\s+api\s+(?:-X|--method)\s+(?:POST|PATCH|PUT|DELETE)"
    r"|gh\s+(?:issue\s+(?:edit|create|close)|pr\s+(?:merge|edit|close)|label\s+create)\b"
)


def test_le_motif_d_ecriture_sait_dire_oui_et_non() -> None:
    """L'échantillon fautif avant le balayage — un motif creux balaierait sans rien voir."""
    for fautif in (
        'gh issue create --title "x" --body-file f.md',
        "gh api --method PATCH repos/o/r/milestones/17 --raw-field due_on=2027-01-01",
        "gh api -X POST repos/o/r/issues/7/labels -f labels[]=prio::haute",
    ):
        assert GH_EN_ECRITURE.search(fautif), fautif
    for licite in (
        'gh issue list --state all --search "projet in:title,body" --limit 20',
        "bash scripts/gitlab/lib.sh prio-pose 7 haute",
    ):
        assert not GH_EN_ECRITURE.search(licite), licite


def test_la_commande_n_ecrit_jamais_la_forge_a_la_main() -> None:
    """Tickets par `/ticket-create`, jalons et priorités par les verbes — rien d'autre."""
    fautifs = [bloc for bloc in blocs_de_code(IDEE) if GH_EN_ECRITURE.search(bloc)]
    assert not fautifs, f"/idee écrit la forge hors des verbes : {fautifs}"
    texte = prose(IDEE)
    assert "par le skill **`/ticket-create`** et jamais par un `gh issue create` recopié" in texte


def test_la_commande_joue_les_trois_verbes_de_la_file() -> None:
    joues = "\n".join(blocs_de_code(IDEE))
    for verbe in ("milestone-cree", "milestone-echeance", "prio-pose"):
        assert f"bash scripts/gitlab/lib.sh {verbe} " in joues, f"/idee ne joue pas `{verbe}`"


def test_ce_que_la_commande_tranche_seule_et_ce_qu_elle_demande() -> None:
    """Ni silencieuse, ni dépendante : la demande de #1013, écrite en règle."""
    texte = prose(IDEE)
    assert "Tu arbitres seul ce qui ne demande pas d'humain, et tu le dis." in texte
    assert "Tu demandes ce qui en demande — et seulement ça" in texte
    assert "**vraie pause** : rien ne s'écrit côté forge avant la réponse" in texte
    assert "Rien ne naît en double." in texte
    assert "Aucun lexique pour juger" in texte


def test_la_commande_n_abandonne_rien_et_ne_ferme_aucun_jalon() -> None:
    texte = prose(IDEE)
    assert "`/ticket-abandon` est une décision humaine" in texte
    assert "Tu ne **fermes** ni ne **renommes** aucun jalon" in texte
    assert not re.search(r"^\s*/ticket-abandon", IDEE.read_text(encoding="utf-8"), re.M)


def test_la_roadmap_passe_par_un_ticket_repris_par_ticket_start() -> None:
    """Ce qui empêche l'idée de se perdre : l'analyse dans la forge, puis la doc par un ticket."""
    texte = prose(IDEE)
    assert "ticket `type::doc`" in texte
    assert "dont le corps **est l'analyse**" in texte
    assert "**passe la main à `/ticket-start <iid>`**" in texte
    assert "`docs/NN-decision-<slug>.md`" in texte


def test_docs_claude_md_et_l_usage_nomment_les_verbes() -> None:
    docs = prose(DOCS_10)
    claude = prose(CLAUDE_MD)
    usage = LIB.read_text(encoding="utf-8")
    assert "### 5.2 D'une idée au backlog ordonné — `/idee` (#1013)" in docs
    for verbe in ("milestone-echeance", "milestone-cree", "prio-pose"):
        assert verbe in docs and verbe in claude, verbe
        assert f'echo "  {verbe} ' in usage, f"`{verbe}` absent de l'usage de lib.sh"
    assert "`/idee` ⊇ `/ticket-create`" in docs, "le chaînage est déclaré en docs/10 §7.1"


# =================================================================================================
# Deux règles de la file produit (#1517, docs/48 §0 points 3 et 5) : au plus quatre jalons en
# chantier, et rien ne passe devant un jalon ancré — sans arbitrage écrit.
# =================================================================================================

ANCRE = "Phase 9 — Poste de travail : distribution"


def chantiers(n: int, debut: int = 40) -> list[dict]:
    """`n` jalons produit en chantier — ouverts avec un ticket ouvert —, échus avant l'ancre."""
    return [
        jalon(f"Chantier {i}", "", ouverts=2, fermes=1, numero=debut + i, echeance=f"2028-01-1{i}")
        for i in range(n)
    ]


def ancre(echeance: str = "2028-02-01", description: str = "ancre: oui\nCadrage.") -> dict:
    return jalon(ANCRE, description, ouverts=2, fermes=21, numero=27, echeance=echeance)


def ecritures_de_jalons(depot: Depot) -> list[str]:
    return [ligne for ligne in ecritures(depot) if "/milestones" in ligne]


def test_un_jalon_produit_ne_s_ouvre_pas_au_dela_de_quatre_en_chantier(depot: Depot) -> None:
    depot.pose_etat(jalons=chantiers(4))
    refus = depot.lib("milestone-cree", "Un cinquième", "2028-03-01")
    assert refus.returncode == 5, refus.stderr
    assert "déjà 4 jalons en chantier (plafond 4)" in refus.stderr
    assert '--arbitre "<raison>"' in refus.stderr, "le geste d'après est nommé"
    assert not ecritures(depot), "rien n'est créé"


def test_ce_qui_n_est_pas_en_chantier_ne_compte_pas(depot: Depot) -> None:
    """Soldé non fermé, vide, fermé et outillage : aucun n'occupe la place d'un chantier produit."""
    depot.pose_etat(jalons=[
        *chantiers(3),
        jalon("Soldé non fermé", "", ouverts=0, fermes=9, numero=60, echeance="2028-01-20"),
        jalon("Vide", "", numero=61, echeance="2028-01-21"),
        jalon("Fermé", "", ouverts=3, numero=62, etat="closed", echeance="2028-01-22"),
        jalon("Forge", "rail: outillage", ouverts=5, numero=63, echeance="2028-01-23"),
    ])
    cree = depot.lib("milestone-cree", "Le quatrième", "2028-03-01")
    assert cree.returncode == 0, cree.stderr
    assert "Arbitrages" not in jalon_du_double(depot, "Le quatrième")["description"]


def test_le_rail_d_outillage_n_a_pas_de_plafond(depot: Depot) -> None:
    depot.pose_etat(jalons=[
        jalon(f"Forge {i}", "rail: outillage", ouverts=1, numero=70 + i) for i in range(6)
    ])
    cree = depot.lib("milestone-cree", "Forge 6", "2028-03-01", "outillage")
    assert cree.returncode == 0, cree.stderr


def test_l_arbitrage_ouvre_le_jalon_et_s_ecrit_dans_sa_description(depot: Depot) -> None:
    depot.pose_etat(jalons=chantiers(4))
    cree = depot.lib(
        "milestone-cree",
        "Un cinquième",
        "2028-03-01",
        "--arbitre",
        "la personne l'a décidé le 27/12",
    )
    assert cree.returncode == 0, cree.stderr
    assert "arbitrage consigné" in cree.stdout
    neuf = jalon_du_double(depot, "Un cinquième")
    assert neuf["due_on"] == "2028-03-01T00:00:00Z"
    description = neuf["description"]
    assert description.startswith("## Arbitrages\n\n- ")
    regle = "créé au 2028-03-01 : ouvert alors que le rail produit compte déjà 4 jalons"
    assert regle in description
    assert description.rstrip().endswith("Arbitrage : la personne l'a décidé le 27/12")


def test_l_arbitrage_d_un_jalon_d_outillage_garde_le_rail_en_tete(depot: Depot) -> None:
    depot.pose_etat(jalons=[
        jalon(ANCRE, "ancre: oui\nrail: outillage", ouverts=1, numero=27, echeance="2028-02-01"),
    ])
    cree = depot.lib("milestone-cree", "Forge v3", "2028-01-15", "outillage", "--arbitre", "urgent")
    assert cree.returncode == 0, cree.stderr
    description = jalon_du_double(depot, "Forge v3")["description"]
    assert description.startswith("rail: outillage\n\n## Arbitrages\n")


@pytest.mark.parametrize("raison", ["", "   ", "\n"])
def test_un_arbitrage_sans_raison_est_refuse_avant_la_forge(depot: Depot, raison: str) -> None:
    for arguments in (
        ("milestone-cree", "Neuf", "2028-03-01", "--arbitre", raison),
        ("milestone-echeance", JALON, "2028-03-01", "--arbitre", raison),
    ):
        refus = depot.lib(*arguments)
        assert refus.returncode == 2, (arguments, refus.stderr)
    assert not depot.appels()


def test_un_jalon_ne_nait_pas_devant_un_jalon_ancre(depot: Depot) -> None:
    depot.pose_etat(jalons=[ancre()])
    refus = depot.lib("milestone-cree", "Devant", "2028-01-15")
    assert refus.returncode == 6, refus.stderr
    assert f"passe devant le jalon ancré « {ANCRE} » (2028-02-01)" in refus.stderr
    assert not ecritures(depot)
    assert depot.lib("milestone-cree", "Derrière", "2028-02-02").returncode == 0


def test_a_echeance_egale_le_doute_ne_passe_pas(depot: Depot) -> None:
    """À échéance égale, l'ordre de GitHub n'est pas garanti : « devant » est possible."""
    depot.pose_etat(jalons=[ancre()])
    assert depot.lib("milestone-cree", "Même jour", "2028-02-01").returncode == 6


def test_le_plafond_l_emporte_quand_les_deux_regles_sont_franchies(depot: Depot) -> None:
    depot.pose_etat(jalons=[*chantiers(4), ancre()])
    refus = depot.lib("milestone-cree", "Les deux", "2028-01-25")
    assert refus.returncode == 5
    assert "plafond 4" in refus.stderr and "jalon ancré" in refus.stderr, "les deux sont dites"


def test_deplacer_un_jalon_devant_l_ancre_est_refuse_sans_arbitrage(depot: Depot) -> None:
    depot.pose_etat(jalons=[ancre(), jalon(JALON, "", ouverts=3, numero=21, echeance="2028-02-10")])
    refus = depot.lib("milestone-echeance", JALON, "2028-01-20")
    assert refus.returncode == 6, refus.stderr
    assert f"« {JALON} » passe devant le jalon ancré « {ANCRE} »" in refus.stderr
    assert not ecritures(depot)
    assert jalon_du_double(depot, JALON)["due_on"] == "2028-02-10T00:00:00Z"


def test_l_arbitrage_s_ecrit_avant_l_echeance(depot: Depot) -> None:
    """La raison d'abord : un déplacement sans sa raison écrite est ce que la règle interdit."""
    cadre = jalon(JALON, "Cadrage.", ouverts=3, numero=21, echeance="2028-02-10")
    depot.pose_etat(jalons=[ancre(), cadre])
    pose = depot.lib("milestone-echeance", JALON, "2028-01-20", "--arbitre", "bloque la Phase 9")
    assert pose.returncode == 0, pose.stderr
    raison, echeance = ecritures_de_jalons(depot)
    assert "description=" in raison and "due_on" not in raison
    assert "due_on=2028-01-20T00:00:00Z" in echeance
    description = jalon_du_double(depot, JALON)["description"]
    assert description.startswith("Cadrage.\n\n## Arbitrages\n"), "le cadrage est préservé"
    assert "échéance 2028-02-10 → 2028-01-20 : passe devant le jalon ancré" in description
    assert description.rstrip().endswith("Arbitrage : bloque la Phase 9")


def test_un_jalon_deja_devant_l_ancre_s_y_deplace_librement(depot: Depot) -> None:
    depot.pose_etat(jalons=[ancre(), jalon(JALON, "", ouverts=3, numero=21, echeance="2028-01-20")])
    pose = depot.lib("milestone-echeance", JALON, "2028-01-10")
    assert pose.returncode == 0, pose.stderr
    assert len(ecritures_de_jalons(depot)) == 1, "l'échéance seule, aucun arbitrage"


def test_reculer_l_ancre_fait_passer_les_autres_devant_et_se_refuse(depot: Depot) -> None:
    """Les quatre reculs de la Phase 9 : l'ancre bouge, et d'autres passent devant elle."""
    depot.pose_etat(jalons=[ancre(), jalon(JALON, "", ouverts=3, numero=21, echeance="2028-02-10")])
    refus = depot.lib("milestone-echeance", ANCRE, "2028-03-01")
    assert refus.returncode == 6, refus.stderr
    assert f"fait passer « {JALON} » devant le jalon ancré « {ANCRE} » (2028-03-01)" in refus.stderr
    avance = depot.lib("milestone-echeance", ANCRE, "2028-01-25")
    assert avance.returncode == 0, "l'avancer est libre"


def test_une_ancre_ne_vaut_que_dans_son_rail(depot: Depot) -> None:
    depot.pose_etat(jalons=[
        jalon(
            "Forge ancrée", "rail: outillage\nancre: oui", ouverts=1, numero=17,
            echeance="2028-02-01",
        ),
        jalon(JALON, "", ouverts=3, numero=21, echeance="2028-02-10"),
    ])
    assert depot.lib("milestone-echeance", JALON, "2028-01-20").returncode == 0


def test_une_description_qui_cite_la_regle_n_ancre_pas(depot: Depot) -> None:
    depot.pose_etat(jalons=[
        jalon(
            ANCRE, "On écrit « ancre: oui » pour ancrer.", ouverts=1, numero=27,
            echeance="2028-02-01",
        ),
    ])
    assert depot.lib("milestone-ancre", ANCRE).stdout == "non\n"
    assert depot.lib("milestone-cree", "Devant", "2028-01-15").returncode == 0


def test_l_ancre_se_lit_se_pose_et_se_retire_en_preservant_la_description(depot: Depot) -> None:
    depot.pose_etat(jalons=[jalon(ANCRE, "Cadrage.", ouverts=1, numero=27, echeance="2028-02-01")])
    assert depot.lib("milestone-ancre", ANCRE).stdout == "non\n"
    pose = depot.lib("milestone-ancre", ANCRE, "oui")
    assert pose.returncode == 0, pose.stderr
    assert jalon_du_double(depot, ANCRE)["description"] == "ancre: oui\nCadrage."
    assert depot.lib("milestone-ancre", ANCRE).stdout == "oui\n"
    rejoue = depot.lib("milestone-ancre", ANCRE, "oui")
    assert "déjà" in rejoue.stdout and len(ecritures_de_jalons(depot)) == 1
    assert depot.lib("milestone-ancre", ANCRE, "non").returncode == 0
    assert jalon_du_double(depot, ANCRE)["description"] == "Cadrage."
    assert depot.lib("milestone-ancre", ANCRE, "peut-être").returncode == 2


def test_la_file_dit_son_compte_son_plafond_et_son_ancre(depot: Depot) -> None:
    depot.pose_etat(jalons=[
        ancre(),
        *chantiers(4),
        jalon("Soldé non fermé", "", ouverts=0, fermes=9, numero=60, echeance="2028-01-20"),
        jalon("Forge", "rail: outillage", ouverts=5, numero=63, echeance="2028-01-23"),
    ])
    file_ = depot.lib("milestones-chantier")
    assert file_.returncode == 0, file_.stderr
    lignes = file_.stdout.splitlines()
    assert lignes[0].startswith("# rail produit : 5 jalon(s) en chantier, plafond 4 — un jalon")
    assert lignes[1].startswith(f"# ancre : {ANCRE} (2028-02-01)")
    assert lignes[2] == "# titre\techeance\touverts\ttotal\tancre"
    titres = [ligne.split("\t")[0] for ligne in lignes[3:]]
    assert titres == [f"Chantier {i}" for i in range(4)] + [ANCRE], "dans l'ordre de la file"
    assert lignes[-1] == f"{ANCRE}\t2028-02-01\t2\t23\toui"

    outillage = depot.lib("milestones-chantier", "outillage").stdout.splitlines()
    assert outillage[0] == "# rail outillage : 1 jalon(s) en chantier, sans plafond."
    assert outillage[1] == "# ancre : aucune sur ce rail."
    assert depot.lib("milestones-chantier", "moteur").returncode == 2


def test_la_file_sous_le_plafond_dit_la_place_qui_reste(depot: Depot) -> None:
    depot.pose_etat(jalons=chantiers(1))
    premiere = depot.lib("milestones-chantier").stdout.splitlines()[0]
    assert premiere == "# rail produit : 1 jalon(s) en chantier, plafond 4 — place pour 3 de plus."


# ─── issue-milestone — déplacer un ticket de jalon ───────────────────────────────────────────────


def test_un_ticket_change_de_jalon_par_son_titre(file: Depot) -> None:
    pose_ticket(file, "type::feature")
    file.pose_etat(jalons=[jalon(JALON, "", ouverts=3, numero=21, echeance="2027-11-09")])
    deplace = file.lib("issue-milestone", "7", JALON)
    assert deplace.returncode == 0, deplace.stderr
    assert deplace.stdout == f"ticket #7 : jalon « Phase 4 — Control Tower UX » → « {JALON} ».\n"
    (ecriture,) = ecritures(file)
    assert "--method\tPATCH" in ecriture and "issues/7" in ecriture and "milestone=21" in ecriture


def test_un_ticket_deja_dans_le_jalon_n_ecrit_rien(file: Depot) -> None:
    pose_ticket(file, "type::feature")
    file.pose_etat(jalons=[jalon("Phase 4 — Control Tower UX", "", ouverts=3, numero=4)])
    rejoue = file.lib("issue-milestone", "7", "Phase 4 — Control Tower UX")
    assert rejoue.returncode == 0 and "déjà" in rejoue.stdout
    assert not ecritures(file)


def test_un_jalon_ferme_ou_inconnu_ne_recoit_rien(file: Depot) -> None:
    pose_ticket(file, "type::feature")
    file.pose_etat(jalons=[jalon("Bouclé", "", fermes=9, numero=9, etat="closed")])
    assert file.lib("issue-milestone", "7", "Bouclé").returncode == 4
    assert file.lib("issue-milestone", "7", "Phase 42").returncode == 1
    assert not ecritures(file)


@pytest.mark.parametrize("arguments", [("7",), ("sept", JALON), ()])
def test_issue_milestone_refuse_avant_la_forge(depot: Depot, arguments: tuple[str, ...]) -> None:
    assert depot.lib("issue-milestone", *arguments).returncode == 2
    assert not depot.appels()


def test_le_double_rejoue_le_programme_de_la_file() -> None:
    """Comme la fiche : le double refait la file en Python, ce contrôle épingle le programme."""
    texte = LIB.read_text(encoding="utf-8")
    assert (
        "GL_MS_FILE_JQ='.[] | \"\\(.title)\\t\\((.due_on // \"-\")[0:10])\\t\\(.open_issues // 0)"
        "\\t\\(.closed_issues // 0)\\t\\((.description // \"\") | @base64)\"'"
    ) in texte, "le programme de la file a bougé — `jalons_rest` rejoue encore l'ancien"
    assert 'milestones?state=open&per_page=100" --jq "$GL_MS_FILE_JQ"' in texte


def test_idee_et_etat_des_lieux_lisent_la_file_et_docs_10_la_dit() -> None:
    """C2 de #1517 : les deux commandes lisent la file, la doc décrit les deux règles."""
    etat_des_lieux = RACINE / ".claude" / "commands" / "etat-des-lieux.md"
    for commande in (IDEE, etat_des_lieux):
        joues = "\n".join(blocs_de_code(commande))
        assert "bash scripts/gitlab/lib.sh milestones-chantier" in joues, commande.name
        assert "plafond" in prose(commande) and "ancre" in prose(commande), commande.name
    docs = prose(DOCS_10)
    titre = "#### La file produit : quatre jalons en chantier, et rien devant l'ancre (#1517)"
    assert titre in docs
    for verbe in ("milestones-chantier", "milestone-ancre", "issue-milestone", "--arbitre"):
        assert verbe in docs, verbe
        assert verbe in LIB.read_text(encoding="utf-8")


# =================================================================================================
# La part de l'outillage (#1524, docs/10 §3.4) : au-delà de 15 % des tickets livrés sur 30 jours, un
# ticket du rail outillage ne naît que sur un arbitrage écrit, consigné dans le ticket.
# =================================================================================================

FORGE = "rail: outillage\nCadrage."


def livres(outillage: int, produit: int) -> list[dict]:
    """`outillage` + `produit` tickets livrés dans la fenêtre — un produit sur deux sans jalon."""
    return [ferme(2 + i, FORGE) for i in range(outillage)] + [
        ferme(3 + i, "" if i % 2 else "Cadrage produit.") for i in range(produit)
    ]


def poste(depot: Depot, fermes: list[dict]) -> None:
    """Les jalons que `issue-create` résout, et les tickets fermés que la part compte."""
    depot.pose_etat(
        jalons=[
            jalon(AUTRE, FORGE, ouverts=2, numero=17),
            jalon(JALON, "", ouverts=3, numero=21, echeance="2027-11-09"),
        ],
        graphql=[{
            "contient": ["milestones(first"],
            "reponse": {"data": {"repository": {"milestones": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [{"number": 17, "title": AUTRE}, {"number": 21, "title": JALON}],
            }}}},
        }],
        fermes=fermes,
    )


def cree(depot: Depot, tmp_path: Path, jalon_: str, *option: str):
    corps = tmp_path / "corps.md"
    corps.write_text("## Description\n\nRéparer la forge.\n", encoding="utf-8")
    return depot.lib(
        "issue-create", "Réparer la forge", str(corps), "type::infra", jalon_, *option
    )


def corps_cree(depot: Depot) -> str:
    """Le corps du DERNIER ticket parti vers la forge (le journal résout `body=@fichier`)."""
    creations = [ligne for ligne in ecritures(depot) if "repos/equipe-test/maestro/issues" in ligne]
    ecriture = creations[-1]
    (champ,) = [a for a in ecriture.split("\t") if a.startswith("body=")]
    return champ.removeprefix("body=").replace("\\n", "\n")


def test_la_part_compte_les_tickets_livres_de_la_fenetre_par_le_rail_de_leur_jalon(
    depot: Depot,
) -> None:
    """Hors du compte : livré il y a 32 jours, abandonné, doublon, et une PR."""
    poste(depot, [
        *livres(2, 7),
        ferme(32, FORGE),
        ferme(4, FORGE, raison="not_planned"),
        ferme(5, FORGE, raison="duplicate"),
        ferme(6, FORGE, pr=True),
    ])
    part = depot.lib("part-outillage")
    assert part.returncode == 0, part.stderr
    assert part.stdout.startswith("# part de l'outillage depuis le ")
    assert (
        ": l'outillage fait 22 % des tickets livrés sur 30 jours (2 sur 9, plafond 15 %) — un "
        "ticket d'outillage ne s'ouvre que sur arbitrage écrit (issue-create --arbitre).\n"
    ) in part.stdout
    assert not ecritures(depot), "une lecture"


@pytest.mark.parametrize(("outillage", "produit", "pct"), [(1, 9, 10), (3, 17, 15), (0, 0, 0)])
def test_au_plafond_ou_en_deca_la_part_le_dit_sans_rien_demander(
    depot: Depot, outillage: int, produit: int, pct: int
) -> None:
    """« Au-delà » est strict : 3 sur 20 font 15 %, et 15 % ne dépasse pas 15 %."""
    poste(depot, livres(outillage, produit))
    part = depot.lib("part-outillage")
    assert f"fait {pct} % des tickets livrés" in part.stdout
    assert part.stdout.endswith("— sous le plafond.\n")


def test_une_forge_muette_sur_la_part_est_nommee(depot: Depot) -> None:
    muette = depot.lib("part-outillage")
    assert muette.returncode == 1
    assert "illisibles (forge muette)" in muette.stderr


def test_au_dela_du_plafond_un_ticket_d_outillage_ne_nait_pas_sans_arbitrage(
    depot: Depot, tmp_path: Path
) -> None:
    poste(depot, livres(2, 7))
    refus = cree(depot, tmp_path, AUTRE)
    assert refus.returncode == 5, refus.stderr
    assert "est du rail outillage, et l'outillage fait 22 %" in refus.stderr
    assert '--arbitre "<raison>", consignée dans le ticket' in refus.stderr
    assert not ecritures(depot), "rien n'est créé"


def test_l_arbitrage_cree_le_ticket_et_s_ecrit_dans_son_corps(
    depot: Depot, tmp_path: Path
) -> None:
    poste(depot, livres(2, 7))
    cree_ = cree(depot, tmp_path, AUTRE, "--arbitre", "le filet CI bloque\ntous les merges")
    assert cree_.returncode == 0, cree_.stderr
    assert cree_.stdout.strip() == "1", "l'iid est imprimé"
    corps = corps_cree(depot)
    assert corps.startswith("## Description\n\nRéparer la forge.\n")
    assert "\n## Arbitrage\n\n- " in corps
    assert (
        " — ouvert alors que l'outillage fait 22 % des tickets livrés sur 30 jours (2 sur 9, "
        "plafond 15 %). Arbitrage : le filet CI bloque tous les merges\n"
    ) in corps


def test_en_deca_du_plafond_ou_hors_du_rail_rien_ne_change(depot: Depot, tmp_path: Path) -> None:
    """Rail produit au-delà du plafond, outillage au plafond : le corps part tel quel."""
    poste(depot, livres(2, 7))
    produit = cree(depot, tmp_path, JALON)
    assert produit.returncode == 0, produit.stderr
    assert "## Arbitrage" not in corps_cree(depot)

    poste(depot, livres(3, 17))
    outillage = cree(depot, tmp_path, AUTRE, "--arbitre", "par habitude")
    assert outillage.returncode == 0, outillage.stderr
    assert "aucun plafond franchi — l'arbitrage n'est pas écrit" in outillage.stderr
    assert "## Arbitrage" not in corps_cree(depot)


def test_une_part_illisible_ne_bloque_pas_la_creation_et_se_dit(
    depot: Depot, tmp_path: Path
) -> None:
    poste(depot, livres(2, 7))
    etat = json.loads(depot.etat_json.read_text(encoding="utf-8"))
    del etat["fermes"]
    depot.etat_json.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    cree_ = cree(depot, tmp_path, AUTRE)
    assert cree_.returncode == 0, cree_.stderr
    assert "le plafond n'est pas jugé, le ticket est créé" in cree_.stderr


@pytest.mark.parametrize("raison", ["", "  "])
def test_un_arbitrage_sans_raison_ne_cree_rien(
    depot: Depot, tmp_path: Path, raison: str
) -> None:
    assert cree(depot, tmp_path, AUTRE, "--arbitre", raison).returncode == 2
    assert not depot.appels()


def test_le_double_rejoue_le_programme_des_tickets_fermes() -> None:
    """Le double refait la sélection en Python : ce contrôle épingle le programme qu'il rejoue."""
    texte = LIB.read_text(encoding="utf-8")
    assert (
        "GL_FERMES_JQ='.[] | select(.pull_request == null) | \"\\((.closed_at // \"-\")[0:10])"
        "\\t\\(.state_reason // \"-\")\\t\\((.milestone.description // \"\") | @base64)\"'"
    ) in texte, "le programme des tickets fermés a bougé — `fermes_rest` rejoue encore l'ancien"
    assert '--jq "$GL_FERMES_JQ"' in texte


def test_etat_des_lieux_et_ticket_create_disent_la_part_et_docs_10_le_plafond() -> None:
    """C1 et C2 de #1524 : la part se montre, le plafond se demande à la création, la doc le dit."""
    commandes = RACINE / ".claude" / "commands"
    etat_des_lieux = "\n".join(blocs_de_code(commandes / "etat-des-lieux.md"))
    assert "bash scripts/gitlab/lib.sh part-outillage" in etat_des_lieux
    ticket_create = commandes / "ticket-create.md"
    assert "bash scripts/gitlab/lib.sh part-outillage" in "\n".join(blocs_de_code(ticket_create))
    assert '--arbitre "<raison' in ticket_create.read_text(encoding="utf-8")
    assert "15 %" in prose(ticket_create)
    docs = prose(DOCS_10)
    assert "#### La part de l'outillage : 15 % des tickets livrés sur 30 jours (#1524)" in docs
    for verbe in ("part-outillage", "issue-create", "--arbitre"):
        assert verbe in docs, verbe
