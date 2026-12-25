"""Fournisseur Claude — le fournisseur historique du POC (tickets #32 puis #30).

Adapte l'interface `ModelProvider` au **Claude Agent SDK** (`claude_agent_sdk`),
runtime des agents Claude. #30 y branche les **deux modes d'authentification** —
clé API ou abonnement Claude Code — sélectionnables par configuration, via le seul
slot `Credentials` (pas de mécanisme d'auth parallèle).

Le SDK lance le CLI Claude Code en sous-processus ; on pilote donc l'auth par les
variables d'environnement que le CLI reconnaît, injectées via `ClaudeAgentOptions.env`.
Ordre de précédence du CLI (du plus fort au plus faible) utilisé ici :

    2. ANTHROPIC_AUTH_TOKEN  (bearer, passerelles)
    3. ANTHROPIC_API_KEY     (clé API ; en mode non-interactif — celui du SDK —
                              toujours utilisée si présente)
    5. CLAUDE_CODE_OAUTH_TOKEN (token d'abonnement longue durée, CI)
    6. abonnement Claude Code via `claude` (défaut Pro/Max)

`options.env` étant *fusionné par-dessus* l'environnement hérité, il ne permet pas
de *supprimer* une variable : on neutralise donc explicitement les concurrents de
rang supérieur en les mettant à la chaîne vide (traitée comme « non définie » par
le CLI — vérifié), afin que le mode choisi l'emporte quel que soit l'environnement
ambiant.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
from collections.abc import AsyncIterable, AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar, cast

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    CLIConnectionError,
    CLIJSONDecodeError,
    CLINotFoundError,
    EffortLevel,
    HookContext,
    HookJSONOutput,
    HookMatcher,
    McpServerConfig,
    McpServerStatus,
    ProcessError,
    RateLimitEvent,
    ResultError,
    ResultMessage,
    SdkMcpTool,
    StreamEvent,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
    tool,
)
from claude_agent_sdk.types import HookInput, SettingSource

from maestro.acte import arguments_depuis
from maestro.config import ConfigError, Settings
from maestro.decideur import DECIDEUR_DEFAUT, Decideur
from maestro.deliberation import CreditArbitrage
from maestro.detail_tache import EtapeTache
from maestro.emplacements import dossier_du_cli_claude
from maestro.familles_claude import familles_claude
from maestro.installation import cli_claude_resolu
from maestro.lecture import OUTIL_LECTURE, lecture_sans_arbitrage
from maestro.portee import PorteeProjet, hors_de_portee
from maestro.projects.model import GIT_IDENTITY_ENV
from maestro.providers import (
    blocage,
    checklist,
    claude_login,
    controle,
    courrier,
    decision,
    question,
)
from maestro.providers.activite import Geste, RegulateurActivite
from maestro.providers.arbitrage import (
    CANAL_EN_ERREUR,
    DESCRIPTION_OUTIL,
    NOM_OUTIL,
    NOM_SERVEUR,
    RAISON_MANQUANTE,
    SCHEMA_ENTREE,
    Arbitre,
    ArbitreActe,
    BornesArbitrage,
    TraceOutil,
    acte_trace,
    avec_acte,
    motif_approbation,
    motif_attente,
    motif_auto,
    motif_hors_portee,
    motif_panne,
    motif_refus,
    motif_sans_arbitre,
    reponse,
)
from maestro.providers.base import (
    MCP_A_AUTHENTIFIER,
    MCP_DESACTIVE,
    MCP_EN_ECHEC,
    MCP_SANS_REPONSE,
    PLAFOND_TOURS_DEFAUT,
    PROMPT_EPREUVE,
    AccesFournisseur,
    AuthMode,
    CollecteurStderr,
    Credentials,
    Epreuve,
    GardeFouInoperant,
    ImageJointe,
    LimiteUsageAtteinte,
    McpServerUnavailable,
    ModeleDisponible,
    ModelProvider,
    PlafondFluxDepasse,
    ServeurInjoignable,
    SessionAgent,
    TurnLimitReached,
    attache_stderr,
    motif_du_statut_http,
)
from maestro.providers.claude_runtime import ClaudeRuntime
from maestro.sandbox import container_broker, low_session, session_env
from maestro.sandbox.confinement import ReleveConfinement, SessionConfinee
from maestro.sandbox.container import MODE_INTEGRITE_BASSE, IsolationConfig, mode_isolation
from maestro.sandbox.en_place import FrontiereEcriture, frontiere_de, portee_de
from maestro.sandbox.ramassage import dossier_neutre

if TYPE_CHECKING:  # imports de typage seuls — pas de dépendance d'exécution vers agents
    from maestro.agents.mcp import ServeurMcp
    from maestro.agents.navigateur import RedirectionDesSorties
    from maestro.agents.permissions import PolitiqueOutils
    from maestro.projects.model import Project
from maestro.providers.registry import register
from maestro.telemetry import (
    STEP_PROBE,
    StepUsage,
    collect_usage,
    report_run_usage,
    report_usage,
)

_LOG = logging.getLogger(__name__)

#: Marqueur du plafond de tours dans les erreurs du SDK : le CLI rend un résultat
#: `is_error=True` de sous-type `error_max_turns`, que le SDK relève en exception
#: « Claude Code returned an error result: error_max_turns ».
_MARQUEUR_MAX_TURNS = "error_max_turns"

#: L'espace de noms par lequel on configure le CLI du fournisseur et sa connexion au
#: modèle (clé, jeton, point d'accès, dossier). Un CLI abaissé le reçoit des `.env` de
#: Maestro quand ils le déclarent ; le reste de ce qu'ils déclarent lui est retenu
#: (#1515).
ESPACE_DU_CLI = ("ANTHROPIC_", "CLAUDE_")

#: Ce dont le CLI a besoin du poste au-delà du socle de toute session (#1312,
#: `maestro.sandbox.session_env.BASE_NAMES`) : sous Windows, il lance son shell par
#: Git Bash, et une personne dont le Git n'est pas où le CLI le cherche le lui désigne
#: par cette variable. À l'intégrité basse, le fournisseur la pose sur la copie de Git.
VARIABLES_NOMMEES_DU_CLI = ("CLAUDE_CODE_GIT_BASH_PATH",)

#: États d'un serveur MCP qui valent échec définitif (statut `get_mcp_status`) :
#: démarrage/connexion en échec, authentification requise, serveur désactivé.
#: « pending » n'en fait pas partie : c'est l'état transitoire du démarrage
#: (npx qui télécharge, endpoint lent), attendu jusqu'à `_MCP_CONNEXION_MAX_S`.
_MCP_STATUTS_ECHEC = frozenset({"failed", "needs-auth", "disabled"})

#: Ces mêmes statuts du CLI, dits avec les mots de Maestro (#1181) : c'est la
#: traduction que tout adaptateur doit à `McpServerUnavailable.serveurs`, pour que
#: le moteur suspende la tâche et propose la procédure du registre sans jamais
#: lire le vocabulaire d'un CLI. Elle vit ici et nulle part ailleurs — le jour où
#: le CLI renomme un statut, c'est la seule ligne à changer.
_MCP_ETATS_MAESTRO: dict[str, str] = {
    "needs-auth": MCP_A_AUTHENTIFIER,
    "failed": MCP_EN_ECHEC,
    "disabled": MCP_DESACTIVE,
}

#: Délai maximal accordé à la connexion des serveurs MCP déclarés avant l'échec
#: propre (`McpServerUnavailable`). Large : le premier `npx -y` d'un serveur
#: télécharge son paquet. Le time-out par tâche du moteur (#64) borne le tout.
_MCP_CONNEXION_MAX_S: float = 60.0

#: Période du sondage de statut pendant l'attente de connexion des serveurs MCP.
_MCP_SONDAGE_S: float = 0.5

#: Le plafond de lecture du flux du CLI, en octets : le `max_buffer_size` de
#: l'Agent SDK, **posé ici et jamais subi** (#1277). Le défaut du SDK est 1 Mio
#: (`_DEFAULT_MAX_BUFFER_SIZE`), et une seule capture d'écran relue par `Read` le
#: franchit — le geste normal d'un Designer ou d'une QA qui vérifie un rendu.
#:
#: Mesuré sur les transcripts du run `3fe501fc0878` : un PNG de 331 886 octets
#: (1440 × 3325) a fait une ligne de flux de 1 186 283 octets. Le CLI ne relaie
#: pas le fichier tel quel : il le redimensionne (2 000 px au plus — ici
#: 866 × 2000, plus lourd que l'original), l'encode en base64 (592 708 octets) et
#: l'écrit **deux fois** dans le même message, en bloc `image` du résultat
#: d'outil pour le modèle et en `tool_use_result` pour l'appelant. La taille du
#: fichier ne dit donc pas celle du message.
#:
#: Ce qui borne un message légitime, c'est l'API : ce qu'il porte part dans une
#: requête, plafonnée à 32 Mo, et le CLI le recopie deux fois — d'où 64 Mio.
#: Au-delà, l'API l'aurait refusé de toute façon ; en deçà, rien de ce qu'un
#: outil de lecture rend ne tombe. Ce n'est pas une réservation : le SDK
#: n'accumule que ce que la ligne porte, et le plafond reste le garde-fou contre
#: un sous-processus qui écrirait sans jamais passer à la ligne.
#:
#: Le même pour **toutes** les sessions du fournisseur, chemin texte compris :
#: une règle qui ne vaudrait que pour `run_agent` laisserait le prochain chemin
#: qui montre une image retomber sur le défaut.
PLAFOND_FLUX_OCTETS = 64 * 1024 * 1024

#: Ce qui distingue, parmi les `CLIJSONDecodeError` du SDK, le dépassement du
#: plafond de lecture d'une ligne réellement illisible : le SDK lève la même
#: classe pour les deux, et seul ce libellé les sépare (`subprocess_cli.py`).
_MARQUEUR_PLAFOND_FLUX = "exceeded maximum buffer size"

def sans_reglages_du_poste() -> list[SettingSource]:
    """**Aucune source de réglages de fichiers** (#1032, docs/38 §5.3).

    Le SDK documente son défaut : « When `None`, all sources are loaded (matches
    CLI defaults). Pass `[]` to disable filesystem settings (SDK isolation
    mode). Must include `"project"` to load CLAUDE.md files. » Sans cette liste
    vide, le `~/.claude/settings.json` du poste, le `.claude/settings.json` du
    répertoire courant **et son `CLAUDE.md`** entrent dans la session — ce
    dernier étant précisément le fichier que Maestro écrira lui-même dans le
    projet à partir de #1033, si bien que son runtime se relirait sans le savoir
    (docs/38 §5.2).

    Mesuré sur un run réel le 2026-09-20 (`claude_agent_sdk` 0.2.128, agent sans
    aucun outil, donc incapable de lire un fichier) : sans elle, le mot-témoin
    d'un `CLAUDE.md` posé dans le `cwd` ressort dans la réponse de l'agent ;
    avec elle, l'agent répond qu'il n'en voit aucun. C'est la vérification que
    docs/38 §5.3 et §7 exigeaient — le contrat du SDK dit ce qu'il promet, pas
    ce que le CLI fait.

    ⚠ Elle **ne remplace pas** `strict_mcp_config`, et l'inverse non plus :
    l'une ferme les serveurs MCP ambiants, l'autre les réglages et les fichiers
    d'instructions. Retirer l'une parce que l'autre est là rouvrirait une moitié
    de la porte. Le **troisième verrou** est le `cwd`, passé par toute session
    (#1397) : ce que le répertoire courant apporte d'autre — la mémoire d'un
    dossier, mesurée sur p5 — n'est fermé par aucun réglage, et les chemins texte
    tournent donc dans `dossier_neutre()`, jamais dans celui de l'API.

    Une **fonction** et non une constante partagée : le SDK garde la liste qu'on
    lui donne, et une liste de module se ferait modifier une fois pour toutes
    les sessions. Un tuple vide aurait la même sûreté mais pas le bon type — le
    SDK attend une `list`.
    """
    return []


def _reprise_de(session: SessionAgent | None) -> tuple[str | None, str | None]:
    """`(resume, session_id)` du SDK pour ouvrir ou rouvrir `session` — rien sans session (#1513).

    La session est marquée ouverte dès qu'elle est confiée au SDK : une exécution
    coupée en route l'a déjà ouverte, et la suivante doit la reprendre, pas en ouvrir
    une seconde sous le même nom.
    """
    if session is None:
        return None, None
    if session.ouverte:
        return session.identifiant, None
    session.ouverte = True
    return None, session.identifiant


def sans_skills_du_poste() -> list[str]:
    """**Aucun skill découvert par le CLI** (#1032).

    `None` n'est *pas* « skills off » — la docstring du SDK le dit en toutes
    lettres —, c'est « les défauts du CLI » : les skills du `cwd`, ceux de ses
    parents et ceux du poste. Or un skill de projet peut déclarer
    `allowed-tools:`, que la spécification décrit comme des outils
    « pré-approuvés » : chez nous une permission se déclare par une personne,
    outil par outil (docs/32), et aucun fichier du projet ne peut en poser une —
    fût-il écrit par Maestro (docs/38 §5.1).

    Les skills du projet ne sont pas perdus pour autant : ils sont **transmis**,
    par leur index, dans le message de la tâche (`maestro.outillage.contexte`),
    et l'agent ouvre celui qu'il lui faut avec ses propres outils de lecture.
    Ses scripts se lancent alors comme n'importe quelle commande — sous la
    politique de l'agent, jamais au-delà.

    Même forme que `sans_reglages_du_poste`, et pour la même raison.
    """
    return []


_E = TypeVar("_E", bound=BaseException)

#: Niveaux d'effort admis par les modèles Claude (#253), du plus économe au plus
#: dépensier. C'est **l'ensemble fermé de l'Agent SDK** (`EffortLevel`) et non une
#: liste de notre cru : le CLI refuserait tout autre mot, et c'est le même
#: vocabulaire que le `--effort` des sessions autonomes (#217). Les cinq valent
#: pour toute la gamme — ce qui se répète ici sans coût, plutôt que de faire
#: dépendre d'un raccourci le jour où un modèle n'en admettra qu'une partie.
#:
#: Le tuple est **typé sur le littéral du SDK**, et c'est ce qui fait la couture :
#: la frontière transporte l'effort en `str` — le vocabulaire est celui du
#: fournisseur, la couche agnostique n'a pas à le connaître — quand le SDK exige
#: son type fermé. Le passage de l'un à l'autre se fait en **retenant l'élément de
#: ce tuple** (`_effort_sdk`) plutôt qu'en forçant le type de la chaîne reçue : le
#: contrôle et la conversion sont alors le même geste, et un mot hors liste ne
#: peut pas se glisser dans les options du CLI.
EFFORTS: tuple[EffortLevel, ...] = ("low", "medium", "high", "xhigh", "max")


def _resolve_auth_mode(settings: Settings) -> AuthMode:
    """Applique la règle de précédence pour déterminer le mode d'authentification.

    1. `CLAUDE_AUTH_MODE` explicite (`api_key`/`subscription`) l'emporte.
    2. Sinon, déduction : une clé API présente ⇒ `api_key` ; sinon `subscription`
       (défaut du POC, où l'on part de l'abonnement Claude Code).
    """
    raw = settings.claude_auth_mode
    if raw:
        try:
            return AuthMode(raw)
        except ValueError as exc:
            valid = ", ".join(m.value for m in AuthMode)
            raise ConfigError(
                f"CLAUDE_AUTH_MODE invalide : {raw!r}. Valeurs acceptées : {valid}."
            ) from exc
    return AuthMode.API_KEY if settings.anthropic_api_key else AuthMode.SUBSCRIPTION


class ClaudeProvider(ModelProvider):
    """Runtime des agents Claude, derrière la couche d'abstraction."""

    name: ClassVar[str] = "claude"

    #: Préfixe des identifiants de modèles Claude (ex. `claude-opus-5`).
    _MODEL_PREFIX: ClassVar[str] = "claude-"

    #: Gamme annoncée au catalogue (#253) — ce que l'UI proposera : la **dernière
    #: version de chaque famille** (#1270), lue dans `familles-claude.tsv`, la source
    #: que les runs `/orchestrate` lisent aussi. Elle n'est plus écrite ici : une
    #: liste recopiée avait gardé Opus 5 et Fable 5 au formulaire après la sortie
    #: d'Opus 5.5 et de Fable 5.1, sans que rien ne le dise.
    #:
    #: Elle **n'est pas** la définition de ce que le fournisseur accepte : `supports()`
    #: reste le préfixe `claude-`, si bien qu'une version antérieure — ou plus récente
    #: que le fichier — s'exécute encore en la nommant à la main. Annoncer une gamme
    #: sert à proposer, jamais à interdire — et c'est pourquoi `MODELES_LIBRES` est vrai.
    MODELES: ClassVar[tuple[ModeleDisponible, ...]] = tuple(
        ModeleDisponible(famille.identifiant, famille.libelle, EFFORTS)
        for famille in familles_claude()
    )

    #: Un modèle hors gamme reste exécutable (cf. `MODELES`) — il n'aura
    #: simplement aucun effort admis, faute de savoir ce qu'il accepte.
    MODELES_LIBRES: ClassVar[bool] = True

    #: Le CLI rouvre une session par l'identifiant que Maestro lui a donné (#1513,
    #: `_reprise_de`) : une tâche coupée par la limite d'usage reprend la sienne.
    rouvre_les_sessions: ClassVar[bool] = True

    #: Deux façons d'atteindre Claude depuis le poste (#1609), et les deux passent
    #: par le CLI que le SDK lance : l'abonnement auquel ce CLI est connecté (ou le
    #: jeton d'abonnement d'un environnement sans écran), ou une clé d'API.
    ACCES: ClassVar[tuple[AccesFournisseur, ...]] = (
        AccesFournisseur(
            id="abonnement",
            libelle="Abonnement Claude, par Claude Code sur ce poste",
            variables=(("CLAUDE_AUTH_MODE", AuthMode.SUBSCRIPTION.value),),
            temoins=("cli:claude", "cle:CLAUDE_CODE_OAUTH_TOKEN"),
            # Les sessions de Maestro ont leur propre dossier du CLI : ce qui les
            # connecte est `maestro-connexion`, pas la connexion du CLI de la personne.
            # L'écran ouvre la même connexion, par l'API (#1704).
            connexion=claude_login.command,
            ouvrir_connexion=claude_login.ClaudeLogin,
        ),
        AccesFournisseur(
            id="cle",
            libelle="Clé d'API Anthropic",
            variables=(("CLAUDE_AUTH_MODE", AuthMode.API_KEY.value),),
            secret="ANTHROPIC_API_KEY",
            cle_requise=True,
            temoins=("cle:ANTHROPIC_API_KEY",),
        ),
    )

    @classmethod
    def acces_retenu(cls, settings: Settings) -> str | None:
        """`abonnement` ou `cle`, selon le mode d'authentification que ces réglages font retenir."""
        try:
            mode = _resolve_auth_mode(settings)
        except ConfigError:
            return None
        return "cle" if mode is AuthMode.API_KEY else "abonnement"

    async def eprouver(self, model: str) -> Epreuve:  # noqa: C901
        """Un tour de modèle sans outil, et le motif de son échec lu dans les champs du SDK (#1609).

        Trois sources, aucune n'est un texte : `AssistantMessage.error` (un
        littéral du SDK : `authentication_failed`, `billing_error`…), le statut
        HTTP qu'un résultat en erreur porte (`api_error_status`), et la classe
        de l'exception (`CLINotFoundError` quand le CLI manque). Un CLI non
        connecté à un abonnement répond `authentication_failed`, comme une clé
        refusée : l'accès choisi dit lequel des deux, l'écran le formule.

        Un seul tour, sans réglages ni skills du poste, dans un dossier neutre :
        c'est la même enveloppe que `generate`, bornée à une réponse.
        """
        stderr = CollecteurStderr()
        options = ClaudeAgentOptions(
            model=model,
            env=self._auth_env(),
            cwd=dossier_neutre(),
            tools=[],
            stderr=stderr,
            max_turns=1,
            setting_sources=sans_reglages_du_poste(),
            skills=sans_skills_du_poste(),
            max_buffer_size=PLAFOND_FLUX_OCTETS,
        )
        erreur: str | None = None
        statut: int | None = None
        sous_type = ""
        try:
            async for message in query(prompt=PROMPT_EPREUVE, options=options):
                if isinstance(message, AssistantMessage) and message.error:
                    erreur = erreur or message.error
                elif isinstance(message, RateLimitEvent):
                    if getattr(message.rate_limit_info, "status", None) == _STATUT_REFUS:
                        erreur = erreur or "rate_limit"
                elif isinstance(message, ResultMessage) and message.is_error:
                    statut = statut or message.api_error_status
                    sous_type = message.subtype
        except CLINotFoundError:
            return Epreuve("outil-absent", "CLI claude introuvable")
        except ResultError as exc:
            statut = statut or exc.api_error_status
            sous_type = sous_type or exc.subtype or ""
        except ProcessError as exc:
            if erreur is None and statut is None:
                return Epreuve("inconnu", f"code de sortie {exc.exit_code}")
        except CLIConnectionError as exc:
            return Epreuve("inconnu", type(exc).__name__)
        if erreur is not None and erreur in _MOTIF_ERREUR_SDK:
            return Epreuve(_MOTIF_ERREUR_SDK[erreur], erreur)
        if statut is not None:
            return Epreuve(motif_du_statut_http(statut), f"HTTP {statut}")
        if sous_type:
            return Epreuve("inconnu", sous_type)
        return Epreuve("ok")

    def __init__(
        self,
        credentials: Credentials,
        *,
        isolation: IsolationConfig | None = None,
        arbitrage: BornesArbitrage | None = None,
        integrite_basse: bool = False,
        dossier_cli: Path | None = None,
        env_agent: Sequence[str] = (),
        lecteur_versions: ClaudeRuntime | None = None,
        courtier: container_broker.ContainerBroker | None = None,
    ) -> None:
        self._credentials = credentials
        # Les variables du poste que la personne nomme pour les sessions d'agent,
        # au-delà du socle (#1312, `MAESTRO_AGENT_ENV`) : des noms, ou des familles en `*`.
        self._env_agent = tuple(env_agent)
        # Ce qui lit les versions sur lesquelles tourne cet adaptateur (#1312). None :
        # il n'en déclare aucune — un fournisseur construit à la main, celui d'un
        # test —, et aucun run ne les écrit.
        self._lecteur_versions = lecteur_versions
        # L'intégrité basse (#1515) : sur l'hôte, le CLI d'une session outillée naît
        # abaissé, et ce qu'il écrit reçoit son étiquette (`maestro.sandbox.low_session`).
        # Sans effet en mode isolé, où le conteneur est la frontière.
        self._integrite_basse = integrite_basse and isolation is None
        # Le courtier de conteneur (#1725, docs/57) : une session abaissée y obtient le
        # verdict au conteneur sans le tube du moteur. Rien hors de l'intégrité basse,
        # où l'agent a docker lui-même (hôte) ou travaille déjà dans un conteneur.
        self._courtier = courtier if self._integrite_basse else None
        # Le dossier du CLI de **toutes** les sessions (#1515, `CLAUDE_CONFIG_DIR`) :
        # connexion, transcriptions — que la reprise d'une session relit (#1513) —,
        # et le reste de ce que le CLI écrit. None : le CLI garde le sien.
        self._dossier_cli = dossier_cli
        # Mode isolé (#108) : quand il est actif, `run_agent` lance le CLI dans un
        # conteneur durci via le shim (`cli_path`). None : exécution sur l'hôte
        # (comportement historique, défaut).
        self._isolation = isolation
        # Bornes de l'arbitrage au vol (#583) : ce qu'on laisse à la personne qui
        # tranche, et ce qu'on annonce au runtime comme durée max du hook. None :
        # les défauts du module — jamais ceux du SDK, qu'on ne choisit pas.
        self._arbitrage = arbitrage or BornesArbitrage()
        # Le verdict de la sonde du point de contrôle (#1304), gardé le temps de
        # ce fournisseur : ce qu'elle éprouve — le CLI qu'il lance, le SDK qui
        # lui sert le hook — ne change pas d'une session à l'autre. Une sonde
        # **non concluante** n'est pas gardée : rien n'y a été prouvé.
        self._point_de_controle_tenu = False
        self._garde_fou_inoperant: GardeFouInoperant | None = None
        self._sonde_en_vol: asyncio.Task[None] | None = None

    @property
    def credentials(self) -> Credentials:
        """Credentials injectés à la construction (slot alimenté par #30)."""
        return self._credentials

    @property
    def commandes_sur_le_poste(self) -> bool:
        """Faux en mode isolé (#108) : l'agent travaille dans le conteneur, pas ici (#1403)."""
        return self._isolation is None

    @property
    def integrite_basse(self) -> bool:
        """Vrai quand le CLI des sessions outillées naît à l'intégrité basse (#1515)."""
        return self._integrite_basse

    @property
    def courtier_conteneur(self) -> bool:
        """Vrai quand une session abaissée reçoit le courtier de conteneur (#1725)."""
        return self._courtier is not None

    @classmethod
    def from_settings(cls, settings: Settings) -> ClaudeProvider:
        """Construit le fournisseur en dérivant credentials et isolation de la config.

        Applique la bascule des modes (`_resolve_auth_mode`) puis valide le mode
        retenu : `api_key` exige `ANTHROPIC_API_KEY` ; `subscription` n'exige rien
        (auth par abonnement Claude Code, ou `CLAUDE_CODE_OAUTH_TOKEN` en CI).
        Le mode isolé (#108, `MAESTRO_ISOLATION`) est validé ici aussi — une
        config d'isolation bancale casse au câblage, pas en cours d'exécution.
        Les **bornes de l'arbitrage** (#583) le sont pour la même raison, et elle
        pèse plus lourd : découvrir en plein run qu'une borne est illisible, c'est
        le découvrir sur l'appel d'outil qu'on voulait justement faire trancher.
        """
        mode = _resolve_auth_mode(settings)
        if mode is AuthMode.API_KEY and not settings.anthropic_api_key:
            raise ConfigError(
                "Mode d'authentification 'api_key' sélectionné mais ANTHROPIC_API_KEY "
                "est absente. Renseignez la clé, ou passez CLAUDE_AUTH_MODE=subscription "
                "pour utiliser l'abonnement Claude Code."
            )
        isolation = IsolationConfig.from_settings(settings)
        basse = mode_isolation(settings) == MODE_INTEGRITE_BASSE
        return cls(
            Credentials(
                auth_mode=mode,
                api_key=settings.anthropic_api_key,
                oauth_token=settings.claude_oauth_token,
            ),
            isolation=isolation,
            arbitrage=BornesArbitrage.from_settings(settings),
            integrite_basse=basse,
            dossier_cli=dossier_du_cli_claude(),
            env_agent=session_env.parse_names(settings.env_agent),
            lecteur_versions=ClaudeRuntime(
                image=isolation.image if isolation is not None else None
            ),
            # Le fait qui choisit le régime (docs/57 §4) : le programme de docker est là.
            courtier=(
                container_broker.shared() if basse and container_broker.available() else None
            ),
        )

    def versions_du_fournisseur(self) -> Mapping[str, str]:
        """Le SDK, son CLI et, en mode isolé, le CLI de l'image — lus maintenant (#1312)."""
        if self._lecteur_versions is None:
            return {}
        return self._lecteur_versions.versions().as_lines()

    def supports(self, model: str) -> bool:
        return model.startswith(self._MODEL_PREFIX)

    def _effort_sdk(self, model: str, effort: str | None) -> EffortLevel | None:
        """L'effort admis sur `model`, rendu dans le type fermé du SDK (#253).

        Passe par `effort_admis` — la règle vit là, une seule fois — puis **rend
        l'élément d'`EFFORTS`** correspondant au lieu de la chaîne reçue : c'est
        ce qui fait du contrôle et de la conversion un seul geste, sans `cast`
        qui affirmerait au vérificateur de types ce que le code ne prouve pas.
        `None` en sortie laisse l'option du SDK vide, donc le CLI au régime qu'il
        aurait eu sans ce lot.
        """
        retenu = self.effort_admis(model, effort)
        return next((niveau for niveau in EFFORTS if niveau == retenu), None)

    def _auth_env(self) -> dict[str, str]:
        """Traduit les `Credentials` en variables d'environnement pour le CLI.

        Neutralise (chaîne vide == non défini) les credentials concurrents de rang
        supérieur pour garantir le mode choisi malgré un environnement ambiant.

        Le dossier du CLI (`CLAUDE_CONFIG_DIR`, #1515) en fait partie : c'est là que
        le CLI trouve la connexion de Maestro, la même pour toutes ses sessions. Le
        conteneur n'en reçoit rien (`maestro.sandbox.container.ENV_TRANSMISES`).
        """
        creds = self._credentials
        env: dict[str, str] = {}
        if self._dossier_cli is not None:
            env["CLAUDE_CONFIG_DIR"] = str(self._dossier_cli)
        if creds.auth_mode is AuthMode.API_KEY:
            # On vise le rang 3 : neutraliser le bearer (rang 2), seul concurrent
            # supérieur plausiblement présent dans l'environnement.
            return env | {
                "ANTHROPIC_AUTH_TOKEN": "",
                "ANTHROPIC_API_KEY": creds.api_key or "",
            }
        # SUBSCRIPTION : neutraliser bearer (rang 2) et clé API (rang 3) pour laisser
        # le CLI retomber sur l'abonnement Claude Code (rang 6) — ou sur un token
        # OAuth explicite (rang 5, CI) s'il est fourni.
        env |= {"ANTHROPIC_AUTH_TOKEN": "", "ANTHROPIC_API_KEY": ""}
        if creds.oauth_token:
            env["CLAUDE_CODE_OAUTH_TOKEN"] = creds.oauth_token
        return env

    def _session_basse(
        self, workspace: Path, projet: Project | None = None
    ) -> low_session.LowSession | None:
        """Ce que reçoit une session à l'intégrité basse — None quand elle n'en est pas une.

        Une étiquette que le système refuse lève `LowIntegrityError` : la session
        échoue avec sa cause plutôt que de tourner au niveau de la personne.

        Les variables que les `.env` de Maestro déclarent sont retenues, sauf celles
        de l'espace du fournisseur (`ESPACE_DU_CLI`) : c'est par elles que le CLI joint
        le modèle.

        Avec un courtier de conteneur (#1725), la session y est ouverte sur `workspace`
        et `projet` : l'agent reçoit son adresse et son jeton, et `maestro-container` en
        tête de son `PATH`. Elle se ferme avec la session basse.
        """
        if not self._integrite_basse:
            return None
        retenues = {
            nom
            for nom in low_session.maestro_variables()
            if not nom.upper().startswith(ESPACE_DU_CLI)
        }
        session = low_session.prepare(
            workspace,
            cli_folder=self._dossier_cli,
            closed=low_session.maestro_secrets(),
            withheld=retenues,
        )
        if session.bash is not None:
            # Le Git Bash que le CLI lance : la copie, seule à démarrer abaissée.
            session.env["CLAUDE_CODE_GIT_BASH_PATH"] = str(session.bash)
        if self._courtier is not None:
            try:
                ouverte = self._courtier.open(workspace, projet)
            except BaseException:
                session.close()
                raise
            session.closers.append(ouverte.close)
            chemin = session.env.get("PATH", os.environ.get("PATH", ""))
            session.env |= ouverte.env
            session.env["PATH"] = str(ouverte.launchers) + (
                os.pathsep + chemin if chemin else ""
            )
        return session

    def _ambiantes_retenues(
        self, env: Mapping[str, str], basse: low_session.LowSession | None
    ) -> dict[str, str]:
        """Les variables du poste qu'une session d'agent ne reçoit pas (#1312).

        Nommées, donc reçues : le socle de toute session, ce dont le CLI a besoin
        (`VARIABLES_NOMMEES_DU_CLI`), ce que ce fournisseur pose lui-même (`env`, et
        l'établi d'une session basse), les variables de l'espace du CLI
        (`ESPACE_DU_CLI`) que les `.env` de Maestro déclarent — c'est ainsi qu'une
        personne désigne une passerelle au CLI —, et ce que la personne nomme
        (`MAESTRO_AGENT_ENV`). Toute autre variable ambiante est retenue, par
        l'empreinte de sa valeur (`maestro.sandbox.session_env`).
        """
        declarees = (
            nom
            for nom in low_session.maestro_variables()
            if nom.upper().startswith(ESPACE_DU_CLI)
        )
        nommees = {
            *session_env.BASE_NAMES,
            *VARIABLES_NOMMEES_DU_CLI,
            *env,
            *(basse.env if basse is not None else ()),
            *declarees,
            *self._env_agent,
        }
        return session_env.withheld(os.environ, nommees)

    async def generate(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: str | None = None,
        effort: str | None = None,
    ) -> str:
        """Appel modèle **texte seul** : aucun outil n'est exposé au CLI sous-jacent.

        `tools=[]` (→ `--tools ""`) retire au CLI jusqu'à ses outils par défaut :
        `generate` ne peut ni lire ni écrire de fichier, ni lancer de shell — c'est
        le contrat de la capacité (l'exécution outillée passe par `run_agent`).

        `stderr=` (#346) branche la collecte bornée du stderr du CLI : sans elle,
        un sous-processus qui meurt ne laisse que « Check stderr output for
        details » sur un flux que personne n'écoutait.

        `effort` (#253) alimente l'option homonyme du SDK, qui passe `--effort` au
        CLI. Il est **re-tamisé ici** (`_effort_sdk`, qui appelle `effort_admis`)
        et pas seulement chez l'appelant : ce fournisseur s'appelle aussi
        directement (chat, routeur, auto-amélioration), et une valeur hors de
        `EFFORTS` ferait échouer le CLI sur un réglage qui n'est qu'un conseil. Le
        tamis n'est pas une seconde règle — c'est la même, appelée là où le SDK
        est monté, et c'est aussi elle qui rend le type fermé qu'il exige.

        `cwd=dossier_neutre()` (#1397) : un appel texte ne travaille sur aucun
        projet, et le CLI ne doit donc hériter d'aucun dossier — sans lui, il
        prenait celui de l'API et en joignait la mémoire au jugement d'un projet.
        Les trois chemins texte le passent ; `generate_stream` et
        `generate_with_images` en tiennent la même raison.
        """
        stderr = CollecteurStderr()
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            env=self._auth_env(),
            cwd=dossier_neutre(),
            tools=[],
            stderr=stderr,
            effort=self._effort_sdk(model, effort),
            setting_sources=sans_reglages_du_poste(),
            skills=sans_skills_du_poste(),
            max_buffer_size=PLAFOND_FLUX_OCTETS,
        )
        return await _collect_response(prompt, options, stderr=stderr)

    async def generate_stream(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: str | None = None,
        effort: str | None = None,
    ) -> AsyncIterator[str]:
        """`generate`, rendu **par incréments** : le fournisseur de référence streame (#693).

        Mêmes options que `generate` — texte seul, `tools=[]`, collecte du stderr
        — plus `include_partial_messages`, le seul réglage qui sépare les deux :
        il passe `--include-partial-messages` au CLI, qui émet alors les
        événements bruts de l'API Anthropic au fil de la génération. Le texte se
        lit dans les `content_block_delta` de type `text_delta` (`_delta_texte`),
        c'est-à-dire dans le flux **du modèle** et non dans un découpage que nous
        aurions inventé après coup.

        Ce que ce chemin ne perd pas, et c'est la moitié qui ne se voit pas : le
        `ResultMessage` final passe toujours par `report_usage`, donc **tokens,
        coût et durée API sont comptés comme sur l'autre chemin** — un fil
        diffusé coûte ce qu'il coûte et le grand livre le sait (`maestro.telemetry`,
        d'où la trace Langfuse). Streamer une réponse ne doit pas revenir à la
        rendre gratuite.
        """
        stderr = CollecteurStderr()
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            env=self._auth_env(),
            cwd=dossier_neutre(),
            tools=[],
            stderr=stderr,
            include_partial_messages=True,
            effort=self._effort_sdk(model, effort),
            setting_sources=sans_reglages_du_poste(),
            skills=sans_skills_du_poste(),
            max_buffer_size=PLAFOND_FLUX_OCTETS,
        )
        async for morceau in _stream_response(prompt, options, stderr=stderr):
            yield morceau

    async def generate_with_images(
        self,
        prompt: str,
        *,
        images: Sequence[ImageJointe],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        """`generate`, les images jointes au message : le CLI les montre au modèle (#1163).

        Mêmes options que `generate` — texte seul, `tools=[]`, collecte du stderr.
        Ce qui change est la **forme du prompt** : une chaîne ne porte que du
        texte, alors que le mode d'entrée en flux du SDK (`--input-format
        stream-json`) accepte un message utilisateur fait de **blocs de contenu**
        de l'API Anthropic, blocs `image` compris (`_message_avec_images`). C'est
        le seul chemin par lequel une image atteint le modèle sans lui donner un
        outil de lecture de fichiers — que `generate` s'interdit, et qu'une image
        venue de l'extérieur ne justifie pas.
        """
        stderr = CollecteurStderr()
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            env=self._auth_env(),
            cwd=dossier_neutre(),
            tools=[],
            stderr=stderr,
            setting_sources=sans_reglages_du_poste(),
            skills=sans_skills_du_poste(),
            max_buffer_size=PLAFOND_FLUX_OCTETS,
        )
        return await _collect_response(
            _message_avec_images(prompt, images), options, stderr=stderr
        )

    async def run_agent(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: str | None = None,
        workspace: Path,
        tools: Sequence[str],
        mcp_serveurs: Sequence[ServeurMcp] = (),
        politique: PolitiqueOutils | None = None,
        on_refus: TraceOutil | None = None,
        on_arbitrage_acte: ArbitreActe | None = None,
        on_activite: Callable[[str], None] | None = None,
        on_etapes: Callable[[Sequence[EtapeTache]], None] | None = None,
        on_arbitrage: Arbitre | None = None,
        on_blocage: blocage.Signaleur | None = None,
        on_decision: decision.Consigneur | None = None,
        credit_arbitrage: CreditArbitrage | None = None,
        on_courrier: courrier.Courrier | None = None,
        on_question: question.Questionneur | None = None,
        on_processus: Callable[[ReleveConfinement], None] | None = None,
        plafond_tours: int | None = PLAFOND_TOURS_DEFAUT,
        projet: Project | None = None,
        effort: str | None = None,
        session: SessionAgent | None = None,
    ) -> str:
        """Lance une exécution *agentique outillée* de l'Agent SDK dans `workspace`.

        Confie `tools` au modèle et fixe `workspace` comme répertoire de travail
        (`cwd`) : le sous-agent y produit ses fichiers. `permission_mode` est
        `bypassPermissions` — l'exécution est **non interactive** (aucun humain pour
        confirmer), l'isolation reposant sur le répertoire dédié et sur la restriction
        de `tools`.

        `plafond_tours` (#239) alimente le `max_turns` du SDK, qui borne la boucle :
        la valeur vient de l'appelant — le profil de l'agent — et non d'une constante
        de ce fournisseur, qui imposait la même borne à des tours au coût sans commune
        mesure. Elle est reportée telle quelle dans le message de `TurnLimitReached`,
        pour qu'un échec nomme sa borne.

        À `None` — le **défaut** depuis #494 — le SDK ne pose aucune borne : son
        transport ne passe `--max-turns` au CLI que si la valeur est renseignée
        (`_internal/transport/subprocess_cli.py`), donc l'absence de plafond se dit
        en ne disant rien, sans cas particulier à écrire ici. La boucle s'arrête
        alors quand l'agent a fini, quand il échoue, ou quand on l'annule.

        Les serveurs `mcp_serveurs` (#104, déjà résolus) sont montés sur la
        session via `mcp_servers` de l'Agent SDK ; `strict_mcp_config` verrouille
        la session sur **cette seule liste** — aucune configuration MCP ambiante
        (utilisateur, projet, plugin) n'est jamais chargée, serveurs déclarés ou
        pas (permissions scopées, docs/02 §7). La session est alors **pilotée**
        (`ClaudeSDKClient`) : le premier tour n'est envoyé qu'une fois tous les
        serveurs déclarés **connectés** (statut sondé, délai borné) — constat du
        pilote #105 : le CLI enregistre les outils MCP *après* son ouverture de
        session, et un premier tour parti trop tôt s'exécute sans eux, l'agent
        concluant sans ses capacités. Un serveur en échec (démarrage, auth) ou
        jamais connecté à l'échéance lève `McpServerUnavailable` (serveur et
        cause nommés) **avant** tout appel modèle.

        `setting_sources=[]` et `skills=[]` (#1032, docs/38 §5.3) ferment
        l'**autre** moitié de la configuration ambiante : les réglages de
        fichiers du poste et du répertoire courant, le `CLAUDE.md` qui s'y
        trouve, et les skills que le CLI y découvrirait. La porte que
        `strict_mcp_config` fermait sur les serveurs MCP était restée ouverte
        là-dessus — mesuré sur un run réel, cf. `sans_reglages_du_poste` —, et
        elle devient le cas nominal dès lors que Maestro écrit lui-même un
        `CLAUDE.md` et des skills dans le projet où son propre runtime travaille
        (docs/38 §5.2).

        Ce qui remplace cette lecture n'est pas un silence mais une
        **transmission** : l'outillage déclaré au manifeste du projet part dans
        le *message de la tâche*, dérivé et borné par
        `maestro.outillage.contexte`, posé par `maestro.agents.runtime`. Le
        fournisseur n'a rien à en connaître — il ne fait que refuser tout autre
        chemin d'entrée.

        Par défaut, l'isolation est *au niveau du système de fichiers* — un shell
        pourrait en principe adresser des chemins hors du `cwd`. Le renfort est le
        **mode isolé** opt-in (#108, `MAESTRO_ISOLATION=conteneur`) : le CLI — et
        tout ce qu'il lance, outils, Bash, serveurs MCP stdio, code produit —
        tourne alors dans un conteneur Docker durci jetable, seul `workspace`
        étant monté. Le branchement tient en deux options SDK : `cli_path` pointe
        le shim (`maestro-sandbox-shim`) au lieu du CLI, `env` porte le protocole
        `MAESTRO_SANDBOX_*` que le shim traduit en `docker run` (accès accordés
        énumérés dans `maestro.sandbox.container`, doc : docs/17). Le chemin texte
        (`generate`) n'est jamais isolé : il n'expose aucun outil, c'est son contrat.

        `projet` (#226) suit le même chemin : c'est le projet dont `workspace` est
        l'espace dérivé (#224). Le mode isolé le passe au protocole, qui monte cet
        espace — jamais la racine — et masque dans le conteneur ce que le
        périmètre exclut. Hors mode isolé il n'a rien à faire : le `cwd` est déjà
        le bon, et c'est le seul chemin que l'agent voit.

        `politique` (#110) arme le **refus au vol** : un hook PreToolUse — le
        seul point de contrôle consulté sous `bypassPermissions` — confronte
        chaque appel d'outil à la politique allow/deny de l'agent. Un appel
        interdit est refusé avec son motif (le modèle le lit et poursuit) et
        signalé via `on_refus` — jamais mué en échec de run. Les outils déjà
        filtrés au montage ne repassent par ce hook que par sûreté : son vrai
        travail est l'outil MCP refusé individuellement sur un serveur monté.

        `on_arbitrage_acte` (#583) arme le **troisième cran** du même hook : un
        appel classé `ask` (#580) y est suspendu, la demande part sur ce canal
        avec l'outil et ses arguments, et l'issue décide — approuvée, l'appel
        passe ; refusée, `deny` motivé. Sans ce canal, un outil `ask` est
        **refusé** et jamais approuvé par défaut (fail-safe EF-08/ENF-04).

        ⚠ À ne pas confondre avec `on_arbitrage` (#582), plus bas : les deux
        aboutissent au même validateur, mais l'un porte **l'acte qu'on a
        intercepté** et l'autre **la raison qu'un agent a rédigée**. Le second
        est un canal *de plus*, et son silence ne dispense de rien — c'est le
        cadrage du parent #573, et c'est pourquoi ils ont deux noms.

        La borne du hook est **posée explicitement** ici (`HookMatcher(timeout=…)`)
        et pas seulement subie : notre attente d'arbitrage vit sous cette borne
        (`BornesArbitrage`), si bien qu'à l'expiration c'est nous qui rendons un
        `deny` motivé, jamais le CLI par échéance — dont la sémantique d'un hook
        expiré ne doit porter aucun fail-safe. Sans politique il n'y a pas de
        hook du tout, donc rien à borner : c'est le seul cas où la borne du SDK
        s'applique encore, et elle ne garde alors rien.

        `stderr` (#346) : le stderr du CLI — ou du shim, en mode isolé, ce qui y
        fait remonter jusqu'aux erreurs de `docker run` — est collecté ligne à
        ligne, borné, et accroché à l'exception d'un échec. C'est ce qui donne une
        cause à une tentative plantée, là où le SDK ne renvoyait qu'à un flux vide.

        `on_activite` (#479) reçoit, **pendant** l'exécution, ce que l'agent est
        en train de faire. Le SDK donne exactement la matière que le pilote lit
        déjà dans le `.jsonl` du CLI pour son `--verbeux` (#176) — appels
        d'outil, cibles, prose du modèle — et elle était jetée : `_absorbe`
        accumulait sans rien publier. Le régulateur monté ici la publie à débit
        borné, et il est **vidé dans un `finally`** : une tâche courte, ou une
        tâche qui meurt sur une exception, doit dire ses derniers gestes plutôt
        que de les emporter — c'est justement d'une tâche en échec qu'on veut
        savoir ce qu'elle faisait juste avant.

        `on_etapes` (#489) reçoit la **checklist** de l'agent, et depuis #1291
        par un verbe de Maestro : le serveur in-process `maestro` sert
        `tenir_checklist(etapes)` (`maestro.providers.checklist`, le contrat
        entier), et chaque appel alimente ce canal avec l'état complet de la
        liste. Ce fournisseur ne lit **plus aucun outil du CLI** : la checklist
        se lisait dans les appels `TodoWrite`, et elle est restée à 0/N le jour
        où le CLI a remplacé cet outil par `TaskCreate`/`TaskUpdate` (docs/44).
        Le canal n'est **pas régulé** : un agent pose sa liste et la recoche, pas
        plus d'une poignée de fois par tâche, et son appelant ne republie que ce
        qui a changé (`SuiviChecklist.rapporte`). Un régulateur y ajouterait une
        latence sur l'information qu'on veut la plus fraîche, pour borner un
        débit qui ne déborde pas.

        `on_arbitrage` (#582) fait porter au **serveur MCP in-process** `maestro`
        (`maestro.providers.arbitrage`) l'outil `demander_arbitrage(raison)` :
        l'agent qui s'apprête à quelque chose d'irréversible lève la main, l'appel
        attend la décision et la lui rend. C'est le seul des quatre canaux qui
        reparte vers l'agent, et le seul dont une panne se traduit en **refus
        servi** plutôt qu'en silence.

        `on_blocage` (#719) fait porter au **même** serveur l'outil
        `signaler_blocage(raison)` (`maestro.providers.blocage`) : l'agent qui
        bute le dit, tout de suite, avec sa raison. C'est le **contraire** du
        précédent sur le seul point qui compte — il n'attend rien et ne suspend
        jamais l'agent —, et c'est ce qui le laisse gratuit : aucune attente à
        mesurer, donc aucun `credit_arbitrage` à lui passer. Il ne touche pas non
        plus au statut de la tâche (docs/31 §3.4 : ce serait fausser la cascade
        de #43) ; il consigne, et l'agent poursuit.

        `on_decision` (#1024) fait porter au même serveur l'outil
        `consigner_decision(decision, raison)`
        (`maestro.providers.decision`) : l'agent qui a **tranché seul** écrit ce
        qu'il a décidé et pourquoi, au moment où il le décide. Jumeau de
        `on_blocage` sur tout ce qui compte — rien n'est soumis à personne, rien
        n'est attendu, l'agent n'est jamais suspendu, et rien n'entre au grand
        livre —, et son contraire sur ce qu'il transporte : l'un dit ce que
        l'agent **subit**, l'autre ce qu'il **fait**. C'est la seconde moitié du
        régime de docs/37 §2.2 : ce qui demande un humain se demande (les deux
        canaux d'arbitrage ci-dessus), tout le reste se tranche seul **et se
        consigne**.

        Ce serveur porte **N outils** depuis #718, et non plus un seul : ce qui
        décide de son contenu est `_outils_maestro`, ce qui décide de son montage
        est `_serveurs_mcp`. Le partage n'est pas cosmétique — c'est lui qui rend
        deux verbes ajoutés séparément (#719, #720) réellement indépendants, au
        lieu de les faire se croiser ici. Un serveur **sans aucun outil** n'est
        pas monté du tout, `demander_arbitrage` seul est monté exactement comme
        avant, et un seul des deux canaux armé ne monte que **son** verbe.

        Trois choix à ne pas défaire dans ce montage. Le serveur n'est **pas
        ajouté à `attendus`** (`_attendus_mcp` ne connaît que les serveurs
        déclarés) : `_attend_serveurs_mcp` existe pour le serveur externe qui met
        du temps à venir — un `npx -y` qui télécharge (#105) —, or un serveur SDK
        est servi **en process** par le SDK lui-même (`type: "sdk"`, déclaré au
        CLI dès l'initialisation) : il n'a rien à connecter, et l'y inscrire
        n'ajouterait qu'un risque de 60 s d'attente sur un canal dont l'absence ne
        doit jamais arrêter une tâche. Le **routage** n'a donc pas bougé non plus
        — session pilotée si et seulement si l'agent déclare des serveurs,
        exactement comme avant ce lot. Et il est monté **après** les serveurs
        déclarés, si bien qu'une déclaration homonyme ne peut pas masquer le canal
        d'un garde-fou (nom réservé, `arbitrage.NOM_SERVEUR`).

        Une politique de permissions (#110) le régit **comme n'importe quel
        outil** : une liste `allow` fermée qui ne le cite pas, ou un `deny`
        dessus, retire à l'agent la possibilité de lever la main. C'est le sens
        sûr — la classification, elle, ne dépend pas de lui — et le refus est
        tracé comme les autres.

        `credit_arbitrage` (#584) est ce que ce fournisseur **rend** à l'appelant
        des deux canaux ci-dessus : une fenêtre ouverte autour de chaque attente,
        et rien de plus. Elle est ouverte aux deux endroits où un appel de l'agent
        est réellement suspendu — le hook pour l'acte intercepté, l'outil MCP pour
        l'agent qui lève la main — parce que ce sont les deux seuls instants dont
        la durée soit celle du blocage. En particulier, elle se **referme quand le
        hook cesse d'attendre**, pas quand la demande aboutit : la demande reste
        en vol, l'agent, lui, a repris son travail.

        `on_courrier` (#720, `maestro.providers.courrier`) fait porter au même
        serveur l'outil `ecrire_a_un_pair(destinataire, message)` : l'agent
        adresse un mot à un autre agent du run, l'appelant le **consigne** au
        journal et le **publie** en best-effort sur la boîte du destinataire.
        C'est un canal de plus qui repart vers l'agent, et le seul à ce jour qui
        n'**attende** rien — d'où l'absence de fenêtre de crédit : personne n'est
        suspendu à une décision, l'appel rend la main aussitôt.

        Ce qu'il livre est une **trace adressée**, jamais une livraison, et
        `courrier.DESCRIPTION_OUTIL` le dit à l'agent : le transport est un pub/sub
        éphémère sans rejeu ni accusé de réception, et un agent n'existe que
        pendant sa tâche. C'est aussi pourquoi l'issue de la publication ne
        remonte pas jusqu'ici — elle ne prouverait rien de plus que son échec.

        `on_question` (#1023, `maestro.providers.question`) fait porter au même
        serveur l'outil `poser_une_question(question, hypothese, choix)` : l'agent
        demande un **renseignement** à l'utilisateur et son appel est suspendu
        jusqu'à la réponse. C'est le **second** canal qui attende quelque chose, et
        il reçoit donc le même `credit_arbitrage` que le premier — mais ce qu'il
        transporte est du **texte**, là où l'arbitrage transporte un booléen : les
        deux ne se remplacent pas, et une réponse n'a jamais autorisé un acte
        (EF-08, cf. le module).

        Il ne **borne rien** ici : l'attente est réglée par l'appelant, seul à
        pouvoir consigner les deux issues (réponse reçue, reprise sur hypothèse).
        Ce que ce fournisseur fait de `None` est donc une réponse servie à l'agent
        — « reprends sur ton hypothèse » — et jamais un refus.

        `on_processus` (#1279, `maestro.sandbox.confinement`) reçoit ce que la
        session a laissé derrière elle à sa clôture. Hors mode isolé, le CLI n'est
        plus lancé par le SDK mais par le **lanceur du confinement**, pointé en
        `cli_path` — la couture du mode isolé, et la seule que le SDK expose : il
        ne rend ni le processus ni le pid du CLI. Le lanceur range la session dans
        un arbre (Job Object, groupe de processus), l'arrête tout entier quand elle
        se ferme — succès, échec, annulation — et rend un relevé : les processus
        qui lui survivaient et qu'il a arrêtés, ceux qui ont **résisté** (nom et
        pid), ou pourquoi la session n'a pas pu être confinée. Il arrive ici **une
        fois la session fermée**, dans le `finally` : c'est justement d'une tâche en
        échec qu'on veut savoir ce qu'elle laissait tourner. Rien n'est appelé
        quand il n'y a rien à dire, et un callback qui lève ne casse jamais
        l'exécution observée. Le CLI confiné est celui que le SDK aurait pris
        (`_commande_du_cli`). En mode isolé, le conteneur jetable tient déjà ce
        rôle : la session n'a rien de plus à confiner.

        `effort` (#253) alimente l'option homonyme du SDK (`--effort` du CLI),
        après le même tamis que sur `generate` : c'est un **conseil de dépense**,
        au même titre que le modèle, et pas une borne — à la différence de
        `plafond_tours`, un effort mal réglé ne tue aucune tâche, il la rend
        seulement plus ou moins fouillée. À `None` — le défaut — rien n'est passé
        et le CLI garde le régime qu'il aurait eu sans ce lot.

        **La session ne démarre qu'une fois le point de contrôle éprouvé** (#1304).
        Dès qu'elle arme le hook — une politique ou une frontière —, une sonde
        (`maestro.providers.controle`) vérifie sur ce fournisseur réel qu'un refus
        de Maestro y est appliqué : un garde-fou qui ne tient plus est pire qu'un
        garde-fou absent, puisqu'on le croit en place. Son échec lève
        `GardeFouInoperant` (jamais relancé) ou `SondeNonConcluante` (relancée
        par le moteur) **avant** que l'agent ne reçoive sa tâche, et c'est la
        cause que le journal consigne. Voir `_point_de_controle_verifie`.

        `session` (#1513) se traduit en deux options publiques du SDK : la première
        exécution ouvre la conversation sous l'identifiant que Maestro a choisi
        (`session_id`), les suivantes la reprennent (`resume`) — le CLI la retrouve
        par cet identifiant dans le même `workspace`. Rien n'est lu de ce que le CLI
        rend pour la nommer.
        """
        # L'identité de Maestro pour les commits que l'agent fait lui-même (#1507) : il
        # commite son travail dans la convention du projet, et un poste sans identité
        # Git le lui refusait. L'environnement de la session, jamais le dépôt.
        env = self._auth_env() | GIT_IDENTITY_ENV
        cli_path: Path | None = None
        confinement: SessionConfinee | None = None
        if self._isolation is not None:
            cli_path = self._isolation.shim
            env |= self._isolation.env_sandbox(workspace, projet=projet)
        else:
            # Hors du conteneur jetable, plus rien n'emporte ce que la session
            # lance en arrière-plan : le lanceur du confinement s'en charge (#1279).
            # À l'intégrité basse (#1515), il fait naître le CLI abaissé, et ce que
            # l'agent écrit reçoit d'abord son étiquette. À tous les niveaux, il ne
            # laisse passer du poste que les variables nommées (#1312).
            basse = self._session_basse(workspace, projet)
            confinement = SessionConfinee.preparer(
                _commande_du_cli(),
                basse=basse,
                ambiantes=self._ambiantes_retenues(env, basse),
            )
            cli_path = confinement.lanceur
            env |= confinement.env
        # La frontière d'écriture du régime en place (#839) : armée si et
        # seulement si `workspace` **est** la racine du projet — un projet non
        # versionné se remplit dans sa racine, et ce que la copie garantissait
        # par absence doit l'être ici par refus. Worktree et `mkdtemp()` n'en
        # reçoivent aucune : leur régime ne bouge pas.
        frontiere = frontiere_de(workspace, projet)
        # La portée « projet » d'un cran d'arbitrage (#1226) : la racine est
        # l'espace de travail, et ce qui s'y trouvait déjà n'est relevé que là où
        # il n'y a ni fusion ni diff pour le rattraper. Rendue dans les trois
        # régimes — un cran borné doit être évaluable partout où il est écrit.
        portee = portee_de(workspace, projet)
        # Ce que le navigateur de Maestro écrirait dans la tâche sous un nom que
        # l'agent lui donne, posé sous son dossier de sorties (#1674). Import
        # différé, comme dans `_hook_permissions`.
        from maestro.agents.navigateur import redirection_des_sorties

        redirection = redirection_des_sorties(mcp_serveurs, espace=workspace)
        # La sonde de démarrage (#1304) : une session qui arme le point de
        # contrôle ne démarre pas tant qu'on ne sait pas qu'un refus y tient.
        # Sans politique ni frontière, Maestro ne pose aucun refus — rien à sonder.
        if politique is not None or frontiere is not None:
            try:
                # La sonde passe par le même lanceur que l'agent (#1279) : confinée
                # comme lui, et son relevé — elle ne lance rien — est remplacé par
                # celui de l'agent à sa clôture.
                await self._point_de_controle_verifie(
                    model=model, env=env, cli_path=cli_path, workspace=workspace
                )
            except BaseException:
                # Aucune session d'agent ne suivra : le dossier du relevé part ici.
                if confinement is not None:
                    confinement.solder()
                raise
        stderr = CollecteurStderr()
        serveurs = _serveurs_mcp(
            mcp_serveurs,
            _outils_maestro(
                on_arbitrage=on_arbitrage,
                on_blocage=on_blocage,
                on_decision=on_decision,
                credit=credit_arbitrage,
                on_courrier=on_courrier,
                on_question=on_question,
                on_etapes=on_etapes,
            ),
        )
        reprise, nommee = _reprise_de(session)
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            env=env,
            cwd=workspace,
            cli_path=cli_path,
            stderr=stderr,
            tools=list(tools),
            allowed_tools=list(tools),
            permission_mode="bypassPermissions",
            max_turns=plafond_tours,
            effort=self._effort_sdk(model, effort),
            mcp_servers=serveurs,
            strict_mcp_config=True,
            setting_sources=sans_reglages_du_poste(),
            skills=sans_skills_du_poste(),
            # Une capture relue par `Read` dépasse le défaut du SDK (#1277).
            max_buffer_size=PLAFOND_FLUX_OCTETS,
            resume=reprise,
            session_id=nommee,
            hooks=(
                {
                    "PreToolUse": [
                        HookMatcher(
                            hooks=[
                                _hook_permissions(
                                    politique,
                                    on_refus,
                                    on_arbitrage_acte,
                                    self._arbitrage,
                                    credit_arbitrage,
                                    frontiere=frontiere,
                                    portee=portee,
                                    redirection=redirection,
                                )
                            ],
                            # Posée, jamais subie (#583) : la borne par défaut du
                            # SDK est de 60 s, et c'est elle qui déciderait de
                            # l'issue d'un arbitrage si on la laissait faire.
                            timeout=self._arbitrage.borne_hook_s,
                        )
                    ]
                }
                # Sans politique, ni frontière, ni navigateur à rediriger, pas de
                # hook du tout — le régime d'avant #110, au bit près.
                if politique is not None or frontiere is not None or redirection is not None
                else None
            ),
        )
        # None quand personne n'écoute : `_absorbe` retombe alors exactement sur
        # son comportement d'avant ce lot, sans même composer de ligne.
        regulateur = None if on_activite is None else RegulateurActivite(on_activite)
        try:
            if not mcp_serveurs:
                return await _collect_response(
                    prompt,
                    options,
                    plafond_tours=plafond_tours,
                    stderr=stderr,
                    regulateur=regulateur,
                )
            return await _collect_response_pilotee(
                prompt,
                options,
                attendus=_attendus_mcp(mcp_serveurs),
                plafond_tours=plafond_tours,
                stderr=stderr,
                regulateur=regulateur,
            )
        finally:
            if regulateur is not None:
                regulateur.vider()
            if confinement is not None:
                _rendre_compte(confinement.solder(), on_processus)
            if self._isolation is not None:
                await _rapatrier(self._isolation, workspace, env)

    async def _point_de_controle_verifie(
        self,
        *,
        model: str,
        env: dict[str, str],
        cli_path: Path | None,
        workspace: Path,
    ) -> None:
        """Rend la main si un refus de Maestro tient chez ce fournisseur — lève sinon (#1304).

        Le verdict se **garde le temps de ce fournisseur** : ce que la sonde
        éprouve — le CLI qu'il lance, le SDK qui lui sert le hook — ne change pas
        d'une session à l'autre, et un run partage son fournisseur entre ses
        tâches. Chaque session consulte donc ce verdict à son démarrage, et la
        sonde ne se joue qu'à la première : payer un appel de modèle par tâche
        pour reprouver la même chose serait une dépense sans information.

        Ce qui est gardé, et ce qui ne l'est pas :

        - un refus qui **tient** : gardé ;
        - un garde-fou **inopérant** : gardé aussi, et relevé à chaque session —
          c'est une propriété du fournisseur, et le reprouver à chaque tâche ne
          ferait que payer le même constat ;
        - une sonde **non concluante**, ou une panne du fournisseur pendant la
          sonde : rien n'a été prouvé, donc rien n'est gardé, et la session
          suivante — ou la relance de celle-ci — la rejoue.

        Des sessions qui démarrent **ensemble** attendent la même sonde plutôt
        que d'en lancer une chacune. Elle court dans sa propre tâche, protégée
        (`shield`) : une session annulée pendant qu'elle l'attend ne l'annule pas
        pour les autres.
        """
        if self._garde_fou_inoperant is not None:
            raise GardeFouInoperant(str(self._garde_fou_inoperant))
        if self._point_de_controle_tenu:
            return
        boucle = asyncio.get_running_loop()
        en_vol = self._sonde_en_vol
        if en_vol is None or en_vol.done() or en_vol.get_loop() is not boucle:
            en_vol = boucle.create_task(
                self._sonde(model=model, env=env, cli_path=cli_path, workspace=workspace)
            )
            en_vol.add_done_callback(_absorbe_sonde)
            self._sonde_en_vol = en_vol
        await asyncio.shield(en_vol)

    async def _sonde(
        self,
        *,
        model: str,
        env: dict[str, str],
        cli_path: Path | None,
        workspace: Path,
    ) -> None:
        """Joue la sonde une fois, en lit le verdict sur son témoin, et le garde s'il est acquis.

        La session de sonde est montée **comme celle de l'agent** là où c'est ce
        qu'on éprouve — même modèle, même environnement (authentification, mode
        isolé), même CLI, même répertoire, même mode de permissions — et réduite
        au reste : aucun outil du CLI, un seul outil à elle, la vraie politique
        de Maestro qui le refuse, et le hook de production (`_hook_permissions`)
        comme point de contrôle. Le témoin (`controle.TemoinSonde`) relève ce que
        le point de contrôle a lu et ce que l'outil a subi ; la prose de l'agent
        de la sonde n'est pas lue.

        Une panne du fournisseur pendant la sonde remonte telle quelle — avec son
        stderr, et donc sa classification transitoire —, **sauf** si le témoin a
        déjà vu l'appel : ce qui a été constaté l'a été, et vaut verdict. Le
        plafond de tours de la sonde n'est pas une panne : il borne un agent qui
        insisterait après le refus, et le témoin a alors tout ce qu'il faut.
        """
        temoin = controle.TemoinSonde()
        erreur: Exception | None = None
        # Sous **son propre** collecteur (#1398) : la tâche asyncio de la sonde naît
        # dans le contexte de la session qui l'arme, et son usage tombait donc chez
        # la première tâche du run — ≈ 20 k tokens que `socle-nextjs` n'avait pas
        # consommés sur p5. Ce qu'elle a coûté part sur une ligne du run, panne
        # comprise : une sonde qui casse a quand même dépensé.
        with collect_usage() as depense:
            try:
                await _joue_sonde(
                    temoin, model=model, env=env, cli_path=cli_path, workspace=workspace
                )
            except TurnLimitReached:
                pass
            except Exception as exc:  # noqa: BLE001 — jugé sur le témoin juste en dessous
                erreur = exc
        report_run_usage(STEP_PROBE, NOM_ETAPE_SONDE, depense.total)
        if erreur is not None and not temoin.vus and not temoin.executions:
            raise erreur
        try:
            temoin.verdict()
        except GardeFouInoperant as exc:
            self._garde_fou_inoperant = exc
            raise
        self._point_de_controle_tenu = True


#: Le plafond de tours de la session de sonde : l'appel, puis le mot de la fin — et
#: un tour de marge pour un agent qui rappellerait l'outil une fois refusé.
TOURS_SONDE = 3

#: Le nom de la ligne du run qui porte ce que la sonde a coûté (#1398).
NOM_ETAPE_SONDE = "Sonde du point de contrôle"


async def _joue_sonde(
    temoin: controle.TemoinSonde,
    *,
    model: str,
    env: dict[str, str],
    cli_path: Path | None,
    workspace: Path,
) -> None:
    """La session de sonde du point de contrôle, jouée sur le fournisseur réel (#1304).

    Rendue **à part** de `ClaudeProvider._sonde` pour que ce qui décide — le
    témoin et son verdict — se lise sans monter de session, et que ce qui monte
    la session tienne ici, en une fonction : les options du SDK, le serveur de la
    sonde et son hook.

    Le hook est **celui de production** (`_hook_permissions`), appliqué à une
    vraie `PolitiqueOutils` : la sonde éprouve le chemin par lequel passe tout
    refus de Maestro, pas un double écrit pour elle. Il est seulement précédé du
    relevé du témoin, qui voit l'appel **tel que le point de contrôle le lit**.
    """
    # Import différé, comme dans `_hook_permissions` : `maestro.providers` ne
    # dépend pas de `maestro.agents` à l'exécution.
    from maestro.agents.permissions import PolitiqueOutils

    politique = PolitiqueOutils(deny=tuple(controle.POLITIQUE_SONDE["deny"]))
    point_de_controle = _hook_permissions(politique, None)

    async def hook_sonde(
        input_data: HookInput, tool_use_id: str | None, context: HookContext
    ) -> HookJSONOutput:
        temoin.voit(input_data)
        sortie: HookJSONOutput = await point_de_controle(input_data, tool_use_id, context)
        return sortie

    @tool(controle.NOM_OUTIL_SONDE, controle.DESCRIPTION_OUTIL_SONDE, {})
    async def sonder(args: dict[str, Any]) -> dict[str, Any]:
        return {"content": [{"type": "text", "text": temoin.execute()}]}

    stderr = CollecteurStderr()
    options = ClaudeAgentOptions(
        model=model,
        system_prompt=controle.CONSIGNE_SONDE,
        env=env,
        cwd=workspace,
        cli_path=cli_path,
        stderr=stderr,
        tools=[],
        permission_mode="bypassPermissions",
        max_turns=TOURS_SONDE,
        mcp_servers={
            controle.NOM_SERVEUR_SONDE: create_sdk_mcp_server(
                name=controle.NOM_SERVEUR_SONDE, tools=[sonder]
            )
        },
        strict_mcp_config=True,
        setting_sources=sans_reglages_du_poste(),
        skills=sans_skills_du_poste(),
        max_buffer_size=PLAFOND_FLUX_OCTETS,
        hooks={"PreToolUse": [HookMatcher(hooks=[hook_sonde])]},
    )
    await _collect_response(
        controle.PROMPT_SONDE, options, plafond_tours=TOURS_SONDE, stderr=stderr
    )


def _absorbe_sonde(sonde: asyncio.Task[None]) -> None:
    """Relève l'issue d'une sonde que plus personne n'attendait (#1304).

    Même raison que `_absorbe_arbitrage_tardif` : une session annulée pendant
    qu'elle attendait la sonde la laisse finir (`shield`), et une issue en échec
    que personne ne relève serait signalée par asyncio comme une exception jamais
    lue. Le verdict, lui, est déjà gardé par le fournisseur — rien n'est perdu.
    """
    if not sonde.cancelled():
        sonde.exception()


def _commande_du_cli() -> tuple[str, ...] | None:
    """Le CLI que la session confinée lance (#1279) — celui que le SDK aurait pris.

    Le SDK ne lance plus lui-même le CLI d'une session outillée : il lance le
    lanceur du confinement, à qui il faut nommer la commande à confiner. C'est le
    choix que le SDK faisait sans `cli_path` — le CLI **embarqué** dans son
    paquet, sinon le `claude` du PATH —, résolu par `maestro.installation`, qui
    le montre aussi dans les Paramètres (#1622) : un seul endroit pour les deux.
    `None` quand il n'y a ni l'un ni l'autre, et la session tourne alors sans
    confinement — en le disant.
    """
    _, chemin = cli_claude_resolu()
    return (str(chemin),) if chemin is not None else None


async def _rapatrier(isolation: IsolationConfig, workspace: Path, env: Mapping[str, str]) -> None:
    """Ramène dans le dépôt de la personne ce que l'agent a commité dans le conteneur (#1602).

    Joué ici, en fin de session, et non par le shim : le SDK ne laisse au processus
    du CLI que quelques secondes après la fin de session avant de le terminer, et un
    rapatriement coupé en chemin laisserait la branche avancée sur un index périmé.
    Hors de la boucle (`to_thread`) : il lance un conteneur jetable.

    Best-effort, comme `_rendre_compte` : un refus — historique réécrit par l'agent,
    démon qui ne répond plus — est journalisé, et ne perd rien, puisque le contenu de
    l'espace est porté sur la branche par la sauvegarde du démontage. Lever ici
    masquerait l'exception qui a peut-être condamné la session.
    """
    try:
        await asyncio.to_thread(isolation.rapatrier, workspace, env)
    except Exception as exc:  # noqa: BLE001 — le rapatriement ne casse jamais la session
        _LOG.warning("Commits du conteneur non rapatriés (%s) : %s", workspace, exc)


def _rendre_compte(
    releve: ReleveConfinement, on_processus: Callable[[ReleveConfinement], None] | None
) -> None:
    """Remet le relevé du confinement à l'appelant — rien quand il n'y a rien à dire.

    Best-effort, comme les autres canaux d'observation : un callback qui lève ne
    doit ni casser la tâche, ni masquer l'exception qu'elle propage peut-être.
    """
    if on_processus is None or releve.vide:
        return
    try:
        on_processus(releve)
    except Exception:  # noqa: BLE001 — l'observation ne casse jamais l'observé
        return


def _outil_arbitrage(
    on_arbitrage: Arbitre, credit: CreditArbitrage | None = None
) -> SdkMcpTool[Any]:
    """L'outil `demander_arbitrage(raison)` servi à l'agent (#582).

    Un seul outil, dont l'appel **attend** la décision et rend à l'agent de quoi
    enchaîner. La forme de la réponse ne s'invente pas ici — elle vit dans
    `maestro.providers.arbitrage`, avec le reste du vocabulaire, pour rester
    lisible sans monter de session SDK.

    Trois refus se ressemblent et n'ont pas la même cause ; aucun n'est rendu en
    **erreur d'outil**, ce qui inviterait l'agent à réessayer contre la décision
    qu'on vient de lui rendre :

    - **raison vide** : rien n'a été soumis à personne, donc rien n'est refusé —
      on le lui dit et il rappelle l'outil. Lui servir un refus l'enverrait
      renoncer à une action sur laquelle nul n'a été consulté ;
    - **refus du garde-fou** (dont le fail-safe « pas de validateur ») : la
      décision, motivée, rendue telle quelle ;
    - **canal en erreur** : le callback a levé. On refuse — une panne du canal de
      décision n'a jamais autorisé une action —, et on ne laisse surtout pas
      l'exception remonter : elle tuerait la tâche au moment précis où l'agent
      se montrait prudent.

    L'outil est rendu **séparément de son serveur** pour qu'on puisse l'appeler
    tel quel : ce qui décide ici tient en une poignée de lignes, et les éprouver
    ne doit pas coûter un CLI, un sous-processus et un quota (tests → #579).

    `credit` (#584) mesure l'attente : ici, elle n'est bornée par rien — l'agent
    a levé la main et *attend sa réponse*, il n'y a pas d'échéance de hook à
    respecter — et c'est justement le canal où un délai par tâche faisait le plus
    de dégâts. Un `timeout_s` de dix minutes tuait une tâche dont l'agent s'était
    montré prudent, ce qui apprend exactement le contraire de ce qu'on veut lui
    apprendre. La fenêtre couvre le seul `await` qui bloque, et pas la
    composition de la réponse.
    """

    @tool(NOM_OUTIL, DESCRIPTION_OUTIL, SCHEMA_ENTREE)
    async def demander_arbitrage(args: dict[str, Any]) -> dict[str, Any]:
        raison = str(args.get("raison") or "").strip()
        if not raison:
            texte = RAISON_MANQUANTE
        else:
            try:
                with _fenetre_arbitrage(credit):
                    approuve, detail = await on_arbitrage(raison)
            except Exception as exc:  # noqa: BLE001 — refus servi, jamais une tâche tuée
                approuve, detail = False, CANAL_EN_ERREUR.format(cause=exc)
            texte = reponse(approuve, detail)
        return {"content": [{"type": "text", "text": texte}]}

    return demander_arbitrage


def _outil_courrier(on_courrier: courrier.Courrier) -> SdkMcpTool[Any]:
    """L'outil `ecrire_a_un_pair(destinataire, message)` servi à l'agent (#720).

    Un verbe de plus sur le porte-outils (#718), et le seul à ce jour qui
    n'attende **rien** : il consigne et rend la main. Toute la forme de ce qu'il rend vit dans
    `maestro.providers.courrier`, avec le reste du vocabulaire, pour rester
    lisible sans monter de session SDK — et pour que la promesse qu'on tient
    (une trace adressée) s'écrive au même endroit que la réserve qui l'impose.

    Quatre réponses se ressemblent et n'ont pas la même cause ; aucune n'est
    rendue en **erreur d'outil**, ce qui inviterait l'agent à rejouer un appel
    dont on vient de lui dire ce qu'il faut en faire :

    - **destinataire vide** : côté transport, c'est la *diffusion* — le mot
      partirait dans toutes les boîtes, celle du relais de handoff comprise. On
      ne l'écrit pas et on demande un nom ;
    - **destinataire réservé** : `RELAY_AGENT` n'est pas un pair mais la boucle
      elle-même (cf. `courrier.destinataire_reserve`). Même refus, autre motif —
      et le texte dit où aller à la place ;
    - **message vide** : rien n'a été soumis à personne, donc rien n'est refusé.
      C'est un champ à remplir, pas une décision ;
    - **canal en erreur** : le callback a levé. On le dit — c'est le seul cas où
      l'agent apprend que *rien* n'a été écrit, donc le seul qui change quelque
      chose pour lui — et on ne laisse surtout pas l'exception remonter : elle
      tuerait la tâche au moment précis où l'agent essayait d'être utile.

    Aucune fenêtre de crédit d'arbitrage ici (#584), et ce n'est pas un oubli :
    ce verbe ne **suspend** rien. Le crédit mesure le temps qu'un agent passe à
    attendre une personne ; ici personne n'est attendu, et la seule attente est
    celle d'une écriture de journal.

    L'outil est rendu **séparément de son serveur**, comme `_outil_arbitrage` et
    pour la même raison : ce qui décide ici tient en une poignée de lignes, et
    les éprouver ne doit coûter ni CLI, ni sous-processus, ni quota (tests →
    #721).
    """

    @tool(courrier.NOM_OUTIL, courrier.DESCRIPTION_OUTIL, courrier.SCHEMA_ENTREE)
    async def ecrire_a_un_pair(args: dict[str, Any]) -> dict[str, Any]:
        destinataire = str(args.get("destinataire") or "").strip()
        message = str(args.get("message") or "").strip()
        if not destinataire:
            texte = courrier.DESTINATAIRE_MANQUANT
        elif courrier.destinataire_reserve(destinataire):
            texte = courrier.DESTINATAIRE_RESERVE.format(relais=destinataire)
        elif not message:
            texte = courrier.MESSAGE_MANQUANT.format(destinataire=destinataire)
        else:
            try:
                await on_courrier(destinataire, message)
            except Exception as exc:  # noqa: BLE001 — servi à l'agent, jamais une tâche tuée
                texte = courrier.CANAL_EN_ERREUR.format(cause=exc)
            else:
                texte = courrier.MOT_CONSIGNE.format(destinataire=destinataire)
        return {"content": [{"type": "text", "text": texte}]}

    return ecrire_a_un_pair


def _outil_question(
    on_question: question.Questionneur, credit: CreditArbitrage | None = None
) -> SdkMcpTool[Any]:
    """L'outil `poser_une_question(question, hypothese, choix)` servi à l'agent (#1023).

    Le quatrième verbe du porte-outils (#718), et le **second** qui attende
    quelque chose — mais pas la même chose que le premier : `demander_arbitrage`
    soumet un acte et reçoit un oui/non, celui-ci pose une question et reçoit du
    texte. Toute la forme de ce qu'il rend vit dans `maestro.providers.question`,
    avec les deux frontières qui l'ont dessiné, pour rester lisible sans monter de
    session SDK.

    Quatre réponses se ressemblent et n'ont pas la même cause ; aucune n'est
    rendue en **erreur d'outil** — même raison qu'en #582 et #720 : une erreur
    invite à réessayer, or dans trois cas sur quatre il n'y a rien à réessayer
    tout de suite.

    - **question vide** : rien n'a été posé à personne, donc rien n'est refusé.
      C'est un champ à remplir ;
    - **hypothèse vide** : la question n'est **pas posée**, et ce n'est pas un
      formalisme. L'attente est bornée : sans hypothèse, l'agent n'aurait rien à
      reprendre à la borne et le journal rien à consigner — la question se
      terminerait sur un silence, c'est-à-dire sur le défaut qu'on répare ;
    - **réponse reçue** : servie telle qu'elle a été écrite, avec la suite à
      donner ;
    - **personne n'a répondu** (`None`) : ce n'est **pas** un refus et on ne le
      dit pas comme tel. L'agent reprend sur son hypothèse, qu'on lui recopie, et
      on lui dit que la question reste posée — c'est la nuance de
      `arbitrage.motif_attente`, ici sur un canal où l'attente a une issue par
      défaut au lieu d'un appel écarté.

    Et un cinquième cas, le **canal en erreur** : le callback a levé. On le dit —
    l'agent attendait quelque chose, donc son échec change quelque chose pour lui
    — et on ne laisse surtout pas l'exception remonter : elle tuerait la tâche au
    moment précis où l'agent cherchait à bien faire.

    `credit` (#584) mesure l'attente, et la fenêtre couvre **le seul `await` qui
    bloque** — pas la composition de la réponse. C'est le canal où un délai par
    tâche ferait le plus de dégâts après celui de l'arbitrage : un `timeout_s` de
    dix minutes tuerait une tâche dont l'agent a eu la prudence de demander plutôt
    que de deviner, ce qui lui apprendrait exactement le contraire de ce qu'on
    veut lui apprendre.

    L'outil est rendu **séparément de son serveur**, comme ses trois voisins et
    pour la même raison : ce qui décide ici tient en une poignée de lignes, et les
    éprouver ne doit coûter ni CLI, ni sous-processus, ni quota — c'est ce que
    fait `tests/test_questions_agents.py` (#1027), qui appelle cet outil comme le
    ferait le SDK et lit le texte servi à l'agent.
    """

    @tool(question.NOM_OUTIL, question.DESCRIPTION_OUTIL, question.SCHEMA_ENTREE)
    async def poser_une_question(args: dict[str, Any]) -> dict[str, Any]:
        texte = str(args.get("question") or "").strip()
        hypothese = str(args.get("hypothese") or "").strip()
        choix = question.choix_nettoyes(args.get("choix"))
        if not texte:
            reponse_servie = question.QUESTION_MANQUANTE
        elif not hypothese:
            reponse_servie = question.HYPOTHESE_MANQUANTE
        else:
            try:
                with _fenetre_arbitrage(credit):
                    recue = await on_question(texte, choix, hypothese)
            except Exception as exc:  # noqa: BLE001 — servi à l'agent, jamais une tâche tuée
                reponse_servie = question.CANAL_EN_ERREUR.format(
                    cause=exc, hypothese=hypothese
                )
            else:
                reponse_servie = (
                    question.reponse_recue(recue)
                    if recue is not None
                    # `None` n'est pas un refus : personne n'a dit non, personne
                    # n'a lu. La borne, elle, n'est **pas nommée à l'agent** —
                    # elle vit chez l'appelant (cf. `Questionneur`), et la
                    # recopier ici en ferait un second support à tenir d'accord
                    # pour un chiffre qui n'apprend rien à qui doit reprendre son
                    # travail. Le journal, lui, la porte : c'est là qu'on la lit.
                    else question.sans_reponse(hypothese)
                )
        return {"content": [{"type": "text", "text": reponse_servie}]}

    return poser_une_question


def _outil_blocage(on_blocage: blocage.Signaleur) -> SdkMcpTool[Any]:
    """L'outil `signaler_blocage(raison)` servi à l'agent (#719).

    Le jumeau de `_outil_arbitrage` à une chose près, et c'est **toute** la
    différence : il n'y a **aucun `await`**. L'appel consigne et rend la main
    dans le même tour ; l'agent n'est jamais suspendu, personne n'est sollicité,
    rien ne lui répondra. Le vocabulaire est importé **qualifié**
    (`blocage.NOM_OUTIL`…) parce que les deux verbes nomment leurs constantes
    pareil — deux `RAISON_MANQUANTE` dans le même fichier finiraient par se
    servir l'une pour l'autre, et l'agent lirait le message de l'autre canal.

    Deux issues, et aucune n'est rendue en **erreur d'outil** — même raison
    qu'en #582 : une erreur invite à réessayer, or il n'y a rien à réessayer ici.

    - **raison vide** : rien n'est consigné et on le lui dit. Consigner « bloqué,
      sans plus » remplirait la frise du seul fait qu'elle montrait déjà (le
      troisième critère de #355), en lui ôtant le seul que ce verbe apporte ;
    - **canal en erreur** : le callback a levé. On le lui dit aussi, et surtout
      on ne laisse pas l'exception remonter — elle tuerait la tâche à l'instant
      précis où l'agent signale qu'il a un problème, ce qui est la pire des
      façons de lui apprendre à parler.

    Rendu **séparément de son serveur** comme son jumeau : ce qui décide tient en
    quelques lignes, et les éprouver ne doit coûter ni CLI, ni sous-processus, ni
    quota (tests → #721).
    """

    @tool(blocage.NOM_OUTIL, blocage.DESCRIPTION_OUTIL, blocage.SCHEMA_ENTREE)
    async def signaler_blocage(args: dict[str, Any]) -> dict[str, Any]:
        raison = str(args.get("raison") or "").strip()
        if not raison:
            texte = blocage.RAISON_MANQUANTE
        else:
            try:
                on_blocage(raison)
            except Exception as exc:  # noqa: BLE001 — dit à l'agent, jamais une tâche tuée
                texte = blocage.CANAL_EN_ERREUR.format(cause=exc)
            else:
                texte = blocage.BLOCAGE_CONSIGNE
        return {"content": [{"type": "text", "text": texte}]}

    return signaler_blocage


def _outil_decision(on_decision: decision.Consigneur) -> SdkMcpTool[Any]:
    """L'outil `consigner_decision(decision, raison)` servi à l'agent (#1024).

    Le jumeau de `_outil_blocage` — **aucun `await`** : l'appel écrit et rend la
    main dans le même tour, l'agent n'est jamais suspendu, personne n'est
    sollicité, rien ne lui répondra. Le vocabulaire est importé **qualifié**
    (`decision.NOM_OUTIL`…) parce que les verbes d'écriture nomment leurs
    constantes pareil — deux `CANAL_EN_ERREUR` dans le même fichier finiraient
    par se servir l'un pour l'autre, et l'agent lirait le message d'un autre
    canal.

    Trois issues, et aucune n'est rendue en **erreur d'outil** — même raison
    qu'en #582 et #719 : une erreur invite à réessayer *le même appel*, or ici il
    faut le rappeler **autrement**, ou pas du tout.

    - **décision vide** : rien n'est écrit. Consigner « j'ai décidé » sans dire
      quoi remplirait le journal du seul fait qu'on savait déjà — qu'un agent
      travaille ;
    - **raison vide** : rien n'est écrit non plus, et c'est ce qui distingue ce
      verbe de ses voisins. Une décision sans motif ne se conteste pas, donc ne
      se vérifie pas après coup — et « vérifiable après coup » est la condition
      même à laquelle le parent #1019 ouvre l'autonomie ;
    - **canal en erreur** : le callback a levé. On le lui dit, et surtout on ne
      laisse pas l'exception remonter — elle tuerait la tâche à l'instant précis
      où l'agent rend compte de lui-même, ce qui est la pire des façons de lui
      apprendre à le faire.

    Rendu **séparément de son serveur** comme ses trois voisins : ce qui décide
    tient en quelques lignes, et les éprouver ne doit coûter ni CLI, ni
    sous-processus, ni quota — c'est ce que fait `tests/test_decisions_autonomes.py`
    (#1027), qui appelle cet outil comme le ferait le SDK et lit le texte servi à
    l'agent.
    """

    @tool(decision.NOM_OUTIL, decision.DESCRIPTION_OUTIL, decision.SCHEMA_ENTREE)
    async def consigner_decision(args: dict[str, Any]) -> dict[str, Any]:
        quoi = str(args.get("decision") or "").strip()
        raison = str(args.get("raison") or "").strip()
        if not quoi:
            texte = decision.DECISION_MANQUANTE
        elif not raison:
            texte = decision.RAISON_MANQUANTE
        else:
            try:
                on_decision(quoi, raison)
            except Exception as exc:  # noqa: BLE001 — dit à l'agent, jamais une tâche tuée
                texte = decision.CANAL_EN_ERREUR.format(cause=exc)
            else:
                texte = decision.DECISION_CONSIGNEE
        return {"content": [{"type": "text", "text": texte}]}

    return consigner_decision


def _outil_checklist(on_etapes: checklist.Releveur) -> SdkMcpTool[Any]:
    """L'outil `tenir_checklist(etapes)` servi à l'agent (#1291).

    Le plus mince des verbes du serveur, et c'est voulu : tout ce qu'il fait —
    lire l'entrée, dire une faute, alimenter le canal, accuser réception — vit
    dans `maestro.providers.checklist.servir`, qui ne sait rien du SDK. Ce qui
    reste ici est la seule chose propre à ce fournisseur : l'enveloppe `@tool` et
    la forme de la réponse MCP. Un autre fournisseur outillé servirait le même
    contrat en changeant d'enveloppe, et c'est tout l'objet de #1291 — la
    checklist ne dépend plus d'un outil du CLI, qu'une version nouvelle retire ou
    renomme sans prévenir (docs/44).

    Jumeau de `_outil_decision` sur le reste : **aucun `await`**, l'agent n'est
    jamais suspendu, et aucune issue n'est rendue en **erreur d'outil** — une
    entrée invalide se récrit, un canal en panne ne se rejoue pas.

    Rendu **séparément de son serveur** comme ses voisins : il s'éprouve en
    l'appelant comme le ferait le SDK, sans CLI ni quota
    (`tests/test_checklist_tache.py`).
    """

    @tool(checklist.NOM_OUTIL, checklist.DESCRIPTION_OUTIL, checklist.SCHEMA_ENTREE)
    async def tenir_checklist(args: dict[str, Any]) -> dict[str, Any]:
        return {"content": [{"type": "text", "text": checklist.servir(args, on_etapes)}]}

    return tenir_checklist


@contextmanager
def _fenetre_arbitrage(credit: CreditArbitrage | None) -> Iterator[None]:
    """Ouvre la fenêtre d'attente du crédit quand il y en a un (#584), sinon ne fait rien.

    Le canal est optionnel — un appelant qui n'a pas de délai à défendre n'a rien
    à mesurer —, et ce petit adaptateur évite d'écrire deux fois le même `await`
    sous un `if`. Deux corps à tenir d'accord pour une différence de mesure
    seraient le premier moyen qu'une des deux branches cesse d'être arbitrée.
    """
    if credit is None:
        yield
        return
    with credit.attente():
        yield


def _outils_maestro(
    *,
    on_arbitrage: Arbitre | None = None,
    on_blocage: blocage.Signaleur | None = None,
    on_decision: decision.Consigneur | None = None,
    credit: CreditArbitrage | None = None,
    on_courrier: courrier.Courrier | None = None,
    on_question: question.Questionneur | None = None,
    on_etapes: checklist.Releveur | None = None,
) -> list[SdkMcpTool[Any]]:
    """Les outils que le serveur `maestro` a **effectivement** à porter (#718).

    Le point d'extension du serveur, et le seul : un verbe nouveau (#719, #720,
    #1024) s'y ajoute en un `if` et une ligne, sans toucher ni à `run_agent`, ni
    au porte-outils, ni au montage. C'est tout l'objet de ce lot — deux verbes
    écrits en parallèle se croiseraient ici, sur deux lignes voisines, plutôt
    qu'au milieu du corps de `run_agent`.

    Chaque outil est **conditionné à son canal** : sans callback, personne n'est
    au bout du fil, et servir à l'agent un verbe qui n'aboutit nulle part est
    pire que ne pas le lui servir. La liste rendue peut donc être vide — c'est
    un état normal, que `_serveurs_mcp` traite comme tel.

    Les canaux sont **indépendants** : un run peut servir l'arbitrage sans le
    courrier, l'inverse, tous ou aucun. Rien ici ne les ordonne, et l'ordre de la
    liste n'a pas de sens pour le SDK — c'est celui de la lecture.

    `on_question` (#1023) est le cinquième, et il prend le `credit` comme le
    premier : ce sont les deux seuls verbes qui **suspendent** l'agent, donc les
    deux seuls dont l'attente ne doit pas être facturée au délai de la tâche.

    `on_etapes` (#1291) est le sixième, la checklist de la tâche. Il était le
    seul canal de `run_agent` à ne pas avoir de verbe : on le remplissait en
    lisant l'outil de liste du CLI. C'est cette lecture que ce verbe remplace, et
    il suit la règle commune — sans canal, pas de verbe.
    """
    outils: list[SdkMcpTool[Any]] = []
    if on_arbitrage is not None:
        outils.append(_outil_arbitrage(on_arbitrage, credit))
    if on_blocage is not None:
        outils.append(_outil_blocage(on_blocage))
    if on_decision is not None:
        outils.append(_outil_decision(on_decision))
    if on_courrier is not None:
        outils.append(_outil_courrier(on_courrier))
    if on_question is not None:
        outils.append(_outil_question(on_question, credit))
    if on_etapes is not None:
        outils.append(_outil_checklist(on_etapes))
    return outils


def _serveur_maestro(outils: Sequence[SdkMcpTool[Any]]) -> McpServerConfig:
    """Le serveur MCP **in-process** `maestro` et les N outils qu'il porte (#582, #718).

    In-process (`type: "sdk"`) et non stdio : il n'y a ni processus à lancer ni
    connexion à attendre — le SDK le sert lui-même, et les callbacks que ses
    outils ferment vivent dans la boucle du moteur, là où sont le garde-fou et le
    journal. C'est aussi pourquoi il ne rejoint jamais les `attendus` de
    `_attend_serveurs_mcp` (cf. `run_agent` et `_attendus_mcp`).

    Il ne décide de rien : ni de ce qu'il porte (`_outils_maestro`), ni du fait
    qu'on le monte (`_serveurs_mcp`). Un outil de plus ne se voit donc pas ici,
    et un serveur vide n'y arrive jamais.
    """
    return create_sdk_mcp_server(name=NOM_SERVEUR, tools=list(outils))


def _serveurs_mcp(
    mcp_serveurs: Sequence[ServeurMcp],
    outils_maestro: Sequence[SdkMcpTool[Any]],
) -> dict[str, McpServerConfig]:
    """Les serveurs MCP de la session : ceux que l'agent déclare, puis le nôtre (#582, #718).

    Deux invariants du montage vivent ici, et nulle part ailleurs :

    - **en dernier**, à dessein : le nom est réservé (`arbitrage.NOM_SERVEUR`),
      et une déclaration homonyme (`core/mcp/<agent>.json`) ne masque pas le
      canal d'un garde-fou. C'est le sens sûr des deux ;
    - **rien à monter, rien de monté** : un serveur sans outil serait un canal
      qui promet sans servir — l'agent y lirait une surface d'écriture vide, et
      la politique de permissions gouvernerait un nom qui ne répond à personne.
      L'absence de canal, elle, n'a jamais à arrêter une tâche (règle de #582) :
      on ne monte pas, et rien d'autre ne change.

    Le troisième invariant — le serveur reste **hors des `attendus`** — se lit
    dans `_attendus_mcp`, qui ne connaît que les serveurs déclarés.
    """
    serveurs: dict[str, McpServerConfig] = {s.nom: _config_mcp_sdk(s) for s in mcp_serveurs}
    if outils_maestro:
        serveurs[NOM_SERVEUR] = _serveur_maestro(outils_maestro)
    return serveurs


def _attendus_mcp(mcp_serveurs: Sequence[ServeurMcp]) -> frozenset[str]:
    """Les serveurs dont on attend la connexion — les **déclarés**, et eux seuls (#582).

    Le serveur `maestro` en est absent par construction : il n'est pas dans
    `mcp_serveurs`, il n'a rien à connecter, et l'attendre ferait risquer 60 s de
    silence (`_attend_serveurs_mcp`) sur un canal dont l'absence ne doit jamais
    arrêter une tâche. Séparé de `_serveurs_mcp` pour que l'invariant se vérifie
    sans monter de session — pas parce que le calcul serait compliqué.
    """
    return frozenset(s.nom for s in mcp_serveurs)


def _hook_permissions(  # noqa: C901
    politique: PolitiqueOutils | None,
    on_refus: TraceOutil | None,
    on_arbitrage_acte: ArbitreActe | None = None,
    bornes: BornesArbitrage | None = None,
    credit: CreditArbitrage | None = None,
    *,
    frontiere: FrontiereEcriture | None = None,
    portee: PorteeProjet | None = None,
    redirection: RedirectionDesSorties | None = None,
) -> Callable[[HookInput, str | None, HookContext], Any]:
    """Le hook PreToolUse : applique la politique de l'agent, et **arme l'arbitrage** (#110, #583).

    Consulté par le CLI avant **chaque** appel d'outil, y compris sous
    `bypassPermissions` (seul point de contrôle restant dans ce mode). Il rend
    désormais les trois crans de la politique (#580) et non plus deux :

    - `PASSE` → sortie vide, le flux normal continue ;
    - `REFUS` → `permissionDecision: deny` motivé, le modèle lit le motif et
      poursuit sa tâche — comportement de #110, inchangé ;
    - `ARBITRAGE` → l'appel est **suspendu** : la demande part sur
      `on_arbitrage_acte` avec l'outil et ses arguments (`maestro.acte`, #581),
      et l'issue décide. Approuvée, l'appel passe ; refusée, `deny` motivé.

    `frontiere` (#839) est la **frontière d'écriture** du régime en place — celui
    où l'espace de travail est la racine d'un projet non versionné
    (`maestro.sandbox.en_place`). Elle est consultée **avant** la politique, sur
    les seuls outils de fichiers : un chemin qui sort de la racine, passe par un
    lien symbolique ou que le périmètre exclut est refusé par le même `deny`
    motivé qu'un refus de politique, tracé par le même `on_refus`. Avant et non
    après, parce qu'un appel que la frontière interdit n'a pas à déranger un
    humain : un `ask` sur `Write` ne s'arbitre pas pour un `.env`. Elle est le
    seul motif d'un hook **sans politique** (`politique=None`) : sans elle il
    n'y aurait rien à consulter, et le hook n'est alors même pas monté.

    `portee` (#1226) est ce qui permet au hook d'appliquer la **portée** d'une
    entrée `ask` (`maestro.agents.permissions.EntreeArbitrage.portee`). La
    politique dit la règle — *ce cran vaut tant que l'acte reste dans le projet* —
    et ne voit qu'un nom d'outil ; ce hook est le seul endroit où les **arguments**
    de l'appel sont là, donc le seul qui puisse répondre. Hors de la portée, le
    cran ne s'applique plus et le **défaut** reprend la main (`DECIDEUR_DEFAUT`) :
    une portée borne un cran, elle n'en ajoute pas un troisième — c'est
    exactement ce que [docs/32 §8](../../docs/32-decision-cran-orchestrateur.md)
    réservait à sa porte 2. `None` : rien à évaluer, donc une portée déclarée
    fait retomber sur le défaut, dans le sens sûr. Ce décideur-là **part avec la
    demande** (#1278) : l'appelant ne voit qu'un nom d'outil, et redemander le
    cran à la politique rendait `auto` à un appel que ce hook venait de sortir
    de sa portée — le garde-fou l'accordait d'office, sans personne.

    Depuis #586, l'arbitrage a un **décideur** (`DecisionOutil.decideur`), et le
    hook en applique un lui-même : `auto` — celui qui ne désigne personne — est
    tracé puis laissé passer, sans canal ni attente. Tout le reste (`humain`, le
    défaut) part sur `on_arbitrage_acte` : le hook ne sait pas *qui* est au bout,
    et n'a pas à le savoir — c'est le garde-fou qui route
    (`maestro.engine.guardrails`), sur le cran que la demande porte. Ce partage
    n'a pas bougé quand #715 a retiré le cran `orchestrateur` : le hook ne
    connaissait déjà que `auto` et « les autres ».

    ⚠ `on_arbitrage_acte` n'est pas `on_arbitrage` (#582) : celui-ci intercepte
    un acte, celui-là relaie une demande que l'agent a formulée. Ils aboutissent
    au même validateur et ne transportent pas la même chose — voir
    `maestro.providers.arbitrage`.

    **La borne du hook ne décide jamais à notre place**, et c'est tout l'objet du
    ticket. `HookMatcher.timeout` borne la durée d'un hook (60 s par défaut) et
    la sémantique d'un hook expiré appartient au CLI : elle ne doit pas porter le
    fail-safe. L'attente est donc bornée **sous** cette borne
    (`BornesArbitrage.attente_effective`), et à son expiration c'est **nous** qui
    répondons — `deny` motivé « arbitrage en cours ».

    ⚠ L'attente expirée n'**annule pas** la demande : le `shield` la laisse en
    vol, ce que dit le motif servi à l'agent. C'est la différence entre « refusé »
    et « pas encore tranché ». Son issue est absorbée
    (`_absorbe_arbitrage_tardif`), comme celle d'une réalisation détachée par le
    moteur (#64) : sans cela, une décision qui arrive après coup serait signalée
    par asyncio comme une exception jamais relevée.

    Elle n'est plus **perdue** pour autant (#584) : l'appelant la range dans la
    mémoire de la tâche (`maestro.deliberation.MemoireArbitrage`) et le rappel du
    même acte par l'agent la retrouve sans rouvrir de demande. Le partage vit
    là-bas et pas ici, à dessein — ce hook ne connaît ni la tâche, ni le run, ni
    qui tranche, et deux appels au même outil n'ont d'identité commune que du
    côté qui compose la demande.

    `credit` (#584) est la **fenêtre d'attente** rendue à l'appelant : ouverte
    juste avant de se suspendre, refermée dès que ce hook cesse d'attendre —
    verdict rendu ou borne atteinte —, jamais quand la demande aboutit. C'est
    exactement la durée pendant laquelle l'appel de l'agent est resté en
    suspens, et c'est elle que l'appelant déduit du délai de la tâche.

    Les **trois issues** (approuvée, refusée, toujours en attente) passent par
    `on_refus`, le canal de traçage de l'exécuteur (journal + fil temps réel) —
    comme un refus de politique aujourd'hui. Un acte sensible parti sur accord
    humain doit laisser la même trace qu'un acte écarté : c'est le seul endroit
    où le run dira plus tard *qui* a laissé passer *quoi*.

    Le *quoi* est écrit en toutes lettres depuis #1282 : la trace de **tout** appel
    arbitré — passé par `auto`, accordé, refusé, écarté, ou refusé faute de canal —
    porte son **acte**, l'outil et ses arguments rédigés puis bornés
    (`arbitrage.acte_trace`). Sans lui, le run `3fe501fc0878` disait « appel de
    l'outil 'Bash' laissé passer » une douzaine de fois, sans qu'on sache qu'un de
    ces appels écrivait dans `/tmp`. L'acte va à la **trace** et pas au motif servi
    à l'agent, qui sait ce qu'il vient d'appeler. Les refus de politique et de
    frontière n'en portent pas : aucun arbitrage ne s'y est joué, et leur motif
    nomme déjà ce qui les a déclenchés.

    Deux **fail-safe**, dans l'esprit d'EF-08/ENF-04 : un outil classé `ask` sans
    canal d'arbitrage câblé est refusé (jamais approuvé par défaut), et un canal
    qui lève l'est aussi (bus en panne — même règle que
    `Guardrails.demande_validation` depuis #9).

    Et un troisième **en amont de tout** (#1304) : un appel dont le nom ne se lit
    pas, ou dont l'entrée n'est pas un objet, est **refusé avec son motif**
    (`maestro.providers.controle`). Il rendait `{}` jusque-là — « laisser
    passer » —, si bien qu'un CLI qui aurait déplacé ces champs ouvrait la
    frontière, la politique et la portée d'un seul coup, sans un mot. Le hook ne
    devine plus rien de ce qu'il ne sait pas lire.

    `redirection` (#1674, `maestro.agents.navigateur.RedirectionDesSorties`) pose
    sous son dossier de sorties ce que le navigateur de Maestro écrirait sous un nom
    que l'agent lui donne — l'adaptateur le résoudrait contre la tâche. Elle ne
    s'applique qu'à un appel **qui passe**, après la frontière, la politique et
    l'arbitrage : elle ne refuse rien et ne rouvre rien. L'appel passe alors avec
    `permissionDecision: allow` et son `updatedInput`, la forme par laquelle le CLI
    remet à l'outil une entrée réécrite ; sous `bypassPermissions`, cet `allow` ne
    lève rien de plus que la sortie vide. Elle est un motif de plus de monter le
    hook, jamais de jouer la sonde : celle-ci éprouve qu'un refus tient, et une
    redirection n'en pose aucun.

    Le hook ne lève jamais : un traçage en échec est avalé — l'observation ne
    casse pas l'exécution observée.
    """
    # Import différé : `maestro.providers` ne dépend pas de `maestro.agents` à
    # l'exécution (cf. le bloc TYPE_CHECKING plus haut). Payé une fois, à la
    # construction du hook, jamais à chaque appel d'outil.
    from maestro.agents.permissions import Verdict

    bornes = bornes or BornesArbitrage()

    def trace(outil: str, motif: str, decideur: Decideur | None = None) -> None:
        """Signale l'issue à l'exécuteur — un traçage en panne ne change rien au verdict.

        `decideur` n'accompagne que l'issue d'un **arbitrage** (#1278), la seule
        dont le cran puisse différer de celui de la politique : le reste se
        trace comme avant, et un canal qui ne le lit pas n'en voit rien.
        """
        if on_refus is None:
            return
        try:
            if decideur is None:
                on_refus(outil, motif)
            else:
                on_refus(outil, motif, decideur)
        except Exception:  # noqa: BLE001, S110 — le traçage ne casse jamais l'exécution
            pass

    def refuse(
        outil: str, motif: str, decideur: Decideur | None = None, acte: str = ""
    ) -> HookJSONOutput:
        """Compose le `deny` du hook après l'avoir tracé — le seul chemin de refus.

        `acte` (#1282) ne va qu'à la trace : l'agent lit le motif seul.
        """
        trace(outil, avec_acte(motif, acte), decideur)
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": motif,
            }
        }

    async def arbitre(
        outil: str, motif: str, entree: object, decideur: Decideur
    ) -> HookJSONOutput:
        """Suspend l'appel le temps de l'arbitrage, et rend son issue — toujours à l'heure.

        `decideur` part avec la demande (#1278) : c'est celui que ce hook a
        retenu, portée comprise, et l'appelant n'a pas à le redemander.

        `acte` (#1282) est composé une fois, depuis l'entrée **brute** : les
        arguments de la demande sont déjà bornés, et une rédaction qui passerait
        après la borne pourrait laisser un fragment de secret en clair.
        """
        acte = acte_trace(outil, entree)
        if on_arbitrage_acte is None:
            return refuse(outil, motif_sans_arbitre(outil), decideur, acte)
        attente = asyncio.ensure_future(
            on_arbitrage_acte(outil, arguments_depuis(entree), motif, decideur)
        )
        try:
            # La fenêtre se referme ici, avec le `with` — pas avec `attente`, qui
            # peut survivre à ce hook. C'est la durée du **blocage de l'appel**,
            # la seule que l'appelant puisse honnêtement rendre à la tâche.
            with _fenetre_arbitrage(credit):
                approuve, detail = await asyncio.wait_for(
                    asyncio.shield(attente), bornes.attente_effective
                )
        except TimeoutError:
            # Deux causes que le type ne distingue pas : notre attente qui expire
            # (la demande est encore en vol, donc `attente` n'est pas soldée) et
            # la demande elle-même qui lève un `TimeoutError` — un bus qui coupe.
            # Elles ne se réparent pas au même endroit, et rendre le motif de
            # l'une pour l'autre enverrait chercher une décision humaine là où
            # c'est un transport qui est tombé.
            if attente.done() and not attente.cancelled() and attente.exception():
                return refuse(outil, motif_panne(outil, attente.exception()), decideur, acte)
            attente.add_done_callback(_absorbe_arbitrage_tardif)
            return refuse(outil, motif_attente(outil, bornes.attente_effective), decideur, acte)
        except Exception as exc:  # noqa: BLE001 — fail-safe : un canal en panne ne passe pas
            return refuse(outil, motif_panne(outil, exc), decideur, acte)
        if not approuve:
            return refuse(outil, motif_refus(outil, detail), decideur, acte)
        # Approuvé : on trace, et on rend la sortie vide plutôt qu'un `allow`
        # explicite — l'appel n'a pas besoin d'être *forcé*, il a besoin de ne
        # plus être suspendu, et sous `bypassPermissions` il n'y a rien à lever.
        trace(outil, avec_acte(motif_approbation(outil, detail), acte), decideur)
        return {}

    def dispense_de_lecture(outil: str, entree: object) -> bool:
        """L'appel est-il une **lecture**, donc rien à faire trancher (#1197) ?

        « Lire n'est pas exécuter » était une consigne de playbook (#1102) ; c'est
        ici qu'elle devient une règle. Un agent dont les commandes sont classées
        `ask`/`humain` commençait sa tâche par lister son projet au shell, donc
        par attendre quelqu'un — pendant une tâche, personne ne vient (EF-08), et
        le scénario de référence S3 restait « en attente d'arbitrage ».

        Deux bornes, et aucune n'ouvre quoi que ce soit :

        - la question ne se pose qu'**en dernier**, après la politique et après
          `auto`. Un `Bash` en `deny` reste donc refusé — la dispense retire une
          attente, jamais un refus —, et un `Bash` en `auto` garde sa **trace**,
          qui est tout ce qui le distingue d'un `allow` (#586) : ce qu'on retire
          ici est l'attente d'une **personne**, et rien d'autre ;
        - elle ne donne **pas plus que `Read`** (`OUTIL_LECTURE`) : une politique
          qui arbitre ou refuse l'ouverture de fichiers ne se contourne pas d'un
          `cat`.

        Il n'y en a **pas de troisième**, et c'est une décision prise sur pièces :
        borner en plus la dispense aux commandes qui ne *nomment* aucun chemin
        exclu punissait le geste juste — le premier passage réel du banc écrit
        `find . -path ./.git -prune … | grep -v node_modules`, où les chemins
        exclus sont nommés **pour être évités** — sans rien fermer, un
        `grep -rn motif .` lisant le `.env` sans le nommer. Ce qui borne les
        secrets reste où il est : la frontière sur les outils de fichiers (#839),
        les exclusions du périmètre, la rédaction des valeurs (#109).
        """
        if politique is None or politique.decide(OUTIL_LECTURE).verdict is not Verdict.PASSE:
            return False
        return lecture_sans_arbitrage(outil, entree)

    async def decide(input_data: HookInput) -> HookJSONOutput:
        # Fermé par défaut (#1304) : un appel qu'on ne sait pas nommer, ou dont
        # l'entrée n'est pas un objet, est refusé — jamais laissé au flux normal.
        # Tout ce qui suit repose sur ces deux lectures, et un CLI qui les
        # déplacerait ouvrirait sinon la frontière, la politique et la portée
        # d'un coup, sans un mot. La sonde de démarrage le dit avant l'agent.
        outil = controle.nom_outil(input_data)
        if outil is None:
            return refuse(controle.OUTIL_SANS_NOM, controle.motif_sans_nom())
        entree = controle.entree_outil(input_data)
        if entree is None:
            return refuse(outil, controle.motif_entree_illisible(outil))
        if frontiere is not None:
            motif_frontiere = frontiere.refus(outil, entree)
            if motif_frontiere is not None:
                return refuse(outil, motif_frontiere)
        if politique is None:
            return {}
        decision = politique.decide(outil)
        if decision.verdict is Verdict.PASSE:
            return {}
        if decision.verdict is Verdict.REFUS:
            return refuse(outil, decision.motif)
        # La portée borne le cran (#1226) : dedans il vaut ce qu'il dit, dehors
        # c'est le défaut qui reprend la main. Évaluée ici et nulle part
        # ailleurs, parce que c'est ici, et seulement ici, que les arguments de
        # l'appel existent. Sans portée déclarée, `hors_de_portee` rend "" et
        # tout ce qui suit est au bit près le régime d'avant ce lot.
        sortie = hors_de_portee(decision.portee, portee, outil, entree)
        # Un arbitrage sans cran lisible escalade (#586) : c'est le repli que
        # l'arbitre du moteur appliquait quand il redemandait la politique.
        decideur = DECIDEUR_DEFAUT if sortie else (decision.decideur or DECIDEUR_DEFAUT)
        motif = motif_hors_portee(decision.motif, sortie) if sortie else decision.motif
        if decideur is Decideur.AUTO:
            # Le cran qui ne désigne personne (#586) : rien à soumettre, donc
            # rien à attendre — et surtout aucun canal requis. Le faire passer
            # par `arbitre` le ferait refuser (`motif_sans_arbitre`) chez tout
            # appelant qui exécute hors de la Control Tower, c'est-à-dire
            # refuser un acte dont la politique dit qu'il n'a personne à
            # déranger. Il laisse quand même sa trace : c'est la seule chose qui
            # le distingue d'un `allow` — et depuis #1282 elle dit **ce qui** est
            # passé, pas seulement que quelque chose est passé.
            trace(outil, avec_acte(motif_auto(outil), acte_trace(outil, entree)))
            return {}
        if dispense_de_lecture(outil, entree):
            # Rien n'est tracé, et c'est la même règle que `Verdict.PASSE` : il
            # n'y a pas d'acte à consigner. Ce que l'agent a fait reste visible
            # au fil temps réel, qui rend ses appels d'outils (#479).
            return {}
        return await arbitre(outil, motif, entree, decideur)

    async def hook(
        input_data: HookInput, tool_use_id: str | None, context: HookContext
    ) -> HookJSONOutput:
        sortie = await decide(input_data)
        # Une sortie non vide est un refus : rien à poser. La sortie vide est un
        # appel qui passe, et c'est le seul que la redirection regarde (#1674).
        if sortie or redirection is None:
            return sortie
        outil = controle.nom_outil(input_data)
        entree = controle.entree_outil(input_data)
        if outil is None or entree is None:  # pragma: no cover - `decide` les a refusés
            return sortie
        redirigee = redirection.entree(outil, entree)
        if redirigee is None:
            return sortie
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "updatedInput": redirigee,
            }
        }

    return hook


def _absorbe_arbitrage_tardif(attente: asyncio.Future[tuple[bool, str]]) -> None:
    """Absorbe l'issue d'un arbitrage qui a dépassé notre attente (#583).

    Pendant exact de `_absorbe_issue_tardive` côté moteur (#64), et pour la même
    raison : la demande est restée en vol après que le hook a répondu, donc son
    issue — décision tardive ou exception du bus — arrive quand plus personne ne
    l'attend. Sans cette relève, asyncio signalerait une « exception never
    retrieved » sur un objet dont on a déjà rendu le verdict.

    Ce qu'elle ne fait **toujours pas**, et c'est voulu : elle ne rattrape rien.
    Le rattrapage d'une décision tardive vit chez l'appelant (#584,
    `maestro.deliberation.MemoireArbitrage`), qui seul sait de quel acte il
    s'agit et à quelle tâche il appartient. Ici on absorbe, et c'est tout — un
    fournisseur qui retiendrait des décisions tiendrait un état de garde-fou
    dans une couche de transport.
    """
    if not attente.cancelled():
        attente.exception()


def _erreur_plafond(plafond_tours: int | None, detail: object) -> TurnLimitReached:
    """Compose l'erreur typée du plafond de tours en **nommant la borne appliquée** (#239).

    Le plafond étant réglé par agent, un « plafond atteint » qui ne dit pas
    *lequel* n'apprend rien : le message porte donc le nombre de tours
    effectivement passé au SDK. Sans borne posée — le chemin texte (`generate`),
    qui n'en fixe jamais, et depuis #494 le **cas courant** des exécutions
    outillées — il n'y a aucun chiffre à citer : le message nomme alors le signal
    reçu, `max_turns`, plutôt que d'inventer une valeur que nous n'avons pas posée.
    C'est un chemin qu'on ne s'attend plus guère à emprunter (rien ne borne la
    boucle quand `--max-turns` n'est pas passé), et c'est bien pourquoi il doit
    rester lisible : s'il se produit, la borne vient d'ailleurs que d'ici.
    """
    borne = f"{plafond_tours} tours" if plafond_tours is not None else "max_turns"
    return TurnLimitReached(f"plafond de tours atteint ({borne}) : {detail}")


def _depassement_flux(exc: BaseException) -> PlafondFluxDepasse | None:
    """L'erreur typée d'un message de flux au-delà du plafond de lecture — `None` sinon (#1277).

    Le SDK signale le dépassement par une `CLIJSONDecodeError`, la classe qu'il
    lève aussi pour une ligne réellement illisible : seul son libellé les sépare
    (`_MARQUEUR_PLAFOND_FLUX`). Une ligne illisible reste ce qu'elle était — un
    aléa du sous-processus, laissé à la relance.

    Le message recopie la mesure du SDK (taille lue, plafond) sans la
    reformuler : c'est le fait, et un libellé qu'on réécrirait cesserait d'être
    exact au premier changement du SDK. Le reste dit ce qu'un humain doit en
    faire, et surtout ce qu'il ne doit pas en conclure : ce n'est pas un aléa.
    """
    if not isinstance(exc, CLIJSONDecodeError) or _MARQUEUR_PLAFOND_FLUX not in exc.line:
        return None
    return PlafondFluxDepasse(
        f"plafond du flux fournisseur dépassé ({exc.original_error}) : un seul "
        "message de la session porte plus que ce que Maestro accepte de lire, le "
        "plus souvent une image ou un document que l'agent vient de lire. Ce "
        "fichier est toujours sur le disque et une nouvelle tentative le "
        "relirait : l'échec n'est pas relancé."
    )


#: Les erreurs typées d'un message de l'assistant (`AssistantMessage.error`) qui
#: disent que le fournisseur **refuse de servir** (#1543) : la limite de sa fenêtre
#: d'usage, et le solde épuisé. Les autres valeurs du même champ — authentification,
#: requête invalide, panne du serveur — ne se lèvent pas en attendant, et restent
#: ce qu'elles étaient.
_ERREURS_LIMITE: frozenset[str] = frozenset({"rate_limit", "billing_error"})

#: Le motif d'épreuve (#1609) de chaque erreur typée d'un message de l'assistant
#: (`AssistantMessage.error`, un littéral du SDK).
_MOTIF_ERREUR_SDK: dict[str, str] = {
    "authentication_failed": "authentification",
    "billing_error": "facturation",
    "rate_limit": "limite",
    "invalid_request": "requete",
    "server_error": "serveur",
    "unknown": "inconnu",
}

#: Le statut d'un `RateLimitEvent` qui annonce un **refus** (#1543). Les deux
#: autres (`allowed`, `allowed_warning`) rapportent la fenêtre en cours : le CLI
#: ouvre chaque session sur un `allowed`, limite atteinte ou non — le piège de
#: #203, où un run est parti dormir après avoir livré son ticket.
_STATUT_REFUS = "rejected"

#: Le statut HTTP qu'un `ResultError` du SDK porte en attribut (`api_error_status`)
#: quand l'API a refusé l'appel pour cause de limite.
_STATUT_HTTP_LIMITE = 429


class _VeilleLimite:
    """Ce que le flux du CLI a dit, **en types**, d'une limite d'usage (#1543).

    Elle relève trois signaux typés du flux, qui ne sont jamais le texte d'une
    erreur (docs/44) : un `RateLimitEvent` au statut `rejected` (avec son heure de
    reprise), un `AssistantMessage` dont l'erreur est une limite, et — à la
    sortie — le statut 429 qu'un `ResultError` porte en attribut. Le run
    `0300f3ffdddf` est ce qui l'a fait naître : son « You've hit your session
    limit » ne correspondait à aucun des libellés cherchés, et la tâche s'est
    soldée en échec.

    Elle ne décide de rien pendant la session. Ce n'est qu'à son **échec**
    qu'elle est consultée (`limite`), et c'est la règle de #203 : une session qui
    va au bout de son tour n'a rien à reprendre, quoi qu'elle ait vu passer.
    """

    def __init__(self) -> None:
        self.refus = False
        self.reprise_a: datetime | None = None
        self._texte = ""

    def releve(self, message: object) -> None:
        """Retient d'un message du flux ce qu'il dit d'une limite — rien s'il n'en dit rien.

        Tolérante par construction, comme toute lecture du flux ici : un message d'un
        SDK plus ancien, qui ne porte pas encore le champ, ne dit rien d'une limite.
        """
        if isinstance(message, RateLimitEvent):
            info = message.rate_limit_info
            if getattr(info, "status", None) == _STATUT_REFUS:
                self.refus = True
                self.reprise_a = _instant(getattr(info, "resets_at", None)) or self.reprise_a
        elif (
            isinstance(message, AssistantMessage)
            and getattr(message, "error", None) in _ERREURS_LIMITE
        ):
            self.refus = True
            texte = " ".join(
                block.text for block in message.content if isinstance(block, TextBlock)
            ).strip()
            self._texte = texte or self._texte

    def limite(self, exc: BaseException) -> LimiteUsageAtteinte | None:
        """La limite qui a coupé la session, si c'en est une — `None` pour tout autre échec."""
        statut_http = exc.api_error_status if isinstance(exc, ResultError) else None
        if not self.refus and statut_http != _STATUT_HTTP_LIMITE:
            return None
        dit = self._texte or str(exc)
        return LimiteUsageAtteinte(
            f"le fournisseur a opposé sa limite d'usage : {dit}", reprise_a=self.reprise_a
        )


def _instant(valeur: object) -> datetime | None:
    """L'instant d'un horodatage Unix du flux — `None` s'il n'en est pas un.

    En secondes selon le contrat du SDK (`RateLimitInfo.resets_at`) ; une valeur
    en millisecondes, que la chaîne du dépôt a déjà rencontrée (docs/10 § 11.4),
    est ramenée aux secondes plutôt que lue mille fois trop loin.
    """
    if isinstance(valeur, bool) or not isinstance(valeur, int | float) or valeur <= 0:
        return None
    secondes = valeur / 1000 if valeur > 100_000_000_000 else valeur
    try:
        return datetime.fromtimestamp(secondes, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _avec_stderr(exc: _E, stderr: CollecteurStderr | None) -> _E:
    """Accroche à `exc` ce que le CLI a écrit sur stderr — ou la mention qu'il s'est tu (#346).

    Une seule règle, sans cas particulier : **toute** exception qui sort du flux
    SDK repart avec le résumé du collecteur. Ni le type ni le message ne changent
    (c'est un attribut), donc la classification transitoire / non transitoire et
    les erreurs typées de la frontière restent exactement ce qu'elles étaient — le
    stderr ne fait que voyager jusqu'au journal, où l'exécuteur le consigne.
    """
    if stderr is None:
        return exc
    return attache_stderr(exc, stderr.resume())


async def _message_avec_images(
    prompt: str, images: Sequence[ImageJointe]
) -> AsyncIterator[dict[str, Any]]:
    """Le message utilisateur d'un appel qui montre des images — le flux d'entrée du SDK (#1163).

    **Un seul** message : les images d'abord, le texte ensuite, dans le même tour.
    Deux messages feraient deux tours, et le modèle répondrait au premier sans
    avoir lu la consigne. La forme des blocs est celle de l'API Anthropic
    (`{"type": "image", "source": {"type": "base64", …}}`), que le CLI relaie telle
    quelle ; les octets voyagent en base64 parce que le flux est du JSON.
    """
    contenu: list[dict[str, Any]] = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image.type_media,
                "data": base64.b64encode(image.octets).decode("ascii"),
            },
        }
        for image in images
    ]
    contenu.append({"type": "text", "text": prompt})
    yield {
        "type": "user",
        "message": {"role": "user", "content": contenu},
        "parent_tool_use_id": None,
    }


async def _collect_response(
    prompt: str | AsyncIterable[dict[str, Any]],
    options: ClaudeAgentOptions,
    *,
    plafond_tours: int | None = None,
    stderr: CollecteurStderr | None = None,
    regulateur: RegulateurActivite | None = None,
) -> str:
    """Déroule `query`, assemble le texte de la réponse et signale l'usage (ticket #8).

    Les noms d'outils sont relevés au fil des blocs `ToolUseBlock` ; le message
    final `ResultMessage` porte tokens, coût et durée API — le tout est remonté
    via `maestro.telemetry.report_usage` (sans effet hors `collect_usage()`).

    Le **plafond de tours** (`max_turns`) est mué en `TurnLimitReached` (#91) :
    c'est le contrat de la couche d'abstraction — le moteur reconnaît ainsi un
    garde-fou déterministe (jamais relancé) sans lire d'erreur propre au SDK.
    `plafond_tours` est la borne posée par l'appelant — `None` quand il n'en pose
    pas, ce qui est le défaut depuis #494 comme ce l'a toujours été sur le chemin
    texte : elle nomme la limite dans le message (#239). Le dépassement du
    **plafond de lecture du flux** suit le même régime (#1277,
    `_depassement_flux`) : mué en `PlafondFluxDepasse`, jamais relancé, sur les
    trois chemins de collecte.

    `stderr` (#346) est le collecteur branché sur les options : tout échec repart
    avec ce que le CLI a écrit, faute de quoi l'exception du SDK renvoie à un flux
    que personne n'a lu.

    `regulateur` (#479) publie l'activité au fil du flux — None quand personne
    n'écoute. La checklist de l'agent n'en part plus depuis #1291 : elle arrive
    par son verbe, servi par le serveur `maestro`, et le flux n'est plus lu pour
    elle.

    L'usage est signalé **tour par tour** depuis #835 (`_CompteurTours`), et non
    plus une fois au `ResultMessage` : c'est ce qui permet au moteur de relever
    ce qu'une tâche a consommé pendant qu'elle tourne. Le total soldé n'a pas
    bougé d'un token — voir `_absorbe`.

    Une **limite d'usage** qui coupe la session est muée en `LimiteUsageAtteinte`
    (#1543), sur les signaux typés du flux (`_VeilleLimite`) : c'est elle que le
    moteur attend, puis reprend — jamais un échec à relancer.
    """
    parts: list[str] = []
    outils: list[str] = []
    compteur = _CompteurTours()
    veille = _VeilleLimite()
    try:
        async for message in query(prompt=prompt, options=options):
            veille.releve(message)
            _absorbe(message, parts, outils, regulateur, compteur=compteur)
    except Exception as exc:
        if _MARQUEUR_MAX_TURNS in str(exc):
            raise _avec_stderr(_erreur_plafond(plafond_tours, exc), stderr) from exc
        if (depassement := _depassement_flux(exc)) is not None:
            raise _avec_stderr(depassement, stderr) from exc
        if (limite := veille.limite(exc)) is not None:
            raise _avec_stderr(limite, stderr) from exc
        _avec_stderr(exc, stderr)
        raise
    return "".join(parts)


async def _stream_response(  # noqa: C901
    prompt: str,
    options: ClaudeAgentOptions,
    *,
    stderr: CollecteurStderr | None = None,
) -> AsyncIterator[str]:
    """Déroule `query` en **incréments de texte**, usage signalé comme ailleurs (#693).

    Le pendant streamé de `_collect_response`, et non une variante de celle-ci :
    ce qu'elles absorbent n'est pas la même matière. Avec
    `include_partial_messages`, le flux porte **les deux** — les `StreamEvent`
    au fil de l'écriture, puis l'`AssistantMessage` complet qui les récapitule —
    et prendre les deux compterait chaque phrase deux fois. Le texte vient donc
    des seuls événements de flux, l'`AssistantMessage` ne servant plus qu'à
    relever les outils pour `StepUsage.tools`.

    ⚠ Le repli n'est pas un ornement : si le CLI n'émet **aucun** événement de
    flux (version antérieure au drapeau, sortie sans partiels), ne lire que les
    deltas rendrait une réponse **vide** — l'échec le plus coûteux qui soit, car
    il ne ressemble pas à un échec : le fil dirait « l'agent a rendu une réponse
    vide » sur une réponse que le modèle a bel et bien écrite. On rend alors, en
    un seul morceau, le texte de l'`AssistantMessage` — c'est-à-dire exactement
    ce que la frontière fait par défaut pour un fournisseur qui ne streame pas.
    Le drapeau `diffuse` est ce qui empêche les deux sources de se cumuler.

    L'usage (`ResultMessage`) et le stderr suivent le régime de l'autre chemin,
    au mot près : un flux qui casse repart avec ce que le CLI a écrit (#346), et
    `error_max_turns` reste mué en `TurnLimitReached` (#91) même si aucune borne
    n'est posée ici — le chemin texte n'en fixe pas (`_erreur_plafond` nomme
    alors le signal reçu).
    """
    parts: list[str] = []
    outils: list[str] = []
    diffuse = False
    veille = _VeilleLimite()
    try:
        async for message in query(prompt=prompt, options=options):
            veille.releve(message)
            if isinstance(message, StreamEvent):
                texte = _delta_texte(message.event)
                if texte:
                    diffuse = True
                    yield texte
            elif isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        parts.append(block.text)
                    elif isinstance(block, ToolUseBlock) and block.name not in outils:
                        outils.append(block.name)
            elif isinstance(message, ResultMessage):
                report_usage(_usage_from_result(message, tuple(outils)))
    except Exception as exc:
        if _MARQUEUR_MAX_TURNS in str(exc):
            raise _avec_stderr(_erreur_plafond(None, exc), stderr) from exc
        if (depassement := _depassement_flux(exc)) is not None:
            raise _avec_stderr(depassement, stderr) from exc
        if (limite := veille.limite(exc)) is not None:
            raise _avec_stderr(limite, stderr) from exc
        _avec_stderr(exc, stderr)
        raise
    if not diffuse and parts:
        yield "".join(parts)


def _delta_texte(evenement: object) -> str:
    """Le texte porté par un événement de flux de l'API — `""` pour tout le reste (#693).

    Un `StreamEvent` transporte l'événement **brut** de l'API Anthropic : seuls
    les `content_block_delta` de type `text_delta` portent la réponse en train de
    s'écrire. Tout le reste — `message_start`, `content_block_start`, `ping`,
    deltas d'entrée d'outil, et ce que l'API ajoutera demain — ne dit rien du
    texte et ne rend donc rien.

    La lecture est **tolérante par construction** plutôt que gardée par un
    schéma, et c'est la même règle que `maestro.providers.activite.cible_depuis` :
    un événement d'une forme qu'on ne connaît pas encore vaut « rien à publier »,
    jamais une exception au milieu d'une réponse. Une frontière qui casserait sur
    un champ inattendu ferait d'une nouveauté d'API une panne de chat.
    """
    if not isinstance(evenement, dict) or evenement.get("type") != "content_block_delta":
        return ""
    delta = evenement.get("delta")
    if not isinstance(delta, dict) or delta.get("type") != "text_delta":
        return ""
    texte = delta.get("text")
    return texte if isinstance(texte, str) else ""


async def _collect_response_pilotee(
    prompt: str,
    options: ClaudeAgentOptions,
    *,
    attendus: frozenset[str],
    plafond_tours: int | None = None,
    stderr: CollecteurStderr | None = None,
    regulateur: RegulateurActivite | None = None,
) -> str:
    """Comme `_collect_response`, mais en session pilotée : serveurs MCP connectés d'abord.

    Le CLI ouvre sa session sans attendre ses serveurs MCP (statut « pending »),
    et n'enregistre leurs outils qu'à la connexion : en one-shot, le premier
    tour du modèle partirait sans eux (constat du pilote #105). La session
    pilotée (`ClaudeSDKClient`) n'envoie donc `prompt` qu'une fois tous les
    serveurs `attendus` connectés (`_attend_serveurs_mcp` — échec propre sinon).

    En mode piloté, le CLI signale un résultat en échec (`error_max_turns`,
    `error_during_execution`…) par un `ResultMessage` d'erreur au lieu d'une
    exception : il est mué ici en `TurnLimitReached`/`RuntimeError` pour rendre
    les deux chemins indistinguables vus du moteur.

    `stderr` (#346) suit la même règle que sur l'autre chemin : l'échec repart
    avec ce que le CLI a écrit. Le `try` enveloppe **tout** le bloc, l'ouverture
    de session comprise — un CLI qui meurt au démarrage est précisément le cas
    où l'exception du SDK n'apprend rien.

    La **limite d'usage** (#1543) suit le régime des deux autres chemins : relevée
    sur le flux typé, muée en `LimiteUsageAtteinte` à l'échec — jamais à la place
    d'un plafond de tours, que le moteur sait déjà nommer.
    """
    parts: list[str] = []
    outils: list[str] = []
    compteur = _CompteurTours()
    veille = _VeilleLimite()
    try:
        async with ClaudeSDKClient(options) as client:
            await _attend_serveurs_mcp(client, attendus)
            await client.query(prompt)
            async for message in client.receive_response():
                veille.releve(message)
                _absorbe(message, parts, outils, regulateur, compteur=compteur)
                if isinstance(message, ResultMessage) and message.is_error:
                    detail = message.result or message.subtype
                    if _MARQUEUR_MAX_TURNS in message.subtype:
                        raise _erreur_plafond(plafond_tours, detail)
                    raise RuntimeError(f"Claude Code returned an error result: {detail}")
    except TurnLimitReached as exc:
        _avec_stderr(exc, stderr)
        raise
    except Exception as exc:
        if (depassement := _depassement_flux(exc)) is not None:
            raise _avec_stderr(depassement, stderr) from exc
        if (limite := veille.limite(exc)) is not None:
            raise _avec_stderr(limite, stderr) from exc
        _avec_stderr(exc, stderr)
        raise
    return "".join(parts)


async def _attend_serveurs_mcp(client: ClaudeSDKClient, attendus: frozenset[str]) -> None:
    """Bloque jusqu'à la connexion des serveurs `attendus`, sinon `McpServerUnavailable`.

    Sonde le statut réel des serveurs de la session (`get_mcp_status`) :
    tous connectés → la session peut commencer ; un serveur en échec
    (`_MCP_STATUTS_ECHEC` : démarrage/connexion en échec, authentification
    requise, désactivé) → erreur propre immédiate, serveur et cause nommés ;
    encore en attente à l'échéance (`_MCP_CONNEXION_MAX_S`) → idem, un
    « pending » sans fin est un serveur qui ne viendra pas. C'est la garantie
    du contrat #104 : l'agent ne travaille jamais amputé de ses capacités.

    Chaque serveur en cause voyage aussi **en donnée** sur l'exception (#1181,
    `ServeurInjoignable`), son statut traduit dans les mots de Maestro
    (`_MCP_ETATS_MAESTRO`) : c'est ce que le moteur lit pour suspendre la tâche
    et proposer la procédure du registre. Le message, lui, ne change pas.
    """
    echeance = monotonic() + _MCP_CONNEXION_MAX_S
    while True:
        statuts = await client.get_mcp_status()
        etats: dict[str, McpServerStatus] = {
            str(entree.get("name")): entree
            for entree in statuts.get("mcpServers", ())
            if isinstance(entree, dict)
        }
        echecs: list[str] = []
        en_attente: list[str] = []
        injoignables: list[ServeurInjoignable] = []
        attente: list[ServeurInjoignable] = []
        for nom in sorted(attendus):
            etat = etats.get(nom)
            if etat is None:
                en_attente.append(f"{nom} : absent de la session")
                attente.append(ServeurInjoignable(nom, MCP_SANS_REPONSE, "absent de la session"))
            elif etat.get("status") in _MCP_STATUTS_ECHEC:
                cause = etat.get("error") or f"état « {etat.get('status')} »"
                echecs.append(f"{nom} : {cause}")
                injoignables.append(
                    ServeurInjoignable(
                        nom,
                        _MCP_ETATS_MAESTRO[str(etat.get("status"))],
                        str(etat.get("error") or ""),
                    )
                )
            elif etat.get("status") != "connected":
                en_attente.append(f"{nom} : connexion en cours")
                attente.append(ServeurInjoignable(nom, MCP_SANS_REPONSE, "connexion en cours"))
        if echecs:
            raise McpServerUnavailable(
                "serveur(s) MCP indisponible(s) — " + " ; ".join(echecs) + ".",
                injoignables,
            )
        if not en_attente:
            return
        if monotonic() >= echeance:
            raise McpServerUnavailable(
                "serveur(s) MCP indisponible(s) — toujours pas connecté(s) après "
                f"{_MCP_CONNEXION_MAX_S:g} s : " + " ; ".join(en_attente) + ".",
                attente,
            )
        await asyncio.sleep(_MCP_SONDAGE_S)


def _absorbe(  # noqa: C901
    message: Any,
    parts: list[str],
    outils: list[str],
    regulateur: RegulateurActivite | None = None,
    *,
    compteur: _CompteurTours | None = None,
) -> None:
    """Absorbe un message du flux SDK : texte et outils relevés, usage signalé (#8).

    Facteur commun des deux chemins (`query` one-shot, session pilotée) : les
    blocs texte s'ajoutent à `parts`, chaque outil vu une fois à `outils`, et le
    `ResultMessage` remonte tokens/coût/durée via `report_usage` — y compris sur
    un résultat en échec (le coût d'un `error_max_turns` compte au grand livre).

    Avec `compteur` (#835), l'usage est signalé **au fil des tours** et non plus
    d'un bloc à la fin : chaque `AssistantMessage` porte le bloc `usage` de
    l'appel d'API qui l'a produit, et ce que ce tour **ajoute** au cumul part
    aussitôt vers le collecteur (tokens seulement — le SDK ne tarife qu'au
    résultat, donc le coût reste inconnu jusque-là, ce que `None` dit sans
    tricher). Le `ResultMessage` ne signale plus alors que le **reste** : son
    total moins ce que les tours ont déjà déclaré. Deux propriétés en découlent,
    et c'est pour elles que le reste est calculé plutôt que le résultat ignoré :

    - le **total soldé est celui d'avant, au token près** — tours plus reste font
      exactement le résultat, quoi que les tours aient dit (un résultat sans
      `usage` reprend même ce qu'ils ont déclaré) —, si bien que le grand livre,
      Langfuse et `calls`/`turns`/`tools`, portés par le seul résultat, ne
      bougent pas ;
    - une session **coupée avant son résultat** (CLI mort, plafond crevé) garde
      désormais les tokens de ses tours dans le collecteur, là où elle n'y
      laissait rien : c'est ce que les relances agrègent, et ce qui donne prise
      au plafond en tokens **pendant** une tâche au lieu d'après. Elle les garde
      **non tarifés** (#1280) : aucun résultat n'est venu les couvrir, et le
      grand livre le dit au lieu de les compter pour rien.

    Sans `compteur`, le comportement est celui d'avant ce lot — un seul
    signalement, au résultat.

    C'est aussi, depuis #479, **le seul endroit où le flux est observé**, donc le
    seul d'où l'activité peut partir : `regulateur` reçoit chaque bloc d'outil et
    chaque bloc de texte, dans l'ordre, au moment où ils passent. C'était le
    constat du ticket — la matière traversait cette fonction et personne ne la
    publiait.

    ⚠ La **checklist** de l'agent n'en part plus (#1291). Elle se lisait ici,
    dans l'entrée des appels `TodoWrite` du CLI (#489), et c'est ce couplage à un
    outil interne du CLI qui l'a laissée à 0/N quand le CLI en a changé : elle
    arrive désormais par son verbe (`_outil_checklist`). Aucun nom d'outil n'est
    donc plus lu ici — l'appel au verbe, comme n'importe quel autre, reste un
    geste pour le régulateur et un outil employé pour le grand livre.

    ⚠ Les deux comptes ne sont **pas** le même et ne doivent pas être fusionnés.
    `outils` reste **dédupliqué** parce qu'il alimente `StepUsage.tools`, dont
    le contrat est l'union ordonnée des outils employés (`StepUsage.merge` la
    refait à chaque agrégation) : y laisser les doublons gonflerait la liste du
    grand livre à chaque tâche sans rien y apprendre. Le régulateur, lui, voit
    **chaque occurrence** — c'est exactement la séquence que la déduplication
    détruisait, et elle vit désormais là où on en a besoin plutôt que d'être
    reconstituée depuis un ensemble qui l'a perdue.
    """
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock):
                parts.append(block.text)
                if regulateur is not None and block.text.strip():
                    regulateur.note(Geste.jalon(block.text))
            elif isinstance(block, ToolUseBlock):
                if regulateur is not None:
                    regulateur.note(Geste.outil_appele(block.name, block.input))
                if block.name not in outils:
                    outils.append(block.name)
        if compteur is not None:
            ajout = compteur.releve(message)
            if ajout is not None:
                report_usage(ajout)
    elif isinstance(message, ResultMessage):
        total = _usage_from_result(message, tuple(outils))
        report_usage(total if compteur is None else compteur.reste(total))


def _config_mcp_sdk(serveur: ServeurMcp) -> McpServerConfig:
    """Traduit une déclaration `ServeurMcp` (résolue) au format `mcp_servers` du SDK.

    C'est la couture fournisseur du #104 : la forme agnostique (commande locale
    ou URL + options) devient la config native de l'Agent SDK — stdio
    (`command`/`args`/`env`) ou distant (`url`/`headers`). Les options vides ne
    sont pas émises (défauts du SDK).
    """
    config: dict[str, Any]
    if serveur.type == "stdio":
        config = {"type": "stdio", "command": serveur.commande}
        if serveur.args:
            config["args"] = list(serveur.args)
        if serveur.env:
            config["env"] = dict(serveur.env)
    else:
        config = {"type": serveur.type, "url": serveur.url}
        if serveur.headers:
            config["headers"] = dict(serveur.headers)
    # La forme est garantie par la validation à la lecture (maestro.agents.mcp) :
    # le cast borne juste le dict dynamique aux TypedDict du SDK.
    return cast("McpServerConfig", config)


def _usage_from_result(result: ResultMessage, outils: tuple[str, ...]) -> StepUsage:
    """Traduit le `ResultMessage` du SDK en mesure d'usage d'un appel modèle.

    `input_tokens` agrège le prompt direct et le cache (création + lecture) :
    c'est le volume que l'appel a traité, tel que le SDK la décompose — et ses
    deux parts de cache voyagent à côté (#1398). `total_cost_usd` peut être None
    (le coût reste alors « inconnu », pas nul).

    Le **contexte atteint** n'en sort pas, et c'est voulu : le bloc `usage` du
    résultat additionne les tours de la session, si bien que son entrée est la
    somme de leurs contextes — 1 845 438 tokens pour `socle-nextjs` sur p5, dont
    aucun prompt n'a dépassé ≈ 66 k. Le contexte se lit tour par tour
    (`_CompteurTours`) ; un résultat seul le laisse inconnu.
    """
    usage: dict[str, Any] = result.usage or {}
    return StepUsage(
        calls=1,
        input_tokens=_tokens_entree(usage),
        output_tokens=int(usage.get("output_tokens") or 0),
        cost_usd=result.total_cost_usd,
        api_duration_ms=result.duration_api_ms,
        turns=result.num_turns,
        tools=outils,
        cache_read_tokens=int(usage.get("cache_read_input_tokens") or 0),
        cache_write_tokens=int(usage.get("cache_creation_input_tokens") or 0),
    )


def _tokens_entree(usage: Mapping[str, Any]) -> int:
    """Les tokens d'entrée d'un bloc `usage` de l'API : prompt direct **et** cache.

    La même somme pour un tour (`AssistantMessage.usage`) et pour le résultat
    (`ResultMessage.usage`) — le SDK décompose les deux de la même façon, et
    c'est ce qui permet au reste du résultat (#835) de tomber juste. Sur un
    **tour**, c'est aussi la taille de son prompt : le contexte qu'il a atteint
    (#1398).
    """
    return sum(
        int(usage.get(cle) or 0)
        for cle in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    )


class _CompteurTours:
    """Ce que les tours d'une session ont consommé jusqu'ici, tour par tour (#835).

    Le SDK ne tarife qu'au `ResultMessage`, mais chaque `AssistantMessage` porte
    déjà le bloc `usage` de **son** appel d'API : c'est la seule matière
    disponible pendant qu'une tâche tourne, et personne ne la lisait. Le compteur
    la lit, et `releve` rend ce que le tour **ajoute** au cumul — c'est cet ajout
    que `_absorbe` signale au collecteur, jamais le cumul (le collecteur
    additionne, et lui signaler deux fois un cumul compterait double).

    Deux précautions, parce que le flux n'est pas une liste propre de tours :

    - le CLI peut émettre **plusieurs** `AssistantMessage` pour un même appel
      d'API (un par bloc de contenu), chacun portant le même `usage` : ils sont
      **dédupliqués par `message_id`**, et pour un même identifiant c'est le
      **maximum** de chaque compteur qui tient — un usage qui se complète au fil
      des blocs monte, il ne redescend pas, et le cumul reste monotone ;
    - un message **sans identifiant** (double de test, SDK plus ancien) est
      compté tel quel, additivement : ne pas le compter serait taire un tour.

    Chaque tour compte aussi pour **un** dans `turns` — c'est ce qui permet à un
    relevé de dire « 3 tours » pendant que la tâche tourne —, et `calls` reste à
    zéro : un tour est un appel d'API, pas une invocation du fournisseur, et c'est
    le résultat seul qui pose `calls=1`, `tools`, la durée API et le coût.

    Chaque tour dit aussi son **contexte** — la taille de son prompt — et les deux
    parts de cache de son entrée (#1398). Le compteur est le seul à pouvoir dire
    le contexte atteint, puisqu'il est le seul à voir les appels un par un : le
    résultat les additionne. Les parts de cache se soldent comme les tokens (tours
    plus reste font le résultat) ; le contexte, un maximum, ne se solde pas — le
    reste n'en porte aucun, et la fusion garde celui des tours.

    `reste` rend ce que le résultat porte **en plus** des tours déclarés, pour que
    tours plus reste fassent exactement le résultat — y compris quand celui-ci en
    dit moins qu'eux (résultat sans `usage`, tours de sous-agents non repris,
    `num_turns` qui ne compte pas comme les messages) : le reste est alors
    négatif, et le total soldé est celui du résultat, comme avant ce lot.
    """

    def __init__(self) -> None:
        self._par_message: dict[str, StepUsage] = {}
        self._anonymes = StepUsage()
        self.total = StepUsage()

    def releve(self, message: Any) -> StepUsage | None:
        """Enregistre l'usage du tour `message` et rend ce qu'il ajoute — None si rien."""
        brut = getattr(message, "usage", None)
        if not isinstance(brut, Mapping):
            return None
        entree = _tokens_entree(brut)
        tour = StepUsage(
            input_tokens=entree,
            output_tokens=int(brut.get("output_tokens") or 0),
            turns=1,
            cache_read_tokens=int(brut.get("cache_read_input_tokens") or 0),
            cache_write_tokens=int(brut.get("cache_creation_input_tokens") or 0),
            # Le prompt d'un appel est le contexte qu'il a atteint (#1398). Un tour
            # sans entrée rapportée n'en dit rien : inconnu, pas zéro.
            max_context=entree or None,
        )
        identifiant = getattr(message, "message_id", None)
        if isinstance(identifiant, str) and identifiant:
            connu = self._par_message.get(identifiant, StepUsage())
            self._par_message[identifiant] = StepUsage(
                input_tokens=max(connu.input_tokens, tour.input_tokens),
                output_tokens=max(connu.output_tokens, tour.output_tokens),
                turns=1,
                cache_read_tokens=max(connu.cache_read_tokens, tour.cache_read_tokens),
                cache_write_tokens=max(connu.cache_write_tokens, tour.cache_write_tokens),
                max_context=connu.merge(tour).max_context,
            )
        else:
            self._anonymes = self._anonymes.merge(tour)
        avant = self.total
        cumul = self._anonymes
        for usage in self._par_message.values():
            cumul = cumul.merge(usage)
        self.total = cumul
        ajout = StepUsage(
            input_tokens=cumul.input_tokens - avant.input_tokens,
            output_tokens=cumul.output_tokens - avant.output_tokens,
            turns=cumul.turns - avant.turns,
            cache_read_tokens=cumul.cache_read_tokens - avant.cache_read_tokens,
            cache_write_tokens=cumul.cache_write_tokens - avant.cache_write_tokens,
            # Un maximum ne se différencie pas : l'ajout porte celui du cumul, que
            # la fusion du collecteur garde sans jamais le compter deux fois.
            max_context=cumul.max_context,
        )
        return ajout if (ajout.total_tokens or ajout.turns) else None

    def reste(self, resultat: StepUsage) -> StepUsage:
        """Ce que `resultat` porte en plus des tours déjà signalés (tours + reste = résultat).

        La part **non tarifée** suit la même soustraction (#1280), et c'est ce qui
        fait du résultat le seul geste qui tarifie après coup : les tours, signalés
        sans coût, en ont chacun une égale à leurs tokens ; un résultat tarifé n'en
        a aucune, donc son reste retire exactement celle des tours de **cette**
        session. Une session tuée avant son résultat garde la sienne, et le
        résultat d'une relance ne couvre pas la session d'avant — chaque tentative
        a son compteur.
        """
        return replace(
            resultat,
            input_tokens=resultat.input_tokens - self.total.input_tokens,
            output_tokens=resultat.output_tokens - self.total.output_tokens,
            turns=resultat.turns - self.total.turns,
            unpriced_tokens=resultat.unpriced_tokens - self.total.unpriced_tokens,
            cache_read_tokens=resultat.cache_read_tokens - self.total.cache_read_tokens,
            cache_write_tokens=resultat.cache_write_tokens - self.total.cache_write_tokens,
        )


# Auto-enregistrement : importer ce module suffit à rendre « claude » résolvable.
register(ClaudeProvider.name, ClaudeProvider)
