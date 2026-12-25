<!-- documentation: produit -->
# Auto-amélioration des playbooks — de l'échec consigné à la révision proposée (ticket #111)

**Version :** 0.1
Axe « auto-amélioration des playbooks » de la Phase 3
([roadmap](./06-roadmap.md)) : après un run qui a échoué, Maestro peut **proposer**
une version révisée du playbook de l'agent concerné. La proposition est un
**brouillon** — jamais appliquée sans une décision humaine. Cette page décrit la
boucle complète : ce qui la déclenche, ce qu'elle produit, comment on tranche, et
pourquoi elle n'est pas automatique.

> **Le principe en une phrase** : l'agent lit ses propres échecs et rédige une
> proposition ; **un humain décide** si elle devient la règle. Le moteur ne charge
> jamais un brouillon. Lots de livraison : #138 (stockage), #139 (analyse),
> #140 (UI), #137 (tests + cette page). Tests :
> [tests/test_auto_amelioration.py](../tests/test_auto_amelioration.py).

---

## 1. La boucle

```mermaid
flowchart LR
    R["Run en échec<br/>tâche « echec » + raison"] -->|"journal #8 → pont #46"| E["État Control Tower"]
    E -->|"POST /api/playbooks/{agent}/propositions<br/>(à la demande)"| A["Analyse<br/>couche fournisseur #32/#69"]
    A --> P["Proposition en brouillon<br/>provenance « proposition » + justification"]
    P -->|"Appliquer (UI)"| V["Version courante<br/>chargée à chaud #78"]
    P -->|"Rejeter (UI)"| X["Brouillon retiré<br/>version courante intacte"]
```

Cinq étapes, chacune traçable :

1. **Les échecs sont déjà là.** Un run consigne chaque tâche échouée avec sa
   raison (journal d'exécution #8), que le pont télémétrie → événements (#46)
   projette sur l'état de la Control Tower. L'analyse ne réinstrumente rien :
   elle relit `tache.statut` au statut `echec` pour l'agent visé
   (`echecs_du_run`). Aucun échec pour cet agent ⇒ rien à proposer (422).
2. **L'analyse est déclenchée à la demande** (§2) : elle confie à la couche
   d'abstraction fournisseur la rédaction d'une version révisée **intégrale** du
   playbook — pas un diff — à partir du playbook courant et de la liste des échecs.
   « Courant » veut dire : la version publiée s'il y en a une, **sinon le document du
   rôle** (`PLAYBOOK_DEFAUTS`, [docs/04 §1](./04-specifications-agents.md)) — voir §3.1.
3. **Le résultat est stocké en brouillon** (§3), à part de l'historique des
   versions, avec une justification qui référence les échecs analysés.
4. **L'UI affiche le brouillon** dans l'historique du playbook et le fait
   trancher au clic (§4).
5. **Appliquer** publie le contenu candidat comme version courante ; le moteur le
   charge **à chaud** dès la tâche suivante (#78), sans redémarrage.

## 2. Déclenchement : à la demande, jamais en fin de run

L'analyse est un **appel modèle de plus** : la déclencher automatiquement à chaque
run en échec ferait payer un run supplémentaire à chaque incident, y compris sur
les échecs qui n'ont rien à voir avec le playbook (fournisseur indisponible,
plafond de coût atteint, secret manquant). Elle est donc **explicitement
demandée**, agent par agent et run par run :

```bash
curl -X POST http://localhost:8000/api/playbooks/developpeur/propositions \
     -H 'Content-Type: application/json' \
     -d '{"run_id": "run-2026-07-22-abc"}'
```

| Réponse | Sens |
| --- | --- |
| `200` | proposition créée (métadonnées + justification + contenu candidat) |
| `404` | run inconnu, ou agent sans playbook |
| `422` | ce run n'a **aucun échec** consigné pour cet agent : rien à analyser |
| `502` | la génération a échoué (fournisseur en panne, réponse inexploitable) — **rien n'est stocké**, l'appel se rejoue sans conséquence |

L'analyse passe par la **couche d'abstraction fournisseur**, comme tout appel
modèle : le fournisseur est celui de la configuration (`MAESTRO_PROVIDER`, #32/#69
— [docs/14](./14-run-fournisseur-non-anthropic.md)) et le **modèle est celui de
l'agent analysé**. Il n'y a pas de « modèle d'auto-amélioration » à part : faire
tourner Maestro sur un endpoint non-Anthropic fait aussi analyser les échecs par
cet endpoint.

**Prudence sur le coût** — les réflexes :

- ne déclencher l'analyse **que sur un échec dont on soupçonne le playbook**
  (consigne manquante, étape oubliée, format non respecté) — pas sur une panne
  d'infrastructure ;
- une analyse = **un appel** par agent et par run ; deux agents en échec sur le
  même run, c'est deux appels, à décider séparément ;
- le prompt embarque le playbook courant intégral **et** la liste des échecs : le
  coût suit la taille du playbook, pas la durée du run ;
- cette dépense **n'entre pas au grand livre du run** qu'elle analyse : elle a lieu
  hors du moteur, côté API, après le run. Elle entre à celui du **projet**, sous le
  poste `fil` de Coûts & analytics (#1538,
  [docs/05 §2.5.0 bis](./05-interface-control-tower.md)), comme la réécriture
  assistée de l'éditeur (`POST /api/playbooks/{agent}/redaction`, #261).

### 2.1 Sur plusieurs runs : ce qui revient (#1776)

Un échec isolé peut être un accident ; un échec qui **revient** de run en run désigne le
playbook. Le même endpoint accepte `run_ids` à la place de `run_id` :

```bash
curl -X POST http://localhost:8000/api/playbooks/developpeur/propositions \
     -H 'Content-Type: application/json' \
     -d '{"run_ids": ["run-2026-12-01-abc", "run-2026-12-09-def"]}'
```

**La matière s'accumule déjà.** Les échecs de chaque run sont conservés par le journal durable,
sous leur run. L'analyse les reprend tous, chacun repéré par `run/tâche`
(`echecs_des_runs`).

**« Le même motif » se juge, il ne se reconnaît pas.**

* Un échec de tâche ne porte aucune cause typée : `Event.cause` ne vaut que pour l'arrêt d'un run
  (`causes.py`).
* Comparer les textes des motifs serait reconnaître une panne à son texte, ce que
  [docs/44](./44-decision-maestro-possede-ses-contrats.md) écarte.
* Le modèle **juge** donc, comme le veut [docs/41](./41-decision-maestro-juge-il-ne-bride-pas.md).
  Il déclare chaque problème récurrent sur une ligne
  `RECURRENCE: <le problème> | <run/tâche>, <run/tâche>`.
* L'**exécution vérifie** ce qu'il écrit. Une déclaration tient si chaque échec cité a été
  fourni et si ses échecs couvrent **au moins deux runs**. Sinon, elle est écartée et nommée.
* La justification stockée nomme chaque récurrence, ses runs et ses échecs, mot pour mot. Puis
  elle nomme les déclarations écartées. C'est ce que l'humain lit avant de trancher (§4).
* On ne garde pas de confiance chiffrée de 0,3 à 0,9, comme les « instincts » d'ECC qui ont
  inspiré ce lot. Ce serait un défaut arbitraire. On compte les preuves.

| Réponse | Sens |
| --- | --- |
| `200` | proposition créée ; sa justification cite les runs qui prouvent chaque récurrence |
| `404` | un des runs est inconnu |
| `422` | `run_id` et `run_ids` donnés ensemble (ou aucun), moins de deux runs portant un échec de l'agent, ou aucune récurrence déclarée qui tienne : **rien n'est stocké** |
| `502` | la génération a échoué — rien n'est stocké |

Un seul appel modèle, quel que soit le nombre de runs. Le prompt porte tous leurs échecs :
c'est la personne qui choisit les runs, et donc le coût.

## 3. Provenance : une proposition n'est pas une version

Le stockage versionné des playbooks (#76) reste **append-only** : chaque version
porte désormais une **provenance**.

| Provenance | Qui l'écrit | Chargée par le moteur ? |
| --- | --- | --- |
| `humain` | une publication ou une restauration depuis l'UI (#77), et **l'application d'une proposition** — c'est une personne qui l'endosse | **oui**, à chaud (#78) |
| `proposition` | l'analyse d'auto-amélioration (§2) | **jamais**, tant qu'elle n'est pas appliquée |

Le garde-fou n'est pas une convention d'affichage, il est **structurel** : les
brouillons vivent dans un sous-dossier `propositions/` avec leur propre
numérotation (`p0001.md` + sidecar de justification), **hors** de la numérotation
des versions (`v0001.md`). `lire()`/`versions()` — les seuls chemins que le moteur
emprunte — ne les voient pas. Une proposition en attente ne peut donc pas être
exécutée par erreur, même sur un agent qui n'a encore aucune version publiée : il
reste sur son playbook « du code ».

La **justification** stockée avec le brouillon commence par la liste des échecs
analysés (déterministe, écrite par Maestro), suivie du motif rédigé par le modèle.
Une proposition reste ainsi traçable à sa source même si le modèle a été laconique.

### 3.1 Une proposition est un document du même format que ce qu'elle remplace

Depuis #293/#295, le playbook d'un rôle est un **document Markdown structuré** — mission,
méthode, latitude, garde-fous, format de sortie ([docs/04 §1](./04-specifications-agents.md)).
Une proposition n'échappe pas à la règle : appliquée, elle **devient** ce document, celui que
le runtime outillé prend comme prompt système et que l'éditeur de l'UI rouvrira. Deux
conséquences pratiques :

- **la base révisée est le document, pas sa condensation** (#294). Un rôle a deux textes :
  le document livré avec le paquet (`PLAYBOOK_DEFAUTS`, ce que la fiche playbook affiche) et
  le prompt plus court que l'exécution **texte** du catalogue compose à côté. C'est le premier
  que l'analyse envoie au modèle. Réviser le second reviendrait à proposer la réécriture d'un
  texte que personne n'a sous les yeux, puis — au premier clic sur « Appliquer » — à remplacer
  le document structuré par une révision de sa condensation, structure perdue. Un **agent
  personnalisé** (#72) n'a pas de document livré : là, sa condensation *est* son playbook, et
  c'est elle qui sert de base ;
- **le cadre système le demande explicitement** : la consigne d'analyse impose une version
  révisée **complète**, « sans dénaturer son rôle ni ses garde-fous ». Rien ne le vérifie
  automatiquement — c'est la relecture avant application (§4) qui tient ce rôle, et c'est une
  raison de plus de déplier le contenu candidat avant de trancher.

## 4. Trancher depuis l'UI : appliquer ou rejeter

Les propositions apparaissent **en tête de l'historique** de l'éditeur de playbook
(page `/playbooks` de la Control Tower), visuellement distinctes des versions : cadre
coloré, étiquette de provenance, justification en clair, et un compteur
« N en attente » sur l'historique. « Voir » déplie le contenu candidat — on relit
avant de trancher.

| Action | Effet | Réversible ? |
| --- | --- | --- |
| **Appliquer** | le contenu candidat devient la **version courante** (nouvelle version, provenance `humain`) et le brouillon quitte la file d'attente | oui — l'historique est append-only : restaurer la version précédente republie l'ancienne ([EF-25](./00-cahier-des-charges.md)) |
| **Rejeter** | le brouillon disparaît ; **la version courante ne bouge pas** (aucune version publiée) | sans regret : une proposition se régénère à la demande depuis les échecs du run |

Aucune confirmation n'est demandée : les deux actions sont sans perte — appliquer
crée une version de plus (restaurable), rejeter n'écarte qu'un brouillon
reproductible. Une fois appliquée, la version est chargée à chaud : la **tâche
suivante** de cet agent s'exécute avec le nouveau playbook, sans redémarrer le
moteur ni les workers.

## 5. Ce que les tests garantissent

[tests/test_auto_amelioration.py](../tests/test_auto_amelioration.py) couvre la
boucle **sur fournisseurs factices** — aucun réseau, aucune clé :

- **bout en bout** : un run réel du moteur qui échoue → journal projeté sur l'état
  par le vrai pont (#46) → analyse déclenchée → proposition (provenance et
  justification liée à l'échec) → application → le **même moteur**, jamais
  reconstruit, exécute le playbook adopté à la tâche suivante (`playbook_version`
  tracée) ;
- **garde-fou** : une proposition en attente n'est ni dans l'historique des
  versions ni dans ce que le moteur charge — avec ou sans version publiée ;
- **rejet** : le brouillon disparaît, la version courante et son historique sont
  intacts, et une proposition rejetée n'est plus applicable (404) ;
- **sans effet de bord en cas d'échec** : fournisseur en panne ou réponse
  inexploitable ⇒ aucun brouillon écrit ;
- **la base révisée** (#294) : le document du rôle quand rien n'a été publié, la version
  courante dès qu'il y en a une, et le prompt du catalogue pour un agent personnalisé.

Le pendant côté **contenu** des playbooks est
[tests/test_playbooks_defaut.py](../tests/test_playbooks_defaut.py) : structure, tronc commun
sénior et garde-fous de chaque rôle — ce qu'une proposition appliquée ne doit pas faire perdre.

## 6. Limites connues (état du POC)

- **Le déclenchement n'a pas encore de bouton dans l'UI** : il passe par l'appel
  API du §2 (l'UI liste les propositions et les tranche). C'est cohérent avec la
  prudence sur le coût, mais c'est un manque d'ergonomie assumé.
- **Une proposition par appel, sans déduplication** : rappeler l'endpoint sur le
  même run empile un second brouillon. Les brouillons en trop se rejettent.
- **Aucune mesure d'efficacité** : rien ne vérifie qu'un playbook appliqué réduit
  effectivement les échecs suivants. Comparer les runs avant/après relève de la
  comptabilité par tâche (#57) et reste à faire. La voie est tracée, mais différée après la 1.0
  ([docs/06](./06-roadmap.md), section « Ce que Ruflo a que Maestro n'a pas », #1794) : rejouer
  au banc comparatif les mêmes briefs avant et après une révision appliquée, avec une règle de
  retrait écrite avant de jouer.
- **La récurrence est jugée, pas reconnue** (#1776, §2.1). Le code vérifie que chaque
  récurrence est citée sur deux runs et sur des échecs fournis. Il ne vérifie pas que ces échecs
  ont **la même cause** : c'est le jugement du modèle, que la personne relit avant de trancher.
  Aucune mesure ne dit encore combien de récurrences déclarées sont justes.
- **Les runs se choisissent à la main** : rien ne propose de lui-même les runs où un agent
  a échoué, et l'UI n'a pas de bouton pour la voie multi-runs, pas plus que pour l'autre.
