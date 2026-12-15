#!/usr/bin/env bash
# Filet CI local — rejoue les jobs de .github/workflows/ci.yml sur son propre poste, AVANT le push
# (ticket #157, parent #155).
#
# Pourquoi (docs/10-workflow-git.md §8) : la CI tourne sur les runners hébergés de GitHub et son
# verdict conditionne le merge. Découvrir un échec de lint par le pipeline, c'est l'apprendre après
# un aller-retour de plusieurs minutes — facturées — pour une faute de frappe. Ce script rejoue les
# mêmes contrôles en local :
#
#   bash scripts/ci/local.sh                    # tous les jobs applicables
#   bash scripts/ci/local.sh --complet          # + la suite pytest ENTIÈRE et sa couverture
#   bash scripts/ci/local.sh --only pytest,mypy # un sous-ensemble (noms de jobs ou d'étages)
#   bash scripts/ci/local.sh --skip web-build
#   bash scripts/ci/local.sh --strict           # code non nul aussi si un job n'a pas pu être joué
#   bash scripts/ci/local.sh --rejouer          # rejoue même si l'arbre a déjà eu son vert
#   bash scripts/ci/local.sh --list             # les jobs et leur commande
#
# UN VERT PAR ÉTAT DE L'ARBRE (#1242) — un vert retient l'EMPREINTE du contenu qu'il a vérifié ; le
# même appel sur le même contenu s'abstient en le disant, au lieu de rejouer les mêmes contrôles
# sur les mêmes fichiers. Mesuré sur 8 runs (20-23 septembre, 50 tickets) : le filet pesait 19 % du
# temps d'un ticket, et 19 tickets sur 46 le relançaient à la clôture sur un arbre déjà vert. Le
# moindre fichier qui bouge — commit, travail non commité, fichier nouveau — change l'empreinte, et
# le filet rejoue.
#
# PÉRIMÈTRE DE PYTEST (ticket #214) — par défaut le filet ne joue que les suites que le diff
# concerne, pas les 1100 tests du dépôt. Le raisonnement : la suite complète coûte 9 min 57 s en
# série, dont 9 pour les ~360 tests d'OUTILLAGE (ceux qui montent un dépôt git jetable et lancent
# un script shell) ; les rejouer pendant qu'on écrit du code applicatif ne dit rien de neuf. La
# suite complète reste jouée — par le pipeline de la PR, qui depuis #165 est de toute façon le
# seul verdict lu et la condition de merge (docs/10 §8). D'où deux modes :
#
#   --rapide (DÉFAUT) : pytest sur le périmètre du diff, sans seuil de couverture (un
#                       sous-ensemble ne peut pas le tenir) ; verdict annoncé PARTIEL ;
#   --complet         : la suite entière avec sa couverture et son seuil — ce que joue la CI.
#
# Le lint, lui, tourne toujours en entier : il coûte quelques secondes et c'est l'échec le plus
# bête à découvrir sur un runner facturé à la minute.
#
# Principes :
#   - LES INTERPRÉTEURS DU DÉPÔT, jamais ceux du système : le venv (.venv/) et le Node vendoré
#     (.tools/node/, épinglé par .node-version). Un `nvm use 18` ou un python global n'a donc
#     aucune prise sur le verdict — c'est tout l'intérêt d'un filet censé prédire la CI.
#   - ET LE CODE D'ICI, jamais celui d'un autre répertoire de travail : le venv est PARTAGÉ entre le
#     clone principal et ses worktrees (docs/10 §9), où il installe `maestro` en éditable pointé sur
#     le clone principal. Lancer pytest par son script console y ferait tester la branche du voisin
#     (#194) : c'est `python -m pytest`, et une sonde le vérifie avant de jouer le job.
#   - AUCUN RÉSEAU, aucune installation : le script se sert de ce que scripts/setup.sh a posé.
#     Ce qui manque est dit, avec la commande qui l'obtient — jamais installé dans le dos.
#   - MÊMES ÉTAGES QUE LA CI : lint puis test ; un étage en échec ARRÊTE le pipeline, comme
#     la CI. Le code de sortie est non nul dès le premier échec dur.
#   - UN PÉRIMÈTRE RÉDUIT SE DIT : sélectionner des tests, c'est accepter de ne pas tout savoir.
#     Le job annonce ce qu'il a joué et pourquoi, le verdict final porte la mention PARTIEL, et
#     tout ce que le script ne sait pas classer élargit à la suite entière — jamais l'inverse.
#   - UN JOURNAL QUI SE LIT : les journaux vont sous <racine-du-worktree>/.maestro/ci-local/ et les
#     chemins affichés sont RELATIFS à la racine (#234). Un job rouge ne vaut que par la raison
#     qu'il donne ; un chemin absolu hors du répertoire de travail la met hors de portée d'une
#     session autonome, qui n'a personne pour approuver sa lecture.
#   - UN JOB NON JOUABLE N'EST PAS UN ÉCHEC : outil absent ⇒ « IGNORÉ », verdict annoncé PARTIEL
#     (et bloquant avec --strict). Mieux vaut un verdict honnêtement incomplet qu'un faux vert.
#
# Les paramètres qui pourraient dériver de la CI (seuil de couverture, sévérité shellcheck, image
# du linter) sont LUS dans .github/workflows/ci.yml plutôt que recopiés ici : le filet suit le pipeline.

set -uo pipefail

RACINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CI_YML="$RACINE/.github/workflows/ci.yml"

# OÙ pytest joue, et avec combien de workers — PARTAGÉ avec `scripts/ci/pytest.sh` (#405). Ce filet
# rend un verdict sur le périmètre du diff, le lanceur fait itérer sur une cible : deux questions
# différentes, mais la MÊME réponse sur le régime, l'image, le montage et le parallélisme. Deux
# copies auraient divergé, et un filet qui ne prédit plus ce que le lanceur exécute vaut moins que
# pas de filet.
#
# Sourcé AVANT l'analyse des options : `--list` appelle `regime_pytest_pressenti`, et bash ne
# connaît une fonction qu'une fois la ligne qui la définit lue.
#
# shellcheck disable=SC1091  # le lint appelle shellcheck fichier par fichier (#285) : la source
# n'est pas sur sa ligne de commande, donc `source=` ne serait pas suivi de toute façon.
. "$RACINE/scripts/ci/pytest-regime.sh"

# UN FILET À LA FOIS SUR LE POSTE (#745). N exécutions simultanées ne sont pas un cas de bord depuis
# #455/#626 — un run à concurrence 3 fait passer le filet à chacune de ses sessions avant de pousser —
# et elles se disputent alors le démon docker, les cœurs et la mémoire, jusqu'à faire rougir des
# suites qui mesurent de la simultanéité réelle (#292/#313). Les filets se rangent donc en file :
# celui-ci attend son tour, puis joue seul. Détail et sortie de secours dans le fichier.
#
# shellcheck disable=SC1091  # même raison qu'au-dessus.
. "$RACINE/scripts/ci/verrou.sh"
# JOURNAUX SOUS LA RACINE DU WORKTREE (#234), pas dans ${TMPDIR:-/tmp}. Quand un job échoue, le
# renvoi vers son journal est la seule information qui dise POURQUOI — et c'est justement celle
# qu'une session autonome (docs/10 §11) n'a pas le droit d'aller chercher : un chemin absolu hors du
# répertoire de travail demande une approbation que personne n'est là pour donner. Sur le run de
# #200, `tail /tmp/maestro-ci-local/pytest.log` a été refusé cinq fois de suite (13 refus sur
# 5 sessions) et la session a fini par abandonner sans jamais lire l'échec de ses propres tests.
# Sous la racine, le chemin s'écrit relatif et se lit sans rien demander ; `.maestro/` est gitignoré,
# donc rien n'entre dans le dépôt.
LOG_DIR_REL=".maestro/ci-local"
LOG_DIR="$RACINE/$LOG_DIR_REL"

if [ -t 1 ]; then
  C_G=$'\033[32m'; C_Y=$'\033[33m'; C_R=$'\033[31m'; C_B=$'\033[1m'; C_0=$'\033[0m'
else
  C_G=''; C_Y=''; C_R=''; C_B=''; C_0=''
fi

# --- Réglages repris de .github/workflows/ci.yml ------------------------------------------------------------
# Lecture tolérante : si le motif disparaît du pipeline, on retombe sur la valeur du jour plutôt
# que de refuser de tourner.
lit_ci() { # <motif-grep-E> <défaut>
  local trouve
  trouve="$(grep -oE -- "$1" "$CI_YML" 2>/dev/null | head -1)"
  printf '%s\n' "${trouve:-$2}"
}
# Les motifs incluent le NOM DE LA COMMANDE : « --severity=style » figure aussi dans un commentaire
# du pipeline (« à durcir en… »), et un motif nu y aurait attrapé la mauvaise valeur.
SHELLCHECK_SEVERITE="$(lit_ci 'shellcheck --severity=[a-z]+' 'shellcheck --severity=warning')"
SHELLCHECK_SEVERITE="${SHELLCHECK_SEVERITE##*=}"
# L'IMAGE, elle, N'EST PLUS LUE DANS LA CI et c'est volontaire (#344) : le job `shellcheck` de
# GitHub Actions se sert du shellcheck PRÉINSTALLÉ sur le runner — une image `container:` alpine y
# ferait échouer `actions/checkout`, qui exige un Node absent de cette image. Il n'y a donc plus
# rien à suivre, et le conteneur n'est qu'un REPLI local pour un poste sans shellcheck installé.
# `lit_ci` aurait rendu son défaut en silence ; le dire ici évite de croire à un miroir qui
# n'existe plus. MAESTRO_SHELLCHECK_IMAGE reste le point de réglage.
SHELLCHECK_IMAGE="${MAESTRO_SHELLCHECK_IMAGE:-koalaman/shellcheck-alpine:stable}"
# `[^#]*` entre la commande et le drapeau : la CI a gagné un `-n auto` (#214) et pourrait gagner
# autre chose. Un motif qui collait les deux mots (« pytest --cov-fail-under=… ») cessait de
# matcher ce jour-là, et le filet retombait en silence sur le seuil par défaut — un écart avec le
# pipeline qui ne se voit qu'au moment où il fait mal. La classe exclut « # » pour ne pas
# traverser un commentaire de fin de ligne.
COUVERTURE_MIN="$(lit_ci 'pytest[^#]*--cov-fail-under=[0-9]+' 'pytest --cov-fail-under=90')"
COUVERTURE_MIN="${COUVERTURE_MIN##*=}"

# --- Jobs, par étage (mêmes noms que .github/workflows/ci.yml) ----------------------------------------------
ETAGE_LINT="shellcheck python-lint"
ETAGE_TEST="pytest mypy web-build desktop"
JOBS_CONNUS="$ETAGE_LINT $ETAGE_TEST"

JOBS_ONLY=""
JOBS_SKIP=""
STRICT=0
#: 1 = joue même si ce contenu a déjà eu son vert (#1242).
REJOUER=0
#: « rapide » = pytest sur le périmètre du diff (défaut, #214) ; « complet » = la suite entière.
MODE_PYTEST=rapide

usage() {
  cat <<USAGE
Filet CI local — rejoue les jobs de .github/workflows/ci.yml avant de pousser.

  bash scripts/ci/local.sh [options]

Options :
  --rapide        (défaut) pytest ne joue que les suites concernées par le diff, sans seuil
                  de couverture ; le verdict est annoncé PARTIEL.
  --complet       pytest joue la suite ENTIÈRE avec sa couverture et son seuil — ce que fera
                  le pipeline de la PR.
  --conteneur     (défaut si Docker répond) pytest joue dans un conteneur Linux — le régime
                  nominal : ×15 à ×30 plus rapide, et sur l'OS du verdict. Exigé, il ÉCHOUE
                  au lieu de retomber en natif.
  --natif         pytest joue dans le venv du poste (l'ancien régime).
  --only <jobs>   N'exécute que ces jobs (séparés par des virgules). Les noms d'étages
                  « lint » et « test » sont acceptés et développés en leurs jobs.
  --skip <jobs>   Saute ces jobs (mêmes noms).
  --strict        Code de sortie non nul aussi si un job n'a pas pu être joué (outil absent).
  --rejouer       Joue même si le contenu de l'arbre a déjà eu son vert avec ces options.
  --list          Affiche les jobs, leur étage et leur commande, puis sort.
  -h, --help      Cette aide.

Jobs : ${JOBS_CONNUS// /, }
  lint : ${ETAGE_LINT// /, }
  test : ${ETAGE_TEST// /, }

Le lint tourne toujours en entier. Le périmètre de pytest se déduit du diff depuis le point d'où
la branche part de main — origin/main, ou la main locale quand elle porte des commits non poussés
que la branche a reçus d'elle (#1713) —, travail non commité compris :
  maestro/**          les suites qui NOMMENT le module (maestro.a.b, maestro/a/b.py,
                      from maestro.a import b) ; une donnée, celles qui nomment le module qui
                      la lit ; personne → les suites applicatives (#1242)
  scripts/**, .claude/**, .github/**  les suites qui NOMMENT le fichier modifié ; un nom nu que
                      d'autres fichiers portent, celles qui le LISENT, et aucune pour de la prose
                      que personne ne lit (#1713)
  tests/test_*.py     elles-mêmes
  conftest.py, pyproject.toml, ou tout chemin non classé   la suite entière
  apps/web/**, docs/**, *.md de la racine   les suites qui les LISENT : elles écrivent leur
                      chemin, ou celui d'un dossier qui les contient, depuis la racine du dépôt,
                      ou nomment le module de maestro/ qui les déclare ; personne → aucune
                      suite (web-build couvre le front) (#1689)
  apps/desktop/**     les suites qui la NOMMENT, et aucune s'il n'y en a pas — jamais la suite
                      entière : le job desktop couvre ce qu'aucune suite ne regarde (#948)

web-build ne tourne que si apps/web (ou .github/workflows/ci.yml) change depuis ce point de départ,
et desktop que si apps/desktop change — même règle que le pipeline. « --only <job> » les force.

OÙ pytest joue (#372) : dans un conteneur Linux construit depuis $PYTEST_DOCKERFILE_REL,
parce que les suites d'outillage sont faites de sous-processus shell et qu'un fork y coûte < 1 ms
contre ~800 ms sous Windows (les six suites du périmètre scripts/** : 14 min 33 → 53 s). Si le
démon dort et que Docker Desktop est là, il est DÉMARRÉ (#425, ~35 s, annoncé) ; s'il n'y a pas de
Docker du tout, le filet retombe en NATIF et le DIT dans son verdict — c'est alors l'ancien régime,
lent, et aveugle aux écarts Windows/Linux que la CI verra (docs/10 §8.7). Joué par un agent
confiné (intégrité basse), le moteur lui est fermé : si sa session a le courtier de conteneur de
Maestro ($COURTIER_PROGRAMME, son adresse et son jeton), pytest joue au conteneur par lui (#1727),
workers ramenés aux CPU de ce conteneur ; sinon, en natif, et le filet le dit (#1714).
MAESTRO_PYTEST_REGIME=auto|conteneur|natif ; MAESTRO_PYTEST_IMAGE nomme l'image ;
MAESTRO_DOCKER_DEMARRAGE=0 n'essaie jamais de démarrer le démon.

Workers : min(cœurs, $PYTEST_WORKERS_PLAFOND), dans le conteneur comme en natif : au-delà c'est la
mémoire du poste qui borne, pas les cœurs (#285, #1558). MAESTRO_PYTEST_WORKERS déplace ce plafond
et vaut pour les deux régimes ; la CI garde « -n auto ».

UN FILET À LA FOIS (#745) : si un autre filet tourne déjà sur ce poste — clone principal ou n'importe
lequel de ses worktrees —, celui-ci fait la QUEUE et joue dès que l'autre a terminé. Il ne refuse
jamais et ne se saute jamais ; il le dit, et rappelle son attente toutes les $VERROU_CI_RAPPEL s.
Trois filets qui se partagent les cœurs, la mémoire et le démon docker rendent des verdicts qu'aucun
des trois ne contrôle — une suite qui mesure de la simultanéité réelle rougit alors sans cause.
MAESTRO_CI_FILE=0 joue sans attendre ; MAESTRO_CI_FILE_ATTENTE_MAX (défaut $VERROU_CI_MAX s) borne
l'attente, au-delà de laquelle le filet joue QUAND MÊME en l'annonçant dans son résumé.

UN VERT PAR ÉTAT DE L'ARBRE (#1242) : un vert sans job ignoré retient l'empreinte du contenu de
l'arbre (fichiers suivis, travail non commité, fichiers nouveaux hors .gitignore) et les options
qui l'ont rendu. Le même appel sur le même contenu s'abstient — sans prendre de tour dans la
file — et redit le résumé de ce vert. Un commit qui ne change aucun fichier ne change rien ; le
moindre fichier qui bouge rejoue. « --rejouer » passe outre.
USAGE
}

liste_jobs() {
  printf 'Jobs rejoués par le filet local (source : %s)\n\n' ".github/workflows/ci.yml"
  printf '  %-12s %-6s %s\n' JOB ÉTAGE COMMANDE
  printf '  %-12s %-6s %s\n' shellcheck   lint "shellcheck --severity=$SHELLCHECK_SEVERITE <script>, un appel par fichier de scripts/"
  printf '  %-12s %-6s %s\n' python-lint  lint "ruff check ."
  # `--list` SONDE le régime (un `docker version`, ~0,4 s) au lieu d'annoncer celui qui est demandé.
  # C'est le contrat de cette commande depuis #194 : elle dit la commande RÉELLEMENT jouée, jamais
  # celle du pipeline ni celle qu'on espère — et le régime décide du nombre de workers annoncé.
  # Elle ne construit rien, en revanche : sonder est gratuit, construire ne l'est pas.
  local ou lanceur
  regime_pytest_pressenti
  # Le LANCEUR fait partie de la commande réellement jouée, et il diffère d'un régime à l'autre :
  # dans le conteneur c'est `pytest`, sur le poste c'est `python -m pytest` — jamais le script
  # console, qui mettrait le dossier du script dans `sys.path` au lieu du répertoire courant (#194).
  if [ "$PYTEST_REGIME" = conteneur ]; then
    ou="conteneur Linux ($PYTEST_DOCKERFILE_REL)"
    # Confiné, le moteur est fermé, mais le courtier de la session compose le conteneur (#1727) :
    # c'est lui qui joue, et la commande annoncée est la sienne.
    if [ "$PYTEST_COURTIER" = 1 ]; then
      ou="$ou — par le courtier de la session, le moteur étant fermé à l'intégrité basse d'un agent confiné ; workers ramenés aux CPU de son conteneur"
    fi
    # Le démon dort, mais le lancement le réveillera (#425) : le dire ICI est la seule façon de
    # tenir le contrat de `--list`. Taire le démarrage annoncerait un régime gratuit là où il coûte
    # une demi-minute ; annoncer « natif » annoncerait un régime qui ne jouera pas.
    if [ "$PYTEST_REGIME_REVEIL" = 1 ]; then
      ou="$ou — après démarrage de Docker Desktop"
      # Depuis #988 le réveil suit le périmètre : un diff sans suite concernée ne démarre rien.
      [ "$MODE_PYTEST" = complet ] || ou="$ou, si une suite est concernée"
    fi
    lanceur="pytest"
    [ "$PYTEST_COURTIER" = 1 ] && lanceur="$COURTIER_PROGRAMME --dockerfile $PYTEST_DOCKERFILE_REL pytest"
  else
    lanceur="python -m pytest"
    if [ "$PYTEST_REGIME_DEMANDE" = natif ]; then
      ou="venv du poste (--natif)"
    elif [ "$DOCKER_CONFINE" = 1 ]; then
      ou="venv du poste — Docker injoignable à l'intégrité basse d'un agent confiné, sans courtier de conteneur dans la session, régime dégradé"
    else
      ou="venv du poste — Docker ne répond pas, régime dégradé"
    fi
  fi
  if [ "$MODE_PYTEST" = complet ]; then
    printf '  %-12s %-6s %s\n' pytest     test "$lanceur -n $(workers_pytest) --cov=maestro --cov-fail-under=$COUVERTURE_MIN  [$ou]"
  else
    printf '  %-12s %-6s %s\n' pytest     test "$lanceur <suites déduites du diff>  (--complet : toute la suite + couverture)  [$ou]"
  fi
  printf '  %-12s %-6s %s\n' mypy         test "mypy maestro"
  printf '  %-12s %-6s %s\n' web-build    test "npm run lint && npm run typecheck && npm test && npm run build (dans apps/web)"
  printf '  %-12s %-6s %s\n' desktop      test "node --check sur les sources de apps/desktop (npm ci : pipeline seul)"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --only) JOBS_ONLY="${2:-}"; shift ;;
    --skip) JOBS_SKIP="${2:-}"; shift ;;
    --strict) STRICT=1 ;;
    --rejouer) REJOUER=1 ;;
    --rapide) MODE_PYTEST=rapide ;;
    --complet) MODE_PYTEST=complet ;;
    --conteneur) PYTEST_REGIME_DEMANDE=conteneur ;;
    --natif) PYTEST_REGIME_DEMANDE=natif ;;
    --list) liste_jobs; exit 0 ;;
    -h | --help) usage; exit 0 ;;
    *) printf 'Option inconnue : %s\n\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

# Développe les alias d'étage (« lint », « test ») en noms de jobs, pour que --only lint marche.
developpe_etages() {
  local liste="$1" item sortie=""
  for item in ${liste//,/ }; do
    case "$item" in
      lint) sortie="$sortie $ETAGE_LINT" ;;
      test) sortie="$sortie $ETAGE_TEST" ;;
      *) sortie="$sortie $item" ;;
    esac
  done
  printf '%s\n' "${sortie# }"
}
JOBS_ONLY="$(developpe_etages "$JOBS_ONLY")"
JOBS_SKIP="$(developpe_etages "$JOBS_SKIP")"

# Un nom inconnu dans --only/--skip est une faute de frappe, pas un job : le dire tout de suite
# plutôt que de rendre un « tout vert » qui n'a rien joué.
for demande in $JOBS_ONLY $JOBS_SKIP; do
  case " $JOBS_CONNUS " in
    *" $demande "*) ;;
    *) printf 'Job inconnu : %s\n\nJobs disponibles : %s\n' "$demande" "$JOBS_CONNUS" >&2; exit 2 ;;
  esac
done

job_demande() {
  local job="$1"
  if [ -n "$JOBS_ONLY" ] && [[ " $JOBS_ONLY " != *" $job "* ]]; then return 1; fi
  if [ -n "$JOBS_SKIP" ] && [[ " $JOBS_SKIP " == *" $job "* ]]; then return 1; fi
  return 0
}

# --- Le Node vendoré du dépôt ---------------------------------------------------------------------
# node_bindir : le dossier du Node VENDORÉ (.tools/node/v<pin>), version épinglée par
# .node-version. Absent ⇒ 1 : le node du système est hors sujet ici (#153).
node_bindir() {
  local pin racine_node
  pin="$(tr -d ' \t\r\n' < "$RACINE/.node-version" 2>/dev/null)"
  pin="${pin#v}"
  [ -n "$pin" ] || return 1
  racine_node="$RACINE/.tools/node/v$pin"
  if [ "$WINDOWS" = 1 ]; then
    [ -x "$racine_node/node.exe" ] || return 1
    printf '%s\n' "$racine_node"
  else
    [ -x "$racine_node/bin/node" ] || return 1
    printf '%s/bin\n' "$racine_node"
  fi
}

# --- Ce que la branche apporte ---------------------------------------------------------------------
#: Le point d'où la branche est partie, posé par `base_de_la_branche` : son commit (`BASE_DIFF`,
#: vide si aucun), la branche qui le porte (`BASE_NOM`) et ce que la `main` locale a de plus
#: qu'origin/main dans l'histoire de la branche (`BASE_NON_POUSSES`).
BASE_DIFF=""
BASE_NOM="origin/main"
BASE_NON_POUSSES=0

#: `base_de_la_branche` — d'où part la branche : de `main`, locale ou distante (#1713).
#:
#: C'est le plus récent des deux points de départ. La branche d'une tâche de Maestro part de la
#: `main` locale du projet, où Maestro a commité ses pièces d'outillage sans les pousser : ces
#: commits ne sont pas le travail de la branche, mais comparée à origin/main, chaque tâche les
#: portait dans son diff. La `main` locale ne l'emporte que si elle est en AVANCE dans l'histoire
#: de la branche : un clone de développement, dont la `main` a du retard, garde origin/main.
#:
#: Sur `main` elle-même, ses commits non poussés sont ce que le push emportera : la base reste
#: origin/main. Sans origin/main (un projet sans dépôt distant), c'est la `main` locale.
base_de_la_branche() {
  local distante locale
  BASE_NOM="origin/main"
  BASE_NON_POUSSES=0
  distante="$(git -C "$RACINE" merge-base origin/main HEAD 2>/dev/null)"
  BASE_DIFF="$distante"
  [ "$(git -C "$RACINE" symbolic-ref -q HEAD 2>/dev/null)" != refs/heads/main ] || return 0
  locale="$(git -C "$RACINE" merge-base refs/heads/main HEAD 2>/dev/null)"
  [ -n "$locale" ] && [ "$locale" != "$distante" ] || return 0
  if [ -n "$distante" ]; then
    git -C "$RACINE" merge-base --is-ancestor "$distante" "$locale" 2>/dev/null || return 0
    BASE_NON_POUSSES="$(git -C "$RACINE" rev-list --count "$distante..$locale" 2>/dev/null)"
  fi
  BASE_DIFF="$locale"
  BASE_NOM="main"
}

# Les chemins (relatifs à la racine) que la branche modifie depuis son point de départ, TRAVAIL NON
# COMMITÉ COMPRIS : c'est ce qui partira au push, donc ce sur quoi le pipeline se prononcera. Sert
# au périmètre de pytest (#214) comme à celui de web-build.
#
# Les SUPPRESSIONS en font partie : un chemin rendu ici peut ne plus exister (#1252). Et un
# renommage y figure comme une suppression plus un ajout (`--no-renames`) : sans quoi `status`
# le rendait en une seule ligne « ancien -> nouveau », que personne ne sait classer, et `diff` ne
# rendait que le nouveau nom, si bien que ce qui s'adossait à l'ancien n'était plus jugé.
fichiers_modifies() {
  base_de_la_branche
  {
    [ -n "$BASE_DIFF" ] && git -C "$RACINE" diff --no-renames --name-only "$BASE_DIFF" -- 2>/dev/null
    git -C "$RACINE" status --porcelain --no-renames --untracked-files=all 2>/dev/null | cut -c4-
  } | tr -d '"' | grep -v '^[[:space:]]*$' | sort -u
}

# Ce que le diff AFFAIBLIT dans le filet (#1775) : un test retiré, un skip, un noqa, une clé de lint
# ou de typage relâchée. Dit avant le verdict et JAMAIS compté dans le verdict : le diff peut avoir
# raison, c'est une personne qui en juge (« les mécanismes disent, la décision reste humaine »).
# Un diff qui n'affaiblit rien ne fait rien afficher. La détection lit du TOML et l'arbre syntaxique
# de Python, ce que le shell ne sait pas faire sans se tromper : elle vit dans `weakenings.py`.
# Un relevé impossible se DIT — un silence passerait pour « rien d'affaibli ».
signale_affaiblissements() {
  local script="$RACINE/scripts/ci/weakenings.py" python sortie
  [ -f "$script" ] || return 0
  base_de_la_branche
  [ -n "$BASE_DIFF" ] || return 0
  python="$(venv_bin python)" || {
    printf '%sAffaiblissements du diff non relevés%s — python du venv absent (bash scripts/setup.sh).\n\n' \
      "$C_Y" "$C_0"
    return 0
  }
  if ! sortie="$("$python" "$script" --root "$RACINE" --base "$BASE_DIFF" 2>&1)"; then
    printf '%sAffaiblissements du diff non relevés%s — %s\n\n' "$C_Y" "$C_0" "$(printf '%s' "$sortie" | tail -1)"
    return 0
  fi
  [ -n "$sortie" ] || return 0
  printf '%s%s%s\n' "$C_Y" "$(printf '%s' "$sortie" | head -1)" "$C_0"
  printf '%s\n\n' "$(printf '%s\n' "$sortie" | tail -n +2)"
}

# --- Exécution d'un job ----------------------------------------------------------------------------
# Chaque job_* renvoie : 0 vert · 1 ÉCHEC dur · 2 non jouable (outil absent) · 3 hors périmètre.
# Il pose DETAIL (une ligne, affichée à côté du statut) ; sa sortie complète va dans $JOURNAL,
# affichée seulement en cas d'échec — c'est là qu'on en a besoin.
DETAIL=""
JOURNAL=""

execute() { ( cd "$RACINE" && "$@" ) >"$JOURNAL" 2>&1; }

# Dernière ligne non vide du journal, pour résumer un job en une ligne quand il n'a rien de mieux.
derniere_ligne() {
  grep -v '^[[:space:]]*$' "$JOURNAL" 2>/dev/null | tail -1 | cut -c1-100
}

# Nombre de lignes du journal correspondant au motif. `grep -c` sort en 1 quand il n'en trouve
# aucune : sans ce garde-fou, un « || echo ? » collerait un point d'interrogation derrière le 0.
compte_lignes() {
  grep -cE -- "$1" "$JOURNAL" 2>/dev/null | head -1
}

# --- Job shellcheck --------------------------------------------------------------------------------
# UN APPEL PAR FICHIER, et non un appel unique portant les 21 scripts (#285). shellcheck est
# SUPERLINÉAIRE en nombre de fichiers reçus d'un coup — mesuré sur ce dépôt, dans le même
# conteneur : 1 fichier 1 s · 6 fichiers 3 s · 11 fichiers 16 s · 21 fichiers 38 s, contre 14 s
# pour vingt-et-un appels d'un fichier. Le job passe de ~53 s à ~16 s.
#
# On agrège les deux choses qui font le verdict : les SORTIES, concaténées dans le même journal, et
# les CODES DE RETOUR — non nul dès qu'un fichier en rend un, jamais celui du dernier.
#
# ⚠ CE DÉCOUPAGE N'EST PAS NEUTRE, et c'est pourquoi le PIPELINE A ÉTÉ DÉCOUPÉ AVEC LUI
# (.github/workflows/ci.yml, même boucle). Un `# shellcheck source=…` n'est suivi que si le fichier sourcé est
# LUI AUSSI sur la ligne de commande — ou si `-x` est passé. L'appel groupé les portait tous, donc
# plus, et les vérifications qui raisonnent sur la portée des variables changent d'avis : une
# variable posée par un script et lue seulement par une fonction du fichier qu'il source ressort en
# SC2034, le couplage étant désormais déclaré sur place par un `# shellcheck disable=` commenté. Le
# sens de l'écart est toujours le même : moins de contexte, donc PLUS de remarques, jamais moins —
# un faux rouge possible, jamais un faux vert.
#
# `-x` rétablirait le lien depuis le disque, mais rend le découpage inutile : il fait ré-analyser
# `lib.sh` par chacun des huit scripts qui la sourcent, et le job repasse à 34 s (mesuré). Les deux
# côtés découpés à l'identique valent mieux qu'un filet plus strict que la CI qu'il prédit.
# La boucle telle que le `sh` du conteneur la déroulera : « <sévérité> <fichier>… » en arguments.
# Écrite en POSIX (pas de `local`, pas de tableau) — l'image n'a pas forcément bash.
BOUCLE_SHELLCHECK='severite="$1"; shift; code=0
for fichier in "$@"; do shellcheck "--severity=$severite" "$fichier" || code=1; done
exit "$code"'

conseil_shellcheck() {
  case "$WINDOWS" in
    1) printf 'winget install koalaman.shellcheck (ou docker pull %s)' "$SHELLCHECK_IMAGE" ;;
    *) printf 'brew install shellcheck / apt install shellcheck (ou docker pull %s)' "$SHELLCHECK_IMAGE" ;;
  esac
}

job_shellcheck() {
  local fichiers nb tmp fichier cible code
  fichiers="$(cd "$RACINE" && find scripts -type f -name '*.sh' | sort)"
  if [ -z "$fichiers" ]; then
    DETAIL="aucun script *.sh à analyser"
    return 0
  fi
  nb="$(printf '%s\n' "$fichiers" | wc -l | tr -d ' ')"

  # Miroir des scripts en fins de ligne LF. La CI checkout en LF ; une copie de travail Windows en
  # CRLF déclenche des SC1017 qui n'existent pas côté CI (docs/10 §8) — le filet mentirait dans
  # les deux sens. On analyse donc ce que la CI verra, pas ce que le disque contient.
  #
  # Ce miroir-ci RESTE dans le temporaire du système, contrairement aux journaux (#234) : il n'est
  # jamais montré à personne — la sortie de shellcheck désigne les fichiers du dépôt en relatif, et
  # le miroir est effacé avant même le verdict. Il n'oriente donc aucune session vers un chemin
  # hors du worktree. Le déplacer sous la racine changerait en revanche le point de montage du repli
  # docker (`-v "$tmp:/mnt"`) de la partition temporaire vers celle du dépôt : un risque de partage
  # de volume, sans rien à y gagner.
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/maestro-ci-shellcheck.XXXXXX" 2>/dev/null)" || {
    DETAIL="impossible de créer un dossier temporaire"
    return 2
  }
  while IFS= read -r fichier; do
    [ -n "$fichier" ] || continue
    cible="$tmp/$fichier"
    mkdir -p "$(dirname "$cible")"
    tr -d '\r' <"$RACINE/$fichier" >"$cible"
  done <<EOF
$fichiers
EOF

  # Les chemins restent relatifs (cd dans le miroir) : la sortie désigne les fichiers du dépôt.
  # $fichiers est volontairement non quoté — une liste d'arguments, comme dans .github/workflows/ci.yml.
  if command -v shellcheck >/dev/null 2>&1; then
    # Un sous-shell pour TOUTE la boucle, pas un par fichier : sous Windows chaque `fork` coûte
    # ~50 ms, et le job en fait déjà un par appel à shellcheck.
    (
      cd "$tmp" || exit 2
      code=0
      for fichier in $fichiers; do
        shellcheck "--severity=$SHELLCHECK_SEVERITE" "$fichier" || code=1
      done
      exit "$code"
    ) >"$JOURNAL" 2>&1
    code=$?
  elif image_docker_disponible "$SHELLCHECK_IMAGE"; then
    # Repli sans réseau : l'image de la CI, mais seulement si elle est DÉJÀ sur la machine — le
    # filet ne télécharge rien. MSYS_NO_PATHCONV empêche Git Bash de réécrire « /mnt » en chemin
    # Windows avant que docker ne le voie.
    #
    # UN SEUL CONTENEUR, la boucle est à l'intérieur (#285). Démarrer le conteneur coûte ~2 s :
    # un `docker run` par fichier rendrait au ménage ce que la boucle fait gagner (21 × 2 s = 42 s,
    # soit plus que les 38 s de l'appel unique qu'on remplace). C'est le `sh -c` de l'image qui
    # déroule la boucle — d'où un script POSIX, sans `local` ni tableau.
    MSYS_NO_PATHCONV=1 docker run --rm -v "$(chemin_natif "$tmp"):/mnt" -w /mnt \
      "$SHELLCHECK_IMAGE" sh -c "$BOUCLE_SHELLCHECK" shellcheck \
      "$SHELLCHECK_SEVERITE" $fichiers >"$JOURNAL" 2>&1
    code=$?
  else
    rm -rf "$tmp"
    DETAIL="shellcheck absent, et l'image $SHELLCHECK_IMAGE n'est pas sur la machine — $(conseil_shellcheck)"
    return 2
  fi
  rm -rf "$tmp"

  if [ "$code" -ne 0 ]; then
    # Une remarque = une ligne « SCxxxx (severité) ». Le pied de page « For more information »
    # reprend les mêmes codes sous la forme « SCxxxx -- » : la parenthèse les écarte.
    DETAIL="$nb script(s) — $(compte_lignes 'SC[0-9]+ \(') remarque(s) de sévérité $SHELLCHECK_SEVERITE+"
    return 1
  fi
  DETAIL="$nb script(s) analysé(s), rien à signaler (sévérité $SHELLCHECK_SEVERITE+)"
  return 0
}

# --- Jobs Python -----------------------------------------------------------------------------------
job_ruff() {
  local exe trouve
  exe="$(venv_bin ruff)" || {
    DETAIL="ruff absent du venv du dépôt — bash scripts/setup.sh --only venv"
    return 2
  }
  if execute "$exe" check .; then
    DETAIL="$(derniere_ligne)"
    return 0
  fi
  # ruff termine par « Found N errors » : on reprend son propre décompte plutôt que de recompter
  # des lignes, dont le format a déjà changé d'une version à l'autre.
  trouve="$(grep -oE 'Found [0-9]+ errors?' "$JOURNAL" 2>/dev/null | tail -1)"
  DETAIL="ruff : ${trouve#Found }"
  [ -n "$trouve" ] || DETAIL="ruff : erreur(s), voir le journal"
  return 1
}

# --- Périmètre de pytest (#214) --------------------------------------------------------------------
# Toutes les suites du dépôt, et celles dites d'OUTILLAGE — DÉDUITES, jamais listées à la main : une
# suite est « outillage » si elle NOMME un script du dépôt (`scripts/**/*.sh`), ce qui est le cas de
# celles qui montent un dépôt jetable pour piloter `lib.sh`, `run.sh`, `setup.sh`… Deux propriétés
# tiennent à cette dérivation : une suite d'outillage nouvelle se classe toute seule, et une suite
# qui ne nomme aucun script est APPLICATIVE par défaut — donc jouée dès que `maestro/` bouge, jamais
# sautée en silence. Ce sont aussi, mesuré, les seules lentes : ~360 tests pour 9 des 10 minutes de
# la suite, parce qu'elles attendent des processus.
suites_toutes() { (cd "$RACINE" && find tests -maxdepth 1 -name 'test_*.py' 2>/dev/null | sort); }

# Un nom est une DONNÉE, pas un motif : ses métacaractères ERE sont échappés avant usage.
echappe_ere() { printf '%s' "$1" | sed 's,[][^$.*+?(){}|\\],\\&,g'; }

# Même ancrage que `suites_nommant` ci-dessous, et pour une raison plus forte (#372) : ici le sens
# de l'erreur est le DANGEREUX. L'applicatif est le complément de cet ensemble, donc une suite
# classée « outillage » à tort en sort — et n'est plus jouée quand `maestro/**` bouge, sans que
# rien ne le dise. C'est exactement le « jamais sautée en silence » de §8.4 pris à revers.
# Aujourd'hui aucune suite n'est dans ce cas (9 avant, 9 après, vérifié sur les 62 suites) : le
# changement est un no-op, et c'est la latence qu'il retire, pas un bug qu'il corrige.
suites_outillage() {
  local motifs=() script suites=() base
  mapfile -t suites < <(suites_toutes)
  [ "${#suites[@]}" -gt 0 ] || return 0
  while IFS= read -r script; do
    [ -n "$script" ] || continue
    base="$(basename "$script")"
    motifs+=(-e "(^|[^A-Za-z0-9_])$(echappe_ere "$base")")
  done < <(cd "$RACINE" && find scripts -type f -name '*.sh' 2>/dev/null)
  [ "${#motifs[@]}" -gt 0 ] || return 0
  (cd "$RACINE" && grep -lE "${motifs[@]}" "${suites[@]}" 2>/dev/null | sort)
}

# Les suites qui citent <chaîne> — le nom du fichier modifié. Ces tests-là invoquent le script ou
# lisent le fichier par son chemin : le nommer est le lien le plus direct qu'on puisse observer
# sans exécuter quoi que ce soit.
#: `suites_nommant <nom> [ancre]` — les suites qui citent ce nom.
#:
#: Le second argument choisit la RIGUEUR, et les deux essais de `classe_par_nom` n'en veulent pas
#: la même (#372) :
#:
#:   - un NOM DE FICHIER se cherche ancré à gauche sur un non-mot. Sans ancrage, `lib.sh` matche
#:     le `hashlib.sha256` de tests/test_setup.py — et tirait donc cette suite entière dans le
#:     périmètre de TOUT diff touchant scripts/gitlab/lib.sh, c'est-à-dire le diff le plus courant
#:     du dépôt. Vérifié exhaustivement avant d'ancrer, sur les 462 noms du dépôt croisés avec les
#:     mots des 62 suites : `hashlib.sh` est le seul faux positif, et l'ancrage ne fait perdre
#:     AUCUNE correspondance réelle (les tests citent leurs scripts en « scripts/gitlab/lib.sh »
#:     ou « lib.sh », toujours précédés d'un `/`, d'un guillemet ou d'un blanc).
#:
#:   - un CHEMIN DE DOSSIER se cherche sans ancrage, et l'ancrage n'y changerait rien. #372
#:     l'avait laissé souple pour une raison qui a cessé d'exister entre-temps : le repli
#:     cherchait alors le nom NU du dossier, et l'ancrer aurait fait perdre des suites sur des
#:     noms courts et fréquents (`api`, `app`, `brief`, `gitlab` en perdaient chacun une à
#:     quatre). #375 a remplacé ce nom nu par le chemin AVEC son séparateur — `scripts/gitlab/`
#:     et non `gitlab` —, et un chemin est toujours cité précédé d'un `/`, d'un guillemet ou
#:     d'un blanc. Re-mesuré sur le dépôt du jour, 82 dossiers imbriqués croisés avec les
#:     62 suites : **0 écart** entre les deux formes. Le `-F` reste donc par économie et non
#:     par nécessité, et la souplesse d'hier n'est plus un argument à invoquer ici.
suites_nommant() {
  local suites=() motif
  mapfile -t suites < <(suites_toutes)
  [ "${#suites[@]}" -gt 0 ] || return 0
  if [ "${2:-}" = ancre ]; then
    motif="$(echappe_ere "$1")"
    (cd "$RACINE" && grep -lE -- "(^|[^A-Za-z0-9_])$motif" "${suites[@]}" 2>/dev/null | sort)
  else
    (cd "$RACINE" && grep -lF -- "$1" "${suites[@]}" 2>/dev/null | sort)
  fi
}

#: `module_de <chemin sous maestro/>` — son nom dotté : `maestro/a/b.py` → `maestro.a.b`. Un
#: `__init__.py` rend le nom de son paquet, et un `__main__.py` aussi : `python -m maestro.a` est
#: la seule façon de le nommer, et c'est lui qu'elle exécute.
module_de() {
  local module="${1%.py}"
  module="${module%/__init__}"
  module="${module%/__main__}"
  printf '%s' "${module//\//.}"
}

#: `suites_nommant_module <chemin sous maestro/>` — les suites qui nomment ce module (#1242).
#:
#: Nommer un module, c'est l'écrire sous l'une des formes par lesquelles un test l'atteint :
#:
#:   - son nom dotté, `maestro.a.b` — un import, un `patch("maestro.a.b.f")`, un `-m maestro.a.b`.
#:     Ancré des deux côtés : `maestro.a.b` ne matche ni `maestro.a.bc` ni `x.maestro.a.b`. Un
#:     sous-module le PROLONGE (`maestro.a.b.c`) et le nomme donc : l'importer exécute le paquet,
#:     et c'est ainsi qu'un `__init__.py` se trouve nommé ;
#:   - son chemin de fichier, `maestro/a/b.py`, ou en segments pathlib `"maestro" / "a" / "b.py"`
#:     — la forme des suites qui relisent une source ;
#:   - `from maestro.a import b`, sur une ligne ou dans une liste entre parenthèses étalée sur
#:     plusieurs (d'où le second `grep -z`, qui lit le fichier d'un bloc) : la seule forme qui ne
#:     porte le module que par son dernier nom.
#:
#: Le lien est textuel, comme partout dans ce filet : il ne voit pas qu'un module de télémétrie
#: touché casse le moteur dont le test ne le nomme pas. C'est la contrepartie assumée par #1242,
#: et le pipeline de la PR, qui rejoue tout, la rattrape — voir `classe_module`.
suites_nommant_module() {
  local chemin="$1" module paquet feuille segments suites=() motifs=() liste=""
  mapfile -t suites < <(suites_toutes)
  [ "${#suites[@]}" -gt 0 ] || return 0
  module="$(module_de "$chemin")"
  segments="$(echappe_ere "$chemin" | sed "s,/,[\"'][[:space:]]*/[[:space:]]*[\"'],g")"
  motifs=(
    -e "(^|[^A-Za-z0-9_.])$(echappe_ere "$module")([^A-Za-z0-9_]|$)"
    -e "(^|[^A-Za-z0-9_])$(echappe_ere "$chemin")"
    -e "[\"']${segments}[\"']"
  )
  if [[ "$module" == *.* ]]; then
    paquet="$(echappe_ere "${module%.*}")"
    feuille="${module##*.}"
    motifs+=(-e "from[[:space:]]+${paquet}[[:space:]]+import[[:space:]](.*[^A-Za-z0-9_])?${feuille}([^A-Za-z0-9_]|$)")
    liste="from[[:space:]]+${paquet}[[:space:]]+import[[:space:]]*\\([^)]*[^A-Za-z0-9_]${feuille}[^A-Za-z0-9_]"
  fi
  (
    cd "$RACINE" || exit 0
    grep -lE "${motifs[@]}" "${suites[@]}" 2>/dev/null
    [ -z "$liste" ] || grep -lzE -- "$liste" "${suites[@]}" 2>/dev/null
  ) | sort -u
}

#: L'expression par laquelle une suite atteint la racine du dépôt : son propre fichier, remonté de
#: `tests/` (#1689).
RACINE_PAR_FICHIER='Path\(__file__\)(\.resolve\(\))?\.(parents\[1\]|parent\.parent)'

#: `noms_de_racine` — les noms que `tests/` lie à la racine du dépôt (#1689).
#:
#: Ils se lisent à leur DÉFINITION, où qu'elle vive sous `tests/` : une suite qui importe `RACINE`
#: de `tests/harnais_forge.py` l'emploie sous le nom que le harnais lui a donné. Au 2026-11-17 :
#: `RACINE`, `RACINE_DEPOT`, `ROOT` et `_RACINE`.
noms_de_racine() {
  (cd "$RACINE" && grep -ohE "^[A-Za-z_][A-Za-z0-9_]*([[:space:]]*:[[:space:]]*[A-Za-z_][][A-Za-z0-9_.]*)?[[:space:]]*=[[:space:]]*${RACINE_PAR_FICHIER}[[:space:]]*(#.*)?\$" tests/*.py 2>/dev/null) |
    sed -E 's/^([A-Za-z_][A-Za-z0-9_]*).*/\1/' | sort -u
}

#: `lectures_du_depot` — ce que les suites lisent dans le dépôt, en TSV « <suite><TAB><chemin> »
#: (#1689).
#:
#: Une suite LIT un chemin quand elle l'écrit depuis la racine du dépôt, en segments pathlib
#: (`RACINE / "docs" / "10-workflow-git.md"`) ou d'un tenant (`RACINE / "docs/10-workflow-git.md"`).
#: Le chemin lu est la partie littérale de la jointure : `RACINE / "docs"` lit le dossier, et
#: `RACINE / "apps" / "web" / nom` lit sous `apps/web/`.
#:
#: Citer un nom ne suffit pas, et c'est ce qui sépare cette règle de celle du nom. Mesuré au
#: 2026-11-17 sur `CLAUDE.md` : 28 suites le citent, et 10 l'écrivent depuis la racine. Ce sont
#: elles qui le gardent ; les autres le nomment en passant ou écrivent le `CLAUDE.md` d'un projet
#: jetable. La limite assumée : une suite qui joint la racine à un nom pris dans une liste
#: (`RACINE / nom`) n'est pas vue. `test_migration` lit ainsi `CLAUDE.md` et `README.md`, et le
#: pipeline de la PR, qui rejoue tout, la rattrape.
lectures_du_depot() {
  local noms racine suites=()
  mapfile -t suites < <(suites_toutes)
  [ "${#suites[@]}" -gt 0 ] || return 0
  noms="$(noms_de_racine | paste -sd'|' -)"
  racine="$RACINE_PAR_FICHIER${noms:+|$noms}"
  (cd "$RACINE" && grep -oHE "(^|[^A-Za-z0-9_.])($racine)([[:space:]]*/[[:space:]]*[\"'][^\"']+[\"'])+" "${suites[@]}" 2>/dev/null) |
    sed -E "s#^([^:]+):[^/]*/[[:space:]]*[\"']#\\1\\t#; s#[\"'][[:space:]]*/[[:space:]]*[\"']#/#g; s#[\"']\$##" |
    sort -u
}

#: Ce que `lectures_du_depot` a rendu, calculé une fois par périmètre : un diff de vingt documents
#: n'a pas à relire vingt fois les suites.
LECTURES=""
LECTURES_LUES=0

#: `suites_lisant <chemin>` — les suites qui lisent ce chemin ou un dossier qui le contient, en TSV
#: « <suite><TAB><chemin lu> » (#1689).
suites_lisant() {
  if [ "$LECTURES_LUES" = 0 ]; then
    LECTURES="$(lectures_du_depot)"
    LECTURES_LUES=1
  fi
  printf '%s\n' "$LECTURES" |
    awk -F'\t' -v f="$1" 'NF == 2 && ($2 == f || index(f, $2 "/") == 1)'
}

#: `glob_vers_ere <motif>` — l'expression régulière d'un motif `glob` de Python : `*` et `?` ne
#: franchissent pas un `/`, `**` le franchit.
glob_vers_ere() {
  printf '%s' "$1" | sed -e 's,[][^$.+(){}|\\],\\&,g' \
    -e 's,\*\*/,<DS>,g' -e 's,\*\*,<D>,g' -e 's,\*,[^/]*,g' -e 's,?,[^/],g' \
    -e 's,<DS>,(.*/)?,g' -e 's,<D>,.*,g'
}

#: `modules_declarant <chemin>` — les modules de `maestro/` qui déclarent ce chemin, en TSV
#: « <module><TAB><motif> » (#1689).
#:
#: Un module déclare un chemin quand il l'écrit en littéral, ou un motif `glob` qui le désigne :
#: `maestro/controltower/documentation.py` lit `docs/*.md` et `apps/web/README.md`. Seul compte un
#: littéral qui porte son dossier. Un nom nu, `"CLAUDE.md"` ou `"README.md"`, désigne le fichier du
#: projet sur lequel le module travaille, et jamais celui du dépôt. Au 2026-11-17, 8 modules en
#: écrivent ainsi : l'outillage des projets, la purge, les reprises.
modules_declarant() {
  local chemin="$1" ligne module motif
  case "$chemin" in */*) ;; *) return 0 ;; esac
  (cd "$RACINE" && grep -rHoE --include='*.py' -- "[\"']$(echappe_ere "${chemin%%/*}")/[^\"'[:space:]]*[\"']" maestro 2>/dev/null) |
    while IFS= read -r ligne; do
      module="${ligne%%:*}"
      motif="${ligne#*:}"
      motif="${motif:1:${#motif}-2}"
      printf '%s\n' "$chemin" | grep -qE -- "^$(glob_vers_ere "$motif")\$" &&
        printf '%s\t%s\n' "$module" "$motif"
    done | sort -u
}

# La règle de la LECTURE, appliquée à un fichier que pytest n'exécute pas : la prose de la racine,
# `docs/**` et `apps/web/**` (#1689). Pose ses résultats dans CHOISIES / RAISONS_CHOIX, comme
# `classe_par_nom`.
#
# Deux lectures, cumulées : les suites qui lisent le fichier (`suites_lisant`), et celles qui
# nomment un module qui le déclare (`modules_declarant`). Elles gardent des choses différentes.
# `docs/10-workflow-git.md` est lu par 12 suites qui en relisent des passages. Il est aussi déclaré
# par le module dont `test_documentation` exige que chaque document dise son public (#1321).
# S'arrêter à la première lecture laisserait la seconde au pipeline.
#
# Personne ne lit le fichier : il reste sans effet sur pytest, et c'est la raison qui le dit. On
# ne s'élargit pas ici : la règle d'or vaut pour un fichier qu'on ne sait pas classer, et celui-ci
# l'est. Rend 1 quand personne ne le lit ; sans raison, il laisse à l'appelant la suite à donner
# (`classe_par_nom`, pour un fichier dont le nom nu en désigne d'autres, #1713).
classe_par_lecture() { # <chemin> [raison quand personne ne le lit]
  local chemin="$1" lus suite lu module motif nommant lu_par=0
  lus="$(suites_lisant "$chemin")"
  while IFS=$'\t' read -r suite lu; do
    [ -n "$suite" ] || continue
    CHOISIES="$CHOISIES$suite"$'\n'
    if [ "$lu" = "$chemin" ]; then
      ajoute_raison RAISONS_CHOIX "$lu"
    else
      ajoute_raison RAISONS_CHOIX "$lu/"
    fi
    lu_par=1
  done <<<"$lus"
  while IFS=$'\t' read -r module motif; do
    [ -n "$module" ] || continue
    nommant="$(suites_nommant_module "$module")"
    [ -n "$nommant" ] || continue
    CHOISIES="$CHOISIES$nommant"$'\n'
    ajoute_raison RAISONS_CHOIX "$motif lu par $(module_de "$module")"
    lu_par=1
  done < <(modules_declarant "$chemin")
  [ "$lu_par" = 0 ] || return 0
  [ -z "${2:-}" ] || ajoute_raison RAISONS_SANS "$2"
  return 1
}

#: Les fichiers du dépôt, suivis ou neufs, relevés une fois par périmètre : un diff de vingt
#: fichiers n'a pas à relister vingt fois le dépôt.
FICHIERS_DU_DEPOT=""
FICHIERS_RELEVES=0

#: `porte_un_homonyme <chemin>` — vrai quand un AUTRE fichier du dépôt porte le même nom nu (#1713).
porte_un_homonyme() {
  if [ "$FICHIERS_RELEVES" = 0 ]; then
    FICHIERS_DU_DEPOT="$(git -C "$RACINE" -c core.quotePath=false ls-files --cached --others \
      --exclude-standard 2>/dev/null)"
    FICHIERS_RELEVES=1
  fi
  # Sans `exit` anticipé : awk refermerait le tube avant que `printf` ait tout écrit, et
  # `pipefail` rendrait l'échec de l'écriture au lieu du verdict.
  printf '%s\n' "$FICHIERS_DU_DEPOT" | awk -v f="$1" '
    BEGIN { b = f; sub(/.*\//, "", b) }
    { n = $0; sub(/.*\//, "", n) }
    n == b && $0 != f { trouve = 1 }
    END { exit !trouve }'
}

#: Résultat de `calcule_perimetre` : les suites à jouer (vide = aucune), pourquoi, et deux drapeaux.
PERIMETRE_SUITES=""
PERIMETRE_MOTIF=""
PERIMETRE_TOUT=0
PERIMETRE_OUTILLAGE=0
#: Les raisons du périmètre, par famille : ce qui a tout élargi, ce qui a sélectionné des suites,
#: ce qui n'a aucun effet sur pytest. Séparées, parce qu'on n'affiche que la famille qui explique
#: le verdict rendu. `CHOISIES` accumule les suites retenues.
RAISONS_TOUT=""
RAISONS_CHOIX=""
RAISONS_SANS=""
CHOISIES=""
#: Posé par le job pytest quand il n'a joué QU'UNE PARTIE de la suite — c'est ce que le verdict
#: final doit dire, sous peine de laisser croire à un vert qui vaut celui du pipeline.
PERIMETRE_REDUIT=0
#: Le job pytest a-t-il été joué ? Un étage lint rouge, un `--skip pytest` ou un venv incomplet
#: l'écartent : la mise en garde sur le périmètre n'aurait alors rien à qualifier.
PYTEST_JOUE=0
#: Posé par la sonde quand pytest-xdist manque : le job tourne quand même, en série, et le dit.
XDIST_ABSENT=0
#: Dérive des dépendances (#216), en TSV « <étape><TAB><raison> » — voir `derive_dependances`.
DERIVE_LIGNES=""

# Déduit du diff les suites à jouer. Règle d'or : on n'élargit jamais en silence, mais on ne
# rétrécit jamais sur une supposition — tout fichier dont personne ne parle ramène la suite entière.
# Une raison, sans doublon, dans <variable> — le séparateur « | » est rendu en « , » à l'affichage.
# Sans dédoublonnage, un diff de dix fichiers de prose répétait dix fois la même explication et
# noyait la seule ligne que l'on lit vraiment.
ajoute_raison() { # <nom-de-variable> <raison>
  local courant="${!1}"
  case "|$courant|" in
    *"|$2|"*) return 0 ;;
  esac
  printf -v "$1" '%s' "$courant|$2"
}

rend_raisons() { printf '%s' "${1#|}" | tr '|' '
' | paste -sd, - | sed 's/,/, /g'; }

# La règle du NOM, appliquée à un fichier : les suites qui le citent, ou la suite entière si
# personne ne le cite. Pose ses résultats dans CHOISIES / PERIMETRE_TOUT (variables de l'appelant).
#
# Le second argument, optionnel, remplace l'ÉLARGISSEMENT final par une abstention motivée : voir
# le commentaire à l'endroit où il agit, plus bas.
classe_par_nom() { # <chemin> [raison de ne pas élargir]
  local base dossier nommant designe="$1"
  base="$(basename "$1")"
  dossier="$(dirname "$1")"
  # Un nom nu que d'AUTRES fichiers du dépôt portent ne désigne aucun d'eux (#1713) : `SKILL.md`
  # est cité par les suites qui lisent les skills de `.claude/skills/`. Il rattachait à elles les
  # `.agents/skills/<nom>/SKILL.md` que l'outillage pose dans un projet, que personne ne lit, et
  # c'est ainsi que `test_orchestrate` entrait au périmètre d'une tâche d'un seul module. Un tel
  # fichier se classe par ce qui le LIT, la règle de #1689 ; personne ne le lit, la prose reste
  # sans effet, comme celle de la racine, et le reste passe au repli du dossier puis à
  # l'élargissement. Le nom nu d'un fichier de la racine est son chemin : il le désigne toujours.
  if [ "$dossier" != . ] && porte_un_homonyme "$1"; then
    classe_par_lecture "$1" && return 0
    case "$1" in
      *.md)
        ajoute_raison RAISONS_SANS "un $base qu'aucune suite ne lit"
        return 0
        ;;
    esac
  else
    designe="$base"
    nommant="$(suites_nommant "$base" ancre)"
    if [ -n "$nommant" ]; then
      CHOISIES="$CHOISIES$nommant"$'
'
      ajoute_raison RAISONS_CHOIX "$base"
      return 0
    fi
  fi
  # Second essai, par le DOSSIER : une suite qui relit tout un répertoire le désigne par son
  # CHEMIN, jamais par celui de ses fichiers — `test_collaboration` parcourt
  # `.claude/commands/*.md` (#196) sans citer aucun prompt en particulier. Repli seulement :
  # quand le nom du fichier a répondu, il est plus précis.
  #
  # Le chemin AVEC son séparateur, et jamais le nom nu du dossier (#375) : cherché en sous-chaîne,
  # un nom court et courant en français matche la prose de n'importe quelle suite. Mesuré sur main
  # au 2026-08-18 — `migration` → 10 suites dont aucune ne teste `scripts/migration/`, `github` →
  # `test_cycle_de_vie`, et `ci` → 59 suites sur 61, « ci » étant une sous-chaîne d'« ici », de
  # « précis », de « spécifique »… Le repli REMPLAÇANT l'élargissement, ces suites tirées au sort
  # ne coûtaient pas du temps (elles sont rapides) mais un FAUX VERT annoncé avec un motif
  # crédible : « périmètre : 10 suite(s) (migration/) » sur un script que rien ne teste.
  #
  # Un dossier de PREMIER niveau est écarté pour la même raison : `scripts/` est une sous-chaîne
  # de tout `scripts/gitlab/lib.sh` cité quelque part (10 suites mesurées), il ne désigne aucun
  # répertoire en particulier. Rien de crédible ⇒ on s'abstient, donc on élargit — le sens de
  # dérive du filet, jamais l'inverse.
  nommant=""
  case "$dossier" in
    */*) nommant="$(suites_nommant "$dossier/")" ;;
  esac
  if [ -n "$nommant" ]; then
    CHOISIES="$CHOISIES$nommant"$'
'
    ajoute_raison RAISONS_CHOIX "$dossier/"
    return 0
  fi
  # Personne ne nomme ce fichier. Par défaut on ÉLARGIT : c'est la règle d'or, et le sens de
  # dérive du filet. Le second argument est la seule dérogation, réservée aux chemins dont un
  # AUTRE job répond — `apps/desktop/**` a le sien depuis #948. Elle ne rétrécit donc pas sur une
  # supposition mais sur une couverture nommée, et elle se dit dans le motif du verdict.
  if [ -n "${2:-}" ]; then
    ajoute_raison RAISONS_SANS "$2"
    return 0
  fi
  PERIMETRE_TOUT=1
  ajoute_raison RAISONS_TOUT "aucune suite ne nomme $designe"
}

# La règle du nom, appliquée à un fichier de `maestro/` (#1242). Pose ses résultats dans
# CHOISIES / RAISONS_CHOIX, comme `classe_par_nom`.
#
# Un MODULE vaut les suites qui le nomment (`suites_nommant_module`). Une DONNÉE — un playbook en
# Markdown — vaut celles qui la citent, et à défaut celles qui nomment les modules qui la LISENT :
# `playbook.md` n'est cité par aucune suite, mais `maestro/orchestrator/prompt.py` le charge par
# son nom, et ce sont les suites de ce module qui verront la donnée changer.
#
# Personne ne répond : les suites APPLICATIVES, c'est-à-dire l'ancienne règle — un élargissement,
# jamais une abstention. Pas la suite entière : les suites d'outillage pilotent des scripts, et un
# module que personne ne nomme n'en devient pas un script ; c'est ce qui garde le verdict en
# « Périmètre réduit ».
#
# Ce que ce tri a RENVERSÉ (docs/10 §8.4) : jusqu'à #1242, `maestro/**` jouait toutes les suites
# applicatives, « jamais affinées à l'intérieur », parce que le couplage entre modules est réel et
# invisible d'une recherche textuelle. Il l'est toujours — mesuré sur les 195 modules, le graphe
# d'imports TRANSITIF de chaque suite atteint 115 suites par module en moyenne, soit plus que les
# 105 applicatives : il ne réduirait rien. Mais ce couplage se paye désormais dans le pipeline de la
# PR, qui rejoue tout (#165) et ne rougit que 7,7 % du temps, au lieu de peser 265 s à chaque filet.
# La règle du nom ramène un diff de `maestro/**` de 105 suites à 44 en moyenne — mesuré sur les 76
# derniers commits de `main` qui en touchent, dont 9 élargis faute de suite qui nomme le module.
classe_module() { # <chemin> <suites applicatives>
  local chemin="$1" base nommant="" lecteurs="" lecteur raison
  base="$(basename "$chemin")"
  raison="$(module_de "$chemin")"
  case "$chemin" in
    *.py) nommant="$(suites_nommant_module "$chemin")" ;;
    *)
      raison="$base"
      nommant="$(suites_nommant "$base" ancre)"
      if [ -z "$nommant" ]; then
        while IFS= read -r lecteur; do
          [ -n "$lecteur" ] || continue
          nommant="$nommant$(suites_nommant_module "$lecteur")"$'\n'
          lecteurs="${lecteurs:+$lecteurs + }$(module_de "$lecteur")"
        done < <(cd "$RACINE" && grep -rlE --include='*.py' -- \
          "(^|[^A-Za-z0-9_])$(echappe_ere "$base")" maestro 2>/dev/null | sort)
        [ -z "$lecteurs" ] || raison="$base lu par $lecteurs"
      fi
      ;;
  esac
  if [ -n "$(printf '%s' "$nommant" | tr -d '[:space:]')" ]; then
    CHOISIES="$CHOISIES$nommant"$'\n'
    ajoute_raison RAISONS_CHOIX "$raison"
    return 0
  fi
  CHOISIES="$CHOISIES$2"$'\n'
  ajoute_raison RAISONS_CHOIX "aucune suite ne nomme $raison : suites applicatives"
}

# Une suite que la branche SUPPRIME (#1252). Passée à pytest, elle le faisait sortir en code 4
# (« file or directory not found ») : un rouge qui ne dit rien du code. Elle ne se joue donc pas,
# mais sa suppression n'est pas muette. Pose ses résultats dans CHOISIES / PERIMETRE_TOUT, comme
# `classe_par_nom`.
#
# Ce qui peut casser avec elle, ce sont les suites qui s'y adossent : elles l'importent
# (`tests.test_x`) ou la citent (`tests/test_x.py`, un inventaire), c'est-à-dire qu'elles NOMMENT
# sa racine. Ancrée des deux côtés : `test_x_bis` n'est pas `test_x`, et une suite tirée au sort
# sur une sous-chaîne remplacerait l'élargissement par un faux vert motivé (#375).
#
# Personne ne la nomme : on ne sait pas ce qui s'adossait à elle (un balayage de `tests/`, un
# inventaire tenu hors des suites), donc la suite entière, le sens de dérive du filet. Mesuré au
# 2026-09-23 : 70 suites sur 144 sont nommées par une autre. Supprimer l'une des 74 autres coûte la
# suite entière, pour un geste rare.
classe_suite_supprimee() { # <chemin>
  local base motif nommant="" suites=()
  base="$(basename "$1")"
  motif="(^|[^A-Za-z0-9_])$(echappe_ere "${base%.py}")([^A-Za-z0-9_]|$)"
  mapfile -t suites < <(suites_toutes)
  if [ "${#suites[@]}" -gt 0 ]; then
    nommant="$(cd "$RACINE" && grep -lE -- "$motif" "${suites[@]}" 2>/dev/null | sort)"
  fi
  if [ -n "$nommant" ]; then
    CHOISIES="$CHOISIES$nommant"$'\n'
    ajoute_raison RAISONS_CHOIX "$base supprimée"
    return 0
  fi
  PERIMETRE_TOUT=1
  ajoute_raison RAISONS_TOUT "$base supprimée, qu'aucune suite ne nomme"
}

calcule_perimetre() {
  PERIMETRE_SUITES=""
  PERIMETRE_MOTIF=""
  PERIMETRE_TOUT=0
  PERIMETRE_OUTILLAGE=0
  RAISONS_TOUT=""
  RAISONS_CHOIX=""
  RAISONS_SANS=""
  CHOISIES=""
  LECTURES=""
  LECTURES_LUES=0
  FICHIERS_DU_DEPOT=""
  FICHIERS_RELEVES=0

  local modifies outillage applicatives fichier
  modifies="$(fichiers_modifies)"
  if [ -z "$modifies" ]; then
    PERIMETRE_MOTIF="rien de modifié par rapport à $BASE_NOM"
    return 0
  fi

  outillage="$(suites_outillage)"
  applicatives="$(comm -23 <(suites_toutes) <(printf '%s
' "$outillage" | grep -v '^$' || true))"

  while IFS= read -r fichier; do
    [ -n "$fichier" ] || continue
    case "$fichier" in
      # Le conftest et les dépendances valent pour toute la suite ; leur périmètre, c'est tout.
      tests/conftest.py | pyproject.toml | .node-version | tests/*/*)
        PERIMETRE_TOUT=1
        ajoute_raison RAISONS_TOUT "$fichier (transverse)"
        ;;
      tests/test_*.py)
        if [ -f "$RACINE/$fichier" ]; then
          CHOISIES="$CHOISIES$fichier"$'
'
          ajoute_raison RAISONS_CHOIX "suite modifiée"
        else
          classe_suite_supprimee "$fichier"
        fi
        ;;
      tests/*)
        PERIMETRE_TOUT=1
        ajoute_raison RAISONS_TOUT "$fichier (transverse)"
        ;;
      # Les suites qui nomment le module, et les applicatives quand personne ne le nomme (#1242,
      # le renversement et sa mesure sont à `classe_module`).
      maestro/*)
        classe_module "$fichier" "$applicatives"
        ;;
      # Prose et front : pytest ne les exécute pas, mais des suites les LISENT (#1689). Celles-là
      # se jouent ; personne ne les lit, ils restent sans effet (web-build couvre apps/web).
      docs/*)
        classe_par_lecture "$fichier" "docs/ qu'aucune suite ne lit"
        ;;
      apps/web/*)
        classe_par_lecture "$fichier" "apps/web/ qu'aucune suite ne lit (web-build couvre le front)"
        ;;
      # La COQUE DE BUREAU (#948). Ni l'un ni l'autre des deux voisins ci-dessus, et c'est tout
      # l'objet de ce cas : elle a un job CI à elle (`desktop`, qui vérifie son paquet et la
      # syntaxe de ses sources) ET des suites pytest qui la lisent (sûreté, cycle de vie des
      # processus — #929). Il faut donc les DEUX moitiés :
      #
      #   · la ranger avec `apps/web/` la rendrait silencieusement sautée le jour où ces suites
      #     existent — un filet vert qui n'a pas joué ce qui garde la coque ;
      #   · la laisser au cas général `*/*` la fait tomber dans « chemin non classé », donc dans
      #     la SUITE ENTIÈRE à chaque diff (constat du 2026-09-14 : aucune suite ne nommait
      #     `apps/desktop/` ni `main.js`) — le filet a raison, pour la mauvaise raison, et il
      #     coûte 1 min 51 au lieu de quelques secondes.
      #
      # La règle du nom répond juste aux deux : elle joue les suites qui la nomment quand il y en
      # a, et s'abstient sinon — sans élargir, parce que le job `desktop` couvre ce qu'aucune
      # suite ne regarde.
      apps/desktop/*)
        classe_par_nom "$fichier" "apps/desktop/ (couverte par le job desktop)"
        ;;
      # Les chemins IMBRIQUÉS passent par la règle du nom, y compris les .md :
      # `.claude/commands/*.md` est lu par test_collaboration (#196). La prose de la RACINE
      # (README, CLAUDE.md…) passe par celle de la lecture (#1689) — d'où l'ordre de ces deux motifs.
      */*)
        classe_par_nom "$fichier"
        ;;
      *.md)
        classe_par_lecture "$fichier" "prose de la racine qu'aucune suite ne lit"
        ;;
      *)
        classe_par_nom "$fichier"
        ;;
    esac
  done <<EOF
$modifies
EOF

  if [ "$PERIMETRE_TOUT" = 1 ]; then
    # Quand le périmètre s'élargit à tout, seule la CAUSE de l'élargissement éclaire : citer au
    # passage les fichiers de prose du même diff noierait la seule ligne qu'on lit vraiment.
    PERIMETRE_MOTIF="$(rend_raisons "$RAISONS_TOUT")"
    PERIMETRE_SUITES="$(suites_toutes)"
    PERIMETRE_OUTILLAGE=1
    return 0
  fi
  PERIMETRE_SUITES="$(printf '%s
' "$CHOISIES" | grep -v '^$' | sort -u || true)"
  if [ -n "$PERIMETRE_SUITES" ]; then
    PERIMETRE_MOTIF="$(rend_raisons "$RAISONS_CHOIX")"
  else
    PERIMETRE_MOTIF="$(rend_raisons "$RAISONS_SANS")"
  fi
  # Le parallélisme ne paye que sur les suites d'outillage : ~5,5 s de démarrage des workers, à
  # comparer aux 1,5 s de tests/test_engine.py en série. Elles seules valent qu'on les paye.
  if [ -n "$outillage" ] && [ -n "$PERIMETRE_SUITES" ] &&
    printf '%s
' "$PERIMETRE_SUITES" | grep -qxF -f <(printf '%s
' "$outillage"); then
    PERIMETRE_OUTILLAGE=1
  fi
}

# `-n <n>` sur un venv sans pytest-xdist sort en erreur d'arguments : un ROUGE qui ne parle
# pas du code. Le venv d'un clone antérieur à #214 est dans ce cas tant que
# `setup.sh --only venv` n'a pas rejoué `pip install -e ".[dev]"`. Comme pour tout ce qui
# manque ici : on ne l'installe pas dans le dos, on s'en passe et on le dit — le remède est
# porté par le bloc « Dépendances en retard » du résumé, qui couvre tous les cas (#216).
xdist_disponible() { # <python>
  # La SONDE vit dans `pytest-regime.sh` (#405), sans effet de bord ; ce qu'on en fait est propre à
  # chaque appelant — ici un drapeau que le résumé ira lire, dans le lanceur un simple repli.
  xdist_installe "$1" && return 0
  XDIST_ABSENT=1
  return 1
}

# Dérive des dépendances (#216) — la question que `pytest-xdist absent` posait pour un seul paquet :
# ce clone a-t-il pris ce que le dépôt a ajouté depuis sa mise en route ? La réponse est demandée à
# `setup.sh --derive`, qui la détient déjà (pyproject.toml, package-lock.json, .node-version) et ne
# fait pour ça ni réseau ni écriture. Le filet, lui, SIGNALE : installer dans le dos de qui lance un
# contrôle, c'est changer l'environnement dont il attend un verdict (docs/10 §8.4).
derive_dependances() {
  local setup="$RACINE/scripts/setup.sh" lignes code
  [ -f "$setup" ] || return 0
  lignes="$(bash "$setup" --derive 2>/dev/null)"
  code=$?
  # 3 = dérive ; 0 = à jour ; autre = sonde indisponible — dans les deux derniers cas, rien à dire.
  [ "$code" -eq 3 ] && DERIVE_LIGNES="$lignes"
  return 0
}

# `-n` est-il jouable ? Dans le conteneur, oui par construction : pytest-xdist vient des `[dev]` de
# pyproject.toml, que l'image installe. La question ne se pose que pour le venv d'un poste.
xdist_utilisable() { # <python|"">
  [ "$PYTEST_REGIME" = conteneur ] && return 0
  xdist_disponible "$1"
}

job_pytest() {
  local exe="" couverture tests args=() suite nb=0 workers code

  # Le PÉRIMÈTRE d'abord, le régime ensuite (#988). Choisir le régime peut démarrer Docker Desktop —
  # jusqu'à 180 s —, et le faire avant de savoir si une suite est concernée payait ce démarrage sur
  # un diff de prose ou de front, pour conclure aussitôt « aucune suite concernée ». Le périmètre ne
  # lit que le diff : il ne dépend d'aucun régime, et c'est ce qui permet de le calculer avant.
  if [ "$MODE_PYTEST" != complet ]; then
    calcule_perimetre
    if [ "$PERIMETRE_TOUT" != 1 ] && [ -z "$PERIMETRE_SUITES" ]; then
      # Rien de testable n'a bougé (prose, front). Ni vert ni rouge : hors périmètre, comme
      # web-build quand apps/web n'a pas changé.
      DETAIL="aucune suite concernée — $PERIMETRE_MOTIF"
      PERIMETRE_REDUIT=1
      PYTEST_JOUE=1
      return 3
    fi
  fi

  choisit_regime_pytest || return 2

  # Les contrôles du venv (pytest installé, `import maestro` résolu ICI) vivent dans
  # `pytest-regime.sh` depuis #405 : le lanceur d'itération les doit au même titre que ce filet, et
  # un garde-fou recopié est un garde-fou qui finit par ne plus garder la même chose des deux côtés.
  if [ "$PYTEST_REGIME" = natif ]; then
    verifie_venv_natif || return 2
    exe="$PYTEST_PYTHON"
  fi
  # Un seul calcul pour les trois branches qui suivent — il fork (`nproc`), autant ne le faire
  # qu'une fois.
  workers="$(workers_pytest)"
  if [ "$MODE_PYTEST" = complet ]; then
    # Ce que joue la CI, au drapeau de parallélisme près : suite entière, couverture, seuil.
    args=(--cov=maestro "--cov-fail-under=$COUVERTURE_MIN")
    xdist_utilisable "$exe" && args=(-n "$workers" "${args[@]}")
    PERIMETRE_MOTIF="--complet"
  else
    # Le périmètre est déjà calculé, et un périmètre vide est déjà sorti — voir plus haut.
    if [ "$PERIMETRE_TOUT" = 1 ]; then
      # Le périmètre couvre tout : autant le dire ainsi et laisser pytest collecter lui-même.
      xdist_utilisable "$exe" && args=(-n "$workers")
    else
      if [ "$PERIMETRE_OUTILLAGE" = 1 ] && xdist_utilisable "$exe"; then args=(-n "$workers"); fi
      while IFS= read -r suite; do
        [ -n "$suite" ] || continue
        args+=("$suite")
        nb=$((nb + 1))
      done <<EOF
$PERIMETRE_SUITES
EOF
      PERIMETRE_REDUIT=1
    fi
  fi
  PYTEST_JOUE=1
  if [ "$PYTEST_COURTIER" = 1 ]; then
    # Le courtier construit l'image s'il le faut et le dit : sa sortie va au journal comme celle de
    # `docker run`.
    pytest_courtier "${args[@]}" >"$JOURNAL" 2>&1
    code=$?
    if [ "$code" -eq "$COURTIER_RIEN_JOUE" ]; then
      # Rien n'a joué : ni vert ni rouge. La raison est la dernière ligne du programme du courtier,
      # citée telle quelle ; c'est le code qui décide, jamais ce texte.
      DETAIL="le courtier n'a pas joué pytest — $(grep -a "^$COURTIER_PROGRAMME : " "$JOURNAL" | tail -1)"
      return 2
    fi
  elif [ "$PYTEST_REGIME" = conteneur ]; then
    # La redirection est ICI et non dans `pytest_conteneur` (#405) : le filet rend un verdict, donc
    # la trace va au journal et ne s'affiche qu'en cas d'échec. `pytest.sh`, lui, la laisse à
    # l'écran — même fonction, deux besoins, un seul endroit qui tranche.
    pytest_conteneur "$PYTEST_IMAGE" "${args[@]}" >"$JOURNAL" 2>&1
    code=$?
  else
    # `python -m` et non le script console `pytest` : lui seul ajoute le répertoire courant à
    # `sys.path` (le script console, lui, y met le dossier du script — #194). Sans ça, dans un
    # worktree, les tests s'exécutent contre le `maestro/` du clone principal pendant que
    # `--cov=maestro` instrumente celui d'ici — d'où une couverture à 0 %, et surtout un verdict qui
    # ne porte pas sur la branche qu'on s'apprête à pousser.
    execute "$exe" -m pytest "${args[@]}"
    code=$?
  fi
  couverture="$(grep -E '^TOTAL' "$JOURNAL" 2>/dev/null | tail -1 | awk '{print $NF}')"
  tests="$(grep -oE '[0-9]+ (passed|failed|error)[^=]*' "$JOURNAL" 2>/dev/null | tail -1 | sed 's/[[:space:]]*$//')"
  DETAIL="${tests:-$(derniere_ligne)}${couverture:+ — couverture $couverture (seuil $COUVERTURE_MIN %)}"
  if [ "$nb" -gt 0 ]; then
    DETAIL="$DETAIL — périmètre : $nb suite(s) ($PERIMETRE_MOTIF)"
  elif [ "$MODE_PYTEST" != complet ]; then
    DETAIL="$DETAIL — périmètre : toute la suite ($PERIMETRE_MOTIF)"
  fi
  if [ "$XDIST_ABSENT" = 1 ]; then
    DETAIL="$DETAIL — en série (pytest-xdist absent du venv)"
  fi
  # OÙ le job a joué, toujours, dans les deux sens. Le régime natif n'est pas une note de bas de
  # page : c'est celui qui ne voit pas ce que la CI verra (docs/10 §8.7), et il est dix à trente
  # fois plus lent. Le taire ferait passer un vert partiel pour le vert complet.
  if [ "$PYTEST_REGIME" = conteneur ]; then
    # Un démarrage de Docker Desktop se dit aussi quand il a réussi (#988) : c'est ce qui sépare
    # « le filet l'a démarré » de « il a fallu le relancer », que le seul régime ne distingue pas.
    DETAIL="$DETAIL — conteneur Linux${DOCKER_DEMARRAGE_ISSUE:+ (${DOCKER_DEMARRAGE_ISSUE})}"
    # Par où : le courtier compose un autre conteneur que `docker run` (2 CPU, 2 Go, racine en
    # lecture seule), et le verdict dit lequel l'a rendu (#1727).
    [ "$PYTEST_COURTIER" = 1 ] && DETAIL="$DETAIL, par le courtier de la session (intégrité basse)"
  else
    DETAIL="$DETAIL — NATIF (${PYTEST_REGIME_MOTIF:-régime demandé})"
  fi
  [ "$code" -eq 0 ] || return 1
  return 0
}

job_mypy() {
  local exe
  exe="$(venv_bin mypy)" || {
    DETAIL="mypy absent du venv du dépôt — bash scripts/setup.sh --only venv"
    return 2
  }
  if execute "$exe" maestro; then
    DETAIL="$(derniere_ligne)"
    return 0
  fi
  DETAIL="$(compte_lignes ': error: ') erreur(s) de typage"
  return 1
}

# --- Job web-build ---------------------------------------------------------------------------------
# Le décompte de Vitest, lu sur SA ligne de résumé (« Tests  N failed | M passed »). On vise
# « Tests » et non « Test Files » — qui compte des FICHIERS —, ni le détail par fichier
# (« (1 test | 1 failed) »), qui porte les mêmes mots et arrive plus tôt dans le journal : un
# simple `grep -oE '[0-9]+ failed' | head -1` rapporterait le mauvais nombre.
resume_vitest() { # <failed|passed>
  grep -E '^[[:space:]]*Tests[[:space:]]' "$JOURNAL" 2>/dev/null | grep -oE "[0-9]+ $1"
}

# Le pipeline ne joue ce job que si apps/web (ou .github/workflows/ci.yml) change : même règle ici, évaluée
# sur ce que la branche apporte depuis son point de départ, travail non commité compris — c'est ce
# qui partira au push. « --only web-build » passe outre (on l'a demandé explicitement).
web_concerne() {
  case " $JOBS_ONLY " in *" web-build "*) return 0 ;; esac
  fichiers_modifies | grep -qE '^(apps/web/|\.github/workflows/)'
}

job_web() {
  local bindir
  if ! web_concerne; then
    DETAIL="apps/web inchangé par rapport à $BASE_NOM — le pipeline ne le joue pas non plus"
    return 3
  fi
  bindir="$(node_bindir)" || {
    DETAIL="Node du dépôt absent (.tools/node, cf. .node-version) — bash scripts/setup.sh --only node"
    return 2
  }
  [ -d "$RACINE/apps/web/node_modules" ] || {
    DETAIL="dépendances de apps/web absentes — bash scripts/setup.sh --only web"
    return 2
  }
  # `npm ci` de la CI n'est pas rejoué : il retélécharge le monde alors que setup.sh a déjà posé
  # node_modules depuis le même lockfile. On enchaîne lint, typage, tests puis build, comme le job.
  PATH="$bindir:$PATH" execute npm --prefix apps/web run lint || {
    DETAIL="eslint : erreur(s) — voir le journal"
    return 1
  }
  # Le typage passe AVANT vitest et next build : il coûte quelques secondes là où ils en coûtent
  # des dizaines, et rend l'erreur en clair au lieu d'un `next build` rouge en fin de course. C'est
  # aussi ce qui garde le script `typecheck` vivant : exposé pour qu'une session vérifie TypeScript
  # par `npm run typecheck` — la seule forme que la couche permissions autorise (#236) —, il
  # pourrirait sans personne pour le jouer.
  PATH="$bindir:$PATH" execute npm --prefix apps/web run typecheck || {
    DETAIL="tsc --noEmit : erreur(s) de typage — voir le journal"
    return 1
  }
  # NO_COLOR : sans lui, Vitest colore son résumé et les codes ANSI s'intercalent dans la ligne
  # qu'on lit juste après — elle ne commencerait même plus par « Tests ».
  PATH="$bindir:$PATH" NO_COLOR=1 execute npm --prefix apps/web test || {
    DETAIL="vitest : $(resume_vitest failed | head -1)"
    [ "$DETAIL" != "vitest : " ] || DETAIL="vitest : échec(s), voir le journal"
    return 1
  }
  # Le total des tests, pour que le job dise ce qu'il a joué et non seulement qu'il est vert.
  local tests
  tests="$(resume_vitest passed | head -1)"
  PATH="$bindir:$PATH" execute npm --prefix apps/web run build || {
    DETAIL="next build : échec (le typage TypeScript y est vérifié)"
    return 1
  }
  DETAIL="eslint + tsc + vitest (${tests:-?}) + next build verts"
  return 0
}

# --- La coque de bureau (#948) ------------------------------------------------------------------
# Miroir local du job `desktop` du pipeline, et même règle de périmètre que lui.
desktop_concerne() {
  case " $JOBS_ONLY " in *" desktop "*) return 0 ;; esac
  fichiers_modifies | grep -qE '^(apps/desktop/|\.github/workflows/)'
}

# Les sources versionnées de la coque — jamais `node_modules`, qui ne nous appartient pas et pèse
# des milliers de fichiers. `-print0`/`read -d ''` : un chemin peut porter un espace.
sources_coque() {
  find "$RACINE/apps/desktop" -name node_modules -prune -o -type f -name '*.js' -print0
}

job_desktop() {
  local bindir fichier nb=0
  if ! desktop_concerne; then
    DETAIL="apps/desktop inchangé par rapport à $BASE_NOM — le pipeline ne le joue pas non plus"
    return 3
  fi
  [ -d "$RACINE/apps/desktop" ] || {
    DETAIL="apps/desktop absent du dépôt"
    return 2
  }
  bindir="$(node_bindir)" || {
    DETAIL="Node du dépôt absent (.tools/node, cf. .node-version) — bash scripts/setup.sh --only node"
    return 2
  }
  # Le `npm ci` du pipeline n'est PAS rejoué ici — même raison que pour `apps/web` : il
  # retélécharge le monde, et ici c'est en plus ≈ 158 Mo de runtime Electron. Ce qu'il vérifie (le
  # lockfile en accord avec le package.json) reste donc au pipeline seul, et se dit plutôt que de
  # se découvrir : un lockfile désynchronisé passe ce filet et rougit en CI.
  while IFS= read -r -d '' fichier; do
    nb=$((nb + 1))
    PATH="$bindir:$PATH" execute node --check "$fichier" || {
      DETAIL="node --check : erreur de syntaxe dans ${fichier#"$RACINE/"}"
      return 1
    }
  done < <(sources_coque)
  if [ "$nb" = 0 ]; then
    DETAIL="aucune source .js dans apps/desktop"
    return 2
  fi
  DETAIL="node --check vert sur $nb fichier(s) — npm ci non rejoué (pipeline seul)"
  return 0
}

lance_job() {
  case "$1" in
    shellcheck) job_shellcheck ;;
    python-lint) job_ruff ;;
    pytest) job_pytest ;;
    mypy) job_mypy ;;
    web-build) job_web ;;
    desktop) job_desktop ;;
    *) DETAIL="job inconnu"; return 2 ;;
  esac
}

# --- Un vert par état de l'arbre (#1242) -----------------------------------------------------------
# Le dernier vert, retenu à côté des journaux qui le prouvent : son empreinte, les options qui l'ont
# rendu, sa date et son résumé. Une abstention laisse ces journaux en place — ce sont ceux du verdict
# qu'elle redit — et le lancement suivant qui JOUE les rase avec lui, comme tout le reste (#234) :
# un rouge ne laisse derrière lui aucun vert à redire.
VERT_REL="$LOG_DIR_REL/dernier-vert"
VERT="$RACINE/$VERT_REL"
#: L'empreinte du contenu au DÉPART du filet — celle qu'un vert retient, s'il est rendu.
EMPREINTE=""

# L'empreinte du CONTENU que le filet vérifie : chaque fichier suivi ou nouveau (hors .gitignore),
# avec le hash de ce que le disque contient. Le contenu et non HEAD : un commit qui range le travail
# déjà vérifié ne change aucun fichier — c'est le geste de `/ticket-ship`, juste avant que
# `/ticket-finish` ne rappelle le filet —, alors que le moindre octet qui bouge, commité ou non,
# change l'empreinte.
#
# Rien n'est relu qui n'ait bougé : pour un fichier que `git diff` ne signale pas, le blob de
# l'index EST le contenu du disque. Seuls les fichiers modifiés et les nouveaux sont hachés, par
# `hash-object` — sans `-w`, donc sans rien écrire dans le dépôt —, avec les filtres que `git add`
# leur appliquerait : un fichier indexé ou non, commité ou non, rend le même hash, et l'empreinte ne
# dépend que du contenu. Un fichier supprimé du disque en sort, comme d'un commit.
empreinte_arbre() {
  local sales presents chemin
  git -C "$RACINE" rev-parse --verify --quiet HEAD >/dev/null 2>&1 || return 1
  sales="$( {
    git -C "$RACINE" diff --name-only -z
    git -C "$RACINE" ls-files --others --exclude-standard -z
  } 2>/dev/null | tr '\0' '\n' | LC_ALL=C sort -u)"
  presents="$(while IFS= read -r chemin; do
    [ -n "$chemin" ] && [ -f "$RACINE/$chemin" ] && printf '%s\n' "$chemin"
  done <<<"$sales")"
  {
    git -C "$RACINE" ls-files -s -z 2>/dev/null | tr '\0' '\n' |
      awk -F'\t' 'NR == FNR { sale[$0] = 1; next }
                  !($2 in sale) { split($1, champ, " "); print champ[2] "\t" $2 }' \
        <(printf '%s\n' "$sales") -
    if [ -n "$presents" ]; then
      paste <(printf '%s\n' "$presents" | git -C "$RACINE" hash-object --stdin-paths) \
        <(printf '%s\n' "$presents")
    fi
  } | LC_ALL=C sort | git -C "$RACINE" hash-object --stdin
}

# Ce qu'un vert vérifie dépend aussi de la question posée : un « --only mypy » vert ne dit rien de
# pytest, et un vert natif demandé ne vaut pas un vert en conteneur. Un vert ne vaut donc que pour
# les MÊMES options — les jobs une fois développés, pour que « --only lint » et
# « --only shellcheck,python-lint » se reconnaissent.
cle_du_filet() {
  printf 'mode=%s only=%s skip=%s regime=%s' \
    "$MODE_PYTEST" "$JOBS_ONLY" "$JOBS_SKIP" "$PYTEST_REGIME_DEMANDE"
}

vert_retenu() {
  [ -n "$EMPREINTE" ] && [ -f "$VERT" ] &&
    grep -qxF "empreinte $EMPREINTE" "$VERT" &&
    grep -qxF "cle $(cle_du_filet)" "$VERT"
}

# L'abstention se DIT, et redit le résumé du vert qu'elle reconduit : « rien n'a tourné » ne doit
# jamais se lire comme « tout a tourné ». Le verdict porte sa propre mention, et la commande pour
# passer outre.
redit_le_vert() {
  local date="?" reduit=0 ligne job statut detail
  while IFS= read -r ligne; do
    case "$ligne" in
      "date "*) date="${ligne#date }" ;;
      "perimetre-reduit "*) reduit="${ligne#perimetre-reduit }" ;;
    esac
  done <"$VERT"
  printf '%sDéjà vert%s — le contenu de l'\''arbre n'\''a pas bougé depuis le vert du %s, rendu avec\n' \
    "$C_G" "$C_0" "$date"
  printf 'les mêmes options. Rien n'\''est rejoué ; ses journaux restent sous %s/.\n\n' "$LOG_DIR_REL"
  printf '%sRésumé du vert reconduit%s\n' "$C_B" "$C_0"
  while IFS= read -r ligne; do
    case "$ligne" in "job "*) ;; *) continue ;; esac
    ligne="${ligne#job }"
    job="${ligne%%|*}"
    statut="${ligne#*|}"
    detail="${statut#*|}"
    statut="${statut%%|*}"
    printf '  %s %-12s %s  %s\n' "$(symbole "$statut")" "$job" "$(libelle "$statut")" "$detail"
  done <"$VERT"
  printf '\n'
  if [ "$reduit" = 1 ]; then
    printf '%sPérimètre réduit%s — pytest n'\''a joué que les suites concernées par le diff, sans seuil\n' "$C_Y" "$C_0"
    printf 'de couverture. La suite entière : « --complet » ici, ou le pipeline de la PR (docs/10 §8).\n\n'
  fi
  signale_affaiblissements
  printf '%sVerdict : VERT (déjà rendu)%s — rejouer quand même : bash scripts/ci/local.sh --rejouer\n' \
    "$C_G" "$C_0"
}

# Un vert n'est retenu que s'il porte sur le contenu ACTUEL : un fichier modifié pendant que les
# jobs tournaient laisse un verdict sur un état qui n'existe déjà plus, et le retenir le ferait
# reconduire sur l'état suivant, jamais vérifié.
retient_le_vert() {
  local apres ligne reduit=0
  [ -n "$EMPREINTE" ] || return 0
  apres="$(empreinte_arbre 2>/dev/null)"
  if [ "$apres" != "$EMPREINTE" ]; then
    printf '%sArbre modifié pendant le filet%s — ce vert porte sur un contenu qui n'\''est déjà plus\n' \
      "$C_Y" "$C_0"
    printf 'celui du disque : il n'\''est pas retenu, et le prochain appel rejouera.\n\n'
    return 0
  fi
  if [ "$MODE_PYTEST" != complet ] && [ "$PYTEST_JOUE" = 1 ] && [ "$PERIMETRE_REDUIT" = 1 ]; then
    reduit=1
  fi
  {
    printf 'empreinte %s\n' "$EMPREINTE"
    printf 'cle %s\n' "$(cle_du_filet)"
    printf 'date %s\n' "$(date '+%Y-%m-%d %H:%M')"
    printf 'perimetre-reduit %s\n' "$reduit"
    for ligne in ${RESULTATS[@]+"${RESULTATS[@]}"}; do printf 'job %s\n' "$ligne"; done
  } >"$VERT" 2>/dev/null || true
}

# --- Déroulé -----------------------------------------------------------------------------------------
RESULTATS=()
NB_ECHECS=0
NB_IGNORES=0
NB_JOUES=0

symbole() {
  case "$1" in
    OK) printf '%s✓%s' "$C_G" "$C_0" ;;
    ECHEC) printf '%s✗%s' "$C_R" "$C_0" ;;
    *) printf '%s~%s' "$C_Y" "$C_0" ;;
  esac
}

# Libellés complétés à la main (et non par %-12s) : printf compte des OCTETS, et « IGNORÉ » en
# pèse 7 pour 6 caractères — la colonne partirait de travers dès le premier accent.
libelle() {
  case "$1" in
    OK) printf 'OK           ' ;;
    ECHEC) printf 'ÉCHEC        ' ;;
    IGNORE) printf 'IGNORÉ       ' ;;
    SAUTE) printf 'SAUTÉ        ' ;;
    HORS) printf 'HORS PÉRIM.  ' ;;
    NONJOUE) printf 'NON JOUÉ     ' ;;
  esac
}

enregistre() { RESULTATS+=("$1|$2|$3"); }

duree_lisible() {
  local s="$1"
  if [ "$s" -lt 60 ]; then printf '%d s' "$s"; else printf '%d min %02d s' $((s / 60)) $((s % 60)); fi
}

joue_etage() {
  local etage="$1" jobs="$2" job code debut
  local entete_affichee=0
  for job in $jobs; do
    if ! job_demande "$job"; then
      enregistre "$job" SAUTE "demandé hors périmètre par --only/--skip"
      continue
    fi
    if [ "$entete_affichee" = 0 ]; then
      printf '%s[%s]%s\n' "$C_B" "$etage" "$C_0"
      entete_affichee=1
    fi
    JOURNAL="$LOG_DIR/$job.log"
    JOURNAL_REL="$LOG_DIR_REL/$job.log"
    DETAIL=""
    debut=$SECONDS
    lance_job "$job"
    code=$?
    case "$code" in
      0)
        printf '  %s %-12s %s  (%s)\n' "$(symbole OK)" "$job" "$DETAIL" "$(duree_lisible $((SECONDS - debut)))"
        enregistre "$job" OK "$DETAIL"
        NB_JOUES=$((NB_JOUES + 1))
        ;;
      1)
        printf '  %s %-12s %s  (%s)\n' "$(symbole ECHEC)" "$job" "$DETAIL" "$(duree_lisible $((SECONDS - debut)))"
        # Chemin RELATIF à la racine : tel quel, il se lit depuis le répertoire de travail — c'est
        # tout l'objet de #234. L'afficher en absolu suffirait à rendre la suite illisible.
        printf '%s\n' "    ─── journal : $JOURNAL_REL"
        sed -n '1,40p' "$JOURNAL" 2>/dev/null | sed 's/^/    /'
        [ "$(wc -l <"$JOURNAL" 2>/dev/null || echo 0)" -gt 40 ] && printf '    … (suite dans %s)\n' "$JOURNAL_REL"
        enregistre "$job" ECHEC "$DETAIL"
        NB_ECHECS=$((NB_ECHECS + 1))
        NB_JOUES=$((NB_JOUES + 1))
        ;;
      2)
        printf '  %s %-12s %s\n' "$(symbole IGNORE)" "$job" "$DETAIL"
        enregistre "$job" IGNORE "$DETAIL"
        NB_IGNORES=$((NB_IGNORES + 1))
        ;;
      3)
        printf '  %s %-12s %s\n' "$(symbole IGNORE)" "$job" "$DETAIL"
        enregistre "$job" HORS "$DETAIL"
        ;;
    esac
  done
  [ "$entete_affichee" = 1 ] && printf '\n'
  return 0
}

branche="$(git -C "$RACINE" rev-parse --abbrev-ref HEAD 2>/dev/null)"
printf '\n%sFilet CI local%s — %s\n' "$C_B" "$C_0" "$RACINE"
printf 'branche : %s · les mêmes contrôles que .github/workflows/ci.yml, avec le venv et le Node du dépôt\n' "${branche:-?}"
# Une base qui n'est pas origin/main se dit (#1713) : elle retire du diff des commits que le
# pipeline d'une PR verrait.
base_de_la_branche
if [ "$BASE_NOM" = main ] && [ "$BASE_NON_POUSSES" -gt 0 ]; then
  printf 'base    : main, en avance de %s commit(s) sur origin/main — ils ne sont pas ceux de la branche\n' "$BASE_NON_POUSSES"
elif [ "$BASE_NOM" = main ]; then
  printf 'base    : main, sans origin/main\n'
fi
if [ "$MODE_PYTEST" = complet ]; then
  printf 'pytest  : suite entière + couverture (--complet)\n\n'
else
  printf 'pytest  : périmètre du diff (--complet pour la suite entière et sa couverture)\n\n'
fi

# UN VERT PAR ÉTAT DE L'ARBRE (#1242) — avant la file, et c'est voulu : reconduire un vert ne lance
# aucun job, il n'a donc aucun tour à attendre derrière un filet qui, lui, joue. L'empreinte est
# prise ici même avec « --rejouer » : c'est elle qu'un vert retiendra.
EMPREINTE="$(empreinte_arbre 2>/dev/null)" || EMPREINTE=""
if [ "$REJOUER" = 0 ] && vert_retenu; then
  redit_le_vert
  exit 0
fi

# LA FILE (#745) — ici, et pas plus tôt. Après l'en-tête, pour qu'on sache ce qui attend avant de
# lire qu'on attend ; après l'analyse des options, pour que `--list` et `--help` — qui ne jouent rien
# — ne prennent jamais de tour ; et AVANT tout le reste, y compris le choix du régime pytest, qui
# peut démarrer Docker Desktop et construire l'image : deux filets qui construisent la même image en
# même temps, c'est déjà la charge qu'on cherche à éviter.
#
# Le trap est posé avec la prise : un filet interrompu (Ctrl-C, `timeout` de l'appelant) qui garderait
# son verrou bloquerait le suivant jusqu'à ce que la reprise de verrou périmé le rattrape — elle le
# ferait, mais un tour de file plus tard et pour rien.
trap verrou_ci_rend EXIT INT TERM
verrou_ci_prend
VERROU_CI_CODE=$?

# Un repli SUBI nomme sa cause, un choix reste muet — même partage que le régime pytest, où un
# `--natif` voulu s'annonce sobrement quand un repli avertit d'un facteur vingt (#425).
# `MAESTRO_CI_FILE=0` est un choix ; un dépôt qui ne se laisse pas interroger n'en est pas un, et il
# faut l'apprendre ICI : sans cette ligne, un filet joué sans file serait indiscernable d'un filet
# qui a attendu son tour. Le plafond d'attente (code 2), lui, se dit deux fois — la seconde près du
# verdict, seul endroit qu'on relit devant un rouge inattendu.
if [ "$VERROU_CI_CODE" = 1 ] && [ "$VERROU_CI_ACTIF" != 0 ]; then
  printf '  %s⚠%s %s — joué sans attendre de tour\n\n' "$C_Y" "$C_0" "$VERROU_CI_MOTIF"
fi

# Table rase à chaque lancement (#234) : dans /tmp le système faisait le ménage, sous la racine
# personne ne le ferait — les journaux s'y accumuleraient. Et un `pytest.log` d'hier laissé à côté
# d'un run qui n'a pas joué pytest est pire qu'absent : il ment sur ce qui vient d'être vérifié.
#
# APRÈS la file, jamais avant : un filet qui attend son tour ne doit pas effacer le journal du filet
# qui, lui, est en train de tourner — c'est le journal de celui-là qu'on ira lire s'il rougit.
rm -rf "$LOG_DIR"
mkdir -p "$LOG_DIR"

joue_etage lint "$ETAGE_LINT"

if [ "$NB_ECHECS" -gt 0 ]; then
  # Comme la CI : l'étage test ne démarre pas si le lint est rouge. Pour le forcer malgré tout,
  # --only test.
  for job in $ETAGE_TEST; do
    if job_demande "$job"; then
      enregistre "$job" NONJOUE "étage lint en échec (comme la CI) — forcer : --only test"
    else
      enregistre "$job" SAUTE "demandé hors périmètre par --only/--skip"
    fi
  done
else
  joue_etage test "$ETAGE_TEST"
fi

# --- Résumé -------------------------------------------------------------------------------------
printf '%sRésumé%s\n' "$C_B" "$C_0"
if [ "${#RESULTATS[@]}" -eq 0 ]; then
  printf '  (aucun job joué)\n'
fi
for ligne in ${RESULTATS[@]+"${RESULTATS[@]}"}; do
  statut="${ligne#*|}"
  job="${ligne%%|*}"
  detail="${statut#*|}"
  statut="${statut%%|*}"
  printf '  %s %-12s %s  %s\n' "$(symbole "$statut")" "$job" "$(libelle "$statut")" "$detail"
done

printf '\n'
# Ce que le filet n'a PAS vérifié, dit avant le verdict — c'est la contrepartie assumée du mode
# rapide (#214), et elle ne doit pas se lire entre les lignes.
if [ "$MODE_PYTEST" != complet ] && [ "$PYTEST_JOUE" = 1 ]; then
  if [ "$PERIMETRE_REDUIT" = 1 ]; then
    printf '%sPérimètre réduit%s — pytest a joué les seules suites concernées par le diff, sans seuil\n' "$C_Y" "$C_0"
    printf 'de couverture. La suite entière : « --complet » ici, ou le pipeline de la PR (docs/10 §8).\n\n'
  else
    printf '%sCouverture non vérifiée%s — le seuil de %s %% est appliqué en « --complet » et en CI.\n\n' \
      "$C_Y" "$C_0" "$COUVERTURE_MIN"
  fi
fi
# OÙ pytest a joué (#372) — dit AVANT le verdict, au même titre que le périmètre réduit, et pour la
# même raison : c'est une limite de ce que ce vert-là couvre, pas un détail d'exécution. Le régime
# natif ne voit rien des écarts Windows/Linux que la CI verra (docs/10 §8.7) — 16 rouges d'un coup
# au premier runner Linux muni de git, #332 —, et il coûte dix à trente fois plus cher.
if [ "$PYTEST_JOUE" = 1 ] && [ "$PYTEST_REGIME" = natif ]; then
  if [ -n "$PYTEST_REGIME_MOTIF" ]; then
    printf '%spytest a joué en NATIF%s — %s.\n' "$C_Y" "$C_0" "$PYTEST_REGIME_MOTIF"
    printf 'Ce verdict ne porte donc que sur cette plateforme, et il a coûté dix à trente fois le\n'
    if [ "$DOCKER_CONFINE" = 1 ]; then
      # Confiné (#1714) sans courtier, le filet ne peut rien rétablir d'ici : le remède est le
      # courtier d'une session de Maestro (#1727), ou de sortir du confinement — jamais de démarrer
      # Docker Desktop, que le motif ci-dessus vient d'écarter.
      printf 'régime nominal. Le confinement l'\''impose : le conteneur se rejoue par le courtier d'\''une\n'
      printf 'session de Maestro, ou hors confinement, par la personne ou par le pipeline de la PR\n'
      printf '(docs/17 §7).\n\n'
    else
      # « Démarrer Docker suffit » n'est plus vrai depuis #425 : s'il était seulement éteint, le
      # filet vient de le démarrer lui-même. Arriver ici veut donc dire qu'il n'y en a pas, ou que
      # le démarrage a échoué — et c'est le MOTIF ci-dessus, jamais cette ligne, qui dit lequel.
      printf 'régime nominal. Docker Desktop rétablit les deux, et le filet le démarre de lui-même\n'
      printf 'dès lors qu'\''il est installé (docs/10 §8.4).\n\n'
    fi
  else
    printf '%spytest a joué en NATIF%s (demandé) — pas de contrôle croisé Windows/Linux.\n\n' "$C_Y" "$C_0"
  fi
fi
# Le filet a-t-il joué SEUL ? (#745) Dit ici, au même titre que le périmètre réduit et le régime
# natif, et pour la même raison : c'est une limite de ce que ce vert-là couvre. Un filet qui a
# renoncé à attendre tourne en même temps qu'un autre, donc sur une machine qu'il ne mesure pas —
# et une suite qui mesure de la simultanéité réelle (#292/#313) peut rougir pour cette seule raison.
# La sortie volontaire (MAESTRO_CI_FILE=0) reste muette : c'est un choix, pas un repli subi.
if [ "$VERROU_CI_CODE" = 2 ]; then
  printf '%sJoué en parallèle d'\''un autre filet%s — %s.\n' "$C_Y" "$C_0" "$VERROU_CI_MOTIF"
  printf 'Un rouge peut donc venir de la charge et non du code : le rejouer seul tranche.\n\n'
fi
# Ce que ce clone n'a pas pris du dépôt (#216) : dit ici, jamais installé — c'est la contrepartie du
# principe « aucune installation dans le dos ». Le cas historique (pytest-xdist absent, #214) en est
# devenu un parmi d'autres : il rejoint le bloc au lieu d'avoir son message à lui.
derive_dependances
if [ -n "$DERIVE_LIGNES" ] || [ "$XDIST_ABSENT" = 1 ]; then
  etapes=""
  printf '%sDépendances en retard%s — ce clone n'\''a pas pris ce que le dépôt a ajouté depuis sa\n' \
    "$C_Y" "$C_0"
  printf 'mise en route :\n'
  while IFS="$(printf '\t')" read -r etape raison; do
    [ -n "$etape" ] || continue
    case ",$etapes," in *",$etape,"*) ;; *) etapes="${etapes:+$etapes,}$etape" ;; esac
    printf '  · %s : %s\n' "$etape" "$raison"
  done <<EOF
$DERIVE_LIGNES
EOF
  if [ "$XDIST_ABSENT" = 1 ]; then
    printf '  · venv : pytest-xdist absent — la suite a tourné en série (#214)\n'
    case ",$etapes," in *",venv,"*) ;; *) etapes="${etapes:+$etapes,}venv" ;; esac
  fi
  printf 'Rattrapage : bash scripts/setup.sh --only %s — rien n'\''est installé dans le dos ici.\n\n' "$etapes"
fi
signale_affaiblissements

if [ "$NB_ECHECS" -gt 0 ]; then
  printf '%sVerdict : ÉCHEC%s — %d job(s) rouge(s). La CI rendrait le même verdict : corriger avant de pousser.\n' \
    "$C_R" "$C_0" "$NB_ECHECS"
  exit 1
fi
if [ "$NB_IGNORES" -gt 0 ]; then
  printf '%sVerdict : VERT (partiel)%s — %d job(s) non joué(s), voir ci-dessus. Le pipeline, lui, les jouera.\n' \
    "$C_Y" "$C_0" "$NB_IGNORES"
  [ "$STRICT" = 1 ] && exit 1
  exit 0
fi
if [ "$NB_JOUES" -eq 0 ]; then
  # Ne jamais annoncer « vert » quand rien n'a tourné : un --only trop restrictif rendrait sinon
  # un feu vert qui ne repose sur aucun contrôle.
  printf '%sVerdict : AUCUN JOB JOUÉ%s — élargir --only/--skip (jobs : %s).\n' "$C_Y" "$C_0" "$JOBS_CONNUS"
  exit 0
fi
# Seul un vert ENTIER se retient (#1242) : un job ignoré faute d'outil rejouera le jour où l'outil
# est là, et un rouge ne laisse rien derrière lui — la table rase du lancement l'a effacé.
retient_le_vert
printf '%sVerdict : VERT%s — les contrôles de la CI passent en local.\n' "$C_G" "$C_0"
exit 0
