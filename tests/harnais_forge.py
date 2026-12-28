"""Le dépôt jetable et le `gh` factice, partagés par les suites d'outillage de forge (#366).

Ce module n'est pas une suite : il ne porte aucun test, seulement le HARNAIS que
[`test_collaboration.py`](test_collaboration.py) avait construit pour le chantier #155 et que
[`test_cycle_de_vie.py`](test_cycle_de_vie.py) reprend tel quel pour le chantier #358. Il a été
sorti du premier au moment d'écrire le second : le recopier aurait fait deux `gh` factices à tenir
d'accord, et le premier symptôme de deux doubles est une suite verte sur une forme de réponse que
l'autre a corrigée depuis.

**Ni réseau ni compte de forge.** Un `gh` factice est placé en tête du `PATH` : il répond depuis un
fichier JSON que chaque test compose, et **journalise** les commandes reçues (c'est ainsi qu'on
vérifie qu'aucune écriture n'a lieu). Il écrit ses réponses en **octets UTF-8** — le mojibake de
#141 est venu d'un décodage approximatif sous Windows, on ne le réintroduit pas dans le harnais. Ce
qui est testé à travers lui, c'est la **décision** des helpers, jamais l'API GitHub elle-même.

**Une réponse peut dépendre du RANG de l'appel** (`apres`, #648), et c'est la seule façon d'éprouver
un verbe qui SONDE en boucle : `regle_run(..., apres=2)` placée avant `regle_run_absent(...)` rend
le run « absent aux deux premiers sondages, présent ensuite ». La transition est alors **produite
par le double**, là où un minuteur côté test la fait courir contre le démarrage du sous-processus —
course que la charge de la machine tranche, et qui a rendu un **faux rouge** sous seize workers
(#648, même leçon que le `sleep` interdit de #292). Le rang se lit dans le journal, depuis le
dernier `pose_etat` ; voir `rang` dans le `gh` factice.

**Un dépôt jetable** est monté dans `tmp_path`, sur lequel les VRAIS scripts sont lancés — même
parti pris que [`test_setup.py`](test_setup.py) et [`test_worktree.py`](test_worktree.py). Rien
n'est jamais écrit dans le dépôt de travail (`HOME` est lui aussi redirigé).

Usage, dans une suite :

    from harnais_forge import BASH, GIT, Depot, monte_depot, regle_owner

    pytestmark = [
        pytest.mark.skipif(BASH is None, reason="bash introuvable"),
        pytest.mark.skipif(GIT is None, reason="git introuvable"),
    ]

    @pytest.fixture
    def depot(tmp_path: Path) -> Depot:
        return monte_depot(tmp_path)

Ce qui reste dans CHAQUE module, et pourquoi : le `pytestmark` (une marque posée ici ne
s'appliquerait qu'à ce fichier, qui ne porte aucun test) et la **fixture** (voir `monte_depot` —
l'importer la mettrait en collision avec le paramètre `depot` de chaque test aux yeux du linter).
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
BASH = shutil.which("bash")
GIT = shutil.which("git")
DEPOT = "equipe-test/maestro"
MOI = "MaestroAgents"          # le compte d'automatisation partagé (cf. GL_BOT_USERS)

# Verbes d'ÉCRITURE de `gh` : leur absence du journal est ce qui atteste qu'un helper annoncé
# « consultatif » l'est resté. Les lectures en sont volontairement absentes — lire est le travail
# normal d'un bilan de santé ou d'un garde-fou.
#
# Les DEUX premiers motifs couvrent toutes les écritures de l'API REST d'un coup — une liste de
# chemins se serait périmée au premier verbe ajouté.
#
# ⚠ IL EN FAUT DEUX, ET C'EST UNE CORRECTION (#761). `gh api -X <MÉTHODE>` était annoncé ici comme
# « la forme unique » des écritures REST, et ce ne l'était plus : `gl_milestone_rail` (#617) puis
# `gl_milestone_section` (#757) écrivent la description d'un jalon par `gh api --method PATCH`,
# la forme longue du même drapeau. Un verbe qui l'emploie passait donc pour LECTURE SEULE aux yeux
# d'`ecritures()` — c'est-à-dire un ✓ sur une question jamais posée, exactement ce que cette liste
# existe pour empêcher. Le double, lui, lisait ces appels comme des GET : voir `methode()`.
ECRITURES = (
    "api\t-X", "api\t--method", "pr\tcreate", "pr\tedit", "pr\tmerge", "pr\tclose",
    "pr\tready", "issue\tcreate", "issue\tedit", "issue\tclose", "issue\tcomment",
    "label\tcreate",
)

# --- Le gh factice --------------------------------------------------------------------------------
# Piloté par $MAESTRO_FAUX_GH (état JSON) et $MAESTRO_FAUX_GH_JOURNAL (trace des appels).
# Les réponses GraphQL/REST sont choisies par la PREMIÈRE règle dont tous les fragments `contient`
# apparaissent dans la requête — les règles les plus spécifiques se placent donc en tête.
FAUX_GH = r'''
import base64
import datetime
import json
import os
import re
import sys

with open(os.environ["MAESTRO_FAUX_GH"], encoding="utf-8") as f:
    etat = json.load(f)

args = sys.argv[1:]

journal = os.environ.get("MAESTRO_FAUX_GH_JOURNAL")
if journal:
    # Une ligne PAR APPEL, quoi qu'on reçoive : les sauts de ligne d'un corps sont échappés en
    # « \n » littéral (#233). Sans ça, un `--body` multi-ligne — la matière même de ce que les
    # helpers de création font voyager — casserait le découpage du journal et un test lirait un
    # demi-appel.
    def journalisable(a):
        # « champ=@chemin » est la forme par laquelle `gh` téléverse un FICHIER : c'est lui qui le
        # lit, donc le double doit le résoudre pour que le journal porte ce qui part réellement.
        # Sans ça, un test sur les octets transmis ne verrait qu'un chemin temporaire.
        cle, sep, valeur = a.partition("=@")
        if sep and os.path.isfile(valeur):
            with open(valeur, encoding="utf-8") as source:
                a = cle + "=" + source.read()
        return a.replace("\\", "\\\\").replace("\n", "\\n")

    with open(journal, "a", encoding="utf-8") as f:
        f.write("\t".join(journalisable(a) for a in args) + "\n")


def sortie(texte="", code=0):
    # Écriture en octets : sous Windows, sys.stdout encoderait en cp1252 et rendrait du mojibake
    # là où l'API renvoie de l'UTF-8 (statuts « À faire », « Terminé »…).
    sys.stdout.buffer.write(texte.encode("utf-8"))
    sys.stdout.buffer.flush()
    raise SystemExit(code)


def compact(obj):
    # L'outillage parse en grep/awk sur le JSON BRUT : pas d'espaces, pas d'échappement des
    # non-ASCII, sinon les motifs (« "issues":{"nodes":[]} ») ne matchent plus.
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n"


def rang(fragments):
    """Combien d'appels ont DÉJÀ reçu ces fragments depuis que le décor courant est posé (#648).

    C'est ce qui permet à une règle de dépendre du RANG de l'appel plutôt que d'une horloge. Un
    verbe qui SONDE en boucle — `pipeline-wait` en tête — ne montre sa transition que si quelque
    chose change entre deux sondages : « le run apparaît au troisième » est une transition que le
    double PRODUIT, là où « le run apparaît deux secondes après le départ » est une course entre un
    minuteur du test et le démarrage d'un sous-processus, que la charge de la machine tranche.

    DEUX PRÉCISIONS, ET ELLES FONT LE MÉCANISME.
    · Le rang se lit dans le JOURNAL, déjà écrit une ligne par appel et AVANT tout choix de
      réponse — donc l'appel courant y est, et c'est pourquoi on en retire un. Un compteur à part
      serait un second support du même fait, et le journal est le seul qui survive au `pose_etat`
      d'un test, qui réécrit l'état de bout en bout.
    · Il se compte DEPUIS LE DÉCOR (`appels_avant_decor`, posé par `pose_etat`). Sans cette
      origine, un test qui pose deux décors verrait le second hériter des appels du premier : la
      transition arriverait un sondage trop tôt, en silence, et l'ordre des phases d'un A/B
      deviendrait un piège que rien ne signale.

    Le motif porte sur la LIGNE ENTIÈRE du journal (arguments joints par des tabulations), quand
    `repond` matche sur le seul sujet — chemin REST ou texte de requête. C'est plus large, et c'est
    assumé : les fragments qui s'en servent désignent un chemin, qu'aucun autre appel ne porte.
    """
    if not journal:
        sys.stderr.buffer.write(
            "faux gh : une règle « apres » sans MAESTRO_FAUX_GH_JOURNAL — le rang d'un appel se "
            "lit dans le journal, il n'a pas d'autre source.\n".encode("utf-8")
        )
        raise SystemExit(1)
    with open(journal, encoding="utf-8") as f:
        lignes = f.read().splitlines()[etat.get("appels_avant_decor", 0):]
    vus = [ligne for ligne in lignes if all(fragment in ligne for fragment in fragments)]
    return max(len(vus) - 1, 0)


def repond(regles, sujet):
    for regle in regles:
        if not all(fragment in sujet for fragment in regle.get("contient", [])):
            continue
        # « absent aux N premiers appels, présent ensuite » (#648) : une règle `apres` ne s'applique
        # qu'à partir du (N+1)ᵉ appel qui la vise, les règles suivantes répondant avant elle. Le
        # journal n'est relu QUE si la clé est là — une suite qui ne s'en sert pas ne paie rien.
        apres = regle.get("apres", 0)
        if apres and rang(regle["contient"]) < apres:
            continue
        if "brut" in regle:
            return regle["brut"]
        return compact(regle["reponse"])
    return None


def vue_texte_en_json(texte):
    """La vue canonique d'un ticket, re-rendue sous la forme que lit `gh_issue_raw`.

    Les tests décrivent leurs tickets dans le FORMAT DE SORTIE (« title:<TAB>… », « -- », corps) :
    c'est le contrat que six verbes parsent, et il n'a pas bougé avec la migration. Le double se
    charge donc de la traduction, plutôt que d'imposer à chaque test d'écrire du JSON GraphQL.
    """
    entete, _, corps = texte.partition("\n--\n")
    champs = {}
    lots = []
    for ligne in entete.splitlines():
        cle, _, valeur = ligne.partition(":\t")
        # Le DÉCOUPAGE NATIF (#390) : plusieurs lignes « lot: », donc une liste et pas une clé de
        # plus dans `champs`, où elles s'écraseraient l'une l'autre.
        if cle == "lot":
            lots.append(valeur.split("\t"))
            continue
        champs[cle] = valeur
    def nodes(cle, brut):
        valeurs = [v.strip() for v in brut.split(",") if v.strip()]
        return {"nodes": [{cle: v} for v in valeurs]}
    issue = {
        "title": champs.get("title", ""),
        "state": "CLOSED" if champs.get("state") == "closed" else "OPEN",
        "author": {"login": champs.get("author", "")},
        "labels": nodes("name", champs.get("labels", "")),
        "assignees": nodes("login", champs.get("assignees", "")),
        "milestone": {"jalon": champs.get("milestone", "")},
    }
    # `parent` et `lots` ne sont rendus QUE si le test les a décrits, parce que le vrai `gh` ne rend
    # que ce qui existe : un ticket sans parent rend `null`, un ticket sans sub-issue une liste
    # vide. Les servir d'office ferait d'un ticket ordinaire un lot, et d'un lot un parent.
    #
    # L'ORDRE DES CLÉS EST DU CONTRAT ICI, pas de la mise en forme (cf. l'en-tête de cette section).
    # `gh_lots_natifs` borne le titre d'un lot par `","state":`, et le bloc des lots par le champ
    # suivant : insérer `lots` après `body`, ou `state` ailleurs qu'après `title`, rendrait le
    # double vert sur un JSON que GitHub n'émet pas.
    if "parent" in champs:
        issue["parent"] = {"pnum": int(champs["parent"])} if champs["parent"] else None
    if lots:
        issue["lots"] = {"nodes": [
            {
                "number": int(iid),
                "title": titre,
                "state": "CLOSED" if coche == "x" else "OPEN",
                "labels": {"nodes": [{"name": "lot::parallele"}] if par == "∥" else []},
            }
            for iid, coche, par, titre in lots
        ]}
    issue["body"] = corps.rstrip("\n")
    return {"data": {"repository": {"issue": issue}}}


if args[:2] == ["auth", "status"]:
    sortie(code=0 if etat.get("authentifie", True) else 1)

# `gh auth token` : la lecture LOCALE du jeton, par laquelle `gh_require` remplace depuis #602 le
# `gh auth status` qui coûtait un aller réseau. Le double répond sur les DEUX formes — l'ancienne
# vit encore dans setup.sh, env-pull.sh et les deux bootstrap — et sur le même drapeau, pour qu'un
# dépôt déclaré non authentifié le reste quelle que soit la question posée.
if args[:2] == ["auth", "token"]:
    if not etat.get("authentifie", True):
        sortie(code=1)
    sortie("gho_jeton-de-test")

if args[:2] == ["api", "user"]:
    sortie(compact({"login": etat.get("moi", "inconnu"), "id": 4242}))

def requete_graphql(args):
    """Le corps de la requête, quelle que soit la forme par laquelle `gh` la reçoit.

    Les trois formes sont dans le dépôt, et une seule ne suffit donc pas (#366) :

    * ``-f query=<texte>`` — la forme de `scripts/gitlab/lib.sh`, sur la ligne de commande ;
    * ``-F query=@-`` — celle de `scripts/github/bootstrap-project.sh`, par l'ENTRÉE STANDARD :
      la couche permissions découpe un appel sur ses sauts de ligne, et ses requêtes sont
      multi-lignes (docs/10 §11.7). ⚠ `-F` et non `-f` : seul le premier interprète le `@` ;
    * ``--input <fichier>`` — un objet ``{"query":…, "variables":…}`` complet, seule façon de
      passer une LISTE d'objets, que `-f` ne sait pas porter (les options du champ Status).

    Les variables (`-f nom=valeur`) ne sont pas substituées : les règles du double matchent sur
    le TEXTE de la requête, et c'est GitHub qui substituerait.
    """
    for i, a in enumerate(args):
        if a == "--input" and i + 1 < len(args):
            with open(args[i + 1], encoding="utf-8") as f:
                return json.load(f).get("query", "")
    if any(a == "query=@-" for a in args):
        return sys.stdin.read()
    return "".join(a[len("query="):] for a in args if a.startswith("query="))


if args[:2] == ["api", "graphql"]:
    requete = requete_graphql(args[2:])
    # La vue canonique d'un ticket est servie d'office quand le test l'a décrite : c'est la
    # requête la plus spécifique du lot, elle passe donc avant les règles.
    # ⚠ « qui ne demande PAS de commentaires » : un ticket décrit par un test n'en porte aucun, donc
    # servir cette vue à une requête qui en demande répondrait « aucun commentaire » à qui pose la
    # question — le contraire d'un silence, et un vert sur une question jamais posée. Les lectures
    # du dépôt qui les demandent (gh_reste_source, gh_issue_notes) passent par `graphql`.
    if ("issue(number:" in requete and '"body"' not in requete and "body }" in requete
            and "comments(" not in requete):
        iid = requete.split("issue(number:", 1)[1].split(")", 1)[0]
        texte = etat.get("issues", {}).get(iid)
        if texte is not None:
            sortie(compact(vue_texte_en_json(texte)))
    # La requête d'ÉTATS de `gh_issues_state` : N tickets sous alias, un seul aller-retour. Elle est
    # servie DEPUIS LES MÊMES `etat["issues"]` que la vue canonique — un test décrit ses tickets une
    # fois, et les deux lectures ne peuvent pas se contredire.
    #
    # DEUX MARQUEURS, parce qu'un seul serait à un champ près de capter autre chose : l'ALIAS
    # (« i390: issue(number: »), qu'aucune autre requête du fichier n'utilise, et la SÉLECTION
    # exacte (« number state } »), que les deux requêtes de PR frôlent sans l'atteindre
    # (« number state isDraft », « number state headRefOid »).
    if ": issue(number:" in requete and "number state }" in requete:
        aliases = {}
        for morceau in requete.split("issue(number:")[1:]:
            iid = morceau.split(")", 1)[0].strip()
            texte = etat.get("issues", {}).get(iid)
            # Ticket que le test n'a pas décrit = ticket inexistant : `null`, comme le ferait
            # GitHub. C'est ce silence que gl_lots_ouverts compte « ouvert ».
            aliases["i" + iid] = None if texte is None else {
                "number": int(iid),
                "state": vue_texte_en_json(texte)["data"]["repository"]["issue"]["state"],
            }
        sortie(compact({"data": {"repository": aliases}}))
    reponse = repond(etat.get("graphql", []), requete)
    sortie(reponse) if reponse is not None else sortie(code=1)

def chemin_api(args):
    """Le chemin REST d'un `gh api`, isolé de ses drapeaux ET de leurs valeurs.

    `-f labels[]=x` ne commence pas par un tiret côté VALEUR : filtrer sur le tiret seul ferait
    prendre la première donnée pour un chemin.
    """
    porte_valeur = {"-X", "-f", "-F", "-H", "--jq", "--method", "--field", "--raw-field"}
    reste = list(args[1:])
    while reste:
        a = reste.pop(0)
        if a in porte_valeur:
            if reste:
                reste.pop(0)
            continue
        if a.startswith("-"):
            continue
        return a
    return ""


def methode(args):
    """La méthode HTTP d'un `gh api`, quelle que soit la forme du drapeau (#761).

    ⚠ LES DEUX FORMES SONT DANS LE DÉPÔT, et n'en connaître qu'une revient à lire une écriture
    comme une lecture : `-X PATCH` partout, `--method PATCH` dans les deux verbes qui écrivent la
    DESCRIPTION d'un jalon (`gl_milestone_rail` #617, `gl_milestone_section` #757). Cf. `ECRITURES`.
    """
    for drapeau in ("-X", "--method"):
        if drapeau in args:
            i = args.index(drapeau)
            if i + 1 < len(args):
                return args[i + 1].upper()
    return ""


def valeur_champ(args, nom):
    """La valeur d'un `-f/-F/--field/--raw-field <nom>=<valeur>` — le corps d'une écriture REST."""
    for i, a in enumerate(args):
        if a in ("-f", "-F", "--field", "--raw-field") and i + 1 < len(args):
            cle, sep, valeur = args[i + 1].partition("=")
            if sep and cle == nom:
                return valeur
    return None


def jalons_rest(chemin, meth, args):
    """Les jalons, servis NATIVEMENT quand un test en décrit (`etat["jalons"]`) — jamais par règle.

    C'est le même parti pris que la vue canonique d'un ticket plus haut, et pour la même raison en
    plus forte : les deux lectures de jalons de `lib.sh` passent par `gh api --jq`, or le double
    N'EXÉCUTE PAS jq. Une règle statique obligerait donc chaque test à écrire à la main le résultat
    déjà filtré — c'est-à-dire à recopier la sélection du verbe qu'il prétend éprouver, et à rester
    vert le jour où elle change. Le double joue donc jq, une fois, ici :

    * ``milestones?state=all`` → « <numero>\\n<description> » du jalon dont le titre est celui de
      **$GL_MS_TITRE** — la variable que `gl_milestone_numero_desc` pose sur `gh` lui-même, donc la
      sélection est faite sur la MÊME donnée que la vraie ;
    * ``milestones?state=open`` → une ligne TSV par jalon **entièrement soldé**
      (``closed > 0 et open == 0``), description en base64, comme le `@base64` du verbe — ou, quand
      le programme lit ``due_on``, la FILE : tous les jalons ouverts avec leur échéance (#1517) ;
    * ``milestones/<n>`` → la description seule, ce que `gl_milestone_rail` lit pour la préserver ;
    * ``PATCH milestones/<n>`` → la description est **conservée dans l'état**, si bien qu'une pose
      se relit. Sans cette moitié, l'aller-retour et l'idempotence ne seraient pas éprouvables.

    ⚠ CE QUE LA FIDÉLITÉ DU DOUBLE NE COUVRE PAS : le texte du programme jq lui-même. Il est gardé
    à part, par lecture de `lib.sh` (`test_le_double_rejoue_la_selection_du_verbe`) — sans quoi une
    sélection modifiée dans le verbe laisserait ce double rendre l'ancienne, et la suite verte.

    ⚠ UNE ÉCRITURE NE SURVIT PAS À UN `pose_etat` : celui-ci réécrit le fichier depuis l'état que le
    test tient en mémoire, où le PATCH n'est jamais remonté. Repeupler les jalons APRÈS une pose est
    donc un décor neuf, jamais une relecture — ce qui est le comportement voulu, mais se sait.
    """
    jalons = etat.get("jalons")
    if jalons is None or "/milestones" not in chemin:
        return

    def persiste():
        with open(os.environ["MAESTRO_FAUX_GH"], "w", encoding="utf-8") as f:
            json.dump(etat, f, ensure_ascii=False, indent=2)

    if meth == "PATCH":
        numero = chemin.rsplit("/", 1)[-1]
        for jalon in jalons:
            if str(jalon.get("number")) == numero:
                # Les deux champs qu'un verbe écrit : la description (#617, #757) et l'échéance
                # (#1013). Chacun n'est touché que s'il voyage — un PATCH REST ne remplace que ce
                # qu'on lui envoie.
                for champ in ("description", "due_on"):
                    valeur = valeur_champ(args, champ)
                    if valeur is not None:
                        jalon[champ] = valeur
                persiste()
                sortie(compact({"number": jalon["number"], "title": jalon["title"]}))
        sortie(compact({"message": "Not Found"}), code=1)
    if meth == "POST" and chemin.endswith("/milestones"):
        # La création (#1013) : GitHub refuse un titre déjà pris par un « Validation Failed » ;
        # le verbe s'arrête avant, mais le double ne l'invente pas pour autant.
        titre = valeur_champ(args, "title") or ""
        if any(jalon["title"] == titre for jalon in jalons):
            sortie(compact({"message": "Validation Failed"}), code=1)
        numero = max((int(jalon.get("number", 0)) for jalon in jalons), default=0) + 1
        # ⚠ GitHub enregistre la VEILLE d'une échéance envoyée à la CRÉATION (#1018, mesuré le
        # 2026-09-19 : `2028-01-05T00:00:00Z` → `2028-01-04T00:00:00Z`), alors que le PATCH la
        # garde. Le double le reproduit : c'est ce qui rend visible un verbe qui ferait voyager
        # l'échéance dans le POST, là où un double fidèle à ce qu'on lui envoie le laissait vert.
        echeance = valeur_champ(args, "due_on")
        if echeance:
            veille = datetime.date.fromisoformat(echeance[:10]) - datetime.timedelta(days=1)
            echeance = veille.isoformat() + echeance[10:]
        jalons.append({
            "number": numero, "title": titre, "state": "open",
            "description": valeur_champ(args, "description") or "",
            "due_on": echeance,
            "open_issues": 0, "closed_issues": 0,
        })
        persiste()
        sortie(compact({"number": numero, "title": titre}))
    if "state=all" in chemin:
        vise = os.environ.get("GL_MS_TITRE", "")
        # Deux programmes jq lisent cette liste, et le double rejoue celui qu'on lui passe : la
        # FICHE d'un jalon (`GL_MS_FICHE_JQ`, #1013) se reconnaît à son `due_on`, la lecture de sa
        # description (`gl_milestone_numero_desc`, #757) est l'autre. `tests/test_idee.py` garde
        # que le programme de la fiche n'a pas bougé sans ce double.
        programme = args[args.index("--jq") + 1] if "--jq" in args else ""
        for jalon in jalons:
            if jalon["title"] == vise:
                if "due_on" in programme:
                    echeance = (jalon.get("due_on") or "-")[:10]
                    sortie(f'{jalon["number"]}\t{echeance}\t{jalon.get("state", "open")}\n')
                sortie(str(jalon["number"]) + "\n" + jalon.get("description", "") + "\n")
        sortie()                       # `empty` en jq : sortie vide, code 0
    if re.fullmatch(r".*/milestones/\d+", chemin):
        numero = chemin.rsplit("/", 1)[-1]
        for jalon in jalons:
            if str(jalon.get("number")) == numero:
                sortie(jalon.get("description", "") + "\n")
        sortie(compact({"message": "Not Found"}), code=1)
    if "state=open" in chemin:
        lignes = []
        programme = args[args.index("--jq") + 1] if "--jq" in args else ""
        if "due_on" in programme:
            # La FILE (`GL_MS_FILE_JQ`, #1517) : tous les jalons ouverts, échéance comprise —
            # elle se reconnaît à son `due_on`, que la convocation au bouclage ne lit pas.
            # `tests/test_idee.py` garde que le programme n'a pas bougé sans ce double.
            for jalon in jalons:
                if jalon.get("state", "open") != "open":
                    continue
                brut = jalon.get("description", "").encode("utf-8")
                corps = base64.b64encode(brut).decode("ascii")
                lignes.append("\t".join([
                    jalon["title"], (jalon.get("due_on") or "-")[:10],
                    str(jalon.get("open_issues", 0)), str(jalon.get("closed_issues", 0)), corps,
                ]))
            sortie("".join(ligne + "\n" for ligne in lignes))
        for jalon in jalons:
            if jalon.get("state", "open") != "open":
                continue
            fermes, ouverts = jalon.get("closed_issues", 0), jalon.get("open_issues", 0)
            if not (fermes > 0 and ouverts == 0):
                continue
            corps = base64.b64encode(jalon.get("description", "").encode("utf-8")).decode("ascii")
            lignes.append("\t".join([jalon["title"], str(fermes), str(fermes + ouverts), corps]))
        sortie("".join(ligne + "\n" for ligne in lignes))
    sortie(code=1)


def fermes_rest(chemin, meth):
    """Les tickets fermés, servis NATIVEMENT quand un test en décrit (`etat["fermes"]`, #1524).

    Le double rejoue `GL_FERMES_JQ` : une PR est écartée, chaque ticket rend sa date de fermeture,
    sa raison et la description de son jalon en base64 — l'API embarque le jalon dans le ticket.
    `since` n'est PAS appliqué : il filtre sur la date de mise à jour, donc rend un sur-ensemble de
    la fenêtre, et le verbe la tranche lui-même sur `closed_at`. Servir tout est le cas le plus
    large qu'il doive tenir. `tests/test_idee.py` garde que le programme n'a pas bougé sans ce
    double.
    """
    fermes = etat.get("fermes")
    if fermes is None or meth or "/issues?" not in chemin or "state=closed" not in chemin:
        return
    lignes = []
    for ticket in fermes:
        if ticket.get("pull_request"):
            continue
        corps = base64.b64encode(ticket.get("jalon", "").encode("utf-8")).decode("ascii")
        lignes.append("\t".join([
            (ticket.get("closed_at") or "-")[:10], ticket.get("state_reason") or "-", corps,
        ]))
    sortie("".join(ligne + "\n" for ligne in lignes))


if args[:1] == ["api"]:
    chemin = chemin_api(args)
    meth = methode(args)
    jalons_rest(chemin, meth, args)
    fermes_rest(chemin, meth)
    # ÉCRITURE : `gh api -X <MÉTHODE>` ou `--method`. Le double rend le minimum que lib.sh lit —
    # un « number » —, sauf si une règle `ecritures` décrit autre chose (un refus, une URL précise).
    if meth in ("POST", "PATCH", "PUT", "DELETE"):
        reponse = repond(etat.get("ecritures", []), chemin)
        if reponse is not None:
            sortie(reponse, code=etat.get("ecriture_code", 0))
        if etat.get("ecriture_en_echec"):
            sortie(compact({"message": "refus simulé"}), code=1)
        numero = etat.get("pr_numero", 42) if chemin.endswith("/pulls") else 1
        sortie(compact({
            "number": numero,
            "html_url": "https://github.com/" + etat.get("depot", "equipe-test/maestro")
                        + "/pull/" + str(numero),
        }))
    reponse = repond(etat.get("rest", []), chemin)
    sortie(reponse) if reponse is not None else sortie(code=1)

if args[:2] == ["pr", "create"]:
    sortie(etat.get("pr_create_sortie", "PR ouverte : " + etat.get("mr_url", "") + "\n"),
           code=etat.get("pr_create_code", 0))

if args[:2] == ["issue", "comment"]:
    sortie("Commentaire ajouté.\n", code=etat.get("issue_note_code", 0))

sortie(code=1)
'''


# --- Fabrication des réponses --------------------------------------------------------------------
# Des fabriques plutôt que du JSON en dur : la FORME des réponses (ordre des clés compris) fait
# partie de ce que les parsers awk/grep de lib.sh attendent — la centraliser évite qu'un test
# passe pour une raison qui n'a rien à voir avec ce qu'il prétend vérifier.


def noeud_ticket(iid: str, titre: str, statut: str, labels: list[str], assignes: list[str]) -> dict:
    """Un ticket tel que le rend la requête backlog (ordre des clés : number, title, labels…).

    ⚠ `statut` n'est PAS porté ici, et c'est le sujet du chantier #358 : depuis #365 l'état vit
    dans le champ Status d'un ITEM DE PROJET, pas sur l'issue. Le paramètre est conservé — les
    tests décrivent leurs tickets avec leur état, c'est lisible — mais il part alimenter
    `regle_statuts`, que `st_backlog_table` recouvre sur cette réponse-ci. Le laisser fabriquer un
    label rendrait des tests verts sur une donnée que plus personne ne lit.
    """
    del statut  # → regle_statuts : l'état ne vit pas sur l'issue
    return {
        "number": int(iid),
        "title": titre,
        "labels": {"nodes": [{"name": label} for label in labels]},
        "assignees": {"nodes": [{"login": u} for u in assignes]},
    }


def reponse_backlog(tickets: list[dict]) -> dict:
    return {"data": {"repository": {"issues": {"nodes": tickets}}}}


def regles_backlog(
    statuts: dict[str, str],
    labels: list[str] | None = None,
    hors_projet: tuple[str, ...] = (),
) -> list[dict]:
    """Règles de réponse au backlog OUVERT — « iid : cycle de vie » pour chaque ticket.

    DEUX SOURCES depuis #365, et c'est le recouvrement de `st_backlog_table` : les issues disent
    QUI EXISTE, `st_statuts` dit QUEL ÉTAT (#1490). Un iid dont le libellé est vide est un item au
    Status non posé ; un iid de `hors_projet` existe sans être un item du projet — les deux sortent
    « - » de la table, et les distinguer est le travail de doctor.sh (#363).

    Les deux lectures répondent au MÊME dictionnaire : la table, et la lecture bornée d'un appelant
    qui connaît ses iid (`reconcile-en-cours --auto`, #602). C'est la seule façon qu'elles ne
    puissent pas se contredire selon le mode, et c'est déjà le parti pris de la vue canonique et de
    `gh_issues_state` plus haut.
    """
    tickets = {**statuts, **{iid: "" for iid in hors_projet}}
    return [regle_statuts(statuts, hors_projet=hors_projet)] + [
        {
            "contient": ["states: [OPEN]"],
            "reponse": reponse_backlog(
                [
                    noeud_ticket(iid, f"Ticket {iid}", statut, labels or ["type::infra"], [MOI])
                    for iid, statut in tickets.items()
                ]
            ),
        }
    ]


def colonnes(sortie: str) -> list[list[str]]:
    """Découpe une sortie TSV de `lib.sh` en lignes de colonnes, en-tête « # … » écartée."""
    return [
        ligne.split("\t")
        for ligne in sortie.splitlines()
        if ligne and not ligne.startswith("#")
    ]


# ================================================================================================
# LE CYCLE DE VIE VIT DANS LE CHAMP STATUS D'UN PROJET (#365, chantier #358)
# ================================================================================================
# Les doubles ci-dessous ont porté trois supports successifs : le champ Status natif de GitLab, les
# six labels `workflow::*` (#209), puis, depuis #365, le champ **Status** d'un projet Projects v2.
# Les tests, eux, n'ont jamais bougé : ils écrivent et attendent le LIBELLÉ (« En revue »), qui est
# le contrat de surface documenté en tête de scripts/gitlab/lib.sh — c'est précisément ce que ce
# contrat sert à démontrer.
#
# ⚠ CE QUI CHANGE POUR UN DOUBLE, ET QU'IL FAUT SAVOIR AVANT D'EN AJOUTER UN. Le backend Status
# passe ses lectures par `gh api graphql --jq`, où le PROGRAMME JQ fait tout l'aplatissement — et le
# `gh` factice ne l'exécute pas. Les règles rendent donc le résultat DÉJÀ APLATI, par leur clé
# `brut` : des lignes `clé<TAB>…` copiées de l'en-tête de `st_jq_contexte`. Un double qui rendrait
# du JSON ici passerait le filtre en silence et le verbe lirait zéro ligne, c'est-à-dire « ticket
# sans état » — un feu vert sur une question jamais posée.
#
# Deux formes de lecture, deux jeux de règles :
#   • L'UNITÉ (`issue-owner`, `set-workflow`, `begin`, `liberer-ticket`) passe par `st_contexte` :
#     le ticket, ses assignés, ses items de projet, et les projets du compte avec leurs options.
#   • L'ENSEMBLE (`backlog-table`, `milestone-issues`, `workflow-derives`, `subtickets`) passe par
#     `st_statuts` : l'état des tickets NOMMÉS, en un aller (`regle_statuts`). La carte paginée de
#     tout le projet que les tables lisaient jusqu'à #1490 est partie avec son dernier lecteur.
#
# Les identifiants sont inventés ici et n'ont aucune importance : lib.sh les résout PAR NOM à chaque
# appel et n'en code aucun en dur (contrat en tête du fichier). C'est même ce qu'ils vérifient.

#: Titre du projet que lib.sh cherche (défaut de `GL_PROJET_TITRE`, cf. `MAESTRO_PROJECT_TITRE`).
PROJET = "Maestro"
ID_PROJET = "PVT_projet"
ID_CHAMP = "PVTSSF_status"

#: Les six états, dans l'ordre du flux. `st_cible` cherche l'option par son LIBELLÉ.
LIBELLES_WORKFLOW = ("À faire", "En cours", "En revue", "Terminé", "Abandonné", "Doublon")


def lignes_projet() -> list[str]:
    """Le projet et ses six options, tels que `st_jq_contexte` les aplatit."""
    return [f"projet\t{PROJET}\t{ID_PROJET}\t{ID_CHAMP}"] + [
        f"option\t{PROJET}\t{ID_PROJET}_opt{i}\t{libelle}"
        for i, libelle in enumerate(LIBELLES_WORKFLOW)
    ]


def reponse_owner(
    statut: str, assignes: list[str], iid: str = "1", dans_projet: bool = True
) -> str:
    """Le contexte d'UN ticket, aplati (`st_contexte`) : état, assignés, projet et options.

    `dans_projet=False` rend un ticket ABSENT du projet — donc sans ligne `item`. C'est l'état d'un
    ticket créé depuis l'interface web : une lecture le rend « sans état », une écriture le refuse.
    """
    lignes = [f"ticket\t{iid}"]
    lignes += [f"assigne\t{u}" for u in assignes]
    if dans_projet:
        lignes.append(f"item\t{PROJET}\t{ID_PROJET}\tPVTI_{iid}\t{statut}")
    lignes += lignes_projet()
    return "\n".join(lignes) + "\n"


def regle_owner(
    statut: str, assignes: list[str], iid: str = "1", dans_projet: bool = True
) -> dict:
    """Règle de réponse au contexte d'UN ticket (st_contexte).

    Le fragment `projectItems(first:` est ce qui distingue cette requête de toutes les autres : la
    requête backlog porte elle aussi `issue(number:` et `assignees(first:`, et capterait la règle
    si elle était moins spécifique.

    `repositoryOwner` s'y est ajouté avec `st_statuts` (#577), qui demande LUI AUSSI un
    `issue(number:` doublé d'un `projectItems(first:` — les deux fragments d'origine ne
    départageaient donc plus les deux requêtes, et la première règle déclarée aurait répondu pour
    l'autre. La seconde racine de `st_contexte` (les projets du propriétaire, d'où sortent les ids
    d'option) est ce qu'il est seul à demander.
    """
    return {
        "contient": ["issue(number:", "projectItems(first:", "repositoryOwner"],
        "brut": reponse_owner(statut, assignes, iid, dans_projet),
    }


def regle_statuts(
    statuts: dict[str, str],
    inexistants: tuple[str, ...] = (),
    hors_projet: tuple[str, ...] = (),
) -> dict:
    """Règle de réponse à `st_statuts` — le Status de N tickets NOMMÉS, en UN aller (#577).

    `statuts` est « iid -> libellé » : un libellé VIDE est un ticket présent dans le projet au
    Status non posé (« - » en sortie). `hors_projet` porte les tickets qui EXISTENT sans être un
    item du projet — aucun `projectItems`, donc « - » aussi, par l'autre cause (#363).

    `inexistants` porte les iid qui NE DÉSIGNENT AUCUNE ISSUE — le cas d'un numéro de PR rattaché
    par erreur. C'est le pire cas du verbe, et il n'est pas cosmétique : l'API rend alors
    l'alias à `null` **et un tableau `errors`**, sur quoi `gh api graphql --jq` recrache la réponse
    NON FILTRÉE. Un `st_statuts` écrit avec `--jq` aurait donc rendu zéro ligne — « aucun état »
    pour tous les lots — avec le code de succès. D'où le parsing en awk sur le JSON brut, et d'où
    ce paramètre : sans lui, le double ne rendrait jamais la réponse qui a dicté cette forme.

    ⚠ LA RÉPONSE EST DU JSON BRUT, et non les lignes aplaties de `reponse_owner`, pour la même
    raison : le double doit rendre ce que l'API rend, sous peine de valider un parsing qui ne
    s'applique pas en vrai.

    Le fragment `nodes{ project{title}` est ce qui la distingue de `st_contexte`, dont les items
    portent `nodes{ id project{ id title }`.
    """
    alias: dict[str, object] = {}
    for iid, statut in statuts.items():
        alias[f"i{iid}"] = {
            "number": int(iid),
            "projectItems": {
                "nodes": [
                    {
                        "project": {"title": PROJET},
                        "fieldValueByName": {"name": statut} if statut else None,
                    }
                ]
            },
        }
    for iid in hors_projet:
        alias[f"i{iid}"] = {"number": int(iid), "projectItems": {"nodes": []}}
    reponse: dict[str, object] = {"data": {"repository": alias}}
    if inexistants:
        for iid in inexistants:
            alias[f"i{iid}"] = None
        reponse["errors"] = [
            {
                "type": "NOT_FOUND",
                "path": ["repository", f"i{iid}"],
                "message": f"Could not resolve to an Issue with the number of {iid}.",
            }
            for iid in inexistants
        ]
    return {
        "contient": ["issue(number:", "nodes{ project{title}"],
        "reponse": reponse,
    }


def regle_pose_status() -> dict:
    """Règle de réponse à la mutation qui pose le champ Status (`st_set_workflow`).

    Sans elle, toute écriture d'état échoue dans le double : le `gh` factice ne répond qu'aux règles
    qu'on lui donne, et une mutation sans règle sort en code 1. `st_set_workflow` ne lit qu'une
    chose dans la réponse — la présence de `projectV2Item` — et c'est tout ce qu'on rend.
    """
    return {
        "contient": ["updateProjectV2ItemFieldValue"],
        "reponse": {
            "data": {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": "PVTI_pose"}}}
        },
    }


# --- Le merge et ses prérequis (#414, chantier #413) ----------------------------------------------
# `merge-mr` (#415) tranche sur deux lectures et une écriture, toutes trois parsées en grep/awk : la
# PLACE des clés y compte autant que leur valeur. Ces fabriques les centralisent pour la raison
# donnée en tête de section — un test qui décrirait sa PR à la main passerait, ou échouerait, pour
# une raison qui n'est pas celle qu'il annonce.


def regle_pr(
    branche: str,
    pr: int = 42,
    sha: str = "",
    etat: str = "OPEN",
    brouillon: bool = False,
    ferme: tuple[int, ...] = (),
) -> dict:
    """La PR d'UNE branche, telle que `gh_merge_facts` la lit — en une seule requête.

    ⚠ `number` vient EN PREMIER, et ce n'est pas cosmétique : le verbe retient le premier
    `"number":<n>` de la réponse pour le numéro de la PR. Placé après `closingIssuesReferences`, un
    numéro de TICKET prendrait sa place — et le test serait vert sur la mauvaise donnée.

    `etat=""` décrit l'absence de PR (aucun nœud), qui n'est pas la même chose qu'une PR fermée :
    l'une dit « rien à merger », l'autre « plus rien à merger », et le verbe les rend toutes deux
    en `6` par des chemins différents.
    """
    noeuds = [] if not etat else [{
        "number": pr,
        "state": etat,
        "isDraft": brouillon,
        "headRefOid": sha,
        "closingIssuesReferences": {"nodes": [{"number": n} for n in ferme]},
    }]
    return {
        "contient": [f'pullRequests(headRefName: "{branche}"'],
        "reponse": {"data": {"repository": {"pullRequests": {"nodes": noeuds}}}},
    }


def regle_prs_ouvertes(branches: tuple[str, ...]) -> dict:
    """Les branches des PR ouvertes — ce qui résout un iid en branche (`gl_branche_du_ticket`)."""
    return {
        "contient": ["pullRequests(states: OPEN"],
        "reponse": {"data": {"repository": {"pullRequests": {
            "nodes": [{"headRefName": b} for b in branches]}}}},
    }


def regle_pr_fermante(branches: tuple[tuple[str, str], ...] = ()) -> dict:
    """Les PR qui FERMENT un ticket, mergées et fermées comprises (`gh_branche_fermante`, #593).

    Le miroir de `regle_pr` : là on part de la branche pour trouver la PR, ici on part du ticket.
    Une paire `(état, branche)` par PR — c'est ce qui permet de décrire le seul cas où l'ordre
    compte, une tentative `CLOSED` coexistant avec la `MERGED` qui a abouti.

    Sans argument : aucune PR ne ferme le ticket. C'est ce qui distingue « jamais eu de PR » de
    « la sienne est déjà mergée », les deux situations que `gl_branche_du_ticket` seul ne pouvait
    pas départager — il ne regarde que les PR ouvertes, où ni l'une ni l'autre n'apparaît.
    """
    return {
        "contient": ["closedByPullRequestsReferences"],
        "reponse": {"data": {"repository": {"issue": {"closedByPullRequestsReferences": {
            "nodes": [{"state": etat, "headRefName": b} for etat, b in branches]}}}}},
    }


def regle_run(
    branche: str,
    sha: str = "",
    statut: str = "completed",
    conclusion: str = "success",
    run: int = 900,
    apres: int = 0,
) -> dict:
    """Le dernier run Actions d'une branche (`gh_pipeline_latest`), côté REST.

    `statut`/`conclusion` sont ceux de GitHub, pas le vocabulaire normalisé de `lib.sh` : la
    traduction est faite par `gh_etat_run`, et la traverser est tout l'intérêt — un test qui
    poserait directement « success » sauterait la moitié qui peut se tromper.

    `apres=N` fait apparaître ce run au **(N+1)ᵉ sondage seulement** — « absent aux N premiers,
    présent ensuite » (#648, cf. `rang` dans le double). Placée **avant** `regle_run_absent`, la
    règle laisse celle-ci répondre tant que le rang n'y est pas : c'est ainsi qu'on observe une
    NAISSANCE, qu'un état figé ne peut pas produire et qu'un minuteur ne produit que sur une
    machine au repos.
    """
    regle: dict[str, object] = {
        "contient": [f"actions/runs?branch={branche}"],
        "reponse": {"workflow_runs": [{
            "id": run,
            "status": statut,
            "conclusion": conclusion,
            "head_sha": sha,
            "html_url": f"https://github.com/{DEPOT}/actions/runs/{run}",
        }]},
    }
    if apres:
        regle["apres"] = apres
    return regle


def regle_run_absent(branche: str) -> dict:
    """Aucun run pour cette branche — la CI ne se déclenche que sur les PR (docs/10 §8)."""
    return {"contient": [f"actions/runs?branch={branche}"], "reponse": {"workflow_runs": []}}


def regle_run_par_id(
    run: int = 900,
    sha: str = "",
    statut: str = "completed",
    conclusion: str = "success",
) -> dict:
    """UN run lu par son identifiant (`gh_pipeline_status`, la cible de `/mr-fix`).

    ⚠ Elle se place APRÈS `regle_jobs` du même run : son fragment `actions/runs/<id>` est aussi
    celui des jobs, et la première règle qui matche répond.
    """
    return {
        "contient": [f"actions/runs/{run}"],
        "reponse": {"id": run, "status": statut, "conclusion": conclusion or None,
                    "head_sha": sha},
    }


def regle_jobs(
    run: int = 900,
    en_cours: tuple[str, ...] = (),
    termines: tuple[str, ...] = ("shellcheck", "python-lint", "mypy", "perimetre"),
    apres: int = 0,
) -> dict:
    """Les jobs d'un run (`gh_jobs_en_cours`, #1553), dans l'ORDRE DES CLÉS de GitHub.

    `en_cours` nomme les jobs qui tournent encore : c'est l'état du 2026-10-21 (run 39623249789),
    où l'agrégat du run disait `completed/success` pendant que `pytest` et `shellcheck` restaient
    `in_progress` dans ses jobs comme dans les check-runs de la tête — et GitHub refusait le merge.

    Chaque job porte une ÉTAPE déjà terminée, y compris celui qui tourne : un parseur qui lirait le
    statut d'une étape au lieu de celui du job tiendrait le job pour fini. `apres=N` : même
    mécanique que `regle_run` — la règle ne répond qu'à partir du (N+1)ᵉ appel, une règle placée
    après elle répondant avant (#648).
    """
    def job(numero: int, nom: str, statut: str) -> dict:
        return {
            "id": 7000 + numero,
            "run_id": run,
            "head_sha": "",
            "status": statut,
            "conclusion": "success" if statut == "completed" else None,
            "name": nom,
            "steps": [{"name": "Set up job", "status": "completed", "conclusion": "success",
                       "number": 1}],
        }
    jobs = [job(i, nom, "completed") for i, nom in enumerate(termines)]
    jobs += [job(len(jobs) + i, nom, "in_progress") for i, nom in enumerate(en_cours)]
    regle: dict[str, object] = {
        "contient": [f"actions/runs/{run}/jobs"],
        "reponse": {"total_count": len(jobs), "jobs": jobs},
    }
    if apres:
        regle["apres"] = apres
    return regle


def regle_merge(pr: int = 42, merge: bool = True) -> dict:
    """Le PUT qui merge.

    `merge=False` rend le refus de GitHub, c'est-à-dire une réponse SANS `"merged":true` — la forme
    exacte que le verbe lit pour conclure à l'échec, et non un code d'erreur qu'il ne regarde pas.
    """
    corps = (
        {"merged": True, "message": "Pull Request successfully merged"}
        if merge
        else {"message": "Head branch was modified. Review and try the merge again."}
    )
    return {"contient": [f"pulls/{pr}/merge"], "reponse": corps}


# --- Les jalons et leur description (#761, chantier #756) -----------------------------------------
# Un jalon se décrit ici comme un ticket se décrit par `corps_ticket` : en clair, dans les mots du
# test. Ce qu'il devient côté API — le `@base64` de la description, la sélection par titre, la
# persistance d'un PATCH — est le travail de `jalons_rest` dans le `gh` factice.


def jalon(
    titre: str,
    description: str = "",
    ouverts: int = 0,
    fermes: int = 0,
    numero: int = 17,
    etat: str = "open",
    echeance: str | None = None,
) -> dict:
    """Un jalon du dépôt jetable, dans la forme que sert `jalons_rest`.

    Les défauts décrivent le cas qui intéresse le bouclage : un jalon **actif et entièrement soldé**
    se fabrique en donnant `fermes` seul. Un jalon **vide** (`0/0`) et un jalon **en cours**
    (`ouverts > 0`) sont les deux abstentions à côté, et ils se décrivent aussi bien — c'est ce qui
    permet de vérifier que la convocation ne les prend pas.

    `echeance` (« AAAA-MM-JJ ») est rendue sous la forme REST de GitHub, minuit UTC — c'est elle
    qui ordonne les jalons d'un rail (#1013). Absente, le jalon n'a pas d'échéance.
    """
    return {
        "number": numero,
        "title": titre,
        "description": description,
        "state": etat,
        "open_issues": ouverts,
        "closed_issues": fermes,
        "due_on": f"{echeance}T00:00:00Z" if echeance else None,
    }


def ferme(
    il_y_a: int,
    jalon_description: str = "",
    raison: str | None = "completed",
    pr: bool = False,
) -> dict:
    """Un ticket fermé il y a `il_y_a` jours, dans la forme que sert `fermes_rest` (#1524).

    Le rail se lit sur la DESCRIPTION de son jalon (« rail: outillage »), comme le verbe la lit :
    un ticket sans jalon se décrit par une description vide, et c'est du produit.
    """
    quand = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=il_y_a)
    return {
        "closed_at": quand.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "state_reason": raison,
        "jalon": jalon_description,
        "pull_request": pr,
    }


def description_du_jalon(depot: Depot, titre: str) -> str:
    """La description du jalon telle que l'état du double la porte APRÈS d'éventuelles écritures.

    C'est la relecture qui donne son sens au PATCH persistant : sans elle, on ne pourrait vérifier
    ce qui a été écrit qu'en relisant le journal — donc l'appel, et jamais son effet.
    """
    etat = json.loads(depot.etat_json.read_text(encoding="utf-8"))
    for entree in etat.get("jalons", []):
        if entree["title"] == titre:
            return entree.get("description", "")
    raise AssertionError(f"aucun jalon « {titre} » dans l'état du double")


def corps_ticket(
    titre: str,
    labels: str,
    description: str,
    etat: str = "open",
    parent: str | None = None,
    lots: tuple[tuple[str, str, str, str], ...] = (),
) -> str:
    """La VUE CANONIQUE d'un ticket : en-têtes `clé:<TAB>valeur`, séparateur `--`, puis le corps.

    C'est le format de sortie de `lib.sh issue-raw`, dont six verbes descendent — et c'est lui que
    les tests décrivent, le double se chargeant de le re-rendre en JSON (cf. `vue_texte_en_json`).

    `etat` (« open »/« closed ») sert la mesure de #515 : un lot est soldé quand il est FERMÉ, quel
    que soit son cycle de vie. C'est donc ici, et pas dans la carte du projet, que se décrit un lot
    livré — ou abandonné, qui est fermé au même titre.

    `parent` et `lots` décrivent le DÉCOUPAGE (#390) — les deux lignes d'en-tête que `gh_issue_raw`
    pose depuis `Issue.parent` et `Issue.subIssues`, seul support depuis #395. Un lot est un
    quadruplet « iid, coche(x|-), par(∥|-), titre », c'est-à-dire EXACTEMENT les quatre colonnes que
    `gl_subticket_rows` rend : un parent se décrit donc ici, et jamais dans le corps.
    """
    decoupage = ""
    if parent is not None:
        decoupage += f"parent:\t{parent}\n"
    for iid, coche, par, titre_lot in lots:
        decoupage += f"lot:\t{iid}\t{coche}\t{par}\t{titre_lot}\n"
    return (
        f"title:\t{titre}\n"
        f"state:\t{etat}\n"
        "author:\tMaestroAgents\n"
        f"labels:\t{labels}\n"
        "comments:\t0\n"
        "assignees:\t\n"
        "milestone:\tPhase 4 — Control Tower UX\n"
        f"{decoupage}"
        "--\n"
        f"{description}\n"
    )


@dataclass
class Depot:
    """Dépôt jetable équipé du vrai `lib.sh`, d'un `origin` local et d'un `gh` factice."""

    racine: Path
    origin: Path
    home: Path
    fauxbin: Path
    etat_json: Path
    journal: Path
    etat: dict = field(default_factory=dict)

    # --- pilotage du gh factice ---
    def pose_etat(self, **entrees: object) -> None:
        """Remplace tout ou partie de l'état du gh factice (`graphql`, `rest`, `issues`…).

        Pose au passage l'**origine des rangs** (#648) : le nombre d'appels déjà reçus à l'instant
        où ce décor est posé. Une règle `apres=N` compte donc « les N premiers appels **de ce
        décor** », et un test qui en pose deux ne voit pas le second hériter des appels du premier.
        Sans cette origine, l'ordre des phases d'un A/B décalerait la transition d'autant — un
        piège d'autant plus mauvais qu'il ne se voit qu'à la relecture.
        """
        self.etat.update(entrees)
        self.etat["appels_avant_decor"] = len(self.appels())
        self.etat_json.write_text(
            json.dumps(self.etat, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
        )

    def appels(self) -> list[str]:
        """Commandes `gh` reçues depuis le début du test (une par ligne, arguments en TAB)."""
        if not self.journal.exists():
            return []
        lignes = self.journal.read_text(encoding="utf-8").splitlines()
        return [ligne for ligne in lignes if ligne]

    # --- exécution ---
    def lib(
        self,
        *args: str,
        cwd: Path | None = None,
        reglages: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return self._bash("scripts/gitlab/lib.sh", *args, cwd=cwd, reglages=reglages)

    def doctor(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self._bash("scripts/gitlab/doctor.sh", *args, cwd=None)

    def bootstrap_project(
        self, *args: str, reglages: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """`scripts/github/bootstrap-project.sh` — le monteur du projet Projects v2 (#359)."""
        return self._bash(
            "scripts/github/bootstrap-project.sh", *args, cwd=None, reglages=reglages
        )

    def ticket_ferme(
        self, *args: str, reglages: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """`scripts/github/ticket-ferme.sh` — la décision du workflow `issues: closed` (#377).

        ⚠ `GH_TOKEN` est posé D'OFFICE, et c'est un garde-fou de poste et non un confort : le
        script s'abstient quand il est vide, si bien qu'une machine qui n'en porte pas rendrait
        « abstention » là où le test attend une pose (et une machine qui en porte un ferait passer
        le test qui vérifie l'abstention). Le vider explicitement reste possible — c'est ce que
        fait le test de l'abstention, en le passant à "" dans `reglages`.
        """
        return self._bash(
            "scripts/github/ticket-ferme.sh",
            *args,
            cwd=None,
            reglages={"GH_TOKEN": "jeton-de-test", **(reglages or {})},
        )

    def journal_sh(
        self, *args: str, reglages: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """`scripts/orchestrate/journal.sh` — déjà copié dans le dépôt jetable par `origine`.

        Il y est lu HORS LIGNE : `refus` et `audit` ne parlent qu'aux fichiers d'un run, et
        `racine_principale()` retombe sur la racine du script quand le dépôt n'a pas de worktree —
        donc `<racine>/.maestro/orchestrate/`, celui que les tests écrivent.
        """
        return self._bash("scripts/orchestrate/journal.sh", *args, cwd=None, reglages=reglages)

    def bash_inline(
        self, script: str, reglages: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Joue un fragment de shell DANS le dépôt jetable, `lib.sh` sourçable en chemin relatif.

        Nécessaire dès qu'on veut plusieurs verbes DANS UN MÊME PROCESSUS, ou une fonction de
        `lib.sh` qui n'est pas un verbe du répartiteur : c'est le régime où une affectation faite
        par une fonction est visible de la suivante, et celui où `queue.sh` demande ses tables.
        """
        chemin = self.racine / ".maestro" / "session" / "fragment.sh"
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(script, encoding="utf-8", newline="\n")
        return self._bash(str(chemin.relative_to(self.racine)), cwd=None, reglages=reglages)

    def _bash(
        self,
        script: str,
        *args: str,
        cwd: Path | None,
        reglages: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        environnement = os.environ.copy()
        # Les transcripts Claude Code (#1244) se lisent sous `CLAUDE_CONFIG_DIR` avant `HOME`, et
        # les worktrees sous `MAESTRO_WORKTREE_DIR` : sur un poste qui les pose, rediriger `HOME`
        # seul ferait mesurer le VRAI travail de la machine, et le verdict dépendrait du poste.
        for cle in ("CLAUDE_CONFIG_DIR", "MAESTRO_WORKTREE_DIR"):
            environnement.pop(cle, None)
        environnement.update(
            {
                "HOME": str(self.home),
                "PATH": os.pathsep.join([str(self.fauxbin), environnement.get("PATH", "")]),
                "MAESTRO_GITHUB_REPO": DEPOT,
                # Aucune attente : le retry de gl_graphql_read ne sert qu'aux hoquets réseau,
                # et une réponse volontairement muette ne doit pas coûter trois secondes au test.
                "GL_GQL_RETRIES": "1",
                "GL_GQL_RETRY_DELAY": "0",
                "MAESTRO_FAUX_GH": str(self.etat_json),
                "MAESTRO_FAUX_GH_JOURNAL": str(self.journal),
            }
        )
        environnement.update(reglages or {})
        assert BASH is not None
        return subprocess.run(  # noqa: S603
            [BASH, str(self.racine / script), *args],
            cwd=str(cwd or self.racine),
            env=environnement,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )

    # --- git ---
    def git(self, *args: str) -> str:
        assert GIT is not None
        acheve = subprocess.run(  # noqa: S603
            [GIT, "-c", "core.hooksPath=", *args],
            cwd=str(self.racine),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        return acheve.stdout.strip()

    def commit(self, fichier: str, contenu: str, message: str = "chore: essai") -> None:
        (self.racine / fichier).write_text(contenu, encoding="utf-8", newline="\n")
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", message)


def ecritures(depot: Depot) -> list[str]:
    """Les appels `gh` qui ÉCRIVENT côté forge — vides tant qu'un helper s'abstient.

    C'est par cette liste qu'un helper annoncé « lecture seule » le prouve : les lectures sont
    volontairement absentes d'`ECRITURES`, lire étant le travail normal d'un bilan de santé.
    """
    return [ligne for ligne in depot.appels() if any(verbe in ligne for verbe in ECRITURES)]


def ecrit_lanceur(fauxbin: Path, prelude: str = "") -> None:
    """Le lanceur `gh` du double : un script bash qui passe la main à `faux_gh.py`.

    ⚠ SOUS GIT BASH, C'EST ICI QUE LE RUNTIME MSYS CONVERTIT LES ARGUMENTS (#1439) : bash→bash ne
    convertit rien, bash→`python.exe` (natif) convertit tout ce qui ressemble à un chemin POSIX —
    exactement comme bash→`gh.exe`. Le double reçoit donc, sur ce poste, ce que le vrai `gh`
    recevrait. `prelude` s'insère avant l'`exec` : c'est la place du double de ce runtime
    (`emule_msys`), là où le vrai agirait.
    """
    lanceur = fauxbin / "gh"
    interpreteur = sys.executable.replace(chr(92), "/")
    lanceur.write_text(
        "#!/usr/bin/env bash\n"
        f"{prelude}"
        f'exec "{interpreteur}" "{(fauxbin / "faux_gh.py").as_posix()}" "$@"\n',
        encoding="utf-8",
        newline="\n",
    )
    lanceur.chmod(0o755)


#: Le double du runtime MSYS (#1439), inséré dans le lanceur par `emule_msys`. Sa règle est celle
#: qu'on a OBSERVÉE sous Git Bash le 2026-10-06, pas toute la sienne (qui a ses exceptions : un
#: argument qui porte un « : » passe intact) : un argument qui commence par « / », ou dont la valeur
#: après « = » ou « =@ » commence par « / », est réécrit sous la racine d'installation de Git —
#: « /idee x » devient « C:/Program Files/Git/idee x ». Un chemin qui EXISTE est laissé tel quel :
#: le vrai runtime le traduit vers le même fichier, ce qui, sous Linux, revient à n'y rien changer.
#: Les deux neutralisations documentées l'éteignent : `MSYS_NO_PATHCONV` (Git for Windows) et
#: `MSYS2_ARG_CONV_EXCL='*'` (MSYS2). Sous Git Bash, il s'efface devant le vrai runtime.
_RUNTIME_MSYS = r"""
case "${OSTYPE:-}" in
  msys*) ;;
  *)
    if [ -z "${MSYS_NO_PATHCONV:-}" ] && [ "${MSYS2_ARG_CONV_EXCL:-}" != '*' ]; then
      racine_git='C:/Program Files/Git'
      convertis=()
      for a in "$@"; do
        case "$a" in
          //*) ;;
          /*) [ -e "$a" ] || a="$racine_git$a" ;;
          *=*)
            v="${a#*=}"
            case "$v" in
              @/*) [ -e "${v#@}" ] || a="${a%%=*}=@$racine_git${v#@}" ;;
              /*) [ -e "$v" ] || a="${a%%=*}=$racine_git$v" ;;
            esac ;;
        esac
        convertis+=("$a")
      done
      set -- "${convertis[@]}"
    fi ;;
esac
"""


def emule_msys(depot: Depot) -> None:
    """Fait recevoir au double ce que Git Bash ferait recevoir à `gh.exe`, sur TOUT système (#1439).

    Sous Git Bash, le défaut est réel et ce double s'efface : le runtime convertit à l'`exec` du
    lanceur (voir `ecrit_lanceur`). Sous Linux — le conteneur du filet et la CI —, il n'y a rien à
    convertir, si bien qu'un test du défaut y serait vert avant comme après le correctif : un ✓ sur
    une question jamais posée. Ce double la pose. Opt-in et non d'office : sa règle est celle qu'on
    a observée, pas toute celle du runtime, et la poser sous toutes les suites ferait rougir des
    appels que le vrai laisse passer.
    """
    ecrit_lanceur(depot.fauxbin, _RUNTIME_MSYS)


def monte_depot(tmp_path: Path) -> Depot:
    """Monte le dépôt jetable et son `gh` factice — le corps de la fixture, sans la marque.

    ⚠ C'EST UNE FABRIQUE ET NON UNE FIXTURE, et la raison est le linter plutôt que le goût :
    importer une fixture (`from harnais_forge import depot`) la met en collision avec le paramètre
    `depot` de chaque test, que ruff compte alors comme une redéfinition — 112 F811 sur la seule
    `test_collaboration.py`, tous à faire taire un par un. Chaque suite déclare donc sa fixture en
    deux lignes autour de cette fabrique, ce qui est aussi ce qui lui permet d'en poser une variante
    (un `gh` déjà instruit, un dépôt pré-peuplé) sans toucher au harnais.
    """
    assert GIT is not None
    racine = tmp_path / "clone"
    origin = tmp_path / "origin.git"
    home = tmp_path / "home"
    fauxbin = tmp_path / "fauxbin"
    for dossier in (home, fauxbin):
        dossier.mkdir()

    def git(*args: str, cwd: Path) -> None:
        subprocess.run(  # noqa: S603
            [GIT, "-c", "core.hooksPath=", *args], cwd=str(cwd), check=True, capture_output=True
        )

    origin.mkdir()
    git("init", "--bare", "--quiet", "--initial-branch=main", cwd=origin)

    racine.mkdir()
    git("init", "--quiet", "--initial-branch=main", cwd=racine)
    git("config", "user.email", "test@maestro.invalid", cwd=racine)
    git("config", "user.name", "Maestro Test", cwd=racine)

    for relatif in (
        "scripts/gitlab/lib.sh",
        "scripts/gitlab/doctor.sh",
        # `reconcile-en-cours` (#328) délègue la relecture des cartes de pilote à ce fichier — il
        # ne la refait pas, deux formules qui divergeraient se remarqueraient trop tard.
        "scripts/orchestrate/pilote.sh",
        # `reprendre-en-cours` (#329) lui demande d'où sort le ticket qu'on reprend : le journal
        # d'un run est le seul endroit qui sache dire quel run l'a laissé là, et avec quel verdict.
        "scripts/orchestrate/journal.sh",
        # La lecture des blocs de permissions et le matching des règles, que `journal.sh` partage
        # depuis #789 avec `ecart-run.sh`. Sans eux, `refus` n'a plus de `matche()` : il rangerait
        # tout en « inclassé » au lieu d'échouer, c'est-à-dire un vert qui ne garde plus rien.
        "scripts/orchestrate/permissions.sh",
        "scripts/orchestrate/permissions.awk",
        # Le monteur du projet Projects v2 (#359) : c'est lui qui pose les six options du champ
        # Status, donc le seul endroit du dépôt où le VOCABULAIRE du cycle de vie est écrit deux
        # fois (ici et dans `gl_workflow_label`). Voir tests/test_cycle_de_vie.py.
        "scripts/github/bootstrap-project.sh",
        # La décision du workflow `issues: closed` (#377) : elle délègue la pose à
        # `lib.sh reconcile-workflow`, donc les deux fichiers doivent être là ENSEMBLE — c'est le
        # chaînage des deux filtres (raison de fermeture, puis état courant) qui se teste.
        "scripts/github/ticket-ferme.sh",
        # La grille de la relecture visuelle (#980) : `relecture-note` la lit pour refuser un
        # jugement incomplet, et une grille introuvable est une panne — sans elle, chaque
        # consignation de test échouerait en `1` au lieu d'éprouver ce qu'elle vise.
        "scripts/design/grille-relecture.tsv",
        # `log-time-mesure` (#1244) demande la mesure à `worktree.sh temps`, qui seul sait où
        # vivent les transcripts d'un ticket : la règle de l'adressage n'est écrite qu'une fois.
        "scripts/git/worktree.sh",
    ):
        cible = racine / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(RACINE / relatif, cible)

    (racine / "fichier-a.txt").write_text("a\n", encoding="utf-8", newline="\n")
    (racine / "fichier-b.txt").write_text("b\n", encoding="utf-8", newline="\n")
    git("add", "-A", cwd=racine)
    git("commit", "--quiet", "-m", "chore: dépôt jetable", cwd=racine)
    git("remote", "add", "origin", str(origin), cwd=racine)
    git("push", "--quiet", "-u", "origin", "main", cwd=racine)

    # Le gh factice : un script Python, appelé par un lanceur nommé `gh` (sans extension) pour
    # que `type -P gh` de lib.sh le trouve comme le vrai.
    (fauxbin / "faux_gh.py").write_text(FAUX_GH, encoding="utf-8", newline="\n")
    ecrit_lanceur(fauxbin)

    # Neutralisation du poste : `docker` répond toujours en échec. Plus aucun helper testé ici ne
    # l'appelle depuis le retrait de l'outillage runner (#344) — le shim reste parce qu'un `docker`
    # atteignable depuis un test est une porte qu'on n'a aucune raison de rouvrir.
    shim = fauxbin / "docker"
    shim.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8", newline="\n")
    shim.chmod(0o755)

    depot = Depot(
        racine=racine,
        origin=origin,
        home=home,
        fauxbin=fauxbin,
        etat_json=tmp_path / "faux-gh.json",
        journal=tmp_path / "faux-gh.log",
    )
    depot.pose_etat(moi=MOI, authentifie=True, graphql=[], rest=[], issues={})
    return depot
