<!-- documentation: produit -->
# Interface — Control Tower — Maestro

**Version :** 0.1
La **Control Tower** est l'unique poste de pilotage : superviser, configurer, interagir, assigner, contrôler la capacité. Interface multilingue (français par défaut), pensée pour un profil non technique.

---

## 1. Cartographie des écrans

**Une entrée de menu par intention** (navigation v2, #189). Trois entrées de la
v1 — Agents, Playbooks, Chat — regardaient **le même objet** par trois chemins :
on y choisissait un agent, puis on en consultait une facette. Elles ont fusionné
en **une** fiche agent à onglets, et un agent se consulte d'un seul endroit.

Deux entrées se sont ajoutées depuis — **Projets** (#225) et **Journal** (#249),
où le fil d'activité s'est installé en plein format —, puis **Projets en est
ressortie** (#280, §2.0.1). Le menu est déclaré une seule fois
(`apps/web/lib/navigation.ts`) et fait aujourd'hui **neuf entrées** : les deux
écrans de la Phase 8, « Composer un objectif » (#319) et « Valider le brief »
(#322), s'y étaient ajoutés puis **en sont repartis** (#484, ci-dessous), tandis
que **« Runs »** (#474, §2.4.1) et **« Intégrations »** (#270, §2.10) y sont
entrées. Le Kanban des tâches n'en est pas une (il est l'objet de la **vue d'un
run**, servie sous « Runs » depuis #476 — §2.4.2) et l'écran Projets non plus
(il est servi, mais atteint depuis le sélecteur du shell).

> ⚠ **Ce menu est rouvert le 2026-10-02** par [docs/46 §2.2](./46-decision-un-projet-se-concoit-en-phases.md),
> à la demande de la personne : *« pas trop technique, pas trop chargé ; que l'utilisateur sache se
> retrouver et sans effort »*.
> - #1410 réduit le menu et la barre supérieure aux intentions de la personne, avec la piste validée
>   *Accueil · Conception · Avancement · Équipe · Réglages*. Ce qui en sort reste à un geste.
> - #1411 fait du tableau de bord l'**accueil** d'un projet.
> - #1412 passe le détail technique en second niveau.
>
> Ce paragraphe et les suivants décrivent l'état présent, jusqu'à ce que ces lots le réécrivent.

> ⚠ **Ce menu a changé deux fois, et les deux ont été décidées le 2026-08-24**
> (revue #470, [docs/29](./29-decision-run-objet-de-premier-plan.md)). Une entrée
> **« Runs »** s'ajoute — **c'est fait** (#474, §2.4.1) : un run n'était l'objet
> d'aucun écran, il a désormais le sien, et **sa vue** depuis #475 (§2.4.2), servie
> sous cette entrée à `/runs/<run_id>` sans en réclamer une nouvelle. La seconde
> moitié de l'arbitrage ① est **livrée elle aussi** : le Kanban a **cessé d'être** le
> tableau de bord (#476 — ce qui renverse #248), qui montre désormais l'état des runs
> (§2.1.2).
>
> **Arbitrage ② — livré le 2026-08-28** (#484, lot 3 de #481) : les deux entrées
> de la Phase 8 **sont parties**, et « Chat » a pris leur place en tête de menu.
> C'est un **renversement**, pas un rangement, et il se lit comme tel : #319 et
> #322 avaient été mises au menu avec leurs raisons écrites — « une action qu'on
> ne trouve pas est une action qui n'existe pas » pour composer, « un run
> suspendu sur son brief ne crée aucune tâche, donc rien d'autre ne le montre »
> pour valider. **Les deux arguments tiennent toujours** ; ce qui a changé est
> leur conclusion, parce que le fil sait désormais faire ce qu'elles faisaient :
> #482 lui a donné les pièces jointes et les sources (§6.12), #483 le cadrage et
> sa décision (§2.7.5). Deux portes vers un même geste, c'est la question
> « laquelle ? » posée à chaque lancement.
>
> **Rien n'est supprimé de ce que ces écrans savaient faire** — c'est un
> déménagement, D5 tient (#218), le point de contrôle reste. Les chemins
> `/composer` et `/brief` **restent servis et redirigés** (§1.1), et les pages
> elles-mêmes restent en place sous `app/`, simplement plus atteintes par leur
> URL. Ce que le lot a coûté en plus du retrait est **le corollaire** : cinq
> surfaces acheminaient vers ces deux écrans en résolvant leur destination par le
> **menu** (règle de #191) — le poste vide, la liste de runs vide, la file de
> briefs vide, la cloche et la table `ATTENTES` de la carte de run. Un libellé
> retiré rend `undefined`, donc `null`, donc un bloc qui disparaît **sans un
> mot** : retirer une entrée de menu n'est jamais un geste local, et les cinq ont
> bougé dans le même commit.

```mermaid
flowchart LR
    Selecteur[Sélecteur de projet · shell] -. gérer .-> Projets[Projets]
    Home[Tableau de bord] --> Runs[Runs]
    Home --> Agents[Agents]
    Home --> Integrations[Intégrations MCP]
    Home --> Chat[Chat global]
    Home --> Costs[Coûts & analytics]
    Home --> Approve[Validations]
    Home --> Journal[Journal]
    Home --> Settings[Paramètres]
    Runs --> RunDetail[Vue d'un run]
    RunDetail --> Tasks[Kanban des tâches]
    Runs -. suspendu .-> Chat
    Runs -. suspendu .-> Approve
    Agents --> AgentDetail[Fiche agent]
    AgentDetail --> Profil[Onglet Profil]
    AgentDetail --> Playbook[Onglet Playbook]
    AgentDetail --> Mcp[Onglet MCP & permissions]
    Integrations -. qui l'utilise .-> Mcp
    AgentDetail --> AgentChat[Onglet Chat]
    AgentDetail --> AgentLogs[Onglet Logs]
    AgentLogs -. les mêmes lignes .-> Journal
    Tasks --> TaskDetail[Détail d'une tâche]
    TaskDetail --> Approve
```

La sidebar, le titre de page et les renvois du tableau de bord lisent tous cette
même déclaration. Les onglets d'un agent le sont de même
(`apps/web/lib/agents.ts`). Une page **servie hors menu** y figure aussi
(`HORS_MENU`) : elle n'a pas d'entrée de navigation mais garde son titre de
barre supérieure, sans quoi un chemin qui marche donnerait un écran anonyme.

### 1.1 Les chemins de la v1 restent servis

Les anciennes URL sont écrites dans la doc, dans des tickets, dans des signets :
elles sont **redirigées vers l'onglet qu'elles visaient**
(`apps/web/next.config.ts`), jamais supprimées.

| Chemin v1 | Redirigé vers | Remarque |
| --- | --- | --- |
| `/catalogue` | `/agents` | la liste des agents |
| `/catalogue/<agent>` | `/agents/<agent>/profil` | |
| `/playbooks` | `/agents?onglet=playbook` | pas d'agent dans l'URL : l'intention est passée à la liste, dont les cartes visent alors cet onglet |
| `/playbooks/<agent>` | `/agents/<agent>/playbook` | |
| `/chat/<agent>` | `/agents/<agent>/chat` | |

`/chat` **nu n'est pas redirigé** : il reste au menu pour le chat **global**, non
lié à un agent — c'est une intention distincte, et il la sert pour de bon depuis
#269 (§2.9), sur le canal `orchestrateur` du lot 1 (#268, §6.5).
Les redirections sont temporaires (307) et non permanentes (308) : un 308 est mis
en cache par le navigateur pour de bon, et ces chemins ne pourraient plus être
corrigés côté serveur.

**Et les deux écrans de la Phase 8 les ont rejoints le 2026-08-28** (#484), pour
la même raison et sous la même règle :

| Chemin | Redirigé vers | Remarque |
| --- | --- | --- |
| `/composer` | `/chat` | le geste de #319 se fait dans le fil depuis #482 (§6.12) |
| `/brief` | `/chat` | le point de contrôle de #322 s'y joue depuis #483 (§2.7.5) |

Le 307 compte **plus encore** ici : le fil venait d'être ouvert quand ces deux
chemins y ont été renvoyés, et un 308 mis en cache par les postes figerait sa
destination avant qu'elle soit stabilisée. La garantie de durée vit dans
`next.config.ts`, jamais dans un cache de navigateur — et elle reste la bonne
réponse maintenant que le chantier #481 est **soldé** (#485), le fil ayant
vocation à continuer de bouger.

⚠ Les dossiers `app/composer/` et `app/brief/` **restent en place**, et ce n'est
pas un oubli : une redirection de `next.config` est évaluée **avant** le routage
par fichiers, donc elle l'emporte et personne n'atteint plus ces pages par leur
URL. Leurs **composants**, eux, sont toujours montés — `components/brief/` par le
fil du cadrage (#483), `components/composer/` par ses suites. Supprimer les
coquilles est une décision à part, qui ne relève ni du menu ni des chemins.

### 1.2 Le shell a **trois zones**, et la frontière shell / écran est comptée

Le chantier « L'atelier » (#921, [docs/35](./35-decision-poste-de-bureau-et-disposition.md))
a changé le cadre dans lequel tous les écrans ci-dessus sont servis. Le shell
n'a plus deux zones mais **trois** :

| Zone | Ce qu'elle porte | Composant |
| --- | --- | --- |
| **Gauche** | la navigation — le menu de §1, repliable | `BarreLaterale` |
| **Centre** | **le travail** : l'écran, et rien d'autre | `<main id="contenu-principal">` |
| **Droite** | **la conversation**, repliable, disponible depuis n'importe quel écran | `ColonneConversation` (#925, #926) |

La demande qui la fonde est celle du retex du 2026-09-11 : on parle à Maestro sur
un écran (`/chat`) et on regarde ce qu'il fait sur un autre (`/runs/<id>`), par
gestes alternés — et l'interface imposait de choisir lequel on regarde. Trois
propriétés de la colonne de droite valent d'être redites ici, parce que les
défaire est facile et coûteux :

- **ce n'est pas une modale.** Ni voile, ni `aria-modal`, ni piège de focus : on
  parle **pendant** qu'on agit. « Durcir » cela plus tard retirerait au fil la
  seule propriété qui le rend utile à droite ;
- **c'est la MÊME conversation que `/chat`**, servie par le même appel. Il n'y a
  rien à synchroniser parce qu'il n'y a qu'un fil — et la colonne se **replie**
  sur `/chat`, où il occupe déjà le centre (`useChat` ouvre une WebSocket par
  instance) ;
- **changer d'écran ne perd pas ce qu'on écrivait.** Le brouillon vit hors du
  composant (`apps/web/lib/brouillons.ts`), donc il suit — commencé dans la
  colonne, il est là en grand sur `/chat`, et réciproquement.

#### La frontière shell / écran — comptée, jamais convenue

La **règle des trois places** ([docs/30 §4](./30-cible-visuelle-control-tower.md))
borne ce qu'un **écran** occupe : bandeau ≤ 4 chiffres, corps ≤ 3 blocs, **une**
colonne de propriétés. Une zone du **shell** n'est pas un bloc de plus dans
l'écran — mais c'est précisément ce qui ferait d'elle une **sortie de secours** :
un écran plein pourrait y ranger son quatrième bloc, qui ne serait alors compté
nulle part.

Cette frontière est portée par le code depuis #929, et non par une convention
(docs/35 §3.4) :
[`apps/web/tests/frontiere-shell-ecran.test.tsx`](../apps/web/tests/frontiere-shell-ecran.test.tsx)
compare, écran par écran, ce qui est rendu **hors** de `#contenu-principal` à ce
que le shell rend **seul** sur le même chemin et dans le même état. L'écart doit
être vide, colonne ouverte comme fermée. Et les deux plafonds y sont confrontés
au **texte** de docs/30 §4.1 : les relever demande de réécrire la règle, là où
elle se discute — jamais de monter une constante dans un fichier de test.

#### La fenêtre : une coque, pas un second produit

Maestro s'ouvre aussi comme une **application de bureau**
(`bash scripts/controltower/desktop.sh`, docs/35 §2) : une fenêtre Electron qui
démarre la stack locale, l'affiche, et l'arrête en se fermant. Elle est une
**enveloppe** — le mode web reste de premier ordre (D3), et **ENF-12** tient :
aucun embranchement de code applicatif dans `apps/web/**`. Ce que la fenêtre sait
faire de plus — ouvrir un dossier dans l'explorateur, ouvrir le dialogue de
dossier de l'OS, lire le chemin d'un dossier déposé — passe par un pont de trois
verbes, et le front teste une **capacité** (`apps/web/lib/poste.ts`), jamais sa
plateforme : dans un onglet la fonction n'est pas là, et l'autre chemin reste.

**Ce que ce chantier ne fait pas**, écrit ici pour que personne n'ait à le
deviner : aucune identité visuelle nouvelle, aucun écran nouveau, et pas
d'**installeur**, de mises à jour ni de premier lancement — #641, #644 et #642
restent en Phase 9. La coque livrée est une coque de **développement**, qui sert
la stack locale du dépôt.

Couverture : [`apps/web/tests/shell.test.tsx`](../apps/web/tests/shell.test.tsx)
(les zones branchées), `frontiere-shell-ecran.test.tsx` (la frontière),
[`apps/web/tests/fil-continu.test.tsx`](../apps/web/tests/fil-continu.test.tsx)
(une seule conversation, et le brouillon qui suit),
[`tests/test_coque_bureau.py`](../tests/test_coque_bureau.py) (sûreté de la
fenêtre, cycle de vie des processus, ENF-12).

---

## 2. Les écrans en détail

### 2.0 Le projet actif est le cadre de tous les écrans (#281) — **livré**

On entre dans la Control Tower **par** un projet (#279) et tout ce qu'on y voit se rapporte à ce
projet-là. Ce n'est pas une option d'affichage : la portée de §6.0 est passée à **chaque** lecture,
et l'API refuse celle qui n'en porte pas. Côté front, la portée n'a donc **aucun défaut** — un
`?projet=tous` implicite rendrait la vue transverse à qui aurait simplement oublié de cadrer sa
lecture, c'est-à-dire exactement la fuite que ce lot ferme.

**Ce qui est filtré par le projet actif** — tâches et Kanban, indicateurs de tête, validations
(file et historique), coûts (agrégats de période *et* grands livres), journal d'activité, centre de
notifications, et le **flux temps réel** qui les alimente tous.

**Ce qui reste global, et pourquoi** :

| ce qui reste global | pourquoi | ce qui est cadré malgré tout |
| --- | --- | --- |
| le **chat** et l'assistant | ils parlent de l'**outil**, pas du projet ; et un `chat.message` ne porte pas de `projet_id`, donc une socket cadrée ne le recevrait **jamais** (§6.0) — le fil se figerait sans rien dire | — |
| les **paramètres** du poste (apparence, notifications) | réglages de l'installation, pas d'un projet | la dépense cumulée qui y figure, elle, est celle du projet |
| la **bibliothèque** MCP (allowlist curée, entrées admises, miroir d'amont) | c'est un **catalogue de ce qui est admissible**, pas une configuration d'agent : une admission est un geste humain tracé qui vaut pour l'installation (#678) | le **pool** d'intégrations, lui, a quitté ce tableau — voir ci-dessous |

**Le parc, le catalogue et les playbooks ont quitté ce tableau** (#1038, [docs/37 §2.1](./37-decision-equipe-sur-mesure.md)) — ils y figuraient
avec cette raison : « les partager entre projets est l'intérêt d'en avoir ». La demande du
2026-09-19 pose le contraire, et **un agent appartient désormais à un projet** : sa définition, son
playbook, ses autorisations, ses serveurs MCP et sa capacité y sont rangés. Un agent partagé entre
un projet Python et un projet mobile porterait les skills et les autorisations de l'un chez l'autre.

| ce qui est désormais cadré | où c'est rangé | ce qui reste au niveau du poste |
| --- | --- | --- |
| `GET /api/agents` — le parc | la vue rend l'**équipe du projet actif** (`?projet=<id>`), **dérivée de son catalogue et de ses capacités** (#1101) et non filtrée sur la projection, qui repart vide à chaque redémarrage. ⚠ Elle rend les **exécutants**, jamais l'orchestration (#1028, §2.5.0) : elle dépense et on lui parle, mais elle n'exécute rien | les **compteurs** d'un agent (occupé, coût cumulé) restent ceux que la projection a vus : le cadre porte sur l'appartenance, pas sur l'activité — « qu'a-t-il fait **ici** ? » se lit sur les tâches |
| le **catalogue** d'agents et les **playbooks** | `core/agents/_projets/<id>/`, `core/playbooks/_projets/<id>/` | la racine de chaque dépôt est le niveau des **gabarits de rôle** : ce que l'analyse d'équipe consulte (#1039) et que plus rien n'instancie d'office (#1042 — le catalogue effectif d'un projet est celui de son équipe, vide tant qu'elle n'existe pas) |
| les **autorisations** et la **capacité** (instances) | `core/permissions/_projets/<id>/`, `core/capacite/_projets/<id>/` | idem — et ce que le projet ne règle pas, il l'**hérite** du gabarit : sans ce repli, ranger les autorisations par projet ferait d'un projet neuf un projet « tout permis » |
| le **pool** d'intégrations MCP et les **activations** par agent | `core/mcp/_projets/<id>/` | le mot « pool **projet** » (#130) devient exact : c'était jusqu'ici un stockage unique (`core/mcp/pool.json`) |

**Le travail se répartit sur cette équipe-là** (#1041). #1038 rendait les agents d'un projet
**candidats** ; le routage les choisit désormais pour de bon, et par **une seule règle**
(`catalogue_du_projet`) que ses deux lecteurs partagent : l'exécuteur, qui route tâche par tâche, et
la boucle, qui fait découper l'objectif — un plan proposé sur une équipe et exécuté sur une autre
enverrait toutes ses tâches en repli « à assigner » sans que rien ne le dise. Le catalogue du
routeur est **remplacé pour l'appel** et jamais retrié : c'est l'ordre reçu qui départage les ex
æquo. Et un projet qui n'a encore recruté personne **ne retombe pas** sur les gabarits (#1042) :
`None` dit « je n'ai pas d'équipe à te donner » (tâche hors projet, dépôts non câblés, dépôt
illisible — un incident de stockage ne doit pas faire partir toutes les tâches en repli), `()` dit
« ce projet n'a personne », et la tâche attend alors quelqu'un.

Et **ce que personne ne couvre est nommé**. Une tâche qu'aucun rôle de l'équipe ne sait prendre
reste « à assigner », mais l'écran ne s'en tient pas là : le manque part au fil comme un blocage
(`tache.blocage`, statut `role_manquant`, §6.13) avec le **poste** qui y répondrait — le gabarit qui
couvre le plus des compétences non couvertes, ou les compétences telles quelles si aucun ne les
couvre. *Un rôle fabriqué se lirait comme un rôle existant.* ⚠ **Un agent ne recrute pas pendant un
run** ([docs/37 §3.5](./37-decision-equipe-sur-mesure.md)) : le signal le dit en toutes lettres,
sans quoi le lecteur d'un run en cours croirait que Maestro va s'en charger et la tâche resterait là
sans que personne bouge.

**Reprise sans perte.** Un poste installé avant ce lot voit ses agents et réglages globaux rattachés
au projet qui les utilise, au démarrage de l'API : idempotente, elle ne supprime jamais rien et dit
ce qu'elle a fait. Avec **un seul** projet déclaré, c'est par construction celui qui les utilise ;
sans projet ou avec plusieurs, elle ne devine pas et les laisse en gabarits, en nommant le geste qui
tranche. À la main : `python -m maestro.agents.reprise [--check] [--projet <id>]`
(`MAESTRO_REPRISE_AGENTS=0` pour s'en passer au démarrage).

**Le coût cumulé change de source** avec ce lot. Il se lisait sur `agents[].cout_usd` — un total de
**tous** les projets, puisque le parc est celui du poste. Il est désormais la somme des **grands
livres** (#57) des exécutions du projet, planification comprise : cadré par construction, et
identique dans les trois endroits qui l'affichent (barre supérieure, tuile « Dépense »,
Paramètres › Coûts) là où l'écart demandait jusqu'ici d'être expliqué.

**Changer de projet remet tout à zéro.** Le shell **remonte** son fournisseur d'état sur l'identité
du projet plutôt que de recharger les données : recharger suffirait pour l'état temps réel, pas pour
ce que les **pages** tiennent elles-mêmes — un filtre du Journal posé sur une tâche de l'ancien
projet, une période sélectionnée, un panneau déplié. C'est ce que le critère appelle un « compteur
figé », et c'est le seul de ses trois cas (cache, flux ouvert, compteur) qu'un rechargement ne
traite pas. Le repli de la sidebar, lui, reste **au-dessus** : c'est une préférence d'affichage.

**Un écran vide le dit, et nomme le projet.** Trois vides se ressemblent et ne se diagnostiquent pas
pareil : une **panne** (API injoignable — bannière, panneaux conservés, §2.1.1), l'**absence de
projet** (la porte d'entrée de #279, qui s'intercale avant que la Control Tower ne soit montée) et
**rien encore sur ce projet**. Le troisième se formule avec le nom du projet — « Rien encore sur
Dépensio » — sur le tableau de bord, le Kanban, le Journal, les Validations et les Coûts : un
« aucun événement » anonyme, sur une Control Tower qui n'en montre plus qu'un, se lit « rien ne
tourne nulle part ».

⚠ **Corollaire à connaître** : un run publié **sans projet** (`maestro-run --publier`, qui n'a pas
d'option de rattachement) ne relève d'aucun projet et n'apparaît donc sur l'écran d'aucun — seule la
vue `aucun` le montre (§6.0). `PosteVide` le dit explicitement, faute de quoi on chercherait une
panne là où il n'y a qu'un périmètre. Rattacher un run se fait par l'écran **« Composer un
objectif »** (§2.7.3, #319), qui pose le projet actif sans le demander — ou, pour un script, par
`POST /api/executions` et son champ `projet_id` (§6.1).

Implémentation : `apps/web/lib/etatGlobal.tsx` (le projet et sa portée diffusés au shell),
`useControlTower` / `useAnalyticsCouts` (les deux lectures cadrées), `components/Shell.tsx` (la clé
de remontage). Couverture : `apps/web/tests/projet-cadre.test.tsx`, et côté API
[`tests/test_appartenance_projet.py`](../tests/test_appartenance_projet.py) (#282).

#### 2.0.1 On entre par un projet, et on en change au shell (#279, #280, #1293) — **livré**

Le cadre du §2.0 a deux gestes : y **entrer**, et en **changer**. Ils forment la réponse au
reproche du bilan de la Phase 7 — « le projet devrait être choisi avant d'entrer », « surtout pas
un menu pour les projets ».

**La porte d'entrée** (#279) est une **garde de shell**, pas une redirection de page. La nuance
est tout le mécanisme : une page atteinte directement — lien, signet — passe par le choix du
projet **puis rend la page demandée**, sans que l'URL ait bougé entre-temps. Une redirection
l'aurait perdue, et aurait ajouté deux entrées à l'historique du navigateur pour un geste qui
n'est pas une navigation. Un projet devenu introuvable ramène à la porte **avec son motif** au lieu
d'échouer. Trois vides à ne pas confondre, ici encore : une API muette n'est pas une absence de
projet (on laisse réessayer, et le choix retenu reprend dès que l'API répond).

**Chaque démarrage arrive sur la porte** (#1293), décidé par
[docs/43 §2.1](./43-decision-un-projet-nait-dans-la-conversation.md) à la demande de la personne.
Il renverse l'atterrissage de #279, où le projet actif était *retenu d'une visite à l'autre, relu
au démarrage* et passait la porte sans s'arrêter. Ajouté à une colonne de conversation fermée une
fois pour toutes, ce réglage ramenait à chaque démarrage le tableau de bord d'avant l'atelier, sous
un titre qui disait encore « Control Tower ».
- **Démarrer, c'est ouvrir une session neuve** : la coque qu'on rouvre, ou un onglet neuf. Un repère
  de session (`sessionStorage`, `lib/projetActif.ts`) distingue le démarrage d'une navigation
  interne et d'un **rechargement**, qui garde sa session et retrouve sa page sans repasser par la
  porte. Il n'y a aucun embranchement propre à la coque (ENF-12) : les deux ont une session.
- **Le dernier projet se propose, il ne s'impose plus.** Il reste retenu d'une visite à l'autre
  (`localStorage`), mais seulement pour être proposé : **« Reprendre *nom* »** est en tête de la
  porte, en bouton plein, et reprend d'un geste. Sa racine en est la description, car deux clones
  d'un même dépôt portent le même nom (#280). À côté, en contour, **« Nouveau projet »** a une place
  fixe au lieu du bout de la liste. Viennent ensuite tous les projets, le dernier ouvert d'abord et
  marqué « Dernier ouvert ». Sans dernier projet, « Nouveau projet » prend le plein. Un dernier
  projet disparu ne se propose pas : son motif est en tête. La forme a été tranchée sur pièces, par
  la veille et la « Variante retenue » de #1293, d'après les écrans d'accueil de PyCharm, VS Code et
  Visual Studio.
- **La conversation est ouverte au démarrage.** Fermer la colonne vaut pour la session : ce choix
  vit dans le `sessionStorage` (`lib/preferences.ts`), et le démarrage suivant retrouve le défaut
  de #1107, ouverte au large. L'ancienne valeur du `localStorage` n'est plus lue, donc un `"0"`
  ancien ne ferme plus rien.
- **La fenêtre s'appelle « Maestro »**, dans la coque comme dans l'onglet (`app/layout.tsx`).

Ce qui ne bouge pas : la garde de shell, le motif d'un projet introuvable, et le changement de
projet au sélecteur pendant une session.

**Le sélecteur** (#280) tient dans la barre supérieure, contre le titre de page — on lit « ce
projet-ci, cette page-là ». Il affiche le projet actif **et sa racine** (deux clones d'un même
dépôt portent volontiers le même nom ; c'est le chemin qui dit sur lequel on travaille), et
basculer **ne navigue pas** : le choix est écrit, les écrans se relisent à l'endroit où l'on
était. Sans projet actif il ne rend **rien** — proposer de choisir ici serait une seconde porte
d'entrée à côté de celle ci-dessus, avec deux façons de rater la garde.

**Et l'entrée « Projets » a quitté la barre latérale.** C'est le fond du lot, pas un effet de
bord : une entrée de menu range le projet **parmi** les destinations alors qu'il est le cadre de
toutes. L'écran de #225 n'a pas déménagé pour autant — il reste servi à `/projets`, garde son
titre (`HORS_MENU`, §1) et s'atteint depuis le sélecteur (« Gérer les projets »). Rien à rediriger
dans `next.config.ts`, contrairement aux pages fusionnées du §1.1 : celle-ci n'a pas changé
d'adresse, elle a seulement quitté le menu.

Implémentation : `apps/web/lib/etatProjetActif.tsx` et `lib/projetActif.ts`,
`components/projets/ChoixProjet.tsx` et `SelecteurProjet.tsx`, `lib/navigation.ts` (`MENU` /
`HORS_MENU`). Couverture : `apps/web/tests/projet-actif.test.tsx`, `demarrage.test.tsx` (#1293)
et `selecteur-projet.test.tsx`.

#### 2.0.2 Un projet naît dans la conversation (#1294)

Décidé par [docs/43 §2.2](./43-decision-un-projet-nait-dans-la-conversation.md) : créer un projet
ne passe plus par un **formulaire à étapes** (nom, origine, dossier, périmètre, puis l'outillage,
puis l'équipe). La personne avait trouvé ce parcours « très mécanique » : il posait des choix
avant d'avoir compris le projet.

> ⚠ **La création change le 2026-10-02** ([docs/46 §2.1](./46-decision-un-projet-se-concoit-en-phases.md)).
> « Nouveau projet » ouvrira le **mode conception**. Le cahier des charges du projet s'y définit en
> quatre phases (Le produit, La solution, Le plan, La validation), chacune rédigée d'un coup par
> Maestro, présentée en slide, corrigée sur place ou dans la conversation, puis validée (#1414).
> Ce qui suit décrit le chemin actuel, jusqu'à ce que #1417 à #1419 le remplacent.

**« Nouveau projet » ouvre la conversation.** Sur la porte d'entrée (§2.0.1), la porte passe en
**mode création** : « Que voulez-vous construire ? » en titre, et dessous le fil de
l'orchestration, **sans projet**, sur une conversation neuve. Un poste sans aucun projet s'ouvre
directement dans ce mode, une fois son premier lancement fait (§2.0.3). L'écran Projets (`/projets`) y renvoie aussi : son « Nouveau projet »
quitte le projet ouvert, car un projet naît hors du cadre d'un autre.

La forme a été tranchée sur pièces (veille et « Variante retenue » de #1294), d'après v0, Lovable
et ChatGPT : une question et un seul composeur, sans tuile de type ni catégorie à cliquer. Importer
un dossier est un **second chemin de la même conversation**, d'après Bolt : l'amorce « J'ai déjà un
dossier à importer ». Le retour à la liste est un bouton, absent seulement quand la liste est vide :
une liste illisible (API coupée) n'est pas vide, et le retour y ramène à la panne.

**L'orchestrateur comprend, pose au plus les questions qui manquent, puis propose.** Son juge a un
quatrième verdict, `projet` (`maestro/controltower/orchestration.py`). Il le rend quand la
personne veut commencer un projet, neuf ou importé. Tant qu'il lui manque de quoi choisir le nom et
le dossier, il pose **une** question, celle que ce projet appelle. Il reçoit les **faits du poste**
: le répertoire des projets (#1022), Git s'il est là, les projets déclarés et le projet de la
fenêtre. Il propose alors un **nom**, un **dossier** et le **versionnement**, chacun avec **sa
raison**.

**Le code vérifie avant de montrer** (`maestro/controltower/naissance.py`, `ServiceNaissance`). Un
dossier relatif se range sous le répertoire des projets, et les frontières d'EF-38 s'appliquent.
Un dossier neuf déjà occupé, un nom ou un dossier déjà déclarés sont remplacés par une variante
numérotée, et **la carte le dit** (`ajustements`). Un dossier neuf nommé d'après un nom pris suit
la variante du nom, s'il est libre. Git absent retire la mise sous Git, et le dit
aussi. Ce qui ne se corrige pas n'est pas montré : un dossier à importer introuvable, ou déjà un
projet, ou un dossier hors des frontières d'EF-38. Le fil en dit la cause derrière les mots du
modèle (#1592). Le modèle parle avant la vérification : sa consigne lui interdit d'annoncer la
carte, comme pour un geste sur un run (§2.9). Une consigne n'est pas une garantie, donc la phrase du
code revient sur ses mots : « Vérification faite, aucune carte ne suivra », puis la cause en phrase
entière, ponctuée une seule fois quelle que soit la sienne.

**La carte d'accord** (`components/chat/DemandeDeProjet.tsx`) est une carte du pied du fil, comme
la demande de cadrage (§2.9). Elle porte le titre « Créer ce projet ? » ou « Importer ce
projet ? », les trois choix avec leurs raisons, et ce que la vérification a changé. Un seul geste
principal. **Aucun champ** : une correction se **dit** (« appelle-le racines »), et appelle une
proposition nouvelle, revérifiée.

**Rien n'est créé sans accord.** L'accord, d'un clic ou d'un « oui » tapé, déclare **ce que la
carte montrait**, relu du fil. La déclaration passe par la voie de `POST /api/projets`, puis par
celle de `POST …/versionner` si la mise sous Git était proposée. Un dossier **importé** est ensuite
**lu** (#1158), et ce que la lecture en a compris nourrit la réponse. La réponse porte le projet
déclaré (`projet_cree`), affiché sous la bulle. La porte l'ouvre alors : il devient le projet actif,
et **la même conversation continue** dans la colonne de droite du projet. Un refus ne crée rien,
et la conversation continue. Une déclaration refusée par le disque se dit, et la proposition est
reposée.

**Né dans le fil d'un projet déjà ouvert** (#1340) — « J'ai déjà un projet dans C:/…, importe-le »,
tapé sur `/chat` ou dans la colonne —, le projet né devient lui aussi le projet actif : l'en-tête le
nomme, la page reste celle où l'on était, et la conversation continue avec lui. C'est ce que le fil
vient de dire, et c'est ce qui envoie la demande suivante — un run, une correction de son
outillage — au projet dont on parle, le projet de la fenêtre partant avec chaque message (#683).
Le fil n'entre que dans une naissance **à laquelle il assiste** : une conversation garde ses
naissances, et la rouvrir, ou revenir d'un choix sur le projet d'avant, ne change pas de projet.

**Ce qui reste à l'écran Projets** : la **gestion**. On y modifie une déclaration (le formulaire
ne sert plus qu'à cela), on la retire, on la met sous Git. Rien n'y crée plus de projet.
L'outillage d'un projet se construit dans la même conversation, pièce par pièce (#1161, §6.20
« Pièce par pièce, dans le fil ») : à la naissance du projet, le fil enchaîne sur sa première
question — un dossier neuf se décrit — ou sa première pièce — un dossier importé se lit.

Implémentation : `components/projets/NaissanceProjet.tsx`, `components/chat/DemandeDeProjet.tsx`,
`lib/naissance.ts`, `lib/entreeProjetNe.ts`, `lib/useChat.ts` (`declarerProjet`) ; côté API
§6.15.1. Couverture : `apps/web/tests/projet-actif.test.tsx`, `naissance-dans-le-fil.test.tsx`,
`projets.test.tsx`,
[`tests/test_naissance_projet.py`](../tests/test_naissance_projet.py), et le scénario de référence
S7 ([docs/40 §5](./40-decision-rythme-et-scenarios-de-reference.md)).

#### 2.0.3 Le premier lancement : Maestro se met en route avec vous (#642) — **livré**

*Qu'est-ce qui me reste à régler avant que Maestro marche, et est-ce fait ?* Sur un poste neuf, la
porte d'entrée répond à cette question avant d'ouvrir la création. La création parle au modèle : la
première phrase tapée partirait vers un fournisseur que personne n'a choisi ni éprouvé.

**Trois étapes, toutes visibles.** Sous le titre « Mettre Maestro en route » :

1. **Le modèle qui fait le travail** : le fournisseur par défaut (§6.4quater, #1609). L'étape dit à
   quoi sert le choix : « Maestro confie chaque conversation et chaque tâche à un fournisseur de
   modèle ».
2. **Le dossier où naissent vos projets** : le répertoire des projets (#1022), avec les dossiers
   autorisés depuis l'explorateur (#1610).
3. **Votre premier projet** : la conversation de §2.0.2, « Que voulez-vous construire ? ». Elle
   attend le modèle, puisque c'est lui qui répondra.

Chaque étape porte son état par une **forme** et par une **phrase** :

- un cercle coché quand elle est faite ;
- un cercle au point plein pour l'étape ouverte ;
- un cercle vide quand elle reste à faire ;
- un cercle en pointillé quand elle attend une étape d'avant.

Seule l'étape ouverte montre son écran, sous la liste, si bien que les trois restent à l'écran.
Une ligne s'ouvre d'un clic, faite ou non, pour changer son réglage. Seule une étape qui attend ne
s'ouvre pas.

**Une étape se coche sur un fait, jamais sur un clic.** Il n'y a pas de « suivant » :

- le modèle est fait quand un choix est **enregistré**, ce qui n'arrive qu'après une épreuve réussie ;
- le dossier est fait quand le répertoire existe et peut recevoir un projet ;
- le premier projet est fait quand un projet est déclaré.

Quand l'étape ouverte se coche, l'écran passe à celle qui reste à faire, et le focus va à sa ligne.

**L'étape réutilise l'écran du produit, elle ne le recopie pas.** L'étape du modèle est la carte
« Par défaut » des Paramètres, avec son épreuve et ses motifs. Elle s'y monte sans son cadre, son
titre ni sa tête « Utilisé maintenant », parce que le résumé de l'étape dit l'état une fois.
L'étape du dossier est la section *Paramètres › Projets*, avec ses dossiers autorisés. Une épreuve
qui échoue, une clé refusée ou un répertoire indéclarable disent donc leur motif **par les épreuves
déjà livrées**. Il n'y en a pas de seconde, et rien ne s'enregistre à l'aveugle.

**La fin est le premier projet.** Quand le projet naît dans la conversation, la porte l'ouvre comme
au §2.0.2, et le parcours est noté terminé (`POST /api/accueil/terminer`, §6.4quinquies). Il ne se
rejoue pas au démarrage suivant. Un poste qui retire plus tard tous ses projets retrouve la
création, pas le parcours.

**Quand il se montre.** La porte ne pose la question qu'à une liste **vide**. Un poste qui a des
projets n'y entre jamais, ce qui tient à l'écart les installations antérieures. Une API qui ne
répond pas laisse la porte telle qu'elle était, et la lecture n'en bloque jamais l'entrée.
**Revoir le premier lancement**, dans *Paramètres › Général*, quitte le projet ouvert pour la
porte et rouvre le parcours sans rien écrire. Chaque étape y montre son réglage tel qu'il est, et
« Revenir à mes projets » ramène à la liste. La demande vit dans la session de la fenêtre : un
rechargement ne la rejoue pas.

La forme a été tranchée sur pièces : veille et « Variante retenue » de #642, d'après les
walkthroughs de VS Code, l'écran « LLM Preference » d'AnythingLLM et « Let's get started! » de
GitHub Desktop. La liste d'étapes (B) l'a emporté sur un assistant pas à pas (A), dont le
« Continuer » faisait passer une étape sans la faire, et sur des préalables posés au-dessus de la
conversation (C).

**Ce qui n'est pas fermé.** Les gabarits de projet, le mode conception (#1417) et « Maestro
simple » (#1409) se brancheront sur la dernière étape. Celle-ci est le projet tel qu'il se crée
aujourd'hui.

Implémentation : `components/projets/PremierLancement.tsx`, `lib/premierLancement.ts`, la garde
de `components/projets/ChoixProjet.tsx`, le mode `enEtape` de
`components/parametres/FournisseurParDefaut.tsx` et de `components/projets/NaissanceProjet.tsx`,
le geste de `components/parametres/ParametresGeneral.tsx`. Couverture :
`apps/web/tests/premier-lancement.test.tsx`, [`tests/test_accueil.py`](../tests/test_accueil.py).

### 2.1 🏠 Tableau de bord (vue d'accueil)

Il répond à « **où en est-on, et qu'est-ce qui m'attend ?** » **en un écran**
(épuré par #191). Cinq panneaux de plein format s'y disputaient la place ; il n'en
reste que ce qui se lit d'un coup d'œil, dans cet ordre :

1. **Briefs en attente** (#322, §2.7.4) — un run arrêté sur son brief bloque le run
   entier, là où une validation ne retient qu'une tâche : il passe donc devant. Il
   **signale et achemine, il ne décide pas** — sept sections, des questions et un
   coût ne tiennent pas dans une carte. Il achemine vers le **fil** depuis #483
   (§2.7.5), où le geste vit désormais ; ce panneau, la cloche et la carte de run
   partagent une seule constante pour le dire, faute de quoi ils se seraient éteints
   tous les trois en silence le 2026-08-28, quand #484 a retiré l'entrée de menu
   qu'ils nommaient — ce jour-là aucun des trois n'a eu à changer.
2. **Validations en attente** — ce qui demande un arbitrage humain.
3. **Runs qui n'avancent plus** (#349, #486, #738, §6.1) — les runs que **plus rien
   ne fait avancer**, rangés en **deux familles** parce que les deux verdicts de
   surveillance (§6.1) ne désignent pas les mêmes runs et n'appellent pas le même
   geste. Après les deux panneaux précédents, et pour une raison de nature : ceux-là
   retiennent du travail **vivant**, un run perdu ne retient plus rien. Rien ne
   s'affiche quand les deux familles sont vides.

   - **« Personne n'a répondu »** (#738) — les runs `en_souffrance` (§2.6), c'est-à-dire
     suspendus sur un humain au-delà du seuil. Le geste est d'**aller voir le run**,
     jamais de trancher : la réponse à une attente n'est ni oui ni non (« répondre »,
     « relever le budget », « annuler », « rien »), donc ces runs ne passent **pas**
     par la file de validations, qui porte des actes à décider ([docs/33
     §7.2](./33-decision-surveillance-run.md)). La ligne dit **ce que le run attend**
     et depuis quand — le tri fait le signal, l'ancienneté ne dit que de combien.
     N'y figurent ni un orphelin (personne ne recevrait la réponse : il est dans la
     famille suivante), ni un run **en pause**, où quelqu'un a déjà décidé ;
   - **« Leur hôte s'est tu »** (#349, #486) — les runs **orphelins ou éteints dont
     le brief a été approuvé**, avec le bouton qui les reprend sur ce cadrage. Rien
     ne s'affiche sur un run `indetermine` (on ne sait pas : le proposer serait
     deviner), ni sur un run sans brief approuvé (il n'a rien à rejouer). Le second
     état vient de #486 : un run que `start.sh --stop` a soldé (cause `extinction`)
     se retrouve **ici** au redémarrage, par le **même** bouton — sa ligne dit
     « arrêté avec Maestro » là où un orphelin dit « hôte muet », les deux menant au
     même geste parce que ce qui se rejoue est un cadrage. Un run **délibérément
     annulé**, lui, n'y figure pas : personne ne veut se voir reproposer un run qu'il
     vient d'arrêter.

   ⚠ **Un bloc, pas deux**, et c'est la règle des trois places qui tranche (#539,
   [docs/30 §4](./30-cible-visuelle-control-tower.md)) : le corps de cet écran est
   plafonné à trois blocs de plein format et il en porte déjà trois d'arbitrage. Un
   quatrième panneau était la réponse évidente et la mauvaise — ce qui déborde
   s'étend dans un bloc existant. Le panneau a changé de **nom** en changeant de
   contenu (il s'appelait *Runs interrompus* jusqu'à #738) : un chapeau qui ne
   couvre que la moitié de ce qu'il range est la première chose qui dérive.
4. **Indicateurs de tête** — quatre tuiles : run en cours, tâches par statut,
   agents occupés et libres, dépense. Chaque tuile met en valeur **le chiffre
   qu'on vient y chercher** : la tuile Agents répond « combien travaillent,
   combien sont disponibles ? » et relègue le total et les agents désactivés en
   ligne de détail (#247). Depuis #281 « combien travaillent » veut dire
   **ici** — le parc étant celui du poste (§2.0), seul un décompte dérivé des
   tâches du projet a sa place en tête, les « occupés ailleurs » passant au
   détail. ⚠ La tuile **Run en cours** ne se dérive plus des tâches depuis #927 :
   elle reçoit les runs que l'écran a rangés — voir §2.1.3.
5. **Run en cours** (#927, §2.1.3, [docs/35 §3.2](./35-decision-poste-de-bureau-et-disposition.md))
   — la carte du run qui tourne **puis son pipeline**, sans geste de navigation.
   Rien quand aucun run ne travaille : « aucun run en cours » reste un état normal.
6. **État des runs** (#476, §2.1.2) — ce qui attend quelqu'un, ce qui est tombé et
   ce qui s'est soldé aujourd'hui, chacun avec sa progression et un renvoi vers sa
   vue. Le **Kanban** occupait cette place jusqu'au 2026-08-24 (#248) ; voir
   l'encadré ci-dessous. ⚠ Depuis #927 les runs **promus au centre** n'y reparaissent
   pas, et le bloc s'efface entièrement quand il ne lui reste rien d'autre à dire.
7. **Aperçu de l'activité** en direct (quelques lignes, pas le fil entier).

Le reste n'a pas été supprimé, il est **rangé**, et **chaque tuile renvoie vers
la page où le détail vit désormais** : les fiches d'agent vers **Agents**, la
capacité vers **Paramètres › Agents & capacité**, le grand livre par exécution
vers **Coûts & analytics**. Ces renvois sont résolus **par le menu** et non par un
chemin écrit en dur : une page qui déménage emmène son renvoi avec elle (c'est ce
qui a fait suivre « Agents » quand il est passé de `/catalogue` à `/agents`), et
un renvoi vers une page **pas encore créée ne s'allume pas** — pas de lien mort
en attendant. C'est ainsi que l'aperçu d'activité a gagné son « voir le
Journal » : la page créée (#249), le lien s'est allumé seul, sans une ligne de
plus dans le composant.

Le **coût cumulé** — celui du projet actif depuis #281 (§2.0) — et le statut du flux
temps réel vivent en permanence dans la barre supérieure, sur toutes les pages. Tout
se met à jour par WebSocket.

> ⚠ **L'item « état des runs » a été renversé le 2026-08-24** (revue #470,
> [docs/29 §3](./29-decision-run-objet-de-premier-plan.md)) et **livré par #476** : le
> **Kanban a quitté le tableau de bord**, qui montre à la place **l'état des runs**.
> Le motif est une question de portée, pas de place : le Kanban rend les tâches du
> **projet** (#277/#281) — ce qui court avec ce qui est fini depuis trois jours —,
> alors que la question « où en est-on ? » porte sur ce qui tourne, c'est-à-dire un
> **run**. Il reparaît entier dans la vue d'un run (#475, §2.4.2). Les autres items
> n'ont pas bougé, et la portée **projet** n'est pas défaite : le run s'y
> **ajoute**. (La liste comptait alors six items ; le run au centre — #927, §2.1.3 —
> en a fait le cinquième le 2026-09-17.)
>
> **#248 n'est pas effacé pour autant**, il est **daté** : « le Kanban prend toute la
> hauteur restante » a décrit cet écran jusqu'au 2026-08-24, et c'est cet encadré qui
> dit ce qui l'a remplacé et pourquoi. Ce que #248 avait gagné n'est pas perdu — la
> hauteur pleine et le défilement par colonne sont partis **avec** le composant dans
> la vue d'un run, où les tâches sont de nouveau l'objet de l'écran. Ce qui disparaît
> ici est seulement leur place **sur cette page**, avec la borne `max-h-96` que #191
> lui avait posée : plus rien ne s'étire sur le tableau de bord, et rien n'a été
> inventé pour reprendre l'étirement — l'état des runs est une liste, une liste se lit
> du haut, et lui donner tout l'écran étirerait du vide les jours calmes.

#### 2.1.1 Le poste vide — ce que montre un démarrage en mode réel (#186)

Le lanceur local démarre en **mode réel** (`bash scripts/controltower/start.sh`,
[doc 07 §6.10](./07-guide-de-demarrage.md)) : la Control Tower est branchée sur la
vraie orchestration, donc **un premier démarrage n'a rien à afficher** — aucune
tâche, aucun événement, aucune validation. Quatre panneaux à zéro feraient croire à
une panne ; l'écran est donc remplacé par **ce qu'il faut faire pour le remplir**
(`PosteVide`), avec les deux gestes possibles :

- **lancer une orchestration dans ce projet** — `POST /api/executions` avec le
  `projet_id` de l'écran (§6.1). `maestro-run --publier "<objectif>"` reste le
  geste en ligne de commande, mais **sans rattachement** : ses tâches n'entrent
  dans la vue d'aucun projet (§2.0), et l'écran le dit plutôt que de le laisser
  chercher ;

  > ⚠ **Le geste a changé le 2026-08-28** (#484) : le bouton menait à l'écran de
  > composition (#319), il **ouvre le chat**. C'est un critère à part du lot, et
  > il ne va pas de soi — un premier démarrage est le seul moment où l'écran est
  > la **seule** source de ce qu'il faut faire, donc le seul où un renvoi périmé
  > ne se rattrape pas ailleurs. Laisser « Composer un objectif » aurait produit
  > un rebond (le chemin redirige, §1.1), et retirer le lien aurait ramené le
  > poste vide à ce que #186 avait corrigé : un écran qui ne nomme aucun geste.
  > La destination est résolue par le menu (`PAGE_DU_FIL`), donc elle suivra le
  > prochain déménagement toute seule ;
- **juste explorer l'interface** — la **visite guidée** (#122), un tour des écrans
  qui ne lance rien.

  > ⚠ **Cette porte-là a changé le 2026-09-21** (#939, constat G6 du retex du
  > 2026-09-11) : elle rendait une **ligne de commande** —
  > `bash scripts/controltower/start.sh --demo`, « à relancer depuis le dépôt » —
  > à quelqu'un qui, une fois Maestro installé, n'a ni terminal ouvert ni dépôt.
  > C'était un cul-de-sac là où l'écran est la seule source de ce qu'il faut
  > faire, exactement le défaut que la note de #484 nomme juste au-dessus. Le
  > choix de forme a été rendu sur pièces (variantes rendues, jugées contre les
  > états vides de Grafana et d'Argo CD — commentaires « Veille de conception » et
  > « Variante retenue » de #939) : la porte n'a **pas** été retirée, elle a été
  > remplacée par le geste que le produit avait déjà. Le mode de démonstration,
  > lui, restait ce qu'on lançait depuis le dépôt, et c'est précisément pourquoi
  > il ne se proposait pas ici. Il a depuis quitté le produit (#1168,
  > [docs/41 §4](./41-decision-maestro-juge-il-ne-bride-pas.md)).

Ce n'est **pas un état d'erreur**, et la distinction est le point de conception :
une API injoignable garde ses panneaux et sa bannière d'erreur, parce qu'un écran
vide *et muet* ne se diagnostique pas comme un écran vide *et connecté*. Depuis
#281 le titre **nomme le projet** (« Rien encore sur Dépensio ») : c'est ce qui
distingue ce vide-là des deux autres (§2.0). Une fois le premier événement publié,
le poste se remplit **sans rechargement** (WebSocket), et l'historique est rejoué au
redémarrage de l'API (journal durable, #97).

#### 2.1.2 L'état des runs — ce qui a pris la place du Kanban (#476) — **livré**

L'item 6 du tableau de bord : les runs du projet actif **groupés par régime**, chacun
avec sa progression et le renvoi vers sa vue (§2.4.2).

| Groupe | Ce qu'il porte |
| --- | --- |
| **En cours** | les runs qui **avancent** — badge bleu à pastille battante. ⚠ Sur le tableau de bord ils sont **au centre** depuis #927 (§2.1.3) et ce groupe ne les répète pas ; il reste entier partout ailleurs |
| **Suspendus** | ceux qui attendent quelqu'un : brief à valider, questions de clarification, arbitrage sur une tâche — avec **depuis quand** |
| **En pause** | ceux qu'on a mis de côté (#477) — ils ne lancent plus rien, ils n'ont rien perdu |
| **Interrompus** | ceux dont l'hôte ne bat plus (#348) |
| **Soldés du jour** | ceux qui ont rendu leur verdict aujourd'hui — terminé, annulé, échec |

**Le découpage est celui de `regimeDuRun`** (`lib/execution.ts`), le même que la liste
des runs (§2.4.1) et la vue d'un run — jamais un second tri écrit pour cet écran. Il
importe ici plus qu'ailleurs : « en cours » au sens de l'API recouvre un run qui
travaille *et* un run arrêté depuis trois heures sur une question, et c'est le défaut
d'origine du chantier — 53 minutes perdues le 2026-08-14 (#355). Un tableau de bord
qui dirait « 3 runs en cours » sans les séparer referait exactement cette promesse.
De même, **une ligne de run se lit à l'identique** sur les trois écrans : c'est la
`CarteRun` de `components/runs/EtatRun.tsx`, extraite de la liste le jour où un
troisième écran a eu à la rendre.

**La table des groupes doit rester exhaustive, et deux d'entre eux n'étaient pas
dans le ticket.** #476 en nomme trois — en cours, suspendus, soldés du jour — mais
`regimeDuRun` en rend **cinq**, et un régime sans groupe ne dégrade pas
l'affichage : il fait **disparaître** ces runs-là de l'écran. *Interrompu* a donc
été ajouté avec #476, parce que le panneau « Runs qui n'avancent plus » qui le précède
(item 3) ne montre que les **récupérables** — orphelin *et* brief approuvé (#349) —,
si bien qu'un run mort avant validation de son cadrage ne serait nulle part. *En
pause* a été ajouté par **#480**, pour la raison exacte et sur une panne réelle :
#477 a créé ce régime **après** le merge de #476, deux lots corrects séparément, et
suspendre un run le retirait alors de l'écran qui existe pour dire où l'on en est.
C'est le prix des lots marqués « (parallèle) », et il se paie au lot final — d'où
un test qui **balaie `regimeDuRun`** au lieu de nommer les groupes un par un
(`apps/web/tests/etat-des-runs.test.tsx`) : un régime nouveau ne peut plus passer
sans qu'un test rougisse.

L'ordre suit l'arbitrage déjà rendu un cran plus haut sur le même écran : ce qui
retient du travail **vivant** passe devant ce qui ne retient plus rien. Un run
suspendu passe donc avant un run en pause — il attend quelqu'un **qui l'ignore
peut-être**, là où une pause est un geste qu'on vient de faire —, et les deux
avant « interrompu ».

**Seuls les soldés sont bornés** — au jour, puis à cinq, le groupe disant alors ce
qu'il masque. C'est le seul qui grossisse sans fin, et un run terminé avant-hier
n'apprend rien sur « où en est-on » ; les autres s'affichent **en entier**, puisque
c'est précisément ce que l'écran existe pour montrer. Le renvoi de l'en-tête mène à la
liste, qui les porte tous. Un run soldé sans date de fin est daté de son **début**
(le contrat garde `fin` nullable), et **sans horloge personne n'est du jour** : le
rendu serveur n'a pas d'instant (#250), le groupe apparaît donc au premier battement
— même règle qu'un « il y a 3 min » qui remplace une heure absolue.

**Il ne décide de rien**, et c'est ce qui le sépare des trois panneaux qui le
précèdent : ceux-là portent le geste qui lève une attente, celui-ci porte l'état. Un
run interrompu peut donc paraître deux fois sur l'écran — dans « Runs qui n'avancent
plus » avec son bouton, et ici avec son état. C'est la superposition que le Kanban
avait déjà avec les validations, et elle est voulue : ce qui appelle un geste passe
devant, ce qui décrit l'état se lit d'un bloc. Depuis #738 elle vaut aussi pour un run
**en souffrance** : il sort de la liste dans le panneau, avec son renvoi, et le groupe
*Suspendus* continue de le montrer parmi les autres — le premier dit qu'on l'a oublié,
le second où il en est.

Composant : `apps/web/components/runs/EtatDesRuns.tsx`. Couverture (#480) :
`apps/web/tests/etat-des-runs.test.tsx` — l'exhaustivité de la table, les cinq
groupes, le plafond des soldés et ce qu'il annonce, `soldeAujourdHui` (fin, repli
sur le début, horodatage illisible), le vide nommé et l'absence de tout geste ;
`tests/tableau-de-bord.test.tsx` garde depuis #476 que le Kanban a quitté l'écran et
que le renvoi vers la liste y est.

#### 2.1.3 Le run qui tourne, au centre (#927) — **livré**

L'item 5 du tableau de bord depuis le 2026-09-17 (lot 6 de #921,
[docs/35 §3.2](./35-decision-poste-de-bureau-et-disposition.md)) : quand un run
travaille, **sa carte puis son pipeline** occupent le centre de l'écran d'accueil,
sans geste de navigation. C'est le verdict du [retex du
2026-09-11](./retex/2026-09-11-premiere-session-utilisateur.md) appliqué — *« le
pipeline du run […] la meilleure vue du produit »* — alors que cette vue était à deux
clics, derrière une liste, sur un écran qu'on ne visite pas spontanément.

**Rien n'est réécrit, tout est remonté.** `CarteRun` est la ligne qu'on lit déjà dans
la liste des runs et dans l'état des runs (§2.1.2) ; `VuePipeline` est la vue par
défaut d'un run depuis #491, et les **lectures** d'un run gardent leur
arbitrage (§2.4.2) — le centre n'en monte qu'une, la bascule restant dans la vue du
run, où mène le titre de la carte.

Quatre décisions le tiennent, les deux premières venant de la **veille de conception**
du ticket (consignée sur #927, références vérifiées le 2026-09-17) :

- **le résumé avant le dessin** — d'après la page d'un run GitHub Actions : une ligne
  de faits en tête, **puis** le graphe, dans un cadre qui lui appartient. C'est aussi
  le reproche que [docs/30 §1.2](./30-cible-visuelle-control-tower.md) fait à notre
  onglet Pipeline, qui ouvre d'emblée sur le graphe ;
- **le run promu quitte la liste** — d'après la page d'aperçu d'un projet Vercel, qui
  **sort** le déploiement courant de la liste au lieu de l'y répéter. Le groupe *En
  cours* de §2.1.2 ne rend donc plus ces runs-là, et le bloc entier s'efface quand il
  ne lui reste rien d'autre à dire. C'est ce qui tient la promesse de
  [docs/35 §4](./35-decision-poste-de-bureau-et-disposition.md) — *ce qui est mis au
  centre remplace, il ne s'ajoute pas* — et ce qui garde le corps de l'écran sous les
  **trois blocs** de la règle des trois places ([docs/30 §4](./30-cible-visuelle-control-tower.md))
  : deux au calme, comme avant, trois au plus quand d'autres runs attendent, dorment
  ou se sont soldés aujourd'hui ;
- **un seul pipeline déployé, jamais N** — deux graphes empilés ne répondent pas à
  « où ça en est », ils demandent au lecteur de choisir, et le cadre du pipeline fait
  à lui seul 34 rem. Le run de **tête** est celui du backend, qui rend ses résumés
  récents d'abord ; les autres gardent leur carte, dans le même bloc, avec le renvoi
  vers leur vue ;
- **« aucun run en cours » reste un état normal** — sans run qui travaille, le bloc ne
  rend rien et l'écran est celui d'avant, `PosteVide` (§2.1.1) compris.

**Une source, trois lecteurs.** La tuile de tête, ce bloc et l'état des runs sortent
tous de `runsParRegime` (`lib/execution.ts`). C'est le remède au constat **G2** du
retex — *la tuile « Run en cours » affiche **Aucun** pendant que la section juste
dessous affiche « EN COURS 1 »* : la tuile dérivait ses runs des **tâches** du projet,
la section lisait les **exécutions**, et pendant la décomposition les deux disaient le
contraire l'une de l'autre sur le même écran. Le remède est une source, pas une
synchronisation — la leçon que #365 a tirée du cycle de vie d'un ticket, appliquée à
un écran.

**Et la décomposition se voit pendant qu'elle dure** (constat **G11** : quatre minutes
de « Aucune tâche » pendant que le coût monte à 2,68 $). `estEnDecomposition`
(`lib/execution.ts`) est une conjonction — le run **travaille** (le régime, jamais le
statut brut : un run arrêté sur son brief a lui aussi zéro tâche, et ce cas est déjà
nommé) **et** `nb_taches` vaut 0, c'est-à-dire le compte unique de #924, stable dès la
décomposition. Le vide du pipeline, du Kanban et de la frise le dit alors en toutes
lettres, et la tuile de tête porte « décomposition en cours » à la place du compte de
tâches ouvertes. Le parti pris vient de deux références : GitHub Actions, où un job
qui n'a pas démarré **garde sa place** et **nomme** son attente (« *Waiting for a
runner to pick up this job…* »), et Buildkite, où l'étape qui **fabrique** le plan est
une étape du build et non son absence. Ce qui en a été **laissé** : compter ces tâches
qui n'existent pas encore (« 0/N ») — annoncer « 0 tâche » serait le « Aucune tâche »
qu'on retire —, et fabriquer un nœud « planification » dans le graphe, qui ferait
re-grandir le dénominateur que #924 vient de figer.

⚠ Le verdict reste vrai d'un run qui ne publiera **jamais** de plan (producteur
minimaliste, planification en échec), et c'est assumé : de l'extérieur les deux
situations sont la même — le run travaille, rien n'est encore arrivé —, et la phrase
ne promet donc pas de plan pour bientôt, elle dit ce qu'on sait.

**La phase se regarde sur un vrai run**, dans ses premières minutes : c'est le temps
où l'orchestrateur écrit son plan. Hors de là, c'est un état **non couvert**
([docs/41 §4](./41-decision-maestro-juge-il-ne-bride-pas.md)), jamais fabriqué. Le
scénario `decomposition` qui la rejouait en boucle dans la démo (#1109) est parti avec
elle (#1168) ; deux tests jsdom la gardent.

Composants : `apps/web/components/runs/RunAuCentre.tsx` (le bloc),
`apps/web/lib/execution.ts` (`runsParRegime`, `estEnDecomposition`,
`messageVideDuRun` — cette dernière a quitté `VueRun` pour que les deux écrans qui
montent le même pipeline ne disent pas deux phrases différentes du même run). Tests
du lot différés au lot final du chantier (#929) ; les suites existantes qui figeaient
le comportement renversé ont été reprises (`tableau-de-bord`, `pipeline`, `frise`,
`runs-vue`), l'échantillon fautif de G2 étant rejoué tel quel.

### 2.2 📋 Tâches — tableau Kanban

> ⚠ **« Il *est* l'objet du tableau de bord » a été renversé le 2026-08-24** (revue
> #470, [docs/29 §3](./29-decision-run-objet-de-premier-plan.md)), et le renversement
> est **complet depuis #476**. Le Kanban est désormais **la vue d'un run** (#475,
> §2.4.2) : mêmes colonnes, mêmes cartes, même détail sur place — ce qui change est ce
> qu'il rend, les tâches de **ce run** au lieu de celles du projet entier. Le tableau
> de bord montre l'état des runs (#476, §2.1.2), et une entrée de menu **« Runs »**
> liste ceux du projet actif (#474, §2.4.1). Tout ce qui suit reste vrai du composant ;
> seules sa **portée** et sa page ont changé. #191 (l'épure) et #251 (le détail sur
> place) ne sont pas touchés.
>
> Le retrait s'est fait **en deux temps, à dessein** : #475 a *ajouté* la vue d'un run
> sans rien retirer du tableau de bord — il y était donc aux deux endroits — pour que
> le lot se merge seul sans écran cassé, et #476 a fait le retrait une fois le Kanban
> pourvu d'un autre endroit où vivre. Le composant est **le même**, à une prise près —
> `messageVide`, parce que la phrase par défaut nomme le **projet** et que « rien
> encore sur Dépensio » désignerait le mauvais vide dans la vue d'un run : le projet
> peut être plein pendant que *ce* run n'a créé aucune tâche.

Le Kanban n'a **pas d'entrée de menu à lui** : il est l'objet de la **vue d'un run**,
servie sous l'entrée « Runs » à `/runs/<run_id>` (§2.4.2), et il y prend la place que
lui donnait déjà #248 — la progression rend une tête, le tableau prend **toute la
hauteur restante** et chaque colonne défile chez elle. La borne `max-h-96` de #191
protégeait la densité d'un écran qui portait encore cinq panneaux de plein format ;
ceux-ci sont partis, elle est restée, et les tâches tenaient dans le tiers supérieur
d'un grand écran. En largeur, ce sont
les colonnes qui commandent : une **largeur minimale par colonne** plutôt qu'un
nombre de colonnes, si bien qu'elles s'élargissent jusqu'à 2 560 px et se
replient en lignes en dessous, au lieu d'être toutes tassées de front.

- Colonnes : *Assignées → En cours → Bloquées → Terminées / Échecs* — celles de
  la machine à états du moteur ([docs/03 §3](./03-architecture-technique.md)).
  Un statut que le front ne connaît pas tombe dans une colonne **Autres** plutôt
  que de disparaître de l'écran.
- Chaque carte : titre, ticket externe s'il y en a un (#192), agent assigné,
  statut, coût, tokens et durée — et, sur une tâche **qui travaille**, son **signe
  de vie** (#837) : le dernier geste de l'agent et son ancienneté, qui compte à la
  seconde. La carte ne décide pas si elle en a un — la projection ne sert
  `activite` que sur une tâche `en_cours` (#836, §6.11) —, et une tâche arrêtée
  rend la carte d'avant, au pixel près. Sa **durée**, elle, dit deux choses selon
  le moment (#894) : le temps passé depuis que la tâche travaille tant qu'elle
  tourne (« depuis 6 min », compté en direct), le temps qu'elle a pris une fois
  soldée — la même place, jamais les deux à la fois.
- **Réassignation manuelle** d'un agent à une tâche (EF-11/EF-20), depuis la
  carte comme depuis le panneau de détail.
- **Le détail s'ouvre sur place** (#251) : un clic sur la carte ouvre un panneau
  modal à droite — description, **étapes** en checklist, **liens utiles**
  (maquette, ticket, dépôt) — et Échap le referme en rendant le focus à la
  carte. Aucune navigation : la vue du run reste où elle était. Une tâche **sans
  détail reste exactement la carte d'avant** : pas de bouton, pas de curseur qui
  promet une ouverture, pas de panneau vide.
- **Le détail s'ouvre sur la vérification de la tâche** (#1177, [docs/45](./45-decision-une-tache-verifiee-en-l-executant.md)) :
  « a-t-elle vraiment tenu ce qu'on lui demandait ? » est la première question,
  donc la première section. Le verdict vient compté — pastille à glyphe
  *Vérifiée* / *Non tenue* / *Non vérifiée*, `tenus/total`, numéro de livraison,
  « renvoyée par la QA » le cas échéant —, puis un critère par ligne avec son
  glyphe (✓ tenu, ✗ non tenu, ⊘ non joué) et son état en toutes lettres. Ce qui
  **ne tient pas** montre sa preuve d'office : la commande telle qu'elle a été
  jouée (`$ … → code N`) et la fin de sa sortie, ou ce que la lecture n'a pas
  trouvé ; ce qui **tient** tient en une ligne qui se déplie. Forme tranchée sur
  pièces (commentaire « Variante retenue » de #1177), d'après le résumé d'un run
  GitHub Actions et la page d'un job GitLab. La vérification suffit à ouvrir le
  panneau d'une tâche qui n'a pas d'autre détail.
- Création d'une tâche : soit en langage naturel (l'orchestrateur la découpe), soit manuellement.

> **D'où viennent ces champs.** `description`, `etapes` et `liens` sont portés
> par le lot modèle **#246**, livré : la projection
> (`maestro/controltower/state.py`) les sert, et le contrat les garde optionnels
> côté front (`apps/web/lib/types.ts`) parce qu'une tâche peut parfaitement n'en
> avoir aucun. Ils atteignent la Control Tower par le **journal** et par lui
> seul (`maestro.detail_tache.consigne_detail` → ligne `<tache>:detail` → pont
> #46 → événement `tache.detail`) : un agent qui découvre en cours de route une
> étape à cocher ou une maquette à ouvrir les consigne, sans faire bouger sa
> tâche d'une colonne. Une tâche que rien n'a renseignée reste donc exactement
> la carte d'avant. Couverture :
> [`tests/test_detail_tache.py`](../tests/test_detail_tache.py) — le modèle, le
> journal, le pont et la projection, **idempotence du rejeu comprise**.

> **Et qui les pose (#489).** #246 avait tout posé sauf l'appelant :
> `consigne_detail` n'était appelé par personne, donc la checklist était un
> contrat entièrement plombé et entièrement vide. L'arbitrage — écrit en tête de
> `maestro/detail_tache.py`, avec son motif — est **l'ossature au plan, complétée
> et cochée par l'agent** : l'orchestrateur déclare les jalons prévus
> (`etapes` de [`task.schema.json`](../packages/shared/schemas/task.schema.json),
> libellés seuls, jamais d'avancement), ce qui rend la tâche lisible **avant**
> qu'elle démarre ; l'agent rapporte où il en est **pendant** qu'elle tourne, et
> son premier relevé supplante l'ossature. Il le fait par un **verbe de
> Maestro** depuis #1291 (encadré suivant). `SuiviChecklist` réconcilie les deux et garantit que
> **rien ne recule** — un état ne redescend pas, une étape connue ne disparaît
> pas d'un relevé qui l'oublie, y compris à travers une relance. Le
> **dénominateur, lui, peut grandir**, et c'est pourquoi la jauge du panneau est
> une **case par étape** et non un pourcentage : ce qui est acquis reste allumé,
> la rangée s'allonge. Un rôle dont la politique refuse le verbe, un plan sans
> ossature : la tâche reste exactement ce qu'elle est aujourd'hui. Le **motif complet de l'arbitrage**, avec les deux
> options écartées, vit en [docs/03 § TASK](./03-modele-de-donnees.md) — c'est
> une décision de modèle avant d'être un écran. Vérification :
> [`tests/test_checklist_tache.py`](../tests/test_checklist_tache.py) côté moteur
> (l'ossature posée avant la première tentative, le premier relevé qui supplante,
> l'avancement qui ne recule pas à travers une relance) et
> [`apps/web/tests/pipeline.test.tsx`](../apps/web/tests/pipeline.test.tsx) pour
> la rangée de cases — dont le contrôle qui compte : le dénominateur grandit sans
> que le numérateur bouge.

> **La checklist est un verbe de Maestro (#1291).** L'agent la tient par
> `tenir_checklist(etapes)`, servi par le serveur MCP in-process `maestro` à côté
> de `consigner_decision` et des autres verbes (nom complet pour une politique :
> `mcp__maestro__tenir_checklist`). Chaque appel porte la liste **complète** —
> des objets `{libelle, etat}`, `etat` valant `a_faire`, `en_cours` ou `faite` —
> et alimente le canal `on_etapes` avec cet état ; `SuiviChecklist` en décide
> comme avant. Une entrée invalide (liste absente ou vide, étape sans libellé,
> état hors du contrat) ne relève **rien**, et l'agent lit ce qui cloche, rang
> compris ; un canal en panne lui est dit aussi, et aucun des deux ne tue la
> tâche. Le contrat entier — nom, schéma, textes servis à l'agent, et `servir`,
> qui fait d'un appel un relevé — vit dans
> [`maestro/providers/checklist.py`](../maestro/providers/checklist.py), sans rien
> d'un fournisseur : l'adaptateur Claude l'enveloppe, un autre fournisseur outillé
> servirait le même. Le socle des playbooks le nomme
> (`maestro/agents/playbooks_defaut/_cadre_outille.md`).
>
> **Pourquoi un verbe.** La checklist se lisait jusque-là dans les appels à
> `TodoWrite`, un **outil interne du CLI Claude**. Le CLI embarqué par le SDK
> 0.2.159 l'a remplacé par `TaskCreate`/`TaskUpdate`, et depuis le 2026-09-22
> toutes les tâches se soldaient à « 0/N · relevé incomplet » sans que rien ne
> rougisse. Lire le nouvel outil, forcer l'ancien par une variable du CLI ou
> épingler le SDK auraient gardé la même dépendance. La règle est celle de
> [docs/44](./44-decision-maestro-possede-ses-contrats.md) : ce dont Maestro a
> besoin, il le possède, et **il ne dépend d'aucun outil interne d'un CLI**.
> Aucun outil de liste du CLI n'est plus confié à l'agent (`DEFAULT_TOOLS`) : il
> n'a qu'une liste à tenir, celle de Maestro.
>
> **Un fournisseur sans outils le dit.** Une tâche exécutée en texte seul — un
> fournisseur compatible OpenAI, par exemple — n'a reçu aucun verbe : personne ne
> pouvait cocher l'ossature du plan. À la clôture, le moteur consigne donc
> qu'**aucun relevé n'était possible**, en nommant le fournisseur
> (`phrase_checklist_sans_releve`), et non un écart qui ferait porter le manque à
> l'agent. Vérification :
> [`tests/test_checklist_tache.py`](../tests/test_checklist_tache.py) — le verbe
> appelé comme le SDK l'appelle, sans CLI ni quota (patron de
> `tests/test_decisions_autonomes.py`), aucun `TodoWrite`/`TaskCreate`/`TaskUpdate`
> du flux qui coche quoi que ce soit, et le chemin entier jusqu'à la carte que sert
> l'API. Sur la vraie stack, c'est un exercice construit qui le
> vérifie, quand un ticket touche ce verbe : sa tâche doit finir à N/N par lui
> ([docs/52](./52-decision-l-exercice-construit-remplace-les-scenarios-figes.md) ; le scénario S2
> qui le gardait est parti avec le banc figé, #1572).
>
> **Et il le dit avant d'exécuter (#1759).** Une tâche confiée à un fournisseur qui ne
> sait pas agir — ni fichiers, ni commandes, ni serveurs MCP — ne fait plus semblant :
> avant qu'elle parte, le fil et la vue du run montrent une demande d'accord (la carte
> de validation, « Motif » compris) qui nomme le fournisseur, ce qu'il ne sait pas faire,
> et ce qui est proposé — un livrable texte seul, assumé comme tel, ou l'agent confié à
> un fournisseur outillé du poste dans son éditeur. **Approuver** fait le repli — l'accord
> vaut pour les reprises de cette tâche dans ce run, sans reposer la question —, et la
> ligne « Repli texte accordé » (statut `text_fallback`, rangée avec les décisions) le
> nomme au journal ; **Refuser**, ou personne pour répondre, arrête la tâche avant
> tout appel de modèle, avec la même proposition dans son erreur. Un fournisseur outillé
> ne demande rien. Vérification :
> [`tests/test_text_fallback_consent.py`](../tests/test_text_fallback_consent.py) et
> `apps/web/tests/text-fallback.test.tsx`.
>
> **Un livrable texte accordé se juge sur son texte, et reste à reporter (#1764).** Une
> fois le repli accordé, la vérification sait que le texte **est** le livrable : elle
> n'attend aucun fichier et juge le fond sur le texte. Un texte qui tient ne se dit jamais
> « Vérifiée » ni « Terminée », puisque rien n'est écrit dans le projet : sa vérification
> rend un verdict à part, **« Rendu en texte, à reporter dans le projet »** (statut
> `verification_text_to_report`, ton d'information). La carte du Kanban et le badge du
> nœud au Pipeline portent ce mot à la place de « Terminée » (la tâche garde l'état
> `terminee`, docs/45 §5 : c'est le mot qui la dément, comme pour #1111) ; le fil et le
> journal du run disent « *agent* a rendu « *tâche* » en texte — à reporter dans le
> projet » — l'entrée du journal garde pour cela le code du verdict (`verdict`), rien de
> plus ; le détail de la tâche montre le verdict et, dessous, le **texte à reporter**. La
> recette du run lit ces textes à part et rend, si tout tient, « rendu en partie en
> texte, à reporter dans le projet » (statut `recette_text_to_report`) ; le bilan de fin
> de run donne l'issue « rendue en texte, à reporter dans le projet » et cite le texte
> dans une pièce à part, « Reste à reporter dans le projet le texte rendu par … ». Un
> texte qui ne tient pas reste « non tenu » et revient à l'agent. Vérification :
> [`tests/test_agreed_text_verification.py`](../tests/test_agreed_text_verification.py),
> `apps/web/tests/text-to-report.test.tsx` et `apps/web/tests/pipeline.test.tsx`.

> **Ce qui reste non coché à la clôture se dit (#944).** Un agent conclut souvent
> sans cocher sa dernière ligne : la tâche 4 du run du
> [retex du 2026-09-11](./retex/2026-09-11-premiere-session-utilisateur.md)
> s'affichait **Terminée** sur une checklist à **14/15**, et rien nulle part ne
> disait laquelle des quinze manquait — on lisait donc soit un compteur faux, soit
> un verdict faux, sans pouvoir trancher (constat **G12**). Les deux remèdes
> évidents effacent la question au lieu d'y répondre : cocher d'office ferait dire
> à l'agent ce qu'il n'a pas dit, refuser le verdict ferait échouer une tâche qui a
> livré — sur une liste de travail que le contrat donne lui-même pour faillible.
> Reste le troisième, et c'est le critère du ticket : **le dire**. À la clôture
> d'une tâche soldée en **succès** dont la checklist porte des étapes non cochées,
> le moteur consigne une ligne qui les **nomme**
> (`LocalExecutor._consigne_ecart_checklist`), par le canal d'activité existant
> (`<tache>:activite`) et **avant** l'étape terminale, pour qu'on ne lise jamais
> « Terminée » sans elle. Aucun suffixe neuf : le pont traite ce qu'il ne reconnaît
> pas comme l'issue d'une tâche, et un `<tache>:ecart` ferait une tâche fantôme de
> plus dans les comptes — le défaut **C8** du même retex, corrigé par #924. Muet
> partout ailleurs : sur un échec (une checklist inachevée n'y apprend rien), sans
> checklist, et sur un run où tout est coché.

Le **glisser-déposer** entre colonnes reste une **cible non livrée** : le statut
d'une tâche est aujourd'hui posé par la machine à états du moteur, et seule la
réassignation d'agent s'obtient depuis l'écran.

### 2.3 🤖 Agents

L'entrée de menu **Agents** (`/agents`) mène à la **liste** ; chaque carte ouvre
**une** fiche, où les facettes de l'agent tiennent en **onglets**
(`/agents/<agent>/<onglet>`). C'est le point d'entrée unique vers un agent —
il n'y a plus de sélecteur d'agent en tête de trois pages différentes.

- **Liste** : les agents du catalogue — ceux du code et les personnalisés —, en
  **cartes épurées** (#258) : icône du **rôle** et non de l'agent, statut,
  charge, et l'origine sous le rôle. Deux sources y sont jointes, le catalogue
  REST (la définition) et le parc du contexte (l'état) : un agent que le parc ne
  connaît pas n'affiche aucun plafond d'instances plutôt qu'un « 1 » inventé.
  Filtres et tri (rôle, origine, état) vivent dans `lib/vueAgents.ts`. La porte
  de **création** est **en tête** — avant les cartes, et sans attendre la lecture
  du catalogue. Arrivée avec `?onglet=<onglet>` (par une redirection de la v1),
  les cartes visent directement cet onglet.

  ⚠ **Un agent du code n'est plus en lecture seule** (#259) : ses trois réglages
  de modèle se **surchargent** sans le dupliquer, d'où une **troisième**
  provenance — « du code, surchargé » — à côté de « du code » et
  « personnalisé ». Le filtre par origine n'en propose que deux, à dessein : la
  question qu'on lui pose est « qui vient du code ? », et un agent surchargé y
  répond oui.
- **Création** (`/agents/nouveau`, #254) : un **écran** et non un dépliant sous
  la liste — le cadre reste en place (barre latérale, barre supérieure, titre
  « Agents »), seule la zone de contenu change. On en sort par « Tous les
  agents » ou par **Échap** ; un brouillon commencé se signale avant d'être
  perdu, sur ces deux sorties comme sur la fermeture de l'onglet. Une création
  réussie mène à la fiche de l'agent né, pas à la liste.

  **Deux entrées, une seule création** (#257) : au-dessus des champs, une
  **intention en une phrase** et un bouton **Générer** — l'assistant propose
  alors rôle, compétences, playbook et, quand le registre les reconnaît,
  fournisseur et modèle (`POST /api/catalogue/generation`). Trois choses à
  ne pas confondre. La proposition arrive **dans les champs**, comme une saisie :
  elle se relit, se corrige mot à mot, se **régénère** ou s'**abandonne** (le
  formulaire retrouve alors ce qu'il portait avant) — et **rien n'est
  enregistré** tant que « Créer l'agent » n'a pas été cliqué, c'est le principe
  des propositions de playbook ([docs/22](./22-auto-amelioration-playbooks.md))
  appliqué à la définition entière. Le **fournisseur suggéré est confronté au
  registre** avant d'atteindre l'écran : un nom que Maestro ne saurait pas
  résoudre est écarté et le champ reste vide (« réglages par défaut »), jamais
  rempli d'un nom plausible — c'est la règle que la sonde du poste (#487) tient
  déjà sur les mêmes deux champs. Et un
  **échec** — quota, réseau, fournisseur muet ou réponse hors contrat — laisse le
  formulaire exactement en l'état et le dit : on réessaie, ou on remplit à la
  main.
- **Fiche agent**, cinq onglets — l'ordre va de l'identité de l'agent à la trace
  de ce qu'il a fait, en passant par ce qu'on lui a appris, ce qu'on lui a permis
  et ce qu'on lui dit :

| Onglet | Contenu | Vient de |
| --- | --- | --- |
| 🤖 **Profil** | identité (nom, rôle, **compétences en jetons** #256) et les **trois réglages de modèle en listes liées** — fournisseur → modèle → effort (#255, voir ci-dessous) ; statistiques (tâches traitées, taux de réussite, coût moyen) ; suppression d'un agent personnalisé. Sur un agent **du code**, les trois réglages se **surchargent** sans le dupliquer et chacun dit d'où il vient — « hérité du code » ou « surchargé » (#259). Le **playbook ne s'édite plus ici** : un renvoi mène à son onglet, seul endroit où il s'écrit — il ne subsiste qu'à la création, où l'agent n'a pas encore de fiche | page `/catalogue` |
| 📖 **Playbook** | éditeur avec **historique des versions** et retour arrière (EF-25), dont la **publication se lit** (#260) : version en vigueur sans rien ouvrir, playbook d'origine compté comme une v0 et non comme un trou, historique replié dans un sélecteur — la version courante n'y figure pas, son contenu *est* celui de l'éditeur. L'historique porte aussi les **propositions d'auto-amélioration** en attente — brouillons issus des échecs d'un run, à appliquer ou rejeter au clic ([docs/22](./22-auto-amelioration-playbooks.md)). **Rédaction assistée** (#261) : complétions **locales et déterministes** servies par le lexique des playbooks livrés (`GET /api/playbooks/lexique`, Tab pour accepter), et un assistant qui rend une réécriture en **différentiel** (`POST /api/playbooks/{agent}/redaction`) — l'appliquer envoie le texte dans la zone d'édition, publier reste un geste à part | page `/playbooks` |
| 🔌 **MCP & permissions** | serveurs MCP de l'agent (interrupteur par intégration du pool, #133) et **politique allow/ask/deny éditable** (#262) : `allow` et `deny` s'ajoutent et se retirent entrée par entrée — chaque geste écrit, sans bouton « Enregistrer », et l'écran ne bouge qu'après l'accord de l'API —, les outils réellement exposés à l'agent en suggestion, `ask` affichée avec son décideur mais **non éditable** (le cran se pose à froid dans le fichier). Une politique **invalide** se répare d'ici : l'écriture ne relit pas ce qu'elle écrase ([docs/21](./21-configuration-mcp.md), `core/permissions/README.md`) | n'avait aucune page à soi — seulement le bas de la fiche du catalogue |
| 💬 **Chat** | conversation directe avec l'agent (EF-19), sur le **composant de fil du produit** — celui du chat global, jamais une seconde mise en page (§2.9) : la réponse **s'écrit en direct** (#264) et le fil **se lit** (Markdown, blocs de code, journées, largeur de lecture — #265) | page `/chat/<agent>` |
| 📜 **Logs** | ce que l'agent a **réellement fait** (#266) : les lignes du Journal filtrées **par l'API** (`GET /api/journal?agent=…`) et non triées après coup, **groupées par tâche** — ce qui ne relève d'aucune tâche prend sa place sous « Hors tâche » —, avec un filtre par **niveau** (erreur, refus, décision, info). Le niveau est la *famille* d'une ligne et non une sévérité : c'est ce qui permet d'isoler « qu'est-ce qu'on lui a refusé ? » d'un seul choix | aucune page — l'activité d'un agent ne se lisait que dans le fil global, tous agents confondus |

L'**activation/désactivation** et le **contrôle de capacité** (**+ / −**
instances, EF-21) se règlent dans **Paramètres › Agents & capacité** ; le tableau
de bord en donne le compte et y renvoie.

**Ces écrans sont cadrés par le projet actif comme les autres** (#1038, §2.0) — et c'est le
renversement de #281, qui en faisait les seuls écrans transverses du produit au motif qu'un agent
était une ressource du **poste**. Un agent appartient à un projet : le catalogue listé, le playbook
édité, la politique d'autorisations écrite, le pool MCP activé et la capacité réglée sont ceux du
projet ouvert. Côté client, une seule ligne le tient : chaque route de configuration passe par
`cadreProjet` (`apps/web/lib/api.ts`), qui y pose le projet actif.

Le **cadre porte sur l'appartenance, pas sur l'activité**. Les compteurs d'une carte — occupé,
tâches traitées, coût cumulé — restent ceux que la projection a vus : la question « qu'a fait cet
agent **ici** ? » se pose aux tâches du projet, pas au parc. La tuile « Agents » du tableau de bord
garde donc son décompte dérivé des tâches, et cesse simplement de nommer le parc comme partagé.

⚠ **Chaque moitié vient d'où elle est vraie** (#1101, réserve C4 du bouclage du 2026-09-21).
L'appartenance et la capacité viennent du **disque** — le catalogue du projet et ses réglages
d'instances ; l'activité vient de la **projection**, qui est seule à la connaître. Cadrer une vue
n'est donc pas la filtrer : `GET /api/agents?projet=<id>` la dérive (`ControlTowerState.equipe`),
là où elle retenait d'abord les lignes de la projection dont le nom était au catalogue. Ce filtre
lisait l'appartenance au mauvais endroit, et le prix se voyait à l'écran : la projection repartant
vide à chaque redémarrage de l'API (le catalogue de la racine est vide depuis #1042), une équipe
validée disparaissait de *Paramètres › Agents & capacité*, et y portait entre-temps une instance là
où son projet en avait rangé deux. Le **routage**, lui, lisait déjà la capacité du projet — c'était
bien la vue qui mentait. `POST /api/agents/{nom}/capacite?projet=<id>` cherche son agent dans le
**même** parc : réglable est exactement ce qui est montré.

⚠ **Ce que le cadre ne décide pas encore** : quel agent de l'équipe prend quelle tâche. Ce routage
est le lot #1041 ; #1038 garantit que les agents d'un projet sont **candidats**, et que les cinq
réglages que l'écran édite sont ceux que l'exécution lira.

✅ **Un projet naît sans agent** depuis #1042 : les cinq fiches du code ne sont plus au catalogue
effectif, ce sont des **gabarits de rôle** (`GABARITS_DU_CODE`) que l'analyse d'équipe consulte et
que personne n'instancie. `GET /api/catalogue?projet=<id>` et `GET /api/agents?projet=<id>` rendent
donc une liste **vide** sur un projet qu'on vient de créer ou d'importer, et une tâche de ce projet
reste « à assigner » tant que son équipe n'a pas été validée (#1040) — un fait à montrer, pas à
combler. Les gabarits, eux, se lisent et se règlent au niveau gabarit (`/api/catalogue` sans
`?projet=`), où leur playbook reste éditable.

#### 2.3.1 Fournisseur, modèle, effort — une chaîne, pas trois champs (#253, #255)

Les réglages de modèle d'un agent sont **trois** depuis #253 — le troisième,
l'**effort**, était jusque-là un réglage d'exécution — et ils forment une
**chaîne de dépendances** que l'écran tient : le fournisseur borne le modèle, le
modèle décide de l'effort. L'objectif du lot tient en une phrase : *on ne peut
plus composer une configuration qui n'existe pas*.

- **Le fournisseur** se choisit dans une liste fermée sur le registre
  (`GET /api/fournisseurs`, §6.4bis), plus l'option « défaut de l'exécution » —
  qui est un choix légitime et non un trou : l'agent suit alors le **fournisseur par
  défaut du poste**, choisi et éprouvé dans *Paramètres › Fournisseurs* (§6.4quater,
  #1609).
- **Ce que le fournisseur choisi sait faire d'un agent** se dit sous les champs,
  dès qu'un fournisseur est nommé (#1757), lu sur sa fiche (`outille`) : un
  fournisseur outillé sait faire agir un agent dans le projet (fichiers, commandes,
  serveurs MCP) ; un fournisseur sans outils porte le badge « Conversation
  seulement » des Paramètres et la phrase qui dit qu'il ne lit ni n'écrit les
  fichiers du projet. La phrase parle du **fournisseur**, jamais de ce que fera le
  run : quel fournisseur exécute l'agent et ce que devient une tâche d'action sur un
  fournisseur sans outils se décident à l'exécution (#1758, #1759). Le champ
  `images` de la fiche n'y figure pas : aucune image n'est montrée à un agent. Rien
  ne s'affiche sur « défaut de l'exécution », que la carte des Paramètres décrit.
- **Le modèle** n'offre que la gamme du fournisseur retenu. Une gamme **fermée**
  (`modeles_libres: false`) donne un `<select>` ; une gamme **libre** — le cas de
  Claude, dont la liste propose sans interdire — donne un champ de saisie à
  suggestions, si bien qu'un modèle plus récent que le registre reste nommable.
  Changer de fournisseur **invalide visiblement** un modèle devenu impossible :
  le champ se vide et le dit, plutôt que de garder une valeur que rien ne sert.
- **L'effort** n'apparaît que si le modèle en admet. Une liste `efforts` vide est
  une réponse à part entière — « ce modèle ne se règle pas en effort » — et non
  « on ne sait pas ; un modèle **hors gamme** n'annonce rien, donc n'ouvre pas le
  champ : supposer serait le seul moyen d'envoyer un réglage qu'un endpoint
  refuserait.

Le poste est la **seconde colonne** de cette lecture (#487) : la même ligne dit
ce que Maestro **sait faire** (le registre) et ce que ce poste-ci **a déjà** (la
sonde), sans jamais proposer ce qui n'est pas supporté. Ce que la sonde ne peut
pas savoir est écrit à l'écran, rattaché aux deux champs concernés.

Rien de tout cela n'est recopié dans le front : inscrire un fournisseur au
registre suffit à le faire apparaître, avec sa gamme et ses efforts.

Ajouter une facette à un agent se fait dans `apps/web/lib/agents.ts` : la barre
d'onglets, les cartes de la liste et la route dynamique la lisent toutes.

### 2.4 🔬 Exécutions & traces

- Liste des runs (filtrable par agent/tâche/statut).
- **Trace détaillée** d'un run : étapes, outils appelés, entrées/sorties, tokens, coût, durée, erreurs (EF-22).
- Rejouer / relancer un run.
- Lien vers la trace correspondante dans Langfuse.

**Piloter un run sans quitter l'écran** (#185, livré) : lancement, suivi et
annulation passent par les routes `/api/executions` dont le contrat est figé en
§6.1. Le lancement rend la main **tout de suite** — le run part en arrière-plan et
son `run_id` est connu avant qu'il ne produise quoi que ce soit —, ce qui permet
d'afficher le run « en cours » puis de le suivre par le flux temps réel habituel.
Un run **publié par un autre process** (`maestro-run --publier`, worker #41) est
listé au même titre : le suivi lit la projection, il ne distingue pas l'origine.

⚠ **« Sans quitter l'écran » n'a été vrai de l'annulation qu'à partir de #467** (§2.4.5).
La route existait depuis #185 et rien dans `apps/web/` ne l'appelait : interrompre un run
demandait un `curl`, ce qui a coûté quatre runs fantômes laissés en vol du 22 juillet au
2026-08-24. Une route servie n'est pas un geste offert, et c'est la seule leçon à en
tirer — le contrat de §6.1 ne dit rien de ce que l'interface en fait.

> ⚠ **Cette section est le seul endroit où un run est un écran, et c'est ce que le
> 2026-08-24 a changé** (revue #470,
> [docs/29 §3](./29-decision-run-objet-de-premier-plan.md)). Elle décrit un écran qui
> n'a **pas d'entrée de menu** et pas de chemin à lui, alors que le run est ce qu'on
> regarde pendant qu'il travaille. Le chantier #472 en fait un objet de premier
> plan : une entrée **« Runs »** et la liste des runs du projet actif (#474), une
> **vue par run** portant son Kanban et sa progression (#475), le tableau de bord qui
> montre l'état des runs (#476), la **pause** (#477 — elle n'existait à aucun étage,
> ni UI, ni API, ni moteur), un **journal persisté** qui survit au rechargement
> (#478, là où le fil était éphémère par construction) et un run qui
> **dit pourquoi il s'est arrêté** (#479). L'API qui porte tout cela est #473 ; le
> suivi en pipeline — graphe des tâches, checklists, branches parallèles — est le
> chantier voisin #488. **Le chantier est complet** : l'API (#473, §6.0bis), la
> liste (#474, §2.4.1), la vue d'un run (#475, §2.4.2), l'état des runs au tableau
> de bord (#476, §2.1), la pause (#477, §6.1), le journal persisté (#478, §2.8 et
> §6.2) et l'activité en direct avec sa cause d'arrêt (#479, §2.4.3) sont livrés,
> et **#480 les couvre** — c'est le lot final « tests + doc » prévu par le parent,
> les sept précédents ayant livré sans tests ([docs/10
> §5.1](./10-workflow-git.md)). Ce qui suit décrit donc un écran qui existe.

#### 2.4.1 La liste des runs du projet actif (#474) — **livré**

Une entrée de menu **« Runs »** (`/runs`) liste les runs du projet actif, **du plus
récent au plus ancien**, avec état, objectif, progression et coût. C'est la porte
qui manquait : on entrait dans un run par « Composer un objectif » et on n'y
revenait jamais — les runs passés n'étaient listés nulle part, et un run suspendu
sur son brief n'apparaissait ni au Kanban, ni dans les grands livres, ni dans le fil
d'activité, tous dérivés des tâches.

L'entrée ferme le **groupe de tête** du menu, juste après « Valider le brief » : on
compose, le Chef de projet rédige, on tranche, puis on regarde ce qui tourne. Le
haut du menu porte le travail en cours, le bas les ressources qui le servent et ce
qu'on observe après coup. Elle est déclarée **une fois**
(`apps/web/lib/navigation.ts`) : sidebar, titre de page et renvois lisent la même
liste.

**« En cours » ne veut pas dire « travaille », et c'est tout l'écran.** Un run
arrêté sur son brief, sur des questions de clarification ou sur une validation de
tâche porte le même statut qu'un run qui avance. C'est le défaut d'origine —
**53 minutes perdues le 2026-08-14** (#355) sur une attente de décision humaine
indiscernable du travail en cours. La liste sépare donc **quatre régimes**
(`apps/web/lib/execution.ts`), et l'ordre dans lequel ils sont décidés *est* la
décision :

| Régime | Ce que c'est | À l'œil |
| --- | --- | --- |
| **soldé** | `terminee`, `annulee`, `echec` — le run a rendu son verdict | badge vert / neutre / rouge, immobile |
| **interrompu** | orphelin (#348) : son hôte ne bat plus | badge rouge, la cause nommée |
| **suspendu** | il attend un humain — `en_attente_brief`, `en_attente_reponses` **ou** `en_attente_arbitrage` | fond ambré, l'attente et son ancienneté, le geste qui la lève |
| **travaille** | rien de ce qui précède | badge bleu à **pastille battante** |

Trois précisions qui expliquent la forme :

- **La troisième attente se lit sur le run, comme les deux autres** (#571). Elle ne
  s'y lisait pas : une demande de validation portait sa tâche (`tache_id`) et rien
  d'autre, le statut du run restant `en_cours` pendant qu'elle dormait, si bien que
  l'appariement passait par les tâches. Cet appariement **n'avait rien à apparier au
  moment exact où il aurait servi** — une tâche sensible est stoppée *avant* toute
  exécution, donc sa demande est publiée avant que sa tâche n'existe pour qui que ce
  soit (#568, mesuré au §2.6). Le run porte donc un statut de plus,
  `en_attente_arbitrage`, posé par la projection à la réception de la demande ; le
  régime, le badge, la ligne d'attente et son ancienneté en découlent sans que
  personne ait à savoir *laquelle* des trois attentes c'est. L'appariement **reste**,
  en second et jamais en premier : c'est le filet des demandes qui ne portent pas
  leur run — trace d'avant ce lot, producteur tiers —, et aucun appel de plus.
- **Un run qui travaille est bleu et bat ; un run terminé est vert et immobile.**
  Deux verts, dont un pulsant, auraient demandé de lire le libellé pour trancher, ce
  qu'un coup d'œil doit éviter. Le libellé est là quand même : la couleur appuie le
  sens, elle ne le porte jamais seule — et depuis #709 le badge porte un **glyphe
  d'état** à la place de sa pastille : ◉ en marche, ⏸ en pause, ⚠ en attente, ✓ fini,
  ✗ tombé. Même empreinte, une information de plus, et l'état se lit sans la couleur.
- **Un run orphelin l'emporte sur un run suspendu**, et c'est le seul arbitrage
  discutable : un orphelin arrêté sur son brief *attend* bien, mais personne ne
  recevra la réponse. Il faut le **reprendre** (#349), pas lui répondre.

**L'ordre vient du backend** (`GET /api/executions` rend ses résumés récents
d'abord, §6.1) et **la progression n'est pas recomptée** : elle arrive comptée sur
la machine à états du moteur (#473, §6.0bis). Recompter ici depuis les tâches
chargées ferait d'une barre d'avancement la mesure de sa propre pagination ;
retrier poserait une seconde règle d'ordre à tenir d'accord avec la première pour un
résultat identique. La progression est **optionnelle** dans le contrat — une trace
d'un backend antérieur n'en porte pas —, d'où le repli sur `nb_taches` : dire
« 8 tâches » sans savoir où elles en sont vaut mieux qu'une barre inventée. Et un
run **sans aucune tâche** le dit : c'est l'état normal d'un run arrêté sur son
brief, pas le symptôme d'une lecture ratée.

⚠ **La barre ne se remplit que de ce qui est ACQUIS** (#709). Jusque-là ses six
compartiments étaient des aplats pleins, si bien qu'un run à **une** tâche **en
cours** rendait une barre pleine sur toute sa largeur — soit, pour l'œil, un run
terminé, pendant que la ligne d'en dessous disait « 0/1 soldée ». Ce n'était pas une
erreur de calcul mais d'**encodage** : une barre déterminée affirme un pourcentage
*achevé*, et la nôtre remplissait cet espace-là avec ce qui ne l'est pas. Elle disait
d'ailleurs déjà la vérité au lecteur d'écran — `aria-valuenow` vaut `soldees` — et la
mentait à l'œil ; le correctif aligne l'œil sur l'ARIA plutôt que d'inventer une
sémantique. Trois régimes désormais : **plein** pour l'acquis (terminées, échecs, qui
ne bougeront plus), **teinté et hachuré** pour ce qui est en vol (en cours, bloquées,
autres — la *forme* fait ce que la teinte ne peut pas faire seule), et **rien** pour
ce qui reste à faire, qui est la piste. Une barre pleine redevient synonyme de fini.
Les hachures sont **statiques** : une bande animée aurait dit la même chose en mettant
vingt lignes de la liste en mouvement.

**Et la carte dit depuis combien de temps le run tourne.** Elle portait « démarré il y
a 1 h », qui situe un instant passé, et rien qui réponde à « combien de temps ? ».
Elle porte maintenant une **durée** (`formatDureeRun`) — vivante tant qu'aucune `fin`
n'est posée, figée dessus ensuite —, marquée d'un chronomètre pour ne pas se lire
comme une seconde date. « Quand » ne s'y ajoute que sur un run **soldé** : sur un run
en vol, les deux seraient le même nombre écrit deux fois ; une fois soldé, la durée ne
dit pas s'il date d'hier ou du mois dernier. Le rafraîchissement passe par l'horloge
partagée (#250, un battement de 30 s pour toute l'application) et non par une minuterie
par carte : la plus petite unité affichée est la minute.

**Vide, l'écran n'est pas une panne** (§2.1.1) : il **nomme le projet** (convention
#281), dit ce qui s'y inscrira et propose « Composer un objectif ». Une API
injoignable, elle, garde sa bannière et **rien d'autre** — conseiller « lancez un
run » à qui n'a pas de backend serait un contresens, exactement l'argument du poste
vide.

Enfin, **une carte s'ouvre** (#475) : son titre mène à la vue du run, §2.4.2. Le
chemin est dérivé de l'entrée de menu (`hrefRun`, `apps/web/lib/navigation.ts`) et
non écrit en dur — c'est la règle de #191 tenue dans l'autre sens, celui de la
fabrication : une page à segment dynamique n'a pas d'entrée à elle, elle vit **sous**
celle de sa liste. L'autre renvoi, lui, ne change pas dans son **principe** : une
**attente** mène toujours à l'écran qui porte **le geste** qui la lève — le **fil**
pour un brief ou des questions (#483, §2.7.5 — c'était « Valider le brief » jusque-là),
« Validations » pour un arbitrage de tâche —, parce que la vue d'un run le *montre*
sans le débloquer. Le jour où elle portera ces gestes, c'est la table `ATTENTES`
(`components/runs/EtatRun.tsx`) qu'il faudra changer, et elle seule — ce qui vient
d'arriver à ses deux premières lignes, et la meilleure preuve que ce point-là était
juste.

Couverture (#480) : `apps/web/tests/runs-liste.test.tsx` — les cinq régimes et
**l'ordre dans lequel ils sont décidés**, l'appariement des validations, la carte
partagée (badge, avancement, attente, cause, interruption, pause) et les quatre
états de l'écran, dont la distinction entre « vide » et « injoignable ».

#### 2.4.2 La vue d'un run — son Kanban, sa progression et son journal (#475, #478) — **livré**

`/runs/<run_id>` : la **progression** du run en tête, et **la lecture qu'on a choisie**
dessous. Ouvrir un run donne enfin son backlog — jusqu'ici le Kanban était celui du
**projet** (#248) et un run n'avait pas de vue à lui, si bien que dans un projet où
plusieurs runs se succèdent, *ce que ce run avait fait* n'était visible nulle part.

> ⚠ **Cette lecture est sextuple** : le **pipeline** (§2.4.4), le **Kanban**, la
> **frise** (§2.4.6), les **décisions** (§6.18), le **bilan** (§6.23) et le **journal**
> coexistent sous une bascule, et c'est le pipeline qui ouvre. #491 l'a rendue double,
> #516 y a ajouté la troisième position, #355 la quatrième, #1026 la cinquième, #1285
> la sixième. Tout ce que dit cette section vaut inchangé — la tête, le contenu du
> journal, l'appartenance par l'API, le pouls du shell —, seul le corps de l'écran a
> désormais six formes, dont on ne voit **qu'une** à la fois. L'arbitrage est rendu en
> §2.4.4. Depuis #1285, la tête d'un run soldé porte aussi **une ligne de bilan**, sous
> la cause, qui mène à sa lecture.

> ⚠ **Depuis #1228, cette vue ne se contente plus de montrer** (§2.4.7). Une demande de
> validation qui retient ce run s'y **tranche sur place**, dans les trois lectures où
> elle se lisait : la **tête** la porte entière, sous la barre de progression ; le nœud
> de pipeline et la carte de Kanban l'ouvrent dans un panneau. Le « Trancher → » de la
> tête, qui menait à `/validations` sans chemin de retour, n'y est plus — la table
> `ATTENTES`, elle, ne bouge pas : la liste des runs et le tableau de bord acheminent
> toujours.

**Le Kanban est réutilisé, pas réimplémenté.** C'est le composant de §2.2 :
mêmes colonnes, mêmes cartes, même **détail sur place** (#251), même réassignation.
Ce qui change est ce qu'on lui donne — les tâches de ce run — et une seule prise a été
ajoutée, `messageVide`, parce que la phrase par défaut nomme le projet (voir l'encadré
de §2.2). Il **reste** au tableau de bord jusqu'au lot 4 : ce lot ajoute une vue, il
n'en retire aucune, pour se merger seul sans écran cassé.

**L'appartenance au run vient de l'API, jamais d'un filtre local.** Les tâches sont
lues par `GET /api/taches?projet=…&run=<run_id>` (§6.0bis). Filtrer
`etatGlobal.taches` sur `Tache.run_id` aurait été la solution gratuite et elle est
**fausse** : ce champ porte le *dernier* run qui a touché la tâche, or un identifiant
de tâche est un slug engendré depuis son contenu, donc partagé entre un run et sa
**relance** (#349) — la vue d'un run y perdrait les tâches que son propre successeur a
reprises.

**La progression n'est pas recomptée** (#473) : elle arrive comptée sur la machine à
états du moteur, avec ses six compartiments et son `soldees`. La barre est la même que
celle de la liste, en format `ample` — dans une liste elle s'empile par dizaines, ici
elle est *la* réponse à « où en est-il ? ». Le badge, l'attente et l'interruption sont
eux aussi ceux de la liste (`components/runs/EtatRun.tsx`, extrait de #474 le jour où
un second écran a eu à dire la même chose) : un run lu « Brief à valider » dans la
liste et « En cours » dans sa vue serait un run dont on doute.

**Le temps réel est celui du shell — aucune seconde WebSocket.** Le shell en ouvre une
pour toute l'application et coalesce les rafales (#117/#281) ; une vue qui rouvrirait
la sienne doublerait connexions et requêtes pour un flux identique. Elle s'abonne donc
au **pouls** du shell (`ControlTower.revision`, un compteur incrémenté à chaque lecture
aboutie) et relit ses tâches à chaque battement — chargement initial, reconnexion,
rafale d'événements. Un compteur et non « le tableau `taches` a changé d'identité » :
la seconde formule marcherait aujourd'hui et cesserait sans bruit le jour où un
rechargement comparerait avant de poser son état.

Trois cas qui ne se confondent pas :

| Situation | Ce que l'écran montre |
| --- | --- |
| run **d'un autre projet**, ou identifiant inexistant | il le **dit** et renvoie à la liste — jamais un Kanban vide, qui se lirait « ce run n'a rien fait » (c'est la raison du 404 `run-inconnu`, §6.0bis) |
| run **arrêté sur son brief** | Kanban vide **expliqué** : la décomposition n'a pas eu lieu, c'est son état normal |
| **API injoignable** | la bannière, et rien d'autre |

Le run lui-même est lu dans `executions`, la liste que le shell tient déjà pour le
projet actif : elle porte tout ce que la tête affiche — statut, vitalité, progression,
coût, ancienneté de l'attente — et se met à jour d'elle-même, sans un appel de plus.
Un run qui en **reprend** un autre (#349) le dit et y mène : sans ce renvoi, le cadrage
déjà payé et les tâches du run repris seraient hors de portée depuis celui qui les
continue.

**Son journal**, enfin (#478, `components/runs/JournalRun`), **dans le dernier onglet
de la bascule** (#516) : le Kanban répond à « où en est-il ? », le journal à « qu'a-t-il
fait ? », et on ne consulte le second qu'après avoir lu le premier. Il manquait au lot 3
faute de source — le fil du shell ne contient que ce qui est passé par le WebSocket
depuis l'ouverture de la page, donc ouvrir la vue d'un run terminé la veille ne montrait
rien du tout. C'est le journal persisté au filtre `run_id` (§6.2), avec les trois mêmes
décisions que le Kanban ci-dessus et pour les mêmes raisons : appartenance lue **de
l'API**, aucune seconde WebSocket, et la **ligne d'activité n'est pas réécrite** —
`FilActivite` rend ici ce qu'il rend au tableau de bord et sur la page Journal, seuls
son titre et son vide étant nommés.

> ⚠ **Il était au pied de la vue jusqu'à #516**, hors de toute bascule, et c'est ce
> que ce ticket renverse. La raison d'origine tenait — l'ordre de lecture ci-dessus —,
> mais #491 a ensuite posé la bascule **au-dessus** de lui : rendu en dehors du
> `vue === …`, le journal s'affichait sous **les deux** lectures, donc sous le
> pipeline, qui est le défaut. Rien à l'écran ne disait qu'il n'appartenait pas à
> l'onglet ouvert, et un fil d'événements collé sous un graphe se lit comme le détail
> de ce graphe. Les deux décisions restaient justes séparément ; c'est leur
> superposition qui ne tenait plus. L'ordre de lecture, lui, est **conservé** : le
> journal ferme la rangée d'onglets, on l'atteint en dernier. Rien à changer côté
> données — le monter dans un onglet le **démonte** quand on regarde ailleurs, donc il
> se relit au retour, ce qui est le comportement voulu (le fil est repris à
> l'ouverture, il part du persisté) et non une régression à compenser par un cache.

Couverture (#480, complétée par #516) : `apps/web/tests/runs-vue.test.tsx` — la
lecture partie avec `?run=` (et non un filtre sur la carte), la relecture au **pouls**
du shell, les trois vides ci-dessus, la tête et ses renvois, le journal persisté et la
fusion avec le direct. Le journal s'y atteint **après un clic sur son onglet**, sur le
modèle du Kanban depuis #491 ; et le contrôle qui garde ce ticket n'est pas qu'il
s'affiche dans le sien, c'est qu'il **ne s'affiche pas** dans les deux autres.

#### 2.4.3 Un run dit ce qu'il fait, et pourquoi il s'est arrêté (#479) — **livré**

Deux silences, et ils n'avaient pas la même cause.

**Ce qu'il fait.** Entre `<tache>:debut` et l'issue d'une tâche, **rien** n'était
émis, quelle que soit la durée : le fournisseur consommait le flux du SDK message
par message sans rien publier — les textes dans une liste, les outils dans une
autre, **dédupliqués**, donc sans compte ni ordre — et seul le message final
déclenchait un report d'usage. Aucun écran ne pouvait y remédier : la donnée
n'existait pas. Le silence était **à la source**, et c'est là qu'il a été traité.
Le fournisseur émet désormais chaque **geste** au moment où il passe — l'outil et sa
cible (`Read · maestro/engine/loop.py`), ou le début d'un bloc de prose —, et un
régulateur les publie à **débit borné** : au plus une salve par tâche et par
fenêtre, qui **annonce son regroupement** (« 7 gestes · Read×4, Bash×3 — dernier :
… »). Republier tout tel quel noierait le bus comme le flot d'une ligne par outil
noyait la console du pilote (#240) ; une ligne qui **tairait** son regroupement se
lirait comme un geste isolé, et un observateur en conclurait que l'agent est huit
fois plus lent qu'il ne l'est. Le **premier** geste part sans attendre la fenêtre :
l'attendre recréerait au démarrage le trou qu'on vient de combler.

Ces salves empruntent le **canal existant** et n'en ouvrent aucun second : une étape
`<tache>:activite` au journal, que le pont mue en `agent.activite` rattachée à sa
tâche et à son run — comme `:relance` et `:refus-outil`. Elles **ne déplacent aucune
carte** du Kanban : la projection ne s'en sert que pour rafraîchir la dernière
activité de l'agent. Un statut à part (`activite`) et non `en_cours`, parce que le
fil habillait un `en_cours` en « dev — <titre> en cours », c'est-à-dire qu'il
redisait ce que le Kanban montre déjà **en taisant la salve**, seule information que
la ligne apporte : on aurait ajouté du trafic sans lever le silence.

**Ce qu'il dépense, pendant qu'il le dépense** (#835, lot 1/4 de #834). La salve
disait ce que l'agent *fait* ; rien ne disait ce qu'il *coûte* avant l'issue de la
tâche — `cout_usd: null` sur la carte en cours, et le total du run figé sur la fin de
la tâche précédente (mesuré le 2026-08-30 : **5,26 $ inchangés pendant 12 minutes**
d'une tâche qui consommait). La cause était en amont de l'écran : le SDK Claude ne
signalait l'usage qu'une fois, au `ResultMessage`, alors que chaque `AssistantMessage`
porte déjà le bloc `usage` de **son** appel d'API. Le fournisseur le signale désormais
**tour par tour** (tokens, dédupliqués par identifiant de message), puis le **reste**
au résultat — si bien que tours plus reste font exactement ce que le résultat seul
faisait : le total soldé n'a pas bougé d'un token, `appels`/`tours`/`outils` non plus.
Le moteur **relève** ce cumul au journal (`<tache>:usage`, à la cadence des salves, et
une fois à l'ouverture de chaque tentative), le pont le mue en `tache.usage`, et la
projection le pose sur la carte comme **coût partiel** : `cout_partiel: true` tant que
le montant est un « jusqu'ici », `false` dès que l'issue l'a soldé. Trois lectures
que la carte ne confond plus — `0` partiel, *rien consommé encore* (mesuré) ; `null`
partiel, *consommé mais pas encore tarifé* (les tokens sont dans `usage`) ; `null` non
partiel, *inconnu*. Le résumé du run (`GET /api/executions`) cumule le soldé **et** le
dernier relevé de chaque tâche en cours, et porte le même `cout_partiel`.

Trois choses à ne pas défaire. Un relevé est un **cumul**, jamais une part : il est
**émis sans être conservé** (`RunJournal.releve`), donc hors de `usage_totale`, du
grand livre et du plafond de dépense qui le relit — par construction, et non par un
filtre à retenir ; les deux lecteurs du logger qui n'en veulent pas (Langfuse, le pont)
le reconnaissent à son suffixe, qui vit avec le format de ligne
(`maestro.telemetry.journal`). Côté Control Tower, `tache.usage` est un **type à lui**
pour la même raison : les lecteurs comptables du flux (`EtatExecution.cout`, la vue
analytique) additionnent l'usage des `tache.statut` et des activités, et un cumul rangé
là compterait chaque tour autant de fois qu'il a été relevé — le grand livre reste
donc soldé seulement, seul le `cout_usd` du résumé bouge en vol. Enfin, le **coût en
vol reste inconnu tant que le fournisseur ne l'a pas tarifé** : le SDK Claude ne tarife
qu'au résultat, et la comptabilité n'évalue aucun prix (docs/09 §4.2 en donne une
grille indicative, à dessein hors du code). Ce qui bouge pendant la tâche est donc
d'abord les **tokens** ; le montant suit dès qu'un fournisseur tarife par appel, sans
qu'une ligne ne change. Une conséquence assumée : le plafond **en tokens** (#113) a
désormais prise **pendant** une tâche, au tour où il est franchi, et non plus après
qu'elle a tout dépensé. Couverture : `tests/test_usage_en_vol.py` (le critique — total
soldé identique au token près, relevé jamais compté deux fois) et, depuis #838,
[`tests/test_run_qui_travaille.py`](../tests/test_run_qui_travaille.py) — la carte d'une
tâche en vol restée `null` comme **échantillon fautif**, les trois lectures prouvées
distinctes deux à deux, le cumul du run qui bouge entre deux lectures (§6.13bis).

**Ce qui n'a jamais eu de prix** (#1280). Soldé ne veut pas dire complet. Une tâche
morte avant son résultat — session tuée par le SDK, relances épuisées, plafond
franchi en plein tour — laisse ses tokens au grand livre **sans coût**, et l'issue
soldait le relevé : le run redevenait `cout_partiel: false`. Mesuré sur le run
`3fe501fc0878` (2026-09-24) : 1,17 $ affichés « complets » pour 2 794 675 tokens, dont
2 092 911 sans prix. La mesure porte désormais la part que le coût ne couvre pas,
`StepUsage.unpriced_tokens` : **tous** les tokens d'une mesure sans coût, posé à la
construction — un fournisseur qui ne tarife pas, un tour signalé avant son résultat
ou une ligne de journal plus ancienne le disent sans rien déclarer. La fusion la
**somme** (1,17 $ tarifés plus 2 M de tokens sans prix font un coût de 1,17 $ **et**
2 M de tokens non tarifés), et un seul geste la retire : le reste du `ResultMessage`
Claude, qui tarifie après coup les tours de **sa** session et d'elle seule — une
session tuée garde les siens, une relance qui aboutit ne couvre pas celle d'avant.
La projection en tire deux choses, par une seule règle (`_laisse_des_tokens_sans_cout`) :
le run reste `cout_partiel: true` dès qu'une issue a laissé des tokens sans prix, et la
carte de la tâche aussi ; l'issue **remplace** le coût de la carte, même par `null`,
au lieu de laisser le zéro mesuré d'un relevé d'ouverture (« rien consommé encore »)
sur une tâche morte qui avait consommé. Le grand livre (`/cout`) porte la part dans
chaque usage, total compris. **Aucun prix n'est inventé** : le montant reste ce qui a
été tarifé, et c'est le drapeau qui dit qu'il n'est qu'un plancher. L'écran le dit en
mots, collé au montant — « 0,21 $US · coût partiel », « coût non tarifé » sans aucun
prix — dans les lignes de faits du run et le cumul du projet (variante B, commentaire
« Variante retenue » de #1280 ; `apps/web/README.md`, « Le rendu des montants »).
Couverture : [`tests/test_cout_non_tarife.py`](../tests/test_cout_non_tarife.py), du
moteur aux routes avec un fournisseur dont la session meurt trois fois sans résultat,
et l'ancien « le partiel s'éteint » de `tests/test_usage_en_vol.py`, renversé.

**Ce qu'une tâche a vraiment consommé** (#1398). La carte d'une tâche affichait
`tokens_total` seul, et ce total additionne le contexte de **chacun** de ses tours,
cache relu compris : sur p5, `socle-nextjs` y montrait 1 845 438 tokens pour un
contexte qui n'a jamais dépassé ≈ 66 k et un coût de 1,87 $ — d'où la lecture « une
seule tâche ne devrait pas consommer autant ». La mesure distingue désormais ce qui
compte : le **contexte atteint** (`contexte_max`, le plus grand prompt d'un seul appel,
fusionné par maximum, `null` quand personne n'a mesuré d'appel isolé), le **cache
relu** et le cache écrit (`tokens_cache_lus`, `tokens_cache_ecrits`, deux **parts** de
`tokens_entree`), la sortie et le coût — tirés du bloc `usage` public de chaque appel,
jamais d'un outil interne du CLI. L'écran suit la variante C consignée sur le ticket :
la **carte** dit « contexte 16 074 tokens » à la place de l'ancien chiffre, le coût
garde sa place, et le **panneau de détail** ventile (contexte, entrée — dont relu et
écrit en cache, en retrait —, sortie, volume traité) ; un contexte inconnu ne se
fabrique pas, la carte retombe alors sur « N tokens traités ». Deux corrections de
comptabilité vont avec : la **sonde du point de contrôle** (#1304), jouée pendant la
première tâche, n'y tombe plus — elle a sa ligne au run (`sonde` dans `/cout`, « Sonde
du point de contrôle » au grand livre) ; et le **plafond en tokens** compte **hors cache
relu** (`tokens_hors_cache_lu`), ce que la saisie des bornes, leur rappel et la carte du
plafond atteint disent en toutes lettres. Prouvé sur le réel (passage du banc
20261011-081931, S2) : `creer-app-py` traite 90 585 tokens pour un contexte de 16 074,
dont 67 739 relus en cache (75 %), coût 0,23 $ ; la sonde coûte 2 403 tokens sur sa
ligne. Couverture : [`tests/test_contexte_et_cache.py`](../tests/test_contexte_et_cache.py)
et `apps/web/tests/consommation-tache.test.tsx`.

**Pourquoi il s'est arrêté.** Un run soldé en échec porte désormais sa **cause
nommée**, lue à l'identique dans la liste (§2.4.1) et dans la vue (`LigneCause`,
montée aux deux endroits). Le moteur les connaissait — plafond de tours (#91),
plafond de dépense, hôte qui ne démarre pas (#443), annulation — mais trois
appelants recopiaient `TypeErreur : message`, si bien que la liste disait « Échec »
à des pannes qui ne se réparent pas de la même façon. Les cinq codes et leur
libellé sont en §6.1 ; deux choses à ne pas défaire, parce qu'elles étaient le
contenu de la décision :

- la cause vient **en plus** du détail, jamais à sa place — le code dit *de quoi il
  s'agit*, le détail *ce qui s'est passé* ; un code que l'écran ne sait pas nommer
  ne rend **aucune** ligne plutôt qu'un identifiant brut ;
- **aucune cause ne se reconnaît au texte** (#1543, docs/44). La limite d'usage du
  fournisseur l'était, faute de type : un motif repris de `scripts/orchestrate/run.sh`
  cherché dans le message de l'erreur, qui n'a pas reconnu « You've hit your session
  limit » le 2026-10-15 — la tâche s'est soldée en échec, et le run avec elle
  (docs/51 § 4.2). Chaque adaptateur mue désormais son signal natif en
  `LimiteUsageAtteinte` : l'événement typé du flux du CLI (`rate_limit_event` au
  statut `rejected`, jamais `allowed`, qui ne fait que rapporter la fenêtre — le piège
  de #203), l'erreur typée d'un message de l'assistant, le statut 429 d'un endpoint.
  Et la limite n'arrête plus le run : elle le **met en pause** (§2.4.3 bis).

Le classement ne lit que des types : un plafond de tours dont le message citerait
« rate limit » reste un plafond de tours, ce que le moteur *sait* l'emportant sur ce
qu'un message *suggère*.

#### 2.4.3 bis À la limite d'usage, le run se met en pause (#1543) — **livré**

Une tâche que le fournisseur coupe par sa limite d'usage ne fait plus échouer son run.
Le run se met **en pause** — l'ordre de pause de #477, posé par
`maestro.controltower.limite.AttenteLimiteControlTower` —, et le résumé dit pourquoi
et jusqu'à quand : `pause_cause` vaut `limite_usage`, `reprise_a` l'heure que le
fournisseur a donnée (ISO 8601, `null` quand il ne l'a pas dite). Le statut ne bouge
pas (`en_cours`) ; aucune tâche neuve ne part pendant la pause. Le fil la dit en mots
(« en pause depuis 10:02 — limite d'usage du fournisseur, reprise prévue à 12:00 »).

**À l'heure dite, le run reprend de lui-même** ; d'ici là, « Reprendre » le reprend
aussi. La tâche coupée repart **dans sa session** : le fournisseur la rouvre par
l'identifiant que Maestro lui avait donné (`SessionAgent`, #1513), contexte intact,
dans son espace de travail resté ouvert, et l'agent n'y reçoit que la note de reprise.
Rien de ce qui est fait n'est refait — ni les tâches soldées, ni ce que celle-ci avait
écrit. Trois règles à ne pas défaire :

- **une attente par run** (`maestro.engine.limite.RendezVousLimite`), que toutes les
  tâches coupées rejoignent, et la meilleure information l'emporte — une heure connue
  remplace une attente aveugle (la règle de #291) ;
- **rien n'est inventé** : sans heure de reprise (un solde épuisé), ou avec une heure
  déjà passée, le run attend « Reprendre » — aucun palier de quelques minutes ;
- **la pause d'une personne n'est jamais levée par le reset** : la tâche coupée
  reprend (une pause laisse finir ce qui est en vol), le run attend « Reprendre ».

Sans Control Tower pour tenir la pause, la tâche échoue sur sa limite, nommée par son
type (`limite_usage`), comme avant. Couverture :
[`tests/test_limite_usage.py`](../tests/test_limite_usage.py) — l'adaptateur sur les
signaux typés du CLI, le runtime qui rouvre la session, le rendez-vous, l'attente de
la Control Tower, et de bout en bout un run coupé par la limite qui finit « terminé »
au reset comme sur « Reprendre ».

Couverture (#480) : `tests/test_run_activite.py` côté Python (les cinq causes et
leur ordre, la cible d'un appel d'outil, le regroupement d'une salve, la fenêtre,
l'étape `:activite` et son passage au pont) ; `apps/web/tests/runs-liste.test.tsx`
côté écran.

#### 2.4.4 La vue pipeline — le flux d'un run, ses checklists et ses branches (#491) — **livré**

La lecture qui a motivé le chantier #488, et le **premier onglet** de la vue d'un run :
on suit un run comme on suit un pipeline GitHub Actions ou un flux n8n — l'action en cours, sa
checklist qui se coche, et à la fin de l'action la **suite** qui s'allume, avec le
**lien** qui l'y relie ; plusieurs liens quand ça part en parallèle. Elle consomme le
graphe de §6.11 et n'invente rien : `niveaux`, `niveau`/`rang`, `compartiment`,
`plat`/`profondeur`/`largeur` sont **servis**.

**L'arbitrage avec le Kanban de #475 — les vues coexistent, sous une bascule, et
le pipeline ouvre.** C'était le quatrième critère du ticket, et il se décompose en
trois décisions :

- **Elles ne se remplacent pas**, parce qu'elles ne répondent pas à la même question :
  le Kanban dit « combien dans quel état », le pipeline « quoi après quoi ». Aucune des
  deux ne se déduit de l'autre — on ne lit pas un enchaînement dans cinq colonnes, on
  ne compte pas un état dans un graphe.
- **Elles ne s'affichent jamais ensemble.** Empilées, ce serait deux fois les mêmes
  tâches sur le même écran sans que rien ne dise laquelle regarder : exactement ce que
  #488 interdit (« jamais laissé aux deux écrans de se concurrencer »). Une bascule
  n'en montre qu'une, et le geste de passer de l'une à l'autre *est* la question qu'on
  se pose.
- **Le pipeline est le défaut.** La question du Kanban est déjà à moitié répondue
  au-dessus de lui — la barre de progression compte par compartiment, mêmes couleurs,
  mêmes libellés (§2.4.2). Ouvrir dessus, c'est ouvrir sur une redondance, et faire du
  pipeline une vue qu'on n'ouvre jamais.

**La bascule a trois positions depuis #516**, le **journal** fermant la rangée. Il se
lisait jusque-là au pied de la vue, hors de toute bascule (#478) — donc sous les deux
lectures, donc sous le pipeline, qui ouvre : un fil d'événements collé à un graphe se
lit comme le détail de ce graphe. Le troisième onglet applique au journal la deuxième
décision ci-dessus, celle qui interdit l'empilement, et **conserve** ce que #478
défendait — on consulte le journal après avoir vu où en est le run —, désormais dit par
la **position** de l'onglet. Détail en §2.4.2.

**Et quatre depuis #355**, la **frise** (§2.4.6) s'insérant en **avant-dernier**. Quatre
questions, quatre onglets : « quoi après quoi », « combien dans quel état », « qui,
quand, et à qui », « qu'a-t-il fait ». La position n'est pas indifférente et c'est la
règle de #516 qui la fixe : le journal ferme toujours la rangée parce qu'il est ce qu'on
ouvre **en dernier**, quand la vue d'ensemble ne suffit plus ; la frise, elle, répond
encore à « où en est-on ? », dans le sens du temps. La distinction frise/journal est la
plus fine des quatre — les deux sont chronologiques et lisent la même source persistée —
et elle tient en deux mots : ce qu'ils **retiennent** et comment ils le **rangent**. Le
journal rend *tout* ce qu'un run a émis, du plus récent au plus ancien, en une colonne ;
la frise ne retient que deux flux et les range **par agent**, dans le sens du temps.
C'est dans cet écart que se lit le défaut qui a motivé le ticket : sur un fil, une
attente de décision humaine est une ligne parmi cent ; sur une frise, c'est un couloir
qui ne bouge plus.

**Et cinq depuis #1026**, les **décisions** (§6.18) s'insérant entre la frise et le
journal. Cinquième question : « ce qui a été décidé sans moi, et pourquoi ». Elle obéit
à la même règle de position, appliquée dans l'autre sens : les décisions sont la
**dernière vue d'ensemble**, le journal reste le recours. Et comme la frise, elles
lisent la même source persistée sans en être un filtre — elles retiennent deux familles
(ce qu'un agent a jugé sien, et l'hypothèse qu'il a prise faute de réponse) et les
rendent en colonnes fixes, là où le journal rend une phrase par événement. Le défaut
qu'elles corrigent est du même ordre : une décision tranchée seule était **consignée
puis invisible**, une ligne parmi cent, alors que l'autonomie du chantier #1019 n'est
acceptable que si elle se vérifie après coup.

Trois options **écartées**, et pourquoi. **Une route par lecture**
(`/runs/<id>/pipeline`, `…/kanban`, `…/journal`), sur le modèle des onglets d'une fiche
agent (§2.3) : le patron existe et rendrait le choix partageable par URL, mais il
coûterait un remontage complet — la tête et les autres lectures repartiraient pour un
changement qui ne change **rien** aux données, toutes portant le *même* run déjà
chargé. Le prix assumé est qu'on partage un **run**, pas la façon dont on le regarde.
**Retirer le Kanban de la vue d'un run**, l'autre branche de l'alternative de #491 :
elle laisserait sans rien les runs dont le plan n'est pas connu (`plan_connu: false` —
moteur antérieur, journal rejoué, planification en échec), où le graphe se réduit aux
tâches vues et sans aucune arête. Échanger un défaut contre un autre. **Un cache pour
garder le journal monté** hors de son onglet (#516) : le démontage est le comportement
voulu, ce fil partant du persisté et se reprenant à l'ouverture. Le raisonnement vit
dans `apps/web/lib/vuesRun.ts`, à un seul endroit.

**Les branches parallèles sont les colonnes.** Un niveau, une colonne ; les nœuds d'un
même niveau s'empilent dedans. Comme le niveau est le *plus long chemin* qui mène au
nœud et non un rang de tri (§6.11), deux tâches sans dépendance entre elles y tombent
ensemble et se lisent comme simultanées — une file les aurait mises l'une derrière
l'autre, ce que le deuxième critère interdit.

**Pourquoi les tâches passent une à une se dit à côté des chiffres (#1298).** La ligne
« 4 tâches · aucun enchaînement · 1 niveau · jusqu'à 4 de front » disait ce que le plan
**autorise** ; elle se prolonge de ce qui l'en empêche, dans les mots du moteur
(`cadence`, §6.11) : « — une tâche à la fois : projet non versionné », « — une tâche à la
fois pour « interface » : une seule instance », « — une tâche à la fois : chaque tâche
attend la précédente ». Une mention, pas une alerte : même ton que les chiffres, rien ne
bat ni ne se colore. Aucune cause, aucune mention — un projet versionné au plan large n'a
rien à expliquer, et la mention du projet disparaît dès qu'il a été versionné pendant le
run. Le **remède** ne se propose pas ici mais **dans le fil** (§2.9) : sur un projet non
versionné, le run pose au pied du fil, avec la carte d'une question (#1023, celle des
prérequis de #1181), la proposition de le **versionner** — un dépôt Git local, sans forge,
un premier commit de l'existant — avec sa raison. Le run **ne l'attend pas** : il continue
une tâche à la fois, et l'accord (le geste « Versionner le projet », le seul qui écrive
dans le projet) prend effet entre deux tâches, les suivantes partant chacune dans sa copie,
de front. « Garder tel quel », une phrase tapée, un silence jusqu'à la borne ou un run
fini avant la réponse laissent tout en l'état ; chaque issue se lit au fil d'activité du
run. La même cause entre dans les faits du run que lit le fil : à « pourquoi mes tâches
passent-elles une à une ? », il répond sur ce que le moteur a constaté.

**Les arêtes sont dessinées, pas listées.** Un `<svg>` en fond, une courbe de Bézier
par dépendance, tracée du bord **droit** de l'amont au bord **gauche** de l'aval — le
sens du flux —, mesurée sur les boîtes réelles (`getBoundingClientRect`, et non
`offsetLeft` : les colonnes sont positionnées, ce qui change leur `offsetParent`). Le
trait suit l'état de l'arête : plein et vert `franchie`, pointillé neutre `attendue`,
pointillé rose `rompue`. Survoler un nœud met **ses** arêtes en avant et estompe les
autres. Aucune dépendance de rendu de graphe n'a été ajoutée — `apps/web` tient en
trois paquets, et le précédent local du SVG à la main est `GraphiqueEvolutionCout`. Le
tracé est `aria-hidden` (un dessin n'a rien à annoncer) : les enchaînements sont
**aussi** rendus en toutes lettres, dans un `<details>` replié.

**Une flèche se lit, et ne passe sous aucune carte (#1297).** Le retour d'expérience du
2026-09-24 demandait ce que dit une flèche — « un lien logique ? une dépendance ? une
possibilité de parallélisme ? » — et en montrait une qui semblait venir d'ailleurs. Quatre
réponses :

- **Une légende des flèches, au-dessus du dessin**, sous ses chiffres : « Une flèche est une
  dépendance : la tâche où elle arrive attend le livrable de celle d'où elle part. Une
  colonne : des tâches qui peuvent tourner de front. », puis un échantillon de chaque tracé
  — *franchie : le livrable est rendu*, *en attente : pas encore rendu*, *rompue : l'amont a
  échoué, l'aval ne partira pas* —, dessiné par la même table que les arêtes. Les **trois**
  états sont toujours dits, à l'inverse de la légende des nœuds, bornée à ce que le graphe
  contient : c'est un vocabulaire de trois mots, et savoir ce que voudra dire le vert avant
  qu'il n'apparaisse est la question. Un graphe plat n'a pas de légende des flèches.
- **Une flèche survolée ou focalisée se nomme** dans une ligne **sous le cadre** : « *B*
  attend le livrable de *A* — franchie », précédée de l'échantillon de son tracé ; elle passe
  devant, les autres s'estompent. Chaque flèche a une **cible** — le même tracé, transparent
  et large — qu'on survole à la souris et qu'on atteint à la tabulation, nommée par cette
  phrase pour les lecteurs d'écran ; `Échap` la tait. La ligne garde sa hauteur du repos au
  survol, et invite au repos à survoler.
- **Une dépendance redondante** (servie par le graphe, §6.11) **pâlissait** au repos. ⚠
  **Renversé par #1393** — voir le paragraphe suivant : elle n'est plus dessinée.
- **Aucune flèche ne croise une carte.** Une arête qui saute une colonne la traverse par un
  **couloir libre** — l'intervalle entre deux cartes, ou sous la dernière —, choisi au plus
  près de la droite qui joindrait ses deux bouts ; chaque courbe reste dans sa gouttière.
  Deux flèches qui choisissent le même couloir y passent **côte à côte** (#1393), jamais
  l'une sur l'autre. C'est ce que le banc de mise en page mesure sur la vraie stack, et
  `pipeline.test.tsx` hors rendu (`lib/graphe.tracerArete`).

**Le pipeline se lit d'un coup d'œil : seules les dépendances directes sont dessinées, et un
éventail se lit d'un seul geste (#1393).** Le retour de la personne sur les runs de p5
(2026-10-01) : « les flèches créent un bordel dans l'affichage, pas besoin d'afficher toutes les
relations de dépendance, il faut surtout que ce soit lisible ». Le plan de p5 déclare neuf tâches
et dix-huit à vingt-deux enchaînements, dont cinq **redondants** (le socle vers chaque page, alors
que la charte dépend déjà du socle) : pâlis, ils restaient un écheveau. Trois réponses :

- **Une dépendance redondante n'est plus dessinée.** Elle reste **dite** : « Les N enchaînements
  en toutes lettres » les garde **toutes**, et chacune y dit pourquoi le dessin la tait (« · non
  dessinée, déjà impliquée par la chaîne via … ») ; une ligne de la légende dit combien le dessin
  en tait et où les lire (« Seules les dépendances directes sont dessinées : 5 autres, déjà
  impliquées par une chaîne, se lisent en toutes lettres sous le dessin. »). Sur le plan de p5 :
  18 enchaînements, 13 flèches. L'exemption d'accessibilité (§4) en sort renforcée : la liste
  porte strictement plus que le dessin.
- **Un éventail exact partage un tronc.** Quand des tâches d'une colonne servent **exactement** les
  mêmes tâches de la suivante — et qu'aucune de ces dernières n'attend une autre tâche de cette
  colonne —, leurs flèches partagent un trait vertical dans la gouttière : une amorce par source,
  le tronc, une arrivée fléchée par cible (`lib/graphe.troncsDesEventails`). Sur le plan de p5,
  la charte qui sert cinq pages est un peigne, plus cinq courbes ; les cinq pages qui servent les
  tests, un autre. La légende dit alors « Un tronc : chaque tâche qui y entre est attendue par
  chacune de celles qu'il dessert », sur sa propre ligne. Un recouvrement **partiel** reste en
  courbes : un trait commun à des liens qui ne se correspondent pas ferait lire une dépendance que
  le plan ne déclare pas. Une amorce porte l'état de sa source ; le tronc et ses arrivées, l'état
  commun (franchi seulement quand toutes les sources ont rendu leur livrable, rompu dès qu'une
  l'est). Une flèche qui **franchit** un tronc sans y entrer l'interrompt : le tronc s'efface sous
  elle, et rien ne la fait lire comme un de ses liens.
- **Regarder une tâche n'allume que ses flèches**, jamais le tronc entier : le tronc recule avec
  le reste, et chacune des flèches de la tâche se redessine par-dessus, par son propre tracé
  (son amorce, la portion de tronc qui relie ses deux bouts, son arrivée). Chaque flèche d'un tronc
  garde sa cible au clavier, nommée par sa phrase.

Pourquoi ces formes-là : le tronc vient de **GitHub Actions**, dont le graphe d'un run chargé fait
partager aux liens d'une colonne un trait vertical dans la gouttière, le job qui dépend de tous les
autres recevant un seul trait ; on lui laisse son tronc unique par gouttière (qui mélange des liens
qui ne se correspondent pas) et son survol qui allume le tronc entier. On laisse à **GitLab** les
deux régimes de son interrupteur « Afficher les dépendances » : allumé, il trace tout, longues
lignes comprises ; éteint (le défaut), plus rien ne dit qui attend quoi. Deux autres variantes ont
été rendues sur la vraie stack — un run réel au plan de p5 — et **écartées** par le regard neuf :
la réduction seule, en courbes (cinq courbes serrées depuis la charte restaient un écheveau), et la
réduction avec les implicites révélées au survol d'une tâche (même écheveau au repos, et un lien
ajouté qui doublait une chaîne). Le choix est consigné sur le ticket.

Pourquoi ces formes-là : la légende au-dessus vient de GitLab, qui pose sa phrase (« survolez
un job pour voir ceux dont il dépend ») au-dessus de son graphe de dépendances ; « colonne =
tâches simultanées », de GitHub Actions. Deux autres variantes ont été rendues sur la vraie
stack et **écartées** par le regard neuf : une bulle posée sur la flèche (elle recouvrait la
carte qu'elle contourne) et des en-têtes de colonne (« Niveau 1 · 2 peuvent tourner de
front », juste sur un plan large, muets sur une chaîne). Le choix est consigné sur le ticket.

**« La suite apparaît » veut dire qu'elle s'allume, pas qu'elle se crée.** Sur un plan
déclaré d'avance (#489/#490), la boîte de l'aval est là depuis le début — grise, en
retrait. Ce qui change quand l'amont termine, c'est que **toutes** ses arêtes entrantes
deviennent `franchie` : le nœud passe alors à « Prête à partir », surface pleine et
badge nommé. Un nœud **sans aucune** dépendance n'est jamais marqué ainsi : sur un plan
plat tout serait « prêt » au niveau 0, et le signal ne dirait plus rien.

**Ce qui attend un humain est teinté et immobile ; ce qui travaille bat.** C'est la
règle du badge d'un run (§2.4.1), reprise telle quelle : la pastille ne pulse que pour
ce qui avance. Le nœud en attente est le **seul** à porter une surface `attention`, et
il porte le bouton **« Trancher »**, qui ouvre la demande sur place (§2.4.7).
⚠ **Il *renvoyait* vers l'écran des validations jusqu'à #1228** (« Trancher → », même
table `ATTENTES` que la liste) : la boîte fait 16 rem, et un arbitrage ne s'y *lit* pas
— ce qui reste vrai. Ce qui était faux est qu'il fallait pour autant quitter le graphe.
⚠ L'attente d'un arbitrage se lit dans la **file des validations**, pas sur la tâche : le
moteur n'émet pas le statut `en_attente_validation` pour une validation (il ne l'émet que
pour une tâche suspendue sur un prérequis que le fil propose, #1181), et la table
partagée le rangerait de toute façon dans « en cours », à raison — la tâche est en vol.
« En vol » et « quelqu'un doit trancher » ne se ressemblent pas à l'œil, et les
confondre est le défaut d'origine du chantier (#355 : 53 minutes indiscernables d'un
travail en cours). L'appariement passe par `tachesEnAttenteDeValidation`
(`lib/execution`), la moitié amont de ce que #474 utilisait déjà pour les runs.

**Un graphe ne se lit pas s'il déborde**, et la réponse n'est pas de tout montrer plus
petit. Deux moyens : le dessin vit dans un cadre **borné qui défile chez lui** — jamais
le corps de la page —, et une bascule **cadre sur la branche courante**, c'est-à-dire
ce qui tourne (à défaut, ce qui est prêt), tout ce qui y mène et tout ce qui en
découle. Les branches **sœurs** en sortent : c'est ce qui fait gagner de la place, et
c'est assumé. Un run entièrement soldé n'a pas de branche courante — la bascule s'y
éteint plutôt que de désigner un nœud au hasard.

**Un nœud porte ce qui tient en 16 rem** : son titre, son état, son agent et son rôle,
sa checklist — la rangée de cases qui dit *combien* (#489, une case par étape, jamais
un pourcentage) plus l'étape en cours qui dit *quoi* —, son coût et sa durée. La liste
entière s'ouvre dans le **panneau de détail qui existe déjà** (#251), en croisant le
nœud avec la tâche de même identifiant ; un nœud dont la tâche n'a pas démarré reste
strictement inerte, exactement comme une carte de Kanban sans détail. La rangée de
cases et la ligne d'étape ont été **extraites** de ce panneau
(`components/EtapesTache.tsx`) le jour où un second écran a eu à dire la même chose —
même geste que `components/runs/EtatRun.tsx` en #475, et pour la même raison.

**Le direct est celui du shell**, comme partout ailleurs : le graphe n'a pas
d'événement à lui (§6.11), il se recompose à la lecture, donc `lib/useGrapheRun`
s'abonne au **pouls** (`revision`) et relit à chaque battement — un nœud qui démarre,
une étape qui se coche, un plan qui arrive.

**Et le nœud en cours vit** (#837, lot 3 de #834). Entre `en_cours` et son issue, une
boîte ne changeait pas d'un pixel pendant toute la durée de sa tâche — mesuré le
2026-08-30 sur un run réel : sur 88 s, page ouverte sur le Pipeline, 4 rafales de
lectures pour **2** mutations du DOM ; la page rechargeait bien, elle n'avait rien de
nouveau à peindre. #836 a posé la donnée (§6.11 : `activite`, le dernier geste de
l'agent et son horodatage, servi sur le nœud `en_cours` et `null` ailleurs) ; ce lot la
rend, **aux trois endroits par le même composant** (`components/SigneDeVie`) — le nœud
du pipeline, la carte du Kanban (§2.2) et l'en-tête du couloir de la frise (§2.4.6) —,
parce que le backend y sert la même valeur et qu'un signe rendu de trois façons ferait
chercher trois faits. La ligne montre le **libellé** du geste, tronqué, et son
**ancienneté** — « il y a 12 s », qui compte tout seul au pas de la **seconde**
(`lib/horloge.useHorlogeFine`, une seconde horloge partagée à côté de celle de 30 s :
le pas se déduit de la plus petite unité affichée, et à trente secondes de pas un signe
de vie mentirait sur son âge la moitié du temps). C'est l'âge qui fait le signe :
« il y a 12 s » dit *ça bouge*, « il y a 4 min » dit *ça s'est peut-être arrêté*, et
cette différence se lit sans ouvrir le Journal. Rien ne pulse de plus — le badge
« En cours » bat déjà, un compteur qui avance suffit —, et la ligne tient dans la
**place existante** (docs/30 §4) : ni bloc, ni chiffre de bandeau. Sur le pipeline la
vue ajoute **sa** réserve à celle du serveur : le signe n'apparaît que sur une boîte
dessinée « En cours », donc jamais sur une attente humaine, qui l'emporte sur le signe
comme elle l'emporte sur l'état (`lib/graphe.etatDuNoeud`) — une tâche arrêtée sur
quelqu'un ne « bouge » pas, quel qu'ait été son dernier geste. Un run soldé rend le
dessin d'avant ce lot. Le signe se regarde sur une tâche d'un vrai run qui travaille
assez longtemps pour qu'on le voie compter.
Couverture (#838) : [`apps/web/tests/signe-de-vie.test.tsx`](../apps/web/tests/signe-de-vie.test.tsx)
côté écran — détail en §6.13bis —, `tests/test_run_qui_travaille.py` côté contrat.

**Deux temps, depuis #894** (veille #868, docs/30 §4.5). Le signe disait « ça bouge »,
jamais **depuis combien de temps la tâche travaille** — la mesure qui distingue une
tâche vivante d'une tâche vivante mais **partie trop loin**. Il porte donc un second
champ, `travaille_depuis`, l'instant du passage `en_cours` (`EtatTache.debut`), joint
au geste par la propriété qui tranche déjà s'il y a un signe : les deux temps arrivent
ensemble ou pas du tout, et un couloir multi-instances (§6.11) ne peut pas montrer le
geste d'une tâche avec l'ancienneté d'une autre. Il ne pouvait pas se lire ailleurs —
`horodatage` est le **dernier** changement d'état (une relance le repousse) et
`usage.duree_ms` n'existe qu'à l'issue, un relevé en cours (#835) portant tokens et
coût mais aucune durée. Côté écran, la valeur se pose dans la **place existante** :
la ligne chrono du nœud et de la carte, celle qui montre la durée de la tâche une
fois soldée (`duree_execution_ms` depuis #989, §2.4.4) — les deux durées ne
coexistent jamais —, et, faute d'une telle
ligne dans un en-tête de couloir, sur la ligne du signe elle-même. Elle se lit
« depuis 6 min » (`formatAttente`) et non « il y a 6 min » : *situer un fait passé* et
*mesurer une attente qui dure* sont deux questions, et les fondre reperdrait la
distinction que le ticket a posée. Le geste porte en outre son **horodatage absolu en
`title`** — « il y a 4 min » ne dit pas *de quand*.

Deux notes de lecture, jamais confondues : `plan_connu: false` dit que le run n'a pas
publié son plan (nœuds reconstruits, aucune arête connue) ; `plat: true` qu'il n'a
déclaré aucune dépendance — un graphe normal, et le cas le plus courant. La première
recouvre la seconde, donc elle l'emporte.

Vérification : [`apps/web/tests/pipeline.test.tsx`](../apps/web/tests/pipeline.test.tsx)
(#492) porte la couverture, en trois étages qui ne se gardent pas de la même façon — les
règles hors JSX (`lib/graphe`, `lib/vuesRun` : l'ordre des questions *est* la décision),
la checklist rendue (`components/EtapesTache`), puis la vue montée dans `VueRun` : le nœud
en cours, l'étape qui se coche au battement suivant, l'arête qui s'allume, l'attente
humaine qui ne se lit plus « en cours ». L'**ordre des trois onglets** s'y garde aussi
(#516) : il porte l'ordre de lecture — le flux, l'inventaire, puis le récit —, donc une
permutation n'est pas un détail de présentation. `apps/web/tests/runs-vue.test.tsx` garde
en plus quatre traits depuis #491, et l'y laisser est voulu : ce sont ceux qui tombent si
la **bascule** cesse d'ouvrir sur le pipeline, ce que la suite dédiée ne verrait pas —
plus, depuis #516, le contrôle que le **journal ne déborde pas de son onglet**. La
**géométrie**, elle, ne se teste pas en jsdom — les rectangles y sont tous nuls, donc
aucune courbe n'y est tracée : elle a été mesurée au skill `/banc-mise-en-page` sur la
démo, à 1280×800, 1280×500 et 375×667, clair et sombre — rien d'inatteignable, aucun
débordement horizontal, aucun rogneur.

#### 2.4.5 Interrompre un run depuis la Control Tower (#467) — **livré**

L'API sert `POST /api/executions/{run_id}/annuler` depuis **#185** ; l'UI ne l'appelait
**jamais** — le mot n'apparaissait dans `apps/web/` que dans un commentaire de types et
dans un test de brief. Interrompre un run demandait donc de sortir de l'outil et de
lancer un `curl`, ce qu'il a fallu faire le **2026-08-24** pour solder quatre runs
fantômes qui traînaient depuis le 22 juillet. Le trou est d'autant plus visible depuis
#446, où l'hôte détaché est le défaut : un run **survit** à l'arrêt de l'API, donc fermer
le navigateur ne l'arrête pas. Le seul geste qui interrompt un run était précisément celui
que l'interface n'offrait pas. (Depuis #486, `start.sh --stop` en est un second — mais
c'est un arrêt **de Maestro**, pas d'un run choisi : il les solde **tous**.)

Le bouton vit avec les autres gestes d'un run (`GestesRun`,
`components/runs/EtatRun.tsx`), donc **dans la liste (§2.4.1) comme dans la vue
(§2.4.2)** — la brique partagée depuis #475, pour que le même run se lise et se pilote
pareil des deux côtés. La rangée va **du plus doux au plus définitif** : mettre en pause,
puis interrompre. Les empiler laisserait croire à deux décisions séparées, alors qu'on
les choisit l'une contre l'autre — « je le reprends dans dix minutes » ou « je perds ce
qu'il fait » —, et l'ordre met le geste destructeur ailleurs que sous le curseur.

Trois choses qui font la forme :

- **Il ne se propose que sur un run non soldé** (`peutEtreInterrompu` : `!estSolde`, la
  règle de la route à l'écran). Un run qui a rendu son verdict recevrait un `409` :
  l'interface n'a pas à poser une question dont elle connaît déjà le refus.
- ⚠ **L'orphelin en fait partie**, et c'est la divergence assumée avec la pause
  (`peutEtreSuspendu`, §6.1). Celle-ci l'écarte parce que personne ne recevrait l'ordre ;
  l'annulation n'a **pas besoin qu'il soit reçu** — l'attente est bornée côté API
  (`DELAI_ANNULATION_S`), un hôte qui ne répond plus ne suspend pas la requête et le run
  est soldé de toute façon. Les exclure ici mettrait hors de portée de l'interface
  exactement les runs qu'aucun autre geste n'éteint : les quatre fantômes du 22 juillet.
  Un run **en pause** s'annule aussi — la pause n'est pas une issue, seulement un robinet
  fermé.
- **Il s'arme avant de partir.** Les tâches en vol sont tuées là où elles en sont et
  perdent leur travail : la confirmation est une exigence du geste, pas une politesse. Le
  patron est celui du dépôt (`ListeProjets`, `EditeurAgent`) — deux boutons en place
  (« Confirmer l'interruption » / « Laisser tourner ») plutôt qu'un `window.confirm`, que
  jsdom ne rend pas, que chaque navigateur habille à sa façon et qui n'a jamais la place
  de dire *ce qu'on perd*. La phrase qui le dit **n'apparaît qu'armé** : sur une liste de
  vingt runs, l'afficher d'office rendrait l'avertissement invisible à force d'être
  partout.

Le refus de l'API se lit **sous le bouton**, jamais deviné — le `409` qu'on ne peut pas
prévoir est celui du run qui s'est soldé entre l'affichage et le clic —, et il
**désarme** : recliquer sur une confirmation qu'on vient de voir refuser rendrait le même
refus. Au succès, en revanche, rien ne se réarme : contrairement à la pause, dont le
geste inverse reste à portée, il n'y a pas de moitié inverse — le run est soldé, le badge
bascule sur « Annulée » au rechargement et le bouton disparaît de lui-même. Ce
rechargement direct (`interrompreRun`, `lib/useControlTower`) n'est pas un confort : sur
un run **orphelin**, dont l'hôte ne parle plus, c'est le seul chemin — le WebSocket
n'émettra plus rien pour ce run.

⚠ **Ce que ce lot ne fait pas** : tant que l'annulation ne solde pas les tâches ni les
agents (#466), l'écran peut afficher du travail en cours après coup. Les deux tickets
sont mergeables séparément ; le bouton est honnête sur le **run**, pas encore sur tout ce
qu'il traînait.

Couverture : `apps/web/tests/runs-liste.test.tsx` — `peutEtreInterrompu` sur les quatre
états en vol et les trois issues, la divergence avec `peutEtreSuspendu` sur l'orphelin,
le premier clic qui n'envoie rien, la phrase qui ne paraît qu'armée, le refus affiché et
désarmé, et la rangée `GestesRun` dans ses quatre configurations.

#### 2.4.6 La frise d'activité — ce que les agents font et se disent (#355) — **livré**

Le **troisième onglet** de la vue d'un run (§2.4.4), et la lecture qui manquait : pendant
un run, on ne voyait pas ce qui se passe. Deux compteurs — tâches traitées, agents actifs
—, puis le rapport à la fin ; entre les deux, **une attente de décision humaine était
indiscernable d'un travail en cours**. Ce n'est pas une crainte : 53 minutes ont été
perdues ainsi le 14 août, sans qu'aucun écran ne le dise.

Elle consomme la frise de §6.13 et **n'invente rien** : le tri, le couloir de chaque
entrée et le statut résolu sont servis. Elle ne prend d'ailleurs ni les tâches ni les
validations que la vue a déjà en main — c'est la différence avec le pipeline, qui
redéduit « ce nœud attend-il un humain ? » de la file des validations. Ici la réponse a
**une seule source**, et deux règles à tenir d'accord n'auraient servi à rien.

**Un tableau, et c'en est vraiment un.** Une frise en couloirs est un croisement à deux
entrées — le **temps** en lignes, les **agents** en colonnes —, et c'est exactement ce
qu'un `<table>` décrit. Le gain n'est pas cosmétique : l'association `<th scope="col">`
fait que **chaque entrée porte son agent** (premier critère) sans qu'on le réécrive sur
chaque carte, et un lecteur d'écran annonce la colonne en entrant dans la cellule. Une
grille de `<div>` aurait dessiné la même chose en perdant ce qui la rend lisible. Le
tableau défile **dans son propre conteneur** : un run à six agents ne fait pas déborder
la page.

**Les trois états, à l'œil et sans ouvrir de détail** — le troisième critère, celui qui a
motivé le ticket. Une tâche **en cours**, une tâche **bloquée** et une tâche **en attente
d'un humain** portent trois badges distincts, et la carte de la troisième est la seule
**teintée** : le pipeline n'accorde sa seule teinte qu'à l'attente humaine, et `fondDe`
au seul régime suspendu d'un run — teinter davantage reviendrait à ne rien signaler. Une
**légende** nomme les trois côte à côte, et elle n'est pas décorative : « bloquée » et
« en attente d'un humain » se ressemblent en ceci qu'aucune des deux n'avance, et c'est
précisément la confusion à lever.

| statut | ton | ce qu'il dit |
| --- | --- | --- |
| `en_cours` | `info`, pastille qui bat | la tâche travaille |
| `en_attente_validation` | `attention`, **carte teintée** | elle attend un geste humain (§6.13) |
| `bloquee` | `accent` | elle ne partira pas — une dépendance a manqué (#43) |
| `terminee` / `echec` | `positif` / `alerte` | l'issue |
| `approuve` / `refuse` | `positif` / `alerte` | l'issue d'une validation |
| *(aucun)* | `neutre` | un **message** inter-agents — il n'a pas de statut de tâche |

C'est un **cinquième** tableau d'apparence, et le dépôt en compte déjà quatre (colonne de
Kanban, nœud de pipeline, segment de barre, badge de run) — chacun pour un motif écrit.
Celui-ci a le sien : sa **population n'est pas la même**. La frise range des *entrées* et
non des tâches, donc elle rencontre deux choses qu'aucun des quatre autres ne rencontre —
un message, qui n'a pas de statut du tout, et l'issue d'une validation ; et elle a une
contrainte à elle, garantir que les trois états ci-dessus se distinguent. Les tons des
états **partagés** sont repris à l'identique du pipeline : une tâche lue « bloquée » en
violet sur un onglet et en rouge sur l'autre serait une tâche dont on doute.

**Le couloir « Sans agent » s'explique là où il apparaît.** Il recueille ce qu'aucun
agent ne porte — et la cause n'est pas devinable : le moteur consigne un tiret sur une
tâche **jamais routée**. Une ligne sous le tableau le dit, faute de quoi ce couloir se
lirait comme un défaut d'affichage, alors qu'il est le couloir des tâches bloquées.

**La borne se dit.** Quand la frise est tronquée (§6.13), l'écran annonce combien
d'entrées sur combien et renvoie à l'onglet Journal, qui porte l'historique complet —
« ce qui ne tient dans aucune des trois places est une ligne avec un renvoi »
(docs/30 §4).

**Le couloir qui travaille le dit dans son en-tête** (#837). Le tri ci-dessus a un
coût, mesuré par #836 : ~220 lignes de journal, **3** sur la frise, et pas un pixel qui
bouge pendant les douze minutes d'une tâche. Le remède n'est pas d'ouvrir
`agent.activite` — la raison de l'écarter tient — mais l'**attribut** que §6.13 a donné
au couloir : `activite`, le dernier geste de l'agent sur une tâche qui travaille, `null`
sinon. L'en-tête le rend sous le nom et le rôle, par le même composant que le nœud du
pipeline et la carte du Kanban (§2.4.4), borné en largeur pour qu'une cellule ne
s'élargisse pas jusqu'au libellé entier. Jamais une entrée : `entrees` ne change pas,
le tri non plus, et un couloir arrêté est l'en-tête d'avant.

Couverture : [`apps/web/tests/frise.test.tsx`](../apps/web/tests/frise.test.tsx) — les
deux flux en lignes successives, l'objet qui ne se répète pas quand il redit le titre, le
front qui **n'invente aucun ordre** (une frise servie à l'envers est rendue telle quelle),
le rangement prouvé par l'**indice de cellule** et non par la présence du texte, le repli
et son explication, l'invariant « aucune entrée perdue » vérifié ligne par ligne, les
trois états côte à côte, la légende, la borne annoncée, et l'onglet inséré avant le
journal — qui ferme toujours la rangée.

#### 2.4.7 Trancher depuis la vue d'un run, quelle qu'elle soit (#1228) — **livré**

Retour d'usage du 2026-09-22 : *« Si je suis par exemple dans la page run pipeline et que
je dois trancher, ça me redirige vers la page validation et je ne sais pas comment revenir
directement sur le run pipeline. »* La page d'un run n'offrait **aucun geste de
décision** : la tête, le nœud de pipeline et la carte de Kanban menaient tous les trois
à `/validations`, d'où rien ne ramenait. On ne tranchait sur place qu'au tableau de bord
et dans la cloche.

**Une demande se tranche là où on la voit, et l'on y reste.** Trois surfaces, un seul
mécanisme :

| Surface | Ce qu'elle porte |
| --- | --- |
| la **tête** du run (§2.4.2) | les demandes de ce run, **entières**, sous la barre de progression : on lit l'acte et on décide sans rien ouvrir |
| le **nœud** de pipeline (§2.4.4) | un bouton « Trancher » qui ouvre la demande dans un panneau |
| la **carte** du Kanban (§2.2, §2.4.2) | le même bouton, le même panneau |

**La carte est celle du produit, et il n'y en a plus qu'une**
(`apps/web/components/CarteValidation.tsx`). Elle était écrite deux fois — en plein dans
`PanneauValidations`, en resserré dans la cloche —, et les deux ne disaient pas la même
chose du même acte : la compacte affichait le **titre de la tâche** là où la pleine met
l'**acte** en tête depuis #573, c'est-à-dire « Rédiger le README » au-dessus d'un
`rm -rf`. La cloche y gagne donc l'acte, ses arguments, son diff et le **motif** du refus,
qu'elle n'avait pas. Seule une **densité** change d'une surface à l'autre ; #1183
montera la même dans le fil.

**Le panneau est celui du socle.** Un nœud fait 16 rem et une carte de Kanban 11 rem :
aucun des deux n'a la place d'un diff et d'un champ de motif — la prémisse qui faisait
renvoyer ailleurs, et qui n'a pas changé. Ce qui a changé est la conclusion : le produit
sait déjà montrer ce qui ne tient pas dans une carte **sans la quitter** (le détail d'une
tâche, #251, §2.2). Le geste ouvre donc le même tiroir modal, avec la carte dedans. La
veille du ticket l'a retrouvé dehors : GitHub Actions ouvre « Review deployments » en
pop-up **sur la page du run**, GitLab ouvre l'approbation depuis le **badge** qui dit que
ça attend — et les deux gardent un commentaire facultatif.

**Rien ne referme le panneau : il se démonte avec sa demande.** Une demande tranchée
quitte la file au pouls suivant du shell, la carte disparaît, le panneau avec elle. C'est
ce qui fait que « la tâche qui attendait repart sous les yeux » sans qu'aucun code ne
l'orchestre.

**Aucun geste n'abandonne plus personne** (second critère). La page d'un run ne porte plus
un seul lien nu vers `/validations` : le seul qui y mène encore — la file entière et
l'historique, depuis la tête — emmène **d'où l'on vient** (`?retour=`), et l'écran
d'arrivée le rend en tête. Le retour porte le run **et la lecture ouverte** (`?vue=`),
sans quoi revenir rouvrirait le pipeline à qui lisait le Kanban. ⚠ Ce paramètre n'est
**pas** la route par lecture que §2.4.4 a écartée : rien ne l'écrit en changeant d'onglet,
il n'a qu'un appelant, et une valeur inconnue retombe sur le pipeline. Le `retour` est
lui-même vérifié comme une entrée non maîtrisée — un chemin interne, jamais un `//ailleurs`
ni un `https://` —, et refusé **en silence** : un paramètre d'URL est la seule entrée de
l'interface que personne du produit n'a écrite.

**Ce qui ne bouge pas.** La page `/validations` reste servie, file et historique (§2.6).
La table `ATTENTES` (`components/runs/EtatRun`) n'est pas touchée : la liste des runs et
le tableau de bord acheminent toujours vers elle — c'est la **tête d'un run** qui demande
à ne plus acheminer, parce qu'elle porte désormais le geste. Et l'arbitrage des actes
reste humain ([docs/32](./32-decision-arbitrage-des-actes.md)).

Couverture :
[`apps/web/tests/arbitrage-sur-place.test.tsx`](../apps/web/tests/arbitrage-sur-place.test.tsx)
— la décision rendue depuis les trois surfaces (approbation, refus motivé, et l'appel
exact qui part), le panneau qui n'est pas une navigation, Échap qui le referme en
laissant la lecture ouverte, le détail de tâche qui ne s'ouvre pas par-dessus, la demande
tranchée qui emporte le geste, l'absence de tout lien nu, le retour et sa lecture, le
refus silencieux d'un retour externe, et la cloche montée sur la carte du produit. Le
renversement lui-même est gardé là où il se défait :
[`pipeline.test.tsx`](../apps/web/tests/pipeline.test.tsx) et
[`attente-humaine-kanban.test.tsx`](../apps/web/tests/attente-humaine-kanban.test.tsx)
exigent un **bouton** et refusent le lien.

### 2.5 💰 Coûts & analytics

- Coût par agent / par projet / par jour, sur une **période sélectionnable** :
  total, évolution dans le temps, répartition par agent, détail par tâche et par
  exécution.
- **Grand livre par exécution** (#58) — le détail ligne à ligne (part de
  planification, coût par tâche, agrégat du run), rangé ici par #191 sous les
  agrégats qui le résument. Il ne dépend pas du filtre de période, d'où sa place
  à part sur la page.
- Une tâche issue d'un **ticket externe** porte le lien vers ce ticket, dans le
  Kanban comme dans les deux tables de coûts (#192). Seules les URL `http`/`https`
  sont suivies : la référence vient du flux, un `href` non filtré exécuterait du
  code. Une URL non suivable s'affiche en **texte**, jamais en lien mort.
- Débit (tâches/heure), taux de réussite, durée moyenne.
- **Plafonds de budget** et alertes configurables.

« Coût **par projet** » n'est plus une colonne mais le **cadre** de la page (#281, §2.0) : les deux
sources — agrégats de période et grands livres — portent la même portée, si bien qu'elles ne
peuvent pas se contredire. Un total de période inférieur à la somme des grands livres se lirait
comme un bug là où ce ne serait qu'un mélange de périmètres. Et quand la période ne rend rien, la
page **le dit avec le nom du projet** : les compteurs à zéro restent (« 0 $ » est une réponse) mais
les tables s'effacent, et l'écran passerait sinon pour à moitié chargé.

⚠ **La disposition a changé le 2026-08-26** (#539, règle des trois places, §4). Rien n'a été
retiré ; chaque élément a changé de place, l'écran comptant **cinq** blocs de plein format pour un
plafond de trois :

| Ce qui est affiché | Où c'est, depuis #539 |
|---|---|
| Coût total, tokens, appels, exécutions | **bandeau de tête** — 4 chiffres, le plafond exact |
| Évolution du coût | bloc de corps 1 |
| Détail par tâche **et** par exécution | bloc de corps 2 — **un** bloc, « Détail de la période », dont les deux tables sont un **second niveau** (une bascule d'onglets, la même que les lectures d'un run, §2.4.2) |
| Grand livre par exécution (#58) | bloc de corps 3 — toujours **à part**, la période ne le bornant pas |
| Répartition par agent | **colonne de propriétés** — une ventilation de la période, pas un sujet à elle |

Le filtre de période, lui, n'occupe aucune des trois places : c'est le réglage de tout l'écran, il
reste en tête de page au-dessus de ce qu'il borne.

#### 2.5.0 L'orchestration n'est pas une part d'agent (#1028) — **livré**

Trois écrans ne comptaient pas le même parc (constat **C13** du [retex du
2026-09-11](./retex/2026-09-11-premiere-session-utilisateur.md)) : le tableau de bord annonçait
« **6** agent(s) du poste », `/agents` en listait **5**, et cette page donnait **21 %** de la
dépense à `orchestrateur` **comme à un agent**. Une seule cause : `GET /api/agents` ouvrait une
fiche à tout acteur vu au journal, l'orchestrateur compris, là où `/agents` lit le **catalogue des
exécutants** — qui l'exclut en toutes lettres.

**La question de fond était déjà tranchée**, et ce ticket n'a fait que l'appliquer aux trois écrans
à la fois : l'orchestrateur **n'est pas un agent** ([docs/37 §4.2](./37-decision-equipe-sur-mesure.md),
2026-09-19) — « il est Maestro, présent dans tout projet, et c'est lui qui recrute ».

- **Le parc ne le porte plus.** La correction est **à la source** (`state._hors_du_parc`) et non
  chez chaque lecteur : la tuile *Agents*, `/agents` et la réassignation lisent désormais la même
  population. Deux sources pour un fait ne se synchronisent pas, elles se remplacent par une — la
  leçon de #365 sur le cycle de vie d'un ticket, et de #927 sur la tuile « Run en cours ».
- **Sa dépense reste comptée, sous un poste qui porte son nom.** `GET /api/analytics/couts` rend un
  champ **`orchestration`** à côté d'`agents` (`null` quand rien n'a été mesuré — pas un poste à
  zéro) ; `agents` + `orchestration` refont `total`. Hors du parc ne veut pas dire hors du compte.
- **À l'écran, ce qui la distingue est la place et le mot** : « dont orchestration … » en **en-tête**
  du bloc « Répartition par agent », et une liste qui ne contient plus que des agents. C'est la
  forme que GitHub Actions donne à « Total duration » — un résumé au-dessus de la liste, jamais une
  ligne dedans. La tuile *Agents*, elle, **dit** son parc : « N agent(s) hors orchestration ».
- **Écarté, et pourquoi.** Une teinte propre (la palette est sémantique, et un état porté par la
  couleur seule tombe sous le filet a11y, §1.6) ; une barre absente ou creuse (le choix rendu sur
  trois variantes : les deux se lisent comme un **défaut de rendu**) ; répartir sa part sur les
  agents, à la manière du `shareIdle` de Kubecost (ce serait inventer une attribution que le grand
  livre ne porte pas).

La veille, les trois variantes et le choix rendu par le regard neuf sont consignés sur #1028.

#### 2.5.0 bis Le total d'un projet compte le fil et les tentatives coupées (#1534) — **livré**

Sur le projet de p5 (run `fea601a5c629`, critère C2 du bilan du 2026-10-14), les sessions du projet
coûtaient **15,97 $** et la page en montrait **11,52 $** : **28 %** manquaient
([docs/50 § 1.2](./50-ecart-face-a-un-agent-seul.md)). Deux trous, deux corrections.

- **Le fil a son poste.** Ce que Maestro dépense en conversation pour un projet — sa déclaration,
  ses questions d'outillage, ses pièces, son équipe, les récits de ses runs — ne passait par aucun
  collecteur d'usage : payé, jamais compté. Chaque échange du fil publie désormais sa dépense
  (`fil.depense`), et `GET /api/analytics/couts` la rend sous un champ **`fil`**, à côté
  d'`orchestration` (`null` quand rien n'a été mesuré). Il entre au `total` et à la série, jamais à
  une ligne d'`executions` : le fil n'appartient à aucun run. `agents` + `orchestration` + `fil`
  refont `total`. Les tours qui précèdent la naissance d'un projet reviennent à ce projet, celui
  que leur conversation a fait naître.
- **À l'écran, la forme de #1028** : « dont orchestration …, fil … » en en-tête de « Répartition
  par agent », et les parts se comptent sur le tout. Le **coût cumulé** du shell — barre
  supérieure, tuile « Dépense », Paramètres — ajoute le fil aux grands livres des runs
  (`GET /api/fil/depense`) : sans lui, la barre disait 2,70 $ au-dessus des 3,83 $ du « Coût total »
  de cette page (relecture visuelle de #1534). L'orchestration reste ce qu'elle était — la
  dépense **d'un run** (brief, plan, sondes, bilans) — et le fil ne s'y confond plus : le bilan de
  C2 les avait additionnés deux fois.
- **Une tentative coupée garde ce qu'elle a coûté.** Une tâche que l'extinction de Maestro arrête
  en vol est soldée `interrompue` (#1390) ; ce soldage porte désormais son dernier **relevé en
  cours** (#835) — l'argent « engagé » et, faute de prix, ses tokens marqués non tarifés (#1280).
  Avant, ce montant n'existait que dans le relevé, que la reprise de la tâche écrasait : 2,908 $
  disparus sur p5. Le run ne se dit plus complet sans elle.
- **Les gestes d'atelier vont au même poste** (#1538). Générer un agent du catalogue
  (`POST /api/catalogue/generation`), réviser un playbook à partir des échecs d'un run
  (`POST /api/playbooks/{agent}/propositions`) et réécrire le brouillon de l'éditeur
  (`…/redaction`), ce sont les derniers appels modèle qui n'avaient aucun collecteur. Ils entrent
  au poste `fil`, au projet de `?projet=`, hors projet sans lui. Le poste `fil` est Maestro au
  service d'un projet hors de tout run, et un poste à part aurait eu trois défauts. Le même
  générateur écrit déjà les playbooks de l'équipe proposée sous `fil` : le même travail se
  rangerait en deux endroits selon l'écran d'où il part. Chaque lecteur qui recompose le total
  (`agents + orchestration + fil`, le coût cumulé du shell) devrait l'apprendre, et le premier oubli
  referait l'écart de la relecture de #1534. Enfin, la révision lit un run mais se demande après
  lui, d'un geste : elle ne réécrit pas le compte d'un run clos. Chaque dépense garde son `titre`
  (« définition d'agent générée », « révision de playbook proposée », « playbook réécrit »).

#### 2.5.1 Une durée de tâche est son temps de travail (#989) — **livré**

Le défaut, mesuré deux fois : **21 min 17 s** annoncées pour **8 min 05 s** de travail (revue du
2026-08-26, défaut S1) et **24 min 17 s** pour **~11 min** (retex du 2026-09-11, G4). Entre les
deux, la même cause : le chronomètre d'une tâche démarrait **avant** deux attentes que le moteur
range lui-même hors du travail — le **créneau d'instance** de son agent (#86) puis l'**atelier** de
son projet (#839, une tâche à la fois dans la racine d'un projet non versionné). Son propre
commentaire le disait déjà : *« attendre son tour n'est pas travailler »*. #584 avait retiré
l'**arbitrage** de cette durée ; ces deux-là y restaient, et l'écran affichait de toute façon
l'horloge brute.

**Ce qui est mesuré.** `StepUsage` porte désormais `slot_wait_duration_ms` et
`workshop_wait_duration_ms` à côté de `approval_duration_ms` — des **parts** de `duration_ms`, jamais un
temps de plus. `wait_duration_ms` en porte le cumul et `work_duration_ms` ce qui reste : le
travail. Deux champs d'attente et non un, parce que les deux n'appellent pas le même geste — un
créneau qui manque se corrige en ajoutant des instances à l'agent, un atelier qui bloque est le
régime de sérialisation d'un projet non versionné, qu'on ne change pas à la légère. Les fondre
rendrait le chiffre inactionnable. Chacune vaut `None` là où personne n'a mesuré et `0` là où l'on
a mesuré qu'il n'y a pas eu d'attente : la distinction de `cout_usd`, pour la même raison.

**Ce qui est affiché**, et c'est la forme retenue sur pièces (trois variantes rendues, choix du
regard neuf, docs/30 §5.8) : la **place compacte** — carte du Kanban, nœud du pipeline, ligne de
grand livre — porte **un** chiffre, le travail ; l'attente est un fait **nommé** dans le panneau de
détail d'une tâche, sous un bloc « Temps » où le **travail vient en tête**, en regard duquel elle se
lit. Une attente mesurée à zéro ne s'affiche pas, et une tâche qui n'a rien attendu rend donc la
carte d'avant, au pixel près — répéter dans un panneau la durée que la carte porte déjà l'ouvrirait
sur chaque tâche mesurée, pour rien.

Les trois références capturées en direct convergent, et c'est ce qui a tranché : **GitHub Actions**
et **Buildkite** ne mettent qu'une durée dans la place compacte (« Total duration » en tête d'un
run, une durée par ligne de job) ; **GitLab CI** range l'attente dans le **bloc de faits** d'un job
— « Durée » puis « En file d'attente », étiquetées, empilées, à la même taille — et jamais dans la
liste.

**La durée d'un run, elle, est l'union des intervalles de ses étapes**, jamais leur somme : deux
tâches menées de front ne l'occupent qu'une fois. La revue mesurait 47 min annoncées pour 43,5 min
de mur — exactement l'erreur que l'outillage avait corrigée sur ses propres runs (#497, *« l'occupation
est l'union des intervalles et jamais leur somme »*) et que le produit répétait. L'intervalle d'une
étape se déduit de son horodatage de consignation et de sa durée horloge (`interval_from`), et
le calcul vit **en un seul endroit** (`union_ms`), les deux chemins du grand livre — le journal du
moteur et le flux d'événements de la Control Tower — devant lire le temps pareil. Le total d'un run
ne porte **aucune** attente : une somme d'attentes de tâches parallèles n'est pas une attente du
run, et la retrancher d'une union donnerait un « travail du run » qui ne veut rien dire. C'est le
partage de GitHub Actions, dont l'en-tête d'un run porte « Total duration » (3 m 47 s sur le run
capturé) quand la somme de ses jobs vit ailleurs, sous un autre nom (« Run time », 9 m 38 s).

**Le seau `brief` du grand livre**, resté vide dans la revue (défaut S9), avait une cause distincte
de l'ancien écran de brief, et structurelle : le grand livre que la Control Tower sert se
reconstruit du **flux d'événements** et non du journal, et les trois étapes de run y arrivaient
comme la même chose — une activité d'agent sans `tache_id`. Le cadrage était donc compté en
planification, quel que soit l'écran qui avait lancé le run. L'événement porte désormais le **nom de
l'étape** (`etape_run`) ; il ne se devine pas d'un titre, le dépôt ne jugeant pas un texte par son
libellé (#746). Un événement émis avant ce ticket n'en porte pas et reste compté en planification —
rien ne permet après coup de dire ce qu'il était.

Couverture : [`tests/test_telemetry.py`](../tests/test_telemetry.py) (la mesure et l'union),
[`tests/test_capacity.py`](../tests/test_capacity.py) (l'attente d'un créneau, mesurée de bout en
bout sur deux tâches lancées de front), [`tests/test_brief.py`](../tests/test_brief.py) et
[`tests/test_controltower.py`](../tests/test_controltower.py) (le seau `brief`, le grand livre),
[`apps/web/tests/duree-de-travail.test.tsx`](../apps/web/tests/duree-de-travail.test.tsx) (l'écran).

### 2.6 ✅ Validation humaine (human-in-the-loop)

Quand un agent atteint une action sensible, une carte **« Validation requise »** apparaît :
- Description de l'action (ex. « Déployer en production », « Migration : suppression de colonne »).
- Contexte et diff proposé.
- Boutons **Approuver** / **Refuser** / **Modifier la consigne**.
- Le run reste en pause jusqu'à la décision (EF-08).

File d'attente **et** historique sont cadrés sur le projet actif (#281, §2.0) : on ne tranche pas
depuis cet écran l'arbitrage d'un projet qu'on n'a pas sous les yeux, et la cloche de la barre
supérieure ne compte pas ce qu'il ne montre pas. L'écran vide sépare deux cas que « aucune
validation en attente » confondait : *rien encore sur ce projet* et *rien en attente, mais des
arbitrages déjà rendus* — l'historique en dessous le prouve.

**Cet écran n'est plus le seul endroit où l'on tranche, et il n'a jamais eu à l'être** (#1228,
§2.4.7). La **carte** d'une demande est un composant unique
(`apps/web/components/CarteValidation.tsx`) que montent cinq surfaces : cet écran, l'aperçu du
tableau de bord, la cloche, la tête d'un run et ses deux lectures denses. Ce qui change d'une
surface à l'autre est la **densité** et ce qu'on voit autour ; ce qu'on lit pour trancher ne
change pas. La page, elle, garde ce qu'elle seule porte : **toute** la file du projet, et
l'**historique**. Et depuis qu'un run peut y envoyer, elle sait **d'où l'on vient** : arrivée
avec un `?retour=`, elle rend en tête un lien qui ramène au run et à la lecture d'où l'on
venait — un chemin interne seulement, vérifié et refusé en silence sinon. L'écran est rendu par
`components/EcranValidations` depuis ce ticket, la page n'étant plus qu'une coquille qui lit ce
paramètre côté serveur (même partage que `/agents` et son `?onglet=`, §2.3).

**Une demande porte son run et son projet** (#570, chantier #569) — elle ne les laisse pas
déduire. C'est la règle que ce cadrage-là a coûté cher à apprendre : la demande naissait sans
`run_id` ni `projet_id`, et la projection cherchait le projet « sur la tâche déjà projetée ». Or une
validation qui garde le démarrage de sa propre tâche est publiée **avant** que cette tâche n'existe
pour qui que ce soit — une tâche sensible est stoppée avant toute exécution —, si bien que le
rattrapage était **en aval de ce qu'il devait réparer**, et que le cas qu'il ratait était le cas
nominal de toute tâche sensible. Le repli existe toujours, pour les producteurs qui ne portent
rien ; il n'est plus la source, il est le filet.

Ce que l'absence de ces deux champs coûtait, **mesuré le 2026-08-26 sur le run `5f531654e03b`**
(revue complète : **#568**) : trois tâches sur trois ont demandé un arbitrage, **aucune** n'a été
affichée. La demande sortait de la portée projet — qui cadre *tous* les écrans, donc il n'existait
aucun chemin vers elle depuis l'interface —, sortait du journal du run (0 événement
`validation.demande` sur les 48 du run) et le run lui-même ne changeait d'aucun champ : 88 relevés
de `GET /api/executions/{id}` strictement identiques entre « bloqué » et « au travail ». Le run est
resté figé **31 % de son temps de mur** et n'a repris que par un `POST` à la main, pendant que cet
écran affirmait « aucune validation en attente ». Pire que l'absence : l'écran **affirmait le
contraire**.

**Et le run le dit désormais lui-même** (#571) : il porte le statut `en_attente_arbitrage` tant
qu'une demande dort sur l'une de ses tâches, avec l'`attente_depuis` des deux autres attentes
(§6.1). Troisième exemplaire d'un motif écrit deux fois — `en_attente_brief` (#320) et
`en_attente_reponses` (#321) — et rien de neuf côté mécanisme. Trois points en sont le contenu :
l'ancienneté est celle de la **première** demande en vol et ne se réécrit pas (un run peut en
porter plusieurs, et « depuis quand attend-il ? » n'a qu'une réponse) ; **un refus lève l'attente
autant qu'un accord** (il rend la main au moteur aussi sûrement, et ne garder que l'accord
laisserait un run refusé « en attente » pour toujours) ; et une **autre demande encore en vol** le
laisse suspendu, faute de quoi trancher la première de trois lui rendrait un « en cours » qu'il ne
mérite pas.

**Et depuis #737, l'attente est jugée et plus seulement datée.** `attente_depuis` était lisible en
huit endroits d'`apps/web/` — **tous** via `formatHeureRelative`, **aucun** ne le comparant à quoi
que ce soit : le fait était lisible, il n'était pas opposable, et c'est ce qui a laissé le run de
#568 figé 31 % de son temps de mur. Le résumé porte donc un second verdict de surveillance à côté de
`vitalite` (§6.1), servi par le même chemin :

```jsonc
// ResumeExecution — les deux verdicts de veille, et ils ne répondent pas de la même question
"vitalite": "vivant",        // l'HÔTE du run bat-il encore ? (#348) — null sur un run soldé
"en_souffrance": true        // le RUN avance-t-il ? (#737) — booléen, jamais null
```

| | `vitalite` (#348) | `en_souffrance` (#737) |
| --- | --- | --- |
| la question | son hôte est-il là ? | ce run avance-t-il ? |
| ce qu'il lit | le dernier battement, et la carte de son hôte (#1503) | `statut` + `attente_depuis` |
| le seuil | 30 min (`SEUIL_ORPHELIN_S`) — aucun pour un hôte qui n'existe plus | **15 min** (`SEUIL_SOUFFRANCE_S`) |
| donnée illisible | `indetermine` — on ne sait pas | **`true`** — l'inverse, et c'est voulu |
| sur un run soldé | `null` | `false` |

Quatre points **sont** le contrat, et chacun se lit dans l'autre sens comme une chose à ne pas
défaire ([docs/33 §5.3, §5.4, §9](./33-decision-surveillance-run.md)) :

- **il est dérivé, jamais stocké.** Aucun champ d'`EtatExecution`, aucun type d'événement, aucune
  migration : le verdict se recalcule depuis la projection, elle-même rejouée depuis le journal
  durable au démarrage de l'API. Il **survit donc à un redémarrage** sans que rien ne soit persisté,
  et le stocker donnerait deux vérités dont la seconde se périmerait ;
- **il juge l'attente, jamais la durée.** Un run qui travaille depuis six heures ne le porte pas — il
  n'attend personne. C'est la confusion exacte que `vitalite` a évitée, et elle se refabriquerait en
  comparant `debut` au lieu d'`attente_depuis` ;
- **un seul seuil pour les trois attentes.** Un brief, des réponses et un arbitrage n'ont pas la même
  urgence intuitive, mais le dépôt a déjà tranché que « depuis quand attend-il ? » n'a qu'**une**
  réponse (un seul `attente_depuis`) ; en écrire trois rouvrirait cette décision par la bande ;
- **il n'agit sur rien** — il n'annule, ne reprend, ne relance rien, et **ne passe pas par la file de
  validations** de cet écran, qui porte des **actes à décider** (règle de #647). C'est précisément ce
  qui autorise un seuil deux fois plus serré que celui de l'orphelinat : là-bas se tromper *détruit*
  (on propose de reprendre un run vivant depuis son cadrage), ici un faux positif coûte une ligne
  qu'on regarde et qu'on oublie, quand un faux négatif coûte les 31 % de #568.

⚠ **Le verdict binaire est un choix.** Le troisième état — « il attend, mais pas depuis trop
longtemps » — est **déjà porté par le statut** (`en_attente_brief` / `en_attente_reponses` /
`en_attente_arbitrage`) ; le reporter dans le verdict serait un second support pour un même fait,
c'est-à-dire la panne que #365 a supprimée sur le cycle de vie.

⚠ **Portée annoncée**, comme celle de `gc` et de `reconcile-workflow` ([docs/10 §9.2](./10-workflow-git.md)) :
la surveillance couvre les runs connus d'une **API vivante**. Un `maestro-run` en ligne de commande
sans API n'a pas de veilleur — et n'en avait pas non plus avant. Ce n'est pas une régression, mais ça
se dit. Le verdict servi sur le résumé couvre tout ce que la projection connaît ; le **signalement**
au journal de l'API, lui, ne couvre que les runs qu'elle héberge : deux couvertures, pas une
incohérence.

**Un seuil déplacé rend les verdicts passés non reproductibles**, et le prix est nommé plutôt que
masqué : `vitalite` a exactement la même propriété et le dépôt l'a acceptée. `SEUIL_SOUFFRANCE_S` est
un **point de départ nommé, pas une loi** — une règle qui crie trop se règle en déplaçant ce chiffre,
jamais en ajoutant un juge qui trierait ses propres cris (docs/33 §4.3).

**Le verdict se dit aussi quand personne ne regarde.** Le réveil du service
(`ServiceExecutions._veiller`, troisième passager de la tâche qui portait déjà le battement et le
ramassage) écrit **une ligne de journal** par attente au-delà du seuil, et rien d'autre : #355 a rendu
l'attente lisible *pour qui regarde*, et #568 a perdu 31 % de son temps de mur devant un écran
allumé. Ce qui est mémorisé n'est **pas le verdict** — il se recalcule à chaque tour et à chaque
lecture, c'est la propriété qu'on ne défait pas — mais le fait de l'avoir **annoncé** : le réveil
repasse toutes les 30 s, donc une attente d'une heure vaudrait cent-vingt lignes identiques. La
mémoire s'oublie dès que l'attente est tranchée, si bien qu'un run qui repart puis se ressuspend est
signalé de nouveau : c'est une **autre** attente, et le run de #568 en portait trois d'affilée.

Couverture (#739) : [`tests/test_souffrance.py`](../tests/test_souffrance.py) — la règle éprouvée
comme l'est `vitalite`, sans horloge ni processus (l'instant est un argument), et les **trois
vérifications propres au dispositif** que [docs/33 §9](./33-decision-surveillance-run.md) réclame au
lot final : le verdict **survit à un redémarrage** de l'API sans que rien ne soit écrit (les deux
moitiés sont vérifiées — il revient, *et* rien n'a été persisté pour qu'il revienne, sans quoi le
test passerait encore le jour où quelqu'un le stockerait) ; un run **au travail** ne le porte jamais,
sur un échantillon prouvé fautif d'abord (il travaille depuis vingt-quatre fois le seuil, donc une
règle fondée sur la durée s'y allumerait) ; et il **se lève sur toute issue, refus compris**, la
moitié qu'on oublie — plus son pendant, une autre demande en vol qui laisse le run suspendu. La
table des trois attentes est **confrontée** à `STATUTS_EXECUTION_EN_ATTENTE`, comme celle de #572 :
une quatrième attente hérite du filet ou fait rougir la confrontation. Côté écran,
`apps/web/tests/runs-immobiles.test.tsx` porte le tri (#738) et ce que la carte rend (#739) —
notamment que le verdict y est **lu** et jamais recalculé, une formule recopiée côté client se
périmant à la première correction du seuil.

**Un écran qui se décide vite** (#272, lot 5 de #244). Une validation est bloquante : le moteur est
en pause et un run attend derrière. Trois décisions le disent, et une seule fois chacune.

- **La plus ancienne d'abord.** La file est triée par horodatage croissant et sa tête est rendue en
  plein. Il n'y avait aucun tri : l'ordre était celui du backend, donc celui de personne, et rien
  dans la carte ne disait laquelle retenait un moteur depuis le plus longtemps. Une demande **sans
  horodatage** (donnée ancienne, événement amputé) passe **en dernier** — elle n'a pas d'âge à faire
  valoir, et la mettre en tête ferait traiter d'abord celle dont on sait le moins.
- **Le temps d'attente au premier plan.** La carte n'affichait que l'heure de la demande, un chiffre
  dont il fallait faire la soustraction soi-même. Elle porte désormais l'**ancienneté**
  (`formatAttente`, « depuis 3 min »), voisine de `formatHeureRelative` et pourtant distincte :
  « il y a 3 min » situe un fait passé, « depuis 3 min » mesure une attente **qui dure**, et c'est
  la seconde qui décide. Sous la minute elle dit « depuis moins d'une minute » plutôt que l'heure
  exacte — c'est le choix inverse de sa voisine, et pour la raison qui les sépare.
- **Deux surfaces, une carte.** Le panneau du tableau de bord (`PanneauValidations`) est l'**aperçu**
  — la plus ancienne, décidable sur place, et une ligne de renvoi pour le reste, ce que la règle des
  trois places prescrit ([docs/30 §4](./30-cible-visuelle-control-tower.md)) —, la page Validations
  (`FileValidations`) le **plein format**. Les deux montent la même `CarteValidation`, mêmes champs
  dans le même ordre. Le prix est assumé et se dit : depuis le tableau de bord on ne tranche plus
  que la plus urgente, les autres étant à un clic. ⚠ Il restait une **troisième** présentation de la
  même demande — la carte compacte de la cloche —, qui portait les derniers boutons `bg-emerald-600`
  bruts du produit, c'est-à-dire le 3,65:1 que #535 avait retiré de dix-huit autres recopies ; elle
  passe aux primitives du socle sans changer de forme, la cloche n'ayant pas la place d'un motif.

**Le refus peut être motivé** (critère 2), et il ne coûte pas un geste à qui n'en veut pas :
« Refuser » refuse en un clic, comme avant ; un bouton discret ouvre à côté un motif **facultatif**,
qui part avec ce même bouton. Rendre le refus conditionnel à une saisie ferait payer à chaque
demande le prix de celles qu'on veut expliquer. Côté API, `POST /api/validations/{tache_id}/decision`
accepte un `motif` optionnel qui rejoint le `detail` de l'événement — donc le journal durable et la
`decision` de la demande projetée, que l'historique de l'écran affiche ligne à ligne. Sur une
approbation il est ignoré, comme le `brief` d'une décision de brief l'est sur un refus (§2.7.4) ;
absent, la décision est celle d'avant ce lot, au caractère près.

#### Un refus dit quoi faire à la place ; une approbation peut valoir pour la suite (#1185) — **livré**

Deux gestes que la carte n'offrait pas, et une décision renversée : **le motif a désormais le pouvoir
de changer ce qui se passe**.

- **Le motif est une consigne, et elle atteint l'agent.** Jusqu'ici le moteur ne lisait que
  `statut` : « Non, archive au lieu de supprimer » annulait le travail sans que l'agent sache
  pourquoi. Le motif voyage maintenant **aussi** dans `Event.motif` — un champ à lui, que le moteur
  lit sans jamais le retrouver dans la phrase de `detail` (#746) —, le validateur le rend à l'agent
  (`maestro.decision_humaine.DecisionHumaine`), et l'agent lit un refus qui dit **replanifie ton
  geste à partir de cette consigne**, au lieu de « poursuis sans cet outil ». Sa nouvelle action
  repasse par l'arbitrage, **soumise à son tour**. Une tâche sensible refusée avec une consigne
  (`_valide_si_sensible`) n'est plus stoppée : elle repart réorientée, et c'est cette version qui est
  resoumise. Un refus **sec** garde son sens d'avant, au caractère près.
- **À l'écran**, le bouton discret devient « Dire quoi faire à la place », et le champ « Ce que
  l'agent doit faire à la place (facultatif) », avec son aide : il part à l'agent, qui replanifie, et
  sa nouvelle action vous sera soumise. « Refuser » reste un clic.
- **Une approbation peut valoir pour la suite** — cet outil, par cet agent, pour la suite du **run**
  ou pour le **projet**. C'est la **variante A** retenue sur pièces (commentaire « ## Variante
  retenue » du ticket, d'après VS Code et Visual Studio) : « Approuver » ne change pas — le geste par
  défaut reste l'approbation d'**un** appel —, et un bouton discret « Ne plus demander pour `Bash`… »
  ouvre dans la carte un encart « Approuver cet appel, et ne plus demander pour `Bash` : Pour tout
  ce run · Pour tout ce projet ». L'encart et la consigne ne s'ouvrent pas ensemble : ce sont deux
  décisions opposées. Offert **seulement pour un acte** : une demande d'écriture (diff) ou la
  validation d'une tâche n'ont pas d'outil à ne plus redemander.
- **L'accord s'écrit dans les permissions de l'agent**, avant que la décision parte
  (`maestro.agents.accords`, `<permissions du projet>/_accords/<agent>.json`, jamais versionné,
  jamais hérité d'un projet à l'autre). Le moteur le relit **à chaque appel arbitré** : les appels
  suivants passent sans composer de demande, avec une trace qui nomme l'accord. Il se **voit** dans
  la fiche de l'agent (onglet « MCP & permissions », sous la liste `ask`, « Accordés pour la suite »)
  et s'y **retire** d'un geste — l'appel suivant redemande, même au milieu d'une tâche. Un accord de
  run dont le run est soldé n'y est plus servi. Rien d'autre ne bouge : `deny` refuse toujours, la
  frontière juge toujours avant, et le décideur par défaut reste `humain`.

Couverture : [`tests/test_refus_consigne_accord_etendu.py`](../tests/test_refus_consigne_accord_etendu.py)
— la consigne jusqu'au `permissionDecisionReason` du **vrai** hook et la seconde action resoumise,
la tâche sensible réorientée, l'étendue écrite, servie, retirée, refusée en `422` quand la demande
ne la permet pas, et la chaîne API ↔ moteur (un seul « oui, pour ce run », aucune demande ensuite) ;
côté écran, `apps/web/tests/validations.test.tsx` et `agent-permissions.test.tsx`.

**La cohérence en temps réel** tient à la **clé de React**, et à elle seule : chaque carte est keyée
sur `tache_id`, donc une demande tranchée ailleurs démonte *sa* carte et emporte son état local —
motif en cours de frappe, erreur, envoi en vol. Sans cette clé, la file se décalant d'un cran, un
motif écrit pour une demande se retrouverait attaché à la suivante : un refus motivé à côté de la
plaque, sans que rien ne le signale. Et **rien n'anticipe une décision** (note technique du ticket) :
un formulaire de motif ouvert n'est pas une décision prise, les boutons ne se rallument qu'**en cas
d'échec** (un rechargement lent rouvrirait sinon la porte à un second clic, qui reviendrait en 409),
et une demande tranchée entre-temps se dit par le 409 du backend plutôt que par une carte qui
disparaît sans explication.

Couverture (#572) : [`tests/test_arbitrage_visible.py`](../tests/test_arbitrage_visible.py) — l'ordre
nominal joué sur un vrai run (la demande publiée avant le premier `tache.statut` de sa tâche, avec
le motif prouvé sur l'échantillon d'avant le correctif), les trois attentes humaines éprouvées
ensemble par une table confrontée à `STATUTS_EXECUTION_EN_ATTENTE`, et les abstentions propres à
l'arbitrage ; `apps/web/tests/arbitrage.test.tsx` côté UI — le contrat d'`execution.ts` sur les
trois attentes, et cet écran-ci rendant la demande **sans rien changer de son côté**, ce qui est la
preuve que le chantier a réparé la donnée et non l'affichage.

Couverture de la refonte (#273, lot 6 de #244) : `apps/web/tests/validations.test.tsx` — l'ordre de
la file (dont la demande **sans horodatage** en queue), `formatAttente` sur ses paliers et ses deux
cas où l'on ne compte pas (horloge non démarrée, horloges désaccordées), ce qu'on lit avant de
trancher, et les trois gestes. Deux contrôles y valent d'être nommés, parce qu'ils gardent ce qu'une
relecture du composant ne montre pas : le motif **refermé est effacé** — sinon un texte que plus
personne n'a sous les yeux partirait au journal du run avec le refus —, et la **clé par `tache_id`**
est prouvée en retirant la tête de file pendant qu'un motif est en cours de frappe, c'est-à-dire en
rejouant exactement le décalage d'un cran contre lequel elle existe.

### 2.7 📁 Projets et composition d'un objectif *(retenu — [docs/24](./24-projets-locaux-et-poste-de-travail.md), **Phases 7 et 8**)*

> Écrans **retenus** — décisions D1, D2 et D5 de
> [docs/24 §8](./24-projets-locaux-et-poste-de-travail.md) rendues le 2026-08-04 (#218). Ils
> comblent le trou constaté au §1 de ce cadrage : la Control Tower pilotait des exécutions qui
> n'appartenaient à aucun projet et dont les livrables atterrissaient dans un dossier de sortie,
> jamais chez l'utilisateur. La **Phase 7 a livré** les deux qui la concernent — l'écran Projets
> (§2.7.1) et l'application des livrables, qui emprunte l'écran de validation du §2.6. Les deux
> autres relèvent de la **Phase 8**, et sont livrés tous les deux : **composer un objectif**
> (§2.7.3, #319) et **valider le brief** (§2.7.4, #322). Les quatre écrans sont donc désormais
> spécifiés au niveau de détail des §2.1 à 2.6 — la réserve de cet encadré est levée.

- **Projets** — la liste des projets, chacun avec sa **racine sur le disque**, son type
  (nouveau / dépôt existant) et son périmètre. Le choix du dossier se fait par un **explorateur
  servi par l'API** : un navigateur ne livre jamais de chemin absolu, c'est donc le backend —
  qui tourne déjà sur le poste — qui énumère. Une racine hors périmètre autorisé est **refusée
  avec son motif**, jamais silencieusement ignorée (EF-38). **Livré** : l'API au §6.7 (#223),
  l'écran au §2.7.1 (#225), le choix du dossier élargi au §2.7.2 (#278).
- **Composer un objectif** *(livré — #319, #317)* — le formulaire de lancement gagne, à côté du
  texte, des **sources** (§6.1 étendu) : fichiers déposés, dossier de références en lecture seule,
  URL. L'extraction est visible (ce qui a été lu, ce qui a été ignoré, le coût estimé). L'écran est
  au §2.7.3, l'aperçu qu'il consomme au §6.9 et le téléversement qui lui donne de vrais octets au
  §6.8.
- **Valider le brief** *(livré — #322)* — avant toute décomposition, le Chef de projet présente un
  **brief structuré** (objectif, périmètre, hors-périmètre, contraintes, critères d'acceptation,
  hypothèses) et **ses questions**. C'est le point de contrôle le plus rentable du produit :
  corriger un plan coûte un message, corriger douze tâches coûte douze exécutions. L'écran est au
  §2.7.4 ; il sert les deux attentes du run — répondre aux questions (#321) puis approuver, corriger
  ou refuser (#320) — et met le **coût déjà engagé** en face de la décision. Depuis #483 le même
  point de contrôle se joue **dans le fil** (§2.7.5), par les mêmes routes et les mêmes composants.
- **Appliquer dans le projet** *(livré — #227, EF-37)* — la remise des livrables dans le dossier
  de l'utilisateur est une **action sensible** : elle emprunte l'écran de validation ci-dessus
  (§2.6), diff à l'appui. Rien de neuf côté mécanisme, un nouveau type d'action côté contenu —
  la demande de validation porte simplement un champ `diff` de plus (fichiers touchés, lignes
  ajoutées/supprimées, branche fusionnée), que le panneau des validations affiche avant la
  décision. Sur refus, **rien n'est écrit** et le travail reste consultable : la branche de tâche
  n'est jamais supprimée, la copie reste où elle est. Depuis #706 c'est le **moteur** qui pose la
  question, **une fois par run et par projet**, à la première fusion d'une tâche soldée (#705) —
  même écran, même pièce jointe —, et l'accord vaut pour les fusions suivantes du run, refus
  compris ; une fusion non accordée laisse sa branche et se lit `fusion_non_accordee` dans le
  journal du run ([docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md)).

> ⚠ **Les deux écrans de la Phase 8 ont quitté le menu le 2026-08-28** (#484, lot 3 de #481) —
> « Composer un objectif » et « Valider le brief » —, et l'encadré ci-dessus décrit donc l'état
> **d'origine**, celui du 2026-08-04. Ce n'est pas une réserve levée puis reposée : les deux écrans
> sont **spécifiés et livrés**, ils ont simplement cessé d'être des **destinations**. Ce qu'ils
> savent faire vit dans le fil — les sources depuis #482 (§6.12), le cadrage et sa décision depuis
> #483 (§2.7.5) —, `/composer` et `/brief` restent servis et redirigés (§1.1), et les §2.7.3 et
> §2.7.4 gardent tout leur contenu : ils disent **pourquoi** chaque parti pris a été tranché comme
> il l'a été, et ces raisons ont traversé le déménagement sans changer d'un mot. Ce qui serait faux
> est de lire ces deux sections comme la description d'un écran qu'on ouvre.

Le sélecteur de projet devient alors un élément permanent de la barre supérieure : le Kanban,
les coûts et le journal se lisent **par projet**. C'est **fait** — les écrans sont cadrés sur le
projet actif et un changement de projet les remet à zéro (#281, §2.0) ; le sélecteur lui-même, la
porte d'entrée et la sortie de « Projets » du menu sont au §2.0.1 (#279, #280).

#### 2.7.1 L'écran Projets (#225) — **livré**

Le premier des quatre écrans ci-dessus est **spécifié et implémenté** ; l'application des livrables
l'est aussi, par l'écran de validation du §2.6, composer un objectif depuis #319 (§2.7.3) et valider
le brief depuis #322 (§2.7.4). Les quatre y sont donc, et la réserve de l'encadré est levée.
Implémentation : `apps/web/app/projets/page.tsx` et `apps/web/components/projets/`, contre les
routes du §6.7 (six à l'origine, la mise sous Git de #855 en plus) ; couverture
`apps/web/tests/projets.test.tsx` côté UI, [`tests/test_projets_api.py`](../tests/test_projets_api.py)
côté API.

**Place dans la navigation** — l'écran a d'abord eu une entrée **« Projets »** juste après le
tableau de bord ; elle a été **retirée** par #280 (§2.0.1), le projet étant le cadre des écrans et
non l'un d'eux. L'écran reste servi à `/projets` et s'atteint depuis le sélecteur du shell. Ce qui
n'a pas changé : déclarer *où* Maestro travaille n'est pas un réglage du poste — ce n'est toujours
pas une section des Paramètres.

⚠ **Ce que #1022 a précisé, sans renverser la phrase ci-dessus.** La **liste des projets déclarés**
reste l'écran Projets et n'ira jamais aux Paramètres. Le **répertoire des projets** — *où naît un
projet neuf*, un dossier par défaut commun à tous — est une autre question, et celle-là est bien un
réglage de cette installation-ci : il ne dit rien d'un projet déclaré, il dit dans quel dossier le
**prochain** sera créé. Il vit donc dans une section « Projets » des Paramètres, sous la famille
« Le poste ». Depuis #1294, c'est l'**orchestration** qui s'en sert : il est dans les faits qu'elle
reçoit pour proposer le dossier d'un projet neuf (§2.0.2). Le formulaire ne crée plus. La ligne de
partage : ce qui décrit un projet est sur l'écran Projets, ce qui décrit ce poste-ci est dans les
Paramètres.

⚠ **Depuis #1294, cet écran ne crée plus de projet** (§2.0.2, docs/43 §2.2). Un projet naît dans la
conversation, sur la porte d'entrée : « Nouveau projet » y ramène en quittant le projet ouvert. Le
formulaire décrit ci-dessous ne sert plus qu'à **modifier** une déclaration. Tout ce qui ne servait
qu'à créer est parti avec la création : le choix de l'origine, le dossier parent prérempli, le nom du
dossier à créer, et l'étape d'outillage enchaînée après la déclaration. Depuis #1161, l'étape
d'outillage est partie tout à fait, et l'étape d'équipe qu'elle enchaînait avec elle (§6.19). Un
projet dont l'outillage a été reporté le **dit** sur sa carte (« Outillage reporté »), et **« Outiller
dans la conversation »** ouvre la colonne de droite et y pose, pour ce projet, sa première question
ou sa première pièce (§6.20). Reprendre l'outillage **lève le report** (`reprendre_outillage`) : la
carte cesse de le rappeler, au geste comme au rechargement, et un nouveau « plus tard » le repose.

**Ce que la liste montre**, une carte par projet : le **nom**, la **racine** canonicalisée telle que
le backend l'a enregistrée, l'**origine** (« Dossier existant » / « Nouveau dossier »), le **VCS
constaté** (`git · <branche>`, ou « Non versionné » — jamais tu, puisque c'est lui qui décide du
patron d'écriture de #224), le **périmètre** (inclus, exclus) et les dates. Aucun projet déclaré
n'est pas une liste vide mais une phrase qui dit ce qu'on perd à ne pas en déclarer.

**Déclarer et modifier** passent par le **même formulaire**, parce que `PUT` est un remplacement
intégral (§6.7) : deux formulaires distincts finiraient par ne plus porter les mêmes champs. Toute
écriture est suivie d'un **rechargement de la liste** — la racine est canonicalisée et le VCS
constaté côté serveur, donc afficher ce qu'on a envoyé ferait diverger l'écran du disque.
L'**origine ne s'édite pas** après coup : elle raconte comment le projet est né, la réécrire ne
changerait rien sur le disque.

**Choisir la racine** — le point dur, et la raison d'être de l'explorateur du §6.7. L'écran navigue
dossier par dossier (entrer, remonter, revenir aux dossiers explorables), affiche le marqueur
**dépôt Git** et grise les dossiers **déjà déclarés** par un autre projet. Le seul cas où le dossier
visé n'existe pas encore — origine « nouveau » — se résout **sans exception à la règle** : le
**parent** vient de l'explorateur et l'utilisateur ne saisit qu'un **nom de dossier**, refusé s'il
contient un séparateur. Le §2.7.2 ajoute deux raccourcis vers un dossier lointain, sans changer
qui valide quoi.

**Ce parent est rempli d'office** depuis #1022, par le **répertoire des projets** (`GET
/api/projets/repertoire`, §6.7) — et *prérempli* ne veut pas dire *saisissable* : la règle ne bouge
pas, le parent reste du texte et un bouton. Trois choses tiennent ce préremplissage, et la forme
retenue l'a été **sur pièces**, trois variantes rendues et jugées par un regard neuf contre les
produits comparables capturés par la veille du ticket :

- **l'écran dit d'où vient la valeur**, sur une ligne de second plan sous le choix — *« Votre
  répertoire des projets, réglé dans les Paramètres. En choisir un autre ici ne vaut que pour ce
  projet. »* C'est le manque commun aux trois références (IntelliJ, GitHub Desktop, Unity Hub) :
  aucune ne dit *pourquoi ce chemin-là*. Une variante muette et une variante à deux boutons radio
  ont été écartées — la première laisse sans réponse la moitié « sans rien casser ailleurs » de la
  question, la seconde empile un second groupe de radios sous « Origine » et aplatit la hiérarchie
  du formulaire ;
- **en changer ici ne règle rien.** Le formulaire ne fait que *lire* le réglage ; le poser est un
  geste des Paramètres. Un dossier choisi à la main fait passer la ligne à « Hors de votre
  répertoire des projets », avec le **retour** qui va avec — un choix qu'on ne peut pas défaire n'en
  est pas un ;
- **l'import d'un projet existant ne reçoit rien.** Le réglage dit où un projet **naît** ; un projet
  déjà là se parcourt. Ce que le réglage avait posé se retire au retour sur « Dossier existant »,
  ce que l'utilisateur a choisi ne bouge jamais.

**Mettre sous Git** (#855) — sur une carte « Non versionné », et sur elle seule, un bouton
**« Mettre sous Git »** qui s'arme **en deux temps**, comme la suppression : le premier clic ouvre
une confirmation qui **dit ce qui va être fait** — `git init` dans la racine affichée, puis un
premier commit « Maestro : état initial du projet » de **toute la racine**, le `.gitignore` du
projet respecté, et ce que ça change ensuite (les agents travailleront dans un espace dérivé du
dépôt, la fusion de leur travail demandera un accord — [docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md)) —,
le second appelle `POST /api/projets/{id}/versionner` (§6.7). C'est le **seul geste de l'écran qui
écrive dans le dossier de l'utilisateur**, d'où une confirmation là où déclarer ou modifier n'en
demandent pas. Rien n'est envoyé — le `vcs` se **constate**, il ne se déclare pas (EF-38) — et la
liste se **relit** après, comme après toute écriture : c'est elle qui montre `git · <branche>`. Un
refus s'affiche **sur la carte**, avec sa phrase, son motif (`depot-englobant`, `commit-refuse`,
`git-indisponible`…) et le conseil qui va avec ; le projet reste non versionné et le geste se
repropose. Un seul geste s'arme à la fois : armer la suppression range la mise sous Git, et
inversement.

**Un refus est une réponse** (EF-38), et il en porte trois choses : la **phrase** du backend, le
**geste** qui en sort quand l'écran le connaît (autoriser le dossier d'ici, descendre d'un cran,
choisir un sous-dossier…) et le **motif** brut, affiché tel quel — un code stable vaut
mieux qu'une traduction approximative quand il faut chercher de l'aide. Le bandeau se lit **en
deux étages** (#1613, veille de #1036 en docs/30) : d'abord l'explication en clair — un titre
qui dit ce qui est arrivé, **seul en gras**, la phrase dessous, puis le conseil —, ensuite, au
second plan, `code : <motif>` en mono. Le motif n'y est jamais redit en libellé : la phrase le dit
déjà en mots. Un refus s'affiche **à
l'endroit du geste refusé** (dans le formulaire, sur la carte, dans l'explorateur), **conserve la
saisie en cours** et **laisse la page précédente** de l'explorateur à l'écran : l'erreur ne casse ni
la navigation ni le reste de l'écran. Corollaire tenu par les tests : « ce dossier n'a pas de
sous-dossier » et « je refuse de regarder là » ne s'affichent **jamais** pareil.

#### 2.7.2 Choisir un dossier n'importe où sur son poste (#278) — **livré**

Le second reproche du bilan de la Phase 7 : **le choix du répertoire était trop limité**.
L'explorateur de #223 n'ouvrait que le dossier utilisateur, si bien qu'un projet posé sur `D:/` ou
sur un disque externe n'était pas atteignable — la seule sortie étant `MAESTRO_EXPLORATEUR_RACINES`,
un réglage d'environnement pour un geste d'écran.

Trois voies, désormais, et **aucune n'est un passage obligé** :

| Voie | Quand | Ce qu'elle suppose |
| --- | --- | --- |
| **Explorateur élargi** | toujours | la frontière contient les **volumes du poste**, et la page d'entrée propose des **points d'entrée** étiquetés (dossier utilisateur, récents, projets déclarés, disques) — voir §6.7 |
| **Sélecteur natif du poste** | backend sur la machine de l'utilisateur | le backend ouvre le dialogue de dossier de l'OS ; indisponible, il **le dit** à la place du bouton |
| **Chemin saisi** | toujours, mode serveur compris | l'API vérifie le chemin — le navigateur ne valide rien |

**Ce qui n'a pas bougé d'un pouce : la frontière de sécurité.** Élargir les *racines explorables*
n'est pas élargir les *racines déclarables* ([docs/24 §2.5](./24-projets-locaux-et-poste-de-travail.md)).
`.ssh`, `AppData`, les dossiers système et le dépôt de Maestro continuent de refuser avec leur
motif, y compris là où la frontière les contient désormais ; une racine de disque reste
indéclarable comme racine de projet ; et `MAESTRO_EXPLORATEUR_RACINES` reste une **restriction** —
les volumes ne sont proposés que là où la frontière est celle par défaut, sans quoi élargir le
défaut aurait élargi les postes qui s'étaient explicitement bornés.

**Le verdict du sélecteur natif sépare deux questions** : le dossier choisi est-il **lisible**, et
est-il **déclarable** ? Un `D:/` répond oui à la première et non à la seconde. Il ne revient donc
pas en erreur mais **avec son motif**, et l'écran ouvre l'explorateur **dessus** — de quoi
descendre d'un cran plutôt que de tout recommencer. Fermer la fenêtre, enfin, n'est pas une erreur :
c'est un geste normal, qui ne touche à rien.

**Un dossier refusé hors des dossiers explorables s'autorise d'ici** (#1610). Le refus
`hors-racines-explorables` dit si le dossier pourrait être la racine d'un projet (son
`autorisation`, §6.7) :

- **Il le pourrait** : un bouton plein « Autoriser <dossier>… » apparaît sous le refus, nommé par
  le dossier refusé, son chemin entier en infobulle ; un nom long y passe à la ligne sans sortir de
  l'explorateur. Tant que le refus l'offre, « Choisir ce dossier », qui vise le dossier
  courant, passe en contour : l'explorateur n'a qu'un bouton plein à la fois. Il ouvre une
  confirmation **dans l'explorateur**, jamais une boîte modale au milieu d'une navigation. Elle
  nomme :
  - le dossier exact, en monospace sur sa propre ligne ;
  - ce que l'autorisation ouvre (ce dossier et ses sous-dossiers) ;
  - ce qu'elle n'ouvre pas (les zones protégées) ;
  - où elle se retire.

  Ses deux issues sont « Autoriser ce dossier » et « Ne pas autoriser », et « Revenir aux dossiers
  explorables » reste offert pendant la confirmation. Autoriser **ouvre le dossier dans le même
  geste**. Le dossier rejoint ensuite les points d'entrée avec la pastille « dossier autorisé ».
  Si l'écriture échoue, la confirmation reste ouverte et dit que l'autorisation n'a pas abouti :
  une API injoignable y prend le ton de panne des autres écrans, pas celui d'un refus.
- **Il ne le pourrait pas** (partage réseau, racine de disque, dossier absent…) : aucun bouton.
  Le bandeau le dit à la place de son offre, avec le motif en mots que `validate_root` rendrait
  et son conseil (« Ce dossier ne peut pas être autorisé — Racine de disque. Descendre d'un
  cran… »).
- **Tout autre motif** (zone protégée, dossier système, dépôt de Maestro…) n'offre pas le geste,
  et garde son texte.

L'autorisation est un **réglage du poste**, rangé avec le répertoire des projets (`MAESTRO_REGLAGES_DIR`).
Elle prend effet sans redémarrage et **s'ajoute** aux dossiers explorables sans les remplacer. Elle se
relit et se retire dans *Paramètres › Projets* (« Dossiers autorisés », un « Retirer » par ligne) ;
une autorisation devenue inutilisable, disque débranché par exemple, y est signalée. Un retrait
fait relire l'explorateur ouvert au-dessus, pour que ses deux vues ne se contredisent pas : si la
page affichée sort des dossiers explorables, il y revient, le refus en tête, qui propose d'autoriser
le dossier de nouveau. L'autorisation ne crée
**aucune seconde porte** : le dossier passe par `validate_root` à l'autorisation et y repasse à
chaque lecture de la frontière, et les zones interdites restent refusées sous un dossier autorisé.
Un poste sans aucun dossier explorable (`aucune-racine-explorable`) en sort de même : un chemin
saisi revient `hors-racines-explorables`, et se propose à l'autorisation.

Le sélecteur natif de l'**enveloppe de bureau** n'est plus une échéance de Phase 9 : l'enveloppe est
**Electron** et elle est livrée par **#923** ([docs/35 §2](./35-decision-poste-de-bureau-et-disposition.md),
qui renverse D4 le 2026-09-11 — le cadrage de [docs/24 §4.4](./24-projets-locaux-et-poste-de-travail.md)
la rangeait en Phase 9 sous le nom de Tauri). Ce que la fenêtre ajoute — le sélecteur natif **sans
détour** et le **glisser-déposer** d'un dossier — est le lot **#938** du chantier « L'atelier ». Ce
lot-ci ne l'a pas attendu pour lever le blocage, et ce qu'il livre ne devient pas caduc pour autant :
un backend distant n'aura jamais de dialogue natif, et les trois voies ci-dessus restent les trois
voies.

Implémentation : `maestro/controltower/selecteur.py` et `projets.py` (`points_entree`,
`DossierHorsFrontiere`), `maestro/projects/settings.py` (`allow`, `remove`),
`apps/web/components/projets/ExplorateurDossiers.tsx` et
`apps/web/components/parametres/ParametresProjets.tsx`. Couverture :
[`tests/test_selecteur.py`](../tests/test_selecteur.py),
[`tests/test_projets_api.py`](../tests/test_projets_api.py),
[`tests/test_dossiers_autorises.py`](../tests/test_dossiers_autorises.py),
`apps/web/tests/projets.test.tsx` et `apps/web/tests/parametres-projets.test.tsx`.

#### 2.7.3 Composer un objectif (#319) — **livré**

> ⚠ **Cet écran a quitté le menu le 2026-08-28, et ce qu'il fait ne l'a pas quitté** (condamné par
> la revue #470 du 2026-08-24, [docs/29 §4](./29-decision-run-objet-de-premier-plan.md) ; exécuté
> par #484). Le **chat est la seule porte d'entrée** : objectif, fichiers, dossiers et liens se
> déposent dans le fil (#482, §6.12). C'est un **déménagement**, pas une suppression — l'ingestion,
> l'aperçu et leurs contrats (§6.8, §6.9) sont rebranchés tels quels, et `/composer` reste servi et
> redirigé (§1.1, 307). Le paragraphe « Place dans la navigation » ci-dessous est celui qui est
> tombé : l'argument « une action qu'on ne trouve pas est une action qui n'existe pas » reste vrai,
> et c'est **lui** qui a fait monter « Chat » en tête de menu — l'endroit où on trouve l'action a
> changé, la règle qui décide de cet endroit non. **Ce qui suit décrit l'écran d'origine.**

Le troisième des quatre écrans, et celui par lequel on **entre** dans un run. Jusqu'ici lancer une
orchestration passait par `curl` : `POST /api/executions` ne prenait qu'un objectif **texte** et le
poste vide (§2.1.1) renvoyait à la ligne de commande. Un cahier des charges de quinze pages n'avait
qu'un chemin, le copier-coller — et un objectif flou produisait un plan flou dont l'erreur ne se
voyait qu'après N tâches payées.

**Place dans la navigation** *(caduc depuis #484 — voir l'encadré ; la règle, elle, a survécu et
c'est « Chat » qui en hérite)* — au **menu**, juste après le tableau de bord, et c'est un choix.
« Projets » en est sorti (#280) parce qu'un projet est le **cadre** des écrans et non l'un d'eux ;
composer, à l'inverse, est une **action**, et une action qu'on ne trouve pas est une action qui
n'existe pas. Le poste vide y renvoie désormais par un bouton, à la place de la commande `curl`
qu'il affichait — la commande reste servie, elle est ce dont un script a besoin.

**Ce que l'écran compose**, dans cet ordre : l'**objectif** en langage naturel, puis les **sources**
— fichiers **déposés**, **dossier de références** et **adresses**. Le run est rattaché au **projet
actif** (#281) sans le demander : le projet est le cadre de l'écran, pas un champ de plus. Les
garde-fous du lancement (§6.1) restent aux défauts du moteur ; les exposer est un autre sujet que
celui de la matière.

**Le dossier vient de l'explorateur, jamais d'une saisie** — le composant du §2.7.2 est réutilisé
tel quel. Un navigateur ne livre pas de chemin absolu : le seul chemin absolu de cet écran est donc
un chemin que l'API a énuméré, et il passe par les mêmes frontières (EF-38) que la racine d'un
projet.

**L'aperçu est gratuit, et c'est un geste** (§6.9). Rien n'est lu tant qu'on ne le demande pas, et
le demander ne lance rien : le rapport rend, **par source**, ce qui sera lu / tronqué (avec la
limite atteinte) / ignoré (avec son motif), et le **coût estimé en tokens**. C'est ce qui rend le
geste réversible **tant qu'il est gratuit** — corriger une saisie coûte un clic, corriger douze
tâches coûte douze exécutions ([docs/24 §3.4](./24-projets-locaux-et-poste-de-travail.md)). Toute
modification d'une source **périme** le rapport plutôt que de le laisser décrire un état que plus
rien ne produit : un aperçu qui traîne est pire que pas d'aperçu.

**Un refus s'affiche à l'endroit du geste refusé**, comme au §2.7.1 et pour la même raison. La
nuance qu'apporte ce lot est l'**index** : l'API dit *quelle* source elle refuse (§6.1), donc le
bandeau se pose **sur la ligne de cette source** et non en tête d'écran — « une source est trop
grosse » sans dire laquelle obligerait à tout relire pour savoir quoi retirer. Le refus qui ne vise
aucune source (objectif vide, backend injoignable) reste au bouton qui l'a provoqué. Dans les deux
cas la **saisie est conservée** : un objectif de quinze lignes effacé par un refus de plafond est
un objectif qu'on ne réécrit pas.

**Et « ignoré » n'est pas un refus.** Un `.png` au milieu d'un dossier de maquettes est un
**constat**, rangé en ton neutre dans le rapport ; une racine interdite ou un plafond dépassé est un
**refus**, en ambre, qui remonte au geste. C'est la même distinction qu'au §2.7.1 entre « ce dossier
n'a pas de sous-dossier » et « je refuse de regarder là », et elle est tenue par les tests.

**Deux temps pour un fichier**, enfin, et c'est le contrat du §6.8 : l'aperçu porte les **octets**
(il ne dépose rien), le lancement porte les **identifiants** rendus par `POST /api/sources`. Le même
fichier voyage donc deux fois par deux chemins, parce que ce sont deux questions différentes —
« qu'est-ce que ça donnerait ? » et « garde ça pour le run ».

Implémentation : `apps/web/app/composer/page.tsx` et `apps/web/components/composer/`, contre les
trois routes des §6.1, §6.8 et §6.9 ; `maestro/sources/preview.py` côté backend. Couverture :
`apps/web/tests/composer.test.tsx` côté UI, [`tests/test_apercu_sources.py`](../tests/test_apercu_sources.py)
côté API — le reste de la Phase 8 est différé au lot final #323.

#### 2.7.4 Valider le brief (#322) — **livré**

> ⚠ **Le brief a déménagé dans le chat ; il n'a pas disparu** (revue #470,
> [docs/29 §4](./29-decision-run-objet-de-premier-plan.md)). La décision **D5** tient — on ne
> décompose pas avant validation humaine —, et c'est précisément ce qui a été tranché : supprimer
> l'écran de composition était clair, supprimer le **point de contrôle** ne l'était pas, et il ne
> l'est pas. Les questions de clarification et les sept sections se décident **dans le fil**
> depuis #483 (**livré**, §2.7.5) ; l'entrée de menu **est partie** avec celle de « Composer » le
> 2026-08-28 (#484, **livré**), et `/brief` reste servi et redirigé (§1.1, 307). **Ce qui suit
> décrit donc l'écran d'origine**, qui vit encore et
> dont ce §2.7.5 reprend les partis pris un à un : ils n'ont pas changé de contenu, seulement de
> surface. Un paragraphe ci-dessous garde toute sa force et devient un argument **pour** le
> déménagement : « un run suspendu sur son brief ne crée aucune tâche, donc ni le Kanban, ni les
> grands livres, ni le fil d'activité ne le montrent » — c'est le constat qui fait du run un objet
> de premier plan (#472, §2.4), et c'est lui qui fait du critère 3 de #483 le plus important des
> trois.

Le dernier des quatre écrans, et le **point de contrôle le plus rentable du produit** : corriger un
brief coûte un message, corriger douze tâches coûte douze exécutions (décision D5, #218). Le run est
arrêté ici — en vol, mais immobile — et rien ne repartira sans un geste.

**Place dans la navigation** *(caduc depuis #484 ; l'argument, lui, a été tenu — voir ci-dessous)* —
au **menu**, juste après « Composer un objectif », dont il est
l'autre moitié : on compose, le Chef de projet rédige, on tranche. Au menu bien qu'on y arrive le
plus souvent par la cloche ou par le tableau de bord, et pour une raison qui n'est pas de confort :
un run suspendu sur son brief **ne crée aucune tâche**, donc ni le Kanban, ni les grands livres, ni
le fil d'activité ne le montrent. Une destination qui n'apparaît que le jour où quelque chose
l'appelle est une destination qu'on ne pense pas à ouvrir. La file y est vide la plupart du temps,
et le dit en nommant le projet (#281).

> ⚠ **L'entrée est partie le 2026-08-28** (#484), et l'argument ci-dessus est exactement ce qui a
> rendu ce retrait coûteux plutôt qu'anodin. Un run suspendu ne se montre que par **trois** surfaces
> — le panneau du tableau de bord, la cloche, la carte de run —, toutes trois résolvant leur
> destination par le **menu**. Retirer l'entrée sans elles les aurait éteintes en silence : c'est
> pourquoi #483 les avait déjà fait pointer sur `PAGE_DU_CADRAGE` (§2.7.5), **avant** le retrait et
> non après. Résultat mesurable : #484 n'a touché **aucun** de ces trois fichiers, et un run
> suspendu se voit toujours aux trois mêmes endroits — c'est ce que la précaution achetait.

**Deux attentes, deux écrans, et jamais le même geste proposé.** Le statut du run tranche :

- `en_attente_reponses` (#321) — le Chef de projet a **posé des questions**. On y répond, le brief
  est régénéré en entier. Aucun bouton « approuver » n'est offert : demander d'approuver ce sur quoi
  on vient d'interroger quelqu'un est une impasse. Le brief est là, mais **en lecture** — il va être
  réécrit, le corriger maintenant serait un travail jeté. Le **plafond est annoncé** (« tour 1 sur
  2 ») parce que savoir s'il reste un tour change la façon de répondre. Une réponse **vide** est
  licite et vaut « je ne sais pas » : la question part en **hypothèse explicite** plutôt que d'être
  reposée, ce qui permet de répondre à trois questions sur cinq sans bloquer le run ;
- `en_attente_brief` (#320) — le brief est complet. Les **sept sections** sont lisibles et
  **éditables** (objectif, périmètre, hors-périmètre, contraintes, critères d'acceptation,
  hypothèses, questions), puis **Approuver** / **Refuser**.

**La correction précède l'accord, elle ne le suit pas.** Chaque liste est un champ libre, **une
entrée par ligne** : corriger un brief, c'est réécrire des phrases — un champ par puce
transformerait « retire ces deux critères » en quatre gestes de gestion de liste, et c'est cette
friction-là qui fait approuver sans lire. Ce qui repart est ce qu'on a sous les yeux : un brief
**touché** part corrigé (`brief`, et le bouton le dit — « Approuver la version corrigée »), un brief
**intact** part en `null`, ce qui fait retenir au moteur sa propre proposition sans la faire
retraverser la validation de schéma. Un **refus n'emporte jamais de brief**, même après correction.

**Une section vide se dit « — », elle ne disparaît pas.** « Aucune contrainte » est une affirmation
du Chef de projet, un blanc serait un oubli de l'écran — c'est ce que le schéma partagé garantit en
n'omettant jamais une clé (`packages/shared/schemas/brief.schema.json`, #318). Les **tours de
clarification déjà joués** se relisent au-dessus
du brief, question par question, et une question restée **sans réponse** est nommée telle : une
hypothèse qui sort d'un « je ne sais pas » assumé ne se conteste pas comme une hypothèse que
personne n'a vue passer.

**Le coût est en face de la décision**, dans le même bloc que les deux boutons — pas en tête
d'écran. Deux montants de **nature différente**, et l'écran ne les confond pas : ce qui est **déjà
engagé** est *mesuré* (le grand livre du run, #57 — à ce stade, lire les sources et rédiger le
brief, rien d'autre n'ayant tourné) ; ce que l'accord engage est *estimé*, en **fourchette**, à
partir des critères d'acceptation du brief **tel qu'il serait approuvé** — retirer trois critères
fait baisser l'estimation sous les yeux de qui les retire. Les chiffres viennent de
[docs/09 §4.3](./09-exemple-chiffre.md) et d'aucune mesure de ce run-ci, d'où le « ≈ » et la phrase
qui le dit : un chiffre dont on ignore la provenance ne se conteste pas, donc ne se décide pas. Et
il est rappelé que **refuser n'engage rien de plus** — aucune tâche n'a été créée. C'est la moitié
de l'information qu'on oublie, et celle qui fait la différence entre un refus **rationnel** et un
refus **timide** : sans elle on n'ose pas jeter ce qu'on a déjà payé.

**Ce qui attend est signalé là où on regarde** (#48 pour le patron) : la **cloche** de la barre
supérieure compte les briefs à côté des validations — une seule pastille, parce que la question est
« combien de choses m'attendent ? », mais une étiquette qui **nomme** les deux familles —, et le
**tableau de bord** porte un panneau « Briefs en attente » au-dessus des validations : un brief
suspendu bloque le run entier là où une validation ne retient qu'une tâche. Les deux **acheminent
sans décider**, contrairement aux cartes de validation : sept sections, des questions et un coût ne
tiennent pas dans un panneau, et proposer d'approuver là inviterait à trancher sans lire —
c'est-à-dire à défaire le point de contrôle. L'**ancienneté** de l'attente est dite partout (#321) :
sans elle, un run suspendu est indiscernable d'un run planté.

Implémentation : `apps/web/app/brief/page.tsx` et `apps/web/components/brief/`, contre quatre
routes — `GET /api/executions` (quels runs attendent), `GET /api/executions/{run_id}` (le brief, le
grand livre et la trace, d'un seul appel), `POST /api/executions/{run_id}/brief/decision` (#320) et
`POST /api/executions/{run_id}/brief/reponses` (#321). Les deux dernières sont consignées au
**§6.10** (#323) ; le §6.1 porte le régime du brief au lancement et les deux statuts d'attente.
`apps/web/lib/brief.ts` porte les règles hors JSX (qui attend, comment un
brief se donne à corriger, comment se relit un aller-retour) et `apps/web/lib/estimation.ts` l'ordre
de grandeur avec sa source. Couverture : `apps/web/tests/brief.test.tsx` et
`apps/web/tests/composer-sources.test.tsx` côté UI, [`tests/test_brief.py`](../tests/test_brief.py)
et [`tests/test_clarifications.py`](../tests/test_clarifications.py) côté API (#323).

#### 2.7.5 Le cadrage se décide dans le fil (#483) — **livré**

Deuxième lot du déménagement de #481 : le point de contrôle du §2.7.4 quitte son écran pour la
**conversation**. Un point de contrôle ne vaut que s'il est **lu**, et une décision se lit mieux là
où on a l'échange qui l'a produite que dans un écran qu'il faut aller ouvrir. Rien dans **D5**
n'exige un écran : elle exige un **arrêt** avant décomposition, et un fil arrête aussi bien
([docs/29 §4](./29-decision-run-objet-de-premier-plan.md)).

**Le transport n'a pas bougé d'une ligne, et c'est le critère 1.** Le fil appelle les deux routes du
§6.10 — `POST /api/executions/{run_id}/brief/decision` (#320) et `.../brief/reponses` (#321) — par
le `trancherBrief` / `repondreAuBrief` du contexte global, exactement comme l'écran. **Pas de second
canal** : un canal de décision qui double le premier est un canal dont l'un des deux finit par ne
plus appliquer la même garde, et le fail-safe est ici *hérité* — un bus refermé sans décision fait
lever l'attente et refuser l'action sensible, jamais l'inverse (`controltower/brief.py`). Les
composants non plus ne sont pas réécrits : les sept sections, le formulaire de réponses et le coût
sont ceux de `components/brief/`, montés tels quels — 763 lignes déménagées, zéro recopiée.

**Ce qui change vraiment est l'ordre de lecture**, et c'est tout le gain :

- les **allers-retours déjà joués sont le fil**, déroulés du plus ancien au plus récent, une bulle
  pour les questions du tour et une pour les réponses. Sur `/brief` ils vivent dans un accordéon
  replié (« Voir les échanges ») parce qu'ils y sont un à-côté du geste ; ici ils *sont* la
  conversation, et les replier reviendrait à cacher le fil dans le fil. La règle d'appariement, elle,
  ne bouge pas : `toursDeClarification` est partagée, et le **rang numérote les deux bulles**, la
  position étant la seule identité d'une question (#318) ;
- le **dernier message est ce que le Chef de projet vient de dire** : le brief complet, éditable sur
  place et **en pleine largeur** (sept sections comprimées dans 70 % de colonne feraient de la
  correction une contorsion — c'est-à-dire la friction qui fait approuver sans lire), ou le brief en
  cours de rédaction quand des questions attendent ;
- ce qu'on **écrit** est en bas, à la place de la zone de saisie : le formulaire de réponses, ou le
  coût et les deux boutons.

**Les partis pris du §2.7.4 traversent tous** : un brief **touché** part corrigé (« Approuver la
version corrigée »), un brief **intact** part en `null` — le moteur retient alors sa propre
proposition sans la faire retraverser la validation de schéma —, un **refus n'emporte jamais de
brief**, une réponse **vide** est licite et part en hypothèse explicite, le **plafond est annoncé**
(« tour 1 sur 2 »), et le **coût est en face de la décision**. Aucun n'est reformulé : ils vivent
dans `lib/brief.ts` et dans les composants, que les deux surfaces partagent — `manquesDuBrief` y a
rejoint le reste au passage, parce qu'un contrôle recopié aurait fini par désactiver le bouton d'un
côté et pas de l'autre.

⚠ **Le critère 3 est le plus important des trois, et c'est le seul dont l'échec ne se voit pas
depuis l'écran qu'on regarde.** Un run suspendu sur son brief ne crée **aucune tâche** : ni le
Kanban, ni les grands livres, ni le fil d'activité ne le montrent. Ses trois seules surfaces sont le
**panneau du tableau de bord**, la **cloche** et la carte de run (§2.1) — et toutes trois résolvent
leur destination par le **menu** (`entreeParLibelle`, règle de #191). Laissées sur « Valider le
brief », elles se seraient éteintes **en silence** le 2026-08-28, jour où #484 a retiré l'entrée :
`undefined`, donc `null`, donc un run bloqué que plus rien ne montre. Elles partagent donc une seule constante,
`PAGE_DU_CADRAGE` (`lib/brief.ts`), et bougent ensemble ou pas du tout. Elles continuent d'**acheminer
sans décider**, pour la raison d'origine : sept sections, des questions et un coût ne tiennent pas
dans une carte.

⚠ **Ce lot ne monte aucun fil de messages** et ne double donc pas #268/#269 : il n'y a ni `useChat`,
ni route `/api/chat` dans le cadrage. Ce qui est livré est le **cadrage en forme de conversation**.
**#269 a atterri entre-temps** (§2.9) et les deux se sont rejoints sur la page comme
`CadrageDansLeFil` l'annonçait — « les deux fils se rejoindront sur cette page, ils ne se remplacent
pas » : le cadrage en tête, le fil de messages en dessous, et la frontière n'a pas bougé pour
autant — le cadrage n'a toujours ni `useChat` ni route `/api/chat`, et le fil ne tranche aucun
brief. Ce qu'ils partagent est l'**enveloppe de bulle** (`components/chat/BulleFil`), et rien
d'autre : deux formes de bulle auraient donné deux conversations à l'œil sur un seul écran. Deux
conséquences assumées : le cadrage ne monte **pas de région polie** à lui — ce qui entre dans la file
est déjà annoncé par la région **assertive** du shell (« Arbitrage requis : … », #538), et le redire
poliment le dirait deux fois ; celle du fil, elle, compte les messages et rien d'autre —, et le
renvoi du panneau ne désigne **pas un run précis** (`?run=…`) : il ouvre le cadrage sur le plus
ancien en attente, avec le sélecteur pour les autres, exactement comme `/brief`.

##### La file avait une seconde entrée, que personne ne voyait (#943)

Le retex du 2026-09-11 (constat **G10**) a trouvé le panneau « Cadrage en attente » affirmant
« Aucun cadrage en attente » **pendant** que l'orchestration demandait l'accord dans le fil, sans
bouton pour le donner. Le panneau disait vrai sur ce qu'il regardait : il lit les runs **arrêtés sur
leur brief**, et une proposition de l'orchestration — « Je lance ? » — n'a pas encore de run. La
demande, elle, n'existait que dans une phrase.

Ce qui a changé tient en une ligne de contrat et un partage de places. Le contrat est au §6.15 : la
demande voyage sur le message (`proposition`), et « ce qui attend » se lit **une seule fois** par
`propositionEnAttente` (`lib/brief`), avec `runsEnAttente`, précisément pour que les deux surfaces ne
puissent plus désigner des files différentes. Le partage est celui que ce §2.7.5 tient déjà :

- le **geste va là où on lit la demande** — au pied du fil, à la place de la zone de saisie
  (`components/chat/DemandeDeCadrage.tsx`, monté par le `pied` de `components/Conversation.tsx`). Et
  dans la **forme déjà tranchée** par la carte « Décision » du brief : ce qui part est éditable
  au-dessus, deux boutons en dessous, et le badge « corrigé » dit laquelle des deux versions partira.
  Les trois gestes du critère y tiennent sans en inventer une quatrième — accepter et refuser sont
  les boutons, **amender** est la correction sur place ;
- le **panneau signale et achemine**, comme `PanneauBriefs` : il montre l'objectif proposé et depuis
  quand, et renvoie au bas du fil. Deux boutons pour une seule question, ce serait la poser deux fois
  sur le même écran ;
- le bloc de cadrage **ne remonte pas dans le corps** pour autant. Une proposition est déjà sous les
  yeux, dans le fil qui occupe l'écran : l'y recopier en tête repousserait la conversation vers le bas
  pour redire ce qu'elle dit — ce que #691 a précisément corrigé.

Implémentation : `apps/web/app/chat/page.tsx`, `components/chat/FilDeCadrage.tsx` (la file et son
sélecteur), `components/chat/CadrageDansLeFil.tsx` (la conversation, le chargement du détail et les
deux gestes), `components/chat/DemandeDeCadrage.tsx` (#943) et `components/chat/BulleFil.tsx` —
l'enveloppe de bulle sortie du composant de fil
(`components/Conversation.tsx` depuis #269) pour que les messages (#482) et le cadrage n'aient pas
deux formes sur le même écran.

**Couverture** (#485, lot final) — l'écran est gardé par
[`apps/web/tests/fil-cadrage.test.tsx`](../apps/web/tests/fil-cadrage.test.tsx) (les sept sections
éditables, l'approbation *telle quelle* ou *corrigée* par le canal existant, le refus qui n'emporte
jamais de brief, les questions et leur plafond, les trois surfaces d'acheminement), et la demande de
cadrage du fil par
[`apps/web/tests/demande-cadrage.test.tsx`](../apps/web/tests/demande-cadrage.test.tsx) (#943 : la
règle et son unicité, les trois gestes et ce que chacun envoie, le panneau qui montre la demande et
ne dit « aucun » que lorsqu'il n'y en a pas). Mais **ce que le
déménagement ne devait pas desserrer ne se voit pas de cet écran-là**, et c'est ce que
[`tests/test_brief.py`](../tests/test_brief.py) ⑦ mesure sur le moteur : à l'instant où l'humain est
sollicité, **aucun plan n'a été demandé et aucun exécutant n'a tourné** (D5, #218) — une
décomposition « optimiste » lancée en parallèle de l'attente rendrait pourtant le même rapport final
—, et un **bus refermé sans décision fait échouer le run** au lieu d'approuver par défaut, jusqu'au
bout de la chaîne et non seulement dans l'arbitre. Le canal des questions (§6.10) suit la même règle :
un tour silencieusement sauté ferait approuver un cadrage qu'on présenterait comme éclairci.

#### 2.7.6 La question d'un agent arrive dans le fil, et s'y répond (#1025) — **livré**

Le §6.17 a donné à tout agent outillé un verbe pour **demander** ce qu'il ne sait pas pendant sa
tâche, et une borne au-delà de laquelle il reprend sur l'hypothèse qu'il a annoncée. Le canal
existait des deux côtés ; il n'arrivait **nulle part**. Cette section est l'endroit où il arrive.

**Au pied du fil, à la place de la saisie** — la place que la demande de cadrage occupe déjà
(§2.7.5, #943), et c'est ce que le ticket demande en toutes lettres : « même mécanique que le
cadrage ». Deux moments jumeaux — quelque chose attend un geste, et la conversation qui l'a produit
est sous les yeux — ne devaient pas avoir deux grammaires : même carte `attention`, même en-tête
capitalisé avec son icône et son heure à droite, même libellé au-dessus du champ, même bouton plein
en bas à gauche. Quand les deux attendent ensemble, **les questions passent au-dessus** : une
question porte sur un travail déjà en vol, une proposition sur un travail qui n'a pas commencé, et
c'est la seconde qui remplace vraiment la zone de saisie, son objectif étant éditable.

**Deux surfaces, la même carte** : `/chat` (le fil de l'orchestration, et un aparté `@agent`) et
l'onglet Chat d'une fiche agent. La **colonne de conversation** du shell, elle, n'en porte pas —
comme elle ne porte pas le geste de cadrage : hors de `#contenu-principal`, un écran n'ajoute rien à
ce que le shell rend seul (#929, docs/30 §4.6).

**Quel fil montre quelle question**, en une règle énoncée une fois (`apps/web/lib/questions.ts`) :
le fil de l'**orchestration** les porte **toutes** — il est la porte d'entrée (docs/29) et c'est là
que la cloche achemine ; un **aparté `@agent`** ne porte que les siennes, pour qu'on ne réponde pas
à côté. Une question de `bdd` qui n'apparaîtrait que dans l'aparté avec `bdd` n'atteindrait
personne : il faudrait savoir qu'elle existe pour aller la chercher, ce que le badge existe
précisément pour éviter.

**Les gestes sont dérivés de ce que l'agent a déclaré**, jamais posés par l'écran : `choix` vide → un
champ de texte seul ; `choix` non vide → un bouton par choix, **et** le champ. Répondre d'un geste
n'interdit jamais de répondre en une phrase — les choix d'abord, le champ ensuite, dans le **même**
bloc. Un choix retenu se répond en **recopiant son libellé**, au contrat du §6.17.

**Ce qui se passera sans réponse est écrit avec la question**, sur une ligne à elle : la phrase
`attente` est rendue **telle quelle**, parce qu'elle porte déjà le délai et que la recomposer ferait
deux rédactions du même fait. Passée la borne, la même carte dit ce qui s'est **passé** — l'agent est
reparti sur son hypothèse — sans cesser d'accepter une réponse : la question reste posée, et une
réponse tardive le rattrapera au prochain appel identique (`MemoireArbitrage`, #584).

⚠ **Comment l'écran sait que la borne est passée**, et pourquoi le §6.17 porte un champ de plus. Le
canal ne change pas de statut à la borne — et il a raison, la question sert encore. Restaient deux
recours, tous deux mauvais : lire le chiffre dans la phrase `attente` (juger du texte par un motif,
ce que le dépôt refuse, #746) ou recopier `BornesArbitrage.attente_s` côté navigateur (deux supports
pour un réglage du moteur). D'où **`echeance`**, la borne en **date**, posée à la publication : un
fait porté par le transport, que l'écran compare à son horloge. Vide sur une question d'avant ce
lot, et l'écran dit alors « en attente » sans dire jusqu'à quand.

**Hors du fil, un badge et rien de plus** (deuxième critère). Les questions en attente rejoignent le
compte de la cloche — celui qui répond à *combien de choses m'attendent*, pas *combien de
validations* (#322) — et la cloche les **achemine** vers le fil sans redonner le champ de réponse,
exactement comme elle achemine un brief. Un second endroit où écrire en ferait deux, dont un sans le
contexte, et le canal n'a pas d'autre mémoire que sa conversation. Une **file « Questions »** — carte
de la colonne de propriétés ou écran à part — a été refusée à la veille : le corps de `/chat` porte
déjà deux blocs plus l'`aside`, docs/30 §4 plafonne à trois, et le produit a tranché que ce qui
attend se décide **dans le fil** (#483).

**Répondre n'approuve rien.** Le texte écrit ici n'autorise aucun appel d'outil : un outil classé
`ask` reste refusé sans canal d'arbitrage, qu'une question ait été posée ou non (EF-08, docs/32 §5).
Les deux files ne se rejoignent que dans le **compte** de la cloche.

La forme vient d'une **veille de conception** (LangChain Agent Inbox, GitHub Actions « Reviewing
deployments », Zulip Polls, n8n « Send and Wait for Response ») et d'un **choix rendu sur pièces** par
un regard qui n'en était pas l'auteur — trois variantes rendues sur la vraie stack, dont celle qui
faisait de la question un **message du fil** (écartée : ce qui arrivait après elle la poussait hors
de l'écran, or la seule chose qui attend un humain ne doit pas être la seule à pouvoir disparaître).
Les deux décisions sont consignées sur #1025, sous « ## Veille de conception » et « ## Variante
retenue ». Implémentation :
[`apps/web/components/chat/QuestionDansLeFil.tsx`](../apps/web/components/chat/QuestionDansLeFil.tsx),
[`apps/web/lib/questions.ts`](../apps/web/lib/questions.ts), `app/chat/page.tsx`,
`components/FilChat.tsx`, `components/CentreNotifications.tsx`. Gardé par
`apps/web/tests/question-agent.test.tsx` (#1027) : les gestes sont ceux que l'agent a déclarés, la
phrase d'attente vient de l'API, la carte dit que l'agent est reparti **et reste répondable**, et le
fil de l'orchestration porte toutes les questions là où un aparté ne porte que les siennes.

#### 2.7.7 Le run a atteint son budget : la décision se prend dans le fil (#1182) — **livré**

Quand un run atteint son plafond de dépense, il se **suspend** au lieu d'échouer (§6.1) : sa tâche
coupée est mise de côté, son travail conservé, et rien ne se dépense d'ici la réponse. La question
arrive **au pied du fil de l'orchestration**, juste sous les questions d'agents et les validations —
c'est le run entier qui attend, et le fil colle à son bas : la carte la plus basse est la première
vue —, sur une carte « Budget du run atteint » :

- **trois chiffres au même rang** : *Dépensé*, lu contre le plafond (« 0,22 $US — sur un plafond de
  0,01 $US ») ; *Reste à faire*, en tâches ; *Coût estimé du reste*, en fourchette — **l'estimation du
  brief** (`lib/estimation`, docs/09), appliquée aux tâches qui restent, dite « ordre de grandeur,
  pas une mesure » ;
- **ce qui reste, nommé** tâche par tâche, en cases à cocher — cochée = gardée ; la tâche coupée y
  porte « mise de côté — travail conservé ». **Décocher, c'est réduire** : l'estimation et le plafond
  proposé se recalculent sur ce qui est gardé ;
- **le nouveau plafond**, prérempli (la dépense plus le haut de l'estimation de ce qui est gardé,
  les deux montants écrits sous le champ), modifiable, et vérifié avant de partir : un plafond qui ne
  couvre pas ce qui est déjà dépensé ne se soumet pas. En tokens — le fournisseur ne tarifie pas —,
  rien n'est proposé : l'estimation est en dollars, le plafond s'écrit ;
- **deux boutons qui disent ce qu'ils engagent** : « Relever à X et reprendre », qui devient « Reprendre
  sans N tâches — plafond X » dès qu'on décoche, et « Arrêter le run ». Rien ne relève le plafond sans
  qu'un montant ait été lu sur le bouton ;
- une ligne pour **ce qui se passe sans réponse**, ouverte par le plafond atteint — le run reste
  suspendu, rien ne se dépense — et la **franchise** : ce qui était engagé au franchissement a pu
  dépasser un peu le plafond, un appel modèle ne se tarifant qu'une fois fait.

Le **pied de la carte se suffit** : dans la colonne de conversation, le fil colle à son bas et la
carte, plus haute que la colonne, s'y ouvre sur ses gestes — titre et tuiles au-dessus, hors de vue.
L'aide du champ et la dernière ligne redisent donc le plafond franchi, la dépense et le haut de
l'estimation (relecture de #1182). Et le fil **se recolle quand son pied grandit**, s'il suivait : une
carte tirée de l'état du shell (celle-ci, la question d'un agent) arrive souvent après les messages, et
restait sinon sous le pli, sans geste « Dernier message » pour le dire.

Ailleurs, le statut se lit « **Budget atteint** » (liste des runs, vue d'un run, fil), avec la phrase
« Le run attend une décision sur son budget » et un renvoi « Décider » vers le fil — la quatrième
attente humaine, au même régime que les trois autres (`causeDAttente`, table `ATTENTES`).

La forme vient d'une **veille de conception** (Vercel Spend Management, GitHub Actions « Reviewing
deployments », Replit « Edit usage limit » capturés ; Devin et Cursor lus) et d'un **choix rendu sur
pièces** par le regard neuf, entre trois variantes rendues sur la vraie stack contre un vrai run
suspendu : retenue **A** (un formulaire, les chiffres en tuiles), écartées B (trois options qui
déplient leurs contrôles — « réduire » tout coché relevait le plafond sans le dire) et C (relevé façon
grand livre — des fourchettes par tâche que l'estimation ne fournit pas). Consignées sur #1182, sous
« ## Veille de conception » et « ## Variante retenue ». Implémentation :
[`apps/web/components/chat/PlafondDansLeFil.tsx`](../apps/web/components/chat/PlafondDansLeFil.tsx),
[`apps/web/lib/plafond.ts`](../apps/web/lib/plafond.ts), `components/chat/GestesDuFil.tsx`. Gardé par
`apps/web/tests/plafond-fil.test.tsx`.

### 2.8 🗒️ Journal — l'activité, en plein format et **persistée** *(#249, #250, #478 — **livré**)*

Le fil d'activité a **quitté le tableau de bord pour sa propre entrée de menu**.
Le tableau de bord n'en garde qu'un **aperçu** de quelques lignes, avec le
renvoi « voir le Journal » ; la page, elle, rend le fil entier avec de quoi s'y
retrouver : filtres par **type d'événement** (nommé en français), par **agent**
et par **tâche**, **recherche texte** — qui cherche jusque dans le détail que la
ligne n'affiche pas — et une case **« notable seulement »** qui reprend
exactement le filtre de la cloche, pour que les deux ne puissent pas diverger
sur ce qui mérite l'attention. Les options des listes sont **tirées du fil
lui-même** : aucune liste à maintenir quand le backend enrichit le flux, aucune
option morte.

Ce qu'on lit sur une ligne, ce n'est plus un identifiant suivi d'un statut mais
**qui fait quoi, sur quoi, avec quel résultat** (#250) — « dev a terminé
« Écrire les tests » » plutôt que « tache-42 — Terminée (dev) ». Trois règles
tiennent l'écran :

- **Une rafale se replie en une ligne.** Les N transitions d'une même tâche
  rapprochées dans le temps se comptent (« 4 étapes ») et se déplient dans
  l'ordre où elles se sont jouées — alors que le fil, lui, va du plus récent au
  plus ancien.
- **Rien n'est perdu.** L'identifiant, le statut du bus et le texte libre du
  moteur sont **à un clic**, au même endroit sur toutes les lignes.
- **L'horodatage est relatif** près du présent (« il y a 3 min ») et redevient
  absolu au-delà de la semaine ; l'heure exacte reste en infobulle.

Ce fil a longtemps été **éphémère** par construction : il ne contenait que ce qui
était passé par le WebSocket depuis l'ouverture de la page, si bien qu'un F5
pendant un run d'une heure effaçait tout ce qu'on avait sous les yeux. **Ce n'est
plus le cas depuis #478** : la page **part du journal persisté**
(`GET /api/journal`, §6.2, à la portée du projet actif) et le temps réel s'y
superpose au fil de l'eau, le temps que la lecture suivante le rattrape
(`lib/journal`, `lib/useJournal`). Trois conséquences à l'écran :

- **un rechargement ne perd rien** — c'est l'objet du ticket, et l'écran le dit
  au lieu d'annoncer, comme avant, ce qu'il allait perdre ;
- **une coupure du flux ne vide plus la page** : le bandeau distingue désormais
  « le fil n'avance plus » de « il n'y a rien » — l'historique, lui, reste lisible ;
- **la page est bornée et le dit** : le backend plafonne une page à 200 entrées, et
  la prose annonce le compte affiché sur le total dès que le journal les dépasse.

Les filtres, eux, restent **côté client** sur ce que la page a chargé : le
backend sait filtrer (agent, type, run, période) et c'est le même contrat, mais
les remonter dans l'UI est un autre écran — pagination, états de chargement,
débounce — et pas ce que #478 devait rendre.

Le **journal d'un run** est le même dispositif au filtre près (`?run_id=`) : voir
§2.4.2, où il est **la troisième lecture** de la vue d'un run — son propre onglet
depuis #516, à côté du pipeline et du Kanban.

### 2.9 💬 Chat global — l'écran *(#269, lot 2 de #244 — **livré**)*

`/chat` servait un texte d'attente depuis #190 : l'entrée de menu et la route
étaient réservées pour le chat **global**, annoncées et inertes. Elles portent
désormais le fil, branché sur le canal `orchestrateur` du lot 1 (#268, §6.5) —
« poser une demande sans avoir à choisir d'abord à qui la poser ».

**Ce que l'écran met en place**, dans les places de la règle de sobriété
(docs/30 §4). ⚠ **Ce partage a changé avec #691** — voir « La conversation prend
l'écran » ci-dessous, et docs/30 §4.4 pour ce que le cas `/chat` apprend à la
règle : le **fil** est désormais le seul bloc **permanent** du corps, le
**cadrage** (§2.7.5) n'y occupe une place que lorsqu'il a quelque chose à dire, et
tout le reste va dans la **colonne de propriétés**, la seule des trois places sans
plafond.

- **Le cadrage en attente** (§2.7.5) — en tête **quand la file n'est pas vide**,
  parce que c'est un run **arrêté** qui attend là et que les trois surfaces
  d'acheminement du §2.1 mènent ici : y arriver pour trouver le brief sous le pli
  éteindrait le renvoi qui vient de nous y amener. File vide, il passe dans la
  colonne, où il continue de dire *pourquoi* elle l'est — il ne disparaît pas, il
  **change de place**.
- **Le fil** — conversation avec l'orchestration, historique persisté (donc
  retrouvé au rechargement) et réponse en direct par le WebSocket
  (`chat.message`). Un fil vide s'ouvre sur un mot d'accueil et quatre amorces
  choisies pour montrer la **frontière qui compte** : les deux premières ouvrent
  un run, les deux dernières sont des questions et n'ouvrent rien. Elles sont
  **dérivées du projet ouvert** depuis #942 (`amorcesDuProjet`,
  `apps/web/lib/orchestration.ts`) : les deux premières proposent d'aller voir
  *ce* projet — la première le **nomme** quand son nom tient dans le calibre —
  au lieu de la liste figée qui proposait le backlog de Maestro (constat G9 du
  retex du 2026-09-11). Aucune lecture de disque, aucun appel de modèle : la
  fonction est pure et ne lit que la fiche déjà en mémoire.
- **La colonne** — « Parler à » (les destinataires, l'orchestration en tête),
  « Conversations » (§2.11 : en ouvrir une neuve, retrouver les précédentes) et
  « Ouvert depuis ce fil » (les runs que les messages du fil rattachent, du plus
  récent au plus ancien, avec leur nombre de tâches et le renvoi vers le run).

#### La conversation prend l'écran (#691)

Le reproche de la revue du 2026-08-28 était de mise en page, et il se mesurait :
sur la stack de démo en 1440×900, « Cadrage en attente » occupait le haut de page,
le fil était un conteneur borné `max-h-[60vh] min-h-64 overflow-y-auto`, et
**~270 px de vide** restaient sous le composeur. Le fil défilait *dans sa boîte* :
tourner la molette sur la page ne le touchait pas.

Trois retraits, et le troisième est celui qu'on ne voit pas :

- **le fil n'a plus d'ascenseur à lui.** Plus de `max-h`, plus d'`overflow-y`,
  plus de cadre : il s'étend, et c'est l'ascenseur du `Shell` qui le parcourt — un
  seul ascenseur pour un seul contenu, là où la boîte en donnait deux. Le `flex-1`
  lui fait occuper la hauteur disponible quand la conversation est courte ; c'est
  le couple `flex-1` **sans** `min-h-0` sur la colonne du corps qui rend les deux
  comportements d'un coup (ajouter `min-h-0` par symétrie avec la chaîne du Kanban
  de #248 rendrait exactement l'inverse). La bordure et le fond partent avec la
  boîte : un cadre autour de ce qui occupe déjà tout l'écran ne délimite plus rien ;
- **le composeur reste à quai.** Corollaire du premier retrait et pas un détail :
  le fil défilant désormais avec la page, un composeur laissé en fin de flux
  obligerait à redescendre tout l'historique avant de pouvoir écrire. `sticky
  bottom-0` le colle au bas de l'ascenseur tant qu'il y a du fil sous lui, sur fond
  opaque — sans quoi les bulles défileraient **sous** la zone de saisie, lisibles
  au travers ;
- **ce qui va bien ne s'affiche plus.** « Temps réel connecté » occupait la place
  la plus visible de l'écran pour n'apprendre rien, et il l'occupait **deux fois**
  (barre du cadre *et* en-tête du bloc). Seule la **coupure** reste dite —
  « Reconnexion… » —, parce qu'elle seule explique un fil qui ne bouge plus. Même
  règle que le reste de l'écran : une place se gagne, elle ne se garde pas parce
  qu'on l'avait.

⚠ **Le cadrage cède la première place, il ne la perd pas.** C'est une décision de
*place* et non un retrait d'information : à file vide il passe dans la colonne de
propriétés, et les deux réponses admises à un corps qui déborde sont bien
celles-là — une colonne, ou un second niveau (docs/30 §4.4).

> **Mesuré au banc** (`/banc-mise-en-page`, lot 8, 2026-08-29, fil de 20 messages,
> quatre fenêtres — 375×667, 768×800, 1280×500 et 1536×900) : **RAS partout**,
> aucun débordement horizontal, rien d'inatteignable, aucun conteneur qui rogne.
> Le relevé nomme le porteur, et c'est le point du lot : dans la chaîne du fil
> jusqu'à `<html>`, **un seul** élément défile — le cadre du `Shell`
> (`overflow-y: auto`, 500 px visibles pour 2 518 px de contenu) —, le `<ol>` du
> fil restant en `overflow-y: visible` / `max-height: none` à 2 268 px de haut. Le
> composeur `sticky`, lui, est **dans l'écran** à la fenêtre courte (bas à 500 px
> pour 500 px de fenêtre), celle-là même qui avait attrapé #306. C'est la
> vérification que jsdom ne peut pas faire : `apps/web/tests/chat-pleine-page.test.tsx`
> dit que la boîte n'est **pas déclarée**, le banc dit qu'elle n'est pas là.

#### La mention change de destinataire, elle ne recopie rien

Écrire `@dev …` **depuis le fil global** envoie dans le fil de `dev` — celui-là
même que sert l'onglet Chat de sa fiche — et l'écran bascule dessus **sans
navigation** : un bandeau dit où part le message, un renvoi mène à la vue
détaillée, un bouton revient à l'orchestration. La mention se reconnaît en tête
de brouillon, une fois close par une espace, et seulement sur un nom connu ; dans
tous les autres cas le texte reste tel quel, une mention avalée en silence valant
moins qu'une mention non reconnue.

C'est le seul dessin qui tienne « le fil par agent reste la vue détaillée, et les
deux ne divergent pas ». Recopier le message dans les deux fils aurait donné deux
historiques d'une même conversation, désaccordés dès le premier rechargement :
l'un porte la réponse, l'autre la copie d'avant. Ici il n'y a qu'un stockage, lu
par le même chemin des deux côtés (`GET /api/chat/{agent}`).

#### Un seul composant de fil

La mise en page conversationnelle vit dans `apps/web/components/Conversation.tsx`
et **n'existe qu'une fois** : l'onglet Chat d'un agent
(`apps/web/components/FilChat.tsx`, réduit à son branchement) et cet écran la
montent tous deux, et le lot 13 de « Control Tower v3 — agents » (#265) la
réutilisera plutôt que la fournir — c'est l'arbitrage de #620, ce milestone
passant le premier.

Le **dépôt de sources** (#482 : fichiers glissés ou collés, dossier du poste,
adresse) y a déménagé du même geste, et le chat global en hérite sans une ligne
à lui : c'est ce que `lib/useSourcesComposees` annonçait en se posant hors des
composants — « les deux surfaces de fil n'auront pas à s'accorder sur une copie
chacune ». Elles n'en ont plus qu'une.

Le panneau d'assistance flottant (#123) reste **à part**, à dessein : ce n'est pas
le même objet — une carte bornée posée par-dessus la page qu'on utilise, sans
en-tête de section ni région live —, et les fondre reviendrait à donner à ce
composant un mode « petit », c'est-à-dire deux mises en page dans un fichier qui
existe pour n'en porter qu'une.

> **Le filet a servi au passage** : mettre le fil sur un écran du menu l'a fait
> entrer dans le balayage des cibles de `a11y.test.tsx` (#537), qui a trouvé les
> boutons de sources sous les 24 px de WCAG 2.2 §2.5.8 — `Bouton taille="petite"`
> écrit son propre pas typographique sans déclarer de plancher. Corrigé **à la
> primitive** (`CIBLE_MINIMALE` rejoint `BOUTON_SOCLE`), là où vit déjà le contour
> de focus et pour la même raison : c'est le seul endroit d'où l'on peut promettre
> qu'aucune action du produit n'y échappe. Le défaut n'était visible d'aucun des
> dix écrans tant que le fil vivait dans une fiche agent.

#### Ce qui découle d'un échange est dans le fil

Deux sources, et l'ordre entre elles est le dessin. Le message porte lui-même
`run_id`/`tache_id` (#268, §6.5) : c'est le **rattachement**, persisté, il
survit au rechargement, et c'est lui qui décide s'il y a quelque chose à montrer.
Le reste — combien de tâches ce run a produites, s'il attend un arbitrage — se lit
dans l'**état temps réel du projet actif**, vivant là où le message est figé : une
réponse écrite il y a dix minutes ne pouvait pas savoir qu'une validation serait
demandée depuis. Sous la bulle, donc : le run, ses tâches, la ou les validations
en attente, et les renvois vers l'écran concerné (`/runs/<run_id>`,
`/validations`). Rien à montrer ⇒ rien à rendre — un message ordinaire ne
rattache rien et ne laisse aucun cadre vide.

> **Le renvoi vers une tâche est celui de son run**, et ce n'est pas un raccourci :
> les trois lectures d'un run sont une **bascule** et non trois routes
> (`apps/web/lib/vuesRun.ts`), il n'existe donc aucune URL qui ouvre une tâche.

#### La réponse s'écrit en direct (#695), **sur les trois fils et les deux fournisseurs** (#1222)

Le lot 1 avait construit le canal de streaming (§6.5) et il a attendu son
consommateur jusqu'ici. Deux raisons de ne pas le brancher, et **les deux sont
levées, chacune à sa façon**. Il ne savait pas porter de **sources** — son
`contenu` voyageant en paramètre d'URL, y basculer un fil aurait perdu les pièces
jointes en silence : #692 lui a donné `POST …/flux`, dont le corps est celui de
`POST …/messages`. Et le brancher **ici** aurait été un second chemin d'envoi côté
navigateur : il est donc branché **dans `lib/useChat`**, par où passent les trois
surfaces de fil, si bien qu'il **remplace** le chemin d'envoi au lieu de s'y
ajouter. « Une seule façon de parler à un fil » n'a pas bougé — c'est l'endroit du
branchement qui la respecte, pas l'abstention.

Ce que l'écran y gagne, et ce qu'il devait tenir :

- la **bulle se remplit**, à sa place dans le fil. « … répond… » ne couvre plus
  que l'attente **avant le premier mot** — c'était le défaut de départ, un
  indicateur immobile sur toute la génération où rien ne distinguait une réponse
  longue d'un blocage ;
- **le direct et le persisté ne se dédoublent pas.** La même paire arrive deux
  fois — par le flux, puis par le fil que le `chat.message` du WebSocket fait
  recharger — et `useChat` les fusionne en écartant le doublon (même auteur, même
  horodatage, même contenu : c'est le même objet sérialisé deux fois) ;
- **le suivi du bas reste un choix du lecteur.** Le fil recolle en bas à chaque
  incrément, donc plusieurs fois par seconde ; ce qui permet de remonter lire
  pendant que ça écrit est que le suivi se décide sur le **geste de défilement**
  et non sur l'arrivée du contenu (`lib/defilement`, règle déjà posée pour les
  messages) ;
- **l'arrêt arrête pour de bon.** Le bouton « Interrompre » prend la place de
  l'envoi tant qu'un échange est en vol et appelle `…/arret` (§6.5) : la
  génération est annulée et ce qui a été reçu **rejoint le fil**. Le flux continue
  d'être lu jusqu'à sa trame `interrompu` — abandonner la requête à la place
  laisserait la production s'achever et la réponse entière tomber ensuite,
  c'est-à-dire un arrêt qui n'arrête rien ;
- **une coupure ne perd rien et le dit.** Le message utilisateur est acquis dès la
  trame `debut`, la portion reçue reste affichée et **marquée incomplète** (rien
  ne distinguerait sinon un texte arrêté d'une réponse courte, #693), et le
  brouillon n'est **pas** remis dans la zone de saisie — le message est au fil, l'y
  remettre inviterait à l'envoyer deux fois. C'est `ErreurReponse` qui sépare ce
  cas d'un refus, où rien n'est parti. Le rattrapage d'avant est conservé :
  rechargement REST et reconnexion WebSocket.

Implémentation : `apps/web/lib/useChat.ts` (la consommation), `apps/web/lib/api.ts`
(`diffuserMessageChat`, `arreterFluxChat`, `ErreurReponse`),
`apps/web/components/Conversation.tsx` (la bulle qui s'écrit, l'arrêt),
`apps/web/app/chat/page.tsx`, `apps/web/lib/orchestration.ts` (nom du canal,
accueil, amorces, lecture d'une mention).

##### Le fil de l'orchestrateur écrit lui aussi, et sans phrase gabarit (#1222)

Ce qui précède était vrai du transport et du chat d'un agent, **faux du fil de
l'orchestrateur** : relevé le 2026-09-23 ([docs/42 §4.2](./42-decision-equipe-ajustee-au-plan.md)),
d'après le retex du 2026-09-22 — *« je veux que la réponse s'affiche au fur et à
mesure »*. Trois choses le tenaient immobile, et chacune a sa réponse.

- **Le contrat de réponse mettait la phrase dans la structure.** Le modèle rendait
  un seul objet JSON `{verdict, objectif, reponse}` : la phrase à afficher vivait
  *dans* un objet qu'il fallait avoir entier pour la lire, si bien que « … répond… »
  couvrait toute la génération. Le contrat est **inversé** : la réponse d'abord, en
  clair, puis une **dernière ligne** `%%MAESTRO%% {"verdict": …, "objectif": …}` que
  le canal retire (`_MARQUEUR_VERDICT`, `maestro/controltower/orchestration.py`).
  Le jugement n'a pas changé d'endroit — c'est toujours le **même** appel qui rend
  la réponse et la décision (#685) —, c'est leur **ordre** qui a changé, et il n'en
  fallait pas plus pour que la première n'attende plus la seconde.
- **Il fallait lire ce flux sans jamais laisser filer la dernière ligne.**
  `_LectureDuFlux` publie la prose au fur et à mesure en retenant la queue qui
  pourrait être le début du marqueur (au plus dix caractères, rendus dès que la
  suite dément) : un fournisseur qui coupe `%%MAESTRO%%` en quatre morceaux — tous
  le font — n'en affiche jamais la première moitié. ⚠ **Le repli n'est pas un
  luxe** : une réponse qui *commence* par une accolade ou un bloc de code est lue
  comme l'ancien contrat et **rien n'est publié au fil de l'eau**, exactement comme
  avant ce lot. Un modèle qui n'a pas suivi la consigne dégrade donc le direct, il
  ne casse jamais le fil — et une demande approuvée continue d'ouvrir son run,
  fût-elle préfacée d'une phrase.
- **Le fournisseur compatible OpenAI ne streamait aucun fil.** Il sert désormais
  `stream: true` (`maestro/providers/openai_compat.py`), `stream_options` compris
  pour que streamer ne rende pas l'appel gratuit aux yeux du grand livre — et
  **rejoué une fois sans lui** si l'endpoint le refuse, ce qui est sûr parce que le
  refus tombe avant le premier incrément.

**Et le code n'accole plus de phrase fixe derrière les mots du modèle.** Le fil
disait « C'est parti. Run 96d0c ouvert, statut « En cours » — aucune borne : le run
ira jusqu'au bout. Les tâches apparaîtront au tableau de bord à mesure que la
décomposition les produit. » : deux voix dans une même bulle, dont la seconde
récite. Les faits n'ont pas disparu, ils ont retrouvé leur place —

- l'**identifiant du run** est un champ du message depuis #268 (`run_id`), donc il
  se lit sous la bulle (« Ce qui découle d'un échange est dans le fil », plus haut)
  et il survit au rechargement, ce qu'une phrase ne fait pas mieux ;
- les **bornes réellement posées** sont écrites par le **geste** qui les a posées
  (`chat._geste_de_cadrage`), à l'endroit où quelqu'un les a choisies.

⚠ **Ceci renverse un morceau de #990**, et seulement celui-là : le régime des bornes
s'annonce toujours **dans les deux sens** — c'est la règle de la ligne `plan :` d'un
run d'outillage (#286) —, mais **au moment de lancer**, sur la carte de cadrage qui
le récapitule sans rien ouvrir (§2.7.5). Le redire une fois le run parti n'était plus
un choix affiché : c'était un gabarit, arrivé quand plus personne ne peut rien en
faire. Restait une phrase sur un lancement réussi — « C'est parti. » sur le chemin
du **geste** —, et #1262 a tranché son sort ci-dessous : **remplacée**.

Couverture : `tests/test_chat_global.py` (④bis — plusieurs incréments pour une
phrase, le marqueur jamais affiché *prouvé sur un échantillon fautif*, la carte qui
suit la prose, le lancement qui n'ajoute rien), `tests/test_openai_provider.py` (le
dialecte en flux, son usage, son repli), `apps/web/tests/chat-global.test.tsx` (⑤).

##### La décision d'abord, hors de la réponse (#1427)

Le banc du 2026-10-02 a persisté en tête d'une réponse du fil sans projet la
décision du juge, écrite en clair et en anglais : *« Verdict "projet". Name: … →
folder …. Git available, versionner true. »*, puis la réponse elle-même. Le
modèle décide avant de parler, et le contrat de #1222 ne lui donnait de place pour
sa décision qu'**après** sa réponse : il lui arrivait de la noter là où il était.

L'ordre de la ligne marquée est donc **renversé une seconde fois** : la décision
d'abord, sur la ligne `%%MAESTRO%% {…}`, puis la réponse — qui reste hors de la
structure et s'écrit au fur et à mesure. La réponse est ce qui **suit** la
décision : ce qui la précède n'est jamais publié, et c'est sa **position** qui l'en
écarte, jamais ses mots. L'objet de la décision se lit à sa structure (où il finit
dit où la réponse commence), qu'il tienne sur une ligne ou plusieurs.

- **Le prix est le premier mot**, mesuré le 2026-10-02 sur le vrai modèle (quatre
  essais par contrat, verdict « projet ») : il arrive vers 6,8 s au lieu de 4,7 s
  (médianes), le temps d'écrire le projet proposé et ses trois raisons ; la fin de
  la réponse ne bouge pas. Un échange, dont la décision tient en une vingtaine de
  caractères, ne paie presque rien.
- **L'ordre de #1222 se lit encore** : une décision que rien ne suit était une
  dernière ligne, ce qui la précédait la réponse. Mais rien n'a pu partir avant de
  le savoir : un modèle qui garde l'ancien ordre perd le direct, jamais le fil.
- **Une seconde ligne marquée**, recopiée en queue, arrête la réponse et ne
  s'affiche pas ; la première décision fait foi.

Couverture : `tests/test_chat_global.py` (④ter — la note écrite avant la décision
ni publiée ni gardée, l'ancien ordre lu d'un bloc, la seconde ligne), et
`tests/test_naissance_projet.py` (le constat du banc rejoué sur un fil sans projet).

##### Sur les chemins du geste aussi, le modèle parle et les cartes portent les faits (#1262)

#1222 avait retiré le récital qui **suivait** un lancement. Il restait, sur les
chemins où la personne agit d'un **geste** plutôt que d'une phrase, des textes que
le code écrivait **à la place** du modèle — vus sur le réel au passage du banc du
2026-09-24 (S3) : « C'est parti. » après un accord au bouton ; la proposition
d'équipe d'un projet sans agent (« Avant de lancer « … », il faut une équipe : ce
projet n'a encore aucun agent… Rien n'est créé sans votre validation. »), qui
*remplaçait* la réponse du modèle ; « Équipe créée : Développeur — 1 agent. Je
reprends votre demande : « … ». Je lance ? » ; trois refus (« Entendu, je n'ouvre
rien… », « Entendu : je ne recrute personne… » avant et pendant un run) ; et, côté
renfort (#1227), la demande posée par un run et son échéance passée. Dans une même
conversation, la personne lisait deux voix : celle du modèle, qui s'adapte, et
celle du code, qui récite.

Le partage est désormais le même partout dans le fil de l'orchestrateur :

- les **faits** sont des champs du message, donc des cartes — le run ouvert
  (`run_id`, sous la bulle), la demande reproposée (`proposition`, la carte de
  cadrage), l'équipe à valider (`recrutement`, `EquipeDansLeFil`) et, nouveau,
  l'**équipe créée** (`equipe`, `chat.EquipeRecrutee`) : « Équipe créée : Développeur
  ×2 · QA — 3 agents » se lit **sous la bulle**, dans la suite du message, comme le
  run qu'une réponse a ouvert, avec son renvoi vers l'écran des agents ;
- la **parole** est celle du modèle. Sur un geste, le canal lui donne *ce qui vient
  de se passer* et il écrit la réponse (`RepondeurOrchestration.rediger`,
  `_PROMPT_REDACTION`, registre compris) ; le renfort d'un run passe par le même
  verbe (`ServiceChat.proposer_recrutement` transmet des faits, le répondeur du fil
  rédige). Sur une demande tapée pour un projet sans agent, le modèle **reçoit le
  fait** avant de répondre et écrit lui-même qu'il faut d'abord une équipe —
  **en direct** : sa réponse n'est plus retenue pour être remplacée, et le projet
  sans agent cesse d'être la seule exception au direct de #1222 ;
- les **empêchements** restent au code — objectif perdu, rien de branché, moteur ou
  création qui refusent, modèle qui ne peut pas rédiger (« Je ne peux pas rédiger
  mon message pour l'instant : … », la cause et rien d'autre) : rien ne s'est fait,
  et lui seul le sait. Un modèle muet **ne défait aucun geste** — le run reste
  ouvert, l'équipe créée — et rien n'est fabriqué à la place de ses mots (la règle
  du récit de fin, #1224).

**Le sort de « C'est parti. » : remplacée par la parole du modèle.** Elle avait
été gardée par #1222 pour une raison juste — sur un accord au bouton, aucun modèle
n'avait parlé, et le fil ne se persiste pas vide — et cette raison tombe dès que le
geste a sa rédaction : le modèle accuse réception lui-même, sur un run **déjà
ouvert** (le lanceur passe d'abord : le clic est l'accord, et rien n'attend un
modèle pour l'honorer), sans en recopier l'identifiant qui se lit sous la bulle.
La garder aurait fait d'elle la dernière phrase identique à chaque lancement, dans
un fil où tout le reste est dit par l'orchestrateur ; la question du rendu attendu
— *chaque message se lit-il comme écrit par l'orchestrateur ?* — n'admettait pas
d'exception. Le prix est écrit : un appel modèle court par geste, qui ne retarde
rien de ce que le geste décide.

Couverture : `tests/test_chat_global.py` (⑫ — sur chaque chemin du geste, ce que
le fil dit **est** ce que le modèle a rédigé, à la lettre, et le modèle a reçu les
faits ; un lancement empêché ne le fait pas parler ; un rédacteur muet ne défait
rien ; la demande d'un projet sans agent s'écrit en direct), `tests/test_equipe_au_plan.py`
(③ le relais du renfort transmet des faits, ④ la décision publiée au run porte ce
qui a été recruté, pas les mots), `tests/test_registre_de_langue.py` (la consigne de
rédaction porte le registre, et son appel est rangé), `apps/web/tests/chat-global.test.tsx`
(l'équipe créée se lit sous la bulle, sans phrase du code).

##### La parole ne redit pas les gestes d'une carte (#1339)

La consigne de rédaction disait, pour tout ce que les faits montrent sous le
message, « dis ce que cela change pour lui **et ce qu'il peut faire ensuite** ». La
seconde moitié défaisait la première quand la suite **est une carte avec ses
gestes** : vu sur la vraie stack à la relecture de clôture de #1161, après « Écrire
ce fichier » le fil disait « vous pouvez la valider telle quelle ou me dire ce
qu'il faut y changer », juste au-dessus de la carte qui porte « Écrire ce
fichier », « Pas cette pièce » et « Quelque chose ne va pas ? Dites-le juste en
dessous ». Le modèle n'avait aucun moyen de savoir qu'une carte les montrait, et
plusieurs faits l'y poussaient (« il peut la lancer, l'amender ou la borner d'un
geste »).

La règle se partage désormais en deux, **pour tous les gestes** — la trancher pour
la seule pièce d'outillage aurait décidé en passant de ce que le fil dit après un
run lancé ou une équipe créée :

- **une carte attend sa réponse** — l'accord d'un run, la question d'outillage,
  l'équipe à valider, le projet à déclarer, la pièce à écrire : ses gestes sont
  sous les yeux de la personne, et la parole ne les redit pas, pas même en résumé.
  Elle dit ce qui vient de changer, et ce que la carte ne dit pas ;
- **aucune carte n'attend** — un refus, un run lancé, une équipe déclinée, la
  dernière pièce écrite : rien sous le message ne montre la suite, et la parole la
  dit.

Le modèle sait dans quel cas il est par un **fait dérivé du message**, jamais écrit
chemin par chemin : chaque chemin du geste compose d'abord sa réponse, puis la
rédaction apprend des champs de demande (`chat.CHAMPS_DE_DEMANDE`,
`ReponseChat.porte_une_demande`) qu'« une carte attend sa réponse »
(`chat.faits_pour_la_redaction`) — le renfort d'un run compris. Un chemin neuf qui
pose une demande en informe la rédaction sans rien savoir de cette règle. Les faits
d'un geste, eux, ne décrivent plus les boutons d'une carte.

Couverture : `tests/test_chat_global.py` (⑬ — la consigne sépare les deux cas, le
fait parle ses mots, chaque champ de la réponse est rangé demande ou fait, et chaque
chemin du geste du fil donne le fait là où une carte attend et nulle part ailleurs),
`tests/test_outillage_pieces.py` (après « Écrire ce fichier » et « Pas cette pièce »
la pièce suivante attend, après la dernière et après « plus tard » rien n'attend ;
un projet déclaré dont l'outillage commence), `tests/test_equipe_au_plan.py` (la
demande de renfort attend, son échéance non). Ce qu'un modèle en fait se mesure sur
la vraie stack.

#### Le fil se lit — Markdown, blocs de code, journées (#697)

Le fil rendait le **texte brut** d'agents qui écrivent du Markdown en permanence :
une réponse portant du code s'affichait avec ses backticks, sur toute la largeur
disponible, sous un horodatage à la seconde et sans rien pour séparer deux jours.
Quatre décisions, dont deux de sûreté :

- **le Markdown est rendu, du seul côté de l'agent.** C'est lui qui produit des
  titres, des listes et du code ; ce que l'utilisateur a tapé se relit **tel qu'il
  l'a tapé**, astérisques comprises — sur la seule surface du produit où il est
  l'auteur, le reformater lui ferait dire autre chose que ce qu'il a écrit ;
- **rien de ce qu'un modèle écrit ne devient du balisage.** `lib/markdown` rend un
  **arbre de données**, jamais une chaîne de HTML : il n'y a donc rien à assainir
  et aucun `dangerouslySetInnerHTML` à écrire, et ce qu'un modèle écrirait en
  balises ressort en toutes lettres. Les liens non suivables (`javascript:`) sont
  refusés et laissés lisibles ; un titre de message ne devient jamais un `<h*>` du
  document, qui n'a qu'un plan et ce n'est pas celui d'une réponse. L'analyseur est
  écrit ici plutôt qu'emprunté — trois écarts à CommonMark sont assumés parce que
  ce produit voit passer des `run_id` : `_` n'emphase pas, une emphase ne franchit
  pas la fin de ligne, les listes sont plates ;
- **les journées sont séparées** (`lib/journees`) : sans le trait daté, deux bulles
  à trois jours d'écart se suivaient comme deux répliques ;
- **les états transitoires sont au PIED du fil.** Le défaut n'était pas qu'ils
  manquaient, c'est qu'ils s'inséraient **ailleurs que là où on lit** : « Fil
  illisible » se posait *au-dessus* de la conversation, donc son apparition
  poussait tous les messages d'un coup ; l'échec d'envoi *sous* un composeur
  `sticky`, donc hors de l'écran. Les deux rejoignent la fin du `<ol>` : le fil ne
  grandit plus que par le bas, ce que le recollement suit déjà.

⚠ La bulle en cours rend le **même** Markdown que celle qui la remplacera : rendre
le texte brut pendant le flux puis le mettre en forme à la clôture reformaterait la
réponse sous les yeux — paragraphes qui se recomposent, hauteur qui change d'un
coup. C'est aussi ce qui fait qu'aucun des deux chemins n'échappe à la règle de
sûreté ci-dessus ; un rendu brut pendant le flux serait une seconde porte.

> Ce lot **réalise et solde #265** (« Onglet Chat : une conversation qui se lit »,
> lot 13 de #243) : depuis l'arbitrage #620 les deux surfaces montent le même
> composant, il n'y avait donc pas deux fois le travail à faire.

> L'**assistant flottant** (#123) passe par le même hook, donc par le même chemin
> d'envoi, mais ne montre pas de rendu incrémental : son répondeur produit sa
> réponse en **un seul** incrément (`RepondeurChat.produire` par défaut), il n'y a
> donc rien à écrire au fil de l'eau. Ce n'est pas une surface oubliée, c'est une
> réponse qui n'arrive pas par morceaux.

Couverture (#273, lot 6 de #244) : `apps/web/tests/chat-global.test.tsx`. Ce qu'il
observe n'est pas le texte rendu mais **le canal demandé** à `useChat` — le double
du harnais le note (`canauxDemandes`, même dessin que `porteesDemandees` de #281),
et c'est le seul endroit où « à qui l'on parle » soit observable, le contenu
affiché venant de `poserFilAssistance` quoi qu'il arrive. C'est ce qui rend
opposable la décision la plus facile à défaire de cet écran : **la mention change
de destinataire, elle ne recopie rien**. Le reste suit les quatre décisions de
`mentionEnTete` — en tête, close par une espace, destinataire connu, casse
ignorée, et rien dans le doute — puis « Ouvert depuis ce fil », qui **lit** les
`run_id` du fil et n'y range jamais un run qui a simplement tourné pendant qu'on
avait l'écran ouvert. Depuis #695 il porte aussi le **direct à l'écran** : la
bulle qui se remplit, l'attente réduite à l'avant-premier-mot, la réponse figée
qui se dit, et l'arrêt offert à la place de l'envoi.

La **couture flux → état**, elle, se juge sur le vrai hook et vit donc dans
`apps/web/tests/chat-direct.test.tsx`, le seul fichier à défaire le double de
`tests/setup.ts` (`vi.unmock`) — un fil immobile est exactement ce qu'il faut pour
juger un écran, et exactement ce qui empêche de juger le hook. Il garde les trois
invariants qui se cassent en silence : la réponse s'écrit **et** ne se dédouble
pas, un flux cassé ne perd ni le message ni la portion reçue et le dit en
`ErreurReponse`, et la réponse figée s'efface dès qu'une vraie réponse rejoint le
fil. Côté canal, `tests/test_chat.py` (section ⑤) garde l'arrêt : la trame
`interrompu`, la persistance de ce qui a été reçu, et « rien à arrêter » distingué
d'un arrêt.

Le **lot 8 (#698)** a soldé le reste, et il garde ce que les autres ne pouvaient
pas garder : **ce que le chantier a retiré**. `apps/web/tests/chat-pleine-page.test.tsx`
tient les quatre absences — le fil sans bornage ni au `<ol>` ni au-dessus de lui,
l'état nominal qui ne se dit plus « ni une fois ni deux », les conversations à
l'écran (#696), et le fil qui n'exécute rien de ce qu'un modèle écrit, dans la
bulle **comme dans la réponse en cours**. Côté canal,
`tests/test_chat_pleine_page.py` tient les quatre invariants des lots 2 à 4 (§6.5
et §6.14). ⚠ Une absence est vraie pour **deux** raisons — la bonne, et le fait
que la sonde ne regarde pas au bon endroit —, donc chaque sonde des deux fichiers
**prouve son motif sur un échantillon fautif** avant de conclure (méthode de #534,
#537 et #539) : la boîte d'avant #691 y est reconnue, le badge y est vu quand il
est affiché, un fragment actif y est repéré, et un JSONL d'avant #694 y est
vérifié sans son champ `conversation`. ⚠ **Aucune géométrie** n'y est mesurée
(#308) — ce qui s'y observe est le contrat de mise en page *tel qu'il est écrit* ;
l'effet reste le rôle de `/banc-mise-en-page`.

#### L'orchestrateur montre ce qu'il a lu (#1223) — **livré**

Le fil répondait sur un contexte **figé** : des compteurs, au plus trois runs, le
détail de chaque tâche coupé à 300 caractères. Le 2026-09-22, à « comment je fais
pour tester l'animation ? » — après un run qui venait d'écrire sa doc de lancement
— il a répondu : *« le détail que j'ai ici est tronqué […] je n'ai pas la commande
exacte sous les yeux […] un README y a probablement été créé »*. La réponse était
honnête et inutile : le fichier était à deux pas.

Il **lit** désormais, en lecture seule et borné au dossier du projet :
l'arborescence, le contenu d'un fichier, une recherche dans le projet, et le
détail **complet** d'un run (`maestro.controltower.consultation`). Ce qu'il lit se
voit dans le fil, **avant** sa réponse.

⚠ **Trois propriétés de la lecture, qui ne se défont pas.** Aucun chemin ne sort
de la racine du projet — la résolution est réelle, donc un `..`, un chemin absolu
et un lien symbolique vers `~/.ssh` sont refusés du même geste. Les **secrets**
restent fermés : les motifs `exclus` du projet s'appliquent, et ils retirent
d'office `.env` et `**/secrets/**` (docs/24 §2.5) — c'est la propriété du périmètre
qu'on hérite, comme pour l'analyse d'un projet (#1158). Et **rien n'est jamais
écrit** : écrire dans le projet passe par un run, jamais par une réponse du fil.

Le protocole est **du texte** (`%%LIRE%% {…}`), et c'est une décision : `generate`
et `generate_stream` sont texte seul (`tools=[]`), l'exécution outillée passe par
`run_agent`, et `run_agent` est refusée par le fournisseur compatible OpenAI. Des
appels d'outil natifs auraient rendu ce lot inatteignable sur un Ollama local ;
le marqueur, lui, traverse **tous** les fournisseurs. C'est le pendant du
`%%MAESTRO%%` de #1222, et le même motif.

- **Une seule ligne, repliée** — « A consulté 3 éléments » —, posée **au-dessus**
  du texte de la réponse, en second plan (`text-annexe text-texte-secondaire`,
  aucune carte, aucune couleur d'accent). C'est le compte qu'on lit sans rien
  ouvrir ; les lectures n'apparaissent qu'au dépli, et chaque extrait a son propre
  repli, fermé. La place des trois blocs du corps (docs/30 §4) ne bouge pas : rien
  n'est ajouté à l'écran, tout vit **dans la bulle**.
- **Pendant qu'il répond**, la bulle en cours les affiche **dépliées** et au
  présent (« Consulte 3 éléments… ») : tant qu'aucun mot n'est écrit, ce qu'il lit
  est tout ce qu'il y a à voir. Elles voyagent en trames `etape` du flux SSE
  (§6.5), **distinctes** des `fragment` : la concaténation des `delta` reste
  exactement le message final, invariant dont dépend un client qui recolle sa
  réponse. Elles sont ensuite **persistées** sur le message (`MessageChat.etapes`),
  donc encore là au rechargement.
- **Rien à montrer ⇒ rien à rendre** : un message ordinaire n'a rien lu et ne
  laisse aucune ligne au-dessus de lui — même règle que « Ce qui découle d'un
  échange » et que les sources d'un message.

**La forme a été choisie sur pièces** (#1009) : trois variantes rendues sur la
vraie stack — la ligne repliée, les lectures à plat toujours visibles, la mention
en pied de réponse —, confrontées à deux références capturées en direct le
2026-09-23 (Perplexity, le détail d'un job GitHub Actions) par le sous-agent
`regard-neuf`, qui a retenu la première ; le choix et ses écartés sont consignés
sur le ticket. Ce qui a fait pencher : les lectures à plat occupaient plus de
hauteur que les réponses, et la mention en pied plaçait la preuve **après** ce
qu'elle appuie, contre les deux références.

**L'orchestrateur connaît aussi, sans rien demander, l'équipe réelle du projet**
(rôles, agents, modèles) et **le contenu** de ce qui attend quelqu'un — validations
en attente avec l'acte proposé et sa raison, questions d'agents avec leurs choix et
l'hypothèse de repli. L'aperçu les **comptait** depuis #683 ; il peut désormais en
parler. La frontière entre les deux régimes est une question de taille et de
certitude : ce qui est petit, borné et toujours utile entre dans le contexte ; ce
qui est vaste et dépend de la question se **demande**.

Implémentation : `maestro/controltower/consultation.py` (les quatre lectures et
leur frontière), `maestro/controltower/orchestration.py` (le tour de lecture,
l'équipe, les attentes), `maestro/controltower/chat.py` (`EtapeFil`, le canal
`Etapeur`, la trame `etape`), `apps/web/components/chat/EtapesDuFil.tsx`,
`apps/web/lib/useChat.ts`. Gardé par `tests/test_consultation_orchestrateur.py`,
`tests/test_chat_global.py` et `apps/web/tests/etapes-du-fil.test.tsx`.

#### Il lit le livrable, et la lecture d'un run dit ce que ses tâches ont rendu (#1263) — **livré**

Au bouclage du 2026-09-24, dans une conversation neuve sur le projet de S5 (un
`app.py` et un `README.md` livrés par un run), « Comment je fais pour tester ce
projet ? » a reçu `python app.py` et le nom du README, puis *« je n'ai toutefois
pas lu son contenu exact ni celui d'app.py […] il faudra ouvrir ces fichiers »*. Le
README était lisible. L'orchestrateur n'avait lu que le run, et cette lecture ne
disait de chaque tâche soldée que « détail : démarrage de la tâche ».

- **Ce qu'une tâche a rendu voyage jusqu'à la lecture.** Le moteur consigne depuis
  toujours le texte que l'agent lui remet (`sortie`) ; le pont le jetait, et le
  dernier détail vu restait celui du début. Il voyage désormais dans son propre
  champ, `resultat`, porté par le seul `tache.statut` de l'issue — **à côté** de
  `detail`, qui reste l'erreur d'une issue ou la phrase d'un début, et que la frise
  affiche tel quel. Un événement émis avant ce lot n'en porte pas, et se relit
  comme avant.
- **Le dernier `tache.statut` d'une tâche parle pour elle, vide compris** : une
  tâche réussie ne se raconte plus par son démarrage.
- **La lecture `detail` rend le résultat de chaque tâche soldée**, en retrait sous
  sa tâche, et chacune y garde sa part : les résultats partagent les deux tiers de
  la borne de la lecture (12 000 caractères), avec un plancher par tâche, et une
  part atteinte se dit (« … (résultat coupé à … caractères sur …) »). Une coupe en
  fin de texte aurait fait disparaître les dernières tâches derrière un premier
  compte rendu bavard. Les **faits** que chaque prompt reçoit en gardent 300
  caractères, comme d'un détail : c'est ce qui permet au premier tour de lecture de
  voir nommés les fichiers livrés.
- **Le tour de lecture sait qu'une question sur le livré se répond avec le
  livrable** — le README, le point d'entrée —, qu'un fichier nommé se demande tout
  de suite, et qu'il ne s'arrête pas sur une lecture qui nomme un fichier sans en
  donner le contenu. Ce qu'il lit reste son jugement ; la matière qu'on lui donne,
  elle, est un fait.

Gardé par `tests/test_consultation_orchestrateur.py` §⑦ : le run rejoué par son
**journal** et par le pont (poser les champs à la main laisserait passer le pont
qui jetait la sortie), et la question du bouclage posée à un faux fournisseur **qui
suit la piste** — il ne demande à lire que les fichiers que le canal lui montre
nommés, et ne répond qu'avec ce qu'il a lu : sans le résultat des tâches, il rend
l'aveu du bouclage mot pour mot.

#### Il sait ce que Maestro fera d'un run : la politique de l'équipe, les bornes de chaque run (#1323) — **livré**

Au bouclage du 2026-09-25 (`main` à `aa390ca`, vraie stack, vrai modèle),
l'orchestrateur a affirmé deux fois sur deux une chose fausse sur la **suite** d'un
run. Après la validation de l'équipe de S3 : *« Comme le rangement va déplacer des
fichiers, le run vous demandera votre accord avant de commencer »* — le run n'a
posé aucune demande de validation. Puis, sur le projet de S4 dont le run précédent
avait reçu à son accord la borne « s'interrompt à 1 tokens », la proposition
suivante : *« Si ce réglage n'a pas changé, ce nouveau run a toutes les chances de
s'arrêter pareil. Je ne sais pas où ce plafond a été défini »* — alors que la carte
de la même proposition affichait « Aucune borne », et que le run est allé au bout.
Le modèle devinait parce qu'aucun de ces faits n'était dans ce qu'il recevait.

- **Ce qu'un run fera est un bloc de faits** (`maestro/controltower/regime.py`),
  lu à chaque message : le **cadrage** (un run du fil rédige son brief sans rien
  soumettre à personne — l'accord de la carte est le seul qu'il attend pour
  démarrer), les **actes de chaque agent** selon sa politique réelle, l'**acte que
  l'objectif accepté nomme** (accordé avec le run : ses commandes shell passent
  sans nouvelle demande), **ce qui revient** à la personne et où, **ce qui ne se
  prévoit pas** (une question ou un arbitrage qu'un agent pose de lui-même, un
  renfort), et la **règle des bornes**. Il entre dans le prompt du juge et dans
  les faits des deux gestes qui mettent un run devant la personne — le lancement,
  et l'équipe créée qui repropose la demande. Un refus n'en reçoit pas.
- **La politique est lue là où l'exécution la lira** : l'équipe par
  `catalogue_du_projet` (la règle du routeur), chaque politique par
  `PermissionStore.pour_projet(…).lire` (l'appel de l'exécuteur), à chaque
  message. Le régime se dit avec les phrases de `maestro/agents/regime_d_execution.py`
  (`REGIME_EXECUTION`, `REGIME_PORTEE`), rangées à côté de celles que l'agent lit à la
  fin de son propre prompt système (#1405) : le fil et l'agent décrivent le même régime,
  depuis le même endroit et sous les mêmes clés. Une politique
  **illisible** se dit avec sa cause — l'exécution en ferait un échec de tâche —,
  jamais remplacée par un régime supposé ; un projet sans agent dit qu'il n'a pas
  encore de politique à lire.
- **Les bornes sont un fait du run qui les a reçues.** L'événement de lancement
  porte un champ `bornes` (`{plafond_cout_usd, plafond_tokens, timeout_tache_s,
  parallelisme}`, `null` hors du lancement) ; la projection les garde
  (`EtatExecution.bornes`), l'issue ne les efface pas, et la fiche de chaque run
  les dit — « aucune borne : le run ira jusqu'au bout » comprise, et « non
  consignées » pour un run lancé avant ce lot. Les faits d'un lancement disent
  celles que le geste vient de poser. La règle du bloc dit le reste : une borne se
  pose sur la carte, ne vaut que pour son run, et aucun run n'en hérite.
- **Le cadre dit la règle qu'on en tire, et rien d'autre** : ce que le fil dit de
  la suite d'un run s'appuie sur ces faits, ce qu'ils ne disent pas se dit comme
  non su, une borne passée n'annonce rien du run suivant. Aucune phrase interdite,
  aucun lexique : le modèle reçoit les faits et juge.

Gardé par `tests/test_regime_du_run.py` : les deux situations du bouclage
**rejouées sur l'app entière** (vraie création d'équipe, vraie politique écrite sur
le disque, vrai service d'exécutions ; modèle et moteur en doubles qui **notent
leurs prompts**), une politique réglée entre deux messages qui se dit au second,
une politique illisible dite avec sa cause, puis le rendu du régime agent par agent
et les bornes à travers l'événement, le journal et la projection. Le texte que le
modèle tire de ces faits n'est jugé par aucun motif.

#### Il agit sur les runs : pause, reprise, interruption, relance — proposées, puis confirmées (#1179) — **livré**

« Mets-le en pause », « annule », « reprends celui qui s'est arrêté », « relance-le avec 5 $ de
plus » repartaient en **proposition de run neuf**, ou en renvoi vers un écran : le fil ne savait
qu'ouvrir. Les quatre verbes existaient pourtant, derrière les boutons des écrans des runs (#185,
#349, #477). Le fil les emprunte désormais — **les mêmes services**, jamais une copie — et chaque
geste qui a un effet se **propose** puis se **confirme** : l'orchestrateur ne décide rien de
lui-même (docs/33 ②).

- **Le juge reconnaît la demande**, en langage naturel — « le dernier », « celui d'hier »,
  « celui du tri » —, et rend un sixième verdict, `geste` (§6.15.2), qui nomme l'action et le
  ou les runs que la demande peut désigner. Il désigne à partir des faits des runs, qui portent
  désormais l'**heure de lancement** et, pour un run suspendu, l'**heure de sa pause**.
- **Une carte à confirmer** (`components/chat/GesteSurUnRun.tsx`), au pied du fil comme les
  autres (`useGestesDuFil`) : la **question** au verbe des écrans (« Mettre ce run en pause ? »,
  « Reprendre ce run ? », « Interrompre ce run ? », « Relancer ce run ? »), le **run à ses
  faits** — le badge des écrans des runs, son titre, son identifiant, « Voir le run » —, ce que le
  geste **va faire** dans la phrase que les écrans des runs disent aussi (`lib/gestesRun`), les
  bornes du nouveau run pour une relance (« aucune » comprise), puis un geste principal et « Pas
  maintenant ». « Interrompre », seul geste sans retour, est en ton d'alerte. Aucun champ :
  « plutôt 10 $ » se dit dans le composeur, et appelle une carte nouvelle.
- **Confirmé, le geste passe par le service, et le run est relu** : sous la réponse, une ligne
  **cochée** dit ce qui a été fait et l'état relu — « ✓ Mis en pause · en pause depuis 14:02 » —,
  avec le renvoi vers le run ; le modèle en parle depuis ce fait. Une relance rattache le nouveau
  run au message, comme un lancement.
- **Une demande ambiguë nomme ses candidats au lieu d'agir** : aucune carte, la question dans les
  mots du modèle, et les runs possibles listés sous la bulle, chacun à ses faits et **sans
  bouton** — on répond en mots, et la carte suit.
- **Un geste que l'état du run refuse se dit**, avec la raison du service : **avant** la carte
  quand l'état le rend certain (on ne propose pas de reprendre un run qui travaille), **après** le
  clic quand le temps l'a fait naître (un run soldé entre la carte et la confirmation). Dans les
  deux cas la trace porte le glyphe d'arrêt et la raison, et rien n'a été fait ; avant la carte, une
  phrase revient d'abord sur ce que le modèle venait d'annoncer. Le statut y est dit au libellé
  des écrans (« Échec »), jamais par l'identifiant de la machine à états.
- **La conséquence d'une interruption suit l'état du run** : sur un run en pause, la carte ne
  lui prête pas de tâches en vol — celles qui attendaient ne partiront plus, et seule une tâche
  partie avant la pause, si elle tourne encore, perd son travail. Une fois faite, sa coche est à
  la couleur du texte, jamais au vert : le récit de fin juste au-dessus dit « Run interrompu » au
  ton d'alerte, et le même état ne se lit pas en deux tons.

La forme a été tranchée sur pièces (veille et « Variante retenue » de #1179) : la question qui
nomme le geste et sa cible puis dit ce qui va se passer, d'après l'approbation d'outil de VS Code ;
la cible reconnue à ses faits, d'après le retour arrière de Replit ; la ligne cochée une fois
fait, d'après la trace de VS Code. Une carte compacte (la cible dans le titre) et une transition
« avant → après » ont été écartées par le regard neuf.

Gardé par `tests/test_gestes_du_fil.py` (le juge et le service en double, puis l'app entière sur
le vrai `ServiceExecutions`, pour les quatre gestes, l'ambiguïté et les deux refus) et par
`apps/web/tests/geste-sur-un-run.test.tsx` (la carte, la trace, les candidats, et leur montage
dans le fil de chaque écran).

#### Il règle ce qui attend quelqu'un : répondre à un agent, trancher une validation (#1183) — **livré**

Un run qui attend une personne l'attendait **sur un autre écran** : la question d'un agent (#1023),
la validation d'une action sensible (#48). Le fil voyait les deux depuis #1223, contenu compris,
mais « réponds-lui : prends Postgres », « oui, valide » ou « refuse et archive plutôt » n'y avaient
aucun effet : il ne pouvait que renvoyer vers l'écran concerné. Il les **règle** désormais, sans
changer d'écran, par **le même service** que ces écrans (`ServiceAttentes`), et chaque règlement se
**propose** puis se **confirme** — l'arbitrage des actes reste humain (docs/32) : le fil n'est
qu'un autre endroit où la personne tranche.

- **Le fil nomme ce qui attend.** Le bloc des attentes que le juge reçoit porte désormais, pour
  chaque question et chaque validation, son **identifiant**, l'agent qui la porte et la tâche d'où
  elle vient ; le cadre lui dit de nommer ce qui attend quand on lui demande où en est le travail,
  et de le régler ici. Il rend un septième verdict, `attente` (§6.15.3) : « le développeur demande
  quelle base utiliser : je lui réponds Postgres ? ».
- **Une carte à confirmer** (`components/chat/ReglementDansLeFil.tsx`), au pied du fil comme les
  autres — la grammaire de la carte d'un geste sur un run (#1179), appliquée : la **question** au
  verbe du règlement (« Envoyer cette réponse ? », « Approuver cette demande ? », « Refuser cette
  demande ? »), **ce qui attend** à ses faits — la question de l'agent, ou l'acte de la validation
  dans l'ordre de son écran (« Appel de » et l'outil) —, puis qui le porte ; **ce qui partira**,
  tel quel — la réponse que l'agent lira, citée, ou la raison d'un refus (« Sans raison donnée. »
  sinon) — ; **ce qui va se passer**, dans les mots du service qui le fera (« L'agent attendait
  cette réponse : il la lit et reprend sa tâche. », « L'appel est écarté : l'agent poursuit sa tâche
  sans lui. ») ; puis un geste principal et « Pas maintenant ». « Refuser » est en ton d'alerte.
  Aucun champ : « dis-lui plutôt MySQL » se dit dans le composeur, et appelle une carte nouvelle.
- **Confirmé, le règlement passe par le service** : la réponse parvient à l'agent suspendu, qui la
  lit et reprend ; la décision parvient au moteur, et la tâche reprend — ou l'acte est écarté.
  Sous la réponse, une ligne **cochée** dit ce qui a été fait et ce qui a repris — « ✓ Réponse
  transmise · l'agent attendait cette réponse : il la lit et reprend sa tâche » —, et le modèle en
  parle depuis ce fait. La coche d'un refus est à la couleur du texte, jamais au vert.
- **Un refus porte sa raison, la même que celle de l'écran des validations** : elle voyage dans le
  même champ que le motif d'un refus motivé depuis la carte d'une validation (#272), jusqu'à
  l'événement que le moteur attend, et depuis #1185 **jusqu'à l'agent** : c'est une consigne, dont
  il repart pour choisir une autre action (voir §2.6). La carte l'écrit « Consigne pour
  l'agent », et la suite le dit (« l'agent reçoit votre consigne et replanifie son geste »). Avant
  #1185, la carte écrivait « Raison du refus » et jamais « transmise » : vu sur la vraie stack,
  « votre consigne lui a été transmise avec le refus » promettait ce qui n'avait pas lieu.
- **L'acte d'une validation se lit comme sur sa carte** : « Appel de » et l'outil, puis ses
  arguments en trois lignes au plus — l'acte entier reste sur la carte de la demande, rendue à sa
  place dès que le règlement est tranché ou écarté.
- **Ce qui attend se voit au pied du fil** : les questions d'agents y étaient déjà (#1025) ; les
  **validations en attente** les rejoignent, dans la carte des validations montée telle quelle
  (`CarteValidation`, #1228), refus motivé compris. La question ou la validation qu'une carte de
  règlement vise **sort de sa pile** le temps que la carte attende — une seule carte par décision —,
  et « Pas maintenant » la rend à sa place.
- **Une demande ambiguë nomme ses candidates au lieu d'agir** (deux agents attendent, « réponds-lui
  ») : aucune carte, la question dans les mots du modèle, et les attentes possibles listées sous la
  bulle, chacune dans son encadré, sans bouton.
- **Un règlement que l'état refuse se dit**, avec la raison du service : **avant** la carte (une
  question déjà répondue, une validation déjà tranchée) ou **après** le clic (tranchée sur l'écran
  des validations entre-temps). Rien n'est parti, la trace porte le glyphe d'arrêt et la raison.

Ce ticket **applique** une forme déjà tranchée — celle de la carte proposée puis confirmée de #1179,
qu'il réutilise en toutes lettres, et celle de la carte des validations, écrite par #1228 pour être
montée dans le fil — : il n'a ni veille ni variantes à lui.

Gardé par `tests/test_attentes_du_fil.py` (la carte, la confirmation au clic et tapée, l'échéance
passée, l'ambiguïté et les refus ; la réponse lue par le vrai moteur suspendu sur le vrai canal
des questions, dont la tâche reprend ; la décision rendue au validateur que le moteur attend, sa
raison dans l'événement ; l'app entière, et les codes des routes des écrans inchangés) et par
`apps/web/tests/reglement-dans-le-fil.test.tsx` (la carte, la trace, les candidates, les
validations au pied du fil et leur refus motivé, la sortie de pile).

#### La fin d'un run s'annonce dans le fil, et remet son livrable (#928) — **livré**

Le constat le plus net du retex du 2026-09-11 (G1) : *un run qui se termine ne
prévient personne, et ne dit pas où est le livrable*. Le run avait duré
53 minutes et coûté 12,51 $ ; le livrable fonctionnait ; on ne l'a su qu'en
allant regarder le disque.

L'annonce paraît **dans le fil qui a demandé le travail, à l'heure de la fin** —
un `<li>` du même `<ol>` que les messages, donc elle défile avec eux, dans la
colonne de droite comme sur `/chat` — et **dans la cloche**, où les fins récentes
sont rappelées. Depuis #1290 sa place est son heure (`lib/issueRun`,
`rangDeLaFin`) : après le dernier message écrit avant la fin, puis sous le **récit**
de son run (#1224) quand il y en a un. Empilées au pied du fil, les fins de deux
runs d'une même conversation se lisaient sous le récit du dernier — la carte
« Run en échec » d'un run passé sous le récit d'un run qui venait de réussir.
Le rendu est partagé (`components/runs/AnnonceIssueRun`) : deux recopies auraient
fini par annoncer deux choses différentes de la même fin. Quatre décisions la
portent :

- **tout vient du persisté**, jamais du flux temps réel. `lib/issueRun` croise les
  `run_id` **persistés** des messages (#268) avec les `executions` rechargées par
  le REST — si bien qu'une fin arrivée pendant qu'on regardait ailleurs est là au
  retour. Le flux d'événements, lui, part vide à chaque chargement ;
- **le livrable, c'est la racine du projet du run** — c'est là que le travail
  atterrit dans les deux régimes du moteur (fusion, écriture en place) ;
- **« aucun livrable » s'écrit**, à la place que le chemin occuperait : un run hors
  projet, ou d'un autre projet que celui qu'on regarde, rend sa **raison** et non
  `null` en silence ;
- **deux gestes, jamais un seul** — « Ouvrir le dossier » quand le poste sait le
  faire (la fenêtre, §1.2), « Copier le chemin » **toujours**. Le second n'est pas
  le lot de consolation du premier : c'est lui qui rend le chemin utilisable dans
  un terminal, un explorateur, un ticket.

La cloche marque d'un **point**, jamais d'un second chiffre : sa pastille répond
« combien de choses m'attendent » (#322) et une fin de run n'attend rien. Le point
s'éteint à l'ouverture du panneau, sur l'horodatage de la fin la plus récente et
non sur l'horloge — une fin qui arrive pendant que le panneau est ouvert reste
neuve. Couverture :
[`apps/web/tests/issue-de-run.test.tsx`](../apps/web/tests/issue-de-run.test.tsx).

**La fin atteint la vue de son projet** (#1290). L'écran d'un projet relit son
état sur chaque trame du flux, et ce flux est cadré sur le projet (#277). Or
l'issue d'un run — comme sa pause, sa reprise et le récit de fin — part **sans
projet** de l'hôte qui l'émet : la vue ne la recevait jamais, et un run fini
restait « En cours » jusqu'au rechargement suivant. La pompe de l'API rattache
désormais tout événement sans projet au projet **de son run**, lu dans la
projection (`ControlTowerState.au_projet_de_son_run`), avant de le consigner au
journal et de le diffuser — un seul endroit pour tous les émetteurs, et un run
sans projet n'en reçoit aucun. Sous chaque message, « tâches ouvertes » ne compte
plus que les tâches **non soldées**, lues sur la progression du run (#473) :
« 3 tâches ouvertes » sous un run à « 3/3 soldées » était faux. Couverture :
[`tests/test_appartenance_projet.py`](../tests/test_appartenance_projet.py) (§ ⑨).

##### …et elle se **raconte** : ce qui a été produit, comment l'essayer (#1224) — **livré**

L'annonce ci-dessus dit *où* est le livrable. Elle ne dit ni ce qu'il contient, ni
comment s'en servir, et c'est le constat du retex du 2026-09-22 : la personne avait
le lien du dossier et écrivait *« on ne me dit pas comment tester, pourtant on a
généré une documentation »*.

À la fin d'un run, l'orchestrateur **écrit donc dans le fil qui l'a demandé** un
message rédigé : ce que le run a produit, **comment l'essayer** avec la commande
lue dans le livrable, ce qui reste éventuellement à faire, et les fichiers qui
comptent en **liens qui s'ouvrent d'un geste**. C'est un message ordinaire du fil —
même bulle, même Markdown —, et il **s'ajoute** à l'annonce de #928, qui ne bouge
pas (elle reste la ligne d'événement qui le **suit**, avec ses deux gestes — #1290).

Quatre décisions, et les trois premières sont des refus :

- **le livrable est lu, jamais deviné.** La commande à taper ne se déduit d'aucun
  catalogue de gabarits de projet ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)) :
  elle se lit dans ce que le run vient d'écrire. La lecture emprunte la **chaîne
  d'ingestion existante** (#316) avec une source `dossier` sur la racine du
  projet — donc les mêmes plafonds, le même parcours qui ne suit aucun lien
  symbolique, le même respect du **périmètre** (les gisements de secrets de
  docs/24 §2.5 restent dehors) et le même encadrement de données (ENF-13). Aucun
  nom de fichier n'est privilégié : c'est le modèle qui reconnaît un mode d'emploi
  dans ce qu'il lit ;
- **rien n'est fabriqué.** Un rédacteur injoignable ou muet n'écrit pas une phrase
  gabarit à sa place : le récit n'est simplement pas posé, et l'annonce de #928
  reste — elle est dérivée du persisté, donc elle ne dépend de rien d'ici ;
- **la fenêtre est bornée, et elle est dite.** Le récit s'écrit quand la fin
  **passe** sur le bus. Un run soldé pendant que l'API était arrêtée revient par
  le rejeu du journal durable (#97), qui ne passe pas par la pompe : ce run-là
  n'aura pas de récit, et c'est précisément le cas que l'annonce dérivée couvre.
  L'idempotence, elle, se tient **sur le fil** — un run ouvert depuis le fil y
  laisse *un* message d'agent portant son `run_id` ; le récit d'une fin en est un
  autre, posé **depuis** cette fin (#1506) — et non dans un registre en mémoire,
  qui ne survivrait pas au redémarrage après lequel un doublon se verrait ;
- **un fichier s'ouvre d'un geste, sans `file://`.** Une destination Markdown qui
  n'est pas une adresse `http(s)` mais un **chemin absolu** devient un geste et
  non une ancre : un `href` vers le disque n'est suivi ni par l'onglet ni par la
  fenêtre (refus consigné dans la veille de #928). La forme lue est celle de
  CommonMark pour une destination à espaces — `[libellé](<C:\Mes projets\app.py>)` —
  et **elle seule** peut devenir un fichier : la forme nue garde exactement la
  conduite de #697, où une destination relative reste du texte lisible.

⚠ **Un seul geste par fichier, et c'est celui que le poste sait faire.** L'annonce
de #928 en pose deux côte à côte parce qu'elle a une ligne à elle ; dans une
phrase, deux boutons par fichier la rendraient illisible. C'est donc un test de
**capacité** (ENF-12, `lib/poste`) : la fenêtre **montre le fichier** dans
l'explorateur — sélectionné, jamais ouvert avec son application, ce qui reviendrait
à exécuter un `.exe` —, l'onglet **copie son chemin**, qui est le second geste de
#928 et non un lot de consolation. Le **nom accessible** dit lequel des deux va se
produire, et le geste **dit ce qu'il a fait**.

⚠ **Un run repris n'a de récit qu'à sa vraie fin** (#1506). Un run a plusieurs fins
quand on le reprend sur son plan (#1391), et l'une d'elles n'en est pas une : la
reprise d'un run dont l'hôte s'est tu le **solde** d'abord — l'issue part sur le
bus pour qu'un hôte encore vivant s'arrête —, puis le remet en vol dans la même
seconde. Le 2026-10-14 (run `fea601a5c629`), le fil a reçu une minute plus tard, run
en cours, le récit de ce solde, avec des faits faux, et la vraie fin n'en a pas eu.
Le récit relit donc la fin qu'il raconte, une fois le livrable et le bilan en main
puis au moment de poser le message : un run reparti entre-temps sera raconté à sa
prochaine fin. Le récit d'un arrêt resté arrêté le temps qu'il s'écrive (une borne,
par exemple) reste vrai à sa date, et ne tient pas lieu de celui de la vraie fin,
qui raconte ce que le run a livré, reprise comprise. Aucune cause n'est lue : seule
la fin, `execution.fin`, fait l'identité d'un récit.

Implémentation : `maestro/controltower/recit.py` (le récit et sa lecture du
livrable), `maestro/controltower/chat.py` (`raconter_la_fin`,
`conversation_du_run`), `maestro/controltower/app.py` (la pompe passe la main
**après** avoir projeté), `apps/web/lib/markdown.ts` + `apps/web/lib/liens.ts`
(la destination qui vise le disque), `apps/web/components/chat/TexteMarkdown.tsx`
(le geste), `apps/web/lib/poste.ts` et `apps/desktop/` (le quatrième verbe du
pont). Couverture : [`tests/test_recit_de_fin.py`](../tests/test_recit_de_fin.py),
[`apps/web/tests/recit-de-fin.test.tsx`](../apps/web/tests/recit-de-fin.test.tsx),
[`tests/test_coque_bureau.py`](../tests/test_coque_bureau.py) — et, sur la vraie
stack avec le vrai modèle, le scénario **S5** de [docs/40 §5](./40-decision-rythme-et-scenarios-de-reference.md).

#### Le fil se lit comme un chat moderne (#1225) — **livré**

La personne, le 2026-09-22 : *« je trouve que le chat est trop robotique et non
informationnel […] je veux une refonte pour que le chat soit plus visuel. Regarde
ce qui est fait pour Claude Code, ChatGPT, etc. »* Le lot 4 de #1221 vient
**après** le streaming (#1222), les lectures (#1223) et le récit de fin (#1224),
pour que la refonte se choisisse sur le vrai contenu et non sur une capacité qui
allait changer (#1167).

La question à laquelle un coup d'œil doit répondre : **à qui je parle, qu'est-ce
qu'il fait en ce moment, et qu'est-ce que je peux faire ici ?** Le fil n'y
répondait sur aucun des trois points. L'identité était un **pied**, posé sous le
*dernier* message d'un tour et **aligné à droite** — c'est-à-dire du côté de la
personne, sous une réponse alignée à gauche : un tour d'agent commençait par du
texte anonyme, et la seule chose qui disait qui parlait n'arrivait qu'après
lecture. L'attente était une ligne d'italique au pied du `<ol>`, sans rapport de
forme avec le tour qui allait s'écrire. Aucun message n'avait d'action. Et la fin
d'un run était un `div` nu quand les cinq autres gestes du fil étaient des cartes.

**La forme a été choisie sur pièces** (#1009, #980), et les pièces sont dans le
ticket : quatre références capturées en direct le 2026-09-23 — **Zulip**
(avatar + nom + heure en tête d'un groupe), **Duck.ai** (pastille + nom
au-dessus de la réponse, rail d'actions sous chaque message), **ChatGPT** (la
demande en bulle, la réponse à plat, les actions en icônes nues ; et le composeur
qui porte `data-announcement-thinking="Réflexion"`), **Perplexity** (« Recherche
terminée 3s », une ligne au-dessus de la réponse) —, puis trois variantes rendues
sur la vraie stack et jugées par le sous-agent `regard-neuf` : **A** l'en-tête de
tour avec médaillon, **B** la gouttière d'identité à la Zulip, **C** la ligne
d'ouverture sans médaillon. A l'emporte ; le choix est consigné sur le ticket sous
« ## Variante retenue ».

Quatre décisions en découlent :

- **un tour s'ouvre par qui parle** — médaillon d'initiale, nom, heure, au-dessus
  du **premier** message de la suite ; le pied passe en `sr-only`, si bien que le
  nom reste annoncé à **chaque** message (la règle de #483 ne bouge pas, elle
  change de place). Le médaillon est une **initiale**, jamais une image
  (docs/30 §6.1), et il est réservé à l'**interlocuteur** : aucune des quatre
  références ne médaillonne l'utilisateur, dont la bulle pleine dit déjà que c'est
  lui — réserve du regard neuf, tranchée à l'implémentation ;
- **ce qu'il fait en ce moment se lit à la place de l'heure**, dans ce même
  en-tête. L'attente cesse donc d'être une ligne d'italique au pied du fil : elle
  est l'en-tête du tour **qui va s'écrire**. ⚠ La règle de #695 ne bouge pas —
  « répond… » ne couvre que l'avant-premier-mot, et s'efface dès qu'un incrément
  arrive : un indicateur immobile sur toute la génération ne distingue pas une
  réponse longue d'un blocage. Ce qui reste alors est l'identité ;
- **chaque message porte ses actions** (`chat/ActionsDuMessage`) — « Copier »,
  sous la bulle, du côté du message, **toujours présentes**. Zulip ne montre les
  siennes qu'au survol : écarté, une action au survol seul est inatteignable au
  doigt et au clavier (WCAG 2.2 §2.5.8, balayé par `a11y.test.tsx`). Rien à
  copier ⇒ rien à rendre ;
- **tout ce qui n'est pas de la prose porte la même enveloppe**
  (`chat/CarteDuFil`) — proposition de run, équipe, question d'agent, question
  d'outillage, sa conclusion, **et la fin d'un run**, qui était le seul `div` nu.
  La fin d'un run la prend en `ton="creuse"` : elle ne demande rien, elle raconte,
  et le parti pris 1 de #928 (« un événement, pas une bulle ») tient — ni avatar,
  ni signature d'auteur. La **cloche**, elle, garde le rendu nu : ce panneau n'est
  pas le fil, et une carte par fin y empilerait des cadres dans 20 rem.

⚠ **Rien de tout cela n'ajoute un bloc au corps de l'écran.** Ces cartes sont
rendues *dans* le fil — au pied de son `<ol>` ou comme un de ses `<li>` —, donc
jamais au premier niveau de `#contenu-principal` : la règle des trois places
(docs/30 §4) et la frontière shell / écran (§1.2) sont inchangées, et
`sobriete.test.tsx` comme `frontiere-shell-ecran.test.tsx` le comptent.

Implémentation : `apps/web/components/chat/BulleFil.tsx` (`EnTeteDeTour`),
`apps/web/components/chat/ActionsDuMessage.tsx`,
`apps/web/components/chat/CarteDuFil.tsx`, `apps/web/components/Conversation.tsx`,
`apps/web/components/runs/AnnonceIssueRun.tsx`. Couverture :
[`apps/web/tests/fil-moderne.test.tsx`](../apps/web/tests/fil-moderne.test.tsx),
et [`apps/web/tests/fil-en-colonne.test.tsx`](../apps/web/tests/fil-en-colonne.test.tsx)
pour le regroupement des tours, que ce lot a fait passer du pied à la tête.


---

### 2.10 🔌 Intégrations MCP — un écran, pas une section des Paramètres *(#270 — **livré**)*

Le pool projet et la bibliothèque curée vivaient dans **Paramètres → Intégrations
MCP** depuis #133, empilés dans une colonne de réglages. Le reproche de la revue
d'usage du 2026-08-05 (parent #244) : elles y sont **au fond de l'écran le moins
visité**, alors qu'elles conditionnent ce qu'un agent sait faire.

**L'argument de la place** est celui qui a déjà sorti « Projets » du menu, pris
par l'autre bout (§2.7.1) : déclarer *avec quoi* Maestro travaille n'est pas un
réglage d'installation. Une intégration décide de ce qu'un agent **peut appeler**,
au même titre que son playbook — d'où son entrée juste après « Agents », dans le
groupe des ressources qui servent le travail, et non dans « Le poste ».

**Ce que l'écran montre**, en trois places (docs/30 §4) :

| Place | Contenu |
|---|---|
| Bandeau de tête | **3 chiffres** — au pool projet, agents équipés (`n / total`, avec renvoi vers « Agents »), secrets à revoir |
| Corps | **2 blocs** — le **pool projet** (identité, mode d'auth, état de chaque secret, retrait, *qui l'utilise*) et la **bibliothèque** recherchable, à **trois sources** depuis #679 (curées, admises, découvertes — [docs/21 §3.5](./21-configuration-mcp.md)) |
| Colonne de propriétés | aucune — l'écran n'a pas de métadonnée à ranger, et s'en donner une ouvrirait la seule place sans plafond avant d'en avoir besoin |

**« Qui l'utilise » est le troisième critère du ticket**, et c'est ce qui manquait
des deux côtés : la fiche d'un agent listait le pool et l'activait (#133), mais
rien ne disait l'inverse — donc rien ne répondait à « puis-je retirer cette
intégration ? ». Chaque ligne du pool nomme donc les agents qui l'ont activée,
chacun étant un lien vers son onglet **MCP & permissions** (`/agents/<nom>/mcp`,
là où l'activation se défait — pas la fiche nue : on y va pour agir).

⚠ **Sans route nouvelle.** L'index de l'API est unidirectionnel
(`core/mcp/activations.json` est rangé *par agent*), mais `GET /api/catalogue`
porte déjà `mcp_activations` sur chaque fiche depuis #133 : le renversement se
fait côté front, en un seul aller. Le backend n'a pas été touché. Et le catalogue
y est une source **secondaire** — s'il ne répond pas, l'écran le dit (« impossible
de dire qui utilise cette intégration ») au lieu d'afficher « aucun agent », qui
serait un contresens sur la question même que l'écran pose.

**L'ancre `/parametres#mcp` reste servie**, et la redirection est **du client**
(`components/parametres/RedirectionAncreMcp`) : un fragment d'URL n'atteint
jamais le serveur, donc `next.config.ts` ne peut pas le voir — il ne saurait pas
distinguer `#mcp` de `#apparence`. Elle emploie `replace` et non `push`, sans quoi
le bouton « Précédent » ramènerait sur la page qui redirige. Prix assumé et
mesuré : sans JavaScript, `/parametres#mcp` rend les Paramètres sans faire défiler
nulle part — la page reste servie, l'ancre n'existe simplement plus.

Implémentation : `apps/web/app/integrations/page.tsx` et
`apps/web/components/integrations/` ; couverture `apps/web/tests/integrations.test.tsx`
et `apps/web/tests/integrations-bibliotheque.test.tsx` (les scénarios #231,
inchangés — ils ont suivi leur sujet). Le reste du comportement est venu au lot 6
(#273) : `apps/web/tests/integrations-pool.test.tsx` — le renversement du
catalogue (`usageDuPool`), les quatre modes d'auth de [docs/21 §2](./21-configuration-mcp.md),
les quatre états du bloc, le retrait et son échec, et surtout les **trois** états
de « qui l'utilise », l'ignorance comprise : rendre un catalogue muet comme un
pool sans utilisateur ferait retirer une intégration en croyant qu'elle ne sert à
rien, c'est-à-dire se tromper **sur la question même** que cet écran pose.

---

### 2.11 💬 Conversations — en ouvrir une neuve, retrouver les précédentes *(#696 — **livré**)*

Le lot 6 de #690, et la moitié écran de « il devrait être possible de démarrer un nouveau chat et
voir l'historique » (revue du 2026-08-28). Le §6.14 a découpé le fil en **conversations** côté API et
laissait l'écran inchangé ; il s'en sert ici. Avant ce lot, `/chat` n'offrait aucun geste pour
repartir de zéro, et un fil de cinquante messages ne se relisait pas pour retrouver la demande
d'avant-hier — le seul rattrapage était « Ouvert depuis ce fil », qui ne liste que les **runs**.

**Une carte, dans la colonne de propriétés — en tête depuis #831.** « Conversations » était posée
entre « Parler à » et « Ouvert depuis ce fil » ; elle **ouvre** la colonne depuis le 2026-09-05 (voir
ci-dessous). L'emplacement est tranché par la règle des trois places ([docs/30 §4](./30-cible-visuelle-control-tower.md)) — une
conversation ouverte est une **propriété du fil**, et la colonne est la seule des trois sans
plafond. En faire un quatrième bloc de corps ferait rougir `apps/web/tests/sobriete.test.tsx`, et ce
serait le bon signal. Le lien causal — on choisit *à qui* l'on parle, la liste étant celle de **son**
fil — n'est plus dit par l'ordre des cartes : il est **nommé** sous le titre de la carte (« celles du
fil avec l'orchestration », « avec @dev »).

**Le chemin qui y mène a été refait par #831** (revue du 2026-08-30 : « consulter la liste des
conversations n'est pas intuitif »). Mesuré à 1920×872, la carte était la troisième de la colonne,
son titre à y = 592 et la première conversation à 726, derrière l'ascenseur propre de la colonne et
sans un indice qu'il y avait une suite ; et rien dans le corps ne nommait la conversation ouverte. La
veille (`/design-veille`, consignée sur le ticket et dans
[docs/30 §5.7](./30-cible-visuelle-control-tower.md)) a tranché cinq partis pris, tous dans le socle :
**l'en-tête du fil nomme la conversation ouverte**, et ce nom est un bouton qui **mène à la liste**
(la carte défile en vue, la ligne ouverte prend le focus) ; la carte passe **en tête** de la
colonne ; une ligne dit **sujet · récence · volume** et l'ouverte se reconnaît à sa **forme** (barre
`accent`, graisse) sur `info-creux`/`info-texte`, plus de `sky-*` brut ; **Nouvelle conversation**
est un geste de tête, dans l'en-tête de la carte ; et la liste est **bornée à huit**, le reste
derrière une bascule qui dit son compte — l'ouverte est toujours rendue. Refusé avec sa raison : une
barre latérale de conversations à gauche du fil, le patron des messageries — la Control Tower a déjà
son menu, et un second rail serait un bloc de corps de plus. Gardé par
`apps/web/tests/chat-pleine-page.test.tsx` (⑤), la sonde de forme prouvée sur la ligne d'avant.

**Un fil vierge s'appelle « Conversation vierge », et c'est l'écran qui le nomme.** L'API laisse le
titre vide tant que rien n'a été dit (§6.14) — elle ne peut pas inventer une phrase qui n'a pas été
prononcée. Ce nom n'est **pas** « Nouvelle conversation », qui est celui du bouton juste au-dessus :
deux commandes voisines sous un même nom accessible ne se distinguent plus à l'oreille. La ligne
ouverte porte `aria-current`, et pas seulement un fond coloré : « celle que je lis » doit s'entendre
autant qu'elle se voit.

**La mémoire ne retient qu'un choix, jamais un défaut** — et c'est ce qui tient « la conversation
ouverte survit à un rechargement ». On n'écrit dans le `localStorage`
(`apps/web/lib/conversationOuverte.ts`, une clé **par agent**, même espace de noms que le thème #118
et le projet actif #279) que lorsque quelqu'un *désigne* une conversation : en ouvrir une neuve, en
rouvrir une ancienne. Sans choix, un rechargement retombe sur « la plus récente », qui *est* celle
qu'on avait sous les yeux — écrire dans une conversation la ramène en tête (§6.14). Les deux moitiés
tiennent le critère ensemble, et la mémoire reste ce qui distingue « je relis un vieux fil » de « je
continue ». Elle est **lue par abonnement** (`useConversationOuverte`, `useSyncExternalStore` comme
`lib/horloge`) et non recopiée dans un état de la page : c'est ce qui la rend insensible au
remontage de la `key` de projet du `Shell` (#281) — un état de page ne survivrait pas au changement
de projet, le stockage, si.

**Une mémoire périmée n'est pas une panne.** Une conversation retenue d'une visite passée a pu
disparaître (fil purgé, poste rebranché sur une autre API) : l'API répond `404`, et laisser l'écran
sur « fil illisible » pour un souvenir périmé serait le pire des deux verdicts. On l'oublie et on
relit la plus récente, **une** fois — un second échec est une vraie panne et remonte comme telle.
Même partage pour la liste : un historique qui n'arrive pas laisse le précédent en place et se
rattrape au rechargement suivant, plutôt que de déclarer illisible une conversation parfaitement
lisible.

**L'historique est celui du destinataire courant**, et rien n'y est filtré par le projet actif. Une
mention `@dev` change de fil (§2.9), donc de conversations : c'est `useChat(destinataire)` qui le
tient, l'écran ne trie rien. Et le fil reste **transverse** (#281) — un `projet_id` voyage avec
l'envoi, jamais avec la lecture. Corollaire assumé : la conversation ouverte est une propriété du
**fil** et non de la vue, donc l'onglet Chat de la fiche `dev` et le `@dev` du chat global montrent
la même — ils lisent le même stockage par le même chemin, exactement comme le §2.9 l'exige des
messages.

**Deux prix, dits plutôt que masqués.** La liste se recharge **quand le fil se recharge** : titre,
dernière activité et nombre de messages sont dérivés des messages (§6.14), donc ils changent aux
mêmes instants — les découpler donnerait un historique qui retarde d'un message. Et changer de
conversation **rouvre la socket**, la lecture dont l'effet dépend ayant changé d'identité ; c'est ce
que fait déjà un changement de destinataire, le geste voisin dans la même colonne, et le bus écouté
étant commun à toute la Control Tower la reconnexion ne perd rien.

Implémentation : `apps/web/app/chat/page.tsx` (la carte et ses lignes),
`apps/web/lib/useChat.ts` (la conversation servie, la liste, les deux verbes),
`apps/web/lib/conversationOuverte.ts` (la mémoire du poste) et `apps/web/lib/api.ts` (les trois
appels du §6.14). Le harnais avait suivi dès ce lot (`apps/web/tests/aides.tsx` — le double de
`useChat` porte une conversation par défaut, un fil sans historique ne faisant auditer qu'une
colonne amputée) ; la couverture, différée au lot 8, vit dans
`apps/web/tests/chat-pleine-page.test.tsx` (③) : l'ordre servi qui n'est **pas** retrié ici, la
conversation lue marquée `aria-current` et elle seule, le nom d'un fil vierge, et les deux gestes —
en ouvrir une neuve, en rouvrir une précédente. Ce que l'écran ne décide pas (identifiant, ordre,
idempotence) est gardé côté canal par `tests/test_chat_pleine_page.py` (④).

---

## 3. Parcours utilisateur clés

> Ces trois parcours sont **schématisés** dans [docs/26 §4 et §7](./26-schemas-cas-usage.md) — le
> parcours A en diagramme de séquence (qui parle à qui, et où le run est en pause), B et C en
> enchaînements d'écrans. Le cycle de vie d'une tâche, qui commande les colonnes du Kanban du §2.2,
> y est au §6.

### Parcours A — De l'idée au livrable
1. L'utilisateur saisit un objectif sur le tableau de bord.
2. Le Chef de projet crée les tickets ; ils apparaissent dans le Kanban.
3. Les agents démarrent en parallèle ; l'utilisateur suit en direct.
4. Une validation est demandée → l'utilisateur approuve.
5. Synthèse finale affichée ; livrables (PR, maquettes…) liés.

### Parcours B — Personnaliser un agent
1. Aller dans **Agents → fiche du Designer → onglet Playbook**.
2. Ajouter une règle de charte dans l'éditeur.
3. Enregistrer (nouvelle version) → s'applique à la tâche suivante, sans redéploiement.
4. Sans quitter la fiche, l'onglet **Chat** permet d'éprouver la règle sur-le-champ.

### Parcours C — Ajuster la capacité
1. Pic de charge sur le développement.
2. Depuis le tableau de bord, la tuile **Agents** renvoie à la liste ; la
   capacité se règle dans **Paramètres → Agents & capacité**.
3. Augmenter le nombre d'instances du Développeur.
4. Plus de tâches `dev` sont traitées en parallèle.

---

## 4. Principes d'UX

- **Temps réel d'abord** : tout changement d'état se reflète immédiatement (WebSocket).
- **L'humain garde la main** : les validations sont visibles et non contournables.
- **Lisibilité du coût** : le coût est affiché partout où une action en génère,
  **à deux décimales** et par un seul formateur — `apps/web/lib/format.ts`, que
  tous les écrans appellent au lieu de reformater dans leur coin (#247). Trois
  rendus qu'on ne confond jamais : « — » (rien n'a été rapporté — inconnu n'est
  pas nul), « 0,00 $US » (zéro rapporté, une vraie mesure) et « < 0,01 $US »
  (une dépense réelle mais sous le centime, cas courant sur un fournisseur
  local, #113). Seules les **graduations d'un axe** échappent aux deux décimales,
  faute de quoi une série de quelques millièmes de dollar les verrait toutes
  tomber sur « 0,00 » ; l'exception est déclarée dans ce même module.
- **Un seul langage visuel** (#245) : icônes, cartes, badges, états vides et
  échelle typographique sont **posés une fois** pour tout le produit
  (`apps/web/components/Icones.tsx`, `Primitives.tsx`, `app/globals.css` — détail
  dans [`apps/web/README.md`](../apps/web/README.md#le-langage-visuel)). Deux
  règles s'y appliquent partout : **plus aucun émoji décoratif** — un
  pictogramme apporte sa propre graisse, sa propre couleur et un rendu différent
  par plateforme, hors d'atteinte de toute cohérence — et **l'icône double le
  libellé, elle ne le porte jamais seule** : elle est décorative (`aria-hidden`),
  parce que « 🤖 dev » n'apprenait rien à qui ne le voyait pas. Cette décision
  est prise **une fois**, en lot socle : traitée écran par écran, la même
  demande de revue aurait produit quatre styles différents.
- **Sobriété opposable — la règle des trois places** (#471 pour la règle, #539
  pour son application et son filet ; [docs/30 §4](./30-cible-visuelle-control-tower.md),
  détail dans [`apps/web/README.md`](../apps/web/README.md#les-trois-places--la-règle-de-sobriété-539)) :

  > Tout ce qu'un écran affiche occupe l'une de **trois places**, et une seule :
  > **1.** le bandeau de tête — au plus **4 chiffres** ; **2.** le corps — au plus
  > **3 blocs de plein format**, les blocs d'**arbitrage** exceptés (ils ne
  > comptent pas et disparaissent quand la file est vide) ; **3.** la colonne de
  > propriétés — tout le reste, sans plafond. Ce qui ne tient dans aucune des
  > trois n'est pas un bloc : **c'est une ligne avec un renvoi**.

  Ce principe-ci diffère des autres sur un point : il se vérifie **par un
  comptage**, donc par une machine (`apps/web/tests/sobriete.test.tsx`), et non
  par le jugement de qui relit. C'est ce qui manquait à #191, qui a épuré le
  tableau de bord **une fois** sans laisser de règle derrière — six mois plus tard
  le compte était refait, chaque ajout étant légitime pris seul. La règle ne dit
  pas « moins », elle dit **où** : la question posée à un ticket n'est plus
  « est-ce utile ? » (ça l'est toujours) mais « **quelle place ?** ». Les deux
  seules réponses à un corps qui déborde sont une **colonne de propriétés** ou un
  **second niveau** — jamais un simple retrait d'information ; c'est ainsi que
  `/couts` est passé de 5 blocs à 3 et `/parametres` de 7 sections à 3 familles.
- **Accessibilité : WCAG 2.2 niveau AA sur les dix écrans**, gardé par quatre
  mécanismes (#537, [`apps/web/README.md`](../apps/web/README.md#le-filet-daccessibilité-537))
  — audit `axe-core` sans violation `serious`/`critical`, `jsx-a11y/recommended`
  en `error`, garde `motion-reduce:` et plancher de 24 px des cibles. **Deux
  exemptions, et deux seulement**, arrêtées par #471 et assumées par écrit
  ([docs/30 §3.5](./30-cible-visuelle-control-tower.md)) : le **graphe de
  pipeline** n'est pas rendu accessible nœud à nœud — aucun motif ARIA n'établit
  comment lire un DAG, et il porte une **alternative textuelle équivalente** (la
  vue Kanban et le journal du run donnent la même information ; et dans la vue
  même, « Les N enchaînements en toutes lettres » rend **toutes** les dépendances,
  y compris celles que le dessin tait depuis #1393, §6.12) —, et le niveau
  **AAA n'est pas visé**, son contraste de 7:1 supprimant la distinction
  primaire/secondaire dont la densité de ces écrans dépend. Ni l'une ni l'autre ne
  dispense d'un critère AA.
- **Vulgarisation & multilingue** : interface multilingue (français par défaut, autres langues activables via i18n), libellés clairs, jargon technique expliqué au survol.
- **Traçabilité** : depuis n'importe quelle tâche, on remonte à la trace complète.

---

## 5. Maquette textuelle du tableau de bord

Tel qu'épuré par #191, rééquilibré par la vague v3, **renversé par #476**, puis
**recentré par #927** : l'arbitrage d'abord, quatre tuiles de tête **resserrées**, le
**run qui tourne avec son pipeline** (§2.1.3), **l'état des runs** groupé par régime
pour tout le reste (§2.1.2), puis un aperçu de l'activité qui renvoie au Journal.
Chaque tuile qui résume un panneau rangé porte le renvoi (`→`) vers la page où il vit.
Les pictogrammes ci-dessous sont ceux de cette maquette, pas ceux de l'écran :
l'interface, elle, n'a plus d'émoji (#245, §4).

> ⚠ **Un bloc `TÂCHES` occupait ici toute la hauteur restante jusqu'au 2026-08-24**
> (#248). Il a cédé la place à **l'état des runs** (#476, arbitrage ① de la revue
> #470, [docs/29 §3](./29-decision-run-objet-de-premier-plan.md)) et se retrouve
> entier dans la vue d'un run (#475, §2.4.2) — colonnes, cartes, détail sur place et
> défilement par colonne compris. Ce qui a changé est sa **portée**, pas son contenu.

```
┌──────────────┬──────────────────────────────────────────────────────────────┐
│ M Maestro    │  Tableau de bord       ● Temps réel    4,80 $     🔔 ☀ ?     │
│              ├──────────────────────────────────────────────────────────────┤
│ ▸ Tableau…   │  VALIDATIONS EN ATTENTE                                      │
│   Composer…  │  « Déploiement en production » — devops  [Approuver][Refuser]│
│   Brief      ├──────────────┬──────────────┬──────────────┬─────────────────┤
│   Runs       │ Run en cours │ Tâches       │ Agents       │ Dépense         │
│   Agents     │ run-2f9c     │ 20           │ 2 occ. 2 lib.│ 4,95 $US        │
│   Chat       │ 5 ouvertes   │ 4 en cours…  │ 4 au total…  │ 3 exécution(s)  │
│   Coûts…     │              │              │ Voir les →   │ Détail par →    │
│   Validations├──────────────┴──────────────┴──────────────┴─────────────────┤
│   Journal    │  RUN EN COURS                             tous les runs →    │
│   Paramètres │   Migrer la facturation                    ● En cours        │
│              │   run-2f9c · ⏱ 12 min · 4,95 $US                             │
│              │   ▓▓▓▓▓▓▓▓▓░░░░░░  12 terminées · 4 en cours — 12/20 soldées │
│              │   Pipeline                      [Tout le graphe][Branche…]   │
│              │   20 tâches · 24 enchaînements · 5 niveaux · jusqu'à 4 …     │
│              │  ┌────────────────────────────────────────────────────────┐  │
│              │  │ [✓ Schéma SQL]──┬─[● API REST     ]──┬─[· Recette   ]  │  │
│              │  │                 │  ⏱ 3 min · 0,84 $ │                  │  │
│              │  │                 └─[· Maquette UI  ]──┘                 │  │
│              │  └────────────────────────────────────────────────────────┘  │
│              ├──────────────────────────────────────────────────────────────┤
│              │  ÉTAT DES RUNS                            tous les runs →    │
│              │  Suspendus 1                                                 │
│              │   Refondre l'onboarding              ● Brief à valider       │
│              │   run-8b1e · il y a 3 h · 0,42 $US                           │
│              │   Le brief attend votre décision · il y a 3 h      Relire →  │
│              │  Soldés du jour 6                          + 1 autre soldé   │
│              │   Corriger l'export CSV                    ● Terminé         │
│              ├──────────────────────────────────────────────────────────────┤
│              │  ACTIVITÉ EN DIRECT                        voir le Journal → │
│              │  il y a 2 min  dev a terminé « Écrire les tests »  4 étapes  │
└──────────────┴──────────────────────────────────────────────────────────────┘
```

Quatre détails de la maquette qui **sont** des décisions : le run qui tourne n'est
**pas** répété dans l'état des runs ci-dessous, dont le groupe *En cours* a disparu
avec lui (#927, §2.1.3) ; le groupe *Interrompus* n'apparaît pas parce qu'il n'y a
rien dedans — un groupe vide ne s'affiche pas — ; « + 1 autre soldé » est la borne des
soldés du jour, seul groupe plafonné (§2.1.2) ; et le dessin du pipeline défile **chez
lui**, dans son cadre, jamais la page. La barre de progression, elle, est celle de la
liste des runs et de la vue d'un run, comptée par le backend (#473) : trois écrans, une
seule mesure.

⚠ Pendant les premières minutes d'un run, le cadre du pipeline ne porte **aucune**
boîte et le dit — « Décomposition en cours : l'orchestrateur écrit le plan de ce
run. » —, la tuile de tête disant « décomposition en cours » à la place du compte de
tâches ouvertes (§2.1.3). C'est le seul moment où le centre de l'écran n'a pas de
graphe à montrer, et c'est justement celui qu'il ne faut pas taire.

---

## 6. Contrats d'API v2 (Phases 5/6) — formes JSON figées

Le cadrage #182 répartit les prochaines améliorations en deux voies
**parallèles** : Phase 5 (socle backend) et Phase 6 (Control Tower front). Pour les rendre
réellement indépendantes, les **formes JSON** des routes à venir ont été **arrêtées ici**
(ticket #183) : la voie front codait contre elles sans attendre le backend réel.

**État de livraison.** La forme est le contrat, et le backend réel l'a remplie **à contrat
identique** : les **exécutions** (§6.1, lot #185), le **journal requêtable** (§6.2, lot #478) et
le **flux SSE d'un fil de chat** (§6.5, lot #268) se servent de
`maestro.controltower.executions` / `maestro.controltower.journal` / `maestro.controltower.chat`,
et la **référence de ticket** (§6.6) voyage avec la tâche. Miroir TypeScript :
[`apps/web/lib/types.ts`](../apps/web/lib/types.ts).

> Les deux formes que seul le mode démo servait — le registre de configuration (§6.3) et les
> propositions de playbook globales (§6.4), `501` en réel — sont **retirées par #1168** avec lui
> ([docs/41 §4](./41-decision-maestro-juge-il-ne-bride-pas.md)) : routes, fixtures et paramètre
> `fixtures` de `create_app` compris.

Ce chapitre est depuis devenu **le** répertoire des formes JSON de l'API, phases 5/6 ou non : les
routes livrées après lui y sont documentées au même endroit et au même niveau de détail plutôt que
dans un second chapitre concurrent (§6.7, les projets de la Phase 7). Une section porte la mention
**livré** quand elle décrit du code réel.

**Où vit le code d'une route** (#1525) : dans le module de son domaine, sous
[`maestro/controltower/routes/`](../maestro/controltower/routes) — exécutions, fil, projets,
outillage, MCP… —, dont la docstring du paquet
([`routes/__init__.py`](../maestro/controltower/routes/__init__.py)) tient la carte et l'ordre
d'inclusion. [`maestro/controltower/app.py`](../maestro/controltower/app.py) n'assemble que
l'application : services, montage, CORS, portier et pompe des événements.

Convention partagée avec les routes existantes : un champ **`null`** vaut « inconnu » et se
distingue d'un zéro ou d'une absence ; les horodatages sont en **ISO-8601 UTC**.

⚠ **Toutes ces routes sont derrière un jeton depuis #638** — §6.21, qui vaut pour le chapitre
entier et pour le flux temps réel : une requête qui ne le porte pas sort en `401`, sans avoir
atteint la route.

### 6.0 Portée projet d'une lecture — `?projet=` (#277) — **livré**

Toutes les lectures qui **agrègent** portent le même paramètre, obligatoire : `GET /api/taches`,
`/api/executions`, `/api/analytics/couts`, `/api/validations`, `/api/journal` et le flux temps réel
`WS /ws/evenements`. Un contrat, pas un paramètre réinventé par endpoint.

| `?projet=` | ce qui sort |
| --- | --- |
| `<id>` | ce qui appartient à ce projet, et rien d'autre |
| `tous` | la vue transverse, travaux sans projet compris — **explicitement demandée** |
| `aucun` | les seuls travaux qui ne relèvent d'aucun projet |
| *omis / vide* | **refus** `422` `{motif: "projet-requis"}` |
| identifiant non déclaré | **refus** `404` `{motif: "projet-inconnu"}` |

Deux partis pris, qui sont le sujet du lot. **« Rien plutôt qu'un mélange »** : une lecture sans
périmètre n'est plus servie « tous projets confondus » en silence — un refus se diagnostique là où
une liste vide se confondrait avec un projet sans activité. Et **un projet inconnu est refusé**,
par la même porte que les refus de `ServiceProjets` (§6.7 : `{motif, message}`), au lieu de rendre
une vue vide : une faute de frappe se lisait « ce projet n'a rien fait ».

Un travail **sans projet** n'entre dans la vue d'aucun projet — on ne devine pas son
rattachement ; `aucun` est la seule vue qui le montre. `tous` et `aucun` sont des **mots réservés** :
les identifiants sont engendrés (`prj-<empreinte>`, §6.7), aucun projet ne peut les masquer.

Le **flux temps réel suit la même règle** : la portée est déclarée à l'ouverture de la socket et le
tri se fait à l'entrée de la file — un événement d'un autre projet n'arrive jamais dans une vue
filtrée. Un refus part **sur la socket** (`{"erreur": {motif, message}}`) avant une fermeture en
`1008`, plutôt qu'en échec de poignée de main, qui serait muet. Corollaire assumé : les événements
transverses par nature (capacité d'un agent, proposition de playbook) ne portent pas de projet et
n'atteignent donc pas une socket cadrée sur un projet — ils restent visibles sous `tous`.

`GET /api/analytics/couts` rappelle dans sa réponse la `portee` servie (`tous` | `aucun` | `<id>`)
à côté de `projet` (l'identifiant, ou `null`) : un total ne se lit pas sans savoir de quoi il est le
total.

Implémentation : [`maestro/controltower/portee.py`](../maestro/controltower/portee.py) — un objet
`PorteeProjet` et son unique prédicat `retient`, partagé par la projection, les analytics, le
journal et la diffusion, de sorte qu'aucune de ces quatre couches ne réécrive « appartient au
projet demandé ».

**Côté front, ce contrat est celui du §2.0** (#281) : la portée passée est l'identifiant du projet
actif, elle n'a **aucun défaut** dans [`apps/web/lib/api.ts`](../apps/web/lib/api.ts) — une lecture
non cadrée ne compile pas —, et `tous` ne subsiste que là où il est justifié : le flux du **chat**,
dont les événements ne portent pas de projet et qu'une socket cadrée ne recevrait jamais.

#### 6.0quater Le projet d'une **configuration d'agent** — `?projet=` (#1038) — **livré**

Depuis que les agents appartiennent à un projet (§2.0, [docs/37 §2.1](./37-decision-equipe-sur-mesure.md)),
les routes qui servent ce qu'un agent **est** portent aussi `?projet=` : `/api/agents`,
`/api/catalogue*`, `/api/playbooks*`, `/api/permissions/{agent}`, `/api/mcp/pool`,
`/api/mcp/activations/{agent}`, `/api/mcp/migration/{agent}` et `/api/agents/{nom}/capacite`.

Le paramètre porte le même nom et vit dans le même module, mais ce **n'est pas la portée du §6.0**,
et les deux écarts sont des décisions :

| | lecture qui agrège (§6.0) | configuration d'agent (ici) |
| --- | --- | --- |
| `<id>` | ce qui appartient à ce projet | la configuration de ce projet |
| `tous` / `aucun` | vue transverse / travaux sans projet | **refus** `404` `{motif: "projet-inconnu"}` |
| *omis* | **refus** `422` `{motif: "projet-requis"}` | les **gabarits** (la racine de chaque dépôt) |

`tous` et `aucun` sont refusés parce qu'une configuration appartient à un projet réel : il n'y a ni
union ni complément à servir, et les accepter rendrait un catalogue mélangé — ce que ce jalon
supprime. Et l'omission n'est pas un refus parce qu'elle ne mène nulle part de transverse : les
gabarits sont un **niveau nommé**, celui que l'analyse d'équipe consultera (#1039), et c'est
exactement ce que ces routes servaient avant ce lot — un appel d'avant répond donc la même chose.

La fiche d'un agent et celle d'un playbook portent la clé `projet` : l'identifiant du projet servi,
ou `null` pour un gabarit. Implémentation :
`resoudre_projet_configuration` dans [`maestro/controltower/portee.py`](../maestro/controltower/portee.py),
et `ConfigurationAgents` ([`maestro/agents/configuration.py`](../maestro/agents/configuration.py)),
qui cadre les six dépôts d'un bloc — une fois par requête, plutôt que six fois.

#### 6.0bis Portée **run** d'une lecture — `?run=` (#473) — **livré**

`GET /api/taches` accepte un **second** périmètre, qui **s'ajoute** au premier au lieu de le
remplacer : `?projet=<id>&run=<run_id>` rend les tâches de ce run, et `?projet=` reste obligatoire
à côté. C'est l'arbitrage du parent #472 appliqué à l'API — *le run s'ajoute au projet, il ne le
remplace pas* : un run appartient à un projet, les deux questions ne sont pas la même, et une vue
qui troquerait l'une contre l'autre obligerait le shell à oublier son projet actif pour ouvrir un
run.

| `?run=` | ce qui sort |
| --- | --- |
| `<run_id>` | les tâches que **ce run a portées**, dans la portée projet demandée |
| *omis / vide* | aucun filtre de run — la lecture d'avant ce lot |
| run sans trace dans la projection | **refus** `404` `{motif: "run-inconnu"}` |

Trois choses à ne pas défaire. **Le paramètre est facultatif, et c'est une dissymétrie voulue** :
« rien plutôt qu'un mélange » (§6.0) répond à « de quel projet parle-t-on ? », question qu'une
lecture ne peut pas ne pas avoir tranchée ; l'absence de run, elle, n'est pas une portée oubliée
mais le Kanban de projet, qui reste la vue par défaut. **Un run inconnu est refusé** en revanche,
par la porte de `projet-inconnu` et pour la raison exacte qui l'y a mis : sur une faute de frappe,
une liste vide se lit « ce run n'a rien fait ».

Et surtout : **l'appartenance d'une tâche à un run se lit dans les événements du run, jamais sur le
`run_id` de la tâche.** Ce champ porte le *dernier* run qui l'a touchée, or un identifiant de tâche
est un slug engendré depuis son contenu (`schema-bdd`, `api-users` — playbook de l'orchestrateur),
donc **partagé** dès que deux runs décomposent le même objectif. C'est le cas nominal d'une
**relance** (§6.1, #349), qui rejoue le brief approuvé : filtrer sur ce champ ferait disparaître de
la vue d'un run les tâches que son propre successeur a reprises. La portée se juge donc sur
`EtatExecution.taches_vues`, qui ne change jamais rétroactivement — d'où l'égalité
`progression.total == nb_taches`, vraie par construction. Depuis #924 cet ensemble comprend aussi les
tâches que le **plan** du run déclare, et pas seulement celles que ses événements ont portées : c'est
là que naît le compte unique des quatre surfaces (§6.0ter).

Implémentation : `PorteeRun` et son unique prédicat `retient`, dans le même
[`maestro/controltower/portee.py`](../maestro/controltower/portee.py) que la portée projet — deux
portées, deux objets, une seule écriture de chaque règle.

Couverture (#480) : `tests/test_run_portee.py` — la table des compartiments et ses deux arbitrages,
la portée et son refus, la composition avec `?projet=`, l'invariant `progression.total ==
nb_taches` et le cas qui a motivé le choix du champ lu — **une relance ne vole pas les tâches du run
qu'elle reprend**.

#### 6.0ter Le compte des tâches d'un run naît **une fois** (#924) — **livré**

Quatre surfaces comptent les tâches d'un run — le **pipeline** (§2.4.4), le **Kanban** (§2.4.2),
l'**en-tête** de la vue du run et l'écran **Coûts** (§2.6) —, et elles le dérivaient chacune de leur
côté. Le retex du 2026-09-11 (G3, C8) a mesuré le résultat sur un seul run :

| Surface | Ce qu'elle annonçait | Ce qu'elle lisait |
| --- | --- | --- |
| Pipeline | « 4 tâches » | `graphe.nb_noeuds` — le **plan** |
| Kanban | **1 carte** | `GET /api/taches?run=` — les tâches qui ont **démarré** |
| En-tête | « 0/1 soldée », puis « 1/2 », « 2/3 », « 3/4 » | `progression.total` — les mêmes, donc un **dénominateur qui grandit** |
| Coûts | **8 tâches** | les `tache_id` des événements, **quatre lignes de fusion comprises** |

Deux causes, pas une, et il fallait les séparer pour les traiter.

**① Le suffixe `:fusion` n'était pas retiré de l'identifiant de tâche.** `bridge.py` reconnaissait
l'étape `<tache>:fusion` (#705) comme une activité d'agent mais ne la dépouillait pas de son
suffixe : l'événement sortait avec `coquille-ui:fusion` pour `tache_id`, c'est-à-dire un
identifiant qui n'est la tâche de personne — compté comme une tâche de plus partout où le flux en
compte, et rendu au grand livre comme une ligne sans agent, sans coût et sans durée. La liste des
suffixes d'activité **vit désormais une fois** (`_SUFFIXES_ACTIVITE`), lue par la reconnaissance
comme par le retrait : c'est le fait de la tenir à deux endroits qui avait échoué, `:fusion` ayant
rejoint le premier et pas le second.

**② Une tâche n'existait qu'en démarrant.** C'est la cause de fond, et son remède **renverse #490** :
`run.plan` posait le graphe « et rien d'autre », en refusant explicitement de créer des cartes pour
que `progression.total` ne diverge pas de `nb_taches`. L'intention était juste, la conséquence
inverse de ce qu'elle visait — les deux restaient bien égaux, mais à un nombre qui **grandissait au
fil de la décomposition**, une tâche n'émettant son premier événement qu'en démarrant. Le plan
**déclare** donc ses tâches, au statut `backlog`, sans agent ni coût ni durée.

Ce qui a tranché : **le graphe disait déjà ce que la projection ignorait.** `EtatNoeud` donne
`backlog` par défaut à un nœud du plan que la projection ne connaît pas encore — « la machine à
états a un mot pour *déclarée, pas encore prise* » (docs/03 §3). La tâche existait donc pour qui
regardait le pipeline, pas pour qui comptait. Poser la carte ne change aucun dessin ; cela rend la
même vérité lisible aux trois autres surfaces.

Le dénominateur est **stable** parce que le plan l'est : `topological_order` est appelé **une fois**,
avant la première exécution (`maestro/plan_run.py`). C'est ce qui a permis d'écarter l'autre réponse
que le ticket envisageait — annoncer la progression autrement tant que la décomposition dure — :
elle répond à un plan qui s'enrichirait en cours de run, ce que celui-ci ne fait pas.

Quatre choses à ne pas défaire :

- **`taches_vues` est l'union du plan et des événements**, jamais le plan seul : les deux moitiés
  apprennent chacune ce que l'autre ignore, et un run **sans plan publié** (journal antérieur à
  #490, producteur minimaliste, run arrêté sur son brief) n'a que ses événements pour se compter.
- **Une carte déjà là n'est jamais touchée.** Le plan précède l'exécution, donc une carte présente
  vient d'ailleurs : d'un rejeu du journal durable, ou du run que celui-ci **relance** (#349), dont
  les tâches portent les mêmes identifiants. La remettre à `backlog` effacerait un état acquis, et
  le Kanban d'un run repris afficherait « à faire » sur du travail fini.
- **Le Kanban gagne une colonne « À faire »** (`backlog` + `prete`), sans quoi les tâches déclarées
  n'auraient aucune place : c'est le premier critère du ticket — *une tâche sans agent assigné a sa
  place dans le Kanban*. Les deux statuts y sont réunis parce que ce qui les distingue (les
  dépendances sont-elles levées ?) n'est pas une question de tableau, et que `progression.py` les
  range déjà ensemble dans `a_faire`.
- **L'écran Coûts lit ce compte et n'en tient plus un à lui** (`CoutExecutionResume.nb_taches`).
  Son tableau **par tâche** garde en revanche sa propre population — une tâche n'y figure que si
  elle a dépensé —, et l'écart entre les deux est légitime : ce ne sont pas les mêmes questions.
  C'est ce que dit le bandeau en nommant ses « N tâche(s) **comptabilisée(s)** ».
- **Le graphe complète le plan des tâches que le run a portées sans qu'il les annonce**, en nœuds
  isolés. La réciproque du point précédent, et elle a été trouvée **en regardant l'écran** (#935) :
  la démo d'alors publiait un plan de quatre nœuds puis exécutait une cinquième tâche — une
  vérification de santé rejouée en boucle —, si bien que le pipeline annonçait « 4 tâches » quand les trois autres
  surfaces en disaient cinq. Faire entrer le plan dans les tâches ne suffisait pas ; il fallait
  aussi faire entrer les tâches dans le graphe. Écrit en **un seul geste** pour les deux régimes :
  sur un run sans plan publié, le complément rend exactement le repli d'avant, nœud pour nœud —
  une règle plutôt qu'une règle et son exception. `plan_connu` continue de répondre à sa seule
  question (le plan a-t-il été publié ?) et non à « d'où vient chaque nœud ».

⚠ **Ce que le renversement a déplacé, et qui n'est pas réparé pour autant** : la perte d'événements
que #699 corrige ne se lit plus dans le compte d'un run (il vient du plan, donc il est juste des deux
côtés) mais dans ses **statuts** — une tâche dont l'issue s'est perdue reste sur `backlog`, pour
toujours, et le run fini s'arrête à 3/5. `tests/test_publication_durable.py` a été repris en
conséquence : son échantillon fautif reste fautif, et le dit avec le symptôme d'aujourd'hui.

Un effet visible que le ticket ne demandait pas, et qu'on assume plutôt que de le contourner : le
Kanban **du projet** (§2.1) montre lui aussi ces cartes, puisqu'elles sont des tâches du projet comme
les autres. C'est le backlog qu'il a toujours prétendu montrer ; ce qui change est qu'il ne commence
plus à la première tâche démarrée.

⚠ **Sur une relance (#349), l'avancement peut reculer** — mesuré : un run B qui reprend un A soldé
affiche `2/2` dès son plan publié, puis `1/2` quand sa première tâche repart. Ce n'est pas le défaut
que le critère interdit (« une tâche *découverte* ne fait pas reculer l'avancement ») : le
dénominateur ne bouge pas, et ce qui recule est le numérateur, parce qu'une tâche **est réellement
rejouée**. C'est le régime que la conception a choisi et que §6.0bis décrit — les cartes sont
partagées entre un run et sa relance (l'identifiant est un slug du contenu) et portent le **dernier**
passage, si bien que la barre et le Kanban d'un même écran comptent toujours la même chose. Le rendre
monotone demanderait un statut **par run**, c'est-à-dire une copie figée par exécution : un autre
chantier, et l'inverse de ce que §6.0bis a tranché.

### 6.1 Exécutions — lancement, suivi, pause, annulation, relance (#185) — **livré**

Piloter un vrai run depuis la Control Tower, sans passer par la CLI. Seule section de ce
chapitre déjà implémentée (`maestro/controltower/executions.py`) : le contrat ci-dessous
décrit le comportement réel, pas une fixture.

- `GET /api/executions` → `ResumeExecution[]` — les runs connus (en cours et passés), récents
  d'abord, chacun avec sa **vitalité** (#348, ci-dessous) et sa **progression** (#473, ci-dessous) :
  état, objectif, progression, début et coût y sont tous, de quoi dresser la liste des runs d'un
  projet sans un appel par ligne.
- `POST /api/executions` → `202` + `ResumeExecution` — lance un run **en arrière-plan** (les
  événements arrivent par le flux existant) et rend son `run_id` immédiatement. Corps
  `LancementExecution`. `422` si l'objectif est vide, un garde-fou est hors bornes — les
  plafonds sont des maximums, ils doivent être **> 0** — ou une **source** est refusée (#317).
- `POST /api/executions/{run_id}/annuler` → `ResumeExecution` — interrompt un run en cours (statut
  `annulee`, `fin` posée). `404` si le run est inconnu, `409` s'il est déjà soldé — un run terminé
  n'est plus interruptible, et le dire vaut mieux que faire croire à une annulation. Servi depuis
  #185, **appelé par l'UI depuis #467** (§2.4.5) : il a vécu trois mois sans qu'aucun écran ne le
  câble, si bien qu'interrompre un run demandait un `curl` hors de l'outil.
  ⚠ **Depuis #466 il solde aussi ce que le run portait** : ses tâches non terminées passent `echec`
  — cause `annulation` (#479), détail en clair — et les agents qui les tenaient redeviennent `libre`,
  instance par instance (#100). Avant, annuler ne soldait *que* le run : `GET /api/taches` montrait
  la tâche encore `en_cours` et `GET /api/agents` son agent encore `occupe`, **définitivement** — la
  projection étant reconstruite par rejeu du journal, l'état faux survivait au redémarrage de l'API
  (constat du 2026-08-24 : une tâche en vol depuis vingt jours sur un run annulé le jour même). Le
  geste vit dans `_solder`, donc `…/relancer` en hérite ; le ramassage d'un hôte mort (#446) le
  rejoue pour l'autre façon dont un run part sans écrire l'issue de ses tâches. Il ne **rattrape
  pas** l'existant : une tâche déjà en l'air aujourd'hui le reste, le correctif ne réécrivant aucun
  journal — la sortir de là demande de republier un `tache.statut` terminal, comme en août.
- `POST /api/executions/{run_id}/pause` → `ResumeExecution` — **suspend** un run en cours (#477,
  ci-dessous) : `en_pause` passe à `true`, le statut ne bouge pas. `404` si le run est inconnu,
  `409` s'il est déjà soldé, **déjà suspendu**, ou `orphelin` (`run-sans-hote`, #1503 : personne
  ne recevrait la pause — il se reprend).
- `POST /api/executions/{run_id}/reprendre` → `ResumeExecution` — **reprend** un run là où il en
  était, **sous le même `run_id`**. Suspendu (#477) : `en_pause` repasse à `false` et les tâches qui
  attendaient repartent. **Interrompu** (#1391, [docs/28 §12.9](./28-decision-frontiere-execution-run.md))
  — soldé par l'extinction ou une borne, en pause ou non, ou `orphelin`, en pause comprise (#1503 :
  une porte que plus aucun hôte ne tient ne se rouvre pas, le run repart) : il repart `en_cours` **sur
  son plan**, les tâches faites gardent leur état et leur sortie, seules la tâche interrompue et
  celles jamais démarrées s'exécutent. La tâche interrompue **repart de sa branche** (#1392) : ce
  qu'elle avait écrit y a été porté quand son run a été éteint, et le message de sa tâche dit à
  l'agent ce qui est déjà fait ([docs/24](./24-projets-locaux-et-poste-de-travail.md)) ; un run
  qui n'a **rien d'acquis** (arrêté avant son plan)
  repart de son brief approuvé, comme `…/relancer`. `404` inconnu ; `409` si le run travaille ou
  attend quelqu'un, s'il est soldé par son issue ou une annulation voulue, ou si sa reprise est déjà
  en train de partir ; `422` sans plan ni brief approuvé ; `503` si son état acquis ne se relit pas.
- `POST /api/executions/{run_id}/plafond` → `ResumeExecution` — **tranche un run arrêté sur son
  plafond de dépense** (#1182, ci-dessous) : `relever`, `reduire` ou `arreter`. `404` inconnu,
  `409` si le run n'attend pas cette décision, `422` si elle ne se tient pas.
- `POST /api/executions/{run_id}/relancer` → `202` + `ResumeExecution` — rejoue un run interrompu
  **sur son brief approuvé** (#349, ci-dessous) et rend le résumé du **nouveau** run. `404` inconnu,
  `409` déjà soldé ou **encore vivant**, `422` sans brief approuvé.
  ⚠ **Un run soldé par l'extinction de Maestro fait exception** (#486) : reconnu à sa `cause`
  (`extinction`), il repart au lieu d'être refusé — c'est le troisième critère du ticket, « un run
  soldé de la sorte doit être reprenable, pas orphelin ». Un run **délibérément annulé** reste
  refusé sous le même statut : seule la cause les sépare, et les confondre reproposerait de
  reprendre un run que quelqu'un venait d'arrêter. Le laissez-passer est **consommé** — la reprise
  re-solde le run en `annulation` —, ce qui garde le garde-fou du double clic.
  ⚠ **Un run lancé depuis le fil a un brief approuvé** (#1174). Il part en mode `auto`, donc sans
  demande ni décision de brief ; son brief atteint la projection par l'étape `brief` du journal, et
  **l'accord donné dans le fil vaut approbation**. Jusque-là, aucun run lancé normalement ne se
  relançait. Un run **relancé** hérite du brief approuvé qu'il reprend, donc se relance encore s'il
  meurt à son tour. En mode `humain`, rien ne change : seule la décision approuve.
- `POST /api/extinction` → `{runs: ResumeExecution[], nb: number}` — **Maestro s'éteint** (#486,
  [docs/28 §11](./28-decision-frontiere-execution-run.md)) : chaque run que cette API porte est
  soldé `annulee` avec la cause `extinction`, son hôte éteint **avec sa descendance**, ses tâches
  soldées et son battement retiré. `200` même quand rien ne tournait (liste vide) : éteindre une
  Control Tower au repos n'est pas une erreur. C'est la porte de l'arrêt **volontaire**, et la
  seule : `scripts/controltower/start.sh` la pousse avant de libérer les ports, depuis ses **deux**
  gestes d'arrêt — `--stop` et la **fermeture de la fenêtre** du navigateur (chien de garde #149,
  #700). L'arrêt **subi** (démarrage qui remplace la session précédente, plantage, `SIGTERM`) passe,
  lui, par le `lifespan`, qui ne touche à rien. La distinction ne se déduit d'aucun signal, elle
  **descend** de l'appelant. La porte est gardée par le jeton comme toute l'API (§6.21) : l'appelant
  la pousse **avec** lui, et seul un `200` dit ce qui a été soldé — un `401`, un `5xx` ou une réponse
  illisible se disent « des runs peuvent rester en vol », jamais « aucun run » (#1355,
  [docs/28 §11.3](./28-decision-frontiere-execution-run.md)).

⚠ **`reprendre` et `relancer` ne sont pas le même geste**, et les confondre coûte un cadrage et un
travail déjà fait : `reprendre` **continue** un run — il rouvre la porte d'un run suspendu, ou
repart sur le plan d'un run interrompu (#1391) — même `run_id`, même plan, ce qui est fait reste
fait ; `relancer` **recommence** un run depuis son brief et repaie une planification, sous un
**nouveau** `run_id`. C'est `reprendre` que l'écran propose sous « Reprendre ».

```jsonc
// LancementExecution (corps de POST /api/executions)
{
  "objectif": "Prototyper un mini-CRM",   // énoncé décomposé par l'orchestrateur
  "plafond_cout_usd": 5.0,                 // null : défaut du moteur
  "plafond_tokens": 200000,                // null : défaut du moteur
  "timeout_tache_s": 600,                  // null : défaut du moteur
  "parallelisme": 3,                       // null : défaut du moteur
  "ticket": { "id": "#42", "url": "https://…/issues/42" },  // null : run sans ticket
  "projet_id": "prj-7f3a",                 // null : run hors de tout projet (#222)
  "sources": [                             // [] ou absent : run sans matière (#317, EF-39)
    { "type": "fichier", "id": "9f2c1ab34de5" },           // téléversé au préalable — §6.8
    { "type": "dossier", "chemin": "D:/refs/maquettes" },  // références, en lecture seule
    { "type": "url",     "valeur": "https://…/spec" }
  ],
  "brief": "humain"                        // humain (défaut) | auto | sans — §6.10, #320
}

// ResumeExecution (réponse)
{
  "run_id": "4f2a91c07b3d",
  "objectif": "Prototyper un mini-CRM",
  // Le **titre** du run (#991) : l'objectif ramené à sa première ligne, coupé au
  // dernier mot entier sous 80 signes. C'est ce que la liste des runs, le fil et
  // l'en-tête d'un run montrent ; `objectif` reste servi entier à côté, et c'est
  // la vue du run qui le donne à lire. Sur un run relancé (§6.11), où le brief
  // approuvé tient lieu d'objectif, les deux n'ont pas le même ordre de grandeur.
  "titre": "Prototyper un mini-CRM",
  // en_cours | terminee | annulee | echec
  // | en_attente_brief | en_attente_reponses  ← suspendu sur son brief (§6.10)
  // | en_attente_arbitrage                    ← suspendu sur un arbitrage (§2.6, #571)
  "statut": "en_cours",
  // vivant | orphelin | indetermine  ← l'hôte du run bat-il encore ? (#348)
  // null sur un run soldé : la question ne se pose pas
  "vitalite": "vivant",
  // Le **second** verdict de veille (#737), et il répond de l'autre question :
  // `vitalite` dit si l'HÔTE est là, celui-ci si le RUN avance. `true` quand le
  // run est suspendu sur un humain depuis plus de `SEUIL_SOUFFRANCE_S` (15 min).
  // Booléen, jamais null : un run soldé — ou au travail, si long soit-il — rend
  // `false`. Dérivé de `statut` + `attente_depuis`, donc **jamais stocké** : ni
  // champ de projection, ni événement, ni migration (§2.6, docs/33 §5.3).
  "en_souffrance": false,
  "mode_brief": "humain",                  // le régime posé au lancement (#320)
  // Depuis quand le run attend un geste humain (#321) — l'horodatage de
  // l'événement qui l'a suspendu, `null` dès qu'il repart ou qu'il est soldé.
  // Une seule question pour les **trois** attentes, donc un seul champ : sans
  // elle, une attente est indiscernable d'un run planté. Sur un arbitrage (#571)
  // c'est celle de la **première** demande en vol, jamais de la dernière.
  "attente_depuis": null,
  "tour_clarification": 0,                 // tour de questions en cours (#321)
  "tours_clarification_max": 2,            // 0 : aucun tour prévu
  "brief_approuve": true,                  // un humain a validé le cadrage (#349)
  "reprise_de": "",                        // "" : ce run ne reprend personne (#349)
  // Le run est-il **suspendu** (#477) ? Un drapeau à côté du statut, pas dedans :
  // un run en pause reste `en_cours` — ou `en_attente_brief` —, les deux étant
  // vrais en même temps. Toujours `false` sur un run soldé.
  "en_pause": false,
  "nb_taches": 5,
  // Où en est le run (#473) — compté ici, sur la machine à états du moteur.
  // `total` vaut `nb_taches` ; `soldees` = terminees + echecs + bloquees.
  "progression": { "a_faire": 1, "en_cours": 1, "bloquees": 0, "terminees": 2,
                   "echecs": 1, "autres": 0, "soldees": 3, "total": 5 },
  // **Pourquoi** le run s'est arrêté (#479) — un code parmi les cinq ci-dessous,
  // "" quand il n'y a rien à dire. Vient **en plus** du détail, jamais à sa place,
  // et n'est porté que par un run **soldé** : un run qui repart la perd.
  "cause": "",
  "cout_usd": 0.1665,                      // null : aucun coût rapporté
  "ticket": { "id": "#42", "url": "https://…/issues/42" },  // null : sans ticket
  "projet_id": "prj-7f3a",                 // null : hors de tout projet
  "sources": [                             // [] : aucune — les sources **résolues** (#315)
    { "type": "fichier", "nom": "CDC-v2.docx",
      "chemin": "…/core/ingestion/4f2a91c07b3d/CDC-v2.docx",   // où la matière a atterri
      "valeur": "", "taille": 184320, "lecture_seule": true }
  ],
  "debut": "2026-07-30T09:00:00+00:00",
  "fin": null,                             // null tant que le run est en cours
  "rapport": { … }                         // ReadingReport (§6.8) — **seulement** au lancement
}
```

**Un run dit où il en est, et le compte se fait ici** (#473). `progression` répartit les tâches du
run sur la machine à états du moteur ([docs/03 §3](./03-modele-de-donnees.md)) — **jamais recomptée
par le front**, qui ne verrait de toute façon que les tâches qu'il a chargées : une barre de
progression y mesurerait sa propre pagination. La table est le contrat partagé
([`maestro/controltower/progression.py`](../maestro/controltower/progression.py)) ; une colonne de
Kanban la lit plutôt que d'inventer sa correspondance.

| compartiment | statuts de tâche rassemblés |
| --- | --- |
| `a_faire` | `backlog`, `prete`, `assignee` |
| `en_cours` | `en_cours`, `en_attente_validation` |
| `bloquees` | `bloquee` |
| `terminees` | `terminee` |
| `echecs` | `echec` |
| `autres` | tout statut absent de la table |

Trois précisions qui sont le contenu du contrat. **`assignee` compte pour « à faire »** : la tâche a
un exécutant mais n'a pas commencé, et c'est ce que « à faire » veut dire dans une barre — la
colonne « Assignées » du Kanban (§2.2) est la même population, vue autrement. **`autres` n'est pas
une commodité** : sans lui, un statut nouveau disparaîtrait du compte et `total` cesserait
silencieusement d'égaler `nb_taches` ; un compartiment visible à 1 se remarque, une somme fausse
non. **`soldees` est servi plutôt que laissé à déduire** (`terminees + echecs + bloquees`, les trois
statuts terminaux du moteur) : une barre se dessine par `soldees / total`, sans que le client ait à
savoir lesquels des compartiments sont terminaux — ce qui serait la machine à états réécrite
ailleurs, c'est-à-dire exactement ce que le critère interdit.

Les tâches comptées sont celles que le run a **lui-même portées**, et ce sont exactement celles que
rend `GET /api/taches?projet=…&run=<run_id>` (§6.0bis) : la barre et le Kanban d'un même écran
comptent la même population. Corollaire d'une **relance** (#349), où deux runs portent le même
identifiant de tâche : l'état compté est celui de la **carte** — une tâche reprise avec succès se
lit « terminée » des deux côtés, plutôt qu'« échouée » dans la barre et « terminée » dans la
colonne.

**Un run non soldé dit s'il est encore porté par quelqu'un** (#348). Un run lancé d'ici vit dans un
**process détaché** (#446) et **ne survit pas à sa machine** — ce qui est assumé ; ce qui ne l'était
pas, c'est que sa mort soit invisible : le journal durable (#97) conserve le dernier état publié,
donc un run dont l'hôte est tombé restait `en_cours` **pour toujours** (quatre runs fantômes au
constat du 2026-08-17, dont deux du 22 juillet). L'hôte publie donc un **battement** périodique, et
`vitalite` en tire trois verdicts :

> **La frontière est tranchée par [doc 28](./28-decision-frontiere-execution-run.md)** (#350) et
> **livrée** par le chantier #441 : l'exécution est sortie du process de l'API pour un **hôte de run
> détaché**, devenu le défaut avec #446 (`MAESTRO_HOTE_RUN=process` ramène la tâche de fond). Un run
> survit donc à l'arrêt **accidentel** de l'API — relancer après une modification, planter — mais
> **pas au sommeil de la machine**, qui reste traité par le battement ci-dessous (on le voit) et par
> la reprise sur son plan de #1391 (on le rattrape, sans refaire ce qui est fait). Ni à l'arrêt
> **volontaire**, qui solde ses runs (`annulee`, cause `extinction`) et les rend **reprenables** par
> le bouton « Reprendre » du panneau ci-dessous — un run soldé de la sorte y figure au même titre
> qu'un orphelin, et repart comme lui sur son plan, sous le même identifiant. Deux gestes le
> déclenchent : `start.sh --stop` depuis #486, et **fermer la fenêtre du navigateur** depuis #700,
> qui l'a fait passer d'accident à décision ([docs/28 §11.2](./28-decision-frontiere-execution-run.md)).

| `vitalite` | ce que ça dit | ce qu'on en fait |
| --- | --- | --- |
| `vivant` | l'hôte a battu il y a moins de 30 min, et son process n'est pas connu pour mort | rien : le run travaille |
| `orphelin` | il a battu, puis s'est tu **sans publier d'issue** — ou son process n'existe plus (#1503) | plus personne ne veille sur ce run : il se **reprend** |
| `indetermine` | il n'a **jamais** battu (run antérieur à #348) | on ne sait pas, et on le dit |
| `null` | le run est soldé (`terminee`/`annulee`/`echec`) | la question ne se pose pas |

⚠ **La vitalité ne dit pas si un run est bloqué**, et les confondre a coûté treize
minutes (#568) : un run suspendu sur une attente humaine est porté par un hôte qui bat
normalement, donc il ressort `vivant` — exactement comme un run qui travaille. Seuls
les statuts **terminaux** rendent la question sans objet. « Attend-il quelqu'un ? » se
lit sur le **statut** (les trois `en_attente_*` ci-dessus), jamais ici — et « attend-il
depuis trop longtemps ? » sur `en_souffrance`, le second verdict de veille (#737,
§2.6), qui est le frère de celui-ci sur l'autre question et non son remplaçant.

Deux choix qui expliquent le reste. Le seuil est **généreux** (30 min, soixante battements
manqués) : rater un orphelin coûte un run affiché en cours un peu trop longtemps, déclarer orphelin
un run vivant coûte de repartir sur le cadrage d'un run qui travaille encore — même arbitrage que le
seuil de six heures de [docs/10 §9.6](./10-workflow-git.md). Et la vitalité n'est **jamais déduite du
redémarrage de l'API** : un run vit dans son propre process, publie sur le même Redis sans passer par
l'API, et reste donc reconnu vivant **à travers** un redémarrage — c'est tout l'intérêt d'un signal
porté par l'hôte plutôt que d'une supposition faite par le lecteur.

**Un hôte qui n'existe plus est `orphelin` sur-le-champ** (#1503). Le seuil est fait pour un hôte
vivant mais muet ; il ne savait rien d'un hôte **tué**. Le 2026-10-14, tous les `python.exe` du poste
arrêtés d'un coup, Maestro rallumé : l'écran Runs disait « En cours » d'un run que plus aucun process
ne portait, « Mettre en pause » puis « Reprendre » n'atteignaient personne, et il a fallu attendre la
demi-heure du seuil pour lire « Son hôte ne répond plus ». L'hôte pose donc, à côté de son battement,
sa **carte** — le process qui porte le run : pid, machine, naissance. L'API la relit à chaque lecture
et constate elle-même que ce process n'existe plus, ou que son numéro désigne désormais un autre
process (né à un autre instant) : c'est un fait observé, et le run est `orphelin` aussitôt — donc
« Interrompu », reprenable depuis le tableau de bord sur son plan, sans refaire ce qui est fait.
La carte **ne parle que pour condamner un hôte certainement mort** : d'une autre machine, illisible,
ou désignant un process qui tourne, elle se tait et le seuil juge comme avant — on se trompe toujours
du côté qui ne détruit rien. Deux gestes en découlent, qui étaient sans effet : la **pause** d'un run
`orphelin` est refusée (`409`, motif `run-sans-hote` — personne ne la recevrait), et « Reprendre » sur
un run **en pause** dont l'hôte n'existe plus le relance sur son plan au lieu de rouvrir une porte que
plus personne ne tient.

**Et un hôte publie désormais son issue en partant** (#446). C'était le corollaire assumé de #348 :
un run terminé normalement finissait quand même `orphelin`, faute d'un statut de fin — le verdict
portant sur son **hôte**, jamais sur son travail. Acceptable tant que le détaché était opt-in ; plus
du tout une fois qu'il est le chemin normal. Le process consigne donc son statut terminal sur le
même bus et retire son battement dans le même geste, `maestro-run --publier` compris. Une seule
issue ne vient pas de lui : celle d'un run **annulé**, déjà consignée par l'API — c'est elle qui a
servi d'ordre (§6.1 ci-dessus, #444), et la republier dirait deux fois un fait acquis.

Reste donc `orphelin` ce qui est mort **sans pouvoir le dire** : machine endormie, process tué net,
Redis muet au dernier instant. C'est exactement ce que le verdict doit signaler, et c'est le run que
`POST …/relancer` sait rejouer (ci-dessous).

**Un hôte mort sans issue est ramassé** (#446), et le run soldé `echec` **avec sa cause** — code de
sortie et dernières lignes du journal de l'hôte — au lieu d'être laissé `en_cours` indéfiniment. Le
ramassage a lieu au rythme du battement, et il porte sur ce que l'API a **vu** mourir : elle tient le
process des runs qu'elle a lancés, et une mort observée est un fait, pas une déduction. Trois bornes
à connaître :

- il ne **redéduit pas l'orphelinat** : `vitalite` en est la seule formule, comme pour le refus de
  relance ci-dessous — une seconde formule serait un second endroit à tenir d'accord avec le premier ;
- il ne solde donc **pas les orphelins**, seulement les morts observées. Un run dont l'hôte est tombé
  pendant que l'API était arrêtée — ou sur une autre machine — reste `orphelin`, ce qui est voulu :
  c'est précisément le run que la relance sait rattraper, et le solder le rendrait irrattrapable
  (`run-solde`) ;
- il attend quelques secondes avant de conclure : un process publie son issue *puis* sort, et
  regarder entre les deux ferait solder en `echec` un run qui vient d'annoncer sa réussite.

> **Couverture** (#447) : [`tests/test_hote_detache.py`](../tests/test_hote_detache.py) éprouve le
> **process** — l'ordre qui traverse la frontière sans rien perdre, le démarrage raté qui nomme sa
> cause, l'annulation reçue par le bus, les trois attentes humaines, l'issue publiée en partant, le
> ramassage — et sa **survie sur de vrais process** : un lanceur qui meurt pendant que ses deux runs
> continuent de battre, parce que vérifier qu'un process survit à un autre ne se simule pas.
> [`tests/test_hote_run.py`](../tests/test_hote_run.py) éprouve la frontière **vue d'ici** : les deux
> hôtes et la seule méthode où ils se contredisent (`fermer`), le run soldé avec sa cause quand
> l'hôte ne part pas, les trois bornes du ramassage, et la résolution de `MAESTRO_HOTE_RUN`. Ni
> Redis, ni Temporal, ni réseau dans l'une ni dans l'autre.

**Ce qui survit à la mort d'un hôte, et ce qui ne survit pas** (#347). C'est la question qu'on se
pose quand un run vient de disparaître, et la réponse tient en un inventaire — la ligne de conduite
étant que **tout ce qui est passé par le bus est acquis**, et rien d'autre :

Depuis #446 la question ne se pose plus au redémarrage de l'API — un run lui survit — mais à la mort
de sa **machine**, et l'inventaire vaut alors mot pour mot :

| sort | ce qui est en jeu | pourquoi |
| --- | --- | --- |
| **perdu** | le process du run et le travail qu'il avait en cours | il vit sur cette machine, pas ailleurs |
| **perdu** | les événements encore en file de publication | ils n'atteignent alors ni le bus, ni le journal durable, ni l'écran |
| **perdu** | l'**annulabilité** du run | plus aucun process ne porte sa tâche : `annuler` ne fait plus qu'écrire — son issue, et depuis #466 celle de ses tâches, donc la libération de leurs agents |
| **gardé** | objectif, statut, tâches, coûts, ticket, projet, sources | le journal durable (#97) les rejoue au démarrage suivant |
| **gardé** | le **brief** et le fait qu'un humain l'ait approuvé | `brief_approuve` — c'est la matière de la reprise, et elle est déjà là |
| **gardé** | le **dernier battement**, qui vieillit | seul un soldage l'efface : c'est ce vieillissement qui fait passer d'un `en_cours` éternel à `orphelin` |
| **gardé** | la **carte de l'hôte** (#1503) | effacée avec le battement, au soldage seulement : c'est elle qui fait lire `orphelin` dès que son process n'existe plus |

Le geste de rattrapage est `POST …/relancer` (ci-dessous), qui rejoue le cadrage approuvé dans un
**nouveau** run. Ce qu'il ne rattrape pas, et il faut le savoir avant d'y compter : le **travail des
tâches déjà faites**. Le run repart de la décomposition, jamais de sa tâche 3 — reprendre à l'endroit
exact de l'interruption suppose une frontière d'exécution durable, et fait l'objet d'un cadrage à
part (#350). Un run mort **avant** l'approbation de son brief n'a, lui, rien à rattraper du tout : il
n'a pas encore de cadrage, seulement une proposition (`cadrage-absent`, ci-dessous).

⚠ **Un run publié hors de l'API lisait ce tableau à l'envers**, et c'est l'écart que #446 a refermé.
Rien ne publiait le cycle de vie d'un run de ce côté-là — `execution.statut` n'était émis que par le
service de pilotage —, donc un `maestro-run --publier --brief humain` **terminé** se retrouvait
`orphelin` **avec** un brief approuvé : il apparaissait dans *Runs qui n'avancent plus* et se relançait, ce
qui donnait un second run pour un travail déjà fait. Ni le verdict ni la règle d'affichage ne
pouvaient l'attraper — ils portent sur l'hôte, jamais sur le travail. La réponse n'était donc pas
dans l'affichage mais dans la frontière d'exécution : **un hôte publie son issue en partant**,
`--publier` compris (ci-dessus).

⚠ **Un run survivait à l'arrêt de l'API, son HISTOIRE non** (#699). C'est l'autre moitié de la même
promesse, et elle manquait : le bus est du **pub/sub, éphémère**, et le journal durable (#97)
n'avait qu'un écrivain — la **pompe** de l'API, c'est-à-dire un *consommateur*. Un hôte détaché
continue de publier pendant que l'API est arrêtée ; personne ne consomme, donc **rien n'est
consigné**, et le rejeu au démarrage rebâtit fidèlement une projection trouée. Le cas n'a rien
d'exotique : `start.sh` arrête et relance l'API à chaque `/control-tower`, précisément pendant que
des runs détachés tournent.

Constaté le 2026-08-28 sur le run `811d738020d5`, API arrêtée quinze minutes. Trois mensonges à
l'écran, tous les trois issus de **deux** événements perdus :

| ce que le tableau disait | ce qui était vrai | l'événement perdu |
| --- | --- | --- |
| `squelette-p1` « En cours », figée sur son étape de 11:29:56 | la tâche était finie | son `tache.statut` terminal |
| `modele-persistance` sans statut (`autres`), mais recevant ses détails | elle avait démarré à 11:46 | son `tache.statut` « en_cours » |
| progression : **1 tâche** | le run en portait deux, son plan cinq | le même — un `tache.detail` fait bouger une carte sans la faire entrer au compte |

La deuxième ligne est la plus coûteuse à lire : une carte qui « se met à jour » sans jamais passer
en cours se lit comme une tâche traitée **en parallèle**, alors que le plan la déclare dépendante de
la première. Et la perte était **définitive** — `RunJournal` ne garde ses étapes qu'en mémoire, le
`hote.log` du run était vide : il n'y avait rien à rejouer après coup, donc un rattrapage à la
reprise n'était pas une option.

**On consigne donc en publiant, plus en consommant.** La durabilité vit là où l'événement naît :
`BusDurable` enveloppe le bus de tout producteur asynchrone (l'API elle-même, l'hôte détaché, les
arbitres du moteur), et `bridge.publieur_redis` — le pont télémétrie, par lequel passe l'essentiel
de ce qui a été perdu — écrit la liste et publie dans **un seul aller** (`MULTI`/`EXEC`). Trois
choses à ne pas défaire :

- la **pompe ne consigne plus rien**, et c'est la seconde moitié du remède, pas une conséquence :
  un `Event` n'a pas d'identifiant, donc il n'existe aucun dédoublonnage, et deux écrivains auraient
  **doublé** chaque ligne du journal requêtable au lieu d'en perdre. L'exactement-une-fois est
  acquis par construction — un événement est publié une fois, donc consigné une fois ;
- un `RedisEventBus` **nu** ne se construit plus pour publier : `bus_durable` est la fabrique de
  production, et le bus reçu par `create_app` est enveloppé une fois pour toutes, sur son propre
  journal. Corollaire pour qui garde la main sur le bus qu'il injecte (un test, comme le faisait la
  démo #65 avant #1168) : ce qu'il publie par sa **propre** référence est diffusé et projeté, mais
  pas consigné — il court-circuite le producteur, donc le geste qui consigne ;
- une consignation en panne reste **tracée sans couper le direct**. C'est la promesse que portait la
  pompe, déplacée avec le geste : le flux temps réel et la projection valent mieux que rien, et le
  seul prix est que cet événement-là manquera au prochain rejeu.

L'ordre du journal est désormais celui des **publications** et non des réceptions de la pompe ; les
deux coïncident pour un producteur unique, et ce qui compte reste vrai — le journal est append-only,
donc son rejeu rend les mêmes rangs, donc les mêmes identifiants d'entrée (`j-0002`, §6.2) d'un
redémarrage à l'autre.

> **Couverture** : [`tests/test_publication_durable.py`](../tests/test_publication_durable.py) —
> l'incident rejoué avec ses trois chiffres, le compte de tâches d'un run fini ramené à celui de son
> plan, l'absence de doublon API en marche, et la clé partagée entre le publieur **synchrone** du
> pont et la relecture **asynchrone** de l'API (même harnais que `CLE_BATTEMENTS`, #351). Chaque
> assertion a son **échantillon fautif** — le dispositif d'avant, joué sur le même scénario —, sans
> quoi elle vaudrait un ✓ sur une question jamais posée.

**Un run perdu se reprend sur le cadrage déjà payé** (#349). Voir qu'un run est mort ne le rattrape
pas : sans geste, la seule issue reste de tout reprendre à zéro, clarification comprise. Or ce
qu'un run emporte n'est pas du temps machine mais un **brief validé par un humain** — sur le run
`3ff0bcb065f9`, deux tours de clarification, trois réponses et une approbation, soit **2,52 $ et une
vingtaine de minutes d'attention** —, et ce brief est intégralement conservé dans la projection.
`POST …/relancer` outille le rattrapage fait à la main le 2026-08-14 : il rejoue la **synthèse** du
brief retenu en mode `sans`, donc sans repasser par la rédaction, la clarification ni la validation,
en conservant le **projet** et le **ticket** du run repris. Les **sources**, elles, ne repartent pas
(§6.8) : elles ont été résolues vers l'emplacement d'ingestion **du run mort**, propre à son
`run_id`, et surtout elles n'ont plus rien à apprendre — le brief a été rédigé *après* les avoir
lues, il en est la synthèse validée. Les redéclarer serait repayer la lecture d'un contenu déjà
présent dans le texte qu'on rejoue.

Ce n'est **pas** une reprise à l'endroit exact de l'interruption, et ça reste vrai du comportement
livré. En revanche la raison qu'on en donnait a vieilli : « celle-là suppose une frontière
d'exécution durable » était la prémisse de la porte n° 4 de
[docs/28 §8](./28-decision-frontiere-execution-run.md), et le cadrage #701 l'a **renversée** le
2026-08-28 ([§12](./28-decision-frontiere-execution-run.md)) — reprendre sur l'état acquis ne
demande pas Temporal, qui ne reprendrait d'ailleurs pas plus finement (les deux repartent de la
dernière tâche **terminée**). Ce qui manque n'est pas une frontière, c'est un endroit où persister
le plan exécutable et les sorties de tâches ; le chantier est ouvert. Le run relancé est un **nouveau**
run, qui dit de qui il est la suite (`reprise_de`) — même relation, et même sens unique, que le
fichier `reprise-de` entre deux runs d'orchestration ([docs/10 §11.8](./10-workflow-git.md)) : le run
repris n'est jamais réécrit pour désigner son successeur. Il est en revanche **soldé** en `annulee`
dans le même geste — « annulée » et non « échec » : rien n'a raté, son hôte est tombé et quelqu'un a
repris la main, exactement comme un brief refusé (§6.10).

| refus | code | ce qu'il dit |
| --- | --- | --- |
| `run-inconnu` | `404` | aucun run de cet identifiant dans la projection |
| `run-solde` | `409` | il a rendu son issue : rien à reprendre, et le relancer le dupliquerait |
| — | — | ⚠ **sauf s'il porte la cause `extinction`** (#486) : Maestro l'a soldé en s'éteignant, pas quelqu'un en l'arrêtant, et le reprendre est le troisième critère du ticket |
| `run-vivant` | `409` | son hôte bat encore — l'interrompre d'abord si c'est bien voulu |
| `cadrage-absent` | `422` | son brief n'a **jamais été approuvé** : il n'y a rien à rejouer |

Deux choix à connaître. Le refus sur un run vivant s'appuie sur **le verdict de `vitalite` et sur
lui seul** : re-déduire l'orphelinat ici donnerait une seconde formule à tenir d'accord avec la
première. Et `indetermine` **passe** — un run qui n'a jamais battu est un run dont on ne sait rien,
pas un run vivant, et refuser rendrait la route inutile précisément pour les quatre runs fantômes
qui l'ont motivée. Le rapport de coûts penche du même côté que le seuil ci-dessus : rejouer un run
qui travaillait encore coûte un run en double, qu'on annule ; refuser coûte le cadrage,
définitivement. L'**UI**, elle, ne propose le geste que sur `orphelin` — et, depuis #486, sur un run
**éteint** (panneau *Runs qui n'avancent plus* du tableau de bord, §2.1) : proposer sur une absence
d'information serait deviner, ce que le troisième verdict existe pour refuser.

Le quatrième refus est le seul qui ne porte pas sur la vitalité, et il compte autant : un run mort
**avant** la validation de son brief n'a rien de payé à rejouer. Le dire vaut mieux que repartir en
silence sur son objectif brut, ce qui reviendrait à sauter la validation qu'il attendait encore.
C'est à cela que sert `brief_approuve` dans le résumé — distinct de « le run a un brief », puisque le
détail en porte un dès qu'il est *soumis*.

**Un run se met en pause, et se reprend où il en était** (#477). Un run s'annulait (#185) et se
relançait depuis son brief (#349) ; il ne se **suspendait** pas — ni à l'écran, ni dans l'API, ni
dans le moteur. Or les deux gestes existants n'en tiennent pas lieu : annuler **tue les tâches en
vol**, qui perdent le travail déjà payé ; relancer **repaie la planification**. Mettre un run de
côté le temps d'arbitrer une priorité n'a à coûter ni l'un ni l'autre.

La pause est donc « **on ne lance plus** » et non « on interrompt », et c'est la seule chose à
retenir :

| | `…/pause` (#477) | `…/annuler` (#185) | `…/relancer` (#349) |
| --- | --- | --- | --- |
| tâches **en vol** | vont à leur terme | tuées **et soldées** `echec` (#466), travail perdu | celles du run repris, soldées de même (#466) |
| tâches **à venir** | attendent la reprise | jamais lancées | replanifiées |
| les **agents** | restent dessus | libérés avec leurs tâches (#466) | libérés avec celles du run repris |
| le run | **le même**, vivant, il bat | soldé `annulee` | un **nouveau** `run_id` |
| ce que ça coûte | rien | le travail en cours | le cadrage, non — le plan, oui |

⚠ La ligne « agents » n'a été vraie qu'à partir de #466, et son absence ne se voyait nulle part :
jusque-là un run soldé laissait ses tâches `en_cours` et ses agents `occupe` **pour toujours** — la
projection étant reconstruite par rejeu du journal, même un redémarrage de l'API ne les délivrait
pas. Ce n'est donc pas une précision de tableau : c'est la moitié du geste qui manquait.

Trois conséquences qui font le contrat :

- **le statut ne bouge pas.** `en_pause` est un drapeau **à côté**, parce que la pause ne dit pas où
  en est le run mais qu'on a cessé de lui donner du travail : les deux faits coexistent, et un run
  suspendu pendant l'attente de son brief doit continuer de montrer qu'il attend ce brief. Un statut
  `en_pause` aurait en outre été *écrasé* par la demande de brief qui suit, laissant un run figé sans
  que rien à l'écran ne permette de le reprendre ;
- **l'ordre traverse la frontière par le bus**, sur `execution.statut` — le canal où le process
  détaché guette déjà l'annulation (#444), et pas un second transport. Il est donc dans le journal
  durable (#97) : un run suspendu le reste **à travers un redémarrage de l'API**, et l'ordre de
  reprise atteint un process que l'API n'a pas lancé ;
- **un run suspendu bat toujours** (#348). Sans quoi il ressortirait `orphelin` au bout d'une
  demi-heure et *Runs qui n'avancent plus* proposerait de le relancer depuis son brief — c'est-à-dire de
  repayer le cadrage d'un run qui n'a rien perdu. Il reste **annulable** pour la même raison qu'un
  run arrêté sur son brief l'est : ne plus pouvoir arrêter ce qu'on a suspendu serait une impasse —
  et depuis #467 (§2.4.5) le bouton d'interruption s'affiche bien à côté de celui de reprise.

Côté moteur, tout tient en un `await` : une tâche prête **franchit une porte** avant d'atteindre
l'exécuteur ([`maestro/engine/pause.py`](../maestro/engine/pause.py)), et une tâche déjà passée n'en
a plus devant elle. Un blocage aval (#43) n'est **pas** retenu par la porte — il n'engage rien, et
retenir la cascade rendrait un run suspendu indiscernable d'un run figé.

À l'écran (§2.4.1 et §2.4.2), l'état se lit dans la **liste** comme dans la **vue** d'un run, badge neutre « En
pause » et les deux boutons — un seul visible à la fois, ce sont deux faces d'un même geste. Le
libellé est « en pause » et non « suspendu » alors que le ticket dit « suspendu » : ce mot désigne
déjà, ici et à l'écran, un run arrêté **sur** un humain (#474), et deux choses différentes sous un
même mot feraient chercher un brief à valider sur un run qu'on vient de mettre de côté. La ligne qui
accompagne le badge dit ce que la pause ne fait pas — « celles qui étaient en vol vont à leur
terme » —, parce que quelqu'un qui croirait avoir tout arrêté serait surpris de voir une tâche rendre
son livrable trois minutes plus tard.

**Au plafond de dépense, le run se suspend et demande** (#1182). Jusque-là, un run qui atteignait
son plafond jetait la tâche en vol et refusait tout ce qui restait : à 101 % du budget, la tâche
presque finie était perdue sans que personne ait rien décidé. Le plafond reste un plafond — **rien ne
le dépasse sans la réponse de la personne** —, c'est l'arrêt sec qui a disparu :

- la mesure qui franchit le plafond **interrompt** la tâche, comme avant (un appel modèle ne se
  tarifie qu'une fois fait), mais la tâche est **mise de côté** et non soldée : son travail reste sur
  sa branche `maestro/<tâche>` (ou dans la racine d'un projet non versionné), sa dépense entre au
  grand livre par une ligne `<tâche>:plafond`, et sa carte reste « en cours » ;
- le run passe `en_attente_plafond` — quatrième attente humaine, même `attente_depuis`, toujours
  annulable — et **rien ne se dépense ni ne démarre** d'ici la réponse. Une seule question par
  franchissement : les tâches qui atteignent le plafond pendant l'attente rejoignent la même ;
- le résumé porte la question sous `plafond` (`null` hors attente) — des **faits**, pas une phrase :

```jsonc
// ResumeExecution.plafond (forme de DemandePlafond)
{
  "depense_usd": 5.02, "depense_tokens": 41000,         // dépense du run, grand livre compris
  "plafond_cout_usd": 5.0, "plafond_tokens": null,       // les plafonds en vigueur
  "raison": "plafond de dépense dépassé : …",
  "restantes": [                                         // ce qui reste à faire, dans l'ordre du plan
    { "tache_id": "api", "titre": "Écrire l'API", "interrompue": true },
    { "tache_id": "doc", "titre": "Documenter l'API", "interrompue": false }
  ]
}
// Corps de POST /api/executions/{run_id}/plafond
{ "geste": "reduire", "plafond_cout_usd": 6.5, "plafond_tokens": null, "ecartees": ["doc"] }
```

Les trois gestes : **relever** pose le nouveau plafond et reprend les tâches mises de côté là où
elles en étaient — leur agent lit qu'il reprend, et retrouve dans le projet ce qu'il avait écrit ;
**réduire** fait de même en écartant les tâches désignées (échec « écartée », leur aval se bloque) ;
**arrêter** solde le run sur ce qui est fait. Le `422` refuse ce qui ne se tient pas : une reprise
sans nouveau plafond, un plafond que la dépense **atteint déjà** (le run s'y arrêterait à sa première
mesure), une tâche écartée que la question ne nommait pas, ou une réduction qui écarte tout — c'est
un arrêt. L'attente **n'a pas de borne** : aucune issue par défaut ne se décide à la place de la
personne, l'une dépenserait ce qu'elle n'a pas accordé, l'autre jetterait ce qu'elle a payé. Sans
arbitre (`maestro-run` sans Control Tower, exécuteur distribué qui ne sait pas relever un plafond),
le run garde l'arrêt sec d'avant. Le coût du reste n'est pas estimé côté moteur : c'est l'estimation
du brief (`apps/web/lib/estimation.ts`) que l'écran applique aux tâches restantes. Le banc des
scénarios joue la personne qui **arrête** (S4 pose sa borne pour provoquer un échec). Implémentation :
[`maestro/engine/plafond.py`](../maestro/engine/plafond.py) et
[`maestro/controltower/plafond.py`](../maestro/controltower/plafond.py) ; couverture
`tests/test_plafond_suspendu.py`, `tests/test_plafond_control_tower.py`.

**Un run soldé dit *pourquoi*, et pas seulement *quoi*** (#479). `cause` est un code
court porté par le résumé, à côté du `detail` qui reste ce qu'il était (`TypeErreur :
message`). Le partage est celui de la lecture : le **code** dit de quoi il s'agit —
c'est lui que l'écran range et teinte —, le **détail** dit ce qui s'est passé. Cinq
codes, plus un sixième arrivé avec #486 et un septième avec #1432 :

| `cause` | ce qui a arrêté le run | ce qu'on en fait |
| --- | --- | --- |
| `plafond_tours` | le plafond de tours d'un agent (#91) | relever le plafond, ou découper la tâche |
| `plafond_cout` | un plafond de dépense, en dollars ou en tokens | relever la borne, ou réduire le périmètre |
| `limite_usage` | le fournisseur a refusé de servir : quota, 429, solde épuisé | attendre la fenêtre suivante, puis relancer |
| `hote_non_demarre` | le process du run n'est jamais parti (#443) | ni tâche, ni coût, ni journal à lire — regarder la machine |
| `annulation` | quelqu'un a interrompu, ou refusé le brief | rien à réparer |
| `extinction` | **Maestro s'est éteint** en emportant le run (#486, `start.sh --stop`) | le **reprendre** au redémarrage (§2.1, panneau *Runs qui n'avancent plus*) |
| `taches_en_echec` | le run est allé au bout de son plan, et des tâches y ont **échoué** ou n'ont pas pu partir (#1432) | lire au fil lesquelles et pourquoi ; le détail dit combien ont réussi |

Le sixième est le seul dont l'écran tire une **conséquence** et pas seulement une
phrase, et c'est ce qui justifie de ne pas l'avoir fondu dans `annulation` : le statut
consigné est le même (`annulee`), et seule la cause sépare « on a éteint l'application
qui tenait ce run » de « quelqu'un a arrêté ce run-là ». Le premier se repropose, le
second jamais.

Le septième comble un trou, et ce n'est **pas** un fourre-tout : avant #1432, un run allé au bout
de son plan avec des tâches en échec finissait « Échec » **sans aucune cause** (passage du banc
`20261004-202743`, S12), alors que tout autre échec en porte une. Le fait est précis, il vient du
rapport du run (`cause_du_rapport`), et les trois hôtes — en process, détaché, CLI — le posent d'un
même endroit.

Quatre choses à ne pas défaire. **`""` n'est pas une cause de plus** : un échec que le
classement ne sait pas ranger n'est pas « inconnu » au sens où il faudrait l'annoncer
— son `detail` porte déjà le type et le message, et inventer un fourre-tout ferait
passer « je n'ai pas su ranger ceci » pour un diagnostic ; à l'écran, la ligne
disparaît. **Un code que le client ne connaît pas ne s'affiche pas non plus** —
l'API peut en gagner un, un front plus ancien ne doit pas rendre un identifiant brut.
**La cause suit exactement le régime de `fin`** : posée quand le run est soldé,
**effacée** dès qu'il ne l'est plus — un run relancé qui garderait la cause d'un
plafond de coût continuerait d'afficher la mort dont il revient. Et **le classement
va du type vers le texte**, jamais l'inverse : un `plafond_tours` dont le message
citerait « rate limit » reste un plafond de tours, parce que c'est ce que le moteur
*sait* contre ce qu'un message *suggère* — `limite_usage` est la seule cause reconnue
au texte, faute de type, et sur le message de l'exception seul (voir §2.4.3).

Implémentation : [`maestro/controltower/causes.py`](../maestro/controltower/causes.py),
un module **feuille** que les trois soldeurs appellent au lieu de recopier chacun sa
formule. Couverture (#480) : `tests/test_run_activite.py`.

**Les sources se déclarent, elles ne se devinent pas** (#315). Trois types, et rien d'autre :
`fichier` (téléversé — §6.8), `dossier` (des **références**, jamais un projet : `lecture_seule`
est forcé à `true`) et `url` (`http(s)` uniquement). Un type inconnu est **refusé** et non ignoré :
ignorer laisserait croire à une matière jointe qui n'arriverait jamais.

Un `fichier` se désigne par l'**identifiant rendu par `POST /api/sources`** (§6.8) : le nom et la
taille sont alors ceux des octets reçus, jamais ceux qu'un client déclare. La forme
« déclarative » de [docs/24 §3.2](./24-projets-locaux-et-poste-de-travail.md)
(`{ "type": "fichier", "nom": …, "taille": … }`, sans `id`) reste acceptée — elle résout, mais
aucun octet n'ayant été téléversé, la source ressort **`ignore` / `source-absente`** au rapport de
lecture. Rien de silencieux : c'est précisément ce que le rapport existe pour dire.

**La réponse du lancement porte le `rapport`** — et elle seule : `GET /api/executions/{run_id}` rend
le `ResumeExecution` sans lui. Le rapport décrit une **lecture**, pas un fait du run ; le rendre
durable est le travail de la validation du brief (#320), qui en fera un objet qu'on relit et qu'on
approuve. Corollaire assumé : quand des sources sont déclarées, le `202` **n'est plus instantané**
— la matière est lue avant que la réponse ne parte, faute de quoi le rapport n'aurait rien à dire.
L'attente est bornée par les plafonds d'ingestion (§6.8) et par le délai de récupération d'une URL
(10 s) ; sans source, le lancement est exactement celui d'avant.

**Un refus est motivé** (même convention qu'au §6.7) : le `detail` d'un `422` est l'objet
`{ "motif", "message" }`, augmenté d'un `"index"` — la **position** de la source fautive dans le
tableau envoyé — quand le refus en vise une. « Une source est trop grosse » sans dire *laquelle*
obligerait à tout relire pour savoir quoi retirer.

| `motif` | ce qu'il dit |
| --- | --- |
| `requete-invalide` | objectif vide, garde-fou hors bornes — le refus d'avant ce lot |
| `type-inconnu` | un type de source hors `fichier`/`dossier`/`url` |
| `televersement-inconnu` | l'`id` ne désigne aucun téléversement (expiré, jamais reçu, faute de frappe) |
| `url-non-suivable`, `url-absente`, `url-trop-longue` | l'URL n'est pas une adresse `http(s)` exploitable |
| `chemin-sensible`, `racine-de-disque`, `dossier-absent`… | motifs de `validate_root` (EF-38), **conservés tels quels** |
| `nom-invalide`, `nom-absent`, `nom-trop-long` | le nom d'un fichier est un nom, pas un chemin |
| `taille-absente`, `taille-invalide` | une source non mesurée ne peut pas être plafonnée |
| `source-trop-volumineuse`, `ingestion-trop-volumineuse`, `trop-de-sources` | plafonds d'ingestion (§6.8) |

### 6.2 Journal requêtable — filtres, tri, pagination *(#183, #478 — **livré**)*

Une page de journal d'événements interrogeable — la mémoire longue du fil d'activité (§2.8).

> Ce contrat a été **figé en #183 et servi en #478**, et l'écart entre les deux dates est
> l'histoire du ticket : `_exige_fixtures()` le rendait `501` hors démo, alors que la page qu'il
> devait alimenter existait depuis #249. La conséquence se voyait à l'usage et la revue du
> 2026-08-24 l'a relevée (revue #470,
> [docs/29 §7](./29-decision-run-objet-de-premier-plan.md)) : le fil d'activité était **éphémère
> par construction** (`FilActivite`, `app/journal/page.tsx`), donc **un rechargement de page
> perdait tout ce qu'un run avait dit**. La forme n'a pas changé en devenant réelle, à une
> extension additive près (`titre`, `description` — ci-dessous).

- `GET /api/journal` → `PageJournal`. Paramètres de requête (`projet` excepté, cf. §6.0, tous
  optionnels) :
  - **filtres** : `agent`, `type`, `run_id`, `depuis`, `jusqua` (fenêtre ISO-8601, bornes
    incluses), `ids` (#1285 : identifiants d'entrée séparés par des virgules, `j-0042,j-0055` —
    les entrées qu'une pièce du bilan d'un run cite, où qu'elles soient ; un identifiant inconnu
    ne rend rien) ;
  - **tri** : `tri` ∈ `horodatage` (défaut) | `agent` | `type`, `ordre` ∈ `desc` (défaut) | `asc` ;
  - **pagination** : `page` (1-indexée, défaut 1), `taille` (défaut 50, max 200).
  - `422` sur un `tri`/`ordre` inconnu, `page` < 1 ou `taille` hors [1, 200].

```jsonc
// PageJournal
{
  "entrees": [
    {
      "id": "j-0002",                       // id stable (référençable, triable)
      "type": "tache.statut",
      "run_id": "4f2a91c07b3d",
      "tache_id": "t1",
      "titre": "Schéma des contacts",       // #478 — ce que la ligne prononce
      "agent": "bdd",
      "role": "Base de données",
      "statut": "en_cours",
      "detail": "Concevoir le schéma SQL de la table contacts",
      "description": "",                    // #478 — le contexte long, vide le plus souvent
      "projet_id": "prj-7f3a",
      "horodatage": "2026-07-30T09:00:12+00:00"
    }
  ],
  "total": 10,        // après filtres, AVANT pagination
  "page": 1,
  "taille": 50,
  "pages": 1
}
```

**Ce qui sert la route** (#478, `maestro/controltower/journal.py`) : un `ServiceJournal`, index
transverse alimenté **par le rejeu du journal durable** (`EventLog`, #97) à l'ouverture de l'API
puis par la pompe au fil de l'eau. Il ne stocke rien de nouveau — c'est une **vue** de
l'historique déjà persisté, pas un second stockage à tenir d'accord avec lui —, et l'`id` d'une
entrée est son **rang** dans ce journal : le journal durable étant append-only, un `j-0002` reste
`j-0002` d'un redémarrage à l'autre.

Trois décisions à connaître avant d'y toucher :

- **L'index est à part, et pas dans la projection.** `ControlTowerState` n'indexe les événements
  que par run et **jette** ceux qui n'en portent pas (`agent.capacite`, `chat.message`,
  `playbook.proposition`) : un journal qui les perdrait ne serait pas le journal.
- **On ne relit pas le journal durable à chaque requête.** `EventLog.relire()` rend *tout*
  l'historique (`LRANGE 0 -1` + un `json.loads` par événement) : ouvrir la page Journal pendant un
  run parallèle paierait ce prix à chaque affichage.
- **Volumétrie** : une entrée ne garde que les treize champs de texte que la ligne montre — les
  charges lourdes d'un événement (`usage`, `brief`, `sources`, `diff`) restent dehors, lisibles là
  où elles ont un sens (§6.1, résumé d'un run). Le reste est tenu par le contrat : pagination
  obligatoire et bornes de période. La **rétention n'est pas bornée**, comme pour le journal
  durable et la projection — la borner ici seule ferait perdre en silence ce que le disque a
  gardé ; elle viendra pour les trois avec la bascule PostgreSQL.

`titre` et `description` se sont ajoutés aux dix champs de #183 pour une raison de critère : `titre`
est ce que la ligne d'activité **prononce** (`resumeEvenement`), et sans lui un fil relu après
rechargement dirait « dev a terminé : une étape » là où le direct nommait l'étape — « un
rechargement ne perd rien » aurait été faux d'une ligne sur deux. Un consommateur qui ignore ces
deux clés lit exactement la forme d'avant.

**Deux asymétries avec le reste du chapitre, et elles sont voulues.** `?run_id=` est
ici un **filtre**, pas une portée : un run sans ligne rend un journal vide et non le
`404 run-inconnu` de `GET /api/taches?run=` (§6.0bis) — cette route ne connaît pas les
runs, elle ne connaît que des entrées, et lui faire consulter la projection pour
refuser lui donnerait une dépendance qu'elle n'a pas. Et une page **au-delà de la
dernière** rend une liste vide avec des compteurs justes, jamais un `404` : « et
après ? » a une réponse, ce n'est pas une erreur de chemin.

Couverture (#480) : `tests/test_contrats_v2.py` (le contrat HTTP, depuis #478),
`tests/test_appartenance_projet.py` (la portée projet, depuis #478) et
`tests/test_run_journal.py` — la forme d'une entrée, le départage du tri par rang, la
page hors bornes, l'alimentation à deux sources et surtout **la promesse du lot** :
le journal d'un run terminé la veille se lit encore, et ses identifiants sont les
mêmes à chaque redémarrage.

### 6.3 Registre de configuration — *retiré* (#1168)

La forme figée en #183 pour les réglages produit éditables (`GET /api/configuration`) n'a jamais
été servie qu'en fixtures par le mode démo, et rendait `501` en réel. Elle est partie avec lui
([docs/41 §4](./41-decision-maestro-juge-il-ne-bride-pas.md)), types TypeScript compris
(`RegistreConfiguration`, `ReglageConfiguration`, `TypeReglage`).

### 6.4 Propositions de playbook globales — *retirées* (#1168)

Même sort pour l'agrégat transverse `GET /api/playbooks/propositions`
(`PropositionPlaybookGlobale`), `501` en réel. Les propositions d'un agent restent servies par
`GET /api/playbooks/{agent}/propositions`, et l'événement `playbook.proposition` du WebSocket
reste publié.

### 6.4bis Catalogue des fournisseurs, modèles et efforts (#253) — **livré**

Ce que Maestro **sait faire** et ce que ce poste-ci **a déjà**, en une lecture.
C'est la source unique des listes liées du formulaire d'agent (§2.3.1) : aucune
liste de fournisseurs ni de modèles n'est recopiée dans le front, et inscrire un
fournisseur au registre suffit à l'y faire apparaître.

- `GET /api/fournisseurs` → `CatalogueFournisseurs`. Lecture seule, sans
  credentials ni réseau — la gamme se lit sur les **classes** enregistrées —,
  et **200 sur un poste nu** : ne rien trouver est une réponse.

```jsonc
// CatalogueFournisseurs
{
  "fournisseurs": [
    {
      "nom": "claude",                       // la clé du REGISTRE, à écrire dans `fournisseur`
      "modeles": [                           // la gamme ANNONCÉE (peut être vide) ; chez Claude, la
                                             // dernière version de chaque famille, lue dans
                                             // maestro/providers/familles-claude.tsv (#1270)
        {
          "nom": "claude-opus-5-5",          // la chaîne exacte attendue par le fournisseur
          "libelle": "Opus 5.5",             // repli sur `nom` s'il n'y en a pas
          "efforts": ["low", "medium", "high", "xhigh", "max"]
                                             // VIDE = « ce modèle ne se règle pas en effort »,
                                             // jamais « on ne sait pas » ; vide aussi hors gamme
        }
      ],
      "modeles_libres": true,                // un nom hors gamme reste recevable
      "supporte": true,                      // toujours vrai : il vient du registre
      "present_ici": true,                   // la sonde du poste l'a trouvé (#487)
      "utilisable_ici": true,
      "modeles_ici": ["qwen2.5:3b"],         // ce que ce poste sert, distinct de `modeles`
      "constats": [ /* ce que la sonde a vu, sans aucune valeur de secret */ ],
      "acces": [ /* les façons de l'atteindre d'ici (#1609, §6.4quater) */ ],
      "outille": true,                       // sait conduire un agent outillé (`run_agent`) :
                                             // fichiers, commandes, serveurs MCP ;
                                             // faux : conversation seulement, et l'écran le dit
      "images": true                         // sait transmettre une image au modèle
                                             // (`generate_with_images`, #1757) ;
                                             // l'endpoint juge s'il la voit
    }
  ],
  "hors_registre": ["cli:gemini"],           // vu sur le poste, non supporté — montré, jamais proposé
  "incertitudes": ["…"]                      // ce que la sonde ne peut pas savoir, dit à l'écran
}
```

Deux pièges que ce contrat évite, et qu'il ne faut pas défaire : une gamme
**vide et libre** (`openai`) veut dire « saisis le nom », pas « aucun modèle » ;
et un fournisseur enregistré sans gamme déclarée est rendu **avec une gamme
vide plutôt qu'omis** — il est résolvable, donc il existe pour qui appelle.

L'**effort** est un réglage d'**agent** depuis ce lot (`AgentDefinition.effort`,
`SurchargeAgent.effort`), pas d'exécution. Il ne part vers le fournisseur que
lorsque `ModelProvider.effort_admis` rend une valeur — filtre unique : un effort
obsolète ou un modèle changé depuis sont écartés **sans erreur**, le réglage
étant un conseil et non une condition d'exécution.

### 6.4ter Régler un agent depuis sa fiche — surcharge et permissions — **livré**

Les deux écritures que la vague #243 a ouvertes derrière la fiche agent. Toutes
deux sont des **remplacements intégraux**, jamais des diffs, comme
`PUT /api/catalogue/{nom}`.

- `PUT /api/catalogue/{nom}/reglages` (#259) → la fiche de l'agent. Corps :
  `{fournisseur, modele, effort}`, chacun facultatif. Surcharge les trois
  réglages de modèle d'un agent **du code** sans le dupliquer ; ce qui n'est pas
  envoyé retourne au code et se relit dans `herite`. Poser les trois à `null`
  **annule** la surcharge, comme le `DELETE`. `403` sur un agent personnalisé
  (ses réglages *sont* sa définition, `PUT /api/catalogue/{nom}`) ou un acteur
  système, `404` sur un inconnu.
- `DELETE /api/catalogue/{nom}/reglages` (#259) → la fiche. **Annule, ne supprime
  pas** : l'agent reste au catalogue et redevient celui du code. Idempotent —
  deux verbes voisins pour deux gestes que rien ne doit confondre, la
  suppression restant réservée aux agents personnalisés.
- `PUT /api/permissions/{agent}` (#262) → `{agent, permissions}`. Corps
  `{allow: [], ask: {} | [], deny: []}`. `404` hors catalogue — une politique
  orpheline ne serait jamais appliquée —, `422` **motivé par le dépôt** : le
  message nomme la liste et l'entrée en faute, et c'est lui que l'écran affiche.
  La politique vaut pour la **tâche suivante**, relue à chaud. Elle **ne lit pas**
  ce qu'elle remplace, et c'est ce qui permet de réparer depuis l'écran un
  fichier que la lecture refuse.
- `DELETE /api/permissions/{agent}/accords/{id}` (#1185) →
  `{agent, retire, accords}`. Retire un **accord étendu** — l'outil qu'une
  personne avait approuvé « pour la suite du run » ou « du projet » (`etendue`
  de `POST /api/validations/{tache_id}/decision`) — et rend ceux qui restent en
  vigueur. Il vaut **dès l'appel suivant** : le moteur relit les accords à chaque
  appel arbitré. `404` hors catalogue ou sur un accord inconnu (déjà retiré
  compris). Dans le projet de `?projet=`, comme le reste de la fiche.

La fiche du catalogue porte les **mêmes clés** dans ses trois provenances — un
client n'a jamais à les deviner d'après `source` : `herite` nomme les réglages
restés au code, `reglages_du_code` donne ce que le code dit de chacun (c'est ce
que « revenir au défaut » rendrait), `permissions_outils` suggère ce que l'agent
peut réellement appeler, `permissions_erreur` porte la cause exacte quand la
politique stockée est illisible, et `permissions_accords` (#1185) les accords
étendus encore en vigueur — `{id, agent, outil, etendue, run_id, tache_id,
accorde_le}`.

### 6.4quater Le fournisseur par défaut du poste — le choisir, l'éprouver (#1609) — **livré**

*Quel fournisseur et quel modèle Maestro utilise-t-il sur ce poste, et l'accès marche-t-il ?*
La carte « Par défaut », en tête de *Paramètres › Fournisseurs*, répond à cette question.
C'est le chemin pour choisir : on n'édite plus de `.env` et on ne redémarre plus.

**L'écran.** Une carte par **accès**, pas par fournisseur. Pour Claude, l'abonnement par Claude
Code sur ce poste, ou une clé d'API Anthropic. Pour le dialecte OpenAI, un serveur de modèles sur
ce poste, comme Ollama, ou un service distant avec une clé. Les accès viennent du registre
(`acces` de `GET /api/fournisseurs`) : un fournisseur inscrit y apporte les siens sans qu'on
touche au front. Quatre règles tiennent la lecture :

- **Ce qui est utilisé se lit à part de ce qui est coché.** La tête de la carte dit ce que
  l'exécution utilise *maintenant*, avec son modèle (« retenu d'office » quand aucun n'est
  choisi), si cet accès est éprouvé, et d'où vient le réglage. « Accès éprouvé le … » date
  l'épreuve de l'enregistrement, « Accès éprouvé à l'instant » vient d'une épreuve faite sur ce
  qui est en service, et sinon la tête nomme le geste (« Éprouver », dans sa carte). La carte
  correspondante porte « Utilisé maintenant ». La coche n'est que la saisie. Un choix enregistré
  que l'environnement supplante porte « Enregistré, pas utilisé ».
- **Présent n'est pas éprouvé.** Chaque carte dit ce que la sonde du poste (`maestro/poste.py`)
  en a vu, dans les mots de la personne : « Claude Code est installé sur ce poste ; sa connexion
  à un compte se vérifie en l'éprouvant », « Ollama répond sur ce poste, avec 2 modèles », une
  clé gardée. La phrase se compose des champs typés du constat, jamais de son `detail`, écrit
  pour la fiche d'un agent. Ce n'est jamais un vert, et la carte cochée ne l'est pas non plus,
  bouton radio compris (à la couleur du texte). Un accès dont rien n'a été vu est atténué,
  jamais caché : son titre perd la graisse en plus de la couleur, faute de quoi le thème clair
  ne le distingue presque pas, et son badge de limite passe au ton neutre. Les titres des accès
  sont au pas du corps, sous « Par défaut ».
- **Seule l'épreuve rend un verdict**, dans la carte choisie. « Éprouver » fait un tour de
  modèle sur la saisie, et seul un verdict réussi ouvre « Enregistrer ». Le verdict tombe juste
  sous « Éprouver », et « Enregistrer » vient après lui, à toute largeur. Changer un champ efface
  le verdict. Un échec dit son motif, et le geste qui le répare quand il y en a un : « Lancez
  « claude auth login » dans un terminal » pour un abonnement non connecté, « Rien ne répond à
  cette adresse » pour un serveur muet, « La clé est refusée » pour une clé.
- **Une clé ne se réaffiche jamais.** Le champ est un mot de passe, vidé après
  l'enregistrement. La clé va au **coffre du poste**, chiffrée (`SecretStore.enregistrer_poste`,
  fichier `_poste.json`, qui ne provisionne pas les coffres d'agent). Le registre de rédaction
  la retire de tout journal dès qu'elle est tapée.

Un fournisseur qui ne sait pas conduire un agent outillé (`outille: false`) reste choisissable,
avec le badge « Conversation seulement ». Les agents y produisent leur livrable texte. Sa carte
le dit dès qu'elle est cochée ou en service : le sous-titre de la carte « Par défaut » annonce
que le défaut sert aussi les runs, et l'écran se contredirait sans cette phrase.

**L'environnement garde la main.** Une variable **renseignée** l'emporte sur l'écran :
`MAESTRO_PROVIDER`, `MAESTRO_MODEL`, `CLAUDE_AUTH_MODE`, `OPENAI_BASE_URL` ou une clé d'API,
venue du `.env` ou du shell. Une variable vide ne compte pas. L'écran nomme celles qui
s'imposent, jamais la valeur d'une clé, et dit le geste qui rend la main : les retirer du
`.env`, puis relancer Maestro.

**Sans redémarrage.** Le choix est écrit dans le dépôt des réglages du poste
(`fournisseur.json` sous `MAESTRO_REGLAGES_DIR`, à défaut `core/reglages/`), dans le
vocabulaire d'un `.env`. `load_settings` le relit **à chaque appel** et ne remplit que les
variables vides (`maestro/fournisseur_par_defaut.py`). Aucun service ne garde son fournisseur
entre deux appels (`providers.factory.fournisseur_de_l_appel`) : le message suivant, la tâche
suivante et un run détaché prennent le nouveau choix.

**Le contrat.**

- `GET /api/fournisseurs/defaut` → l'état :

```jsonc
{
  "choix": {                                 // null : rien n'est choisi sur ce poste
    "fournisseur": "openai", "acces": "local", "modele": "qwen2.5",
    "adresse": "http://localhost:11434/v1",
    "eprouve_le": "2026-11-09T10:00:00+00:00", "pose_le": "2026-11-09T10:00:00+00:00"
  },
  "effectif": {                              // ce que l'exécution résout MAINTENANT
    "fournisseur": "openai", "acces": "local",
    "modele": "qwen2.5",                     // le modèle imposé, null s'il n'y en a pas
    "modele_par_defaut": "qwen2.5"           // celui qu'on interroge sans choix ; null hors gamme
  },
  "environnement": [                         // les variables qui s'imposent à l'écran
    { "variable": "MAESTRO_PROVIDER", "valeur": "openai" },
    { "variable": "ANTHROPIC_API_KEY", "valeur": null }   // une clé : jamais sa valeur
  ],
  "cles": ["OPENAI_API_KEY"]                 // les clés que le coffre du poste garde, par nom
}
```

- `POST /api/fournisseurs/epreuve` → `{epreuve: {ok, motif, precision}, modele}`. Corps :
  `{fournisseur, acces, modele?, adresse?, cle?}`. Sans `cle`, l'épreuve prend celle du coffre
  du poste. Elle répond **toujours en 200** quand elle a eu lieu : le verdict est la réponse.
  Elle répond `422` quand le choix ne se tient pas : fournisseur ou accès inconnu, modèle absent
  pour un fournisseur sans gamme, clé absente pour un accès qui en demande une.
- `PUT /api/fournisseurs/defaut` → l'état. Même corps. Il n'enregistre qu'un choix éprouvé avec
  succès. Une épreuve réussie du même choix vaut quinze minutes, sinon il éprouve de nouveau.
  Quand l'épreuve échoue, il répond `409` avec `detail.epreuve`, et **rien n'est écrit**, ni le
  choix ni la clé. Il répond `422` comme l'épreuve.
- `DELETE /api/fournisseurs/defaut` → l'état. Il retire le choix : l'environnement seul décide
  de nouveau.
- `DELETE /api/fournisseurs/defaut/cles/{variable}` → l'état. Il retire une clé du coffre du
  poste, avec un `422` quand la variable n'est la clé d'aucun accès.

**Les motifs d'un verdict** (`maestro.providers.base.MOTIFS_EPREUVE`) : `ok`,
`outil-absent`, `authentification`, `facturation`, `limite`, `requete`, `injoignable`,
`serveur`, `inconnu`. Chacun se lit dans un **champ typé** de la réponse du fournisseur, jamais
dans son texte. Pour Claude, c'est l'erreur du SDK (`AssistantMessage.error`), le statut HTTP
d'un résultat en erreur, ou la classe d'exception (`CLINotFoundError`). Pour le dialecte
OpenAI, c'est le statut HTTP, ou l'absence de toute réponse à l'adresse. `precision` est un
fait court (« HTTP 401 », « code de sortie 1 »), jamais un texte de réponse recopié.

### 6.4quinquies Le premier lancement du poste (#642) — **livré**

*Le parcours d'accueil reste-t-il à faire sur ce poste ?* La porte d'entrée pose la question à une
liste de projets vide (§2.0.3). Le service est `maestro/controltower/accueil.py`.

- `GET /api/accueil` → `{ a_faire, termine_le }`. `a_faire` est vrai tant qu'**aucun projet n'est
  déclaré** et que le parcours n'a **jamais été terminé**. `termine_le` date sa fin (`null` :
  jamais).
- `POST /api/accueil/terminer` → le même état. Il note la fin du parcours. Il est idempotent : la
  première date reste. L'écran l'appelle quand le projet né dans le parcours s'ouvre. Il répond
  `503` si le dépôt des réglages du poste refuse l'écriture, et rien n'est alors noté.

La date vit dans `accueil.json`, dans le dépôt des réglages du poste (`MAESTRO_REGLAGES_DIR`, à
défaut `core/reglages/`), à côté de `fournisseur.json` et de `projets.json`. **Les étapes ne sont
pas ici.** Chacune se lit sur la route du réglage qu'elle pose : `GET /api/fournisseurs/defaut`
(§6.4quater), `GET /api/projets/repertoire` et les projets déclarés (§6.7). Les recopier en ferait
une seconde vérité. Revoir le parcours depuis les Paramètres n'appelle aucune route : c'est une
demande de la session de l'écran.

### 6.4sexies Ce que l'installation fait tourner (#1622) — **livré**

*Quelle version de Maestro tourne ici, et quel CLI `claude` emploie-t-il ?* La section
*Paramètres › Général* pose la question en tête de sa colonne. Le module est
`maestro/installation.py`.

- `GET /api/installation` → `{ forme, produit: { version, releve }, cli_claude: { provenance,
  chemin, version } }`.
  - `forme` vaut `installation` (un produit posé par le paquet) ou `depot` (un clone, un
    worktree ou une copie du dépôt). Elle se lit sur `MAESTRO_INSTALLATION`, le réglage qui range
    aussi la configuration de la personne (docs/54 §1), et jamais sur la présence d'un `.git`
    (#1633). C'est elle qui décide du geste proposé.
  - `produit.version` est celle que l'assemblage a écrite dans `version.json`, à la racine du
    produit. Dans un clone, c'est celle de `apps/desktop/package.json`. Illisible, elle vaut
    `null`, et `releve` dit pourquoi.
  - `cli_claude` décrit le CLI que le produit **lance**. C'est la même résolution que le
    confinement d'une session (`_commande_du_cli`) : le CLI que le SDK embarque, sinon le
    `claude` du `PATH`. `provenance` vaut `paquet`, `poste` ou `absent`. `version` est ce que le
    binaire a dit à `--version`, et `null` quand elle n'est pas venue : elle n'est jamais devinée,
    ni d'après celle du SDK. Le chemin est écrit en `/`.

La lecture lance le CLI, hors de la boucle de l'API. La version lue est retenue par l'identité du
binaire (chemin, date, taille) : rouvrir les Paramètres ne relance rien, et un CLI remplacé est
relu. **La version de la coque n'est pas servie.** L'interface ne sait pas dans quoi elle tourne
(ENF-12). C'est la coque qui compare sa version à celle du produit et dit l'écart dans sa fenêtre
(docs/54 §2bis).

### 6.5 Flux SSE d'un fil de chat — et le **fil global** (#268) — **livré**

Le rendu **en streaming** d'une réponse de chat (items 2/4/12 : assistant, chat global, chat
direct), et le troisième canal qui s'y branche.

⚠ **Le canal a son consommateur depuis #695**, et c'est ce qui change la lecture de tout ce qui
suit : `lib/useChat` envoie par `POST …/flux` et rend la réponse au fil de l'eau, pour les trois
surfaces de fil d'un coup. Le canal ne s'est donc **pas ajouté** à `POST …/messages` côté
navigateur, il l'a **remplacé** — c'est pour cela que le brancher dans un écran était refusé (#269,
« une seule façon de parler à un fil ») et que le brancher dans le hook ne l'est pas. `POST
…/messages` reste servi par l'API : contrat publié, et la voie de tout autre client.

#### Le streaming est un canal, pas une particularité d'un fil

`ServiceChat.diffuser` (`maestro/controltower/chat.py`) rend la réponse au fur et à mesure, pour
**n'importe quel** fil : un agent du catalogue, `assistance` (#123), `orchestrateur` (#268). Même
échange que `POST …/messages` — même persistance, même messagerie inter-agents, mêmes
`chat.message` sur le WebSocket —, rendu en trames plutôt qu'en une fois.

- `GET /api/chat/{agent}/flux?contenu=…` → `text/event-stream` — chaque `data: <json>` est un
  `FragmentChat`. `404` si le fil n'existe pas, `422` sur un `contenu` vide (tranché **avant** la
  première trame : rien n'est persisté).
- `POST /api/chat/{agent}/flux` → `text/event-stream` — **même corps que `POST …/messages`**
  (`contenu`, `sources`, `projet_id`) et mêmes trames (#692). En plus des deux refus du GET, `422`
  motivé `{motif, message, index}` sur une source refusée, également tranché avant la première trame.
- `POST /api/chat/{agent}/flux/{echange}/arret` → **arrête** la génération en vol (#695). `404`
  quand il n'y a rien à arrêter — identifiant inconnu, ou échange qui vient de se terminer.

```jsonc
// FragmentChat (une trame SSE)
{
  "type": "fragment",        // debut (ouvre) | fragment (incrémente) | etape | fin (clôt) | interrompu | erreur
  "agent": "qa",
  "conversation": "origine", // où la réponse s'écrit (#694, §6.14) — sur TOUTES les trames
  "auteur": "agent",         // l'émetteur de la RÉPONSE — le même sur toutes les trames
  "delta": " morceau",       // incrément de texte ; vide hors `fragment` — porte la cause sur `erreur`
  "message": null,           // MessageChat complet sur `debut` (l'utilisateur), `fin` et `interrompu`
  "etape": null,             // une LECTURE de l'interlocuteur sur `etape` (#1223) — null ailleurs
  "echange": "6dde09b6ebbe"  // le nom du flux — ce qu'on rend à `…/arret` (#695)
}
```

Trois propriétés à ne pas défaire. La concaténation des `delta` **reconstitue** le contenu de la
trame `fin` : c'est ce qui permet à un client d'afficher pendant que ça arrive sans rien
réconcilier ensuite. ⚠ C'est exactement pourquoi une **`etape`** (#1223, §2.9) est une trame à
elle et non un `fragment` : « A lu `README.md` » n'est pas du texte de réponse, et l'y glisser
ferait mentir cet invariant sur toutes les réponses de l'orchestrateur. Elle arrive **avant** les
`fragment` — il lit, puis il rédige — et se retrouve sur le `MessageChat` de la trame `fin`
(`etapes`), donc au rechargement. Une réponse impossible sort en trame **`erreur`**, jamais en statut HTTP :
les en-têtes sont déjà partis quand elle se découvre, et le message utilisateur, lui, est déjà
acquis — le fil ne perd rien, relancer suffit. Et les trames qui **bornent** l'échange portent
chacune leur `MessageChat` — `debut` celui de l'utilisateur, `fin` la réponse : c'est la paire que
`POST …/messages` rend d'un coup, rendue en deux temps. Sans la première, un client du flux
enverrait des sources sans jamais savoir ce qui en a été lu, tronqué ou ignoré (le `rapport` de
#316).

##### S'arrêter à la demande n'est pas se déconnecter (#695)

`POST …/flux/{echange}/arret` annule la production en cours et clôt le flux sur une trame
**`interrompu`**. Ce n'est pas un retour sur l'arbitrage de #268 — « un client qui se déconnecte ne
l'annule pas » — mais son pendant : une déconnexion est un **accident**, dont aucune intention ne se
déduit, et la réponse déjà payée finit d'être produite, persistée et diffusée ; un arrêt est un
**acte**, et il est le seul à annuler. Les deux régimes ne se ressemblent qu'à l'écran.

Le principe de #268 — « la réponse a coûté ce qu'elle a coûté » — est **tenu jusque dans l'arrêt** :
ce qui a été produit avant lui est **persisté comme réponse** et porté par la trame `interrompu`, au
lieu d'être jeté. C'est ce qui donne son sens à « ce qui a déjà été reçu reste au fil » : la portion
reçue n'est pas un état d'écran que le premier rechargement effacerait, c'est le message du fil — un
fil peut donc porter une réponse plus courte que ce que l'agent aurait écrit, et c'est une réponse
comme une autre. Rien reçu, rien persisté : trame `interrompu` sans message, le fil ne garde que la
demande.

`interrompu` est **distinct de `fin`** parce que les deux ne disent pas la même chose du texte
qu'ils portent — `fin` annonce la réponse entière, celle dont la concaténation des `delta` répond ;
`interrompu` annonce ce qui a été écrit avant l'arrêt. Les confondre ferait lire un texte tronqué
comme une réponse complète, la faute même que `FluxInterrompu` évite de l'autre côté. Et une
annulation arrivée **pendant** l'acheminement de la réponse complète ne double rien : le service
regarde le fil avant d'écrire, et rend ce qui s'y trouve déjà.

##### Le flux porte ce qu'un message porte — un POST, pas une composition déclarée (#692)

Un message peut embarquer des **sources** (#482) et nommer le **projet** de la fenêtre (#683). Le
POST les portait, le flux non — son `contenu` voyage en paramètre d'URL, où l'on ne peut
raisonnablement déclarer ni identifiants de sources ni corps. Y basculer un fil aurait donc perdu
les pièces jointes en silence, c'est-à-dire **échangé un rendu incrémental contre une
fonctionnalité** : c'est le transport, et lui seul, qui barrait le consommateur (#695).

`ServiceChat.diffuser` accepte donc les mêmes `sources` qu'`envoyer`, et le canal a **deux entrées
HTTP pour une seule mécanique** : `POST …/flux` pour un message qui embarque quelque chose, et le
`GET` d'origine pour le cas sans source — seul verbe qu'un `EventSource` sache ouvrir, et contrat
déjà publié (#183/#268), donc conservé plutôt que retiré. Ce ne sont pas deux chemins d'envoi : les
deux verbes appellent le même `diffuser`, qui passe par `_deposer` puis `_repondre` comme `envoyer`.

L'autre option — un `GET` référençant une **composition déjà déclarée** — a été écartée : elle
demandait un second endpoint pour déclarer, un état composé à garder entre les deux appels puis à
ramasser, et elle éloignait le refus du moment de l'envoi. Un corps de POST fait la même chose sans
rien garder, et laisse au refus la forme qu'il a déjà sur l'autre voie — le `422 {motif, message,
index}` de #315, levé **avant** la première trame parce que `_deposer` précède le premier `yield`.
L'arbitrage est écrit en tête de `maestro/controltower/chat.py` : c'est le genre de choix qu'on
redécouvre.

Le point d'extension est `RepondeurChat.produire(agent, fil, *, incrementer=…, projet_id=…)`, dont
l'implémentation par défaut publie le texte de `repondre` en **un seul** incrément : tout répondeur
existant se diffuse donc sans changer une ligne. Deux le surchargent — l'orchestration (#268) et,
depuis #693, **le répondeur modèle**.

Ce second-là a demandé d'ouvrir la frontière un cran plus bas, et c'est le point à retenir : le
canal existait, mais `ModelProvider.generate` rendait un `str`, donc un fil servi par le vrai modèle
se diffusait **d'un bloc** — brancher le front sur le flux n'y aurait rien changé.
`ModelProvider.generate_stream` (#693) est la génération par incréments de la frontière. Capacité
optionnelle **honorée par tous**, à la différence de `run_agent` qui se refuse : son implémentation
par défaut appelle `generate` et rend le texte entier en un morceau, si bien qu'un fournisseur qui
ne sait pas streamer traverse les deux étages sans être modifié et que l'appelant n'a aucune
capacité à tester avant d'appeler. Le fournisseur de référence (Anthropic) streame réellement ; le
compatible OpenAI garde le défaut, faute d'avoir à emporter le SSE de son dialecte dans ce lot.

⚠ La première propriété ci-dessus — la concaténation des `delta` **reconstitue** la trame `fin` —
demande un geste, parce que `ServiceChat` rase le texte final : `chat.Redaction`, partagée par les
deux répondeurs, écarte les blancs de tête et retient ceux de queue jusqu'à ce qu'un morceau non
blanc les suive. Et un flux **coupé en route** le dit (`FluxInterrompu`) au lieu de se taire : le
fil ne garde rien (le message n'est persisté qu'une fois la réponse entière), mais l'écran, lui,
affiche un texte arrêté que rien ne distinguerait d'une réponse courte — la trame `erreur` porte
donc la cause, et le client sait que ce qu'il montre est à jeter.

##### Ce qui garde ce contrat (lot 8, #698)

[`tests/test_chat_pleine_page.py`](../tests/test_chat_pleine_page.py), sections ① et ②.

① — **le flux porte ce qu'un message porte.** `POST …/flux` accepte le corps de `POST …/messages`,
sources comprises ; la trame `debut` rend le message de l'utilisateur **avec** ses sources et son
rapport de lecture (et sans le `contexte`, que le rapatrier renverrait les documents entiers à
chaque ouverture) ; une source refusée sort en `422 {motif, message, index}` **avant la première
trame**, fil non écrit ; et les deux voies déposent le **même** message, comparé champ par champ
hors horodatage — deux mécaniques d'envoi qui divergeraient d'un champ donneraient deux formes du
même message dans un seul fil, et c'est le rechargement qui l'apprendrait. La `conversation` est
vérifiée sur **toutes** les trames, `debut` comprise (§6.14).

② — **la concaténation des `delta` est le message final.** C'est la propriété dont tout le reste
dépend, et le seul endroit d'où elle se voit : ni la trame `fin`, ni le fil persisté ne disent
comment le texte a été découpé. Éprouvée sur les quatre cas qui la cassent — un fournisseur qui
streame, un qui **ne sait pas** (il traverse les deux étages sans être modifié et rend un incrément,
celui de `generate`), un texte **vide** (aucun morceau, et pas un morceau vide), et les **blancs de
bord**, dans les deux sens : écartés aux extrémités parce que `ServiceChat` rase le texte final,
**republiés** dès qu'un morceau non blanc les suit — sans cette seconde moitié, « écarter les
blancs » voudrait dire recoller les mots. Un flux coupé en route lève un `FluxInterrompu` qui le
**nomme**, et un échec survenu **avant** le premier morceau reste l'échec qu'il est : il ne s'est
rien affiché, le nommer « interrompu » ferait chercher un texte partiel qui n'existe pas.

#### Le fil global — parler à l'orchestration (#268)

Un troisième canal sur les mêmes endpoints, sous le nom réservé **`orchestrateur`** : on n'y
parle pas à un exécutant mais à l'orchestration.

- `GET /api/chat/orchestrateur` · `POST /api/chat/orchestrateur/messages` ·
  `GET /api/chat/orchestrateur/flux` — le contrat REST est **inchangé**, le nom du fil départage
  (comme `assistance`). Le fil est persisté (`core/chat/orchestrateur.jsonl`) et diffusé en
  `chat.message` comme les autres.
- Une **demande de travail** y fait *proposer* un run — le canal montre l'objectif qu'il enverrait
  et demande l'accord ; **rien n'est ouvert à cet instant** (#685). C'est le message d'**accord**
  qui ouvre, et la réponse porte alors son `run_id`, que `MessageChat` et l'événement
  `chat.message` transportent tous deux. Les tâches apparaissent ensuite au Kanban par les
  événements du run — la Control Tower n'a pas de `POST /api/taches`, et n'en a pas besoin : une
  tâche naît de la décomposition, pas d'une écriture directe.
- Une **question** n'ouvre rien : elle est traitée en conversation (état des runs en cours, des
  tâches, des validations en attente). Un **refus** et un **silence** n'ouvrent rien non plus.
- Le message porte le **projet de la fenêtre** (#683) — `projet_id` dans le corps de
  `POST …/messages` comme de `POST …/flux`, `?projet_id=` sur le `GET …/flux` : le run ouvert lui
  appartient, et l'aperçu rendu aux questions est cadré sur lui.

##### Ce que le fil ouvre appartient au projet de la fenêtre (#683)

Le fil est **transverse** (§2.9, #281) : il parle de l'outil, pas d'un projet, ni le message ni sa
socket ne portent de périmètre — et cela ne change pas. Mais ce qu'il **ouvre** en a un : un run
appartient à un projet (#222) et toutes les vues de travail sont cadrées sur le projet actif
(#277). Tant que le lanceur ne recevait pas de projet, un run dicté au fil naissait **orphelin** —
absent de la liste des runs de tout projet, refusé par la vue de détail (« Aucun run … sur … »),
invisible au Kanban comme au journal —, pendant que l'orchestrateur l'annonçait « en cours ». Le
défaut était un cas de bord tant que « Composer un objectif » existait ; depuis #666, où le chat est
**la seule porte d'entrée**, il valait pour **tous** les runs.

Trois décisions le tiennent :

- **Le projet vient de la fenêtre, il n'est pas deviné.** Le backend n'a aucune notion de « projet
  actif » — c'est un réglage du poste (`lib/projetActif`) —, donc l'écran l'envoie. Un identifiant
  mal formé vaut « aucun projet » plutôt qu'un message refusé. ⚠ **#1180 a renversé la suite de
  cette règle** : absent, le run *partait sans projet* — le rattachement tenu pour une simple donnée
  (#222) —, et sur une installation neuve il n'apparaissait dans la liste d'aucun projet. Depuis le
  fil, **aucun run ne part sans projet** (voir plus bas) ; l'écran des exécutions garde, lui, le
  rattachement pour une donnée.
- **`projet_id`, et surtout pas `projet`.** Ce dernier désigne partout ailleurs une **portée** de
  lecture, avec ses mots réservés `tous`/`aucun` (§6.0bis) ; deux contrats sous un même nom seraient
  la première façon de les confondre.
- **L'aperçu est cadré par la même portée.** « 1 run en cours » comptait *tous* les runs du poste
  quand l'écran d'à côté n'en montre qu'un projet : la phrase et la liste parlaient de deux
  périmètres. Les trois compteurs (runs, tâches, validations) passent désormais par
  `PorteeProjet.retient` — la règle écrite une fois —, et sans projet la phrase reste celle d'avant.

Couverture : [`tests/test_chat_global.py`](../tests/test_chat_global.py) §⑥-⑦ et
[`apps/web/tests/chat-global.test.tsx`](../apps/web/tests/chat-global.test.tsx). Le test décisif
monte l'app **entière** — vrai répondeur, vrai service d'exécutions, deux projets déclarés — et lit
le résultat par la route que l'écran interroge ; il est doublé de son **échantillon fautif** (une
demande sans projet, dont le run n'est atteignable que sous `?projet=aucun`, portée qu'aucun
sélecteur de l'UI ne propose), sans quoi rien ne dirait que le premier ne passerait pas de toute
façon. Depuis #1180, cet échantillon **n'ouvre plus rien** — c'est ce que le test garde désormais.

##### Le fil sait sur quel projet il travaille, et une proposition garde son projet (#1180)

Le fil ne disait à l'orchestrateur que des compteurs ; le projet dont on lui parlait — son nom, son
dossier, son outillage — n'entrait pas dans son contexte. Et comme la conversation est commune à
tous les projets, le bouton « Lancer » partait avec le projet **affiché au moment du clic** : une
proposition faite sur A, approuvée en regardant B, s'exécutait dans B. Trois décisions :

- **Le contexte du fil porte le projet de la conversation** : nom, dossier et outillage — le chemin
  des instructions et l'index des skills, lus exactement comme un agent les reçoit
  (`outillage_du_projet`) ; leur contenu se lit par le tour de lecture quand la question en dépend.
  L'équipe réelle suit dans son propre bloc (#1223), et les runs récents dans les faits (#1157).
- **Une proposition garde son projet.** Il est écrit sur elle au moment où elle est faite
  (`MessageChat.projet_vise` : identifiant, nom, dossier), et c'est **dans ce projet** que le geste —
  ou un « oui » tapé — ouvre le run, quelle que soit la fenêtre d'où il part. La carte « Lancer ce
  run ? » le dit en première ligne, avant l'objectif (« Dans le projet **…** », puis le dossier), et
  une fenêtre passée sur un autre projet le lit en toutes lettres : « Ce run partira dans « … », là
  où il a été proposé — pas dans le projet ouvert, « … » ». La forme vient d'une veille et d'un choix
  rendu sur pièces (commentaires « Veille de conception » et « Variante retenue » du ticket).
- **Sans projet, aucun run ne part du fil.** L'orchestrateur reçoit le fait — la conversation n'a
  aucun projet — et propose d'en **créer** un (la carte de projet de #1294) ou de travailler dans
  l'un de ceux **déjà déclarés**, qu'il nomme (le choix de projet de #1293). Le canal, lui, tient la
  structure : aucune carte de run ne se pose, le lanceur n'est jamais appelé, et une proposition
  d'avant ce ticket approuvée sans projet reçoit l'empêchement en toutes lettres. La carte, de son
  côté, désarme « Lancer » quand elle ne sait pas où le run travaillerait.

Couverture : [`tests/test_projet_du_fil.py`](../tests/test_projet_du_fil.py) (l'app entière, deux
projets déclarés, un moteur muet — ce que le moteur a reçu et ce que la liste de chaque projet rend)
et [`apps/web/tests/demande-cadrage.test.tsx`](../apps/web/tests/demande-cadrage.test.tsx) §⑥.

La reconnaissance a été **délibérément conservatrice** jusqu'à #685 — la demande devait commencer,
politesses retirées, par un verbe d'une liste — au nom de l'asymétrie des deux erreurs : ne pas
reconnaître coûte une reformulation, reconnaître à tort lance un run. Le lexique est **parti en
entier** (#682/#685) : c'est le **modèle** qui juge, en un appel par message qui rend le texte de la
réponse *et* son verdict, et **aucun run ne s'ouvre sans accord explicite** de l'utilisateur — une
demande est *proposée* (le canal montre l'objectif qu'il enverrait), le run part sur cet objectif-là
quand l'utilisateur l'approuve, et le silence n'est pas un accord. C'est cette validation
systématique qui **dissout** l'asymétrie et permet au juge d'être large : un faux positif ne coûte
plus qu'un « non ». Le run part en **brief `auto`** et non `humain` : le cadrage d'une demande *est*
la conversation en cours, et renvoyer vers l'écran de validation de brief couperait le fil en deux —
un lancement en `humain` reste la voie de qui veut valider avant.

> ⚠ **Depuis #483 (§2.7.5), cette réserve ne coupe plus rien** : un run lancé en brief `humain` se
> valide **dans le fil**, pas sur un écran à part. Ce qui motivait le `auto` par défaut tient
> toujours — une demande déjà formulée en conversation n'a pas à être recadrée —, mais le repli
> n'est plus un aller-retour hors du fil, et c'est ce qui rend les deux régimes compatibles.

**Ce qui est garanti, et par quoi** (#688). Le banc de #682 est joué **cause par cause** : chacune
des cinq formulations porte en identifiant de cas la raison exacte pour laquelle le lexique la
faisait taire (`verbe-hors-liste`, `amorce-sans-s`, `subordonnee-que-tu`, `pronom-objet-intercale`,
`subordonnee-et-conjugaison`). Les séparer n'est pas cosmétique : **quatre de ces causes tenaient
ensemble** dans la phrase réellement envoyée, si bien qu'un correctif n'en traitant qu'une ferait
passer un banc groupé. À côté d'elles, deux témoins **positifs** (les formulations que le lexique
reconnaissait déjà, pour qu'aucune reconnaissance acquise ne se perde) et trois témoins **négatifs**
(`comment ajouter une page ?`, `où en sont les runs ?`, `merci`) — ces derniers sont la moitié qui
interdit de rendre le banc vert en proposant un run sur tout.

Le **protocole d'accord** est joué en **deux tours** sur un seul répondeur, seule forme où la
décision du 2026-08-28 est visible : proposition → rien, puis accord → run. Trois branches partent
du second tour et une seule ouvre — accord ; un **refus** n'ouvre rien, un **changement de sujet**
non plus (ce qui montre qu'aucune proposition ne reste « en attente », prête à être ramassée par le
message suivant quel qu'il soit), et le **silence** n'ouvre rien parce qu'il n'est pas un message :
aucun verdict n'est rendu, et le répondeur ne garde aucune trace de l'objectif qu'il vient de
proposer. Ce qui est lancé est enfin l'objectif **montré et approuvé** — le fil porte trois textes
qui pourraient tous passer pour un objectif, un seul part.

L'absence du lexique est gardée **structurellement**, sur l'arbre syntaxique et jamais par un
`grep` : le module *doit* citer `_AMORCES` et `_VERBES_TRAVAIL` pour raconter leur retrait, et une
garde textuelle se déclencherait sur la docstring même qui les documente. Elle porte sur les
identifiants **Python**, ce qui écarte du même geste les amorces de conversation d'`apps/web`
(`amorcesDuProjet`, `AMORCE_PISTES`… — `lib/orchestration`), qui n'ont jamais été ce lexique. Sa moitié **comportementale**
compte pour autant : le juge est appelé **une fois** sur chacune des cinq formulations, donc aucune
voie rapide ne tranche avant lui.

> **Ce que ces tests ne tiennent pas**, et l'assument : la qualité du jugement. Le juge y est un
> double, donc « cette phrase est-elle une demande de travail ? » n'y est pas posée — ce qui est tenu
> est qu'elle *atteint* le juge, que son verdict décide seul, et qu'aucun run ne part sans accord. Le
> reste relève du prompt, et se mesure en usage.

##### Quand le juge est injoignable, le canal le dit (#686)

Faire du modèle le seul juge posait la question que ce lot tranche : **que fait la seule porte
d'entrée du produit quand ce juge ne répond pas ?** Une exception deviendrait une `ReponseIndisponible`
— un 502 sans trace (#666) —, donc l'empêchement **ne lève pas, il se raconte dans le fil**, en
n'ouvrant **ni ne proposant** rien. Trois choses tiennent ensemble :

- **la cause est nommée, et sa famille avec elle** — un fournisseur muet se réessaie, un fournisseur
  absent se configure, et les confondre fait renvoyer dix fois un message que rien n'attend. La
  famille se lit à l'**endroit** de l'échec et jamais à son texte : ce qui casse en *résolvant* le
  fournisseur n'a touché aucun réseau, c'est un réglage ; ce qui casse en *appelant* `generate` est
  une indisponibilité. C'est la structure qui classe, aucune chaîne n'est examinée ;
- **aucun lexique ne prend le relais** — la phrase est **la même quel que soit le dernier message**,
  parce que reconnaître qu'un « oui » était un accord demanderait précisément le juge qui manque. Un
  juge de secours moins bon que le titulaire, activé quand personne ne regarde, serait la pire des
  combinaisons ;
- **la demande, elle, est acquise** — `ServiceChat` persiste et diffuse le message d'utilisateur
  *avant* d'appeler le répondeur : ce qui est indisponible est la réponse, jamais la demande. Y
  compris quand le fournisseur tombe **entre** la proposition et l'accord, cas où le « oui » reste au
  fil sans rien ouvrir ni se perdre en silence.

Et **l'empêchement est un fait du message**, pas seulement une phrase (#1529) : la réponse porte sa
cause dans un champ typé (`MessageChat.empechement`, vide dès qu'un modèle a jugé). Qui la lit sait
qu'aucun modèle n'a jugé ce message sans avoir à reconnaître la panne à son texte (docs/44). Le banc
des scénarios en fait une abstention : au passage du 2026-10-11, la limite de session du compte
avait fait compter S9 à S12 en rouges.

##### Le fil sait ce que ses runs ont fait (#1157)

L'aperçu ci-dessus **compte** — « 1 run en cours, 3 tâches suivies » —, et c'était tout ce que le
juge recevait de la projection. À « pourquoi le run a échoué ? », il n'avait donc rien, et le prompt
lui demandait de renvoyer vers la page Runs : c'est ce qu'il a fait (essai réel du 2026-09-21 sur
`p1`, run `8a15f78f45d3` — « Je n'ai pas cette information sous les yeux… »). La cause était
pourtant écrite en clair à deux pas, sur chacune des tâches du run : « aucun agent dans ce catalogue
— l'équipe reste à recruter ».

Une **seconde lecture** entre donc dans le même prompt, à côté de l'aperçu et jamais à sa place
(`faits_des_runs`) : les runs que **ce fil** a ouverts — rattachés par `MessageChat.run_id` (#268),
donc quel que soit leur projet — puis ceux du projet de la fenêtre, du plus récent au plus ancien,
chacun avec son statut, sa cause d'arrêt, l'issue de son dernier événement de cycle de vie et
**chaque tâche avec son détail**. Les deux lectures ne répondent pas à la même question —
« qu'est-ce qui tourne ? » et « qu'est-ce qui s'est passé ? » —, et fondre la seconde dans la phrase
de la première rendrait une phrase illisible pour tuer un compteur qui marche.

Trois décisions la tiennent :

- **le détail se lit sur les événements du run, pas sur la tâche** — `EtatTache` ne porte aucune
  erreur : ce qu'une tâche échouée a à dire voyage dans le `detail` de son `tache.statut`, où le
  pont recopie son `erreur`. C'est exactement ce qui séparait le fil de la vérité le 2026-09-21,
  l'issue du run n'annonçant qu'un **décompte** (« 0/3 tâche(s) réussie(s) ») pendant que ses tâches
  disaient pourquoi ;
- **la lecture est bornée, et sa borne se dit** — trois runs, douze tâches par run, trois cents
  caractères par détail. Ce qui dépasse est **compté dans le texte** (« 3 autres tâches de ce run ne
  sont pas montrées ici », « … (tronqué) ») plutôt que coupé en silence : un juge qui ne sait pas
  qu'il lui manque quelque chose conclut sur un run qu'il croit connaître en entier ;
- **le prompt ne renvoie plus vers un écran ce qu'il a sous les yeux**, et garde l'aveu pour ce qui
  manque vraiment — au-delà de la borne, ou hors de ce que la projection sait. L'honnêteté de #686
  ne change pas de camp, elle se déplace : de « je n'ai pas cette information » vers « je ne vois que
  les trois derniers runs ».

Statuts et causes sont dits en **mots d'interface** — les libellés de `libelleStatutExecution`,
`LIBELLES_STATUT` et `libelleCause` (`apps/web/lib/format.ts`) au mot près, règle de #571 : le même
run lu dans le fil puis sur son écran ne doit pas paraître dans deux états ni arrêté par deux
choses. Une cause que le fil ne connaît pas encore ne sort **pas** en code brut (« hote_non_demarre »
dans une conversation) : elle se tait, et le détail de l'issue reste rapporté à côté.

Couverture : [`tests/test_chat_global.py`](../tests/test_chat_global.py) §②bis — les trois régimes
du ticket (un run en échec, un terminé, un en cours), le scénario du 2026-09-21 **rejoué par ses
événements** et non construit à la main (un double qui poserait les champs directement laisserait
passer une lecture qui ne sait pas où regarder), les deux bornes avec leur annonce, et la question
« pourquoi le run a échoué ? » jugée **sur ce que le prompt contient** — jamais par un lexique
cherché dans la réponse du modèle (#746), qui relève du prompt et se mesure en usage.

```jsonc
// MessageChat — deux champs de plus depuis #268, vides dans un fil ordinaire
{
  "agent": "orchestrateur",
  "auteur": "orchestrateur",
  "contenu": "C'est parti. Run 4f2a… ouvert, statut « en_cours ».",
  "horodatage": "2026-08-27T20:08:06+00:00",
  "run_id": "4f2a91c07b3d",   // ce que la réponse a ouvert ; "" quand rien
  "tache_id": ""              // idem, pour une tâche
}
```

Couverture (#273, lot 6 de #244) : [`tests/test_chat_global.py`](../tests/test_chat_global.py),
sans réseau, sans modèle et **sans moteur** — le canal n'exige qu'un `LanceurRun` (« ouvre un run
sur cet objectif ») et, depuis #685, qu'un `ModelProvider` : deux doubles suffisent à éprouver ce
qu'il ouvre. Sept choses y sont gardées qu'aucun autre test ne voyait : le fait que le canal **ne
filtre plus rien** — les cinq formulations de #682 atteignent le juge et n'ouvrent aucun run tant
qu'elles ne sont que proposées, et l'objectif lancé est celui qui a été **approuvé** —, l'**aperçu**
relu à chaque question
plutôt que figé à la construction de l'app, un **lancement en échec raconté dans le fil** au lieu
d'être levé (levé, il deviendrait un 502 sans trace alors que la demande, elle, est déjà persistée),
le **contrat SSE** vu des deux bouts : côté répondeur, la concaténation des incréments *est* le
texte final ; côté endpoint, les `delta` du flux reconstituent la trame `fin`, sur les deux voies du
canal — celle qui ouvre un run et celle qui converse, l'écriture par morceaux n'étant pas la même de
part et d'autre — et, depuis #688, le **protocole d'accord joué en deux tours** (proposition → rien,
puis accord → run ; refus, changement de sujet et silence n'ouvrant rien), le **juge jouable sans
fournisseur** (résolution paresseuse : la fabrique est appelée **zéro** fois à la construction et
**une** au premier message — la sonde prouve son motif des deux côtés, sans quoi un ✓ répondrait à
une question jamais posée) et l'**absence de retour du lexique**, gardée sur l'arbre syntaxique.

⚠ Un piège à connaître avant d'y toucher : la garde du lexique **ne peut pas être un `grep`**. Le
module et sa suite *doivent* citer `_AMORCES` et `_VERBES_TRAVAIL` pour raconter leur retrait — une
garde textuelle rougirait sur la docstring même qui les documente, et la seule façon de la faire
passer serait d'effacer l'explication. Elle lit donc les **identifiants** de l'arbre syntaxique, où
un nom cité dans une chaîne ou un commentaire n'existe pas ; ce qui écarte du même geste les
amorces de conversation d'`apps/web/lib/orchestration.ts` (`amorcesDuProjet` depuis #942),
homonymes sans parenté — ce sont les propositions de message d'un fil vide.

### 6.6 Référence de ticket externe portée par une tâche (#187)

Une carte du Kanban peut porter la référence du **ticket externe** dont elle relève — générique
(GitLab, Jira, Linear passent par la même forme, aucun champ propre à un outil). Ce ticket fige la
**donnée** ; son affichage sur la carte est un lot de la Phase 6.

- Forme : `{ "id": "#183", "url": "https://…/issues/183" }` — `url` vide quand seul l'identifiant
  est connu. **Absente par défaut** (`null`) : un plan sans référence reste valide.
- Portée : le schéma de tâche partagé (`packages/shared/schemas/task.schema.json`, propriété
  optionnelle `ticket`), la projection (`EtatTache.ticket`), les événements de tâche
  (`Event.ticket`) et `GET /api/taches` — elle **survit au rejeu** du journal durable.
- Alimentation : soit par l'origine du run (`ticket` de `POST /api/executions`), soit par un agent
  équipé du serveur MCP de l'outil, **sans** que le moteur ne connaisse l'outil de ticketing.

### 6.7 Projets de l'utilisateur — CRUD et explorateur de dossiers (#223) — **livré**

Rendre l'entité `Projet` du lot #221 atteignable, et fournir la brique sans laquelle l'écran
Projets (§2.7) ne peut pas exister : **l'explorateur servi par l'API**. Implémenté, pas en
fixture (`maestro/controltower/projets.py`) — comme §6.1, le contrat ci-dessous décrit le
comportement réel.

- `GET /api/projets` → `Projet[]` — les projets déclarés, dans l'ordre des identifiants. Un
  fichier du dépôt illisible est **sauté** plutôt que de rendre la liste inexploitable.
- `GET /api/projets/{id}` → `Projet`. `404` si inconnu, `422` (`projet-illisible`) si son fichier
  est corrompu — c'est ici qu'un projet sauté du listing s'explique.
- `POST /api/projets` → `201` + `Projet`. Corps `DeclarationProjet`.
- `PUT /api/projets/{id}` → `Projet` — **remplacement intégral**, pas un diff (même parti pris que
  `PUT /api/catalogue/{nom}`) : un champ absent retombe sur son défaut, il n'est pas « conservé ».
  `cree_le` est préservé, le `vcs` **re-détecté**.
- `DELETE /api/projets/{id}` → `{ "id": …, "supprime": true }` — oublie la déclaration et **ne
  touche jamais au dossier sur le disque** : oublier un projet n'est pas supprimer le travail de
  l'utilisateur.
- `POST /api/projets/{id}/versionner` → `Projet` (#855) — met un projet **non versionné** sous Git
  par le verbe de #704 (`ProjectStore.enable_versioning`, [docs/24 §2.4](./24-projets-locaux-et-poste-de-travail.md)) :
  `git init` puis un **premier commit** « Maestro : état initial du projet » de toute la racine,
  `git add -A` donc le `.gitignore` du projet **respecté**, pour que la branche de base résolve.
  Rend la fiche **relue**, `vcs` constaté. **Sans corps** : le `vcs` ne se déclare pas (EF-38), il
  se déclenche — c'est ce qui distingue ce geste d'un `PUT` élargi, et un `vcs` envoyé n'est ni lu
  ni stocké. Un projet **déjà versionné** rend sa fiche telle quelle (aucune commande, `modifie_le`
  intact) ; un refus porte son **motif**, jamais un 500 : `404` `projet-inconnu`, `409`
  `depot-englobant` (la racine est dans un autre dépôt — l'**état du disque** s'oppose au geste),
  `422` `commit-refuse` (un `pre-commit` de l'utilisateur a refusé : la racine est dans l'état
  d'avant, le `.git` né compris), `init-refuse`, `vcs-introuvable` ou une racine devenue inadmissible
  (`dossier-absent`…), `503` `git-indisponible` (le **poste** n'a pas Git). Le seul geste de la
  famille qui **écrive dans le dossier de l'utilisateur** — sur demande explicite, et nulle part
  ailleurs (déclaration, lecture et exécution ne posent aucun `.git`).
- `GET /api/projets/explorateur?chemin=…` → `PageExplorateur` — énumère les **dossiers** de
  `chemin` ; **sans `chemin`**, les **points d'entrée** (#278, voir ci-dessous).
- `GET /api/projets/selecteur` → `DisponibiliteSelecteur` (#278) — le dialogue de dossier **natif
  du poste** est-il ouvrable ici ? **Toujours 200** : une indisponibilité est une réponse, pas une
  panne.
- `POST /api/projets/selecteur` → `ChoixSelecteur` (#278) — ouvre ce dialogue et rend le chemin
  choisi, confronté à EF-38. Corps facultatif `{ "depart": "D:/projets" }`.
- `GET /api/projets/repertoire` → `RepertoireProjets` (#1022) — le **répertoire des projets** : où
  naît un projet neuf. **Toujours 200** : un répertoire devenu indéclarable revient avec son
  `refus`, parce qu'un disque débranché n'empêche pas de déclarer un projet ailleurs. ⚠ **Cette
  lecture crée le dossier s'il manque**, et le dit (`cree`) — c'est le « créé à la première
  utilisation » du ticket, la première utilisation étant la première fois qu'on demande *où naît un
  projet neuf*. Rendre un chemin qui n'existe pas serait pire : le bouton « Changer de dossier… »
  s'ouvre dessus, et l'explorateur le refuserait (`dossier-absent`).
- `PUT /api/projets/repertoire` → `RepertoireProjets` (#1022) — pose ce répertoire. Corps
  `{ "chemin": "D:/projets" }`, ou `{ "chemin": null }` pour **revenir au défaut** — ce qui n'est
  pas « plus de répertoire » mais « celui que Maestro propose ». Le dossier est **validé et créé**
  avant d'être stocké : un réglage posé est toujours déclarable, jamais une intention qui échouerait
  plus tard et ailleurs. Refus motivé (422/403/404) — et **rien n'est écrit**, le réglage précédent
  reste en place.
- `GET /api/projets/dossiers-autorises` → `DossiersAutorises` (#1610) — les **dossiers autorisés
  depuis l'écran**, dans l'ordre de leur autorisation. Chacun porte son `refus` **du moment** :
  `validate_root` les rejuge à chaque lecture, et une autorisation devenue inutilisable (disque
  débranché) ne sert plus de frontière — l'écran le dit.
- `POST /api/projets/dossiers-autorises` → `DossiersAutorises` + `chemin` (#1610) — autorise un
  dossier sur ce poste. Corps `{ "chemin": "D:/clients/acme" }`. Le dossier passe par
  `validate_root` (sans création) : refus motivé (422/403/404) d'un dossier qui ne pourrait pas
  être la racine d'un projet, et **rien n'est écrit**. Idempotent ; effet **sans redémarrage** — la
  frontière se relit à chaque appel.
- `DELETE /api/projets/dossiers-autorises?chemin=…` → `DossiersAutorises` (#1610) — retire une
  autorisation, même devenue inutilisable. `404` `autorisation-inconnue` si rien ne correspond.

Le `vcs` n'est **jamais** un champ de requête : il est constaté sur le disque à chaque écriture.
Un client qui l'annoncerait pourrait mentir, et c'est lui qui décide du patron d'écriture de
#224 (worktree Git ou copie).

```jsonc
// DeclarationProjet (corps de POST et PUT)
{
  "nom": "Dépensio",
  "racine": "D:/projets/depensio",  // chemin ABSOLU ; canonicalisé et validé côté serveur
  "origine": "existant",            // existant (le dossier doit être là) | nouveau (il est créé)
  "inclus": ["."],                  // null : défaut du modèle
  "exclus": [".git", "node_modules", ".env", "**/secrets/**"]   // null : défaut du modèle
}

// Projet (réponse) — la forme du fichier stocké, cf. docs/24 §2.3
{
  "id": "prj-7f3a1c2b",
  "nom": "Dépensio",
  "racine": "D:/projets/depensio",  // canonicalisée, en POSIX sur les trois OS
  "origine": "existant",
  "vcs": { "type": "git", "branche_base": "main", "distant": "git@…" },  // null : non versionné
  "perimetre": { "inclus": ["."], "exclus": [".git", "node_modules", ".env", "**/secrets/**"] },
  "cree_le": "2026-08-05T09:00:00+00:00",
  "modifie_le": "2026-08-05T09:00:00+00:00"
}

// PageExplorateur (réponse de GET /api/projets/explorateur)
{
  "chemin": "D:/projets",           // null : la page d'entrée (les points d'entrée)
  "parent": null,                   // null : remonter sortirait des racines — la frontière se voit
  "racines": ["C:/", "D:/"],        // la FRONTIÈRE : ce qu'on a le droit d'énumérer, dédoublonnée
  "dossiers": [
    {
      "nom": "depensio",
      "chemin": "D:/projets/depensio",
      "depot_git": true,            // marqueur « dépôt Git » — décide du patron d'écriture (#224)
      "projet_id": "prj-7f3a1c2b",  // null : dossier pas encore déclaré comme projet
      "origine": null               // page d'entrée seulement (#278) ; null sur un sous-dossier
    }
  ],
  "tronque": false                  // true : au-delà de 500 entrées, la liste est coupée — et le dit
}

// DisponibiliteSelecteur (réponse de GET /api/projets/selecteur)
{
  "disponible": false,
  "motif": "selecteur-hors-poste",  // null quand disponible
  "message": "Backend distant : le dialogue de l'OS s'ouvrirait sur le serveur…",
  "outil": null                     // "powershell" | "osascript" | "zenity" | "kdialog"
}

// ChoixSelecteur (réponse de POST /api/projets/selecteur)
{
  "annule": false,                  // true : la fenêtre a été fermée — un geste normal, pas une erreur
  "chemin": "D:/",
  "racine_valide": false,           // le chemin est lisible, mais pas déclarable tel quel
  "refus": { "motif": "racine-de-disque", "message": "…" }   // null quand racine_valide
}

// RepertoireProjets (réponse de GET et PUT /api/projets/repertoire) — #1022
{
  "chemin": "C:/Users/moi/Maestro", // le répertoire courant, résolu
  "par_defaut": true,               // aucun réglage posé : c'est « Maestro » sous le dossier personnel
  "existe": true,
  "cree": false,                    // true : CET appel vient de le créer — jamais en silence
  "refus": null                     // motivé quand le répertoire réglé n'est plus déclarable
}

// DossiersAutorises (réponse de GET, POST et DELETE /api/projets/dossiers-autorises) — #1610
{
  "dossiers": [
    { "chemin": "D:/clients/acme", "refus": null },   // refus : motivé quand il ne sert plus
  ]
}

// Le refus hors frontière (403 de GET /api/projets/explorateur) — #1610
{
  "detail": {
    "motif": "hors-racines-explorables",
    "message": "D:/clients/acme est hors des dossiers explorables : C:/Users/moi.",
    "autorisation": {
      "chemin": "D:/clients/acme",  // le dossier en POSIX, celui qu'on autoriserait
      "refus": null                 // null : validate_root l'accepte, l'écran propose le geste
    }                               // sinon le refus qu'il rendrait (partage réseau, absent…)
  }
}
```

**La frontière et les points d'entrée sont deux choses** (#278). `racines` dit ce qu'on a le
**droit** d'énumérer ; la page d'entrée (`GET /api/projets/explorateur` sans `chemin`) dit par où
**commencer**. Elles ont divergé quand la frontière s'est élargie aux **volumes du poste** : elle
dédoublonne par contenance, donc elle se réduirait à `C:/` (ou `/`), et il faudrait redescendre
tout l'arbre à chaque fois. Chaque point d'entrée porte son `origine` — `repertoire` (le répertoire
des projets, #1022 : le premier endroit à regarder, puisque c'est celui d'où l'on vient),
`utilisateur`, `autorise` (un dossier autorisé depuis l'écran, #1610), `recent`
(le **parent** d'un projet récemment déclaré : là où l'on range ses dépôts), `projet`, `volume`,
`configuree` — et reste **dans** la frontière : un point qui refuserait au clic serait pire que
son absence. C'est aussi ce qui garde `MAESTRO_EXPLORATEUR_RACINES` **restrictif** — les volumes
ne sont proposés que là où la frontière est celle par défaut.

**Le sélecteur natif est un confort, jamais un passage obligé.** Un navigateur ne livre pas de
chemin absolu, mais le backend **tourne sur le poste** : il peut ouvrir le dialogue de l'OS. Trois
garde-fous, parce qu'ouvrir une fenêtre depuis une requête HTTP est un effet de bord sur la
machine de quelqu'un — la requête doit venir de la **boucle locale** (lue sur le client TCP,
jamais sur un en-tête, qu'un client pose lui-même), **un dialogue à la fois**, et une **attente
bornée** (5 min). Toute indisponibilité se **dit** au lieu de laisser un bouton mort, et
l'explorateur reste dans tous les cas la voie complète — c'est ce que reçoit le **mode serveur**.

**Et la fenêtre doit se voir** (#311). Le dialogue est un sous-process du backend, donc **pas
l'application au premier plan** : Windows lui interdit de s'y mettre, et une boîte de dialogue n'a
pas de bouton dans la barre des tâches. Ouverte sans précaution, elle passait derrière tout — donc
introuvable, donc jamais fermée, donc le garde-fou « un dialogue à la fois » gardait le bouton mort
pendant les cinq minutes de l'attente bornée. Chaque script remonte donc sa fenêtre à la manière de
son OS : **propriétaire `TopMost`** sous Windows (posé *après* `Show()`, faute de quoi il n'atteint
jamais l'`ExStyle`), **`activate`** sous macOS ; `zenity`/`kdialog` n'ont pas de règle équivalente
et sortent devant d'eux-mêmes. Un confort qu'on ne voit pas n'est pas un confort — et l'invisible
coûtait ici plus cher que l'absence, puisqu'il bloquait aussi le geste suivant.

**Un refus porte toujours son motif**, jamais une liste vide : « ce dossier n'a pas de
sous-dossier » et « je refuse de regarder là » sont deux réponses différentes, et les confondre
rend un explorateur inutilisable. Le corps d'erreur de ces routes est donc un **objet** et non
une phrase — `{ "motif": "chemin-sensible", "message": "…" }` — pour que l'écran puisse dire
*pourquoi* (§2.7, EF-38) sans analyser du texte. Le seul motif qui porte un champ de plus est
`hors-racines-explorables` : son `autorisation` (#1610, plus haut).

| Motif | Code | Quand |
|---|---|---|
| `chemin-relatif`, `chemin-vide`, `pas-un-dossier`, `ancre-non-standard` | 422 | la saisie n'est pas un chemin de dossier absolu et local |
| `racine-de-disque`, `dossier-utilisateur-nu`, `au-dessus-du-dossier-utilisateur`, `au-dessus-du-depot-maestro` | 422 | racine techniquement valide, mais trop haute pour un projet |
| `chemin-sensible`, `chemin-systeme`, `depot-maestro` | 403 | zone interdite : `.ssh`, `AppData`, dossiers système, dépôt de Maestro |
| `hors-racines-explorables`, `aucune-racine-explorable` | 403 | l'explorateur refuse de sortir de ses racines — le premier dit si le dossier s'autorise d'ici (`autorisation`) |
| `autorisation-inconnue` | 404 | `DELETE /api/projets/dossiers-autorises` : ce dossier n'est pas autorisé |
| `selecteur-hors-poste`, `selecteur-desactive`, `selecteur-sans-outil`, `selecteur-en-cours`, `selecteur-expire` | 403 sur `POST /api/projets/selecteur` | le dialogue natif ne s'ouvre pas — et dit lequel des cinq empêchements (sur le `GET`, les trois premiers sont un **200** motivé) |
| `acces-refuse` | 403 | l'OS refuse d'énumérer le dossier |
| `dossier-absent` | 404 sur l'explorateur, 422 sur `POST`/`PUT` | le dossier n'existe pas — « pas là » côté lecture, saisie fautive côté déclaration |
| `projet-inconnu` | 404 | l'identifiant n'est pas dans le dépôt |
| `projet-illisible` | 422 | le fichier du dépôt existe mais ne se relit pas |
| `requete-invalide` | 422 | refus sans motif propre (nom vide, origine inconnue, racine déjà déclarée) |

**L'explorateur n'est pas un « lis n'importe quel chemin ».** L'API n'a pas d'authentification au
POC (CORS `*` — limite connue de #182 et [docs/24 §6](./24-projets-locaux-et-poste-de-travail.md),
durcie en Phase 9) : une route qui énumère le disque est une **frontière**, pas un confort. Elle
en porte deux, superposées :

1. **les racines explorables** — le dossier utilisateur par défaut, remplaçable par
   `MAESTRO_EXPLORATEUR_RACINES` (séparateur `;` sous Windows, `:` sous POSIX), et **toujours**
   les racines des projets déjà déclarés, explorables par construction, et les **dossiers
   autorisés depuis l'écran** (#1610), que `validate_root` rejuge à chaque lecture. Une racine
   contenue dans une autre est retirée de la liste : elle n'ajoute aucune permission ;
2. **les zones interdites** de `maestro.projects.root`, qui s'appliquent *à l'intérieur* des
   racines — le dossier utilisateur se **traverse**, `~/.ssh` non. C'est la même liste que celle
   qui refuse une racine de projet (#221), extraite en `check_forbidden_zone` pour être
   partagée : une zone interdite à la déclaration ne peut pas devenir lisible par l'explorateur.

Quand une restriction est posée, un projet qui vit hors d'elle (`D:/projets`) est refusé, avec son
motif plutôt qu'un mur muet, et le refus propose de l'**autoriser d'ici** (#1610, §2.7.2). Élargir
reste un geste explicite : il passe par une confirmation qui nomme le dossier exact, et se défait
dans *Paramètres › Projets*.

### 6.8 Sources d'un objectif — téléversement et rapport de lecture (#317) — **livré**

La brique sans laquelle l'écran *composer un objectif* (§2.7) ne peut pas exister : **une route qui
accepte un fichier**. Un navigateur ne livre jamais de chemin absolu — il livre des octets ; le
`chemin` d'une source `fichier` est donc quelque chose que le backend **calcule**, jamais quelque
chose qu'un client déclare. Implémenté, pas en fixture
(`maestro/sources/upload.py`) — comme §6.1 et §6.7, le contrat ci-dessous décrit le
comportement réel.

- `POST /api/sources` → `201` + `TeleversementSources`. Corps **`multipart/form-data`**, champ
  `fichier` — **répétable** : un formulaire qui dépose trois documents fait un appel, pas trois.
  `422` motivé au moindre dépassement.

```jsonc
// TeleversementSources (réponse)
{
  "sources": [
    {
      "id": "9f2c1ab34de5",       // l'identifiant de source, à reporter dans `sources[]` (§6.1)
      "type": "fichier",
      "nom": "CDC-v2.docx",       // assaini côté serveur : un nom, jamais un chemin
      "taille": 184320            // octets **reçus**, pas octets annoncés
    }
  ],
  "total_octets": 184320
}
```

**Deux temps, et c'est le sujet.** Téléverser (`POST /api/sources`) dépose les octets dans un
**dépôt de téléversement** hors de tout projet ; lancer (`POST /api/executions`) les **rattache au
run**, dans son emplacement d'ingestion propre (`core/ingestion/<run_id>/`, ou
`MAESTRO_INGESTION_DIR`). La séparation n'est pas de la plomberie : elle permet à l'écran de
composer un objectif — déposer, voir, retirer un document — **avant** de dépenser quoi que ce soit,
et elle garantit qu'une matière téléversée n'atterrit **jamais** dans le dossier de l'utilisateur.
C'est la même raison qui interdit aux agents d'écrire dans la racine (EF-36) : une entrée non
fiable ([docs/19 §2](./19-securite-modele-de-menace.md)) ne se mêle pas aux fichiers que
l'utilisateur a écrits lui-même. Le rattachement **copie** : relancer le même objectif après un
échec ne demande pas de re-téléverser.

**Rien n'est tronqué à l'entrée.** Les octets sont lus par tranches et confrontés aux plafonds
d'ingestion **pendant** la lecture (ENF-07, `GardeFousIngestion`) ; au premier dépassement, la
lecture s'arrête, ce qui avait été écrit est effacé et la route refuse avec son motif. Un fichier à
moitié reçu n'est pas une source, c'est un piège — le rapport de lecture le dirait « lu » et le
brief conclurait sur un document amputé.

| plafond | défaut | `motif` du refus |
| --- | --- | --- |
| taille d'**une** source | 10 Mio | `source-trop-volumineuse` |
| taille **cumulée** de l'appel | 50 Mio | `ingestion-trop-volumineuse` |
| **nombre** de fichiers de l'appel | 20 | `trop-de-sources` |

Ce sont les plafonds du lot #315, appliqués ici une première fois **par appel** ; ils le sont une
seconde fois **au lancement**, sur l'ensemble des sources déclarées — trois appels de sept fichiers
passent chacun le plafond de nombre, leur somme non. Un refus est l'objet `{motif, message}` du
§6.7, augmenté de l'`index` du fichier fautif dans l'appel.

#### Le rapport de lecture (`ReadingReport`)

Ce que les sources **disent**, et ce qu'elles **coûtent** — produit par l'extraction (#316) et rendu
dans la réponse de `POST /api/executions` (§6.1). Une ligne par source déclarée, y compris celles
qui n'ont pas été lues : une extraction silencieuse produirait un brief qui parle d'un document que
personne n'a lu.

```jsonc
// ReadingReport
{
  "tokens": 4830,                    // le coût estimé de l'ensemble, jamais optimiste
  "lectures": [
    {
      "nom": "CDC-v2.docx",
      "type": "fichier",             // fichier | dossier | url
      "etat": "lu",                  // lu | tronque | ignore
      "tokens": 4200,
      "motif": "",                   // `ignore` : code stable (binaire-opaque, source-absente, secret…)
      "message": "",                 // `ignore` : la phrase lisible
      "limite": "",                  // `tronque` : la limite atteinte (« 20000 tokens (plafond par source) »)
      "entrees": []                  // `dossier` : une lecture **par fichier** parcouru
    }
  ]
}
```

Trois états et pas un de plus : **`lu`**, **`tronque`** (avec la limite atteinte) et **`ignore`**
(avec son motif). « Échoué » n'en est pas un — une source qu'on n'a pas su lire est une source
ignorée qui se montre, là où un échec se lirait dans une trace que personne n'ouvre. Le contenu
extrait, lui, **ne voyage pas** dans le rapport : il a son propre chemin, encadré comme donnée et
jamais comme consigne (`markdown_context`, ENF-13), et c'est le brief (#318) qui l'empruntera.

Le régime des deux étapes est **opposé, à dessein** : la résolution **refuse** (une saisie se
corrige avant de dépenser), l'extraction **ignore ou tronque en le disant** (un contenu n'est pas
encore connu de qui l'a joint). C'est pourquoi un binaire déposé au milieu d'un dossier de maquettes
ne fait échouer aucun lancement et apparaît quand même, ligne à ligne, dans `entrees`.

**Ce qui se lit, depuis #1163 : tout ce qui se lit.** Aucune liste d'extensions — c'est le
**contenu** qui décide. Des octets de texte se lisent comme du texte (Markdown, JSON, YAML, CSV,
code, fichier sans extension, UTF-16 compris) ; une page `.html` est ramenée à son texte ; un
`.docx`, un `.pdf` et un classeur `.xlsx` passent par leur convertisseur (une section par feuille,
une rangée par ligne) ; une **image** (PNG, JPEG, GIF, WebP, reconnue à sa signature) est
**regardée par le modèle** du poste, qui en rend le texte, la structure et les données — ce que le
brief lit est cette transcription, annoncée comme telle. Ce qui reste se nomme avec sa raison :

| motif | ce qui s'est passé |
|---|---|
| `binaire-opaque` | ni texte, ni image, ni document convertible (un octet nul en tête) |
| `secret` | un porteur de secrets (`.env*`, `.npmrc`, `.pem`, `.key`…, la règle du masquage du projet) : jamais ouvert, même joint à la main |
| `trop-volumineux` | une image au-delà des octets lus (`octets_max_lus`) : une image ne se lit pas en partie |
| `vision-indisponible` | aucun modèle capable de voir : le fournisseur configuré ne sait pas montrer une image (nommé), ou aucun n'a pu être résolu |
| `vision-en-echec` | le modèle a échoué en regardant (un endpoint qui refuse l'image, par exemple) — sa cause, en une ligne |
| `images-plafond` | au-delà de `images_max` images montrées au modèle pour une même lecture (20 par défaut) : chacune est un appel payé avant que le run n'ait de budget |
| `vue-au-lancement` | l'**aperçu** (§6.9), gratuit, ne montre pas l'image au modèle : le lancement la regardera |

`format-non-gere` n'est plus émis ; un rapport persisté qui le porte se relit tel quel, avec la
phrase de son époque.

Implémentation : [`maestro/sources/`](../maestro/sources/) — `modele` (la forme), `resolution`
(#315 : ce qu'une déclaration devient, et ce qui la fait refuser), `extraction` (#316 : tout ramené
au Markdown), `images` (#1163 : l'image regardée par le modèle, `ModelProvider.generate_with_images`)
et `televersement` (#317 : le dépôt des octets reçus). Couverture :
[`tests/test_sources.py`](../tests/test_sources.py),
[`tests/test_extraction_sources.py`](../tests/test_extraction_sources.py) et
[`tests/test_sources_tous_formats.py`](../tests/test_sources_tous_formats.py) pour le socle ; les tests
propres aux **routes** de ce §6.8 sont différés au lot final de la phase (#323), comme ceux des
autres lots.

### 6.9 Aperçu d'ingestion — ce que des sources donneraient (#319) — **livré**

La brique du critère 2 de l'écran *composer un objectif* (§2.7.3) : voir **avant** de dépenser. Le
rapport de lecture existe déjà (§6.8), mais il est rendu par le **lancement**, c'est-à-dire par le
geste payant. Il manquait la même lecture, jouée à vide.

- `POST /api/sources/apercu` → `200` + `ReadingReport` (la forme du §6.8, à l'identique). Corps
  **`multipart/form-data`** : un champ `sources` portant le **JSON** des sources déclarées, et un
  champ `fichier` **répétable** portant les octets. `422` motivé sur une source refusée.

```jsonc
// Le champ `sources` — la même liste qu'au §6.1, dans l'ordre de l'écran
[
  { "type": "fichier", "nom": "CDC-v2.docx", "taille": 184320 },   // 1er `fichier` du multipart
  { "type": "dossier", "chemin": "D:/refs/maquettes" },
  { "type": "url",     "valeur": "https://…/spec" }
]
```

**Des octets, pas des identifiants — et c'est tout le contrat.** Un aperçu **ne dépose rien** : les
octets reçus sont écrits dans un dossier **jetable**, lus, puis retirés. Ils ne passent donc pas par
le dépôt de téléversement du §6.8, qui n'existe que pour faire **survivre** une matière jusqu'au run
qui la consomme — un aperçu ne survit à rien. Deux conséquences assumées : répondre « ce document
vaut 4 200 tokens » ne laisse aucune trace à ramasser, et le même fichier voyage **deux fois** vers
le backend quand on aperçoit puis qu'on lance. C'est le prix de l'indépendance des deux gestes, et
il se paie en octets sur une boucle locale, jamais en matière oubliée sur un disque.

**L'ordre de `sources` fait foi**, et le n-ième `fichier` du multipart correspond à la n-ième source
de type `fichier` : un multipart ne transporte pas de correspondance, il transporte deux listes
ordonnées. Un décompte faux est **refusé** (`apercu-sans-octets`) plutôt que rapproché au hasard —
associer le mauvais document au mauvais nom produirait un rapport crédible et faux. L'ordre compte
aussi pour une autre raison : c'est lui qui décide de ce qui entre quand le budget de tokens
s'épuise (§6.8), donc un aperçu qui le changerait mentirait sur le lancement qu'il annonce.

**Mêmes plafonds, mêmes motifs, même index** qu'au lancement (§6.1) : la résolution est la même
fonction. Les octets sont confrontés aux plafonds **pendant** l'écriture et non sur la taille
annoncée — celle-ci vient du navigateur, c'est-à-dire de l'extérieur. Deux motifs s'ajoutent à la
table du §6.1 : `apercu-sans-octets` (le décompte ci-dessus) et `sources-illisibles` (le champ
`sources` n'est pas du JSON).

**Ce qui est refusé, et ce qui est seulement dit** — c'est la distinction du §2.7.3, et elle vit
ici : le `422` est réservé à ce qu'une **correction de saisie** répare (type inconnu, racine
interdite, plafond dépassé). Un contenu illisible, un format non géré, une page injoignable sont des
**lignes** du rapport, en `200`. L'aperçu ne peut donc pas échouer parce qu'un `.png` traînait dans
un dossier de maquettes.

Implémentation : [`maestro/sources/preview.py`](../maestro/sources/preview.py). Couverture :
[`tests/test_apercu_sources.py`](../tests/test_apercu_sources.py).

### 6.10 Brief — questions de clarification et décision (#320, #321) — **livré**

Les deux routes qui **débloquent un run suspendu**, et rien d'autre : le brief lui-même ne se lit
pas ici, il arrive avec le détail du run (`GET /api/executions/{run_id}`, §6.1). C'est ce qui permet
à l'écran du §2.7.4 de tout charger d'un appel — brief, grand livre, trace — au lieu d'en composer
trois.

- `POST /api/executions/{run_id}/brief/reponses` → `200` + `ResumeExecution` — répond aux questions
  du tour en cours. Le run **régénère son brief entier**, puis repose des questions s'il en reste et
  que le plafond le permet, sinon passe en validation.
- `POST /api/executions/{run_id}/brief/decision` → `200` + `ResumeExecution` — approuve (le run
  décompose) ou refuse (le run est soldé `annulee`).

```jsonc
// ReponsesBrief (corps de …/brief/reponses)
{
  "reponses": ["PostgreSQL", "", "Deux semaines"]   // appariées **par position**
}                                                   // "" = « je ne sais pas » → hypothèse

// DecisionBrief (corps de …/brief/decision)
{
  "approuve": true,
  "brief": { … }        // la version **corrigée** ; null : le brief proposé part tel quel
}                       // ignoré sur un refus — il n'y a rien à décomposer
```

**Une attente, une route, et jamais l'autre.** Les deux statuts ne sont pas deux noms du même état :
`en_attente_reponses` (#321) veut des réponses, `en_attente_brief` (#320) veut une décision, et
chaque route **409** sur l'autre. Le `409` couvre aussi le double geste — un brief tranché deux
fois, ou pire, un run soldé ramené en vol par une décision tardive. `404` si le run est inconnu.

**Les deux `422` sont de nature différente**, et c'est le sujet :

| route | `422` quand | pourquoi lever plutôt que tolérer |
| --- | --- | --- |
| `…/reponses` | le **nombre** de réponses ≠ le nombre de questions | l'appariement est **positionnel** : une liste décalée affecterait des réponses aux mauvaises questions sans que rien ne le signale |
| `…/decision` | le `brief` corrigé viole la **JSON Schema partagée** (#318) | une correction qui casse la forme doit coûter un aller-retour à qui la soumet, pas un échec de run une seconde plus tard, quand plus personne ne regarde |

Le contrôle de longueur est **le seul moment où quelqu'un est là pour corriger sa requête**. Plus
loin, en plein run, l'appariement est volontairement tolérant (une réponse manquante vaut « sans
réponse ») : y lever coûterait le run.

**Pourquoi pas d'identifiant de question.** Le brief est régénéré **en entier** à chaque tour, donc
une question n'a pas d'identité stable d'une version à l'autre — un identifiant laisserait croire le
contraire. Ce qui rend la position sûre est que les réponses s'adressent au brief **stocké**, dont
la liste de questions est figée entre sa publication et sa réponse.

**`brief: null` n'est pas une omission**, c'est une affirmation : « le brief proposé tient ». Le
corps ne recopie jamais un brief non touché — ce qui ferait retraverser la validation de schéma à un
objet que le moteur vient de produire — et cette lecture est faite **au même endroit** par la
projection et par le moteur (`DecisionBrief.retenu`), donc énoncée une seule fois.

**L'état est appliqué d'abord, l'événement publié ensuite** — même mécanique que la décision de
validation (#48) et pour les mêmes raisons : le REST répond déjà à jour, le moteur (en attente sur
ce même bus) reprend ou s'arrête, et la pompe réapplique l'événement sans effet (idempotence).

Un point à connaître avant d'y toucher : les réponses **ne sont pas expurgées** sur le bus, au même
titre que le brief (#320). Elles n'y voyagent pas pour être affichées mais pour **atteindre le
moteur**, qui les intègre au brief régénéré ; les masquer ne protégerait rien — le brief qui en sort
circule déjà en clair sur le même canal — mais corromprait l'entrée de la régénération, et un
`[REDACTED]` au milieu d'une réponse produirait un brief faux sans que personne le voie.

⚠ **Deux surfaces les appellent depuis #483, et le contrat n'a pas bougé pour autant** : l'écran
`/brief` (§2.7.4) et le **fil** (§2.7.5) passent tous deux par ces deux routes-ci, par le même client
et avec le même corps. C'est le critère 1 du lot, écrit en toutes lettres — « la décision emprunte le
canal existant, pas un second » —, et c'est ce qui a permis à #484 de retirer un écran du menu le
2026-08-28 sans toucher à une ligne de ce paragraphe. Le `409` (« le run n'attend plus ») reste la
réponse juste quand les deux surfaces sont ouvertes côte à côte et que l'une tranche — les deux
restent joignables, `/brief` par sa redirection (§1.1) et le fil par le menu.

Implémentation : [`maestro/controltower/routes/executions.py`](../maestro/controltower/routes/executions.py) pour les routes,
[`maestro/controltower/brief.py`](../maestro/controltower/brief.py) pour les arbitres et
[`maestro/engine/brief.py`](../maestro/engine/brief.py) pour les régimes et l'appariement.
Couverture : [`tests/test_brief.py`](../tests/test_brief.py) et
[`tests/test_clarifications.py`](../tests/test_clarifications.py) côté API,
`apps/web/tests/brief.test.tsx` côté UI.

### 6.11 Le graphe d'un run — nœuds, arêtes, branches parallèles (#490) — **livré**

Une **lecture de plus** d'un run, à côté du Kanban et de la progression (§6.1). Le Kanban dit
« combien dans quel état », la progression « où en est-on », celle-ci **« quoi après quoi »** — le
run suivi comme un pipeline GitHub Actions ou un flux n8n : l'action en cours, ce qu'elle enchaîne,
ce qui part en parallèle.

⚠ **À l'écran, la bascule de la vue d'un run a quatre positions et non deux** (§2.4.2, §2.4.4) :
pipeline, Kanban, **frise** (§6.13, ajoutée par #355) et **journal** (ajouté par #516, qui l'a sorti
du pied de la vue). La progression, elle, n'est pas un onglet : elle est **en tête**, au-dessus de la
bascule, et se lit avec n'importe laquelle des quatre. Le décompte de cette section est celui des
**lectures servies par l'API**, pas celui des onglets.

- `GET /api/executions/{run_id}/graphe` → `GrapheRun` — le graphe du run. `404` si aucune trace
  reçue pour ce `run_id`, par la même porte que `/cout`.

```jsonc
// GrapheRun
{
  "run_id": "4f2a91c07b3d",
  // Le run a-t-il publié son plan ? À `false`, les nœuds sont reconstruits de
  // ses seules tâches vues et il n'y a AUCUNE arête, faute de les connaître.
  "plan_connu": true,
  "plat": false,           // aucune arête — un cas normal, pas un graphe vide
  "nb_noeuds": 4,          // les nœuds du PLAN — et le compte du run (§6.0ter)
  "nb_aretes": 4,
  "profondeur": 3,         // le plus long enchaînement, en niveaux
  "largeur": 2,            // le niveau le plus peuplé : la parallélisation autorisée
  "noeuds": [
    { "id": "schema-sql", "titre": "Schéma SQL",
      "dependances": [], "dependants": ["api-crud", "ui-liste"],
      "niveau": 0, "rang": 0,
      // Le statut de la machine à états (docs/03 §3) et son compartiment, lu
      // dans la table partagée de la progression — jamais une correspondance
      // réinventée par écran. `backlog` : le nœud n'a pas démarré.
      "statut": "terminee", "compartiment": "terminees",
      "agent": "Développeur backend", "role": "Backend",
      // `duree_ms` est l'HORLOGE du nœud ; `duree_execution_ms` (#989) son
      // TRAVAIL — l'horloge moins ses attentes (créneau d'agent #86, atelier de
      // projet #839, arbitrage #584). C'est le second que la boîte affiche ; les
      // attentes se lisent à part, dans le panneau de détail de la tâche.
      // null : inconnu (≠ zéro), pour les deux.
      "cout_usd": 0.02, "duree_ms": 1234, "duree_execution_ms": 1234,
      // La checklist de la tâche (#489) : celle que l'agent tient, ou —
      // tant qu'elle n'a pas démarré — l'ossature déclarée au plan.
      "etapes": [ { "libelle": "Lister les entités", "etat": "faite" } ],
      // Le signe de vie (#836) : null sur tout nœud qui ne travaille pas —
      // celui-ci est terminé. Sur le nœud `en_cours`, l'instant et un libellé
      // court du dernier geste de son agent, plus l'instant où la TÂCHE s'est
      // mise au travail (#894) — deux temps, une seule valeur :
      // { "horodatage": "…", "libelle": "…", "travaille_depuis": "…" }.
      // `travaille_depuis` est null quand le passage `en_cours` n'était pas
      // horodaté : la vue n'affiche alors que le premier temps.
      "activite": null }
  ],
  // `de` l'amont, `vers` l'aval : le sens du FLUX, jamais celui de la
  // déclaration (`Task.dependencies` se lit « j'attends ceux-ci »).
  // `redondante`/`via` (#1297) : l'aval attendait DÉJÀ l'amont par une autre
  // chaîne du plan — `via` en nomme les nœuds intermédiaires (la plus courte).
  "aretes": [
    { "de": "schema-sql", "vers": "api-crud",  "etat": "franchie", "redondante": false, "via": [] },
    { "de": "api-crud",   "vers": "tests-e2e", "etat": "attendue", "redondante": false, "via": [] },
    { "de": "schema-sql", "vers": "tests-e2e", "etat": "franchie", "redondante": true,  "via": ["api-crud"] }
  ],
  "niveaux": [ ["schema-sql"], ["api-crud", "ui-liste"], ["tests-e2e"] ],
  // Pourquoi les tâches passent UNE À UNE (#1298) — les causes que le moteur a
  // constatées et qui tiennent encore ; [] quand elles partent de front.
  // `cause` : `chaine` (le plan en est une), `projet_non_versionne` (l'atelier
  // de #839), `instances` (un agent au complet, `agent` le nomme). `mention` est
  // ce que la vue affiche, `phrase` la cause en toutes lettres — mots du moteur.
  "cadence": [
    { "cle": "projet_non_versionne:", "cause": "projet_non_versionne", "agent": "",
      "mention": "une tâche à la fois : projet non versionné",
      "phrase": "Les tâches de ce run passent une à une : le projet « p3 » n'est pas versionné, …" }
  ]
}
```

**Pourquoi les tâches passent une à une, et d'où on le sait (#1298).** `largeur` dit ce que le
plan **autorise** ; `cadence` dit ce qui, dans le moteur, l'en empêche — la moitié de
l'ordonnancement que le graphe ne prétendait pas rendre. Rien n'y est deviné : le **plan en
chaîne** et le **projet non versionné** sont constatés au départ, sur le plan et sur ce que
l'exécuteur applique au projet (l'atelier de #839, `TaskExecutor.atelier_du_projet`) ; un **agent
au complet** est constaté à l'instant où une tâche prête attend son créneau (#86), jamais prédit
du routage. Le moteur les consigne en étape de run `cadence` (usage nul, aucune tâche — cf.
docs/03 §4), le pont les transporte sur l'activité de cette étape, la projection les range sur le
run. Une cause **levée** — le projet versionné pendant le run, sur accord — sort de la liste : un
plan large sur un projet versionné n'a rien à expliquer.

**Ce que le front n'a pas à recalculer**, et c'est le premier critère du ticket. `niveaux`, plus
`niveau`/`rang` sur chaque nœud : un client qui les déduirait réécrirait un tri topologique en
TypeScript, sur les seuls nœuds qu'il a chargés. `compartiment` : la couleur du nœud, lue dans
[`maestro/controltower/progression.py`](../maestro/controltower/progression.py), exactement comme
une colonne de Kanban. `plat`, `profondeur`, `largeur` : de quoi choisir une mise en page **avant**
d'avoir parcouru les nœuds.

**Les branches parallèles sont les niveaux, et le rang est le plus long chemin.** Deux tâches sans
dépendance entre elles ne doivent pas paraître séquentielles — c'est un fait du moteur, où chaque
tâche n'attend que ses propres dépendances et où le parallélisme est borné par un sémaphore, jamais
par un ordre. Le niveau d'un nœud est donc le **plus long chemin qui y mène**, et non son rang dans
un tri topologique : à ce compte-là seulement, deux tâches indépendantes tombent au même niveau. Le
`topological_order` du moteur rend une **séquence** — vraie comme ordre d'exécution possible,
fausse comme dessin.

⚠ `largeur` dit ce que le plan **autorise**, jamais ce que le run fera : le `parallelisme` du moteur
peut être plus étroit, et un run suspendu (#477) ne démarre rien. Le graphe rend la **topologie**,
pas l'ordonnancement.

| `etat` d'une arête | ce qu'il dit | quand |
| --- | --- | --- |
| `attendue` | rien n'est passé | l'amont n'a pas rendu son issue |
| `franchie` | la main passe, l'aval peut démarrer | l'amont a **terminé** |
| `rompue` | l'aval ne démarrera pas et se bloquera à son tour (#43) | l'amont a **échoué** ou été **bloqué** |

Ce sont, aux mots près, les deux annonces de `HandoffRelay.announce` (#44) — `handoff` quand la
tâche a réussi, `notification` sinon. Elles sont lues **dans le statut de l'amont**, là où elles
existent toujours : le relais n'existe que si une messagerie est injectée
(`OrchestrationEngine(..., mailbox=…)`), et la Control Tower lance ses runs par
`OrchestrationEngine.default()`, qui n'en injecte aucune. Se brancher sur le message lui-même aurait
laissé **toutes les arêtes éteintes** dans la configuration ordinaire — le défaut exact que #488 a
nommé chez `consigne_detail` : « toute la plomberie est posée, rien ne la remplit ».

**Une dépendance redondante se dit dans le graphe ; la vue ne la dessine plus (#1297, #1393).** Un
plan peut déclarer `contenu → intégration` alors que la chaîne passe déjà par `contenu → maquette →
intégration` : la dépendance directe n'apprend rien de plus, et c'est elle qui, tracée d'une traite,
passait sous la carte du milieu et « semblait venir d'ailleurs » (retour d'expérience du
2026-09-24, run `3fe501fc0878`). Le graphe la marque `redondante` et nomme dans `via` la plus courte
chaîne qui l'implique ; il ne la retire pas — le plan l'a déclarée, et la liste « en toutes
lettres » les rend toutes. Le calcul vit ici, une fois, plutôt qu'en règle d'affichage : un parcours
en largeur depuis l'amont qui s'interdit l'arête directe, sans jamais revisiter un nœud (un cycle
relu du bus s'arrête).

⚠ **Ce paragraphe disait « une redondante se dit, elle ne se retire pas » jusqu'à #1393**, et la vue
la pâlissait. Le renversement est délibéré et porte sur la **vue**, pas sur le contrat : sur le plan
de p5 (cinq redondantes sur dix-huit enchaînements), les pâlies restaient un écheveau, et la
personne demandait que ce soit lisible plutôt que complet. Le serveur sert toujours toutes les
arêtes avec `redondante`/`via` — c'est ce qui permet à la vue de les taire au dessin **et** de les
dire en toutes lettres (§6.12) ; un client qui ignore ces clés les dessine toutes, comme avant
#1297.

**Un graphe plat est un graphe, pas un vide** (quatrième critère). Un plan sans aucune dépendance
déclarée est le cas le **plus courant** : `plat: true`, tous les nœuds au niveau 0, `niveaux` à une
seule entrée — la lecture juste, puisque tout peut effectivement partir en même temps.
`plan_connu: false` marque le cas qu'on ne peut pas deviner : un run qui n'a jamais publié son plan
(moteur antérieur au lot, journal durable rejoué d'avant, planification en échec). Les deux se
dessinent pareil ; ce qu'on a le droit d'en conclure ne l'est pas, d'où deux booléens et non un.

**`nb_noeuds` vaut `nb_taches`**, donc `progression.total` : c'est **le** compte des tâches du run,
dérivé une fois (§6.0ter) et lu par les quatre surfaces qui le rendent.

⚠ **Cette ligne disait l'inverse jusqu'à #924**, et le renversement est délibéré : « l'écart n'est
pas un défaut — le plan annonce ce qui *sera* fait, `nb_taches` compte ce que le run a *réellement
porté* ; les faire coïncider aurait demandé de rendre un dessin qui pousse au lieu d'un plan ». La
première moitié était juste, la conclusion fausse : il ne fallait pas que le dessin rétrécisse, mais
que le **compte** vienne du plan. Le graphe n'a pas perdu un nœud ; les trois autres surfaces l'ont
rejoint.

**Le direct passe par le canal existant, et le graphe n'a pas d'événement à lui** (troisième
critère). Il se recompose **à la lecture**, en joignant le plan à l'état que la projection tient de
chaque tâche : ce sont donc les événements déjà diffusés qui le font bouger — `tache.statut` (un
nœud démarre, une arête s'allume), `tache.detail` (une étape se coche, #489), `agent.activite` (le
nœud en cours **vit**, #836 — ci-dessous), et le nouveau `run.plan`. Ce dernier est publié **une
fois**, quand la décomposition rend son plan ; il porte les nœuds et leurs dépendances, jamais d'état.

**Le nœud en cours porte un signe de vie, et c'est la seule chose qui bouge sur une boîte** (#836,
lot 2 de #834). Mesuré sur un run réel (2026-08-30) : sur une fenêtre de 60 s, les quatre nœuds
étaient **strictement inchangés** pendant que l'agent consignait un `agent.activite` toutes les 5 à
15 secondes — la donnée existait, persistée, et n'atteignait aucune vue. Le nœud `en_cours` porte
donc `activite` : l'**horodatage et un libellé court** (première ligne, bornée à 80 caractères,
troncature dite par `…`) du **dernier geste** de son agent sur sa tâche, si bien que deux lectures
espacées d'un geste rendent deux valeurs. `null` sur tout nœud qui ne travaille pas : une tâche
terminée, échouée, bloquée ou réassignée garde son dernier geste en mémoire mais n'en montre rien —
« ça bouge » ne se dit pas d'une chose qui ne bouge plus. La règle est **`en_cours` au sens
strict**, et non le compartiment de la progression, qui y range aussi l'attente de validation :
une tâche arrêtée sur un humain ne travaille pas, et c'est la distinction que #355 a fait exister.
Elle vit **une fois**, sur la carte de tâche (`EtatTache.signe_de_vie`, servie aussi par
`GET /api/taches` sous la même clé), d'où le nœud la lit sans la rejouer — et d'où la frise (§6.13)
lit **le même** signe pour son couloir. Rien n'a été ajouté au canal ni à la pompe : le
`agent.activite` qui le rafraîchit circule déjà, et c'est lui qui fait battre le pouls du client.
Forme et règle : [`maestro/controltower/signe_de_vie.py`](../maestro/controltower/signe_de_vie.py).

⚠ **Il double la ligne de journal de la planification, il ne la remplace pas** : la même étape
produit toujours son `agent.activite` — c'est par lui que l'usage du cadrage entre au grand livre
(#57). Deux événements pour une ligne, parce que ce sont deux faits : ce que la planification a
**coûté**, et ce qu'elle a **décidé**.

**Pourquoi le plan entier plutôt qu'une arête par tâche.** Les nœuds auraient pu arriver un par un,
portés par le `tache.statut` de chaque tâche qui démarre — le chemin qu'ont pris le ticket externe
(#187), le projet (#222) et le détail (#246). Il aurait été faux ici : une tâche n'émet son premier
événement qu'en **démarrant**, donc le graphe aurait poussé dans l'ordre d'exécution et donné à lire
une découverte progressive d'un ordre **figé au départ**. Un graphe qui pousse en direct ne se lit
pas, il se subit — c'est l'argument par lequel #489 a tranché en faveur d'une ossature déclarée
d'avance, et il vaut à l'identique un cran au-dessus.

Implémentation : [`maestro/plan_run.py`](../maestro/plan_run.py) (la forme transportée, module
feuille comme `detail_tache.py`), [`maestro/controltower/graphe.py`](../maestro/controltower/graphe.py)
(la composition, module feuille comme `progression.py`),
`ControlTowerState.graphe(run_id)` pour la jointure et
[`maestro/controltower/routes/executions.py`](../maestro/controltower/routes/executions.py) pour la route.

Vérification : [`tests/test_graphe_run.py`](../tests/test_graphe_run.py) (#492) — la forme
transportée et sa tolérance, la composition (le niveau comme plus long chemin, le graphe plat, les
trois états d'arête lus dans le statut de l'amont, un cycle relu du bus qui rend un graphe étrange
plutôt que rien), le transport (le plan qui double l'activité de la planification sans la remplacer,
et qu'un rejeu ne dérive pas), la route et ses trois vides. Le dernier volet éprouve les **deux
branches simultanées sur le vrai moteur**, et la simultanéité s'y prouve par une **barrière** et
jamais par un `sleep` (règle du dépôt, #292) : les deux tâches doivent s'y rejoindre pour avancer,
si bien qu'un moteur qui les sérialiserait ne finirait pas son run — le motif a d'ailleurs été
prouvé sur un moteur fautif (`max_parallele=1`) avant d'être posé. Le **signe de vie du nœud**
(#836) est gardé par [`tests/test_run_qui_travaille.py`](../tests/test_run_qui_travaille.py)
(#838, §6.13bis) : le nœud en cours **sans** geste y est d'abord montré immobile entre deux
lectures — l'échantillon fautif, la forme d'avant —, puis deux lectures espacées d'un geste
rendent deux nœuds dont le signe est **la** différence, et `null` sur tout nœud qui ne travaille
pas, quel qu'ait été son dernier geste.

L'écran qui consomme ce contrat est la **vue pipeline** (§2.4.4, #491) : un niveau, une
colonne ; un nœud, une boîte ; une arête, une courbe orientée. C'est aussi elle qui
ajoute les deux questions que ce contrat ne pose pas — « ce nœud attend-il un humain ? »
(la file des validations, pas le compartiment) et « quelle est la branche courante ? ».

### 6.12 Le fil accepte des sources — fichiers, dossiers, adresses (#482) — **livré**

Le premier lot du déménagement de `/composer` dans la conversation (#481) : un message du fil peut
**embarquer de la matière**, là où il ne portait que du texte.

- `POST /api/chat/{agent}/messages` gagne un champ `sources` **facultatif**, la même liste qu'au
  §6.1 et dans le **même ordre** — celui de l'écran, qui décide de ce qui entre quand le budget de
  tokens s'épuise (§6.8). Absent ou vide, l'appel est exactement celui d'avant ce lot.
- La réponse et `GET /api/chat/{agent}` rendent, sur chaque `MessageChat`, deux champs de plus :
  `sources` (la matière **résolue**, forme du §6.1) et `rapport` (le `ReadingReport` du §6.8,
  `null` quand il n'y en a pas). Un troisième les a rejoints depuis : `conversation` (§6.14).

```jsonc
// POST /api/chat/qa/messages
{
  "contenu": "Voici le cahier des charges.",
  "sources": [
    { "type": "fichier", "id": "tv-9f2c…" },        // l'id rendu par POST /api/sources (§6.8)
    { "type": "dossier", "chemin": "D:/refs/maquettes" },
    { "type": "url",     "valeur": "https://…/spec" }
  ]
}
```

**Des identifiants, pas des octets — le contrat du lancement et non celui de l'aperçu.** Un fichier
passe d'abord par `POST /api/sources` (§6.8), puis le message ne porte que l'`id` rendu. C'est la
seule forme qui désigne de **vrais** octets mesurés par le serveur : nom et taille viennent du dépôt,
jamais du navigateur, sans quoi le plafond par source se contournerait en déclarant douze octets.
L'aperçu (§6.9) reste l'exception qui porte des octets, parce que lui ne dépose rien.

**Une seule chaîne d'ingestion, et c'est le critère du ticket.** Le fil ne résout rien lui-même : il
appelle `maestro.sources.compose_sources` — déclarer, résoudre, rattacher —, la fonction que le
lancement appelle aussi depuis ce lot. Mêmes plafonds (ENF-07), mêmes racines interdites (EF-38),
mêmes motifs, même `index`. Une seconde chaîne aurait fini par ne plus appliquer les mêmes plafonds,
et c'est celle des deux qui en oublie un qui aurait fait la faille.

**Un refus est un `422` motivé** (`{motif, message, index}`, la forme du §6.1) et il tombe **avant
toute écriture** : ni message persisté, ni événement `chat.message` sur le bus. Un plafond dépassé ne
laisse donc pas un demi-tour de conversation derrière lui. L'`index` est ce qui permet à l'écran de
rendre le refus **sur la source fautive** plutôt qu'en bloc.

**Ce qui est refusé et ce qui est seulement dit** — même partage qu'au §6.9, et il compte
particulièrement ici : une **image** se joint comme n'importe quel fichier (le critère l'exige).
Depuis #1163 elle est **regardée par le modèle** du poste à l'envoi, et ce qu'il y voit entre au
contexte du message — donc au brief d'un run lancé depuis le fil. Ce qui reste illisible (un
binaire opaque, une image qu'aucun modèle configuré ne voit) ressort `ignore` **dans le rapport**,
avec son motif (§6.8), en `201` — un constat, pas une faute. C'est exactement ce que le rapport
existe pour dire, et c'est pourquoi l'écran ne promet nulle part d'avance ce qui sera lu.

**Un message sans texte mais avec des sources est accepté** : déposer un cahier des charges *est* le
message. Sans texte **ni** sources, c'est toujours un `422` (« message vide »).

**Le contenu extrait ne revient pas au navigateur.** Le `rapport` dit ce qui a été lu et ce que ça
coûte ; le Markdown, lui, est fait pour un prompt — il est persisté à côté du message et entre dans
la transcription **encadré comme donnée** (`markdown_context`, ENF-13), par ce seul chemin. Même
règle que `Lecture.to_dict` au §6.8, et pour la même raison : un fil rechargé n'a pas à rapatrier le
contenu intégral des documents.

L'emplacement d'ingestion d'un message est le sien — `chat-<identifiant>/` à côté des `<run_id>/` de
`core/ingestion/` —, et il suit le **même régime de rétention** que celui d'un run : aucun ramassage
à ce jour. Ce lot hérite d'une question ouverte, il n'en ouvre pas une nouvelle.

Implémentation : [`maestro/sources/composition.py`](../maestro/sources/composition.py) (la chaîne
partagée) et [`maestro/controltower/chat.py`](../maestro/controltower/chat.py). Côté écran :
`FilChat`, `components/chat/SourcesDuMessage.tsx` (la composition, glisser-déposer et collage
compris) et `components/chat/SourcesDuFil.tsx` (ce qui a été lu, replié sous le message).

**Couverture** (#485, lot final) — les trois temps que ce paragraphe décrit sont gardés **des deux
côtés**, et c'est ce que le critère demandait : rien ne sert de vérifier le dépôt à l'écran si la
route accepte ce qu'elle devrait refuser.

| ce qui est gardé | côté API | côté `apps/web` |
| --- | --- | --- |
| le **dépôt** — un fichier voyage par son identifiant, ses octets atterrissent dans l'emplacement d'ingestion **du message** | [`tests/test_chat.py`](../tests/test_chat.py) ④, [`tests/test_controltower.py`](../tests/test_controltower.py) ⑧ | [`apps/web/tests/fil-sources.test.tsx`](../apps/web/tests/fil-sources.test.tsx) |
| les **plafonds refusés** — `SourceRejected` avant toute écriture, `422 {motif, message, index}` | idem | le refus sur la source visée, et celui qui n'en vise aucune |
| le **rapport de lecture** — ce qui a été lu, ce qui a été ignoré, ce que le REST ne rapatrie pas | idem | replié sous le message, dépliable sur place |

Trois d'entre eux ne se voient d'aucun écran et sont ceux qui comptent le plus : un refus laisse le
fil **strictement vide** (ni message, ni lettre inter-agents, ni événement sur le bus) ; deux messages
n'ont **jamais le même emplacement d'ingestion** ; et un fil relu du disque perd le `markdown` de son
rapport — à dessein — mais **retrouve son contenu** par le champ `contexte`, sans quoi l'agent
cesserait de voir le document dès le tour suivant.

### 6.13 La frise d'activité d'un run — ce que les agents font et se disent (#355) — **livré**

La **quatrième lecture** d'un run, et celle qui manquait. Le Kanban dit « combien dans quel état »
(§6.1), le graphe « quoi après quoi » (§6.11), le journal « qu'a-t-il fait » (§6.2) ; aucune ne dit
**qui, quand, et à qui**. Le défaut se mesure : pendant un run, une **attente de décision humaine
était indiscernable d'un travail en cours** — 53 minutes perdues le 14 août sans qu'aucun écran ne le
dise.

- `GET /api/executions/{run_id}/frise` → `FriseRun` — la frise du run. `404` si aucune trace reçue
  pour ce `run_id`, par la même porte que `/cout` et `/graphe`. **Pas de `?projet=`** : le run seul
  suffit à désigner ce qu'on lit.

```jsonc
// FriseRun
{
  "run_id": "4f2a91c07b3d",
  // La chronologie, TRIÉE PAR LE SERVEUR : instant, puis rang du journal.
  "entrees": [
    { "id": "j-0007",                     // l'id du journal requêtable (§6.2)
      "type": "tache.statut",             // le type d'événement D'ORIGINE
      "couloir": "developpeur",           // toujours l'un des `couloirs` ci-dessous
      "agent": "developpeur", "role": "Développeur",
      "tache_id": "api-crud", "titre": "API CRUD",
      // Le statut RÉSOLU dans la machine à états (docs/03 §3) — vide pour un
      // message. C'est la seule valeur que la frise calcule.
      "statut": "en_cours",
      "objet": "démarrage de la tâche",   // le détail, ou le titre s'il n'y en a pas
      "horodatage": "2026-08-28T10:00:00+00:00" },
    { "id": "j-0008", "type": "message.inter_agents", "couloir": "developpeur",
      "agent": "developpeur", "role": "Développeur", "tache_id": "api-crud",
      "titre": "API CRUD", "statut": "",
      "objet": "handoff de developpeur à qa : à toi",
      "horodatage": "2026-08-28T10:00:05+00:00" },
    { "id": "j-0009", "type": "validation.demande", "couloir": "devops",
      "agent": "devops", "role": "DevOps", "tache_id": "deploiement",
      "titre": "Déployer", "statut": "en_attente_validation",
      "objet": "déploiement en production",
      "horodatage": "2026-08-28T10:01:00+00:00" }
  ],
  // Un couloir par agent du run, MUET COMPRIS ; `entrees` ne porte que des ids.
  "couloirs": [
    { "agent": "developpeur", "role": "Développeur", "repli": false,
      "entrees": ["j-0007", "j-0008"],
      // Le signe de vie du couloir (#836) : le dernier geste de l'agent sur une
      // tâche qui travaille — un attribut de l'en-tête, JAMAIS une entrée. Et
      // depuis quand CETTE tâche-là travaille (#894) : en multi-instances,
      // les deux temps viennent de la même tâche, celle du geste retenu.
      "activite": { "horodatage": "2026-08-28T10:00:42+00:00",
                    "libelle": "Écrit api/contacts.py, puis relit le résultat",
                    "travaille_depuis": "2026-08-28T09:54:30+00:00" } },
    { "agent": "devops", "role": "DevOps", "repli": false, "entrees": ["j-0009"],
      "activite": null },   // sa tâche attend un humain : elle ne travaille pas
    { "agent": "qa", "role": "Testeur", "repli": false, "entrees": [], "activite": null },
    // Le repli ferme la liste, et n'existe que s'il a recueilli quelque chose.
    { "agent": "", "role": "", "repli": true, "entrees": ["j-0011"], "activite": null }
  ],
  "total": 4,        // AVANT le plafond
  "plafond": 500,
  "tronquee": false  // à `true`, ce sont les entrées les PLUS RÉCENTES qui sont rendues
}
```

**Rien n'est créé : trois flux déjà persistés, assemblés.** `tache.statut` (le moteur consigne le
démarrage et l'issue de chaque tâche, blocages compris — #43/#98), `message.inter_agents` (la
messagerie journalise chaque passage de relais — #44) et les deux temps d'une validation (#48). La
source est le **journal requêtable** (§6.2) et non la projection : il porte déjà l'identifiant stable
que le tri exige, il est alimenté par le rejeu du journal durable **et** par la pompe, et il se filtre
par run. Chaque entrée garde son `id` — les deux lectures ne peuvent donc pas se contredire.

⚠ **`message.inter_agents` reste vide pour un run lancé depuis l'API**, et c'est la limite déjà
nommée au §6.11 pour les arêtes : le relais n'existe que si une messagerie est injectée
(`OrchestrationEngine(..., mailbox=…)`), or la Control Tower lance ses runs par
`OrchestrationEngine.default()`, qui n'en injecte aucune. La frise **montre** ce flux dès qu'il
existe (run CLI publié) ; elle ne le fabrique pas.

**Le tri se départage sur le rang, pas sur l'identifiant.** Les horodatages du dépôt sont à la
**seconde** (`Event`, `StepRecord`, `AgentMessage` — tous les trois), donc sur un run parallèle deux
entrées portent couramment le même instant, et un tri instable ferait sauter des lignes d'un
rafraîchissement à l'autre — c'est-à-dire pendant qu'on regarde. Le départage est le rang du journal,
figé à la consignation ; ce n'est **pas** la chaîne `j-0007`, où « j-10000 » précéderait « j-9999 »
(la raison est écrite au §6.2 pour la pagination, elle vaut ici mot pour mot). Conséquence
vérifiable : deux appels rendent le même ordre, quel que soit l'ordre d'arrivée.

**Le couloir suppose de savoir à qui rattacher une entrée, et le piège n'est pas l'absence d'agent.**
Le moteur consigne `agent="—"` sur une tâche **jamais routée** (`_consigne_blocage`) : un couloir
nommé « — » serait absurde, et ce sont précisément les entrées du troisième critère. Le repli les
recueille, elles y restent parfaitement lisibles — leur statut, lui, dit « bloquée ». Un couloir
**vide** est légitime : un agent du run qui n'a encore rien dit se lit comme tel, là où l'omettre le
ferait apparaître en cours de route sans qu'on sache s'il était prévu. Et le contrat que le deuxième
critère écrit en toutes lettres tient par construction : **le `couloir` d'une entrée est toujours
l'un des `couloirs` servis** — la déclaration ordonne les couloirs, elle ne les filtre jamais.

**`en_attente_validation` est produit ici pour une validation.** Le moteur ne l'émet pas pour
elle — il ne l'émet que sur une tâche suspendue faute d'un prérequis que le fil propose (#1181), et
cette seconde-là arrive sur la frise par son `tache.statut`, comme tout changement d'état —, et la
file `GET /api/validations` en dit l'**état courant**, jamais la **seconde** où la tâche s'est
arrêtée. Une frise a besoin de la seconde : `validation.demande` *est* ce changement de
statut, vu du run. Aucun vocabulaire nouveau n'est inventé — la décision reprend au mot près les deux
statuts (`approuve`, `refuse`) que le moteur écrit lui-même sur l'étape `<tâche>:validation`.

**Ce qui n'y entre pas est un choix** : `agent.activite` (relances, refus d'outil, activité en cours
de tâche) est le bruit de fond d'un run, ni changement d'état ni échange — l'y verser noierait les
trois signaux que le ticket demande de distinguer. `tache.usage` (#835, le relevé de ce qu'une tâche
en cours a consommé) reste dehors pour la même raison : c'est une jauge qui bouge, pas un fait qui
arrive — elle se lit sur la carte et sur le résumé du run. Le journal requêtable reste là pour qui
veut tout.

**Mais le couloir porte un signe de vie, et ce n'est pas une entrée** (#836, lot 2 de #834). Le choix
ci-dessus a un coût, mesuré sur un run réel (2026-08-30) : ~220 entrées de journal, **3** sur la
frise, et **1158 octets identiques à 90 s d'intervalle** pendant les douze minutes d'une tâche en
cours. Le remède n'est pas d'ouvrir `agent.activite` — la raison de l'écarter tient —, c'est de
donner au couloir un **attribut** : `activite`, le dernier geste de son agent sur une tâche qui
travaille, daté et abrégé — **le même** signe que celui du nœud `en_cours` du graphe (§6.11), tranché
une fois par la projection et lu ici par agent (`ControlTowerState.signes_de_vie_du_run` ; en
multi-instances, le plus récent de ses tâches en cours). Trois choses à ne pas défaire : `entrees` ne
reçoit **aucune** entrée d'activité et `TYPES_FRISE` ne bouge pas — le tri est intact, et c'est tout
l'intérêt d'un attribut de l'en-tête ; un couloir dont aucune tâche ne travaille rend `null`, ce qui
distingue à l'œil un agent qui avance d'un agent arrêté sans lire une ligne ; et un signe **n'ouvre
jamais** de couloir à lui seul — un agent qui travaille a un `:debut` consigné, donc son couloir, et
le repli n'en porte pas.

**Le direct passe par le canal existant, et la frise n'a pas d'événement à elle** — même doctrine que
le graphe : elle se recompose à la lecture, donc `tache.statut`, `message.inter_agents`,
`validation.demande` — et, pour le seul signe de vie, `agent.activite` — la font bouger sans second
canal.

**La borne se dit toujours.** `plafond` (500) retient les entrées les plus **récentes** — « pendant
qu'ils le font » se lit par la fin —, `total` compte avant, `tronquee` dit si la borne a mordu. Une
frise qui rendrait ses dernières lignes en silence ferait passer un run d'une heure pour un run de
cinq cents lignes.

Implémentation : [`maestro/controltower/frise.py`](../maestro/controltower/frise.py) (la composition,
module feuille comme `progression.py`), `ServiceJournal.entrees_du_run` pour la source,
`ControlTowerState.agents_du_run` pour les couloirs déclarés, et
[`maestro/controltower/routes/executions.py`](../maestro/controltower/routes/executions.py) pour la route.

Vérification : [`tests/test_frise_run.py`](../tests/test_frise_run.py) — la résolution d'une entrée
(dont le tiret qui n'ouvre aucun couloir), le tri **prouvé par deux présentations inverses de la même
matière**, les couloirs et l'invariant « aucune entrée perdue » vérifié par un **ensemble** et jamais
par un décompte, les trois états côte à côte sur un même run, le plafond qui mord par la tête, et la
route recoupée avec `GET /api/journal?run_id=…` entrée par entrée. Le **signe de vie du couloir**
(#836) et la garde de `TYPES_FRISE` sont dans
[`tests/test_run_qui_travaille.py`](../tests/test_run_qui_travaille.py) (#838, §6.13bis) : la frise
composée **sans** `activites` — la forme d'avant — y rend un couloir en cours sans signe (l'échantillon
fautif), la frise avec est identique à celle-là au JSON près une fois l'attribut retiré, et
l'ouverture d'`agent.activite` en bloc est **montrée** verser les gestes dans `entrees` avant que la
liste vraie ne soit vérifiée — dans le comportement et dans la source. Côté écran :
[`apps/web/tests/frise.test.tsx`](../apps/web/tests/frise.test.tsx).

L'écran qui consomme ce contrat est la **vue frise** (§2.4.4) : un tableau dont les lignes sont le
temps et les colonnes les agents — un `<table>` et non une grille de `<div>`, pour que l'association
`<th scope="col">` fasse porter à **chaque entrée son agent** sans le réécrire sur chaque carte.

### 6.13bis Ce que les vues d'un run portent pendant une tâche — et pourquoi la frise garde son tri (#834) — **livré**

Le chantier #834 en une mesure (2026-08-30, run `cc2d8e447f83`, deux tâches, ~30 min) : la chaîne
temps réel tenait — Redis → API → WebSocket **< 1 s**, WebSocket → rechargement de la page **~1 s**,
cycle de rechargement backend ~25 ms — et pourtant, pendant les douze minutes d'une tâche en cours,
**rien ne bougeait** : quatre nœuds strictement inchangés sur 60 s, une frise de **3** entrées pour
~220 lignes de journal (1158 octets identiques à 90 s d'intervalle), un Kanban qui bouge deux fois
en trente minutes, et **5,26 $ figés** depuis la fin de la tâche précédente. Le défaut n'était pas
la **synchronisation** mais la **matière** : toutes les vues étaient construites sur des données qui
ne changent qu'aux **frontières de tâche**, quand l'agent, lui, agit en continu.

Cette distinction est ce qui fixe la forme de ce que les tests gardent. Une suite qui vérifierait
« la page se recharge à l'événement » aurait été **verte pendant toute la durée du défaut** ; ce qui
se compte est la **présence des champs** et le **contenu** des payloads — jamais une durée (un
chronomètre en CI mesure la charge de la machine, règle de #577).

**Ce que chaque lecture porte pendant qu'une tâche est `en_cours`**, depuis #835 et #836 :

| lecture | ce qui bouge pendant la tâche | ce qui n'y entre pas |
| --- | --- | --- |
| la carte de tâche (`GET /api/taches`, le Kanban §2.2) | `activite` — le dernier geste de l'agent, horodatage et libellé court, plus `travaille_depuis`, l'instant où la tâche s'est mise au travail (§6.11, #894) ; `cout_usd` avec `cout_partiel: true` et `usage` — ce qu'elle a consommé jusqu'ici (§2.4.3) | ni statut ni colonne : une tâche qui travaille ou dépense **ne bouge pas** au Kanban ; et **aucune durée** — `usage.duree_ms` n'arrive qu'à l'issue, c'est pour cela que le second temps se dérive du départ |
| le nœud du graphe (§6.11) | les mêmes `activite`, `cout_usd`/`cout_partiel`, plus les `etapes` que l'agent coche (#489) | rien d'autre : le signe est **la** différence entre deux lectures d'une boîte en cours |
| le couloir de la frise (§6.13) | `activite` sur l'**en-tête** du couloir | **aucune entrée** : `entrees`, `total` et le tri sont ceux d'avant, au JSON près |
| le résumé du run (`GET /api/executions`, §6.1) | `cout_usd` — le soldé **plus** le dernier relevé de chaque tâche en cours — et `cout_partiel` | le grand livre (`/cout`) et la vue analytique restent **soldé seulement**, chaque ligne comptée une fois |

Trois règles, et où elles vivent :

- **Une règle, trois lecteurs.** « Seule une tâche `en_cours` porte un signe de vie » est écrit
  **une fois**, sur la carte (`EtatTache.signe_de_vie`) ; le nœud et le couloir lisent cette
  décision et ne la refont pas, si bien que la carte, le nœud et le couloir servent **la même
  valeur** par construction — jamais par trois calculs à tenir d'accord. `en_cours` **au sens
  strict** : le compartiment de la progression y range aussi `en_attente_validation`, mais une
  tâche arrêtée sur un humain ne travaille pas, et un signe dessus redirait « ça bouge » là où la
  vérité est « ça attend » — la distinction que #355 a fait exister. Une tâche arrêtée garde son
  dernier geste en mémoire et n'en montre rien.
- **La frise garde son tri, et le signe est ce qui le permet.** `TYPES_FRISE` n'a pas bougé :
  `agent.activite` est le bruit de fond d'un run, et l'y verser aurait noyé les trois signaux que
  #355 demande de distinguer (~220 lignes pour 3). Le signe de vie est un **attribut de l'en-tête
  du couloir**, jamais une ligne — la frise avec son signe et la frise sans sont identiques, une
  fois l'attribut retiré. C'est l'écart le plus plausible à la relecture (« une entrée par geste,
  ce serait plus vivant »), et il est refusé par un test, dans le comportement et dans la source.
- **Rien sur le canal.** Les trois lectures se recomposent **à la lecture** ; le `agent.activite`
  et le `tache.usage` qui les rafraîchissent circulent déjà, et le pouls `revision` du client
  suffit — la mesure du 2026-08-30 le disait avant le chantier, et le chantier ne l'a pas démentie.

**Ce que les vues ne portent pas**, et qu'il faut savoir avant de les lire : le coût en vol reste
`null` **partiel** tant que le fournisseur n'a pas tarifé (le SDK Claude tarife au résultat, docs/09
§4.2 en donne une grille indicative hors du code) — ce qui bouge d'abord pendant une tâche, ce sont
les **tokens** de `usage` ; une tâche en cours **avant son premier relevé** a exactement la carte
d'avant #835 (`null`, non partiel), et seul le relevé distingue les deux ; un signe de vie n'ouvre
**jamais** une carte ni un couloir — le moteur consigne `:debut` avant le premier geste — et le
repli de la frise n'en porte pas.

Vérification : [`tests/test_run_qui_travaille.py`](../tests/test_run_qui_travaille.py) (#838). Sa
méthode est celle du critère : chaque contrôle est d'abord joué sur un **échantillon fautif** — la
forme d'**avant** le chantier — et doit y rougir avant qu'on le croie sur la forme livrée. Les
échantillons sont ceux de la mesure : une carte `en_cours` sans geste (`activite: null`), un nœud
en cours immobile entre deux lectures, une frise composée sans `activites` dont le couloir en cours
n'a pas de signe, une carte en vol restée `null` non partiel, et `TYPES_FRISE` ouvert en bloc —
montré verser trois gestes dans `entrees` (six entrées pour trois) avant que la liste vraie ne soit
vérifiée. Puis la forme livrée : le libellé court et sa troncature dite, la règle stricte sur la
carte (attente de validation comprise, dont le compartiment dit pourtant « en cours »), le rejeu du
journal durable qui rend le même signe, le plus récent des gestes en multi-instances, deux lectures
espacées d'un geste qui rendent deux nœuds dont le signe est **la** différence, la frise identique
au JSON près une fois l'attribut retiré, les trois lectures de la carte de coût distinctes deux à
deux, le cumul du run qui bouge, et la route — carte, nœud et couloir servant le **même** signe, un
geste appliqué entre deux lectures qui change les trois sans toucher aux entrées, un run soldé qui
rend exactement la vue d'avant. `tests/test_usage_en_vol.py` garde le critique de #835 (total
soldé identique, relevé jamais compté deux fois). Côté écran, la ligne de #837 (§2.4.4) est gardée
par [`apps/web/tests/signe-de-vie.test.tsx`](../apps/web/tests/signe-de-vie.test.tsx) — le format
sous la minute (prouvé sur le format d'avant, qui taisait l'âge), l'ancienneté qui avance à
l'horloge factice sans rechargement, un seul timer pour tous les signes montés et l'horloge à 30 s
qui n'en suit pas le pas, puis les trois surfaces : le signe sur la seule boîte qui travaille
(un nœud arrêté que le payload doterait d'un signe est l'échantillon fautif, et la vue ne le montre
pas), effacé dès que la tâche attend un humain, la carte du Kanban, l'en-tête du couloir sans une
ligne de plus, et un run soldé sans aucun `[data-signe-de-vie]`.

### 6.14 Un fil est une suite de conversations (#694) — **livré**

Le lot 4 de #690, et la moitié backend de « il devrait être possible de démarrer un nouveau chat et
voir l'historique ». Jusqu'ici un fil était un JSONL **éternel** par agent : on ne pouvait ni
repartir de zéro, ni retrouver celui d'hier, ni nommer ce dont on avait parlé. L'écran, lui, ne
bouge pas — il continue de lire la conversation courante ; il se sert de tout ceci au §2.11 (lot 6).

- `GET /api/chat/{agent}/conversations` → les conversations du fil, **la plus récente d'abord** ;
  jamais vide.
- `POST /api/chat/{agent}/conversations` → `201` avec la carte de la conversation neuve.
- `GET /api/chat/{agent}?conversation=<id>` → le fil de **cette** conversation ; sans le paramètre,
  celui de la plus récente. La réponse **nomme** la conversation servie.
- `POST /api/chat/{agent}/messages` et `POST …/flux` (#692) acceptent un `conversation` dans leur
  corps, `GET …/flux` un `?conversation=` — absents, l'échange rejoint la plus récente. Chaque
  `MessageChat` et **chaque trame** du flux (`debut` comprise) portent désormais leur
  `conversation`.

```jsonc
// GET /api/chat/qa/conversations
{
  "agent": "qa",
  "role": "QA / Testeur",
  "conversations": [
    { "agent": "qa",
      "id": "20260828t143012-9f3a2b",      // l'identifiant porte son instant d'ouverture
      "titre": "Vérifie le déploiement",   // DÉRIVÉ du premier message, "" tant que rien n'est dit
      "debut": "2026-08-28T14:30:12+00:00",
      "derniere": "2026-08-28T14:31:40+00:00",
      "messages": 4 },
    { "agent": "qa", "id": "origine", "titre": "Le fil d'avant",
      "debut": "2026-08-01T09:00:00+00:00",
      "derniere": "2026-08-27T18:12:00+00:00", "messages": 26 }
  ]
}
```

**`origine` est la conversation qu'un agent a par défaut, et c'est par elle que le passé survit.**
Elle est stockée là où le fil l'a toujours été — `core/chat/<agent>.jsonl` —, les suivantes sous
`core/chat/<agent>/<id>.jsonl`. Un fichier écrit avant ce lot **devient** donc une conversation sans
être ni déplacé, ni réécrit, ni relu autrement : c'est le troisième critère du ticket, et c'est ce
qui fait qu'un poste qui met à jour **continue** sa conversation au lieu d'en commencer une. Une
installation qui n'ouvre jamais de seconde conversation écrit exactement les mêmes octets qu'avant.
Corollaire à connaître : `origine` est toujours listée et toujours adressable, fût-elle vierge — « un
agent sans aucune conversation » n'existe pas, donc « la plus récente » a toujours une réponse.

**Les métadonnées sont dérivées, jamais tenues à part.** Le titre vient du premier message de
l'utilisateur (son `resume`, donc « 2 source(s) jointe(s) : … » pour un message fait de seules
sources — §6.12), les horodatages du premier et du dernier. Un fichier annexe qu'un JSONL antérieur
n'aurait pas rendrait ces conversations-là sans titre ni date, et une migration qui les fabriquerait
réécrirait ce que le critère interdit de toucher. Le seul fait qu'aucun message ne porte est
l'**instant d'ouverture d'une conversation encore vide** : il voyage donc dans l'identifiant
(`20260828t143012-9f3a2b`), d'où il se relit sans ouvrir un fichier. Le jour où le stockage passera
en base (entité AGENT_MESSAGE, docs/03), les trois deviennent des colonnes sans que ce contrat bouge.

**Ouvrir est idempotent tant que rien n'a été dit.** Si la plus récente est vierge, elle *est* la
conversation neuve et c'est elle que le `201` rend. Sans cette règle, deux clics sur « nouvelle
conversation » laisseraient un historique de fils vides derrière eux, et le premier clic sur un agent
jamais contacté doublerait son `origine` avant qu'elle ait servi.

**L'ordre est celui de la dernière activité, et ouvrir en est une.** C'est ce qui départage les deux
lectures possibles de « la plus récente » : une conversation qu'on vient d'ouvrir passe devant celle
qu'on quitte (sans quoi le premier message d'un nouveau fil retomberait dans l'ancien), et écrire
dans une ancienne la ramène en tête (sans quoi « la conversation courante » serait figée sur la
dernière ouverte). Les horodatages étant à la **seconde** — celle du journal, §6.13 —, l'ordre se
départage à la milliseconde par la date du fichier : les deux gestes que le lot doit distinguer se
suivent en bien moins d'une seconde, et sans départage l'ordre dépendrait de l'ordre alphabétique des
identifiants, c'est-à-dire de rien. Le fait de domaine reste en tête de clé et décide seul dès qu'une
seconde s'est écoulée.

**Le répondeur ne voit que la conversation en cours** — et c'est ce qui donne son sens au bouton :
« repartir de zéro avec le même agent » n'a de contenu que si le modèle ne reçoit pas non plus le fil
d'avant. Le prompt est donc construit sur le fil de la conversation, jamais sur tout ce que l'agent a
entendu.

**Trois réponses à un identifiant, et elles ne se confondent pas.** Mal formé → `422` : c'est la
garde de traversée de chemin, la **même** que pour un nom d'agent, parce qu'un identifiant venu de
l'API désigne un fichier tout autant. Bien formé mais inconnu → `404` : on n'adresse pas un fil qui
n'existe pas. Absent → ce n'est pas une erreur du tout, c'est le cas nominal, celui d'un appelant
d'avant ce lot.

⚠ **Le fil reste transverse au projet** (§2.9, #281) : une conversation n'acquiert **pas** de
`projet_id`. `projet_id` voyage avec l'**envoi** (#683, §6.5) — il dit d'où part le message et à quoi
appartient ce que la réponse *ouvre* —, jamais avec le fil. Et l'événement `chat.message` du
WebSocket n'a pas changé : il ne porte pas la conversation, un client relisant le fil qu'il affiche.

Implémentation : [`maestro/controltower/chat.py`](../maestro/controltower/chat.py) (`Conversation`,
`ChatStore.conversations`/`courante`/`ouvrir`, `titre_conversation`, le champ `conversation` de
`MessageChat` et de `FragmentChat`) et
[`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py) pour les routes.

Couverture (lot 8, #698) : [`tests/test_chat_pleine_page.py`](../tests/test_chat_pleine_page.py),
sections ③ et ④. ③ garde ce que ce lot promet de **ne pas** faire — un `<agent>.jsonl` écrit avant
lui se relit sous `origine` et **ses octets ne bougent pas**, aucun fichier annexe n'apparaît à
côté, et ses métadonnées se dérivent quand même (titre, dates, compte). La comparaison porte sur les
**octets** et non sur ce qui se relit : un aller-retour qui ré-encoderait rendrait le même objet
Python en ayant réécrit le fichier — le piège de #141, sur un autre objet. ⚠ La sonde vérifie
**d'abord** que le fichier de l'échantillon ne porte pas de champ `conversation`, sans quoi elle
dirait « la rétro-compatibilité marche » d'une question jamais posée. ④ garde l'ouverture : le
`201`, l'idempotence tant que rien n'a été dit, l'ordre par dernière activité **dans les deux sens**
(la neuve passe devant, écrire dans une ancienne la ramène), les deux fils qui ne se mélangent pas,
et les trois réponses à un identifiant — `422` mal formé, `404` inconnu, absent = le cas nominal.

### 6.15 La demande de cadrage du fil — et le geste qui la tranche (#943) — **livré**

Une route, et un champ de plus sur le message. Les deux répondent à la **même** question, celle que
le constat **G10** du [retex du 2026-09-11](retex/2026-09-11-premiere-session-utilisateur.md) a
rendue visible : *où vit une demande de cadrage, et qui la voit ?*

Jusqu'ici, nulle part. L'orchestration proposait un run dans le **texte** de sa réponse — « Je
lance ? » — et ce texte était tout ce qui en restait. Le fil ne pouvait donc offrir aucun bouton, et
le panneau « Cadrage en attente » affirmait « aucun » au moment même où la question était posée : il
ne lisait que les runs **arrêtés sur leur brief** (§6.10), or une proposition n'a pas encore de run.
Deux surfaces qui se contredisent lisent deux endroits ; ici la seconde lisait le seul qui existait.

**Le champ.** `MessageChat.proposition` porte l'objectif soumis à l'accord — la troisième question
que le même objet porte, après ce qu'il **embarque** (`sources`, §6.12) et ce qu'il **ouvre**
(`run_id`, §6.5). Vide partout ailleurs ; une ligne écrite avant ce lot se relit à l'identique.

```jsonc
// MessageChat — le champ qui fait exister la demande
{
  "auteur": "orchestrateur",
  "contenu": "J'ouvrirais un run sur : « … ». Je lance ?",
  "run_id": "",                  // rien n'est ouvert : proposer n'est pas lancer (#685)
  "proposition": "Développer …", // ce qu'il DEMANDE — vide sur tout autre message
  "projet_vise": {               // OÙ le run travaillera (#1180), écrit en proposant ;
    "id": "prj-…",               // null sans proposition, ou sur une ligne d'avant #1180
    "nom": "depensio",
    "racine": "D:/projets/depensio"
  }
}

// CadrageDecisionRequete (corps de …/cadrage)
{
  "approuve": true,
  "objectif": null,        // la version CORRIGÉE ; null : la proposition part telle quelle
  "plafond_cout_usd": 5,   // les quatre bornes du run (#990, §6.16) — null : aucune
  "plafond_tokens": null,
  "timeout_tache_s": null,
  "parallelisme": 2,
  "projet_id": "prj-…",    // le projet de la fenêtre — le run suit celui de la PROPOSITION
                           // (projet_vise, #1180) ; celui-ci ne sert qu'à une ligne d'avant
  "conversation": null
}
```

**La route.** `POST /api/chat/{agent}/cadrage` → `201` + la **même paire** qu'un envoi (le geste,
puis la réponse). Elle ne repasse **pas** par le juge, et les deux raisons sont mécaniques :

- un accord au bouton n'est pas un texte à reconnaître, c'est un **acte**. Le faire rejuger paierait
  un appel modèle pour rejuger une décision déjà prise, et pourrait rendre autre chose qu'un accord
  sur une décision qui, elle, est certaine ;
- un objectif **amendé** ne survivrait pas au tour : le contrat de `_PROMPT_ORCHESTRATION` demande au
  juge, sur un accord, de recopier *mot pour mot* la proposition qu'il a faite. La correction serait
  silencieusement remplacée par l'original — c'est ce qui rend cette route nécessaire, et pas
  seulement économique.

⚠ **La propriété de #685 ne bouge pas : aucun run sans accord explicite.** Ce qui a été retiré à
l'époque est le lexique qui *devinait* un accord, jamais l'exigence d'en avoir un — et un bouton est
l'accord le plus explicite qu'on puisse recevoir.

**Le geste est écrit dans le fil**, et ce n'est pas une politesse : le canal n'a pas d'autre mémoire
que sa conversation (`maestro/controltower/orchestration.py`). Un accord donné au bouton sans trace
laisserait le tour suivant devant une proposition sans réponse, que le juge reproposerait. Il s'y
écrit dans les mots que le contrat du juge donne lui-même en exemple — « Oui, lance. », « Non, ne
lance pas. » —, et un objectif corrigé y est **recopié en toutes lettres** : sinon la relecture d'un
run amendé ne retrouverait nulle part ce qu'on a corrigé.

**`409` quand rien n'attend**, et c'est le `409` de §6.10 un cran plus tôt : aucune proposition, une
déjà tranchée, ou un fil dont le répondeur n'en fait pas (un agent du catalogue ne propose pas de
run). Il se tient **sans verrou** — le premier geste ayant écrit dans le fil, la demande n'est plus
la dernière chose dite —, et il couvre du même coup le double geste de deux fenêtres ouvertes.

**Une demande attend tant que rien n'a suivi**, et cette règle est énoncée **une seule fois** de
chaque côté : `proposition_en_attente` (`maestro/controltower/chat.py`) et `propositionEnAttente`
(`apps/web/lib/brief`). Ce n'est pas le temps qui périme une demande, c'est qu'on y ait répondu —
quoi qu'on ait répondu. Deux formulations de « ce qui attend » redonneraient exactement les deux
surfaces qui se contredisent.

Côté écran (§2.7.5) le partage est celui de `PanneauBriefs` : le **panneau signale et achemine**, le
**geste vit là où on lit la demande** — au pied du fil, à la place de la zone de saisie, dans la
forme que la carte « Décision » du brief a déjà fixée (accepter, refuser, et corriger sur place pour
amender). Deux boutons pour une seule question, ce serait la poser deux fois sur le même écran.

Implémentation : [`maestro/controltower/chat.py`](../maestro/controltower/chat.py)
(`MessageChat.proposition`, `proposition_en_attente`, `ServiceChat.trancher_cadrage`),
[`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`RepondeurOrchestration.trancher_cadrage`) et
[`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py) pour la route ; côté UI
`apps/web/lib/brief`, `apps/web/components/chat/DemandeDeCadrage.tsx` et le pied de
`apps/web/components/Conversation.tsx`. Couverture :
[`tests/test_chat_global.py`](../tests/test_chat_global.py) section ⑨ et
`apps/web/tests/demande-cadrage.test.tsx`.

#### 6.15.1 Déclarer un projet depuis le fil (#1294)

Le pendant, pour un **projet**, de la demande de cadrage ci-dessus (§2.0.2 pour l'écran). Le juge
de l'orchestration rend un quatrième verdict, `projet`, dont la dernière ligne porte la proposition
brute :

```json
{"verdict": "projet", "objectif": "",
 "projet": {"nom": "…", "dossier": "…", "origine": "nouveau|existant", "versionner": true,
            "raisons": {"nom": "…", "dossier": "…", "versionnement": "…"}}}
```

Elle est **vérifiée par le code** avant de voyager (`ServiceNaissance.verifier`). La réponse porte
alors `projet_propose`, qui ne cohabite avec aucune autre demande :

```json
{"nom": "kombucha-vitrine", "racine": "C:/Users/moi/Maestro/kombucha-vitrine",
 "origine": "nouveau", "versionner": true, "deja_versionne": false,
 "raison_nom": "…", "raison_dossier": "…", "raison_versionnement": "…",
 "ajustements": ["Le dossier … existe déjà et n'est pas vide : proposé …-2 à la place."]}
```

**La route.** `POST /api/chat/{agent}/projet` → `201` + la même paire qu'un envoi. Son corps est
`{approuve, conversation}`, **rien d'autre** : ce qui est déclaré est la proposition que le fil
porte, relue du fil. Une correction se dit dans la conversation, jamais dans ce corps. Un accord
déclare par la voie de `POST /api/projets`, puis par celle de `POST …/versionner` si c'était
proposé ; un dossier importé est ensuite lu (#1158). La réponse porte `projet_cree`
(`{id, nom, racine, origine, versionne, versionnement_refuse}`), que l'écran lit pour ouvrir le
projet. Un refus ne crée rien. Le geste s'écrit dans le fil (« Oui, crée ce projet. », « Non, ne
crée pas ce projet. »).

**Un « oui » tapé vaut le clic.** Sur le verdict `accord`, si le message d'avant portait une
proposition de projet que rien d'autre n'a suivie, c'est **elle** qui est déclarée
(`_projet_approuve`), et non ce que le modèle aurait recopié.

**`409` quand rien n'attend** (`DeclarationIntrouvable`), pour les mêmes trois raisons que le
cadrage : le double clic ne déclare pas deux projets. Une déclaration refusée par le disque ne lève
pas : elle se raconte, et la proposition est reposée.

Implémentation : [`maestro/controltower/chat.py`](../maestro/controltower/chat.py)
(`DemandeProjet`, `ProjetCree`, `projet_en_attente`, `ServiceChat.declarer_projet`),
[`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`VERDICT_PROJET`, `RepondeurOrchestration.declarer_projet`),
[`maestro/controltower/naissance.py`](../maestro/controltower/naissance.py) et
[`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py). Couverture :
[`tests/test_naissance_projet.py`](../tests/test_naissance_projet.py).

#### 6.15.2 Agir sur un run depuis le fil (#1179)

Le pendant, pour un run **déjà ouvert**, de la demande de cadrage (§2.9 pour l'écran). Le juge rend
un sixième verdict, `geste`, dont la dernière ligne porte l'action et les runs désignés :

```json
{"verdict": "geste", "objectif": "",
 "geste": {"action": "pause|reprise|annulation|relance", "runs": ["8a15f78f45d3"],
           "bornes": {"plafond_cout_usd": 15}}}
```

Les `bornes` ne valent que pour une relance, le seul geste qui ouvre un run. Le code confronte la
désignation à la projection : un run inconnu ne pose rien et se dit ; **plusieurs** runs connus ne
posent aucune carte et voyagent sur la réponse (`runs_candidats`) ; un seul run pose la carte
(`geste_run`) — si le service l'accepterait, ce que `ServiceExecutions.refus_du_geste` dit, sinon
une correction s'écrit derrière les mots du modèle et le refus voyage en `geste_fait`, comme celui
d'un clic (ci-dessous). La carte :

```json
{"action": "pause", "bornes": null,
 "run": {"run_id": "8a15f78f45d3", "titre": "…", "statut": "en_cours", "en_pause": false,
         "pause_depuis": null, "etat": "En cours"}}
```

**La route.** `POST /api/chat/{agent}/geste` → `201` + la même paire qu'un envoi. Son corps est
`{approuve, conversation}`, **rien d'autre** : ce qui s'exécute est la carte que le fil porte, relue
du fil. L'accord passe par `ServiceExecutions.agir` — les verbes des boutons (`mettre_en_pause`,
`reprendre`, `annuler`, `relancer`) —, et la réponse porte ce qui en est sorti, `geste_fait` :
`{action, run, nouveau, refus}`, où `run` est le run **relu** juste après le geste (`pause_depuis`
compris), `nouveau` le run qu'une relance a ouvert (rattaché aussi en `run_id`), et `refus` la
phrase du service quand l'état du run a refusé le geste — alors rien n'a été fait. Un refus ne crée
rien. Le geste s'écrit dans le fil (« Oui, mets ce run en pause. », « Non, laisse ce run tel
quel. », les bornes d'une relance à la suite).

**Un « oui » tapé vaut le clic.** Sur le verdict `accord`, si le message d'avant portait une carte de
geste que rien d'autre n'a suivie, c'est **elle** qui s'exécute (`_geste_approuve`) ; un refus du
service corrige alors les mots du juge, qui avait annoncé le geste avant de savoir.

**Les règles de refus vivent une fois**, dans le service (`refus_du_geste`) : les routes
`…/pause`, `…/reprendre` et `…/annuler` les appellent aussi, et n'en gardent que le code HTTP
(`404` inconnu, `409` soldé, déjà suspendu, pas suspendu, ou sans hôte pour la pause — #1503). La relance garde les siens (#349),
à un élargissement près : un run soldé par une **borne** — plafond de dépense, plafond de tours,
limite d'usage — se relance, comme celui que l'extinction a emporté (`CAUSES_RELANCABLES`),
parce qu'un plafond atteint n'a pas jugé le travail ; et `relancer` accepte les bornes du nouveau
run.

**`409` quand rien n'attend** (`GesteRunIntrouvable`), pour les mêmes trois raisons que le cadrage :
le double clic n'interrompt pas deux fois, et ne relance pas deux runs.

Le résumé d'un run porte `pause_depuis` (#1179), l'ancienneté de `en_pause`, et depuis #1543
`pause_cause` et `reprise_a` : pourquoi il est en pause quand ce n'est pas une personne (la limite
d'usage du fournisseur, §2.4.3 bis), et l'heure à laquelle il reprendra de lui-même.

Implémentation : [`maestro/controltower/gestes.py`](../maestro/controltower/gestes.py) (le
vocabulaire et `GesteRefuse`),
[`maestro/controltower/executions.py`](../maestro/controltower/executions.py) (`refus_du_geste`,
`agir`), [`maestro/controltower/chat.py`](../maestro/controltower/chat.py) (`GesteRunPropose`,
`GesteRunFait`, `RunVise`, `geste_run_en_attente`, `ServiceChat.trancher_geste`),
[`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`VERDICT_GESTE`, `PiloteDesRuns`, `RepondeurOrchestration.trancher_geste`) et
[`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py). Couverture :
[`tests/test_gestes_du_fil.py`](../tests/test_gestes_du_fil.py).

#### 6.15.3 Régler une attente depuis le fil — répondre à un agent, trancher une validation (#1183)

Le pendant, pour ce qui **attend quelqu'un** pendant un run, du geste sur un run (§2.9 pour
l'écran). Le bloc des attentes du juge porte l'identifiant de chaque question (`question_id`) et de
chaque validation (la tâche qu'elle retient, `tache_id`) ; le juge rend un septième verdict,
`attente` :

```json
{"verdict": "attente", "objectif": "",
 "attente": {"action": "reponse|approbation|refus", "cibles": ["schema:9f1c0a4bd3"],
             "texte": "Prends Postgres."}}
```

`texte` est la réponse que l'agent lira (`reponse`) ou la raison d'un refus (`refus`, vide sans
raison) ; il est ignoré sur une approbation. La **file** se déduit de l'action — une question ne
s'approuve pas, une validation ne se répond pas —, si bien qu'un identifiant ne peut pas viser la
mauvaise. Le code confronte les cibles à la projection : une attente inconnue ne pose rien et se
dit ; **plusieurs** ne posent aucune carte et voyagent sur la réponse (`attentes_candidates`) ; une
seule pose la carte (`reglement`) si le service l'accepterait, sinon une correction s'écrit derrière
les mots du modèle et le refus voyage en `reglement_fait`, comme celui d'un clic. La carte :

```json
{"action": "reponse", "texte": "Prends Postgres.",
 "suite": "l'agent attendait cette réponse : il la lit et reprend sa tâche",
 "attente": {"genre": "question", "identifiant": "schema:9f1c0a4bd3", "agent": "dev",
             "role": "Développeur", "titre": "Rédiger le schéma", "objet": "Postgres ou SQLite ?",
             "run_id": "8a15f78f45d3", "outil": "", "hypothese": "…", "echeance": "…"}}
```

`suite` est ce que le règlement fera, dit **par le service** (`ServiceAttentes.suite`), lu sur la
structure de l'attente et jamais sur son texte : une réponse fait reprendre l'agent qui l'attend,
ou le rattrapera au prochain appel identique passé l'échéance de sa question (#1025) ; une décision
sur un **acte** (`outil`) l'exécute ou l'écarte — l'agent poursuit alors sa tâche sans lui —, sur
une **écriture dans le projet** (`diff`) écrit le travail ou n'écrit rien, ailleurs fait reprendre
la tâche ou renonce à l'action demandée.

**La route.** `POST /api/chat/{agent}/reglement` → `201` + la même paire qu'un envoi. Son corps est
`{approuve, conversation}`, **rien d'autre** : ce qui se règle est la carte que le fil porte, relue
du fil. L'accord passe par `ServiceAttentes.regler`, et la réponse porte ce qui en est sorti,
`reglement_fait` : `{action, attente, texte, suite, refus}`, où `texte` est ce qui est parti et
`refus` la phrase du service quand l'attente a été réglée ailleurs — alors rien n'est parti. Le
geste s'écrit dans le fil (« Oui, envoie-lui cette réponse. », « Oui, refuse cet acte — raison :
… », « Non, ne lui réponds pas pour l'instant. »). Un « oui » tapé vaut le clic
(`_reglement_approuve`), comme pour un geste sur un run.

**Les règles vivent une fois**, dans le service (`ServiceAttentes`) : `POST
/api/questions/{id}/reponse` et `POST /api/validations/{tache}/decision` l'appellent aussi, et n'en
gardent que le code HTTP (`404` inconnue, `409` déjà réglée, `422` réponse vide). La raison d'un
refus n'est composée qu'à un endroit (`attentes.detail_de_la_decision`) : un refus motivé porte la
même, au caractère près, qu'il vienne de l'écran des validations ou du fil.

**`409` quand rien n'attend** (`ReglementIntrouvable`) : le double clic ne répond pas deux fois.

Implémentation : [`maestro/controltower/reglements.py`](../maestro/controltower/reglements.py) (le
vocabulaire, `AttenteVisee`, `ReglementPropose`, `ReglementFait`, `ReglementRefuse`),
[`maestro/controltower/attentes.py`](../maestro/controltower/attentes.py) (`ServiceAttentes`),
[`maestro/controltower/chat.py`](../maestro/controltower/chat.py) (`reglement_en_attente`,
`ServiceChat.trancher_reglement`),
[`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`VERDICT_ATTENTE`, `PiloteDesAttentes`, `RepondeurOrchestration.trancher_reglement`) et
[`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py). Couverture :
[`tests/test_attentes_du_fil.py`](../tests/test_attentes_du_fil.py).

### 6.16 Borner un run depuis le chat (#990) — **livré**

Le moteur sait arrêter un run sur quatre garde-fous depuis #9 — `plafond_cout_usd`,
`plafond_tokens`, `timeout_tache_s`, `parallelisme` —, `POST /api/executions` les expose depuis #185
et la ligne de commande aussi. Mais la **seule porte de lancement de l'interface** est la
conversation depuis #666, et elle ne les passait pas : `ouvrir_un_run` appelait `lancer(objectif)`
sans garde-fou, quoi qu'on ait pu vouloir. Un run lancé d'un écran était donc littéralement sans
borne — mesuré à **12,51 $** par le [retex du 2026-09-11](retex/2026-09-11-premiere-session-utilisateur.md)
(constat **G5**), pendant que l'écran Paramètres reconnaissait lui-même « Le plafond de dépense n'est
pas encore réglable depuis l'interface » et renvoyait à une option de ligne de commande.

**Le contrat.** Les quatre champs s'ajoutent au corps de `…/cadrage` (§6.15), **aux mêmes noms** que
sur `POST /api/executions` : c'est le même moteur qui les reçoit, et un second vocabulaire pour la
même chose se paierait au premier écran qui voudrait afficher les deux. Chacun est optionnel et
`null` vaut « pas de borne », comme partout ailleurs dans ce contrat.

**Ils voyagent avec l'accord**, et pas ailleurs, pour la raison exacte qui y fait passer l'objectif
amendé : le juge rend un objectif, jamais un formulaire, donc un tour de jugement les perdrait. ⚠
**Renversé par #1184** (§6.24) : « vas-y, 5 $ max » partait sans borne, faute de champ dans le
verdict ; un accord **tapé** porte désormais les bornes qu'il nomme, lues dans le verdict du juge.

**Ils ne sont pas jugés à la frontière.** La règle « un plafond est un maximum » vit dans
`ServiceExecutions.lancer`, qui refuse **avant toute écriture**, et la redoubler dans le canal
donnerait deux formulations qui finiraient par diverger. Un garde-fou hors bornes se raconte donc
**dans le fil** (« Le lancement a échoué : … ») plutôt que de remonter en statut : le geste, lui, a
bien eu lieu et reste acquis au fil — c'est l'invariant de #686 appliqué un cran plus loin.

**Le régime s'annonce dans les deux sens**, et c'est le troisième critère du ticket : la réponse qui
ouvre le run dit à quoi il s'arrêtera, ou qu'il ira jusqu'au bout. C'est la règle de la ligne
`plan :` d'un run d'outillage (#286) — taire l'illimité en ferait un oubli plutôt qu'un choix, or
c'est exactement le défaut qu'on corrige. Le **geste**, lui, ne recopie que ce qu'il a *ajouté*
(« Oui, lance — bornes : s'interrompt à 5,00 $ ») : le fil est la seule mémoire du canal, et un run
borné dont la trace ne dirait pas à quoi il s'est arrêté serait un run qu'on ne peut plus relire.

**La phrase est écrite une fois de chaque côté** — `BornesRun.en_phrase()`
([`maestro/controltower/bornes.py`](../maestro/controltower/bornes.py)) et `phraseDesBornes`
(`apps/web/lib/bornes`) —, et dans le même vocabulaire : des **verbes d'effet** (« s'interrompt
à ») plutôt que des étiquettes (« plafond de »). Relire dans le fil ce qu'on a vu sur l'écran ne
doit pas donner l'impression d'avoir lancé autre chose.

**Côté écran**, la forme est un choix rendu **sur pièces** (commentaires « Veille de conception » et
« Variante retenue » de #990) : trois variantes rendues sur la vraie stack, jugées par un regard qui
n'en était pas l'auteur, contre des références capturées en direct (Replicate, Vercel Spend
Management, les budgets GitHub). Ce qu'elles ont tranché :

- **au lancement, pas dans un écran de réglages** — d'après Replicate, où l'objectif et ses bornes
  tiennent dans un seul formulaire et où « Run » est à son pied. La variante qui posait des
  **défauts** dans Paramètres a été écartée : pour borner *ce* run-ci, il aurait fallu quitter une
  proposition en attente, aller régler ailleurs, puis revenir. Un second endroit où poser la même
  valeur serait aussi un second support de la même vérité ;
- **repliées, le repli portant le récapitulatif** — d'après Vercel, dont la ligne fermée porte le
  chiffre et l'état plutôt qu'un mot générique. La variante qui laissait les quatre champs ouverts
  en permanence a été écartée : elle alourdit **chaque** proposition ;
- **le contrôle à gauche de la ligne** — correction du regard neuf : au bord droit, il tombait sous
  le bouton flottant « ↓ Dernier message » du fil, qui recouvrait l'affordance ;
- **aucune invite grise** : « aucun » en `placeholder` se lit comme un champ vide, pas comme une
  valeur. Ce que vaut l'absence est écrit dans l'aide du champ.

**Paramètres cesse d'être un cul-de-sac** (critère 2) : la section « Coûts & plafonds » ne dit plus
« pas encore réglable depuis l'interface » et ne renvoie plus à une option de ligne de commande —
elle **dit où** (`/chat`), ce qui est le travail d'un écran de réglages dont la valeur vit ailleurs.

Implémentation : [`maestro/controltower/bornes.py`](../maestro/controltower/bornes.py) (`BornesRun`),
[`maestro/controltower/chat.py`](../maestro/controltower/chat.py) (`ServiceChat.trancher_cadrage`,
`_geste_de_cadrage`), [`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`LanceurRun`, `_ouvrir_un_run`), [`maestro/controltower/app.py`](../maestro/controltower/app.py)
(`ouvrir_un_run`) et [`maestro/controltower/routes/requetes.py`](../maestro/controltower/routes/requetes.py) (`CadrageDecisionRequete`) ; côté UI `apps/web/lib/bornes.ts`,
`apps/web/components/chat/DemandeDeCadrage.tsx` et
`apps/web/components/parametres/ParametresCouts.tsx`. Couverture :
[`tests/test_chat_global.py`](../tests/test_chat_global.py) section ⑦ et
`apps/web/tests/demande-cadrage.test.tsx` section ⑤.

### 6.17 La question libre d'un agent — la poser, y répondre (#1023) — **livré**, écran compris (#1025, §2.7.6)

Un agent ne pouvait demander qu'un **oui/non sur un acte** (`demander_arbitrage`, §2.6). Le canal
« question », dont la réponse serait du texte, a été renvoyé de #647 à #354 puis rendu à #647 — les
deux tickets se sont fermés sans le construire, et le socle des playbooks disait l'inverse de ce
qu'on veut : *personne ne répondra pendant la tâche, préfère une hypothèse à une question*. Ces deux
routes-ci sont la moitié moteur + API du chantier #1019 ; **l'écran de réponse est le lot #1025**
(§2.7.6), et il a emprunté ce contrat sans en ouvrir un second — il l'a seulement complété d'un
champ, `echeance`, dont la raison est écrite plus bas.

- `GET  /api/questions?projet=<id|tous|aucun>` → `200` + `EtatQuestion[]` — les questions posées par
  les agents, en attente d'abord, puis avec leur réponse. `projet` est **obligatoire**, au contrat
  commun du §6.0 : une question appartient au projet de la tâche qui la pose.
- `POST /api/questions/{question_id}/reponse` → `200` + `EtatQuestion` — la réponse humaine. L'agent,
  suspendu sur le bus, la reçoit et reprend. Ses règles vivent depuis #1183 dans le service des
  attentes (`ServiceAttentes.repondre`), que le fil de l'orchestrateur appelle aussi (§6.15.3).

```jsonc
// EtatQuestion (GET /api/questions)
{
  "question_id": "t2:9f1c0a4bd3",       // <tache>:<empreinte de la question> — **pas** la tâche seule
  "tache_id": "t2",
  "titre": "Rédiger le schéma de données",
  "question": "Postgres ou SQLite pour la démo ?",
  "hypothese": "je pars sur SQLite, plus simple à embarquer",
  "choix": ["Postgres", "SQLite"],       // [] quand l'agent n'en propose pas
  "agent": "bdd",
  "role": "Base de données",
  "attente": "sans réponse d'ici 240 s, l'agent reprendra sur son hypothèse : …",
  "echeance": "2026-09-20T09:16:31+00:00", // la même borne, en date (#1025)
  "statut": "en_attente",                // puis "repondue"
  "reponse": "",                         // le texte humain, une fois écrit
  "projet_id": "prj-7f3a",
  "run_id": "run-2026-09-20-01",
  "horodatage": "2026-09-20T09:12:31+00:00"
}

// ReponseQuestion (corps de …/reponse)
{ "reponse": "Postgres — la démo tourne déjà sur le compose" }
```

**Du texte, pas un booléen — et c'est le contenu de la décision.** `POST …/reponse` ne porte ni
`approuve` ni `motif` : une question ne soumet **aucun acte**, il n'y a donc rien à approuver ni à
refuser. Faire voyager une question dans le canal des validations aurait demandé d'élargir ses trois
contrats (`Validateur`, `Arbitre`, `ArbitreActe`), tous typés pour un `bool` — exactement ce que #320
avait déjà tranché dans l'autre sens en donnant au brief un canal à lui
([docs/32 §5.2](./32-decision-cran-orchestrateur.md)).

⚠ **Répondre n'approuve rien, et c'est le troisième critère du ticket (EF-08).** Le texte écrit ici
n'autorise aucun appel d'outil : il ne traverse pas le hook `PreToolUse`, ne compose aucune
`DemandeValidation`, et un outil classé `ask` reste **refusé** sans canal d'arbitrage, qu'une
question ait été posée ou non. La file du §2.6 reste le seul endroit où un acte se tranche.

**L'identité est la question, pas la tâche.** La file des validations s'indexe par `tache_id` et
l'assume (#48 : une nouvelle demande remplace la précédente) ; ici ce serait faux — une tâche pose
plusieurs questions, et une question laissée sans réponse **reste en vol** pendant que son agent
reprend. Deux questions d'une même tâche peuvent donc attendre ensemble, et la réponse écrite pour
l'une ne doit pas être rendue à l'autre. `question_id` est **déterministe** (la tâche, puis
l'empreinte de la question) : la même question reposée porte le même identifiant, ce qui est
exactement ce que la mémoire des réponses tardives promet.

**`404` / `409` / `422`, et chacun dit autre chose.** `404` : aucune question ne porte cet
identifiant. `409` : elle a déjà reçu une réponse — jamais deux fois répondu, l'agent n'ayant lu que
la première. `422` : la réponse est **vide** — ce serait dire à l'agent qu'on lui a répondu sans rien
lui apprendre, c'est-à-dire pire que le silence, qui lui dit au moins la vérité.

**Une question reste servie tant que personne n'y a répondu**, même après que l'agent a repris. Ce
n'est pas un oubli de fermeture : à la borne, l'agent reprend sur **l'hypothèse qu'il avait
annoncée** (troisième critère), et la question continue de valoir — une réponse tardive est retenue
(`MemoireArbitrage`, #584) et le même appel rejoué la retrouve sans nouvelle attente. Ce que l'agent
a fait entre-temps se lit **au journal du run**, étape `<tache>:question`, statut
`question_sans_reponse`, sortie = l'hypothèse, **description = le motif** (« aucune réponse après
*n* s à : … ») — deux champs et jamais une phrase, comme la décision tranchée seul de #1024, pour
que la liste des décisions d'un run (§6.18) n'ait rien à redécouper. C'est la raison pour laquelle
il n'existe pas de statut « sans réponse » côté file : fermer la question dirait à l'écran qu'il n'y
a plus rien à écrire, ce qui serait faux.

⚠ **D'où `echeance`, ajoutée par le lot de l'écran (#1025)** : la borne, en **date**, posée à la
publication. Le statut ne bougeant pas à la borne — et il a raison de ne pas bouger —, l'écran
n'avait que deux recours pour dire que l'agent est déjà reparti, et les deux sont refusés par le
dépôt : lire le chiffre dans la phrase `attente`, c'est-à-dire juger du texte par un motif (#746),
ou recopier `BornesArbitrage.attente_s` côté navigateur, c'est-à-dire deux supports pour un même
réglage. Elle voyage donc sur l'événement `question.demande` à côté de `detail`, exactement comme
`hypothese` : `detail` est la **phrase** qu'un fil affiche sans rien composer, `echeance` le **fait**
avec lequel on compare une horloge. Vide sur une question publiée avant ce lot, et l'écran dit alors
« en attente » sans dire jusqu'à quand.

**Le run n'est pas suspendu.** `_suspend_sur_arbitrage` (#571) existe parce qu'une tâche arrêtée sur
un acte sensible l'est *indéfiniment* — sans décision, elle ne repart jamais. Une question a une
**issue par défaut** : marquer le run « en attente » le laisserait bloqué à l'écran quelques minutes
après que plus personne n'attend, c'est-à-dire refaire en plus petit la promesse fausse que #571 a
supprimée.

**Deux événements, comme les deux autres canaux d'attente** : `question.demande` (le moteur publie,
avant d'attendre) et `question.reponse` (cette route publie, la projection l'applique en place puis
le bus le porte au moteur — l'état est appliqué **d'abord**, comme pour la décision de validation,
si bien que le REST répond déjà à jour et que la pompe réapplique sans effet). Ils entrent dans la
**frise** d'un run (§6.13) au même titre que `validation.*` : une question est la seconde où un agent
attend quelqu'un, et la frise est le seul écran qui dise *l'instant* où cela arrive.

**Ce qui est expurgé, et ce qui ne l'est pas.** Question, choix et hypothèse sont du texte qu'un
modèle a composé : ils passent par `redact_secrets` avant de partir sur le bus, comme la `raison`
d'un arbitrage. Les identifiants (`question_id`, `tache_id`, `run_id`, `projet_id`), eux, sont les
nôtres et ne le sont pas. La **réponse humaine** ne l'est pas non plus : elle ne voyage pas pour être
affichée mais pour **atteindre l'agent**, et un `[REDACTED]` au milieu lui ferait lire autre chose
que ce qu'on a écrit — c'est la raison qui vaut déjà pour les réponses de clarification (§6.10).

**Une question peut aussi venir du Chef de projet, sur une tâche en échec (#1178).** Quand une tâche
échoue et que le Chef de projet ne sait pas la faire aboutir seul — ce qui manque, seul
l'utilisateur peut le donner (un accès, un secret, une décision), sa proposition a été refusée, ou
ses tentatives sont épuisées —, le moteur pose la question **par ce canal-ci**, sans en ouvrir un
autre : même événement `question.demande`, même carte au pied du fil de l'orchestration, même route
de réponse. `agent` vaut `orchestrateur`, `tache_id` la tâche en échec, et `question` porte d'abord
ce que le Chef de projet attend, puis les **faits** — la tâche, chaque tentative faite avec son
erreur, le diagnostic —, écrits par le moteur et non par le modèle : une question qui oublierait la
cause ferait répondre à l'aveugle. `hypothese` dit ce qui se passe sans réponse : la tâche reste en
échec, et celles qui l'attendent ne s'exécutent pas. Le run **attend** : l'aval de la tâche ne part
pas pendant la question, les tâches indépendantes continuent. La borne est la même
(`MAESTRO_ARBITRAGE_ATTENTE`), l'issue est consignée de la même façon (étape `<tache>:question`), et
la réponse revient au Chef de projet, qui la tient pour **autorité** — une nouvelle tentative qui en
tient compte, ou l'abandon s'il le demande. Moteur :
[`maestro/engine/rattrapage.py`](../maestro/engine/rattrapage.py), gardé par
[`tests/test_rattrapage.py`](../tests/test_rattrapage.py).

**La carte dit qui demande (#1396).** Une question du Chef de projet se lit comme telle : en-tête
« Question du Chef de projet » (l'écran le reconnaît à `agent` = `orchestrateur`, l'identifiant
que le moteur pose, jamais à un texte), sans son rôle de journal sur la ligne de la tâche, et
`attente` le fait parler — « sans réponse d'ici *n* s, le Chef de projet s'en tiendra à ceci : … »,
là où un agent « reprendra sur son hypothèse ». Et la question **quitte le fil à la borne**
(`retirer_sans_reponse`, comme la proposition de versionner de #1298) : passé ce délai, la boucle a
conclu et plus rien ne lirait une réponse. C'était la limite que cette section disait plutôt que de
la taire — la carte promettait qu'une réponse « sert encore », vrai pour un agent qui rejouera le
même appel, faux pour une tâche dont le run est déjà reparti.

**Une livraison que la vérification n'a pas pu juger se demande aussi (#1396).** Quand l'agent a
livré et que c'est son vérificateur qui est resté en panne ([docs/45 §3](./45-decision-une-tache-verifiee-en-l-executant.md)),
le Chef de projet ne diagnostique rien et ne refait rien : il demande, d'emblée, sur cette même
carte. `question` dit que la tâche a livré sans être jugée, où en est sa vérification — chaque
critère et son état, et pour ce qui n'a pas pu être joué, pourquoi (une commande coupée dit son
délai et d'où il vient) —, puis les faits, la cause de la panne comprise ; `hypothese` dit que la
tâche **garde sa livraison** et que rien ne part dessus ; et un geste est déclaré en `choix`,
« Accepter la livraison telle quelle ». Cette question-là **n'a pas de borne** (#1715) : se taire
n'est pas juger, elle attend la personne comme une validation, `attente` le dit (« elle attend
votre réponse, sans délai : en attendant, le Chef de projet s'en tient à ceci : … »), `echeance`
reste vide, et la carte de la tâche dit « Attente humaine » (`en_attente_validation`) tant
qu'elle attend. Seule la fin du run la retire du fil. Ce geste solde la tâche « terminée » —
fusion de sa branche comprise, sous l'accord d'écriture du run (#706) —, et l'aval part dessus ;
le résultat garde `verification_en_panne`, puisqu'elle n'a toujours pas été vérifiée. Une réponse
en mots part au Chef de projet, qui la lit en sachant que le travail est livré. Le geste n'est
offert que par un exécuteur qui sait solder la livraison (en process) ; un exécuteur distribué
pose la question sans lui — limite dite.

**Et ce qui manque à une tâche s'y propose, au moment où il manque (#1181).** Un prérequis que
Maestro sait nommer — un **serveur MCP** à authentifier ou injoignable, un **secret**, un **outil**,
un **rôle** absent de l'équipe — ne fait plus échouer la tâche : elle est **suspendue** (sa carte
passe en `en_attente_validation`, « Attente humaine »), et le fil propose le remède. Deux sources, et
aucune ne lit un texte : le moteur **constate** un serveur injoignable (les faits voyagent en données
sur l'exception de l'adaptateur) ou un rôle que personne ne couvre (le routage), et le Chef de
projet **nomme** ce qu'un agent a signalé comme blocage (`signaler_blocage`, #719 — geste
`proposer`). Un rôle recrutable part sur la **carte d'équipe** (le canal de renfort de #1227, la
demande portant alors la tâche suspendue, `recrutement.tache`) ; tout le reste part sur la **carte
d'une question** de ce canal-ci, avec ce qui manque, la **procédure** pour le donner — pour un
serveur, celle que la bibliothèque MCP connaît : son mode d'accès, les variables à renseigner dans
l'écran Intégrations, le lien vers la procédure de l'outil — et un seul geste déclaré en `choix`,
« C'est fait — reprendre la tâche ». Ce geste reprend la tâche **telle quelle, dans le même run** ;
un même manque rencontré à la reprise se repropose (« toujours suspendue »), deux fois au plus. Une
réponse écrite en mots n'est lue par aucun motif : elle part au Chef de projet, qui la tient pour
autorité — il peut alors rejouer la tâche à l'identique, ce qu'un échec non passager n'autorise
qu'après une réponse. Sans réponse à la borne, la tâche reste en échec et sa carte le dit. Moteur :
[`maestro/prerequis.py`](../maestro/prerequis.py) et
[`maestro/engine/loop.py`](../maestro/engine/loop.py) (`_rattrape`), gardé par
[`tests/test_prerequis_en_cours_de_run.py`](../tests/test_prerequis_en_cours_de_run.py).

Implémentation : [`maestro/providers/question.py`](../maestro/providers/question.py) (le vocabulaire
du verbe `mcp__maestro__poser_une_question` et ses deux frontières),
[`maestro/providers/claude.py`](../maestro/providers/claude.py) (`_outil_question`),
[`maestro/engine/questions.py`](../maestro/engine/questions.py) (`DemandeQuestion`,
`identifiant_question`), [`maestro/engine/executor.py`](../maestro/engine/executor.py) (`_question`,
`_consigne_question` — c'est là que vit la **borne**, avec le journal),
[`maestro/controltower/question.py`](../maestro/controltower/question.py)
(`ArbitreQuestionControlTower`) et [`maestro/controltower/routes/validations.py`](../maestro/controltower/routes/validations.py)
pour les deux routes. Gardé par
[`tests/test_questions_agents.py`](../tests/test_questions_agents.py) (#1027) — la suspension et sa
borne, l'hypothèse écrite à l'échéance dans ses deux champs, la réponse tardive retrouvée **sans
nouvelle demande**, le refus d'un acte malgré une réponse (EF-08), et les trois refus de la route
(`404`/`409`/`422`) — et, pour le cadrage projet, par
[`tests/test_appartenance_projet.py`](../tests/test_appartenance_projet.py).

---

### 6.18 Les décisions qu'un agent a tranchées seul, dans la vue d'un run (#1026) — **livré**

La **cinquième lecture** d'un run. Le Kanban dit « combien dans quel état » (§6.1), le graphe
« quoi après quoi » (§6.11), la frise « qui, quand, et à qui » (§6.13), le journal « qu'a-t-il
fait » (§6.2) ; aucune ne dit **ce qui a été décidé sans moi, et pourquoi**. C'est la condition que
#1019 pose à l'autonomie : *elle n'est acceptable que si elle se vérifie après coup*. Le lot 2
(#1024) a fait consigner ces décisions ; sans cette lecture elles étaient **écrites puis
invisibles** — noyées dans le journal, et rendues par la branche `default` du front, qui affichait
le statut brut du bus.

- `GET /api/executions/{run_id}/decisions` → `DecisionsRun`. `404` si aucune trace reçue pour ce
  `run_id`, par la même porte que `/cout`, `/graphe` et `/frise`. **Pas de `?projet=`** : le run
  seul suffit à désigner ce qu'on lit.

```jsonc
// DecisionsRun
{
  "run_id": "4f2a91c07b3d",
  // DU PLUS RÉCENT AU PLUS ANCIEN — comme le journal du run (§6.2) et non comme
  // la frise : les deux lectures chronologiques de la bascule vont dans le même
  // sens, sinon passer de l'une à l'autre demande de relire le sens de lecture.
  "entrees": [
    { "id": "j-0031",                    // l'id du journal requêtable (§6.2)
      // La famille, et il en faut deux. `tranchee` : l'agent a jugé que la
      // question ne demandait personne (#1024). `hypothese` : il a demandé,
      // personne n'a répondu avant la borne, il est reparti sur ce qu'il avait
      // annoncé (#1023, §6.17). `hypothese` (le booléen) est le raccourci de
      // `origine === "hypothese"` — servi plutôt que recalculé, pour que la
      // marque ne dépende pas d'une comparaison de chaîne côté client.
      "origine": "hypothese", "hypothese": true,
      "tache_id": "api-crud",
      // Le TITRE de la tâche, résolu depuis la projection — pas le `nom` de
      // l'étape de journal, qui le porte préfixé (« Décision de l'agent — … »).
      // Vide quand la tâche n'est pas connue : la vue rend alors l'identifiant.
      "tache": "API CRUD",
      "agent": "developpeur", "role": "Développeur",
      // Les deux champs que le moteur sépare à L'ÉCRITURE (#1024) : cette route
      // ne redécoupe rien, et la vue non plus.
      "decision": "Pagination en curseur plutôt qu'en offset",
      "raison": "aucune réponse après 900 s à : offset ou curseur pour la liste ?",
      "horodatage": "2026-09-20T17:04:11Z" }
  ],
  "total": 7,        // AVANT le plafond
  "hypotheses": 2,   // AVANT le plafond, lui aussi : une liste tronquée le
                     // recompterait sur ce qu'elle a reçu, donc faux
  "plafond": 200,
  "tronquee": false
}
```

**Rien n'est créé.** Les deux flux sont déjà persistés et déjà servis par
`GET /api/journal?run_id=…`, dont chaque entrée garde ici son identifiant. Comme le graphe et la
frise, cette liste **n'a pas d'événement à elle** : elle se recompose à la lecture, donc la mise à
jour en direct passe par le flux existant, sans second canal.

**Deux familles, jamais mêlées.** « Je n'avais pas à demander » et « j'ai demandé et personne n'a
répondu » ne sont pas le même fait : les ranger sous un même mot reviendrait à ne plus pouvoir dire
lequel des deux on lit — c'est le partage que `EVENEMENT_TACHE_DECISION` fait déjà entre la décision
d'un **agent** et celle d'une **personne** (`validation.decision`). Une étape de question soldée par
une **réponse** n'entre pas dans la liste : quelqu'un a répondu, c'est le contraire de l'autonomie,
et elle reste au journal.

**Cette route ne juge rien.** Une décision autonome n'y est ni approuvée ni refusée, et répondre
après coup à une question reste l'affaire de `POST /api/questions/{question_id}/reponse` (§6.17).
Elle ne résume rien non plus : décision et motif sortent tels que l'agent les a écrits, expurgés des
secrets en amont sur le bus.

**À l'écran** (`/runs/[runId]`) : une **cinquième entrée de la bascule de vues**, et non un bloc de
plus. C'est ce que la règle des trois places impose ici (docs/30 §4.1, §4.2 — la vue d'un run tient
en 2 blocs + onglets) : une `<nav>` n'occupe aucune des trois places, un bloc empilé sous le résumé
en occuperait une. L'onglet **reste là quand le run n'a rien décidé seul**, comme les quatre autres,
et l'écran dit alors *pourquoi* c'est vide (aucun agent n'a eu à trancher hors de son brief, aucune
question n'est restée sans réponse) : un onglet qui apparaîtrait en cours de run déplacerait les
autres sous le pointeur, et « rien n'a été décidé seul » est une réponse, pas une absence de vue.

**La forme de la liste a été tranchée sur pièces** (#1009) : trois variantes rendues sur la stack
— la ligne dense, la table à six colonnes, le groupement par tâche — et jugées par le sous-agent
`regard-neuf` contre les références capturées par la veille. La **ligne dense** l'emporte : la
décision en premier plan, son motif en second juste dessous, l'heure et l'icône de famille en
gouttière, l'agent et le renvoi vers la tâche en colonne à droite. Le choix, les écartées et leurs
raisons sont consignés sur le ticket (commentaire `## Variante retenue`).

Implémentation : [`maestro/controltower/decisions.py`](../maestro/controltower/decisions.py)
(la composition), [`maestro/controltower/routes/executions.py`](../maestro/controltower/routes/executions.py) (la route),
`apps/web/components/runs/DecisionsRun.tsx` et `apps/web/lib/vuesRun.ts` (l'écran). Gardé par
[`tests/test_decisions_autonomes.py`](../tests/test_decisions_autonomes.py) (#1027) — les deux
familles jamais mêlées, la question **répondue** qui n'y entre pas, le sens de lecture, le plafond
qui se dit, et le 404 de la route — et par `apps/web/tests/decisions-run.test.tsx` pour l'écran :
une ligne par décision dans l'ordre servi, l'hypothèse marquée par **une forme et un mot**, et les
trois états d'une liste vide (chargement, échec de lecture, run qui n'a rien tranché seul).

### 6.19 L'équipe d'un projet — proposée, puis créée (#1039, #1040) — **livré**

Deux routes, et **tout** les sépare : la première ne crée rien, la seconde crée tout. C'est le cœur
du chantier « équipe sur mesure » ([docs/37](./37-decision-equipe-sur-mesure.md)) — *un projet naît
sans agent, son analyse lui propose une équipe, l'utilisateur la valide*.

- `POST /api/projets/{id}/equipe/proposition` → `TeamProposal`. Corps **vide** : le projet est
  **analysé** (#1030) — le cas d'un projet existant. Corps portant les `choix` du questionnaire
  d'outillage (#1031) : l'équipe se dérive de ces **réponses**, sans qu'aucun fichier soit ouvert —
  le cas d'un projet neuf. Même dérivation dans les deux cas, et `source` dit laquelle a servi.
  **Depuis #1350**, un corps vide sur un projet **encore vide** — aucun fichier que le manifeste
  d'outillage ne déclare, le cas du fil qui propose l'équipe après avoir écrit l'outillage — reprend
  les réponses que ce manifeste garde (`source.choix`, [docs/38 §4.1](./38-decision-outillage-universel-du-projet.md)) :
  analyser un disque qui ne porte que l'outillage de Maestro ne disait du projet que son nom, et les
  raisons des rôles valaient pour n'importe quel dépôt. C'est la règle même qui ouvre l'outillage
  dans le fil (décrit tant qu'il n'a pas de fichier à lui, lu ensuite).
  **Depuis #1591**, les skills que ces réponses recommandent sont confrontés au disque — leur seule
  présence, aucun fichier n'est ouvert : un skill que l'outillage accepté a déjà écrit sort
  `deja-present`, et la carte d'équipe ne le dit plus « à générer ». La raison de l'autorisation
  d'exécution nomme alors les skills où les commandes du rôle sont écrites, au lieu d'affirmer
  qu'aucune ne l'est ; le cran, lui, ne change pas (#1226).
  **Depuis #1159** ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)), c'est le **modèle**
  qui compose l'équipe pour le besoin réel du projet — ses constats, ce que la personne a répondu,
  les cinq gabarits comme matière et non comme liste fermée —, puis l'exécution **vérifie** ce qu'il
  a écrit (raison obligatoire, gabarit et skills confrontés à ce qui existe, preuve confrontée à ce
  que l'analyse a lu, instances bornées, orchestrateur jamais recruté). Un modèle qui ne répond pas
  fait retomber sur les **règles** des gabarits, et `composition` le dit, avec sa cause.
- `POST /api/projets/{id}/equipe/correction` → `TeamCorrection` (#1159). La personne corrige
  l'équipe proposée **avec ses mots** — « ajoute quelqu'un pour la sécurité » — depuis la carte
  d'équipe du fil (#1331). Corps : `demande` (une phrase, 500 caractères au plus), `equipe`
  (l'équipe **telle que la carte la montre** : `nom`, `role`, `retenu`, `instances`, `navigateur`
  et le `playbook` qu'on y lit) et, facultatifs, les `choix` d'un questionnaire d'outillage. Rien
  n'est créé : la carte applique la correction à ce qu'elle montre, et la création reste la route
  suivante. `422` sur une demande vide ou trop longue (refusée **avant** tout appel), **`502`** si le
  modèle ne répond pas — une correction n'a pas de repli, aucune règle ne comprend une phrase.
  **Depuis #1521**, le modèle lit le playbook de chaque rôle montré : une demande qui fixe une
  convention du projet — « le testeur écrit ses tests avec pytest » — **réécrit** chaque playbook
  qui la contredit, celui que la phrase cite comme les autres, sans retirer ni remplacer le rôle ; et
  il ne dit jamais ce qu'un playbook prescrit sans l'avoir lu. Une réécriture qui échoue laisse ce
  playbook tel qu'il était, et la `reponse` le dit. À la proposition comme sur un rôle ajouté, le
  playbook écrit pour le projet reçoit ce que la personne a répondu et ce que le projet montre : il
  ne contredit aucune réponse, et une restriction bornée à une partie (« bibliothèque standard pour
  le générateur ») n'y gagne pas tout le projet.
- `POST /api/projets/{id}/equipe` → `CreatedTeam`, **201**. Le corps rapporte la proposition **telle
  que l'API l'a servie**, rôles retirés ou instances ajustées, rôles ajoutés par une correction
  compris.

`404` si le projet est inconnu, `422` motivé s'il est illisible, si sa racine ne l'est plus, ou si
l'équipe est refusée — jamais un `500`.

```jsonc
// TeamProposal — POST …/equipe/proposition
{
  "proposition": 1,                    // VERSION de la forme : un consommateur doit
                                       // pouvoir dire « je ne sais pas lire ça »
  "id": "equ-9f3a21bc", "projet_id": "prj-depensio",
  "faite_le": "2026-09-21T10:12:44+00:00",
  "resume": "Développeur ×2, QA / Testeur — 2 rôle(s), 3 instance(s) ; 4 rôle(s) écarté(s)",
  "source": { "origine": "analyse", "analyse_id": "ana-4c21" },  // repris tel quel
  // QUI a composé l'équipe (#1159) : "modele" — pour le besoin de CE projet —, ou
  // "regles" — les cinq gabarits, le repli quand le modèle n'a pas abouti, `raison`
  // disant pourquoi. Vide sur un renfort (#1227), dont le poste vient du plan.
  "composition": { "origine": "modele", "raison": "" },
  "roles": [
    { "nom": "dev",                    // le slug de la FICHE qui sera créée…
      "role": "Développeur",
      "gabarit": "developpeur",        // …jamais celui du gabarit : le playbook du
                                       // code le masquerait (docs/04 §2). Vide pour
                                       // un rôle composé HORS des gabarits (#1159) —
                                       // mobile, apprentissage, sécurité…
      "competences": ["api", "backend", "frontend", "refactor"],
      "raison": "le projet est écrit en Python (62 % des fichiers de code vus) : …",
      // L'ENDROIT du projet qui le justifie — le fichier lu, pas une phrase. `null`
      // quand rien ne le désigne (un projet sans code garde un développeur).
      "justification": { "nom": "Python", "chemin": "src/app.py", "role": "48 fichier(s) Python" },
      "instances": 2,
      "raison_instances": "2 langages substantiels (Python 62 %, TypeScript 31 %) : …",
      "outils": ["Read", "Write", "Edit", "Glob", "Grep", "Bash"],
      "playbook": "…",                 // celui qu'on lit à l'écran, et qui sera écrit
      "playbook_origine": "genere",    // "genere" (écrit pour CE projet, #257),
                                       // "gabarit" (la rédaction n'a pas abouti) ou
                                       // "esquisse" (idem, pour un rôle hors gabarit :
                                       // son libellé, sa raison et le socle, #1159) —
                                       // ils ne valent pas la même chose
      "playbook_raison": "…", "intention": "Un agent « Développeur » pour un projet …",
      "skills": [ { "nom": "mettre-en-route", "chemin": ".agents/skills/mettre-en-route/SKILL.md",
                    "etat": "a-generer",   // un skill que l'outillage n'a pas encore
                                           // écrit n'est pas une erreur, c'est un
                                           // ordre de marche
                    "raison": "il installe les dépendances avant d'écrire la première ligne",
                    "commandes": ["pip install -e ."] } ],
      // CHAQUE autorisation avec SA raison — le critère de #716. `decideur` n'a de
      // sens que sur `ask`, et l'absence y vaut `humain` : un cran non précisé
      // escalade, il ne s'auto-approuve pas.
      "autorisations": [
        { "outil": "Bash", "cran": "ask", "decideur": "auto",
          "raison": "les commandes de ce rôle sont écrites dans le projet et l'analyse les y a lues (Makefile (test:)). Le cran « auto » les laisse passer **en les traçant** … ⚠ Il ne les borne pas à celles-là : un cran porte sur un outil, pas sur ses arguments" }
      ],
      // Les MÊMES autorisations, sous la forme que la création persistera. Seul
      // chemin de cette traduction : une seconde finirait par ne plus dire la même
      // chose que ce qu'on a montré. `allow` VIDE = ouverte, et c'est voulu — la
      // fermer refuserait les canaux in-process de Maestro (poser une question,
      // consigner une décision) et rendrait l'agent muet.
      "politique": { "allow": [], "ask": { "Bash": "auto" }, "deny": [] } }
  ],
  // Ce qui n'est PAS proposé, avec sa raison : sans cette liste, « pas de rôle base
  // de données » se lirait comme un oubli de Maestro plutôt que comme un fait du
  // projet. L'orchestrateur y figure PAR DÉCISION (docs/37 §4.2). La raison dit le
  // FAIT seulement, jamais un geste (#1159) : elle sert deux surfaces qui n'offrent
  // pas les mêmes contrôles, et c'est l'écran qui nomme le sien.
  "ecartes": [
    { "nom": "orchestrateur", "role": "Orchestrateur",
      "raison": "l'orchestrateur n'est pas un membre de l'équipe : c'est Maestro, …" },
    { "nom": "donnees", "role": "Base de données",
      "raison": "l'application ne stocke rien côté serveur d'après vos réponses" }
  ],
  "instances_total": 3,
  // LES DEUX PROMESSES DU TICKET, rendues lisibles par l'appelant — pas des
  // réglages : aucun appel ne peut les changer.
  "cree": false, "validation": "requise"
}
```

```jsonc
// TeamCorrection — POST …/equipe/correction (#1159)
{
  "reponse": "J'ai ajouté un rôle Sécurité à votre équipe, chargé de l'audit des dépendances…",
  // Des rôles proposés DE PLEIN DROIT : même forme qu'un rôle de la proposition,
  // playbook écrit pour ce projet, autorisations avec leur raison.
  "ajouts": [ { "nom": "securite", "role": "Sécurité", "gabarit": "", "…": "…" } ],
  "retraits": [],                     // des noms de l'équipe MONTRÉE, et eux seuls
  "remis": [],
  "instances": {},                    // { "dev": 2 }
  "navigateur": {},                   // { "dev": false } (#1532)
  // Les playbooks RÉÉCRITS pour suivre la demande (#1521), par nom de l'équipe
  // montrée : la ligne garde sa place et sa case, seul son playbook change.
  "playbooks": { "qa": { "playbook": "…", "playbook_origine": "genere",
                         "playbook_raison": "playbook réécrit pour suivre votre demande « … » ; …" } },
  "cree": false
}
```

```jsonc
// CreatedTeam — POST …/equipe (201)
{
  "projet_id": "prj-depensio",
  "proposition_id": "equ-9f3a21bc",   // de quoi cette équipe est née
  "cree": true,                       // le pendant du `cree: false` ci-dessus
  "agents": [
    { "nom": "dev", "role": "Développeur", "instances": 2, "gabarit": "developpeur",
      "skills": ["mettre-en-route"],
      "politique": { "allow": [], "ask": { "Bash": "auto" }, "deny": [] } }
  ],
  "instances_total": 2
}
```

**Tout ou rien.** L'équipe entière est vérifiée **avant** que le premier fichier ne soit écrit — nom
déjà pris dans ce projet ou réservé (les cinq gabarits, l'orchestrateur, l'assistant), doublon dans
la liste, instances hors bornes (1 à 20), playbook vide, fiche ou politique que les dépôts
refuseraient. Un seul blocage rend un `422 equipe-refusee` qui les nomme **tous**, et rien n'a été
créé : sans transaction de système de fichiers, une demi-équipe serait pire qu'un refus. Et les
nommer tous d'un coup évite de corriger une équipe de cinq rôles un refus à la fois.

```jsonc
// 422 — { "detail": { … } }
{ "motif": "equipe-refusee",
  "message": "équipe refusée, aucun agent créé — developpeur : « developpeur » est déjà pris …",
  "refus": [ { "nom": "developpeur", "raison": "…" } ] }
```

⚠ **Une équipe vide n'est pas une équipe** : `422 equipe-vide`. *Ne pas recruter se dit en ne
validant pas l'équipe, pas en validant une équipe vide.*

**Ce qui est écrit, et où** : trois dépôts **du projet** (#1038, §2.0) — la fiche et son playbook
(`core/agents/_projets/<id>/`), la politique d'autorisations *si le rôle en porte une* (un fichier
de politique vide **serait** une politique), la capacité. La fiche d'abord : c'est elle qui fait
exister l'agent au catalogue, et une coupure après elle laisse un agent aux défauts — lisible,
modifiable, que les écrans d'agents rattrapent — là où l'ordre inverse laisserait une capacité et
une politique orphelines que rien n'affiche.

Implémentation : [`maestro/team/`](../maestro/team/) (la dérivation et la création, **pures** —
aucun module n'y ouvre un fichier en écriture), [`maestro/controltower/equipe.py`](../maestro/controltower/equipe.py)
(la seule couche qui touche un dépôt et connaisse un fournisseur de modèle),
[`maestro/controltower/routes/outillage.py`](../maestro/controltower/routes/outillage.py) (les routes),
`apps/web/components/chat/EquipeDansLeFil.tsx` (la carte qui propose, corrige et valide),
`apps/web/components/chat/LigneRole.tsx` (la ligne d'un rôle) et
`apps/web/components/chat/DemandeSurLEquipe.tsx` (la demande en mots). Gardé par
[`tests/test_equipe_proposition.py`](../tests/test_equipe_proposition.py),
[`tests/test_equipe_creation.py`](../tests/test_equipe_creation.py) (#1043),
[`tests/test_equipe_composition.py`](../tests/test_equipe_composition.py) (#1159) et
`apps/web/tests/equipe-dans-le-fil.test.tsx`.

**À l'écran, une seule surface recrute : la carte d'équipe du fil** (#1146, #1227, #1331). Elle se
pose au pied de la conversation quand on demande un travail sur un projet sans agent — ou quand un
run appelle un métier que l'équipe n'a pas —, sur `/chat` comme dans la colonne de conversation de
chaque écran. Ce qu'on y fait :

- **relire** : le récapitulatif dit combien d'agents seront créés, lesquels, et les autorisations
  décidées d'avance, sans rien ouvrir ; « Voir l'équipe » déplie chaque rôle — sa raison, l'endroit
  qui la prouve, ses instances, ses skills, ses autorisations, son playbook ;
- **voir qui reçoit le navigateur de Maestro** (#1532) : quand le projet construit une interface web,
  le récapitulatif nomme, sans rien ouvrir, les rôles qui le reçoivent, ce qu'ils en feront — ouvrir
  et parcourir une page, la capturer à une largeur donnée, émuler la réduction des animations, lire
  les erreurs de la console — et comment le retirer ; la ligne de chaque rôle le range à côté de ses
  skills. « Retire le navigateur au testeur », dit avec ses mots, le lui retire. Une équipe sans
  interface n'en dit rien. La forme a été tranchée sur pièces (variante B, d'après *Dust*, *Copilot
  Studio* et *GitHub*, commentaires « Veille de conception » et « Variante retenue » de #1532) ;
- **corriger en cochant** : décocher un rôle le retire, ses instances se règlent ;
- **corriger avec ses mots** (#1331) : « Corriger avec vos mots », dans la rangée des gestes, ouvre
  la demande sur la carte. « Ajoute quelqu'un pour la sécurité » ajoute un rôle **composé pour ce
  projet**, playbook compris, qui arrive coché et signalé « ajouté à votre demande » ; « retire le
  designer » le décoche ; « deux développeurs » change ses instances. La demande porte l'équipe
  **telle que la carte la montre** — cases, instances et rôles déjà ajoutés —, la réponse de Maestro
  se lit sous le champ, et rien n'est créé : « Créer l'équipe » reste le seul geste qui écrit, et il
  attend la fin d'une correction en vol. Une demande incomprise le dit et laisse le texte dans le
  champ ; un modèle en panne se dit au même endroit, l'équipe intacte. Ce qui a été montré et tapé
  est retenu pour la demande : changer d'écran ne perd pas une correction ;
- **valider ou remettre à plus tard** — « Continuer sans » quand un run attend.

La place de la correction a été **tranchée sur pièces** (#1331) : trois directions rendues sur la
vraie stack, jugées par le regard neuf contre *Replit Agent*, la carte « Review Plan » de *VS Code*
et *Cursor Plan Mode* ; retenue, le geste discret qui ouvre la demande sur place, parce qu'il garde
la carte courte dans la colonne de 320 px (commentaires « Veille de conception » et « Variante
retenue » du ticket). La saisie **du fil**, juste dessous, n'est pas la porte de la correction : elle
part à l'orchestrateur, qui ne sait rien de l'équipe montrée.

L'étape d'équipe de l'écran Projets (`EtapeEquipe`, #1040), qui n'était plus montée depuis #1161,
est retirée par #1331 ; sa ligne de rôle et sa demande en mots vivent désormais à côté de la carte.

### 6.20 L'outillage d'un projet — l'analyser, le choisir, l'écrire (#1020) — **livré**

Le chantier #1020 : **créer ou importer un projet commence par son outillage**. Le format est arrêté
par [docs/38](./38-decision-outillage-universel-du-projet.md) — `AGENTS.md`, un pont d'une ligne
pour chaque client utilisé qui ne le lit pas (#1295), des skills au format Agent Skills dans
`.agents/skills/`, et un **manifeste**
`.maestro/outillage/manifeste.json` — et ce que ça change au chantier des projets locaux est à
[docs/24 §2.6](./24-projets-locaux-et-poste-de-travail.md). Ici : les routes, et les trois règles
qu'elles portent.

> ⚠ **Le chemin de création change** ([docs/43 §2.2 et §2.3](./43-decision-un-projet-nait-dans-la-conversation.md),
> 2026-09-24), à la demande de la personne.
> - Un projet **naît dans la conversation** (#1294, **livré** — §2.0.2), et son outillage s'y
>   construit **pièce par pièce**, chaque pièce sur accord (#1161, **livré** — « Pièce par pièce,
>   dans le fil » ci-dessous). L'étape `EtapeOutillage` de l'écran Projets et la carte qui écrivait
>   tout en une fois au pied du fil (`ConclusionOutillage`) sont retirées.
> - Les deux ponts ne s'écrivent plus d'office : `AGENTS.md` seul, un pont pour un client utilisé
>   qui ne le lit pas nativement (#1295, **livré**). Les clients sont ceux du poste — relus à chaque
>   analyse, recommandation et génération, avec leur `--version` — et ceux que les réponses nomment
>   (sujet `clients`). Un pont écarté l'est dans `recommandation.ecartes`, avec sa raison ; la route
>   `POST …/outillage/recommandation` est devenue asynchrone pour les lire hors de la boucle.
>
> Les routes ci-dessous restent servies et gardent leurs trois règles : l'analyse, le questionnaire,
> la génération et le report sont la matière de l'écriture pièce par pièce. Aucun écran n'appelle plus
> `…/recommandation` ni `…/generation`.

**Six routes, deux voies, une seule recommandation.** Un projet **existant** est analysé, un projet
**neuf** est questionné — et les deux aboutissent à la *même* forme `recommandation`, produite par
la même fonction. Il n'y a pas deux idées de « ce qu'il faut à ce projet » à tenir d'accord.

| Route | Ce qu'elle fait | Écrit ? |
| --- | --- | --- |
| `GET  /api/projets/{id}/outillage/analyse` | Analyse la racine et rend l'outillage recommandé (#1030) | non |
| `POST /api/projets/{id}/outillage/questionnaire` | La prochaine question d'un projet neuf, vu les réponses acquises (#1031) | non |
| `POST /api/projets/{id}/outillage/recommandation` | Ce que ces réponses recommandent — **la forme de l'analyse** (#1031) | non |
| `POST /api/chat/{agent}/outillage/questionnaire` | Pose (ou reprend) le questionnaire **dans le fil** (#1031) | le fil |
| `POST /api/chat/{agent}/outillage` | Répond d'un **geste** à la question que le fil porte (#1031) — ou retient la proposition de l'outillage entier (`"retenue"`, #1533) | le fil |
| `POST /api/chat/{agent}/outillage/piece` | Écrit, passe ou reporte d'un **geste** la pièce que le fil propose (#1161) | **oui** — une pièce |
| `POST /api/projets/{id}/outillage/generation` | Écrit l'outillage dans le projet, au régime de docs/24 §2.4 (#1033) | **oui** |
| `POST /api/projets/{id}/outillage/report` | Enregistre le « plus tard » de l'étape d'outillage (#1034) | la fiche |

Les cinq premières **ne touchent à rien** : l'analyse est en lecture seule et le questionnaire ne
regarde aucun fichier. Seules `…/generation` et `…/outillage/piece` écrivent dans le dossier de
quelqu'un — la première tout d'un coup, la seconde une pièce à la fois, sur l'accord donné à la
carte qui la montrait.

#### L'analyse — `GET /api/projets/{id}/outillage/analyse`

```jsonc
// Analyse — la forme servie, `analyse` en portant la version
{
  "analyse": 1,
  "id": "ana-3c9f0011",            // la RÉFÉRENCE que le manifeste gardera
  "projet_id": "prj-7f3a", "racine": "D:/projets/depensio",
  "faite_le": "2026-09-20T09:12:00+00:00",
  "resume": "Python, TypeScript ; uv, npm ; tests : pytest ; GitHub Actions",
  // LES BORNES VOYAGENT DANS LA RÉPONSE. Une analyse arrêtée à 20 000 fichiers
  // et une analyse complète ne disent pas la même chose du projet, et rien ne
  // permettrait de les distinguer si le plafond restait dans le code. Les deux
  // derniers champs ne sont pas des réglages : ce sont les promesses, lisibles.
  "bornes": { "fichiers_max": 20000, "profondeur_max": 8,
              "octets_par_fichier_max": 262144, "ignores": [".git", "node_modules", "…"],
              "lecture_seule": true, "execution": "aucune" },
  "parcours": { "fichiers_vus": 431, "dossiers_vus": 58, "profondeur_atteinte": 6,
                "tronque": false, "troncatures": [], "ignores_rencontres": ["node_modules"] },
  // CE QUI A ÉTÉ LU, chaque constat avec le chemin qui le prouve.
  "constats": {
    "langages": [{ "nom": "Python", "fichiers": 210, "part": 0.61, "exemple": "src/api.py" }],
    "gestionnaires": [{ "nom": "uv", "chemin": "pyproject.toml",
                        "verrou": "uv.lock", "installer": "uv sync" }],
    // `origine` : `declaree` (le projet l'écrit) ou `convention` (celle de l'outil).
    // La distinction est la seule honnête — une convention peut être fausse sur
    // un projet qui fait autrement, et la recopier sans le dire ferait passer
    // une supposition pour une lecture.
    "commandes": [{ "usage": "tester", "commande": "pytest", "chemin": "pyproject.toml",
                    "extrait": "[tool.pytest]", "origine": "declaree" }],
    "ci": [{ "nom": "GitHub Actions", "chemin": ".github/workflows", "role": "intégration continue" }],
    "forge": { "nom": "GitHub", "distant": "git@github.com:…", "chemin": ".git/config" },
    "vcs": { "type": "git", "branche_base": "main", "distant": "git@github.com:…" },
    "conventions": [{ "nom": "README.md", "chemin": "README.md", "role": "…" }],
    // CONSTATÉ, jamais imposé (docs/38 §3.4) : `bin/` ou `tools/` gagnent s'ils
    // existent, et `constate: false` dit que `scripts` n'est qu'un défaut annoncé.
    "dossier_scripts": { "chemin": "scripts", "constate": true,
                         "scripts": [{ "nom": "test.sh", "chemin": "scripts/test.sh",
                                       "role": "tester" }] },
    "outillage_present": [{ "nom": "AGENTS.md", "chemin": "AGENTS.md", "role": "instructions" }]
  },
  "recommandation": {
    // `etat` : `a-generer` | `a-completer` (un bloc délimité dans un fichier que
    // le projet possède déjà) | `deja-present` — qui GARDE l'entrée dans la
    // réponse : « déjà là » est une information, et une entrée qui s'efface se
    // lirait comme un oubli.
    "entrees": [{ "type": "skill", "nom": "lancer-les-tests",
                  "chemin": ".agents/skills/lancer-les-tests/SKILL.md",
                  "etat": "a-generer", "raison": "c'est la vérification que tout agent joue…",
                  "justification": { "nom": "scripts/test.sh", "chemin": "scripts/test.sh",
                                     "role": "dossier de scripts constaté" },
                  "commandes": ["bash scripts/test.sh"] }],
    // CE QUI N'EST PAS RECOMMANDÉ, avec sa raison. Sans cette liste, « pas de
    // skill de tests » se lirait comme une défaillance de Maestro plutôt que
    // comme un fait du projet. Les commandes y sont par DÉCISION (docs/38 §3.5).
    "ecartes": [{ "type": "commande", "nom": "toutes", "raison": "aucun format de commande…" }]
  },
  // LA LECTURE DU PROJET PAR LE MODÈLE (#1158) — la provenance de ce que les
  // tables ne connaissaient pas. `etat` : `lue` | `inachevee` (tours épuisés) |
  // `indisponible` (le modèle n'a pas répondu : les constats restent ceux des
  // tables, `motif` dit pourquoi). `retenus` est ce qu'elle a AJOUTÉ aux constats,
  // `ecartes` ce que le modèle a rendu sans le fichier lu qui le prouve.
  "lecture": { "etat": "lue", "motif": "", "tours": 2,
               "lus": ["Depensio.sln", "tests/Api.Tests/Api.Tests.csproj"], "listes": ["."],
               "refus": [{ "demande": "LIRE", "chemin": ".env", "motif": "hors-perimetre" }],
               "tronque": false, "troncatures": [], "tronques": [],
               "retenus": { "langages": [], "gestionnaires": [{ "nom": "dotnet", "…": "…" }],
                            "commandes": [{ "usage": "tester", "commande": "dotnet test",
                                            "chemin": "tests/Api.Tests/Api.Tests.csproj", "…": "…" }],
                            "ci": [] },
               "ecartes": [] },
  "source_manifeste": { "type": "analyse", "projet_id": "prj-7f3a",
                        "reference": "ana-3c9f0011", "resume": "Python, TypeScript ; …" }
}
```

**Les tables ne sont que des indices** (#1158, [docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)).
Le parcours ci-dessus ne reconnaît que ce qu'il connaît — une solution .NET, un `justfile` ou un
`gleam.toml` en sortaient sans commande. Le **modèle lit** ensuite le projet
([`maestro/outillage/exploration.py`](../maestro/outillage/exploration.py)) par deux verbes,
`LISTER` et `LIRE`, que Maestro sert lui-même : dans le périmètre déclaré (préfixe par préfixe, et
sous la casse réelle du chemin), sans suivre aucun lien, sans rien exécuter, et bornés par
`lectures_max`, `octets_par_lecture_max`, `entrees_par_liste_max` et `tours_max` — qui voyagent dans
`bornes`. Chaque constat qu'il rend est **confronté** à ce qu'il a lu avant d'entrer dans `constats` :
il s'**ajoute** aux indices, n'en retire aucun, et `recommandation` est refaite sur l'ensemble. Une
lecture coupée le dit au modèle et dans `lecture.troncatures`. `parcours.extensions` compte
**toutes** les extensions vues — l'indice qui montre au modèle qu'il y a des `.csproj` avant qu'il
ouvre quoi que ce soit. La dernière lecture **réussie** est gardée tant que le projet n'a pas bougé
(même relevé, mêmes fichiers lus à la taille et à la date près) : la génération écrit ce que l'écran
a montré au lieu de redemander au modèle. Gardé par
[`tests/test_outillage_lecture.py`](../tests/test_outillage_lecture.py) et
[`tests/test_projet_outille_http.py`](../tests/test_projet_outille_http.py).

**Lecture seule, bornée, et sans jamais exécuter le projet.** Les trois promesses sont dans la
réponse plutôt que dans une docstring, et elles sont mesurées **sur les appels** par
[`tests/test_outillage_analyse.py`](../tests/test_outillage_analyse.py) — un module qui écrirait
puis effacerait passerait une comparaison avant/après. Le VCS lui-même est lu dans `.git/config`
(#221) plutôt qu'obtenu d'un `git remote`. Le **périmètre déclaré** du projet s'applique en plus des
dossiers ignorés : ni `.env` ni `**/secrets/**` ne sont ouverts (docs/24 §2.5).

**Jouée hors de la boucle d'événements** : parcourir un projet réel prend des secondes, et une route
qui bloquerait la boucle figerait les flux SSE des autres écrans. `404` projet inconnu, `422` motivé
si la fiche est illisible ou si la racine n'est plus un dossier lisible — jamais un `500`.

#### Le questionnaire d'un projet neuf — deux voies, sans état

**Sans catalogue depuis #1147** ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)). La
première question est **ouverte** — « Qu'est-ce que ce projet ? », sans options — et se répond avec
ses mots. Le modèle comprend ensuite ce qui a été dit, en tire les **constats** (sorte de projet,
langage, cadre, manifeste, gestionnaire, commande de chaque usage, forge, CI, convention — des valeurs
libres, `flutter test` ou `terraform validate`), **propose d'un bloc** tout ce qu'il sait juger pour
cette pile (#1533, ci-dessous), et ne pose à part que les questions qu'il ne sait pas juger, avec
des options écrites pour ce projet. Il n'y a plus de plafond : une compréhension sans question ni
proposition est la conclusion. Son prompt porte le registre de langue (#945), et ce qu'il rend est
lu et vérifié par `maestro/outillage/questionnaire.py` — un sujet tranché d'un clic n'est pas
redemandé (des mots, eux, peuvent ne pas avoir tranché : le modèle en juge), une recommandation hors
des options est ramenée dedans, la question ouverte passe en tête tant qu'on ne sait pas ce qu'est
le projet, et un constat hors du schéma est écarté (il ne nourrirait aucune entrée, et l'écran n'en
aurait que la clé à montrer). Une réponse avec ses mots s'écrit au fil **telle quelle**, comme une
phrase tapée dans la zone de saisie ; un clic, avec sa question. Chaque choix rendu nomme son
`sujet` pour l'écran et dit s'il est une `commande` (rendue en chasse fixe).

`POST …/projets/{id}/outillage/questionnaire` prend `{"choix": [{"cle": "nature", "valeur": "Une
application mobile Flutter…", "libre": true}]}` et rend `{"question": …, "deductions": […],
"terminee": false, "message": ""}`. La voie est **sans état** : le client dit ce qu'il a, l'API dit
ce qui en découle — c'est ce qui permet au fil (qui tient ses réponses dans ses messages) et au
parcours de création (qui les tient à l'écran) de servir du même questionnaire sans partager de
session. Seules les réponses **données** (`deduit: false`) sont lues ; sans aucune, la question
ouverte revient **sans appel au modèle**. `deductions` rend ce qui a été **compris**, chaque constat
avec sa cause (`parce_que`) — et, sur une commande, ce qu'elle fait **pour ce projet** (`pour`,
#1350), qui devient la description de son skill ([docs/38 §3.1](./38-decision-outillage-universel-du-projet.md)) ;
`message` ce que Maestro a à dire avant la question. Un fournisseur
injoignable ou une compréhension illisible est un `502` nommé, jamais une question inventée.

`POST …/outillage/recommandation` rend, à tout moment, `{"projet_id", "source", "choix",
"recommandation"}` — la recommandation ayant **exactement** la forme de celle de l'analyse
ci-dessus. Elle reçoit les réponses **et** ce qui en a été compris, et **n'appelle pas le modèle** :
ce que l'écran montre est ce que la génération écrira. Une réponse tapée n'est jamais un constat par
elle-même ; la compréhension fait foi, les réponses cliquées complètent les sujets qu'elle tairait.

Dans le fil : `POST /api/chat/{agent}/outillage/questionnaire` pose la première question (ou
**reprend** là où l'on en est — idempotente, le fil étant la seule mémoire du canal ; ce qui a déjà
été dit dans la conversation est repris), et `POST /api/chat/{agent}/outillage` répond d'un geste :
`{"valeur": "github"}` pour une option, `{"valeur": "…", "libre": true}` pour une réponse avec ses
mots. La question visée n'est pas dans le corps — c'est celle qui attend —, si bien qu'un geste
tardif ou un double clic tombe sur `409` au lieu de répondre à une question déjà tranchée. `422` sur
une valeur hors des options posées, sur une réponse libre vide, ou sur une option donnée à une
question qui n'en a pas. **Une phrase tapée dans la zone de saisie** (`POST …/messages`,
`POST …/flux`) pendant qu'une question attend **est** la réponse à cette question : le message porte
un `choix` libre sur son sujet, et la suite vient du questionnaire, pas du juge. Chaque message qui
pose une question — et la conclusion — porte `comprehension` : ce que Maestro a compris à ce tour.

**Une proposition d'un bloc, plutôt qu'une question par sujet** (#1533). Sur p5, le fil posait
neuf questions une à une — langage, gestionnaire, cadre, tests, vérification, formatage, forge, CI,
convention — pour un outillage Next.js que le modèle savait juger d'un bloc : 6 min 13 s, 0,538 $ et
neuf gestes ([docs/50 § 2](./50-ecart-face-a-un-agent-seul.md)). Il **propose** désormais tout ce
que rien de ce qui a été dit ne tranche mais qu'il sait juger, chaque élément avec sa raison — un
ensemble cohérent pour la pile —, et ne demande à part que ce qu'il ne sait pas juger, en disant
pourquoi (la forge, le plus souvent). Un sujet est un constat, une question ou une proposition,
jamais deux ; la question séparée passe **avant** la proposition, parce que sa réponse peut changer
ce qui va ensemble. La proposition est une question de plus pour le fil — même message, même
attente, même phrase tapée qui y répond —, de clé `outillage`, sans options, qui porte
`proposition` : une liste d'éléments `{cle, valeur, libelle, raison, sujet, commande, outils?,
absents?, pour?}`. Deux gestes y répondent :

- **la retenir** : `POST /api/chat/{agent}/outillage` avec `{"valeur": "retenue"}` — la seule valeur
  admise sans mots (`422` sinon). Le geste vaut chacun des éléments **cliqué** (`choix_du_fil`) : ils
  deviennent des réponses, constats tels quels, et le tour suivant conclut **sans rappeler le
  modèle** — la première pièce vient, rédigée de ce qui a été proposé ;
- **la corriger avec ses mots** — « pnpm, pas npm », « pas de CI pour l'instant » —, dans la zone de
  saisie ou par `{"valeur": "…", "libre": true}` : le modèle relit la proposition qu'il corrige, fait
  de la phrase des constats, ajuste le reste, et ce qu'il repropose est **revérifié** au poste comme
  toute proposition (un élément qui repose sur un outil absent le dit, et le modèle est ressaisi).

Rien ne s'écrit pour autant : chaque pièce se montre ensuite avec son diff, sur accord (#1161). La
carte est `PropositionDOutillage` (variante A de #1533, retenue sur pièces) : ce qui a été compris en
tête, puis une ligne par élément — le sujet, le nom, la commande en chasse fixe quand le nom ne la
dit pas, la raison dessous —, une ligne qui invite à corriger avec ses mots, et **un seul** geste,
« Retenir cet outillage ».

> ⚠ **Renversé par #1161** : la voie du fil n'écrit plus tout en une fois. La fin du questionnaire
> est la **première pièce**, et `ConclusionOutillage` est retirée — voir « Pièce par pièce, dans le
> fil » ci-dessous. Le paragraphe suivant reste pour l'histoire du partage entre les routes.

**Et la voie du fil écrit** (#1104). Elle conduisait le questionnaire, le concluait sur « rien n'est
écrit tant que vous ne l'avez pas validé »… et rien ne validait : le pied du fil redevenait vide dès
que le dernier message ne portait plus de question. Aucune route n'a été ajoutée pour y remédier, et
c'est le signe que le partage était bon — la conclusion se valide par **la génération ci-dessous**,
avec le corps de l'étape de création (`{retenus, choix}`), parce que cette route ne sait pas de
quelle surface viennent les réponses. Ce qui a changé tient en deux choses : une carte au pied de la
conversation (`ConclusionOutillage`, montée
comme les trois autres gestes par `GestesDuFil`, donc aussi dans la colonne de conversation), et une
phrase de conclusion qui dit **où** se donne la validation qu'elle promet. Les réponses se relisent
là où elles vivent — le champ `choix` des messages, et depuis #1147 la `comprehension` de la
conclusion, qui part avec elles —, et le **projet visé est
celui de la fenêtre** : le fil est transverse (#281), ses messages n'en portent aucun, d'où une carte
qui le nomme avant d'écrire. Joué de bout en bout par
[`tests/test_outillage_voie_du_fil.py`](../tests/test_outillage_voie_du_fil.py).

#### Pièce par pièce, dans le fil (#1161) — **livré**

Décidé par [docs/43 §2.2](./43-decision-un-projet-nait-dans-la-conversation.md) : l'outillage n'est
plus une étape de formulaire, ni une carte qui écrit tout d'un coup. Il se construit **dans la
conversation**, une **pièce** à la fois — `AGENTS.md`, un pont, un skill —, chacune montrée,
justifiée et déjà vérifiée, puis écrite sur accord.

**D'où viennent les pièces.** Le même conducteur que le questionnaire
(`ConducteurOutillage`, `maestro/controltower/outillage.py`), avec un second collaborateur,
`ServicePieces` (`maestro/controltower/pieces.py`). Un dossier **importé**, qui a déjà ses fichiers,
se **lit** (#1158) et sa première pièce vient tout de suite ; un dossier **neuf** se décrit d'abord,
et la fin du questionnaire est la première pièce, rédigée de ce qui a été compris. Le fil enchaîne
ainsi dès la naissance d'un projet (§2.0.2), et « Outiller dans la conversation » sur la carte d'un
projet reporté (§2.7.1) passe le projet par `POST …/outillage/questionnaire?projet=<id>`. Le projet
voyage ensuite sur chaque message du tour (`projet_outille`) : c'est lui que le tour suivant outille,
même quand le fil ne l'a jamais vu naître.

**Ce qu'une pièce porte** (`PieceProposee`, le champ `piece` du message) : son chemin, sa nature,
sa raison, le texte **avant** et **après**, ce que le geste fera (`sort` : `cree`, `reecrit`, `bloc`),
les verdicts de ses commandes (#1160), son rang dans l'outillage, le régime d'écriture du projet, et
son **empreinte** — celle du contenu montré. Une pièce que l'écriture ne toucherait pas (à jour, pas
à Maestro, fichier modifié à la main) ne se propose pas : les quatre cas de docs/38 §4.2 décident, par
`prevoir`, avant qu'on la montre. Une commande dont le verdict est déjà connu — au manifeste ou plus
haut dans le fil — n'est pas rejouée.

**Le geste** — `POST /api/chat/{agent}/outillage/piece`, corps
`{"decision": "ecrire" | "passer" | "plus-tard", "piece": "<empreinte>", "conversation": "…"}` :

- **écrire** écrit la pièce **telle que la carte la montrait** (`poser_piece`) : un fichier, et le
  manifeste **fusionné** — les pièces déjà écrites y restent, là où `…/generation` retire ce qu'on ne
  lui repasse pas. Un fichier qui a bougé depuis la carte n'est pas écrit : la pièce revient, diff à
  jour. Sur un projet **versionné**, l'écriture passe par une branche et `appliquer_sous_validation`,
  et **l'accord donné à la carte est la validation** — borné aux chemins du diff montré (la pièce et
  le manifeste) : un diff qui en toucherait un autre est refusé (`AccordDeLaCarte`) ;
- **passer** n'écrit rien, et la pièce ne revient pas **telle quelle** ;
- **plus tard** n'écrit rien, enregistre le report (`…/outillage/report`) et arrête le fil ; la carte
  du projet le rappellera.

La réponse porte ce qui s'est passé (`piece_ecrite`, rendu sous la bulle : « écrit », « déjà à
jour », « passé : rien n'a été écrit », ou la raison d'une non-écriture) et la pièce suivante — ou
la fin de l'outillage, dite. La pièce visée n'est pas nommée par un index : c'est celle qui attend,
et l'empreinte doit être celle qu'on a vue. `409` quand rien n'attend ou que la pièce a changé (un
double clic), `422` sur une décision inconnue ou sur l'écriture d'une version **en échec** (ci-dessous),
`502` si la suite n'a pas pu être produite — le geste, lui, reste acquis au fil. Un « oui » tapé
pendant qu'une pièce attend vaut le clic, par le juge (verdict `accord`).

**Corriger avec ses mots.** « Nos tests tournent avec `dotnet test` », tapé dans le fil : le juge
rend le verdict `outillage` et **redit** la demande, en direct, sans rien y deviner ni demander de
précision : il parle avant la correction, et c'est elle seule qui dit ce qu'elle a compris ou non
(vu sur la vraie stack : un juge qui « avait compris » au-dessus d'une correction qui n'avait pas
compris faisait deux paragraphes contradictoires, chacun avec sa question). Le modèle de correction
(`CorrectionModele`, prompt au registre #945) traduit la phrase en sujets et valeurs
(`maestro/outillage/correction.py` — une commande par usage, le gestionnaire, la forge, la CI) ; le
code l'applique aux constats, la commande corrigée prend l'origine **`dite`** et la phrase de la
personne pour justification (« dite par la personne (« … ») », écrite telle quelle dans `AGENTS.md`
et le skill), et la pièce touchée revient, **revérifiée par l'exécution** — une commande corrigée n'a
jamais de verdict connu. La correction voyage sur le message (`corrections`, rendue sous la bulle :
« Correction prise — … ») et reste acquise aux tours suivants. **Rien n'est écrit** avant l'accord.
Sur un projet **décrit**, elle gagne tout ce qui dérive de la réponse corrigée (#1443) : le message
porte aussi ce que le questionnaire a compris, la réponse remplacée et les descriptions que la phrase
rend fausses réécrites — le modèle de correction lit ce que chaque commande fait pour le projet, et
dit lesquelles —, si bien que les pièces écrites ensuite, le manifeste (`source.choix`) et l'équipe
proposée ne relisent plus l'ancienne réponse. Vu sur la vraie stack : `python generer_index.py`
corrigée en `python index_par_region.py fiches` sur `AGENTS.md`, le skill de style écrit après disait
encore « Vérifier le code de generer_index.py », et l'équipe en tirait sa raison.
Trois issues ne corrigent rien, et le disent : une phrase **incomprise** (« Rien n'a été écrit : »
suivi de ce que le modèle de correction n'a pas compris), la pièce qui attendait restant proposée ; une correction
**sans effet** sur ce qui s'écrit ; et une commande corrigée qui **échoue** à l'exécution — la
pièce est montrée avec son échec, « Écrire ce fichier » n'est pas offert, et la route refuse
l'écriture (`422`) : on redit la bonne commande, ou on passe la pièce.

**Une correction change la pièce reproposée, ou le fil dit pourquoi** (#1542). Vu sur #1522, sur un
clone du dépôt de Maestro : « retire `bash scripts/setup.sh` de ce skill » et « nomme `CLAUDE.md` en
tête des conventions » revenaient sur une pièce identique, sous « Correction prise ». Désormais le
modèle de correction voit tout ce qu'un skill prescrit — les scripts du projet qu'il appelle, puis la
commande —, une commande dite remplace aussi ces scripts, et le sujet `instructions` nomme un
fichier d'instructions du projet (vérifié sur le disque : un fichier absent ou hors du périmètre se
dit, et rien n'est pris). Les pièces que la correction touche reviennent d'abord — celle que la
personne corrigeait en tête —, et une correction sans effet, ou la même pièce qui revient, le dit
derrière les mots du juge (« … ne change pas : … Rien n'a été écrit. ») **sans** porter de
correction : « Correction prise » ne s'affiche jamais au-dessus d'une pièce identique.

**Une correction reste acquise d'une conversation à l'autre** (#1334). Ce que la personne a dit
est une propriété de **son projet**, pas du fil où elle l'a dit : dès qu'une pièce s'écrit, le
manifeste de l'outillage garde les corrections dont elle a été rédigée — sujet, valeur, phrase,
date (docs/38 §4.1 dit où et comment ; la pièce les porte d'ici là, `corrections_prises`). Quand
l'outillage du même projet se rouvre dans une autre conversation — « Outiller dans la
conversation » plus tard, une reprise —, elles se rejouent par `corriger` avant celles du fil, et
**la plus récente l'emporte** entre les deux : une conversation plus ancienne qu'on reprend ne
défait pas ce qu'une plus récente a écrit. Vu à la relecture de clôture de #1161 : l'outillage
rouvert se redérivait de l'analyse, et la carte proposait de remplacer `node --test`, dite, par
`npm run test`, que le projet déclare. Désormais `AGENTS.md`, déjà à jour, ne revient pas ; la pièce
qu'une correction reprise touche la porte **comme une autre** — « Corrigée d'après votre demande :
« … » » sur la carte, avec la phrase d'origine, sa commande sous la légende avec le verdict que le
manifeste garde —, et une phrase de plus la corrige encore : le modèle de correction reçoit les
corrections reprises parmi celles « déjà prises », et la nouvelle, écrite, remplace l'ancienne au
manifeste.

**La carte** (`components/chat/PieceDOutillage.tsx`, variante A retenue par le regard neuf — veille
et « Variante retenue » de #1161, d'après la suggestion de revue de GitHub, le mode agent de VS Code
et l'onboarding de Renovate) : une carte du
pied du fil, montée par `GestesDuFil` à côté des autres gestes, donc aussi dans la colonne de 320 px.
En tête `chemin · ce que le geste fera · +N −M` ; dessous le pourquoi en une ligne, ou la phrase de
la personne après une correction ; le **diff ouvert**, borné à 12 lignes (un fichier neuf se lit
comme un texte, sans aplat ; une modification est condensée autour de ce qui change — lignes
partagées avec l'éditeur de playbook, `components/LignesDiff.tsx` ; un fichier neuf **corrigé**
s'ouvre sur le passage qui porte la commande dite, le reste replié, et la borne de hauteur ne coupe
jamais cette ligne — `apercuDeLaPiece`, vu par la relecture : ses douze premières lignes ne
montraient pas ce que la correction écrivait ; une boîte coupée par sa borne de hauteur finit sur un
« ⋯ », à la façon de ses replis) ; le verdict des commandes,
déplié quand une correction les a rejouées ou que l'une échoue ; et trois gestes nommés à leur
portée : « Écrire ce fichier », « Pas cette pièce », « Remettre l'outillage à plus tard ». Écartées :
le diff derrière un clic (B), et deux grammaires sans compte de lignes (C).

Gardé par [`tests/test_outillage_pieces.py`](../tests/test_outillage_pieces.py) (prévision,
écriture d'une pièce et fusion du manifeste, correction comprise, incomprise, en échec, accord de la
carte sur un projet versionné, canal de bout en bout, routes, correction reprise dans une seconde
conversation et corrigée encore), et côté écran par
`apps/web/tests/piece-outillage.test.tsx`, `gestes-en-colonne.test.tsx` (la carte agit depuis la
colonne, parité avec `/chat`, trace sous la bulle) et `projets.test.tsx` (« Outiller dans la
conversation »).

#### La génération — `POST /api/projets/{id}/outillage/generation`

Corps **facultatif** : `{"retenus": ["AGENTS.md", "…"], "choix": [{"cle": "…", "valeur": "…"}]}`.
`retenus` porte les chemins que l'étape d'outillage a gardés cochés (#1034). Absent — un appel qui ne
vient pas d'un écran —, tout ce qui est recommandé est écrit. `choix` porte les réponses au
questionnaire d'un projet **neuf** (#1100), dans la forme de `…/outillage/recommandation`.
L'outillage se dérive alors **d'elles**, par la même fonction que la recommandation, et non de
l'analyse d'une racine encore vide. Ce que l'écran a montré est donc ce qui s'écrit. Vide, il se
dérive de l'analyse, comme pour la proposition d'équipe. Les réponses voyagent, jamais les entrées ni
leur contenu : une réponse est une donnée d'entrée de la dérivation, au même titre que la racine.

```jsonc
{
  "projet_id": "prj-7f3a",
  // D'OÙ SORT L'OUTILLAGE, recopié dans le manifeste : `analyse` (et `analyse` porte son id)
  // ou `choix` (les réponses en `reference`, et `analyse` vide — il n'y en a pas eu).
  "analyse": "ana-3c9f0011",
  "source": { "type": "analyse", "projet_id": "prj-7f3a", "reference": "ana-3c9f0011", "resume": "…" },
  // LE RÉGIME D'ÉCRITURE EST CELUI DU PROJET (docs/24 §2.4) : `en-place` sur un
  // projet non versionné — c'est fait à la réponse —, `branche` sinon, et la
  // requête ATTEND alors l'accord humain, sans time-out (contrat du validateur).
  "regime": "en-place", "branche": "", "tache_id": "outillage-7c1e",
  "rapport": {
    "cible": "D:/projets/depensio", "manifeste": ".maestro/outillage/manifeste.json",
    "genere_par": "maestro 0.0.0", "genere_le": "2026-09-20T09:12:00+00:00", "refus": "",
    "ecritures": [{ "chemin": "AGENTS.md", "role": "instructions", "portee": "fichier",
                    "etat": "ecrit", "refuse_vers": "" }],
    "ecrits": ["AGENTS.md", "CLAUDE.md", ".agents/skills/lancer-les-tests/SKILL.md"],
    // CE QUI N'A PAS ÉTÉ ÉCRASÉ, et où la version neuve attend.
    "refuses": [], "ignores": [], "retires": [],
    // CE QUE VALENT LES COMMANDES ÉCRITES (#1160) : chacune jouée avant, dans une copie,
    // dans l'ordre où elle l'a été. `verifiee`, `echouee` (code + fin de sortie), `a-verifier`
    // (pas jouée, ou sans verdict : `raison` dit pourquoi). Les mêmes que le manifeste garde.
    "verifications": [
      { "usage": "tester", "commande": "pytest", "etat": "echouee",
        "raison": "elle a rendu la main en erreur (code 1)", "code": 1,
        "sortie": "…2 failed, 10 passed", "duree_s": 9.8 }
    ]
  },
  // UN CHEMIN RETENU QUI NE DÉSIGNE AUCUNE ENTRÉE (#1100) : rendu, jamais perdu en silence.
  "retenus_inconnus": [],
  "application": null      // le verdict de la validation humaine, sur un projet versionné
}
```

⚠ **`retenus_inconnus` n'est pas un refus** : c'est une entrée que l'écran a lue et que la génération
ne reconnaît plus. Le projet a pu changer entre les deux lectures. Jusqu'à #1100, ces chemins étaient
ignorés sans bruit, et les quatre skills d'un projet neuf disparaissaient ainsi d'une génération qui
rendait `retires: []`.

**Rien n'est jamais écrasé en silence**, et les quatre cas de docs/38 §4.2 sont le contrat de cette
route : un fichier que le projet portait et que Maestro n'a pas écrit n'est **pas touché**
(`ignores`) ; un fichier qu'il avait écrit et que quelqu'un a modifié depuis n'est **pas réécrit** —
la version neuve va dans `.maestro/outillage/refuses/` et le rapport la nomme (`refuses`) ; ce qui
n'est plus recommandé **quitte le manifeste sans quitter le disque** (`retires`). Régénérer ne
duplique rien : ce que le manifeste déclare déjà à jour n'est pas réécrit.

Un refus d'écriture est **une ligne du rapport, jamais une exception** : il ne doit pas exister
d'état où une partie de l'outillage est posée et où personne ne sait laquelle. `404`/`422` comme
l'analyse, plus le worktree qui ne se monte pas et la fusion refusée (racine occupée, conflit).

**Chaque commande écrite est jouée avant** (#1160, docs/38 §4.1). La route joue, dans une **copie**
de l'arbre qu'elle outille (le périmètre du projet, sans `.maestro/`), les commandes que `AGENTS.md`
et les skills vont écrire — l'installation d'abord —, puis écrit chacune avec son verdict. Elle dure
donc le temps d'une installation et d'une suite de tests : jusqu'à 5 min par commande et 15 min en
tout, un démarrage étant observé 15 s (`Delais`). Ne sont **pas** jouées, et reviennent
`a-verifier` avec leur raison : un projet encore vide, une commande dont le fichier n'existe pas
encore, une commande que la portée « projet » renvoie à une personne (`sudo`, `pip install`, un
chemin hors du projet — `maestro.portee`), et tout, sur un poste sans bash. Le code de retour fait
foi, jamais le texte de la sortie.

**Ce que le poste répond se joue même quand le projet ne peut rien jouer** (#1343). Une commande
que le projet ne peut pas encore jouer appelle des programmes, et leur présence ne dépend pas de
lui : chacun est demandé au bash des agents (`type`), dans la copie. Un programme introuvable rend
la commande **échouée**, avec ce que la sonde a répondu — `AGENTS.md` la nomme, jamais comme la
marche à suivre ; un programme présent la laisse à vérifier. Le questionnaire d'un projet neuf
demande la même chose au poste : chaque option dit les outils qu'elle demande (`outils`), une
option qui en manque le dit et **ne reste pas recommandée** s'il en est une qui s'en passe, et ce
que le poste a répondu est dit au modèle, qui s'y reprend.

**Et ce qui ne pouvait pas se jouer se joue dès que le projet le permet** (#1343). À la fin d'un
run, si l'outillage que ce fil a écrit garde une commande qui n'a pas passé et que le projet a
maintenant ses fichiers, les commandes sont **rejouées** sur le projet construit ; la première
pièce dont le texte change est proposée **sur le message du récit de fin** — le dernier du fil,
donc celui qui attend un geste —, puis les suivantes, chacune sur accord. Le récit et la revue se
font en même temps ; l'un sans l'autre part seul.

**Et une commande qui y échoue fait lire le projet construit** (#1381). Relevé par S9 : la commande
écrite à la naissance du carnet (`python assembler.py`) échouait, l'équipe ayant livré le script sous
`assembler_carnet.py`, et `AGENTS.md` ne gardait que l'échec. Quand une commande que personne n'a dite
échoue à la revue, Maestro relit le projet par les deux verbes de #1158 — l'échec et sa sortie dits au
modèle comme une **donnée**, jamais reconnus à leur texte (#1315) — et chaque commande de même usage
qu'il en tire, confrontée au fichier **lu**, est **jouée** dans la copie : la première qui passe prend
la place de celle qui a échoué, et la pièce est proposée avec elle. Un fichier que Maestro a écrit
lui-même ne la justifie pas — c'est son outillage qui prescrivait l'échec —, et ce que le modèle dit
qu'elle fait pour le projet devient la description du skill qui la porte. Aucune ne passe : rien n'est
proposé, et l'échec se dit avec sa sortie, comme avant. La carte la montre comme une commande corrigée
— son verdict juste sous la légende « Commandes, rejouées sur le projet construit » —, mais sa phrase
dit **d'où Maestro la tient** (« Proposée par Maestro, lue dans `assembler_carnet.py` … »), jamais
« d'après votre demande » ; `AGENTS.md` l'écrit « proposée par Maestro après un run, lue dans … ».
Écrite, elle est retenue au manifeste comme une correction (`origine: "proposee"`, docs/38 §4.1) et ne
se repropose plus ; « Pas cette pièce » n'écrit rien. La lecture coûte un appel au modèle par tour :
elle ne se joue que sur un échec, jamais sur un outillage tout vérifié.

L'écran rend ce verdict **commande par commande**, dans la forme retenue sur pièces
(`VerificationsOutillage`, variante A de #1160) : sur la page, la phrase de compte puis une ligne
par commande dans l'ordre joué, un badge à glyphe et mot devant, l'échec déployé sur place (son
code puis les 12 dernières lignes de sa sortie), la raison sous ce qui n'a pas été joué ; au pied
de la conversation, le compte en badges chiffrés et la même liste dépliée à la demande (#1104).

#### Le report — `POST /api/projets/{id}/outillage/report`

**Sans corps**, comme `versionner`, et pour la même raison : il n'y a rien à déclarer, seulement un
verbe à appeler. Idempotente — la première date gagne. La fiche rendue porte
`outillage: {"reporte_le": "…", "genere": false, "a_faire": true}`.

⚠ **`genere` se lit sur le disque, jamais dans la fiche** : le manifeste peut naître sans passer par
l'écran (une génération relancée), être retiré à la main, ou venir d'un clone. Un booléen « outillé »
stocké divergerait du dossier au premier de ces trois cas, et c'est le dossier qui a raison. `a_faire`
est le croisement des deux — *reporté **et** pas encore généré* —, ce qui fait que générer suffit à
faire taire le rappel sans qu'aucun code de génération connaisse ce champ.

#### La frontière, qui n'est pas une route

Ce que les agents reçoivent de cet outillage leur est **transmis explicitement** (#1032) : dérivé du
manifeste, borné à ce qu'il déclare, posé dans le message de la tâche. Rien du projet n'entre de
lui-même dans le runtime — `setting_sources=[]` et `skills=[]` en plus du `strict_mcp_config` qui
fermait déjà les serveurs MCP —, et un `allowed-tools:` écrit dans un `SKILL.md` du projet est
**inerte**, signalé comme ignoré plutôt que silencieusement sauté. C'est docs/38 §5, et c'est ce qui
sépare « Maestro injecte » de « le projet s'impose » : sans cette règle, les deux donneraient le même
contexte au même agent.

Implémentation : [`maestro/outillage/`](../maestro/outillage/) (le domaine),
[`maestro/controltower/outillage.py`](../maestro/controltower/outillage.py) (le service et le
conducteur du fil), [`maestro/controltower/pieces.py`](../maestro/controltower/pieces.py) (les
pièces et leur correction, #1161), [`maestro/controltower/routes/outillage.py`](../maestro/controltower/routes/outillage.py)
et [`maestro/controltower/routes/chat.py`](../maestro/controltower/routes/chat.py) (les routes, du projet et du fil),
`apps/web/components/chat/QuestionDOutillage.tsx`,
`apps/web/components/chat/PropositionDOutillage.tsx` (#1533) et
`apps/web/components/chat/PieceDOutillage.tsx` (les écrans). Gardé par [`tests/test_outillage_analyse.py`](../tests/test_outillage_analyse.py),
[`test_outillage_questionnaire.py`](../tests/test_outillage_questionnaire.py),
[`test_outillage_proposition.py`](../tests/test_outillage_proposition.py),
[`test_outillage_generation.py`](../tests/test_outillage_generation.py),
[`test_outillage_contexte.py`](../tests/test_outillage_contexte.py) et
[`test_outillage_skills_ref.py`](../tests/test_outillage_skills_ref.py) — cette dernière validant
les skills **écrits sur le disque** contre la spécification Agent Skills, par un validateur
indépendant du code qui les rédige.

### 6.21 L'accès à l'API — jeton local et origines autorisées (#638) — **livré**

Ce n'est pas une route de plus : c'est ce qui vient **avant** toutes celles de ce chapitre, flux
temps réel compris. L'API écoute sur la boucle locale et, jusqu'à ce lot, n'avait aucune
authentification et servait `allow_origins=["*"]` : n'importe quelle page ouverte dans le navigateur
de l'utilisateur pouvait lancer un run sur son disque, depuis que Maestro travaille dans un vrai
dossier (#221, [docs/24 §6](./24-projets-locaux-et-poste-de-travail.md) point 3). Le modèle de
menace en tire les conséquences en
[docs/19 §2.5](./19-securite-modele-de-menace.md).

**Le contrat, en trois lignes.**

| requête | ce qu'elle porte | sinon |
|---|---|---|
| REST (`/api/…`) | `Authorization: Bearer <jeton>` | `401`, `WWW-Authenticate: Bearer`, `detail` motivé |
| WebSocket (`/ws/evenements`) | `?jeton=<jeton>` — un navigateur ne pose **aucun en-tête** sur une poignée de main | poignée de main refusée, fermeture `1008` |
| préflight `OPTIONS` | rien | tranché par CORS, **jamais** `401` : un navigateur ne porte pas d'`Authorization` sur un préflight |

Le paramètre d'URL est **réservé au WebSocket** : une route REST qui l'admettrait ferait voyager le
secret dans les journaux d'accès et les historiques de navigation. Sur le WebSocket lui-même, le
serveur consigne l'URL de chaque poignée de main : `maestro-api` masque donc le paramètre dans son
journal (#1292, `jeton=***`, chemin et code gardés), et `start.sh` nomme les journaux écrits avant
qui portent encore le jeton, sans les réécrire. Le refus se juge avant toute
route, en middleware ASGI, et **sans exemption** — `/api/sante` comprise : une sonde de vitalité
exemptée serait le premier précédent, et un `401` dit déjà « quelque chose sert ce port », qui est
ce qu'une sonde cherche à savoir.

**Deux gardes, deux menaces.** Le **jeton** ferme l'API à tout appelant qui ne l'a pas — une autre
page du navigateur comme un autre programme du poste ; c'est la garde qui compte. Les **origines**
ferment le navigateur : hors liste, aucune en-tête CORS ne part, donc la page tierce ne peut pas
lire la réponse. Seules, elles n'arrêtent personne (un client non navigateur écrit l'`Origin` qu'il
veut) — d'où les deux ensemble, et d'où la vérification d'origine **sur le WebSocket**, que CORS ne
couvre pas.

**Personne ne manipule le jeton.** Il est engendré au premier démarrage de `maestro-api` et persisté
hors du dépôt (`~/.maestro/jeton-api`, mode `0600`) ; `scripts/controltower/start.sh` le lit et le
passe au front par son environnement, qui l'envoie sur chaque appel
([`apps/web/lib/jetonApi.ts`](../apps/web/lib/jetonApi.ts) le résout,
[`apps/web/lib/api.ts`](../apps/web/lib/api.ts) le pose). Les outils du poste qui frappent la vraie
API — les exercices, le banc comparatif, les captures de présentation, la relecture visuelle — lisent le **même**
fichier : ils s'accordent sans se parler, comme deux programmes du même utilisateur.

**Les réglages, et pourquoi l'ouvert se nomme.** `MAESTRO_API_AUTH` vaut `jeton` (le défaut, l'API
sert durcie) ou `ouvert` ; `MAESTRO_API_ORIGINES` est la liste des origines, dont le défaut local est
l'origine du front (`MAESTRO_PORT_UI` — une copie de travail sert la sienne sur ses propres ports).
Le régime `ouvert` reste disponible pour un usage de développement qui en a besoin, mais **il se
nomme** : une API grande ouverte ne doit jamais être ce qu'on obtient en se taisant, et l'API
**annonce son régime au démarrage**. Une valeur inconnue est une erreur franche, jamais un repli
silencieux — même parti pris que `MAESTRO_HOTE_RUN` (#446). Le **mode serveur** passe par ces mêmes
clés : aucune branche de code séparée (**ENF-12**).

Implémentation : [`maestro/controltower/acces.py`](../maestro/controltower/acces.py) (la politique et
le portier), [`maestro/controltower/app.py`](../maestro/controltower/app.py) (le montage, CORS
au-dessus du portier), [`maestro/controltower/cli.py`](../maestro/controltower/cli.py) (l'annonce au
démarrage, et `maestro-api --jeton` par où le lanceur obtient le jeton).
Gardé par [`tests/test_acces_api.py`](../tests/test_acces_api.py) — le refus `401` et le filtrage
d'origine, livrés avec ce lot plutôt que différés (#645) — et, côté front, par
[`apps/web/tests/jeton-api.test.ts`](../apps/web/tests/jeton-api.test.ts).

### 6.22 La vérification d'une tâche — son verdict et sa preuve (#1177) — **livré**

Une tâche n'est « Terminée » qu'une fois ses critères de réussite **vérifiés en l'exécutant**
([docs/45](./45-decision-une-tache-verifiee-en-l-executant.md)). Chaque livraison vérifiée laisse une
étape `<tâche>:verification` au journal du run ; le pont la range en **activité d'agent** (la tâche ne
change pas de colonne pendant qu'on la vérifie), et la projection garde la **dernière** sur la tâche.

`GET /api/taches` porte donc, sur chaque tâche, un champ `verification` — `null` tant qu'aucune n'a eu
lieu (tâche en cours, run sans vérificateur) :

```jsonc
"verification": {
  "statut": "verification_non_tenue",   // _tenue · _non_tenue · _impossible
  "resume": "1/2 critère(s) tenu(s)",   // la ligne que le fil prononce
  "empechement": "",                    // non vide : rien n'a pu être vérifié, et pourquoi
  "livraison": 2,                       // la livraison vérifiée — 2 : une correction
  "renvoi": "revue",                    // présent quand c'est une QA qui a renvoyé le livrable
  "constats": [
    { "critere": "les tests passent", "etat": "non_tenu",  // tenu · non_tenu · non_joue
      "commande": "pytest -q", "code": 1,                  // "" et null pour une lecture
      "preuve": "FAILED tests/test_app.py::test_route - assert 500 == 200" }
  ]
}
```

- **Trois issues, jamais deux.** `impossible` n'est pas un vert : rien de faux n'a été constaté, mais
  tout n'a pas pu l'être (un contrôle non joué, un vérificateur illisible). Le front lit un état ou un
  statut inconnus comme **non joué** et déduit l'issue des constats — ce qu'on ne sait pas lire ne vaut
  jamais un accord (`apps/web/lib/detailTache.ts`, `verificationDe`).
- **La preuve est la fin de la sortie**, bornée (`maestro.engine.verification.PREUVE_MAX`) : là où une
  commande dit pourquoi elle a échoué. Elle est expurgée des secrets comme toute sortie consignée.
- **Le fil** la dit comme la fusion dans le projet : libellé (« Vérifiée », « Vérification non
  tenue », « Vérification impossible ») puis la phrase du moteur — le compte, ou le renvoi de la QA.
- **Une tâche renvoyée par la QA repart dans le même run** : sa carte repasse « En cours », puis se
  solde à nouveau, et son **coût cumule** ses exécutions (`EtatTache.usage_anterieure`) — la carte dit
  ce que la tâche a coûté en tout, comme le grand livre du run.

Implémentation : [`maestro/engine/verification.py`](../maestro/engine/verification.py) (le
vérificateur et la boucle), [`maestro/controltower/bridge.py`](../maestro/controltower/bridge.py) et
[`maestro/controltower/state.py`](../maestro/controltower/state.py) (le transport et la dernière
vérification sur la tâche). Gardé par
[`tests/test_verification_taches.py`](../tests/test_verification_taches.py) et, côté front, par
[`apps/web/tests/verification-tache.test.tsx`](../apps/web/tests/verification-tache.test.tsx).

### 6.23 Le bilan d'un run, sur pièces (#1284, #1285) — **livré**

À la fin de **tout** run — terminé, en échec ou annulé, qu'un fil l'ait demandé ou non —, Maestro en
rend un **bilan fondé sur les pièces de son journal**. Il est né du run `3fe501fc0878` (projet `p3`,
2026-09-24) : sa maquette est tombée trois fois à l'identique, le moteur a relancé en présumant un
aléa, et le récit de fin a recopié « échec transitoire » puis conseillé de relancer.

- `GET /api/executions/{run_id}/bilan` → `{"run_id": "…", "bilan": BilanRun | null, "etat": "…",
  "raison": "…", "taches": {"<id>": "<titre>"}, "cout_bilan": 0.13 | null}`. `bilan` est `null`
  tant qu'il n'y en a pas ; `etat` (#1285) dit pourquoi : `attendu` (run en vol), `en_redaction`
  (l'appel au modèle est parti — dès que le statut terminal est projeté, sans un tour d'attente),
  `rendu`, ou `absent`, avec sa `raison` — `modele_muet` ou `reponse_illisible`, qui survivent à un
  redémarrage parce que chaque appel sans bilan laisse sa ligne au journal ; vide quand aucune
  rédaction n'a été tentée (un run soldé avant ce lot). `taches` nomme chaque tâche du run par le
  titre que **son** plan lui a donné ; `cout_bilan` est ce que l'appel du bilan a coûté, compté au
  run après sa fin (la tête du run l'inclut, le coût que cite le bilan est celui « jusqu'à sa
  fin »). `404` si aucune trace reçue pour ce `run_id`. Le détail d'un run
  (`GET /api/executions/{run_id}`) porte le même objet sous `bilan`.

```jsonc
"bilan": {
  "run_id": "3fe501fc0878",
  "statut": "echec",                     // l'issue pour laquelle il a été rendu
  "fin": "2026-09-24T10:14:02+00:00",
  "constats": [
    { "rubrique": "echec",               // livre · echec · acte · consommation · recommandation
      "texte": "La maquette est tombée trois fois sur la même cause…",
      "pieces": ["P7", "P9", "P12"],     // les pièces qui le fondent
      "nature": "deterministe",          // alea · deterministe · indeterminee — un échec seulement
      "tache": "maquette-sections",      // "" s'il n'en nomme aucune du run
      "agent": "",                       // une recommandation sur le playbook d'un agent
      "revision_playbook": false }       // true : l'analyse d'échecs (§6.4, #139) a de quoi proposer
  ],
  "ecartes": [                           // ce que la vérification a refusé, avec sa raison
    { "rubrique": "echec", "texte": "…", "pieces": ["P999"], "raison": "pièce inexistante : P999" }
  ],
  "pieces": [                            // les pièces CITÉES, et les entrées du journal d'où elles viennent
    { "id": "P7", "famille": "relance", "texte": "2026-09-24T10:03:11+00:00 · agent.activite · …",
      "tache_id": "maquette-sections", "entrees": ["j-0042"],
      "synthese": false }                // #1285 : true pour le coût, l'usage, les tentatives, la checklist
  ],
  "pieces_offertes": 97,                 // ce que le modèle a lu
  "entrees_lues": 183,                   // le journal du run, lu en entier
  "pieces_laissees": 0                   // ce que le budget a laissé de côté
}
```

- **Les pièces viennent du journal, en entier.** Elles se lisent au journal requêtable (§6.2), l'index
  du journal durable — toutes les entrées du run, sans la page de 200. Familles : `statut` (du run,
  des tâches, et les tentatives d'une tâche), `relance` (relances du moteur et diagnostics du
  rattrapage, #1178, lus comme des pièces), `acte` (arbitrages, refus d'outil, écritures dans le
  projet, processus laissés), `usage` (coût par tâche, tokens sans prix compris), `echange`
  (validations, questions, cadrage, renfort), `checklist` (checklist au regard du verdict,
  vérifications), `decision` (décisions consignées, hypothèses, blocages), `activite` (le bruit de
  fond). Chaque pièce cite ses entrées `j-NNNN`, celles que `GET /api/journal` sert. Ce que le modèle
  lit est **borné** (`PIECES_MAX`) : l'**histoire du run** d'abord — ses statuts, l'issue de chaque
  tâche et ce qu'elle a écrit dans le projet (#1506) —, puis les pièces décisives, l'activité en
  dernier, et ce qui reste dehors est compté. Le run `fea601a5c629` avait fait passer 203
  arbitrages « auto » avant ses dernières fusions : décisifs et plus anciens, ils prenaient toutes
  les places, et le bilan disait « aucune fusion n'est relevée » de pages fusionnées dans `master`.
- **Il dit l'issue qu'il a jugée** (#1506) : `statut` et `fin` sont ceux du run quand son dossier a
  été assemblé, même si une reprise l'a remis en vol pendant le jugement ; un run déjà reparti quand
  l'appel part n'a plus de fin à juger, et rien n'est rendu.
- **Le modèle juge, l'exécution vérifie** ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)).
  La nature d'un échec est jugée sur sa cause ; le libellé du moteur (« échec transitoire ») lui est
  présenté comme une présomption. Un constat sans pièce, ou qui en cite une absente du dossier, est
  **écarté** — rendu à part, jamais comme un constat.
- **Le bilan ne tranche rien** ([docs/32](./32-decision-cran-orchestrateur.md) §b) : ni relance, ni
  réglage, ni cran. Une recommandation sur le playbook d'un agent ne réécrit rien — elle désigne
  l'analyse d'échecs existante, et seulement quand cet agent a failli dans ce run.
- **Gardé au journal durable, compté au run.** Il voyage sur une activité de run (`agent.activite`,
  `etape_run: "bilan"`, statut `bilan_rendu`) qui porte aussi le coût de l'appel : le grand livre le
  range dans son propre poste (`cout.bilan`), compté au total et hors du temps de mur — le run était
  fini. Il est rendu **hors des bornes du run** : un run arrêté sur son plafond est précisément celui
  dont on veut savoir pourquoi, et le total peut donc dépasser la borne du montant du bilan. Une
  réponse illisible ne retient rien mais compte son coût (`bilan_illisible`) ; un modèle injoignable
  ne fabrique rien et ne compte rien, mais laisse sa ligne (`bilan_muet`, sans usage) — si bien
  qu'un bilan absent dit toujours pourquoi, même après un redémarrage, et qu'« aucune raison »
  veut dire qu'aucune rédaction n'a été tentée (#1285).
- **Le récit de fin le lit** (#1224) : juste après la fiche du run, et sa consigne dit que, sur un
  échec que le bilan dit déterministe, il ne conseille pas de relancer tel quel mais dit ce qui a
  failli et ce qu'il faut changer d'abord. Un seul appel au modèle pour les deux : le récit attend
  le bilan que la fin a mis en route.
- **La vue du run le montre** (#1285) — une **sixième lecture**, « Bilan », entre les décisions et le
  journal (§2.4.2), avec le compte de ses constats sur l'onglet ; et la **tête** d'un run soldé le
  dit en une ligne sous la cause (« Bilan · ce qui a failli se reproduira · 2 choses à changer ·
  1 acte sorti ou accordé sans personne — Lire le bilan »), qui y mène. La lecture rend **le travers d'abord** (ce qui a failli, ce qu'il
  faut changer, les actes sortis ou accordés sans personne, la consommation sans résultat, ce qui a
  été livré), la **nature** d'un échec en toutes lettres et par un glyphe (« Se reproduira »,
  « Aléa », « Nature indéterminée »), la tâche par le titre que **son** run lui a donné (un
  identifiant de tâche se réemploie d'un run à l'autre : le plan du run nomme d'abord), tue sous
  chaque constat quand le run n'en a qu'une, et **les constats écartés** repliés au pied avec leur
  raison. **Chaque constat ouvre ses pièces** : rendues en clair — la ligne du
  journal telle que le journal la dit, lue par son identifiant (`GET /api/journal?ids=j-0042,…`, où
  qu'elle soit dans le journal), ou la phrase d'une synthèse —, et chacune s'ouvre dans le
  **journal** du run sur ses seules entrées, ou dans la **frise** (entrée cerclée) quand elle y
  figure. Les cinq états se disent : run en échec, run terminé sans défaut, bilan en rédaction,
  bilan absent (et pourquoi), API en erreur. La forme a été choisie sur pièces entre trois
  variantes (onglet, second niveau de la tête, bloc de plein format) — veille et choix consignés sur
  #1285, d'après les « Annotations » de Buildkite et de GitHub Actions.

Implémentation : [`maestro/controltower/bilan.py`](../maestro/controltower/bilan.py) (pièces,
vérification, service), [`maestro/controltower/recit.py`](../maestro/controltower/recit.py) (sa
lecture par le récit), [`apps/web/components/runs/BilanRun.tsx`](../apps/web/components/runs/BilanRun.tsx)
et [`apps/web/lib/bilan.ts`](../apps/web/lib/bilan.ts) (l'écran). Gardé par
[`tests/test_bilan_run.py`](../tests/test_bilan_run.py), qui rejoue les pièces de `p3` — et, devant le
vrai modèle, `test_p3_devant_le_vrai_modele_…` (`cli_reel`) —, et côté front par
[`apps/web/tests/bilan-run.test.tsx`](../apps/web/tests/bilan-run.test.tsx).

### 6.24 Au moment de lancer : les bornes d'un accord tapé, l'estimation, la proposition qui tient (#1184) — **livré**

Trois raideurs du fil au moment de lancer, relevées le 2026-09-21 par les balayages « rien de figé ».
La question du rendu attendu : *combien va coûter ce run, et quelles bornes lui ai-je vraiment
posées ?* — sans qu'aucune borne ne soit imposée par défaut (#494).

**Un accord tapé porte ses bornes.** « Vas-y, 5 $ max » ouvrait un run **sans aucune borne** : le
verdict du juge n'avait aucun champ pour elles (§6.16). Sur un `accord` qui approuve un run, le verdict
porte désormais une clé `bornes` — les quatre garde-fous de `lancer`, **seulement ceux que la personne
nomme** —, lue par `BornesRun.depuis` et jugée par `lancer`, comme sur une relance (§6.15, `geste`).
La seule durée que Maestro borne est celle de **chaque tâche** (`timeout_tache_s`) : une durée demandée
pour le run entier n'est pas un accord sans équivoque, et le juge le dit en gardant la proposition au
lieu de la convertir en silence.

**Le fil répète les bornes appliquées**, sous la bulle qui a ouvert le run : `MessageChat.bornes` porte
ce que le lanceur a reçu — un clic ou une phrase, « aucune » comprise (l'illimité est un choix
affiché, #990) — et `Suite` l'écrit sur la ligne du run, dans les mots de la carte
(`bornesEnLigne`, jumeau de `phraseDesBornes`) : « Run f40353261509 · Bornes : s'interrompt à
0,50 $ ». Un fait, pas une phrase récitée derrière celle du modèle (#1222).

**Une proposition survit aux questions qui la suivent.** La règle d'attente ne bouge pas — le dernier
message, et lui seul (`proposition_en_attente`, #943). Ce qui change est qu'une réponse **peut garder**
la proposition : quand la personne en parle sans la trancher (« combien ça coûtera ? »), le juge rend
un `echange` avec `"garde_la_proposition": true`, et le canal **recopie** la proposition du fil —
objectif, projet (#1180), estimation — sur sa réponse, sans rien en réécrire. Un refus tapé ou un
autre sujet l'omettent, et la carte tombe comme avant. Le juge reçoit la proposition en attente dans
ses faits (`_bloc_de_la_proposition`) : quelques échanges plus bas, il sait encore qu'elle tient, la
recopie mot pour mot sur un accord, et répond « combien ? » avec le chiffre de la carte.

**Une proposition vient avec son estimation.** `MessageChat.estimation` : `{taches, bas_usd,
haut_usd, estimees}`. Le **modèle** estime le nombre de tâches en même temps qu'il propose (`"taches"`
dans le verdict) ; le **code** chiffre, avec la méthode et les coûts de référence du brief (docs/09
§4.3 : découpage, 0,74 $ à 1,40 $ par tâche, marge de relance sur la borne haute, plancher de trois) —
[`maestro/controltower/estimation.py`](../maestro/controltower/estimation.py), jumeau d'`estimerSuite`
(`apps/web/lib/estimation.ts`), les constantes confrontées par un test. Sans estimation du modèle
(ou une proposition reposée après une équipe créée), c'est le plancher, et il se dit « au moins ».
L'estimation **informe, elle ne borne rien** : aucun champ n'est pré-rempli, et un accord donné sur
elle part sans plafond si personne n'en a posé.

**Côté écran**, la forme est un choix rendu **sur pièces** (commentaires « Veille de conception » et
« Variante retenue » de #1184) : trois variantes rendues sur la vraie stack, sur une vraie proposition
du modèle, jugées par un regard qui n'en était pas l'auteur, contre des références capturées en direct
(Replicate, fal.ai) ou lues (BigQuery). Retenue : **l'estimation au pied de la carte, sur la rangée du
bouton « Lancer »** — « Ce run coûterait **≈ 3,02 $ à 6,26 $** », puis « découpage puis ≈ 3 tâches —
ordre de grandeur estimé, pas une mesure ni une borne ». Écartées : la phrase **dans** la boîte des
bornes (un coût là où l'on saisit un plafond se lit comme un plafond suggéré — BigQuery sépare les
deux) et la tuile chiffrée du brief (le prix devenait l'élément le plus fort de la carte). « Lancer »
porte l'estimation en description (`aria-describedby`).

Implémentation : [`maestro/controltower/orchestration.py`](../maestro/controltower/orchestration.py)
(`_Verdict.bornes`/`taches`/`garde`, `_proposition_qui_tient`, `_bloc_de_la_proposition`, le contrat
du juge), [`maestro/controltower/chat.py`](../maestro/controltower/chat.py) (`MessageChat.estimation`,
`MessageChat.bornes`), [`maestro/controltower/estimation.py`](../maestro/controltower/estimation.py) ;
côté UI `components/chat/DemandeDeCadrage.tsx`, `components/Conversation.tsx` (`Suite`),
`lib/estimation.ts`, `lib/bornes.ts`. Couverture :
[`tests/test_accord_et_proposition.py`](../tests/test_accord_et_proposition.py) et
`apps/web/tests/demande-cadrage.test.tsx` (section ⑦).

