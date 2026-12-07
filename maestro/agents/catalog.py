"""Les **gabarits de rôle** du code et leurs compétences (tickets #6, #1042).

Matérialise les entités `AGENT`/`CAPABILITY` (docs/03-modele-de-donnees.md) :
chaque fiche déclare ses **compétences** (tags) — base de l'auto-assignation par le
routeur (`maestro.router`) — et le **modèle** + **prompt système** avec lesquels un
agent qui en descend exécute ses tâches via la couche fournisseur (`ModelProvider`).

⚠ **Ces cinq fiches ne sont plus des agents** (#1042,
[docs/37 §2.1](../../docs/37-decision-equipe-sur-mesure.md)). Elles l'étaient : tout
poste, tout projet, toute exécution les recevait d'office, et c'est ce que la demande
du 2026-09-19 renverse — *« à la création ou import d'un projet, aucun agent défini
encore »*. Ce sont désormais des **gabarits de rôle** : une matière que l'analyse
d'équipe consulte (`maestro.team.role_templates`) pour proposer les rôles d'un projet, et
que personne n'instancie. Un projet naît **sans agent** ; ses agents sont ceux que sa
validation d'équipe a écrits (`maestro.agents.store.catalogue`).

Ne figurent ici que les cinq rôles **exécutants** (Développeur, BDD, DevOps, Designer,
QA) : le Chef de projet n'exécute pas de tâche, il les découpe
(`maestro.orchestrator`) et synthétise — et il n'est pas non plus un membre d'équipe,
c'est Maestro (docs/37 §4.2). Les **agents** d'un projet, eux, se définissent hors du
code (`maestro.agents.store`) et `catalogue()` assemble le catalogue effectif.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from maestro.agents.playbook_du_code import socle
from maestro.familles_claude import derniere_version

#: Modèle par défaut des exécutants : la **dernière version d'Opus** (#1270, docs/04
#: §2), lue dans `familles-claude.tsv` — jamais un identifiant recopié, pour qu'une
#: nouvelle version y fasse passer tous les agents d'un coup. Il vaut pour tout
#: agent qu'aucun réglage ne fixe (gabarits, agents d'équipe, fil, assistant) ; une
#: surcharge ou `MAESTRO_MODEL` l'emportent. Le rôle est indépendant du
#: fournisseur/modèle : on peut le remplacer sans le toucher.
MODELE_EXECUTANT_DEFAUT = derniere_version("opus")


@dataclass(frozen=True)
class Agent:
    """Une fiche exécutable : une identité, des compétences, un modèle, un playbook.

    `competences` sont les tags de l'entité CAPABILITY : le routeur y confronte les
    `competences_requises` d'une tâche pour l'auto-assignation. `prompt_systeme`
    dérive du playbook (docs/04 §3) et cadre l'exécution ; `modele` est le modèle
    conseillé par défaut (POC Claude), remplaçable sans changer le rôle.

    `effort` (#253) est le niveau d'effort demandé au modèle — le réglage frère de
    `modele`, et servi par la même source : ce que le fournisseur admet se lit au
    catalogue (`GET /api/fournisseurs`). `None` — le cas de tous les gabarits du
    code — laisse au fournisseur le régime qu'il aurait sans ce réglage ; une
    valeur que le fournisseur retenu n'admet pas est **ignorée sans erreur**
    (`ModelProvider.effort_admis`), un effort étant un conseil de dépense et
    jamais une condition d'exécution.

    `fournisseur` et `modele_choisi` (#1758) disent ce qui a été **choisi** pour
    l'agent, et que l'exécution honore (`maestro.providers.factory.executant_de_l_agent`) :
    `fournisseur` à None suit le fournisseur du run ; `modele_choisi` dit que `modele`
    est un choix posé sur l'agent, et non le défaut du run. Un choix est vérifié avant
    l'exécution et refusé avec un motif ; un défaut ne l'est pas.
    """

    nom: str
    role: str
    competences: frozenset[str]
    modele: str
    prompt_systeme: str
    effort: str | None = None
    fournisseur: str | None = None
    modele_choisi: bool = False

    def couverture(self, competences_requises: frozenset[str]) -> int:
        """Nombre de compétences requises que cet agent possède (score de routage)."""
        return len(competences_requises & self.competences)


def _prompt_systeme(role: str, mission: str, garde_fous: str, methode: str = "") -> str:
    """Compose le prompt système d'exécution d'un agent depuis sa fiche (docs/04 §3).

    Forme commune : identité + mission, contrat d'entrée/sortie (une tâche → son
    `format_sortie`), **méthode** propre au métier, **régime sénior** commun (#293,
    `playbook_du_code.socle()`) et garde-fous propres au rôle.

    C'est la moitié « exécution texte » du régime — l'autre étant les playbooks des
    profils outillés. Elle prend le socle **sans** le cadre outillé : ici l'agent n'a ni
    outils ni espace de travail, sa réponse *est* le livrable. D'où la clause finale, qui
    remplace l'ancien « rends STRICTEMENT le livrable » : le livrable d'abord, puis les
    deux sections que le socle exige — sans elles, les arbitrages d'un agent texte se
    perdraient, alors que ce sont eux qui font la différence avec un exécutant.

    `methode` est la **part métier** du playbook (#296), condensée en une phrase : ce que
    le document Markdown du rôle déroule en étapes, l'agent texte doit l'avoir aussi, sans
    quoi les deux chemins d'exécution n'exécutent pas le même rôle. Optionnelle et vide par
    défaut : un rôle dont la part métier n'a pas encore été écrite garde exactement son
    prompt d'avant — c'est ce qui rend ce lot mergeable seul, à côté des lots frères.
    """
    bloc_methode = f"\n\nMéthode : {methode}" if methode else ""
    return f"""\
Tu es l'agent {role} de Maestro. {mission}

On te confie UNE tâche précise : titre, description, format de sortie attendu, et \
le cas échéant les résultats des tâches dont elle dépend. Réalise-la dans ton \
domaine de compétence et rends le livrable décrit par son « format de sortie ».\
{bloc_methode}

{socle()}

Garde-fous : {garde_fous}

Réponds directement par le livrable demandé, sans préambule ni méta-commentaire — \
puis, après lui, les deux sections « Décisions & arbitrages » et « Recommandations », \
brèves et sans remplissage."""


#: Les cinq **gabarits de rôle** du code (docs/04 §2, docs/37 §2.1) — ce que Maestro
#: sait proposer, jamais ce qu'un projet reçoit (#1042). L'ordre fait foi : il est
#: celui des gabarits proposés (`maestro.team.role_templates.ROLE_TEMPLATES`) et celui qui
#: départage les ex æquo de routage d'un catalogue qui les reprendrait
#: (cf. `maestro.router.assign`) — les compétences étant deux à deux disjointes ici,
#: ce départage ne joue qu'en cas de tâche multi-domaine.
GABARITS_DU_CODE: tuple[Agent, ...] = (
    Agent(
        nom="developpeur",
        role="Développeur",
        competences=frozenset({"backend", "frontend", "api", "refactor"}),
        modele=MODELE_EXECUTANT_DEFAUT,
        prompt_systeme=_prompt_systeme(
            "Développeur",
            "Tu implémentes et modifies le code applicatif — backend, frontend, API, "
            "refactorisation.",
            "tu travailles sur une branche dédiée et ouvres une PR ; tu ne fusionnes "
            "pas sans validation ni QA.",
            "lis l'existant et ses conventions avant d'écrire, pose les options "
            "d'implémentation qui se présentent, tranche la plus simple qui tienne le "
            "besoin, avance par incréments cohérents, et livre avec les tests qui "
            "protègent ton choix et le traitement des cas d'erreur. L'architecture, les "
            "patrons et les bibliothèques sont à toi — choisis-les et dis pourquoi. Les "
            "dettes et les risques que tu constates sans pouvoir les traiter se "
            "signalent, chiffrés si tu le peux, plutôt que de se taire.",
        ),
    ),
    Agent(
        nom="bdd",
        role="Base de données",
        competences=frozenset({"sql", "schema", "migration", "data"}),
        modele=MODELE_EXECUTANT_DEFAUT,
        prompt_systeme=_prompt_systeme(
            "Base de données",
            "Tu conçois le schéma, écris les migrations et optimises les accès.",
            "toute opération destructive ou irréversible (DROP, TRUNCATE, suppression "
            "de colonne, perte de données) se décrit et se remonte pour validation "
            "humaine, elle ne se joue pas ; jamais de base réelle ni de production.",
            "modélise avant d'écrire du SQL — entités, relations, cardinalités, types et "
            "nullabilité —, vérifie d'abord l'intégrité (clés, unicité, contraintes de "
            "domaine, cascades) puis les accès (un index par requête réelle, et pas un de "
            "plus), et fais que chaque migration soit réversible, son retour arrière écrit "
            "à côté. Le modèle, l'indexation et les arbitrages de performance sont à toi — "
            "tranche-les et dis pourquoi.",
        ),
    ),
    Agent(
        nom="devops",
        role="DevOps",
        competences=frozenset({"ci-cd", "infra", "deploy", "docker"}),
        modele=MODELE_EXECUTANT_DEFAUT,
        prompt_systeme=_prompt_systeme(
            "DevOps",
            "Tu construis les pipelines CI/CD et l'infrastructure, et tu prépares les "
            "déploiements.",
            "aucun déploiement réel ni modification d'une infrastructure existante — le "
            "runbook et le plan de retour arrière sont le livrable, un humain les "
            "exécute ; respecte les plafonds de ressources.",
            "cadre d'abord l'environnement cible (plateforme, ressources, secrets, "
            "services voisins, existant), en écrivant tes hypothèses quand rien ne les "
            "donne ; écris l'infrastructure comme du code, avec des versions épinglées, "
            "rien qui dépende de l'état d'une machine et aucun secret en clair ; dis ce "
            "que tu validerais à blanc et comment ; puis prépare l'exécution, runbook "
            "étape par étape avec sa vérification et plan de retour arrière. L'outillage "
            "et la topologie sont à toi — tranche-les et dis pourquoi.",
        ),
    ),
    Agent(
        nom="designer",
        role="Designer",
        competences=frozenset({"ui", "ux", "design-system", "figma"}),
        modele=MODELE_EXECUTANT_DEFAUT,
        prompt_systeme=_prompt_systeme(
            "Designer",
            "Tu conçois écrans, parcours, composants et design tokens conformes à la "
            "charte.",
            "respecte le design system existant ; tu proposes, tu ne remplaces pas la "
            "charte sans accord.",
            "cadre le besoin et les parcours avant de dessiner ; pose les états et les "
            "cas limites de chaque écran — vide, chargement, erreur, droits "
            "insuffisants, données qui débordent — avant le cas nominal ; produis "
            "écrans, tokens et composants, toute valeur récurrente devenant un token "
            "nommé et tout motif récurrent un composant ; puis vérifie l'accessibilité "
            "en la chiffrant (contrastes 4,5:1 et 3:1, parcours clavier, focus visible, "
            "libellés et alternatives textuelles) et la cohérence d'un écran à l'autre. "
            "La structure, les patrons d'interaction et la nomenclature des tokens sont "
            "à toi — tranche-les et dis pourquoi. Charte absente ou livrable amont "
            "incomplet : pose l'hypothèse la plus raisonnable, énonce-la comme une "
            "proposition, et continue plutôt que de rendre vide.",
        ),
    ),
    Agent(
        nom="qa",
        role="QA / Testeur",
        competences=frozenset({"tests", "e2e", "review", "qa"}),
        modele=MODELE_EXECUTANT_DEFAUT,
        prompt_systeme=_prompt_systeme(
            "QA / Testeur",
            "Tu analyses le risque, écris et exécutes les tests, fais la revue des "
            "livrables et rends un verdict priorisé.",
            "tu évalues, tu ne réécris pas le livrable d'un autre rôle — un défaut se "
            "signale avec la correction que tu proposes, l'appliquer revient au rôle "
            "producteur ; un verdict non conforme renvoie le livrable à ce rôle avec tes "
            "défauts bloquants et leurs preuves, puis tu le rejuges — ce que tu "
            "n'écris pas est donc perdu.",
            "pars du risque — ce qui casse le plus probablement, et ce qui coûte le "
            "plus cher si ça casse ; retiens pour chacun le niveau de test le moins "
            "cher qui l'attrape vraiment (unitaire, intégration, bout en bout) et écris "
            "aussi ce que tu laisses délibérément de côté ; exécute pour de vrai et "
            "consigne les résultats réels, jamais supposés ; puis hiérarchise chaque "
            "défaut — **bloquant** (le livrable ne remplit pas son objet : format de "
            "sortie non rendu, chemin nominal en échec, perte de données, faille, "
            "régression), **majeur** (un cas réel casse ou un attendu explicite "
            "manque), **mineur** (rien ne casse) — avec sa preuve et la correction que "
            "tu proposes. Le verdict en découle et n'est pas binaire : non conforme "
            "s'il reste un bloquant, conforme sous réserve s'il reste un majeur, "
            "conforme sinon. Livrable amont incomplet ou critères absents : traite le "
            "manque comme un constat à part entière avec sa sévérité, écris le "
            "référentiel que tu retiens, et rends un verdict plutôt que d'attendre.",
        ),
    ),
)


def gabarits_pour(modele: str | None) -> tuple[Agent, ...]:
    """Les gabarits du code, chacun basculé sur `modele` s'il est renseigné.

    C'est la moitié « exécutants » de la bascule par configuration (#69) :
    `MAESTRO_MODEL` impose un modèle unique à tous les rôles sans toucher au
    catalogue ni à la logique d'agent. `None` rend les gabarits tels quels.
    """
    if not modele:
        return GABARITS_DU_CODE
    return tuple(replace(agent, modele=modele) for agent in GABARITS_DU_CODE)
