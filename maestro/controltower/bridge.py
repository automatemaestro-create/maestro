"""Pont télémétrie → événements : le journal (#8) alimente la Control Tower (#46).

Les événements temps réel sont **sourcés depuis la télémétrie** : chaque ligne
du journal d'exécution (`RunJournal`, une ligne JSON par étape sur le logger
`maestro.trace`) devient un ou zéro événement du bus. Le pont se pose en
`logging.Handler` (`JournalEventHandler`) : aucun changement du moteur ni du
journal — là où le worker ou l'orchestrateur consigne déjà, la Control Tower
écoute.

Trois pièces :

- `evenements_depuis_step(record)` : la conversion pure d'une ligne de journal
  (forme `StepRecord.to_dict`) en événements — testable sans logger ni Redis ;
- `JournalEventHandler` + `publieur_redis` : le branchement production — le
  handler publie chaque événement via un callable synchrone, typiquement le
  `PUBLISH` Redis (le côté API consomme le canal via `RedisEventBus`). Depuis
  #699 ce même geste **consigne** l'événement au journal durable : un producteur
  qui vit hors de l'API ne peut pas dépendre d'un consommateur vivant pour que
  son histoire survive ;
- `solder_le_run(...)` (#446) : le seul événement qu'un hôte publie **de
  lui-même**, sans passer par le journal — son **issue**. Le journal ne parle que
  de tâches ; le cycle de vie du run, lui, n'a longtemps eu qu'un écrivain, le
  service de pilotage de l'API. Un hôte qui vit ailleurs (process détaché #443,
  `maestro-run --publier`) doit pouvoir dire comment il finit, faute de quoi son
  run reste `en_cours` puis vieillit en `orphelin` alors qu'il s'est très bien
  passé.

Le journal amont expurge déjà les secrets (`redact_secrets`) : ce qui part sur
le bus est ce qui partait déjà dans les logs.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from maestro.appartenance import projet_id_valide
from maestro.controltower.events import (
    ACTEUR_RUN,
    CANAL_EVENEMENTS,
    EVENEMENT_AGENT_ACTIVITE,
    EVENEMENT_EXECUTION_STATUT,
    EVENEMENT_MESSAGE_INTER_AGENTS,
    EVENEMENT_RUN_PLAN,
    EVENEMENT_TACHE_BLOCAGE,
    EVENEMENT_TACHE_DECISION,
    EVENEMENT_TACHE_DETAIL,
    EVENEMENT_TACHE_REFERENCE,
    EVENEMENT_TACHE_STATUT,
    EVENEMENT_TACHE_USAGE,
    REDIS_URL_DEFAUT,
    ROLE_RUN,
    Event,
    brief_depuis,
)
from maestro.controltower.persistence import CLE_JOURNAL_EVENEMENTS
from maestro.detail_tache import SUFFIXE_ETAPE_DETAIL, etapes_depuis, liens_depuis
from maestro.espace import nom_redis
from maestro.plan_run import NoeudPlan, noeuds_depuis
from maestro.references import SUFFIXE_ETAPE_TICKET, ReferenceTicket
from maestro.telemetry import (
    LOGGER_NAME,
    STEP_ACCEPTANCE,
    STEP_PROBE,
    STEP_VERSIONS,
    redact_secrets,
)
from maestro.telemetry.journal import SUFFIXE_ETAPE_USAGE
from maestro.telemetry.usage import StepUsage

_LOGGER = logging.getLogger("maestro.controltower")

#: Étape du journal qui n'est pas une tâche : la planification de l'orchestrateur.
_ETAPE_PLANIFICATION = "planification"

#: Étape du journal qui n'est pas une tâche : la reprise d'un run interrompu
#: (#96 — cf. `maestro.telemetry.costs.STEP_RESUME`).
_ETAPE_REPRISE = "reprise"

#: Étape du journal qui n'est pas une tâche : le brief structuré rédigé avant
#: décomposition (#318 — cf. `maestro.telemetry.costs.STEP_BRIEF`). Même raison
#: d'être déclarée ici que là-bas : sans elle, la règle par défaut (« toute autre
#: étape est l'issue d'une tâche ») ferait apparaître une carte de tâche fantôme
#: nommée « brief » sur le Kanban, alors que l'étape porte sur le run entier.
_ETAPE_BRIEF = "brief"

#: Étape du journal qui n'est pas une tâche : la **confrontation de l'équipe au
#: plan** (#1227 — cf. `maestro.telemetry.costs.STEP_TEAM`). Trois lignes au
#: plus par run, et elles portent sur le plan entier : le rôle qui manque, ce que
#: la proposition de renfort a donné, et combien de tâches chaque rôle prendra de
#: front (#1299). Même raison d'être déclarée ici que
#: `brief` : sans elle, la règle par défaut ferait une carte de tâche fantôme
#: nommée « equipe » sur le Kanban.
_ETAPE_EQUIPE = "equipe"

#: Étape du journal qui n'est pas une tâche : la **cadence** du run (#1298 — cf.
#: `maestro.telemetry.costs.STEP_CADENCE`) — pourquoi ses tâches passent une à
#: une, et ce qu'est devenue la proposition de versionner le projet. Même raison
#: d'être déclarée ici que `equipe` : sans elle, une carte fantôme « cadence ».
#: Elle porte en plus son fait structuré (`cadence`), que l'activité transporte
#: jusqu'à la projection — comme l'étape `brief` porte le brief rédigé.
_ETAPE_CADENCE = "cadence"

#: Étape du journal qui n'est pas une tâche : la **décision au plafond de
#: dépense** (#1182 — cf. `maestro.telemetry.costs.STEP_SPENDING_CAP`). Deux lignes par
#: franchissement — la question, puis ce qui a été décidé —, sur le run entier.
#: Même raison d'être déclarée ici qu'`equipe` : sans elle, une carte de tâche
#: fantôme nommée « plafond » naîtrait au Kanban.
_ETAPE_PLAFOND = "plafond"

#: Étapes rattachées au **run**, pas à une tâche : elles deviennent des activités
#: d'agent sans `tache_id` (l'orchestrateur cadre, planifie puis confronte
#: l'équipe au plan et dit la cadence du run, le moteur reprend, le run attend sa
#: décision au plafond, Maestro éprouve son point de contrôle — la **sonde**,
#: #1398, **importée** comme le suffixe des relevés et pour la même raison : mal
#: reconnue, elle ne serait pas perdue mais comptée dans une tâche fantôme —, et
#: Maestro recette le livrable intégré contre le brief — la **recette**, #1530,
#: importée pour la même raison, et qui porte son verdict structuré comme une
#: vérification de tâche porte le sien —, et le run dit sur quoi tourne son
#: fournisseur — les **versions**, #1312, importées pour la même raison).
_ETAPES_RUN = (
    _ETAPE_PLANIFICATION,
    _ETAPE_BRIEF,
    _ETAPE_REPRISE,
    _ETAPE_EQUIPE,
    _ETAPE_CADENCE,
    _ETAPE_PLAFOND,
    STEP_PROBE,
    STEP_ACCEPTANCE,
    STEP_VERSIONS,
)

#: Suffixe des étapes de validation humaine (cf. `LocalExecutor._valide_si_sensible`).
_SUFFIXE_VALIDATION = ":validation"

#: Suffixe des étapes de relance automatique (#91 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_RELANCE`).
_SUFFIXE_RELANCE = ":relance"

#: Suffixe des étapes de début d'exécution (#98 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_DEBUT`).
_SUFFIXE_DEBUT = ":debut"

#: Suffixe des étapes de refus d'outil (#110 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_REFUS`).
_SUFFIXE_REFUS = ":refus-outil"

#: Suffixe des étapes d'activité (#479 — cf. `maestro.engine.executor`,
#: `SUFFIXE_ETAPE_ACTIVITE`) : ce que l'agent fait **pendant** sa tâche, publié à
#: débit borné par le fournisseur. Rangé avec `:validation`, `:relance` et
#: `:refus-outil` — même nature (une activité d'agent rattachée à sa tâche, qui
#: ne la fait pas changer de colonne) et donc même traitement.
_SUFFIXE_ACTIVITE = ":activite"

#: Suffixe des étapes de fusion dans le projet (#705 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_FUSION`) : ce qui est arrivé au
#: projet de l'utilisateur quand la tâche s'est soldée. Rangé avec `:relance` et
#: `:refus-outil` — même nature (un fait rattaché à la tâche, qui ne la fait pas
#: changer de colonne) et donc même traitement : le sort du projet n'est pas le
#: verdict de la tâche.
_SUFFIXE_FUSION = ":fusion"

#: Suffixe des étapes qui disent ce que la **session d'un agent a laissé derrière
#: elle** à sa clôture (#1279 — cf. `maestro.engine.executor`,
#: `SUFFIXE_ETAPE_PROCESSUS`) : les processus arrêtés, ceux qui ont résisté, ou une
#: session non confinée. Rangé avec `:fusion` — même nature (un fait rattaché à la
#: tâche au moment où elle se solde, qui ne la fait pas changer de colonne) et donc
#: même traitement. Recopié plutôt qu'importé, comme les autres suffixes du moteur.
_SUFFIXE_PROCESSUS = ":processus"

#: Suffixe des étapes de **question posée par l'agent** (#1023 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_QUESTION`). Recopié plutôt
#: qu'importé, comme les autres suffixes du moteur : ce pont est la couche basse
#: de la Control Tower et n'importe pas le moteur.
#:
#: Rangé avec `:validation`, et c'est le même partage qu'en #48 : la **narration**
#: de l'échange va au journal et devient une activité d'agent (la tâche ne change
#: pas de colonne — l'agent demande, puis reprend), tandis que le **mécanisme** —
#: la question en vol, la réponse qu'on y écrit — vit sur son propre couple
#: d'événements (`question.demande`/`question.reponse`), qui est ce que la frise
#: montre et ce que l'API sert.
_SUFFIXE_QUESTION = ":question"

#: Suffixe des étapes de **vérification d'une livraison** (#1177 — cf.
#: `maestro.engine.verification`, `SUFFIXE_ETAPE_VERIFICATION`). Recopié plutôt
#: qu'importé, comme les autres suffixes du moteur.
#:
#: Rangé avec `:fusion` et `:processus` : un fait rattaché à la tâche, qui ne la
#: fait pas changer de colonne — c'est son issue, consignée ensuite, qui dit si
#: elle tient. Son verdict structuré voyage sur l'événement (`verification`), et
#: la projection en garde le dernier sur la tâche, pour son panneau de détail.
_SUFFIXE_VERIFICATION = ":verification"

#: Suffixe des étapes du **rattrapage** d'une tâche en échec (#1178 — cf.
#: `maestro.engine.rattrapage`, `SUFFIXE_ETAPE_RATTRAPAGE`). Recopié comme les
#: autres suffixes du moteur. Rangé avec `:relance` et pour la même raison : le
#: Chef de projet juge l'échec et dit la suite — un fait rattaché à la tâche, qui
#: ne la fait changer d'aucune colonne. Sans cette entrée, la règle par défaut en
#: ferait l'issue d'une tâche nommée `<tache>:rattrapage`, une carte fantôme.
_SUFFIXE_RATTRAPAGE = ":rattrapage"

#: Suffixe de la ligne d'une tâche **mise de côté au plafond de dépense** (#1182 —
#: cf. `maestro.engine.plafond.SUFFIXE_ETAPE_PLAFOND`). Recopié comme les autres
#: suffixes du moteur. Rangé avec `:relance` : un fait rattaché à la tâche, qui ne
#: la fait changer d'aucune colonne — elle reste « en cours », et reprendra. Sa
#: mesure est **gardée** : c'est la dépense de la tentative interrompue, qui
#: n'entre au grand livre que par cette ligne.
_SUFFIXE_PLAFOND = ":plafond"

#: Suffixe des étapes de messagerie inter-agents (#44 — cf.
#: `maestro.messaging.mailbox.record_message`, `MESSAGE_STEP_SUFFIX`).
_SUFFIXE_MESSAGE = ":message"

#: Suffixe des étapes qui posent un ticket externe sur une tâche (#187 — cf.
#: `maestro.references.consigne_ticket`).
_SUFFIXE_REFERENCE = SUFFIXE_ETAPE_TICKET

#: Suffixe des étapes qui posent le détail d'une tâche (#246 — cf.
#: `maestro.detail_tache.consigne_detail`).
_SUFFIXE_DETAIL = SUFFIXE_ETAPE_DETAIL

#: Suffixe des étapes de **blocage déclaré par l'agent** (#719 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_BLOCAGE`). Recopié plutôt
#: qu'importé, comme `:activite`, `:relance`, `:debut` et `:refus-outil` : ce
#: pont est la couche basse de la Control Tower et n'importe pas le moteur.
_SUFFIXE_BLOCAGE = ":blocage"

#: Suffixe des étapes de **rôle manquant** (#1041 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_MANQUE`). Recopié comme les autres
#: suffixes du moteur, pour la même raison.
#:
#: Il rejoint `tache.blocage` plutôt que d'ouvrir un type : le fait est le même —
#: *ça ne peut pas avancer, et il faut quelqu'un* —, et les trois lecteurs de ce
#: type en font déjà ce qu'il faut (la frise le montre, la projection rafraîchit
#: la dernière activité sans déplacer de carte, le grand livre l'ignore). Ce qui
#: les sépare est le `statut`, qui voyage tel quel : `blocage_signale` pour un
#: agent qui bute en travaillant, `role_manquant` pour une tâche que personne ne
#: sait prendre. Sans cette entrée, la règle par défaut en ferait l'issue d'une
#: tâche nommée `<tache>:manque` — une carte fantôme au Kanban (#924).
_SUFFIXE_MANQUE = ":manque"

#: Suffixe des étapes de **décision tranchée seul** (#1024 — cf.
#: `maestro.engine.executor`, `SUFFIXE_ETAPE_DECISION`). Recopié plutôt
#: qu'importé, comme `:blocage`, `:activite`, `:relance`, `:debut` et
#: `:refus-outil` : ce pont est la couche basse de la Control Tower et n'importe
#: pas le moteur.
_SUFFIXE_DECISION = ":decision"

#: Suffixe des **relevés d'usage** d'une tâche en cours (#835). **Importé** et non
#: recopié, à la différence des suffixes du moteur ci-dessus : il vit avec le
#: format de ligne (`maestro.telemetry.journal`), que ce pont lit déjà, et un
#: relevé mal reconnu ne serait pas une ligne perdue mais une ligne **comptée
#: double** — la règle par défaut (« toute autre étape est l'issue d'une
#: tâche ») en ferait un `tache.statut` porteur d'usage, donc une entrée du
#: grand livre.
_SUFFIXE_USAGE = SUFFIXE_ETAPE_USAGE

#: Les suffixes d'étape qui font une **activité d'agent** rattachée à sa tâche :
#: un fait consigné sur elle, qui ne la fait pas changer de colonne. Déclarés
#: **une fois** et non deux (#924) : ils servent à la fois à reconnaître l'étape
#: et à retirer le suffixe de son `tache_id`, et tenir deux listes d'accord est
#: précisément ce qui a échoué — `:fusion` (#705) avait rejoint la première et
#: pas la seconde, si bien qu'une étape `<tache>:fusion` rendait
#: `coquille-ui:fusion` pour identifiant de tâche. Un identifiant qui n'est la
#: tâche de personne se compte comme une tâche de plus partout où le flux en
#: compte, et l'écran Coûts annonçait 8 tâches pour un run qui en avait 4 (retex
#: du 2026-09-11, C8).
_SUFFIXES_ACTIVITE = (
    _SUFFIXE_VALIDATION,
    _SUFFIXE_RELANCE,
    _SUFFIXE_REFUS,
    _SUFFIXE_ACTIVITE,
    _SUFFIXE_FUSION,
    _SUFFIXE_PROCESSUS,
    _SUFFIXE_QUESTION,
    _SUFFIXE_VERIFICATION,
    _SUFFIXE_RATTRAPAGE,
    _SUFFIXE_PLAFOND,
)


def _sans_suffixe_dactivite(etape: str) -> str:
    """L'identifiant de tâche d'une étape d'activité — son suffixe retiré.

    Un seul suffixe est retiré, celui qui termine l'étape : les enchaîner
    (`removesuffix(...).removesuffix(...)`) n'apportait rien et laissait croire
    qu'une étape pouvait en porter deux. Une étape qui n'en porte aucun revient
    telle quelle — c'est le cas des étapes du run, que l'appelant écarte avant.
    """
    for suffixe in _SUFFIXES_ACTIVITE:
        if etape.endswith(suffixe):
            return etape.removesuffix(suffixe)
    return etape


def evenements_depuis_step(record: Mapping[str, Any]) -> tuple[Event, ...]:  # noqa: C901
    """Convertit une ligne de journal (`StepRecord.to_dict`) en événements du bus.

    - les étapes `<tache>:message` (#44) deviennent des **messages
      inter-agents** (entité AGENT_MESSAGE — handoff, notification…) ;
    - les étapes `planification`, `brief` (#318) et `reprise` (#96) et les étapes
      `<tache>:validation`, `<tache>:relance` (#91), `<tache>:refus-outil`
      (#110), `<tache>:activite` (#479), `<tache>:fusion` (#705),
      `<tache>:processus` (#1279), `<tache>:question` (#1023) et
      `<tache>:verification` (#1177) deviennent des **activités d'agent**
      (l'orchestrateur cadre puis planifie, le moteur reprend un run
      interrompu, un humain tranche, le moteur relance, la politique de
      permissions refuse un outil, l'agent travaille, le travail soldé rejoint
      le projet, ce que la session laissait tourner est arrêté, l'agent a posé
      une question et sait ce qu'il en est sorti, une livraison a été vérifiée
      en l'exécutant — la raison voyage dans `detail`, et le verdict d'une
      vérification, contrôle par contrôle, dans `verification`) ;
      `planification`, `brief` et `reprise` portent sur le run entier, donc sans
      `tache_id` ;
    - les étapes `<tache>:debut` (#98) deviennent le **début** de leur tâche :
      événement `tache.statut` au statut `en_cours` (agent, heure de début),
      sans usage ni coût — rien n'entre au grand livre avant l'issue ;
    - les étapes `<tache>:reference` (#187) deviennent un `tache.reference` :
      elles ne portent que le **ticket externe** dont relève la tâche, sans rien
      changer d'autre — c'est ainsi qu'un agent la rattache en cours de route ;
    - les étapes `<tache>:detail` (#246) deviennent un `tache.detail` : elles ne
      portent que la **description**, les **étapes** et les **liens utiles** de
      la tâche, sans rien changer d'autre — c'est ainsi qu'un agent la renseigne
      en cours de route sans la faire changer de colonne ;
    - les étapes `<tache>:blocage` (#719) deviennent un `tache.blocage` : elles
      ne portent que **la raison pour laquelle l'agent dit qu'il bute**, sans
      rien changer d'autre. Même forme que les deux précédentes et pour la même
      raison — un agent qui bute n'est pas une tâche bloquée (la cascade de #43
      appartient au moteur, docs/31 §3.4) ;
    - les étapes `<tache>:manque` (#1041) deviennent elles aussi un
      `tache.blocage` : elles ne portent que **le rôle qui manquerait à l'équipe
      du projet** pour prendre la tâche. Même type, statut différent
      (`role_manquant`) — le fait est le même (ça n'avance pas, il faut
      quelqu'un), mais ici personne n'a commencé : c'est le routage qui constate,
      et recruter se fait hors du run (docs/37 §3.5) ;
    - les étapes `<tache>:decision` (#1024) deviennent un `tache.decision` :
      elles portent **ce que l'agent a tranché seul** (`detail`) et **pourquoi**
      (`description`), sans rien changer d'autre. Même forme que la précédente,
      et le même sens : l'agent a décidé *dans* sa tâche, pas *du sort* de sa
      tâche ;
    - les relevés `<tache>:usage` (#835) deviennent un `tache.usage` : ce que la
      tâche **en cours** a consommé jusqu'ici, mesure d'usage **conservée** —
      c'est tout leur objet — mais sous un type que les lecteurs comptables du
      flux ne comptent pas, parce qu'elle est un cumul et non une part ;
    - toute autre étape est l'issue d'une **tâche** : événement `tache.statut`
      portant statut, agent, rôle et coût rapporté (#8), son erreur en `detail`
      et, depuis #1263, ce qu'elle a **rendu** en `resultat`.

    L'étape `planification` est la seule à produire **deux** événements (#490) :
    son `agent.activite`, inchangé, et — quand elle porte un plan — un
    `run.plan` qui transporte le **graphe** décidé (nœuds, arêtes, ossatures de
    checklist). Deux faits distincts sur une même ligne : ce que le cadrage a
    coûté, et ce qu'il a décidé. Sans plan (ligne d'échec, journal antérieur à ce
    lot, producteur minimaliste), l'étape rend exactement l'événement d'avant.

    Chaque événement embarque la **référence externe** de son étape quand le
    journal en porte une (#187) : c'est le seul chemin par lequel le ticket d'un
    run atteint la Control Tower — le moteur ne fait que la transporter. Il en va
    de même du **projet** auquel le travail appartient (`projet_id`, #222) : posé
    au lancement du run, hérité par chaque tâche, il remonte aux vues par ces
    seules lignes de journal.

    Chaque événement embarque la **mesure d'usage** de son étape (tokens,
    coût, durée — forme `StepUsage`) quand le journal en porte une : c'est la
    matière de la comptabilité par tâche côté Control Tower (#57), annexes
    comprises (validation, message — usage nul aujourd'hui, compté s'il vient).

    Une ligne illisible (pas un objet JSON de journal) ne produit **aucun**
    événement plutôt qu'un événement faux — le flux temps réel est un miroir,
    pas une source de vérité.
    """
    etape = record.get("etape")
    if not isinstance(etape, str) or not etape:
        return ()
    usage = record.get("usage")
    mesure = StepUsage.from_dict(usage) if isinstance(usage, Mapping) else None
    cout_brut = usage.get("cout_usd") if isinstance(usage, Mapping) else None
    est_message = etape.endswith(_SUFFIXE_MESSAGE)
    est_debut = etape.endswith(_SUFFIXE_DEBUT)
    est_reference = etape.endswith(_SUFFIXE_REFERENCE)
    est_detail = etape.endswith(_SUFFIXE_DETAIL)
    est_blocage = etape.endswith(_SUFFIXE_BLOCAGE)
    est_manque = etape.endswith(_SUFFIXE_MANQUE)
    est_decision = etape.endswith(_SUFFIXE_DECISION)
    est_usage = etape.endswith(_SUFFIXE_USAGE)
    est_activite = etape in _ETAPES_RUN or etape.endswith(_SUFFIXES_ACTIVITE)
    # Ce que la tâche a rendu (#1263) : seule son **issue** en porte, les autres
    # étapes n'ont rien rendu — leur `sortie` est déjà leur `detail`.
    resultat = ""
    if est_reference:
        type_evenement = EVENEMENT_TACHE_REFERENCE
        tache_id = etape.removesuffix(_SUFFIXE_REFERENCE)
        detail = str(record.get("sortie") or "")
        # Poser une référence ne coûte rien : rien à faire entrer au grand livre.
        mesure = None
        cout_brut = None
    elif est_detail:
        type_evenement = EVENEMENT_TACHE_DETAIL
        tache_id = etape.removesuffix(_SUFFIXE_DETAIL)
        detail = str(record.get("sortie") or "")
        # Idem : renseigner une tâche ne dépense rien.
        mesure = None
        cout_brut = None
    elif est_blocage:
        type_evenement = EVENEMENT_TACHE_BLOCAGE
        tache_id = etape.removesuffix(_SUFFIXE_BLOCAGE)
        detail = str(record.get("sortie") or "")
        # Idem : déclarer qu'on bute ne dépense rien. C'est le troisième critère
        # de #719 — la déclaration est gratuite au grand livre, faute de quoi
        # dire qu'on est bloqué coûterait, et un agent aurait une raison de se
        # taire.
        mesure = None
        cout_brut = None
    elif est_manque:
        type_evenement = EVENEMENT_TACHE_BLOCAGE
        tache_id = etape.removesuffix(_SUFFIXE_MANQUE)
        detail = str(record.get("sortie") or "")
        # Idem : constater qu'aucun rôle ne sait prendre la tâche ne dépense
        # rien — le routage a échoué avant tout appel modèle (#1041).
        mesure = None
        cout_brut = None
    elif est_decision:
        type_evenement = EVENEMENT_TACHE_DECISION
        tache_id = etape.removesuffix(_SUFFIXE_DECISION)
        detail = str(record.get("sortie") or "")
        # Idem : rendre compte de ce qu'on a tranché seul ne dépense rien, et
        # c'est la même raison qu'en #719 — le jour où consigner coûterait, se
        # taire deviendrait la stratégie payante, et l'autonomie cesserait
        # d'être vérifiable après coup (#1019). Le **motif** de la décision
        # voyage dans `description`, que l'événement porte déjà pour tous les
        # types (cf. `_consigne_decision_autonome`).
        mesure = None
        cout_brut = None
    elif est_usage:
        type_evenement = EVENEMENT_TACHE_USAGE
        tache_id = etape.removesuffix(_SUFFIXE_USAGE)
        detail = str(record.get("sortie") or "")
        # La mesure est **gardée**, et c'est tout l'objet du relevé (#835) : la
        # projection y lit le coût partiel de la tâche. Elle n'entre au grand
        # livre par aucun chemin — le type est hors des lecteurs comptables.
    elif est_message:
        type_evenement = EVENEMENT_MESSAGE_INTER_AGENTS
        tache_id = etape.removesuffix(_SUFFIXE_MESSAGE)
        detail = str(record.get("sortie") or "")
    elif est_debut:
        type_evenement = EVENEMENT_TACHE_STATUT
        tache_id = etape.removesuffix(_SUFFIXE_DEBUT)
        detail = str(record.get("sortie") or "")
        # Le début ne porte aucune dépense : la mesure viendra avec l'issue de
        # la tâche — rien n'entre au grand livre (ni ne s'affiche) avant.
        mesure = None
        cout_brut = None
    elif est_activite:
        type_evenement = EVENEMENT_AGENT_ACTIVITE
        # Le suffixe se retire pour **chacun** de ceux qui ouvrent cette branche,
        # par la liste qui l'a ouverte — recopier ici les quatre premiers est ce
        # qui a laissé `:fusion` derrière (#924, `_SUFFIXES_ACTIVITE`).
        tache_id = "" if etape in _ETAPES_RUN else _sans_suffixe_dactivite(etape)
        detail = str(record.get("sortie") or record.get("erreur") or "")
    else:
        type_evenement = EVENEMENT_TACHE_STATUT
        tache_id = etape
        detail = str(record.get("erreur") or "")
        # Le texte que l'agent a remis au moteur, que le journal consigne en
        # `sortie` depuis toujours et que ce pont jetait : la lecture d'un run ne
        # savait donc dire d'une tâche soldée que son démarrage (bouclage du
        # 2026-09-24). Il voyage à côté de `detail`, qui reste l'erreur.
        resultat = str(record.get("sortie") or "")
    # Le graphe du plan (#490) : lu **avant** de construire quoi que ce soit,
    # parce qu'il décide s'il y a un ou deux événements. Une liste vide n'est pas
    # un plan — annoncer un graphe sans nœud ferait remplacer, dans la
    # projection, un plan déjà posé par rien du tout.
    noeuds = noeuds_depuis(record.get("plan")) if etape == _ETAPE_PLANIFICATION else []
    # Le verdict d'une vérification (#1177), porté par la seule étape
    # `:verification` — et celui de la recette du run (#1530), porté par l'étape
    # `recette` : ailleurs, rien — donc None, et la projection ne touche à rien de
    # ce que la tâche ou le run montrait déjà.
    verification = record.get("verification")
    # The issue of a task rendered as text by agreement carries its verdict too (#1764):
    # « terminée » is read with « à reporter dans le projet ».
    porte_un_verdict = (
        etape.endswith(_SUFFIXE_VERIFICATION)
        or etape == STEP_ACCEPTANCE
        or type_evenement == EVENEMENT_TACHE_STATUT
    )
    # La cadence du run (#1298), portée par la seule étape `cadence`.
    cadence = record.get("cadence") if etape == _ETAPE_CADENCE else None
    return (
        Event(
            type=type_evenement,
            run_id=str(record.get("run_id", "")),
            tache_id=tache_id,
            titre=str(record.get("nom", "")),
            agent=str(record.get("agent", "")),
            role=str(record.get("role", "")),
            statut=str(record.get("statut", "")),
            detail=detail,
            cout_usd=float(cout_brut) if isinstance(cout_brut, int | float) else None,
            usage=mesure,
            ticket=ReferenceTicket.depuis(record.get("ticket")),
            projet_id=projet_id_valide(record.get("projet_id")),
            # Le détail de la tâche (#246) traverse le journal comme le ticket
            # externe (#187) : ce qui a été consigné une fois est rejoué à
            # l'identique, donc le panneau de détail (#251) se remplit aussi
            # après un redémarrage. Clé absente → None, et la projection ne
            # touche alors à rien.
            description=str(record.get("description") or ""),
            etapes=(etapes_depuis(record["etapes"]) if record.get("etapes") is not None else None),
            liens=(liens_depuis(record["liens"]) if record.get("liens") is not None else None),
            # Quelle étape du run (#989) : les trois étapes sans tâche arrivaient
            # à la projection comme la même chose — une activité d'agent sans
            # `tache_id` —, et le grand livre comptait donc le cadrage en
            # planification ; le seau `brief` (#318) restait vide quel que soit
            # l'écran qui avait lancé le run (défaut S9 de la revue #568). Le nom
            # de l'étape voyage avec l'événement plutôt que de se deviner du
            # titre — le dépôt ne juge pas un texte par son libellé (#746).
            etape_run=etape if etape in _ETAPES_RUN else "",
            # Le brief rédigé (#1174), porté par la seule étape `brief` : pour un
            # run en mode `auto`, c'est ainsi que la projection l'apprend, et
            # qu'elle peut le relancer dessus. Ailleurs, rien — donc None.
            brief=brief_depuis(record.get("brief")) if etape == _ETAPE_BRIEF else None,
            resultat=resultat,
            verification=(
                dict(verification)
                if porte_un_verdict and isinstance(verification, Mapping)
                else None
            ),
            cadence=dict(cadence) if isinstance(cadence, Mapping) else None,
            horodatage=str(record.get("horodatage", "")),
        ),
        *(
            (
                Event(
                    type=EVENEMENT_RUN_PLAN,
                    run_id=str(record.get("run_id", "")),
                    # Sur le run entier, jamais sur une tâche : `tache_id` reste
                    # vide, comme pour `execution.statut`. En poser un ferait
                    # naître une carte fantôme au Kanban — le défaut que la
                    # branche par défaut de cette fonction fabrique dès qu'une
                    # étape du run n'est pas nommée.
                    agent=str(record.get("agent", "")),
                    role=str(record.get("role", "")),
                    titre=str(record.get("nom", "")),
                    # Le **volume** du graphe en clair, et c'est ce que la ligne
                    # d'activité prononce. Il est ici plutôt que déduit de `plan`
                    # côté client parce que le journal requêtable (#478) ne garde
                    # pas les charges lourdes d'un événement : un fil relu après
                    # rechargement compterait alors zéro nœud et l'annoncerait.
                    # Historique et direct disent ainsi la même phrase par
                    # construction, et non par deux calculs à tenir d'accord.
                    detail=_resume_du_plan(noeuds),
                    projet_id=projet_id_valide(record.get("projet_id")),
                    plan=noeuds,
                    horodatage=str(record.get("horodatage", "")),
                ),
            )
            if noeuds
            else ()
        ),
    )


def _resume_du_plan(noeuds: Sequence[NoeudPlan]) -> str:
    """Ce que le plan dit en clair — la ligne du fil d'activité n'affiche que ça (#490).

    Le volume, et rien de plus : un graphe se regarde, il ne se raconte pas.
    « aucune dépendance » plutôt que « 0 enchaînement » parce que c'est un cas
    **normal** et le plus courant — la plupart des plans n'en déclarent aucune —,
    et qu'un compteur à zéro se lit comme un manque.
    """
    aretes = sum(len(noeud.dependances) for noeud in noeuds)
    enchainements = f"{aretes} enchaînement(s)" if aretes else "aucune dépendance"
    return f"{len(noeuds)} tâche(s), {enchainements}"


class JournalEventHandler(logging.Handler):
    """Handler du logger `maestro.trace` : chaque ligne consignée part sur le bus.

    `publier` est un callable **synchrone** (le journal consigne en synchrone) ;
    en production c'est le `PUBLISH` Redis de `publieur_redis`. Une ligne
    inconvertible ou une publication en échec est signalée via `handleError`
    (silencieuse par défaut, comme tout handler logging) : la télémétrie ne
    doit jamais faire échouer l'exécution qu'elle observe.
    """

    def __init__(self, publier: Callable[[Event], None]) -> None:
        super().__init__(level=logging.INFO)
        self._publier = publier

    def emit(self, record: logging.LogRecord) -> None:
        try:
            data = json.loads(record.getMessage())
            if not isinstance(data, dict):
                return
            for evenement in evenements_depuis_step(data):
                self._publier(evenement)
        except Exception:
            self.handleError(record)


def publieur_redis(
    url: str | None = None,
    *,
    canal: str | None = None,
    cle: str | None = None,
) -> Callable[[Event], None]:
    """Construit le callable de publication Redis (synchrone) du pont.

    Client Redis **synchrone** (le handler logging l'est) sur l'instance du
    docker-compose par défaut — le pendant producteur du `RedisEventBus`
    consommé par l'API. La connexion est paresseuse (ouverte au premier appel).

    ⚠ Il **consigne autant qu'il publie** depuis #699, et c'est le geste qui
    porte tout le ticket : ce publieur-ci est celui du pont télémétrie, donc
    celui par lequel passent les statuts de tâches, le plan du run, les détails
    et l'issue (`solder_le_run`) d'un run **détaché** ou d'un
    `maestro-run --publier`. Publier seul revenait à parler dans un canal
    éphémère : l'API arrêtée, personne n'écoutait, donc rien n'était consigné et
    l'historique du run était troué pour toujours.

    Les deux gestes tiennent dans **un seul aller** (`MULTI`/`EXEC`), et ce n'est
    pas qu'une économie : c'est ce qui rend impossible la moitié de panne — un
    événement diffusé que le journal n'aurait pas, ou l'inverse. Une écriture
    perdue l'est donc des deux côtés, ce qui est le seul état qu'on sache lire.
    La liste est celle que l'API relit au démarrage
    (`persistence.CLE_JOURNAL_EVENEMENTS`), et c'est le seul endroit où les deux
    moitiés du dispositif se rejoignent — comme `CLE_BATTEMENTS` pour le
    battement (#351).

    Canal et liste sont ceux de **l'espace de la stack** (#1164) : l'hôte détaché
    hérite de l'espace de l'API qui l'a lancé, donc publie là où elle écoute.
    """
    # Import local : seule la publication Redis dépend du client.
    import redis

    client = redis.Redis.from_url(url or REDIS_URL_DEFAUT)
    canal = canal if canal is not None else nom_redis(CANAL_EVENEMENTS)
    cle = cle if cle is not None else nom_redis(CLE_JOURNAL_EVENEMENTS)

    def publier(evenement: Event) -> None:
        charge = evenement.to_json()
        tuyau = client.pipeline()
        # Consigner **avant** de diffuser : un client qui reçoit l'événement en
        # direct doit le retrouver dans l'historique, jamais l'inverse (même
        # ordre que `BusDurable` et que la pompe avant elle).
        tuyau.rpush(cle, charge)
        tuyau.publish(canal, charge)
        tuyau.execute()

    return publier


def solder_le_run(
    run_id: str,
    statut: str,
    detail: str = "",
    *,
    cause: str = "",
    url: str | None = None,
    canal: str | None = None,
) -> bool:
    """Un hôte **publie son issue en partant** et se tait (#446) — jamais une levée.

    Deux gestes, et c'est volontairement le même appel : consigner l'issue du run
    (`execution.statut`, statut terminal), puis **retirer son battement**. C'est,
    à l'identique, ce que fait `ServiceExecutions._derouler` de l'autre côté de la
    frontière (`_consigne` puis `_oublier`), et l'**ordre** y a la même raison :
    entre les deux, un lecteur verrait un run encore en cours et sans battement,
    c'est-à-dire un orphelin qui n'en est pas un. Les séparer en deux appels
    laisserait un hôte publier l'un sans l'autre, ce qui est précisément la moitié
    de panne que ce lot supprime.

    Ce que ce geste lève, c'est le **corollaire de #348** : un run publié hors de
    l'API n'émettait aucun statut de fin, donc son dernier battement vieillissait
    et le faisait apparaître `orphelin` alors qu'il avait très bien fini. Le
    verdict portait sur son hôte, jamais sur son travail — mais depuis que l'hôte
    détaché est le **défaut** des lancements Control Tower, ce corollaire porterait
    sur tous les runs, et il cesse d'être acceptable.

    L'oubli du battement n'a lieu **qu'après** une publication réussie, et c'est le
    point délicat : effacer le signal de vie d'un run dont l'issue n'a pas atteint
    l'API le ferait passer d'`orphelin` à `indetermine`, c'est-à-dire remplacer un
    verdict juste par une absence d'information. Sur un Redis muet, on préfère donc
    laisser le dispositif d'avant faire son travail.

    Rend True si l'issue est partie. **Ne lève jamais** : un hôte qui n'a pas pu
    publier a de toute façon fini son travail, et le faire échouer sur son dernier
    geste ferait perdre la synthèse d'un run réussi.
    """
    try:
        publieur_redis(url, canal=canal)(
            Event(
                type=EVENEMENT_EXECUTION_STATUT,
                run_id=run_id,
                agent=ACTEUR_RUN,
                role=ROLE_RUN,
                statut=statut,
                # Même filet que `_consigne` côté API : le détail d'une issue
                # reprend une exception, où un secret servi pendant le run peut
                # ressurgir. Ce qui part sur le bus est montrable.
                detail=redact_secrets(detail),
                # La cause (#479) n'est pas expurgée : c'est un code d'un
                # ensemble fermé, pas du texte libre — même raison que côté API.
                cause=cause,
            )
        )
    except Exception:
        _LOGGER.exception(
            "Issue du run %s non publiée : son travail est fait, mais l'API le "
            "verra vieillir en « orphelin » faute de statut de fin.",
            run_id,
        )
        return False
    try:
        # Import local, comme celui du client Redis : seul ce geste-ci a besoin du
        # registre des battements, et `bridge` est importé par tout producteur.
        from maestro.controltower.battement import oublieur_redis

        oublieur_redis(url)(run_id)
    except Exception:
        _LOGGER.exception(
            "Battement du run %s non retiré : sans effet sur son statut, déjà "
            "terminal — seule l'entrée du registre reste.",
            run_id,
        )
    return True


def activer_publication(publier: Callable[[Event], None]) -> logging.Handler:
    """Branche le pont : le journal (#8) publie désormais ses étapes en événements.

    Pose un `JournalEventHandler` sur le logger `maestro.trace` et le renvoie
    (à retirer via `logging.getLogger(LOGGER_NAME).removeHandler(...)` pour
    débrancher). S'utilise côté **producteur** : process de l'orchestrateur
    (`maestro-run --publier`) comme workers de la file (#41).
    """
    handler = JournalEventHandler(publier)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    return handler
