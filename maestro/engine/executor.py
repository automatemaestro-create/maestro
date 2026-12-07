"""Exécution d'une tâche assignée — la brique que la boucle délègue (tickets #6, #41).

Isole de la boucle d'orchestration (`maestro.engine.loop`) tout ce qui concerne
l'exécution d'**une** tâche : routage vers l'agent compétent, garde-fous (#9),
production du livrable (runtime outillé ou appel texte), mesure d'usage (#8),
**fusion du travail dans le projet** (#705) et consignation au journal. La
boucle, elle, ne garde que l'ordonnancement (plan, dépendances, parallélisme) et
l'agrégation.

C'est ici que « solder une tâche » a lieu, donc ici que la branche
`maestro/<tâche>` rejoint la branche de travail du projet dès que la tâche
réussit (`_fusionne_dans_le_projet`) : le geste était écrit depuis #227 et
n'avait aucun appelant en production. Ce module ne le réimplémente pas — il le
**demande**, au seul instant où le verdict est connu et où la tâche suivante
n'a pas encore monté son worktree.

Et une tâche dont le travail n'entre pas n'est pas terminée (#1548) : la
livraison est confrontée à la base pendant que l'espace est ouvert, et un
conflit revient à l'agent qui l'intègre (`_ConfrontationALaBase`) ; ce que la
fusion refuse encore fait de la tâche un échec rattrapable
(`_livree_hors_du_projet`).

Et c'est ici que se joue le **régime d'accord humain** de cette écriture continue
(#706) : **un accord par run et par projet**, demandé à la **première** fusion —
diff sous les yeux, par le validateur de toujours (EF-08) — et valant pour toutes
les fusions suivantes du run dans ce projet, refus compris (`_accord_de_fusion`).
Pas un accord par tâche (cinq tâches feraient cinq attentes humaines, et une
fusion en attente retient tout ce qui dépend de la tâche : la branche de base n'a
pas avancé), pas une propriété du projet (un accord donné hors de tout run porte
sur rien de vu, et le `vcs` d'un projet est détecté, jamais déclaré), pas rien du
tout (ce serait écrire chez l'utilisateur sans qu'il l'ait accordé une seule
fois — l'objection que le ticket nomme). Un accord **non rendu** ne perd rien :
la branche `maestro/<tâche>` n'est jamais supprimée, l'étape `:fusion` la nomme
avec le geste de rattrapage, et la Control Tower montre l'attente (#571) puis
l'issue.

Cette frontière est **injectable** (`TaskExecutor`) : c'est elle qui permet de
remplacer l'exécution en process (`LocalExecutor`, comportement historique) par une
exécution **distribuée** via la file de tâches (ticket #41,
`maestro.queue.CeleryExecutor`) sans toucher à la boucle. Le contrat est identique
des deux côtés : `execute` ne lève jamais — un échec (routage, garde-fou,
exécution, transport) devient un `TaskResult` en échec, consigné au journal.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Collection,
    Mapping,
    Sequence,
)
from contextlib import (
    AbstractAsyncContextManager,
    AbstractContextManager,
    asynccontextmanager,
    nullcontext,
)
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, perf_counter
from typing import Any, Protocol

from maestro.agents.accords import Accord
from maestro.agents.capacity import CapacityStore, InstancesDerivees, JaugeInstances
from maestro.agents.catalog import GABARITS_DU_CODE, MODELE_EXECUTANT_DEFAUT, Agent
from maestro.agents.fiche_outillee import runtime_outille
from maestro.agents.mcp import McpStore, ServeurMcp
from maestro.agents.mcp_registry import RegistreMcp
from maestro.agents.permissions import (
    DecisionOutil,
    PermissionStore,
    PolitiqueOutils,
    Verdict,
)
from maestro.agents.playbooks import PlaybookStore, PlaybookVersion
from maestro.agents.runtime import AgentRuntime, AttenteReprise
from maestro.agents.secrets import SecretStore
from maestro.agents.store import AgentStore, catalogue_du_projet
from maestro.config import Settings, load_settings
from maestro.decideur import Decideur
from maestro.decision_humaine import avec_consignes, consigne_de
from maestro.deliberation import (
    CreditArbitrage,
    Deliberation,
    MemoireArbitrage,
    cle_acte,
)
from maestro.detail_tache import (
    EtapeTache,
    SuiviChecklist,
    consigne_detail,
    phrase_checklist_sans_releve,
    phrase_ecart_checklist,
)
from maestro.engine.cadence import (
    CAUSE_INSTANCES,
    STATUT_UNE_A_UNE,
    Cadence,
    consigne_cadence,
)
from maestro.engine.guardrails import (
    ORIGINE_AGENT,
    ORIGINE_POLITIQUE,
    DemandeValidation,
    Guardrails,
    RefusParDefaut,
    detail_accorde,
)
from maestro.engine.limite import (
    AttenteLimite,
    LimiteDuRun,
    RendezVousLimite,
    phrase_de_la_limite,
)
from maestro.engine.plafond import (
    STATUT_TACHE_SUSPENDUE,
    SUFFIXE_ETAPE_PLAFOND,
    Plafonds,
)
from maestro.engine.questions import (
    VERBE_QUESTION,
    ArbitreQuestion,
    DemandeQuestion,
    identifiant_question,
)
from maestro.engine.recette import (
    RecetteDuRun,
    chemin_de_la_recette,
    constats_anterieurs,
    ecrire_dans_le_projet,
    recette_non_jouee,
    recetter,
)
from maestro.engine.retry import PolitiqueRelance, est_transitoire
from maestro.engine.text_fallback import (
    TEXT_FALLBACK_STEP_NAME,
    text_fallback_refused,
    text_fallback_request,
    text_fallback_sentence,
)
from maestro.engine.verification import (
    SUFFIXE_ETAPE_VERIFICATION,
    Amont,
    ConstatAnterieur,
    Livraison,
    LivraisonNonTenue,
    LivraisonNonVerifiee,
    Recette,
    Renvoi,
    VerificateurTaches,
)
from maestro.engine.verification import Verdict as VerdictVerification
from maestro.machine import Machine, constater, programmes_de_l_outillage
from maestro.messaging.mailbox import (
    MESSAGE_NOTIFICATION,
    AgentMessage,
    Mailbox,
    record_message,
)
from maestro.orchestrator.schema import Brief, Task
from maestro.outillage.contexte import outillage_du_projet
from maestro.prerequis import PrerequisManquant, prerequis_du_mcp, prerequis_du_role
from maestro.projects.apply import (
    ApplyRejected,
    ProjectDiff,
    apply_diff,
    branch_subjects,
    check_perimeter,
    work_diff,
)
from maestro.projects.commits import CommitDrafter
from maestro.projects.model import Project
from maestro.projects.root import RootRejected, validate_root
from maestro.projects.store import ProjectStore
from maestro.providers.activite import PERIODE_ACTIVITE_S
from maestro.providers.arbitrage import Arbitre, ArbitreActe, BornesArbitrage
from maestro.providers.base import (
    LimiteUsageAtteinte,
    McpServerUnavailable,
    ModelProvider,
    serves_tools,
    stderr_de,
)
from maestro.providers.courrier import Courrier
from maestro.providers.question import Questionneur
from maestro.router.classifier import TaskClassifier
from maestro.router.router import Router
from maestro.sandbox import (
    ConflitAvecLaBase,
    LieuSansTrace,
    ProducedFile,
    branche_de_tache,
    conflit_avec_la_base,
    etat_de_la_branche,
)
from maestro.sandbox.confinement import ReleveConfinement
from maestro.sandbox.en_place import portee_de
from maestro.sandbox.projet import empreinte_du_livrable
from maestro.sandbox.verification import (
    CopieImpossible,
    MiroirDeVerification,
    RegistreDesMiroirs,
    miroir_de_verification,
)
from maestro.team.gap import MissingRole, missing_role
from maestro.team.proposal import EXECUTION_TOOL
from maestro.telemetry import (
    STEP_ACCEPTANCE,
    STEP_VERSIONS,
    RunJournal,
    RunSpendRecorder,
    SpendingCap,
    SpendingCapExceeded,
    StepUsage,
    collect_usage,
    current_usage,
    run_spend_channel,
)

#: Statuts terminaux d'une tâche, alignés sur la machine à états (docs/03 §3).
#: `bloquee` (#43) : la tâche n'a jamais été exécutée ni mise en file, une de ses
#: dépendances ayant échoué (ou été bloquée en cascade).
STATUT_TERMINEE = "terminee"
STATUT_ECHEC = "echec"
STATUT_BLOQUEE = "bloquee"

#: Statut *non terminal* d'une tâche en train de s'exécuter (docs/03 §3) — celui
#: que porte l'événement de début (#98) : la colonne « En cours » du Kanban.
STATUT_EN_COURS = "en_cours"

#: Statut *non terminal* d'une tâche **suspendue sur un humain** (docs/03 §3,
#: « Attente humaine » à l'écran). La machine à états le nommait depuis toujours,
#: et la Control Tower le range déjà « en cours » (`progression.py`, le Kanban, la
#: frise) ; le moteur l'émet depuis #1181, sur la tâche à qui il manque un
#: prérequis que le fil propose (`LocalExecutor(suspendre_sur_prerequis=...)`).
#: La tâche n'échoue pas : elle attend qu'on lui donne ce qui manque, puis
#: reprend — sa carte repasse « en cours » au début de la reprise.
STATUT_EN_ATTENTE_VALIDATION = "en_attente_validation"

#: Suffixe des étapes de relance au journal (#91) : `<task.id>:relance`, une par
#: relance déclenchée — le pont Control Tower les mue en activités d'agent.
SUFFIXE_ETAPE_RELANCE = ":relance"

#: Suffixe des étapes de début d'exécution au journal (#98) : `<task.id>:debut`,
#: une par tentative — le pont Control Tower les mue en statuts `en_cours`.
SUFFIXE_ETAPE_DEBUT = ":debut"

#: Suffixe des étapes de refus d'outil au journal (#110) : `<task.id>:refus-outil`,
#: une par violation de la politique allow/deny — le pont Control Tower les mue
#: en activités d'agent. Le refus est propre : la tâche poursuit son cours.
SUFFIXE_ETAPE_REFUS = ":refus-outil"

#: Statut des étapes de refus d'outil (#110) — aligné sur le vocabulaire des
#: étapes annexes (`:validation` porte approuve/refuse) mais distinct : ici
#: c'est un appel d'outil qui est refusé, pas la tâche.
STATUT_REFUS_OUTIL = "refus_outil"

#: Statut des étapes d'**arbitrage** d'outil (#583) — même étape `:refus-outil`,
#: statut à part, et c'est la seule chose qui les sépare à l'écran.
#:
#: Il fallait le distinguer parce que le fil rend `refus_outil` par « <agent>
#: s'est vu refuser un outil », phrase **fausse** sur les deux tiers des issues
#: d'un arbitrage : un appel approuvé par une personne n'a pas été refusé, et un
#: appel écarté faute de décision ne l'a pas été non plus — sa demande est encore
#: en attente. Le motif, lui, dit laquelle des trois issues c'est
#: (`maestro.providers.arbitrage`), et c'est le `detail` que le fil affiche.
#:
#: Le **suffixe d'étape ne change pas** (`:refus-outil`) : le pont range déjà ces
#: étapes en activité d'agent sans les faire changer de colonne, et lui en donner
#: un second à connaître ferait deux vocabulaires à tenir d'accord pour une
#: distinction que le statut porte très bien.
STATUT_ARBITRAGE_OUTIL = "arbitrage_outil"

#: Suffixe des étapes de validation humaine au journal (#9) : `<task.id>:validation`.
#: Constante depuis #582, où ce suffixe a gagné un **second producteur** —
#: l'arbitrage demandé par l'agent lui-même : deux endroits qui composent le même
#: nom d'étape sont deux endroits à tenir d'accord, et le pont les reconnaît par
#: ce suffixe (`maestro.controltower.bridge`).
SUFFIXE_ETAPE_VALIDATION = ":validation"

#: Statuts d'une étape `:validation` — le vocabulaire de l'entité APPROVAL
#: (docs/03), commun aux deux producteurs : la classification d'une tâche
#: sensible et la demande de l'agent (#582) se lisent au même endroit avec les
#: mêmes mots. Ce qui les distingue est la **provenance** de la demande
#: (`maestro.engine.guardrails.ORIGINE_*`), jamais son issue.
STATUT_VALIDATION_APPROUVE = "approuve"
STATUT_VALIDATION_REFUSE = "refuse"

#: Suffixe des étapes d'activité au journal (#479) : `<task.id>:activite`, une
#: par salve publiée par le fournisseur pendant que la tâche tourne — le pont
#: Control Tower les mue en activités d'agent, comme `:relance` et
#: `:refus-outil`.
#:
#: C'est la **seule** étape du journal qui soit émise *pendant* une tâche plutôt
#: qu'à un de ses jalons : `:debut` ouvre, l'étape nue solde, et entre les deux
#: il n'y avait rien, quelle que soit la durée. Elle emprunte le canal existant
#: (journal → pont #46 → bus) et n'en ouvre aucun second : ce qui manquait
#: n'était pas un transport, c'était quelque chose à transporter.
SUFFIXE_ETAPE_ACTIVITE = ":activite"

#: Statut des étapes d'activité (#479) — un mot à lui, et c'est délibéré.
#:
#: Réutiliser `en_cours` était tentant (la tâche *est* en cours) mais rendait la
#: ligne fausse à l'écran : le fil habille un `en_cours` d'activité en « dev —
#: <titre de la tâche> en cours », c'est-à-dire qu'il redit ce que la carte du
#: Kanban montre déjà et **tait la salve**, seule information que la ligne
#: apporte. Un statut à part permet au fil de rendre le geste lui-même, ce que
#: le critère « l'écran montre l'activité en cours pendant qu'elle dure »
#: demande — sans quoi on aurait ajouté du trafic sans lever le silence.
#:
#: Il ne déplace aucune carte : le pont range ces étapes en `agent.activite`, que
#: la projection n'utilise que pour rafraîchir la dernière activité de l'agent
#: (`_applique_activite`) — jamais le statut d'une tâche.
STATUT_ACTIVITE = "activite"

#: Statut of the activity line that names an agreed **text fallback** (#1759): the task
#: runs on a provider that cannot act, and the person accepted a text-only deliverable.
#: Its own word so that the thread and the run view name it, rather than reading it as
#: one more gesture of the agent.
STATUT_TEXT_FALLBACK = "text_fallback"

#: Statut des **relevés d'usage** d'une tâche en cours (#835) — `<task.id>:usage`,
#: le suffixe vivant avec le format de ligne (`maestro.telemetry.journal`,
#: `SUFFIXE_ETAPE_USAGE`) et non ici : c'est le journal qui l'émet
#: (`RunJournal.releve`), le moteur ne le compose pas. Un mot à lui, pour la
#: raison de `STATUT_ACTIVITE` :
#: `en_cours` ferait redire au fil ce que le Kanban montre déjà, et la seule
#: information de la ligne est **ce qui a été consommé**.
#:
#: Le relevé est la seconde étape émise *pendant* une tâche — la salve d'activité
#: (#479) dit ce que l'agent **fait**, le relevé dit ce qu'il **dépense** —, et
#: elle emprunte le même canal (journal → pont #46 → bus). Ce qui la distingue de
#: tout le reste du journal : elle porte un **cumul**, jamais une part, et c'est
#: pourquoi `RunJournal.releve` l'émet sans la conserver — voir là-bas.
STATUT_USAGE = "usage"

#: Fenêtre minimale entre deux relevés d'usage d'une même tâche (#835) : celle
#: des salves d'activité, et non une seconde cadence à régler — les deux disent
#: « la tâche vit » et n'ont aucune raison de battre à des rythmes différents.
#: Un relevé sauté ne perd rien : le suivant porte le cumul, et l'étape finale
#: solde tout. Le **premier** relevé d'une tentative part sans attendre.
PERIODE_RELEVE_S = PERIODE_ACTIVITE_S

#: Suffixe des étapes de **blocage déclaré par l'agent** (#719) :
#: `<task.id>:blocage`, une par appel de `signaler_blocage`
#: (`maestro.providers.blocage`) — le pont Control Tower les mue en événements
#: `tache.blocage`.
#:
#: ⚠ À ne pas confondre avec le blocage **hérité** de #43
#: (`maestro.engine.loop._consigne_blocage`), qui porte `STATUT_BLOQUEE` sur une
#: tâche que rien n'a jamais exécutée parce qu'une dépendance a échoué. Les deux
#: mots se ressemblent et disent le contraire l'un de l'autre : là-bas la tâche
#: est morte avant de commencer, ici **l'agent travaille et parle**.
#:
#: C'est pourquoi c'est une étape annexe et jamais un statut de tâche : docs/31
#: §3.4 **refuse** à un agent le droit de changer son propre statut, précisément
#: parce qu'un « bloquée » posé par lui condamnerait tout son aval par la cascade
#: de #43 alors qu'il peut encore aboutir. Il déclare ce qu'il **subit**, il ne
#: décide pas de son sort.
SUFFIXE_ETAPE_BLOCAGE = ":blocage"

#: Statut des étapes de blocage déclaré (#719) — un mot à lui, et il ne pouvait
#: pas être `bloquee`.
#:
#: `bloquee` est le statut de tâche de docs/03 §3, celui de la cascade de #43 :
#: le porter ici ferait lire « cette tâche est morte » là où la vérité est « son
#: agent bute et le dit, en travaillant encore ». La frise le rend tel quel
#: (`maestro.controltower.frise`), et une ligne qui annoncerait un abandon au
#: moment précis où quelqu'un demande de l'aide serait pire que le silence
#: qu'elle remplace.
#:
#: Il ne déplace aucune carte : le pont range ces étapes sous `tache.blocage`,
#: que la projection n'utilise que pour rafraîchir la dernière activité de
#: l'agent — jamais le statut d'une tâche.
STATUT_BLOCAGE_SIGNALE = "blocage_signale"

#: L'acteur au nom duquel le moteur consigne ce qu'il fait **lui-même**, sans
#: agent : la planification et le cadrage (`maestro.engine.loop`), et le rôle
#: manquant (#1041). Les deux mots vivaient en littéraux à quatre endroits de la
#: boucle ; ils sont ici pour que le rôle manquant n'en ajoute pas un cinquième.
#:
#: ⚠ Ce sont les mêmes que `ACTEUR_RUN`/`ROLE_RUN` de
#: `maestro.controltower.events`, et ils le restent : la Control Tower les écrit
#: de son côté (cycle de vie d'un run, hôte détaché) et le moteur du sien, sans
#: que l'un importe l'autre — la couche basse de la Control Tower n'importe pas le
#: moteur, et le moteur ne connaît pas la Control Tower. Deux mots à tenir
#: d'accord entre deux couches qui ne se voient pas, plutôt qu'un import qui
#: fermerait un cycle.
ACTEUR_ORCHESTRATEUR = "orchestrateur"
ROLE_ORCHESTRATEUR = "Orchestrateur"

#: Suffixe des étapes de **rôle manquant** (#1041) : `<task.id>:manque`, écrite au
#: routage quand aucun rôle de l'équipe du projet ne couvre les compétences de la
#: tâche. Le pont (`maestro.controltower.bridge`) la range sous `tache.blocage`.
#:
#: ⚠ Elle emprunte ce type-là sans être un blocage déclaré : ce n'est pas un agent
#: qui parle — il n'y en a aucun —, c'est le routage qui constate. Le type est
#: partagé parce que le **fait** l'est : *ça ne peut pas avancer, et il faut
#: quelqu'un*. Un type de plus n'aurait rien ajouté à ce que la frise (#355), la
#: projection et le fil en font déjà, et aurait demandé à chacun de traiter à
#: l'identique deux mots pour une seule chose. Le `statut` les distingue.
#:
#: Elle ne déplace aucune carte, et c'est ici sans ambiguïté : la tâche part de
#: toute façon en échec « à assigner » juste après, par sa propre ligne. Celle-ci
#: ne redit pas cet échec — elle nomme **le rôle qui manque**, que rien d'autre ne
#: sait dire.
SUFFIXE_ETAPE_MANQUE = ":manque"

#: Statut des étapes de rôle manquant (#1041). Un mot à lui, et il ne pouvait être
#: ni `bloquee` — la tâche n'est pas à l'aval d'un échec, c'est elle qu'on ne sait
#: pas prendre — ni `blocage_signale`, qui dit « son agent bute en travaillant
#: encore » alors qu'ici personne n'a commencé.
STATUT_ROLE_MANQUANT = "role_manquant"

#: Le rôle que porte le résultat d'une tâche **que personne n'a prise** — le repli
#: explicite du routage (#42). Nommé parce qu'il a un lecteur de plus que son
#: écrivain depuis #1146 : l'étape `:fusion` doit savoir qu'aucun agent n'a
#: tourné, faute de quoi elle racontait « ce que l'agent a écrit avant d'échouer »
#: sur une tâche où il n'y avait pas d'agent du tout.
ROLE_A_ASSIGNER = "à assigner"

#: Suffixe des étapes de **question posée par l'agent** (#1023) :
#: `<task.id>:question`, une par appel de `poser_une_question`
#: (`maestro.providers.question`) une fois l'échange **soldé** — réponse reçue ou
#: reprise sur hypothèse. Le pont Control Tower les range en activité d'agent,
#: comme `:validation` : c'est la **narration** de l'échange au journal du run, là
#: où le couple `question.demande`/`question.reponse` en est le **mécanisme**
#: (`maestro.controltower.question`). Exactement le partage de #48, et pour la
#: même raison — la file des questions se reconstruit du journal **durable des
#: événements** (#699), pas de celui des étapes.
#:
#: Une seule étape par échange, écrite **à la fin** : l'entrée porte la question
#: telle que l'agent l'a écrite (choix et hypothèse compris), la sortie ce qui en
#: est sorti. Deux lignes — l'une à la question, l'autre à la réponse — se
#: liraient comme deux faits alors qu'il n'y en a qu'un, et laisseraient un
#: orphelin chaque fois qu'une tâche meurt en attendant.
SUFFIXE_ETAPE_QUESTION = ":question"

#: Statuts d'une étape `:question` (#1023) — les deux issues, et il en faut deux.
#:
#: `question_repondue` : quelqu'un a répondu, la sortie porte sa réponse.
#: `question_sans_reponse` : personne n'a répondu avant la borne, et la sortie
#: porte l'**hypothèse que l'agent avait annoncée** — c'est le troisième critère
#: du ticket, et c'est ce qui distingue « il a tranché seul » de « on ne sait
#: pas ». Une question restée sans réponse n'est ni un échec ni un refus : c'est
#: une décision que l'agent a prise, écrite avant de la prendre.
STATUT_QUESTION_REPONDUE = "question_repondue"
STATUT_QUESTION_SANS_REPONSE = "question_sans_reponse"

#: Suffixe des étapes de **décision tranchée seul** (#1024) : `<task.id>:decision`,
#: une par appel de `consigner_decision` (`maestro.providers.decision`) — le pont
#: Control Tower les mue en événements `tache.decision`.
#:
#: C'est la seconde moitié du régime de docs/37 §2.2 : ce qui demande un humain
#: se demande (les deux canaux d'arbitrage), **tout le reste se tranche seul et
#: se consigne**. Le régime sénior de #293 donnait déjà le droit de trancher ;
#: ce que l'agent tranchait ne se lisait nulle part avant son compte-rendu
#: final, c'est-à-dire après — et un run en échec l'emportait avec lui.
#:
#: ⚠ À ne pas confondre avec `:validation` (#9, #582), qui porte une décision
#: **humaine** sur un acte soumis. Les deux mots se ressemblent et disent le
#: contraire l'un de l'autre : là-bas une personne a tranché pour l'agent, ici
#: l'agent a tranché **sans personne**, ce qui est précisément ce qu'on veut
#: pouvoir relire.
SUFFIXE_ETAPE_DECISION = ":decision"

#: Statut des étapes de décision tranchée seul (#1024) — un mot à lui, comme
#: `STATUT_BLOCAGE_SIGNALE` et pour la même raison.
#:
#: `approuve`/`refuse` (les statuts d'une `:validation`) diraient qu'une décision
#: a été **rendue sur** l'agent ; `en_cours` ferait redire au fil ce que le
#: Kanban montre déjà. La seule information de la ligne est **ce que l'agent a
#: décidé et pourquoi**, et elle mérite un mot qui ne la range dans aucune des
#: deux familles existantes.
#:
#: Il ne déplace aucune carte : le pont range ces étapes sous `tache.decision`,
#: que la projection n'utilise que pour rafraîchir la dernière activité de
#: l'agent — jamais le statut d'une tâche (docs/31 §3.4).
STATUT_DECISION_AUTONOME = "decision_autonome"

#: Suffixe des étapes qui disent **ce que la session d'un agent a laissé derrière
#: elle** (#1279) : `<task.id>:processus`, une par tentative qui a quelque chose à
#: en dire — le pont Control Tower les mue en activités d'agent, comme `:fusion`.
#:
#: Étape annexe et non statut de tâche, pour la raison de `:fusion` : ce qui arrive
#: aux processus de la session ne décide pas de l'issue de la tâche. Une tâche
#: réussie qui laissait tourner un navigateur a réussi ; ce qui change, c'est que
#: le navigateur ne lui survit plus — et que le journal le **dit**, surtout quand
#: un processus a résisté à l'arrêt (le critère du ticket : son nom et son pid).
SUFFIXE_ETAPE_PROCESSUS = ":processus"

#: Statuts d'une étape `:processus` (#1279) — les trois cas, et il en faut trois.
#:
#: `processus_arretes` : la session laissait des processus à sa clôture, tous
#: arrêtés. `processus_survivants` : au moins un a **résisté** — la ligne les
#: nomme tous, avec leur pid, parce qu'un port de débogage ouvert sur le poste est
#: exactement ce qu'on ne doit pas découvrir par hasard. `session_non_confinee` :
#: la session a tourné sans confinement (lanceur absent, CLI introuvable) — ce qui
#: empêche de lire l'absence de ligne comme « rien n'a survécu ».
STATUT_PROCESSUS_ARRETES = "processus_arretes"
STATUT_PROCESSUS_SURVIVANTS = "processus_survivants"
STATUT_SESSION_NON_CONFINEE = "session_non_confinee"

#: Suffixe des étapes de fusion dans le projet (#705) : `<task.id>:fusion`, une
#: par tâche soldée en succès sur un projet **versionné** — le pont Control Tower
#: les mue en activités d'agent, comme `:relance` et `:refus-outil`.
#:
#: Étape annexe et non statut de tâche, à dessein : elle **dit** ce qui est arrivé
#: au projet, à l'endroit exact où le reste de la vie de la tâche se dit déjà.
#: ⚠ Mais son issue n'est plus sans effet sur la tâche (#1548, qui renverse le
#: dernier critère de #705) : une fusion **refusée** laisse un travail hors du
#: projet, et la tâche n'est pas terminée — `execute` la solde en échec
#: rattrapable. Le run `afb6b43fffb6` s'était soldé « terminé » avec trois
#: fusions refusées, dont un `lancer.bat` que le projet n'a jamais reçu.
SUFFIXE_ETAPE_FUSION = ":fusion"

#: Statuts d'une étape `:fusion` (#705) — les trois issues, et il en faut trois.
#:
#: `fusion_faite` : la branche `maestro/<tâche>` est dans la branche de travail,
#: le projet a avancé. `fusion_refusee` : Git ou le périmètre s'y est opposé — le
#: projet est **intact** et la branche conserve le travail, la phrase dit
#: laquelle des deux causes. `fusion_sans_objet` : la tâche a réussi sans rien
#: apporter au projet.
#:
#: Ce troisième-là est le moins évident et le plus important : le taire serait
#: reproduire exactement le défaut mesuré par #568 — un run vert dont la racine
#: reste vide, sans que rien nulle part ne le dise. « Rien n'est arrivé dans le
#: projet » est une information, pas une abstention nominale.
STATUT_FUSION_FAITE = "fusion_faite"
STATUT_FUSION_SANS_OBJET = "fusion_sans_objet"
STATUT_FUSION_REFUSEE = "fusion_refusee"

#: L'issue que #706 ajoute : la fusion n'a pas eu lieu parce que l'**accord
#: humain** du run n'a pas été donné — refusé par une personne, refusé par défaut
#: (aucun validateur, canal en panne : le fail-safe de #9), ou **jamais rendu**
#: (run interrompu pendant l'attente). Distinct de `fusion_refusee`, qui est un
#: refus de Git ou du périmètre : ici le projet est intact parce que quelqu'un —
#: ou personne — l'a voulu, et la phrase nomme la cause, la branche qui conserve
#: le travail et le geste qui le rattrape. « Non accordée » plutôt que « refusée
#: par l'humain » : les trois causes ont la même conséquence, et c'est la phrase
#: qui porte la cause.
STATUT_FUSION_NON_ACCORDEE = "fusion_non_accordee"

#: Les issues que #705 laissait **muettes**, et que #839 fait parler — parce que
#: « consignée dans les trois cas » était vrai de la fusion et faux de ses
#: abstentions : elles sortaient **avant** la consigne, si bien qu'un projet non
#: versionné ne produisait aucune étape `:fusion` et qu'un run de 8,80 $ pouvait
#: se solder vert sur une racine vide sans qu'une ligne le dise (mesure du
#: 2026-08-30 sur `cc2d8e447f83`, commentaire de #703).
#:
#: `fusion_non_tentee` : la tâche a échoué sur un projet versionné — rien n'est
#: fusionné, la branche conserve le travail commité au démontage. Distinct de
#: `fusion_sans_objet` (une tâche réussie qui n'apporte rien) : « rien à
#: fusionner » sur une tâche en échec enverrait chercher un diff vide là où c'est
#: la tâche qui est tombée. `ecriture_en_place` : projet non versionné, l'agent a
#: travaillé **dans la racine** — la phrase nomme ce qui y est. `ecriture_sans_objet` :
#: même régime, la tâche a réussi **sans rien y déposer** — la ligne qui répond
#: quand un run vert laisse le projet vide. `projet_introuvable` : la tâche
#: nomme un projet que le dépôt ne connaît plus — la tâche a travaillé dans un
#: `mkdtemp()` et rien n'a atteint aucune racine, ce qu'il faut dire plutôt que
#: laisser croire à un projet rempli.
STATUT_FUSION_NON_TENTEE = "fusion_non_tentee"
STATUT_ECRITURE_EN_PLACE = "ecriture_en_place"
STATUT_ECRITURE_SANS_OBJET = "ecriture_sans_objet"
STATUT_PROJET_INTROUVABLE = "projet_introuvable"

#: Nombre de chemins cités dans la phrase d'une écriture en place, au-delà duquel
#: on compte au lieu de lister — la ligne du journal est lue à l'écran, pas grepée.
_CHEMINS_CITES_MAX = 8


@dataclass(frozen=True)
class AccordFusion:
    """Ce qu'un run a obtenu à sa première fusion dans un projet (#706), et de quelle tâche.

    `detail` est le motif rendu par les garde-fous (« approuvée par le validateur
    humain », « aucun validateur humain configuré — refus par défaut »…), repris
    tel quel dans les phrases des fusions suivantes ; `tache_id` dit à quelle
    tâche la question a été posée, pour que la ligne d'une tâche ultérieure
    renvoie à la décision et non à elle-même.

    Public depuis #1504 : il voyage dans l'**état acquis** du run
    (`maestro.engine.acquis`), pour qu'un run repris après une extinction ne
    redemande pas ce que la personne a déjà tranché.
    """

    approuve: bool
    detail: str
    tache_id: str

    @property
    def par_defaut(self) -> bool:
        """Un refus que personne n'a prononcé — le fail-safe (#9) —, lu sur le **type** du détail.

        Retenu pour le reste du process comme toute réponse (#706), il ne survit
        pas au-delà (#1504) : il dit l'état d'un déploiement, pas une décision.
        """
        return isinstance(self.detail, RefusParDefaut)

    def to_dict(self) -> dict[str, Any]:
        """Réémet l'accord en dict JSON-sérialisable."""
        return {"approuve": self.approuve, "detail": str(self.detail), "tache_id": self.tache_id}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AccordFusion:
        """Reconstruit l'accord depuis sa forme `to_dict` — lève sur ce qui manque.

        Strict, parce qu'un accord qu'on ne sait pas relire ne se présume pas :
        l'appelant l'écarte, et la question sera reposée.
        """
        return cls(
            approuve=bool(data["approuve"]),
            detail=str(data["detail"]),
            tache_id=str(data["tache_id"]),
        )


#: Où un run range un accord d'écriture à l'instant où il est rendu (#1504) —
#: `(projet_id, accord)`, fourni par la boucle, qui tient le magasin d'état acquis.
RangerAccord = Callable[[str, AccordFusion], Awaitable[None]]

#: Délai de grâce accordé à l'annulation d'une réalisation en dépassement (#64) :
#: le temps, dans le cas nominal, que le SDK ferme son sous-processus. Au-delà,
#: la tâche est détachée — le time-out ne dépend jamais de sa coopération.
_GRACE_ANNULATION_S: float = 5.0


@dataclass(frozen=True)
class TaskResult:
    """Issue de l'exécution d'une tâche par l'agent qui lui a été assigné.

    Miroir léger de l'entité `RUN` (docs/03) pour le POC : qui a fait quoi, avec quel
    statut et quel livrable. `sortie` porte le livrable si `terminee`, `erreur` la
    cause si `echec` (auquel cas `sortie` est vide — sauf une livraison faite que le
    vérificateur n'a pas pu juger, voir `verification_en_panne`). `fichiers` porte les fichiers
    produits quand la tâche est passée par un runtime outillé (#35) — vide pour un
    livrable texte. `usage` porte le coût de la tâche (#8) : tokens, coût, durée,
    outils — durée horloge toujours mesurée, le reste selon ce que le fournisseur
    rapporte. `worker` identifie le worker qui a exécuté la tâche quand elle est
    passée par la file (#41) — vide en exécution locale. `playbook_version` (#78)
    est la version du playbook stocké avec laquelle l'agent a exécuté — None si
    l'agent a exécuté avec son prompt du code (playbook jamais édité, ou pas de
    dépôt câblé).

    `renvois` (#1177) nomme les livrables **amont** que ce livrable juge non
    conformes — le verdict d'une QA, lu par le vérificateur de la tâche. Vide dans
    le cas courant ; la boucle du run renvoie chacun à son rôle producteur
    (`maestro.engine.loop`).

    `rattrapable` (#1178) dit si un échec peut être **rattrapé** — rejugé,
    retenté autrement, redécoupé. Il ne l'est pas quand il est une **décision** :
    un humain a refusé la tâche, ou le budget du run est dépensé. Rattraper
    serait alors contourner ce qui a été décidé. Vrai par défaut, et sans objet
    sur une tâche réussie.

    `prerequis` (#1181) dit **ce qui manquait** à une tâche en échec, quand
    Maestro l'a constaté sans rien deviner : un serveur MCP injoignable (lu sur
    `McpServerUnavailable.serveurs`), un rôle que personne ne couvre (le routage).
    C'est ce que la boucle propose dans le fil au lieu de laisser la tâche en
    échec. `blocages` porte les raisons que l'agent a **signalées** pendant la
    tâche (`signaler_blocage`, #719) : le Chef de projet les lit en jugeant
    l'échec, et peut en tirer un prérequis à proposer.

    `au_plafond` (#1182) dit que la tâche s'est arrêtée sur le **plafond de
    dépense** du run — interrompue à la mesure qui l'a franchi, ou refusée à
    l'entrée parce qu'il l'était déjà. Ce n'est pas un échec comme un autre :
    quand la boucle sait demander, la tâche est mise de côté et reprendra sur la
    décision de la personne (`maestro.engine.plafond`).

    `verification_en_panne` (#1388) dit que l'agent **a livré** et que c'est le
    vérificateur qui n'a pas pu juger — relancé autant que la politique des aléas
    le permet, il est resté en panne (`LivraisonNonVerifiee`). Un champ et non un
    statut (docs/45 §5) : la tâche reste en échec, puisque rien n'est vérifié, mais
    elle **garde sa livraison** — `sortie` et `fichiers` —, et ce n'est pas un
    travail raté : la boucle du run ne la refait pas, elle **demande** quoi en faire
    (#1396, `maestro.engine.loop`). Prise telle quelle sur décision humaine, la
    tâche passe « terminée » et le champ reste vrai : elle n'a toujours pas été
    vérifiée (`LocalExecutor.accepte_la_livraison`).

    `text_to_report` (#1764) says the deliverable stayed a text by the person's
    agreement (#1759): the task is `terminee` — no new task state (docs/45 §5) — but
    nothing of it is in the project, and every reader says so in words: rendered as
    text, to be reported in the project, never done there.
    """

    task_id: str
    titre: str
    agent: str
    role: str
    competences_requises: tuple[str, ...]
    score: int
    statut: str
    sortie: str
    erreur: str | None = None
    fichiers: tuple[ProducedFile, ...] = ()
    usage: StepUsage = StepUsage()
    worker: str = ""
    playbook_version: int | None = None
    renvois: tuple[Renvoi, ...] = ()
    rattrapable: bool = True
    prerequis: PrerequisManquant | None = None
    blocages: tuple[str, ...] = ()
    au_plafond: bool = False
    verification_en_panne: bool = False
    text_to_report: bool = False

    @property
    def ok(self) -> bool:
        """La tâche s'est-elle terminée avec succès ?"""
        return self.statut == STATUT_TERMINEE

    def to_dict(self) -> dict[str, Any]:
        """Réémet le résultat en dict JSON-sérialisable."""
        return {
            "task_id": self.task_id,
            "titre": self.titre,
            "agent": self.agent,
            "role": self.role,
            "competences_requises": list(self.competences_requises),
            "score": self.score,
            "statut": self.statut,
            "sortie": self.sortie,
            "erreur": self.erreur,
            "fichiers": [f.to_dict() for f in self.fichiers],
            "usage": self.usage.to_dict(),
            "worker": self.worker,
            "playbook_version": self.playbook_version,
            "renvois": [r.to_dict() for r in self.renvois],
            "rattrapable": self.rattrapable,
            "prerequis": self.prerequis.to_dict() if self.prerequis is not None else None,
            "blocages": list(self.blocages),
            "au_plafond": self.au_plafond,
            "verification_en_panne": self.verification_en_panne,
            "text_to_report": self.text_to_report,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TaskResult:
        """Reconstruit un résultat depuis sa forme `to_dict` (aller-retour JSON, #41).

        C'est le chemin de **remontée des résultats** de la file de tâches : le
        worker renvoie `to_dict()`, l'orchestrateur reconstruit le `TaskResult`.
        """
        return cls(
            task_id=data["task_id"],
            titre=data["titre"],
            agent=data["agent"],
            role=data["role"],
            competences_requises=tuple(data.get("competences_requises", ())),
            score=data.get("score", 0),
            statut=data["statut"],
            sortie=data.get("sortie", ""),
            erreur=data.get("erreur"),
            fichiers=tuple(
                ProducedFile.from_dict(f) for f in data.get("fichiers", ())
            ),
            usage=StepUsage.from_dict(data.get("usage", {})),
            worker=data.get("worker", ""),
            playbook_version=data.get("playbook_version"),
            renvois=tuple(
                Renvoi.depuis(r) for r in data.get("renvois") or () if isinstance(r, Mapping)
            ),
            # Absent d'un résultat venu d'un worker d'avant #1178 : rattrapable,
            # le défaut — c'était la seule conduite possible alors.
            rattrapable=bool(data.get("rattrapable", True)),
            # Absents d'un résultat venu d'un worker d'avant #1181 : rien ne
            # manquait de constaté, rien n'a été signalé.
            prerequis=(
                PrerequisManquant.from_dict(data["prerequis"])
                if isinstance(data.get("prerequis"), Mapping)
                else None
            ),
            blocages=tuple(str(b) for b in data.get("blocages") or ()),
            # Absent d'un résultat venu d'un worker d'avant #1182 : faux — l'arrêt
            # sec était alors la seule conduite.
            au_plafond=bool(data.get("au_plafond", False)),
            # Absent d'un résultat venu d'un worker d'avant #1388 : faux — une
            # panne du vérificateur y était un échec de la réalisation.
            verification_en_panne=bool(data.get("verification_en_panne", False)),
            # Absent from a result of a worker before #1764: no text by agreement.
            text_to_report=bool(data.get("text_to_report", False)),
        )


class JugeDesTentatives(Protocol):
    """Ce que l'exécuteur demande avant de relancer une tentative en échec (#1178).

    La relance aveugle présumait passager tout ce qui n'était pas dans une courte
    liste (`maestro.engine.retry.est_transitoire`). Le juge lit la cause et
    répond : `(True, diagnostic)` — on rejoue tel quel ; `(False, diagnostic)` —
    on ne rejoue pas, la tentative différente se décide au-dessus ; `None` — il
    n'a rien pu dire, et la présomption d'avant tient.

    En pratique `maestro.engine.rattrapage.JugeDesEchecs`, que la boucle câble :
    le protocole vit ici pour que l'exécuteur n'importe pas le moteur de
    rattrapage, qui l'importe, lui.
    """

    async def rejouer_la_tentative(
        self,
        task: Task,
        agent: Agent,
        erreur: str,
        tentative: int,
        journal: RunJournal,
        *,
        blocages: Sequence[str] = (),
    ) -> tuple[bool, str] | None:
        """Rejoue-t-on cette tentative telle quelle ? — et pourquoi.

        `blocages` (#1181) : ce que l'agent a signalé pendant la tentative — le
        juge le lit avec l'erreur.
        """
        ...  # pragma: no cover - protocole


class TaskExecutor(ABC):
    """Frontière d'exécution d'une tâche assignable — le point d'injection du #41.

    La boucle d'orchestration ne connaît que ce contrat : elle confie une tâche
    (et les résultats de ses dépendances — le tableau noir) à l'exécuteur, qui
    rend un `TaskResult` **sans jamais lever** et consigne l'étape au `journal`.
    `LocalExecutor` exécute dans le process (comportement historique) ;
    `maestro.queue.CeleryExecutor` pousse la tâche dans la file Celery + Redis et
    attend le résultat d'un worker distant.
    """

    @abstractmethod
    async def execute(
        self, task: Task, dependances: Sequence[TaskResult], journal: RunJournal
    ) -> TaskResult:
        """Exécute `task` et renvoie son issue (échec consigné, jamais levé)."""
        raise NotImplementedError

    def continuer_avec_l_equipe(self, run_id: str) -> None:  # noqa: B027 — défaut assumé
        """Le run `run_id` fait son travail avec l'équipe telle qu'elle est (#1260).

        Dit par la boucle dès que la confrontation de l'équipe au plan a constaté
        un manque, quelle qu'en soit l'issue (refus, silence, personne à qui le
        proposer, ou un second métier qu'on n'a pas proposé) : une tâche dont
        personne n'a le métier va alors au rôle le plus proche au lieu de partir
        « à assigner » (`Router.route`, `closest`).

        Sans effet par défaut, et c'est une limite **dite** : un exécuteur distribué
        (`maestro.queue.CeleryExecutor`) route côté worker, où cette décision ne
        voyage pas encore — ses tâches gardent le repli de #42.
        """

    def equipe_completee(  # noqa: B027 — défaut assumé
        self, run_id: str, competences: Collection[str]
    ) -> None:
        """Le run `run_id` a recruté un rôle pour ces `competences` (#1260).

        L'autre issue de la confrontation : une tâche qui demande l'une d'elles va
        à un rôle qui la couvre (`Router.route`, `recruited`) — la promesse que le
        fil fait en recrutant. Même limite dite que `continuer_avec_l_equipe`.
        """

    def retient_le_brief(self, run_id: str, brief: Brief) -> None:  # noqa: B027 — défaut assumé
        """Le run `run_id` travaille sous ce brief approuvé (#1402).

        Dit par la boucle une fois, avant la première tâche : chacune le reçoit à
        côté de sa description (`_build_task_description`), et le vérificateur de
        sa livraison le lit à côté de ses critères. C'est le brief **retenu** —
        corrigé par la personne s'il l'a été —, ou celui qu'un run repris ou relancé
        a reçu sans refaire son cadrage.

        Sans effet par défaut : un exécuteur qui ne le retient pas laisse ses tâches
        sur leur seule description, comme avant ce ticket. Les deux exécuteurs du
        dépôt le retiennent — en process, et jusqu'aux workers de la file.
        """

    def retient_les_accords(  # noqa: B027 — défaut assumé
        self,
        run_id: str,
        obtenus: Mapping[str, AccordFusion],
        ranger: RangerAccord,
    ) -> None:
        """Les accords d'écriture du run `run_id` survivent à son process (#1504).

        Dit par la boucle une fois, avant la première tâche. `obtenus` sont les
        accords qu'un run **repris** avait déjà reçus, par projet — relus de son
        état acquis, ils valent comme si la question venait d'être tranchée :
        la personne n'est pas consultée deux fois pour le même accord. `ranger`
        est où porter, **à l'instant où il est rendu**, chaque accord nouveau —
        le magasin d'état acquis, que la boucle tient.

        Sans effet par défaut, et c'est une limite **dite** : un exécuteur
        distribué (`maestro.queue.CeleryExecutor`) fusionne côté worker, où
        l'accord se retient par process — un run repris y repose la question.
        """

    @asynccontextmanager
    async def tient_le_run(self, run_id: str) -> AsyncIterator[None]:
        """Le temps du run `run_id`, borné par la boucle autour de ses tâches (#1497).

        Ce que l'exécuteur garde d'une tâche à l'autre du run vit dans ce bloc et part
        à sa sortie — quelle qu'elle soit : run fini, tâche en échec, run annulé ou
        levé. C'est le **miroir** où se vérifient les tâches d'un projet non versionné
        (#1496) : copié à la première vérification du run, resynchronisé aux
        suivantes, retiré ici une fois, au lieu d'une copie et d'un retrait par tâche.

        Sans effet par défaut, et c'est une limite **dite** : un exécuteur distribué
        (`maestro.queue.CeleryExecutor`) vérifie côté worker, où la fin du run ne
        voyage pas — chaque tâche y garde son propre miroir, comme avant ce ticket.
        """
        yield

    async def recette_du_run(
        self,
        run_id: str,
        projet_id: str | None,
        resultats: Sequence[TaskResult],
        journal: RunJournal,
        *,
        modele: str,
    ) -> RecetteDuRun | None:
        """Confronte le livrable intégré de `run_id` aux critères de son brief (#1530).

        Dit par la boucle une fois, toutes les tâches soldées, **dans** le temps du run
        (`tient_le_run`) : la recette joue dans le miroir du run quand il en a un. Rend
        la recette — consignée au journal sur l'étape `recette` —, ou None quand il n'y
        a rien à recetter : pas de brief, ou pas de vérificateur.

        None par défaut, et c'est une limite **dite** : un exécuteur distribué
        (`maestro.queue.CeleryExecutor`) vérifie côté worker, où ni le brief du run ni
        la fin du run ne voyagent encore — ses runs finissent sans recette.
        """
        return None

    def derive_les_instances(
        self, run_id: str, projet_id: str, largeur: int
    ) -> InstancesDerivees | None:
        """Arme pour `run_id` le plafond d'instances dérivé de la largeur du plan (#1299).

        Dit par la boucle une fois, entre le plan et la première tâche. Rend ce qui
        s'appliquera — à annoncer au journal —, ou None quand rien ne change : pas
        de jauge, ou un projet dont les tâches ne peuvent pas partir de front.

        None par défaut, et c'est une limite **dite** : un exécuteur distribué borne
        ses instances côté worker (`JaugeInstances`, une jauge par boucle), où ce
        plafond ne voyage pas encore — ses agents gardent leur réglage.
        """
        return None

    @property
    def plafonds(self) -> Plafonds | None:
        """Les plafonds en vigueur que la boucle peut relever (#1182) — None : aucun.

        Au plafond, la boucle ne suspend un run que si elle peut, sur décision,
        **relever** son plafond là où les tâches le relisent. None par défaut, et
        c'est une limite dite : un exécuteur distribué
        (`maestro.queue.CeleryExecutor`) arme ses plafonds côté worker, où la
        décision ne voyage pas — ses runs gardent l'arrêt sec d'avant.
        """
        return None

    def suspendue(self, result: TaskResult) -> bool:
        """L'étape de ce résultat a-t-elle été consignée « suspendue » plutôt qu'échouée ? (#1181)

        Vrai quand l'exécuteur a constaté un prérequis manquant **et** qu'on lui a
        dit qu'il serait proposé : la carte de la tâche attend alors un geste
        humain. La boucle le demande pour **solder** l'attente si la proposition
        n'aboutit pas — une carte laissée « en attente » sur une tâche que plus
        rien ne reprendra mentirait. Faux par défaut : un exécuteur distribué
        consigne l'échec, comme avant.
        """
        return False

    def atelier_du_projet(self, projet_id: str) -> str | None:
        """Le nom du projet si cet exécuteur y fait passer les tâches **une à une** (#1298).

        C'est l'atelier de #839 : un projet non versionné, où deux agents
        écriraient dans le même dossier. La boucle le demande une fois, au départ,
        pour dire pourquoi un plan large avance quand même une tâche après l'autre —
        et proposer ce qui le libérerait. None par défaut, et c'est une limite
        **dite** : un exécuteur distribué sérialise côté worker (un verrou par
        process), où la boucle ne le voit pas ; elle ne dit rien plutôt que deviner.
        """
        return None

    async def versionner_le_projet(self, projet_id: str) -> Project:
        """Met le projet sous Git pendant le run, sans heurter une tâche en place (#1298).

        Appelé par la boucle sur l'accord donné dans le fil, et seulement quand
        `atelier_du_projet` a dit que cet exécuteur tient l'atelier : c'est lui qui
        sait quand aucune tâche n'écrit dans la racine. Refusé par défaut — un
        exécuteur qui ne tient pas l'atelier ne peut pas choisir cet instant.
        """
        raise NotImplementedError(
            "cet exécuteur ne tient pas l'atelier du projet : il ne peut pas le versionner "
            "pendant le run"
        )

    @property
    def sait_accepter_une_livraison(self) -> bool:
        """Cet exécuteur sait-il solder une livraison que la personne prend telle quelle ? (#1396)

        La boucle le demande avant d'offrir le geste sur la carte d'une livraison
        non vérifiée : un bouton qui ne ferait rien mentirait. Faux par défaut, et
        c'est une limite **dite** : un exécuteur distribué fusionne côté worker, où
        la décision ne voyage pas — la question y reste posée, sans ce geste.
        """
        return False

    async def accepte_la_livraison(
        self, task: Task, result: TaskResult, journal: RunJournal
    ) -> TaskResult:
        """Solde `result` — une livraison non vérifiée — telle quelle, sur décision humaine (#1396).

        Refusé par défaut : seul un exécuteur qui `sait_accepter_une_livraison` est
        appelé ici.
        """
        raise NotImplementedError(
            "cet exécuteur ne sait pas solder une livraison acceptée : la tâche reste en échec"
        )


class LocalExecutor(TaskExecutor):
    """Exécution en process : routage, garde-fous, production du livrable.

    C'est l'exécution historique de la boucle (#6/#35/#8/#9), extraite telle
    quelle : elle ne dépend que de `ModelProvider` et reste agnostique du
    fournisseur.
    """

    def __init__(
        self,
        provider: ModelProvider,
        *,
        # Le catalogue du **câblage** : celui qui sert aux tâches **hors projet**,
        # une tâche de projet faisant relire l'équipe de son projet à chaque
        # routage (`_equipe`). Son défaut est les gabarits du code, et c'est le
        # seul endroit où ils travaillent encore (#1042) : hors de tout projet il
        # n'y a pas d'équipe où en chercher une. Un projet, lui, n'en reçoit
        # jamais — vide, il laisse ses tâches « à assigner ».
        agents: Sequence[Agent] = GABARITS_DU_CODE,
        runtimes: Mapping[str, AgentRuntime] | None = None,
        guardrails: Guardrails | None = None,
        router: Router | None = None,
        playbooks: PlaybookStore | None = None,
        capacites: CapacityStore | None = None,
        mcp: McpStore | None = None,
        secrets: SecretStore | None = None,
        permissions: PermissionStore | None = None,
        relance: PolitiqueRelance | None = None,
        projets: ProjectStore | None = None,
        agents_store: AgentStore | None = None,
        modele: str | None = None,
        mailbox: Mailbox | None = None,
        questionneur: ArbitreQuestion | None = None,
        bornes_question: BornesArbitrage | None = None,
        verificateur: VerificateurTaches | None = None,
        juge: JugeDesTentatives | None = None,
        suspendre_sur_prerequis: bool = False,
        registre_mcp: Callable[[], RegistreMcp] | None = None,
        plafonds: Plafonds | None = None,
        redacteur: CommitDrafter | None = None,
        attente_limite: AttenteLimite | None = None,
        reglages: Callable[[], Settings] | None = None,
    ) -> None:
        self._provider = provider
        # Les réglages du poste, relus à chaque tâche dont l'agent a choisi un autre
        # fournisseur que celui du run (#1758) : c'est sur eux que ce fournisseur se
        # construit. Un test y passe les siens.
        self._reglages = reglages
        # The text fallbacks agreed to, per (run, task, provider) (#1759): a task's
        # retries in the same run do not ask the same question again.
        self._text_fallback_agreed: set[tuple[str, str, str]] = set()
        # Qui rédige le message d'une fusion dans la convention de commit du projet
        # (#1507) — le modèle du run, appelé seulement quand le projet en a une. Un
        # double de test le remplace ; sans convention, il n'est jamais appelé.
        self._redacteur = (
            redacteur if redacteur is not None else CommitDrafter(provider, model=modele)
        )
        # L'attente du run à la limite d'usage du fournisseur (#1543) — en pratique
        # `maestro.controltower.limite.AttenteLimiteControlTower`, derrière le
        # rendez-vous qui en fait **une** attente par run, quel que soit le nombre
        # de tâches que la limite coupe. None : personne pour tenir la pause, et une
        # tâche coupée échoue sur sa limite, nommée par son type — la conduite d'avant.
        self._rendez_vous_limite = (
            RendezVousLimite(attente_limite) if attente_limite is not None else None
        )
        # Une tâche à qui il manque un prérequis constaté (#1181) est **suspendue**
        # plutôt qu'échouée : son étape se consigne « en attente d'un humain »
        # (`STATUT_EN_ATTENTE_VALIDATION`), et la boucle propose le remède dans le
        # fil. Vrai seulement quand la boucle **peut** le proposer — elle le sait,
        # l'exécuteur non : un exécuteur qui suspendrait sans personne pour
        # proposer laisserait une carte en attente d'un geste qui ne viendra pas.
        # Faux par défaut : la conduite d'avant, et celle des workers distribués.
        self._suspendre_sur_prerequis = suspendre_sur_prerequis
        # La bibliothèque MCP (#1181) où se lit la procédure d'accès d'un serveur
        # injoignable. Un **fournisseur** et non un registre : elle se relit au
        # moment du constat, comme le reste de ce qui se relit à chaud ici, et une
        # admission faite pendant le run y est. None : le seed curé.
        self._registre_mcp = registre_mcp if registre_mcp is not None else RegistreMcp.curee
        # Le vérificateur des livraisons (#1177) : une tâche n'est « Terminée »
        # qu'une fois ses critères vérifiés en l'exécutant, et ce qui ne tient pas
        # revient à son agent, preuve à l'appui (`maestro.engine.verification`).
        # None : la première livraison est la livraison, comme avant — c'est le
        # régime des tests qui ne parlent pas de vérification. Les vrais runs
        # l'arment (`OrchestrationEngine.default`, workers), comme la relance.
        self._verificateur = verificateur
        # Le juge des relances (#1178) — en pratique le Chef de projet, câblé par
        # la boucle quand le rattrapage est armé. None : la relance reste présumée
        # (`est_transitoire`), la conduite d'avant — c'est celle des exécuteurs
        # des workers, qui ne voient pas le plan du run.
        self._juge = juge
        # À qui porter la question libre d'un agent (#1023) — en pratique
        # `maestro.controltower.question.ArbitreQuestionControlTower`. None : le
        # verbe n'est **pas servi du tout**, comme `signaler_blocage` sans
        # journal — servir à un agent un outil qui suspend sa tâche pour personne
        # serait pire que ne pas le lui servir. C'est un câblage de déploiement,
        # au même titre que le validateur des garde-fous (#9) : *où* la question
        # est posée ne se décide pas dans le moteur.
        self._questionneur = questionneur
        # Ce qu'on laisse à qui répond, avant que l'agent ne reprenne sur son
        # hypothèse (#1023). `BornesArbitrage.attente_s` — la valeur que #583
        # décrit comme « ce qu'on laisse à la personne qui tranche » —, et **pas**
        # `attente_effective`, qui retranche la marge d'une échéance de hook :
        # aucun hook n'intercepte ce verbe, et l'y adosser ferait raccourcir
        # l'attente d'une question parce qu'on aurait resserré le time-out d'un
        # point de contrôle qui ne la voit jamais passer.
        self._bornes_question = (
            bornes_question if bornes_question is not None else BornesArbitrage()
        )
        # Messagerie inter-agents (#44) vue de l'exécuteur (#720) : la boîte sur
        # laquelle **notifier** le mot qu'un agent adresse à un pair. None — le
        # cas courant, un run se lance sans `--messagerie` — n'éteint pas le
        # verbe : le journal est la livraison, le pub/sub n'est que la
        # notification (docs/31 §3.2), donc un run sans transport écrit la trace
        # et n'a personne à prévenir. C'est exactement le régime du pair absent,
        # qui est le cas nominal et non le cas dégradé.
        self._mailbox = mailbox
        # Dépôt des projets (#224, EF-36) : quand une tâche porte un `projet_id`
        # (#222), le projet est relu ici — à chaud, comme les autres dépôts — et
        # l'espace de travail en est **dérivé** (worktree Git sur une branche
        # `maestro/<tâche>`, ou copie du périmètre) au lieu d'un répertoire vide.
        # None, ou tâche sans `projet_id` : le `mkdtemp()` historique.
        self._projets = projets
        # Un verrou par projet (#705) : les tâches d'un même run tournent de front
        # (le DAG de `maestro.engine.loop` lance tout ce qui n'attend personne),
        # mais leurs fusions visent une **seule** racine, que Git exige propre et
        # posée sur la branche de travail. Sans sérialisation, deux fusions
        # simultanées se refuseraient mutuellement en `racine-occupee` — un refus
        # qui ne dit rien du travail et perdrait une tâche sur deux.
        # Portée assumée : ce process. Les exécuteurs distribués (`CeleryExecutor`,
        # activité Temporal) montent un `LocalExecutor` par worker, donc par
        # process — un verrou de dépôt serait un autre sujet, et l'inventer ici
        # donnerait l'illusion de le traiter.
        self._verrous_projet: dict[str, asyncio.Lock] = {}
        self._boucle_verrous: asyncio.AbstractEventLoop | None = None
        # Les versionnements **annoncés** (#1298), par projet : un accord du fil a
        # été donné, la mise sous Git attend l'atelier, et les tâches qui
        # l'attendaient aussi la laissent passer (`_prendre_l_atelier`). Le signal
        # se lève quand elle a abouti ou échoué — dans les deux cas, chacune relit
        # le projet. Remis à neuf avec les verrous, pour la même raison qu'eux.
        self._versionnements: dict[str, asyncio.Event] = {}
        # Les agents au complet déjà signalés (#1298), par run : la cause se dit
        # une fois par agent, pas à chaque tâche qu'il retient.
        self._instances_signalees: set[tuple[str, str]] = set()
        # L'accord d'écriture continue (#706), retenu **par run et par projet** :
        # ce que le validateur a répondu à la première fusion — oui, non, ou
        # refus par défaut — et à quelle tâche. Une seule question par run, et
        # ce qui en revient vaut pour toutes les fusions suivantes du run dans ce
        # projet, sans redemander. Indexé par `run_id` : un exécuteur qui sert
        # plusieurs runs ne fait pas hériter à l'un l'accord de l'autre. Jamais
        # purgé, comme `MemoireArbitrage` : deux chaînes et un booléen par run.
        # Un run repris y retrouve ceux de son état acquis (#1504,
        # `retient_les_accords`) : ce dictionnaire n'est que la mémoire de ce
        # process, et un rallumage ne doit pas faire redemander une décision.
        self._accords_fusion: dict[tuple[str, str], AccordFusion] = {}
        # Où ranger un accord rendu, par run (#1504) : le magasin d'état acquis,
        # vu à travers la boucle qui le tient. Retiré à la sortie du run
        # (`tient_le_run`) — après elle, aucune fusion ne rend plus d'accord.
        self._rangements_accords: dict[str, RangerAccord] = {}
        # Les runs qui travaillent avec l'équipe telle qu'elle est (#1260) : la
        # boucle l'a dit après avoir confronté l'équipe au plan sans rien
        # recruter. Indexé par `run_id` pour la raison des accords de fusion — un
        # exécuteur qui sert plusieurs runs ne fait pas hériter à l'un la décision
        # de l'autre —, et jamais purgé non plus : un identifiant par run.
        self._equipe_actuelle: set[str] = set()
        # Les runs dont le journal dit déjà sur quoi tourne le fournisseur (#1312),
        # par `run_id`, même régime : une ligne par run, à sa première tâche.
        self._versions_consignees: set[str] = set()
        # Et l'autre issue (#1260) : les compétences pour lesquelles un rôle a été
        # recruté pendant le run, par `run_id`, même régime.
        self._recrutees: dict[str, frozenset[str]] = {}
        # Le brief approuvé de chaque run (#1402), par `run_id`, même régime : la
        # boucle le dit avant la première tâche, et chaque tâche du run le reçoit
        # à côté de sa description — son vérificateur aussi. Jamais purgé : un
        # brief tient en quelques lignes.
        self._briefs: dict[str, Brief] = {}
        # Ce que Maestro a constaté de la machine (#1403), **une fois par run** et par
        # projet — les programmes sondés sont ceux de son outillage : la première
        # tâche le fait constater, les suivantes le relisent. Indexé par `run_id`
        # pour la raison des accords de fusion, et jamais purgé : quelques lignes par
        # run. Le verrou de chaque clé suit la boucle, comme ceux des projets : deux
        # tâches parallèles en tête de run attendent le même constat au lieu de le
        # faire deux fois.
        self._machines: dict[tuple[str, str], Machine] = {}
        self._verrous_machine: dict[tuple[str, str], asyncio.Lock] = {}
        self._boucle_machine: asyncio.AbstractEventLoop | None = None
        # Les miroirs où se vérifient les tâches d'un projet non versionné (#1496),
        # **un par run** et par racine (#1497) : la première vérification du run le
        # copie, les suivantes le resynchronisent, et la fin du run le retire
        # (`tient_le_run`). Purgé, lui : un miroir pèse ce que pèse la racine. Un run
        # que la boucle ne tient pas — celui d'un worker de file — n'en a pas, et
        # chaque tâche y garde le sien.
        self._miroirs = RegistreDesMiroirs()
        # Serveurs MCP par agent (#104) : les déclarations sont relues à chaud
        # dans ce dépôt à chaque tâche — comme les playbooks (#78) — et montées
        # par la couche SDK sur les exécutions outillées de l'agent. None :
        # aucun serveur (comportement historique).
        self._mcp = mcp
        # Politiques de permissions par agent (#110) : allow/deny par outil (et
        # par serveur MCP), relues à chaud dans ce dépôt à chaque tâche et
        # appliquées à l'exécution — outils refusés retirés de la session,
        # serveurs MCP refusés jamais montés, le reste refusé au vol et tracé
        # (`:refus-outil`) sans condamner le run. None : aucune politique
        # (comportement historique).
        self._permissions = permissions
        # Coffre des secrets par agent (#109) : quand il est câblé ET provisionné,
        # les références ${VAR} des déclarations MCP se résolvent dans le coffre
        # de l'agent seulement — un agent ne voit que ses propres secrets. None,
        # ou coffre non provisionné : résolution dans l'environnement du process
        # (comportement historique #104).
        self._secrets = secrets
        # Relance automatique (#91, ENF-06) : les échecs transitoires de la
        # réalisation (aléa fournisseur — crash du sous-processus SDK, erreur
        # immédiate) sont relancés selon cette politique, avec backoff. None :
        # aucune relance (comportement historique). Les échecs non transitoires
        # (plafonds, refus de validation, time-out) ne sont jamais relancés.
        self._relance = relance
        # Application à chaud des playbooks (#78) : la version courante est relue
        # dans ce dépôt à chaque tâche — une édition publiée via la Control Tower
        # vaut pour l'exécution suivante, sans reconstruire l'exécuteur ni
        # redémarrer le process. None : prompts figés au câblage (agents/runtimes).
        self._playbooks = playbooks
        # Contrôle de capacité (#86, EF-21) : agents désactivés écartés du routage
        # et exécutions simultanées bornées au plafond d'instances, réglages relus
        # à chaud dans ce dépôt à chaque tâche. None : capacité illimitée
        # (comportement historique — tests et câblages sans Control Tower).
        self._capacites = capacites
        self._jauge = JaugeInstances()
        # Le plafond d'instances que chaque run a dérivé de son plan (#1299), par
        # `run_id` — la raison des accords de fusion : un exécuteur qui sert
        # plusieurs runs ne fait pas hériter à l'un la largeur de l'autre. Jamais
        # purgé non plus : un entier et un tuple par run.
        self._instances_derivees: dict[str, InstancesDerivees] = {}
        # Routage combiné (#42) : règles de compétences + classifieur léger adossé
        # au même fournisseur. Un routeur injecté remplace `agents` pour le routage.
        # Le classifieur suit `MAESTRO_MODEL` quand il est posé (#1173), comme les
        # agents du run : son défaut (`claude-haiku-4-5`) n'a de sens que chez
        # Claude, et chaque routage ambigu l'envoyait à n'importe quel fournisseur.
        self._router = (
            router
            if router is not None
            else Router(
                tuple(agents),
                classifier=(
                    TaskClassifier(provider)
                    if not modele
                    else TaskClassifier(provider, model=modele)
                ),
            )
        )
        # Les agents **du projet de la tâche** (#1038) : un agent créé dans un
        # projet naît après le câblage du routeur et dans son propre dossier, donc
        # le catalogue figé ne peut pas le connaître. Ce dépôt sert à recomposer
        # ses candidats à chaque tâche — c'est tout ce que ce lot fait du routage,
        # *qui* prend la tâche parmi l'équipe restant le sujet de #1041. None : le
        # catalogue du câblage, c'est-à-dire le travail hors de tout projet.
        #
        # Le dépôt de **surcharges** n'y est plus (#1042) : une surcharge est le
        # réglage d'un gabarit, et un catalogue de projet n'en porte aucun.
        self._agents_store = agents_store
        # La bascule globale de modèle (#69, `MAESTRO_MODEL`), retenue parce que
        # le catalogue recomposé par projet doit l'appliquer comme celui du
        # câblage : sans elle, les agents d'un projet échapperaient à un réglage
        # qui se veut sans exception. None : les modèles du code et des fiches.
        self._modele = modele
        # Garde-fous (#9) : plafond de dépense par exécution (#56), time-out et
        # validation par tâche. Le défaut laisse plafond et time-out inactifs
        # mais garde la détection d'actions sensibles (refusées sans validateur).
        self._guardrails = guardrails if guardrails is not None else Guardrails()
        # Les plafonds **en vigueur** de chaque run (#1182) : ceux des garde-fous au
        # départ, relevés quand la personne le décide au plafond. La boucle passe
        # le sien, qu'elle partage avec le juge des échecs ; seul, l'exécuteur tient
        # ceux de ses garde-fous, et rien ne les relève.
        self._plafonds = plafonds if plafonds is not None else Plafonds.de(self._guardrails)
        # Runtimes outillés (#1037) : **None** — le cas nominal — veut dire « résolus
        # depuis la fiche de l'agent routé », à chaque tâche, comme le playbook, les
        # serveurs MCP et la politique de permissions. Tout agent du catalogue a donc un
        # runtime, agents définis hors du code compris : il n'y a plus une table de cinq
        # noms et un chemin texte pour les autres.
        #
        # Une table **injectée** reste autoritaire et complète : c'est ainsi qu'on fige
        # un régime (tests, câblage qui veut exactement ces rôles). Un nom absent de la
        # table n'a alors pas de runtime — et `runtimes={}` éteint l'outillage pour tout
        # le monde, ce qu'aucune autre écriture ne sait dire.
        self._runtimes: dict[str, AgentRuntime] | None = (
            dict(runtimes) if runtimes is not None else None
        )

    async def _consigne_versions(self, journal: RunJournal, projet_id: str | None) -> None:
        """Écrit une fois par run ce sur quoi tourne le fournisseur : SDK, CLI, image (#1312).

        Le run est retenu avant d'attendre : deux tâches du même run qui démarrent de
        front n'écrivent pas deux lignes. Lu hors de la boucle — le fournisseur peut
        lancer un `--version`. Un fournisseur qui ne déclare rien n'écrit rien ;
        celui dont la lecture échoue le dit sur la ligne : un run qui ne sait pas
        dire sur quoi il a tourné dit au moins cela, et sa tâche n'échoue pas pour
        autant.
        """
        if journal.run_id in self._versions_consignees:
            return
        self._versions_consignees.add(journal.run_id)
        try:
            lignes = await asyncio.to_thread(self._provider.versions_du_fournisseur)
        except Exception as exc:  # noqa: BLE001 — dire ce qui a tourné n'échoue jamais une tâche
            sortie = f"versions illisibles ({type(exc).__name__})"
        else:
            if not lignes:
                return
            sortie = " · ".join(f"{nom} : {version}" for nom, version in lignes.items())
        journal.consigne(
            etape=STEP_VERSIONS,
            nom="Versions du fournisseur",
            agent=ACTEUR_ORCHESTRATEUR,
            role=ROLE_ORCHESTRATEUR,
            statut=STATUT_TERMINEE,
            entree="",
            sortie=sortie,
            usage=StepUsage(),
            projet_id=projet_id,
        )

    async def execute(
        self, task: Task, dependances: Sequence[TaskResult], journal: RunJournal
    ) -> TaskResult:
        """Assigne, exécute et consigne une tâche ; renvoie son `TaskResult` (jamais d'exception).

        `dependances` porte les résultats (déjà acquis) des tâches dont celle-ci
        dépend — sa seule vue sur le reste de l'exécution, y compris en parallèle.
        La durée horloge est chronométrée autour de l'étape complète ; tokens, coût
        et outils sont récoltés auprès du fournisseur (`collect_usage`) quand il les
        signale — le collecteur vit dans le contexte de la tâche asyncio courante,
        donc sans fuite entre exécutions simultanées. Le tout est porté par le
        résultat et consigné au journal.

        Le collecteur est armé du **plafond de dépense** (#9), adossé à la
        comptabilité par tâche de l'exécution (#56) : la dépense confrontée au
        plafond est celle du run entier (étapes déjà consignées au `journal` +
        étape en cours), pas celle de la seule tâche — et une exécution au budget
        déjà épuisé ne démarre plus aucune tâche.

        La **délibération** (#584) naît ici et meurt avec la tâche : un crédit,
        qui tient le temps passé suspendu à une décision humaine, et une mémoire,
        qui tient les décisions rendues sur ses actes. Ici et pas plus bas, parce
        que les deux doivent survivre aux **relances** (#91) — une tâche relancée
        reprend sur la décision qu'elle avait obtenue, et une relance ne rend pas
        à la tâche le délai qu'elle a déjà consommé. Ici et pas plus haut, parce
        que ni l'un ni l'autre n'a de sens en dehors d'une tâche : deux tâches
        exécutées de front n'attendent pas la même personne sur le même acte.

        La première tâche d'un run écrit d'abord au journal ce sur quoi tourne le
        fournisseur (#1312, `_consigne_versions`).
        """
        await self._consigne_versions(journal, task.project_id)
        debut = perf_counter()
        deliberation = Deliberation()
        # Les deux attentes (#989), **inconnues** tant que la tâche n'est pas
        # arrivée jusqu'aux files : un plafond crevé, un routage sans agent ou une
        # déclaration MCP invalide sortent avant, et une tâche qui n'a jamais pris
        # la file n'a pas attendu zéro, on n'en sait rien — la distinction est
        # celle de `cout_usd`, et elle vaut ici pour la même raison.
        attente_creneau_ms: int | None = None
        attente_atelier_ms: int | None = None
        # La tâche a-t-elle travaillé **dans la racine** d'un projet non versionné,
        # sous l'atelier (#839) ? Retenu à la prise de l'atelier et non relu à la
        # fusion : depuis #1298, le projet peut être versionné pendant le run, et
        # une tâche qui a écrit en place doit se solder en place même si le projet
        # a changé de régime entre son dernier geste et sa clôture.
        en_place = False
        entree = task.description
        # La **checklist** (#489) naît ici depuis #944, et non dans `_realise` :
        # elle doit survivre aux relances comme avant (une tâche relancée reprend
        # sur l'avancement acquis), mais l'**écart** entre ce qu'elle porte et le
        # verdict de la tâche ne se dit qu'à la clôture — et la clôture est ici.
        # L'agent qui l'alimente, lui, n'existe pas encore : il sort du routage.
        suivi = SuiviChecklist(task.steps)
        # Les blocages que l'agent **signale** (#719), retenus en plus d'être
        # consignés (#1181) : ils voyagent avec le résultat jusqu'au Chef de
        # projet, qui les lit s'il faut juger un échec. Nés ici pour la raison de
        # la checklist — ils couvrent toutes les tentatives de la tâche.
        blocages: list[str] = []
        agent_execute: Agent | None = None
        recette: Recette | None = None
        # Un contrôle par exécution (#56) : il ne compte rien lui-même, il relit
        # le grand livre du `journal` à chaque mesure — planification et tâches
        # achevées comptent autant que la tâche courante. Le plafond est celui **en
        # vigueur** pour ce run (#1182) : relevé sur décision, il tient ici dès la
        # tâche suivante.
        plafond = self._plafonds.controle(journal)
        # Le relevé d'usage en cours (#835) : à chaque mesure que le fournisseur
        # signale, le cumul de la tâche part au journal — donc à la Control
        # Tower — au lieu d'attendre l'étape finale. Armé sur le collecteur de
        # **cette** exécution, d'où sa vie ici : le cumul qu'il relève couvre
        # toutes les tentatives, comme celui que l'étape finale portera.
        releve = _ReleveUsage(self, task, journal)
        # Ce qui se dépense **pendant** la tâche sans être à elle — la sonde du
        # point de contrôle (#1304) — part sur une ligne du run (#1398), et non
        # dans le collecteur ci-dessous, qui le rangeait chez la première tâche.
        with (
            run_spend_channel(_consigne_depense_du_run(journal, task.project_id)),
            collect_usage(spending_cap=plafond, on_measure=releve.mesure) as recolte,
        ):
            refus = _refus_plafond_creve(task, plafond)
            if refus is not None:
                result = refus
            else:
                decision = await self._router.route(
                    task,
                    excluded=self._desactives(task.project_id),
                    agents=self._equipe(task.project_id),
                    # Le métier manque et personne ne l'a recruté (#1260) : la
                    # tâche va au rôle le plus proche plutôt qu'« à assigner ».
                    closest=journal.run_id in self._equipe_actuelle,
                    # Un rôle recruté pour ce plan prend les tâches qui
                    # demandaient son métier — ce que le fil a promis (#1260).
                    recruited=self._recrutees.get(journal.run_id, frozenset()),
                )
                if decision.agent is None:
                    # Repli explicite (#42) : tâche marquée « à assigner » plutôt que
                    # mal routée — l'assignation revient à un humain.
                    #
                    # Et, quand le repli vient d'un **manque de rôle** (#1041), le
                    # manque est signalé au fil avant l'échec : « à assigner » dit
                    # que personne n'a pris la tâche, il ne dit pas *qui* aurait pu
                    # la prendre. Depuis #1181 il voyage aussi sur le résultat, en
                    # prérequis : la boucle propose de recruter ce rôle dans le
                    # fil, et la tâche reprend sur l'équipe complétée.
                    manque = missing_role(decision.uncovered)
                    if manque is not None:
                        self._consigne_role_manquant(task, manque, journal)
                    result = _echec(
                        task, agent="—", role=ROLE_A_ASSIGNER, score=decision.score,
                        erreur=(
                            f"{decision.reason} {manque.sentence()}"
                            if manque is not None
                            else decision.reason
                        ),
                    )
                    if manque is not None:
                        result = replace(
                            result, prerequis=prerequis_du_role(manque, task.title)
                        )
                else:
                    releve.agent = decision.agent
                    agent_execute = decision.agent
                    # Le brief approuvé du run (#1402) entre dans le message : c'est
                    # aussi lui que l'étape terminale consigne en entrée.
                    brief = self._briefs.get(journal.run_id)
                    entree = _build_task_description(task, dependances, brief)
                    # Application à chaud (#78, #104, #110) : playbook courant,
                    # serveurs MCP déclarés et politique de permissions sont
                    # résolus ici, à chaque tâche — jamais retenus entre deux
                    # exécutions. Une déclaration MCP ou une politique invalide
                    # (validées à la lecture) est un échec propre, avant toute
                    # exécution. Et **dans le projet de la tâche** depuis #1038 :
                    # c'est ici que le rangement par projet atteint l'exécution,
                    # au même endroit et au même moment que la relecture à chaud.
                    playbook = self._playbook_courant(decision.agent.nom, task.project_id)
                    try:
                        serveurs_mcp = self._serveurs_mcp(
                            decision.agent.nom, task.project_id
                        )
                        politique = self._politique_permissions(
                            decision.agent.nom, task.project_id
                        )
                    except ValueError as exc:
                        result = _echec(
                            task,
                            agent=decision.agent.nom,
                            role=decision.agent.role,
                            score=decision.score,
                            erreur=str(exc),
                        )
                    else:
                        # La recette de la tâche (#1177) naît ici, avec l'agent qui
                        # la mène : elle survit aux relances comme la checklist, et
                        # ses renvois se lisent à la clôture, ci-dessous. Elle juge
                        # sous le même brief que celui que l'agent a lu (#1402).
                        recette = self._recette(
                            task, decision.agent, dependances, journal, brief
                        )
                        # Contrôle de capacité (#86) : l'agent au complet retient
                        # la tâche jusqu'à la libération d'un créneau d'instance.
                        # Puis l'atelier du projet (#839) : une seule tâche à la
                        # fois dans la racine d'un projet non versionné — pris
                        # **après** le créneau et jamais avant, l'ordre inverse
                        # pouvant s'interbloquer (une tâche tenant l'atelier en
                        # attendant un créneau qu'une autre tient en attendant
                        # l'atelier). Hors de l'échéance de `_realise_gardee` :
                        # attendre son tour n'est pas travailler.
                        #
                        # Et maintenant **compté** (#989) : les deux prises sont
                        # imbriquées au lieu d'être groupées, parce qu'un `async
                        # with (A, B)` ne dit pas quand A a été obtenu — or c'est
                        # exactement la frontière entre les deux attentes. L'ordre
                        # est le même, chronométré ; chaque mesure part à zéro,
                        # jamais à `None` : ici on a mesuré, et mesurer qu'on n'a
                        # pas attendu n'est pas ne pas savoir.
                        #
                        # Une attente de créneau se **dit** depuis #1298 : la
                        # première fois qu'un agent au complet retient une tâche
                        # de ce run, la cause part au journal (`cadence`).
                        debut_creneau = perf_counter()
                        async with self._creneau_capacite(
                            decision.agent.nom, task.project_id, task=task, journal=journal
                        ):
                            attente_creneau_ms = _ecoule_ms(debut_creneau)
                            debut_atelier = perf_counter()
                            async with self._atelier_projet(task) as en_place:
                                attente_atelier_ms = _ecoule_ms(debut_atelier)
                                result = await self._realise_gardee(
                                    decision.agent,
                                    task,
                                    entree,
                                    decision.score,
                                    journal,
                                    playbook,
                                    serveurs_mcp,
                                    politique,
                                    deliberation,
                                    suivi,
                                    recette,
                                    blocages,
                                )
                        if playbook is not None:
                            result = replace(result, playbook_version=playbook.version)
                        if recette is not None and result.ok and recette.renvois:
                            # Le verdict « non conforme » d'une QA sur un livrable
                            # amont (#1177) : porté par le résultat, et c'est la
                            # boucle du run qui renvoie le livrable à son rôle.
                            result = replace(result, renvois=recette.renvois)
        # Les parts d'attente voyagent avec la durée horloge (#584, #989) : c'est
        # la même mesure, décomposée. Elles sont posées sur **cette** étape et sur
        # aucune autre — l'étape finale de la tâche est la seule qui porte sa
        # durée, donc la seule où « dont tant d'attente » veuille dire quelque
        # chose.
        result = replace(
            result,
            usage=recolte.total.with_duration(
                _ecoule_ms(debut),
                approval_ms=deliberation.credit.ecoule_ms(),
                slot_wait_ms=attente_creneau_ms,
                workshop_wait_ms=attente_atelier_ms,
            ),
            blocages=tuple(blocages),
        )
        if result.au_plafond and self._plafonds.suspend(journal.run_id):
            # Au plafond, la tâche n'est pas soldée (#1182) : elle est **mise de
            # côté**, et la boucle demande à la personne ce qu'elle veut. Ni
            # écart de checklist ni fusion — l'un et l'autre se disent à la
            # clôture, qui n'a pas eu lieu —, et pas d'étape finale : le Kanban
            # garde la tâche « en cours », elle reprendra ou sera soldée sur la
            # décision. Sa branche a déjà reçu ce que le worktree portait
            # (`_solder_la_branche`) : rien de son travail n'est perdu.
            self._consigne_mise_de_cote(task, agent_execute, result, journal)
            return result
        # L'écart entre le verdict et la checklist (#944) : dit **avant** l'étape
        # terminale, pour qu'il soit déjà au journal quand la tâche s'y annonce
        # terminée — une tâche ne peut pas s'afficher « Terminée » sur une
        # checklist incomplète sans qu'on sache laquelle de ses étapes ne l'est
        # pas. Muet dans tous les autres cas.
        self._consigne_ecart_checklist(task, agent_execute, suivi, result, journal)
        # Le dernier mètre (#705) : la tâche est soldée, son worktree démonté et
        # sa branche écrite — c'est le seul instant où « dès qu'elle est soldée »
        # veut dire quelque chose. **Avant** l'étape terminale et non après : la
        # tâche n'est annoncée terminée qu'une fois le geste tenté, et la boucle
        # ne libère les tâches qui en dépendent qu'au retour de `execute`, donc
        # leur worktree part d'une branche de base qui porte déjà ce travail.
        fusion = await self._fusionne_dans_le_projet(task, result, journal, en_place=en_place)
        # Et une fusion refusée ne se solde plus « terminée » (#1548) : le
        # travail n'est pas dans le projet, l'aval ne doit pas partir comme s'il
        # l'était, et le run ne doit pas le dire livré.
        result = _livree_hors_du_projet(result, fusion)
        journal.consigne(
            etape=task.id,
            nom=task.title,
            agent=result.agent,
            role=result.role,
            # Une tâche à qui il manque un prérequis constaté n'échoue pas quand la
            # boucle sait le proposer (#1181) : elle est **suspendue** sur la
            # personne qui peut le donner. Le résultat rendu à la boucle reste un
            # échec — c'est lui qu'elle rattrape —, seul l'écran lit l'attente.
            statut=(
                STATUT_EN_ATTENTE_VALIDATION
                if self.suspendue(result)
                else result.statut
            ),
            entree=entree,
            sortie=result.sortie,
            erreur=result.erreur,
            usage=result.usage,
            playbook_version=result.playbook_version,
            ticket=task.ticket,
            projet_id=task.project_id,
            # La description que le plan porte déjà (#246) : le moteur ne fait
            # que la transporter, le journal étant le seul chemin par lequel
            # elle atteint le panneau de détail de la Control Tower (#251).
            # Étapes et liens ne viennent pas d'ici — ils se consignent en cours
            # d'exécution (`detail_tache.consigne_detail`), le plan n'en portant
            # aucun (`packages/shared/schemas/task.schema.json`).
            description=task.description,
            # A text to report (#1764): the issue carries its verdict, so that whoever
            # reads « terminée » reads with it « à reporter dans le projet ».
            **_verdict_of_text_to_report(result, recette),
        )
        return result

    def continuer_avec_l_equipe(self, run_id: str) -> None:
        """Retient que `run_id` travaille avec l'équipe telle qu'elle est (#1260).

        Relu à chaque routage de ce run (`execute`) : une tâche dont personne n'a
        le métier y va au rôle le plus proche. C'est ce qui manquait à la voie
        « décliner / pas de réponse » de #1227 — le run continuait, mais ses tâches
        de conception partaient « à assigner » et le reste du plan se bloquait
        derrière elles.
        """
        self._equipe_actuelle.add(run_id)

    def equipe_completee(self, run_id: str, competences: Collection[str]) -> None:
        """Retient les compétences pour lesquelles `run_id` a recruté un rôle (#1260).

        Relues à chaque routage de ce run : une tâche qui en demande une va à un
        rôle qui la couvre. Le run `2f7aae8437f4` (S6, 2026-09-24) a recruté un
        Designer pour une tâche `ui` + `frontend`, puis l'a vue partir au
        développeur sur un ex æquo — alors que le fil venait de dire le contraire.

        Elles **s'ajoutent** depuis #1181 : un rôle peut désormais se recruter en
        cours de run, pour une tâche que personne ne savait prendre, après celui
        que le plan avait appelé — le second ne défait pas la promesse du premier.
        """
        self._recrutees[run_id] = self._recrutees.get(run_id, frozenset()) | frozenset(
            competences
        )

    def retient_le_brief(self, run_id: str, brief: Brief) -> None:
        """Cf. `TaskExecutor.retient_le_brief` — relu à chaque tâche de ce run (#1402).

        Le dernier dit l'emporte : un run ne reçoit qu'un brief, et le redire ne
        peut que le préciser.
        """
        self._briefs[run_id] = brief

    def retient_les_accords(
        self,
        run_id: str,
        obtenus: Mapping[str, AccordFusion],
        ranger: RangerAccord,
    ) -> None:
        """Cf. `TaskExecutor.retient_les_accords` — relus par `_accord_de_fusion` (#1504).

        Un accord déjà présent l'emporte sur celui qu'on rend : dans ce process, il
        est au moins aussi frais que ce que le magasin a gardé de lui.
        """
        for projet_id, accord in obtenus.items():
            self._accords_fusion.setdefault((run_id, projet_id), accord)
        self._rangements_accords[run_id] = ranger

    @asynccontextmanager
    async def tient_le_run(self, run_id: str) -> AsyncIterator[None]:
        """Cf. `TaskExecutor.tient_le_run` — les miroirs du run partent à sa sortie (#1497).

        Le retrait d'un miroir dure le temps d'effacer un arbre (7,7 s pour la racine de
        S12) : il se joue dans un fil, hors de la boucle asyncio. Un run annulé pendant
        ce temps n'interrompt pas le retrait, qui finit dans son fil. Où ranger ses
        accords d'écriture (#1504) part avec lui.
        """
        self._miroirs.ouvrir(run_id)
        try:
            yield
        finally:
            self._rangements_accords.pop(run_id, None)
            await asyncio.to_thread(self._miroirs.retirer, run_id)

    async def recette_du_run(
        self,
        run_id: str,
        projet_id: str | None,
        resultats: Sequence[TaskResult],
        journal: RunJournal,
        *,
        modele: str,
    ) -> RecetteDuRun | None:
        """Cf. `TaskExecutor.recette_du_run` — ici, dans le miroir du projet (#1530).

        Le **livrable intégré** est la racine du projet, toutes les fusions faites. Il se
        vérifie comme la livraison d'une tâche d'un projet non versionné : dans un
        **miroir** de la racine (#1496) — celui du run quand il en a un (#1497), déjà
        synchronisé par ses tâches, sinon le sien —, jamais dans la racine. Un miroir
        impossible rend chaque commande « non jouée », avec son motif.

        Le vérificateur juge au niveau de `modele` — celui du Chef de projet, qui
        jugeait déjà les échecs du run —, sous le plafond de dépense en vigueur, et
        son usage est mesuré sur l'étape `recette`, que le grand livre porte sur sa
        propre ligne (`RunCost.recette`). Une recette sans aucune tâche aboutie ne
        coûte rien : il n'y a rien d'intégré à confronter, et elle le dit.

        La recette s'écrit ensuite dans le projet (`ecrire_dans_le_projet`) — sur un
        projet versionné, sous l'accord d'écriture que le run a reçu (#706), et sous
        le verrou de ses fusions.
        """
        brief = self._briefs.get(run_id)
        if self._verificateur is None or brief is None or not brief.acceptance_criteria:
            return None
        debut = perf_counter()
        criteres = brief.acceptance_criteria
        projet = (
            self._projets.read(projet_id)
            if projet_id is not None and self._projets is not None
            else None
        )
        usage = StepUsage()
        if not any(resultat.ok for resultat in resultats):
            recette = recette_non_jouee(
                criteres,
                "aucune tâche du run n'a abouti : il n'y a pas de livrable intégré à confronter",
            )
        else:
            anterieurs = await self._constats_des_taches(projet, resultats, journal)
            with collect_usage(spending_cap=self._plafonds.controle(journal)) as recolte:
                async with self._lieu_de_la_recette(run_id, projet) as (
                    espace,
                    origine,
                    empechement,
                ):
                    livraison = Livraison(
                        sortie=_compte_rendu_du_run(resultats),
                        fichiers=_fichiers_du_run(resultats),
                        espace=espace,
                        portee=(
                            portee_de(espace, projet)
                            if espace is not None and not empechement
                            else None
                        ),
                        origine=origine,
                        empechement=empechement,
                        projet=projet,
                        agreed_texts=_agreed_texts_du_run(resultats),
                    )
                    recette = await recetter(
                        self._verificateur,
                        criteres,
                        livraison,
                        modele=modele,
                        brief=brief,
                        relance=self._relance,
                        anterieurs=anterieurs,
                    )
            usage = recolte.total
        recette, redaction = await self._ecrit_la_recette(recette, projet, run_id, brief)
        usage = usage.merge(redaction)
        journal.consigne(
            etape=STEP_ACCEPTANCE,
            nom="Recette du run — les critères du brief",
            agent=ACTEUR_ORCHESTRATEUR,
            role=ROLE_ORCHESTRATEUR,
            statut=recette.statut,
            entree=f"{len(criteres)} critère(s) d'acceptation du brief, sur le livrable intégré",
            sortie=recette.resume(),
            description=recette.preuves(),
            usage=usage.with_duration(_ecoule_ms(debut)),
            projet_id=projet_id,
            verification=recette.to_dict(),
        )
        return recette

    async def _constats_des_taches(
        self, projet: Project | None, resultats: Sequence[TaskResult], journal: RunJournal
    ) -> tuple[ConstatAnterieur, ...]:
        """Ce que les vérifications des tâches abouties ont constaté, et sur quel arbre (#1680).

        L'empreinte du livrable intégré se relève sur la racine elle-même, avant que la
        recette n'en fasse le miroir : c'est l'arbre que la personne reçoit, et celui que
        l'empreinte de chaque vérification doit égaler pour que son constat se reprenne.
        """
        empreinte = ""
        if projet is not None:
            try:
                racine = validate_root(projet.root)
            except RootRejected:
                racine = None
            if racine is not None:
                empreinte = await asyncio.to_thread(empreinte_du_livrable, racine, projet)
        return constats_anterieurs(
            [(resultat.task_id, resultat.titre) for resultat in resultats if resultat.ok],
            journal.records,
            empreinte,
        )

    @asynccontextmanager
    async def _lieu_de_la_recette(
        self, run_id: str, projet: Project | None
    ) -> AsyncIterator[tuple[Path | None, Path | None, str]]:
        """Où la recette joue : `(espace, origine, empechement)` — le miroir et la racine (#1530).

        Sans projet, il n'y a pas d'espace : la recette ne juge que des lectures. Un
        miroir qui ne se fait pas laisse l'espace sur la racine **avec un
        empêchement**, la règle de `Recette` : aucune commande n'y est alors jouée,
        chacune est dite non jouée avec ce motif.
        """
        if projet is None:
            yield None, None, ""
            return
        try:
            racine = validate_root(projet.root)
        except RootRejected as refus:
            yield None, None, f"la racine du projet n'est plus admissible : {refus}"
            return
        with self._miroirs.prete(run_id, racine) as du_run:
            gere = nullcontext(du_run) if du_run is not None else miroir_de_verification(racine)
            with gere as miroir:
                try:
                    chemin: Path | None = await asyncio.to_thread(miroir.synchroniser)
                    empechement = ""
                except CopieImpossible as exc:
                    chemin, empechement = None, f"le miroir du projet n'a pas pu être fait — {exc}"
                if chemin is None:
                    yield racine, None, empechement
                else:
                    yield chemin, racine, ""

    async def _ecrit_la_recette(
        self, recette: RecetteDuRun, projet: Project | None, run_id: str, brief: Brief
    ) -> tuple[RecetteDuRun, StepUsage]:
        """La recette, écrite dans le projet du run — et ce qu'il en est advenu (#1530).

        Rend aussi ce qu'a coûté la rédaction de son commit dans la convention du projet
        (#1507), que l'étape `recette` porte.
        """
        if projet is None:
            return replace(
                recette,
                ecriture="ce run n'a pas de projet : la recette se lit au journal et dans le récit",
            ), StepUsage()
        accord = self._accords_fusion.get((run_id, projet.id))
        accorde = accord is not None and accord.approuve
        texte = recette.en_markdown(
            objectif=brief.goal,
            run_id=run_id,
            horodatage=datetime.now(UTC).strftime("%Y-%m-%d à %H:%M UTC"),
        )
        message, cout = (
            await self._message_de_recette(projet, run_id, brief)
            if accorde and projet.versioned
            else ("", StepUsage())
        )
        async with self._verrou_projet(projet.id):
            fichier, raison = await asyncio.to_thread(
                ecrire_dans_le_projet, projet, run_id, texte, accorde=accorde, message=message
            )
        return replace(recette, fichier=fichier, ecriture=raison), cout

    async def _message_de_recette(
        self, projet: Project, run_id: str, brief: Brief
    ) -> tuple[str, StepUsage]:
        """Le message du commit de la recette, dans la convention de commit du projet (#1507).

        Même règle que la fusion (`_message_de_fusion`) : `""` — le message de Maestro —
        quand le projet n'a aucune convention, et le modèle n'est pas appelé. Le brief du
        run lui est donné : la référence que la convention exige s'y lit (#1679).
        """
        convention = await asyncio.to_thread(
            lambda: outillage_du_projet(projet).convention_de_commit
        )
        if not convention:
            return "", StepUsage()
        changement = (
            f"dépose `{chemin_de_la_recette(run_id)}`, la recette du run : chaque critère "
            "d'acceptation du brief confronté au livrable intégré, avec son verdict"
        )
        with collect_usage() as recolte:
            message = await self._redacteur.message(
                convention=convention, change=changement, request=brief.frame()
            )
        return message, recolte.total

    def derive_les_instances(
        self, run_id: str, projet_id: str, largeur: int
    ) -> InstancesDerivees | None:
        """Cf. `TaskExecutor.derive_les_instances` — ici, sur la jauge de cet exécuteur (#1299).

        Le plafond est retenu pour le run **dès qu'une jauge est câblée**, quel que
        soit le régime du projet au départ : il ne s'applique qu'aux prises faites sur
        un projet versionné (`_plafond_instances`, relu à chaque prise), donc un projet
        versionné pendant le run en profite pour ses tâches suivantes. Il n'est
        **annoncé** — rendu — que si le projet l'est déjà : sur un projet non versionné,
        l'atelier de #839 fait passer les tâches une à une, et dire « jusqu'à trois de
        front » serait faux.

        Les agents qui ont fixé leurs instances sont nommés dans ce qui est rendu : ils
        gardent leur réglage, et l'annonce doit expliquer la file qu'ils imposent.
        """
        if self._capacites is None:
            return None
        depot = self._capacites.pour_projet(projet_id)
        derivees = InstancesDerivees(
            largeur=largeur,
            reglees=tuple(c for c in depot.lister() if c.actif and c.fixe_ses_instances),
        )
        self._instances_derivees[run_id] = derivees
        projet = self._projets.read(projet_id) if self._projets is not None else None
        if projet is None or not projet.versioned:
            return None
        return derivees

    @property
    def sait_accepter_une_livraison(self) -> bool:
        """Cf. `TaskExecutor.sait_accepter_une_livraison` — ici, oui : la fusion est en process."""
        return True

    async def accepte_la_livraison(
        self, task: Task, result: TaskResult, journal: RunJournal
    ) -> TaskResult:
        """Solde la livraison que la personne prend telle quelle (#1396) : fusion, puis terminée.

        Le dernier mètre d'`execute`, rejoué sur décision. La tâche s'était close en
        échec — rien de vérifié, donc rien de fusionné, et la ligne de projet l'a
        dit —, et la personne accepte ce que le vérificateur n'a pas pu juger. Sur
        un projet versionné, sa branche est fusionnée **maintenant**, sous le même
        accord d'écriture que les autres fusions du run (#706), et **avant**
        l'étape terminale pour la raison d'`execute` : l'aval part d'une base qui
        porte ce travail. En place, la livraison est déjà dans la racine, et la
        ligne de projet l'a recensée comme celle d'une tâche réussie (#1388).

        L'étape terminale est à **usage nul**, comme celle d'un redécoupage abouti :
        ce que la tâche a coûté est déjà porté par son étape d'échec. Le résultat
        garde `verification_en_panne` — terminée sur décision, elle n'a toujours
        pas été vérifiée, et le rapport ne doit pas dire le contraire. Et une
        livraison prise telle quelle dont la fusion est **refusée** n'est pas
        terminée non plus (#1548) : la personne a accepté un travail, pas son
        absence du projet.
        """
        accepte = replace(result, statut=STATUT_TERMINEE, erreur=None)
        projet = self._projet(task)
        if projet is not None and projet.versioned:
            fusion = await self._fusionne_dans_le_projet(task, accepte, journal, en_place=False)
            # Prise telle quelle, mais pas entrée dans le projet (#1548) : pas terminée.
            accepte = _livree_hors_du_projet(accepte, fusion)
        journal.consigne(
            etape=task.id,
            nom=task.title,
            agent=accepte.agent,
            role=accepte.role,
            statut=accepte.statut,
            entree=task.description,
            sortie=accepte.sortie,
            erreur=accepte.erreur,
            usage=StepUsage(),
            playbook_version=accepte.playbook_version,
            ticket=task.ticket,
            projet_id=task.project_id,
            description=task.description,
        )
        return accepte

    def suspendue(self, result: TaskResult) -> bool:
        """Cf. `TaskExecutor.suspendue` — ici, dès qu'on a dit à l'exécuteur de suspendre."""
        return (
            self._suspendre_sur_prerequis
            and result.statut == STATUT_ECHEC
            and result.prerequis is not None
        )

    def _modele_du_verificateur(self, agent: Agent) -> str:
        """Le modèle que le vérificateur demande pour juger le travail de `agent` (#1758).

        Le vérificateur parle au fournisseur du run. Il prend le modèle de l'agent
        quand c'est aussi ce fournisseur qui l'exécute ; un agent confié à un autre
        fournisseur a un modèle que celui du run ne sert pas, et le vérificateur
        garde alors le défaut du run.
        """
        if agent.fournisseur is None or agent.fournisseur == self._provider.name:
            return agent.modele
        return self._modele or MODELE_EXECUTANT_DEFAUT

    def _recette(
        self,
        task: Task,
        agent: Agent,
        dependances: Sequence[TaskResult],
        journal: RunJournal,
        brief: Brief | None = None,
    ) -> Recette | None:
        """La boucle de vérification de cette exécution (#1177) — None sans vérificateur.

        Trois choses s'y ferment ici, parce que c'est ici qu'on les connaît : le
        **modèle** de l'agent (le vérificateur juge au même niveau que celui qui a
        produit, sauf modèle réglé sur lui), l'**amont** — les tâches réussies dont
        celle-ci dépend, seules cibles d'un renvoi de QA — et la **portée** de
        l'espace de travail, celle-là même qui garde les commandes de l'agent
        (`portee_de`). Le projet est relu une fois, à la naissance de la recette.
        Le **brief** du run (#1402) y entre tel que l'agent l'a lu.

        L'**outillage** du projet aussi (#1507), tel que l'agent l'a reçu : ses
        vérifications et sa convention de commit valent pour la livraison. Sur une
        copie de travail d'un projet que Maestro a outillé — son manifeste lu —, chaque
        livraison dit en plus l'état de sa branche (`etat_de_la_branche`) : ce qu'elle
        porte, ce qui n'est pas commité, et ce qu'elle a changé de la comptabilité de
        Maestro. Pas seulement quand une convention de commit est retenue : le
        manifeste se garde sur tout projet outillé (S12, 2026-10-26).
        """
        if self._verificateur is None:
            return None
        projet = self._projet(task)
        outillage = outillage_du_projet(projet)
        base = projet.vcs.base_branch if projet is not None and projet.vcs is not None else ""
        branche_a_juger = bool(base) and bool(outillage.manifeste)
        return Recette(
            verificateur=self._verificateur,
            tache=task,
            modele=self._modele_du_verificateur(agent),
            amont=tuple(
                Amont(tache_id=dep.task_id, titre=dep.titre, role=dep.role)
                for dep in dependances
                if dep.ok
            ),
            portee_de=lambda espace: portee_de(espace, projet),
            on_verdict=lambda verdict, livraison: self._consigne_verification(
                task, agent, verdict, livraison, journal
            ),
            # Un vérificateur en panne se relance comme un aléa de l'agent (#1388) —
            # la même politique —, mais seul : la session de l'agent ne se rejoue pas.
            relance=self._relance,
            brief=brief,
            outillage=outillage.instructions,
            etat_de_la_branche=(
                (lambda espace: etat_de_la_branche(espace, base)) if branche_a_juger else None
            ),
            # L'arbre que chaque verdict juge, pour que la recette sache si c'est le sien
            # (#1680).
            empreinte_de=(
                (lambda espace: empreinte_du_livrable(espace, projet))
                if projet is not None
                else None
            ),
            projet=projet,
        )

    def _juge_de_livraison(
        self,
        task: Task,
        agent: Agent,
        projet: Project | None,
        recette: Recette | None,
        journal: RunJournal | None,
    ) -> Recette | _ConfrontationALaBase | None:
        """Ce qui juge chaque livraison outillée : la recette, et sur un projet versionné, la base.

        Sur un projet versionné, la livraison qui tient est confrontée à la branche
        de travail du projet (#1548, `_ConfrontationALaBase`) — **avec ou sans
        vérificateur** : ce que Git refuserait n'a rien à voir avec ce qu'un juge
        dit du travail. Ailleurs il n'y a pas de fusion à préparer — la racine d'un
        projet non versionné reçoit l'agent en place, un espace jetable n'entre
        nulle part —, et la recette reste seule, comme avant.
        """
        if projet is None or not projet.versioned:
            return recette
        return _ConfrontationALaBase(
            projet=projet,
            tache_id=task.id,
            recette=recette,
            on_conflit=(
                None
                if journal is None
                else lambda conflit: self._consigne_activite(
                    task,
                    agent,
                    f"Livraison rendue à l'agent avant la fusion — {conflit.resume()}.",
                    journal,
                )
            ),
        )

    def _consigne_verification(
        self,
        task: Task,
        agent: Agent,
        verdict: VerdictVerification,
        livraison: int,
        journal: RunJournal,
    ) -> None:
        """Trace une vérification au journal (#1177) — donc au fil et au détail de la tâche.

        Étape dédiée `<task.id>:verification`, une par livraison vérifiée. Étape
        annexe et non statut de tâche, comme `:fusion` : la tâche ne change pas de
        colonne pendant qu'on la vérifie — c'est son issue, consignée ensuite par
        `execute`, qui dit si elle tient. `sortie` porte le verdict en une ligne
        (ce que le fil prononce), `description` les preuves en clair, et
        `verification` le verdict structuré, contrôle par contrôle — ce que le
        panneau de détail de la tâche rend.

        Usage nul : l'appel du vérificateur tombe dans la mesure de la tâche, que
        son étape finale porte — le compter ici le compterait deux fois.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_VERIFICATION}",
            nom=f"Vérification — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut=verdict.statut,
            entree=f"livraison n° {livraison}",
            sortie=verdict.resume(),
            description=verdict.preuves(),
            usage=StepUsage(),
            projet_id=task.project_id,
            verification={**verdict.to_dict(), "livraison": livraison},
        )

    @property
    def plafonds(self) -> Plafonds:
        """Les plafonds en vigueur de chaque run — ceux que la boucle relève (#1182)."""
        return self._plafonds

    def _consigne_mise_de_cote(
        self,
        task: Task,
        agent: Agent | None,
        result: TaskResult,
        journal: RunJournal,
    ) -> None:
        """Écrit au journal qu'une tâche est mise de côté au plafond (#1182) — sa dépense comprise.

        Étape annexe `<tâche>:plafond`, et c'est elle qui porte l'usage de la
        tentative interrompue : c'est ce qui la fait entrer au grand livre, donc
        compter sous le plafond relu à chaque mesure, sans solder la tâche. Le
        pont en fait une activité de la tâche — elle ne change pas de colonne.

        Une tâche **jamais démarrée** (le budget était déjà atteint quand elle
        s'est présentée) ne laisse rien : elle n'a ni travail à conserver ni
        dépense à compter, et une ligne par tâche en attente ne dirait rien que la
        question du run ne dise déjà.
        """
        if agent is None:
            return
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_PLAFOND}",
            nom=task.title,
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_TACHE_SUSPENDUE,
            entree="",
            sortie=(
                "tâche mise de côté : le budget du run est atteint, son travail est "
                "conservé et elle reprendra sur la décision de l'utilisateur"
            ),
            erreur=result.erreur,
            usage=result.usage,
            ticket=task.ticket,
            projet_id=task.project_id,
        )

    def _equipe(self, projet_id: str | None) -> tuple[Agent, ...] | None:
        """Les agents candidats pour une tâche de `projet_id` — None : ceux du câblage.

        Le catalogue du routeur est figé à la construction ; un agent créé dans
        un projet naît après, et dans le dossier de ce projet (#1038). Sans cette
        relecture, un agent recruté pour un projet ne recevrait jamais de tâche —
        une régression, pas un choix de routage.

        La règle elle-même vit dans `maestro.agents.store.catalogue_du_projet`
        depuis #1041 : la boucle l'applique aussi, pour découper l'objectif sur
        l'équipe qui l'exécutera. Deux exemplaires finiraient par ne plus rendre
        le même catalogue, et le plan partirait tout entier en repli « à
        assigner » sans que rien ne le dise.

        ⚠ Un **tuple vide** n'est pas un des cas `None` (#1042) : c'est un projet
        qui n'a encore recruté personne, et le routeur le traite comme tel — ses
        tâches restent « à assigner » au lieu d'aller aux rôles du code. C'est la
        différence entre « je ne sais pas » et « il n'y a personne », et elle se
        lit jusque dans la raison du repli.
        """
        return catalogue_du_projet(self._agents_store, projet_id, self._modele)

    def _desactives(self, projet_id: str | None = None) -> frozenset[str]:
        """Les agents désactivés (#86), relus dans le dépôt à chaque tâche.

        C'est la moitié « ne reçoit plus de tâches » du contrôle de capacité :
        le routage les écarte des candidats — la tâche va au meilleur agent
        restant, ou en repli « à assigner ». Vide sans dépôt câblé.

        Lu **dans le projet de la tâche** depuis #1038 : un agent désactivé pour
        un projet reste disponible pour les autres. Le réglage du gabarit vaut
        tant que le projet n'a rien posé par-dessus.
        """
        if self._capacites is None:
            return frozenset()
        return self._capacites.pour_projet(projet_id).inactifs()

    def _plafond_instances(
        self,
        depot: CapacityStore,
        nom: str,
        task: Task | None,
        journal: RunJournal | None,
    ) -> int:
        """Le plafond d'instances de `nom` pour cette prise — relu à chacune (#86, #1299).

        Trois régimes, dans cet ordre, et l'ordre est la décision :

        1. **un réglage explicite** de la personne l'emporte toujours
           (`CapaciteAgent.fixe_ses_instances`) — `instances_max = 1` reste 1 ;
        2. sinon, sur un projet **versionné**, le plafond que le run a dérivé de la
           largeur de son plan (`derive_les_instances`) : chaque tâche y travaille dans
           son worktree, et rien n'oblige deux tâches indépendantes à s'attendre ;
        3. sinon, le défaut du dépôt — une instance. C'est le cas d'un projet non
           versionné, où l'atelier de #839 sérialise de toute façon, et de toute prise
           hors d'un run qui a dérivé quelque chose (exécution directe, tests).

        Le projet est relu ici plutôt que retenu : versionné pendant le run, il libère
        les prises suivantes — la règle de l'application à chaud.
        """
        capacite = depot.lire(nom)
        if capacite.fixe_ses_instances or task is None or journal is None:
            return capacite.instances
        derivees = self._instances_derivees.get(journal.run_id)
        if derivees is None:
            return capacite.instances
        projet = self._projet(task)
        if projet is None or not projet.versioned:
            return capacite.instances
        return derivees.instances

    def _creneau_capacite(
        self,
        nom: str,
        projet_id: str | None = None,
        *,
        task: Task | None = None,
        journal: RunJournal | None = None,
    ) -> AbstractAsyncContextManager[None]:
        """Un créneau d'exécution de l'agent `nom`, borné à son plafond d'instances (#86).

        Le plafond est relu dans le dépôt à chaque prise (application à chaud,
        comme les playbooks) : ajuster les instances depuis la Control Tower
        vaut pour la prochaine tâche disputée. Sans dépôt câblé, aucun plafond —
        comportement historique. Relu **dans le projet de la tâche** (#1038).

        ⚠ La jauge, elle, reste celle de l'exécuteur, et c'est voulu : le nombre
        d'instances est un plafond **de ce que le poste fait tourner en même
        temps** pour cet agent, pas un quota par projet. Deux projets qui
        accordent trois instances au même agent n'en ouvrent pas six.

        Une tâche **retenue** par un agent au complet le dit depuis #1298 : c'est
        l'instant, et le seul, où le moteur sait qu'une instance fait passer des
        tâches une à une (`_signale_instances`). Avant, rien ne le montrait.
        """
        capacites = self._capacites
        if capacites is None:
            return nullcontext()
        depot = capacites.pour_projet(projet_id)
        on_attente = (
            None
            if task is None or journal is None
            else lambda plafond: self._signale_instances(task, nom, plafond, journal)
        )
        return self._jauge.creneau(
            nom,
            lambda: self._plafond_instances(depot, nom, task, journal),
            on_attente=on_attente,
        )

    def _signale_instances(
        self, task: Task, agent: str, plafond: int, journal: RunJournal
    ) -> None:
        """Consigne qu'un agent au complet fait passer des tâches une à une (#1298) — une fois.

        Une fois par run et par agent : la cause est la même pour sa troisième
        tâche retenue que pour la deuxième, et la répéter ferait du fil d'activité
        un compteur d'attentes. Étape de run `cadence`, comme la cause posée au
        départ par la boucle — ce n'est pas un fait de la tâche retenue, c'est un
        fait de l'agent.
        """
        cle = (journal.run_id, agent)
        if cle in self._instances_signalees:
            return
        self._instances_signalees.add(cle)
        consigne_cadence(
            journal,
            Cadence(cause=CAUSE_INSTANCES, agent=agent, instances=plafond),
            STATUT_UNE_A_UNE,
            agent=ACTEUR_ORCHESTRATEUR,
            role=ROLE_ORCHESTRATEUR,
            projet_id=task.project_id,
        )

    def atelier_du_projet(self, projet_id: str) -> str | None:
        """Cf. `TaskExecutor.atelier_du_projet` — ici, le projet non versionné de ce dépôt.

        Lu par la même règle que `_atelier_projet` applique à chaque tâche : un
        projet déclaré, non versionné, dans le dépôt câblé. C'est ce qui fait de la
        cause « projet non versionné » un fait du moteur et non une supposition.
        """
        if self._projets is None:
            return None
        projet = self._projets.read(projet_id)
        if projet is None or projet.versioned:
            return None
        return projet.name

    async def versionner_le_projet(self, projet_id: str) -> Project:
        """Met le projet sous Git **entre deux tâches**, avant celles qui attendent (#1298).

        Le verbe est celui de #704 (`ProjectStore.enable_versioning`) : `git init`, puis un
        premier commit de toute la racine — donc de ce que les tâches déjà soldées
        y ont écrit. Ce qui est propre à ce geste est **quand** il a lieu :

        - **sous l'atelier** (`_verrou_projet`) : aucune tâche n'écrit dans la racine
          pendant qu'on l'enregistre, sans quoi le premier commit prendrait un
          travail à moitié fait, et la tâche qui continuerait d'écrire laisserait
          la racine sale — donc toutes les fusions suivantes refusées ;
        - **avant les tâches qui attendent l'atelier** : elles l'attendaient pour
          écrire en place ; annoncé (`_versionnements`), le versionnement passe
          devant, et elles repartent chacune dans sa copie, de front. Sans cette
          priorité, un niveau de quatre tâches déjà en file passerait encore une à
          une, et l'accord ne libérerait que les niveaux suivants.

        Lève ce que le verbe lève — `VersioningRejected` et `RootRejected`
        motivées, la racine restant dans l'état d'avant ; `ValueError` pour un
        projet inconnu ou sans dépôt câblé. Les tâches en attente relisent le projet
        dans tous les cas, et reprennent en place s'il n'a pas changé.
        """
        depot = self._projets
        if depot is None:
            raise ValueError("aucun dépôt de projets n'est câblé : rien à mettre sous Git.")
        verrou = self._verrou_projet(projet_id)
        signal = asyncio.Event()
        self._versionnements[projet_id] = signal
        try:
            async with verrou:
                return await asyncio.to_thread(depot.enable_versioning, projet_id)
        finally:
            self._versionnements.pop(projet_id, None)
            signal.set()

    @asynccontextmanager
    async def _atelier_projet(self, task: Task) -> AsyncIterator[bool]:
        """L'atelier de `task` : la racine d'un projet non versionné, une tâche à la fois (#839).

        C'est le régime de concurrence du projet non versionné, **écrit** parce que
        le ticket l'exige : **sérialisation par projet**. Les trois options —
        sous-dossier par tâche, verrou, sérialisation — ont été pesées ainsi : un
        sous-dossier par tâche salirait le projet de l'utilisateur de dossiers
        nommés d'après des identifiants de tâche et empêcherait une tâche de
        partir du travail de la précédente (le défaut B2 de #568, recréé) ; un
        verrou par fichier ne protège pas d'un `rm`, d'un `mv` ni d'un
        `npm install` qui réécrit un arbre. Reste la sérialisation : c'est la
        réponse **exacte** à l'objection de D2 — « cinq agents en parallèle dans
        un même arbre » — sans en changer le support, et un projet non versionné
        est le plus souvent neuf et petit, donc la perte de parallélisme y coûte
        peu. Le worktree d'un projet **versionné** garde tout son parallélisme :
        les arbres sont séparés par construction, la fusion (#705) est le seul
        geste sérialisé, et c'est le **même verrou** (`_verrou_projet`) qui sert
        ici — les deux usages ne se rencontrent qu'au passage d'un régime à
        l'autre (#1298), où le verrou est justement ce qui rend le passage sûr.

        Portée à connaître : le verrou est celui **de ce processus**. Deux runs
        lancés séparément sur le même projet non versionné (deux hôtes détachés,
        `maestro.controltower.hote_detache`) ne sont pas sérialisés entre eux —
        un verrou de fichier dans la racine salirait le projet, hors de la racine
        il faudrait l'indexer par poste ; ni l'un ni l'autre n'a été jugé
        nécessaire tant que la Control Tower lance un run à la fois par projet.

        Aucun effet pour une tâche sans projet, un dépôt non câblé, un projet
        introuvable ou un projet versionné. Rend **si la tâche travaille en place**
        — c'est ce que sa fusion relira (`_fusionne_dans_le_projet`).

        Depuis #1298, un projet peut **changer de régime pendant le run** : un
        versionnement accordé dans le fil (`versionner_le_projet`) passe devant les
        tâches qui attendent l'atelier, et chacune relit le projet quand son tour
        vient. Versionné entre-temps, elle ne prend pas le verrou : elle part dans
        sa copie, de front avec les autres. C'est aussi pourquoi le projet est relu
        **après** la prise — une mise sous Git faite par la route des projets
        pendant l'attente vaut comme celle du fil.
        """
        verrou = await self._prendre_l_atelier(task)
        try:
            yield verrou is not None
        finally:
            if verrou is not None:
                verrou.release()

    async def _prendre_l_atelier(self, task: Task) -> asyncio.Lock | None:
        """Le verrou de l'atelier, pris — ou None quand la tâche n'a pas à l'attendre.

        Une boucle, parce que la réponse peut changer pendant qu'on attend : un
        versionnement annoncé se laisse passer (la tâche relâche le verrou et
        attend son issue), puis le projet est relu. La boucle se termine toujours :
        un versionnement annoncé lève son signal dans tous les cas, même en échec.
        """
        while True:
            projet = self._projet(task)
            if projet is None or projet.versioned:
                return None
            verrou = self._verrou_projet(projet.id)
            annonce = self._versionnements.get(projet.id)
            if annonce is not None:
                await annonce.wait()
                continue
            await verrou.acquire()
            if projet.id in self._versionnements:
                # Accordé pendant qu'on attendait : il passe devant, la tâche
                # relira le projet une fois qu'il aura abouti.
                verrou.release()
                continue
            relu = self._projet(task)
            if relu is None or relu.versioned:
                verrou.release()
                return None
            return verrou

    def _serveurs_mcp(
        self, agent: str, projet_id: str | None = None
    ) -> tuple[ServeurMcp, ...]:
        """Les serveurs MCP déclarés pour `agent`, relus à chaque tâche (#104).

        Même application **à chaud** que les playbooks : une déclaration ajoutée
        ou corrigée dans le dépôt vaut pour la tâche suivante, sans redémarrage.
        Propage le `ValueError` de la validation à la lecture — l'appelant le
        mue en échec de tâche consigné. Vide sans dépôt câblé, ou pour un agent
        sans déclaration — comportement d'origine.

        Lus **dans le projet de la tâche** depuis #1038 : c'est là tout l'objet
        du jalon — un agent partagé monterait chez l'un les serveurs de l'autre.
        """
        if self._mcp is None:
            return ()
        return self._mcp.pour_projet(projet_id).lire(agent)

    def _politique_permissions(
        self, agent: str, projet_id: str | None = None
    ) -> PolitiqueOutils | None:
        """La politique allow/deny de `agent`, relue à chaque tâche (#110).

        Même application **à chaud** que les playbooks et les déclarations
        MCP : une politique ajoutée ou corrigée dans le dépôt vaut pour la
        tâche suivante, sans redémarrage. Propage le `ValueError` de la
        validation à la lecture — l'appelant le mue en échec de tâche
        consigné. None sans dépôt câblé, ou pour un agent sans politique —
        tout permis, comportement d'origine.

        Lue **dans le projet de la tâche** depuis #1038, avec le repli sur le
        gabarit que le dépôt tient : sans lui, ranger les autorisations par
        projet ferait d'un projet neuf un projet **tout permis**.
        """
        if self._permissions is None:
            return None
        return self._permissions.pour_projet(projet_id).lire(agent)

    def _accord_etendu(
        self, agent: str, outil: str, projet_id: str | None, run_id: str
    ) -> Accord | None:
        """L'accord étendu qui dispense cet appel d'une personne (#1185), ou `None`.

        Lu dans les permissions de l'agent, **dans le projet de la tâche**, à chaque
        appel arbitré — pas à la tâche : la personne qui retire un accord depuis la
        fiche de l'agent doit être redemandée dès l'appel suivant, même au milieu
        d'une tâche. La lecture ne coûte qu'un fichier, et seulement sur un appel
        qui aurait sinon dérangé quelqu'un.

        Un dépôt illisible rend `None` : l'appel revient alors à une personne, le
        sens sûr — un accord qu'on ne sait pas relire ne se présume pas.
        """
        if self._permissions is None:
            return None
        try:
            return self._permissions.pour_projet(projet_id).accords().couvre(
                agent, outil, run_id
            )
        except ValueError:
            return None

    def _executant(self, agent: Agent) -> tuple[ModelProvider, Agent]:
        """Le fournisseur qui exécute `agent`, et l'agent muni du modèle qu'on lui demande (#1758).

        Ce qui a été choisi pour l'agent l'emporte ; le fournisseur et le modèle du
        run ne sont que le défaut de celui qui ne choisit rien. Un choix qui ne peut
        pas servir lève `ReglageAgentRefuse` (une `ValueError`), dont le message est
        le motif. La règle vit dans `maestro.providers.factory.executant_de_l_agent` ;
        importée ici à l'appel, parce que la fabrique tire les adaptateurs et leur SDK.
        """
        if agent.fournisseur is None and not agent.modele_choisi:
            return self._provider, agent
        from maestro.providers.factory import executant_de_l_agent

        fournisseur, modele = executant_de_l_agent(
            self._provider,
            fournisseur=agent.fournisseur,
            modele=agent.modele,
            modele_choisi=agent.modele_choisi,
            reglages=self._reglages if self._reglages is not None else load_settings,
        )
        return fournisseur, agent if modele == agent.modele else replace(agent, modele=modele)

    def _runtime_de(
        self, agent: Agent, fournisseur: ModelProvider | None = None
    ) -> AgentRuntime | None:
        """Le runtime outillé de `agent`, **dérivé de sa fiche** à chaque tâche (#1037).

        Même relecture à chaud que les playbooks, les serveurs MCP et les politiques, et
        pour la même raison : la fiche est ce qui bouge (un modèle surchargé depuis la
        Control Tower, un playbook réécrit, un agent créé après la construction du
        moteur), le runtime n'est qu'un objet dérivé — trois champs et un fournisseur,
        rien à conserver entre deux tâches.

        Le verrou que #1037 lève tenait ici : l'outillage se cherchait dans une table de
        cinq noms, donc un agent défini par sa fiche n'en trouvait aucun et retombait sur
        le chemin texte — sans fichiers, sans écriture dans le projet, sans commandes.
        Désormais tout agent du catalogue a le sien, et les cinq rôles du code passent par
        ce même chemin.

        Une table **injectée** (`runtimes=…`) l'emporte et fait foi telle quelle : un nom
        qui n'y est pas n'a pas de runtime. C'est le seul moyen d'éteindre l'outillage —
        `runtimes={}` — ou de le restreindre, et ce qu'en font les tests.
        """
        if self._runtimes is not None:
            return self._runtimes.get(agent.nom)
        return runtime_outille(fournisseur if fournisseur is not None else self._provider, agent)

    def _playbook_courant(
        self, agent: str, projet_id: str | None = None
    ) -> PlaybookVersion | None:
        """La version courante du playbook stocké de `agent`, relue à chaque tâche (#78).

        C'est la relecture par tâche qui rend l'édition applicable **à chaud** :
        aucun état de playbook ne vit dans l'exécuteur, la version publiée la plus
        récente au moment où la tâche démarre est celle qui exécute. None sans
        dépôt câblé, ou pour un agent jamais édité — l'exécution garde alors les
        prompts du code (catalogue et runtimes), comportement d'origine.

        Lue **dans le projet de la tâche** depuis #1038 : le playbook que ce
        projet a publié, celui du gabarit tant qu'il n'a rien publié.
        """
        if self._playbooks is None:
            return None
        return self._playbooks.pour_projet(projet_id).lire(agent)

    def _projet(self, task: Task) -> Project | None:
        """Le projet dans lequel `task` travaille, relu à chaque tâche (#224, EF-36).

        Même relecture **à chaud** que les playbooks : le périmètre ou la branche
        de base corrigés depuis la Control Tower valent pour la tâche suivante.

        None dans trois cas, tous ramenés au **`mkdtemp()` d'avant** plutôt qu'à
        un échec : tâche sans `projet_id` (le critère explicite de #224), dépôt
        non câblé (tests et câblages sans Control Tower), et projet référencé mais
        absent du dépôt — un `projet_id` orphelin (projet oublié entre la
        planification et l'exécution) ne condamne pas la tâche, il la ramène au
        comportement qu'elle avait avant ce lot.
        """
        if task.project_id is None or self._projets is None:
            return None
        return self._projets.read(task.project_id)

    async def _fusionne_dans_le_projet(
        self, task: Task, result: TaskResult, journal: RunJournal, *, en_place: bool = False
    ) -> tuple[str, str] | None:
        """Fusionne la branche de la tâche dans le projet dès qu'elle est soldée (#705, D2).

        Rend le statut et la phrase de l'étape `:fusion` consignée — None pour une
        tâche sans projet, qui n'en consigne aucune. C'est sur eux que l'appelant
        juge si le travail est entré (#1548, `_livree_hors_du_projet`).

        Le geste manquant du parent #703 : `maestro.projects.apply` savait
        déjà fusionner, `maestro.sandbox.projet` gardait déjà la branche — il n'y
        avait **aucun appelant en production** (défaut B1 de #568). Le voici, et
        c'est tout ce que ce lot ajoute : le calcul, le contrôle de périmètre et
        l'écriture restent là où ils vivent.

        **Et depuis #839, aucune issue n'est muette.** #705 tenait trois abstentions
        pour « sans rien à raconter » et sortait avant la consigne — or l'une des
        trois était exactement le défaut que #568 avait mesuré : un projet non
        versionné ne produisait **aucune** étape `:fusion`, et un run de 46 min
        pouvait se solder vert sur une racine vide sans qu'une ligne le dise. La
        seule abstention qui reste silencieuse est la tâche **sans projet** — il
        n'y a pas de racine dont parler, et une ligne « aucun projet » sur chaque
        tâche de chaque run sans projet serait du bruit sur tous les écrans. Tout
        le reste se **dit**, par une étape `:fusion` dont le statut nomme le cas :

        - **tâche que personne n'a prise** (repli « à assigner », #1146) — aucun
          agent n'a tourné : la ligne le dit, sous le statut du régime du projet,
          au lieu de raconter un travail qui n'a pas eu lieu (« ce que l'agent a
          écrit avant d'échouer » sur une tâche sans agent) ;
        - **projet introuvable** — la tâche nomme un projet que le dépôt ne
          connaît plus ; elle a travaillé dans un `mkdtemp()` (règle de
          `_projet`) et rien n'a atteint aucune racine (`projet_introuvable`) ;
        - **projet non versionné** — l'agent a travaillé **dans la racine**
          (`maestro.sandbox.en_place`) : la phrase nomme ce qui y a été écrit
          (`ecriture_en_place`), ou dit que la tâche a réussi sans rien y déposer
          (`ecriture_sans_objet`) — c'est **cette** ligne qui manquait. Sur une
          tâche en échec, ce qui a été écrit avant la chute reste dans la racine
          et n'est pas recensé (le livrable d'un échec est vide) : la ligne le
          dit sans compter ;
        - **tâche en échec** sur un projet versionné — rien n'est fusionné et la
          branche reste, intacte, avec le travail que `_solder_la_branche` vient
          d'y commiter (`fusion_non_tentee`). C'est le critère de #705, et le
          seul sens possible : fusionner ce qu'on vient de déclarer raté écrirait
          l'échec dans le projet ;
        - **tâche réussie** sur un projet versionné — la fusion, **sous l'accord
          du run** (#706, `_accord_de_fusion`) : demandé à la première, avec le
          diff, retenu pour les suivantes ; non accordé, la branche reste et la
          ligne dit comment la rattraper (`fusion_non_accordee`).

        Le projet est **relu** ici plutôt que retenu de `_produce` : même
        application à chaud que les playbooks, et un projet supprimé entre-temps
        vaut « introuvable », pas échec. Son **régime**, lui, est celui dans lequel
        la tâche a travaillé (`en_place`, #1298) : versionné entre son dernier geste
        et sa clôture, le projet n'a pas de branche de cette tâche à fusionner — ce
        qu'elle a écrit en place est déjà dans le premier commit.
        """
        if task.project_id is None or self._projets is None:
            return None
        projet = self._projet(task)
        if result.role == ROLE_A_ASSIGNER:
            # Personne n'a pris la tâche (#1146) : aucun agent n'a tourné, donc
            # aucun espace de travail, aucune branche, rien d'écrit. Les trois
            # phrases ci-dessous parlent toutes d'un agent qui a travaillé — même
            # « ce qu'il a écrit avant d'échouer » —, et aucune n'est vraie ici.
            return self._consigne_fusion(
                task,
                result,
                _statut_sans_agent(projet),
                entree=(
                    f"projet {task.project_id}" if projet is None else f"projet {projet.root}"
                ),
                detail=_phrase_sans_agent(projet, task.project_id),
                journal=journal,
            )
        if projet is None:
            return self._consigne_fusion(
                task,
                result,
                STATUT_PROJET_INTROUVABLE,
                entree=f"projet {task.project_id}",
                detail=(
                    f"projet {task.project_id} introuvable dans le dépôt : la tâche a "
                    "travaillé dans un espace jetable et rien n'a atteint aucune racine."
                ),
                journal=journal,
            )
        if not projet.versioned or en_place:
            statut, detail = _ecriture_en_place(projet, result)
            return self._consigne_fusion(
                task,
                result,
                statut,
                entree=f"écriture en place dans {projet.root}",
                detail=detail,
                journal=journal,
            )
        branche = branche_de_tache(task.id)
        entree = f"fusion de {branche}"
        if not result.ok:
            return self._consigne_fusion(
                task,
                result,
                STATUT_FUSION_NON_TENTEE,
                entree=entree,
                detail=(
                    f"tâche en échec : rien n'est fusionné — le projet est intact et "
                    f"{branche} conserve le travail commité au démontage."
                ),
                journal=journal,
            )
        # Le travail est du sous-processus Git, pas de l'attente réseau : sans
        # `to_thread` il bloquerait la boucle, donc les tâches qui tournent de
        # front — et ce lot existe précisément pour qu'un run avance. L'accord
        # (#706) se demande **sous le verrou** : deux tâches du même run soldées
        # ensemble ne posent qu'une question, la seconde trouvant la réponse
        # retenue par la première — et tant que la question est ouverte, rien
        # d'autre ne s'écrit dans ce projet, ce qui est exactement ce qu'elle
        # demande.
        depense = StepUsage()
        async with self._verrou_projet(projet.id):
            diff, statut, detail = await asyncio.to_thread(_diff_a_fusionner, projet, branche)
            if diff is not None:
                try:
                    accord = await self._accord_de_fusion(task, result, projet, diff, journal)
                except asyncio.CancelledError:
                    # Le run est interrompu pendant l'attente : l'accord n'est ni
                    # donné ni refusé, il n'est **pas rendu**. La branche reste,
                    # et cette ligne est la seule qui le dira à qui rouvre le run.
                    self._consigne_fusion(
                        task,
                        result,
                        STATUT_FUSION_NON_ACCORDEE,
                        entree=entree,
                        detail=_phrase_non_accordee(
                            "accord non rendu, run interrompu pendant l'attente",
                            branche,
                            diff.base,
                        ),
                        journal=journal,
                    )
                    raise
                if accord.approuve:
                    message, depense = await self._message_de_fusion(
                        task, projet, diff, self._briefs.get(journal.run_id)
                    )
                    statut, detail = await asyncio.to_thread(
                        _applique_la_fusion, projet, diff, branche, message
                    )
                else:
                    statut = STATUT_FUSION_NON_ACCORDEE
                    cause = (
                        accord.detail
                        if accord.tache_id == task.id
                        else (
                            f"accord refusé pour ce run à la tâche {accord.tache_id} "
                            f"({accord.detail})"
                        )
                    )
                    detail = _phrase_non_accordee(cause, branche, diff.base)
        return self._consigne_fusion(
            task, result, statut, entree=entree, detail=detail, journal=journal, usage=depense
        )

    async def _message_de_fusion(
        self, task: Task, projet: Project, diff: ProjectDiff, brief: Brief | None = None
    ) -> tuple[str, StepUsage]:
        """Le message du commit de fusion, dans la convention de commit du projet (#1507).

        `""` — le message de Maestro — quand le projet n'a aucune convention : le modèle
        n'est alors pas appelé, et la fusion est celle d'avant au caractère près. Sinon
        le rédacteur l'écrit (`maestro.projects.commits`), avec ce que la branche porte
        des commits de l'agent sous les yeux, et le brief du run (`brief`), où se lit la
        référence que la convention exige (#1679). Rend aussi ce que l'appel a
        coûté, que l'étape `:fusion` porte : hors du collecteur de la tâche, il serait
        perdu pour le grand livre.
        """
        convention = await asyncio.to_thread(
            lambda: outillage_du_projet(projet).convention_de_commit
        )
        if not convention:
            return "", StepUsage()
        commits = await asyncio.to_thread(branch_subjects, projet, diff.branch)
        changement = (
            f"fusionne dans `{diff.base}` la branche `{diff.branch}`, le travail de la "
            f"tâche « {task.title} » ({diff.files} fichier(s), +{diff.additions} / "
            f"−{diff.deletions})"
        )
        with collect_usage() as recolte:
            message = await self._redacteur.message(
                convention=convention,
                change=changement,
                commits=commits,
                request=brief.frame() if brief is not None else "",
            )
        return message, recolte.total

    async def _accord_de_fusion(
        self,
        task: Task,
        result: TaskResult,
        projet: Project,
        diff: ProjectDiff,
        journal: RunJournal,
    ) -> AccordFusion:
        """L'accord humain d'écrire dans `projet` au nom de ce run (#706) — demandé une fois.

        C'est **le** régime d'accord de l'écriture continue, et il tient en une
        phrase : un run demande une fois, à sa première fusion dans un projet,
        et ce qu'on lui répond vaut pour toutes ses fusions suivantes dans ce
        projet. Pourquoi là et pas ailleurs :

        - **pas par tâche** — le parent #703 veut un projet qui avance *pendant*
          le run ; une question par tâche ferait d'un run de cinq tâches cinq
          attentes humaines (#568 en a mesuré le prix : 31 % du temps de mur
          perdu sur trois arbitrages), et chacune retient les tâches d'aval,
          dont le worktree doit partir d'une base qui porte déjà ce travail ;
        - **pas une propriété du projet** — un accord donné hors de tout run
          porte sur rien de vu (EF-37 veut le diff sous les yeux), le `vcs` d'un
          projet est détecté et jamais déclaré (une propriété déclarée serait
          une surface d'API et d'UI de plus, donc un autre lot), et un accord
          permanent est « ne rien demander du tout » dès la seconde fois ;
        - **pas au brief** — tous les runs n'en ont pas (la CLI), il n'y a pas
          encore de diff, et le brief est un contrat de périmètre, pas
          d'écriture. C'est l'évolution naturelle si un jour l'attente au milieu
          du run gêne, et elle se posera sur cette mémoire-ci ;
        - **la première fusion**, donc — le premier instant où la question a un
          objet (un diff), posée par le validateur de toujours (EF-08, le même
          que le déploiement et l'arbitrage d'un acte), avec `run_id` et
          `projet_id` (#570) pour qu'elle atteigne l'écran : c'était le défaut B3
          de #568, corrigé en amont par #570, dont ce lot dépend sans le refaire.

        Ce qui en revient vaut pour le run **quel que soit le verdict** — oui,
        non, ou refus par défaut du fail-safe (#9 : aucun validateur, canal en
        panne). Redemander après un non ferait dire non N fois ; retenir un refus
        par défaut dit la vérité du déploiement (personne ne peut répondre) à
        chaque fusion sans la redemander. Ce qui n'est **pas** retenu est ce qui
        n'a pas été rendu : un run interrompu pendant l'attente lève
        `CancelledError`, que l'appelant consigne et laisse remonter — le run
        suivant sur le même projet repose la question.

        **Le run, pas le process** (#1504). Un run repris après une extinction est
        le même run (#1391) : l'accord rendu part donc, à l'instant où il l'est, dans
        son état acquis (`retient_les_accords`), d'où la reprise le rend à
        l'exécuteur du process rallumé. Sans quoi la personne qui avait dit oui à
        09:46 se voyait redemander, à 10:43, l'accord de la « première fusion de ce
        run » (run `fea601a5c629`). Seul le **refus par défaut** reste à ce process
        (`AccordFusion.par_defaut`) : personne ne l'a prononcé, il dit l'état d'un
        déploiement, et le rallumage a pu le changer.

        La décision est consignée sur `<tâche>:validation` comme les deux autres
        provenances (#9, #582) : même entité APPROVAL, et c'est là que la Control
        Tower lit qui a tranché. Le `titre` dit ce qui est demandé — écrire dans
        le projet au fil du run —, la `description` est le diff de cette première
        fusion, la `raison` dit la portée de l'accord.
        """
        cle = (journal.run_id, projet.id)
        retenu = self._accords_fusion.get(cle)
        if retenu is not None:
            return retenu
        demande = DemandeValidation(
            task_id=task.id,
            titre=f"Écrire dans le projet {projet.name} au fil de ce run",
            description=diff.summary(),
            agent=result.agent,
            role=result.role,
            raison=(
                f"écriture continue dans le projet « {projet.name} » : première fusion "
                f"de ce run ({diff.branch} → {diff.base}, {diff.files} fichier(s), "
                f"+{diff.additions} / −{diff.deletions}) — l'accord vaut pour toutes "
                f"les fusions suivantes de ce run dans ce projet"
            ),
            diff=diff,
            # D'où vient la demande (#570) : sans ces deux-là elle est montrable
            # et jamais montrée — le défaut B3 de #568, dont ce lot dépend.
            run_id=journal.run_id,
            projet_id=projet.id,
            origine=ORIGINE_POLITIQUE,
        )
        approuve, detail = await self._guardrails.demande_validation(demande)
        self._consigne_validation(
            task,
            agent=result.agent,
            role=result.role,
            nom=f"Accord d'écriture dans le projet — {task.title}",
            raison=demande.raison,
            approuve=approuve,
            detail=detail,
            journal=journal,
        )
        accord = AccordFusion(approuve=approuve, detail=detail, tache_id=task.id)
        self._accords_fusion[cle] = accord
        ranger = self._rangements_accords.get(journal.run_id)
        if ranger is not None and not accord.par_defaut:
            await ranger(projet.id, accord)
        return accord

    def _verrou_projet(self, projet_id: str) -> asyncio.Lock:
        """Le verrou de fusion de `projet_id` — un seul merge à la fois par projet (#705).

        Les verrous sont indexés par projet **et remis à neuf quand la boucle
        d'événements change** : un `asyncio.Lock` se lie à la première boucle qui
        l'attend et refuse la suivante, or rien n'interdit de réutiliser un
        exécuteur d'un `asyncio.run` à l'autre. Repartir de zéro est sans risque —
        deux boucles distinctes n'ont, par construction, aucune fusion en vol à se
        disputer.
        """
        boucle = asyncio.get_running_loop()
        if self._boucle_verrous is not boucle:
            self._boucle_verrous = boucle
            self._verrous_projet = {}
            # Les versionnements annoncés (#1298) suivent leurs verrous : un
            # `asyncio.Event` se lie à sa boucle comme un `Lock`.
            self._versionnements = {}
        return self._verrous_projet.setdefault(projet_id, asyncio.Lock())

    async def _machine_du_run(
        self, task: Task, journal: RunJournal | None, projet: Project | None
    ) -> Machine | None:
        """Ce que Maestro constate de la machine pour le run de `task` — une fois (#1403).

        La première tâche du run (et de son projet) fait constater, dans un fil à part
        — le constat lance des bash, il ne doit pas tenir la boucle —, et les suivantes
        relisent le constat retenu. Sans journal il n'y a pas de run à qui le retenir :
        la tâche fait le sien.

        None quand le fournisseur ne fait pas travailler l'agent sur ce poste
        (`ModelProvider.commandes_sur_le_poste`, le conteneur du mode isolé) : sonder
        ici dirait la machine d'à côté. Le runtime retient la même règle pour le
        fournisseur qui l'exécute ; elle n'évite ici que des sondes pour rien.
        """
        if not self._provider.commandes_sur_le_poste:
            return None
        noms = programmes_de_l_outillage(projet)
        if journal is None:
            return await asyncio.to_thread(constater, noms)
        cle = (journal.run_id, task.project_id or "")
        connue = self._machines.get(cle)
        if connue is not None:
            return connue
        boucle = asyncio.get_running_loop()
        if self._boucle_machine is not boucle:
            self._boucle_machine = boucle
            self._verrous_machine = {}
        async with self._verrous_machine.setdefault(cle, asyncio.Lock()):
            connue = self._machines.get(cle)
            if connue is None:
                connue = await asyncio.to_thread(constater, noms)
                self._machines[cle] = connue
        return connue

    def _miroir_du_run(
        self, journal: RunJournal | None, projet: Project | None
    ) -> AbstractContextManager[MiroirDeVerification | None]:
        """Le miroir du run pour la racine de `projet`, prêté le temps de la tâche (#1497).

        Seul un projet **non versionné** en a un : c'est sa racine que la vérification
        ne doit pas toucher (#1496) ; une copie de travail se vérifie sur place. Sans
        journal il n'y a pas de run à qui le garder, et un run que personne ne tient
        n'en a pas non plus (`RegistreDesMiroirs.prete`) : l'espace aura le sien.
        """
        if journal is None or projet is None or projet.versioned:
            return nullcontext()
        return self._miroirs.prete(journal.run_id, Path(projet.root))

    def _consigne_fusion(
        self,
        task: Task,
        result: TaskResult,
        statut: str,
        *,
        entree: str,
        detail: str,
        journal: RunJournal,
        usage: StepUsage | None = None,
    ) -> tuple[str, str]:
        """Trace ce qui est arrivé au projet au journal (#705, #839) ; rend statut et phrase.

        Étape dédiée `<task.id>:fusion` (même modèle que `:relance` et
        `:refus-outil`), que le pont (`maestro.controltower.bridge`) mue en
        activité d'agent : ce qui est arrivé au projet se lit au moment où ça se
        produit, **sans faire changer la tâche de colonne**. `entree` porte le
        geste tenté (la branche et sa cible, ou la racine écrite en place),
        `sortie` ce qu'il en est advenu. Le suffixe reste `:fusion` pour une
        écriture en place : c'est le nom que le pont et l'écran connaissent, et
        la question posée est la même — *qu'est-ce qui est arrivé dans le
        projet ?* —, seul le statut dit par quel chemin.

        Consignée dans **tous** les cas, « rien » compris : c'est la seule ligne
        qui réponde à cette question, et la taire quand la réponse est « rien »
        rendrait invisible exactement le défaut que #568 a mesuré — un run vert
        sur une racine vide.

        Usage nul le plus souvent : le coût de la tâche est porté par son étape
        finale, et ni une fusion ni un recensement ne dépensent de modèle — sauf le
        message d'une fusion rédigé dans la convention du projet (#1507), dont
        `usage` est le coût.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_FUSION}",
            nom=f"Projet — {task.title}",
            agent=result.agent,
            role=result.role,
            statut=statut,
            entree=entree,
            sortie=detail,
            usage=usage if usage is not None else StepUsage(),
            ticket=task.ticket,
            projet_id=task.project_id,
        )
        return statut, detail

    async def _realise_gardee(
        self,
        agent: Agent,
        task: Task,
        description: str,
        score: int,
        journal: RunJournal,
        playbook: PlaybookVersion | None,
        serveurs_mcp: tuple[ServeurMcp, ...] = (),
        politique: PolitiqueOutils | None = None,
        deliberation: Deliberation | None = None,
        suivi: SuiviChecklist | None = None,
        recette: Recette | None = None,
        blocages: list[str] | None = None,
    ) -> TaskResult:
        """Réalise la tâche sous garde-fous (#9) : validation humaine, puis time-out.

        `suivi` (#489, remonté à `execute` par #944) traverse sans appartenir à
        cette fonction, comme `deliberation` : la checklist doit survivre aux
        relances *et* être lisible après la clôture. `None` — un appel direct,
        hors de `execute` — en monte un sur l'ossature du plan, ce qui rend le
        comportement d'avant : personne ne lira alors l'écart.

        Une tâche sensible non approuvée est stoppée **avant** toute exécution.
        Le plafond de dépense, lui, est armé plus haut (sur le collecteur d'usage
        de `execute`) — son dépassement remonte en exception du fournisseur, muée
        ici en échec comme les autres.

        Le time-out est une **échéance ferme** (#64) : la réalisation court dans sa
        propre tâche asyncio et l'attente est bornée par `asyncio.wait`, qui rend
        la main à l'échéance sans rien exiger de la tâche — là où `asyncio.timeout`
        restait suspendu quand le transport du SDK avalait l'annulation. À
        l'échéance, l'échec est consigné immédiatement ; l'annulation de la
        réalisation n'est qu'un vœu (`_annule_ou_detache`), jamais une attente.

        ⚠ **L'attente d'une décision humaine n'y est jamais comptée**, et depuis
        #584 ce n'est plus une affaire de placement. Cette fonction validait avant
        d'armer le délai, ce qui suffisait tant que le seul arbitrage possible
        portait sur le *texte* de la tâche. Le chantier #573 a déplacé le
        déclencheur sur l'**acte** : l'arbitrage vit maintenant dans l'appel
        d'outil, donc au cœur de la réalisation, donc dans l'échéance — et un
        `timeout_s` posé tuait une tâche en pleine question à l'opérateur.

        L'échéance est donc **repoussée du temps passé à délibérer**
        (`maestro.deliberation`), sur trois principes qui ne se déduisent pas les
        uns des autres :

        - elle se **recalcule** à chaque réveil au lieu de se poser une fois :
          le crédit n'existe pas encore au moment d'armer, il se gagne pendant ;
        - une échéance atteinte **pendant** une délibération ne conclut à rien —
          on attend le retour au repos, sinon la tâche mourrait entre l'instant où
          la question part et celui où le crédit la couvre ;
        - le crédit **déjà acquis avant l'armement** (la validation ci-dessus, qui
          n'a jamais couru sur le délai) ne compte pas : seul le delta est rendu.
          Le poser rendrait à la tâche du temps qu'elle n'a pas payé.
        """
        deliberation = deliberation if deliberation is not None else Deliberation()
        credit = deliberation.credit
        executant = await self._prepare_executant(agent, task, score, journal, credit)
        if isinstance(executant, TaskResult):
            return executant
        fournisseur, agent, text_only = executant
        # La validation d'une tâche sensible (#9) est du temps d'arbitrage comme
        # un autre — le journal doit le dire (#584) —, mais elle précède
        # l'armement : le délai ne courait pas encore, il n'y a rien à lui rendre.
        # D'où la mesure là-bas et la remise à zéro du compteur au moment d'armer.
        # La fenêtre est ouverte **dans** `_valide_si_sensible` et non ici (#880) :
        # l'immense majorité des tâches sont anodines, et l'envelopper de dehors
        # mesurait alors le temps de *décider qu'il n'y a personne à consulter* —
        # une durée sans objet, tronquée à `1` ms dès que la machine est chargée.
        refus, consignes = await self._valide_si_sensible(agent, task, score, journal, credit)
        if refus is not None:
            return refus
        # Ce que la personne a demandé en refusant (#1185) rejoint ce que l'agent lit.
        description = avec_consignes(description, consignes)
        suivi = suivi if suivi is not None else SuiviChecklist(task.steps)
        blocages = blocages if blocages is not None else []
        timeout_s = self._guardrails.timeout_s
        if timeout_s is None:
            return await self._realise(
                agent, task, description, score, playbook, serveurs_mcp, politique,
                journal, deliberation, suivi, recette, blocages, fournisseur, text_only,
            )
        realisation = asyncio.create_task(
            self._realise(
                agent, task, description, score, playbook, serveurs_mcp, politique,
                journal, deliberation, suivi, recette, blocages, fournisseur, text_only,
            ),
            name=f"maestro-realisation:{task.id}",
        )
        acquis = credit.ecoule()
        debut = perf_counter()
        arbitre_ms = 0
        try:
            while True:
                if credit.en_attente():
                    # Quelqu'un délibère : l'échéance est suspendue, et il n'y a
                    # rien à recalculer avant qu'il ait tranché — attendre le
                    # `restant` d'ici là ferait tourner cette boucle pour rien,
                    # d'autant plus vite qu'il est court.
                    if await self._attend_repos(realisation, credit):
                        return realisation.result()
                    continue
                arbitre_ms = int((credit.ecoule() - acquis) * 1000)
                restant = timeout_s + (credit.ecoule() - acquis) - (perf_counter() - debut)
                if restant <= 0:
                    break
                fini, _ = await asyncio.wait({realisation}, timeout=restant)
                if realisation in fini:
                    return realisation.result()
        except asyncio.CancelledError:
            # Annulation externe (arrêt de l'exécution) : relayée à la réalisation.
            realisation.cancel()
            raise
        issue = await _annule_ou_detache(realisation)
        return _echec(
            task,
            agent=agent.nom,
            role=agent.role,
            score=score,
            erreur=_avec_recette(
                f"time-out : la tâche a dépassé {timeout_s:g} s"
                f"{_hors_arbitrage(arbitre_ms)} — {issue}.",
                recette,
            ),
        )

    @staticmethod
    async def _attend_repos(
        realisation: asyncio.Task[TaskResult], credit: CreditArbitrage
    ) -> bool:
        """Attend la fin de la réalisation ou celle de la délibération en cours (#584).

        Rend `True` si c'est la **réalisation** qui a fini — la seule question que
        l'appelant se pose ici : dans l'autre cas il n'a rien à conclure, il a
        juste une échéance à recalculer.

        Le guetteur du repos est **annulé dans un `finally`** : la boucle repasse
        ici à chaque délibération, et un guetteur oublié par tour laisserait
        derrière une tâche asyncio par arbitrage.
        """
        repos: asyncio.Task[None] = asyncio.ensure_future(credit.repos())
        try:
            fini, _ = await asyncio.wait(
                {realisation, repos}, return_when=asyncio.FIRST_COMPLETED
            )
        finally:
            repos.cancel()
        return realisation in fini

    async def _valide_si_sensible(
        self,
        agent: Agent,
        task: Task,
        score: int,
        journal: RunJournal,
        credit: CreditArbitrage,
    ) -> tuple[TaskResult | None, tuple[str, ...]]:
        """Déclenche la validation humaine si la tâche est sensible (#9).

        Rend `(refus, consignes)`. `refus` est None si la tâche peut s'exécuter
        (anodine, ou approuvée), sinon le `TaskResult` d'échec de la tâche stoppée.
        La demande et la décision sont consignées au journal (étape dédiée
        `<task.id>:validation`, statuts alignés sur l'entité APPROVAL de docs/03),
        que la décision soit oui ou non.

        **Un refus qui dit quoi faire à la place n'arrête plus la tâche** (#1185) :
        sa consigne s'ajoute à la tâche, et la tâche ainsi réorientée est
        **soumise à son tour** — la personne voit la description d'origine suivie
        de ce qu'elle a demandé, et tranche à nouveau. Approuvée, la tâche part
        avec ses consignes (`consignes`, que l'appelant ajoute à ce que l'agent
        lit) ; refusée sans consigne, elle s'arrête comme avant. Aucune borne sur
        le nombre de tours : chacun est une décision humaine, et c'est la personne
        qui choisit de réorienter encore ou d'arrêter.

        `credit` (#584, replacé par #880) mesure l'attente, et la fenêtre s'ouvre
        **ici** plutôt que chez l'appelant : une tâche anodine ressort sur le
        `return None` ci-dessous sans que personne n'ait été consulté, et une
        fenêtre ouverte de dehors lui aurait quand même compté le temps de cette
        décision-là. Le crédit ne mesure que ce qui a réellement suspendu la
        tâche — la borne inférieure de sa fenêtre est un `await` sur un humain,
        jamais un chemin qui pourrait ne pas y arriver.
        """
        raison = self._guardrails.raison_sensible(task)
        if raison is None:
            return None, ()
        consignes: list[str] = []
        while True:
            demande = DemandeValidation(
                task_id=task.id,
                titre=task.title,
                # Réorientée par les consignes déjà reçues (#1185) : ce qu'on soumet
                # est ce que la tâche fera, pas ce qu'elle aurait fait.
                description=avec_consignes(task.description, consignes),
                agent=agent.nom,
                role=agent.role,
                raison=raison,
                # D'où vient la demande (#570) — même règle que la décision
                # consignée plus bas, et pour la même raison : ce sont des critères
                # de filtre, et ce qui ne les porte pas disparaît des vues. La
                # demande est le cas où ça coûte le plus cher : elle **précède** le
                # premier `tache.statut` de sa tâche, donc rien en aval ne peut
                # recoller l'appartenance à sa place.
                run_id=journal.run_id,
                projet_id=task.project_id,
                # Qui a demandé (#582) : ici, nous — c'est la classification du
                # moteur. Posée explicitement plutôt que laissée au défaut du champ :
                # ce chemin-ci *est* celui qui donne son sens à `ORIGINE_POLITIQUE`.
                origine=ORIGINE_POLITIQUE,
            )
            with credit.attente():
                approuve, detail = await self._guardrails.demande_validation(demande)
            self._consigne_validation(
                task,
                agent=agent.nom,
                role=agent.role,
                nom=f"Validation humaine — {task.title}",
                raison=raison,
                approuve=approuve,
                detail=detail,
                journal=journal,
            )
            if approuve:
                return None, tuple(consignes)
            consigne = consigne_de(detail)
            if not consigne:
                break
            consignes.append(consigne)
        return _echec(
            task,
            agent=agent.nom,
            role=agent.role,
            score=score,
            erreur=f"action sensible ({raison}) : {detail} — tâche stoppée avant exécution.",
            # Un humain a dit non (#1178) : réécrire la tâche pour qu'elle passe
            # quand même serait le contournement qu'un arbitrage existe pour empêcher.
            # C'est la **personne** qui réoriente (sa consigne, ci-dessus), jamais
            # le moteur de lui-même.
            rattrapable=False,
        ), tuple(consignes)

    async def _prepare_executant(
        self,
        agent: Agent,
        task: Task,
        score: int,
        journal: RunJournal,
        credit: CreditArbitrage,
    ) -> tuple[ModelProvider, Agent, bool] | TaskResult:
        """The provider and agent that execute the task, or the refusal that stops it.

        Settled before anything else (#1758): a setting that cannot serve has no
        validation to ask nor timeout to arm, and its refusal costs no model call. A
        task meant to act, on a provider that cannot act (#1759), asks before anything
        runs, and the text fallback only happens on consent; that waiting precedes the
        timeout, like the sensitive-task validation. The returned flag says the task
        runs on the text path.
        """
        try:
            fournisseur, agent = self._executant(agent)
        except ValueError as refus_du_reglage:
            return _echec(
                task,
                agent=agent.nom,
                role=agent.role,
                score=score,
                erreur=str(refus_du_reglage),
                rattrapable=False,
            )
        text_only = self._lacks_tools(agent, fournisseur)
        if text_only:
            refus = await self._text_fallback_consent(
                agent, task, score, journal, credit, fournisseur
            )
            if refus is not None:
                return refus
        return fournisseur, agent, text_only

    def _lacks_tools(self, agent: Agent, fournisseur: ModelProvider) -> bool:
        """Is `agent`'s task meant to act, on a provider that cannot act? (#1759)

        A task is meant to act when its agent has a tooled runtime: it then runs in its
        own workspace, with the project's files, commands and MCP servers — every agent
        of the catalogue has one (#1037). What decides is the **structure**, never the
        wording of the task: an injected runtime table without the agent is the only
        text-by-design path, and asks nothing. The runtime's own provider is the one
        read, since it is the one `run_agent` would be asked of.
        """
        runtime = self._runtime_de(agent, fournisseur)
        return runtime is not None and not serves_tools(runtime.provider)

    async def _text_fallback_consent(
        self,
        agent: Agent,
        task: Task,
        score: int,
        journal: RunJournal,
        credit: CreditArbitrage,
        fournisseur: ModelProvider,
    ) -> TaskResult | None:
        """Ask, before the task runs, whether a text-only deliverable is acceptable (#1759).

        The request goes through the human validation channel (`Guardrails`), so it
        reaches the thread and the run view like any other, with what the run
        proposes: a text-only deliverable, owned as such, or a tooled provider for the
        agent. Its fail-safe is the guardrail's own: no one to ask, or a channel down,
        refuses — the fallback is never silent. The decision is journaled under the
        task's validation step, named `TEXT_FALLBACK_STEP_NAME`.

        None when the person agreed; otherwise the failed result of the task, stopped
        before any model call. Not retriable: rerunning it unchanged would ask again
        the question that was just answered.

        An agreement holds for the task in its run, on that provider: its retries
        (relaunch, catch-up) fall back without asking again, and each attempt still
        names the fallback in the journal.
        """
        from maestro.providers.factory import tooled_providers

        cle = (journal.run_id if journal is not None else "", task.id, fournisseur.name)
        if cle in self._text_fallback_agreed:
            return None

        tooled = tooled_providers(
            self._reglages if self._reglages is not None else load_settings
        )
        raison = text_fallback_request(agent.nom, fournisseur.name, agent.modele, tooled)
        demande = DemandeValidation(
            task_id=task.id,
            titre=task.title,
            description=task.description,
            agent=agent.nom,
            role=agent.role,
            raison=raison,
            run_id=journal.run_id if journal is not None else "",
            projet_id=task.project_id,
            origine=ORIGINE_POLITIQUE,
        )
        with credit.attente():
            approuve, detail = await self._guardrails.demande_validation(demande)
        if journal is not None:
            self._consigne_validation(
                task,
                agent=agent.nom,
                role=agent.role,
                nom=f"{TEXT_FALLBACK_STEP_NAME} — {task.title}",
                raison=raison,
                approuve=approuve,
                detail=detail,
                journal=journal,
            )
        if approuve:
            self._text_fallback_agreed.add(cle)
            return None
        return _echec(
            task,
            agent=agent.nom,
            role=agent.role,
            score=score,
            erreur=text_fallback_refused(detail, agent.nom, fournisseur.name, tooled),
            rattrapable=False,
        )

    def _consigne_text_fallback(
        self, task: Task, agent: Agent, fournisseur: ModelProvider, journal: RunJournal
    ) -> None:
        """Name the agreed text fallback in the journal, hence in the thread and run view (#1759).

        An activity line of its own statut (`STATUT_TEXT_FALLBACK`): it does not move
        the task, and the screen renders its sentence instead of a gesture.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_ACTIVITE}",
            nom=task.title,
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_TEXT_FALLBACK,
            entree="",
            sortie=text_fallback_sentence(fournisseur.name),
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _arbitre(self, task: Task, agent: Agent, journal: RunJournal) -> Arbitre:
        """Le canal par lequel l'agent demande lui-même l'arbitrage (#582).

        Rend au fournisseur un `Arbitre` — une raison en entrée, `(approuvée ?,
        détail)` en sortie — qui **n'invente aucun garde-fou** : la demande part
        au `Guardrails` de l'exécuteur, celui-là même qui traite une tâche
        classée sensible. Le fail-safe est donc littéralement inchangé, parce que
        c'est le même code qui répond : sans validateur configuré, la demande de
        l'agent est refusée, comme n'importe quelle autre.

        Ce qui change est la **provenance** (`ORIGINE_AGENT`), et elle voyage sur
        les deux chemins que quelqu'un lira : le champ de la demande, qui atteint
        l'écran par le validateur (#48), et l'étape consignée ici. Sans elle, une
        déclaration d'agent se lirait comme une classification — or elles n'ont
        pas la même valeur : la nôtre tient quand l'agent se trompe ou se fait
        manipuler, la sienne ne prouve que ce qu'il a bien voulu dire.

        La décision **n'est pas mêlée** à celle de la tâche : la demande d'un
        agent porte sur une action qu'il s'apprête à commettre *dans* sa tâche,
        déjà autorisée à s'exécuter. Un refus lui est rendu et il poursuit sans
        l'action — jamais un `TaskResult` en échec, ce qui reviendrait à
        condamner une tâche pour la prudence de celui qui la mène.
        """

        async def arbitre(raison: str) -> tuple[bool, str]:
            demande = DemandeValidation(
                task_id=task.id,
                titre=task.title,
                description=task.description,
                agent=agent.nom,
                role=agent.role,
                # La raison **est** l'action que l'agent décrit : c'est elle que
                # l'humain lit pour trancher (le validateur la rend en `detail`,
                # cf. `maestro.controltower.validation.evenement_demande`). Elle
                # est préfixée pour que la provenance survive aussi là où seul le
                # texte voyage — le champ `origine` reste la source.
                raison=f"arbitrage demandé par l'agent {agent.nom} : {raison}",
                run_id=journal.run_id,
                projet_id=task.project_id,
                origine=ORIGINE_AGENT,
            )
            approuve, detail = await self._guardrails.demande_validation(demande)
            self._consigne_validation(
                task,
                agent=agent.nom,
                role=agent.role,
                nom=f"Arbitrage demandé par l'agent — {task.title}",
                raison=demande.raison,
                approuve=approuve,
                detail=detail,
                journal=journal,
            )
            return approuve, detail

        return arbitre

    def _courrier(self, task: Task, agent: Agent, journal: RunJournal) -> Courrier:
        """Le canal par lequel un agent écrit un mot à un pair (#720).

        Rend au fournisseur un `Courrier` — un destinataire, un message, rien en
        retour — qui fait **les deux gestes**, dans cet ordre :

        1. `record_message` : une étape `<task.id>:message` au journal du run,
           que le pont (#46) mue en `message.inter_agents` et que la frise (#355)
           reçoit sans travail de son côté ;
        2. `mailbox.publish` : la notification en direct, **best-effort**.

        ⚠ **L'ordre est inversé par rapport au handoff, et c'est le contenu de la
        décision.** `HandoffRelay.announce` publie *puis* consigne, et abandonne
        tout — trace comprise — si la publication échoue : la trace y est
        conditionnée à la notification. Ici c'est l'inverse, parce que la réserve
        de docs/31 §3.2 le renverse : *le journal est la livraison, le pub/sub
        n'est que la notification*. Écrire d'abord donne au passage une propriété
        qu'on ne rattraperait pas autrement — un pair qui reçoit la notification
        est certain que la trace existe déjà.

        **Le pair absent est le cas nominal, pas le cas d'erreur**, et il ne
        produit même pas d'exception : le transport est un pub/sub éphémère, donc
        publier dans une boîte que personne n'écoute *réussit* et le message
        disparaît. Sans transport du tout (`mailbox=None`, le cas courant), il
        n'y a personne à prévenir et la trace est écrite tout de même. Un
        transport en panne, enfin, est **avalé** ici et non remonté : la
        promesse — l'écriture — est déjà tenue, et la seule chose que l'agent
        ferait d'un échec de notification serait de réessayer, c'est-à-dire de
        dupliquer la trace sur un canal qui n'a toujours pas de lecteur.

        Ce que l'agent **ne fournit pas** est ce dont il ne répond pas :
        l'expéditeur (`agent.nom`), la tâche (`task.id`) et le run
        (`journal.run_id`) sont fermés ici, comme dans `_arbitre`. Un agent qui
        les écrirait pourrait signer d'un autre nom, ou rattacher son mot à la
        tâche d'un tiers.

        Le type est `notification` et non `requete` : ce verbe **n'attend pas de
        réponse** — un canal « question » dont la réponse serait du texte est le
        sujet de #647, pas celui-ci —, et une `requete` promettrait une paire que
        rien ici ne referme. `payload` reste vide : il n'y a aucune charge utile
        structurée à porter, et `record_message` ne le lit pas.

        Rien de tout ceci ne touche au graphe du plan (docs/31 §5) : une étape de
        journal s'ajoute, aucune tâche n'est créée, aucun statut posé, personne
        n'est réassigné.
        """

        async def courrier(destinataire: str, message: str) -> None:
            mot = AgentMessage(
                type=MESSAGE_NOTIFICATION,
                from_agent=agent.nom,
                to_agent=destinataire,
                task_id=task.id,
                run_id=journal.run_id,
                subject=message,
            )
            # La livraison d'abord — si celle-ci lève, l'agent doit l'apprendre
            # (le fournisseur lui sert `courrier.CANAL_EN_ERREUR`) : c'est la seule
            # promesse de ce verbe, et la seule dont l'échec change quelque chose.
            record_message(journal, mot, role=agent.role, project_id=task.project_id)
            if self._mailbox is None:
                return
            try:
                await self._mailbox.publish(mot)
            except Exception:  # noqa: BLE001 — la notification n'échoue ni l'appel ni la tâche
                return

        return courrier

    def _question(
        self,
        task: Task,
        agent: Agent,
        journal: RunJournal,
        memoire: MemoireArbitrage,
    ) -> Questionneur:
        """Le canal par lequel un agent **demande un renseignement** (#1023).

        Rend au fournisseur un `Questionneur` — question, choix, hypothèse en
        entrée ; la réponse humaine ou `None` en sortie — et c'est ici, et nulle
        part ailleurs, que se décident les trois choses que le fournisseur ne peut
        pas décider : **combien de temps** on attend, **ce qu'on écrit** des deux
        issues, et **ce qu'on retient** d'une réponse tardive.

        ## La borne vit ici, avec le journal

        Le fournisseur suspend l'appel, mais il ne borne rien (cf.
        `maestro.providers.question.Questionneur`) : à la borne, il faut consigner
        que l'agent **reprend sur son hypothèse**, et seul l'endroit qui tient le
        journal peut le faire. Un fournisseur qui aurait renoncé de son côté
        ferait repartir l'agent sans qu'une ligne nulle part ne dise pourquoi —
        exactement le silence que le troisième critère du ticket interdit.

        `asyncio.wait_for` renonce sans annuler la demande : `MemoireArbitrage`
        protège l'attente partagée (`asyncio.shield`), et c'est le dispositif de
        #583 réemployé tel quel — *l'appelant qui renonce renonce par
        construction*. La demande reste donc en vol, la réponse qui arrive plus
        tard est consignée par `soumettre` (qui, lui, tourne encore) puis retenue
        par la mémoire, et le même appel rejoué la retrouve sans nouvelle attente.

        ## Ce qui est écrit, et quand

        **Une seule étape par échange, à la fin** (cf. `SUFFIXE_ETAPE_QUESTION`) :
        l'entrée porte la question telle que l'agent l'a écrite, la sortie porte
        la réponse ou l'hypothèse. La question *en vol*, elle, vit sur le bus
        (`question.demande`, publié par l'arbitre) — c'est le partage de #48 entre
        la narration et le mécanisme.

        ## Ce que ce canal ne fait pas

        Il ne compose **aucune** `DemandeValidation`, ne touche pas au
        `Guardrails`, et ce qu'un humain écrit en réponse n'approuve rien : un
        acte classé `ask` reste refusé sans canal d'arbitrage, qu'une question ait
        été posée ou non (EF-08). Les deux canaux partagent une `MemoireArbitrage`
        et **ne peuvent pas se croiser** : les clés d'un acte portent le nom
        préfixé de l'outil intercepté (`mcp__…`), celles d'une question le verbe
        nu (`VERBE_QUESTION`).

        Un arbitre qui **lève** (bus refermé, transport en panne) ne tue pas la
        tâche : l'exception remonte au fournisseur, qui sert à l'agent « je n'ai pu
        demander à personne, reprends sur ton hypothèse ». Une question sans
        réponse n'a jamais été un motif de condamner un travail en cours.
        """
        questionneur = self._questionneur
        if questionneur is None:  # pragma: no cover — le verbe n'est alors pas monté
            raise RuntimeError("aucun canal de question n'est câblé sur cet exécuteur")
        attente_s = self._bornes_question.attente_s

        async def question(
            texte: str, choix: tuple[str, ...], hypothese: str
        ) -> str | None:
            cle = cle_acte(
                VERBE_QUESTION,
                {"question": texte, "hypothese": hypothese, "choix": " · ".join(choix)},
            )
            demande = DemandeQuestion(
                question_id=identifiant_question(task.id, cle),
                question=texte,
                hypothese=hypothese,
                choix=choix,
                # Fermés ici, jamais demandés à l'agent (même règle qu'en #582 et
                # #720) : il pourrait sinon signer d'un autre nom, ou rattacher sa
                # question à la tâche d'un tiers.
                tache_id=task.id,
                titre=task.title,
                agent=agent.nom,
                role=agent.role,
                run_id=journal.run_id,
                projet_id=task.project_id,
                attente_s=attente_s,
            )

            async def soumettre() -> tuple[bool, str]:
                reponse = await questionneur(demande)
                self._consigne_question(task, agent, demande, journal, reponse=reponse)
                return True, reponse

            try:
                _, reponse = await asyncio.wait_for(
                    memoire.tranche(cle, soumettre), attente_s
                )
            except TimeoutError:
                # Personne n'a lu. L'agent reprend sur ce qu'il avait annoncé, et
                # c'est cette ligne-là qui le dit — la demande, elle, reste en vol.
                self._consigne_question(task, agent, demande, journal, reponse=None)
                return None
            return reponse

        return question

    def _consigne_question(
        self,
        task: Task,
        agent: Agent,
        demande: DemandeQuestion,
        journal: RunJournal,
        *,
        reponse: str | None,
    ) -> None:
        """Trace l'issue d'une question posée par l'agent (#1023) — donc au fil temps réel.

        Étape dédiée `<task.id>:question` (même modèle que `:validation`), rangée
        par le pont en activité d'agent : une question ne fait pas changer sa tâche
        de colonne — l'agent travaille, il demande un renseignement, et il
        reprendra quoi qu'il arrive.

        `entree` porte la question **telle que l'agent l'a écrite**, choix et
        hypothèse compris (`DemandeQuestion.resume`) : sans eux, relire la trace ne
        permettrait pas de juger la réponse. `sortie` porte l'issue, et les deux
        issues sont écrites de la même façon parce qu'elles ont la même valeur —
        une réponse humaine est un renseignement reçu, une reprise sur hypothèse
        est une décision prise par l'agent, et les deux doivent se lire.

        **Deux champs, jamais une phrase** (#1026) : `sortie` porte l'issue **nue**
        — la réponse reçue, ou l'hypothèse reprise —, `description` porte son
        motif. C'est la forme que `_consigne_decision_autonome` a posée pour la
        décision tranchée seul (#1024), et l'étendre ici est ce qui permet à la
        liste des décisions d'un run (`maestro.controltower.decisions`) de rendre
        une hypothèse dans les mêmes colonnes qu'une décision **sans rien
        redécouper** : deviner par la forme ce que le journal savait à l'écriture
        est précisément ce que ce partage évite. C'est aussi ce que le contrat
        écrit disait déjà des deux côtés — `STATUT_QUESTION_SANS_REPONSE`
        ci-dessus et docs/05 §6.17 : « sortie = l'hypothèse ».

        La **borne** est nommée dans le motif de la seconde : c'est ici qu'elle est
        réglée, donc ici qu'on la dit. L'agent, lui, ne la lit pas (cf.
        `maestro.providers.question.SANS_REPONSE`) — la redire des deux côtés
        ferait deux supports pour un même chiffre.

        Usage nul : demander ne dépense pas — le coût de la tâche est porté par
        son étape finale. Le pont écarte de lui-même la mesure de ces étapes.
        """
        repondue = reponse is not None
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_QUESTION}",
            nom=f"Question de l'agent — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut=(
                STATUT_QUESTION_REPONDUE if repondue else STATUT_QUESTION_SANS_REPONSE
            ),
            entree=demande.resume(),
            sortie=(reponse if reponse is not None else demande.hypothese),
            description=(
                f"réponse reçue à : {demande.question}"
                if repondue
                else (
                    f"aucune réponse après {demande.attente_s:g} s à : "
                    f"{demande.question}"
                )
            ),
            usage=StepUsage(),
            # Le projet (#222) est porté par **toutes** les étapes de la tâche,
            # annexes comprises : une étape qui ne le porterait pas disparaîtrait
            # des vues restreintes à ce projet.
            projet_id=task.project_id,
        )

    def _consigne_validation(
        self,
        task: Task,
        *,
        agent: str,
        role: str,
        nom: str,
        raison: str,
        approuve: bool,
        detail: str,
        journal: RunJournal,
    ) -> None:
        """Trace une décision de validation au journal (#9) — les trois provenances.

        Étape dédiée `<task.id>:validation`, statuts alignés sur l'entité
        APPROVAL de docs/03, que la décision soit oui ou non. Depuis #582 ce
        n'est plus la classification qui en est le seul producteur : l'arbitrage
        demandé par l'agent passe **par ici aussi**, et c'est voulu — le critère
        demande qu'il soit consigné « comme les autres ». Ce qui l'en distingue
        est le `nom` de l'étape, seul champ du journal qui puisse porter la
        provenance sans qu'un consommateur ait à la déduire d'une tournure de
        phrase.

        Depuis #706 l'accord d'écriture dans le projet passe par ici aussi —
        troisième provenance, même entité —, et c'est pour lui que l'agent est
        reçu par son nom et son rôle plutôt que par sa fiche : à l'heure de la
        fusion, l'agent n'est plus qu'un résultat.

        `entree` porte la raison, `sortie` le détail de la décision. Usage nul :
        délibérer ne dépense pas — le coût de la tâche est porté par son étape
        finale.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_VALIDATION}",
            nom=nom,
            agent=agent,
            role=role,
            statut=(
                STATUT_VALIDATION_APPROUVE if approuve else STATUT_VALIDATION_REFUSE
            ),
            entree=raison,
            sortie=detail,
            usage=StepUsage(),
            # Le projet (#222) est porté par **toutes** les étapes de la tâche,
            # annexes comprises : c'est un critère de filtre, et une étape qui ne
            # le porterait pas disparaîtrait des vues restreintes à ce projet.
            projet_id=task.project_id,
        )

    async def _realise(  # noqa: C901
        self,
        agent: Agent,
        task: Task,
        description: str,
        score: int,
        playbook: PlaybookVersion | None,
        serveurs_mcp: tuple[ServeurMcp, ...],
        politique: PolitiqueOutils | None,
        journal: RunJournal,
        deliberation: Deliberation,
        suivi: SuiviChecklist,
        recette: Recette | None = None,
        blocages: list[str] | None = None,
        fournisseur: ModelProvider | None = None,
        text_only: bool = False,
    ) -> TaskResult:
        """Produit le livrable de `task` et le mue en `TaskResult` (échec consigné, jamais levé).

        Chaque tentative s'ouvre sur une étape de **début** au journal (#98,
        `<task.id>:debut`) : la Control Tower voit la tâche passer « en cours »
        (agent, heure de début) dès qu'elle démarre — et redémarrer à chaque
        relance. Un échec **transitoire** de la production (aléa fournisseur : erreur
        immédiate, crash du sous-processus SDK, réponse vide) est **relancé**
        selon la politique (#91, ENF-06) — jusqu'à `max_tentatives` exécutions,
        backoff entre deux. Chaque relance est consignée au journal (étape
        `<task.id>:relance`, raison portée), donc visible au fil temps réel de
        la Control Tower ; le coût de **toutes** les tentatives est agrégé par
        le collecteur de `execute` et porté par l'étape finale de la tâche. Un
        échec **non transitoire** (`est_transitoire` : plafond de coût, plafond
        de tours, capacité absente) sort immédiatement — jamais relancé. Sous
        time-out (#64), l'échéance ferme borne la boucle entière, relances et
        attentes comprises : à l'échéance, aucune nouvelle tentative.

        Depuis #346, un échec dit **pourquoi** : le fournisseur accroche à son
        exception ce que le CLI a écrit sur stderr (`stderr_de`), et cette matière
        suit la cause jusqu'à l'étape `:relance` **et** jusqu'à l'échec final — donc
        jusqu'à l'événement d'activité de la Control Tower. Avant, un CLI qui
        mourait ne laissait que « Check stderr output for details » sur un flux que
        personne n'écoutait : la tâche était relancée, rééchouait, et l'incident se
        soldait sans qu'on sache s'il s'agissait d'une limite d'usage, d'un
        dépassement de contexte ou d'un plantage.

        La **checklist** de la tâche (#489) traverse cette boucle sans lui
        appartenir : un `SuiviChecklist` par exécution, monté sur l'ossature que
        le plan déclare (`task.etapes`), posé ici une fois avant la première
        tentative et complété par les relevés de l'agent. La placer **dans** la
        boucle la remettrait à neuf à chaque relance, c'est-à-dire ferait reculer
        l'avancement au moment précis où l'on a le plus besoin de savoir ce qui
        était déjà acquis ; elle est **née dans `execute`** depuis #944, d'un cran
        au-dessus, parce que l'écart entre ce qu'elle porte et le verdict de la
        tâche ne se lit qu'une fois la tâche soldée — donc hors d'ici.

        La **délibération** (#584) traverse cette boucle sans lui appartenir : elle
        vient de `execute`, pour la raison exacte qui fait tenir le `SuiviChecklist`
        ici plutôt qu'en dessous — une relance ne doit pas remettre à neuf ce qui
        était déjà acquis, et une décision humaine obtenue à la tentative 1 est ce
        qu'il y a de plus coûteux à redemander. C'est ce qui donne son sens à
        « la tâche relancée reprend sur elle ».

        La **recette** (#1177) traverse de même : c'est dans `_produce` que chaque
        livraison est vérifiée, et une livraison qui ne tient pas revient à l'agent
        sans sortir d'ici. Ce qui en sort est l'une de deux choses — une livraison
        qui tient, ou `LivraisonNonTenue` quand la boucle s'arrête, muée ici en
        échec **motivé** et jamais relancée. Et quand c'est autre chose qui arrête
        la tâche au milieu d'une correction — le **budget du run** atteint, un
        aléa persistant —, la cause est suivie des dernières preuves : une tâche
        qui échouait sa vérification ne doit pas finir sur « plafond dépassé »
        comme si rien n'avait été constaté.
        """
        relance = self._relance
        max_tentatives = relance.max_tentatives if relance is not None else 1
        tentative = 1
        blocages = blocages if blocages is not None else []
        # L'ossature part avant la première tentative : c'est ce qui donne à lire
        # la tâche pendant qu'elle démarre, là où l'agent n'a encore rien dit.
        # Muet quand le plan n'en déclare aucune (règle de #246).
        if not suivi.vide:
            self._consigne_etapes(task, agent, suivi.etapes(), journal)
        while True:
            self._consigne_debut(task, agent, tentative, max_tentatives, journal)
            # Le relevé d'ouverture (#835) : ce que la tâche a déjà consommé à
            # l'instant où la tentative part — rien à la première (et c'est
            # **mesuré**, pas inconnu : le coût vaut alors 0), le cumul des
            # tentatives précédentes sur une relance. C'est ce qui distingue,
            # dès la colonne « En cours », une tâche qui n'a encore rien
            # dépensé d'une tâche dont on ne sait rien.
            self._releve_usage(task, agent, journal, current_usage())
            try:
                sortie, fichiers = await self._produce(
                    agent, task, description, playbook, serveurs_mcp, politique, journal,
                    suivi, deliberation, recette, blocages, fournisseur, text_only,
                )
            except LivraisonNonTenue as exc:
                # La boucle de vérification s'est arrêtée sans vert (#1177) : la
                # tâche finit sur son motif — verdict, livraisons, arrêt, preuves.
                return _echec(
                    task, agent=agent.nom, role=agent.role, score=score, erreur=exc.motif
                )
            except LivraisonNonVerifiee as exc:
                # L'agent a livré, le vérificateur est resté en panne (#1388) : la
                # tâche n'est pas verte, mais elle garde sa livraison — et rien ne
                # la relance ici, ce serait rejouer la session de l'agent. La
                # recette a déjà relancé le vérificateur, seul.
                return _livree_non_verifiee(task, agent, score, exc)
            except Exception as exc:  # exécution: on consigne l'échec sans casser la boucle
                cause = str(exc)
                # #346 : ce que le CLI du fournisseur a écrit sur stderr voyage
                # accroché à l'exception — c'est la seule matière qui dise *pourquoi*
                # un sous-processus est mort. Elle suit l'échec jusqu'au journal.
                stderr_cli = stderr_de(exc)
                if not est_transitoire(exc):
                    return _echec(
                        task,
                        agent=agent.nom,
                        role=agent.role,
                        score=score,
                        erreur=_avec_recette(_avec_stderr_cli(cause, stderr_cli), recette),
                        # Le budget du run est dépensé (#1178) : c'est une borne,
                        # pas un échec à rattraper — une tentative de plus coûterait.
                        # Et c'est la personne qui en décide (#1182) : la boucle
                        # met la tâche de côté et lui demande. Une limite d'usage
                        # qu'aucune attente n'a pu tenir (#1543) non plus : une
                        # tentative différente retomberait sur la même limite.
                        rattrapable=not isinstance(
                            exc, SpendingCapExceeded | LimiteUsageAtteinte
                        ),
                        au_plafond=isinstance(exc, SpendingCapExceeded),
                        # Un serveur MCP injoignable (#1181) : ce qui manque est
                        # constaté, en données — la procédure d'accès que la
                        # bibliothèque connaît voyage avec l'échec, pour que la
                        # boucle la propose au lieu de le laisser tel quel.
                        prerequis=(
                            prerequis_du_mcp(exc, self._registre_mcp())
                            if isinstance(exc, McpServerUnavailable)
                            else None
                        ),
                    )
            else:
                sortie = sortie.strip()
                if sortie or fichiers:
                    return TaskResult(
                        task_id=task.id,
                        titre=task.title,
                        agent=agent.nom,
                        role=agent.role,
                        competences_requises=task.required_competencies,
                        score=score,
                        statut=STATUT_TERMINEE,
                        sortie=sortie,
                        fichiers=fichiers,
                        text_to_report=text_only,
                    )
                # Le CLI a rendu la main sans rien produire : aucune exception, donc
                # aucun stderr accroché — l'échec n'a pas d'autre cause à donner.
                cause = "réponse vide de l'agent."
                stderr_cli = None
            if relance is None or tentative >= max_tentatives:
                return _echec(
                    task,
                    agent=agent.nom,
                    role=agent.role,
                    score=score,
                    erreur=_avec_recette(
                        _avec_stderr_cli(
                            cause if tentative == 1 else (
                                f"{cause} — échec transitoire persistant après "
                                f"{tentative} tentatives (relances épuisées)."
                            ),
                            stderr_cli,
                        ),
                        recette,
                    ),
                )
            # La relance n'est plus présumée, elle est jugée (#1178) : le Chef de
            # projet lit la cause, et seul un échec qu'il dit passager se rejoue à
            # l'identique. Les autres sortent ici, sans second essai identique —
            # un accès refusé ou un modèle inconnu ne s'arrangent pas en attendant
            # deux secondes —, et la boucle exécute la tentative différente qu'il a
            # décidée. Un juge qui n'a rien pu dire (None) laisse la présomption
            # d'avant : on ne condamne pas une tâche sur un diagnostic absent.
            diagnostic = ""
            if self._juge is not None:
                jugement = await self._juge.rejouer_la_tentative(
                    task,
                    agent,
                    _avec_stderr_cli(cause, stderr_cli),
                    tentative,
                    journal,
                    blocages=tuple(blocages),
                )
                if jugement is not None:
                    rejouer, diagnostic = jugement
                    if not rejouer:
                        return _echec(
                            task,
                            agent=agent.nom,
                            role=agent.role,
                            score=score,
                            erreur=_avec_recette(_avec_stderr_cli(cause, stderr_cli), recette),
                        )
            attente_s = relance.attente_s(tentative)
            self._consigne_relance(
                task,
                agent,
                tentative,
                max_tentatives,
                cause,
                stderr_cli,
                attente_s,
                journal,
                diagnostic=diagnostic,
            )
            await asyncio.sleep(attente_s)
            tentative += 1

    def _consigne_debut(
        self,
        task: Task,
        agent: Agent,
        tentative: int,
        max_tentatives: int,
        journal: RunJournal,
    ) -> None:
        """Trace le début d'exécution au journal (#98) — donc au fil temps réel de la Control Tower.

        Étape dédiée `<task.id>:debut` (même modèle que `:validation` et
        `:relance`), que le pont (`maestro.controltower.bridge`) mue en statut
        de tâche `en_cours` : le Kanban voit la tâche démarrer (agent, heure de
        début) avant son issue. Rejouée à chaque tentative de relance (#91) —
        la carte « En cours » se rafraîchit au redémarrage. Usage nul : rien
        n'entre au grand livre avant l'issue de la tâche.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_DEBUT}",
            nom=task.title,
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_EN_COURS,
            entree="",
            sortie=(
                "démarrage de la tâche"
                if tentative == 1
                else f"redémarrage de la tâche (tentative {tentative}/{max_tentatives})"
            ),
            usage=StepUsage(),
            ticket=task.ticket,
            projet_id=task.project_id,
            # Dès le démarrage (#246) : la carte s'ouvre pendant que la tâche
            # tourne, pas seulement une fois qu'elle est finie.
            description=task.description,
        )

    def _consigne_relance(
        self,
        task: Task,
        agent: Agent,
        tentative: int,
        max_tentatives: int,
        cause: str,
        stderr_cli: str | None,
        attente_s: float,
        journal: RunJournal,
        *,
        diagnostic: str = "",
    ) -> None:
        """Trace une relance au journal (#91) — donc au fil temps réel de la Control Tower.

        Étape dédiée `<task.id>:relance` (même modèle que `:validation`), que le
        pont (`maestro.controltower.bridge`) mue en activité d'agent. `entree`
        porte la **raison** (l'échec transitoire constaté), `sortie` le geste (la
        relance qui vient). Usage nul : le coût réel de toutes les tentatives est
        porté par l'étape finale de la tâche — pas de double compte au grand livre.

        `stderr_cli` (#346) est ce que le CLI du fournisseur a écrit avant de
        mourir — ou la mention explicite qu'il s'est tu. Il est **collé en fin**
        des deux champs, après le geste : le pont ne rend que `sortie` en `detail`,
        et une raison de plusieurs lignes coupée en deux par un « — relance dans
        2 s » se lit mal. C'est la matière qui manquait au diagnostic : sans elle,
        l'événement d'activité ne portait que « Check stderr output for details ».

        `diagnostic` (#1178) est ce que le Chef de projet a dit de l'échec quand il
        l'a jugé passager : la relance n'est plus une présomption, et la ligne dit
        pourquoi on rejoue.
        """
        geste = (
            f"échec transitoire (tentative {tentative}/{max_tentatives}) : {cause} "
            f"— relance dans {attente_s:g} s."
        )
        if diagnostic:
            geste += f" Jugé passager : {diagnostic}"
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_RELANCE}",
            nom=f"Relance — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut="relance",
            entree=_avec_stderr_cli(cause, stderr_cli),
            sortie=_avec_stderr_cli(geste, stderr_cli),
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _consigne_refus(
        self,
        task: Task,
        agent: Agent,
        outil: str,
        raison: str,
        journal: RunJournal,
        politique: PolitiqueOutils | None = None,
        decideur: Decideur | None = None,
    ) -> None:
        """Trace une issue de politique d'outil (#110, #583) — donc au fil temps réel.

        Étape dédiée `<task.id>:refus-outil` (même modèle que `:validation` et
        `:relance`), que le pont (`maestro.controltower.bridge`) mue en
        activité d'agent : ce qui s'est joué sur l'appel est visible au moment
        où ça se produit — l'agent, lui, a reçu le motif et poursuit sa tâche.
        `entree` porte l'outil demandé, `sortie` le motif. Usage nul : le coût
        de la tâche est porté par son étape finale.

        Le motif d'un appel **arbitré** porte son acte depuis #1282 — l'outil et
        ses arguments, rédigés puis bornés par le fournisseur
        (`maestro.providers.arbitrage.avec_acte`). Il est consigné tel quel :
        c'est lui que le pont mue en `detail`, donc lui que l'activité du run
        affiche, et recomposer l'acte ici demanderait des arguments que ce canal
        ne transporte pas.

        Depuis #583 ce canal porte **deux natures** d'issue, et il faut les
        séparer parce que l'écran les rendrait autrement toutes les deux comme
        un refus : un appel écarté par la politique (`refus_outil`, le cas de
        #110) et l'issue d'un **arbitrage humain** (`arbitrage_outil`), qui vaut
        aussi bien pour un appel approuvé que refusé ou encore en attente.

        Laquelle des deux, c'est la **politique** qui le dit — `decide(outil)`,
        le verbe de #580 — et pas le texte du motif. Un `startswith` sur le motif
        aurait fait de la mise en forme la source de vérité de la
        classification : le jour où l'on change une phrase, la ligne change de
        nature en silence. La politique, elle, rend le même verdict au moment de
        consigner qu'au moment où le hook l'a rendu.

        Le **nom** de l'étape porte en plus le décideur (#586) — « Outil arbitré
        (orchestrateur) », « (humain) », « (auto) » —, et il le tient de la même
        source, pour la même raison. C'est le critère du ticket : *qui a tranché
        se lit, il ne se déduit pas*. Il vient là plutôt qu'ailleurs parce que
        c'est le seul champ du journal qui puisse porter une provenance sans
        qu'un consommateur ait à la deviner d'une tournure de phrase — c'est
        déjà lui qui distingue les deux producteurs d'une étape `:validation`
        (#582).

        ⚠ Sauf quand le fournisseur dit **qui a tranché** (`decideur`, #1278) :
        c'est alors lui qu'on écrit. Depuis la portée (#1226), le cran d'un
        appel arbitré dépend de ses arguments, que la politique ne voit pas — un
        `Bash` en `auto` borné au projet et sorti de sa portée est tranché par
        une personne, et la politique répondrait « (auto) » à côté d'un motif
        « approuvée par le validateur humain ». La **nature** de l'issue, elle,
        reste celle que la politique rend.
        """
        decision = (
            politique.decide(outil) if politique is not None else DecisionOutil(Verdict.REFUS)
        )
        arbitrage = decision.verdict is Verdict.ARBITRAGE
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_REFUS}",
            nom=(
                f"Outil arbitré ({decideur or decision.decideur}) — {task.title}"
                if arbitrage
                else f"Outil refusé — {task.title}"
            ),
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_ARBITRAGE_OUTIL if arbitrage else STATUT_REFUS_OUTIL,
            entree=outil,
            sortie=raison,
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _arbitre_acte(
        self,
        task: Task,
        agent: Agent,
        journal: RunJournal | None,
        memoire: MemoireArbitrage | None = None,
    ) -> ArbitreActe:
        """Le canal d'arbitrage **sur l'acte** confié au fournisseur (#583).

        C'est ici que l'arbitrage **sur l'acte** rejoint le garde-fou qui existe
        depuis #9 : on compose une `DemandeValidation` de plus — comme la
        validation d'une tâche (#48) ou l'application d'un diff (#227) — et on la
        soumet au **même** validateur. Le chantier #573 n'invente donc pas de
        mécanisme de décision humaine, il branche un déclencheur de plus sur
        celui qui existe, et hérite de son fail-safe : pas de validateur ⇒ refus,
        validateur en panne ⇒ refus (EF-08, ENF-04).

        Ce que la demande porte de neuf est l'**acte** : `outil` et `arguments`
        (#581) plutôt que le seul titre de la tâche. C'est tout l'objet du parent
        — « Rédiger le README » n'aide personne à trancher un `rm -rf`. La
        `raison`, elle, est le motif rendu par la politique : il nomme l'outil et
        la liste qui l'a mis en arbitrage.

        Le fournisseur reste seul à borner l'attente : il répond avant l'échéance
        de son propre runtime, et ce n'est pas quelque chose que l'exécuteur peut
        garantir à sa place (`maestro.providers.arbitrage`).

        ⚠ **Ce n'est pas `_arbitre`** (#582), qui relaie la demande d'un agent
        ayant levé la main. Deux différences qui se voient dans le code : la
        provenance est `ORIGINE_POLITIQUE` — c'est **nous** qui avons classé
        l'outil, l'agent n'a rien déclaré —, et l'issue ne se consigne pas ici.

        Elle part par `on_refus` (étape `:refus-outil`, statut
        `arbitrage_outil`) et non par une étape `:validation`, pour une raison
        qui n'est pas un oubli : le hook a **trois** issues, dont « toujours en
        attente », qui n'est l'issue d'aucune validation — la personne n'a pas
        tranché. Les ranger sous `approuve`/`refuse` obligerait la troisième à se
        déguiser en l'une des deux.

        `memoire` (#584) est ce qui fait que la troisième issue n'est plus
        définitive. La demande passe désormais par elle, indexée sur l'**acte** et
        non sur la tâche (`maestro.deliberation.cle_acte`), et cela répond à deux
        questions d'un coup : un appel rejoué sur le même acte retrouve la
        décision arrivée après que le hook a cessé d'attendre, et deux appels
        simultanés sur le même acte partagent une seule demande au lieu d'en
        empiler deux devant l'opérateur.

        L'acte et non la tâche, parce que c'est ce qu'une personne tranche
        réellement : approuver `rm build/` n'approuve pas `rm /`, et indexer par
        `tache_id` — ce que fait la projection de la Control Tower — ferait
        hériter le second de la décision rendue sur le premier. C'est la seule
        façon que « retrouver une décision » ne devienne pas « en réutiliser une
        autre ».

        Sans mémoire, chaque demande repart de zéro : le comportement exact de
        #583, celui qu'ont les appelants qui ne composent pas de délibération.

        **L'accord de l'objectif court-circuite tout cela** (#1198), et c'est la
        seule chose qui se décide ici plutôt que dans la politique : le hook ne
        connaît ni la tâche, ni ce que l'objectif a nommé — il ne voit qu'un
        outil. Quand la tâche porte un `acte_accorde`, l'appel de l'**outil
        d'exécution** rend son verdict sur place, sans composer de demande ni
        toucher la mémoire. Pourquoi c'est un accord et non une entorse :
        l'objectif a été montré à une personne qui l'a approuvé — c'est ce qui
        ouvre un plan (#685) — et il **nommait cet acte**. #1149 en a tiré la
        moitié visible, le plan n'ajoute plus de tâche « faire valider » ; il
        restait celle-ci, et sans elle la validation retirée du plan revenait à
        l'exécution, une fois **par commande** : S1 du banc des scénarios, le
        2026-09-22, a vu cinq demandes écartées à 240 s et un dossier intact.

        Ce que cet accord ne couvre pas, et c'est délibérément étroit :

        - **un seul outil**, celui par lequel l'acte se fait (`EXECUTION_TOOL`).
          C'est aussi le seul sur lequel une équipe proposée pose un cran
          (`maestro.team.proposal`), et le seul que l'observation nomme.
          Tout autre outil classé `ask` garde son humain — « vide le dossier »
          n'a jamais accordé un message dans Slack, que `core/permissions/devops`
          met en `ask`/`humain` ;
        - **rien d'autre ne bouge** : la liste `deny` refuse toujours, la
          frontière d'écriture (#839) juge toujours avant la politique, et le
          périmètre exclu du projet n'est ni lu ni écrit ;
        - **la trace reste entière**. Le verdict revient au hook, qui le consigne
          comme n'importe quelle approbation (`motif_approbation` → `on_refus` →
          `:refus-outil`), et son détail **nomme l'acte accordé**. Un accord qui
          passerait sans ligne au journal serait un trou, pas un raccourci.

        Un acte que l'objectif ne nomme pas n'a, lui, rien reçu : sa tâche ne
        porte pas de `acte_accorde`, et ce canal fait exactement ce qu'il faisait.

        **Un oui étendu dispense aussi** (#1185) : la personne qui a approuvé un
        appel « et pour la suite du run » ou « du projet » a posé un accord dans
        les permissions de l'agent (`maestro.agents.accords`), relu **à chaque
        appel** (`_accord_etendu`). Il couvre l'outil exact, pour cet agent, et
        rien de ce qui précède ne bouge : ce canal n'est atteint qu'après la
        politique et la frontière. Le détail nomme l'accord, pour que la trace
        dise qu'aucune personne n'a été dérangée *maintenant*, et quand elle l'a
        été. Une **consigne** de refus, elle, revient au fournisseur dans le
        détail (`maestro.decision_humaine.DetailDecision`), qui la sert à l'agent.

        **Qui tranche** (#586) arrive avec la demande : c'est le `decideur` que
        le fournisseur a retenu, soumis tel quel (#1278). Il était jusque-là
        **redemandé** à la politique par le seul nom de l'outil — un argument de
        plus dans `ArbitreActe` semblait un contrat à faire évoluer pour une
        valeur déjà disponible ici (#600). Elle a cessé de l'être avec la portée
        (#1226) : le cran d'un appel dépend désormais de ses **arguments**, et
        un `Bash` en `auto` borné au projet que le hook sortait de sa portée
        revenait ici `auto` — le garde-fou l'accordait d'office, sans que
        personne ne soit sollicité (run `3fe501fc0878`). Sans politique, aucun
        outil n'est classé `ask` — il n'y a rien à arbitrer, et ce canal n'est
        pas câblé.
        """
        memoire = memoire if memoire is not None else MemoireArbitrage()
        run_id = "" if journal is None else journal.run_id

        async def arbitre(
            outil: str, arguments: dict[str, str], motif: str, decideur: Decideur
        ) -> tuple[bool, str]:
            if task.granted_act and outil == EXECUTION_TOOL:
                # L'accord est déjà donné : il n'y a personne à déranger, donc
                # rien à composer, rien à mémoriser et rien à attendre. Le
                # détail part quand même — c'est lui qui portera l'acte accordé
                # jusqu'au journal.
                return True, detail_accorde(task.granted_act)
            # Un oui étendu à l'outil (#1185) : relu à chaque appel, pour qu'un
            # accord retiré depuis les permissions de l'agent vaille dès le suivant.
            etendu = self._accord_etendu(agent.nom, outil, task.project_id, run_id)
            if etendu is not None:
                return True, etendu.detail()
            demande = DemandeValidation(
                task_id=task.id,
                titre=task.title,
                description=task.description,
                agent=agent.nom,
                role=agent.role,
                raison=motif,
                # D'où vient la demande (#570) : sans run ni projet, elle sort du
                # journal du run et de toutes les vues, qui sont cadrées dessus.
                run_id=run_id,
                projet_id=task.project_id,
                outil=outil,
                arguments=arguments,
                # Qui a demandé (#582) : nous. Un outil classé `ask` est une règle
                # à nous, pas un aveu de l'agent — et c'est ce qui fait tenir le
                # garde-fou quand l'agent se trompe ou se fait manipuler.
                origine=ORIGINE_POLITIQUE,
                # Qui doit trancher (#586) : celui que le fournisseur a retenu
                # pour **cet** appel, portée comprise (#1278) — jamais redemandé
                # à la politique, qui ne voit que le nom de l'outil.
                decideur=decideur,
            )
            return await memoire.tranche(
                cle_acte(outil, arguments),
                lambda: self._guardrails.demande_validation(demande),
            )

        return arbitre

    def _a_la_limite(
        self,
        task: Task,
        agent: Agent,
        journal: RunJournal | None,
        credit: CreditArbitrage,
    ) -> AttenteReprise | None:
        """Ce que fait la tâche quand le fournisseur lui oppose sa limite d'usage (#1543).

        Elle l'**attend**, et le run avec elle : le rendez-vous du run met le run en
        pause et rend la main au reset ou sur « Reprendre » — une attente pour toutes
        les tâches que la limite coupe (`maestro.engine.limite`). L'attente est dite
        au fil de la tâche à son début et à sa fin, sur l'activité de la tâche, sans
        rien changer à son statut : elle reste en cours, elle n'a rien raté.

        Le temps passé à attendre ouvre une fenêtre du crédit de la tâche, comme une
        décision humaine (#584) : un délai par tâche ne tue jamais une tâche qui
        attend la levée d'une limite — elle ne consomme rien, et « Reprendre » est un
        geste humain.

        None quand personne ne tient la pause (aucune attente câblée) ou qu'aucun
        journal ne la dirait : la limite remonte alors, et la tâche échoue sur elle.
        """
        rendez_vous = self._rendez_vous_limite
        if rendez_vous is None or journal is None:
            return None

        async def attendre(limite: LimiteUsageAtteinte) -> None:
            faits = LimiteDuRun(
                run_id=journal.run_id,
                projet_id=task.project_id,
                tache_id=task.id,
                titre=task.title,
                reprise_a=limite.reprise_a,
                detail=str(limite),
            )
            self._consigne_activite(task, agent, phrase_de_la_limite(faits), journal)
            with credit.attente():
                await rendez_vous.attendre(faits)
            self._consigne_activite(
                task,
                agent,
                "limite d'usage levée — la tâche reprend dans sa session",
                journal,
            )

        return attendre

    def _consigne_activite(
        self,
        task: Task,
        agent: Agent,
        texte: str,
        journal: RunJournal,
    ) -> None:
        """Trace une salve d'activité au journal (#479) — donc au fil temps réel.

        Étape dédiée `<task.id>:activite` (même modèle que `:relance` et
        `:refus-outil`), que le pont (`maestro.controltower.bridge`) mue en
        activité d'agent. `sortie` porte ce que le fournisseur a composé — un
        geste, ou une salve qui annonce son regroupement. Usage nul : le coût de
        la tâche est porté par son étape finale, et une salve n'est pas un appel
        modèle de plus.

        C'est ce qui supprime le silence d'une tâche longue. Le reste du
        dispositif était déjà là : `:debut` disait qu'elle démarrait, l'étape nue
        qu'elle avait fini, et le Kanban ne bougeait pas entre les deux parce que
        rien ne lui parlait — pas parce qu'il ne savait pas écouter.

        `texte` vide n'est pas consigné : une salve sans contenu ne dit rien, et
        une ligne vide au fil d'activité se lirait comme une panne d'affichage.
        """
        if not texte.strip():
            return
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_ACTIVITE}",
            nom=task.title,
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_ACTIVITE,
            entree="",
            sortie=texte,
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _releve_usage(
        self,
        task: Task,
        agent: Agent,
        journal: RunJournal,
        usage: StepUsage,
    ) -> None:
        """Relève au journal ce que la tâche a consommé **jusqu'ici** (#835) — donc au fil.

        Ligne `<task.id>:usage`, émise par `RunJournal.releve` et jamais conservée
        dans ses étapes (elle porte un cumul, pas une part — voir là-bas), que le
        pont (`maestro.controltower.bridge`) mue en événement `tache.usage` : la
        projection y lit le **coût partiel** de la tâche et le cumul du run le
        reflète, sans attendre l'étape finale qui le soldera.

        `usage` est le cumul du collecteur de `execute`, toutes tentatives
        confondues. Une mesure **vide** — aucun appel, aucun token, aucun tour —
        est relevée à coût **zéro** et non inconnu : on sait qu'il n'y a rien eu,
        et c'est le troisième critère du ticket — une tâche qui n'a encore rien
        consommé ne doit pas se lire comme une tâche dont le coût n'est pas connu.
        Dès qu'un tour a été consommé, le coût est celui que le fournisseur a déjà
        tarifé, et `None` s'il ne l'a pas encore fait (le SDK Claude ne tarife
        qu'au résultat) : les tokens, eux, sont toujours là.
        """
        if not usage.calls and not usage.total_tokens and not usage.turns:
            usage = replace(usage, cost_usd=0.0)
        journal.releve(
            tache_id=task.id,
            nom=task.title,
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_USAGE,
            usage=usage,
            sortie=_resume_releve(usage),
            projet_id=task.project_id,
        )

    def _consigne_blocage_signale(
        self,
        task: Task,
        agent: Agent,
        raison: str,
        journal: RunJournal,
        retenus: list[str] | None = None,
    ) -> None:
        """Trace le blocage qu'un agent **déclare** (#719) — donc au fil temps réel.

        Étape dédiée `<task.id>:blocage` (même modèle que `:activite` et
        `:refus-outil`), que le pont (`maestro.controltower.bridge`) mue en
        événement `tache.blocage`. `sortie` porte la raison telle que l'agent l'a
        écrite : c'est **le seul signal qu'aucune règle de détection ne saura
        produire**. Une règle sait dire « bloquée depuis 40 minutes » ; elle ne
        saura jamais dire « le dépôt de recette refuse mes identifiants ».

        Usage nul, et c'est un critère du ticket : déclarer ne dépense rien, donc
        rien n'entre au grand livre — le pont écarte de lui-même la mesure de ces
        étapes, comme il le fait déjà pour `:ticket` et `:detail`.

        La tâche ne **change pas de colonne** au passage (cf.
        `SUFFIXE_ETAPE_BLOCAGE`) : un agent qui bute n'est pas une tâche bloquée,
        et c'est tout ce qui sépare ce verbe de celui que docs/31 §3.4 refuse.

        `raison` vide n'est pas consignée — mais on ne devrait pas l'y voir : le
        fournisseur l'a déjà écartée et l'a dit à l'agent
        (`maestro.providers.blocage.RAISON_MANQUANTE`). Le contrôle est ici quand
        même parce que ce chemin a **deux entrées** — l'outil MCP, et un appelant
        direct — et qu'une ligne de frise vide se lirait comme une panne
        d'affichage (règle de `_consigne_activite`).

        `retenus` (#1181) reçoit la raison en plus du journal : c'est la liste que
        le résultat de la tâche emporte (`TaskResult.blocages`), pour que le Chef
        de projet la lise s'il faut juger un échec — et en tire, au besoin, le
        prérequis à proposer. Le verbe, lui, n'attend toujours rien.
        """
        if not raison.strip():
            return
        if retenus is not None:
            retenus.append(raison.strip())
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_BLOCAGE}",
            nom=f"Blocage signalé — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_BLOCAGE_SIGNALE,
            entree="",
            sortie=raison,
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _consigne_role_manquant(
        self, task: Task, manque: MissingRole, journal: RunJournal
    ) -> None:
        """Signale au fil le rôle qui manque à l'équipe pour prendre `task` (#1041).

        Étape dédiée `<task.id>:manque` (même modèle que `:blocage`), que le pont
        (`maestro.controltower.bridge`) mue en événement `tache.blocage` — donc au
        fil temps réel et à la frise, que `agent.activite` n'atteindrait pas
        (#355). `sortie` porte la phrase entière : ce qui n'est couvert par
        personne, et le poste que cela désigne — celui que la boucle propose
        ensuite de recruter dans le fil (#1181), la tâche suspendue d'ici là.

        L'agent consigné est l'**orchestrateur**, comme sur la planification
        (`maestro.engine.loop._plan`) : c'est lui qui répartit le travail et lui
        qui recrute, et la tâche n'a par définition aucun agent à nommer. Le
        `role` n'est pas celui qui manque — c'est celui de qui parle ; le rôle
        manquant est dans la phrase, où on le lit.

        Usage nul, comme le blocage (#719) et la décision (#1024) : constater un
        manque ne dépense rien, le routage ayant échoué avant tout appel modèle.

        La tâche ne change pas de colonne : c'est sa propre issue « à assigner »,
        consignée juste après — suspendue quand la boucle sait proposer le
        recrutement (#1181), en échec sinon —, qui la déplace. Cette ligne-ci ne
        fait que nommer ce que cette issue ne sait pas dire.
        """
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_MANQUE}",
            nom=f"Rôle manquant — {task.title}",
            agent=ACTEUR_ORCHESTRATEUR,
            role=ROLE_ORCHESTRATEUR,
            statut=STATUT_ROLE_MANQUANT,
            entree="",
            sortie=manque.sentence(),
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _consigne_decision_autonome(
        self,
        task: Task,
        agent: Agent,
        decision: str,
        raison: str,
        journal: RunJournal,
    ) -> None:
        """Écrit au journal du run ce que l'agent a **tranché seul** (#1024).

        Étape dédiée `<task.id>:decision` (même modèle que `:blocage`), que le
        pont (`maestro.controltower.bridge`) mue en événement `tache.decision`.
        Les quatre champs que le ticket demande y sont, et chacun vient de qui en
        répond : l'**agent** et la **tâche** sont fermés ici — comme dans
        `_courrier` et `_arbitre`, un agent qui les fournirait pourrait signer
        d'un autre nom —, la **décision** et sa **raison** viennent de lui.

        Elles voyagent dans **deux champs distincts**, et c'est le point à ne pas
        défaire : `sortie` porte la décision, `description` porte le motif. Les
        fondre en un seul texte obligerait la vue du run (#1026) à les
        redécouper, c'est-à-dire à deviner par la forme ce que le journal savait
        à l'écriture. `description` est le champ du **texte long** d'une ligne de
        journal — celui de la tâche sur un `tache.statut` (#246), l'action
        décrite sur une `validation.demande` (#48) —, et le motif d'une décision
        en est un de plus ; il traverse déjà le pont, le journal durable et le
        journal requêtable (#478) sans qu'aucun champ nouveau soit à ajouter.

        Usage nul, comme le blocage (#719) et pour la même raison : rendre compte
        de soi ne doit rien coûter, faute de quoi se taire serait la stratégie
        payante. Le pont écarte de lui-même la mesure de ces étapes.

        La tâche ne **change pas de colonne** au passage : l'agent a tranché dans
        sa tâche, il ne s'est pas prononcé sur son sort (docs/31 §3.4).

        Décision ou raison vide n'est **pas** consignée — mais on ne devrait pas
        les y voir : le fournisseur les a déjà écartées et l'a dit à l'agent
        (`maestro.providers.decision`). Le contrôle est ici quand même parce que
        ce chemin a **deux entrées** — l'outil MCP, et un appelant direct — et
        qu'une ligne sans décision ou sans motif se lirait comme une panne
        d'affichage (règle de `_consigne_activite`).
        """
        if not decision.strip() or not raison.strip():
            return
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_DECISION}",
            nom=f"Décision de l'agent — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut=STATUT_DECISION_AUTONOME,
            entree="",
            sortie=decision,
            description=raison,
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _consigne_processus(
        self,
        task: Task,
        agent: Agent,
        releve: ReleveConfinement,
        journal: RunJournal,
    ) -> None:
        """Écrit au journal du run ce que la session de l'agent a laissé derrière elle (#1279).

        Étape dédiée `<task.id>:processus` (même modèle que `:fusion`), que le pont
        (`maestro.controltower.bridge`) mue en activité d'agent. `sortie` porte la
        phrase du relevé (`ReleveConfinement.phrase`) — les processus arrêtés à la
        clôture, et **nommément, pid compris**, ceux qui ont résisté —, et le
        statut dit lequel des trois cas c'est (cf. `STATUT_PROCESSUS_*`).

        Une ligne **par tentative** qui a quelque chose à en dire : chaque
        tentative est une session, et une relance qui laisse derrière elle ce que
        la précédente avait déjà laissé serait un fait de plus, pas un doublon.

        Usage nul, comme `:blocage` et `:decision` : l'arrêt ne dépense rien. La
        tâche ne change pas de colonne : le sort des processus de la session n'est
        pas le verdict de la tâche.
        """
        if releve.vide:
            return
        if releve.non_confinee:
            statut = STATUT_SESSION_NON_CONFINEE
        elif releve.survivants:
            statut = STATUT_PROCESSUS_SURVIVANTS
        else:
            statut = STATUT_PROCESSUS_ARRETES
        journal.consigne(
            etape=f"{task.id}{SUFFIXE_ETAPE_PROCESSUS}",
            nom=f"Processus de la session — {task.title}",
            agent=agent.nom,
            role=agent.role,
            statut=statut,
            entree="",
            sortie=releve.phrase(),
            usage=StepUsage(),
            projet_id=task.project_id,
        )

    def _consigne_etapes(
        self,
        task: Task,
        agent: Agent,
        etapes: Sequence[EtapeTache],
        journal: RunJournal,
    ) -> None:
        """Pose la checklist de la tâche au journal (#489) — par `consigne_detail` (#246).

        Le **chemin existant**, et pas un second transport : `consigne_detail`
        écrit une étape `<task.id>:detail`, le pont (#46) la mue en événement
        `tache.detail`, la projection la pose sur la carte et le panneau de détail
        (#251) la rend. Toute cette plomberie était posée depuis #246 et attendait
        un appelant — c'est celui-ci.

        La tâche ne **change pas de colonne** au passage : `tache.detail` ne porte
        que le détail, jamais un statut. Une checklist qui se coche est un
        avancement *dans* la tâche, pas une tâche qui avance.

        Rien n'entre au grand livre : poser une case à cocher ne dépense pas, et
        le pont écarte de lui-même l'usage des étapes de détail.
        """
        consigne_detail(
            journal,
            task.id,
            etapes=[etape.to_dict() for etape in etapes],
            agent=agent.nom,
            role=agent.role,
        )

    def _consigne_ecart_checklist(
        self,
        task: Task,
        agent: Agent | None,
        suivi: SuiviChecklist,
        result: TaskResult,
        journal: RunJournal,
    ) -> None:
        """Dit l'écart entre le verdict d'une tâche et sa checklist (#944).

        Le défaut, mesuré par le retex du 2026-09-11 (constat **G12**) : la
        tâche 4 du run s'affichait **Terminée** sur une checklist à **14/15**, et
        rien nulle part ne disait laquelle des quinze étapes ne l'était pas —
        l'utilisateur lit alors soit un compteur faux, soit un verdict faux, sans
        pouvoir trancher.

        Les deux remèdes évidents sont écartés, et pour la même raison : ils
        **effacent** la question au lieu d'y répondre. Cocher d'office les étapes
        restantes ferait dire à l'agent ce qu'il n'a pas dit ; refuser le verdict
        « Terminée » ferait échouer une tâche qui a livré, sur une liste de
        travail que le contrat lui-même donne pour faillible (#489 : « un agent
        qui ne tient pas de liste ne produit simplement aucune étape »). Reste
        celui que le critère du ticket nomme : le **dire**. 14/15 sur une tâche
        terminée est une information, pas une contradiction — dès lors qu'on sait
        ce qui manque.

        Trois conditions, et c'est tout : la tâche est soldée en **succès** (sur
        un échec, une checklist inachevée n'apprend rien — c'est ce qu'un échec
        veut dire), elle **porte** une checklist, et cette checklist a des étapes
        non cochées. Muet autrement, jusqu'au silence complet d'un run où tout
        est coché : ce lot n'ajoute aucune ligne à une tâche sans écart.

        La ligne passe par l'étape `:activite` (#479) — le canal existant, que le
        pont range déjà parmi les faits rattachés à une tâche sans la faire
        changer de colonne. **Aucun suffixe neuf** : le pont traite toute étape
        qu'il ne reconnaît pas comme l'issue d'une tâche, si bien qu'un
        `<tache>:ecart` deviendrait une tâche fantôme de plus dans les comptes —
        le défaut C8 du même retex, corrigé par #924, qu'on ne va pas rouvrir
        pour une ligne de texte.

        Un cas n'est pas un écart, et se dit autrement (#1291) : la tâche s'est
        exécutée en **texte seul**, sans verbe pour cocher quoi que ce soit.
        L'ossature du plan y reste entière « à faire » ; « non cochée(s) par
        l'agent » lui ferait porter un manque qui n'est pas le sien. La ligne dit
        alors qu'aucun relevé n'était possible, et quel fournisseur en décide.
        """
        if agent is None or result.statut != STATUT_TERMINEE:
            return
        if suivi.releve_impossible and not suivi.vide:
            self._consigne_activite(
                task,
                agent,
                phrase_checklist_sans_releve(suivi.releve_impossible, len(suivi.etapes())),
                journal,
            )
            return
        restantes = suivi.inachevees()
        if not restantes:
            return
        # La phrase vit dans `maestro.detail_tache` depuis #1112, à une seule
        # adresse : deux formulations du même écart finiraient par diverger.
        self._consigne_activite(
            task,
            agent,
            phrase_ecart_checklist(restantes, len(suivi.etapes())),
            journal,
        )

    def _on_etapes(
        self,
        task: Task,
        agent: Agent,
        suivi: SuiviChecklist,
        journal: RunJournal,
    ) -> Callable[[Sequence[EtapeTache]], None]:
        """Le canal par lequel un relevé de l'agent devient une checklist consignée (#489).

        Réconcilie d'abord (`SuiviChecklist.rapporte` : l'ossature supplantée au
        premier relevé, puis la fusion monotone), et ne consigne que si la
        checklist a **changé** — un agent rappelle volontiers sa liste à
        l'identique, et republier à chaque fois coûterait une ligne de journal et
        un événement de bus pour rien.
        """

        def signale(relevees: Sequence[EtapeTache]) -> None:
            etapes = suivi.rapporte(relevees)
            if etapes is not None:
                self._consigne_etapes(task, agent, etapes, journal)

        return signale

    async def _produce(  # noqa: C901
        self,
        agent: Agent,
        task: Task,
        description: str,
        playbook: PlaybookVersion | None,
        serveurs_mcp: tuple[ServeurMcp, ...] = (),
        politique: PolitiqueOutils | None = None,
        journal: RunJournal | None = None,
        suivi: SuiviChecklist | None = None,
        deliberation: Deliberation | None = None,
        recette: Recette | None = None,
        blocages: list[str] | None = None,
        fournisseur: ModelProvider | None = None,
        text_only: bool = False,
    ) -> tuple[str, tuple[ProducedFile, ...]]:
        """Produit le livrable de `task` : le runtime outillé de l'agent, sinon texte.

        `description` est la tâche déjà enrichie du tableau noir (résultats des
        dépendances). Le runtime (#35) l'exécute dans son espace de travail et renvoie
        aussi ses fichiers ; depuis #1037 il est **dérivé de la fiche** de l'agent
        (`_runtime_de`), donc tout agent du catalogue en a un — un agent défini hors du
        code n'est plus cantonné au texte. Si le fournisseur ne sait pas exécuter d'agent
        outillé, le rôle ne retombe sur son livrable texte (`generate()`) que sur
        **accord** (#1759) : `text_only` dit que cet accord a été donné avant la tâche
        (`_text_fallback_consent`), et le repli est alors nommé au journal. Sans
        accord, ce chemin n'est jamais atteint pour un agent qui a un runtime ; le
        seul autre repli est une table de runtimes injectée où l'agent ne figure pas.

        `playbook` est la version courante du playbook stocké (#78) : son contenu
        remplace le prompt système sur les **deux** chemins — surcharge ponctuelle
        du runtime outillé, prompt de l'appel texte. None : prompts du code.

        `serveurs_mcp` (#104) n'équipe que le chemin **outillé** : le chemin
        texte n'expose aucun outil (c'est son contrat), MCP compris — un repli
        texte-seul exécute donc sans ses serveurs (comportement documenté,
        docs/04 §6). Depuis #1037 ce repli est le seul cas : tout agent du
        catalogue a un runtime, et ses serveurs le suivent. Leurs références `${VAR}` se
        résolvent dans l'environnement scopé de l'agent (#109) : son coffre
        seul quand un `SecretStore` provisionné est câblé — relu ici, à chaque
        tâche, comme le reste ; un coffre invalide est un échec propre.

        `politique` (#110) ne s'applique de même qu'au chemin **outillé** (le
        chemin texte n'expose aucun outil) : le runtime retire les outils
        refusés du montage, écarte les serveurs MCP refusés, et le fournisseur
        refuse au vol le reste — chaque violation est consignée au `journal`
        (étape `:refus-outil`), donc visible au fil temps réel, sans jamais
        condamner la tâche.

        Son **troisième cran** (#580) part d'ici aussi (#583) : un outil classé
        `ask` est suspendu par le hook du fournisseur, et `_arbitre_acte` porte
        la demande jusqu'au validateur configuré. L'issue — approuvée, refusée,
        ou encore en attente à l'expiration de l'attente du fournisseur — revient
        par `on_refus`, donc au même journal et au même fil, sous un statut à
        elle. C'est le déplacement du déclencheur voulu par le parent #573 : ce
        qu'on fait trancher est l'**acte**, pas le texte de la tâche.

        L'**activité** (#479) suit exactement ce chemin-là, et n'équipe donc que
        le chemin outillé : c'est celui qui dure. Le fournisseur publie à débit
        borné ce que l'agent fait, chaque salve est consignée au `journal`
        (étape `:activite`), et la tâche cesse d'être muette entre son début et
        son issue. Le repli texte (`generate`) n'en émet aucune — un appel texte
        n'a pas d'étapes à raconter, et il ne dure pas.

        La **checklist** (#489) suit le même chemin et pour la même raison : son
        verbe (`tenir_checklist`, #1291) est servi comme un outil, et un appel
        texte n'en a pas. L'ossature du plan, elle, a déjà été posée par
        l'appelant — donc une tâche traitée en repli texte garde la checklist que
        le plan annonçait, sans jamais la voir se cocher. C'est exact et c'est
        **dit** : le repli marque le suivi (`SuiviChecklist.sans_releve`), et la
        clôture consigne qu'aucun relevé n'était possible au lieu d'un écart.

        L'**arbitrage demandé par l'agent** (#582) n'équipe lui aussi que le
        chemin outillé, et la raison est plus forte que pour les trois autres :
        un appel texte n'*agit* pas — il n'a aucune action irréversible à
        soumettre, et rien à faire d'une approbation. Le canal ne perd donc rien
        à s'arrêter là où l'agent cesse d'avoir des outils. Sans `journal`, pas
        de canal non plus : une décision qu'on ne pourrait pas consigner serait
        une décision prise nulle part.

        Le **mot à un pair** (#720) suit ce chemin-là aussi : il est servi comme
        un outil, donc il n'existe que là où il y en a. Sans `journal`, pas de
        canal — et ici c'est plus qu'une trace manquante : le journal *est* la
        livraison, un verbe qui n'écrirait nulle part ne tiendrait plus rien de
        ce que sa description promet. La **messagerie**, elle, n'est pas
        requise : `mailbox=None` — le cas courant — laisse le verbe consigner et
        n'a personne à notifier, ce qui est exactement le régime du pair absent
        (docs/31 §3.2).

        La **question libre** (#1023) suit ce chemin-là aussi, et pour une raison
        de plus que les autres : un appel texte n'a pas de tours — il ne peut ni
        être suspendu, ni reprendre sur une hypothèse. Elle demande **deux**
        câblages plutôt qu'un : un canal (à qui porter la question) et un journal
        (où écrire ce qui en est sorti). L'un sans l'autre suspendrait l'agent
        pour personne, ou le ferait reprendre sans trace.

        Le **relevé des processus** de la session (#1279) suit ce chemin-là, et
        pour la raison la plus simple : seul le chemin outillé lance des
        processus. Le fournisseur arrête à la clôture tout ce que la session a
        laissé tourner ; ce canal ne fait que l'**écrire** (étape `:processus`),
        donc sans `journal` il n'est pas câblé — l'arrêt, lui, a lieu quand même.

        Le **projet** de la tâche (#224) n'équipe lui aussi que le chemin
        outillé : c'est de lui qu'est dérivé l'espace de travail (worktree ou
        copie). Le chemin texte ne produit aucun fichier — il n'a pas d'espace
        de travail du tout.

        L'**effort** (#253) est le seul réglage de cette liste à équiper les
        **deux** chemins, et c'est normal : il ne parle ni d'outils, ni d'espace,
        ni de canal — il parle du modèle, comme `agent.modele`, et il voyage donc
        exactement là où celui-ci voyage. Il est relu sur la fiche de l'agent à
        chaque tâche, comme le playbook, plutôt que figé au câblage du runtime.
        Ce qu'un fournisseur n'admet pas ne lui est jamais transmis
        (`ModelProvider.effort_admis`) : ni ici, ni dans le runtime.

        La **recette** (#1177) est le seul canal de cette liste à équiper les deux
        chemins **différemment** : sur le chemin outillé, elle descend au runtime
        (`on_livraison`), qui la joue l'espace ouvert et rend à l'agent ce qui ne
        tient pas ; sur le chemin texte, il n'y a pas d'espace, donc la boucle vit
        ici — chaque livrable est relu, et ce qui ne tient pas repart au modèle
        avec le livrable précédent et ses preuves. Sans vérificateur, la recette
        vaut None et le runtime livre la première livraison, comme avant.
        """
        deliberation = deliberation if deliberation is not None else Deliberation()
        # Le fournisseur qui exécute l'agent (#1758) — celui du run quand l'appelant
        # ne l'a pas résolu (un appel direct, hors de `_realise_gardee`).
        fournisseur = fournisseur if fournisseur is not None else self._provider
        runtime = None if text_only else self._runtime_de(agent, fournisseur)
        if text_only and journal is not None:
            self._consigne_text_fallback(task, agent, fournisseur, journal)
        if runtime is not None:
            projet = self._projet(task)
            # Ce que Maestro sait de la machine (#1403), constaté une fois pour le run
            # — avant d'ouvrir l'espace, comme l'outillage qu'il lit.
            machine = await self._machine_du_run(task, journal, projet)
            # Le miroir du run où se vérifient les tâches d'un projet non versionné
            # (#1497) : prêté à cette tâche, que la précédente a fait copier ; None
            # hors d'un run tenu, ou s'il sert encore ailleurs — l'espace aura le sien.
            with self._miroir_du_run(journal, projet) as miroir:
                outcome = await runtime.execute(
                    description,
                    format_sortie=task.output_format,
                    system_prompt=playbook.contenu if playbook is not None else None,
                    mcp_serveurs=serveurs_mcp,
                    environ=(
                        self._secrets.environ(agent.nom) if self._secrets is not None else None
                    ),
                    politique=politique,
                    on_refus=(
                        None
                        if journal is None
                        else lambda outil, raison, decideur=None: self._consigne_refus(
                            task, agent, outil, raison, journal, politique, decideur
                        )
                    ),
                    # L'arbitrage ne dépend pas du journal (#583) : c'est la
                    # **décision** qui garde l'acte, et un run sans journal doit
                    # la demander comme les autres — seule sa trace manquerait.
                    # Sans politique en revanche, aucun outil n'est classé `ask` :
                    # il n'y a rien à arbitrer, et le hook n'existe même pas.
                    on_arbitrage_acte=(
                        None
                        if politique is None
                        else self._arbitre_acte(task, agent, journal, deliberation.memoire)
                    ),
                    on_activite=(
                        None
                        if journal is None
                        else lambda texte: self._consigne_activite(
                            task, agent, texte, journal
                        )
                    ),
                    on_etapes=(
                        None
                        if journal is None or suivi is None
                        else self._on_etapes(task, agent, suivi, journal)
                    ),
                    on_arbitrage=(
                        None if journal is None else self._arbitre(task, agent, journal)
                    ),
                    # Sans journal, pas de canal (#719) : ce verbe ne fait
                    # **que** consigner — à la différence de l'arbitrage
                    # au-dessus, dont la décision garde l'acte même sans trace.
                    # L'exposer sans journal servirait à l'agent un outil qui
                    # n'aboutit nulle part, ce que `_outils_maestro` évite en ne
                    # le montant pas du tout.
                    on_blocage=(
                        None
                        if journal is None
                        else lambda raison: self._consigne_blocage_signale(
                            task, agent, raison, journal, blocages
                        )
                    ),
                    # Même règle que le blocage (#1024) : ce verbe ne fait
                    # **que** consigner, donc sans journal il n'aboutirait
                    # nulle part. Le servir quand même ferait promettre à
                    # l'agent une trace qui n'existe pas — or c'est la seule
                    # chose que ce verbe promet.
                    on_decision=(
                        None
                        if journal is None
                        else lambda decision, raison: self._consigne_decision_autonome(
                            task, agent, decision, raison, journal
                        )
                    ),
                    # Le crédit descend, la mémoire non (#584) : le fournisseur
                    # mesure une attente, il n'a pas à connaître les demandes.
                    credit_arbitrage=deliberation.credit,
                    # Le journal suffit, la messagerie n'est pas requise (#720) :
                    # c'est lui qui livre, le transport ne fait que notifier.
                    # Sans journal en revanche, il n'y aurait nulle part où
                    # écrire — et un verbe qui ne consigne rien ne tient plus
                    # aucune des promesses de sa description.
                    on_courrier=(
                        None if journal is None else self._courrier(task, agent, journal)
                    ),
                    # Deux conditions, et aucune n'est de confort (#1023) : sans
                    # **canal**, la question n'atteindrait personne et l'agent
                    # serait suspendu pour rien ; sans **journal**, sa reprise sur
                    # hypothèse ne s'écrirait nulle part, ce que le troisième
                    # critère interdit. Dans les deux cas le verbe n'est pas monté
                    # du tout, plutôt que monté sans aboutir.
                    on_question=(
                        None
                        if journal is None or self._questionneur is None
                        else self._question(task, agent, journal, deliberation.memoire)
                    ),
                    # Sans journal, rien à dire (#1279) — mais l'arrêt a lieu
                    # quand même : il vit chez le fournisseur et n'a jamais
                    # dépendu de ce qu'on en raconte.
                    on_processus=(
                        None
                        if journal is None
                        else lambda releve: self._consigne_processus(
                            task, agent, releve, journal
                        )
                    ),
                    projet=projet,
                    tache_id=task.id,
                    # Une tâche de tête d'un redécoupage (#1396) : sa branche part
                    # de celle de la tâche qu'elle remplace, pas de la base.
                    reprend=task.resumes_from,
                    effort=agent.effort,
                    # La recette, puis la base (#1548) : une livraison qui tient
                    # mais que Git refuserait de fusionner revient à l'agent.
                    on_livraison=self._juge_de_livraison(
                        task, agent, projet, recette, journal
                    ),
                    machine=machine,
                    miroir=miroir,
                    # La limite d'usage (#1543) : la tâche l'attend dans son
                    # espace, le run en pause, puis reprend dans sa session.
                    on_limite=self._a_la_limite(task, agent, journal, deliberation.credit),
                )
                return outcome.resume, outcome.fichiers
        # Le chemin texte ne sert aucun verbe à l'agent (#1291) : personne ne
        # pourra cocher la checklist, et la clôture le dira au lieu de rapporter
        # un écart que l'agent n'avait aucun moyen de combler.
        if suivi is not None:
            suivi.sans_releve(fournisseur.name)
        # Le mot-clé ne part que s'il a quelque chose à dire (#253) : sur un
        # fournisseur qui n'annonce aucun effort — le cas de tout adaptateur
        # texte-seul — l'appel est au bit près celui d'avant ce lot.
        reglage = fournisseur.effort_admis(agent.modele, agent.effort)
        prompt = _build_task_prompt(description, task.output_format)
        a_la_limite = self._a_la_limite(task, agent, journal, deliberation.credit)

        async def livrer(message: str) -> str:
            while True:
                try:
                    return await fournisseur.generate(
                        message,
                        model=agent.modele,
                        system_prompt=(
                            playbook.contenu if playbook is not None else agent.prompt_systeme
                        ),
                        **({"effort": reglage} if reglage else {}),
                    )
                except LimiteUsageAtteinte as limite:
                    # Le chemin texte n'a pas de session à rouvrir (#1543) : la limite
                    # levée, le même message repart — l'appel n'avait rien produit.
                    if a_la_limite is None:
                        raise
                    try:
                        await a_la_limite(limite)
                    except asyncio.CancelledError:
                        raise
                    except Exception as attente_en_panne:
                        raise limite from attente_en_panne

        if recette is not None and text_only:
            # The person agreed to a text deliverable (#1759): the verification judges
            # the text and expects no file (#1764).
            recette.text_by_agreement = True
        sortie = await livrer(prompt)
        # La recette d'un livrable texte (#1177) : aucune commande à jouer, rien que
        # des lectures — et ce qui ne tient pas repart au modèle, preuves à l'appui.
        while recette is not None:
            retour = await recette(None, sortie.strip())
            if retour is None:
                break
            sortie = await livrer(f"{prompt}\n\n{retour}")
        return sortie, ()


def _diff_a_fusionner(projet: Project, branche: str) -> tuple[ProjectDiff | None, str, str]:
    """Ce que `branche` apporterait à la branche de travail de `projet`, ou pourquoi rien.

    Première moitié de la fusion (#705, coupée en deux par #706 pour loger
    l'accord entre les deux), synchrone et hors classe comme la seconde
    (`_applique_la_fusion`) : du sous-processus Git, joué dans un thread par
    l'appelant. Rend le diff, **et rien d'autre**, quand il y a quelque chose à
    faire approuver ; sinon `None` avec le statut et la phrase à consigner —
    diff vide (`fusion_sans_objet` : déranger quelqu'un pour approuver zéro
    fichier userait la seule chose qui rend l'accord utile), périmètre ou Git
    qui refuse (`fusion_refusee` : on ne fait pas approuver ce qu'on refusera
    d'écrire — la règle de `appliquer_sous_validation`, reprise telle quelle).

    Elle **n'invente rien** — `work_diff` calcule, `check_perimeter`
    contrôle (EF-38). Le diff se lit **sur la branche** (`espace=None`) : le
    worktree est démonté depuis longtemps quand le verdict de la tâche est
    connu, et ce que l'agent avait laissé non commité y a été porté par
    `_solder_la_branche`. Le nom de branche vient de `branche_de_tache` et
    jamais d'ici : deux orthographes de la convention finiraient par fusionner
    la branche d'une autre tâche.

    Ne lève **jamais** : `TaskExecutor.execute` ne lève jamais non plus (contrat
    cardinal du module) — un refus se **rend**, en statut et en phrase, et c'est
    `execute` qui en tire le verdict de la tâche (#1548,
    `_livree_hors_du_projet`). Les deux refus motivés du socle
    (`ApplyRejected`, `RootRejected`) portent leur cause ; le filet large
    derrière eux n'est pas de la méfiance envers ces deux-là mais la tenue du
    contrat — un `OSError` remonté d'un sous-processus ferait de ce geste annexe
    la seule chose capable de casser `execute`.
    """
    try:
        diff = work_diff(projet, branch=branche)
        if diff.empty:
            return (
                None,
                STATUT_FUSION_SANS_OBJET,
                f"rien à fusionner : {branche} n'apporte aucun changement à {diff.base}.",
            )
        check_perimeter(projet, diff)
    except (ApplyRejected, RootRejected) as refus:
        return None, STATUT_FUSION_REFUSEE, _phrase_refus(branche, refus)
    except Exception as exc:  # cf. le docstring : `execute` ne lève jamais
        return None, STATUT_FUSION_REFUSEE, _phrase_abandon(branche, exc)
    return diff, "", ""


def _applique_la_fusion(
    projet: Project, diff: ProjectDiff, branche: str, message: str = ""
) -> tuple[str, str]:
    """Fusionne `diff` — la branche de tâche — dans la branche de travail ; rend statut et phrase.

    Seconde moitié, jouée **sur accord seulement** (#706) : `apply_diff` contrôle
    le périmètre une seconde fois (EF-38 — il ne sait pas qu'on l'a déjà fait,
    et c'est très bien : c'est lui qui écrit) puis fusionne. Même contrat de
    non-levée que la première moitié, pour la même raison. `message` (#1507) est le
    sujet rédigé dans la convention du projet, vide sans convention.
    """
    try:
        apply_diff(projet, diff, message=message)
    except (ApplyRejected, RootRejected) as refus:
        return STATUT_FUSION_REFUSEE, _phrase_refus(branche, refus)
    except Exception as exc:  # cf. le docstring : `execute` ne lève jamais
        return STATUT_FUSION_REFUSEE, _phrase_abandon(branche, exc)
    return STATUT_FUSION_FAITE, diff.summary()


def _phrase_refus(branche: str, refus: ApplyRejected | RootRejected) -> str:
    """La phrase d'un refus motivé du socle — inchangée depuis #705, au caractère près."""
    return (
        f"fusion refusée ({refus.reason}) — le projet est intact et {branche} "
        f"conserve le travail : {refus}"
    )


def _phrase_abandon(branche: str, exc: Exception) -> str:
    """La phrase du filet large — inchangée depuis #705, au caractère près."""
    return (
        f"fusion abandonnée — le projet est intact et {branche} conserve le "
        f"travail : {exc}"
    )


def _phrase_non_accordee(cause: str, branche: str, base: str) -> str:
    """La phrase d'une fusion sans accord (#706) : la cause, la branche, le rattrapage.

    Le rattrapage est nommé parce que c'est le critère — un accord non rendu ne
    perd rien —, et c'est un geste Git ordinaire : la branche est dans le dépôt
    de l'utilisateur, à fusionner quand il le voudra.
    """
    return (
        f"fusion non accordée — {cause}. Le projet est intact et {branche} conserve "
        f"le travail ; à rattraper à la main : git merge {branche} depuis {base}."
    )


def _livree_hors_du_projet(result: TaskResult, fusion: tuple[str, str] | None) -> TaskResult:
    """`result`, en échec si sa fusion a été **refusée** : son travail n'est pas entré (#1548).

    Ce que #705 tenait pour sans effet sur la tâche — « une fusion refusée ne fait
    pas échouer la tâche qui vient de réussir » — soldait des tâches « terminées »
    dont le travail n'était nulle part dans le projet, et un run « terminé » avec
    elles (run `afb6b43fffb6`, 2026-10-20 : trois fusions refusées, un `lancer.bat`
    jamais livré, deux écrans appliqués à la main par l'agent d'une autre tâche).

    Un échec **rattrapable** : rien n'est perdu — la branche porte le travail, et
    la tâche rejouée la remonte telle quelle (#1392) ; le conflit qui l'a fait
    refuser revient alors à son agent, à la livraison (`_ConfrontationALaBase`).
    Seul le refus change le verdict : une fusion **non accordée** est la décision
    d'une personne (#706), et elle se dit déjà comme telle. L'usage, la sortie et
    les fichiers de la tâche restent : c'est un travail fait, qui n'est pas entré.
    """
    if fusion is None or not result.ok:
        return result
    statut, detail = fusion
    if statut != STATUT_FUSION_REFUSEE:
        return result
    return replace(
        result,
        statut=STATUT_ECHEC,
        erreur=f"travail non livré au projet — {detail}",
    )


@dataclass
class _ConfrontationALaBase:
    """La livraison d'une tâche confrontée à la base de son projet, l'espace encore ouvert (#1548).

    La fusion d'une tâche se joue **après** le démontage de son worktree (#705) : un
    conflit avec ce que la base a reçu entre-temps n'y trouvait plus personne pour
    le résoudre, et la tâche restait « terminée » sans que son travail soit entré
    (run `afb6b43fffb6`). Ce juge de livraison le constate **avant**, là où l'agent
    peut encore agir : dans la boucle où la recette (#1177) lui rend déjà ce qui ne
    tient pas, et à sa suite — une livraison qui ne tient pas se corrige d'abord ;
    celle qui tient se confronte à la base (`conflit_avec_la_base`), et un conflit
    revient à l'agent, qui intègre la base dans sa branche et le résout. Le modèle
    comprend les deux travaux ; l'exécution vérifie que Git les fusionnera.

    La boucle s'arrête sur la règle de la recette : une correction qui ne réduit pas
    le conflit (`ConflitAvecLaBase.reduit`) lève `LivraisonNonTenue`, que
    l'exécuteur mue en échec motivé — rien n'est fusionné, la branche garde le
    travail. Une base qui a bougé n'est pas un échec de la correction : c'est un
    autre conflit, et il revient à l'agent.

    Ce qui échappe à ce constat — une tâche voisine qui fusionne entre la livraison
    et la fusion — est refusé à la fusion, et `_livree_hors_du_projet` en fait un
    échec rattrapable. `on_conflit` dit au fil chaque conflit rendu.
    """

    projet: Project
    tache_id: str
    recette: Recette | None = None
    on_conflit: Callable[[ConflitAvecLaBase], None] | None = None
    dernier: ConflitAvecLaBase | None = None

    async def __call__(
        self,
        espace: Path,
        sortie: str,
        fichiers: tuple[ProducedFile, ...] = (),
        *,
        lieu: LieuSansTrace | None = None,
    ) -> str | None:
        """`None` si la livraison tient et entrerait dans le projet, le retour à l'agent sinon."""
        if self.recette is not None:
            retour = await self.recette(espace, sortie, fichiers, lieu=lieu)
            if retour is not None:
                return retour
        # Une livraison vide n'est pas jugée (cf. `Recette`) : c'est un aléa que
        # l'exécuteur relance, et il n'y a rien à confronter.
        if not sortie.strip() and not fichiers:
            return None
        conflit = await asyncio.to_thread(
            conflit_avec_la_base, espace, self.projet, self.tache_id
        )
        if conflit is None:
            self.dernier = None
            return None
        if self.dernier is not None and not conflit.reduit(self.dernier):
            raise LivraisonNonTenue(
                f"livraison qui n'entre pas dans le projet — {conflit.resume()} ; la "
                "dernière correction n'a pas réduit le conflit. Rien n'est fusionné, et "
                f"{conflit.branche} conserve le travail."
            )
        self.dernier = conflit
        if self.on_conflit is not None:
            self.on_conflit(conflit)
        return conflit.consigne()


def _statut_sans_agent(projet: Project | None) -> str:
    """Le statut `:fusion` d'une tâche que personne n'a prise (#1146).

    Un des statuts existants, et celui du régime du projet : l'écran les connaît
    déjà tous (`libelleStatut`), et ce qui distingue ce cas est la **phrase**, pas
    un mot de plus dans le vocabulaire des étapes. Rien d'écrit en place pour un
    projet non versionné, fusion non tentée pour un projet versionné, projet
    introuvable quand il l'est.
    """
    if projet is None:
        return STATUT_PROJET_INTROUVABLE
    if projet.versioned:
        return STATUT_FUSION_NON_TENTEE
    return STATUT_ECRITURE_SANS_OBJET


def _phrase_sans_agent(projet: Project | None, projet_id: str | None) -> str:
    """La phrase `:fusion` d'une tâche que personne n'a prise — rien n'a été écrit (#1146)."""
    if projet is None:
        return (
            f"aucun agent n'a pris cette tâche (à assigner), et le projet {projet_id} "
            "est introuvable dans le dépôt : rien n'a été écrit nulle part."
        )
    if projet.versioned:
        return (
            "aucun agent n'a pris cette tâche (à assigner) : aucune branche n'a été "
            f"ouverte, rien n'est fusionné — {projet.root} est intact."
        )
    return (
        f"aucun agent n'a pris cette tâche (à assigner) : rien n'a été écrit dans "
        f"{projet.root}."
    )


def _ecriture_en_place(projet: Project, result: TaskResult) -> tuple[str, str]:
    """Ce qui est arrivé à la racine d'un projet **non versionné** ; rend statut et phrase (#839).

    Rien n'est calculé sur le disque : le livrable de la tâche (`result.fichiers`,
    le recensement de `EspaceEnPlace.produced_files`) **est** la réponse — ce qui
    a changé dans la racine depuis que l'agent y est entré, exclusions et liens
    écartés. Une tâche en **échec** n'a pas de livrable (le résultat d'un échec
    est vide par contrat) : ce qu'elle a écrit avant de tomber est dans la
    racine, et la phrase le dit sans prétendre le compter. Sauf une livraison que
    le vérificateur n'a pas pu juger (#1388) : elle est faite et recensée, et se
    dit comme celle d'une tâche réussie.
    """
    racine = projet.root
    if not result.ok and not result.verification_en_panne:
        return (
            STATUT_ECRITURE_EN_PLACE,
            f"tâche en échec : ce que l'agent a écrit avant d'échouer est resté dans "
            f"{racine} — rien n'en est retiré, et rien n'est recensé.",
        )
    chemins = [fichier.chemin for fichier in result.fichiers]
    if not chemins:
        return (
            STATUT_ECRITURE_SANS_OBJET,
            f"rien n'a été écrit dans {racine} : la tâche a réussi sans y déposer un fichier.",
        )
    cites = ", ".join(chemins[:_CHEMINS_CITES_MAX])
    if len(chemins) > _CHEMINS_CITES_MAX:
        cites += f" … (+{len(chemins) - _CHEMINS_CITES_MAX})"
    return (
        STATUT_ECRITURE_EN_PLACE,
        f"{len(chemins)} fichier(s) écrit(s) dans {racine} : {cites}",
    )


def _hors_arbitrage(arbitrage_ms: int) -> str:
    """Nuance un dépassement de délai du temps d'arbitrage qui lui a été rendu (#584).

    Muet quand il n'y en a pas eu, c'est-à-dire dans l'immense majorité des cas :
    le message d'un time-out ordinaire ne change pas d'un caractère. Quand il y en
    a eu, en revanche, il faut le dire — « la tâche a dépassé 600 s » sur une tâche
    qui en a passé 240 suspendue à une question enverrait chercher une lenteur
    d'exécution là où l'échéance a déjà été repoussée d'autant.
    """
    if arbitrage_ms <= 0:
        return ""
    return f" hors les {arbitrage_ms / 1000:.1f} s rendues à l'arbitrage humain"


async def _annule_ou_detache(realisation: asyncio.Task[TaskResult]) -> str:
    """Éteint une réalisation en dépassement sans jamais s'y suspendre (#64).

    Tente l'annulation coopérative pendant un court délai de grâce — le cas
    nominal, où le SDK ferme son sous-processus et la tâche s'éteint. Si
    l'annulation reste suspendue (transport qui l'avale, attente de terminaison
    du sous-processus), la tâche est **détachée** : son issue tardive est absorbée
    (`_absorbe_issue_tardive`) et plus rien n'en dépend — elle sera abandonnée à
    la fermeture de la boucle (`maestro.engine.runner`). Renvoie le détail à
    consigner dans l'erreur de time-out.
    """
    realisation.cancel()
    _, suspendues = await asyncio.wait({realisation}, timeout=_GRACE_ANNULATION_S)
    if not suspendues:
        return "exécution stoppée"
    realisation.add_done_callback(_absorbe_issue_tardive)
    return "réalisation détachée (annulation restée suspendue)"


def _absorbe_issue_tardive(realisation: asyncio.Task[TaskResult]) -> None:
    """Absorbe l'issue d'une réalisation détachée (#64) : son échec est déjà consigné.

    Sans cette relève, une exception tardive de la tâche zombie serait signalée
    par asyncio (« exception was never retrieved ») alors qu'elle n'apprend rien :
    le time-out a déjà été consigné au journal et l'aval bloqué.
    """
    if not realisation.cancelled():
        realisation.exception()


def _refus_plafond_creve(task: Task, plafond: SpendingCap | None) -> TaskResult | None:
    """Le refus de `task` si le budget de l'exécution est déjà épuisé (#56), sinon None.

    Consulté à l'entrée de l'exécution : une exécution déjà au-delà de son plafond
    ne démarre plus aucune tâche — le routage lui-même serait de la dépense. La
    tâche est stoppée avant tout appel modèle, échec consigné avec la même cause
    qu'un dépassement en cours de tâche.
    """
    if plafond is None:
        return None
    try:
        plafond.check(StepUsage())
    except SpendingCapExceeded as exc:
        return _echec(
            task,
            agent="—",
            role="non exécutée",
            score=0,
            erreur=str(exc),
            rattrapable=False,
            au_plafond=True,
        )
    return None


def _consigne_depense_du_run(journal: RunJournal, projet_id: str | None) -> RunSpendRecorder:
    """Le consignataire des dépenses du run nées pendant une tâche (#1398).

    Une ligne du journal à l'étape que le fournisseur nomme — une étape **du run**,
    déclarée dans `maestro.telemetry.costs` —, portée par l'orchestrateur : ce n'est
    pas l'agent de la tâche qui a dépensé, c'est Maestro qui s'est éprouvé. Le
    projet suit, pour que le grand livre filtré par projet la compte encore.
    """

    def consigner(etape: str, nom: str, usage: StepUsage) -> None:
        journal.consigne(
            etape=etape,
            nom=nom,
            agent=ACTEUR_ORCHESTRATEUR,
            role=ROLE_ORCHESTRATEUR,
            statut=STATUT_TERMINEE,
            entree="",
            sortie=usage.short_summary(),
            usage=usage,
            projet_id=projet_id,
        )

    return consigner


def _resume_releve(usage: StepUsage) -> str:
    """Ce qu'un relevé d'usage (#835) **dit** — la ligne que le fil d'activité rend.

    Une phrase courte et sans unité inventée : les tokens consommés, les tours
    joués, et le coût s'il est déjà tarifé. « rien consommé encore » pour une
    mesure vide, plutôt qu'un « 0 token » qui se lirait comme un compteur en
    panne.

    Le **contexte atteint** passe devant quand il est mesuré (#1398), et le total
    dit sa part relue en cache : « 1 845 438 tokens » seul se lisait comme une
    tâche gloutonne, quand il additionne le contexte de chacun de ses tours.
    """
    if not usage.calls and not usage.total_tokens and not usage.turns:
        return "rien consommé encore"
    morceaux = [] if usage.max_context is None else [f"contexte {usage.max_context} tokens"]
    morceaux.append(
        f"{usage.total_tokens} tokens traités dont {usage.cache_read_tokens} relus en cache"
        if usage.cache_read_tokens
        else f"{usage.total_tokens} tokens"
    )
    if usage.turns:
        morceaux.append(f"{usage.turns} tour(s)")
    if usage.cost_usd is not None:
        morceaux.append(f"{usage.cost_usd:.4f} $ engagés")
    else:
        morceaux.append("coût pas encore tarifé")
    return " · ".join(morceaux)


class _ReleveUsage:
    """L'observateur du collecteur d'une exécution (#835) : relève à débit borné.

    Rappelé par le collecteur à chaque mesure (`collect_usage(on_measure=…)`), il
    relève le cumul au journal **au plus une fois par fenêtre** — celle des salves
    d'activité, `PERIODE_RELEVE_S` — et la première fois sans attendre. Sauter un
    relevé ne perd rien (le suivant porte le cumul, l'étape finale solde tout) ;
    en émettre un par appel d'API doublerait le trafic d'une tâche bavarde pour
    des chiffres que personne ne lit à cette cadence.

    `agent` est posé par `execute` **après** le routage : aucune mesure ne peut
    arriver avant (le fournisseur n'a pas encore été appelé), et un relevé sans
    agent n'aurait personne à nommer — il est donc tu, par sûreté et non par
    règle. `horloge` est injectable pour les tests, comme celle du régulateur.
    """

    def __init__(
        self,
        executeur: LocalExecutor,
        task: Task,
        journal: RunJournal,
        *,
        horloge: Callable[[], float] = monotonic,
        periode_s: float = PERIODE_RELEVE_S,
    ) -> None:
        self._executeur = executeur
        self._task = task
        self._journal = journal
        self._horloge = horloge
        self._periode_s = max(0.0, periode_s)
        self._dernier: float | None = None
        self.agent: Agent | None = None

    def mesure(self, cumul: StepUsage) -> None:
        """Le rappel du collecteur : relève `cumul` si la fenêtre le permet."""
        if self.agent is None:
            return
        maintenant = self._horloge()
        if self._dernier is not None and maintenant - self._dernier < self._periode_s:
            return
        self._dernier = maintenant
        self._executeur._releve_usage(self._task, self.agent, self._journal, cumul)


def _avec_stderr_cli(cause: str, stderr_cli: str | None) -> str:
    """Colle à `cause` ce que le CLI du fournisseur a écrit sur stderr (#346).

    `stderr_cli` vaut `None` quand personne n'a écouté — un fournisseur sans CLI,
    ou un échec qui ne vient pas d'un sous-processus : la cause repart alors telle
    quelle, sans ligne inutile. Quand il vaut quelque chose, c'est **soit** les
    dernières lignes du CLI, **soit** la mention explicite qu'il n'en a produit
    aucune : « pas de stderr » et « stderr jamais capturé » se ressemblaient à la
    lecture, et un seul des deux se répare.
    """
    return f"{cause}\n{stderr_cli}" if stderr_cli else cause


def _avec_recette(cause: str, recette: Recette | None) -> str:
    """Colle à `cause` les dernières preuves d'une vérification qui ne tenait pas (#1177).

    Une tâche arrêtée **au milieu d'une correction** — budget du run atteint,
    time-out, aléa persistant — ne finit pas sur sa seule cause d'arrêt : ce qui
    avait été constaté avant est la moitié de l'explication, et la seule qui dise
    que le livrable ne tenait pas. Muet sans recette, ou quand la dernière
    vérification tenait (ou n'a pas eu lieu) : la cause repart telle quelle.
    """
    if recette is None or not recette.en_defaut:
        return cause
    return f"{cause}\n{recette.motif('la tâche a été arrêtée avant de tenir')}"


def _compte_rendu_du_run(resultats: Sequence[TaskResult]) -> str:
    """Ce que la recette du run lit en guise de compte-rendu : les tâches et leur issue (#1530).

    Écrit par Maestro, et il le dit : ce n'est pas une preuve — la recette tranche
    sur ce qu'elle exécute et lit dans le livrable, jamais sur ce qu'un compte-rendu
    affirme (le prompt du vérificateur le dit d'un agent, et c'est vrai du run).
    """
    issues = {STATUT_TERMINEE: "terminée", STATUT_BLOQUEE: "bloquée"}
    a_reporter = "rendue en texte par accord, à reporter dans le projet (rien n'y est écrit)"
    lignes = [
        "Compte-rendu de Maestro — ce n'est pas une preuve : les tâches du run, et leur "
        "issue. Les fichiers ci-dessous sont ceux qu'elles ont produits ; le livrable "
        "intégré est l'espace de travail, où toutes ont été réunies."
    ]
    for resultat in resultats:
        issue = issues.get(resultat.statut, "en échec")
        if resultat.ok and resultat.text_to_report:
            issue = a_reporter
        ligne = f"- {resultat.task_id} — {resultat.titre} : {issue}"
        if not resultat.ok and resultat.erreur:
            ligne += f" ({resultat.erreur.strip().splitlines()[0][:200]})"
        lignes.append(ligne)
    return "\n".join(lignes)


def _agreed_texts_du_run(resultats: Sequence[TaskResult]) -> tuple[tuple[str, str], ...]:
    """The texts of the tasks that stayed a text by agreement, `(title, text)` (#1764).

    The integrated deliverable does not hold them: the run's acceptance reads them apart,
    judges their substance on the text, and names them as still to be reported.
    """
    return tuple(
        (resultat.titre or resultat.task_id, resultat.sortie)
        for resultat in resultats
        if resultat.ok and resultat.text_to_report
    )


def _verdict_of_text_to_report(result: TaskResult, recette: Recette | None) -> dict[str, Any]:
    """The verdict a text to report carries on the task's issue — nothing otherwise (#1764)."""
    if not (result.ok and result.text_to_report) or recette is None or recette.dernier is None:
        return {}
    return {"verification": recette.dernier.to_dict()}


def _fichiers_du_run(resultats: Sequence[TaskResult]) -> tuple[ProducedFile, ...]:
    """Les fichiers que les tâches abouties ont produits, la dernière version de chacun (#1530).

    Dans l'ordre du plan : une tâche aval qui reprend un fichier en donne la version
    que le livrable intégré porte. Le vérificateur les lit bornés (`_bloc_livraison`).
    """
    par_chemin: dict[str, ProducedFile] = {}
    for resultat in resultats:
        if resultat.ok:
            for fichier in resultat.fichiers:
                par_chemin.pop(fichier.chemin, None)
                par_chemin[fichier.chemin] = fichier
    return tuple(par_chemin.values())


def _livree_non_verifiee(
    task: Task, agent: Agent, score: int, exc: LivraisonNonVerifiee
) -> TaskResult:
    """Le résultat d'une livraison faite que le vérificateur n'a pas pu juger (#1388).

    Un échec — rien n'est vérifié, et ce n'est jamais un vert (docs/45) —, mais
    pas celui de `_echec`, qui **vide** la sortie : c'est ce vidage qui jetait le
    travail réussi de `socle-nextjs` sur le run `da0a8ae6f1b2`. La livraison y
    reste entière, `verification_en_panne` le dit, et la cause est celle de la
    panne, stderr du CLI compris (#346) quand il y en a un.
    """
    cause = exc.panne.cause if exc.panne is not None else exc
    return TaskResult(
        task_id=task.id,
        titre=task.title,
        agent=agent.nom,
        role=agent.role,
        competences_requises=task.required_competencies,
        score=score,
        statut=STATUT_ECHEC,
        sortie=exc.sortie.strip(),
        erreur=_avec_stderr_cli(exc.motif, stderr_de(cause)),
        fichiers=exc.fichiers,
        verification_en_panne=True,
    )


def _echec(
    task: Task,
    *,
    agent: str,
    role: str,
    score: int,
    erreur: str,
    rattrapable: bool = True,
    prerequis: PrerequisManquant | None = None,
    au_plafond: bool = False,
) -> TaskResult:
    """Construit un `TaskResult` en échec pour `task` (sortie vide, cause consignée).

    `rattrapable=False` pour un échec qui est une décision — refus humain, budget
    dépensé (#1178, `TaskResult.rattrapable`). `prerequis` pour un échec dont la
    cause est un prérequis manquant constaté (#1181, `TaskResult.prerequis`).
    `au_plafond=True` quand c'est le plafond de dépense qui l'arrête (#1182,
    `TaskResult.au_plafond`).
    """
    return TaskResult(
        task_id=task.id,
        titre=task.title,
        agent=agent,
        role=role,
        competences_requises=task.required_competencies,
        score=score,
        statut=STATUT_ECHEC,
        sortie="",
        erreur=erreur,
        rattrapable=rattrapable,
        prerequis=prerequis,
        au_plafond=au_plafond,
    )


def _build_task_description(
    task: Task, dependances: Sequence[TaskResult], brief: Brief | None = None
) -> str:
    """Décrit la tâche et les livrables de ses dépendances (le « tableau noir »).

    Les résultats des dépendances forment le tableau noir : l'agent voit ce que les
    tâches prérequises ont produit, pour enchaîner de façon cohérente. C'est la
    matière commune aux deux chemins d'exécution — runtime outillé et appel texte.

    L'**ossature de la checklist** (#489) y figure quand le plan en déclare une,
    et c'est ce qui rend la moitié « complétée par l'agent » de l'arbitrage
    possible : sans elle sous les yeux, l'agent ouvre sa liste de travail sur ce
    qu'il imagine, et ce que l'orchestrateur avait annoncé disparaît de l'écran
    au premier relevé. Elle est donnée comme une **proposition** et non comme une
    consigne — un agent qui découvre en travaillant a raison contre un plan écrit
    à l'aveugle, et c'est précisément pourquoi son relevé la supplante
    (`maestro.detail_tache.SuiviChecklist`).

    Le **brief approuvé du run** (#1402) y suit la tâche quand le run en a un : son
    objectif, ce qui en est exclu, ses contraintes et ses critères d'acceptation
    (`Brief.frame`). Un agent ne voyait que sa tâche — et celui d'une tâche de
    vérification « reconstituait » les critères du run faute de les avoir (p4, run
    `ad4d2ce8c3bf`). Il vient **après** la description et non avant : la première
    ligne reste le titre de la tâche, et c'est elle, le contrat sur lequel la
    livraison sera vérifiée ; le brief en dit le cadre. Sans brief (un run `sans`),
    le message est celui d'avant, à la ligne près.
    """
    lignes = [
        f"Tâche : {task.title}",
        "",
        "Description :",
        task.description,
    ]
    if task.steps:
        lignes += [
            "",
            "Étapes prévues au plan (proposition — ta liste de travail fait foi, "
            "reprends-les, corrige-les ou remplace-les selon ce que la tâche exige) :",
        ]
        lignes += [f"- {etape}" for etape in task.steps]
    if brief is not None:
        lignes += [
            "",
            "Brief approuvé du run — le cadre que la personne a validé pour tout le "
            "run, dont ta tâche est une part. Ta tâche reste celle décrite plus haut, "
            "et c'est sur ses critères que ta livraison sera vérifiée ; ce qui est "
            "hors périmètre l'est aussi pour toi :",
            "",
            brief.frame(),
        ]
    if dependances:
        lignes += ["", "Résultats des tâches dont celle-ci dépend :"]
        for dep in dependances:
            livrable = dep.sortie or "(aucune sortie — tâche en échec)"
            lignes += ["", f"— [{dep.titre}] (agent {dep.role}) :", livrable]
    return "\n".join(lignes)


def _build_task_prompt(description: str, format_sortie: str) -> str:
    """Compose le message d'un livrable *texte* : la description + le format attendu.

    Le chemin outillé n'en a pas besoin : le runtime encadre lui-même la description
    avec les consignes de son rôle (cf. `maestro.agents.runtime._build_prompt`).
    """
    lignes = [
        description,
        "",
        f"Format de sortie attendu : {format_sortie}",
        "",
        "Produis maintenant le livrable demandé.",
    ]
    return "\n".join(lignes)


def _ecoule_ms(debut: float) -> int:
    """Millisecondes écoulées depuis `debut` (un repère `perf_counter`)."""
    return int((perf_counter() - debut) * 1000)
