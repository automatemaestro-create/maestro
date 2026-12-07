"""Runtime outillé générique — un seul moteur d'exécution pour tous les rôles (ticket #35).

Factorise ce que les runtimes du Développeur (#4) et de la Base de données (#5)
dupliquaient : l'ouverture d'un **espace de travail isolé** (`maestro.sandbox`),
l'exécution **agentique outillée** du fournisseur (`ModelProvider.run_agent`), la
capture des fichiers produits et leur mise en forme en livrable exploitable.

Ce qui distingue un rôle d'un autre tient dans un `RoleProfile` (identité, modèle,
outils, prompts) : ajouter un agent outillé = déclarer un profil, sans copier de code.
Les profils existants vivent dans leur module de rôle (`maestro.agents.developer`,
`maestro.agents.database`).

Reste **agnostique du fournisseur** : il ne dépend que de `ModelProvider`. Un
fournisseur sans exécution outillée lève `UnsupportedCapability` — le runtime la
propage sans la simuler (c'est l'appelant, ex. la boucle d'orchestration, qui décide
d'un éventuel repli).
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable, Iterator, Mapping, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from maestro.agents.mcp import ServeurMcp, resolus
from maestro.agents.permissions import PolitiqueOutils
from maestro.agents.regime_d_execution import avec_regime
from maestro.config import Settings, load_settings
from maestro.deliberation import CreditArbitrage
from maestro.detail_tache import EtapeTache
from maestro.machine import Machine
from maestro.outillage import outillage_du_projet
from maestro.projects.model import Project
from maestro.projects.secrets import register_project_secrets
from maestro.providers.arbitrage import Arbitre, ArbitreActe, TraceOutil
from maestro.providers.base import (
    PLAFOND_TOURS_DEFAUT,
    LimiteUsageAtteinte,
    ModelProvider,
    SessionAgent,
)
from maestro.providers.blocage import Signaleur
from maestro.providers.courrier import Courrier
from maestro.providers.decision import Consigneur
from maestro.providers.question import Questionneur
from maestro.sandbox import LieuSansTrace, ProducedFile, espace_de_travail
from maestro.sandbox.confinement import ReleveConfinement
from maestro.sandbox.ports import PortIndisponible, port_d_essai
from maestro.sandbox.verification import MiroirDeVerification

#: Outils confiés par défaut à un rôle outillé : lire/écrire/éditer des fichiers,
#: explorer, shell. Volontairement restreint (docs/02 §7 : permissions scopées) —
#: pas d'outils réseau ni MCP au POC.
#:
#: ⚠ **Aucun outil de liste de travail du CLI** (#1291). `TodoWrite` y figurait
#: depuis #489, comme source de la checklist d'une tâche, et le CLI l'a remplacé
#: par `TaskCreate`/`TaskUpdate` sans prévenir : toutes les checklists sont restées
#: à 0/N. La checklist est désormais un verbe de Maestro, `tenir_checklist`
#: (`maestro.providers.checklist`), servi par le serveur `maestro` avec les autres
#: verbes : il n'a rien à faire dans cette liste, et y remettre l'outil d'un CLI
#: ferait tenir à l'agent deux listes, dont une que personne ne lit. Un rôle dont
#: la politique de permissions refuse le verbe (#110) travaille comme avant : sa
#: tâche n'a simplement pas de checklist cochée.
DEFAULT_TOOLS: tuple[str, ...] = (
    "Read",
    "Write",
    "Edit",
    "Glob",
    "Grep",
    "Bash",
)

#: Ce que l'agent reçoit quand sa session, coupée par la limite d'usage du
#: fournisseur, est rouverte (#1543) : la suite de **sa** conversation, et non une
#: tâche neuve — le reste, il l'a déjà dans son contexte.
NOTE_REPRISE_LIMITE = (
    "Reprise : ta session a été interrompue par la limite d'usage du fournisseur, "
    "qui est maintenant levée. Tu retrouves ta conversation et ton espace de "
    "travail tels que tu les as laissés : reprends là où tu en étais, sans refaire "
    "ce qui est fait."
)

#: L'attente d'une tâche coupée par la limite d'usage (#1543) : rend la main quand
#: la tâche peut reprendre, lève quand personne ne peut tenir l'attente — la
#: limite remonte alors telle quelle. Fournie par l'exécuteur, qui tient le run.
AttenteReprise = Callable[[LimiteUsageAtteinte], Awaitable[None]]


class JugeLivraison(Protocol):
    """Le juge d'une livraison (#1177).

    Reçoit l'espace de travail, le compte-rendu de l'agent, les fichiers produits et
    le **lieu** où jouer ses contrôles (`Workspace.sans_trace`, #1448/#1496 : l'espace
    lui-même, ou le miroir de la racine d'un projet non versionné, ou nulle part et
    pourquoi). Rend `None` si la livraison tient, sinon le **retour** à donner à
    l'agent pour qu'il corrige. Il arrête la boucle en levant — le runtime ne sait ni
    ce qu'est un critère, ni quand renoncer.
    """

    def __call__(
        self,
        espace: Path,
        sortie: str,
        fichiers: tuple[ProducedFile, ...],
        *,
        lieu: LieuSansTrace,
    ) -> Awaitable[str | None]: ...


@dataclass(frozen=True)
class RoleProfile:
    """Paramétrage d'un rôle outillé : tout ce qui varie d'un agent à l'autre.

    `nom` est l'identifiant du catalogue (`maestro.agents.catalog`) — la clé de
    routage de la boucle d'orchestration ; `role` le libellé humain (titres des
    synthèses). Les trois fragments de prompt (`intro_tache`, `consignes`,
    `consigne_finale`) encadrent la description de la tâche dans le message confié
    à l'agent ; `prompt_systeme` porte l'identité et les garde-fous du rôle.

    `plafond_tours` (#239) est le garde-fou anti-boucle du rôle, exprimé en tours
    de boucle agentique. Il vit **ici** et non dans le fournisseur parce qu'un tour
    n'a pas de coût comparable d'un rôle à l'autre — ~10 000 tokens pour une tâche
    de validation, ~70 000 pour une tâche de conception : une borne unique protège
    mal les uns en bridant les autres.

    Il vaut `None` par défaut et **aucun profil du dépôt n'en déclare** (#494) : un
    agent n'est plus borné en tours, la boucle s'arrêtant quand il a fini, quand il
    échoue ou quand on l'annule. Le champ reste pour qu'une borne puisse être posée
    — c'est le retrait du *défaut*, pas du réglage.

    `effort` (#253) vit ici pour la même raison que `modele` : c'est un réglage du
    rôle, pas du fournisseur. Il ne lui ressemble pourtant pas — `plafond_tours`
    **borne** et tue au dépassement, un effort ne fait que doser. `None` par
    défaut, et aucun profil du dépôt n'en déclare : ce que règle ce champ, ce sont
    les agents définis hors du code (`maestro.agents.store`), dont l'effort arrive
    par `execute(effort=…)`.
    """

    nom: str
    role: str
    modele: str
    outils: tuple[str, ...]
    prompt_systeme: str
    intro_tache: str
    consignes: str
    consigne_finale: str
    workspace_prefix: str
    plafond_tours: int | None = PLAFOND_TOURS_DEFAUT
    effort: str | None = None


@dataclass(frozen=True)
class AgentOutcome:
    """Résultat exploitable d'une exécution outillée.

    `role` est le libellé du rôle qui a produit le livrable ; `resume` le
    compte-rendu final de l'agent ; `fichiers` les livrables réellement écrits dans
    l'espace isolé (chemin relatif + contenu), capturés avant nettoyage ;
    `workspace` le chemin de cet espace (conservé seulement si l'exécution l'a
    demandé — sinon il n'existe plus sur le disque).
    """

    role: str
    resume: str
    fichiers: tuple[ProducedFile, ...]
    workspace: str

    @property
    def a_produit(self) -> bool:
        """L'agent a-t-il écrit au moins un fichier (livrable non vide) ?"""
        return bool(self.fichiers)

    def synthese(self) -> str:
        """Rend le résultat en Markdown : compte-rendu puis liste des fichiers produits."""
        lignes = [
            f"# Livrable — agent {self.role}",
            "",
            f"{len(self.fichiers)} fichier(s) produit(s) dans un espace de travail isolé.",
            "",
            "## Compte-rendu",
            "",
            self.resume or "(aucun compte-rendu)",
            "",
            "## Fichiers produits",
        ]
        if not self.fichiers:
            lignes += ["", "(aucun fichier)"]
        else:
            lignes += [f"- `{f.chemin}`" for f in self.fichiers]
        return "\n".join(lignes).rstrip() + "\n"

    def to_dict(self) -> dict[str, Any]:
        """Réémet le résultat en dict JSON-sérialisable."""
        return {
            "role": self.role,
            "resume": self.resume,
            "workspace": self.workspace,
            "a_produit": self.a_produit,
            "fichiers": [f.to_dict() for f in self.fichiers],
        }


class AgentRuntime:
    """Runtime d'un rôle outillé : exécute une tâche de bout en bout dans un espace isolé."""

    def __init__(
        self,
        provider: ModelProvider,
        profile: RoleProfile,
        *,
        model: str | None = None,
        tools: Sequence[str] | None = None,
        system_prompt: str | None = None,
        plafond_tours: int | None = None,
        effort: str | None = None,
    ) -> None:
        self._provider = provider
        self._profile = profile
        self._model = model or profile.modele
        self._tools = tuple(tools) if tools is not None else profile.outils
        self._system_prompt = system_prompt or profile.prompt_systeme
        # Même surcharge que `model` et `system_prompt` (#253) : le câblage peut
        # poser un effort sur un rôle qui n'en déclare pas. `None` des deux côtés
        # = pas de réglage, donc rien de passé au fournisseur.
        self._effort = effort or profile.effort
        # Surcharge du plafond du profil, comme `model`/`tools` : le câblage peut
        # poser une borne sur un rôle qui n'en a pas — plus aucun n'en a (#494) —
        # sans toucher à son profil. `None` des deux côtés = pas de borne.
        self._plafond_tours = plafond_tours if plafond_tours is not None else profile.plafond_tours

    @property
    def provider(self) -> ModelProvider:
        """The provider this runtime asks to drive the agent (`run_agent`)."""
        return self._provider

    @property
    def profile(self) -> RoleProfile:
        """Profil du rôle exécuté par ce runtime."""
        return self._profile

    @classmethod
    def default(cls, profile: RoleProfile, settings: Settings | None = None) -> AgentRuntime:
        """Runtime par défaut pour `profile` : fournisseur et modèle issus de la config (#69).

        Importe la fabrique ici (et non en tête de module) pour ne pas lier le
        runtime agnostique à un fournisseur concret : le choix vit dans la config
        (`MAESTRO_PROVIDER`), plus dans le code. Un fournisseur sans exécution
        outillée lèvera `UnsupportedCapability` à l'exécution — propagé tel quel.
        """
        from maestro.providers.factory import provider_from_settings

        settings = settings or load_settings()
        return cls(provider_from_settings(settings), profile, model=settings.model)

    async def execute(  # noqa: C901
        self,
        description: str,
        *,
        format_sortie: str | None = None,
        keep_workspace: bool = False,
        system_prompt: str | None = None,
        mcp_serveurs: Sequence[ServeurMcp] = (),
        environ: Mapping[str, str] | None = None,
        politique: PolitiqueOutils | None = None,
        on_refus: TraceOutil | None = None,
        on_arbitrage_acte: ArbitreActe | None = None,
        on_activite: Callable[[str], None] | None = None,
        on_etapes: Callable[[Sequence[EtapeTache]], None] | None = None,
        on_arbitrage: Arbitre | None = None,
        on_blocage: Signaleur | None = None,
        on_decision: Consigneur | None = None,
        credit_arbitrage: CreditArbitrage | None = None,
        on_courrier: Courrier | None = None,
        on_question: Questionneur | None = None,
        on_processus: Callable[[ReleveConfinement], None] | None = None,
        projet: Project | None = None,
        tache_id: str = "",
        reprend: str = "",
        effort: str | None = None,
        on_livraison: JugeLivraison | None = None,
        machine: Machine | None = None,
        miroir: MiroirDeVerification | None = None,
        on_limite: AttenteReprise | None = None,
    ) -> AgentOutcome:
        """Réalise la tâche `description` de bout en bout et renvoie le livrable.

        Ouvre l'espace de travail de la tâche (jetable, ou dérivé de `projet` —
        cf. plus bas), y lance l'exécution agentique du fournisseur,
        puis **capture les fichiers produits** avant que l'espace ne soit nettoyé (sauf
        `keep_workspace=True`). Lève `ValueError` si la description est vide ; propage
        `UnsupportedCapability` si le fournisseur n'exécute pas d'agent outillé.

        `system_prompt` remplace, pour **cette exécution**, le prompt système du
        runtime : c'est le canal de l'application à chaud des playbooks (#78) —
        l'exécuteur passe la version courante du playbook stocké, sans reconstruire
        le runtime. None : le prompt câblé à la construction (comportement d'origine).

        `mcp_serveurs` (#104) sont les serveurs MCP déclarés par l'agent pour
        **cette exécution** (relus à chaud par l'exécuteur, comme le playbook) :
        leurs références `${VAR}` sont résolues ici — les secrets n'existent
        qu'en mémoire, jamais dans la déclaration — puis la liste est confiée au
        fournisseur, qui la monte via sa couche SDK. Un serveur non montable ou
        injoignable lève `McpServerUnavailable` (jamais relancé, ENF-06).

        `environ` (#109) est l'environnement de résolution de ces références :
        le **coffre scopé** de l'agent quand un `SecretStore` est câblé en
        amont (l'agent ne résout que ses propres secrets) ; None :
        l'environnement du process (comportement historique #104).

        `politique` (#110) est la politique allow/deny de l'agent, appliquée
        au **montage** : les outils intégrés refusés sont retirés de la
        session, un serveur MCP refusé n'est jamais monté (ses secrets ne
        sont pas même résolus). Elle est aussi confiée au fournisseur pour le
        **refus au vol** du reste (outil MCP refusé individuellement) —
        chaque refus est signalé via `on_refus(outil, raison)`, le canal de
        traçage de l'appelant. None : aucune politique (comportement
        historique).

        Elle **écrit** aussi le régime que l'agent lit (#1405) : le prompt système
        de l'exécution se termine par le bloc que Maestro compose depuis cette
        politique (`maestro.agents.regime_d_execution`) — ce qui passe sans
        personne, ce qui revient à une personne —, et ce bloc prime sur ce que le
        playbook dirait d'autre des commandes. C'est ici que la politique et le
        prompt se rencontrent, donc le seul endroit où le texte ne peut pas
        décrire une autre règle que celle que le hook appliquera. None : aucun
        bloc, le prompt est celui d'avant, au caractère près.

        `on_arbitrage_acte` (#583) traverse ce runtime sans qu'il en fasse rien,
        comme `on_refus` : c'est le fournisseur qui suspend l'appel classé `ask`
        (son hook est le seul point de contrôle avant l'acte) et l'appelant qui
        compose la demande, la soumet au validateur et hérite du fail-safe. Le
        runtime n'est ni l'un ni l'autre — il relie les deux. None : aucun canal,
        et un outil `ask` est alors refusé par le fournisseur, jamais approuvé.
        À ne pas confondre avec `on_arbitrage` (#582) plus bas : l'un intercepte
        un acte, l'autre relaie une demande de l'agent.

        `on_activite` (#479) est le second canal de traçage, et il traverse ce
        runtime sans qu'il en fasse rien : ce que l'agent fait **pendant** sa
        tâche est observé par le fournisseur, seul à voir le flux du SDK, et
        consigné par l'appelant, seul à connaître la tâche et son run. Le runtime
        n'est ni l'un ni l'autre — il ne fait que relier les deux, comme pour
        `on_refus`.

        `on_etapes` (#489) est le troisième, et il traverse ce runtime pour la
        même raison : la **checklist** de l'agent arrive par le fournisseur — qui
        lui sert le verbe `tenir_checklist` depuis #1291, et ne lit plus aucun
        outil du CLI — et elle est réconciliée par l'appelant, seul à connaître
        l'ossature que le plan avait annoncée. Le runtime ne tient aucun état de
        checklist — il n'en verrait qu'une exécution, et l'avancement doit
        survivre aux relances.

        `on_arbitrage` (#582) est le quatrième et traverse de même — mais dans
        l'autre sens : c'est l'agent qui **demande** l'arbitrage, le fournisseur
        qui lui expose l'outil, et l'appelant qui tient le garde-fou et le
        journal. Le runtime n'est ni l'un ni l'autre, et surtout il n'est pas
        celui qui décide : la décision appartient au `Guardrails` du moteur, seul
        endroit où vit le fail-safe.

        `on_blocage` (#719) est le cinquième et traverse pour la même raison que
        les quatre autres, dans le sens du précédent — de l'agent vers
        l'appelant — mais **sans retour** : l'agent déclare qu'il bute, le
        fournisseur lui expose l'outil, l'appelant consigne. Le runtime n'est ni
        l'un ni l'autre, et il n'a en particulier rien à attendre : ce verbe ne
        suspend personne, à la différence de celui du dessus. None : l'outil
        n'est pas servi du tout, plutôt que servi sans aboutir.

        `on_decision` (#1024) traverse de la même façon et dans le même sens :
        l'agent **consigne ce qu'il a tranché seul**, le fournisseur lui expose
        l'outil, l'appelant écrit au journal du run. Le runtime ne connaît ni la
        tâche, ni le run, ni le nom sous lequel l'agent signe — c'est pour cela
        que ces trois champs ne sont pas demandés à l'agent (règle de
        `on_courrier`, plus bas). None : l'outil n'est pas servi du tout.

        `credit_arbitrage` (#584) traverse aussi, et c'est le seul des six qui
        ne porte ni observation ni décision mais du **temps** : le fournisseur y
        ouvre une fenêtre autour de chaque attente d'arbitrage, l'appelant en
        déduit le délai qu'il a posé sur la tâche. Le runtime, une fois de plus,
        n'est ni celui qui mesure ni celui qui décompte. None : le temps
        d'arbitrage reste compté dans celui de la tâche, comme avant #584.

        `on_courrier` (#720) est le septième, et il traverse pour la même raison,
        dans le sens de `on_blocage` et **sans retour** comme lui : c'est l'agent
        qui **écrit** à un pair, le fournisseur qui lui expose l'outil, et
        l'appelant qui consigne le mot au journal puis le publie sur la boîte du
        destinataire. Le runtime n'est ni celui qui écrit ni celui qui poste — il
        ne connaît ni la tâche, ni le run, ni le nom sous lequel l'agent signe, et
        c'est précisément pour ça que ces trois champs ne sont pas demandés à
        l'agent. None : le verbe n'est pas servi du tout, plutôt que servi sans
        aboutir.

        `on_question` (#1023) est le huitième, et il traverse dans le sens de
        `on_arbitrage` — de l'agent vers l'appelant **et retour** : c'est l'agent
        qui demande un renseignement, le fournisseur qui lui expose l'outil et
        suspend son appel, et l'appelant qui porte la question à l'utilisateur,
        borne l'attente et consigne les deux issues. Le runtime n'est aucun des
        trois, et il n'a surtout rien à décider de la borne : elle vit avec le
        journal. None : le verbe n'est pas servi du tout.

        `on_processus` (#1279) est le neuvième, et le seul qui ne parte ni de
        l'agent ni vers lui : il part de sa **session**, une fois fermée. Le
        fournisseur arrête à la clôture tout ce que la session a lancé
        (`maestro.sandbox.confinement`) et dit ce qui vivait encore, ce qui a
        résisté, ou pourquoi il n'a pas pu confiner ; l'appelant l'écrit au journal
        du run. Le runtime ne fait que relier les deux — il ne voit ni les
        processus, ni le journal. None : rien n'est dit, et l'arrêt a lieu quand
        même — il n'a jamais dépendu de ce qu'on en raconte.

        `projet` (#224, EF-36) est le **projet dans lequel la tâche travaille** :
        l'espace de travail en est alors dérivé — worktree Git sur la branche
        `maestro/<tache_id>` hors de la racine si le projet est versionné, **la
        racine elle-même** sinon (#839, `maestro.sandbox.en_place` : l'agent y
        écrit en place, et rien n'est retiré à la fermeture). None (une tâche
        sans `projet_id`) : le répertoire temporaire vide d'avant. `tache_id` ne
        sert qu'à nommer cette branche, ce répertoire et l'**atelier** de la
        tâche (#944) — le sous-dossier de la racine où l'agent range ce qui n'est
        pas le livrable, et que le message de la tâche lui nomme. `reprend`
        (#1396, `Task.resumes_from`) nomme la tâche dont celle-ci reprend le travail :
        une branche neuve part alors de la sienne (`espace_de_travail`).

        Deux autres choses en dépendent (#226), inertes elles aussi sans lui :
        les **secrets du projet** sont enregistrés auprès de la rédaction (#109)
        avant que l'agent ne démarre, et le projet est passé au fournisseur, qui
        en a besoin pour **monter** cet espace en mode isolé (avec ses masques —
        et sans jamais monter la racine d'un projet versionné,
        `maestro.sandbox.container`) et pour armer, en place, la **frontière
        d'écriture** sur ses outils de fichiers.

        Une troisième depuis #1032, et c'est celle qui referme la frontière de
        docs/38 §5 : l'**outillage du projet** — `AGENTS.md` et l'index de ses
        skills, dérivés du manifeste et bornés à ce qu'il déclare
        (`maestro.outillage.contexte`) — est ajouté au **message de la tâche**.
        Il est lu dans la racine du projet, pas dans l'espace dérivé : un
        worktree n'en porte que ce qui est commité, et le manifeste, lui, vit
        sous `.maestro/`. C'est la moitié « transmis explicitement » de la
        règle ; l'autre moitié est le refus de le laisser entrer tout seul, qui
        vit chez le fournisseur (`setting_sources=[]`, `skills=[]`). L'espace,
        lui, dit à l'outillage ce qu'il porte (#1400) : s'il ne porte que les
        pièces que le manifeste déclare, le message le dit à l'agent.

        `effort` (#253) remplace, pour **cette exécution**, l'effort du runtime —
        même canal à chaud que `system_prompt` pour les playbooks, et pour la même
        raison : le réglage vit sur la définition de l'agent, que l'exécuteur
        relit à chaque tâche, quand le runtime est construit une fois pour toutes.
        None : celui câblé à la construction (le plus souvent aucun).

        Ce que le runtime en fait tient en une règle, et elle n'est pas la sienne :
        il demande au **fournisseur** si l'effort est admis sur le modèle
        (`effort_admis`) et ne transmet le mot-clé que si la réponse est non nulle.
        Un fournisseur qui n'expose pas ce réglage n'en reçoit donc jamais un — il
        n'a rien à ignorer, rien à connaître, et sa signature d'hier suffit.

        `on_livraison` (#1177) juge chaque livraison **pendant que l'espace est
        encore ouvert** — c'est tout l'objet de le recevoir ici plutôt que chez
        l'appelant : les contrôles se jouent là où l'agent a travaillé, et une
        livraison qui ne tient pas revient à l'agent dans ce même espace, où ses
        fichiers l'attendent. Le retour qu'il rend est ajouté au message de la
        tâche, et une nouvelle session du fournisseur part avec — même modèle,
        mêmes outils, mêmes canaux. Le runtime ne décide de rien : ni de ce qui
        tient, ni de quand renoncer (le juge lève, et l'exception traverse). None
        (le défaut) : la première livraison est la livraison, comme avant #1177.
        Chaque jugement se joue sous `Workspace.sans_trace` (#1448), dans le lieu
        qu'il rend : ce que ses commandes laissent dans une copie de travail n'atteint
        pas la branche, celles d'un projet non versionné jouent dans un miroir de sa
        racine, où rien de ce qu'elles écrivent n'atteint la personne (#1496) — et
        l'agent qui corrige retrouve ses fichiers tels qu'il les a laissés. Ce miroir
        est `miroir` quand l'appelant le garde d'une tâche à l'autre du run (#1497,
        `maestro.sandbox.verification.RegistreDesMiroirs`) : copié une fois pour le
        run, il n'est que resynchronisé ici, et pas retiré. None : l'espace a le sien.

        `machine` (#1403) est ce que Maestro a constaté de la machine au début du
        run (`maestro.machine`) — système, shell, temporaire, programmes de
        l'outillage —, constaté une fois par l'appelant, qui tient le run. Le
        runtime ne sonde rien : il pose la section dans le message, **si** son
        fournisseur fait travailler l'agent sur ce poste
        (`ModelProvider.commandes_sur_le_poste`) — dans le conteneur du mode isolé,
        ces faits seraient ceux d'une autre machine. None : rien n'en est dit, et le
        message est celui d'avant, à la ligne près.

        La même section porte le **port d'essai** de la tâche (#1491) : un port que
        Maestro lui réserve pour toute la durée de cette exécution, corrections
        comprises (`maestro.sandbox.ports.port_d_essai`), et ne donne à aucune autre —
        des agents parallèles qui tiraient le leur de tête tombaient sur le même. Il se
        dérive d'abord de `tache_id` : une tâche reprise retrouve le sien, et son
        message reste le même. Un poste qui n'en a aucun de libre ne retient pas la
        tâche : la ligne manque, et le cadre d'exécution dit alors d'en choisir un.

        `on_limite` (#1543) est ce que la tâche fait quand le fournisseur lui oppose
        sa **limite d'usage** (`LimiteUsageAtteinte`) : elle l'**attend**, l'espace
        de travail ouvert, puis la session reprend. Sur un fournisseur qui rouvre
        ses conversations (`ModelProvider.rouvre_les_sessions`), chaque session de
        la tâche est **nommée** pour l'être (`SessionAgent`) : la reprise rouvre
        celle que la limite a coupée, contexte intact, et l'agent n'y reçoit que
        `NOTE_REPRISE_LIMITE`. Une session que la limite a coupée avant même de
        l'ouvrir, ou un fournisseur qui ne rouvre pas, repart du message entier —
        dans le même espace, où ce qui était écrit l'attend. Le runtime ne décide
        ni de la durée ni de la pause : il attend ce que l'appelant lui rend, et une
        attente qui lève laisse remonter la limite telle quelle. None (le défaut) :
        la limite remonte, comme toute erreur du fournisseur.
        """
        description = description.strip()
        if not description:
            raise ValueError(
                f"La description de la tâche confiée au rôle {self._profile.role} est vide."
            )

        outils = self._tools if politique is None else politique.filtre_outils(self._tools)
        if politique is not None:
            mcp_serveurs = [s for s in mcp_serveurs if politique.serveur_autorise(s.nom)]
        # Résolution avant d'ouvrir l'espace : une déclaration non montable
        # échoue proprement sans créer (ni nettoyer) de répertoire de travail.
        montables = resolus(mcp_serveurs, os.environ if environ is None else environ)
        # Avant d'ouvrir l'espace, jamais après (#226) : les valeurs des gisements
        # de secrets du projet sont enregistrées auprès de la rédaction (#109),
        # faute de quoi le `.env` d'un projet tiers — que ni les variables de
        # Maestro ni les motifs de clés connus n'attrapent — ressortirait en clair
        # dans un résumé d'agent ou une trace.
        if projet is not None:
            register_project_secrets(projet)
        # L'outillage du projet (#1032, docs/38 §5) : lu **avant** d'ouvrir
        # l'espace, parce qu'il vit dans la racine du projet et pas dans l'espace
        # dérivé — un worktree n'en porte que ce qui est commité. Vide sans
        # projet, sans manifeste, ou quand le périmètre le retire : le message
        # est alors celui d'avant ce lot, à la ligne près.
        outillage = outillage_du_projet(projet)
        # Le mot-clé ne part que s'il a quelque chose à dire (#253) : hors réglage
        # admis, l'appel au fournisseur est au bit près celui d'avant ce lot.
        reglage = self._provider.effort_admis(self._model, effort or self._effort)
        reglage_effort: dict[str, Any] = {"effort": reglage} if reglage else {}
        # Le régime de cette exécution, écrit depuis la politique qu'elle applique
        # (#1405) — jamais par le modèle qui a rédigé le playbook.
        prompt_systeme = avec_regime(system_prompt or self._system_prompt, politique)
        # Les faits du poste ne valent que pour un agent qui y travaille (#1403), et son
        # port d'essai avec eux (#1491).
        sur_le_poste = machine is not None and self._provider.commandes_sur_le_poste
        # Une session se nomme pour être rouverte après la limite d'usage (#1543) — si
        # quelqu'un l'attend, et si le fournisseur sait la rouvrir. Hors de là, l'appel
        # au fournisseur est au bit près celui d'avant ce lot.
        nommer = on_limite is not None and self._provider.rouvre_les_sessions
        with (
            espace_de_travail(
                projet,
                tache_id=tache_id,
                reprend=reprend,
                prefix=self._profile.workspace_prefix,
                keep=keep_workspace,
                miroir=miroir,
            ) as ws,
            _port_d_essai(sur_le_poste, tache_id) as port,
        ):
            # Le message est composé **une fois l'espace ouvert** (#944) : ce que
            # l'agent doit savoir de son espace dépend du régime (la racine d'un
            # projet nomme son atelier, un worktree dit de quel projet il est la
            # racine et qu'il se commite — #1399, #1401 —, un répertoire jetable
            # n'ajoute rien), et c'est l'espace, seul, qui sait lequel il est.
            # L'outillage reçoit son énumération (#1400) : un espace qui ne porte
            # que lui le dit à l'agent, avant qu'un générateur ne le découvre en
            # refusant le dossier.
            espace = (
                ()
                if outillage.vide
                else (f.relative_to(ws.path).as_posix() for f in ws.fichiers())
            )
            prompt = _build_prompt(
                self._profile,
                description,
                format_sortie,
                ws.consigne_espace(),
                outillage.consigne(espace=espace),
                machine=(
                    machine.consigne(
                        port_d_essai=port,
                        integrite_basse=self._provider.integrite_basse,
                        courtier=self._provider.courtier_conteneur,
                    )
                    if machine is not None and sur_le_poste
                    else ""
                ),
            )

            async def appel(message: str, conversation: SessionAgent | None) -> str:
                reglage_session: dict[str, Any] = (
                    {"session": conversation} if conversation is not None else {}
                )
                return await self._provider.run_agent(
                    message,
                    model=self._model,
                    system_prompt=prompt_systeme,
                    workspace=ws.path,
                    tools=outils,
                    mcp_serveurs=montables,
                    politique=politique,
                    on_refus=on_refus,
                    on_arbitrage_acte=on_arbitrage_acte,
                    on_activite=on_activite,
                    on_etapes=on_etapes,
                    on_arbitrage=on_arbitrage,
                    on_blocage=on_blocage,
                    on_decision=on_decision,
                    credit_arbitrage=credit_arbitrage,
                    on_courrier=on_courrier,
                    on_question=on_question,
                    on_processus=on_processus,
                    plafond_tours=self._plafond_tours,
                    projet=projet,
                    **reglage_effort,
                    **reglage_session,
                )

            async def session(message: str) -> str:
                # Chaque session part d'une conversation neuve, comme avant (#1177) ;
                # c'est **la sienne** qu'une limite d'usage fait rouvrir (#1543).
                conversation = SessionAgent() if nommer else None
                envoi = message
                while True:
                    try:
                        return await appel(envoi, conversation)
                    except LimiteUsageAtteinte as limite:
                        if on_limite is None:
                            raise
                        try:
                            await on_limite(limite)
                        except asyncio.CancelledError:
                            raise
                        except Exception as attente_en_panne:
                            raise limite from attente_en_panne
                    # La conversation rouverte reprend où elle en était ; une session
                    # que la limite a coupée avant de l'ouvrir — la sonde du point de
                    # contrôle passe la première —, ou que le fournisseur ne rouvre
                    # pas, repart du message entier.
                    rouverte = conversation is not None and conversation.ouverte
                    envoi = NOTE_REPRISE_LIMITE if rouverte else message

            resume = await session(prompt)
            # Capture *dans* le contexte : hors `keep`, l'espace disparaît à la sortie.
            fichiers = ws.produced_files()
            # La recette (#1177) : chaque livraison est jugée ici, l'espace ouvert,
            # et ce qui ne tient pas revient à l'agent dans ce même espace. Le
            # message repart **entier** — une session du fournisseur ne se souvient
            # pas de la précédente —, suivi du retour, qui porte les preuves. Ce
            # que les contrôles y laissent n'y reste pas (#1448, #1496) : la branche
            # de la tâche et la racine de la personne ne portent que le travail de
            # l'agent, et l'agent repart du sien.
            while on_livraison is not None:
                with ws.sans_trace() as lieu:
                    retour = await on_livraison(ws.path, resume.strip(), fichiers, lieu=lieu)
                if retour is None:
                    break
                resume = await session(f"{prompt}\n\n{retour}")
                fichiers = ws.produced_files()
            return AgentOutcome(
                role=self._profile.role,
                resume=resume.strip(),
                fichiers=fichiers,
                workspace=str(ws.path),
            )


@contextmanager
def _port_d_essai(sur_le_poste: bool, tache_id: str | None) -> Iterator[int | None]:
    """Le port d'essai réservé à l'exécution, ou None (#1491).

    Le premier candidat se dérive de `tache_id` : une tâche reprise retrouve son port.
    None pour un agent qui ne travaille pas sur ce poste — un port du poste ne lui
    servirait à rien —, et pour un poste qui n'en a aucun de libre : une tâche ne
    s'arrête pas faute de port d'essai, elle n'en reçoit pas.
    """
    with ExitStack() as reservation:
        port: int | None = None
        if sur_le_poste:
            try:
                port = reservation.enter_context(port_d_essai(cle=tache_id))
            except PortIndisponible:
                port = None
        yield port


def _build_prompt(
    profile: RoleProfile,
    description: str,
    format_sortie: str | None,
    espace: str = "",
    outillage: str = "",
    *,
    machine: str = "",
) -> str:
    """Compose le message confié à l'agent : la tâche encadrée par les consignes du rôle.

    `espace` (#944) est ce que l'espace de travail a à dire de lui-même
    (`Workspace.consigne_espace`) — la racine d'un projet nomme son atelier, le
    worktree d'un projet versionné dit qu'il **est** la racine du projet qu'il copie
    et sur quelle branche (#1399), et que ce qu'on y laisse est commité (#1401), le
    répertoire jetable n'a rien à ajouter et rend une chaîne vide, auquel cas le
    message est celui d'avant, à la ligne près. Posé après les consignes
    du rôle et avant le format de sortie : les consignes disent *comment*
    travailler, celle-ci dit *où* déposer quoi.

    `outillage` (#1032) est l'outillage du projet — `AGENTS.md` et l'index de ses
    skills —, que Maestro **transmet** au lieu de le laisser entrer tout seul
    (`maestro.outillage.contexte`, docs/38 §5). Il vient **après** les consignes
    du rôle et juste avant le format de sortie, et cet ordre est une décision :
    les consignes d'un rôle viennent de Maestro, celles d'un projet du projet, et
    c'est Maestro qui a le dernier mot sur ce que son agent est. Vide quand le
    projet n'est pas outillé — le cas le plus courant —, auquel cas le message
    est là encore celui d'avant.

    `machine` (#1403) est la section « La machine » (`Machine.consigne`) : ce que
    Maestro a constaté du poste où les commandes s'exécutent. Posée juste après
    l'espace — *où* travailler, puis *sur quoi* — et avant l'outillage, qui garde sa
    place juste avant le format de sortie : c'est un fait de Maestro, pas une
    consigne du projet, et elle nomme les programmes dont l'outillage, juste en
    dessous, écrit les commandes. Vide : le message d'avant.
    """
    lignes = [profile.intro_tache, "", description, "", profile.consignes]
    if espace:
        lignes += ["", espace]
    if machine:
        lignes += ["", machine]
    if outillage:
        lignes += ["", outillage]
    if format_sortie:
        lignes += ["", f"Format de sortie attendu : {format_sortie}"]
    lignes += ["", profile.consigne_finale]
    return "\n".join(lignes)
