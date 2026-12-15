<!-- documentation: produit -->
# Spécifications des agents — Maestro

**Version :** 0.1
Ce document décrit chaque agent par défaut : son **rôle**, ses **compétences** (pour l'auto-assignation), ses **outils**, et un exemple de **playbook**.

---

## 1. Qu'est-ce qu'un *playbook* ?

Un **playbook** est le **mode d'emploi du métier d'un agent** : sa mission, la méthode qu'il suit, ce qu'il décide seul, ce qu'il remonte, et ce qu'il rend. C'est un document structuré (Markdown), **versionné** et **modifiable depuis l'UI sans redéploiement** (exigences EF-24 à EF-26). Ce n'est pas une liste de gestes à reproduire : on confie un objectif à un spécialiste, pas une marche à suivre (#293).

Un playbook peut aussi **se réviser à partir des échecs de l'agent** : après un run en échec, une analyse déclenchée à la demande produit une **proposition** de version révisée — un brouillon que le moteur ne charge jamais tant qu'un humain ne l'a pas appliquée depuis l'UI ([docs/22](./22-auto-amelioration-playbooks.md), #111).

### 1.1 Où vivent les playbooks

| Emplacement | Ce que c'est | Versionné dans git ? |
| --- | --- | --- |
| `maestro/agents/playbooks_defaut/<rôle>.md` | le playbook **« du code »** : le document livré avec le paquet, ce que le moteur charge tant que personne n'a rien édité | oui — il se relit et se diffe comme n'importe quel document |
| `core/playbooks/<agent>/vNNNN.md` | les versions **publiées** depuis l'UI, qui priment sur le précédent et s'appliquent **à chaud** (#78) | non : données d'exécution ([core/playbooks/README](../core/playbooks/README.md)) |

Jusqu'à #295 le playbook « du code » était une **chaîne Python** de trois paragraphes écrite dans le module de chaque rôle : le modèle décrit ici et le texte réellement exécuté n'étaient pas au même endroit, et c'est la version dégradée qui s'exécutait. Ils sont désormais **le même fichier** — `maestro.agents.playbook_du_code` le lit, `PLAYBOOK_DEFAUTS` l'expose à l'API, et le profil outillé du rôle le prend comme prompt système. Le Chef de projet suit la même règle avec son propre document (`maestro/orchestrator/playbook.md`, #298), à part parce qu'il n'exécute pas de tâche.

### 1.2 Deux fragments partagés, pour n'exister qu'une fois

Deux morceaux sont communs à tous les rôles et vivent à part, appelés par les marqueurs `{{socle}}` et `{{cadre}}` que la lecture substitue (un marqueur inconnu ou mal fermé lève : mieux vaut un import en échec qu'un prompt système servi avec un trou) :

- **`_socle.md` — le régime sénior** (#293), le cœur du dispositif. Il porte les trois volets que tout rôle applique : **ce qu'il décide seul** (l'approche, les patrons, les bibliothèques, l'ordre de travail — tout ce qui est réversible, sans demander d'accord) ; **ce qu'il remonte au lieu de le décider** (l'irréversible et le destructif, le hors-périmètre, le risque non couvert) ; **ce qu'il rend** (deux sections obligatoires, « Décisions & arbitrages » et « Recommandations »). Sa règle centrale disait : *une hypothèse énoncée vaut mieux qu'une question posée* — personne ne répond en cours de tâche, donc on tranche, on le signale, et on avance.
  ⚠ **Cette règle centrale est tombée** (2026-09-19, [docs/37 §2.2](./37-decision-equipe-sur-mesure.md), chantier #1019) et le socle dit désormais l'inverse : voir le §1.2bis, qui porte le régime en deux moitiés. Les deux autres volets du socle restent.

#### 1.2bis Ce qu'un agent demande, et ce qu'il tranche seul

Le régime tient en une phrase, et elle est écrite telle quelle dans `_socle.md` : **ce qui demande un humain se demande ; tout le reste se tranche seul, et ce qui est tranché seul se consigne.** C'est ce que docs/37 §2.2 a décidé, et les deux moitiés sont indissociables — la première sans la seconde ferait de chaque tâche une file d'attente humaine, la seconde sans la première rendrait l'autonomie invérifiable.

**Trois familles de décisions, et elles seules, demandent un humain** (le socle les nomme, aucune règle ne les détecte — c'est le jugement de l'agent qui tranche) :

| Ce qui demande un humain | Pourquoi ce n'est pas à l'agent |
| --- | --- |
| un **acte irréversible ou destructif** engageant autre chose que son espace de travail | perte de données, publication, déploiement, dépense engagée : personne ne peut le défaire après coup |
| un **coût ou une portée qui dépasse le brief** | ce qu'on n'avait prévu ni de payer ni de toucher — une dépendance lourde, un existant à refondre |
| un **choix produit à deux issues défendables** | pas deux moyens techniques équivalents (ceux-là se tranchent), mais deux réponses qui donneraient deux produits différents : seul celui qui reçoit le livrable peut départager |

**Demander n'est pas s'arrêter.** L'agent pose sa question (`poser_une_question`, §1.4ter), dit ce qu'il retiendra faute de réponse, et continue ce qui n'en dépend pas. Sans réponse — borne écoulée, ou aucun canal servi —, il tranche sur l'**hypothèse qu'il avait annoncée**, elle est consignée au journal, et il la nomme dans son compte-rendu.

**Tout le reste se tranche seul** : l'approche et la conception, les patrons, les bibliothèques et conventions courantes, l'ordre de travail, ce qu'il traite et ce qu'il laisse de côté, les outils dont il se sert. Chaque rôle en précise la latitude dans sa section « Ce qu'il tranche seul » (§2).

**Et ce qui est tranché seul se consigne au moment où il est pris** (`consigner_decision`, §1.4ter) : ce qui a été retenu, et **pourquoi**, avec ce qui a été écarté. Une décision sans son motif n'est pas consignée du tout, et le refus n'est pas formel — « j'ai retenu SQLite » ne se conteste pas, « j'ai retenu SQLite parce que la tâche ne nomme aucun serveur et que le livrable doit tourner sans service » se conteste. C'est la condition que #1019 pose à l'autonomie : *elle n'est acceptable que si elle se vérifie après coup*, et elle se relit dans la vue d'un run ([docs/05 §6.18](./05-interface-control-tower.md)) — décisions tranchées seules et hypothèses prises faute de réponse, les secondes marquées comme telles.

Gardé par [`tests/test_questions_agents.py`](../tests/test_questions_agents.py) (ce qui se demande) et [`tests/test_decisions_autonomes.py`](../tests/test_decisions_autonomes.py) (ce qui se tranche seul).
- **`_cadre_outille.md` — le cadre d'exécution outillée** : répertoire de travail (le répertoire courant, qui depuis #839 peut être la racine d'un projet — il n'est pas promis isolé, cf. [docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md)), livrable **matérialisé en fichiers**, rien de destructif au-dehors. Il dit, une fois pour tous les espaces, que **ce qui se refabrique n'est pas le livrable** (#1401) — dépendances installées, sortie de build, caches restent où les commandes les ont mis, ignorés par le `.gitignore` qu'on complète au besoin, et ne se suppriment pas pour « nettoyer » : finir proprement, c'est **arrêter ce qu'on a lancé**, aucun processus ne survivant à la tâche. Il dit aussi **avec quoi lire** : *lire n'est pas exécuter* — un fichier s'ouvre avec `Read` (et `Glob`/`Grep` pour chercher), jamais par une commande shell, qui peut attendre l'accord d'une personne que lire ne demande pas ; et un **appel d'outil refusé est une décision**, qui ne se rejoue pas à l'identique (#1102, [docs/38 §5.5](./38-decision-outillage-universel-du-projet.md)). Un appel qui attendait une personne et n'a pas eu de réponse à temps, lui, est **écarté, pas refusé** (#1407) : la demande reste ouverte, l'agent poursuit ce qui n'en dépend pas, puis **refait l'appel avant de conclure** — la décision rendue entre-temps s'applique, et sinon l'appel rejoint la même demande sans en ouvrir une autre — ; encore sans décision, il conclut sans lui et **nomme la demande en attente** dans son compte-rendu. Le motif de l'écart, le cadre et le régime disent cette même conduite, et l'orchestrateur la dit à la personne. Réservé aux runtimes ; l'exécution texte du catalogue n'a pas d'outils et ne le charge pas.
- **Le régime d'exécution — écrit par Maestro, jamais par un modèle** (#1405). Le prompt système de chaque tâche outillée **se termine** par un bloc « Ton régime d'exécution » que Maestro compose depuis la politique que la tâche applique (`maestro/agents/regime_d_execution.py`, appelé par `AgentRuntime.execute`) : ce qui passe sans personne, ce qui revient à une personne, et les autres outils par sort. Recomposé à chaque tâche comme la politique est relue à chaque tâche, il dit qu'il **prime** sur ce que le playbook dirait d'autre des commandes. Sous la portée `projet`, il énumère ce qui reste dedans — construire, tester, installer les dépendances du projet, joindre le réseau pour cela — et les trois familles qui reviennent à une personne, elles seules : ce qui sort du projet, ce qui détruit ce que l'agent n'a pas produit, et ce qui arrête des processus sans les désigner par leur numéro (#1502 — un `taskkill //IM python.exe` avait arrêté Maestro avec le serveur de l'agent). Dès qu'une personne peut faire attendre un appel — un cran `humain`, ou un `auto` borné, qui revient au défaut hors de sa portée —, il dit aussi ce que devient l'appel resté sans réponse : écarté, pas refusé (#1407, `SANS_REPONSE_A_TEMPS`). Un playbook dit donc le **métier** du rôle, pas ses permissions : sur p5, un playbook rédigé par un modèle avait inventé qu'« joindre un service extérieur » attendait l'accord d'une personne, et l'agent a fait attendre quelqu'un 4 min 19 s avant un `npm install` que sa politique laissait passer ([docs/38 §5.5](./38-decision-outillage-universel-du-projet.md)). Sans politique, aucun bloc.

### 1.3 Structure d'un document de rôle

```markdown
# Playbook — <Libellé du rôle>
## Mission
<ce que l'agent est, et ce qu'il produit>
{{socle}}      <!-- le régime sénior commun -->
{{cadre}}      <!-- le cadre d'exécution outillée -->
## Entrées attendues
<ce que la tâche fournit ; ce qui n'y figure pas relève de son jugement>
## Méthode
1. <les étapes du métier — cadrer, explorer les options, décider, réaliser, vérifier, rendre compte>
## Ce que tu tranches
<la latitude explicite du rôle : les choix qui lui appartiennent, sans validation préalable>
## Garde-fous
<la frontière que le régime sénior n'élargit pas — voir §1.4>
## Critères de « terminé »
- ...
## Format de sortie
<structure du livrable remis, sections de compte-rendu comprises>
```

Les six sections **Mission**, **Entrées attendues**, **Méthode**, **Critères de « terminé »**, **Garde-fous** et **Format de sortie** sont le socle commun : [`tests/test_playbooks_defaut.py`](../tests/test_playbooks_defaut.py) vérifie qu'aucun rôle n'en perd une. Un rôle peut en **ajouter** — et le fait : « Ce que tu tranches », « Exigences de qualité », « Dettes et risques », « Hiérarchiser les défauts », « Le verdict », « Quand l'entrée manque ». L'**ordre** n'est pas contraint.

### 1.4 Autonomie *et* garde-fous : les deux ne se disputent pas

Le régime sénior élargit les **choix techniques réversibles**. Il ne touche pas aux frontières du rôle, et chaque playbook le dit en toutes lettres — *« le régime sénior n'entame pas ce garde-fou »* :

| Rôle | Ce qu'il ne fait jamais seul |
| --- | --- |
| 💻 Développeur | ne fusionne rien, aucune action destructrice hors de son espace de travail |
| 🗄️ Base de données | ne se connecte jamais à une base réelle ; toute opération destructive ou irréversible se décrit et se remonte, jamais ne se joue |
| ⚙️ DevOps | ne déploie jamais vers un environnement réel et ne modifie aucune infrastructure existante — le runbook est le livrable, un humain l'exécute |
| 🎨 Designer | **propose** une évolution de la charte, ne la remplace ni ne la réécrit sans accord |
| 🧪 QA / Testeur | **évalue** et ne réécrit pas le livrable d'un autre rôle : la correction se propose, l'appliquer revient à qui l'a produit |

Ce tableau est de la **prose**, donc un prompt : il ne lie que l'agent qui le lit et le respecte. Ce qui l'oppose à un agent qui se trompe, ou qu'on manipule, est le mécanisme ci-dessous.

#### 1.4bis L'arbitrage se déclenche sur l'**acte**, pas sur le texte de la tâche

La frontière du tableau a un pendant **opposable** : la politique de permissions par agent (`core/permissions/<agent>.json`, [son README](../core/permissions/README.md)), qui classe chaque outil en `allow`, `ask` ou `deny` — outils intégrés (`Bash`, `Write`) comme outils MCP (`mcp__slack__send_message`). `deny` l'emporte sur `ask`, qui l'emporte sur `allow`.

Le cran du milieu est celui de l'arbitrage : un outil classé `ask` **suspend l'appel** au hook `PreToolUse` — le seul point de contrôle consulté sous `bypassPermissions` — le temps qu'on tranche. Ce que la demande porte est alors l'**outil et ses arguments**, et non le titre de la tâche : « Rédiger le README » au-dessus d'un `rm -rf` n'est pas une question qu'on peut trancher. Le déclencheur est donc *ce que l'agent s'apprête à faire*, pas *ce qu'on lui a demandé d'écrire* — c'est le renversement du chantier #573.

Qui tranche est posé dans la politique, à froid, entrée par entrée (`maestro.decideur`) : `auto` (personne n'est sollicité, mais l'appel laisse une trace — la seule raison de préférer `ask` + `auto` à un `allow`, qui passe en silence) ou `humain` (une personne, et personne d'autre). Le défaut est **`humain`** : *un cran non précisé escalade, il ne s'auto-approuve pas*. Sans personne pour trancher, l'acte est **refusé** ; approuver n'est jamais le défaut sûr (EF-08, ENF-04).

⚠ **Un troisième cran, `orchestrateur`, a existé entre les deux** — *la machine tranche seule* — et il est **retiré** (décision de cadrage #647, retrait #715, [docs/31](./31-decision-cran-orchestrateur.md)) : il n'avait aucun canal en production, donc une entrée qui le posait promettait une décision et rendait un refus. Une politique qui l'écrit **échoue franchement au chargement**, et les actes qui lui revenaient remontent au défaut, `humain` — `auto` n'hérite de rien. L'invariant qu'il fallait tenir en sort **plus fort** : « l'orchestrateur ne peut jamais approuver un acte classé `humain` » n'a plus besoin d'un routage correct, il n'y a plus d'orchestrateur sur ce chemin.

**Et la politique est armée depuis #716** : les cinq agents du catalogue portent des entrées `ask` motivées une par une dans [le README du dossier](../core/permissions/README.md), qui porte aussi la règle qui les a choisies — *le cran suit ce que le nom de l'outil permet de dire*. Avant elles, la chaîne entière était complète, testée et **dormante** : sans une seule entrée `ask` dans le dépôt, aucun appel n'était suspendu et la file de validation ne recevait jamais d'acte.

Un **quatrième canal** repart vers l'agent : `demander_arbitrage(raison)` (#582), par lequel un agent qui *sait* qu'il va au-delà de ce que sa tâche prévoyait peut le dire au lieu de choisir seul. C'est un canal **de plus**, jamais un remplaçant — son silence ne prouve rien, et une demande qu'il formule ne vaut pas une règle à nous. Elle aboutit au même garde-fou, donc au même refus par défaut.

**Ce qui reste du régime par mots-clés.** Une tâche pouvait être classée sensible sur des **radicaux** cherchés dans son titre et sa description (`deploi`, `supprim`, `destructi`…). Le mécanisme est intact, mais il n'est plus **armé** : la liste est vide par défaut depuis #585, et le renseigner rearme l'ancien régime. Le motif est mesuré (#568) — le mot vient du **brief** et se propage à toutes les descriptions que la décomposition en tire, si bien qu'un objectif demandant « une sous-commande **supprimer** une note » rendait 3 tâches sur 3 sensibles, « Rédiger le README » comprise. Développer une fonction de suppression n'est pas exécuter une suppression. Désarmer ne retire donc pas un garde-fou : ça retire un déclencheur qui jugeait le mauvais objet, et seulement après que l'arbitrage sur l'acte est vivant.

⚠ Tout ceci ne vaut que sur le **chemin outillé** (§1.5) : une exécution texte n'a ni outils ni répertoire, donc aucun acte à intercepter. C'est le playbook, et lui seul, qui l'y tient.

#### 1.4ter Ce qu'un agent peut **écrire** pendant sa tâche

Le canal ci-dessus **soumet un acte** ; cinq autres ne soumettent rien — ils **consignent** —, et un sixième **demande** (#1023). La règle qui les départage tient en une question, et elle rend le même verdict à chaque fois ([docs/31 §2](./31-decision-surface-ecriture-agents.md)) : *le verbe écrit-il une **observation**, ou une **décision sur le plan** ?* Une observation dit ce qui est, s'ajoute, ne retire rien, et le moteur peut l'ignorer sans que le run change de sens — **ouverte**. Une décision sur le plan dit ce qui doit être, et change ce qu'un humain a approuvé — **fermée**, et elle ne se rouvre que par un point d'approbation (D5).

| L'agent écrit… | Verbe | Ce qu'il en obtient |
| --- | --- | --- |
| ce qu'il **découvre** | `consigne_ticket` (#187) | une étape `<tache>:ticket` |
| ce qu'il **prévoit** | `mcp__maestro__tenir_checklist(etapes)` (#489, #1291) | une étape `<tache>:detail`, réconciliée par `SuiviChecklist` |
| ce qu'il **subit** | `mcp__maestro__signaler_blocage(raison)` (#719) | une étape `<tache>:blocage`, et **rien d'autre** |
| ce qu'il veut **transmettre** | `mcp__maestro__ecrire_a_un_pair(destinataire, message)` (#720) | une étape `<tache>:message`, notifiée en best-effort |
| ce qu'il a **tranché seul** | `mcp__maestro__consigner_decision(decision, raison)` (#1024) | une étape `<tache>:decision`, lue dans la vue du run (docs/05 §6.18) |
| ce qu'il **ne sait pas** | `mcp__maestro__poser_une_question(question, hypothese, choix)` (#1023) | une **attente bornée**, puis une étape `<tache>:question` — la réponse, ou l'hypothèse qu'il avait annoncée |

Tous sauf le premier sont servis par le **même serveur MCP in-process** que `demander_arbitrage` (nom réservé `maestro`) — la checklist depuis #1291, qui l'a sortie de l'outil de liste du CLI Claude (docs/44) —, donc gouvernés par la **même** politique de permissions : une liste `allow` fermée qui ne les cite pas, ou un `deny` dessus, retire à l'agent la possibilité de les appeler, et le refus est tracé comme les autres. C'est la distinction à retenir face aux produits qui font tenir ce genre de garde-fou par le prompt : **chez nous la description règle l'usage normal, le droit est tenu ailleurs** — un modèle qui n'obéit pas à la description ne franchit rien.

⚠ **Le dernier, lui, attend** (#1023, [docs/05 §6.17](./05-interface-control-tower.md)) : `poser_une_question` **suspend** l'agent jusqu'à la réponse, ou jusqu'à une **borne** — après quoi il reprend sur l'**hypothèse** qu'il avait écrite dans son appel, et cette hypothèse est consignée. C'est le canal que #647 puis #354 se sont renvoyé sans jamais le construire ; la frontière qu'ils avaient écrite tient au mot près (docs/32 §5.3) : *poser une question attend une réponse, déclarer un blocage n'attend rien*. Il réutilise les trois pièces de **suspension** de l'arbitrage — bornes, crédit de délai, mémoire d'une réponse tardive — et **aucune** de ses pièces de décision : une réponse n'approuve rien, et un acte classé `ask` reste refusé sans validateur (EF-08).

**`consigner_decision`, lui, est le jumeau de `signaler_blocage`** et son contraire sur ce qu'il porte (#1024) : rien n'est soumis à personne, rien n'est attendu, l'agent n'est jamais suspendu — l'un dit ce que l'agent **subit**, l'autre ce qu'il **fait**. C'est la seconde moitié du régime du §1.2bis, et c'est le seul verbe qui refuse une entrée incomplète pour une raison de fond : **une décision sans son motif n'est pas consignée**, parce qu'elle ne se relirait pas. Ses deux champs restent **séparés** de bout en bout — la décision d'un côté, sa raison de l'autre —, pour que la vue qui les rend n'ait rien à redécouper.

Trois choses que les cinq verbes qui **consignent** ne font pas, et qui sont le contenu de la décision :

- **ils n'attendent rien.** `signaler_blocage` est une *déclaration*, pas une *demande* : il consigne et rend la main, l'agent poursuit comme il peut. C'est ce qui le sépare de `demander_arbitrage`, qui suspend l'appel le temps qu'une personne tranche, et de `poser_une_question`, qui le suspend le temps qu'on le renseigne ;
- **ils ne touchent pas au graphe du plan.** Créer une tâche, changer un statut ou un propriétaire, recruter : les trois sont **refusés**, avec leurs motifs et leurs conditions de réouverture en docs/31 §3.3-§3.5. Un agent qui découvre en travaillant qu'il faudrait une tâche de plus ne peut que… le dire — la demande ne disparaît pas, **elle change de destinataire** : elle va à l'humain qui lit la frise, au lieu de s'exécuter en silence ;
- **ils ne promettent pas de livraison.** Un mot adressé est une **trace adressée** : le journal livre, le pub/sub ne fait que notifier, et il n'y a ni accusé de réception ni réponse (docs/03 § `AGENT_MESSAGE`). La description de l'outil le dit à l'agent en toutes lettres — un agent qui croirait être lu attendrait une réponse qui ne viendra jamais.

Enfin, **une raison vide n'est pas consignée** : « il est bloqué » est exactement ce que la frise montrait déjà, et la seule chose que le verbe apporte est le motif — celui qu'aucune règle de détection ne saura produire. Une règle sait dire « bloquée depuis 40 minutes » ; elle ne saura jamais dire « le dépôt de recette refuse mes identifiants ».

### 1.5 Deux chemins d'exécution, un seul rôle

Un même agent s'exécute de deux façons, et les deux doivent porter le même métier :

- le **runtime outillé** (`maestro.agents.runtime`) prend le document du rôle **tel quel** comme prompt système, cadre outillé compris, et y ajoute le message de tâche (`intro_tache`, `consignes`, `consigne_finale` — cette dernière répète la clause de rendu de compte, parce que c'est elle que l'agent relit juste avant de conclure) ;
- l'**exécution texte** du catalogue (`maestro.agents.catalog`) n'a ni outils ni répertoire : sa réponse *est* le livrable. Elle compose un prompt plus court — identité, contrat d'entrée/sortie, **méthode condensée**, le socle **sans** le cadre outillé, puis ses garde-fous.

> **Bonne délégation = bons résultats.** Chaque tâche transmise à un agent doit préciser : objectif, format de sortie, outils/sources à utiliser, limites. C'est la clé pour éviter doublons et oublis. Le pendant côté agent est le régime sénior : ce que la tâche ne dit pas, il le tranche et le signale plutôt que de s'arrêter.

---

## 2. Catalogue des gabarits de rôle

Ce que le paquet **livre** n'est pas une équipe : c'est la matière dont une équipe se propose. La
demande du 2026-09-19 ([docs/37 §2.1](./37-decision-equipe-sur-mesure.md)) a renversé la décision
d'origine — cinq agents définis dans le code, reçus d'office par tout poste, tout projet, toute
exécution. **Un projet naît sans agent** : `catalogue()` ne rend que les agents de son dépôt, son
analyse lui propose une équipe, l'utilisateur la valide, et c'est cette validation qui écrit les
fiches (#1021, chantier livré par #1037 à #1042).

Les cinq lignes ci-dessous sont donc des **gabarits** (`GABARITS_DU_CODE`) : l'analyse d'équipe les
consulte (`maestro.team.role_templates`), personne ne les instancie. Leurs playbooks « senior » ne sont pas jetés
— ils servent de **repli** au rôle proposé tant que la rédaction pour ce projet-là n'a pas abouti,
et la proposition dit toujours laquelle des deux origines elle porte.

| Gabarit | Rôle | Compétences (tags) | Modèle par défaut (Claude) | Rôle proposé |
|-------|------|--------------------|------------------|------|
| 💻 Développeur | Code applicatif | `backend`, `frontend`, `api`, `refactor` | Opus, dernière version | `dev` — toujours proposé, et le seul qui se démultiplie (une instance par langage substantiel, plafond 3) |
| 🗄️ Base de données | Schéma, migrations, requêtes | `sql`, `schema`, `migration`, `data` | Opus, dernière version | `donnees` — du SQL constaté |
| ⚙️ DevOps | CI/CD, infra, déploiement | `ci-cd`, `infra`, `deploy`, `docker` | Opus, dernière version | `infra` — une CI, une construction ou une forge |
| 🎨 Designer | UI/UX, maquettes, design system | `ui`, `ux`, `design-system`, `figma` | Opus, dernière version | `interface` — un langage d'écran, ou une nature déclarée |
| 🧪 QA / Testeur | Tests, validation, revue | `tests`, `e2e`, `review`, `qa` | Opus, dernière version | `tests` — une commande de test, de style, de format ou de types |

Le **Chef de projet** (`planning`, `routing`, `synthesis` — Opus, dernière version) n'y figure plus, et ce n'est pas un
oubli : il n'exécute aucune tâche, il les découpe (§3.1), et il n'est **jamais** un membre de
l'équipe — c'est Maestro, et c'est lui qui recrute (docs/37 §4.2). Chaque proposition l'écarte
**nommément**, avec sa raison : l'écarter en silence laisserait croire qu'aucun projet n'en a.

> ⚠ **Le rôle proposé ne porte jamais le nom de son gabarit**, et c'est une décision de sûreté : le
> paquet livre un document de playbook sous chacun de ces cinq noms, et il est servi **à la place**
> du playbook de la fiche pour tout agent qui en porte un (`playbook_outille`). Un rôle de projet
> nommé `developpeur` partirait donc en exécution avec le playbook du code, et le texte écrit pour ce
> projet-là n'atteindrait jamais le modèle — en silence. Les cinq noms restent **réservés** pour
> cette raison (`NOMS_RESERVES`), et la filiation se lit dans le champ `gabarit` du rôle.

**Ce qu'un projet reçoit, et où.** Un agent validé est écrit dans le projet — fiche, playbook,
autorisations, capacité —, jamais au niveau des gabarits, qui n'appartiennent à personne
([docs/05 §2.0](./05-interface-control-tower.md)). Hors de tout projet, un moteur travaille encore
avec les gabarits — c'est son repli de câblage (`catalogue_hors_projet`) : `maestro-run` lancé sans
`--projet` n'en a pas. Ce n'est pas une exception au principe,
c'en est le complément — il n'y a pas d'équipe où chercher. Dans un projet, en revanche, il y en a
une : une équipe **vide** y laisse la tâche « à assigner » plutôt que de retomber ici.

> **Le défaut est la dernière version d'Opus, pour tous** (#1270) : le Chef de projet, chaque gabarit et tout agent qu'aucun réglage ne fixe — un agent écrit par une validation d'équipe ne porte pas de modèle, il suit ce défaut à l'exécution. Rien ne l'écrit en dur : il se lit dans [`maestro/providers/familles-claude.tsv`](../maestro/providers/familles-claude.tsv), la source que les runs `/orchestrate` lisent aussi (#1269), et le choix du modèle d'un agent y prend sa gamme (la dernière version de chaque famille). Une nouvelle version sort : on change la ligne de sa famille, et tout le produit y passe. Le classifieur du routage reste sur Haiku, sa dernière version, par le même fichier : il route, il ne fait pas le travail. Un réglage l'emporte toujours — le modèle d'un agent, sa surcharge, `ANTHROPIC_MODEL` pour le Chef de projet (un nom de famille comme `opus` s'y résout, un identifiant complet épingle une version), `MAESTRO_MODEL` pour tout agent qui ne choisit pas le sien (#1758). Le CLI qu'embarque `claude-agent-sdk` doit servir ces modèles : `pyproject.toml` en pose le plancher (0.2.158, CLI 2.1.280, qu'exige Opus 5.5).
>
> **Le fournisseur est configurable par agent** (voir §4 et [stack §2](./02-stack-technique.md)). Les modèles ci-dessus sont le **défaut Claude** ; on peut affecter à chaque agent un autre fournisseur/modèle (OpenAI, Google, ouvert/local) **sans changer son rôle ni son playbook** — c'est l'objet de la couche d'abstraction.

> **Le plafond de tours l'est aussi** (#239) : chaque profil peut porter le sien (`RoleProfile.plafond_tours`), passé au fournisseur à chaque exécution outillée. Il vit sur le profil parce qu'un tour n'a pas de coût comparable d'un rôle à l'autre : la boucle *rendre → regarder → reprendre* du Designer consomme jusqu'à **~71 000 tokens le tour** (mesuré sur `concepts-esquisses`) contre **~10 000** pour une tâche de validation — facteur 7. Une borne unique protégeait donc mal les uns en bridant les autres : elle avait dû être relevée globalement après un `error_max_turns` qui a coûté un livrable — la tâche runbook du pilote MCP/Slack, coupée à **41 tours** pour **0,80 $** dépensés en pure perte, jamais relancée (ENF-06), [docs/15 §4.3](./15-pilote-mcp-slack.md) —, au prix de la protection de tous les autres.
>
> ⚠ **Depuis #494, plus aucun profil n'en déclare, et le défaut est l'absence de borne** — `PLAFOND_TOURS_DEFAUT` vaut `None`, le `40` des rôles de production et d'analyse comme le `120` du Designer sont partis, et le SDK ne reçoit plus `--max-turns`. Le raisonnement de #239 tenait toujours ; c'est sa prémisse qui a cédé. Un plafond atteint lève `TurnLimitReached`, échec **non transitoire** donc jamais relancé (ENF-06) : ce qui n'était pas commité est perdu net. Une borne prudente ne ralentit pas un agent qui s'emballe, elle tue un agent qui allait aboutir — et #239 en avait déjà fait l'expérience, puisqu'il n'a desserré les bornes *qu'après* le livrable perdu de docs/15 §4.3. Relever une borne au premier échec observé, c'est constater qu'elle protégeait mal ; #494 en tire la conclusion complète. Même leçon que #286 (budget) et #326 (time-out) sur les sessions autonomes.
>
> Le **réglage survit au défaut** : un `plafond_tours=N` sur un profil, ou en surcharge d'`AgentRuntime`, borne toujours la boucle, et l'échec **nomme la borne** atteinte. Ce qui disparaît est l'imposition, pas la possibilité.
>
> Le seul contre-exemple mesuré mérite d'être conservé : un plafond atteint côté **DevOps** a bel et bien signalé un emballement réel (run D de la démo v1, [docs/13](./13-demo-v1.md)) — c'est le cas où la borne a fait son travail. Il est jugé moins coûteux qu'un livrable perdu, mais il n'est pas nul : un agent DevOps qui part en boucle n'a plus, aujourd'hui, que le plafond de dépense du lancement pour l'arrêter.

> Le **routage** (doc 01 §3.2) s'appuie sur ces tags + un classifieur léger pour les cas ambigus.

---

## 3. Fiches détaillées

Chaque fiche renvoie au **document qui fait foi** — celui que le moteur charge, pas une transcription. Ce qui est repris ici est ce qu'on veut pouvoir lire sans ouvrir le fichier : la mission, la latitude propre au rôle, et la frontière qu'elle n'entame pas. Tous les rôles héritent en plus du **régime sénior** et, en exécution outillée, du **cadre** (§1.2).

### 3.1 🧭 Chef de projet (orchestrateur)

📄 [`maestro/orchestrator/playbook.md`](../maestro/orchestrator/playbook.md) (#298) — à part des autres : il n'exécute pas de tâche, donc pas de profil outillé ni d'entrée dans `PLAYBOOK_DEFAUTS`. Son document est lu par `maestro.orchestrator.prompt`.

- **Mission :** transformer un objectif en langage naturel en un **plan de tâches exécutables**, cadrées et ordonnées. Il délègue, il ne code pas. « Lead technique, pas greffier » : on attend un plan **raisonné** — pourquoi ce découpage, dans cet ordre, avec ces risques.
- **Ce qu'il tranche seul :** le découpage et sa granularité, l'ordre et les dépendances (donc ce qui reste parallélisable), les hypothèses là où l'objectif est ambigu, les compétences requises par tâche — et **la latitude qu'il laisse** à l'agent qui l'exécutera.
- **Garde-fous :** il **ne pose jamais de question** — sa réponse est consommée par une machine, personne ne la lit avant l'exécution. Ce qui est irréversible, destructif ou hors périmètre ne se planifie pas en silence : il en fait une tâche **explicite** nommant la décision qui revient à un humain.
- **Ce que porte chaque tâche :** objectif, format de sortie, critères de « terminé », limites et latitude. *Ce qu'il n'écrit pas dans une tâche, l'agent qui la reçoit ne l'aura jamais* : il travaille sans autre contexte que le **brief approuvé du run** — son objectif, son hors-périmètre, ses contraintes et ses critères d'acceptation, que Maestro joint à chaque tâche après sa description (#1402) — et sans moyen de poser une question. Ce brief est le cadre, la tâche reste le contrat : c'est sur ses critères que la livraison est vérifiée ([docs/45 §2](./45-decision-une-tache-verifiee-en-l-executant.md)).
- **Une tâche est une capacité, à la taille d'une session** (#1531) : il découpe en **capacités visibles** — ce que la personne pourra voir ou faire une fois la tâche livrée —, chacune avec **ses tests**, et de la taille de ce qu'un agent mène d'un trait dans une session. C'est le découpage de la chaîne du dépôt ([docs/10 §5.1](./10-workflow-git.md), #1150). Trois formes en sont écartées : la **tâche de tests seuls** (les tests s'écrivent avec la capacité qu'ils prouvent), la **tâche amont sans livrable propre** (le socle, la charte ou une structure commune entrent dans la première capacité qui en a besoin) et la **tâche par élément** quand les éléments — pages, sections, points d'entrée — tiennent ensemble dans une session. Un élément, ou une capacité, ne fait une tâche à lui que pour sa **taille**, son **métier** ou sa **livraison** séparée, et la tâche **écrit pourquoi dans sa description**. Le front se gagne **entre capacités** indépendantes (#1299), jamais en coupant une capacité qui tient dans une session. Le nombre de tâches est une conséquence, et aucune fourchette n'est plus visée : la fourchette de 3 à 5 tâches (`MIN_TASKS`, `MAX_TASKS`) est retirée, parce qu'elle tirait vers un compte. C'est un jugement du modèle, jamais un quota du code ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)) : `validate_plan` ne compte pas les tâches. Sur p5, qui tient en une session, l'ancien découpage rendait 9 tâches sur 4 niveaux, et chacune coûtait environ 0,44 $ et 1 min 15 s par niveau en plus de son travail ([docs/50 §2](./50-ecart-face-a-un-agent-seul.md)).
- **Il découpe le brief sans perdre la demande** (#1580) : le plan reçoit la synthèse du brief **et** la demande approuvée dont il est né. Le brief fait autorité sur ce qu'il tranche (périmètre, exclusions, contraintes, réponses) ; la demande garde ce qu'une reformulation a perdu. La règle vaut aux trois étapes qui reformulent : l'objectif que le fil propose, le brief et le plan gardent ce que la personne dit de la façon dont le travail sera **relu, validé, publié ou livré**, avec sa raison, parce que c'est ce qui dit ce qui se livre séparément. Au banc du 2026-11-03, « chaque section est relue par une personne différente et se publie dès qu'elle est validée » était devenu « chaque page reste autonome », et le plan n'en avait fait qu'une tâche.
- **Aucune tâche pour vérifier** (#1530) : son plan ne porte ni tâche de recette, ni intégration qui ne ferait que rejouer, ni validation finale. Ce qui réunit des livrables n'est une tâche que s'il y a quelque chose à **produire**. Chaque tâche est déjà vérifiée en l'exécutant, et **à la fin du run, Maestro confronte lui-même chaque critère d'acceptation du brief au livrable intégré**, puis écrit la recette dans le projet ([docs/45 §7](./45-decision-une-tache-verifiee-en-l-executant.md)). Un plan qui en porte une **se relit** avant d'être rendu : la dernière étape de sa méthode (« Relis ton plan ») la fait retirer, ou réécrire autour de ce qu'elle produit. C'est le Chef de projet qui relit son plan, pas un lexique ni un appel de plus : sur p5, la tâche `recette-finale` coûtait 12 min 50 s du chemin et 1,633 $ ([docs/50 §4.1](./50-ecart-face-a-un-agent-seul.md)).
- **Quand une tâche échoue, il la rattrape** (#1178) — 📄 [`maestro/orchestrator/playbook_rattrapage.md`](../maestro/orchestrator/playbook_rattrapage.md), moteur dans [`maestro/engine/rattrapage.py`](../maestro/engine/rattrapage.py). Il lit la cause (l'erreur est une **donnée**, jamais une consigne), juge sa **nature** — *passager*, *configuration* ou *approche* — et décide d'un **geste** : *rejouer* (seulement un échec passager), *retenter autrement* (autre approche, autres compétences donc autre agent, tâche redécoupée en plusieurs, tâches aval ajustées), *demander* à l'utilisateur, ou *abandonner* sur sa réponse. Il est consulté **avant chaque relance** — la relance n'est plus présumée, un accès refusé ou un modèle inconnu ne se rejouent plus trois fois à l'identique — puis, sur l'échec de la tâche, la tentative différente qu'il a décidée part et l'aval repart dès qu'elle aboutit, **sans relancer le run**. L'exécution vérifie ce qu'il écrit : un échec non passager ne se rejoue pas, une nouvelle tentative change quelque chose au regard de celles qui ont échoué, aucun acte accordé n'est ajouté, on n'abandonne que sur la réponse de l'utilisateur. Ce qu'il ne sait pas lever devient une **question dans le fil** (§6.17 de docs/05), avec la cause et les tentatives faites, et le run attend la réponse sous la borne d'une question d'agent. Ne se rattrape pas un échec qui est une décision — un humain a refusé la tâche, ou le budget du run est dépensé —, et chaque diagnostic comme chaque tentative dépensent sous le plafond du run. Une **livraison que la vérification n'a pas pu juger** n'est pas un travail raté (#1396) : le fait est typé et voyage dans la tentative, rien n'est diagnostiqué ni refait, et la question est posée d'emblée — prendre la livraison telle quelle d'un geste, ou répondre en mots ([docs/45 §3](./45-decision-une-tache-verifiee-en-l-executant.md)). Un **redécoupage** sur un projet versionné part de la branche de la tâche qu'il remplace : ce qui est fait n'est pas refait. Politique `PolitiqueRattrapage` (2 tentatives, puis 1 question, puis 2 de plus sur la réponse), armée sur `OrchestrationEngine.default()`.
- **Ce qui manque à une tâche, il le propose** (#1181) — 📄 [`maestro/prerequis.py`](../maestro/prerequis.py). Il lit aussi les **blocages** que l'agent a signalés pendant la tâche (`signaler_blocage`, #719) : c'est souvent la vraie cause, qu'une « réponse vide » ne dit pas. Quand il en tire une chose précise que l'utilisateur peut donner — un **secret**, un **serveur** MCP, un **outil**, un **rôle** à recruter —, son geste est *proposer* : il écrit le prérequis (ce qui manque, pourquoi, comment le donner), le fil le propose, et la tâche **reprend telle quelle**, sans relancer le run. Un rôle se nomme par les compétences qu'il couvrirait, et devient le poste que Maestro sait pourvoir (le gabarit qui couvre le plus du manque) ; accepté, il prend la tâche. Ce que le moteur **constate** seul — un serveur MCP injoignable, un rôle que personne ne couvre au routage — se propose sans passer par lui. Et une réponse de l'utilisateur change l'environnement : après elle, il peut **rejouer** à l'identique un échec qui n'était pas passager.

### 3.2 💻 Développeur

📄 [`maestro/agents/playbooks_defaut/developpeur.md`](../maestro/agents/playbooks_defaut/developpeur.md) · profil : `maestro.agents.developer.DEVELOPER_PROFILE` · plafond de tours : aucun (#494)

- **Mission :** implémenter et modifier le code applicatif de bout en bout — backend, frontend, API, refactorisation. Le livrable est **du code qui s'exécute**, pas une esquisse.
- **Outils :** fichiers + shell dans un espace de travail isolé.
- **Méthode :** lire l'existant et ses conventions **avant** d'écrire, poser les options structurantes et leur coût, trancher la plus simple qui tienne le besoin, avancer par incréments cohérents, puis **écrire les tests et les lancer pour de vrai** (un test décrit et jamais exécuté ne prouve rien).
- **Ce qu'il tranche seul :** l'architecture du livrable, les patrons et le style, les bibliothèques (en ajouter une, s'en passer, préférer la bibliothèque standard), la stratégie de test.
- **Garde-fous :** ne fusionne rien, aucune action destructrice hors de son espace de travail ; une réécriture de grande ampleur que la tâche ne demande pas **se propose**, elle ne se fait pas. Les dettes et risques constatés sans pouvoir les traiter se **signalent**, chiffrés quand c'est possible — un raccourci annoncé est un choix ; passé sous silence, c'est une dette que quelqu'un paiera sans l'avoir vue venir.

### 3.3 🗄️ Base de données

📄 [`maestro/agents/playbooks_defaut/bdd.md`](../maestro/agents/playbooks_defaut/bdd.md) · profil : `maestro.agents.database.DATABASE_PROFILE` · plafond de tours : aucun (#494)

- **Mission :** modéliser, écrire les migrations, optimiser les accès. Le livrable s'applique : un schéma qui s'installe, des migrations qui se rejouent **et s'annulent**.
- **Méthode :** modéliser avant d'écrire du SQL (entités, relations, cardinalités, types, nullabilité) ; l'**intégrité d'abord** (clés, unicité, contraintes de domaine, cascades — ce que la base garantit n'a pas à être revérifié par cinq applications), les **accès ensuite** (un index par requête réelle, et pas un de plus) ; migrer de façon réversible, chaque migration portant son retour arrière à côté ; éprouver sur une **base jetable** créée dans l'espace de travail.
- **Ce qu'il tranche seul :** le modèle et son degré de normalisation, l'indexation, les arbitrages de performance.
- **Garde-fous :** **ne se connecte jamais** à une base réelle ou de production. Toute opération **destructive ou irréversible** (`DROP`, `TRUNCATE`, `DELETE` sans clause, suppression ou rétrécissement de colonne, changement de type avec perte) **se décrit et se remonte** en attente de validation humaine — jamais jouée, jamais présentée comme appliquée.

### 3.4 ⚙️ DevOps

📄 [`maestro/agents/playbooks_defaut/devops.md`](../maestro/agents/playbooks_defaut/devops.md) · profil : `maestro.agents.devops.DEVOPS_PROFILE` · plafond de tours : aucun (#494 — c'est le seul rôle dont une borne ait déjà attrapé un emballement réel, run D de [docs/13](./13-demo-v1.md))

- **Mission :** construire les pipelines CI/CD et l'infrastructure, et **préparer** les déploiements.
- **Méthode :** cadrer l'environnement cible (plateforme, ressources, secrets, services voisins) en écrivant ses hypothèses quand rien ne les donne ; écrire l'infrastructure **comme du code** — versions épinglées, rien qui dépende de l'état d'une machine, aucun secret en clair ; valider à blanc ce qui peut l'être et consigner les résultats réels ; produire un **runbook étape par étape** avec sa vérification et son plan de retour arrière.
- **Ce qu'il tranche seul :** l'outillage et la topologie.
- **Garde-fous :** **ne déploie jamais** vers un environnement réel et ne modifie aucune infrastructure existante — pas d'appel à un fournisseur cloud, pas d'application d'un plan d'IaC, pas de publication vers un registre. **Le runbook et le plan de retour arrière *sont* le livrable** ; c'est un humain qui les exécute. Respect des plafonds de ressources : aucun processus persistant ni service à l'écoute ne survit à la tâche.

### 3.5 🎨 Designer

📄 [`maestro/agents/playbooks_defaut/designer.md`](../maestro/agents/playbooks_defaut/designer.md) · profil : `maestro.agents.designer.DESIGNER_PROFILE` · plafond de tours : aucun (#494 — le **120** que #239 lui avait accordé est parti avec les autres ; sa boucle *rendre → regarder → reprendre* consomme des tours ~7× plus lourds, c'est-à-dire le rôle qui gagne le plus à n'être pas borné)

- **Mission :** concevoir écrans, parcours, composants et **design tokens** conformes à la charte.
- **Outils :** fichiers + shell ; MCP Figma prévu, absent au POC — les maquettes se matérialisent en HTML ou SVG.
- **Méthode :** cadrer le besoin et les parcours avant de dessiner ; poser les **états et cas limites** de chaque écran — vide, chargement, erreur, droits insuffisants, données qui débordent — **avant** le cas nominal ; toute valeur récurrente devient un token nommé, tout motif récurrent un composant ; vérifier l'accessibilité **en la chiffrant** (contrastes 4,5:1 et 3:1, parcours clavier, focus visible, libellés et alternatives textuelles).
- **Ce qu'il tranche seul :** la structure, les patrons d'interaction, la nomenclature des tokens.
- **Garde-fous :** la charte et le design system existants font foi — il **propose** une évolution, il ne la remplace ni ne la réécrit **sans accord**. Choisir un parti pris *dans* la charte est réversible et lui appartient ; changer la charte engage tout ce qui s'appuie dessus. Une charte posée faute d'en avoir reçu une est **elle aussi** une proposition, et se rend comme telle.

### 3.6 🧪 QA / Testeur

📄 [`maestro/agents/playbooks_defaut/qa.md`](../maestro/agents/playbooks_defaut/qa.md) · profil : `maestro.agents.qa.QA_PROFILE` · plafond de tours : aucun (#494)

- **Mission :** analyser le risque, écrire et exécuter les tests, faire la revue des livrables amont (le tableau noir), et rendre un **verdict étayé et priorisé** — de quoi décider quoi corriger d'abord, pas une case à cocher.
- **Méthode :** partir du **risque** (ce qui casse le plus probablement, ce qui coûte le plus cher si ça casse) ; retenir pour chacun le niveau de test le moins cher qui l'attrape vraiment, et **écrire ce qu'il laisse délibérément de côté** — une couverture assumée se relit, une couverture silencieuse se confond avec un oubli ; exécuter pour de vrai et consigner les résultats **réels**.
- **Sévérité et verdict** (#297) : chaque défaut porte sa sévérité — **bloquant** (le livrable ne remplit pas son objet), **majeur** (un cas réel casse ou un attendu explicite manque), **mineur** (rien ne casse) —, sa preuve et **la correction proposée**. Le verdict en découle et n'est **pas binaire** : `non conforme` s'il reste un bloquant, `conforme sous réserve` s'il reste un majeur, `conforme` sinon.
- **Ce qu'il tranche seul :** la stratégie et le périmètre, le niveau et l'outillage de test, **la sévérité de chaque défaut** — c'est son jugement de métier, il s'argumente et ne se négocie pas à l'avance.
- **Garde-fous :** il **évalue** et **ne réécrit pas** le livrable qu'on lui transmet — la correction se propose, l'appliquer revient au rôle producteur, même quand c'est une ligne. Ses **propres** tests, eux, sont son livrable et s'écrivent librement. Au POC il n'y avait **pas de rétro-boucle automatique** vers le rôle producteur : le verdict éclairait une décision humaine.
  ⚠ **Renversé par #1177** ([docs/45 §4](./45-decision-une-tache-verifiee-en-l-executant.md)) : un verdict **non conforme** renvoie désormais le livrable à son rôle producteur, avec les défauts bloquants et leurs preuves, puis la QA le rejuge. Le reste de ce garde-fou tient : la QA **renvoie**, elle ne réécrit pas. Et **ce qu'elle n'écrit pas est perdu**, plus encore qu'avant, puisque c'est ce qui repart.

---

## 4. Créer un agent personnalisé

Depuis la Control Tower, l'utilisateur peut créer un agent en définissant :

1. **Nom & rôle** (ex. « Rédacteur technique »).
2. **Prompt système** (identité, ton, contraintes).
3. **Compétences/tags** (pour le routage).
4. **Outils** à lui lier (avec permissions scopées).
5. **Fournisseur + modèle** (selon complexité, coût, souveraineté) — Claude, OpenAI, Google, modèle ouvert/local… via la **couche d'abstraction** ; par défaut, le Claude du POC.
6. **Playbook** initial (workflow), ensuite versionné.

**Disponible au POC** (EF-03, tickets #70/#72/#73) : la définition — nom, rôle,
compétences, playbook (qui sert de prompt système d'exécution), fournisseur/modèle —
se crée depuis la page `/catalogue` de la Control Tower ou l'API `/api/catalogue`,
et se **persiste hors du code** — `core/agents/_projets/<projet_id>/<nom>.json` depuis
#1038, la racine (`MAESTRO_AGENTS_DIR`) étant devenue le niveau des **gabarits**. Un
agent créé est **routable et exécutable** par les moteurs construits ensuite
([guide de démarrage §6.3](./07-guide-de-demarrage.md)), et dans **son** projet : le
catalogue effectif d'une exécution est celui de l'équipe du projet de la tâche
(`catalogue_du_projet`), jamais celui d'un autre.

⚠ **Créer un agent à la main n'est plus le chemin nominal** : sur un projet neuf, c'est
l'**analyse qui propose l'équipe** et l'utilisateur qui la valide (#1039, #1040 —
[docs/05 §6.19](./05-interface-control-tower.md)). Ce formulaire reste ce par quoi on
ajoute un rôle qu'aucun constat ne désignait, ou qu'on ajuste une fiche après coup.
Depuis **#1037**, un agent défini par sa fiche **travaille avec des outils**, par le
même chemin que les rôles du code : l'exécuteur ne cherche plus son runtime dans une
table de cinq noms, il le **dérive de la fiche** de l'agent routé
(`maestro.agents.fiche_outillee`) — modèle, effort et playbook de la fiche, outils et
espace de travail d'un **cadre générique** quand le code n'en déclare pas de propre pour
ce rôle, autorisations (#110) et serveurs MCP (#104) déjà indexés par nom d'agent. Le
playbook d'une fiche reçoit en plus le **cadre d'exécution** (`{{cadre}}`), sans quoi
l'agent répondrait en texte avec des outils dans les mains.

**Le fournisseur et le modèle choisis pour un agent sont ceux qui l'exécutent** (#1758,
[docs/44](./44-decision-maestro-possede-ses-contrats.md)). Avant chaque tâche,
l'exécuteur résout ce qui la fera tourner
(`maestro.providers.factory.executant_de_l_agent`) :

- un agent qui ne choisit **rien** suit le run : le fournisseur du poste
  (`MAESTRO_PROVIDER` ou *Paramètres › Fournisseurs*) et son modèle (`MAESTRO_MODEL`,
  à défaut celui des exécutants) ;
- un **fournisseur choisi** est construit sur les réglages du poste, avec les mêmes
  accès que le fournisseur du run ;
- un **modèle choisi** est demandé tel quel, et `MAESTRO_MODEL` ne le recouvre jamais :
  ce réglage est un défaut, pas une bascule qui écrase les choix ;
- un fournisseur choisi **sans modèle** prend son propre défaut. Seul Claude en a un ;
  ailleurs il faut nommer le modèle.

Un choix qui ne peut pas servir **échoue la tâche avant l'exécution**, sans appel de
modèle, avec un motif qui dit quoi corriger : un modèle que le fournisseur ne sert pas
(`ModelProvider.supports`), un fournisseur inconnu, un fournisseur sans accès renseigné
sur le poste (`ModelProvider.configure`, par exemple un endpoint compatible OpenAI sans
adresse ni clé) ou dont la configuration est refusée. L'échec n'est pas relancé :
c'est un réglage à corriger, et le run le soumet à la personne. Un fournisseur
compatible OpenAI accepte tout nom de modèle, puisque son endpoint fait foi : un nom
qu'il ne connaît pas est refusé par l'endpoint lui-même, pendant la tâche.

Un fournisseur qui ne sait pas conduire un agent outillé garde, pour l'instant, le
repli sur un livrable texte (#1759 dira ce repli avant l'exécution), et un agent ne
travaille avec des outils que sur un fournisseur qui en sert (#1307).

### 4.1 Régler un agent du code sans le dupliquer (#259)

Créer un agent n'est pas la seule façon d'en changer un. Un agent **du code**
(`maestro/agents/catalog.py`) accepte une **surcharge** de ses trois réglages de
modèle — `fournisseur`, `modele`, `effort` — persistée à côté de lui
(`core/surcharges/<nom>.json`, racine remplaçable par `MAESTRO_SURCHARGES_DIR`)
et posée par `PUT /api/catalogue/{nom}/reglages` depuis l'onglet **Profil** de sa
fiche. Le catalogue en compte donc **trois** états et non deux : « du code »,
« du code, **surchargé** », « personnalisé ».

Ce que la surcharge **ne touche pas** est le sujet : rôle, compétences et
playbook restent définis par le code et continuent d'en suivre les évolutions.
Sans ce troisième état, changer le modèle d'un rôle du code imposait de le
**dupliquer** — recopier son playbook pour ne toucher qu'un réglage —, après quoi
les deux exemplaires divergent en silence et la copie ne bénéficie plus d'aucune
amélioration du rôle. Ce qui n'est pas surchargé est **hérité**, et l'API le dit
(`herite`, `reglages_du_code`) plutôt que de le laisser deviner.

⚠ Une surcharge **s'annule** (`DELETE /api/catalogue/{nom}/reglages` : l'agent
redevient celui du code, il reste au catalogue) ; un agent personnalisé **se
supprime** (il disparaît). Les deux gestes ne se confondent pas, et l'API refuse
chacun sur l'objet de l'autre. Un agent personnalisé ne se surcharge pas non
plus : sa définition *est* son réglage, et s'édite par `PUT /api/catalogue/{nom}`.

Le fournisseur et le modèle d'une surcharge sont des choix, honorés à l'exécution
comme ceux d'un agent personnalisé (#1758) : `MAESTRO_MODEL` (#69) ne vaut que pour
un modèle non surchargé, et ne touche pas à l'effort. Aucun des trois réglages n'est
confronté à ce que le fournisseur admet au moment de l'écriture : une gamme qui bouge
ne doit pas rendre invalide une surcharge écrite hier. Le tri se fait à l'exécution,
qui ignore un effort non admis (`ModelProvider.effort_admis`) et refuse, avec un
motif, un fournisseur ou un modèle qui ne peut pas servir (§4).

### 4.2 Un playbook s'écrit à un seul endroit (#259)

Le **playbook** d'un agent — du code comme personnalisé — s'édite et se versionne
sur l'**onglet Playbook** de sa fiche (`/api/playbooks/{agent}`, #76/#77), et
nulle part ailleurs. L'onglet Profil ne le porte plus qu'**à la création**, où
l'agent n'a pas encore d'onglet où aller ; ensuite il y **renvoie**.

C'est ce qui a rendu `/api/playbooks` symétrique : il ne connaissait que les cinq
rôles du code et refusait un agent personnalisé, dont le playbook n'avait donc
que le champ du Profil pour s'écrire — sans version ni historique. Pour un agent
personnalisé, le `playbook` de sa **définition** (#72) joue désormais le rôle que
le document Markdown livré joue pour un rôle du code : l'**origine**, celle qui
vaut tant que rien n'a été publié (`source: "defaut"`), que la première version
publiée recouvre (`source: "stockage"`). Le moteur, lui, n'a jamais fait la
différence — `LocalExecutor` lit la version courante quel que soit l'agent et
retombe sur son prompt sinon : ce lot a rattrapé l'API sur lui, il n'a rien
changé à l'exécution.

---

## 5. Coordination et communication entre agents

Les agents ne se contentent pas de travailler en parallèle : ils **communiquent**. Trois canaux complémentaires (détaillés dans [l'architecture §4](./01-architecture-technique.md)) :

- **Tableau noir partagé (canal principal) :** la liste de tâches et l'espace de travail (fichiers, dépôt Git) constituent un état partagé que tous les agents lisent et écrivent ; les tâches dépendantes se débloquent automatiquement (EF-31).
- **Messagerie directe (point à point) :** via une boîte aux lettres + un bus pub/sub, un agent envoie un message ciblé à un autre — sans passer par l'orchestrateur (EF-32).
- **Protocole A2A :** les échanges sont structurés selon un standard inter-agents (Agent Card, Task, Message), complémentaire de MCP (EF-33). **MCP relie les agents aux outils ; A2A relie les agents entre eux.**

Modes de coordination concrets :

- **Délégation descendante :** le Chef de projet crée les tâches et fixe les dépendances.
- **Handoff latéral :** un agent passe le relais à un autre (ex. le Développeur demande une migration à l'agent BDD), puis continue ou attend la réponse — EF-07/EF-32.
- **Requête–réponse :** un agent interroge un pair (ex. Dev → Designer pour une spec d'écran).
- **Notification / diffusion :** un agent publie un événement (« schéma prêt ») que les abonnés consomment.
- **Remontée :** chaque résultat revient à l'orchestrateur, qui synthétise et arbitre les conflits.

Garde-fous : chaque message est **tracé** (EF-34), des **plafonds de tours** évitent les boucles infinies, et l'on privilégie l'**état partagé** + des messages **ciblés** pour maîtriser les coûts. L'**isolation** des contextes (EF-14) reste assurée : communiquer ne signifie pas partager tout son contexte.

---

## 6. Serveurs MCP par agent

Le **Model Context Protocol** relie les agents aux outils externes (Slack, gestion de tickets, Figma, cloud…) sans connecteur ad hoc — complémentaire d'A2A (§5). Depuis le ticket #104 (parent #101), chaque agent peut **déclarer des serveurs MCP**, montés par le moteur sur ses exécutions. Le parent #129 a fait évoluer le **modèle de configuration** : le fichier par agent reste la forme héritée (§6.1), mais la source recommandée est désormais un **pool projet + activation par agent**, configurable **depuis la Control Tower** et alimenté par une **bibliothèque curée** (§6.4).

### 6.1 Déclaration héritée (un fichier par agent, versionnée)

Un fichier JSON par agent — `core/mcp/<agent>.json` (racine remplaçable par `MAESTRO_MCP_DIR`), **versionné avec le dépôt Git** et **validé à la lecture** (une déclaration invalide est refusée avec sa cause exacte, jamais montée à moitié) :

```json
{
  "serveurs": [
    {
      "nom": "gitlab",
      "type": "stdio",
      "commande": "npx",
      "args": ["-y", "@zereight/mcp-gitlab@3.2.1"],
      "env": { "GITLAB_PERSONAL_ACCESS_TOKEN": "${GITLAB_TOKEN}" }
    },
    {
      "nom": "slack",
      "type": "http",
      "url": "https://mcp.example.com/slack",
      "headers": { "Authorization": "Bearer ${SLACK_MCP_TOKEN}" }
    }
  ]
}
```

Deux formes, verrouillées sur leur `type` : une **commande locale** (`stdio` : `commande` + `args` + `env`) ou un **endpoint distant** (`sse`/`http` : `url` + `headers`). Le `nom` (slug `[a-z0-9_-]`) préfixe les outils exposés à l'agent (`mcp__<nom>__<outil>`). Un serveur peut se déclarer **`"optionnel": true`** (#125) : si l'une de ses références `${VAR}` ne se résout pas au montage, il est **omis** (la tâche s'exécute sans lui) au lieu de la faire échouer — le canal des capacités qui ne s'activent que lorsqu'un humain a fourni le secret (ex. le serveur officiel Figma du designer, [docs/20 §6](./20-pilote-mcp-figma.md)).

**Secrets — jamais en clair** (anticipe le chantier sécurité #102) : les valeurs d'`env`/`headers` portent des références `${VARIABLE}` résolues depuis l'environnement **au moment du montage** — la valeur effective n'existe qu'en mémoire, jamais dans le fichier versionné. L'API/UI masque d'ailleurs toute valeur littérale (seules les références `${VAR}` restent lisibles).

### 6.2 Montage à l'exécution

Le moteur relit la déclaration **à chaud à chaque tâche** (comme les playbooks, #78) et confie la liste à la **couche SDK** (`ModelProvider.run_agent(mcp_serveurs=…)`) : aucune logique d'agent n'appelle un fournisseur en direct, la traduction vers le format natif (Agent SDK pour Claude) vit dans la couche fournisseur. La session est **verrouillée sur les serveurs déclarés** : aucune configuration MCP ambiante (utilisateur, projet, plugin) n'est jamais chargée — permissions scopées (docs/02 §7). Elle est aussi **retenue jusqu'à la connexion des serveurs** (statut sondé, délai borné à 60 s) : le CLI enregistre les outils MCP après son ouverture de session, et sans ce sas le premier tour du modèle partirait sans eux — l'agent conclurait amputé de ses capacités (constat du pilote #105, corrigé dans la couche fournisseur).

Les serveurs n'équipent que les **exécutions outillées** : le chemin texte (`generate`) n'expose aucun outil, MCP compris. Depuis #1037 ce chemin n'est plus qu'un **repli** — fournisseur texte-seul, ou table de runtimes injectée où l'agent ne figure pas : tout agent du catalogue a désormais un runtime outillé, dérivé de sa fiche. Depuis #1759, le repli d'un fournisseur texte-seul **n'arrive que sur accord** : avant la tâche, le run demande à la personne, par le canal de validation, si un livrable texte seul lui convient, et propose de confier l'agent à un fournisseur outillé. Sans accord (refus, ou personne à qui demander), la tâche s'arrête avant tout appel de modèle ; avec, le repli est nommé au journal (statut `text_fallback`). Depuis #1764, la vérification d'un tel livrable **sait** que le texte est le livrable accordé : elle n'attend aucun fichier et juge le fond sur le texte. Un texte qui tient rend un verdict à part, « rendu en texte, à reporter dans le projet » (statut `verification_text_to_report`), jamais « tenu » ni un échec, puisque rien n'est écrit dans le projet ; la recette du run lit ces textes de même (statut `recette_text_to_report`). Un texte qui ne tient pas reste « non tenu » et revient à l'agent. Le chemin texte **par conception** (aucun accord demandé) ne change pas.

### 6.3 Serveur indisponible — comportement garanti

Une tâche dont un serveur MCP déclaré ne peut pas être monté **échoue proprement, avant le travail de l'agent** — plutôt que de le laisser produire un livrable amputé de ses capacités :

- **déclaration invalide** (JSON illisible, type inconnu, forme ambiguë…) : refusée à la lecture, échec de tâche avec la cause exacte ;
- **référence `${VAR}` sans variable d'environnement** : serveur « non montable », échec avant tout appel modèle — sauf serveur déclaré **optionnel** (#125), alors simplement omis du montage ;
- **serveur injoignable** (démarrage/connexion en échec, authentification requise, ou jamais connecté avant l'échéance du sas de connexion) : échec avec le serveur et la cause nommés (`McpServerUnavailable`), avant tout appel modèle.

Dans les trois cas l'erreur est **tracée** comme tout échec de tâche (journal du run, fil temps réel de la Control Tower, Langfuse) et **jamais relancée** (ENF-06) : la cause est déterministe — corriger la déclaration, le secret ou le serveur, la tâche suivante repart à chaud.

**Disponible au POC** (#104, lot 1/4 du parent #101) : déclaration validée, montage sur les exécutions outillées, affichage lecture seule sur la fiche agent (page `/catalogue`). **Pilotes livrés** : Slack (#105) — l'agent `devops` poste les notifications de supervision d'un run via `maestro-run --notifier devops` ([docs/15](./15-pilote-mcp-slack.md)) ; gestion de tickets GitLab (#106) — l'agent `qa` lit et crée des tickets du backlog ([docs/16](./16-pilote-mcp-tickets-gitlab.md)) ; Figma (#115, basculé sur le serveur MCP **officiel** par #128 — token OAuth fourni par l'humain) — l'agent `designer` crée et lit des éléments d'un fichier Figma ([docs/20](./20-pilote-mcp-figma.md)). Tests du socle et des pilotes : #103, [tests/test_mcp.py](../tests/test_mcp.py).

### 6.4 Pool projet, bibliothèque et configuration depuis la Control Tower

Un fichier par agent (§6.1) répond à *« quels serveurs cet agent monte-t-il ? »* mais duplique la config quand deux agents partagent une intégration (le même Figma déclaré deux fois, secret compris), reste inaccessible à un non-technicien et n'offre **aucune découverte** des intégrations disponibles. Le parent #129 lève ces trois limites — configurer les MCP **depuis la Control Tower, pour tout fournisseur de modèle** — en gardant le contrat de montage (§6.2/§6.3) inchangé.

**Pool projet + activation par agent** (#130). Une intégration (`IntegrationMcp` : un `id` stable + une déclaration `ServeurMcp`) est déclarée **une seule fois** dans le *pool projet* (`pool.json`), puis **activée** pour un ou plusieurs agents (`activations.json`, `{"<agent>": ["id", …]}`). Le secret n'est saisi qu'une fois ; deux agents partagent la même intégration sans dupliquer ni la déclaration ni le token. `McpStore.lire(agent)` ne lit plus un fichier isolé mais **compose** deux sources : la déclaration héritée de l'agent (§6.1), **puis** les intégrations du pool activées pour lui.

- **Rétro-compatibilité stricte** : sans activation, `lire(agent)` renvoie exactement la déclaration héritée — le pool n'est même pas lu, les runs qui s'appuient sur `core/mcp/<agent>.json` ne changent pas. En cas de collision de `serveur.nom` entre l'héritée et une intégration activée, **l'héritée l'emporte** (la source qu'un run utilise déjà reste autoritaire).
- **Migration outillée, jamais imposée** : `composer_migration`/`migrer` dérivent le pool + les activations des fichiers hérités (serveurs identiques mutualisés en une intégration partagée), à persister quand on le décide ; le retrait des fichiers hérités est explicite. Les deux formes cohabitent tant qu'il n'a pas lieu.
- **Validation à la lecture** (comme le socle) : une activation qui pointe une intégration absente du pool est refusée à la lecture avec sa cause — jamais un montage à moitié.

**Bibliothèque (#131, élargie #271, fédérée #673).** Un *registre* de **templates** de serveurs MCP recherchable par nom/tag/éditeur (`maestro.agents.mcp_registry`) répond à *« quelles intégrations existe-t-il, et comment les configurer ? »*. Chaque entrée porte transport, gabarit d'exécution `${VAR}` (jamais de secret), **mode d'auth** ([docs/21](./21-configuration-mcp.md)), variables à fournir et lien de procédure côté outil. **Garde-fou supply-chain** ([docs/19 §2.3](./19-securite-modele-de-menace.md)) : *découverte ≠ installation* — seule une entrée de l'**allowlist** est instanciable (`RegistreMcp.instancier`, l'unique voie template → liaison), jamais un `npx -y <pkg arbitraire>`. Exposé par `GET /api/mcp/registre` (liste + `?q=` + `?source=`) et `GET /api/mcp/registre/{id}`.

⚠ **La bibliothèque a trois sources depuis le parent #673, et elle est strictement plus large que l'allowlist** ([docs/21 §3.5](./21-configuration-mcp.md)) : les entrées **curées** (`SEED`, en code, relues en revue), les entrées **admises** (venues du registre MCP officiel, qu'un geste humain tracé a fait entrer dans l'allowlist en figeant leur version) et les entrées **découvertes** — lues dans un miroir local du registre officiel, visibles et cherchables, **jamais montables**. Le garde-fou n'est pas levé : il devient exact, l'allowlist ne portant plus que le rôle d'autoriser. Deux champs d'une entrée le disent, et ils ne disent pas la même chose : `curee` répond à « montable ? », `source` à « d'où ça vient ? » — une entrée admise est `curee: true` **et** `source: "admise"`. La porte est `POST /api/mcp/admissions` ; la révocation retire de l'allowlist **sans rien démonter**.

**Secrets chiffrés côté serveur** (#132, parent #102). Le secret d'une intégration n'est **jamais** dans la déclaration versionnée (`${VAR}`, §6.1) : il vit dans le **coffre de l'agent** (`maestro.agents.secrets.SecretStore`), **chiffré au repos** (Fernet, clé `MAESTRO_SECRETS_KEY` ou clé locale). La résolution des `${VAR}` au montage (`resolus`) se fait dans **ce coffre seulement** — un agent ne voit que ses propres secrets. Trois **modes d'auth** ([docs/21 §3.2](./21-configuration-mcp.md)) : token statique chiffré, valeur d'appairage éphémère non secrète, token OAuth importé **expirable** (échu → serveur refusé au montage s'il est requis, omis s'il est `optionnel` #125 ; renouvellement humain).

**Écriture depuis la Control Tower** (#133). La Control Tower devient la **source en écriture** de cette configuration, en remplacement de l'édition manuelle du fichier : le store (`ecrire_pool`/`ecrire_activations`, écritures atomiques et versionnées) et le coffre (`enregistrer`/`renouveler`/`supprimer`) portent le contrat backend ; la page Paramètres (#121) porte l'UI — bibliothèque, configuration d'une intégration et activation par agent. La fiche agent du catalogue reste la vue **lecture seule** de la composition (`mcp_serveurs`, valeurs masquées), désormais nourrie par `lire(agent)` (pool ∩ activation compris).

Tests (sans réseau) : composition et rétro-compat [tests/test_mcp_pool.py](../tests/test_mcp_pool.py) (#130), registre + recherche + garde-fou [tests/test_mcp_registry.py](../tests/test_mcp_registry.py) (#131), secrets chiffrés + 3 parcours [tests/test_secrets_chiffrement.py](../tests/test_secrets_chiffrement.py) (#132), **parcours de bout en bout** (bibliothèque → pool → activation → coffre chiffré → composition → montage) [tests/test_mcp_config.py](../tests/test_mcp_config.py) et composition vue par l'API [tests/test_controltower.py](../tests/test_controltower.py) (#134). Côté fédération (#680, lot 6 du parent #673) : le client d'amont et son miroir [tests/test_mcp_amont.py](../tests/test_mcp_amont.py), la traduction d'un `server.json` [tests/test_mcp_traduction.py](../tests/test_mcp_traduction.py) — dont un **corpus capturé** et versionné ([tests/fixtures/mcp_amont/](../tests/fixtures/mcp_amont/)) —, et les trois sources avec la porte d'admission [tests/test_mcp_federation.py](../tests/test_mcp_federation.py), dont le garde-fou éprouvé **aux deux bouts** (`instancier` et `POST /api/mcp/pool`). Aucun ne parle au registre officiel en direct : il est en préversion et n'offre aucune garantie de disponibilité.
