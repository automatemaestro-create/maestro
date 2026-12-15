<!-- documentation: produit -->
# 44 — Maestro possède ses contrats

**Date :** 2026-09-24. **Consignée par :** #1315.
**Jalon :** *Indépendant du modèle — un agent travaille avec n'importe quel fournisseur, Maestro possède ses contrats* (neuf, échéance 2028-02-04).
**Tickets :**
- **#1291** : la checklist devient un verbe de Maestro ;
- **#1304** : le point de contrôle des outils ferme par défaut ;
- **#1305** : les pannes se lisent dans les champs typés ;
- **#1306** : le fournisseur d'un agent est honoré, ou le run le dit ;
- **#1307** : un agent travaille avec n'importe quel fournisseur, en quatre lots (#1308 à #1311) ;
- **#1312** : le contrat de l'adaptateur Claude se vérifie ;
- **#1313** : le serveur MCP navigateur a une version connue ;
- **#1772** : tous les serveurs MCP de la bibliothèque lancés par `npx`/`uvx` ont une version figée, vue tourner (§8).

---

## 0. La décision

**Une règle, que la personne a posée et fait inscrire.** *Maestro est indépendant du modèle et des outils externes.* Ce dont Maestro a besoin pour conduire ses agents, il le **possède** : ses verbes, ses outils, sa politique, ses contrats. Un fournisseur de modèle (Claude, OpenAI, un modèle local…) ou un outil tiers (un CLI, un serveur MCP, un navigateur) n'en est qu'un **adaptateur remplaçable**, qui traduit.

Trois gestes en découlent, et [CLAUDE.md](../CLAUDE.md) les porte en une phrase :
- on ne lit jamais un **outil interne** d'un CLI pour savoir ce que fait un agent ;
- on ne reconnaît jamais une panne à son **texte** ;
- on ne verrouille jamais une **version** pour garder un comportement. Un comportement dont Maestro a besoin s'écrit dans ses propres contrats.

## 1. L'origine

Le 2026-09-24, la personne relève que la checklist de chaque tâche reste à « 0/N · relevé incomplet ». La cause : Maestro lisait la checklist dans les appels à `TodoWrite`, un outil interne du CLI Claude, et le CLI embarqué par le SDK 0.2.159 l'a remplacé par `TaskCreate`/`TaskUpdate`. La première correction proposée, lire le nouvel outil, remplaçait une dépendance par une autre. La personne :

> « Pour ce point, faire attention, nous ne devons pas être dépendant de la CLI Claude. Attention. »

> « Il faut que tu t'en souviennes stp. Maestro est indépendant du modèle et des outils externes. Analyse si on a d'autres dépendances. »

## 2. L'analyse

Trois balayages du code produit, en lecture seule, le même jour.

**Ce qui est déjà propre :**
- `claude_agent_sdk` n'est importé que dans `maestro/providers/claude.py` ;
- l'orchestration (fil, planificateur, classifieur, récit de fin, équipe, outillage) passe par l'abstraction des fournisseurs, et marche sur un fournisseur compatible OpenAI. Le protocole du fil est du texte, choisi pour cela ;
- git est appelé en sorties stables (`-z`, `--porcelain`), et son absence se dit ;
- Langfuse, Docker, le sélecteur de dossier et les forges sont optionnels et se dégradent proprement ;
- aucune table de prix : le coût vient du fournisseur.

**Ce qui dépend d'un fournisseur ou d'un outil**, rangé par le risque de casser **en silence** :

| Dépendance | Ce qui casse | Ticket |
|---|---|---|
| Le point de contrôle des outils est un hook du CLI Claude, qui laisse passer un appel sans nom lisible. `Grep`/`Glob` échappent aux exclusions du périmètre | Garde-fous et secrets ouverts sans un mot | #1304 |
| La checklist est lue dans `TodoWrite` | Toutes les checklists à 0/N depuis le 22/09 | #1291 |
| Les pannes sont reconnues par le texte du message | Le plafond de tours n'est plus reconnu depuis le SDK 0.2.159, et l'erreur est relancée comme un aléa | #1305 |
| Seul l'adaptateur Claude sert `run_agent` ; le `fournisseur` d'un agent est déclaratif ; le repli texte est muet | Un agent réglé sur un autre fournisseur « réussit » sans rien faire | #1306, #1307 |
| Le vocabulaire des outils (`Bash`, `Read`, `mcp__<serveur>__<outil>`) est inscrit dans les permissions, la portée, la frontière, les équipes et les playbooks | Une règle cesse de correspondre si le CLI renomme un outil ; aucun sens pour un autre fournisseur | #1308 |
| L'isolement de session, l'environnement et l'usage sont supposés ; versions non verrouillées ; CLI du conteneur sans version | Une session s'élargit, ou des jetons sont comptés deux fois, sans un mot | #1312 |
| Le serveur MCP navigateur est pris en `@latest` à l'exécution | Une version inconnue à chaque lancement | #1313 |

S'y ajoutent trois points notés sur leurs tickets :
- des processus survivent à leur tâche (#1279) ;
- la liste des modèles est recopiée et diverge déjà (#1270) ;
- la coque passe par `bash start.sh`, et Redis, donc Docker, est le magasin par défaut (#641).

## 3. Ce qui est renversé

- **[docs/04 §4](./04-specifications-agents.md)** : *« le champ `fournisseur` est déclaratif, le moteur exécute sur `MAESTRO_PROVIDER` »*. Le fournisseur d'un agent est désormais **honoré**, ou le run dit pourquoi il ne peut pas l'être (#1306).
- **[docs/37](./37-decision-equipe-sur-mesure.md) (« Différé, et pourquoi ») et [docs/06](./06-roadmap.md) « Au-delà »** : l'exécution outillée par un fournisseur non-Anthropic était différée, sans ticket (#1044). Elle a son jalon et son chantier (#1307).

**Pourquoi.** Un produit qui ne fait agir ses agents qu'à travers un seul outil d'un seul fournisseur n'est pas indépendant du modèle : il l'est dans son orchestration, pas dans son travail. Et une dépendance au comportement **interne** d'un outil tiers casse sans prévenir, comme `TodoWrite` l'a montré.

## 4. La voie retenue

**Retenue : Maestro possède sa boucle et ses outils** (#1307).
- Un vocabulaire de capacités propre à Maestro (#1308).
- Des outils de fichiers et de shell servis par Maestro, et une boucle agentique qui conduit tout fournisseur sachant appeler des outils, sous la même politique appliquée **dans** Maestro (#1309).
- Un client MCP de Maestro (#1310).
- Un fournisseur configurable et éprouvé depuis l'interface (#1311).

**Écartées :**
- **Lire le nouvel outil du CLI** (`TaskCreate`) à la place de l'ancien : c'est une dépendance remplacée par une autre.
- **Verrouiller le SDK pour garder `TodoWrite`** : c'est la même dépendance, figée, et un produit qui cesse de suivre ses modèles. Le verrou de #1312 sert la reproductibilité et la **détection** d'un contrat rompu, rien d'autre.
- **Brancher des agents CLI tiers par ACP comme voie principale** ([docs/34](./34-decision-agent-cli-tiers-acp.md)) : Maestro dépendrait de la boucle, des outils et du comportement de chaque CLI tiers. ACP reste une option d'**adaptateur**, aux conditions de docs/34.

## 5. Ce qui ne bouge pas

- **L'adaptateur Claude, par le SDK, reste de premier rang.** C'est lui qui sert l'abonnement de la personne. Il parle désormais les contrats de Maestro, et non l'inverse. Servir aussi à Claude les outils de fichiers et de shell de Maestro, à la place de ceux du CLI, se décide **sur le banc**, sur la qualité et le coût, pas par principe.
- **Les garde-fous** : permissions, frontière d'écriture, arbitrage des actes, diff à valider, secrets. Ils changent de lieu d'application (Maestro plutôt qu'un hook tiers), jamais de sévérité.
- **Les standards ouverts** ne sont pas des dépendances à défaire : MCP, git, `AGENTS.md` et Agent Skills. On en dépend comme d'un format, pas comme d'un fournisseur.
- **[docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md)** : cette règle en est le prolongement côté fournisseurs. Aucun catalogue fermé de modèles, aucune liste recopiée.

## 6. Ce qui la rouvrirait

- Un fournisseur qui ne peut être conduit **que** par son propre outil, sans API d'appel d'outils. Il se branche alors par un adaptateur dédié (ACP, docs/34), sans que ses noms entrent dans le reste du produit.
- Une mesure sur le banc montrant que la boucle de Maestro rend un travail **nettement moins bon** que celle du CLI de Claude sur les mêmes tâches. La boucle se corrige : on ne revient pas à la dépendance.

## 7. Le contrat de l'adaptateur Claude (#1312)

<!-- documentation: développement -->

L'adaptateur Claude repose sur des comportements du CLI que son SDK embarque. Ils sont **vérifiés**, jamais supposés : la **suite de contrat** (marqueur `claude_contract`) les prouve sur le vrai CLI, avec un vrai modèle. Chaque test d'isolement a son **échantillon fautif** : la même question posée porte ouverte, dont le témoin doit ressortir. Sans lui, un vert serait de l'aveuglement.

| Ce que l'adaptateur suppose | Où la suite le prouve |
|---|---|
| Un chemin texte n'expose aucun outil | `tests/test_claude_contract.py` |
| Ni le `CLAUDE.md` ni les skills du dossier n'entrent dans une session, texte ou agent ; ni la mémoire du dossier de l'API dans un appel texte (#1397) | `tests/test_claude_contract.py`, `tests/test_dossier_neutre.py` |
| Un refus de Maestro tient au point de contrôle (#1304) | `tests/test_point_de_controle.py` |
| L'usage est compté une fois par appel d'API pendant la session, et se solde sur ce que le CLI facture | `tests/test_claude_contract.py` |
| Le plafond de tours finit la session en erreur typée (#1305) | `tests/test_claude_contract.py` — en échec attendu (`xfail` strict) tant que #1305 n'est pas livré : le jour où il passe, la suite rougit pour qu'on retire l'attente |
| Une variable du poste que personne ne nomme n'atteint pas le shell de l'agent ([docs/17 §8](./17-isolation-execution.md)) | `tests/test_claude_contract.py` |

**Elle se joue avant toute montée de version du SDK** :

```bash
env MAESTRO_TESTS_CLI_REEL=1 .venv/Scripts/python.exe -m pytest -m claude_contract
```

Depuis un worktree dont le venv est celui du clone principal, on la joue sous `env PYTHONPATH=<chemin du worktree>` : le lanceur du confinement, d'où naît le CLI d'un agent, importerait sinon le `maestro` du clone principal, et la suite prouverait un autre code. Elle le vérifie avant chaque test qui lance le CLI, et le dit.

Une montée qui la rougit ne passe pas : le contrat rompu se corrige dans l'adaptateur, ou s'ouvre en ticket et se nomme dans la suite, avant de monter. Verte, la version entre au tableau ci-dessous, et `pyproject.toml` la verrouille. La CI joue la part de la suite qui ne lance pas le CLI : la version verrouillée figure au tableau, et l'image du mode isolé reçoit sa version du CLI.

**Le verrou** sert la reproductibilité et la détection d'un contrat rompu (§4), rien d'autre : un comportement dont Maestro a besoin s'écrit dans ses contrats. Il tient en deux endroits : `pyproject.toml` (`claude-agent-sdk==…`, qui embarque son CLI), et l'image du mode isolé, construite avec la version du CLI de l'hôte ([docs/17 §4](./17-isolation-execution.md)). Chaque run écrit à son journal ce sur quoi il a tourné (« Versions du fournisseur » : SDK, CLI, et en mode isolé le CLI de l'image), et `maestro-check-env` le montre avant tout run.

**Versions vérifiées**

| SDK `claude-agent-sdk` | CLI `claude` embarqué | Suite verte le | Ce qu'elle a nommé |
|---|---|---|---|
| 0.2.159 | 2.1.281 | 2026-11-17 | le plafond de tours n'est pas typé (#1305) |

## 8. Les serveurs MCP de la bibliothèque, à version figée (#1772)

<!-- documentation: développement -->

**La règle.** Un serveur de la bibliothèque lancé par `npx` ou `uvx` se lance à une **version
exacte**, jamais nue, jamais `@latest`, jamais en plage. Elle étend à toute l'allowlist celle que
#1313 a posée pour le navigateur : une version prise au lancement fait tourner sous chaque tâche un
code que personne n'a vu. Ce n'est pas le verrou que §0 refuse : il sert la reproductibilité et la
chaîne d'approvisionnement, pas un comportement.

**Comment c'est gardé.** `tests/test_mcp_pinning.py` lit, sans rien exécuter, chaque entrée `stdio`
lancée par `npx`/`uvx`, dans le seed de `maestro/agents/mcp_registry.py` et dans `core/mcp/*.json`
(17 entrées au 15/12/2026). Il classe chaque référence de paquet :

* **épinglée** : `nom@1.2.3`, ou `nom==1.2.3` pour `uvx` ;
* **flottante** : nom nu, `@latest`, étiquette, plage.

Une flottante qui n'est pas dans l'inventaire du test fait échouer la suite. Leur nombre est un
cliquet (`FLOATING_SHIPPED`, `tests/cliquet.py`) qui ne remonte jamais.

L'idée de classer les références sans rien exécuter vient de la skill `mcp-dependency-review` d'ECC
(Everything Claude Code). ECC n'est pas installé.

**Une version épinglée est une version vue tourner.** `scripts/mcp/probe_server.py` lance l'entrée
telle que le seed la déclare et envoie `initialize`, `notifications/initialized` puis `tools/list`.
Il ne lit aucun secret : chaque `${VAR}` vaut `probe-placeholder`. Les sondes du 15/12/2026 ont
tourné dans un conteneur jetable `node:22-bookworm-slim` (Node 22.24.0), la base de l'image du mode
isolé ([docs/17](./17-isolation-execution.md)) :

| Entrée | Paquet épinglé | Publié le | Le serveur dit | Outils |
|---|---|---|---|---|
| `gitlab` | `@zereight/mcp-gitlab@3.2.1` | 2026-12-15 | `zereight-gitlab-mcp-server` 3.2.1 | 27 |
| `slack`, et `core/mcp/devops.json` | `@modelcontextprotocol/server-slack@2025.4.25` | 2025-04-25 | `Slack MCP Server` 1.0.0 | 8 |
| `supabase` | `@supabase/mcp-server-supabase@0.21.0` | 2026-11-26 | `supabase` 0.21.0 | 37 |
| `context7` | `@upstash/context7-mcp@4.9.9` | 2026-12-10 | `Context7` 4.9.9 | 2 |
| `brave-search` | `@modelcontextprotocol/server-brave-search@0.6.2` | 2024-12-04 | `example-servers/brave-search` 0.1.0 | 2 |
| `tavily` | `tavily-mcp@0.2.22` | 2026-08-05 | `tavily-mcp` 0.2.22 | 5 |
| `exa` | `exa-mcp-server@3.5.2` | 2026-12-13 | `exa-search-server` 3.5.2 | 3 |
| `firecrawl` | `firecrawl-mcp@3.43.1` | 2026-12-10 | `firecrawl-fastmcp` 3.43.1 | 39 |
| `google-maps` | `@modelcontextprotocol/server-google-maps@0.6.2` | 2024-12-04 | `mcp-server/google-maps` 0.1.0 | 7 |
| `memory` | `@modelcontextprotocol/server-memory@2.2.3` | 2026-12-05 | `memory-server` 2.2.3 | 9 |
| `sequential-thinking` | `@modelcontextprotocol/server-sequential-thinking@2.2.1` | 2026-12-05 | `sequential-thinking-server` 2.2.1 | 1 |

Les deux entrées déjà figées avant ce ticket ne changent pas : `figma-pont`
(`cursor-talk-to-figma-mcp@0.3.5`) et `playwright` (`VERSION_PLAYWRIGHT_MCP`, #1313).

**Inventaire des flottantes**, avec leur raison :

* `fetch` (`uvx mcp-server-fetch`) : `uv` n'est installé ni sur ce poste ni dans l'image du mode
  isolé (node et python3 seulement). Aucune version n'a donc été vue tourner sur la vraie stack.
* `git` (`uvx mcp-server-git`) : même raison.
* `time` (`uvx mcp-server-time`) : même raison.

En mode isolé, ces trois entrées ne peuvent pas démarrer du tout, faute de `uvx` dans l'image. C'est
un constat, hors de ce ticket.

**Monter une version d'un cran** :

1. Changer la version dans le seed, ou dans `core/mcp/*.json`.
2. Jouer la sonde :
   `.venv/Scripts/python.exe scripts/mcp/probe_server.py <id> --docker node:22-bookworm-slim`.
3. Elle doit rendre `"ok": true`, avec le nom du serveur et ses outils.
4. Rejouer toutes les entrées figées d'un coup, par la suite opt-in, que la CI saute :
   `env MAESTRO_TESTS_MCP_PROBE=1 .venv/Scripts/python.exe -m pytest tests/test_mcp_pinning.py -k answers`.
   Jouée le 15/12/2026 : 13 passés, `figma-pont` et `playwright` compris, en 3 min 33 s.
5. Reporter la ligne au tableau ci-dessus, dans la même PR.

Une sonde qui échoue ne monte pas : on garde la version d'avant.

**Version ou empreinte ?** La question était ouverte sur le ticket. Elle se tranche pour la version.

* `npx` n'a aucune option pour vérifier une empreinte attendue. Il vérifie seulement le paquet reçu
  contre l'empreinte que le registre lui sert.
* Le registre npm interdit de réutiliser un couple nom + version, même après un retrait
  ([politique de retrait npm](https://docs.npmjs.com/policies/unpublish/)). Une version figée
  désigne donc toujours le même contenu. Au pire elle disparaît, et le lancement échoue sans rien
  cacher.
* Ce qu'une empreinte ajouterait, c'est une protection contre un registre compromis. Elle demande
  un installeur avec un fichier de verrouillage, et non `npx` : c'est un autre ticket, s'il se pose
  un jour.

**Limites connues :**

* La sonde prouve le démarrage et la liste des outils, avec un secret factice. Le chemin
  authentifié (un vrai appel à GitLab, Slack…) n'a pas été exercé.
* `@zereight/mcp-gitlab@3.2.1` a été publiée le jour même de l'épinglage. Figer une version ne la
  rend pas relue : cela garantit seulement que c'est toujours la même.
* Trois paquets sont marqués dépréciés sur npm : `server-slack`, `server-brave-search` et
  `server-google-maps`. Leur version figée est la dernière publiée, et le registre ne la changera
  plus. Les remplacer est une autre question.
* Une entrée **admise** depuis le registre officiel (#678) est figée à sa version d'admission par
  `mcp_traduction`. C'est une donnée d'installation, que cette suite ne lit pas.
