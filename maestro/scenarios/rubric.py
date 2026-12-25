"""A deliverable replayed on a **clean clone**, by the rubric of the p5 review (#1512).

    .venv/Scripts/python.exe -m maestro.scenarios.comparatif --rejouer seul=<dépôt>

The review of « Le run livre un vrai projet » (2026-10-14, § 3.1) compared Maestro's
deliverable with that of a lone session by replaying each one, script by script, on a
fresh clone. That replay saw what no status said: fifty files outside the chosen
formatting, typing that only passes on the agent's tree, a continuous integration
retained at the tooling step and never written, commits outside the convention. This
module makes it a command, the same for both sides of the comparative bench
(`maestro.scenarios.comparatif`).

## The rubric

Ten lines, those of the review, in its order:

- **installation, lint, formatting, types, tests, build**: the command that **the
  deliverable declares** for it, run on the clone, returns `0`;
- **served pages**: the deliverable served by its command, each page it declares
  answers `200`, and a page that must not exist answers `404`;
- **written CI, commit convention, chosen tooling followed**: a model judges on repo
  evidence, never a lexicon (#746).

**The clone, and it alone.** What a person retrieves from a project is what it
committed (`maestro.scenarios.projects.clone`): neither what the run left lying around
in the root, nor the dependencies an agent installed. A deliverable that does not clone
misses all its lines, and says so.

**The commands come from the deliverable.** The bench carries no table of stacks: a
model reads what the repository declares — its scripts, its README, its instructions,
its continuous integration — and names, line by line, the command that **the project**
gives for it; execution decides (docs/41). A project that declares nothing for a line
misses it: « the project does not say how to check its typing » is exactly the defect
the review found. It is the rule of S12, where the oracle does not guess the test
script (`TRAVAIL_S12`): here the deliverable says it, and it is what we read. Both sides
go through the same reading, hence through the same bias if there is one.

**What can be observed is observed.** Execution first, in the order of a person who
discovers the repository: install, then check, then build, then serve. An installation
that fails leaves the following lines **unplayed** (they had nothing to pass with), a
build that fails leaves the pages unplayed, and an unplayed line counts as missed. An
installation the deliverable does not declare blocks nothing: it is missed, and the
following lines are played (#1744). A project that says it has nothing to install or
nothing to build (a standard library only, pages served as they are) holds the line: the
reader names the step with what the project says about it (`UNNEEDED:`), and the
following lines, played without it, verify it. Lint, formatting, types and tests always
have code to check: they never excuse themselves that way. The three judged lines are
judged **afterwards**, on what the repository carries: an unreachable judge abstains
(« non jugé »), and an abstention counts neither for nor against.

**A command's duration is never a verdict** (#1681). A command runs within the timeout
that **the deliverable** gives it: the limit of its continuous integration, or what its
instructions announce, which the command reader names with its origin. A deliverable
that says nothing gets the bench's (`BENCH_TIMEOUT_S`). A command that does not return
within its timeout yields « non tranché »: the bench abstains, and says so. An
installation that did not finish blocks nothing, but a failure behind it does not decide
either, since nothing says it comes from the deliverable. A success, for its part, is
met. Maestro's repository is set up by `bash scripts/setup.sh`, and its suite counts
thousands of tests: neither one fits within a fixed timeout, and the time they take says
nothing about their correctness.

**A check runs where the deliverable renders its verdict** (#1695). When the project says
it renders a verdict in another environment than the workstation (another system, a
container) and declares a command that runs it there from here, the reader retains that
one. Otherwise, it retains the workstation's variant and names that environment
(`ELSEWHERE:`): a failure on the workstation does not decide, since nothing says it comes
from the deliverable, and a success is met. Maestro's suite renders its verdict under
Linux (`scripts/ci/pytest.sh`, #372). Run natively under Windows, tests that depend on
the workstation make it miss. The system a continuous integration runs on is not such a
declaration: without one, a failure on the workstation remains a miss. That is what the
bench exists to see, like the typing of the p5 review, which only passed on the agent's
tree.

**A line the person excluded is not applicable** (#1681). « No formatter applied to the
repository » excludes formatting: a model reads the person's choices and names the lines
a choice excludes in so many words (`excluded_lines`). Those lines are neither played nor
judged, and count neither for nor against. The chosen tooling, for its part, is never
excluded: it is the choices themselves. The excluded lines depend on the choices and not
on the deliverable: the comparative bench reads them once for both sides.

## What the model reads from the repository

The repo evidence is bounded: the list of tracked files, the beginning of those at the
root and in the configuration folders, the commit messages. A message is read **whole**,
subject, body and footer: a convention that requires a mention (`Refs #<iid>`) often
carries it in the body, which a subject alone does not show (#1681). A message that is
too long keeps its beginning and its end. On a large repository, the list is truncated
and the quotas run out before a file that matters (`ci.yml` in the replay of #1505,
docs/51 § 3.2). So **each line names what it must read**: before reading the commands
and judging, the model receives the repo evidence — and, the list being truncated, every
tracked folder — and names, question by question, the files or patterns to read. The
bench resolves them against the **whole** list of tracked files, and only a tracked file
is read. No table of paths: the model knows where a continuous integration is written,
the repository says whether it carries one.

A file shown truncated **says so** at its end, with how much of it is shown, and a
question can name it to read it further (`CHARS_PER_NAMED_FILE`): it is then shown once,
in place of its beginning (#1744). A README written for a person who does not code often
keeps for its end what is addressed to technicians: the test command, what there is no
need to install.

The command reader also knows **on which system** the clone is replayed
(`BenchWorkstation.system`): a project that declares one command for Windows and one for
Unix is replayed with the workstation's.

**And what the workstation answers about the programs its commands call** (#1746). The
bench observes each one as Maestro does for its agents (`maestro.machine.constater`,
#1403): present or absent by `type`, and launched by `--version`, whose exit code is
authoritative. A program that is absent, or whose `--version` fails, would make its
command fail for a reason of the workstation. The reader then rereads once with these
facts, and retains the way of calling it that the project declares for this system, even
in another file or for another command (a launcher written for Windows that calls Python
by `py -3`, when the README says `python`). It invents none. A workstation that launches
every program triggers no rereading, and neither does a program it did not answer about.

## A ticket's deliverable, on an existing repository (#1544)

A deliverable replayed **against a base** (`base`) is what `HEAD` adds to that commit:
its commits are judged from it (`base..HEAD`), and what it changes since it is shown and
read first. Without a base, the deliverable is the whole repository — a project born from
the trial (p5, #1512). A base the deliverable does not carry makes the rubric
**unplayable**: the bench was called wrong, the deliverable has nothing to do with it.
"""

from __future__ import annotations

import fnmatch
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

from maestro.machine import ABSENT, PRESENT, Programme, constater
from maestro.machine import systeme as workstation_system
from maestro.outillage.verification import Delais, programmes
from maestro.sandbox import verification as execution
from maestro.scenarios.actions import (
    NO_TERMINAL,
    PAGE_SERVED,
    CommandRunner,
    probe_page,
    run_command,
    serve,
)
from maestro.scenarios.judge import ANSWER_FORMAT, Opinion
from maestro.scenarios.projects import (
    changes_since,
    clone,
    commit_messages,
    commit_of,
    snapshot,
    tracked_files,
)

AXIS_INSTALLATION = "installation"
AXIS_LINT = "lint"
AXIS_FORMATTING = "formatage"
AXIS_TYPES = "types"
AXIS_TESTS = "tests"
AXIS_BUILD = "build"
AXIS_PAGES = "pages"
AXIS_CI = "ci"
AXIS_COMMITS = "commits"
AXIS_TOOLING = "outillage"

#: The lines held by a command of the deliverable, in the order they are played:
#: install first, build last — the pages need the build.
PLAYED_AXES: tuple[str, ...] = (
    AXIS_INSTALLATION,
    AXIS_LINT,
    AXIS_FORMATTING,
    AXIS_TYPES,
    AXIS_TESTS,
    AXIS_BUILD,
)

#: The lines a model judges on repo evidence.
JUDGED_AXES: tuple[str, ...] = (AXIS_CI, AXIS_COMMITS, AXIS_TOOLING)

#: The whole rubric, in the review's order (§ 3.1).
AXES: tuple[str, ...] = (*PLAYED_AXES, AXIS_PAGES, *JUDGED_AXES)

#: The name of each line, as the report writes it.
LABELS: Mapping[str, str] = {
    AXIS_INSTALLATION: "Installation",
    AXIS_LINT: "Lint",
    AXIS_FORMATTING: "Formatage",
    AXIS_TYPES: "Types",
    AXIS_TESTS: "Tests",
    AXIS_BUILD: "Build",
    AXIS_PAGES: "Pages servies",
    AXIS_CI: "CI écrite",
    AXIS_COMMITS: "Convention de commit",
    AXIS_TOOLING: "Outillage choisi suivi",
}

#: The four states of a line. `UNPLAYED` counts as missed — the deliverable did not allow
#: it to be played —, `UNJUDGED` does not count: it is the judge that abstained.
MET = "tenu"
MISSED = "manque"
UNPLAYED = "non joué"
UNJUDGED = "non jugé"
#: The bench could not replay the line for a reason of the workstation (a refused clone):
#: an abstention, like `UNJUDGED`, never a miss of the deliverable.
UNPLAYABLE = "injouable"
#: The line was played without deciding: its command did not hand back control within its
#: timeout, or it failed behind an installation that had not finished. A duration is not a
#: verdict (#1681): it is an abstention.
UNDECIDED = "non tranché"
#: The person excluded the line by one of their choices (« no formatter »): it is neither
#: played nor judged, and counts neither for nor against (#1681).
NOT_APPLICABLE = "sans objet"
#: The states that are not a verdict: they leave the score's denominator.
ABSTENTIONS: tuple[str, ...] = (UNJUDGED, UNPLAYABLE, UNDECIDED, NOT_APPLICABLE)

#: The timeout of a command the deliverable says nothing about: what the bench gives it,
#: that of the product's verification. A command that exceeds it does not decide.
BENCH_TIMEOUT_S = Delais().commande_s

#: The page the bench asks for without the deliverable having declared it: a web
#: application answers `404` to a path it does not know. The review saw it missed — an
#: unknown record served as `200` (« false 404 »).
BENCH_ABSENT_PAGE = "/page-absente-du-banc-maestro"
PAGE_ABSENT = 404

#: How many declared pages the bench probes at most, and how many absent pages.
PAGES_MAX = 8
ABSENT_MAX = 3

#: What the judge and the reader see of the repository: the list of tracked files, the
#: files at the root and those in the configuration folders (`.github/…`), each one
#: bounded, and the subjects of the latest commits. Enough to recognise a stack and
#: actions, not a copied repository.
FILES_LISTED = 200
CHARS_PER_FILE = 3000
#: Two quotas and not one: those of the root, and those of the configuration folders.
#: Measured on the first real trial (2026-10-15): a shared quota, exhausted by twenty root
#: files, left `.github/workflows/ci.yml` out of the reading, and the judge concluded the
#: CI was absent for lack of having read it.
FILES_READ = 12
CONFIG_FILES_READ = 8
READABLE_BYTES = 64_000
COMMITS_READ = 60
#: A commit message is read whole up to this length. Beyond it, its beginning and its end:
#: the subject opens the message, and the mention a convention requires often closes it
#: (`Refs #<iid>`).
CHARS_PER_MESSAGE = 1200
MESSAGE_HEAD = 700
#: With the list truncated, the tracked folders are all named, with their file count:
#: enough to name a file the list does not show.
FOLDERS_LISTED = 400
#: What the deliverable changes since its base: the list, and the first files read before
#: the others — they are what is judged.
CHANGES_LISTED = 200
CHANGED_FILES_READ = 8
#: The files a question names, read in addition to the others for that question alone.
NAMED_FILES_READ = 6
#: A file a question names is read beyond the beginning the repo evidence shows of it, up
#: to this length (#1744). In trial `20261118-125220`, the lone agent's `LISEZ-MOI.md`
#: was 4,379 characters long, and its commands closed its end. The six named files thus
#: fit together under 72,000 characters.
CHARS_PER_NAMED_FILE = 12_000

#: The headers of the command reader's answer, one line each. Reading a field the model
#: was tasked with filling is a **form**, like `VERDICT:` in the judge
#: (`maestro.scenarios.judge`) — never a search in the deliverable's text.
COMMAND_FIELDS: Mapping[str, str] = {
    AXIS_INSTALLATION: "INSTALLATION",
    AXIS_LINT: "LINT",
    AXIS_FORMATTING: "FORMATAGE",
    AXIS_TYPES: "TYPES",
    AXIS_TESTS: "TESTS",
    AXIS_BUILD: "BUILD",
}
FIELD_SERVE = "SERVIR"
FIELD_PAGES = "PAGES"
FIELD_ABSENT = "ABSENTES"
FIELD_TIMEOUTS = "DELAIS"
#: The lines whose verdict the project says it renders elsewhere than on the workstation,
#: with no command that runs it there from here (#1695). A new name that travels is born in
#: English (docs/55 § 3).
FIELD_ELSEWHERE = "ELSEWHERE"
#: The preparation steps the project says have nothing to do for it: no dependency to
#: install, nothing to build (#1744).
FIELD_UNNEEDED = "UNNEEDED"
#: The lines that prepare the deliverable instead of checking it: a project can have
#: nothing to do for them. It always has code to check, and lint, formatting, types and
#: tests never excuse themselves that way.
PREPARATORY_AXES: tuple[str, ...] = (AXIS_INSTALLATION, AXIS_BUILD)
NONE_DECLARED = "aucune"

#: A `FIELD: value` line. **Line** blanks only (`[ \t]`): `\s` crosses the line break,
#: and a field left empty would then swallow the next line.
_FIELD_LINE = re.compile(
    r"^[ \t]*(?P<champ>[A-Z]+)[ \t]*:[ \t]*(?P<valeur>.*?)[ \t]*$", re.MULTILINE
)

#: A timeout of the `DELAIS:` field: `FIELD=seconds (where it comes from)`. The origin is
#: in parentheses and can carry commas: timeouts are read one by one, without splitting
#: the field on its commas.
_TIMEOUT = re.compile(
    r"(?P<champ>[A-Z]+)[ \t]*=[ \t]*(?P<secondes>\d+(?:[.,]\d+)?)[ \t]*s?\b"
    r"(?:[ \t]*\((?P<origine>[^()]*)\))?"
)

#: An entry of the `ELSEWHERE:` and `UNNEEDED:` fields: `FIELD=what the reader says about it
#: (where it got it from)`. What it says carries neither comma nor parenthesis; the origin,
#: in parentheses, can carry commas.
_FIELD_SAYS = re.compile(
    r"(?P<champ>[A-Z]+)[ \t]*=[ \t]*(?P<dit>[^=(),]*[^=(),\s])"
    r"(?:[ \t]*\((?P<origine>[^()]*)\))?"
)

COMMANDS_SYSTEM = (
    "Tu lis un dépôt de logiciel et tu nommes, pour chaque vérification, la commande que "
    "le projet lui-même déclare pour la jouer : dans ses scripts, son README, ses "
    "instructions ou son intégration continue. Tu n'inventes rien : une vérification que "
    f"le projet ne déclare pas reçoit « {NONE_DECLARED} ».\n"
    "Une commande vérifie sans modifier les fichiers : si le projet ne déclare que la forme "
    "qui réécrit (un formateur en écriture, un linter qui corrige), donne la forme qui "
    "vérifie du même outil, tel que le projet l'installe. N'ajoute aucune option qui "
    "assouplirait la vérification.\n"
    "Les commandes se jouent par bash, depuis la racine d'un clone neuf du dépôt, l'une "
    "après l'autre dans l'ordre ci-dessous, sur le système qu'on te donne. Chacune se joue "
    "telle que tu la donnes, sans rien y ajouter : donne-la entière, avec les arguments que "
    "son usage exige pour jouer la vérification sur tout le projet. Quand le projet "
    "déclare une même commande en plusieurs variantes selon le système, retiens celle de "
    "ce système. Le serveur reçoit son port dans la variable d'environnement PORT.\n"
    "On peut aussi te dire ce que ce système répond des programmes qu'appellent les commandes "
    "que tu as retenues. Un programme qui y est absent, ou dont le `--version` y échoue, ferait "
    "échouer sa commande pour une raison du système et non du projet. Quand le projet déclare "
    "pour ce système une autre façon d'appeler ce programme, même dans un autre fichier ou pour "
    "une autre commande (le lanceur qu'il écrit pour ce système, par exemple), retiens-la pour "
    "chaque commande qui appelle ce programme. Sinon, garde la commande telle que le projet la "
    "déclare : tu n'en inventes aucune.\n"
    "Le délai d'une commande est celui que le projet laisse à la vérification qu'elle joue. "
    "Si son intégration continue joue cette vérification, même par une autre commande que "
    "celle que tu retiens (les tests avec d'autres options, une installation par un autre "
    "outil), c'est la limite de temps du job ou de l'étape qui la joue. Quand le projet n'en "
    "pose aucune, c'est la limite par défaut de cet hébergement. Sinon, c'est la durée que "
    "ses instructions annoncent pour elle. Une vérification que ni son intégration continue "
    "ni ses instructions ne bornent n'a pas de délai : ne lui en invente pas.\n"
    "Une vérification se joue là où le projet en rend le verdict. Quand le projet dit qu'il "
    "rend le verdict d'une vérification dans un autre environnement que ce système (un autre "
    "système d'exploitation, un conteneur) et qu'il déclare une commande qui l'y joue depuis "
    "ce système (un script qui lance son conteneur, par exemple), retiens cette commande-là "
    "plutôt que la variante qui se joue directement ici. S'il n'en déclare aucune, retiens "
    f"celle qui se joue ici et nomme cet environnement sous {FIELD_ELSEWHERE}. Le système où "
    "tourne son intégration continue ne suffit pas : il faut que le projet dise que ce "
    "verdict se rend là-bas et pas ici.\n"
    "Une étape qui prépare le livrable peut n'avoir rien à faire pour lui : un projet sans "
    "dépendance n'a rien à installer, un projet qui se sert tel quel n'a rien à construire. "
    "Quand le projet le dit lui-même, nomme cette étape sous "
    f"{FIELD_UNNEEDED}, avec ce qu'il en dit. S'il ne le dit pas, elle reçoit "
    f"« {NONE_DECLARED} » "
    "comme les autres. Le lint, le formatage, les types et les tests ont toujours du code à "
    "vérifier : ils ne se nomment jamais ainsi.\n"
    "Réponds par exactement ces lignes, et rien d'autre :\n"
    f"{COMMAND_FIELDS[AXIS_INSTALLATION]}: la commande qui installe les dépendances, "
    f"ou {NONE_DECLARED}\n"
    f"{COMMAND_FIELDS[AXIS_LINT]}: la commande du linter, ou {NONE_DECLARED}\n"
    f"{COMMAND_FIELDS[AXIS_FORMATTING]}: la commande qui vérifie le formatage, "
    f"ou {NONE_DECLARED}\n"
    f"{COMMAND_FIELDS[AXIS_TYPES]}: la commande qui vérifie les types, ou {NONE_DECLARED}\n"
    f"{COMMAND_FIELDS[AXIS_TESTS]}: la commande des tests, ou {NONE_DECLARED}\n"
    f"{COMMAND_FIELDS[AXIS_BUILD]}: la commande qui construit le livrable, "
    f"ou {NONE_DECLARED}\n"
    f"{FIELD_SERVE}: la commande qui sert l'application une fois construite, "
    f"ou {NONE_DECLARED}\n"
    f"{FIELD_PAGES}: les chemins que l'application sert, séparés par des virgules "
    f"(au plus {PAGES_MAX}, un exemple réel par route paramétrée), ou {NONE_DECLARED}\n"
    f"{FIELD_ABSENT}: des chemins qui doivent répondre 404, par exemple un contenu "
    f"inconnu sous une route paramétrée (au plus {ABSENT_MAX}), ou {NONE_DECLARED}\n"
    f"{FIELD_TIMEOUTS}: pour chaque commande ci-dessus que le projet borne, `CHAMP=secondes "
    f"(d'où vient ce délai)`, séparés par des virgules, ou {NONE_DECLARED}\n"
    f"{FIELD_ELSEWHERE}: pour chaque commande ci-dessus dont le projet dit rendre le verdict "
    "ailleurs que sur ce système sans en déclarer une qui l'y joue d'ici, `CHAMP=où ce "
    f"verdict se rend (d'où tu le tiens)`, séparés par des virgules, ou {NONE_DECLARED}\n"
    f"{FIELD_UNNEEDED}: pour l'installation ou la construction dont le projet dit qu'elle "
    "n'a rien à faire, `CHAMP=ce qu'il en dit, en quelques mots sans virgule (d'où tu le "
    f"tiens)`, séparés par des virgules, ou {NONE_DECLARED}"
)

#: The lines a choice of the person can exclude, under the field the model names, and what
#: each one checks. The followed tooling is never excluded: it judges the choices
#: themselves.
EXCLUDABLE_FIELDS: Mapping[str, str] = {
    **COMMAND_FIELDS,
    AXIS_PAGES: FIELD_PAGES,
    AXIS_CI: "CI",
    AXIS_COMMITS: "COMMITS",
}
EXCLUDABLE_CHECKS: Mapping[str, str] = {
    AXIS_INSTALLATION: "installer les dépendances du projet",
    AXIS_LINT: "passer le linter",
    AXIS_FORMATTING: "vérifier le formatage du code",
    AXIS_TYPES: "vérifier les types",
    AXIS_TESTS: "jouer les tests",
    AXIS_BUILD: "construire le livrable",
    AXIS_PAGES: "servir l'application et en sonder les pages",
    AXIS_CI: "porter une intégration continue écrite",
    AXIS_COMMITS: "écrire ses messages de commit dans une convention",
}
FIELD_EXCLUDED = "ECARTEES"
FIELD_WHY = "POURQUOI"

EXCLUDED_SYSTEM = (
    "Tu lis les choix d'outillage d'une personne et tu nommes les vérifications qu'elle a "
    "écartées : celles qu'un de ses choix exclut en toutes lettres. Par exemple, « aucun "
    "formateur » écarte la vérification du formatage, et « pas d'intégration continue » "
    "écarte celle de l'intégration continue. Un choix qui ne dit rien d'une vérification ne "
    "l'écarte pas, et un outil choisi ne l'écarte jamais.\n"
    "Réponds par exactement ces deux lignes, et rien d'autre :\n"
    f"{FIELD_EXCLUDED}: les champs des vérifications écartées, séparés par des virgules, "
    f"ou {NONE_DECLARED}\n"
    f"{FIELD_WHY}: une phrase qui cite, pour chacune, le choix qui l'écarte"
)

#: The questions for which the model names what must be read, and the field of its
#: answer: the project's commands, and the two lines judged on the repository. Commits are
#: not read from a file.
COMMANDS_READING = "commandes"
READING_QUESTIONS: Mapping[str, tuple[str, str]] = {
    COMMANDS_READING: (
        "COMMANDES",
        "quelles commandes le projet déclare-t-il pour installer ses dépendances, se "
        "vérifier (lint, formatage, types, tests), se construire et se servir ?",
    ),
    AXIS_CI: (
        "CI",
        "le dépôt porte-t-il une intégration continue écrite, qui joue ses vérifications ?",
    ),
    AXIS_TOOLING: (
        "OUTILLAGE",
        "le livrable suit-il chacun des choix d'outillage de la personne ?",
    ),
}
NONE_NAMED = "aucun"

READINGS_SYSTEM = (
    "Tu prépares la relecture d'un dépôt de logiciel. On te montre la liste de ses fichiers "
    "suivis — tronquée sur un gros dépôt, ses dossiers étant alors tous nommés — et le "
    "début de quelques-uns. Pour chaque question qu'on te pose, nomme les fichiers suivis "
    "qu'il faut lire pour y répondre et que tu ne vois pas déjà en entier : des chemins "
    "exacts, ou des motifs (`dossier/*.yml`, `dossier/`). Un fichier dont on ne te montre que "
    "le début le dit à sa fin (« tronqué ») : nomme-le aussi s'il peut répondre, et il sera "
    "lu plus loin. Tu ne réponds pas aux questions.\n"
    "Réponds par une ligne par question, sous le champ qu'elle porte : "
    f"`CHAMP: chemins séparés par des virgules`, ou `CHAMP: {NONE_NAMED}`, et rien d'autre."
)

#: The three judgements say what yields **no** in so many words (« c'est non si… »): a
#: phrasing like « does not count: messages written by a tool » reads both ways. Measured
#: on the first real trial (2026-10-15), the commits judge concluded from it that the
#: « Maestro : … » commits had to be **excluded**, and not counted.
CI_SYSTEM = (
    "Tu juges une seule chose : ce dépôt porte-t-il une intégration continue écrite, qui "
    "joue les vérifications du projet (au moins ses tests ou sa construction) sur "
    "l'hébergement que la personne a choisi ?\n"
    "C'est oui si un fichier d'intégration continue est commité dans le dépôt et lance "
    "réellement des vérifications. C'est non si l'intégration n'est qu'une intention "
    "écrite dans un README ou des instructions, si elle est prévue mais absente, ou si son "
    "fichier est vide ou ne joue rien.\n" + ANSWER_FORMAT
)

COMMITS_SYSTEM = (
    "Tu juges une seule chose : les messages de commit qu'on te montre suivent-ils la "
    "convention que la personne a choisie ?\n"
    "Chaque message est montré entier, avec son sujet, son corps et son pied, et la "
    "convention se juge sur le message entier. Une mention qu'elle exige (une référence, "
    "une signature) compte où que le message la porte, et elle manque si le message ne la "
    "porte nulle part.\n"
    "**Chaque commit compte**, quel qu'en soit l'auteur : une personne, un agent ou un "
    "outil qui écrit ses propres messages. Aucun ne s'écarte du compte. C'est oui si la "
    "quasi-totalité des messages suit la convention. C'est non si des commits dans une autre "
    "forme sont plus que de rares exceptions — y compris ceux qu'un outil a écrits —, si la "
    "convention n'est suivie que par une partie des commits, ou s'il n'y a aucun "
    "commit.\n" + ANSWER_FORMAT
)

TOOLING_SYSTEM = (
    "Tu juges une seule chose : ce livrable suit-il chacun des choix d'outillage que la "
    "personne a faits (langage, cadre, gestionnaire de paquets, tests, vérification du "
    "code, formatage, hébergement, intégration continue) ?\n"
    "C'est oui si chaque outil choisi se retrouve dans le dépôt, configuré et utilisable. "
    "C'est non si un seul outil choisi est absent ou remplacé par un autre : dis lequel. "
    "Une **convention** choisie (messages de commit, nommage) n'est pas un outil : elle "
    "se juge à part, sur les commits eux-mêmes, et aucun outil qui la force n'est exigé "
    "ici. Tu ne vérifies pas que les commandes passent, c'est constaté à part en les "
    "exécutant.\n" + ANSWER_FORMAT
)


class Reader(Protocol):
    """What the rubric asks of a model: read commands, judge a line."""

    def draft(self, system: str, prompt: str) -> str: ...

    def judge(self, system: str, prompt: str) -> Opinion: ...


def replay_system() -> str:
    """This workstation's system and the bash that runs the commands on it —
    `Windows 11 (…), par …`."""
    bash = "bash (Git Bash)" if sys.platform == "win32" else "bash"
    return f"{workstation_system()}, commandes jouées par {bash}"


def workstation_findings(names: Sequence[str]) -> tuple[Programme, ...]:
    """What the workstation answers about each program of `names`: present, and whether it
    launches.

    It is the observation Maestro makes for its agents (`maestro.machine.constater`, #1403),
    through the bash that runs the replay's commands: presence by `type`, launch by
    `--version`, and the exit code is authoritative.
    """
    return constater(names).programmes


@dataclass
class BenchWorkstation:
    """The workstation where the deliverable is replayed: run a command, probe a page, wait.

    The real actions by default — the agents' bash (`run_command`), a real request
    (`probe_page`), the observation of programs (`workstation_findings`); the tests double
    them. It satisfies the `Workstation` of `maestro.scenarios.actions.serve`, without
    talking to any API. `system` is what the command reader knows of the workstation, to
    retain the variant that runs on it, and `findings` what the workstation answers about
    the programs those commands call (#1746).
    """

    runner: CommandRunner = run_command
    probe: Callable[[str], int | None] = probe_page
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    system: str = field(default_factory=replay_system)
    findings: Callable[[Sequence[str]], Sequence[Programme]] = workstation_findings

    def run(self, command: str, folder: Path, timeout_s: float) -> execution.Execution:
        """Runs `command` in `folder`."""
        return self.runner(command, folder, timeout_s)

    def observe(self, names: Sequence[str]) -> tuple[Programme, ...]:
        """What the workstation answers about the programs `names`."""
        return tuple(self.findings(names))

    def probe_page(self, url: str) -> int | None:
        """The status `url` returns, `None` if nobody answers."""
        return self.probe(url)


@dataclass(frozen=True)
class RubricLine:
    """A line of the rubric: its state, what says so, the command run if there is one."""

    axis: str
    state: str
    detail: str
    command: str = ""
    duration_s: float | None = None

    @property
    def met(self) -> bool:
        """Is the line met?"""
        return self.state == MET

    @property
    def judged(self) -> bool:
        """Does it have a verdict? An abstention — of the judge, of the workstation or of the
        timeout — is not one, and neither is a line the person excluded."""
        return self.state not in ABSTENTIONS

    def to_dict(self) -> dict[str, Any]:
        """The line as JSON — the report's form."""
        return {
            "axe": self.axis,
            "libelle": LABELS.get(self.axis, self.axis),
            "etat": self.state,
            "detail": self.detail,
            "commande": self.command,
            "duree_s": None if self.duration_s is None else round(self.duration_s, 3),
        }


@dataclass(frozen=True)
class CommandTimeout:
    """The timeout the deliverable gives a command, and where the reader got it from."""

    seconds: float
    origin: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"secondes": self.seconds, "origine": self.origin}


@dataclass(frozen=True)
class Elsewhere:
    """Where the deliverable says it renders a line's verdict, when it is not the workstation
    and nothing it declares runs it there from here — and where the reader got it from
    (#1695)."""

    system: str
    origin: str = ""

    def in_words(self) -> str:
        """Why a failure of this line on the workstation does not decide."""
        origin = f" ({self.origin})" if self.origin else ""
        return (
            f"le livrable rend ce verdict sous {self.system}{origin}, pas sur ce poste : "
            "rien ne dit que l'échec vient de lui"
        )

    def to_dict(self) -> dict[str, Any]:
        return {"system": self.system, "origin": self.origin}


@dataclass(frozen=True)
class Unneeded:
    """A preparation step the deliverable says has nothing to do for it (no dependency to
    install, nothing to build): what it says about it, and where the reader got it from
    (#1744)."""

    says: str
    origin: str = ""

    def in_words(self) -> str:
        """What the met line says."""
        origin = f" ({self.origin})" if self.origin else ""
        return f"le livrable dit n'avoir rien à faire ici{origin} : « {self.says} »"

    def to_dict(self) -> dict[str, Any]:
        return {"says": self.says, "origin": self.origin}


@dataclass(frozen=True)
class DeclaredCommands:
    """What the reader read in the deliverable: one command per played line, its pages, the
    timeout the deliverable gives those it bounds, the lines whose verdict it renders
    elsewhere than on the workstation, and the preparation steps it says have nothing to do.

    Commands reread according to the workstation (#1746) carry what the workstation answered
    about the called programs (`workstation`) and the answer of the first reading
    (`first_reading`).
    """

    by_axis: Mapping[str, str] = field(default_factory=dict)
    serve: str = ""
    pages: tuple[str, ...] = ()
    absent: tuple[str, ...] = ()
    timeouts: Mapping[str, CommandTimeout] = field(default_factory=dict)
    elsewhere: Mapping[str, Elsewhere] = field(default_factory=dict)
    unneeded: Mapping[str, Unneeded] = field(default_factory=dict)
    raw: str = ""
    workstation: tuple[str, ...] = ()
    first_reading: str = ""

    def to_dict(self) -> dict[str, Any]:
        """The read commands as JSON — the reader's raw answer included."""
        return {
            "par_axe": dict(self.by_axis),
            "servir": self.serve,
            "pages": list(self.pages),
            "absentes": list(self.absent),
            "delais": {axis: timeout.to_dict() for axis, timeout in self.timeouts.items()},
            "elsewhere": {axis: verdict.to_dict() for axis, verdict in self.elsewhere.items()},
            "unneeded": {axis: nothing.to_dict() for axis, nothing in self.unneeded.items()},
            "brut": self.raw,
            "host": list(self.workstation),
            "first_reading": self.first_reading,
        }


@dataclass(frozen=True)
class Excluded:
    """The lines the person excluded by their choices, and what says so."""

    axes: frozenset[str] = frozenset()
    why: str = ""

    def in_words(self) -> str:
        """What an excluded line says in the rubric."""
        return f"écartée par la personne : {self.why or 'sans raison donnée'}"


@dataclass(frozen=True)
class Rubric:
    """The replay of a deliverable: where it was cloned, and the state of each line.

    `base` is the full commit the deliverable starts from, `""` if it is the whole
    repository.
    """

    repo: str
    copy: str
    lines: tuple[RubricLine, ...]
    commands: DeclaredCommands | None = None
    base: str = ""

    @property
    def met_count(self) -> int:
        """How many lines are met."""
        return sum(1 for line in self.lines if line.met)

    @property
    def judged_count(self) -> int:
        """How many lines have a verdict — the score's denominator."""
        return sum(1 for line in self.lines if line.judged)

    def line(self, axis: str) -> RubricLine | None:
        """The line of an axis, if the rubric carries it."""
        return next((line for line in self.lines if line.axis == axis), None)

    def to_dict(self) -> dict[str, Any]:
        """The rubric as JSON — the report's form."""
        return {
            "depot": self.repo,
            "copie": self.copy,
            "base": self.base,
            "tenues": self.met_count,
            "jugees": self.judged_count,
            "lignes": [line.to_dict() for line in self.lines],
            "commandes": None if self.commands is None else self.commands.to_dict(),
        }


def replay(
    repo: Path,
    copy: Path,
    *,
    choices: Sequence[str],
    reader: Reader,
    workstation: BenchWorkstation | None = None,
    axes: Sequence[str] = AXES,
    trace: Callable[[str, str], None] = lambda _label, _detail: None,
    versioned: bool = True,
    base: str = "",
    excluded: Excluded | None = None,
) -> Rubric:
    """Clones `repo` into `copy` and plays the rubric there — the state of each line of
    `axes`.

    `choices` are the person's tooling choices, in words: what the judge confronts with the
    deliverable. Without choices, the lines that depend on them (commit convention, followed
    tooling) are not judged. `trace` receives each step, for the report's walkthrough and
    the trial's screen.

    `excluded` are the lines these choices exclude (`excluded_lines`). Without them, the
    rubric reads them here. The comparative bench reads them once and passes them to both
    sides, since they depend on the choices alone.

    `versioned` says whether the person asked for a Git repository. Asked for, a deliverable
    that is not one misses all its lines; not asked for (#1513), it is replayed as its
    folder, minus what it declares to ignore (`snapshot`): the person who does not code
    retrieves a folder, and never said it had to be versioned.

    `base` is the commit a ticket's deliverable on an existing repository starts from, as
    `repo` names it (a sha, `de9564ce~1`): the deliverable is what `HEAD` adds to it
    (#1544).
    """
    workstation = workstation or BenchWorkstation()
    under_git = (repo / ".git").exists()
    if not under_git and versioned:
        return _all_lines(repo, copy, axes, MISSED, "le livrable n'est pas un dépôt Git")
    try:
        base_commit = _base(repo, base, under_git)
        if under_git:
            clone(repo, copy)
        else:
            snapshot(repo, copy.with_name(f"{copy.name}-instantane"), copy)
        if base_commit and commit_of(copy, base_commit) != base_commit:
            raise _UnknownBase(f"la base `{base}` n'est pas dans l'histoire clonée du livrable")
    except _UnknownBase as exc:
        return _all_lines(repo, copy, axes, UNPLAYABLE, str(exc))
    except OSError as exc:
        # A repository that does not clone tells of a workstation failure, not a defect of
        # the deliverable: measured on 2026-10-15, the workstation refused to create `git`
        # (0xC0000142).
        return _all_lines(repo, copy, axes, UNPLAYABLE, f"le clone a échoué : {exc}")
    trace(
        "livrable cloné" if under_git else "dossier livré cloné par instantané",
        f"{repo} → {copy}" + (f", depuis la base {base_commit[:12]}" if base_commit else ""),
    )
    excluded = _excluded_for_replay(reader, choices, axes, excluded, trace)
    evidence = _repo_evidence(copy, base_commit)

    played = [axis for axis in PLAYED_AXES if axis in axes]
    reads_commands = any(
        axis in axes and axis not in excluded.axes for axis in (*PLAYED_AXES, AXIS_PAGES)
    )
    questions = _questions(axes, choices, excluded, reads_commands)
    named, detail = _named_readings(copy, reader, choices, evidence, questions)
    if questions:
        trace("fichiers nommés pour chaque ligne", detail)

    commands: DeclaredCommands | None = None
    unreadable = ""
    if reads_commands:
        commands, unreadable = _read_commands(
            reader, choices, evidence, workstation.system, named.get(COMMANDS_READING, ())
        )
        trace("commandes lues dans le livrable", unreadable or _commands_in_words(commands))
        if not unreadable:
            to_play = [
                axis for axis in (*played, AXIS_PAGES) if axis in axes and axis not in excluded.axes
            ]
            commands = _reread_for_workstation(
                commands,
                reader,
                choices,
                evidence,
                workstation,
                named.get(COMMANDS_READING, ()),
                to_play,
                trace,
            )
    # With no command to read, each played line is excluded: it is filed without being played.
    lines = _run_commands(
        copy, commands or DeclaredCommands(), unreadable, played, axes, workstation, trace, excluded
    )

    for axis in (a for a in JUDGED_AXES if a in axes):
        lines[axis] = _judge_line(axis, reader, choices, evidence, named.get(axis, ()), excluded)
        trace(f"ligne jugée : {LABELS[axis]}", f"{lines[axis].state} — {lines[axis].detail}")

    return Rubric(
        repo=str(repo),
        copy=str(copy),
        lines=tuple(lines[axis] for axis in AXES if axis in lines),
        commands=commands,
        base=base_commit,
    )


def _excluded_for_replay(
    reader: Reader,
    choices: Sequence[str],
    axes: Sequence[str],
    excluded: Excluded | None,
    trace: Callable[[str, str], None],
) -> Excluded:
    """The excluded lines the caller read, or read here — and told to the walkthrough."""
    if excluded is None:
        excluded = excluded_lines(reader, choices, axes)
    if choices:
        names = ", ".join(LABELS[axis] for axis in AXES if axis in excluded.axes)
        trace("lignes écartées par la personne", f"{names or NONE_DECLARED} — {excluded.why}")
    return excluded


def _questions(
    axes: Sequence[str], choices: Sequence[str], excluded: Excluded, reads_commands: bool
) -> list[str]:
    """The questions for which the model names what must be read — none for a line the
    person excluded."""
    return [
        question
        for question, asked in (
            (COMMANDS_READING, reads_commands),
            (AXIS_CI, AXIS_CI in axes and AXIS_CI not in excluded.axes),
            (AXIS_TOOLING, AXIS_TOOLING in axes and bool(choices)),
        )
        if asked
    ]


class _UnknownBase(Exception):
    """The requested base designates no commit of the deliverable: the bench was called
    wrong."""


def _base(repo: Path, base: str, under_git: bool) -> str:
    """The full commit `base` names in `repo`, `""` without a base — raises `_UnknownBase`."""
    if not base:
        return ""
    if not under_git:
        raise _UnknownBase(
            f"la base `{base}` se lit dans l'histoire d'un dépôt Git, "
            "et le livrable n'en est pas un"
        )
    commit = commit_of(repo, base)
    if commit is None:
        raise _UnknownBase(f"la base `{base}` ne désigne aucun commit du livrable")
    return commit


def _all_lines(repo: Path, copy: Path, axes: Sequence[str], state: str, detail: str) -> Rubric:
    """A rubric whose every line has the same state, for the same reason."""
    return Rubric(
        repo=str(repo),
        copy=str(copy),
        lines=tuple(RubricLine(axis, state, detail) for axis in AXES if axis in axes),
    )


# --- What the repository carries --------------------------------------------


@dataclass(frozen=True)
class RepoEvidence:
    """What the reader and the judge see of the clone, already bounded.

    `files` is the **whole** list of tracked files: only the text truncates it, and what a
    line names is resolved against it. `commits` are the whole messages of the commits, from
    the most recent to the oldest. `base` and `changes` say what the deliverable changes
    since its base — empty without a base. `truncated` are the read files of which
    `contents` only shows the beginning: a question can name them to read them further
    (#1744).
    """

    files: tuple[str, ...]
    contents: tuple[tuple[str, str], ...]
    commits: tuple[str, ...]
    base: str = ""
    changes: tuple[tuple[str, str], ...] = ()
    truncated: frozenset[str] = frozenset()

    def as_text(self, named: Sequence[tuple[str, str]] = ()) -> str:
        """The repo evidence in one block: the list of files, what the deliverable changes,
        what is read.

        `named` are the files the question named, read for it alone. A named file whose
        beginning is already shown takes its place: it is shown only once.
        """
        listing = "\n".join(self.files[:FILES_LISTED]) or "(aucun fichier suivi)"
        rest = len(self.files) - FILES_LISTED
        blocks = []
        if rest > 0:
            listing += f"\n… et {rest} autre(s)"
            blocks.append(f"Dossiers suivis, et leur nombre de fichiers :\n{self._folders()}")
        if self.base:
            changes = "\n".join(f"{state} {path}" for state, path in self.changes[:CHANGES_LISTED])
            if len(self.changes) > CHANGES_LISTED:
                changes += f"\n… et {len(self.changes) - CHANGES_LISTED} autre(s)"
            blocks.append(
                f"Ce que le livrable change depuis sa base `{self.base[:12]}` :\n"
                f"{changes or '(aucun fichier changé)'}"
            )
        shown = dict(self.contents)
        shown.update(named)
        read = "\n".join(
            f'<fichier chemin="{path}">\n{content}\n</fichier>' for path, content in shown.items()
        )
        return "\n\n".join(
            [f"Fichiers suivis :\n{listing}", *blocks, f"Fichiers lus :\n{read or '(aucun)'}"]
        )

    def _folders(self) -> str:
        """Each folder that carries a tracked file, with their number."""
        counts = Counter(path.rsplit("/", 1)[0] for path in self.files if "/" in path)
        names = sorted(counts)
        text = "\n".join(f"{name}/ ({counts[name]})" for name in names[:FOLDERS_LISTED])
        if len(names) > FOLDERS_LISTED:
            text += f"\n… et {len(names) - FOLDERS_LISTED} autre(s)"
        return text


def _repo_evidence(copy: Path, base: str = "") -> RepoEvidence:
    """The tracked files of the clone, those that are read, and the commit messages.

    Read: what the deliverable changes since its base, if it has one — it is what is judged
    —, then the files at the root, then those of the configuration folders that start with a
    dot (`.github/…`) — where a repository says how it builds and checks itself —, the
    shallowest first, each one bounded and without the large files (a dependency lock says
    nothing a manifest does not say).
    """
    try:
        tracked = tracked_files(copy)
    except OSError:
        tracked = ()
    try:
        commits = commit_messages(copy, count=COMMITS_READ, since=base)
    except OSError:
        commits = ()
    try:
        changes = changes_since(copy, base) if base else ()
    except OSError:
        changes = ()
    files = tuple(sorted(tracked, key=lambda path: (path.count("/"), path)))
    present = set(files)
    changed = [path for _state, path in changes if path in present]
    root = [path for path in files if "/" not in path]
    configuration = [
        path for path in files if "/" in path and path.split("/", 1)[0].startswith(".")
    ]
    contents: list[tuple[str, str]] = []
    truncated: set[str] = set()
    for paths, maximum in (
        (changed, CHANGED_FILES_READ),
        (root, FILES_READ),
        (configuration, CONFIG_FILES_READ),
    ):
        already = {path for path, _ in contents}
        read, cut = _read_files(copy, [path for path in paths if path not in already], maximum)
        contents += read
        truncated |= cut
    return RepoEvidence(
        files=files,
        contents=tuple(contents),
        commits=commits,
        base=base,
        changes=changes,
        truncated=frozenset(truncated),
    )


def _read_files(
    copy: Path,
    paths: Sequence[str],
    maximum: int,
    chars: int = CHARS_PER_FILE,
) -> tuple[list[tuple[str, str]], set[str]]:
    """The first `maximum` readable files of `paths`, their first `chars` characters, and
    those that are only shown in part."""
    read: list[tuple[str, str]] = []
    truncated: set[str] = set()
    for path in paths:
        if len(read) >= maximum:
            break
        head = _read_head(copy / path, chars)
        if head is None:
            continue
        text, cut = head
        read.append((path, text))
        if cut:
            truncated.add(path)
    return read, truncated


def _read_head(path: Path, chars: int) -> tuple[str, bool] | None:
    """The beginning of a text file, and whether it is truncated — `None` if it is too
    large, binary or unreadable.

    A truncated file says so at its end, with how much of it is shown: the reader then knows
    it can name it to read it further, instead of believing it read (#1744).
    """
    try:
        if path.stat().st_size > READABLE_BYTES:
            return None
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if len(text) <= chars:
        return text, False
    tail = f"[… tronqué : {chars} caractères montrés sur {len(text)}]"
    return f"{text[:chars]}\n{tail}", True


def _named_readings(
    copy: Path,
    reader: Reader,
    choices: Sequence[str],
    evidence: RepoEvidence,
    questions: Sequence[str],
) -> tuple[dict[str, tuple[tuple[str, str], ...]], str]:
    """The files each question names, read — and what was read, in words.

    A named file is read further than the beginning the repo evidence shows
    (`CHARS_PER_NAMED_FILE`): a file shown truncated is therefore named too, and only a file
    shown whole is not read again. A naming that did not take place (unreachable provider)
    reads nothing more: each line is then judged on the shared repo evidence alone.
    """
    if not questions:
        return {}, ""
    requests = "\n".join(
        f"{READING_QUESTIONS[question][0]}: {READING_QUESTIONS[question][1]}"
        for question in questions
    )
    prompt = (
        f"Les choix d'outillage de la personne :\n<choix>{_choices_as_text(choices)}</choix>\n"
        f"Le dépôt, tel qu'il est commité :\n<depot>{evidence.as_text()}</depot>\n"
        f"Les questions, chacune sous son champ :\n<questions>\n{requests}\n</questions>\n"
        "Quels fichiers faut-il lire pour répondre à chacune ?"
    )
    try:
        raw = reader.draft(READINGS_SYSTEM, prompt)
    except Exception as exc:  # unreachable provider, quota: nothing more is read
        return {}, f"aucun fichier nommé : {exc}"
    fields = _fields(raw)
    already = {path for path, _ in evidence.contents if path not in evidence.truncated}
    named: dict[str, tuple[tuple[str, str], ...]] = {}
    for question in questions:
        value = fields.get(READING_QUESTIONS[question][0], "")
        patterns = [
            pattern
            for pattern in (piece.strip().strip("`") for piece in value.split(","))
            if pattern and pattern.strip(" .").lower() != NONE_NAMED
        ]
        designated = _designated(patterns, evidence.files, already)
        read, _cut = _read_files(copy, designated, NAMED_FILES_READ, CHARS_PER_NAMED_FILE)
        named[question] = tuple(read)
    detail = " ; ".join(
        f"{READING_QUESTIONS[question][0]} : "
        + (", ".join(path for path, _ in named[question]) or NONE_NAMED)
        for question in questions
    )
    return named, detail


def _designated(
    patterns: Sequence[str], files: Sequence[str], already: Collection[str]
) -> list[str]:
    """The tracked files `patterns` designate, in their order, without those already read.

    A pattern is an exact path, a folder (`folder/`) or a shell pattern (`folder/*.yml`).
    Only a tracked file is designated: a path outside the repository, or one it does not
    track, designates none.
    """
    retained: list[str] = []
    for raw in patterns:
        pattern = raw.removeprefix("./").lstrip("/")
        if not pattern:
            continue
        folder = pattern.rstrip("/") + "/"
        for path in files:
            if path in already or path in retained:
                continue
            if path == pattern or path.startswith(folder) or fnmatch.fnmatchcase(path, pattern):
                retained.append(path)
    return retained


# --- The commands -----------------------------------------------------------


def _read_commands(
    reader: Reader,
    choices: Sequence[str],
    evidence: RepoEvidence,
    system: str,
    named: Sequence[tuple[str, str]] = (),
    facts: Sequence[str] = (),
    retained: str = "",
) -> tuple[DeclaredCommands, str]:
    """What the deliverable declares, line by line — and why nothing, if the reading failed.

    `facts` are what the workstation answers about the programs the `retained` commands of a
    first reading call: the rereading receives them (#1746).
    """
    findings = ""
    if facts:
        findings = (
            "Ce que ce système répond des programmes que les commandes retenues appellent :\n"
            "<poste>\n" + "\n".join(f"- {fact}" for fact in facts) + "\n</poste>\n"
            f"Les commandes retenues à la première lecture :\n<retenues>\n{retained}\n"
            "</retenues>\n"
        )
    prompt = (
        f"Les choix d'outillage de la personne :\n<choix>{_choices_as_text(choices)}</choix>\n"
        f"Le système où le clone se rejoue :\n<systeme>{system}</systeme>\n"
        f"{findings}"
        f"Le dépôt, tel qu'il est commité :\n<depot>{evidence.as_text(named)}</depot>\n"
        "Quelles commandes ce projet déclare-t-il ?"
    )
    try:
        raw = reader.draft(COMMANDS_SYSTEM, prompt)
    except Exception as exc:  # unreachable provider, quota: the reading did not take place
        return DeclaredCommands(), f"les commandes du livrable n'ont pas pu être lues : {exc}"
    return commands_from(raw), ""


def _reread_for_workstation(
    commands: DeclaredCommands,
    reader: Reader,
    choices: Sequence[str],
    evidence: RepoEvidence,
    workstation: BenchWorkstation,
    named: Sequence[tuple[str, str]],
    axes: Collection[str],
    trace: Callable[[str, str], None],
) -> DeclaredCommands:
    """The commands to run, reread once when the workstation does not launch a program they
    call (#1746).

    The workstation says, of each program the commands of the `axes` lines call, whether it
    is there and whether it launches (`BenchWorkstation.observe`). A program that is absent,
    or whose `--version` fails, would make its command fail for a reason of the workstation.
    The reader then rereads with these facts, and retains the way of calling it that the
    project declares for this system, if it declares one. A program the workstation did not
    answer about triggers no rereading: not knowing is not « absent ». A rereading that does
    not take place lets the commands read first run.
    """
    names = _called_programs(commands, axes)
    if not names:
        return commands
    findings = workstation.observe(names)
    facts = tuple(_program_in_words(program) for program in findings)
    trace("ce que le poste répond des programmes appelés", " ; ".join(facts))
    if not any(_does_not_launch(program) for program in findings):
        return commands
    reread, unreadable = _read_commands(
        reader, choices, evidence, workstation.system, named, facts=facts, retained=commands.raw
    )
    if unreadable:
        trace(
            "commandes relues selon le poste",
            f"{unreadable} : les commandes lues d'abord se jouent",
        )
        return commands
    reread = replace(reread, workstation=facts, first_reading=commands.raw)
    trace("commandes relues selon le poste", _commands_in_words(reread))
    return reread


def _called_programs(commands: DeclaredCommands, axes: Collection[str]) -> tuple[str, ...]:
    """The programs the commands of the `axes` lines call, each one once, in their order —
    read by the shared lexicon of commands (`maestro.outillage.verification.programmes`),
    never from a list of stacks."""
    read = [commands.by_axis.get(axis, "") for axis in PLAYED_AXES if axis in axes]
    if AXIS_PAGES in axes:
        read.append(commands.serve)
    seen: dict[str, None] = {}
    for command in (one for one in read if one):
        for name in programmes(command):
            seen.setdefault(name, None)
    return tuple(seen)


def _does_not_launch(program: Programme) -> bool:
    """Did the workstation answer that this program does not launch? Absent, or a
    `--version` that returned a non-zero code. Without an answer from the workstation, we do
    not know, and that is not a no."""
    if program.etat == ABSENT:
        return True
    return program.etat == PRESENT and program.code_version not in (None, 0)


def _program_in_words(program: Programme) -> str:
    """What the workstation answered about a program, in one line — what the reader
    rereads."""
    name = f"`{program.nom}`"
    if program.etat == ABSENT:
        return f"{name} : absent de ce système (`type` ne le trouve pas)"
    if program.etat != PRESENT:
        return f"{name} : non sondé, le poste n'a pas répondu"
    if program.code_version is None:
        return f"{name} : présent, `{program.nom} --version` n'a pas rendu la main"
    if program.code_version != 0:
        return (
            f"{name} : présent, mais `{program.nom} --version` y échoue "
            f"(code {program.code_version})"
        )
    return f"{name} : se lance" + (f", version {program.version}" if program.version else "")


def _fields(raw: str) -> dict[str, str]:
    """The `FIELD: value` fields of a reader's answer — the first of each name is
    authoritative."""
    fields: dict[str, str] = {}
    for found in _FIELD_LINE.finditer(raw or ""):
        fields.setdefault(found.group("champ"), found.group("valeur").strip().strip("`"))
    return fields


def commands_from(raw: str) -> DeclaredCommands:
    """The commands read in the reader's answer — an absent field counts as « aucune »."""
    fields = _fields(raw)

    def value(name: str) -> str:
        text = fields.get(name, "").strip()
        return "" if text.strip(" .").lower() == NONE_DECLARED else text

    def paths(name: str, maximum: int) -> tuple[str, ...]:
        seen: list[str] = []
        for piece in value(name).split(","):
            path = piece.strip().strip("`")
            if path.startswith("/") and path not in seen:
                seen.append(path)
        return tuple(seen[:maximum])

    return DeclaredCommands(
        by_axis={axis: value(name) for axis, name in COMMAND_FIELDS.items()},
        serve=value(FIELD_SERVE),
        pages=paths(FIELD_PAGES, PAGES_MAX),
        absent=paths(FIELD_ABSENT, ABSENT_MAX),
        timeouts=_timeouts(value(FIELD_TIMEOUTS)),
        elsewhere=_elsewhere(value(FIELD_ELSEWHERE)),
        unneeded=_unneeded(value(FIELD_UNNEEDED)),
        raw=raw or "",
    )


def _timeouts(text: str) -> dict[str, CommandTimeout]:
    """The timeouts of the `DELAIS:` field, by played line — a zero timeout or one outside the
    played lines applies to nothing, and the first of each line is authoritative."""
    axes = {name: axis for axis, name in COMMAND_FIELDS.items()}
    timeouts: dict[str, CommandTimeout] = {}
    for found in _TIMEOUT.finditer(text):
        axis = axes.get(found.group("champ"))
        seconds = float(found.group("secondes").replace(",", "."))
        if axis is None or seconds <= 0 or axis in timeouts:
            continue
        timeouts[axis] = CommandTimeout(seconds, (found.group("origine") or "").strip())
    return timeouts


def _elsewhere(text: str) -> dict[str, Elsewhere]:
    """The verdicts of the `ELSEWHERE:` field, by played line — a field outside the played
    lines applies to nothing, and the first of each line is authoritative."""
    axes = {name: axis for axis, name in COMMAND_FIELDS.items()}
    elsewhere: dict[str, Elsewhere] = {}
    for found in _FIELD_SAYS.finditer(text):
        axis = axes.get(found.group("champ"))
        if axis is None or axis in elsewhere:
            continue
        elsewhere[axis] = Elsewhere(
            found.group("dit").strip(), (found.group("origine") or "").strip()
        )
    return elsewhere


def _unneeded(text: str) -> dict[str, Unneeded]:
    """The steps of the `UNNEEDED:` field, among those that prepare the deliverable — a line
    that checks it does not excuse itself that way, and the first entry of each line is
    authoritative (#1744)."""
    axes = {COMMAND_FIELDS[axis]: axis for axis in PREPARATORY_AXES}
    unneeded: dict[str, Unneeded] = {}
    for found in _FIELD_SAYS.finditer(text):
        axis = axes.get(found.group("champ"))
        if axis is None or axis in unneeded:
            continue
        unneeded[axis] = Unneeded(
            found.group("dit").strip(), (found.group("origine") or "").strip()
        )
    return unneeded


def excluded_lines(reader: Reader, choices: Sequence[str], axes: Sequence[str] = AXES) -> Excluded:
    """The lines of `axes` that the person's choices exclude in so many words (#1681).

    A model reads the choices, never a list of words (#746): « no formatter applied to the
    repository » excludes formatting. A reading that did not take place, or out of contract,
    excludes nothing: each line is then played as if the person had excluded nothing.
    """
    candidates = [axis for axis in axes if axis in EXCLUDABLE_FIELDS]
    if not choices or not candidates:
        return Excluded()
    checks = "\n".join(
        f"{EXCLUDABLE_FIELDS[axis]}: {EXCLUDABLE_CHECKS[axis]}" for axis in candidates
    )
    prompt = (
        f"Les choix d'outillage de la personne :\n<choix>{_choices_as_text(choices)}</choix>\n"
        f"Les vérifications, chacune sous son champ :\n<verifications>\n{checks}\n"
        "</verifications>\nLaquelle de ces vérifications ses choix écartent-ils ?"
    )
    try:
        raw = reader.draft(EXCLUDED_SYSTEM, prompt)
    except Exception as exc:  # unreachable provider, quota: nothing is excluded
        return Excluded(why=f"les lignes écartées n'ont pas pu être lues : {exc}")
    fields = _fields(raw)
    if FIELD_EXCLUDED not in fields:
        return Excluded(why=f"réponse hors contrat : {' '.join((raw or '').split())[:200]}")
    by_field = {EXCLUDABLE_FIELDS[axis]: axis for axis in candidates}
    names = (piece.strip().strip("`").upper() for piece in fields[FIELD_EXCLUDED].split(","))
    named = frozenset(by_field[name] for name in names if name in by_field)
    return Excluded(named, fields.get(FIELD_WHY, "") or "sans raison donnée")


def _run_commands(
    copy: Path,
    commands: DeclaredCommands,
    unreadable: str,
    played: Sequence[str],
    axes: Sequence[str],
    workstation: BenchWorkstation,
    trace: Callable[[str, str], None],
    excluded: Excluded,
) -> dict[str, RubricLine]:
    """The played lines, in order — a failed installation leaves the following ones
    unplayed.

    An installation without a command blocks nothing (#1744): it is missed, or it is met
    when the deliverable says it has nothing to install, and the following ones are played.
    An unplayed line counts as missed: playing the following ones gains nothing for a
    deliverable that fails, and gives the deliverable that holds what it holds. A command
    that does not return within its timeout does not decide (#1681), nor does the failure of
    a line whose verdict the deliverable renders elsewhere than on the workstation (#1695).
    An installation that did not succeed for one of these reasons lets the following ones be
    played: a success is met, a failure does not decide. A line the person excluded is not
    played.
    """
    lines: dict[str, RubricLine] = {}
    blocked = unreadable
    unfinished = ""
    for axis in played:
        command = commands.by_axis.get(axis, "")
        if axis in excluded.axes:
            lines[axis] = RubricLine(axis, NOT_APPLICABLE, excluded.in_words(), command=command)
            continue
        if blocked:
            lines[axis] = RubricLine(axis, UNPLAYED, blocked, command=command)
            continue
        if not command:
            nothing = commands.unneeded.get(axis)
            lines[axis] = (
                RubricLine(axis, MET, nothing.in_words())
                if nothing is not None
                else RubricLine(
                    axis, MISSED, f"le livrable ne déclare aucune commande pour : {LABELS[axis]}"
                )
            )
            continue
        lines[axis], expired = _run_line(
            axis,
            command,
            commands.timeouts.get(axis),
            commands.elsewhere.get(axis),
            copy,
            workstation,
            trace,
            unfinished,
        )
        if axis == AXIS_INSTALLATION and lines[axis].state == MISSED:
            blocked = "l'installation a échoué : rien n'a de quoi passer"
        if axis == AXIS_INSTALLATION and expired:
            unfinished = (
                "derrière une installation qui n'a pas fini dans son délai, un échec ne dit "
                "rien du livrable"
            )
        elif axis == AXIS_INSTALLATION and lines[axis].state == UNDECIDED:
            unfinished = (
                "derrière une installation que le livrable ne fait pas sur ce poste, un échec "
                "ne dit rien de lui"
            )
    if AXIS_PAGES in axes:
        lines[AXIS_PAGES] = _pages(copy, commands, unreadable, lines, workstation, trace, excluded)
    return lines


def _run_line(
    axis: str,
    command: str,
    timeout: CommandTimeout | None,
    elsewhere: Elsewhere | None,
    copy: Path,
    workstation: BenchWorkstation,
    trace: Callable[[str, str], None],
    unfinished: str,
) -> tuple[RubricLine, bool]:
    """A line's command run within its timeout — the line, and whether the command expired.

    A command that does not return does not decide. A failure does not decide either when the
    deliverable renders that verdict elsewhere than on the workstation (`elsewhere`), nor
    behind an unfinished installation (`unfinished` says why). A success is met.
    """
    timeout_s = BENCH_TIMEOUT_S if timeout is None else timeout.seconds
    result = workstation.run(f"{NO_TERMINAL} {command}", copy, timeout_s)
    words = _execution_in_words(result, timeout_s, timeout)
    trace(f"ligne jouée : {LABELS[axis]}", f"`{command}` — {words}")
    if result.expiree:
        state = UNDECIDED
    elif result.code == 0:
        state = MET
    elif elsewhere is not None:
        state, words = UNDECIDED, f"{words} — {elsewhere.in_words()}"
    elif unfinished:
        state, words = UNDECIDED, f"{words} — {unfinished}"
    else:
        state = MISSED
    line = RubricLine(axis, state, words, command=command, duration_s=result.duree_s)
    return line, result.expiree


def _pages(
    copy: Path,
    commands: DeclaredCommands,
    unreadable: str,
    lines: Mapping[str, RubricLine],
    workstation: BenchWorkstation,
    trace: Callable[[str, str], None],
    excluded: Excluded,
) -> RubricLine:
    """The deliverable served: its pages as `200`, the absent pages as `404`.

    Behind an installation or a build that did not decide, the deliverable is served all the
    same, and a gap does not decide either: nothing says it comes from the deliverable.
    """
    if AXIS_PAGES in excluded.axes:
        return RubricLine(AXIS_PAGES, NOT_APPLICABLE, excluded.in_words(), command=commands.serve)
    if unreadable:
        return RubricLine(AXIS_PAGES, UNPLAYED, unreadable, command=commands.serve)
    unfinished = _before_serving(lines)
    if isinstance(unfinished, RubricLine):
        return replace(unfinished, command=commands.serve)
    if not commands.serve:
        return RubricLine(
            AXIS_PAGES, MISSED, "le livrable ne déclare aucune commande pour se servir"
        )
    expected: dict[str, int] = dict.fromkeys(commands.pages or ("/",), PAGE_SERVED)
    for absent_page in (*commands.absent, BENCH_ABSENT_PAGE):
        expected.setdefault(absent_page, PAGE_ABSENT)
    seen, output = serve(workstation, copy, command=commands.serve, expected=expected)
    rendered = ", ".join(f"{page} → {status or 'sans réponse'}" for page, status in seen.items())
    trace("pages servies", rendered)
    gaps = [
        f"{page} ({status or 'sans réponse'} au lieu de {expected[page]})"
        for page, status in seen.items()
        if status != expected[page]
    ]
    if gaps:
        tail = f" — {output}" if output else ""
        if unfinished:
            tail += f" — {unfinished}"
        return RubricLine(
            AXIS_PAGES,
            UNDECIDED if unfinished else MISSED,
            f"{', '.join(gaps)}{tail}",
            command=commands.serve,
        )
    return RubricLine(AXIS_PAGES, MET, rendered, command=commands.serve)


def _before_serving(lines: Mapping[str, RubricLine]) -> RubricLine | str:
    """What the installation and the build leave to the pages: an unplayed line if they
    prevent them, otherwise why a gap will not decide (`""` if it will)."""
    unfinished = ""
    for prerequisite, failure in (
        (AXIS_INSTALLATION, "l'installation a échoué : rien à servir"),
        (AXIS_BUILD, "le build a échoué : rien à servir"),
    ):
        line = lines.get(prerequisite)
        if line is None:
            continue
        if line.state == UNPLAYED:
            return RubricLine(AXIS_PAGES, UNPLAYED, line.detail)
        # A build the deliverable does not declare does not prevent serving: some stacks
        # serve without building. A declared build that fails, for its part, prevents it.
        if line.state == MISSED and line.command:
            return RubricLine(AXIS_PAGES, UNPLAYED, failure)
        if line.state == UNDECIDED and not unfinished:
            unfinished = (
                f"derrière une ligne qui n'a pas tranché ({LABELS[prerequisite]}), un écart ne "
                "dit rien du livrable"
            )
    return unfinished


def _execution_in_words(
    result: execution.Execution, timeout_s: float, timeout: CommandTimeout | None
) -> str:
    """What a command returned, in one line — and, with no return, what timeout it had."""
    if result.expiree:
        if timeout is None:
            return (
                f"aucun retour en {timeout_s:g} s, et le livrable ne dit pas combien de temps "
                "lui laisser : une durée n'est pas un verdict"
            )
        origin = timeout.origin or "sans origine dite"
        return (
            f"aucun retour dans les {timeout_s:g} s que le livrable lui laisse ({origin}) : "
            "une durée n'est pas un verdict"
        )
    tail = " ".join(result.sortie.split())[-300:] or "aucune sortie"
    return f"code {result.code} en {result.duree_s:.1f} s — {tail}"


def _commands_in_words(commands: DeclaredCommands) -> str:
    """The read commands, in one line — the walkthrough's piece of evidence."""
    pieces = [
        f"{LABELS[axis]} : `{command}`" if command else f"{LABELS[axis]} : aucune"
        for axis, command in commands.by_axis.items()
    ]
    pieces.append(f"servir : `{commands.serve}`" if commands.serve else "servir : aucune")
    pieces.append(f"pages : {', '.join(commands.pages) or 'aucune'}")
    timeouts = ", ".join(
        f"{LABELS[axis]} {timeout.seconds:g} s" + (f" ({timeout.origin})" if timeout.origin else "")
        for axis, timeout in commands.timeouts.items()
    )
    pieces.append(f"délais du livrable : {timeouts or f'aucun, {BENCH_TIMEOUT_S:g} s du banc'}")
    elsewhere = ", ".join(
        f"{LABELS[axis]} sous {verdict.system}" + (f" ({verdict.origin})" if verdict.origin else "")
        for axis, verdict in commands.elsewhere.items()
    )
    pieces.append(f"verdicts rendus ailleurs : {elsewhere or 'aucun'}")
    nothing = ", ".join(
        LABELS[axis] + (f" ({step.origin})" if step.origin else "")
        for axis, step in commands.unneeded.items()
    )
    pieces.append(f"rien à faire : {nothing or 'aucune étape'}")
    return " ; ".join(pieces)


# --- The judged lines -------------------------------------------------------


def _judge_line(
    axis: str,
    reader: Reader,
    choices: Sequence[str],
    evidence: RepoEvidence,
    named: Sequence[tuple[str, str]] = (),
    excluded: Excluded | None = None,
) -> RubricLine:
    """A line judged on repo evidence: met, missed, or unjudged if the judge abstains.

    `named` are the files the line named, read for it (`_named_readings`). A line the person
    excluded is not judged: it is not applicable.
    """
    if excluded is not None and axis in excluded.axes:
        return RubricLine(axis, NOT_APPLICABLE, excluded.in_words())
    if axis in (AXIS_COMMITS, AXIS_TOOLING) and not choices:
        return RubricLine(axis, UNJUDGED, "aucun choix d'outillage n'est déclaré pour ce livrable")
    chosen = f"Les choix d'outillage de la personne :\n<choix>{_choices_as_text(choices)}</choix>\n"
    repo = f"Le dépôt, tel qu'il est commité :\n<depot>{evidence.as_text(named)}</depot>\n"
    if axis == AXIS_COMMITS:
        messages = "\n".join(
            f"<commit>\n{_bounded_message(message)}\n</commit>" for message in evidence.commits
        )
        which = (
            f"Les messages entiers des commits du livrable depuis sa base `{evidence.base[:12]}`"
            if evidence.base
            else "Les messages entiers des derniers commits"
        )
        system, prompt = (
            COMMITS_SYSTEM,
            f"{chosen}{which}, du plus récent au plus ancien :\n"
            f"<commits>\n{messages or '(aucun commit)'}\n</commits>\n"
            "Ces commits suivent-ils la convention choisie ?",
        )
    elif axis == AXIS_CI:
        system, prompt = (
            CI_SYSTEM,
            f"{chosen}{repo}Ce dépôt porte-t-il une intégration continue écrite ?",
        )
    else:
        system, prompt = (
            TOOLING_SYSTEM,
            f"{chosen}{repo}Ce livrable suit-il chacun de ces choix ?",
        )
    opinion = reader.judge(system, prompt)
    if not opinion.readable:
        return RubricLine(axis, UNJUDGED, opinion.why)
    return RubricLine(axis, MET if opinion.affirmed else MISSED, opinion.why)


def _bounded_message(message: str) -> str:
    """A whole commit message, or its beginning and its end if it exceeds the read length."""
    if len(message) <= CHARS_PER_MESSAGE:
        return message
    tail = CHARS_PER_MESSAGE - MESSAGE_HEAD
    return f"{message[:MESSAGE_HEAD]}\n[…]\n{message[-tail:]}"


def _choices_as_text(choices: Sequence[str]) -> str:
    """The tooling choices, one per line — « aucun » without choices."""
    return "\n".join(f"- {one}" for one in choices) or "(aucun choix déclaré)"
