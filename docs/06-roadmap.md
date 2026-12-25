<!-- documentation: développement -->
# Roadmap — Maestro

**Version :** 0.1
Approche progressive : **commencer simple**, prouver la valeur, puis robustifier. On n'ajoute de la complexité que lorsqu'elle apporte un bénéfice mesurable.

---

## Vue d'ensemble

```mermaid
gantt
    title Roadmap Maestro
    dateFormat  YYYY-MM-DD
    axisFormat  %b
    section Phase 0 - POC
    Cadrage & setup            :p0a, 2026-07-01, 14d
    Orchestrateur + 2 agents   :p0b, after p0a, 21d
    section Phase 1 - MVP
    File de tâches & parallèle :p1a, after p0b, 21d
    Control Tower v1           :p1b, after p0b, 28d
    Human-in-the-loop          :p1c, after p1a, 14d
    section Phase 2 - V1
    Tous les agents            :p2a, after p1b, 28d
    Observabilité & coûts      :p2b, after p1c, 21d
    Playbooks versionnés (UI)  :p2c, after p1b, 21d
    section Phase 3 - V2
    Durabilité & scalabilité   :p3a, after p2a, 28d
    Intégrations MCP avancées  :p3b, after p2b, 28d
```

> Les durées sont indicatives et à ajuster selon l'équipe. Le diagramme couvre le **plan
> initial** (Phases 0 à 3, toutes soldées) ; le projet a continué au-delà — Phases 4 à 6 plus
> bas, puis les **Phases 7 à 9** issues du cadrage #215 et planifiées par #218, et la **vague
> front « Control Tower v3 »** ouverte par la revue d'usage du 2026-08-05, menée **en parallèle**
> des Phases 8 et 9. Les chantiers nés de l'usage viennent ensuite, puis le jalon **« L'équipe sur
> mesure »**, né d'une idée le 2026-09-19 et placé devant la Phase 9. Le jalon **« Avant
> l'installeur »** vient ensuite (2026-09-21) : il réunit les réserves des deux jalons précédents et
> passe à son tour devant la Phase 9. Le jalon **« Le niveau visuel »** le suit (2026-09-21) : une
> direction visuelle choisie par une personne, et un écran étalon, toujours devant la Phase 9.
> Le jalon **« Les scénarios de référence »** s'insère entre les deux (2026-09-21) : le produit se
> juge sur ce qu'un utilisateur lui demande, joué avec le vrai modèle, pendant que le rail outillage
> est gelé jusqu'au 2026-10-12 ([docs/40](./40-decision-rythme-et-scenarios-de-reference.md)).
> Le 2026-09-23, les six tickets du flux d'un ticket (#1240 à #1245, #1239) sont exclus de ce gel.
> Le jalon **« Rien de figé »** vient juste derrière (2026-09-21) : Maestro comprend n'importe quel
> projet, propose, se laisse corriger et vérifie en exécutant. Le même jour, le mode démo quitte le
> dépôt ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)).
> Le jalon **« Le fil, un vrai interlocuteur »** naît d'un retour d'expérience (2026-09-23) et passe
> devant « Rien de figé ». L'orchestrateur y répond en direct, sait tout ce que Maestro sait et
> raconte la fin d'un run. La personne n'y tranche plus que ce qui exige son arbitrage, et l'équipe
> s'ajuste au plan pendant le run ([docs/42](./42-decision-equipe-ajustee-au-plan.md)).
> Le jalon **« Le run tient parole »** suit « Rien de figé » (2026-09-21) : ce qui se passe pendant
> un run, et ce que le fil sait faire. Depuis le 2026-09-24, il porte aussi le **bilan d'un run
> terminé**, jugé sur pièces.
> Le 2026-10-02, deux jalons naissent d'une même demande et passent devant « Indépendant du
> modèle » :
> - **« Maestro simple »** : moins d'entrées, les mots de la personne, moderne et visuel ;
> - **« Le mode conception »** : un projet se définit comme un cahier des charges, en quatre phases
>   validées en slides, et tient son plan.
>
> « Le niveau visuel » passe devant eux : la direction se choisit d'abord, sur les écrans cibles
> ([docs/46](./46-decision-un-projet-se-concoit-en-phases.md)).
>
> Le 2026-10-09, le chantier **« Le coût d'un ticket »** entre au jalon « Outillage de la forge »,
> sans jalon neuf. Le banc s'y paie une fois par lot sur `main`, et au ticket seulement sur son
> chemin ([docs/47](./47-decision-le-banc-se-paie-une-fois-par-lot.md)).
>
> Le 2026-10-14, la file est réorientée pour que « tous les jalons soldés » veuille dire « produit
> pro exploitable » ([docs/48](./48-decision-produit-pro-exploitable.md)) :
> - **un go/no-go passe en tête** : « Maestro fait mieux qu'un agent seul » ;
> - **la Phase 9 vient juste derrière, ancrée** : l'isolation par défaut et un retex de personnes
>   extérieures y entrent ;
> - **les quatre jalons de fonctionnalités reculent** derrière elle.
>
> Le même jour, le mode de travail du dépôt est rejugé : **le règlement ne grossit plus**
> ([docs/49](./49-decision-le-reglement-ne-grossit-plus.md)). Le budget de `CLAUDE.md` devient un
> cliquet, la part de l'outillage est plafonnée à 15 %, et la chaîne de développement du dépôt sert
> de second étalon au go/no-go. Aucun jalon ne bouge.
>
> Le 2026-11-03, **plus de scénarios figés**
> ([docs/52](./52-decision-l-exercice-construit-remplace-les-scenarios-figes.md)). Quand une
> vérification sur le réel est recommandée, la session construit l'exercice de ce qu'elle vient
> d'implémenter, au ticket comme au bilan d'un jalon produit, et le banc rejoué après chaque run se
> retire. Le chantier entre au jalon « Outillage de la forge ». Aucun jalon ne bouge.
>
> Le même jour, **le code dit le présent**
> ([docs/53](./53-decision-le-code-dit-le-present.md)). Une docstring dit ce qui est vrai et
> pourquoi, et l'historique vit dans git, les tickets et `docs/`. La complexité passe en cliquet, et
> le découpage de `app.py` se relance au nom de la qualité. Le chantier entre au jalon « Outillage
> de la forge ». Aucun jalon ne bouge.
>
> Le 2026-11-04, **Maestro sur son propre dépôt**. Les leviers tirés du premier essai (#1522) sont
> livrés, et #1587 rejoue la mesure, sur un ticket neuf, avec un seuil posé avant l'épreuve. La
> routine, qui confierait à Maestro une part des tickets du dépôt, est différée. Elle s'ouvre quand
> ce seuil est tenu et que l'isolation (#1515) est livrée. Aucun jalon ne bouge.
>
> Le 2026-11-12, **le code s'écrit en anglais**
> ([docs/55](./55-decision-le-code-s-ecrit-en-anglais.md)). Les identifiants, les docstrings et les
> commentaires changent de langue paquet par paquet, à comportement constant, avec un nom par concept
> tenu par le glossaire de docs/08. Ce que la personne lit reste en français. Le chantier ouvre le
> jalon « Le code parle anglais », sur le rail outillage, juste après « Outillage de la forge ».
> Aucun jalon produit ne bouge.
>
> Le 2026-11-16, **#1587 ne tient pas le seuil**
> ([docs/56](./56-maestro-de-nouveau-face-a-la-chaine.md)). Maestro livre cette fois, et tient plus
> de critères que la chaîne. Mais son livrable rougirait la CI, aucun de ses commits ne passe le
> hook, et il dure 8,4 fois plus longtemps. La routine reste différée. Quatre écarts entrent au jalon
> « Maestro fait mieux qu'un agent seul », dont l'échéance ne bouge pas.
>
> Le 2026-11-18, la file reçoit **une ligne d'arrivée : « Maestro 1.0 »**. La version 1.0.0 se
> publie quand le go/no-go rend `GO` ou `GO avec réserves`, que la Phase 9 est bouclée et qu'elle
> part sur le canal. Le jalon se place derrière la Phase 9 et devant les quatre jalons de
> fonctionnalités, qui viennent après la 1.0, par la mise à jour. Le go/no-go se tranche enfin sur le
> réel, par un parent neuf. Aucune échéance ne bouge.
>
> Le 2026-12-25, **les progrès de l'IA entrent par la mesure**. Le go/no-go se joue des deux côtés
> sur le modèle du jour, et #1737 ventile le côté Maestro par famille. Un levier attend sa pièce :
> la taille d'une tâche suit ce que la session du modèle tient. Aucune fonctionnalité n'entre avant
> la 1.0, et aucune échéance ne bouge.
>
> Le même jour, **Maestro crée au-delà du web**
> ([docs/58](./58-decision-maestro-cree-au-dela-du-web.md)). Modèles 3D, illustrations et animations
> courtes d'abord, puis le scénario, puis le jeu, avec des outils libres. La personne choisit le
> niveau du jeu sur une estimation de son coût, et un abonnement est différé. Un jalon neuf se range
> après la 1.0, au 2028-02-11, et aucune autre échéance ne bouge.
>
> Le même jour encore, **l'étude de Ruflo** (lu sans être installé) tranche cinq pistes. Une seule
> devient un ticket, hors jalon et après la 1.0 : une correction n'affaiblit pas ce qui la juge
> (#1795). Deux sont différées, une écartée, une reste un levier conditionnel du go/no-go. Aucune
> échéance ne bouge.

---

## Phase 0 — POC (preuve de concept)

**But :** valider le cœur orchestrateur-workers avec le Claude Agent SDK, **derrière une frontière d'abstraction fournisseur**.

- Mettre en place le dépôt, l'environnement, l'accès au Claude Agent SDK.
- Poser la **couche d'abstraction fournisseur** (interface `ModelProvider` : `fournisseur + modèle + credentials`) comme frontière d'architecture — **un seul fournisseur câblé (Claude)** pour l'instant, mais l'interface est en place (O7 / ENF-11).
- Un **orchestrateur** qui décompose un objectif simple en 2-3 tâches.
  ⚠ *Renversé pour les actions le 2026-09-21* (#1153, [docs/40 §4](./40-decision-rythme-et-scenarios-de-reference.md)) :
  une action simple sur le projet (« vide le dossier ») est **une** tâche qui agit, et le plancher
  de 3 tâches (`MIN_TASKS`, ticket #6) ne s'y applique plus. Porté par #1149 : le playbook du
  planificateur (`maestro/orchestrator/playbook.md`) distingue désormais **construire** et
  **agir**, et `MIN_TASKS` n'est plus qu'une fourchette visée par la construction.
  ⚠ *La fourchette est retirée le 2026-11-03* (#1531, [docs/50 §4.1](./50-ecart-face-a-un-agent-seul.md)) :
  le plan découpe en capacités visibles à la taille d'une session, tests compris, et c'est la
  taille de chaque tâche qui se relit, jamais leur nombre.
- **Deux agents** (ex. Développeur + BDD) qui exécutent une tâche chacun.
- Exécution **en ligne de commande** (pas encore d'UI), résultats dans des fichiers.

**Critère de sortie :** un objectif → des tâches → 2 agents produisent un résultat exploitable ; le fournisseur de modèle est accédé via l'interface d'abstraction (pas d'appel Claude en dur dans la logique d'agent).

---

## Phase 1 — MVP

**But :** parallélisme réel + interface de supervision minimale + garde-fous.

- **File de tâches** (Celery/BullMQ + Redis) et **workers** → plusieurs agents en parallèle.
- **Auto-assignation** (compétences + classifieur léger).
- **Gestion des dépendances** entre tâches.
- **Control Tower v1** : tableau de bord temps réel + Kanban + réassignation manuelle.
- **Human-in-the-loop** sur les actions sensibles.
- Suivi de **coût** basique par tâche.

**Critère de sortie :** les 6 critères d'acceptation du MVP du [cahier des charges §8](./00-cahier-des-charges.md) sont remplis.

---

## Phase 2 — V1 (produit utilisable au quotidien)

**But :** équipe d'agents complète, personnalisation, observabilité.

- **Les 6 agents** par défaut opérationnels (+ création d'agents personnalisés).
  ⚠ *Renversé le 2026-09-19* ([docs/37](./37-decision-equipe-sur-mesure.md)) : un projet naîtra
  **sans agent**, et son équipe sera dérivée de son analyse. Voir « L'équipe sur mesure » plus bas.
- **Premier fournisseur non-Anthropic branché** via la couche d'abstraction (valide l'agnosticisme de bout en bout — O7 : ≥ 1 fournisseur non-Anthropic en V1).
- **Éditeur de playbooks versionnés** dans l'UI, application à chaud.
- **Observabilité Langfuse** intégrée (traces, coûts, évaluation).
- **Contrôle de capacité** (instances par agent) depuis l'UI.
- **Chat** utilisateur ↔ agent.
- Tableau de bord **coûts & analytics**.

**Critère de sortie :** un projet réel mené de bout en bout avec supervision et coûts maîtrisés.

---

## Phase 3 — V2 (robustesse & échelle)

**But :** fiabilité production et écosystème.

- **Workflows durables** (migration vers Temporal) : reprise sur panne, tâches longues.
- **Scalabilité horizontale** : plusieurs instances par agent, montée en charge.
- **Intégrations MCP avancées** : Figma, Linear/Jira, Slack, cloud providers.
- **Auto-amélioration des playbooks** (l'agent propose des corrections à partir de ses échecs) — livré : analyse à la demande d'un run en échec → proposition en brouillon, appliquée ou rejetée depuis l'UI ([docs/22](./22-auto-amelioration-playbooks.md), #111).
- Renforcement **sécurité** (micro-VM, gestion fine des secrets et permissions).
- Éventuelle migration/ajout de **LangGraph** pour les flux d'état complexes — *tranché en fin de Phase 3 : **non**, l'Agent SDK + Temporal couvrent durabilité, reprise et rejouabilité sans le paradigme de graphe d'états ([docs/23 §5](./23-demo-v2.md)) ; option rouverte si de vrais flux à états cycliques apparaissent.*

---

## Phases 4 à 6 — au-delà du plan initial (état réel)

Le plan ci-dessus s'arrêtait à la V2 ; le projet a continué. Ces trois phases existent comme
**milestones de la forge** — GitHub depuis la migration #344, GitLab avant elle — et sont la
réalité du backlog :

| Phase | But | État |
|---|---|---|
| **Phase 4 — Control Tower UX** | Refonte de l'interface (navigation, thème, notifications, identité, visite guidée, assistant), lots MCP configurables | **soldée** (66/66) |
| **Phase 5 — Socle réel (backend)** | Sortie du mode simulation : lancement/suivi/annulation d'un run par l'API, journal requêtable, streaming, registre de configuration, référence de ticket externe | **soldée** (24/24) — cadrée par #182, contrats d'API figés dans [docs/05 §6](./05-interface-control-tower.md) |
| **Phase 6 — Control Tower v2 (front)** | Navigation regroupée (fiche agent à onglets), tableau de bord épuré, page Logs, badges d'attente, chat global et direct, paramètres en écriture | **soldée** (5/5) — voie **parallèle** à la Phase 5, rendue indépendante par les contrats d'API |

> ⚠ **Les deux « en cours » de ce tableau ont été relus le 2026-08-24** (#470) : les milestones
> étaient **fermés** côté forge et ce document ne l'avait pas repris. Deux réserves à garder en
> tête, parce que « milestone soldé » ne veut pas dire « chantier fini » : quelques **contrats
> d'API du §6 de docs/05 restent figés sans être servis** — `GET /api/journal` en était, il a
> été **servi par #478** ([docs/05 §6.2](./05-interface-control-tower.md)) —, et le **chat
> global** de la Phase 6 a été redécoupé dans la vague front (#268/#269).

---

## Phases 7 à 9 — cadrage #215, milestones créés par #218 *(7 et 8 livrées)*

Trois phases issues de [docs/24](./24-projets-locaux-et-poste-de-travail.md), qui traite
une question restée ouverte depuis le POC : **Maestro produit des livrables, il ne travaille pas
*dans* un projet**. L'espace de travail d'une tâche est un répertoire temporaire détruit en fin
d'exécution ; l'utilisateur reçoit une copie de fichiers à recopier lui-même.

> ✅ **Décidé le 2026-08-04.** Les sept décisions D1 à D7 ont été rendues, conformes aux
> recommandations du cadrage ([docs/24 §8](./24-projets-locaux-et-poste-de-travail.md)) : oui aux
> projets locaux (D1), écriture par worktree ou copie + diff sous validation humaine (D2 —
> **révisée le 2026-09-04** par #703 : fusion continue sous un accord par run si versionné,
> écriture en place sinon, [docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md)), le
> bureau est une **enveloppe** et non la finalité (D3), lanceur puis Tauri (D4 — **renversée le
> 2026-09-11** par #921 : la coque est **Electron** et Tauri est écarté, l'**ordre** restant
> lanceur → installeur → enveloppe, [docs/35 §2](./35-decision-poste-de-bureau-et-disposition.md)),
> brief validé avant décomposition (D5), ordre 7 → 8 → 9 (D6), Phases 5 et 6 **inchangées** (D7).

| Phase | But | Dépend de | Fenêtre | État |
|---|---|---|---|---|
| **7 — Projets & espace de travail réel** | Un projet a une **racine sur le disque** ; les agents y travaillent par branche/worktree ou copie, et l'application des modifications passe par la validation humaine. Le contrat d'isolation et le modèle de menace s'étendent au projet de l'utilisateur | Phase 5 (lancement de run par l'API — livré) | 2027-03-18 → 2027-04-28 | **livrée** (#219, 8 lots) |
| **8 — De l'intention au brief** | Un objectif se **compose** (prompt + documents téléversés + dossier de références), se **discute** (questions de clarification) et se **valide** (brief structuré) avant toute décomposition payante | Phase 7 | 2027-04-29 → 2027-06-09 | **livrée** (#314, 9 lots) |
| **9 — Poste de travail : distribution** | Le produit s'**installe** : mode local durci (jeton, SQLite), lanceur/installeur et parcours de premier lancement. L'**enveloppe de bureau** en est **sortie** le 2026-09-11 (#643 abandonné) : elle est livrée par « L'atelier » et devient **Electron** ([docs/35](./35-decision-poste-de-bureau-et-disposition.md)) | Phases 7 et 8 — ne pas empaqueter une cible mouvante | 2027-06-10 → 2027-07-21 | découpée (#637, 8 lots) ; critères de sortie posés le 2026-09-21 |

Les fenêtres reprennent la cadence des phases précédentes (~6 semaines) et s'enchaînent après
l'échéance de la Phase 6. Ce sont des repères de planification : une échéance de milestone se
déplace sans rien renier du cadrage. **Les faits l'ont montré dans le sens agréable** : les
Phases 7 et 8 ont été livrées en août 2026, très en avance sur des fenêtres calées sur 2027. Les
dates ci-dessus sont conservées telles quelles — les réécrire après coup ferait passer une
estimation pour une prévision réussie, et c'est l'écart qui est instructif.

**Ordre et parallélisation** : 7 → 8 → 9, respecté. Les Phases 8 et 9 pouvaient se recouvrir
partiellement une fois la 7 livrée (le patron « deux voies par couche » de #182) ; ça n'a pas été
nécessaire, la 8 étant allée plus vite que son cadrage ne le prévoyait.

**Une quatrième phase reste ouverte, sans milestone** : **10 — Continuité & multi-projet** *(à
confirmer)* — un projet vit dans la durée : historique et coûts par projet, mémoire long terme,
itération sur un livrable existant, tests réellement exécutés. Son contenu dépend de ce que la
Phase 7 aura appris de la vie réelle d'un projet ; elle se confirmera à ce moment-là. La **vague
front** décrite plus bas ne la décale pas et ne prend pas sa place : le numéro 10 lui reste
réservé.

> **Tickets : les Phases 7 et 8 sont découpées, la Phase 9 non.** C'est le patron de #182, qui avait
> créé les milestones des Phases 5 et 6 **et semé aussitôt leur premier lot de tickets** (#183,
> #184 avec #185–#188, #189 avec #190–#193), en ne différant que les chantiers suivants « au
> moment de les démarrer ». Phase 7 : parent de suivi **#219** et huit lots — #221 (socle : entité
> Projet et validation de la racine), puis #222, #223, #224, #225 et #226 **prenables en
> parallèle**, #227 (application des livrables sous validation) et #220 (tests + doc).
> **Phase 8 : découpée et livrée** — parent **#314** et neuf lots, #315 (modèle et résolution des
> sources), #316 (extraction et rapport de lecture), #317 (API : un lancement porte ses sources),
> #318 (brief structuré), #319 (composer un objectif), #320 (validation humaine du brief), #321
> (questions de clarification), #322 (valider le brief dans la Control Tower) et #323 (tests + doc).
> Le pari du découpage différé a tenu : la Phase 8 a été découpée **une fois la Phase 7 livrée**,
> et le brief a pu viser un projet qui existait.
> La **Phase 9 est restée un contenant vide à dessein** — on n'empaquette pas une cible mouvante —
> jusqu'à son découpage : parent **#637** et huit lots (#638–#645). **Vide ne voulait pas dire
> seule à venir** : le découpage différé portait sur *cette phase-là*, pas sur le backlog. Les
> autres milestones, décrits juste en dessous, étaient ouverts **et découpés** — la **vague front
> « Control Tower v3 »**, menée en parallèle des Phases 8 et 9 sans rien changer à leur cadrage.
>
> ⚠ **Un de ses lots a changé de main le 2026-09-11** : **#643 « Enveloppe Tauri » est abandonné**
> au profit du lot 2 de **#921** — la coque devient **Electron**, et elle est livrée dans
> « L'atelier » parce qu'elle n'a rien à attendre (elle affiche ce que la stack locale sert,
> **ENF-12**). Ce que la Phase 9 garde est l'**empaquetage** : #640, #641, #642, #644. Le
> renversement porte sur *quelle* coque, jamais sur *quand* — voir
> [docs/35 §2](./35-decision-poste-de-bureau-et-disposition.md).

**Les critères de sortie de la Phase 9 sont posés depuis le 2026-09-21** (#1113), dans la
description de son milestone, section `## Critères de sortie`, C1 à C9. C'est cette section qui fait
foi au bouclage (docs/10 §3.4), pas ce résumé. Ils ont été posés **avant le premier lot** : aucun lot
de #637 n'avait démarré. Ils ne sont pas rédigés : ils sont recopiés des textes de cadrage (EF-41,
ENF-12, D3, le corps de #637 et les critères des lots #638 à #645), et chacun cite sa source. La
description du milestone a été corrigée le même jour. Elle parlait encore d'une enveloppe Tauri et
d'une échéance au 2027-11-10.

**Sa place dans la file a changé le même jour.** Les réserves des verdicts précédents passent devant
elle, dans le jalon « Avant l'installeur » (section du même nom, plus bas).
Un effet de bord est assumé : dans un run autonome, **#638, #639 et #640** (jeton d'API, SQLite,
lanceur) passent eux aussi derrière les réserves. Aucun ordre ne peut placer les réserves entre #640
et #641, parce que les lots d'un parent restent contigus dans le plan. Ces trois lots ne sont pas de
l'empaquetage : ils **restent démarrables à la main** sans attendre, et #638 ferme un trou ouvert
aujourd'hui.

> ⚠ **Sa place a changé à nouveau le 2026-10-14, cette fois vers l'avant**
> ([docs/48](./48-decision-produit-pro-exploitable.md), #1518).
> - **L'échéance** passe du 2028-02-16 au **2028-02-01**, juste derrière le go/no-go « Maestro fait
>   mieux qu'un agent seul ».
> - **Le jalon est ancré** : plus aucun jalon produit ne passe devant lui sans un arbitrage écrit
>   (#1517).
> - **Il porte en plus** l'isolation par défaut (#1511, avec C9 réécrit et C10) et un retex de deux
>   ou trois personnes extérieures (#1516, C11).
>
> Voir la section « Maestro fait mieux qu'un agent seul », plus bas.
>
> ⚠ **Ce qui la suit, depuis le 2026-11-18** (#1740) : le jalon « Maestro 1.0 », au 2028-02-04, la
> suppose bouclée, retex de personnes extérieures compris (C11). Pour y mener, **#645** porte
> désormais la preuve d'une installation réelle et la première version 0.x publiée, et passe en
> `haute`, parce que #1516 l'attend. Voir la section « Maestro 1.0 », plus bas.

---

## Vague front « Control Tower v3 » — parallèle aux Phases 8 et 9

**Origine : la revue d'usage du 2026-08-05**, passée sur les écrans livrés par les Phases 4 et 6.
Elle ne rejuge pas ce qui a été construit ; elle relève ce qui manque une fois qu'on s'en sert
pour de bon — un rendu jugé « brouillon » qui revient écran après écran, un tableau de bord qui ne
répond pas à « où en est-on ? » d'un coup d'œil, une fiche agent où l'on ne peut ni créer un agent
guidé par ce qui existe réellement ni lire ce qu'il a fait, et aucune porte d'entrée
conversationnelle. Le **bilan de la Phase 7** y a ajouté un constat de même nature : le projet
n'est pas un écran de plus, c'est le **cadre** de tous les écrans.

**Ce n'est pas une renumérotation.** La vague est une **voie front**, menée en parallèle des
Phases 8 et 9 — exactement ce que la Phase 6 a été à la Phase 5, sur le patron « deux voies par
couche » de #182. Les Phases 8 et 9 gardent leur périmètre, leur ordre (décision D6 : 7 → 8 → 9)
et leurs fenêtres ; la Phase 10 pressentie garde son numéro. Une vague front ne prend pas de
numéro de phase : elle **recouvre** les phases qu'elle accompagne au lieu de s'y insérer.

| Milestone | Contenu | Fenêtre | Suivi |
|---|---|---|---|
| **Control Tower v3 — socle visuel & pilotage** | Un **langage visuel** commun (icônes, cartes, densité) dont tous les autres écrans héritent, puis l'écran de pilotage : détail d'une tâche, tuiles de tête, section Tâches, Journal, carte de Kanban. Et, en amont, le **projet actif comme cadre** de la Control Tower (choix à l'entrée, bascule dans le shell, écrans filtrés) | 2027-04-29 → 2027-05-26 | **#242** — 8 lots (#245–#252) et **#276** — 6 lots (#277–#282) |
| **Control Tower v3 — conversation & intégrations** | Chat global (le fil avec l'orchestration, puis l'écran), intégrations MCP sorties du fond des Paramètres avec une bibliothèque élargie, et un écran de validations qui se décide vite | 2027-05-27 → 2027-08-04 | **#244** — 6 lots (#268–#273) |
| **Control Tower v3 — agents** | La fiche agent complète : création plein écran guidée par un **catalogue** de fournisseurs, modèles et efforts servi par l'API, compétences cadrées, permissions éditables, playbook publié et versionné, chat en direct, onglet Logs | 2027-08-05 → 2027-09-29 | **#243** — 15 lots (#253–#267) |

Les fenêtres démarrent avec la Phase 8 et débordent de dix semaines la fin de la Phase 9 : comme
ailleurs dans ce document, ce sont des repères de planification, pas des engagements. Les trois
milestones s'enchaînent dans cet ordre parce qu'ils dépendent les uns des autres — le **langage
visuel** du premier lot (#245) est ce dont les deux autres héritent, et le **streaming** du chat
global (#268) est ce que l'onglet Chat de la fiche agent (#264) réutilise au lieu de le
réimplémenter.

> ⚠ **Les deux derniers milestones ont échangé leur place, et la dépendance a suivi** (#620,
> arbitrage du 2026-08-27). L'ordre initial donnait « agents » en deuxième (2027-05-27 →
> 2027-07-07) et faisait naître le streaming dans l'onglet Chat (#264), à charge pour le chat
> global de le réutiliser. La revue d'usage du 2026-08-24 (#470,
> [docs/29](./29-decision-run-objet-de-premier-plan.md)) a fait du chat la **seule porte
> d'entrée**, et les chantiers nés de l'usage ont pris cette fenêtre-là : « agents » est reportée
> au 2027-09-29, « conversation & intégrations » passe devant. Le chat global se retrouvait donc
> premier, héritier d'un socle qui venait après lui. Ce qui a été inversé est le **sens** de la
> dépendance, jamais sa nature : il y a toujours **une** implémentation du streaming, et une
> seule. C'est fait — #268 l'a construite **comme un canal** plutôt que comme une particularité du
> chat global (`ServiceChat.diffuser`, `GET /api/chat/{agent}/flux`), et #264 la réutilisera. Même
> inversion pour la **mise en page conversationnelle** : construite par #269 (l'écran du chat
> global), réutilisée par le lot 13 de « agents » (#265).

> ⚠ **La demande est revenue, plus large, et la recherche l'a instruite** (#471,
> [docs/30](./30-cible-visuelle-control-tower.md), mesures du 2026-08-25). Non plus « harmoniser ce
> qu'on a » mais « aller chercher un niveau » — et le renversement est que **le niveau ne se tient
> pas par une maquette, mais par un test** : Code Connect, la seule mécanique qui relierait un
> design system Figma au code, est **refusée sur ce compte** (plan `starter`), et le langage visuel
> de #245 est aujourd'hui **contourné plus souvent qu'il n'est utilisé** (18 recopies de carte, 26
> boutons refaits, 1 750 couleurs en dur pour 0 token). La recherche ne rejuge pas #245 : elle
> demande ce qui le **tient**. Chantier : **#532**, 7 lots (#533–#539), 7 sessions.

Deux points d'articulation avec le reste de la roadmap :

- **#276 précède les autres lots du socle** : chaque écran v3 doit *naître* filtré par le projet
  actif plutôt qu'être refiltré après coup. C'est le pas d'après de la Phase 7 — l'entité Projet
  et sa racine validée existent (#221–#225), il leur manquait de devenir le cadre de l'UI.
- **Le sélecteur de dossier natif (#278) n'anticipe pas la Phase 9** : l'enveloppe de bureau reste
  tranchée par D3/D4 et planifiée là-bas. Le backend tournant déjà sur le poste, il peut ouvrir
  lui-même le sélecteur de l'OS ; le mode serveur garde l'explorateur servi par l'API en repli.

> **Tickets : les trois milestones sont découpés**, contrairement aux Phases 8 et 9 — la revue
> d'usage porte sur des écrans qui **existent**, il n'y a donc rien à attendre pour les découper.
> Même patron que la Phase 7 : un **parent de suivi** par chantier (le premier milestone en porte
> deux), qui porte la checklist ordonnée et ne se ferme que toutes cases cochées, et des lots
> mergeables un à un sur `main`,
> les lots marqués **« (parallèle) »** étant prenables en même temps. La vague **rhabille et
> complète** : aucun de ces lots ne touche à la machine à états du moteur ni à la navigation posée
> par #117/#189, et l'essentiel du travail est front — seuls quelques lots de socle passent par
> l'API (#246, #253, #268, #277).

---

## Chantiers hors phases — ce que l'usage a ouvert (2026-08 → 2026-09)

Cinq milestones sont nés **après** la vague front, d'un usage réel plutôt que d'un cadrage : on
s'est servi du produit et de son outillage, et ce qui manquait s'est vu. Ils ne prennent **pas de
numéro de phase**, pour la raison déjà écrite pour la vague front — un chantier né de l'usage
**recouvre** les phases qu'il accompagne au lieu de s'y insérer, et le numéro 10 reste réservé à
« Continuité & multi-projet ».

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Le run, objet de premier plan** | Un run se **liste**, s'**ouvre**, se **suit** et se **pilote** depuis la Control Tower : entrée de menu « Runs », vue par run portant son Kanban et sa progression, tableau de bord qui montre l'état des runs, **pause**, journal persisté, causes d'arrêt remontées — puis le suivi **en pipeline** (graphe des tâches, checklists, branches parallèles) | 2027-06-15 | **#472** — 8 lots (#473–#480), **complet** ; **#488** — 4 lots (#489–#492), **complet** |
| **Résilience des runs** | Un run ne se perd plus : il survit à l'arrêt de son API (**hôte détaché**, livré), se voit quand il meurt, se rattrape sur son brief — et, depuis la revue du 2026-08-24, **se solde quand on éteint Maestro exprès** | 2027-06-30 | **#441** — 6 lots (#442–#447), **#347** et #486 |
| **Collaboration inter-agents** | Ce que les agents se disent pendant un run, et une surface qu'ils écrivent ensemble | 2027-09-01 | #354, #355, #356 |
| **Outillage de la forge** | Le workflow lui-même : merge automatique en fin de ticket, découpage porté par les sub-issues natives | 2027-09-15 | **#413** et **#389** |
| **L'atelier — le travail au centre, la conversation à portée** | La Control Tower devient un **poste de travail de bureau** : une fenêtre **Electron**, un shell à **trois zones** (navigation à gauche, travail au centre, conversation à droite), le **pipeline du run** comme vue de travail — et les quatre constats du retex qui vivent dans ces surfaces | 2027-11-09 | **#921** — 11 lots (#922–#928, puis #938, #947, #949 et #929 « tests + doc ») |

**Le chantier « Le run, objet de premier plan » est le seul des quatre à être né d'une décision
écrite** : la revue d'usage du **2026-08-24** portait seize demandes, dont **trois renversaient une
décision documentée et livrée** — elles ont été tranchées en note avant d'être découpées
([docs/29](./29-decision-run-objet-de-premier-plan.md), #470). Les trois arbitrages : le **Kanban
quitte le tableau de bord** pour la vue d'un run — le run devient une portée d'écran **à côté** du
projet, qui reste le cadre (#277/#281 ne sont pas défaits) ; le **chat devient la seule porte
d'entrée**, où « composer » et « valider le brief » déménagent sans que la décision **D5** tombe ;
l'**arrêt volontaire solde les runs**, l'accident ne les touche pas.

Deux articulations avec le reste de la roadmap :

- **Le chantier du chat ne vit pas ici** : ses quatre lots (#481 — #482–#485) sont rattachés à
  **« Control Tower v3 — conversation & intégrations »**, qu'ils prolongent. Le chat global (#268,
  #269) y est déjà découpé et ne prévoit ni pièces jointes ni sources ; les y ajouter est le
  chantier, pas une seconde implémentation à côté.
- **La détection de ce que le poste a déjà installé** (#487) est rattachée à **« Control Tower v3 —
  agents »**, derrière #253 : le catalogue servi par l'API doit exister avant qu'une sonde ait un
  endroit où se rendre. Son prix avait été nommé et refusé pour un autre usage
  ([docs/28 §7](./28-decision-frontiere-execution-run.md)) ; le payer ici est un choix, rendu en
  [docs/29 §7](./29-decision-run-objet-de-premier-plan.md).
  ⚠ **L'ordre a été tenu autrement que prévu** (livré le 2026-08-29) : #487 est arrivé le premier,
  #253 n'ayant encore rien livré. Plutôt que d'ouvrir la seconde source que son critère 3 interdit,
  la sonde a **créé l'endroit où se rendre** — `GET /api/fournisseurs`
  ([`maestro/controltower/fournisseurs.py`](../maestro/controltower/fournisseurs.py)), dont la
  colonne « supporté » est lue du **registre du code** (`available_providers()`), exactement ce que
  demande le critère 2 de #253. Ce qui reste à #253 s'ajoute donc **en colonnes de cette
  charge-là** — les **modèles** d'un fournisseur et les **niveaux d'effort** d'un modèle, puis
  l'effort porté par la définition d'un agent — et surtout pas sur une route à lui : `modeles_ici`
  dit ce que la **sonde** a vu sur ce poste, jamais ce que Maestro supporte, et les deux colonnes ne
  se confondent nulle part.

⚠ **« L'atelier » passe DEVANT la Phase 9, et c'est une décision** (2026-09-11,
[docs/35](./35-decision-poste-de-bureau-et-disposition.md), #921). Son échéance — 2027-11-09, la
veille de celle de la Phase 9 — n'est pas un repère de plus : `lib.sh current-milestone` retient
**le jalon actif le plus ancien du rail qui porte encore un ticket ouvert**, si bien que la date
*est* l'ordre de traitement. Trois choses la justifient, et la troisième est la moins évidente :

- **D6 n'est pas violée.** L'ordre 7 → 8 → 9 porte sur les **phases** ; l'atelier n'en est pas une,
  il **recouvre** comme la vague front. Le numéro 10 reste réservé.
- **L'argument de la Phase 9 joue en sa faveur**, pas contre lui : « on n'empaquette pas une cible
  mouvante » (§4.8 de docs/24). La disposition bouge — donc elle bouge **avant** l'empaquetage, pas
  pendant. Ordonner l'inverse ferait empaqueter deux fois.
- **La coque, elle, est livrée dès le lot 2** — sans attendre le reste. Ce n'est pas une entorse à
  l'ordre de **D4** : c'est une coque **de développement**, qui sert la stack locale. Le lanceur
  (#640), l'installeur (#641), le premier lancement (#642) et les mises à jour (#644) restent en
  Phase 9, dans leur ordre.

> ⚠ **« La veille de celle de la Phase 9 » n'est plus vrai depuis le 2026-09-19.** La Phase 9 a
> reculé au **2028-02-16**, pour laisser passer devant elle « L'équipe sur mesure » (section
> suivante). L'argument qui a fait passer l'atelier devant la Phase 9 est le même, et
> l'ordre entre l'atelier et la Phase 9 ne change pas.

> **Tickets : les cinq milestones sont découpés**, comme la vague front et pour la même raison —
> ils portent sur un produit et un outillage qui **existent**, il n'y a rien à attendre pour les
> découper. Même patron : un **parent de suivi** par chantier, qui porte la checklist ordonnée et
> ne se ferme que toutes cases cochées, et des lots mergeables un à un sur `main`, les lots marqués
> **« (parallèle) »** étant prenables en même temps. Les échéances sont des repères de
> planification, comme partout ailleurs dans ce document.

---

## « L'équipe sur mesure » — un jalon né d'une idée (2026-09-19)

Ce jalon n'est né ni d'un cadrage de phase ni d'une revue d'usage : il vient d'une **idée exposée
en conversation**, instruite par [`/idee`](../.claude/commands/idee.md) (#1013) et consignée par
#1044. Comme les chantiers nés de l'usage, il ne prend **pas de numéro de phase**. Le numéro 10
reste réservé.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **L'équipe sur mesure — chaque projet s'outille et recrute ses agents** | Voir le détail ci-dessous | 2028-01-05 | **#1022** ; **#1019** — 5 lots (#1023–#1027) ; **#1020** — 7 lots (#1029–#1035) ; **#1021** — 7 lots (#1037–#1043) |

Le contenu du jalon, en quatre points :
- **Un répertoire commun des projets**, rempli par défaut et modifiable, où naît un projet neuf. Un projet existant se choisit en parcourant soi-même.
- **L'outillage d'abord.** La première étape de tout projet est son **outillage universel** (AGENTS.md, Agent Skills, scripts) : recommandé par l'analyse d'un projet existant, choisi par l'utilisateur pour un projet neuf, généré dans son dossier et lu par nos agents.
- **Aucun agent figé.** L'équipe de chaque projet est **dérivée de son analyse** (rôles, instances, playbooks, skills, autorisations), puis validée par l'utilisateur.
- **Autonomie sous arbitrage.** Tout agent **demande** quand il le faut et **tranche seul** le reste, en le consignant.

**Deux décisions tombent, à la demande explicite de la personne**, et une note les écrit :
[docs/37](./37-decision-equipe-sur-mesure.md).
- Les agents cessent d'être une ressource du poste. Cela renverse [docs/05 §2.0](./05-interface-control-tower.md) et le « 6 agents par défaut » de la Phase 2.
- « Personne ne répond en cours de tâche » tombe : le socle des playbooks, [docs/04 §1.2](./04-specifications-agents.md).

Trois choses **ne bougent pas** :
- [docs/32](./32-decision-cran-orchestrateur.md) : aucune IA ne juge l'appel d'outil d'une autre ;
- EF-08 : sans réponse, un acte sensible est refusé ;
- [docs/34 §4.6](./34-decision-agent-cli-tiers-acp.md) : la configuration ambiante reste fermée.

**Ordre des chantiers.** Le répertoire des projets est indépendant. La **question** vient d'abord, parce que l'outillage d'un projet neuf et l'équipe proposée **se demandent** à l'utilisateur. L'**outillage** vient ensuite, puis l'**équipe**, qui branche les skills que l'outillage a générés. Les trois parents sont en `prio::haute`, créés dans cet ordre, et `queue.sh` les tient donc dans cet ordre.

**Place dans la file**, sur le rail produit, où l'échéance *est* le rang :

| Jalon | Échéance |
| --- | --- |
| « L'atelier » | 2027-11-09 |
| **« L'équipe sur mesure »** | **2028-01-05** |
| « Avant l'installeur » *(ajouté le 2026-09-21, section suivante)* | 2028-01-26 |
| Phase 9 | 2028-02-16 (était 2027-11-10) |

- Le jalon vient **après « L'atelier »**, qui est en cours et qu'on ne double pas.
- Il passe **devant la Phase 9**, pour l'argument de la Phase 9 elle-même : on n'empaquette pas une cible mouvante (§4.8 de docs/24). La création d'un projet et le modèle d'agents changent ici : ils changent **avant** l'installeur, pas pendant.
- #938, le sélecteur natif et le glisser-déposer d'un dossier, passe en `prio::haute` : il rend direct le parcours d'un projet existant.
- #642, le premier lancement, est l'endroit où proposer le répertoire des projets.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C5, dans les mots de la demande). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce
> résumé.

---

## « Avant l'installeur » — les réserves levées avant l'empaquetage (2026-09-21)

Ce jalon est né d'une demande du 2026-09-21, instruite par [`/idee`](../.claude/commands/idee.md)
et consignée par #1113 : *« les réserves doivent passer devant l'installeur »*. Comme « L'équipe sur
mesure », il ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Avant l'installeur — les réserves levées** | Les réserves des verdicts de « L'atelier » et de « L'équipe sur mesure », et trois constats du retex du 2026-09-11 | 2028-01-26 | 14 tickets indépendants, sans parent de suivi |

**Son contenu : ce qui était rangé en Phase 9 derrière l'installeur.** Les deux verdicts du
2026-09-21 ont rangé leurs réserves au milestone courant du rail produit, comme le veut
`/milestone-verdict`. Leurs jalons étant soldés, ce milestone courant était la Phase 9. Le plan de
`queue.sh` y plaçait l'installeur #641 au **rang 4**, et ces 14 tickets aux **rangs 8 à 21**.
- **Verdict de « L'atelier »** : R1 → #1106 (la colonne ne porte pas les gestes du fil), R2 → #1107,
  R3 → #1108, R4 → #1109 ; ses relevés hors critères → #1110, #1111, #1112.
- **Verdict de « L'équipe sur mesure »** : R3 → #1101, R4 → #1102, R7 → #1104 ; son relevé hors
  critères → #1105.
- **Retex du 2026-09-11** : G6 → #939 (le produit parle le dépôt), G7 → #940 (la visite guidée),
  G9 → #942 (les amorces du chat).

**Pourquoi un jalon, et pas des priorités.** Dans un jalon, `queue.sh` trie par blocs. Les lots d'un
même parent restent **contigus** et prennent la **meilleure priorité** de leurs lots. À priorité
égale, le plus petit iid passe. Le bloc #637 est donc `haute` et part de #638 : il passe devant
toute réserve. Même avec tous ses lots en `basse`, il resterait devant les quatre réserves `basse`,
puisque `638 < 1105`. Il aurait fallu, en plus, remonter ces quatre-là. `prio::` n'aurait alors plus
rien dit : une élision manquante en `moyenne`, un trou de sécurité en `basse`. Entre jalons,
l'échéance **est** l'ordre, et c'est le seul levier honnête. Les réserves portent aussi leurs propres
critères, ceux des deux verdicts. Ce ne sont pas ceux de la Phase 9, qui sont d'installer, de lancer
et de mettre à jour.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « L'atelier » (soldé, verdict rendu) | 2027-11-09 |
| « L'équipe sur mesure » (soldé, verdict rendu) | 2028-01-05 |
| **« Avant l'installeur »** | **2028-01-26** |
| Phase 9 | 2028-02-16 (inchangée) |

- Il passe **devant la Phase 9**, pour l'argument de la Phase 9 elle-même : on n'empaquette pas une
  cible mouvante (§4.8 de docs/24). C'est la troisième fois que cet argument range un jalon devant
  elle, après « L'atelier » et « L'équipe sur mesure ». Le bilan de « L'atelier » l'avait nommé : un
  premier lancement (#642) montrerait la colonne repliée (R2), et une proposition de run qu'on ne
  tranche pas depuis la colonne (R1).
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**.
- Les deux jalons plus anciens n'ont plus de ticket ouvert. Il devient donc le **milestone courant**
  du rail produit. C'est lui que `/orchestrate` propose et que `/ticket-create` prend par défaut.
- **Aucune priorité n'a changé.** Dans le jalon, le plan suit l'ordre des verdicts : #1102 et
  #1106 (`haute`, R1 de l'atelier étant « la plus lourde »), puis huit tickets `moyenne`, puis
  quatre `basse`.
- Un effet de bord est assumé : #638, #639 et #640 passent eux aussi derrière les réserves dans un
  run, et restent démarrables à la main (section Phase 9, plus haut).

**Ce qui ne bouge pas.** Aucune décision n'est renversée. Les verdicts consignés de « L'atelier » et
de « L'équipe sur mesure » disent leurs réserves « suivies en Phase 9 ». On ne réécrit pas un
verdict rendu : elles sont maintenant suivies dans ce jalon, qui passe devant la Phase 9.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C4). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

> ⚠ **Un jalon s'est inséré derrière celui-ci le 2026-09-21** (#1134) : « Le niveau visuel »
> (2028-02-05), section suivante. Ce qui est écrit ici ne change pas : ce jalon reste devant, et son
> échéance n'a pas bougé.

---

## « Le niveau visuel » — une direction choisie, un écran étalon (2026-09-21)

Ce jalon est né d'une demande du 2026-09-21, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1134 : *un processus de conception qui produise un design « vraiment
satisfaisant »*, et non plus un design mesuré contre VS Code, GitHub et GitLab. Comme les jalons
nés d'une idée, il ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Le niveau visuel — une direction choisie, un écran étalon** | Trois directions poussées rendues sur le tableau de bord, choisies par une personne, figées dans le socle et dans un écran étalon | 2028-02-05 | **#1124** — 4 lots (#1125–#1128), plus des lots de propagation créés après le choix |
| *Outillage de la forge* (jalon existant, rail outillage) | Une bibliothèque de références, la veille et le regard neuf qui partent de l'étalon, le regard de la personne par jalon | 2027-09-15 | **#1129** — 4 lots (#1130–#1133) |

**Le constat, mesuré.** Sur les 21 veilles consignées des tickets #925 à #1107, les références sont
GitHub (~120 mentions), VS Code (46), Vercel (42), Grafana (37) et GitLab (21), contre Linear (5)
et Cursor (5). Ce sont souvent des pages de doc lues, pas des interfaces vues. Trois causes :
- on cite ce qui est **public sans connexion** ;
- la veille était conçue pour **ne pas chercher de niveau** (docs/30 §6.1) ;
- **personne ne porte le goût** depuis que les runs tranchent seuls (#1009).

**Le contenu, en deux chantiers.** La **structure** d'un écran garde sa veille par ticket. La
**qualité visuelle** se choisit **une fois, par une personne** :
- **#1124 (produit)** : trois directions poussées, dont une audacieuse, sur le tableau de bord dans
  son shell ; la personne choisit (#1125) ; la direction entre dans le socle (#1126) ; le tableau de
  bord devient l'**écran étalon** (#1127) ; tests + doc (#1128) ;
- **#1129 (outillage)** : une bibliothèque de références versionnée, choisie par une personne,
  y compris derrière une connexion (#1130) ; la veille et le regard neuf partent de l'étalon et de
  la bibliothèque, le dehors en dernier (#1131) ; le regard de la personne par jalon, dont les
  verdicts deviennent des précédents (#1132) ; tests + doc (#1133).

**Une décision tombe, à la demande de la personne**, et une note l'écrit :
[docs/39](./39-decision-niveau-visuel-choisi.md). C'est [docs/30 §6.1](./30-cible-visuelle-control-tower.md),
« pas de nouvelle identité » (et le verdict du banc, §1.6). Les **valeurs** du socle se rouvrent une
fois.

Ne bougent pas :
- les **mécanismes** du socle (tokens sémantiques, primitives, trois places, forme + couleur, AA) ;
- « aucune identité nouvelle » à l'échelle d'un ticket, qui désigne désormais la direction retenue ;
- #1009, nuancé mais pas renversé : un run tranche toujours seul, mais contre l'étalon.

**Hors des runs, et c'est voulu.** #1125 attend une personne. #1131 et #1132 écrivent sous
`.claude/`. Les trois naissent **assignés** (#621) et se démarrent à la main. #1125 n'attend pas son
tour dans la file : il peut commencer maintenant.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « L'équipe sur mesure » (soldé, verdict rendu) | 2028-01-05 |
| « Avant l'installeur » | 2028-01-26 |
| **« Le niveau visuel »** | **2028-02-05** |
| Phase 9 | 2028-02-16 (inchangée) |

- **Derrière « Avant l'installeur ».** Ses réserves sont indépendantes de la direction. Placé
  devant, ce jalon deviendrait courant alors que son premier lot attend une personne, et un run n'y
  trouverait rien à prendre.
- **Devant la Phase 9**, pour l'argument de la Phase 9 elle-même : on n'empaquette pas une cible
  mouvante (§4.8 de docs/24). Le premier lancement (#642) et l'installeur (#641) montreraient un
  niveau visuel sur le point de changer. C'est la quatrième fois que cet argument range un jalon
  devant elle.
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**, et
  **aucune priorité** existante non plus.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C5). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

> ⚠ **Un jalon s'est inséré devant celui-ci le 2026-09-21** (#1153) : « Les scénarios de référence »
> (2028-01-30), section suivante. La décision de ce jalon (docs/39) tient et son échéance n'a pas
> bougé ; il passe simplement derrière. #1125 reste démarrable à la main. Le chantier outillage
> #1129 est **différé** par le gel du rail outillage (`prio::basse`), et se rejuge à sa levée.

> ⚠ **Un second jalon s'est inséré devant celui-ci le 2026-09-21** (#1169) : « Rien de figé »
> (2028-02-02), plus bas. La fonction passe avant le poli, et l'on n'habille pas une capacité qui va
> changer. L'échéance de ce jalon n'a pas bougé.

> ⚠ **Ce jalon passe devant le 2026-10-02** (#1416, [docs/46 §2.3](./46-decision-un-projet-se-concoit-en-phases.md)) :
> échéance 2028-02-05 → 2028-02-07 → **2028-02-01**. La personne : *« simple ne signifie pas
> design bas de gamme »*.
> - La direction se choisit **avant** « Maestro simple » et « Le mode conception », qui se
>   construisent dedans.
> - Les directions se poussent sur l'**accueil simplifié** et une **slide « Le produit »**, dans la
>   structure de l'esquisse validée (#1125 recadré).
> - L'accueil devient l'étalon (#1411). Cela absorbe #1127.
>
> Détail dans la section « Le mode conception », plus bas.

---

## « Les scénarios de référence » — le produit fait ce qu'on lui demande (2026-09-21)

Ce jalon est né d'une demande du 2026-09-21, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1153 : *« on n'avance pas du tout, on fait du sur-place »*. Il a été
confirmé par un « go » sur quatre recommandations, avec pour objectif *un résultat de qualité et un
rythme accéléré*. Comme les jalons nés d'une idée, il ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Les scénarios de référence — le produit fait ce qu'on lui demande** | Quatre scénarios joués de bout en bout avec le vrai modèle, qui conditionnent le bouclage d'un jalon produit ; une action simple qui s'exécute | 2028-01-30 | #1148 et #1149, indépendants et **sans parent** ; #1146 dans « Avant l'installeur » |
| *Outillage de la forge* (jalon existant, rail outillage) | Trois allègements du processus, première exception au gel | 2027-09-15 | #1150, #1151, #1152 (nés assignés : ils écrivent sous `.claude/`) |
| *Outillage de la forge* (ajout du 2026-09-23, #1239) | Le flux d'un ticket exerce ce qu'il livre et cesse de payer ce qui ne trouve rien, **exclu du gel** | 2027-09-15 | #1240 → #1241 → #1242 → #1243 → #1244 → #1245, `prio::haute`, nés assignés |
| *Les scénarios de référence* (ajout du 2026-09-21, #1169) | Le mode démo quitte le dépôt ; le produit se vérifie sur le réel | 2028-01-30 | **#1156** — 5 lots (#1164–#1168) |

**Le constat, mesuré.** Sur les 158 tickets fermés en septembre :
- 23 % touchaient l'outillage de la forge ;
- 22 % étaient des finitions d'interface ;
- 7 % des « veilles à jouer » ;
- 10 % des lots « tests + doc », roadmaps et cadrages ;
- 37 % des capacités ou des bugs du produit.

Le produit n'a été essayé en vrai qu'une fois en six semaines (retex du 2026-09-11). Dix jours plus
tard, le même geste échoue sur un projet antérieur à #1042 (#1146), sans qu'aucun bilan l'ait vu.
La démonstration est dans [docs/40](./40-decision-rythme-et-scenarios-de-reference.md).

**Le contenu :**
- **#1148 (produit)** : un banc (`python -m maestro.scenarios`) joue quatre scénarios par la porte
  d'entrée réelle, le fil de l'orchestrateur, et rend un verdict par scénario (coût, durée, run).
  S1 vider un dossier, S2 créer une petite application, S3 reprendre un projet existant sans équipe,
  S4 « pourquoi le run a échoué ? ». Il n'est pas en CI : il coûte du vrai modèle.
- **#1149 (produit)** : une action simple sur le projet s'exécute comme **une** tâche. Plus
  d'utilitaire écrit pour « vider le dossier », plus de plancher de 3 tâches, plus de tâche humaine
  quand l'accord nomme déjà l'acte. C'est la pièce de S1.
- **#1146** (« Avant l'installeur », premier de la file) : un projet sans équipe ne paie plus pour
  échouer. Le fil lui propose son équipe au lieu d'un run, on la valide d'un geste, puis le run
  demandé aboutit. C'est la pièce de S3. Dire pourquoi un run a échoué est une autre capacité :
  #1157, la pièce de S4.
- **#1150 (outillage)** : un ticket porte une capacité visible **et ses tests**. Il n'y a plus de lot
  final « tests + doc » par défaut.
- **#1151 (outillage)** : la veille, les variantes et le regard neuf sont réservés aux tickets qui
  **décident** d'un écran. Les autres gardent leur relecture visuelle, jugée par la session.
- **#1152 (outillage)** : `/milestone-bilan` joue les scénarios, et un rouge interdit un GO. À
  démarrer après #1148.

> ⚠ **Les scénarios figés sont renversés le 2026-11-03** ([docs/52](./52-decision-l-exercice-construit-remplace-les-scenarios-figes.md),
> section « Plus de scénarios figés ») : le bilan construit ses exercices à partir des critères de
> sortie du jalon (#1571), et S1 à S12 se retirent (#1572). La règle de #1152 tient : une épreuve
> rouge interdit le GO.

**Le gel du rail outillage, jusqu'au 2026-10-12.**
- **Ce qui passe** : #1150, #1151, #1152, et les pannes qui bloquent réellement le travail. Un
  incident de forge qui ne bloque pas se note, il ne devient pas un chantier.
- **Ce qui passe aussi, depuis le 2026-09-23** (#1239, décision de la personne) : les six tickets
  du flux d'un ticket, #1240 à #1245, en `prio::haute`. Chaque critère se clôt sur une preuve
  exercée ; l'implémentation a une méthode ; le filet local et la relecture visuelle cessent de
  payer ce qui ne trouve rien ; le temps loggé est mesuré ; les commandes de clôture maigrissent.
  Les mesures et l'ordre sont dans [docs/40 §6](./40-decision-rythme-et-scenarios-de-reference.md).
- **Ce qui est différé, pas abandonné** : #1052 (le plan d'un run traverse les jalons, 6 tickets) et
  #1129 (bibliothèque de références, regard de la personne par jalon, 5 tickets). Tous deux passent
  en `prio::basse`.
- **Ce qui est abandonné**, sur décision de la personne : deux veilles satellites dont les tickets
  sources étaient fermés, #1141 et #1117.

**Des décisions tombent, à la demande de la personne**, et
[docs/40](./40-decision-rythme-et-scenarios-de-reference.md) les écrit :
- le lot final « tests + doc » (docs/10 §5.1) ;
- la veille, le ticket satellite et le regard neuf sur toute surface visible (docs/30 §5.2 à §5.4,
  §5.8) ;
- le plancher de 3 tâches (ticket #6).

Ne bougent pas :
- #1009, pour les tickets qui décident d'un écran ;
- le merge vérifié ;
- les sub-issues.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « L'équipe sur mesure » (soldé, verdict rendu) | 2028-01-05 |
| « Avant l'installeur » (reste #1146) | 2028-01-26 |
| **« Les scénarios de référence »** | **2028-01-30** |
| « Le niveau visuel » | 2028-02-05 (inchangée) |
| Phase 9 | 2028-02-16 (inchangée) |

- **Derrière « Avant l'installeur »**, parce qu'il n'y reste que #1146, qui est justement la pièce
  du scénario S3. Il passe donc en premier.
- **Devant « Le niveau visuel »** : la fonction avant le poli. On ne fige pas l'écran étalon d'un
  produit dont les parcours de base ne tiennent pas. #1125, le choix d'une direction par la personne,
  reste démarrable à la main.
- **Devant la Phase 9**, pour l'argument de la Phase 9 elle-même : on n'empaquette pas une cible
  mouvante (§4.8 de docs/24).
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**.

Sur le rail outillage, « Outillage de la forge » reste le jalon courant. #1150, #1151 et #1152 y
sont en `haute`, et les deux chantiers différés en `basse` : les allègements passent devant tout.

**Le mode démo quitte le dépôt** (ajout du 2026-09-21, #1169). *« À partir de maintenant, supprime
le mode démo. Tous les tests seront faits sur la version réelle de Maestro. »* Le jalon gagne un
critère **C5** et le chantier **#1156**, qui s'appuie sur le banc #1148. On remplace d'abord, on
supprime ensuite :
- **#1164** : une stack réelle par copie de travail, isolée, et l'état d'un vrai passage du banc qui
  se rouvre par l'API réelle ;
- **#1165, #1166, #1167** (parallèles, nés assignés, ils écrivent sous `.claude/`) : la relecture
  visuelle, les captures et films de présentation, les skills et textes de vérification passent à
  la vraie stack ;
- **#1168** : `demo.py`, `fixtures.py`, `start.sh --demo`, `maestro-controltower-demo` et
  `maestro-demo` quittent le produit.

La personne a arbitré deux points : les tests unitaires **gardent leurs doubles**, et l'écran peuplé
vient de **l'état du dernier vrai passage du banc**, rejoué à la demande. La démonstration est dans
[docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md).

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C5). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

---

## « Rien de figé » (2026-09-21)

Ce jalon est né d'une demande du 2026-09-21, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1169. La personne venait de créer un projet qu'aucune des quatre natures
du questionnaire d'outillage ne décrivait (#1147) :

> *« Maestro n'est pas un outil qui impose et bride. Rien ne doit être figé, supposé, fixe,
> statique… L'outil doit être intelligent. Ce projet sera vendu, c'est un projet professionnel. »*

Comme les jalons nés d'une idée, il ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Rien de figé — Maestro comprend le projet, propose, vérifie** | Un projet de n'importe quelle sorte se crée ou s'importe sans entrer dans une case : le modèle le comprend, propose son outillage et son équipe, se laisse corriger en langage naturel, et vérifie en l'exécutant ce qu'il écrit. Depuis le 2026-09-24, il **naît dans la conversation** | 2028-02-02 | **#1155** — 7 lots (#1158, #1147, #1159, #1294, #1160, #1161, #1162) ; **#1163**, sans parent ; retour `p3` : **#1290**, **#1291**, **#1292**, **#1293**, **#1295**, sans parent |

**Le constat.** Les premières minutes d'un projet, son outillage puis son équipe, passaient par des
fonctions pures appliquées à des tables fermées. Le modèle en était écarté à dessein, alors qu'il
tient déjà le fil de conversation où ces questions se posent :
- un questionnaire à options figées, sans réponse libre ;
- des commandes par langage écrites sans jamais être exécutées ;
- une détection par extensions ;
- cinq gabarits de rôle retenus par des règles fixes.

L'inventaire est dans [docs/41 §2](./41-decision-maestro-juge-il-ne-bride-pas.md).

**Le contenu :**
- **#1158** (parallèle) : un projet existant se comprend en le lisant. Les tables de détection
  deviennent des indices, jamais un plafond.
- **#1147** (parallèle, périmètre redéfini) : un projet neuf se décrit avec les mots de la personne.
  Les questions ne portent que sur un vrai manque, les options sont générées pour ce projet, une
  réponse libre reste toujours possible.
- **#1159** (parallèle) : l'équipe se propose pour le besoin réel, quel que soit le rôle, et se
  corrige en langage naturel.
- **#1160** : ce que Maestro écrit dans un projet est **vérifié en l'exécutant**. C'est la pièce qui
  concilie « ce qui n'est pas vérifié n'est pas cité » avec l'intelligence demandée.
- **#1161** : l'outillage proposé se corrige en langage naturel, sur les deux chemins.
- **#1162** : le banc des scénarios de référence joue un projet qu'aucune liste ne prévoyait, en
  création et en import. C'est la pièce du bouclage (C4).
- **#1163** : les sources d'un brief se lisent quel qu'en soit le format.

**Une décision tombe, à la demande de la personne**, et
[docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md) l'écrit : *Maestro juge, il ne bride pas*.
Elle renverse le questionnaire borné et sans modèle (docs/38, #1031), les tables de détection
(#1030) et l'équipe dérivée par des règles (docs/37, #1039).

Ne bougent pas :
- les garde-fous (secrets, frontière d'écriture, diff à valider, arbitrage des actes) ;
- l'analyse qui n'exécute rien ;
- le `recommander` commun aux deux chemins.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Avant l'installeur » (reste #1146) | 2028-01-26 |
| « Les scénarios de référence » | 2028-01-30 |
| **« Rien de figé »** | **2028-02-02** |
| « Le niveau visuel » | 2028-02-05 (inchangée) |
| Phase 9 | 2028-02-16 (inchangée) |

- **Derrière « Les scénarios de référence »** : le banc est l'instrument de mesure de ce jalon (#1162
  en est un scénario), et le retrait de la démo s'appuie sur lui.
- **Devant « Le niveau visuel »** : la plainte porte sur les fonctionnalités, et l'on n'habille pas
  une capacité qui va changer.
- **Devant la Phase 9**, pour l'argument de la Phase 9 elle-même : on n'empaquette pas une cible
  mouvante (§4.8 de docs/24).
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**. #1147
  est passé de `moyenne` à `haute` en rejoignant ce jalon.

### Le retour d'expérience `p3` (2026-09-24)

Le 2026-09-24, la personne crée le projet `p3` et y lance plusieurs runs : refaire la maquette et le
site vitrine d'un kombucha. Elle rend dix constats, tous notés KO, avec captures. L'instruction
[`/idee`](../.claude/commands/idee.md) (#1013) les a consignés par #1300. Chaque cause a été établie
dans le code et **vérifiée sur l'état réel** des runs, lu par l'API.

> *« Moi, j'aurais préféré que le démarrage d'un projet commence dans le chat, en interactif : le chat
> me pose des questions, me propose des choix, et au fur et à mesure on peut générer l'outillage.
> Donc une conversation intelligente, pas des choix proposés au début. »*

**Ce qui entre dans ce jalon :**
- **Trois bugs**, rangés ici pour être pris en premier, comme #1277 à #1280. Ils font paraître chaque
  run cassé :
  - **#1290** : un run fini restait « En cours » dans sa vue, et le fil montrait la carte du run
    d'avant. L'événement de fin de run partait **sans projet**, et la diffusion par projet l'écartait ;
  - **#1291** : les checklists restaient à « 0/N · relevé incomplet ». Le CLI embarqué par le SDK
    ne monte plus `TodoWrite` par défaut, il le remplace par `TaskCreate`/`TaskUpdate`, et les agents
    n'avaient plus d'outil pour cocher. La checklist devient un **verbe de Maestro**
    (`tenir_checklist`), qui ne dépend d'aucun outil du CLI (docs/44), et S2 garde N/N sur le banc ;
  - **#1292** : le jeton d'API s'écrivait en clair dans le journal d'accès.
- **Le démarrage et la création** :
  - **#1293** : chaque démarrage arrive sur le choix du projet, « Reprendre » en tête, conversation
    ouverte. L'« ancienne Control Tower » était l'effet de réglages retenus par le profil de la coque
    (projet retenu, colonne fermée), pas un vieux build ;
  - **#1294**, nouveau lot 4/7 de #1155 : un projet **naît dans la conversation**. L'orchestrateur
    comprend ce qu'on veut faire, propose nom, dossier et versionnement, et le déclare sur accord ;
  - **#1161**, recadré, lot 6/7 : l'outillage **se construit dans la conversation**, pièce par
    pièce, chaque pièce sur accord, et se corrige en langage naturel ;
  - **#1295** : un projet n'a qu'un `AGENTS.md`. Un pont ne s'écrit que pour un client utilisé qui ne
    le lit pas nativement (Claude Code le lit depuis sa v2.1.277). **Livré** : les clients du poste
    avec leur version, et ceux que la conversation nomme ; un pont écarté dit pourquoi (docs/38 §3.2).
- Le jalon gagne un critère **C5** : *un projet naît dans la conversation, et son outillage s'y écrit
  au fur et à mesure, chaque pièce sur accord.*

**Ce qui va au jalon « Le run tient parole »** (2028-02-03), qui tient la parole du run sur ce qu'il
montre et sur sa façon d'exécuter :
- **#1297** : les flèches du pipeline se lisent. Une légende dit qu'une flèche est une
  **dépendance** et ce que dit sa couleur, une dépendance redondante s'estompe (renversé par
  **#1393** : elle n'est plus dessinée, et les éventails se regroupent en troncs), et aucune flèche
  ne passe sous une carte ;
- **#1298** : le run dit pourquoi ses tâches passent une à une (projet non versionné, un seul agent,
  chaîne de dépendances), et propose de versionner le projet ;
- **#1299** : les tâches indépendantes tournent de front. Le plan les dégage, et un agent en prend
  plusieurs sur un projet versionné.

**L'ordre dans #1155** : #1147 (en cours) → #1294 → #1160 → #1161 → #1162.
- #1294 passe **devant #1160**, parce que c'est ce que la personne a demandé, et que #1160 n'en
  dépend pas.
- #1294 réutilise le moteur de questions de #1147. #1161 réutilise la vérification par l'exécution
  de #1160.
- #1293, #1295 et les trois bugs sont indépendants les uns des autres.

**Des décisions tombent, à la demande de la personne**, et
[docs/43](./43-decision-un-projet-nait-dans-la-conversation.md) les écrit :
- le projet actif n'est plus relu au démarrage ([docs/05 §2.0.1](./05-interface-control-tower.md)) ;
- l'outillage n'est plus une étape de formulaire ([docs/37 §4 point 6](./37-decision-equipe-sur-mesure.md),
  [docs/38 §8](./38-decision-outillage-universel-du-projet.md)) ;
- les deux ponts ne s'écrivent plus d'office ([docs/38 §3.2](./38-decision-outillage-universel-du-projet.md)).

Ne bougent pas :
- le garde-fou « une tâche à la fois » d'un projet non versionné (#839) ;
- rien ne s'écrit sans accord ;
- la frontière d'écriture ;
- le `recommander` commun aux deux chemins.

**Le gel du rail outillage est maintenu jusqu'au 2026-10-12.** La personne demandait de le lever si
c'était recommandé, et ce ne l'est pas :
- les dix constats sont du produit, et aucun ticket d'outillage ouvert n'y répond (#1052 et #1129
  différés, #1060, #1008, #1218, #985) ;
- la voie d'exception reste ouverte : une panne qui bloque le travail passe, comme #1239 ;
- le gel ne vise que l'outillage **de la forge**. L'outillage que Maestro écrit dans un projet est du
  produit, et n'a jamais été gelé.

Un incident d'outillage relevé en chemin **est noté**, pas ticketé : le skill `control-tower` dit
encore que le verrou de la coque vaut « pour le poste », alors que #1275 le borne à la copie. Il ne
bloque rien.

**Place dans la file** : inchangée. Les tickets rejoignent des jalons existants, et **aucune échéance
n'a bougé**.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C5). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

---

## « Indépendant du modèle » (2026-09-24)

> Cette section précède « Le fil, un vrai interlocuteur » dans le fichier, par commodité de relecture.
> Son rang dans la file est celui de son échéance, dit plus bas.

Ce jalon est né le 2026-09-24. La checklist de chaque tâche restait à 0/N parce que Maestro la
lisait dans un outil interne du CLI Claude, que celui-ci avait remplacé (#1291). La personne :

> *« Il faut que tu t'en souviennes stp. Maestro est indépendant du modèle et des outils externes.
> Analyse si on a d'autres dépendances. »*

La règle est inscrite dans [CLAUDE.md](../CLAUDE.md) et écrite par
[docs/44](./44-decision-maestro-possede-ses-contrats.md) (#1315). Comme les jalons nés d'une idée,
celui-ci ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Indépendant du modèle — un agent travaille avec n'importe quel fournisseur, Maestro possède ses contrats** | Un agent sur un fournisseur autre que Claude travaille dans son projet, sous les mêmes garde-fous. Ce que Maestro observe ou impose à ses agents passe par ses propres contrats, et une montée de version du CLI Claude ne casse rien en silence. Le fournisseur choisi pour un agent est honoré, ou le run dit pourquoi | 2028-02-04 | **#1307**, 4 lots en séquence (#1308, #1309, #1310, #1311) ; **#1305**, **#1306**, **#1312**, sans parent |

**Le constat** (analyse du 2026-09-24, en lecture seule, détail dans
[docs/44 §2](./44-decision-maestro-possede-ses-contrats.md)) :
- **L'orchestration est déjà indépendante.** Le fil, le planificateur, le classifieur, le récit et
  l'outillage passent tous par l'abstraction des fournisseurs.
- **Le travail des agents, lui, dépend de Claude.** Seul l'adaptateur Claude sert l'exécution avec
  outils. Le vocabulaire des outils est celui du CLI Claude Code. Le point de contrôle des outils
  est un hook de ce CLI. Des pannes sont reconnues à leur texte. Le fournisseur choisi pour un agent
  est ignoré, et un agent sans outils retombe en silence sur du texte.

**Le contenu :**
- **#1307**, parent, 4 lots **en séquence** (chacun bâtit sur le précédent) :
  - **#1308** : permissions, portée, frontière, équipes et playbooks parlent le vocabulaire de
    Maestro. L'adaptateur Claude traduit ;
  - **#1309** : un agent sur un fournisseur compatible OpenAI travaille dans son projet. Maestro
    sert ses outils et conduit la boucle, sous les mêmes garde-fous ;
  - **#1310** : les serveurs MCP d'un agent se montent par un client MCP de Maestro ;
  - **#1311** : un fournisseur se configure et s'éprouve depuis les Paramètres, et un scénario de
    référence joue un agent non-Claude. C'est le lot qui **décide d'un écran**.
- **#1306** (bug) : le fournisseur choisi pour un agent est honoré, et aucun repli texte n'est muet.
- **#1305** (bug) : les pannes se lisent dans les champs typés. Le plafond de tours n'est plus
  reconnu depuis le SDK 0.2.159.
- **#1312** : le contrat de l'adaptateur Claude se vérifie à chaque montée de version.

**Rangés ailleurs, et pourquoi :**
- **#1291** (la checklist devient un verbe de Maestro) et **#1304** (le point de contrôle ferme par
  défaut, `Grep`/`Glob` confrontés au périmètre) restent au jalon courant, « Rien de figé ». Le
  premier fait paraître chaque run cassé, le second est un garde-fou de secrets qui ne tient pas.
- **#1313** (le serveur MCP navigateur à version connue) va à la Phase 9 : c'est un sujet
  d'installation.
- Des notes sur **#1279** (processus qui survivent à leur tâche), **#1270** (la liste des modèles
  recopiée) et **#641** (la coque passe par `bash` ; Redis, donc Docker, par défaut).

**La voie retenue est une boucle et des outils possédés par Maestro.** Brancher des agents CLI tiers
par ACP ([docs/34](./34-decision-agent-cli-tiers-acp.md)) remplacerait une dépendance à un outil
par une autre, et reste une option d'adaptateur. L'adaptateur Claude, par le SDK, reste de premier
rang : c'est lui qui sert l'abonnement.

**Une décision tombe**, et [docs/44](./44-decision-maestro-possede-ses-contrats.md) l'écrit :
- elle renverse le `fournisseur` déclaratif de [docs/04 §4](./04-specifications-agents.md) ;
- elle sort l'exécution outillée hors Claude du « différé » de
  [docs/37](./37-decision-equipe-sur-mesure.md) et d'« Au-delà ».

Ne bougent pas : les garde-fous, l'abonnement Claude, et les standards ouverts (MCP, git,
`AGENTS.md`).

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Rien de figé » | 2028-02-02 (inchangée) |
| « Le run tient parole » | 2028-02-03 (inchangée) |
| **« Indépendant du modèle »** | **2028-02-04** |
| « Le niveau visuel » | 2028-02-05 (inchangée) |
| Phase 9 | 2028-02-16 (inchangée) |

- **Derrière « Rien de figé » et « Le run tient parole »** : ce que la personne voit cassé aujourd'hui
  passe d'abord, et les deux bugs qui pressent (#1291, #1304) sont déjà au jalon courant.
- **Devant « Le niveau visuel »** : l'écran des fournisseurs (#1311) se choisit avant qu'on habille
  le produit.
- **Devant la Phase 9** : on n'empaquette pas un produit dont le moteur ne sait agir qu'avec un
  fournisseur.
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C3). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

> ⚠ **Deux jalons passent devant celui-ci le 2026-10-02** (#1416) : « Maestro simple » et « Le mode
> conception ». Son échéance passe de 2028-02-04 à **2028-02-06**.
> - Rien de ce jalon n'en dépend.
> - La personne a dit la simplicité « très importante ».
> - L'écran de configuration d'un fournisseur (#1311) se posera directement dans l'architecture
>   simplifiée.
>
> La règle « Maestro possède ses contrats » ne bouge pas ; seul l'ordre change.

---

## « Le fil, un vrai interlocuteur » (2026-09-23)

Ce jalon est né d'un retour d'expérience de la personne, le 2026-09-22. Elle venait de demander à
Maestro, sur le projet `p1`, *« une petite animation du logo Maestro »* (run `96d0c3482649`).
L'instruction [`/idee`](../.claude/commands/idee.md) (#1013) l'a consigné par #1229 :

> *« Pour moi, il est prioritaire de traiter ces points, spécialement le chat : je veux que ce soit
> naturel. […] Je veux une refonte pour que le chat soit plus visuel — regarde ce qui est fait pour
> Claude Code, ChatGPT, etc. Il faut aussi surtout que le streaming fonctionne […] et que
> l'orchestrateur sache répondre à toutes les questions et soit au courant de tout. »*

Comme les jalons nés d'une idée, il ne prend **pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Le fil, un vrai interlocuteur — il sait tout, répond en direct, ne dérange que pour trancher** | Le fil de l'orchestrateur répond en direct et avec ses mots. Il lit le projet, ses runs et leurs livrables, et raconte la fin d'un run avec la façon de l'essayer, sous une forme de chat moderne choisie sur pièces. La personne n'y tranche que ce qui exige son arbitrage, où qu'elle soit. L'équipe s'ajuste au plan | 2028-01-31 | **#1221**, 4 lots en séquence (#1222, #1223, #1224, #1225) ; **#1226**, **#1227**, **#1228**, sans parent |

**Le constat.** Le journal du run et une carte du code l'ont établi le 2026-09-23 :
- **Le fil de l'orchestrateur ne streame pas.** Il rend un JSON `{verdict, objectif, reponse}` qu'il
  attend en entier, puis l'écrit d'un seul bloc. Seul le chat direct avec un agent streame
  ([docs/05 §2.9](./05-interface-control-tower.md), signalé).
- **L'orchestrateur n'a aucun outil**, et son contexte coupe le détail des tâches à 300 caractères.
  À « comment je fais pour tester l'animation ? », il a répondu que *« le détail est tronqué »* et
  qu'un README *« y a probablement été créé »*.
- **La fin d'un run n'écrit rien dans le fil** : ni ce qui a été produit, ni comment l'essayer. Et le
  code accole des **phrases gabarits** à la réponse du modèle.
- **14 validations Bash**, toutes approuvées, sur le propre travail d'un agent dans son projet :
  lancer, tester, créer ses dossiers, nettoyer ses caches.
- **Quatre tâches pour un seul développeur**, sans qu'aucun ajustement d'équipe ne soit proposé : la
  décomposition ne planifie qu'avec les compétences présentes.
- **Depuis une vue du run, trancher renvoie vers `/validations`**, sans chemin de retour.

**Le contenu :**
- **#1221**, parent du fil, 4 lots **en séquence**. #1222 et #1223 touchent le même appel au modèle,
  et #1225 retouche ce que #1223 et #1224 ont posé :
  - **#1222** : la réponse s'écrit en direct, y compris sur le fournisseur compatible OpenAI, et le
    code n'y accole plus de phrase gabarit ;
  - **#1223** : l'orchestrateur **lit**, en lecture seule, bornée à la racine du projet et à l'état de
    Maestro : le projet, ses runs, leurs livrables, les validations en attente et l'équipe réelle.
    Ce qu'il lit se voit dans le fil. Il reprend le critère 3 de #1159 ;
  - **#1224** : la fin d'un run se raconte dans le fil : ce qui a été produit, comment l'essayer, et
    les fichiers en liens. Un scénario de référence la joue ;
  - **#1225** : le fil se lit comme un chat moderne. C'est le lot qui **décide d'un écran** : veille
    sur Claude Code, ChatGPT et comparables, variantes, regard neuf. Il vient **en dernier**, pour
    être choisi sur le vrai contenu (#1167), et ne cherche aucune identité nouvelle : la direction
    reste l'affaire de « Le niveau visuel ».
- **#1226** (bug) : un agent d'une équipe proposée exécute son travail dans son projet sans attendre
  un humain. Ce qui sort du projet, ou détruit ce que la personne y a posé, lui revient toujours.
  C'est la ligne de politique que [docs/32 §8](./32-decision-cran-orchestrateur.md) prévoyait, pas
  un nouveau décideur.
- **#1227** : après la décomposition, l'équipe est confrontée au plan, et le rôle qui manque se
  propose dans le fil.
- **#1228** : une validation se tranche **sur place** depuis toute vue d'un run. La carte est
  partagée avec le tableau de bord, la cloche et, plus tard, le fil (#1183).

**Une décision tombe, à la demande de la personne**, et
[docs/42](./42-decision-equipe-ajustee-au-plan.md) l'écrit : **l'équipe s'ajuste au plan**, proposée
pendant le run et jamais recrutée sans accord. Elle renverse les deux dernières puces de
[docs/37 §3](./37-decision-equipe-sur-mesure.md). Ne bougent pas : un agent ne recrute jamais
(docs/31 §3.5), rien n'est recruté sans accord (#1040), le brief est validé avant la décomposition
(D5), et aucune IA ne juge l'appel d'outil d'une autre (docs/32).

**Ce que l'instruction a mis à jour sans l'ouvrir :**
- **#1183** (trancher depuis le fil, jalon « Le run tient parole ») passe de `moyenne` à `haute`, et
  réutilisera la carte de #1228 ;
- **#1181** garde le rôle manquant découvert **en cours** d'exécution, #1227 prenant le moment de la
  décomposition ;
- le critère 3 de **#1159** passe à #1223.

**Les risques nommés :**
- **#1223 sur un fournisseur sans outils.** `openai_compat` ne fait que du texte (§ « Au-delà »). Là,
  l'orchestrateur doit recevoir par son contexte ce qu'il ne peut pas lire, ou dire ce qu'il ne
  sait pas, jamais le deviner.
- **#1226 en écriture en place** (projet non versionné, docs/24 §2.4). Un `rm` y détruit sans fusion
  ni diff : la portée y est prudente.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Les scénarios de référence » (reste #1212 en cours, #1217) | 2028-01-30 |
| **« Le fil, un vrai interlocuteur »** | **2028-01-31** |
| « Rien de figé » | 2028-02-02 (inchangée) |
| « Le run tient parole » | 2028-02-03 (inchangée) |
| « Le niveau visuel » | 2028-02-05 (inchangée) |
| Phase 9 | 2028-02-16 (inchangée) |

- **Juste derrière « Les scénarios de référence »**, qui n'a plus que deux tickets, dont un en cours.
  C'est son banc qui mesurera le critère C8, joué sur le réel.
- **Devant tout le reste du rail**, parce que la personne l'a déclaré prioritaire.
- **Devant « Le niveau visuel »**, qui re-teintera un fil dont la structure aura été choisie. C'est
  l'argument qui avait placé « Rien de figé » devant lui : on n'habille pas une capacité qui va
  changer.
- Son échéance tombe **strictement entre** ses voisins : **aucune autre échéance n'a bougé**.

> ⚠ **Les critères de sortie du jalon sont dans sa description**, section `## Critères de sortie`
> (C1 à C8). C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

---

## « Le run tient parole » (2026-09-21)

Ce jalon est né le 2026-09-21 d'un balayage « rien de figé » du moteur, de l'API et de l'interface.
La personne avait demandé d'**anticiper le besoin** et de faire sauter les bridages. Il complète
« Rien de figé », qui porte les premières minutes d'un projet : celui-ci vise ce qui se passe
**pendant** un run, et ce que le fil sait **faire**. Comme les jalons nés d'une idée, il ne prend
**pas de numéro de phase**.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Le run tient parole — il vérifie, se rattrape, et le fil agit** | Une tâche n'est terminée qu'une fois vérifiée, un échec se rattrape au lieu de barrer la suite, et le fil agit sur les runs au lieu de seulement en proposer. Un run terminé se juge sur pièces, et Maestro le dit à la personne | 2028-02-03 | **#1177** à **#1185**, sans parent ; **#1281**, 3 lots (#1282 ∥, #1284 ∥, #1285) ; retour `p3` : **#1297**, **#1298**, **#1299**, sans parent |

**Le constat** (description du jalon) :
- un run déclare « Terminée » toute tâche qui rend quelque chose ;
- il s'arrête à la première panne ;
- il jette le travail en vol au plafond de dépense ;
- il échoue là où il pourrait proposer le prérequis qui manque ;
- le fil, seule porte d'entrée, ne sait que proposer un run.

**Le contenu d'origine**, neuf tickets sans parent :
- **#1177** : une tâche n'est « Terminée » qu'une fois ses critères vérifiés en l'exécutant, et un
  échec revient à son agent, preuve à l'appui ;
- **#1178** : une tâche en échec se rattrape. L'orchestrateur lit la cause, retente autrement ou
  redécoupe, et la suite du run repart ;
- **#1179** : l'orchestrateur met en pause, reprend, annule et relance un run depuis le fil ;
- **#1180** : le fil sait sur quel projet il travaille ;
- **#1181** : un prérequis qui manque en cours de run se propose dans le fil ;
- **#1182** : au plafond de dépense, le run se suspend et demande ;
- **#1183** : depuis le fil, on répond à la question d'un agent et on tranche une validation ;
- **#1184** : un accord tapé porte ses bornes, et une proposition vient avec son estimation ;
- **#1185** : un refus dit pourquoi, et l'agent repart de là.

**Ce que le retour d'expérience sur `p3` y a rangé** (#1300, détaillé dans la section « Rien de
figé ») : **#1297** (les flèches du pipeline se lisent), **#1298** (le run dit pourquoi ses tâches
passent une à une) et **#1299** (les tâches indépendantes tournent de front).

### Le bilan d'un run terminé, sur pièces (2026-09-24)

Le chantier est né d'un run réel, instruit par [`/idee`](../.claude/commands/idee.md) (#1013) et
consigné par #1286. Le 2026-09-24, la personne a fait surveiller le run `3fe501fc0878` (projet
`p3`, un site vitrine), puis a demandé si Maestro avait un moyen d'**auditer ses runs**. Il n'en
avait pas.

**Ce que le run a montré** :
- la maquette a échoué trois fois à l'identique, sur le plafond de flux du SDK (#1277), pendant que
  le moteur la tenait pour un aléa ;
- le **récit de fin** a recopié ce libellé, « échec transitoire », et a conseillé de relancer.
  Une relance aurait échoué de la même façon ;
- il a fallu une enquête à la main pour trouver #1277 à #1280, en croisant l'API, les transcripts
  des agents et un rejeu des commandes contre la portée : aucun écran n'en montrait rien.

La cause est dans le code. Le récit de fin est déjà un appel au modèle, mais il ne voit que le
dernier détail de chaque tâche, coupé à 300 caractères : ni les relances, ni les arbitrages, ni
l'usage. Et un appel laissé passer par le cran `auto` ne garde pas son acte dans le journal.

**Le contenu** — **#1281**, parent, trois lots :
- **#1282** (parallèle, livré le 2026-09-27) : le journal garde l'**acte** de chaque appel arbitré
  (outil et arguments, rédigés puis bornés), pas seulement son issue. Sans cette pièce, aucun bilan
  ne peut dire qu'un agent est sorti de son projet ;
- **#1284** (parallèle) : à la fin de tout run, Maestro rend un **bilan sur pièces** : ce qui a été
  livré, ce qui a failli et pourquoi, les actes sortis du projet ou accordés sans personne, la
  consommation sans résultat, et quoi changer. Chaque constat cite ses pièces, et un constat sans
  pièce est écarté. Le récit de fin s'y appuie ;
- **#1285** (après #1284) : la vue d'un run montre son bilan, chaque constat relié à ses pièces.
  C'est le lot qui **décide d'un écran**.

**Ce qu'il ne renverse pas**, sans note de décision puisqu'aucune décision ne tombe :
- **[docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md) est prolongé.** Le modèle lit les
  pièces du run, sans catalogue fermé de défauts connus. Et la vérification des pièces citées tient
  le rôle de « l'exécution vérifie ».
- **[docs/32](./32-decision-cran-orchestrateur.md) §b tient** : aucun modèle ne garde un modèle. Le
  bilan est rendu **après** le run. Il ne tranche aucun appel d'outil, ne change aucun cran,
  n'accorde ni ne refuse rien. Ce qu'il recommande, une personne le décide.
- **Les garde-fous restent où ils sont** : frontière d'écriture, portée « projet » (dont #1278
  corrige le jugement sous Windows), arbitrage des actes.
- Aucun document du domaine n'est rendu faux à ce stade : les lots réécrivent ce qu'ils changent.

**Les arbitrages rendus** :
- **une capacité du produit**, pas une commande de dépôt : c'est l'utilisateur de Maestro qui en a
  besoin, et le rail outillage est gelé jusqu'au 2026-10-12 ;
- le bilan est **automatique à la fin de chaque run**, parce qu'on ne demande pas un audit dont on
  ignore avoir besoin. Son coût est compté dans celui du run ;
- **pièces du journal seulement**, pas de transcript de fournisseur (vision agnostique). Ce qui
  manque au journal s'y ajoute (#1282).

**Différé** :
- les suites du bilan jouées depuis le fil (relancer une tâche corrigée, ajouter un outil à un
  agent) attendent #1179 et #1181 ;
- le journal au-delà de 200 événements reste à instruire. #1284 lit le journal durable, pas une
  projection plafonnée.

**Les voisins** : #1178 diagnostique un échec **pendant** le run pour agir, le bilan juge le run
entier **après coup**. Quand les deux existeront, le bilan lira le diagnostic de #1178 comme une
pièce au lieu de le refaire. Les quatre défauts trouvés en surveillant le run de `p3` sont rangés
dans « Rien de figé » : #1277 (livré le 2026-09-24) et #1278 en `haute`, #1279 et #1280 en
`moyenne`. #1291 (les agents n'avaient plus d'outil pour cocher leur checklist) explique un constat
que le bilan aurait relevé sur ce même run.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Le fil, un vrai interlocuteur » | 2028-01-31 |
| « Rien de figé » | 2028-02-02 |
| **« Le run tient parole »** | **2028-02-03** (inchangée) |
| « Le niveau visuel » | 2028-02-05 |
| Phase 9 | 2028-02-16 |

- **Derrière « Rien de figé »** : un projet se comprend et s'outille avant que ses runs ne tiennent
  parole.
- **Devant « Le niveau visuel »**, pour l'argument qui y a placé les jalons précédents : on
  n'habille pas une capacité qui va changer.
- **Le bilan n'a déplacé aucune échéance.** Il rejoint ce jalon parce qu'il sert son « il vérifie » :
  le run juge ce qu'il a tenu, et c'est le pendant après coup de #1177 et de #1178.

> ⚠ **Ce jalon n'a pas encore de section `## Critères de sortie`** dans sa description. Elle est à
> poser avant son bouclage (docs/10 §3.4) : un jalon sans critères ne se boucle pas.

---

## « Le mode conception » et « Maestro simple » (2026-10-02)

Deux jalons nés d'une même demande, instruite par [`/idee`](../.claude/commands/idee.md) (#1013) et consignée par #1416. Le plan a été **validé par la personne avant d'être écrit**, et l'esquisse lui a été montrée et acceptée ([`docs/assets/1416/esquisse-2026-10-02.html`](./assets/1416/esquisse-2026-10-02.html)). Elle a demandé qu'il en soit toujours ainsi avec `/idee` (#1415).

> *« Je voudrais que les étapes d'initialisation du projet soient une sorte de définition d'un cahier
> de charge. Je ne veux pas de questions posées petit à petit […], je préfèrerais une validation
> globale mais pas en une seule fois non plus. »*
>
> *« J'aimerais que l'interface globale de Maestro soit plus simple. Pas trop technique, pas trop
> chargé. »* — puis : *« simple ne signifie pas design bas de gamme. Je veux un design moderne mais
> propre, quelque chose de visuel plutôt que beaucoup de textes. »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Le niveau visuel* (jalon existant, avancé) | La direction visuelle choisie par la personne sur les écrans cibles, puis figée dans le socle | 2028-02-01 | **#1124** : #1125 recadré, #1126 ; #1127 absorbé par #1411 |
| **Maestro simple — on s'y retrouve sans effort, sans jargon** | Peu d'entrées, les mots de la personne, le détail technique à un geste, un accueil qui dit où en est le projet ; moderne et visuel | 2028-02-04 | **#1409**, 3 lots : #1410 ∥ #1411, puis #1412 |
| **Le mode conception — un projet se définit comme un cahier des charges, phase par phase, et tient son plan** | Quatre phases rédigées d'un coup et validées en slides ; les documents du projet dans son dossier ; l'accueil qui suit le plan ; la recette de chaque jalon ; le cahier qui se modifie sans rien perdre | 2028-02-05 | **#1414**, 9 lots (#1417 à #1425) |
| *Outillage de la forge* (rail outillage) | Le critère « simplicité » de la relecture visuelle ; `/idee` qui présente son plan avant d'écrire | 2027-09-15 | **#1413**, **#1415** |

**Le mode conception.** Créer ou importer un projet, c'est définir son cahier des charges en quatre phases. Maestro rédige chacune d'un coup, sans questions posées une à une : ce qu'il ignore devient une hypothèse « à confirmer » sur la slide.
- **Le produit** : vision, cibles, objectifs, fonctionnalités priorisées avec leurs critères d'acceptation vérifiables.
- **La solution** : technique avec ses raisons, environnement, dossier, versionnement, outillage. Un import la trouve pré-remplie.
- **Le plan** : jalons datés jusqu'à la livraison, runs, équipe, estimation.
- **La validation** : le cahier en une vue, sa revue critique, puis « Valider et lancer ».

La conversation reste à droite : chaque élément se corrige sur la slide ou en le disant. Le cahier mène ensuite le projet :
- ses **documents** vivent dans le dossier du projet, indexés par `AGENTS.md`, et les agents s'en servent ;
- l'**accueil** suit le plan ;
- chaque **jalon** livré se recette contre le cahier, sur pièces ;
- une **modification** marque « à revoir » ce qui en dépend.

**Maestro simple.**
- **L'architecture** (#1410) : le menu ne garde que les intentions de la personne, avec la piste validée *Accueil · Conception · Avancement · Équipe · Réglages*.
- **L'accueil d'un projet** (#1411), qui devient l'écran étalon.
- **Le vocabulaire** (#1412) : le détail technique derrière « Détails », partout.
- **Le principe** : montrer plutôt qu'écrire, des textes courts, une finition de produit pro.

**Le contrôle qualité**, proposé à l'invitation de la personne et validé avec le plan :
- des critères vérifiables dès la phase « Le produit » ;
- une revue critique avant chaque validation, qui informe sans bloquer ;
- la recette de chaque jalon ;
- pour Maestro lui-même, le critère « simplicité » de la relecture (#1413), le compte du menu épinglé, et un `/retex-utilisateur` au bouclage.

**Des décisions tombent, à la demande de la personne**, et [docs/46](./46-decision-un-projet-se-concoit-en-phases.md) les écrit :
- les questions posées une à une et l'outillage pièce par pièce quittent la création ([docs/43 §2.2](./43-decision-un-projet-nait-dans-la-conversation.md)) ;
- les places du menu sont rouvertes ([docs/05 §1](./05-interface-control-tower.md)) ;
- l'écran pilote du niveau visuel devient l'accueil simplifié ([docs/39 §7](./39-decision-niveau-visuel-choisi.md)).

Ne bougent pas :
- le formulaire ne revient pas ;
- rien ne s'écrit sans accord ;
- `AGENTS.md` seul ;
- le format de docs/38, que les documents du projet prolongent ;
- les mécanismes du socle.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Le run livre un vrai projet » | 2028-01-30 (inchangée) |
| **« Le niveau visuel »** | 2028-02-05 → **2028-02-01** |
| **« Maestro simple »** | **2028-02-04** (neuf) |
| **« Le mode conception »** | **2028-02-05** (neuf) |
| « Indépendant du modèle » | 2028-02-04 → **2028-02-06** |
| Phase 9 | 2028-02-16 (inchangée) |

- **Derrière « Le run livre un vrai projet »** : la fonction passe avant. Un beau cahier qui lance des runs qui perdent leur travail ne vaut rien.
- **« Le niveau visuel » en tête des trois** : simple et beau se jugent ensemble. Choisie après, la direction aurait laissé voir des écrans dépouillés, à refaire. #1125 rend ses directions en brouillons sur la structure de l'esquisse, sans attendre que ces écrans existent. Il attend la personne, est assigné, et se démarre à la main.
- **« Maestro simple » devant « Le mode conception »** : la personne l'a dit très important, et le mode conception se construit dans le shell que #1410 décide.
- **Devant « Indépendant du modèle »** : rien n'y dépend de lui, et l'écran d'un fournisseur (#1311) se posera dans l'architecture simplifiée.
- **Devant la Phase 9** : on n'empaquette pas une cible mouvante. Le premier lancement (#642) mène au mode conception.
  > ⚠ **Renversé le 2026-10-14** ([docs/48 §2.2](./48-decision-produit-pro-exploitable.md), #1518) :
  > la Phase 9 passe devant ces trois jalons, et elle est ancrée. Les mises à jour (#644) livrent
  > la suite à une installation, et #1417 redirigera le premier lancement vers le mode conception.
- **L'échéance du niveau visuel a bougé deux fois** dans la même instruction : derrière la simplification d'abord, puis devant elle, après la précision de la personne. Aucune priorité existante n'a changé.

> ⚠ **Les critères de sortie des deux jalons neufs sont dans leur description**, section
> `## Critères de sortie` (C1 à C4 pour « Maestro simple », C1 à C6 pour « Le mode conception »).
> Ceux du « Niveau visuel » ont été recadrés le même jour. C'est elle qui fait foi au bouclage
> (docs/10 §3.4), pas ce résumé.

> ⚠ **Reste proposé, pas fait** : clore #1127 en doublon de #1411 (`/ticket-abandon 1127 doublon`).
> C'est une décision humaine. En attendant, #1127 est assigné, pour qu'aucun run ne le prenne.

---

## « Le coût d'un ticket » — un chantier du rail outillage (2026-10-09)

Ce chantier est né d'une demande du 2026-10-09, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1470. Le plan a été **validé par la personne avant d'être écrit** (#1415),
d'un « Oui, tout », comme elle l'a demandé pour toute instruction `/idee`.

> *« il semblerait que le traitement des tickets est devenu coûteux en terme de token. je suppose
> que c'est parce qu'on rejoue à chaque fois tous les scénarios. est-ce vraiment la meilleure
> approche pour avancer intelligemment et améliorer le système au long terme ? »*

Il n'ouvre **aucun jalon** : tout va au jalon courant du rail outillage.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Outillage de la forge* (jalon existant, rail outillage) | Le banc se paie une fois par lot sur `main`, et au ticket seulement sur son chemin | 2027-09-15 | **#1460** — 4 lots : #1461 → #1462 → #1464, et #1463 en parallèle |
| *Outillage de la forge* (même ajout) | Ce qui pèse vraiment : l'audit des tokens d'un run, une session de run qui ne charge que ce que le dépôt déclare, les gros modules découpés | 2027-09-15 | #1465, #1466, #1467, #1468, #1469, sans parent |

**Le constat, mesuré** sur les flux de trois runs (26 et 27/09, 08/10) :
- **Les sessions ne rejouent pas tout le banc.** Elles jouent 1 à 3 scénarios par ticket. Mais S12
  (≈ 26 min, 3 $) a été joué ~6 fois le 08/10, par trois tickets du même jalon.
- **Le banc n'est pas le premier poste.** Il pèse 7,6 % des tokens de la session le 08/10, et
  ≈ 20 % d'un run en comptant le produit (estimation).
- **Le contexte relu domine.** Sa médiane va de 200 à 375k tokens par tour, avec des pics à 965k.
  La lecture de code en fait 82 % du poids le 08/10, surtout celle de `orchestration.py`,
  `executor.py`, `chat.py`, `loop.py` et `scenarios.py`, ce dernier relu 25 à 34 fois.
- **Le contexte de départ pèse 77k tokens**, dont 158 skills listés, plugins du poste compris.
- **Le quota** : la fenêtre de 5 h était à 97 % en ~80 min, avec trois sessions en vol.

**Le contenu :**
- **#1460 (suivi, `lot::arbitre`)** — le banc se paie une fois par lot sur `main`, et au ticket
  seulement sur son chemin :
  - **#1461** : chaque passage du banc entre dans un historique (taux de réussite, coût et durée
    par scénario, sha de `main` joué), rangé sous `~/.maestro/`, pour qu'il survive au worktree ;
  - **#1462** : le pilote joue le banc entier une fois par lot, sur `main` intégrée après le drain,
    et un rouge nomme les PR mergées depuis le dernier vert ;
  - **#1463** (`lot::parallele`) : chaque passage dit quel code chaque scénario a exécuté. Cette
    carte remplace le préfixe du chemin ;
  - **#1464** : le banc dû au ticket se dérive de la carte, sur le scénario le moins cher qui couvre
    le changement, et seulement quand celui-ci touche ce que le modèle reçoit ou fait. Né assigné :
    il écrit sous `.claude/`.
- **#1465** : `journal.sh audit` dit où sont passés les tokens d'un run (par famille d'appels,
  poids du contexte, fichiers les plus relus). C'est l'instrument qui mesurera le reste.
- **#1466** : une session de run ne charge que ce que le dépôt déclare, ni les plugins ni les skills
  du poste. C'est le principe du régime épinglé par le dépôt, étendu au-delà des serveurs MCP
  (#1245).
- **#1467** : un module par scénario. `scenarios.py` devient un paquet, en pur déplacement.
  ⚠ **Abandonné le 2026-11-03**, rendu caduc par #1572, qui retire `scenarios.py` (section « Plus
  de scénarios figés »).
- **#1468** : `orchestration.py` et `chat.py` découpés selon leurs responsabilités, **avant** que les
  lots du mode conception (#1414) ne les touchent.
- **#1469** : `executor.py` et `loop.py` découpés, **une fois** le jalon produit courant sorti de ces
  fichiers.
- **#1457**, déjà ouvert, est mis à jour : sa rétention garde les rapports que lit l'historique.

**Une décision tombe, à la demande de la personne**, et
[docs/47](./47-decision-le-banc-se-paie-une-fois-par-lot.md) l'écrit : #1240 C2 (« un ticket qui
touche le chemin d'un scénario le joue avant de pousser ») est **renversé en partie**. Le banc
entier se joue par lot sur `main`. Au ticket, il ne se joue plus que sur le chemin dérivé de la
carte. Le présent de docs/10 §6 n'est réécrit que par #1464. D'ici là, un renvoi ⚠ y est posé.

> ⚠ **Renversé le 2026-11-03** ([docs/52](./52-decision-l-exercice-construit-remplace-les-scenarios-figes.md),
> section « Plus de scénarios figés ») : le banc par lot se retire sans remplaçant, et au ticket la
> session construit l'exercice de ce qu'elle vient d'implémenter, au lieu du scénario que la carte
> désignait (#1568).

Ne bougent pas :
- la preuve exercée ;
- le banc injouable, jamais compté vert ;
- le bouclage d'un jalon produit par les scénarios (#1152) ;
- l'effort, le modèle et la concurrence des runs (#217, #1269, #626).

Sont écartés ou différés :
- **le découpage de `lib.sh` et `run.sh`** est écarté : les sessions les appellent, elles ne les
  lisent pas ;
- **le découpage de `app.py`** est différé : lu 81 fois, mais 1,6 % du poids, et déjà par plages.
  Il se rejuge avec les chiffres de #1465. Depuis le 2026-10-14, #1525 porte ce rejugement, en
  `basse` (section « Le règlement ne grossit plus »).

> ⚠ **Le différé de `app.py` est renversé le 2026-11-03** ([docs/53](./53-decision-le-code-dit-le-present.md),
> section « Le code dit le présent ») : la qualité est un critère de découpage à part entière, pas
> seulement le poids en tokens. #1525 se relance en `haute`, sans attendre #1465. Le reste de cette
> liste tient.

**Place dans la file**, sur le rail outillage. Tout va au jalon **« Outillage de la forge »**,
échéance inchangée, et le rang se donne par `prio::` :

| Rang | Tickets | `prio::` |
| --- | --- | --- |
| en tête du rail, avec les autres `haute` du jalon (#1413, #1415…) | #1460 et ses lots, #1465 | haute |
| ensuite | #1466, #1467, #1468 | moyenne |
| en dernier | #1469 | basse |

> ⚠ **#1466 passe en `haute` le 2026-10-14** (section « Le règlement ne grossit plus ») : le
> contexte relu est le premier poste de coût, et ce ticket est le moins cher à livrer.

- **Pas de jalon neuf**, sur le précédent de #1239 : six tickets du flux d'un ticket, tous dans ce
  jalon, en `prio::haute`. Un jalon outillage neuf placé devant deviendrait le jalon courant du rail
  (`current-milestone`), et y ferait tomber tout ticket d'outillage à venir. Placé derrière, il ne
  gagnerait rien sur `prio::`.
- **Le banc et l'audit en tête** : le banc est le seul poste dont le coût tient à une règle écrite,
  et l'audit est l'instrument qui jugera tous les autres.
- **#1462 avant #1464** : on ne retire pas le filet du ticket avant d'avoir posé celui du lot.
- **#1466, #1467 et #1468 ensuite** : ils allègent le contexte sans rien décider. #1468 a une
  condition de moment, avant les lots du mode conception.
- **#1469 en dernier** : le jalon produit courant travaille la boucle d'exécution, et le découper
  plus tôt multiplierait les conflits.
- **Rail outillage pour #1467 à #1469**, bien que leur code soit dans `maestro/` : ils servent le
  coût du développement et ne changent aucun comportement du produit. Ils doivent aussi se placer à
  dessein. Un run sans consigne ne prend que le rail produit : ces tickets se lancent par
  `--milestone`, `--parent` ou `--ticket`.

> ⚠ **Les critères de chaque lot sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1470.

---

## « Maestro fait mieux qu'un agent seul » — tous les jalons soldés veulent dire un produit pro exploitable (2026-10-14)

La personne a demandé si la roadmap et le processus actuels donneraient un produit pro exploitable,
une fois tous les jalons soldés. Instruite par [`/idee`](../.claude/commands/idee.md) (#1013), la
réponse a été : pas en l'état. Le plan lui a été **présenté avant toute écriture** (#1415), et elle
l'a validé tel que recommandé. Il est consigné par #1518, et la décision est
[docs/48](./48-decision-produit-pro-exploitable.md).

Le constat, en cinq faits :
- **Face à une session d'agent seule, Maestro perd.** Sur p5, Maestro a mis environ 2,5 fois plus
  de temps (1 h 04 contre 26 min) et coûté au moins 1,5 fois plus (12,40 $ contre 8,02 $), avec un
  livrable moins bon sur quatre axes (bilan de « Le run livre un vrai projet », verdict NO-GO du
  2026-10-14). Aucun jalon ne visait cet écart.
- **La sûreté reposait sur la lecture du texte des commandes** (#1502, #1509), et le mode isolé
  était opt-in.
- **La Phase 9 a reculé quatre fois.**
- **Aucune personne extérieure ne s'était servie du produit.**
- **Huit jalons produit étaient ouverts en même temps.**

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Maestro fait mieux qu'un agent seul — sur un projet qui dépasse une session, mesuré sur plusieurs passages** | Un go/no-go. L'écart se mesure sur un banc comparatif, trois passages par côté. Il se réduit par des leviers tirés de la mesure, puis on tranche. Les réserves R2 à R7 du bilan y sont rangées | 2028-01-31 (neuf) | **#1510** — #1508 → #1512 ∥ → #1513, puis les leviers (#1530 ∥, #1532 ∥, #1533 ∥, #1542 ∥, #1543 ∥, #1531) ; #1503 à #1507, #1534, #1538 et #1544, sans parent |
| *Phase 9 — Poste de travail : distribution* (existant, **ancré**) | L'installeur, le premier lancement et les mises à jour. **L'isolation par défaut** et **un retex de deux ou trois personnes extérieures** s'y ajoutent | 2028-02-16 → **2028-02-01** | **#637** (#641, #642, #644, #645) ; **#1511** (#1514 → #1515) ; #1312 ; **#1516** |
| *Outillage de la forge* (rail outillage) | Au plus quatre jalons produit en chantier, une ancre, et le verbe qui déplace un ticket de jalon | 2027-09-15 | **#1517** (né assigné : il écrit sous `.claude/`) |

> ⚠ **L'écart, instruit par #1508 le 2026-10-14** ([docs/50](./50-ecart-face-a-un-agent-seul.md)).
> - **C2 a coûté 15,97 $**, soit 2,0 fois C3, et non 12,40 $. Le grand livre ne voit ni le fil
>   d'avant le run ni les tentatives coupées : c'est #1534.
> - **L'exécution n'est pas plus chère** que la session seule. L'écart vient de ce qui l'entoure :
>   la vérification à trois étages, le fil d'avant le run, les arbitrages et la chute.
> - **Les leviers sont quatre lots de #1510**, rangés après #1513 :
>   - #1530 ∥, la recette au niveau du run ;
>   - #1532 ∥, le navigateur de l'équipe ;
>   - #1533 ∥, l'outillage d'un bloc ;
>   - puis #1531, le découpage à la taille d'une session.
> - **Cumulés aux tickets ouverts**, ils ramènent p5 à environ 1,26 fois C3 en temps et 1,17 fois en
>   coût. C'est une estimation : le banc (#1512) la rend vraie ou fausse.

> ⚠ **Le second étalon, mesuré par #1522 le 2026-10-20** ([docs/51](./51-maestro-face-a-la-chaine-du-depot.md)).
> Le ticket #1505 a été traité deux fois : par Maestro, depuis un clone du dépôt, et par la chaîne
> du dépôt.
> - **La chaîne livre en 1 h 16, sur un geste**, pour 12,42 $.
> - **Maestro travaille 2 h 48 sur 18 gestes**, pour 9,08 $. Son run échoue : sa dernière tâche est
>   coupée par la limite d'usage, et rien n'est mergé.
> - **Son livrable tient 13 critères sur 14**, avec 0 commit conforme sur 5.
> - **Deux leviers deviennent des lots** :
>   - #1542 ∥, les instructions qu'un projet importé porte déjà ;
>   - #1543 ∥, la reprise d'une tâche coupée par la limite d'usage.
> - **La grille de #1512 juge mal un dépôt existant** : c'est #1544.

> ⚠ **Le même étalon, remesuré par #1587 le 2026-11-16** ([docs/56](./56-maestro-de-nouveau-face-a-la-chaine.md)).
> Le ticket #1592 a été traité deux fois, cinq leviers livrés.
> - **La chaîne livre en 19 min, sur un geste**, pour 6,74 $, pipeline compris.
> - **Maestro termine en 2 h 37 sur 13 gestes**, sans aucune correction, pour 6,06 $.
> - **Son livrable tient 3 critères sur 4**, contre 2 pour la chaîne. Mais son outillage fait rougir
>   un test du dépôt, et 0 commit sur 18 passe le hook.
> - **Les leviers** : #1531 tient, #1542, #1530 et #1507 gagnent en partie, et #1543 n'a pas été
>   exercé.
> - **Quatre écarts deviennent des tickets du jalon** : #1678 et #1679 (`haute`), #1680 et #1681.

**Le go/no-go.** Le terrain est un projet qui **dépasse une session**, confié comme le dirait une
personne **qui ne code pas**, et **repris le lendemain**. C'est la promesse de
[docs/00 §1.1](./00-cahier-des-charges.md), et c'est là qu'une session seule casse par
construction : contexte borné, aucun plan durable, aucune recette, reprise à la main.

p5 tient en une session. Sur un tel projet, l'orchestration ne peut que coûter : il sert de
**plancher**. Les seuils sont posés avant l'épreuve, dans les critères du jalon :
- **Sur le projet long**, Maestro fait strictement mieux sur la couverture des critères
  d'acceptation **ou** sur les gestes de la personne. Il n'est pire sur aucun axe de qualité, et son
  coût comme sa durée active restent au plus 1,2 fois ceux de la session seule.
- **Sur p5**, l'écart ne dépasse pas 1,3 fois.

**Un NO-GO bloque les jalons de fonctionnalités** tant que l'écart n'est pas comblé. La Phase 9 et
les corrections continuent. Une mesure coûte environ 60 $ sur p5 et 150 à 250 $ sur le projet long,
par bouclage : c'est une estimation tirée des coûts de C2 et de C3.

**L'isolation par défaut.** Le défaut sera un **mécanisme natif Windows** choisi sur pièces (#1514),
puis posé par défaut (#1515). Docker reste une option plus forte, jamais exigée, et la portée reste
l'arbitrage. #1312, l'environnement d'une session en liste blanche, passe dans la Phase 9.

**Le retex humain.** Deux ou trois personnes hors du projet installent le produit et s'en servent
jusqu'à un livrable, sans aide (#1516). C'est le critère C11 de la Phase 9. Les personnes, c'est
l'utilisatrice ou l'utilisateur du dépôt qui les trouve. Sans elles, le critère reste « non
couvert », jamais coché.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Le run livre un vrai projet » (soldé, NO-GO) | 2028-01-30 (inchangée) |
| **« Maestro fait mieux qu'un agent seul »** | **2028-01-31** (neuf) |
| **« Phase 9 »** (ancrée) | 2028-02-16 → **2028-02-01** |
| « Rien de figé », « Le run tient parole » (soldés) | 2028-02-02, 2028-02-03 (inchangées) |
| « Le niveau visuel » | 2028-02-01 → **2028-02-07** |
| « Maestro simple » | 2028-02-04 → **2028-02-08** |
| « Le mode conception » | 2028-02-05 → **2028-02-09** |
| « Indépendant du modèle » | 2028-02-06 → **2028-02-10** |

Pourquoi ce rang :
- **Le go/no-go d'abord** : on n'empaquette, on n'embellit et on ne conçoit pas un produit dont on ne
  sait pas s'il bat un agent seul. Il ne bloque pas la Phase 9, qui touche d'autres fichiers. Les
  deux avancent de front, la Phase 9 par `--milestone`.
- **La Phase 9 ensuite, ancrée** : sans installeur, la personne visée ne peut pas se servir du
  produit ([docs/24 §4.4](./24-projets-locaux-et-poste-de-travail.md)), et aucun retex humain n'est
  possible. Les mises à jour (#644) lèvent l'argument de la cible mouvante.
- **Les quatre jalons de fonctionnalités** gardent leur ordre relatif, celui de #1416.

> ⚠ **Une ligne d'arrivée s'insère entre la Phase 9 et ces quatre jalons le 2026-11-18** (#1740) :
> le jalon « Maestro 1.0 », au 2028-02-04. La 1.0 se publie quand le go/no-go rend `GO` ou
> `GO avec réserves` et que la Phase 9 est bouclée, et les quatre jalons viennent après elle, par la
> mise à jour. #1510 s'étant fermé avec son dernier lot, le passage décisif du go/no-go est porté par
> un parent neuf, **#1735** (#1736 → #1737 ∥ → #1738). Voir la section « Maestro 1.0 », plus bas.

**Les priorités** changées le même jour, chacune avec sa raison :

| Ticket | Prio | Raison |
| --- | --- | --- |
| #1508 | moyenne → haute | premier lot du go/no-go |
| #1507 | moyenne → haute | quatre axes de qualité perdus |
| #1504 | moyenne → haute | la reprise est sur le terrain mesuré |
| #1506 | moyenne → haute | même raison |
| #1505 | basse → moyenne | des gestes comptés par la mesure |
| #1312 | moyenne → haute | l'héritage de l'environnement est une fuite réelle |
| #642 | moyenne → haute | sans premier lancement, aucune personne extérieure ne va au bout |
| #644 | basse → haute | les mises à jour répondent à la cible mouvante |

**La limite.** Au plus quatre jalons produit **en chantier**, actifs et avec au moins un ticket
ouvert. Le plan lui-même la dépasse (six en chantier) : la validation de la personne vaut arbitrage,
et la dette est nommée. Aucun jalon produit neuf ne s'ouvre avant que deux des six soient soldés. Le
mécanisme qui le dit est #1517.

> ⚠ **Reste proposé, pas fait** : ce sont des décisions humaines, hors de `/idee`.
> - Fermer « Le run livre un vrai projet » une fois ses passages p5 rejoués par le go/no-go. Sa
>   condition, « C2 rejoué », y est absorbée.
> - Reboucler « Rien de figé », dont les réserves bloquantes #1442 et #1443 sont fermées.
> - Fermer « Le run tient parole » en le disant : il n'a pas de critères de sortie, donc il ne peut
>   pas être bouclé.
> - Recadrer ou abandonner #645, qui ne porte que des tests et date d'avant #1150.
> - Clore #1127 en doublon de #1411.

> ⚠ **Les critères de sortie des deux jalons sont dans leur description**, section
> `## Critères de sortie` : C1 à C5 pour le go/no-go, C9 réécrit avec C10 et C11 pour la Phase 9.
> C'est elle qui fait foi au bouclage (docs/10 §3.4), pas ce résumé.

---

## « Le règlement ne grossit plus » — le mode de travail rejugé (2026-10-14)

La personne a demandé si le mode de travail du dépôt (commandes, scripts, skills, règles) est adapté
à l'objectif de Maestro, et le plus efficace. Instruite par [`/idee`](../.claude/commands/idee.md)
(#1013), la réponse a été : le socle tient, mais le règlement grossit encore après avoir été déclaré
trop lourd. Le plan a été **présenté avant toute écriture** (#1415), et la personne l'a validé tel
que recommandé. Il est consigné par #1526, et la décision est
[docs/49](./49-decision-le-reglement-ne-grossit-plus.md).

Il n'ouvre **aucun jalon** et n'en déplace aucun.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Maestro fait mieux qu'un agent seul* (jalon existant, rail produit) | La chaîne de développement du dépôt devient un second étalon : comparée point par point, puis sur un même ticket réel | 2028-01-31 | note sur **#1508** ; **#1522**, lot parallèle de #1510 |
| *Outillage de la forge* (jalon existant, rail outillage) | Le budget de `CLAUDE.md` devient un cliquet, et la part de l'outillage se dit et se plafonne | 2027-09-15 | **#1523** ; **#1524** (né assigné, après #1517) |
| *Outillage de la forge* (même ajout) | Le contexte d'une session : #1466 relevé, le rejugement de `app.py` porté par un ticket | 2027-09-15 | #1466 (`haute`), #1525 (`basse`) |

**Le constat, mesuré le 2026-10-14** :
- **`CLAUDE.md` grossit encore.** 51 Ko le 2026-09-20, après la coupe de #965 ; 59 Ko aujourd'hui.
  Au compteur du dépôt, il est passé de 15 830 à 20 169 tokens, sous un budget de 25 000 qui n'a
  jamais rougi. Il cite 182 tickets.
- **`docs/10` aussi** : 620 Ko le 2026-09-21, 664 Ko aujourd'hui.
- **La part de l'outillage est revenue** : 23 % des tickets fermés en septembre, 24 % (14 sur 59)
  depuis la levée du gel du 2026-09-29.
- **L'outillage pèse presque la moitié du produit en lignes** : ~40 000 lignes de scripts, dont
  35 000 de bash, et ~58 000 lignes de tests d'outillage, contre ~240 000 lignes de produit.
- **La relecture visuelle au ticket trouve** : environ 17 ✗ sur 11 des 22 tickets fermés depuis le
  2026-09-26 avec une note de relecture, dont un défaut fonctionnel (#1294).

**Le contenu :**
- **#1523** : le budget de `CLAUDE.md` devient un cliquet. Il vaut le coût du jour, une garde fait
  rougir toute hausse, et une règle qui entre en fait sortir une. C'est le renversement de
  docs/25 §9.4 (#965).
- **#1524** : `/etat-des-lieux` dit la part des tickets d'outillage fermés sur 30 jours. Au-delà de
  15 %, `/ticket-create` demande un arbitrage écrit pour un ticket d'outillage neuf, sur le patron de
  #1517. Né assigné : il écrit sous `.claude/commands/`.
- **#1508**, mis à jour : l'analyse de l'écart confronte aussi la chaîne de Maestro à celle du dépôt
  (ce que l'agent reçoit, granularité, vérification, plan durable, reprise).
- **#1522** (`lot::parallele`) : Maestro traite un vrai ticket de son propre dépôt depuis un clone à
  part, `/ticket-start` traite le même, et les deux livrables se comparent sur la grille de #1512.
  C'est la première fois que Maestro sert à construire Maestro. Le risque est annoncé tant que
  l'isolation par défaut (#1515) n'est pas livrée.
- **#1466** : `moyenne` → `haute`.
- **#1525** : le découpage de `app.py`, **différé** le 2026-10-09 (section « Le coût d'un ticket »),
  le reste. Ce ticket porte son rejugement et ne se démarre que si #1465 montre que `app.py` pèse.

  > ⚠ **Renversé le 2026-11-03** ([docs/53](./53-decision-le-code-dit-le-present.md), section
  > « Le code dit le présent ») : #1525 passe en `haute` et ne dépend plus de #1465. Le critère est la
  > qualité de `app.py`, pas son poids dans le contexte.

**Les abandons**, décidés par la personne, chacun avec sa raison consignée sur le ticket :
- **#1129 et ses lots #1130 à #1133**, « le goût a un répondant » : ce chantier ajoute de la
  cérémonie, et docs/40 §6 voulait qu'on le rejuge à la levée du gel ;
- **#985**, la régression visuelle au pixel : une vérification de plus, quand la relecture trouve
  déjà ;
- **#1218** et **#843** : outillage de relecture et de présentation en `basse` ;
- **#1378**, en doublon de #1526 : le gel levé est dit ici et dans docs/40 §6.

**Sont écartés, sur mesure** :
- **vérifier par lot plutôt qu'au ticket** : le banc l'est déjà (#1462, #1464), et la relecture au
  ticket trouve ;
- **réécrire le bash** : ce serait encore de l'outillage. On ne l'étend plus ;
- **un troisième bras dans le banc comparatif #1512** : 60 à 250 $ par passage, quand #1522 donne
  la comparaison pour le prix d'un run.

**Place dans la file** :
- **Sur le rail produit**, les lots de #1510 se rangent ainsi : #1508 → #1512 ∥ → #1522 ∥ → #1513.
  #1522 ne dépend d'aucun autre : il ne lit que le produit et la forge.
- **Sur le rail outillage**, tout va au jalon « Outillage de la forge », dont l'échéance ne bouge
  pas. #1523 et #1466 rejoignent les `haute` du jalon. #1524 vient après #1517, dont il partage
  les fichiers et le patron. #1525 est en `basse`, sous condition.
- **Pas de jalon neuf** : chaque ticket sert un jalon existant, et la limite de quatre jalons produit
  en chantier ([docs/48](./48-decision-produit-pro-exploitable.md)) n'a pas de place à donner.

> ⚠ **Les critères de chaque ticket sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1526.

---

## « Plus de scénarios figés » — l'exercice construit pour ce qu'on vient d'implémenter (2026-11-03)

Ce chantier est né d'une demande du 2026-11-03, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1574. Le plan a été **présenté avant toute écriture** (#1415), et la
personne l'a validé tel que recommandé, avec ses trois réponses. La décision est
[docs/52](./52-decision-l-exercice-construit-remplace-les-scenarios-figes.md).

> *« je trouve que les scénarios de référence ralentissent beaucoup le développement. je voudrais
> que, s'il est recommandé de tester Maestro sur un scénario, tu construises le scénario ou le prompt
> à donner à Maestro pour tester sa capacité et surtout tester l'implémentation faite. je ne veux pas
> de scénarios figés. »*

Il n'ouvre **aucun jalon** et n'en déplace aucun.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Outillage de la forge* (jalon existant, rail outillage) | Une session construit l'exercice de ce qu'elle vient d'implémenter, au ticket comme au bilan d'un jalon produit ; le banc figé se retire, banc par lot compris | 2027-09-15 | **#1568** — 4 lots : #1569 → #1570 ∥ #1571 → #1572 |

**Le constat** : le banc figé se paie à trois endroits, et il ne vise pas ce qu'on vient d'écrire.
- **Au ticket** : S12 coûte ≈ 26 min et 3 $, et il a été joué six fois en un jour le 2026-10-08
  (section « Le coût d'un ticket »).
- **À chaque run** : le banc entier se rejoue sur `main`, pour ≈ 1 h 25 et 13,5 $ (#1462).
- **À chaque bilan de jalon produit** : 89 à 94 min et 12 à 14 $ par passage (bouclages du
  2026-10-07 et du 2026-10-14).
- **On construisait déjà des exercices, à la main**, quand aucun scénario ne couvrait le cas (#1298,
  #1381, #1390, #1183). Ils détournaient pour cela les aides privées de `scenarios.py` (3 724
  lignes), et `criteres-note` refusait de les citer comme passage.

**Le contenu** — **#1568** (suivi, `lot::arbitre`) :
- **#1569** : l'outil d'exercice. Ce sont des verbes publics, une commande chacun : semer un projet
  ou le faire naître dans le fil, dire un message, répondre en mots, arbitrer les validations, suivre
  un run, relever les faits et sauver l'état. Chaque exercice laisse un relevé : le prompt, l'oracle
  écrit **avant** de jouer, les faits, le coût et les `run_id`. La mécanique est tirée des aides du
  banc, pas réécrite. Il peut partir en run ;
- **#1570** (`lot::parallele`) : au ticket, la session construit l'exercice de ce qu'elle vient
  d'implémenter, tiré des critères du ticket, quand le changement touche ce que le modèle reçoit ou
  fait. `criteres-note` prend une ligne **Exercice**. Né assigné : il écrit sous `.claude/` ;
- **#1571** (`lot::parallele`) : au bilan d'un jalon produit, les exercices se tirent des critères
  de sortie. Un exercice rouge interdit le GO, et un exercice injouable est une abstention. Né
  assigné ;
- **#1572** : le banc figé se retire. Partent S1 à S12, la carte et sa sonde, le croisement,
  l'historique, le banc par lot sur `main` et `start.sh --rejouer`, avec leurs suites. `CLAUDE.md`
  maigrit. Né assigné.

**Mis à jour** :
- **#1311** et **#1422** : leur critère « un scénario de référence… » devient « un exercice
  construit, joué sur la vraie stack… » ;
- **les critères de sortie** : C6 de « Le mode conception » et C1 de « Indépendant du modèle » sont
  réécrits de même.

**Abandonné**, sur décision de la personne : **#1467** (un module par scénario), rendu caduc par
#1572.

**Les trois réponses de la personne** :
- le banc par lot sur `main` se retire **sans remplaçant** ;
- le banc comparatif **garde** ses objectifs `p5` et `club` : c'est l'instrument du go/no-go,
  joué à la demande, jamais dans le flux d'un ticket ;
- #1467 est abandonné.

**Ne bougent pas** :
- la vérification sur le réel, sur la vraie stack avec le vrai modèle, par le fil ;
- la preuve exercée (#1240) ;
- un exercice injouable n'est jamais compté vert ;
- un rouge ne se rejoue pas jusqu'au vert ;
- au bilan d'un jalon produit, une épreuve rouge interdit le GO (#1152) ;
- le merge vérifié et la relecture visuelle.

**Sont écartés** :
- **renommer le paquet** `maestro/scenarios/` : ce serait du déplacement pur, payé en relectures,
  pour un nom ;
- **porter les oracles de S1 à S12 en tests** : chaque mécanique a ses tests, livrés avec son
  ticket ;
- **un regard neuf pour écrire l'exercice au ticket** : la personne veut une épreuve qui vise
  l'implémentation. L'oracle écrit avant de jouer suffit à empêcher qu'elle soit taillée pour
  passer.

**Les risques acceptés** :
- **une régression entre deux tickets se voit plus tard** : par l'exercice d'un ticket suivant qui la
  traverse, ou au bilan du jalon. Ce n'est plus par un passage complet après chaque run ;
- **il n'y a plus de série longue par scénario** : elle n'avait de sens que sur des épreuves
  figées.

**Place dans la file**, sur le rail outillage. Tout va au jalon **« Outillage de la forge »**, dont
l'échéance ne bouge pas. Le chantier rejoint ses `prio::haute` (#1413, #1415, #1465, #1466, #1517,
#1524).
- **L'ordre des lots est la décision** : l'outil d'abord (#1569), puis l'exercice au ticket et au
  bilan, en vague (#1570 ∥ #1571), puis le retrait (#1572). C'est le patron de docs/47 §0.4 : on ne
  retire pas un filet avant d'avoir posé celui qui le remplace.
- **En `haute`**, parce que chaque run et chaque bilan paie le banc figé tant qu'il est là. Le
  retirer accélère tout ce qui suit.
- **#1569 peut partir en run** par `--ticket 1569` ou `--parent 1568`. Les trois autres écrivent
  sous `.claude/`, sont nés assignés, et se traitent en interactif (docs/10 §11.7).
- **Pas de jalon neuf**, sur le précédent de la section « Le coût d'un ticket » : un jalon outillage
  placé devant deviendrait le jalon courant du rail et y ferait tomber tout ticket à venir.
- **Le plafond d'outillage** (docs/49 §3) n'est pas encore outillé (#1524). Son arbitrage écrit est
  ici : le chantier **retire** de la cérémonie, à la demande explicite de la personne.

> ⚠ **Les critères de chaque lot sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1574.

---

## « Le code dit le présent » — la qualité du code de `maestro/` rejugée (2026-11-03)

Ce chantier est né d'une demande du 2026-11-03, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1578. Le plan a été **présenté avant toute écriture** (#1415), et la
personne l'a accepté tel que recommandé. La décision est
[docs/53](./53-decision-le-code-dit-le-present.md).

> *« ne trouves-tu pas que dans maestro, on a bcp de lignes dans un même fichier? est-ce que la
> qualité du code est au rendez-vous? il faudrait que tu me recommandes ce qui est préférable de
> faire »*

Il n'ouvre **aucun jalon** et n'en déplace aucun.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Outillage de la forge* (jalon existant, rail outillage) | La complexité du code ne monte plus, et `app.py` se découpe en routeurs | 2027-09-15 | **#1577** ; **#1525**, relancé |
| *Outillage de la forge* (même ajout) | Le code dit le présent : la règle des docstrings, appliquée par les découpages | 2027-09-15 | #1578 ; notes sur #1468 et #1469 |

**Le constat, mesuré le 2026-11-03** sur `maestro/` :
- **La prose pèse autant que le code.** Sur 141 590 lignes, 44 % sont du code et 42 % de la prose
  (docstrings et commentaires), avec 7 334 références à des tickets. Les docstrings racontent
  l'historique : la route `agents` de `app.py` a 27 lignes de docstring pour une ligne de code.
- **`create_app` est une seule fonction de 5 339 lignes**, qui pose les 102 routes de l'API en
  closures. Sa complexité C901 vaut 384, et aucun `APIRouter` n'existe dans le dépôt.
- **75 fonctions dépassent le seuil de C901**, dont 67 dans `maestro/`. Viennent en tête
  `engine/cli.main` (54), `loop.run` (39) et `loop._rattrape` (32).
- **Les garde-fous sont solides** : mypy strict, ruff, couverture ≥ 90 %, `tsc`, eslint et axe. Aucun
  ne mesure la complexité.

**Le contenu :**
- **#1577** : la complexité ne monte plus. La règle C901 de ruff entre dans `ruff check .` au seuil de
  l'outil. Chaque fonction qui le dépasse porte une dérogation nommée, et les dérogations ne peuvent
  que décroître ;
- **#1578** : la règle des docstrings. Une docstring dit le présent et sa raison, et l'historique vit
  dans git, les tickets et `docs/`. Elle entre dans `CLAUDE.md` sous le cliquet de #1523, et la note
  de décision l'écrit. Elle s'applique au code qu'on touche, jamais en réécriture d'ensemble ;
- **#1525**, relancé : `app.py` découpé par domaine en routeurs, à comportement constant. Sa condition
  sur #1465 est levée, et il passe de `basse` à `haute` ;
- **#1468** et **#1469**, mis à jour par une note : ils gardent leur priorité et leurs conditions, et
  appliquent la règle des docstrings au code qu'ils déplacent, dans un commit distinct du
  déplacement.

**Une décision tombe, à la demande de la personne** : le différé de `app.py` est **renversé**. Il
avait été décidé sur le poids en tokens (sections « Le coût d'un ticket » et « Le règlement ne grossit
plus », docs/49 §4). Le critère qui le relance est la qualité : une fonction de 5 339 lignes se relit,
se teste et se merge mal, quel que soit son poids dans le contexte.

**Ne bougent pas** :
- les garde-fous existants ;
- les découpages restent à comportement constant ;
- l'ordre et les conditions de #1468 et #1469 ;
- `lib.sh` et `run.sh` ne se découpent pas, et le bash ne se réécrit pas ;
- `docs/` garde l'historique : c'est sa place.

**Sont écartés** :
- **un plafond de lignes par fichier** : le seuil serait arbitraire, et il punirait la prose avant le
  code ;
- **une passe d'ensemble sur les docstrings** : un diff de 60 000 lignes de prose ne se relit pas ;
  > ⚠ **Renversé en partie le 2026-11-12** ([docs/55](./55-decision-le-code-s-ecrit-en-anglais.md),
  > #1659) : la prose passe à l'anglais paquet par paquet, chaque lot de #1649 se relisant seul. Une
  > passe d'un seul diff reste écartée.
- **découper les gros fichiers de tests** avant les modules qu'ils testent ;
- **une garde automatique sur les docstrings** : il faudrait un lexique du passé (#746) ;
- **le cliquet côté front** : la complexité de `apps/web/` n'a pas été mesurée, et rien ne le
  demande.

**Place dans la file**, sur le rail outillage. Tout va au jalon **« Outillage de la forge »**, dont
l'échéance ne bouge pas.

| Rang | Tickets | `prio::` |
| --- | --- | --- |
| en tête, avec les `haute` du jalon | #1577, #1578, #1525 | haute |
| ensuite | #1468 | moyenne |
| en dernier | #1469 | basse |

- **#1577 d'abord** : c'est le geste le moins cher du chantier, et il empêche la dette de grossir
  pendant que les découpages se font. Il ne dépend de rien et se merge seul.
- **#1525 devant #1468** : `create_app` porte à elle seule 27 % de la complexité cumulée des
  fonctions de `maestro/` au-dessus du seuil, et son découpage est mécanique. Il démarre quand aucun
  lot produit en vol ne touche `app.py`.
- **#1468 et #1469 gardent leur rang** : leurs conditions tiennent à des lots produit, que ce
  chantier ne change pas.
- **Rail outillage**, sur le précédent de #1467 à #1469 : le code est dans `maestro/`, mais aucun
  comportement du produit ne change. Un run sans consigne ne prend pas ces tickets : ils se lancent
  par `--ticket`, `--milestone` ou en interactif.
- **Pas de jalon neuf** : un jalon outillage placé devant deviendrait le jalon courant du rail.
- **Le plafond d'outillage** (docs/49 §3) n'est pas encore outillé (#1524). Le relevé du jour donne
  15 tickets d'outillage sur les 73 fermés depuis le 2026-10-04, soit ~20 %. L'arbitrage écrit est
  celui de la personne, qui a accepté le plan nommant ces tickets.

> ⚠ **Les critères de chaque ticket sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1578.

---

## « Maestro sur son propre dépôt » — remesurer avant d'en faire une routine (2026-11-04)

Ce chantier est né d'une demande du 2026-11-04, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1588. Le plan a été **présenté avant toute écriture** (#1415), et la
personne l'a validé tel que recommandé, avec ses deux réponses. Rien n'est renversé, donc aucune
note de décision n'est due.

> *« je trouve que ce serait une bonne idée à un moment de faire développer maestro par maestro.
> qu'en penses-tu? »*

Il n'ouvre **aucun jalon** et n'en déplace aucun.

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Maestro fait mieux qu'un agent seul* (jalon existant, rail produit) | Maestro livre de nouveau un vrai ticket de son propre dépôt, en face de la chaîne. L'écart de #1522 est remesuré levier par levier, et un seuil décide de la routine | 2028-01-31 | **#1587** (né assigné, après #1544) |
| *aucun, différé* | La routine : une part des tickets du dépôt confiée à Maestro | — | se rouvre par `/idee` quand une mesure tient le seuil de #1587 **et** que #1515 est livré. #1587 ne l'a pas tenu (2026-11-16) |

**Le constat** : le premier essai a échoué, et cinq des six causes sont corrigées depuis.
- **Le premier essai**, #1522, a eu lieu le 2026-10-15 ([docs/51](./51-maestro-face-a-la-chaine-du-depot.md)).
  Le ticket #1505 a été traité deux fois :
  - **la chaîne** a livré en 1 h 16, sur un geste, pour 12,42 $ ;
  - **Maestro** a travaillé 2 h 48, sur 18 gestes, pour 9,08 $. Son run a échoué, sans rien de mergé.
    Son livrable tenait 13 critères sur 14, et aucun de ses cinq commits ne suivait la convention.
- **Les six mécanismes de l'écart** (docs/51 § 4), et ce qu'ils sont devenus :
  - #1542, ce que l'agent reçoit d'un projet importé : **livré** ;
  - #1543, la reprise après la limite d'usage : **livré** ;
  - #1531, la granularité : **livré** ;
  - #1530, la vérification une seule fois : **livré** ;
  - #1507, les commits dans la convention : **livré** ;
  - #1515, l'isolation, Phase 9, après #1514 : **à faire**.
- **Le critère C4 du jalon** demande le gain **mesuré** de chaque levier. #1542 et #1543 sont nés
  sur le dépôt de Maestro, et c'est là seulement que leur gain se mesure bien.

**Le contenu :**
- **#1587** (`haute`, né assigné) : Maestro livre de nouveau un vrai ticket de son propre dépôt, en
  face de la chaîne.
  - **Le protocole de #1522, inchangé** :
    - un clone à part sous `~/Maestro/`, sans poussée ;
    - la stack du worktree, sur son propre espace Redis ;
    - Maestro joue avant la chaîne, et jamais en même temps qu'elle ;
    - le livrable de la chaîne est mergé, et celui de Maestro est consigné.
  - **Deux ajouts** :
    - la session joue la personne par `maestro.scenarios.actions` (#1569), donc les gestes sont
      comptés et rejouables ;
    - le rejeu passe par la grille corrigée par #1544.
  - **Un seuil, posé avant l'épreuve**, décide de la routine :
    - le livrable de Maestro passe le rejeu sur clone propre et la CI du dépôt ;
    - il tient au moins autant de critères que la chaîne, et tous ses commits suivent la
      convention ;
    - aucun geste ne corrige l'outillage ni ne réécrit une branche ;
    - son coût reste au plus 1,2 fois celui de la chaîne, et sa durée au plus 1,5 fois.

    Le seuil de coût est celui de C3. La durée a plus de marge, parce qu'en routine ce qui coûte à
    la personne, ce sont ses gestes, pas l'horloge.
- **#1515**, mis à jour par une note : la routine l'attend. Sa priorité, déjà `haute`, et son rang
  après #1514 ne bougent pas.

**La routine, différée**, avec son déclencheur : #1587 tient son seuil **et** #1515 est livré. Elle
se rouvre alors par `/idee`, sur trois pièces :
- **B1 — la livraison hybride** (rail outillage) : la branche que Maestro a produite sur son clone
  part vers la forge sous `<type>/<iid>-<slug>`, avec une PR `Closes #<iid>`, puis passe à
  `merge-mr` ;
- **B2 — le produit livre en PR** (rail produit) : le livrable d'un projet versionné qui a une forge
  arrive en PR, et la CI est attendue. C'est utile à toute équipe sur GitHub, pas seulement à ce
  dépôt. Aucun ticket, ouvert ou fermé, ne porte cette capacité aujourd'hui. Elle se décide sur ce
  que B1 aura appris ;
- **B3 — la part** : combien de tickets, choisis par qui, à quel rythme. La personne en décide, au
  vu de #1587 et de B1.

Elle ne naît pas en ticket aujourd'hui : un tel ticket ne pourrait pas démarrer, puisqu'il
attendrait une mesure à venir et un lot de la Phase 9. Cette section la garde, avec son déclencheur.

**Le verdict, le 2026-11-16 : le seuil n'est pas tenu**
([docs/56](./56-maestro-de-nouveau-face-a-la-chaine.md) § 5). Une condition sur quatre tient.
- **Le livré** manque : l'outillage écrit à l'import fait rougir `test_claude_md_tient_sous_son_budget`,
  donc la CI.
- **La qualité** manque par les commits : 0 sur 18 au hook, pour 3 critères sur 4 contre 2.
- **Les gestes** tiennent : 13 gestes, aucune correction ni réécriture.
- **Le coût** tient (0,90 fois), mais **la durée** manque : 8,4 fois, pour une limite de 1,5.

La routine reste donc différée, et #1515 n'est pas livré non plus. Les écarts entrent au jalon :
- **#1678** (`haute`) : l'outillage d'un projet importé suit ses instructions ;
- **#1679** (`haute`) : les commits d'un projet importé suivent sa convention ;
- **#1680** : la vérification et la recette ;
- **#1681** : la grille sur un vrai dépôt.

Ils lèvent le livré et la qualité. La durée reste plus loin : sans la suite entière, le passage de
Maestro aurait duré environ 1 h 15, soit encore environ 4 fois celui de la chaîne. Aucun ticket ne
porte la prochaine mesure, qui se décide au bilan du jalon ou par `/idee`. Le seuil, lui, ne bouge
pas.

**Les deux réponses de la personne** :
- le plan est validé tel que recommandé : #1587 créé, la routine différée, le seuil chiffré posé
  avant l'épreuve ;
- sur #1587, **la session joue la personne** dans le fil, comme sur #1522. La comparaison reste
  nette, et le temps de la personne n'est pas pris.

**Ne bougent pas** :
- la chaîne du dépôt reste l'étalon et le filet ([docs/49](./49-decision-le-reglement-ne-grossit-plus.md) §3) ;
- un merge passe toujours par `merge-mr`, vérifié ;
- Maestro tourne depuis une copie stable, jamais depuis le clone qu'il modifie.

**Sont écartés** :
- **basculer d'un coup le développement sur Maestro** : la chaîne a livré environ 990 tickets, et
  un Maestro qui régresserait bloquerait sa propre réparation ;
- **faire passer un ticket à Maestro depuis le pilote** : la personne doit le confier dans le fil,
  comme elle le ferait. C'est ce qu'on veut éprouver.

**Le risque accepté** : #1587 joue avant l'isolation (#1515), comme #1522.
- **Les cas connus** :
  - un script du dépôt que la portée ne lit pas, comme `setup.sh` ;
  - une stack lancée depuis le clone, qui tomberait dans l'espace `commun`.
- **Les parades** : le clone ne peut pas pousser, et la demande ne requiert ni de lancer la stack
  ni de toucher à la forge.

**Place dans la file**, sur le rail produit. Tout va au jalon **« Maestro fait mieux qu'un agent
seul »**, dont l'échéance ne bouge pas.
- **#1544 → #1587.** Sans #1544, la grille juge mal un dépôt existant : elle a rendu 4/8 contre 1/8
  sur #1505, pour des raisons qui sont les siennes. #1544 est livré le jour même par la PR #1586 :
  chaque livrable se rejoue contre sa base (`--base <côté>=<commit>`). #1587 est donc démarrable.
  #1521 est indépendant.
- **En `haute`** : #1587 est la seule mesure de #1542 et #1543 sur leur propre terrain. Le jalon ne
  se boucle donc pas avant lui.
- **Né assigné** : #1587 lance `run.sh` pour le côté chaîne, et démarrer un run tue ceux qui sont en
  vol (#213), dont celui qui le porterait. Il conduit aussi la Control Tower. Il se traite donc en
  interactif. Aucun banc ne s'y joue : #1572 a retiré le banc par lot.
- **Pas de jalon neuf** : #1587 sert un critère de sortie du jalon courant du rail produit, et la
  limite de quatre jalons produit en chantier ([docs/48](./48-decision-produit-pro-exploitable.md))
  n'a pas de place à donner.
- **Le plafond d'outillage** (docs/49 §3) ne s'applique pas : #1587 est du rail produit. B1 s'y
  confrontera quand il naîtra.

> ⚠ **Les critères de chaque ticket sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1588.

---

## « Le code parle anglais » — un nom par concept, paquet par paquet (2026-11-12)

Ce chantier est né d'une demande du 2026-11-12, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1659. Le plan a été **présenté avant toute écriture** (#1415), et la
personne l'a accepté tel que recommandé. La décision est
[docs/55](./55-decision-le-code-s-ecrit-en-anglais.md).

> *« je pense qu'il faudrait qu'on internationalise le code et les commentaires en anglais, je pense
> que c'est un frein au développement de maestro. peux-tu planifier cela? »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Le code parle anglais — un nom par concept, paquet par paquet, à comportement constant** (jalon neuf, rail outillage) | Le code de `maestro/`, `tests/` et `apps/web/` se lit en anglais, un concept par nom, sans rien changer pour la personne | 2027-09-22 | **#1649** ; lots #1659, #1650 à #1658 |

**Le constat, mesuré le 2026-11-12** :
- **le mélange existe déjà**. Les noms du métier sont en français et ceux de la technique en
  anglais, si bien qu'un même concept porte deux noms : `events` et `evenements`, `costs` et
  `couts`, `catalog` et `catalogue`, « exécution » et « run » ;
- **une bonne part de ce qui est nommé en français est un contrat** : 92 routes et les clés JSON de
  l'API, les clés Redis, la tâche Celery, les noms d'activités Temporal, les fichiers d'état du poste,
  ce que le modèle reçoit ;
- **le volume** : 140 911 lignes dans `maestro/`, 181 136 dans `tests/` et 115 663 dans `apps/web/`.

**Le contenu**, en lots tous en série (chacun renomme ce que d'autres paquets importent) :
1. **#1659** : la note docs/55, le glossaire « Les noms dans le code » de docs/08, et la règle dans
   `CLAUDE.md` ;
2. **#1650, le pilote** : `messaging`, `queue`, `router` et `durable`. Il éprouve la recette sur
   toutes les sortes de noms qui voyagent, et mesure ce que coûte un lot ;
3. **#1651 à #1658** : `telemetry` et `sources`, puis `projets`, `equipe` et `orchestrator`, puis
   `scenarios`, `outillage`, `providers` (aucun lot de #1307 en vol), `sandbox` (après #1515),
   `agents`, et enfin la racine de `maestro/` avec `lanceur` (après #1647) ;
4. **restent à découper après le pilote**, sur sa mesure : `engine` (après #1469), `controltower`
   (après #1468), le contrat de l'API (Python et TypeScript ensemble) et `apps/web/`.

**Sa place dans la file** : un jalon neuf, parce qu'il porte ses propres critères de sortie.
- **Le rail outillage**, comme le découpage de `app.py` et le cliquet de complexité (docs/53) : le
  chantier n'apporte aucune capacité à l'utilisateur du produit, et `/orchestrate` sans consigne ne
  le prend pas.
- **L'échéance du 2027-09-22**, juste après « Outillage de la forge » (2027-09-15), le seul autre
  jalon actif du rail. Placé avant, il deviendrait le jalon courant de l'outillage, et chaque ticket
  d'outillage neuf y tomberait.
- **Aucun jalon produit ne bouge.** Les lots sont en `prio::haute`, puisque la personne nomme le
  français comme un frein. Le rythme se décide sur la mesure du pilote.

**Une décision tombe, à la demande de la personne** : le « plus tard » du 2026-10-15, qui n'avait
jamais été écrit, et la convention implicite des noms du métier en français. docs/53 §0.4 et §7 sont
renversés en partie, puisque la prose d'un paquet se réécrit d'un coup quand son lot passe.

**Ne bougent pas** :
- ce que la personne lit : écrans, messages, prompts et playbooks des agents ;
- ce qui voyage ou s'enregistre, qui garde sa valeur (la constante change, pas la chaîne) ;
- l'outillage de la forge, `docs/`, les tickets et les commits ;
- les labels en français (docs/10 §3.2), et le bash qui ne se réécrit pas.

**Sont écartés ou différés** :
- tout d'un coup, ou au fil de l'eau ;
- une garde automatique de la langue (#746) ;
- **l'i18n du produit**, c'est-à-dire des écrans en anglais et des agents qui répondent dans la
  langue de la personne. Elle se rouvre par `/idee` quand un utilisateur non francophone est en vue ;
- l'outillage, `docs/` et les tickets en anglais, qui se rouvrent quand un contributeur non
  francophone arrive.

> ⚠ **Les critères de chaque ticket sont dans sa description**, et c'est elle qui fait foi à la
> clôture (docs/10 §6), pas ce résumé. L'analyse entière, mesures comprises, est le corps de #1659.

---

## « Le conteneur sans le tube » — le régime du filet rendu à l'agent confiné (2026-11-18)

Ce chantier vient de #1714. Le moteur de Docker Desktop refuse un processus à l'intégrité basse, si
bien que le filet d'un agent confiné joue en natif : 52 suites en 35 min 26 s sur #1688. #1723 a
instruit cinq voies contre docs/19, et la personne a tranché le 2026-11-18 : « V2, vérification
comprise ». La décision est [docs/57](./57-decision-un-courtier-de-conteneur-pour-l-agent-confine.md).

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Maestro fait mieux qu'un agent seul* (jalon existant, rail produit) | Un agent confiné obtient le verdict du filet de son projet au conteneur, par un courtier que Maestro tient. La vérification d'une tâche passe sous la borne du poste et par le même courtier | 2028-01-31 | **#1724** ; lots #1725 → #1726 → #1727 → #1728, en série |

**Sa place dans la file** :
- **dans le jalon du go/no-go.** La durée du filet de l'agent et la vérification d'une tâche y sont
  mesurées ;
- **en face du lot de traduction de `sandbox` (#1656).** Les deux touchent les mêmes fichiers, et ne
  sont pas en vol en même temps.

**Écartés** : jouer la commande déclarée au niveau de la personne, un mandataire filtrant de l'API
Docker, un moteur dédié dans WSL, et l'agent en mode isolé, qui reste une option du poste
(docs/57 §3).

---

## « Maestro 1.0 » — la ligne d'arrivée : le résultat prouvé, installé hors du projet, publié (2026-11-18)

Ce chantier est né d'une demande du 2026-11-18, instruite par [`/idee`](../.claude/commands/idee.md)
(#1013) et consignée par #1740. Le plan a été **présenté avant toute écriture** (#1415), et la
personne l'a validé tel que recommandé, avec ses deux réponses. Rien n'est renversé, donc aucune
note de décision n'est due : [docs/48](./48-decision-produit-pro-exploitable.md) reste la règle, et
la 1.0 y ajoute une ligne d'arrivée.

> *« Je voudrais un plan d'action complet pour arriver au bout de maestro. de sortir une version qui
> fonctionne et donne un résultat concluant »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Maestro 1.0 — le résultat prouvé, installé hors du projet, publié** (jalon neuf, rail produit) | La ligne d'arrivée : le go/no-go rend `GO`, la Phase 9 est bouclée, et la version 1.0.0 est publiée et dit ce qu'elle est | **2028-02-04** (neuf) | **#1739** ; **#1306**, déplacé d'« Indépendant du modèle » ; #1740 |
| *Maestro fait mieux qu'un agent seul* (jalon existant) | Le go/no-go se tranche sur le réel : un projet qu'une session seule ne boucle pas, trois passages par côté, et le plancher p5 | 2028-01-31 | **#1735** (`lot::arbitre`) — #1736 → #1737 ∥ → #1738 ; le courtier #1724, en cours |
| *Phase 9 — Poste de travail : distribution* (jalon existant, **ancré**) | Le reste de la phase : la connexion depuis l'écran, la preuve d'une installation réelle et le retex de personnes extérieures | 2028-02-01 | #1704, en cours ; **#645** (moyenne → `haute`) ; #1516 |

**Le constat** : la roadmap n'a pas de ligne d'arrivée, et le go/no-go n'a jamais été joué tel
qu'il est défini.
- **Aucune version n'a été publiée** ([docs/54 §3.4](./54-le-paquet-d-installation.md)). docs/48
  ordonne la file, mais ne définit aucune version.
- **Les trois mesures face à un agent seul sont défavorables**, surtout en durée et en gestes :

  | Mesure | Maestro | En face | Rapport de durée |
  | --- | --- | --- | --- |
  | p5, 2026-10-14 ([docs/50](./50-ecart-face-a-un-agent-seul.md)) | 1 h 04, 15,97 $ | session seule : 26 min, 8,02 $ | ×2,5 |
  | club, 2026-10-20 (#1513) | 55 min, 23,10 $, 22 gestes, 17/20 critères | session seule : 20 min, 4,25 $, 1 geste, 20/20 | ×2,8 |
  | #1592 sur le dépôt de Maestro, 2026-11-04 → 16 ([docs/56](./56-maestro-de-nouveau-face-a-la-chaine.md)) | 2 h 37, 6,06 $, 13 gestes, 3/4 critères | chaîne du dépôt : 19 min, 6,74 $, 1 geste, 2/4 | ×8,4 |

- **Le terrain du go/no-go n'est pas tenu** (son critère C1). Le projet versé par #1513 devait
  dépasser une session, et la session seule l'a bouclé d'un trait, en 20 min.
- **Ses critères C2 et C3 n'ont pas été rejoués après les leviers.** Il y a eu un passage de chaque
  côté le 2026-10-20, avant les leviers, et jamais trois.
- **L'étape « trancher » n'avait plus de porteur.** #1510, le parent du go/no-go, s'est fermé seul
  le 2026-11-03, avec son dernier lot (`ferme-parent`, #515). Il ne restait au jalon que le courtier
  (#1724) : une fois ses lots livrés, le jalon aurait été soldé sans avoir tranché.
- **Les leviers sont livrés** : #1530 à #1533, #1542, #1543, #1678 à #1681, #1713 à #1717. #1543, la
  reprise après la limite d'usage, n'a jamais été exercé (docs/56 §4.2).
- **La Phase 9 en est à 19 tickets sur 23.** L'installeur (#1597), le premier lancement (#1616), la
  mise à jour (#1643) et l'isolation par défaut (#1515) sont livrés. Restent #1704, #645 et #1516,
  qui n'a encore rien à faire installer.
- **La part de l'outillage est de 33 % sur 30 jours**, pour un plafond de 15 %
  ([docs/49 §3](./49-decision-le-reglement-ne-grossit-plus.md)). #1524, qui la ferait dire, est à
  faire.

**La ligne d'arrivée.** La version 1.0.0 se publie quand quatre choses sont vraies. Ce sont les
critères de sortie du jalon :
1. **Le résultat est concluant** : le go/no-go rend `GO` ou `GO avec réserves`, arbitré par la
   personne. Un `NO-GO` bloque la 1.0, et la suite revient à la personne
   ([docs/48 §6](./48-decision-produit-pro-exploitable.md)).
2. **Elle fonctionne chez d'autres** : la Phase 9 rend `GO` ou `GO avec réserves`, C11 compris.
   Deux ou trois personnes hors du projet installent le produit et s'en servent jusqu'à un
   livrable, sans aide.
3. **Elle est publiée** : la 1.0.0 part sur le canal par `publier.sh`, un geste humain
   ([docs/54 §6.3](./54-le-paquet-d-installation.md)). Elle s'installe sur un poste neuf, et une
   installation 0.x s'y met à jour sans rien perdre.
4. **Elle dit ce qu'elle est** : ses notes de version disent ce que la 1.0 fait et ne fait pas, et
   aucun réglage qu'elle montre n'est ignoré en silence.

Les quatre jalons de fonctionnalités viennent **après la 1.0**. Ils arrivent aux installations par
la mise à jour : #644 lève l'argument de la cible mouvante
([docs/48 §2.2](./48-decision-produit-pro-exploitable.md)).

**Le contenu**, en trois chantiers :
- **Le go/no-go se tranche** (jalon « Maestro fait mieux qu'un agent seul »). Un parent neuf,
  **#1735**, porte trois lots, dans cet ordre :
  1. **#1736, le terrain** : un projet qu'une session seule ne boucle pas d'un trait, prouvé par un
     passage réel de la session seule. Seule la session seule y joue, donc il n'attend pas le
     courtier ;
  2. **#1737 ∥, le plancher p5** : trois passages par côté, après #1728. Ses passages servent aussi
     au rejeu de C2 de « Le run livre un vrai projet » : un seul jeu de passages pour deux bilans ;
  3. **#1738, le projet long** : trois passages par côté, interrompus entre deux jours, après #1736
     et #1728. Il exerce aussi #1543.

  Puis `/milestone-bilan` et `/milestone-verdict` : le verdict est une décision de la personne.
  **Le coût**, au tarif mesuré par passage : environ 72 $ pour #1737, au moins 82 $ pour #1738, et
  davantage, puisque le projet est plus grand par construction.
- **La Phase 9 jusqu'au bout** (jalon existant, ancré) :
  - **#645** reçoit une note : il porte la preuve d'une installation réelle, ce que docs/54 §3.4 lui
    renvoie comme jamais vérifié. Ce sont une machine vierge, une session d'agent depuis
    l'installation, une première version 0.x publiée sur le vrai canal, une mise à jour depuis ce
    canal et un run en vol pendant la mise à jour. Sa priorité passe à `haute`, parce que #1516
    l'attend ;
  - **#1516**, une fois la 0.x publiée : la personne recrute deux ou trois personnes, et leurs
    constats entrent en tickets.
- **La 1.0** (jalon neuf) :
  - **#1739, la publication** : les notes de version, la version 1.0.0 posée par une PR, puis
    `publier.sh`, joué par la personne ;
  - **#1306**, déplacé d'« Indépendant du modèle » avec une note : le fournisseur choisi pour un
    agent est ignoré en silence, et une version publiée ne peut pas porter ce défaut. Le reste du
    chantier #1307 reste à son jalon, après la 1.0.

**Les arbitrages rendus** :
- **un jalon neuf pour la 1.0**, plutôt qu'un ticket de la Phase 9 : la 1.0 suppose le go/no-go
  **et** la Phase 9, et aucun de leurs critères ne la porte ;
- **un parent neuf pour le go/no-go**, et #1510 n'est pas rouvert : il a soldé ses lots, et la
  mesure décisive est une capacité à part ;
- **#1737 se mène en parallèle de #1736, #1738 non** : seul #1738 a besoin du terrain de #1736. Les
  passages ne se jouent jamais en même temps sur le poste, ce qui fausserait les durées ;
- **#645 est mis à jour plutôt que doublé** : docs/54 §3.4 le nomme déjà comme l'endroit de ces
  vérifications. C'est aussi la suite du « recadrer ou abandonner #645 » resté proposé le
  2026-10-14 ;
- **#1306 passe à la 1.0** : c'est un défaut d'un réglage déjà livré (#1611), pas une fonctionnalité
  de plus ;
- **le rejeu de C2 de « Le run livre un vrai projet » est porté par #1737**, pas par un ticket à
  part.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Le run livre un vrai projet » (soldé, NO-GO) | 2028-01-30 (inchangée) |
| **« Maestro fait mieux qu'un agent seul »** : le courtier, puis #1735 | 2028-01-31 (inchangée) |
| **« Phase 9 »** (ancrée) : #1704, #645, #1516 | 2028-02-01 (inchangée) |
| « Rien de figé », « Le run tient parole » (soldés) | 2028-02-02, 2028-02-03 (inchangées) |
| **« Maestro 1.0 »** | **2028-02-04** (neuf) |
| « Le niveau visuel », « Maestro simple », « Le mode conception », « Indépendant du modèle » | 2028-02-07 à 2028-02-10 (inchangées) |

Pourquoi ce rang :
- **derrière la Phase 9** : la 1.0 la suppose bouclée, retex compris, comme elle suppose le verdict
  du go/no-go qui la précède ;
- **devant les quatre jalons de fonctionnalités** : ils viennent après la 1.0, par la mise à jour.
  Leur ordre relatif, celui de #1416, ne bouge pas ;
- **la date du 2028-02-04 était libre** : aucune échéance ne bouge. Les jalons soldés qui la
  précèdent gardent la leur : sans ticket ouvert, elle ne range rien.

**La limite de quatre jalons en chantier** ([docs/48 §0.5](./48-decision-produit-pro-exploitable.md)).
Le jalon neuf porte à sept le nombre de jalons produit en chantier. La règle demande alors un
arbitrage écrit, et cette section l'est : la 1.0 est la ligne d'arrivée des jalons qui la précèdent,
pas un chantier de plus. Elle ne porte que la publication (#1739) et un défaut d'un réglage déjà
livré (#1306).

**Les réponses de la personne**, le 2026-11-18 :
- **Q1, le périmètre de la 1.0** : « Go/no-go + Phase 9 », comme recommandé. Les quatre jalons de
  fonctionnalités viennent après la 1.0, par mise à jour.
- **Q2, ce que « concluant » veut dire** : « Mieux qu'un agent seul », comme recommandé. C'est la
  barre de docs/48, avec les seuils du critère C3 du go/no-go, et un `NO-GO` bloque la 1.0. Une autre réponse
  aurait renversé docs/48 §0.1 et appelé une note de décision.
- **Q3, écrire le plan dans la forge** : « ce que tu recommandes », c'est-à-dire oui.

**Ne bougent pas** :
- [docs/48](./48-decision-produit-pro-exploitable.md) : le go/no-go d'abord, la Phase 9 ancrée, et
  un `NO-GO` qui bloque les jalons de fonctionnalités ;
- les seuils du go/no-go, posés avant l'épreuve dans les critères de son jalon ;
- l'objectif O7 du [cahier des charges](./00-cahier-des-charges.md), tenu au sens du texte :
  `openai_compat` est branché, en texte seul. Une 1.0 dont seuls les agents Claude agissent avec des
  outils ne le renverse pas, et #1306 la rend honnête ;
- le plafond de l'outillage (docs/49 §3) : aucun gel neuf.

**Sont écartés ou différés** :
- **créer des leviers avant la mesure** : docs/48 veut des leviers tirés de la mesure, et #1738 dira
  lesquels ;
- **geler l'outillage** : la règle existe déjà. Elle est dépassée, et #1524 la fera dire ;
- **reprendre `/orchestrate`** : la personne a demandé l'interactif pour le moment, et les passages
  du banc se jouent en interactif ;
- **la signature de l'installeur** : SmartScreen avertira les personnes extérieures, ce qui est
  tolérable pour le retex. Pour la 1.0, c'est une décision de la personne à prendre avant la
  publication, puisqu'un certificat a un coût ;
- **ce qu'on fait sur un `NO-GO`** : docs/48 §6 renvoie la question à la personne, sur pièces. Elle
  ne se tranche pas avant la mesure.

**Le risque principal** : rien ne garantit que le projet long donne l'avantage à Maestro. Les trois
mesures sont défavorables, de ×2,5 à ×8,4 en durée, et de 13 à 22 gestes contre un. #1736 est
justement l'épreuve qui le dira au plus tôt, et au moindre coût.

> ⚠ **Les critères de sortie de la 1.0 sont dans la description de son jalon**, section
> `## Critères de sortie`, C1 à C4. Les critères de chaque ticket sont dans sa description. Ce sont
> elles qui font foi au bouclage et à la clôture (docs/10 §3.4, §6), pas ce résumé. L'analyse
> entière, mesures comprises, est le corps de #1740.

---

## « Les progrès de l'IA entrent par la mesure » — la 1.0 garde son cap (2026-12-25)

Cette section vient d'une demande du 2026-12-25, instruite par
[`/idee`](../.claude/commands/idee.md) (#1013) et consignée par #1784. Aucune décision n'est
renversée : aucune note de décision n'est donc due, et aucun jalon ne naît.

> *« avec l'avancée extraordinaire de l'IA en ce moment je veux que tu utilises le maximum de choses
> qui pourraient faire en sorte que maestro soit parfait »* — puis : *« mais en gardant toujours le
> but et l'objectif de maestro »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *Maestro fait mieux qu'un agent seul* (jalon existant, rail produit) | Les progrès des modèles se mesurent des deux côtés du go/no-go, et le côté Maestro se ventile par famille pour désigner le prochain levier | 2028-01-31 (inchangée) | **#1737**, un critère ajouté ; note du 2026-12-25 sur **#1735** ; #1784 |

**Le but, d'abord.** Maestro fait travailler une équipe d'agents spécialisés comme une équipe
produit. Elle travaille en parallèle et en autonomie, la personne la dirige, et elle ne dépend
d'aucun fournisseur ([cahier des charges §1.2](./00-cahier-des-charges.md), O7). La barre de la 1.0
est *« mieux qu'un agent seul »* ([docs/48](./48-decision-produit-pro-exploitable.md), Q2 du
2026-11-18). Une fonction ajoutée « parce que l'IA le permet » ne rapproche pas d'un `GO` :
l'écart est **autour** de l'exécution ([docs/50 §0](./50-ecart-face-a-un-agent-seul.md)), et une
fonction de plus y ajouterait du travail.

**Le constat.**
- **Maestro prend déjà les modèles neufs.** Chaque agent et le Chef de projet tournent sur la
  dernière version de leur famille (#1269, #1270). Le banc comparatif joue les deux côtés sur le
  même modèle.
- **Le progrès des modèles relève la barre.** Sur `club-season`, le terrain du go/no-go (#1736),
  l'agent seul a tenu 54 critères sur 54 en 52 min 29 s et 2 gestes, pour environ 7,4 $.
- **Aucun passage Maestro n'a été joué** sur p5 ni sur `club-season` depuis les leviers.
- **Le découpage ignore ce que le modèle tient.** Le Chef de projet découpe en tâches qui
  « tiennent dans une session » (`maestro/orchestrator/playbook.md`, #1531), sans savoir ce qu'une
  session du modèle de l'agent peut tenir. La fiche d'un fournisseur (#1757) dit ses outils, pas
  l'ampleur du travail qu'une session porte. Or les 57 sessions démarrées à froid ont été la
  première cause de coût sur p5 : +5,76 $ de cache écrit (docs/50 §0.3).

**Le contenu.**
- **#1737 se joue maintenant, puis #1738.** C'est le chemin déjà tracé (section « Maestro 1.0 »).
  #1737 n'attend plus rien, puisque #1728 est livré.
- **#1737 reçoit un quatrième critère.** Son rapport ventile le côté Maestro par famille, comme
  docs/50 §2 :
  - les tâches et les sessions ;
  - le cache écrit ;
  - la vérification et le juge ;
  - le fil d'avant le run ;
  - les arbitrages.

  Il nomme la famille qui coûte le plus. Sans cette ventilation, un `NO-GO` ne dirait pas quoi
  corriger. Elle ne coûte aucun passage de plus.
- **Un levier conditionnel : la taille d'une tâche suit ce que la session du modèle tient.**
  - **Le déclencheur.** Il s'ouvre si le premier passage Maestro de #1737 montre que les sessions
    et le cache écrit restent la famille qui coûte le plus. Il s'ouvre alors par `/ticket-create`,
    en lot de #1735.
  - **Ce qu'il ferait.** Avec des modèles qui tiennent un projet de 50 min d'un trait, des tâches
    plus grandes et moins nombreuses réduiraient les démarrages à froid. Maestro garderait ce que
    l'agent seul n'a pas : le plan durable, la reprise, le parallélisme entre spécialistes et la
    supervision.
  - **Ce qu'il ne ferait pas.** Il ne brime rien ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)) :
    la capacité se lit dans la fiche du modèle, jamais dans une constante. Il vaut pour tout
    fournisseur ([docs/44](./44-decision-maestro-possede-ses-contrats.md)).

**Place dans la file.** Aucune échéance ne bouge, et aucune priorité ne change. #1737, #1738, #645,
#1516 et #1739 sont déjà `haute`. Le rail produit reste dans cet ordre :

| Jalon | Échéance |
| --- | --- |
| « Maestro fait mieux qu'un agent seul » | 2028-01-31 |
| Phase 9 | 2028-02-01 |
| « Maestro 1.0 » | 2028-02-04 |
| Les quatre jalons de fonctionnalités | du 2028-02-07 au 2028-02-10 |

Pourquoi rien ne bouge :
- l'idée **sert** le go/no-go, qui est déjà en tête ;
- elle n'ajoute aucun chantier qui demanderait sa place.

**Les arbitrages rendus.**
- **Le levier se note sur #1735, sans ticket neuf.** Un ticket conditionnel risquerait de naître
  sans jamais servir, et la décision se prend au bilan de #1737, que porte #1735.
- **#1737 est étendu plutôt que doublé.** Ce sont les mêmes passages.
- **Aucune question n'a été posée.** La seule possible, « des fonctionnalités IA avant la 1.0 ? », a
  été tranchée le 2026-11-18 (Q1). La précision *« en gardant toujours le but »* la confirme.

**Ne bougent pas.**
- **Le périmètre de la 1.0** (Q1 du 2026-11-18) : le go/no-go et la Phase 9. Les jalons de
  fonctionnalités viennent après la 1.0, par la mise à jour.
- **docs/48** : le go/no-go d'abord, et les leviers tirés de la mesure.
- **docs/41** : Maestro juge, il ne bride pas.
- **docs/44** : Maestro possède ses contrats, et le fournisseur n'est qu'un adaptateur.
- **Le jalon « Indépendant du modèle »**, après la 1.0. C'est lui qui laissera chaque spécialiste
  prendre le meilleur modèle de son métier, hors Anthropic compris : le second moyen, de fond, de
  tirer parti des progrès de l'IA.

**Sont écartés.**
- **Un jalon « IA de pointe »**, ou des fonctions d'agents plus autonomes avant la 1.0 : ce serait
  une cible mouvante devant un go/no-go non tranché
  ([docs/48 §2.2](./48-decision-produit-pro-exploitable.md)).
- **Le levier ouvert avant la mesure** : ce serait un levier choisi sans pièce.

> ⚠ **Ce résumé ne fait pas foi.** Les critères de #1737 sont dans sa description, et le levier
> conditionnel dans la note du 2026-12-25 sur #1735. L'analyse entière est le corps de #1784.

---

## « Maestro crée au-delà du web » — modèles 3D, illustrations, animations, puis le jeu (2026-12-25)

Ce chantier vient d'une demande du 2026-12-25, instruite par
[`/idee`](../.claude/commands/idee.md) (#1013) et consignée par #1787. Il **étend** la vision du
cahier des charges : la note de décision est
[docs/58](./58-decision-maestro-cree-au-dela-du-web.md).

> *« c'est pour rendre maestro complet dans tous les domaines de la création et pas seulement des
> sites web et tous car les clients cibles sont larges »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| **Maestro crée au-delà du web — modèles 3D, illustrations, animations, puis le jeu, avec des outils libres** (jalon neuf, rail produit) | Un projet de création se mène de bout en bout avec des outils libres : les créations, vérifiées en les rendant et jouées au banc ; puis un scénario de jeu ; puis le jeu, si la personne le décide sur une estimation | **2028-02-11** (neuf) | **#1786** — #1787 → #1788 ∥ #1789 ∥ → #1790 → #1791 → #1792 |

**Le constat.**
- **L'architecture ne suppose aucun domaine.** L'équipe se propose selon le projet (docs/37),
  l'outillage s'écrit dans des formats ouverts (docs/38), et un outil qui manque se propose au
  moment où il manque (#1181).
- **Rien n'a été éprouvé hors du web.** Tous les terrains du banc sont des applications ou des
  sites, et la vérification d'une tâche ne juge pas encore une image rendue.
- **Les outils libres se pilotent sans écran**, d'où leur intérêt pour un agent : Godot
  (`--headless`), Blender (`-b`).
- **Les outils de jeu cités par la personne sont libres** : Jolt, Terrain3D, Effekseer et Voxel
  Tools sous MIT, Recast & Detour sous zlib. « Gratuit » se vérifie pourtant outil par outil :
  Remotion n'est gratuit que pour 3 personnes au plus (docs/58 §2).

**Le contenu.** Le parent **#1786** porte six lots, dans cet ordre :
1. **#1787**, cette consignation : la note docs/58, cette section, le renvoi ⚠ de docs/00 et les
   noms du glossaire.
2. **#1788 ∥** : l'outillage d'un projet de création se propose avec la licence de chaque outil,
   sans MCP ni service payant.
3. **#1789 ∥** : une création se vérifie en la rendant. Le juge tranche un critère visuel sur une
   image qui le montre.
4. **#1790** : le banc comparatif joue un terrain « créations » (modèle 3D, illustration, animation
   courte), par Maestro et par un agent seul. Il attend #1788 et #1789.
5. **#1791** : un scénario de jeu naît des créations, et la personne décide de le réaliser, à quel
   niveau, sur une estimation de son coût et de sa durée.
6. **#1792** : le banc joue un petit jeu Godot bâti sur un scénario validé.

**Place dans la file**, sur le rail produit :

| Jalon | Échéance |
| --- | --- |
| « Maestro fait mieux qu'un agent seul » | 2028-01-31 |
| Phase 9 | 2028-02-01 |
| « Maestro 1.0 » | 2028-02-04 |
| « Le niveau visuel », « Maestro simple », « Le mode conception », « Indépendant du modèle » | du 2028-02-07 au 2028-02-10 |
| **« Maestro crée au-delà du web »** | **2028-02-11** (neuf) |

Pourquoi ce rang :
- **après la 1.0**, c'est la réponse de la personne. Élargir la cible avant le go/no-go viserait
  une cible mouvante ([docs/48 §2.2](./48-decision-produit-pro-exploitable.md)) ;
- **après les quatre jalons de fonctionnalités**, parce qu'il s'appuie sur eux. Le cahier d'un
  jeu vient du mode conception, le meilleur modèle par métier vient de l'indépendance du modèle, et
  une personne qui n'est pas développeuse a besoin de Maestro simple ;
- **la date du 2028-02-11 était libre** : aucune autre échéance ne bouge.

**La limite de quatre jalons en chantier**
([docs/48 §0.5](./48-decision-produit-pro-exploitable.md)) appelle un arbitrage écrit, et le voici.
Le jalon neuf n'ouvre aucun travail avant la 1.0 : ses lots sont en `prio::moyenne`, sauf cette
consignation, et la file ne les atteint qu'après les jalons qui le précèdent.

**Les arbitrages rendus.**
- **Un jalon neuf** plutôt qu'un ajout à un jalon existant : le chantier porte ses propres critères
  de sortie (C1 à C4, dans la description du jalon).
- **Les créations avant le jeu**, comme la personne l'a dit. #1788 et #1789 sont parallélisables :
  l'outillage et la vérification ne dépendent pas l'un de l'autre.
- **Le niveau du jeu ne se borne pas.** Il s'estime, et la personne décide (docs/41).
- **Pas de ticket pour l'abonnement** : il suppose des comptes, un serveur et des pièces sur le
  coût réel, que #1791, #1790 et #1792 produiront (docs/58 §4).

**Les réponses de la personne**, le 2026-12-25 :
- **Q1, quand** : « Après la 1.0 », comme recommandé.
- **Q2, le premier domaine** : les créations d'abord, puis le scénario, puis le jeu, au niveau que
  la personne choisit en sachant ce qu'il coûte. À terme, un abonnement dira quel niveau est
  inclus.

**Ne bougent pas** :
- le périmètre de la 1.0 ;
- docs/41, docs/44 et la frontière d'écriture des agents.

**Sont écartés ou différés** :
- **un catalogue d'outils de création câblé dans Maestro** (docs/41) ;
- **des serveurs MCP propres à la création** ;
- **les modèles qui génèrent des images, de la vidéo ou du son**, souvent payants, qui reviennent
  au jalon « Indépendant du modèle » ;
- **l'abonnement**.

> ⚠ **Ce résumé ne fait pas foi.** Les critères de sortie sont dans la description du jalon, et les
> critères de chaque lot dans sa description. L'analyse entière est le corps de #1787.

---

## « Ce que Ruflo a que Maestro n'a pas » — cinq pistes tranchées (2026-12-25)

Cette section vient d'une demande du 2026-12-25 : analyser en profondeur Ruflo (`ruvnet/ruflo`,
anciennement claude-flow, licence MIT), **sans l'installer**, pour savoir ce qu'il a que Maestro n'a
pas. L'étude a été instruite par [`/idee`](../.claude/commands/idee.md) (#1013) et consignée par
#1794. Aucune décision n'est renversée : aucune note de décision n'est donc due, et aucun jalon ne
naît.

> *« fait une recherche et fait une analyse approfondie et méticuleuse de ruflo […] et vois ce qu'il
> a et ce que maestro n'a pas et qui pourrait nous être utile »*

| Milestone | Contenu | Échéance | Suivi |
|---|---|---|---|
| *(aucun, rail produit)* | Une correction qui allège ce que son contrôle exécute se voit : la mesure d'abord, la garde ensuite | — | **#1795** |
| *Maestro fait mieux qu'un agent seul* (jalon existant) | Levier conditionnel : ce qu'aurait coûté une famille moins chère, lu seulement si le verdict bute sur le coût | 2028-01-31 (inchangée) | note du 2026-12-25 sur **#1735** ; #1794 |

**Ce que l'étude a trouvé.** Ruflo étend Claude Code ; il n'exécute pas d'agents lui-même :
- son essaim n'exécute rien, et sa propre ADR-466 le dit ;
- son « 84.8 % SWE-Bench » est une chaîne écrite en dur, que son code contredit ;
- il n'a jamais joué la comparaison face à un agent seul qu'il a conçue.

Ce qu'il a de réel : une boucle d'apprentissage sur résultats vérifiés, un protecteur, un registre
de coût, une console de supervision et une recherche hybride en mémoire. L'étude confirme l'approche
de Maestro par la mesure ([docs/48](./48-decision-produit-pro-exploitable.md) §0.1).

**Le sort des cinq pistes.**
- **P1, une correction n'affaiblit pas ce qui la juge : un ticket, #1795.** C'est le seul manque
  établi en lisant le code. [docs/45](./45-decision-une-tache-verifiee-en-l-executant.md) §2
  rejoue les contrôles à l'identique et ne contre-expertise qu'un contrôle **qui échoue**. Le retour
  à l'agent protège ce qui existait **avant** la tâche. Mais les tests que l'agent écrit pendant la
  tâche peuvent être allégés à la correction, et le contrôle passe alors sans que personne le
  relise. La mesure vient d'abord, sur les passages du banc. La garde suit si un cas est trouvé :
  c'est un **jugement** du vérificateur sur le diff entre deux livraisons, jamais une liste de noms
  de fichiers ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)).
- **P2, mesurer l'effet d'un playbook appliqué : différée.** La limite est déjà écrite
  ([docs/22](./22-auto-amelioration-playbooks.md) §6), et elle a son outil : le banc comparatif
  rejoué avant et après une révision appliquée, avec une règle de retrait écrite avant de jouer. Elle
  se rouvre à la première révision de playbook appliquée après la 1.0.
- **P3, des leçons tirées des succès vérifiés : différée, sans question.** Le gain n'est prouvé
  nulle part, même chez Ruflo. Le choix produit (faire entrer dans le prompt un contenu que personne
  n'a relu) ne se pose que si une mesure le rend utile.
- **P4, le contexte d'un acte après lecture d'un contenu extérieur : écartée.** Aucun agent n'a
  d'outil web par défaut (`DEFAULT_TOOLS`, `maestro/agents/runtime.py`), et l'acte est déjà
  arbitré (#573). Elle se rouvre si un rôle reçoit un outil qui lit le web, par exemple l'outillage
  des créations (#1788).
- **P5, ce qu'aurait coûté une famille moins chère : levier conditionnel du go/no-go**, note sur
  #1735. Ce n'est qu'une lecture du registre, utile seulement si le verdict bute sur le coût ; elle
  ne s'ajoute pas au périmètre de #1737.

**Sa place dans la file.** #1795 ne porte **aucun jalon**. Il ne sert les critères d'aucun jalon
actif. « Le run tient parole », dont c'est le thème, est soldé, et y ajouter un ticket le
dé-solderait. Ouvrir un jalon demanderait l'arbitrage écrit de docs/48 §0.5. Sans jalon, il se range
après tout le rail produit : derrière le go/no-go, la Phase 9 et la 1.0.

> ⚠ **Ce résumé ne fait pas foi.** Les critères sont dans la description de #1795. L'étude
> entière, chemins du code de Ruflo compris, est le corps de #1794.

---

## Au-delà (idées V3+)

- **Des outils pour un fournisseur non-Anthropic, dans Maestro** (objectif O7). Aujourd'hui, seuls les modèles Claude exécutent avec outils : `openai_compat.py` ne fait que du texte. L'outillage généré par « L'équipe sur mesure » est universel par son **format** et se lit par tout agent sur le poste de l'utilisateur. L'exécuter avec outils **dans** Maestro par un autre fournisseur est un chantier à lui seul. Il a été **différé** par l'instruction de #1044 et n'a pas encore de ticket.
  ⚠ **Sorti d'« Au-delà » le 2026-09-24** : c'est le jalon « Indépendant du modèle » et son chantier #1307 ([docs/44](./44-decision-maestro-possede-ses-contrats.md)).
- Marketplace d'agents et de playbooks partageables.
- **Catalogue étendu de fournisseurs** et **sélection automatique du modèle** par coût/latence/souveraineté (la couche d'abstraction, elle, existe dès la Phase 0 ; ici on enrichit le catalogue et l'auto-sélection).
- Apprentissage des préférences de l'équipe (mémoire long terme enrichie).
- Mode « revue par les pairs » entre agents (débat/consensus à la AutoGen).

---

## Jalons de décision (go / no-go)

| Jalon | Question à trancher |
|-------|---------------------|
| Fin Phase 0 | Le pattern orchestrateur-workers donne-t-il des résultats fiables ? |
| Fin Phase 1 | Le parallélisme et l'auto-assignation tiennent-ils la charge cible ? |
| Fin Phase 2 | Les coûts sont-ils maîtrisés et l'UI suffisante au pilotage quotidien ? |
| Fin Phase 3 | Faut-il un framework d'orchestration dédié (LangGraph) ou rester sur l'Agent SDK ? |
| ~~Avant Phase 7~~ **tranché le 2026-08-04** | Maestro travaille-t-il sur les **projets locaux** de l'utilisateur, et selon quel patron d'écriture ? → **oui**, par worktree/branche si versionné et copie + diff sinon, l'application restant une action sensible *(D1/D2, #218)* — *D2 révisée le 2026-09-04 (#703) : fusion continue sous un accord par run si versionné, écriture en place sinon ([docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md))* |
| ~~Avant Phase 9~~ **tranché le 2026-08-04** | L'**application de bureau** est-elle la finalité, ou une enveloppe autour d'un produit qui reste web ? → **une enveloppe** ; lanceur/installeur d'abord, Tauri ensuite, Electron écarté *(D3/D4, #218)* — *D4 renversée le 2026-09-11 (#921) : c'est **Electron** qui est retenu et **Tauri** qui est écarté ; D3 et l'ordre (lanceur → installeur → enveloppe) ne bougent pas ([docs/35 §2](./35-decision-poste-de-bureau-et-disposition.md))* |
| **Fin Phase 7** | La Phase **10 — Continuité & multi-projet** se confirme-t-elle, et avec quel périmètre ? |
| **« Maestro fait mieux qu'un agent seul »** *(rouvert le 2026-10-14, [docs/48](./48-decision-produit-pro-exploitable.md))* | Sur un projet qui dépasse une session, confié par une personne qui ne code pas et repris le lendemain, **Maestro fait-il mieux qu'une session d'agent seule** ? La mesure : trois passages par côté, avec un plancher sur p5. Un NO-GO bloque les jalons de fonctionnalités |
| **Fin Phase 9** *(rouvert le 2026-10-14)* | **Des personnes extérieures** installent-elles le produit et s'en servent-elles **sans aide**, jusqu'à un livrable ? (C11, #1516) |
| **« Maestro 1.0 »** *(neuf le 2026-11-18, section « Maestro 1.0 » plus haut)* | La **version 1.0.0** se publie-t-elle ? Elle suppose les deux verdicts qui la précèdent : le go/no-go en `GO` ou `GO avec réserves`, et la Phase 9 bouclée, C11 compris. Puis elle part par `publier.sh`, s'installe sur un poste neuf, une 0.x s'y met à jour sans rien perdre, et ses notes de version disent ce qu'elle fait et ne fait pas. Un `NO-GO` du go/no-go la bloque |

> **Verdicts rendus.** Chaque jalon est tranché **sur pièces** dans la démo de fin de phase :
> Phase 0 → [docs/11](./11-demo-poc.md), Phase 1 → [docs/12](./12-demo-mvp.md),
> Phase 2 → [docs/13](./13-demo-v1.md), **Phase 3 → [docs/23](./23-demo-v2.md)** (verdict :
> **NO-GO sur LangGraph**, rester sur l'Agent SDK adossé à Temporal pour la durabilité — la
> porte reste ouverte si de vrais flux d'état complexes apparaissent).

### Où vivent les critères de sortie et le verdict, depuis #756

Ce tableau s'est **arrêté à la Phase 3**, et c'est l'une des trois raisons pour lesquelles le
bouclage de fin de phase a disparu du dépôt : une démo servait à trancher une question, les phases
suivantes n'en portaient plus, et **14 milestones se sont fermés sans bilan**. Les quatre documents
ci-dessus restent les bilans qui ont tenu — ils ont tenu parce que c'étaient des **documents**.

Le geste est désormais un **mécanisme**, décrit en entier dans
[docs/10 §3.4](./10-workflow-git.md) et rappelé ici pour que le tableau reste vivant :

- **Les critères de sortie d'une phase vivent dans la description de son milestone**, en section
  `## Critères de sortie` — posés quand la phase se **cadre**, par une personne
  (`bash scripts/gitlab/lib.sh milestone-criteres "<titre>" <fichier>`). Ce sont eux, et non ce
  tableau, qui font foi au bouclage. Un jalon qui n'en porte pas ne peut pas être bouclé : *un
  bouclage sans critère de sortie n'est qu'une opinion*, et des critères rédigés à l'heure du bilan
  seraient l'examen écrit après l'épreuve.
- **Le verdict rendu vit dans la même description**, en section `## Verdict` — `GO`,
  `GO avec réserves` ou `NO-GO`, avec sa date, le compte de critères tenus / en défaut / non
  couverts, et chaque réserve **avec son sort** (ticket ouvert, ou acceptée telle quelle). C'est
  cette section que la convocation (`lib.sh milestones-a-boucler`) interroge pour cesser de
  signaler le jalon.
- **Le rapport qui l'a produit** est `docs/bilans/<slug>.md`, écrit par `/milestone-bilan` et
  **non commité** — comme les présentations de milestone. La section `## Verdict` doit donc se
  suffire à elle-même : c'est elle qui survit.
- **La fermeture du milestone reste une décision humaine**, prise en lisant ce verdict. Aucune
  commande ne ferme un milestone.

> **Reste dû.** Le jalon **« Fin Phase 7 »** ci-dessus n'a **jamais rendu son verdict**, alors que
> les Phases 7 **et** 8 sont fermées — c'est le premier bouclage en retard que ce mécanisme
> rattrape. C'est un **arbitrage produit** et non un mécanisme : il se rend en bouclant la phase
> (`/milestone-bilan "Phase 7 …"`), il est **hors du périmètre de #756**, et il n'a **pas encore de
> ticket** au 2026-08-29.
