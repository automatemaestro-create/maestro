<!-- documentation: produit -->
# 58 — Maestro crée au-delà du web : modèles 3D, illustrations, animations, puis le jeu

**Décision du 2026-12-25** (#1787), demandée par la personne et instruite par
[`/idee`](../.claude/commands/idee.md). Chantier : **#1786**. Jalon : *Maestro crée au-delà du web —
modèles 3D, illustrations, animations, puis le jeu, avec des outils libres* (échéance 2028-02-11).

## 0. Ce que cette note arrête

- **La vision s'étend.**
  - Maestro ne crée plus seulement des logiciels : il crée aussi des œuvres numériques livrées pour
    elles-mêmes (modèles 3D, illustrations, animations courtes, vidéos) et des jeux.
  - [docs/00 §1.1](./00-cahier-des-charges.md) partait de « construire un logiciel ».
- **L'ordre de la création est celui de la personne.**
  1. D'abord les créations : modèles 3D, illustrations, animations courtes.
  2. Ensuite le scénario d'un jeu, tiré de ces créations.
  3. Enfin la décision de réaliser ce jeu.
- **Le niveau d'un jeu, triple A compris, est choisi par la personne, sur une estimation.**
  - Maestro ne refuse aucun niveau.
  - Il ne promet pas non plus un résultat qu'aucune pièce ne prouve : il estime le coût et la durée
    du niveau visé, avec ce qui fonde l'estimation, et rien ne se lance sans la décision de la
    personne.
- **Les outils sont libres et gratuits.**
  - La licence de chaque outil est dite au moment où il est proposé. Un outil gratuit sous
    condition le dit.
  - On n'a besoin ni de connecter un MCP ni de payer un service.
- **À terme, un abonnement payant** dira quels niveaux de jeu chaque offre inclut. C'est une
  direction, différée (§4).

## 1. D'où vient la demande

La demande, dans les mots de la personne, le 2026-12-25 :

> *« maintenant juste via claude on peut lui demander de nous générer des animations, des jeux triple
> A, nous créer des shorts vidéos, des illustrations 3D […] sans forcément demander à l'utilisateur de
> connecter un mcp ou des choses payantes mais il y a des logiciels ou dépôts github gratuits sur le
> net non ? comme par exemple jolt physics, terrain 3D, effekseer, voxel tools, recast navigation […]
> c'est pour rendre maestro complet dans tous les domaines de la création et pas seulement des sites
> web et tous car les clients cibles sont larges »*

Ses deux réponses :
- **Quand** : « Après la 1.0 ».
- **L'ordre** :

  > *« on produit des modèles 3D, illustrations, short animations et après le scénario pour valider si
  > on veut le réaliser en jeu et là c'est à l'utilisateur de choisir si c'est un triple A ou pas mais
  > il doit savoir que ça va coûter d'où à terme maestro aura un système d'abonnement de paiement qui
  > dira si la création de jeu vidéo de tel ou tel niveau est inclus selon l'abonnement »*

L'analyse complète, avec les outils vérifiés et les arbitrages, est le corps de #1787.

## 2. Ce qui est étendu, et pourquoi c'est possible sans refonte

**L'architecture ne suppose aucun domaine.**
- Un projet naît sans agent, et son équipe se propose selon le projet
  ([docs/37](./37-decision-equipe-sur-mesure.md)).
- Son outillage s'écrit dans des formats ouverts
  ([docs/38](./38-decision-outillage-universel-du-projet.md)).
- Un outil qui manque se propose au moment où il manque (`maestro/prerequis.py`, #1181).

**Ce qui manque, c'est la preuve hors du web**, et la façon de vérifier une œuvre :
- tous les terrains du banc sont des applications ou des sites ;
- la vérification d'une tâche ne sait pas encore juger une image rendue
  ([docs/45](./45-decision-une-tache-verifiee-en-l-executant.md)).

Les lots de #1786 apportent l'un et l'autre.

**Les outils libres se pilotent sans écran**, ce qui les rend jouables par un agent. Vérifié le
2026-12-25 sur leurs documentations :
- Godot se lance en `--headless`, avec `--script` et `--export-release` ;
- Blender se lance en arrière-plan (`-b`), avec un script Python.

**Les outils de jeu que cite la personne** sont libres (vérifié le 2026-12-25 sur leurs pages) :

| Outil | Licence | Remarque |
| --- | --- | --- |
| Jolt Physics | MIT | Intégré à Godot depuis la 4.4 |
| Terrain3D | MIT | |
| Effekseer | MIT | |
| Voxel Tools | MIT | |
| Recast & Detour | zlib | |

**« Gratuit » se vérifie outil par outil.** Remotion n'est gratuit que pour une structure de
3 personnes au plus.

## 3. Ce qui ne bouge pas

- **Aucun catalogue fermé** ([docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)).
  - Les outils cités sont des exemples, pas une liste à câbler.
  - Le Chef de projet propose l'outillage d'un projet de création comme celui d'un site.
  - Maestro vérifie ce qu'il propose : la licence, l'installation, l'exécution sans écran.
- **Maestro possède ses contrats** ([docs/44](./44-decision-maestro-possede-ses-contrats.md)) : un
  outil ou un fournisseur reste un adaptateur remplaçable.
- **Un agent reste dans son projet** : la frontière d'écriture et l'isolation par défaut ne
  s'ouvrent pas pour un logiciel de création.
- **La 1.0 garde son périmètre** : le go/no-go et la Phase 9 (réponse Q1 du 2026-11-18,
  [docs/48](./48-decision-produit-pro-exploitable.md)). Le jalon vient après, par la mise à jour.

## 4. Ce qui est différé, et ce qui l'ouvrira

**L'abonnement.**
- **Ce qu'il suppose.** Des comptes, un serveur et un moyen de paiement, alors que Maestro est
  aujourd'hui une application locale. Il suppose aussi des pièces sur le coût réel de chaque niveau
  de jeu.
- **Ce qui l'ouvrira.** L'estimation du lot 5 de #1786 et les passages du banc des lots 4 et 6
  produiront ces pièces. L'abonnement s'instruira alors par `/idee`.

**Les modèles qui génèrent des images, de la vidéo ou du son.** Ils sont souvent payants, et ils
appartiennent au jalon *Indépendant du modèle*.

## 5. Ce qui rouvrirait la décision

- Un passage du banc où Maestro ne fait pas mieux qu'un agent seul sur les créations (lot 4) ou
  sur le jeu (lot 6). L'ordre et le périmètre du jalon se rejugeraient sur pièces.
- Un outil indispensable sans équivalent libre, qui ferait payer la personne. Il se proposerait avec
  sa condition, et la règle « libres et gratuits » serait à rouvrir avec elle.

## 6. Où cette décision est écrite ailleurs

- [docs/00 §1.1](./00-cahier-des-charges.md) : un renvoi ⚠.
- [docs/06](./06-roadmap.md) : la section « Maestro crée au-delà du web ».
- [docs/08](./08-glossaire.md) : les noms du code (`creation`, `render`, `game_tier`, `game_story`,
  `license`).
