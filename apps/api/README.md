# apps/api — Backend Control Tower

API backend du poste de pilotage (ticket #46) : expose l'**état courant** de
l'orchestration (REST) et **pousse les événements en temps réel** (WebSocket).
Stack : **FastAPI + WebSocket + Redis Pub/Sub** (voir `docs/02-stack-technique.md` §4 ;
interface consommatrice : `docs/05-interface-control-tower.md`).

Le code vit dans le paquet [`maestro/controltower`](../../maestro/controltower)
(couvert par la CI : pytest + mypy strict) ; ce dossier documente l'app déployable.
L'application s'assemble dans [`app.py`](../../maestro/controltower/app.py) (`create_app`) :
services, montage, CORS et portier. Ses routes vivent dans
[`routes/`](../../maestro/controltower/routes), un module par domaine ; la carte des
modules et l'ordre où l'application les inclut sont la docstring du paquet,
[`routes/__init__.py`](../../maestro/controltower/routes/__init__.py).

## Démarrer

```bash
docker compose -f infra/docker-compose.yml up -d redis   # le bus Pub/Sub
maestro-api                                              # http://127.0.0.1:8000
# équivalent : uvicorn --factory maestro.controltower.app:create_default_app
```

L'équivalent l'est **au journal près** (#1292) : `maestro-api` passe à uvicorn une
configuration de journal qui masque le jeton d'API (paramètre `jeton=` du WebSocket
compris), là où uvicorn lancé seul écrit en clair l'URL de chaque poignée de main.

Côté producteur, les événements sont **sourcés depuis la télémétrie** (#8) :

```bash
maestro-run --publier "<objectif>"   # publie chaque étape du journal sur Redis
```

Human-in-the-loop (#48) : avec `--validation-ui`, les tâches sensibles se
mettent en pause et attendent la décision prise depuis l'UI (pas de time-out) :

```bash
maestro-run --publier --validation-ui "<objectif>"
```

## Endpoints

| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/api/sante` | vitalité du service, l'espace de données qu'il sert (`espace`, #1164) et l'état de son **magasin** d'événements (`magasin`, #1206). Toujours `200` — les sondes y lisent « un process sert ce port » —, mais `statut` ne vaut `"ok"` que si le magasin répond et que l'historique a été relu ; sinon `"degrade"`, et `magasin` porte `titre`, `motif`, `geste` et `commande` |
| GET | `/api/installation` | ce que l'installation fait tourner (#1622) : la `forme` du produit (`installation` ou `depot`, lue sur `MAESTRO_INSTALLATION` — jamais sur un `.git`, #1633), sa version (`produit.version`, `null` avec son `releve` quand elle ne se lit pas), et le CLI `claude` qu'il lance — `provenance` (`paquet`, `poste`, `absent`), `chemin`, et la `version` que le binaire a dite. Lire la version lance le CLI avec `--version` ; elle est retenue tant que le binaire ne change pas (docs/05 §6.4sexies) |
| GET | `/api/taches` | tâches : statut, agent assigné, coût détaillé — tokens, durée (source du Kanban). `?projet=` requis, `?run=` facultatif et **additif** (#473) : les tâches d'un run |
| GET | `/api/agents` | le **parc** : libre/occupé, tâche courante, compteurs, coût cumulé. Les **exécutants** seulement — l'orchestration en est absente depuis #1028 (elle dépense et on lui parle, mais elle n'exécute aucune tâche ; sa dépense se lit sous `orchestration` dans la vue analytique) |
| GET | `/api/fournisseurs` | catalogue des fournisseurs (#253 + #487) : **supporté par Maestro** (le registre du code — `modeles` annoncés et, par modèle, les `efforts` admis ; `modeles_libres` dit qu'un nom hors gamme reste recevable) × **présent ici** (la sonde du poste — CLI sur le `PATH`, serveur local qui répond, clé dans l'environnement ; `modeles_ici` est ce que la sonde a **vu**, jamais la gamme). Chaque fiche dit aussi ce que l'adaptateur **sert**, lu sur ses verbes : `outille` (conduit un agent outillé — fichiers, commandes, serveurs MCP) et `images` (sait transmettre une image au modèle, #1757). `hors_registre` porte ce que le poste a de plus, `incertitudes` ce que la sonde ne peut pas savoir. Lecture seule et sans effet de bord : aucun binaire exécuté, aucun endpoint distant joint, aucune clé validée, aucune écriture |
| POST | `/api/fournisseurs/login` | ouvre la **connexion** d'un accès sans terminal (#1704) `{"fournisseur", "acces"}` — seul un accès dont le catalogue dit `opens_login` en a une (l'abonnement Claude), sinon `422`. L'API lance la connexion du CLI dans le dossier de Maestro, ouvre la page d'autorisation dans le navigateur de la personne et rend `{"login": {"provider", "access", "state": "pending", "url", "detail"}}` ; une seule connexion à la fois, une nouvelle annule la précédente |
| GET | `/api/fournisseurs/login` | l'issue de la connexion en cours : `pending`, `connected` (code de sortie `0` confirmé par `auth status`), `failed` (avec son `detail`) ou `cancelled` — `{"login": null}` avant toute connexion. Aucun texte du CLI n'est lu |
| DELETE | `/api/fournisseurs/login` | annule la connexion en attente (le CLI est arrêté) ; une connexion finie garde son issue. L'arrêt de l'API annule aussi celle qui attend |
| GET | `/api/executions` | runs connus, récents d'abord : état, objectif, **progression** par statut de tâche (#473), début, coût |
| GET | `/api/executions/{run_id}` | détail d'une exécution : résumé (progression comprise), trace et coût agrégé |
| GET | `/api/executions/{run_id}/cout` | grand livre du run (#57, critère MVP n°6) : coût par tâche (tokens entrée/sortie, coût estimé, durée), part de planification et agrégat |
| GET | `/api/fil/depense` | ce que le **fil** a dépensé pour la portée (#1534) — déclaration, outillage, équipe, récits, et les gestes d'atelier, génération d'un agent ou révision d'un playbook (#1538), hors de tout run : le poste `fil` de `GET /api/analytics/couts`, seul (`null` sans mesure). `?projet=` requis. Le shell l'ajoute aux grands livres pour dire le coût cumulé d'un projet |
| POST | `/api/taches/{id}/reassigner` | réassignation manuelle `{"agent": "..."}` (Kanban) |
| GET | `/api/validations` | demandes de validation humaine : contexte, statut, décision (#48) |
| POST | `/api/validations/{tache_id}/decision` | décision humaine `{"approuve": true|false}` — 409 si déjà tranchée |
| WS | `/ws/evenements` | flux d'événements JSON |

Types d'événements diffusés : `tache.statut`, `tache.reassignation`,
`agent.activite`, `message.inter_agents`, `validation.demande`,
`validation.decision` (forme : `Event.to_dict`).

**Sans son magasin, l'API le dit** (#1206, `maestro/controltower/magasin.py`).
Si le magasin d'événements (Redis, en mode serveur) ne répond plus, au démarrage
comme en cours de route, les routes `/api/*` répondent `503` avec un `detail`
lisible, `panne: "magasin"` et l'état du magasin champ par champ, que l'écran
lit sans relire le texte. Deux routes y échappent, chacune pour une raison
nommée dans `ROUTES_HORS_GARDE` : `/api/sante`, qui dit la panne, et
`/api/extinction`, pour que l'arrêt reste possible. L'API **reprend seule**
quand Redis revient : sa pompe réessaie et relit l'historique qu'elle n'avait
pas pu relire. Relancer Redis suffit :
`docker compose -f infra/docker-compose.yml up -d redis`.

## Tests

```bash
.venv/Scripts/python.exe -m pytest tests/test_controltower.py   # REST + WebSocket, sans Redis
```
