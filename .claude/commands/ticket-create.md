---
description: Crée un ticket bien formé (labels type::/agent::/prio:: + corps de template, état « À faire », item du projet)
argument-hint: "<type: feature|bug|doc|infra> <titre>  (le reste peut être précisé en dialogue)"
allowed-tools: Bash(bash:*), Skill, AskUserQuestion, Read, Write
---

Tu vas créer un **nouveau ticket** bien formé selon les règles de Maestro (résumées
ci-dessous — cette commande est autosuffisante ; réf. complète `docs/10-workflow-git.md`, non
chargée automatiquement, à n'ouvrir qu'en cas de doute). C'est le pendant amont de `/ticket-start` :
cette commande **crée** le ticket (état « À faire », posé dans le champ Status par `project-add`) mais
**ne crée pas de branche** et **n'assigne pas** — c'est le rôle de
`/ticket-start <iid>` ensuite. Arrête-toi et demande dès qu'une information nécessaire manque au
lieu d'inventer.

1. Vérifie les pré-requis : `bash scripts/gitlab/lib.sh require`. Si ça échoue, arrête-toi et
   relaie son message : il nomme déjà la commande d'authentification de la **forge active**
   (`gh auth login`). Ne devine pas
   l'outil — `bash scripts/gitlab/lib.sh forge-cli` le dit en un mot.

2. Détermine le **type** du ticket depuis `$ARGUMENTS` (`feature`, `bug`, `doc` ou `infra`). S'il
   n'est pas explicite, déduis-le du titre/de l'intention et **confirme-le** avec l'utilisateur.
   Le type fixe le label `type::<type>` et le template d'issue.

3. Détermine le **titre** depuis `$ARGUMENTS`. S'il est absent ou vague, demande-le.

4. **Évalue la taille du besoin** (convention de découpage, `docs/10-workflow-git.md` §5.1). **Un
   ticket porte une capacité visible pour l'utilisateur, ses tests compris** (#1150, docs/40 §3) :
   c'est l'unité, et elle ne se coupe ni par couche ni en « le code d'abord, les tests après ». Un
   ticket doit tenir en **~1 session de travail**, et la taille se juge en **charge estimée** sur
   **toute la matière du besoin** — notes techniques et références croisées (tickets, docs,
   composants cités) comprises, pas seulement le nombre de critères d'acceptation. Les
   **couches/composants distincts** touchés (moteur, backend, UI, script, commande, doc…) sont un
   **signal** qui oblige à estimer finement, pas un déclencheur automatique : un script + sa doc
   tiennent en une session (ticket unique) ; le #48 — moteur + backend + UI, trois couches
   substantielles — non. Si **une capacité** dépasse ~1 session — plusieurs couches substantielles,
   plus de 3-4 critères d'acceptation —, ne crée pas un ticket monolithique : crée un **ticket
   parent de suivi + des sous-tickets liés**. Plusieurs capacités **indépendantes** ne font pas un
   parent : elles font plusieurs tickets sans parent, chacun démarrable seul. Le parent n'est donc
   jamais un réflexe dès qu'il y a deux couches :
   - **Parent de suivi** : un ticket du type du besoin dont la description porte l'objectif
     global, et **rien d'autre** — les lots lui sont rattachés en **sub-issues natives** (#389),
     que GitHub rend lui-même au-dessus de la description, dans l'ordre et avec leur état. Ne
     recrée **aucune** section `## Sous-tickets` : elle a été retirée des 47 parents du dépôt par
     #395, et plus aucun parseur ne la lit — la réécrire fabriquerait un second support, c'est-à-dire
     un parent dont la moitié des lots viendrait d'un côté et l'autre moitié de l'autre. Le parent
     ne porte ni branche ni code ; il reste ouvert tant qu'un lot l'est, et **se ferme tout seul** quand le dernier se ferme (#515, docs/10 §5.1). Rien à prévoir pour
     ça : c'est l'événement `issues: closed` qui le fait.
   - **Sous-tickets** : un par lot d'~1 session, **1 à 3 critères d'acceptation chacun**, et
     surtout chaque lot **mergeable directement sur `main` sans casser l'existant** (code additif
     ou inoffensif tant que les lots suivants manquent). Découpe de préférence en **tranches
     visibles** — chaque lot rend à l'utilisateur un morceau qui marche — plutôt qu'en couches. La
     description de chaque sous-ticket **commence par** `Sous-ticket de #<iid-parent> — lot
     <n>/<total>.` (phrase pour le lecteur ; la relation vit dans la forge).
   - **Tests et doc livrés avec le lot** (#1150) : chaque lot écrit et fait passer les tests de ce
     qu'il livre, et met à jour la doc de ce qu'il change, **dans sa propre PR** ; ses critères
     d'acceptation le disent. **Aucun lot ne porte que des tests** : il ne livrerait rien de
     visible et barrerait la clôture de son parent. Les chantiers découpés avant la règle gardent
     leur dernier lot tel quel (#1128, #1133, #645) — ne les refonds pas.
   - **Lots parallélisables** : passe **`--parallele`** au rattachement du lot (étape « Mécanique »
     ci-dessous) quand il **ne dépend pas** des lots parallèles qui le précèdent — c'est le cas
     courant, les lots étant déjà additifs et mergeables seuls sur `main`. Le drapeau pose le label
     `lot::parallele` sur le **lot**, seul support du marqueur depuis #389 : il ne peut pas vivre
     dans le titre du sous-ticket, dont `lib.sh` dérive le slug de branche — un « (parallèle) »
     salirait tous les noms de branches. `/ticket-start` ne bloque alors plus ces lots entre eux :
     deux personnes peuvent les prendre en même temps. Le marqueur est **facultatif** ; un lot
     **sans** label reste barré tant que tout ce qui le précède n'est pas livré — c'est ce qu'on
     veut pour un **lot socle** dont les suivants dépendent réellement, et pour un lot qui
     **assemble** ce que les précédents ont livré.

     **La question se pose toujours, et sa réponse s'enregistre** (#562) : une fois les lots
     rattachés, enregistre l'arbitrage sur le **parent** — `bash scripts/gitlab/lib.sh arbitre
     <iid-parent>`, qui pose le label `lot::arbitre` — **quel qu'ait été ton verdict**, y compris
     « aucun lot n'est parallélisable ». Sans ce label, « aucun marqueur » est ambigu : il veut dire indifféremment
     « les lots dépendent vraiment les uns des autres » ou « personne n'y a pensé », et
     `/orchestrate` reproposera l'arbitrage à chaque run. Le poser ici est ce qui fait que le manque
     ne se reproduit pas — 16 des 42 parents du dépôt n'ont jamais été arbitrés faute de ce geste.
   - **Mécanique** : crée d'abord le **parent** (étapes 5 à 9), puis chaque **sous-ticket**
     (étapes 5 à 9 pour chacun), puis rattache les lots **un par un, dans l'ordre de réalisation** :
     ```
     bash scripts/gitlab/lib.sh issue-link <iid-parent> <iid-lot> [--parallele]
     ```
     Un appel par lot, jamais une boucle. Un lot rattaché sans son drapeau est séquentiel — la
     dégradation sûre, mais muette, et plus aucune checklist ne la rattrapera. Le verbe est
     **idempotent** (un lot déjà rattaché à ce parent est un succès) et **refuse** un lot déjà
     rattaché ailleurs — une anomalie qui cesse d'être muette.
     Termine par l'**ordre**, qui n'est pas de l'affichage : `queue.sh` garde les lots d'un parent
     contigus **dans cet ordre**, et `startables` juge « ce lot est-il démarrable ? » sur ce qui le
     **précède**. Un seul appel, tous les lots nommés, dans l'ordre de réalisation :
     ```
     bash scripts/gitlab/lib.sh subticket-order <iid-parent> <iid-lot-1> <iid-lot-2> …
     ```
     Le verbe refuse **en bloc** si l'un des iid n'est pas un lot de ce parent : un ordre posé à
     moitié laisserait le plan dans un état que personne n'a voulu.
     ⚠ **N'écris rien dans la description du parent** pour décrire ses lots — ni checklist, ni
     liste, ni `set-description` : la relation, son ordre, l'état de chaque lot et le marqueur
     viennent tous de la forge depuis #389.

   Si le besoin tient en une session, continue simplement : **ticket unique**, même s'il est
   multi-facettes — matérialise alors les facettes par une **checklist interne** dans la
   description (pas de parent ni de sous-tickets). Étapes suivantes.

5. Charge le squelette de description depuis le template correspondant et lis-le :
   `feature`→`.github/ISSUE_TEMPLATE/feature.md`, `bug`→`bug.md`, `doc`→`doc.md`,
   `infra`→`infra.md`. Ces gabarits se lisent comme des **fichiers**. **Retire l'en-tête YAML**
   (le bloc entre les deux `---`) : il sert l'UI web de GitHub, où il nomme le gabarit et pose ses
   labels par défaut, et n'a rien à faire dans le corps d'un ticket créé en ligne de commande — les
   labels y sont posés par `--label`. Remplis les
   sections que tu peux à partir de ce que l'utilisateur a donné (contexte, objectif, critères
   d'acceptation). Ne fabrique pas de critères d'acceptation : si l'utilisateur ne les a pas
   fournis, laisse les cases `- [ ]` vides ou demande-les.

   **La section « Rendu attendu »** (gabarits `feature` et `bug` seulement, #976) porte l'attente
   visuelle du ticket, en quatre rubriques décrites dans son commentaire : la **question** à
   laquelle un coup d'œil sur l'écran doit répondre, une **référence**, **ce qui ne bouge pas**, les
   **états à couvrir**. C'est la seule information qu'une session ne peut pas inventer, et c'est
   contre elle que l'écran sera jugé. Son sort dépend d'un **jugement** : ce ticket touche-t-il une
   **surface visible** de la Control Tower ?
   - **Comment trancher** : à la création le ticket n'existe pas encore, donc
     `lib.sh touche-surface` n'est pas jouable. C'est un jugement, au même titre que le choix
     d'`agent::` à l'étape 6, éclairé par le motif que #714 a mesuré : un ticket `agent::design`, ou
     qui change ce qu'affiche une route de `apps/web/app/`. **Pas de lexique** pour le trancher
     (#746) — « écran » ou « interface » dans la demande ne prouvent rien, un ticket qui décrit une
     fonctionnalité par son comportement peut très bien changer un écran. Pour un **découpage**, la
     question se pose **lot par lot** — la surface visible est une propriété du lot, pas du
     chantier (#714 : l'héritage du parent dégrade la détection) —, et jamais sur le parent, qui ne
     porte que l'objectif.
   - **Aucune surface visible** : **retire la section entière**, titre et commentaire. Ne l'ajoute
     pas non plus aux gabarits `doc` et `infra`, qui ne la portent pas.
   - **Surface visible, et la personne en a dit quelque chose** (capture, lien, « comme X », état à
     ne pas casser…) : remplis les rubriques avec **ses mots**, en liste
     (`- **Question** : …`, `- **Référence** : …`, `- **Ce qui ne bouge pas** : …`,
     `- **États à couvrir** : …`), et retire le commentaire. Ne fabrique pas une référence qu'elle
     n'a pas donnée : une rubrique manquante se **demande** (point suivant).
   - **Surface visible, et la personne n'en a rien dit** (ou pas tout) : **demande-le**, en une
     seule question qui nomme les rubriques manquantes. Une réponse qui ne concerne qu'une rubrique
     suffit : la question n'est pas un formulaire.
   - **Demander, jamais bloquer** : si la personne passe, ou si la création est **enchaînée sans
     répondant** (boucle d'orchestration, commande amont qui n'ouvre pas de dialogue) — donc sans
     personne à qui poser la question —, garde la section et écris-y ce qui manque, en une ligne, à
     la place du commentaire :
     `_Non renseigné à la création — à préciser avant d'implémenter l'écran._` (suivi des rubriques
     déjà connues s'il y en a). La section **reste vide et le dit** : un « non renseigné » écrit se
     relaie au démarrage du ticket, un commentaire de gabarit laissé en place ne se voit nulle part.

6. Détermine les labels de catégorisation (voir `docs/10-workflow-git.md` §3.2) :
   - `type::<type>` — **obligatoire**, déduit de l'étape 2.
   - `agent::<rôle>` — quel agent Maestro traitera le ticket
     (`dev`/`bdd`/`devops`/`design`/`qa`/`orchestrateur`). S'il ne se déduit pas clairement du
     contenu du ticket, **demande-le** à l'utilisateur ; s'il est évident (ex. un ticket sur le
     workflow d'orchestration → `orchestrateur`), pose-le et signale ton choix dans le résumé.
   - `prio::<niveau>` — `haute`/`moyenne`/`basse`. Par défaut `prio::moyenne` si non précisé.

7. Montre un récapitulatif **avant** création (titre, type, labels, milestone, corps — pour un
   découpage : le parent et la liste ordonnée des lots). Si la création du
   ticket a été **explicitement demandée** par l'utilisateur (ou enchaînée par une commande ou une
   boucle d'orchestration amont), ce récapitulatif est **informatif, pas bloquant** : crée
   directement, sans attendre de validation. Ne demande confirmation **que** s'il a fallu deviner
   une information structurante (type ambigu, doute sur l'intention, contenu largement inventé).

8. Détermine le **rail**, puis le **milestone**.

   **Le rail d'abord** (#617, docs/10 §3.4) : ce ticket touche-t-il l'**outillage de la forge** —
   workflow git, `scripts/**`, `.claude/**`, `.github/**`, filet CI, worktrees, orchestration — ou
   le **produit Maestro** (moteur, API, Control Tower, agents) ? C'est un **jugement**, au même
   titre que le choix d'`agent::` à l'étape 6, et il ne se dérive **pas** des labels : mesuré sur
   113 tickets classés par les fichiers que leurs commits ont touchés, le meilleur critère de
   labels plafonne à **91 %**, et il se trompait **systématiquement** sur les lots de tests des
   chantiers d'outillage (`agent::qa`, cf. #345/#363/#366/#414) et sur l'outillage de
   présentation (`agent::dev`, cf. #544→#547). Deux repères pour trancher :
   - **Un lot hérite du rail de son PARENT**, toujours — un lot d'un chantier d'outillage est de
     l'outillage, même s'il porte `agent::qa` (vérifié : 8 lots sur 8 sont du
     rail de leur parent). Lis le rail du parent avec
     `bash scripts/gitlab/lib.sh milestone-rail "<son milestone>"`.
   - Dans le doute, demande — se tromper de rail range le ticket dans un backlog que personne ne
     regarde pour ce sujet.

   **Puis le milestone** : `bash scripts/gitlab/lib.sh current-milestone <rail>` avec `produit` ou
   `outillage` (= le milestone **actif le plus ancien de ce rail qui porte encore un ticket
   ouvert**). Deux milestones sont sautés, et le helper **nomme chaque saut sur stderr** avec sa
   cause (#619) : le **soldé** (N fermés / N total — la phase est finie, sa fermeture est une
   décision humaine) et le **vide** (0 / 0 — la phase n'est pas découpée, parfois **à dessein** :
   la Phase 9 « reste un contenant vide à dessein », docs/06-roadmap.md). **Relaie ce que stderr
   dit** dans le résumé de l'étape 10, au même titre que le rail : c'est ce qui explique pourquoi
   le milestone retenu n'est pas celui qu'on attendait.

   **Signale le rail retenu dans le résumé de l'étape 10** : c'est un jugement, il doit pouvoir
   être contredit. Si l'utilisateur a explicitement demandé un autre milestone, respecte son choix
   — c'est aussi le seul moyen de ranger le **premier** ticket d'une phase neuve dans son milestone
   encore vide, et c'est le prix assumé du saut ci-dessus. Si le helper ne retourne rien (tous les
   milestones du rail sont soldés ou vides), **omets** simplement le jalon (quatrième argument de
   l'étape 9) — ne bloque pas la création pour ça.

9. Crée le ticket **par le verbe**, jamais par un `gh issue create` en direct : sous Git Bash, un
   titre qui commence par « / » — une commande, `/idee`, `/orchestrate`… — est réécrit en chemin
   Windows avant d'atteindre `gh` (#1415 est né « C:/Program Files/Git/idee… », #1439, docs/10
   §7.0). Le verbe appelle `gh` par l'enveloppe de `lib.sh`, qui l'en protège. Le corps passe **par
   un fichier**, jamais sur la ligne de commande : la couche permissions découpe un appel sur ses
   sauts de ligne et ne matche aucune substitution `$(…)` (docs/10 §11.7).
   ```
   bash scripts/gitlab/lib.sh issue-create "<titre>" <fichier-de-corps> "type::<type>,agent::<rôle>,prio::<niveau>" "<milestone-de-phase>"
   ```
   Il imprime l'**iid** créé. Un jalon introuvable est **dit sur stderr** et le ticket naît sans
   jalon : relaie-le dans le résumé.

   **Sur le rail outillage, le plafond d'abord** (#1524, docs/10 §3.4). Lis la part avant de créer,
   et relaie sa ligne dans le résumé :
   ```
   bash scripts/gitlab/lib.sh part-outillage
   ```
   Au-delà de **15 %** des tickets livrés sur 30 jours, `issue-create` refuse un ticket dont le jalon
   est d'outillage : code `5`, rien créé. C'est une **question à la personne**, jamais un arbitrage
   que tu rends seul : pose-la (la part, et ce qui empêche ce ticket d'attendre), puis rejoue le même
   appel suivi de `--arbitre "<raison de la personne>"`. La raison s'écrit dans le ticket créé.
   **Une panne qui bloque réellement le travail passe, en le disant** :
   `--arbitre "panne bloquante : <ce qui est bloqué>"`, et le résumé le dit. Sans répondant
   (création enchaînée sans dialogue), seule la panne passe ; sinon le ticket ne naît pas, et le
   résumé dit pourquoi. En deçà du plafond, rien ne change.
   **Aucun label d'état ici** : les six `workflow::*` ont été retirés par #365 (docs/10 §3), le
   cycle de vie vivant désormais dans le champ Status que l'étape suivante pose. Le ticket sort donc
   de cet appel **sans état** — c'est normal, et c'est pourquoi l'étape suivante n'est pas
   optionnelle. N'assigne pas et ne crée pas de branche.

   Puis, **dans la foulée et sans attendre**, fais du ticket un **item du projet** :
   ```
   bash scripts/gitlab/lib.sh project-add <iid>
   ```
   **C'est cet appel qui donne son état au ticket, et c'est le seul** (chantier #358, docs/10 §3).
   Le champ **Status** de GitHub Projects v2 vit sur l'**item de projet** et non sur l'issue : un
   ticket absent du projet n'a donc **aucun** état — invisible de `queue.sh`, rendu « - » par
   `/backlog`, et rien à l'écran ne le distingue d'un ticket hors du filtre. La commande pose
   « À faire » par défaut ; elle est idempotente, donc la rejouer après un échec ne duplique rien.

   Son échec **ne défait pas la création**, mais il ne se range pas au rang des détails : le ticket
   existe avec ses labels et **sans état**, et depuis le retrait des labels (#365) plus rien ne
   rattrape ça — il n'y a pas de donnée de secours. Rejoue `project-add <iid>` tout de suite ; s'il
   échoue encore, dis-le franchement dans le résumé de l'étape 10 — un ticket sans état ne remonte
   dans aucune vue et personne ne le retrouvera.

10. Termine par un résumé court : l'IID et l'URL du ticket créé, ses labels et son milestone —
   pour un découpage : le parent et chaque sous-ticket avec son rang dans le découpage, et le
   marqueur `lot::parallele` là où il a été posé. Dis en une ligne ce que tu as jugé à propos du
   **rendu attendu** (étape 5) quand la question se posait : section remplie, laissée « non
   renseigné », ou retirée faute de surface visible sur un ticket où l'on aurait pu la croire utile
   — c'est un jugement, il doit pouvoir être contredit, comme le rail. Mentionne
   `project-add` **seulement s'il a échoué** : c'est le cas nominal qui n'a pas à occuper le
   résumé, et l'anomalie qui doit s'y voir — un ticket sans état est à traiter, pas à consigner.
   Puis la suite :
   - si l'utilisateur a demandé (explicitement ou par le contexte de la conversation) de
     **réaliser** le travail, enchaîne directement sur `/ticket-start <iid>` sans attendre de
     « go » (pour un découpage : sur le **premier lot**, jamais sur le parent) ;
   - sinon, propose simplement `/ticket-start <iid>` pour démarrer plus tard.
