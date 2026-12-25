"""Couche d'abstraction fournisseur — l'interface `ModelProvider` (ticket #32).

Cette frontière isole le *moteur d'agents* du *fournisseur d'IA* : le moteur ne
connaît que `ModelProvider` et un `ModelSpec` (`fournisseur + modèle`). Les
secrets d'authentification passent par le slot `Credentials`, point d'injection
défini ici et alimenté par le ticket #30 pour Claude.

Ajouter un fournisseur = sous-classer `ModelProvider` puis l'enregistrer dans le
registre (voir `maestro.providers.registry`) — sans toucher au moteur.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar

from maestro.deliberation import CreditArbitrage
from maestro.providers.arbitrage import Arbitre, ArbitreActe, TraceOutil
from maestro.providers.blocage import Signaleur
from maestro.providers.courrier import Courrier
from maestro.providers.decision import Consigneur
from maestro.providers.question import Questionneur

if TYPE_CHECKING:  # imports de typage seuls — pas de dépendance d'exécution vers agents
    from maestro.agents.mcp import ServeurMcp
    from maestro.agents.permissions import PolitiqueOutils
    from maestro.config import Settings
    from maestro.detail_tache import EtapeTache
    from maestro.projects.model import Project
    from maestro.providers.login import Login
    from maestro.sandbox.confinement import ReleveConfinement

#: Borne appliquée à une exécution agentique dont l'appelant n'en fixe pas — depuis
#: #494 il n'y en a plus : le défaut est **l'absence de borne**, et c'est un choix,
#: pas un oubli. Une borne posée « au cas où » tue en plein travail un run
#: qui allait aboutir : `TurnLimitReached` est un échec **non transitoire**, donc
#: jamais relancé (ENF-06), et ce qui n'était pas commité est perdu net. Le défaut
#: conservateur de #239 (40 tours, 120 pour le Designer) avait déjà dû être desserré
#: après un `error_max_turns` qui a coûté un livrable — tâche runbook coupée à 41
#: tours pour 0,80 $ dépensés en vain, docs/15 §4.3 : relever une borne au premier
#: échec observé, c'est constater qu'elle protégeait mal. Même leçon que #286
#: (budget) et #326 (timeout).
#:
#: Le **réglage survit** : `plafond_tours` reste sur `RoleProfile`, `AgentRuntime` et
#: `run_agent`, à poser explicitement par qui en veut un.
PLAFOND_TOURS_DEFAUT: int | None = None


class UnsupportedCapability(RuntimeError):
    """Levée quand un fournisseur ne sait pas honorer une capacité *optionnelle*.

    Le POC n'exige de tout fournisseur que `generate` (texte). L'exécution
    *agentique outillée* (`run_agent`) est une capacité **native de l'Agent SDK**
    (donc de Claude) : un fournisseur qui n'en dispose pas la refuse explicitement
    plutôt que de la simuler. Le moteur peut ainsi *tester* la capacité sans présumer
    du fournisseur.
    """


def serves_tools(provider: object) -> bool:
    """Whether `provider` can drive a tooled agent (`run_agent`), read on the verb it overrides.

    The contract of `FournisseurDisponible.outille` (#1757): **overriding a verb is serving
    it**. A provider that does not override `ModelProvider.run_agent` cannot read or write
    the project's files, run commands or mount MCP servers — the base refuses with
    `UnsupportedCapability`. Read on the class, so it holds for a provider class or
    instance and for a test double alike, and is known **before** anything is called
    (#1759).
    """
    klass = provider if isinstance(provider, type) else type(provider)
    verb = getattr(klass, "run_agent", None)
    return verb is not None and verb is not ModelProvider.run_agent


class TurnLimitReached(RuntimeError):
    """Levée quand une exécution agentique a épuisé son plafond de tours (#91).

    C'est le garde-fou anti-emballement des exécutions outillées (ex. `max_turns`
    de l'Agent SDK) : chaque fournisseur mue son signal natif en cette exception
    pour que le moteur le reconnaisse **sans présumer du fournisseur**. Échec non
    transitoire par nature — relancer reproduirait le même emballement — donc
    jamais relancé par la relance automatique (`maestro.engine.retry`, ENF-06).

    Le plafond n'étant plus le même pour tous les agents (#239), le message
    **nomme la borne effectivement appliquée** : un échec dit de quelle limite il
    parle, et la lecture d'un journal distingue l'agent qu'on a serré trop court
    de celui qui s'emballe vraiment.

    Elle **subsiste sans défaut** (#494) : aucun agent du dépôt n'est plus borné,
    mais un `plafond_tours` explicite en pose toujours un, un fournisseur tiers peut
    avoir sa propre borne, et #479 en fait une cause d'arrêt nommée à l'écran. Sans
    borne posée, la levée dit `max_turns` faute de chiffre à citer.
    """


#: Les états d'un serveur MCP qui n'a pas pu servir une tâche (#1181) — **les mots
#: de Maestro**, pas ceux d'un fournisseur. Chaque adaptateur mue son signal natif
#: en l'un d'eux (le CLI de Claude écrit `needs-auth`, un autre écrirait autre
#: chose), et c'est ce qui laisse le moteur décider de la suite **sans lire de
#: texte** : l'état voyage en donnée sur l'exception, jamais dans sa phrase.
#:
#: - `a_authentifier` : le serveur répond, mais demande qu'on s'authentifie ;
#: - `en_echec` : il n'a pas démarré, ou sa connexion a échoué ;
#: - `desactive` : il est déclaré mais désactivé ;
#: - `sans_reponse` : il n'a jamais répondu dans le délai de connexion ;
#: - `non_montable` : sa déclaration référence un secret que personne n'a fourni —
#:   il n'a même pas été lancé.
MCP_A_AUTHENTIFIER = "a_authentifier"
MCP_EN_ECHEC = "en_echec"
MCP_DESACTIVE = "desactive"
MCP_SANS_REPONSE = "sans_reponse"
MCP_NON_MONTABLE = "non_montable"


@dataclass(frozen=True)
class ServeurInjoignable:
    """Un serveur MCP qui a empêché une tâche de démarrer, et pourquoi (#1181).

    `nom` est celui de la liaison — donc, pour un serveur instancié depuis la
    bibliothèque, l'id de son entrée (`RegistreMcp.instancier`) : c'est par lui
    qu'on retrouve la procédure que le registre connaît. `etat` est l'un des
    `MCP_*` ci-dessus, `cause` ce que le fournisseur en a dit (vide s'il n'a rien
    dit), `references` les variables `${VAR}` qui manquaient à un serveur
    `non_montable` — les secrets à fournir, nommés.
    """

    nom: str
    etat: str
    cause: str = ""
    references: tuple[str, ...] = ()


class McpServerUnavailable(RuntimeError):
    """Levée quand un serveur MCP déclaré ne peut pas être monté (#104).

    Couvre les deux empêchements : une déclaration **non montable** (variable
    d'environnement référencée absente — `maestro.agents.mcp.resolus`) et un
    serveur **injoignable à l'ouverture de session** (échec de démarrage ou de
    connexion, authentification requise — constaté par le fournisseur). Le
    message nomme le serveur et la cause : c'est l'« erreur propre » du contrat,
    consignée au journal comme tout échec de tâche. Non transitoire par nature
    (configuration ou secret à corriger) — jamais relancée (ENF-06).

    Depuis #1181 elle porte aussi `serveurs` : **les mêmes faits en données**
    (`ServeurInjoignable`), pour que le moteur suspende la tâche et propose la
    procédure du registre sans jamais reconnaître la panne à sa phrase. Vide
    quand le producteur ne les a pas donnés — un appelant tiers, un test : la
    tâche échoue alors comme avant, rien n'est deviné.
    """

    def __init__(self, message: str, serveurs: Sequence[ServeurInjoignable] = ()) -> None:
        super().__init__(message)
        self.serveurs: tuple[ServeurInjoignable, ...] = tuple(serveurs)


class PlafondFluxDepasse(RuntimeError):
    """Levée quand un seul message du flux du fournisseur dépasse ce qu'il accepte de lire (#1277).

    Un fournisseur qui dialogue avec un sous-processus lit sa sortie message par
    message, sous un plafond (le `max_buffer_size` de l'Agent SDK). Le franchir
    tue la session. Chaque fournisseur mue son signal natif en cette exception,
    comme `TurnLimitReached`, pour que le moteur la reconnaisse **sans présumer du
    fournisseur**.

    Non transitoire par nature, et c'est ce qui l'a fait naître : le message trop
    gros vient de ce que l'agent a lu — une capture d'écran relue par `Read`, dans
    le run qui l'a révélé —, et ce fichier est **toujours sur le disque** à la
    tentative suivante. Relancer le relit et retombe à l'identique : le run
    `3fe501fc0878` a brûlé ainsi deux tentatives de plus et 2 millions de tokens,
    puis s'est vu raconter un « échec transitoire ». Jamais relancée (ENF-06).

    Le message dit ce qui a débordé et de combien : c'est la cause de l'échec de
    la tâche, telle que le journal, l'écran et le récit de fin la liront.
    """


class LimiteUsageAtteinte(RuntimeError):
    """Levée quand le fournisseur refuse de servir parce que sa limite d'usage est atteinte (#1543).

    Limite de la fenêtre d'un abonnement, quota, 429, solde épuisé : le fournisseur
    ne dit pas que la tâche est fausse, il dit qu'il ne la servira plus **pour
    l'instant**. Chaque adaptateur mue son signal natif en cette exception — le CLI
    de Claude en émet un typé dans son flux, un endpoint HTTP répond 429 —, et
    c'est ce qui laisse le moteur reconnaître la limite **sans lire de texte**
    (docs/44) : le run du 2026-10-15 (`0300f3ffdddf`) s'était soldé en échec parce
    qu'un « You've hit your session limit » ne ressemblait à aucun des libellés
    qu'on y cherchait.

    `reprise_a` est l'instant où le fournisseur dit que la limite se lève — None
    quand il ne le dit pas (un solde épuisé ne se lève pas avec le temps). Le
    message est ce qu'il en a dit, pour qu'une personne le lise ; rien ne le relit.

    Non transitoire par nature : relancer aussitôt retomberait sur la même limite.
    Le moteur ne relance donc pas — il **attend** (`maestro.engine.limite`), puis la
    tâche repart dans sa session.
    """

    def __init__(self, message: str, *, reprise_a: datetime | None = None) -> None:
        super().__init__(message)
        self.reprise_a = reprise_a


class GardeFouInoperant(RuntimeError):
    """Levée quand la sonde de démarrage prouve qu'un refus de Maestro ne tient pas (#1304).

    Un fournisseur qui honore `run_agent` sous une politique ou une frontière
    applique les refus de Maestro à chaque appel d'outil. La sonde
    (`maestro.providers.controle`) le vérifie sur le fournisseur réel avant que
    l'agent ne travaille : si l'outil qu'elle fait refuser est exécuté quand même,
    ou si le point de contrôle n'en lit pas le nom, les garde-fous de la session
    ne tiendraient pas — et la tâche ne démarre pas.

    Non transitoire par nature : c'est une propriété du fournisseur (son CLI, son
    SDK), qu'une relance reproduirait à l'identique. Jamais relancée (ENF-06). Le
    message dit ce que la sonde a constaté ; c'est la cause de l'échec de la
    tâche, telle que le journal la lira.
    """


class SondeNonConcluante(RuntimeError):
    """Levée quand la sonde de démarrage n'a rien pu prouver (#1304).

    L'agent de la sonde n'a pas appelé l'outil qu'on lui demandait d'appeler :
    le refus n'a donc été ni appliqué, ni contredit. La tâche ne démarre pas pour
    autant — un garde-fou dont on ignore s'il tient ne se présume pas tenu —,
    mais l'échec est **transitoire** : c'est un aléa du modèle, pas une propriété
    du fournisseur, et la relance du moteur (ENF-06) rejoue la sonde.
    """


#: Nombre de lignes de stderr conservées d'un CLI fournisseur en échec (#346) :
#: les **dernières**, celles qui portent la cause immédiate. Un stderr de CLI peut
#: faire des milliers de lignes ; le journal d'un run est relu à l'écran, pas archivé.
STDERR_LIGNES_MAX = 20

#: Longueur maximale d'une ligne conservée (#346), au-delà tronquée : un CLI en
#: détresse recrache volontiers un JSON de plusieurs milliers de caractères sur
#: une seule ligne, qui ferait à lui seul tout le « résumé ».
STDERR_LIGNE_MAX = 500

#: Ce que dit l'étape de journal quand le CLI n'a **rien** écrit sur stderr (#346).
#: C'est l'autre moitié du ticket : « Check stderr output for details » renvoyait à
#: un flux vide sans jamais dire s'il était vide ou seulement jamais lu — les deux
#: se ressemblent à la lecture, et un seul des deux se répare.
MENTION_STDERR_VIDE = "stderr du CLI : aucune ligne — le CLI n'a rien écrit."

#: Attribut par lequel une exception de fournisseur transporte le résumé du stderr
#: jusqu'au journal (#346). Un **attribut** et non un message enrichi : le type et
#: le texte de l'exception restent intacts, donc la classification transitoire /
#: non transitoire (`maestro.engine.retry.est_transitoire`) et les erreurs typées
#: de la frontière (`TurnLimitReached`…) ne changent pas de sens en chemin.
_ATTR_STDERR = "_maestro_stderr"

_E = TypeVar("_E", bound=BaseException)


class CollecteurStderr:
    """Collecte **bornée** du stderr d'un CLI de fournisseur (#346).

    Le Claude Agent SDK lance le CLI en sous-processus et n'expose son stderr que
    par un rappel ligne à ligne (`ClaudeAgentOptions.stderr`) : sans rappel, rien
    n'est capturé et l'exception du SDK renvoie à un flux qui n'existe nulle part
    (« Check stderr output for details »). Cet objet *est* ce rappel — il s'appelle
    comme une fonction — et garde les `lignes_max` **dernières** lignes, chacune
    tronquée à `ligne_max` caractères.

    Ce qui est conservé est donc borné des deux côtés, et c'est le garde-fou du
    ticket : un stderr volumineux ne noie pas le journal. Ce qui n'est **jamais**
    recopié, c'est l'environnement passé au CLI (`ClaudeAgentOptions.env`, qui
    porte les credentials) — seul ce que le CLI écrit lui-même passe ici.
    """

    def __init__(
        self, *, lignes_max: int = STDERR_LIGNES_MAX, ligne_max: int = STDERR_LIGNE_MAX
    ) -> None:
        self._lignes: deque[str] = deque(maxlen=max(1, lignes_max))
        self._ligne_max = max(1, ligne_max)
        self._vues = 0

    def __call__(self, ligne: str) -> None:
        """Rappel du SDK — une ligne de stderr. Ne lève jamais : observer ne casse rien."""
        texte = str(ligne).rstrip("\r\n")
        if not texte.strip():
            return
        self._vues += 1
        if len(texte) > self._ligne_max:
            texte = texte[: self._ligne_max] + " […]"
        self._lignes.append(texte)

    @property
    def lignes(self) -> tuple[str, ...]:
        """Les dernières lignes retenues, dans l'ordre où le CLI les a écrites."""
        return tuple(self._lignes)

    def resume(self) -> str:
        """Le texte à consigner : les lignes retenues, **ou** la mention d'un flux vide.

        Toujours non vide — c'est le contrat : une étape de journal qui ne dit rien
        du stderr est exactement ce que le ticket #346 est venu supprimer.
        """
        if not self._lignes:
            return MENTION_STDERR_VIDE
        omises = self._vues - len(self._lignes)
        entete = "stderr du CLI"
        if omises > 0:
            entete += f" (dernières lignes ; {omises} antérieure(s) omise(s))"
        return entete + " :\n" + "\n".join(self._lignes)


def attache_stderr(exc: _E, resume: str) -> _E:
    """Accroche `resume` à `exc` et rend l'exception, pour un `raise` en une ligne.

    Best-effort : une exception qui refuse l'attribut (`__slots__`) repart telle
    quelle plutôt que d'échouer — tracer une cause ne doit jamais en créer une.
    """
    try:
        setattr(exc, _ATTR_STDERR, resume)
    except Exception:  # noqa: BLE001, S110 — l'observation ne casse jamais l'observé
        pass
    return exc


def stderr_de(exc: BaseException) -> str | None:
    """Le résumé de stderr accroché à `exc`, ou `None` si personne n'en a collecté.

    `None` et `MENTION_STDERR_VIDE` ne disent pas la même chose : le premier est
    « ce fournisseur ne capture pas le stderr » (aucun CLI, ou pas encore câblé),
    le second « le CLI a été écouté et n'a rien dit ».
    """
    valeur = getattr(exc, _ATTR_STDERR, None)
    return valeur if isinstance(valeur, str) and valeur else None


class AuthMode(StrEnum):
    """Mode d'authentification d'un fournisseur — la « bascule » du ticket #30.

    - ``SUBSCRIPTION`` (défaut) : authentification par **abonnement** (OAuth), sans
      clé API. Pour Claude, c'est l'abonnement Claude Code — point de départ du POC.
    - ``API_KEY`` : authentification par **clé API** (facturation à l'usage).
    """

    API_KEY = "api_key"
    SUBSCRIPTION = "subscription"


@dataclass(frozen=True)
class Credentials:
    """Point d'injection des secrets d'authentification d'un fournisseur.

    #32 a défini le *slot* (la frontière) ; #30 y branche la **bascule** entre les
    deux `AuthMode` et la règle de précédence (côté config → cf.
    `claude.ClaudeProvider.from_settings`). Le mode `SUBSCRIPTION` ne requiert
    aucune clé : le fournisseur Claude s'authentifie alors via l'abonnement Claude
    Code (OAuth de l'Agent SDK) ou un `oauth_token` explicite (utile en CI). Le
    mode `API_KEY` exige `api_key` — l'invariant est vérifié à la construction.
    """

    auth_mode: AuthMode = AuthMode.SUBSCRIPTION
    api_key: str | None = None
    oauth_token: str | None = None

    def __post_init__(self) -> None:
        if self.auth_mode is AuthMode.API_KEY and not self.api_key:
            raise ValueError(
                "Mode d'authentification 'api_key' sans clé : renseignez `api_key`, "
                "ou choisissez le mode 'subscription'."
            )


@dataclass
class SessionAgent:
    """Une conversation d'agent que **Maestro** nomme, pour pouvoir la rouvrir (#1513).

    L'identifiant est choisi ici, jamais lu dans ce que le fournisseur rend : la
    première exécution ouvre la session sous ce nom, les suivantes la **reprennent**,
    contexte intact — ce que fait une personne qui rouvre sa conversation le
    lendemain. `ouverte` dit qu'une exécution l'a déjà ouverte ; c'est le
    fournisseur qui la pose, au moment où il lance la session.
    """

    identifiant: str = field(default_factory=lambda: str(uuid.uuid4()))
    ouverte: bool = False


@dataclass(frozen=True)
class ModelSpec:
    """Sélection `fournisseur + modèle` d'un agent (partie versionnable du contrat).

    Volontairement dépourvu de secret : un `ModelSpec` peut être stocké et
    versionné (cf. playbooks en base) sans jamais transporter de credentials —
    ceux-ci passent par `Credentials`, injecté séparément.
    """

    provider: str
    model: str


@dataclass(frozen=True)
class ImageJointe:
    """Une image montrée au modèle, telle qu'elle est sur le disque (#1163).

    Les **octets** et non un chemin : la frontière ne lit pas le disque, et c'est
    ce qui laisse le fournisseur l'envoyer à un endpoint distant comme à un CLI
    local, sans que l'un ou l'autre ait à savoir où l'image était rangée.
    `type_media` est le type MIME reconnu à la signature du fichier
    (`maestro.sources.images.image_type`), jamais déduit du nom ; `nom` sert au
    modèle à situer ce qu'il regarde.
    """

    octets: bytes
    type_media: str
    nom: str = ""


@dataclass(frozen=True)
class ModeleDisponible:
    """Un modèle qu'un fournisseur annonce servir, et les efforts qu'il y admet (#253).

    C'est la fiche que le catalogue rend à l'UI : `nom` est l'identifiant passé
    à `ModelSpec.model` (la chaîne exacte que le fournisseur attend), `libelle`
    le nom lisible, `efforts` les niveaux d'effort **admis sur ce modèle**.

    `efforts` est **vide quand le fournisseur n'expose pas ce réglage**, et c'est
    une réponse à part entière : elle dit « ce modèle ne se règle pas en effort »,
    pas « on ne sait pas ». La granularité est le modèle et non le fournisseur
    parce que rien ne garantit qu'un fournisseur règle de la même façon toute sa
    gamme — un fournisseur dont tous les modèles partagent la liste la répète, ce
    qui ne coûte rien et n'oblige personne à défaire une structure le jour où ce
    ne sera plus vrai.
    """

    nom: str
    libelle: str = ""
    efforts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Réémet la fiche en dict JSON-sérialisable (forme servie par l'API)."""
        return {
            "nom": self.nom,
            "libelle": self.libelle or self.nom,
            "efforts": list(self.efforts),
        }


@dataclass(frozen=True)
class AccesFournisseur:
    """Une façon d'atteindre un fournisseur depuis ce poste (#1609).

    Le fournisseur le déclare sur sa **classe**, comme sa gamme : l'écran des
    Paramètres le lit au catalogue sans rien construire, et un fournisseur
    ajouté au registre y apporte ses accès sans qu'on touche au front.

    Un accès se dit en deux langues. `libelle` est celle de la personne
    (« Abonnement Claude, par Claude Code sur ce poste »). `variables`, `secret` et
    `adresse` sont celle de l'exécution : les variables que le choix pose, celle
    qui porte la clé, celle qui porte l'adresse. Ce sont les mêmes que celles
    d'un `.env`, et le choix du poste n'en est que le remplaçant
    (`maestro.fournisseur_par_defaut`). Une variable renseignée dans
    l'environnement l'emporte toujours, et l'écran le dit.

    `temoins` sont les clés des constats de la sonde du poste (`maestro.poste`)
    qui attestent cet accès ici : un CLI trouvé, une clé, un serveur qui répond.
    `cle_requise` est vrai quand l'accès ne marche pas sans clé. `connexion` rend
    la commande qu'une personne lance pour connecter cet accès sur ce poste, quand
    il en demande une. Elle est résolue quand l'accès est servi, parce qu'une
    installation la pose hors du `PATH` (#1515). `ouvrir_connexion` fabrique la
    même connexion, que l'API ouvre elle-même pour l'écran (#1704,
    `maestro.providers.login`) : servi, l'accès dit seulement qu'il la sait ouvrir
    (`opens_login`).
    """

    id: str
    libelle: str
    variables: tuple[tuple[str, str], ...] = ()
    secret: str | None = None
    cle_requise: bool = False
    adresse: str | None = None
    adresse_defaut: str | None = None
    temoins: tuple[str, ...] = ()
    connexion: Callable[[], str] | None = None
    ouvrir_connexion: Callable[[], Login] | None = None

    def to_dict(self) -> dict[str, Any]:
        """L'accès en dict JSON-sérialisable : des noms de variables, jamais une valeur secrète."""
        return {
            "id": self.id,
            "libelle": self.libelle,
            "secret": self.secret,
            "cle_requise": self.cle_requise,
            "adresse": self.adresse,
            "adresse_defaut": self.adresse_defaut,
            "temoins": list(self.temoins),
            "connexion": self.connexion() if self.connexion is not None else None,
            "opens_login": self.ouvrir_connexion is not None,
        }


#: Les motifs d'une épreuve d'accès (#1609). Chacun se lit dans un **champ typé**
#: de la réponse du fournisseur, jamais dans son texte (docs/44) :
#: - `ok` : le modèle a répondu ;
#: - `outil-absent` : le programme que l'accès lance est introuvable ;
#: - `authentification` : clé refusée, ou abonnement non connecté ;
#: - `facturation` : le compte n'a plus de solde ;
#: - `limite` : la limite d'usage est atteinte ;
#: - `requete` : le modèle ou la requête est refusé ;
#: - `injoignable` : rien ne répond à l'adresse ;
#: - `serveur` : le service répond en panne ;
#: - `inconnu` : un échec qu'aucun champ ne qualifie.
MOTIFS_EPREUVE: tuple[str, ...] = (
    "ok",
    "outil-absent",
    "authentification",
    "facturation",
    "limite",
    "requete",
    "injoignable",
    "serveur",
    "inconnu",
)


@dataclass(frozen=True)
class Epreuve:
    """Le verdict d'une épreuve d'accès : a-t-on obtenu une réponse du modèle, et sinon pourquoi.

    `motif` est un élément de `MOTIFS_EPREUVE`. `precision` est un fait court
    tiré d'un champ typé : un statut HTTP, un code de sortie, le nom d'une
    erreur. Ce n'est jamais un texte de réponse recopié, qui pourrait porter
    une clé.
    """

    motif: str
    precision: str = ""

    @property
    def ok(self) -> bool:
        return self.motif == "ok"

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "motif": self.motif, "precision": self.precision}


#: Ce qu'une épreuve demande au modèle. Une réponse, quelle qu'elle soit, suffit
#: à prouver l'accès : on ne juge pas son contenu.
PROMPT_EPREUVE = "Réponds seulement : OK."


def motif_du_statut_http(statut: int) -> str:
    """Le motif d'épreuve d'un statut HTTP en échec : un nombre lu, jamais un texte."""
    if statut in (401, 403):
        return "authentification"
    if statut == 402:
        return "facturation"
    if statut == 429:
        return "limite"
    if statut >= 500:
        return "serveur"
    if 400 <= statut < 500:
        return "requete"
    return "inconnu"


@dataclass(frozen=True)
class FournisseurDisponible:
    """Un fournisseur du registre, tel que le catalogue le rend (#253).

    `modeles` est la gamme **annoncée** ; `modeles_libres` dit qu'un nom hors de
    cette gamme reste recevable. Les deux ensemble sont ce qui rend la liste vide
    lisible : `openai` fédère des endpoints aux nommages hétéroclites (`gpt-*`,
    `llama3:8b`, `org/modele`) et ne peut en préjuger — sa gamme est vide **et**
    libre, ce qui veut dire « saisis le nom », jamais « aucun modèle ». Un
    fournisseur à gamme vide et non libre, lui, n'a rien à proposer.

    `acces` sont les façons de l'atteindre depuis le poste (#1609). `outille`
    dit s'il sait conduire un agent outillé (`run_agent`) : lire et écrire les
    fichiers du projet, lancer des commandes, monter les serveurs MCP de l'agent,
    qui ne passent que par ce verbe. Un fournisseur qui ne le sait pas reste
    choisissable, mais les agents ne pourront pas y travailler, et l'écran le dit.
    `images` dit s'il sait transmettre une image au modèle
    (`generate_with_images`, #1757) — l'endpoint juge encore si son modèle la
    voit. Les deux se lisent sur les verbes que l'adaptateur surcharge, jamais sur
    une liste : le contrat est que **surcharger un verbe, c'est le servir**. Un
    adaptateur qui ne sert un verbe que dans certains modes ne le surcharge pas
    pour le refuser ; il le dit par une capacité de plus.
    """

    nom: str
    modeles: tuple[ModeleDisponible, ...] = ()
    modeles_libres: bool = False
    acces: tuple[AccesFournisseur, ...] = ()
    outille: bool = False
    images: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Réémet la fiche en dict JSON-sérialisable (forme servie par l'API)."""
        return {
            "nom": self.nom,
            "modeles": [m.to_dict() for m in self.modeles],
            "modeles_libres": self.modeles_libres,
            "acces": [a.to_dict() for a in self.acces],
            "outille": self.outille,
            "images": self.images,
        }


class ModelProvider(ABC):
    """Frontière entre le moteur d'agents et un fournisseur d'IA.

    Le moteur ne dépend que de cette interface : il résout un fournisseur par son
    nom (`ModelSpec.provider`), lui confie un modèle + un prompt, et récupère le
    texte de la réponse. Sont câblés : Claude (`claude.ClaudeProvider`) et tout
    endpoint compatible OpenAI (`openai_compat.OpenAICompatProvider`, #69).
    """

    #: Nom stable du fournisseur, tel que référencé par `ModelSpec.provider`.
    name: ClassVar[str]

    #: Gamme annoncée par le fournisseur (#253) : ce que le catalogue rend à l'UI,
    #: et **la seule source** de la liste des modèles — un fournisseur ajouté au
    #: registre apparaît sans qu'aucune liste ne soit recopiée ailleurs. Déclarée
    #: sur la **classe** et non sur l'instance : la lire ne doit demander ni
    #: credentials, ni réseau, ni configuration (le catalogue répond avant qu'un
    #: seul fournisseur soit construit).
    MODELES: ClassVar[tuple[ModeleDisponible, ...]] = ()

    #: Un nom de modèle hors de `MODELES` est-il recevable (#253) ? Vrai pour un
    #: adaptateur qui fédère des endpoints dont il ne peut pas préjuger — c'est
    #: `supports()` qui tranche à l'exécution, cet indicateur ne fait que le dire
    #: d'avance à l'UI. Faux par défaut : annoncer une gamme, c'est s'y tenir.
    MODELES_LIBRES: ClassVar[bool] = False

    #: Le modèle que la configuration impose (`MAESTRO_MODEL`, #69), posé par la
    #: fabrique sur le fournisseur qu'elle construit (#1173) — `None` quand rien
    #: n'est imposé, ou pour un fournisseur construit à la main. Il voyage **avec**
    #: le fournisseur pour qu'un canal qui le résout sache quel modèle lui demander
    #: sans relire la configuration : les deux viennent d'une seule lecture.
    modele_configure: str | None = None

    #: Ce fournisseur rouvre-t-il une conversation (`run_agent(session=…)`, #1513) ?
    #: Faux par défaut, et c'est la règle de `run_agent` : un fournisseur qui ne sait
    #: pas rouvrir lève `UnsupportedCapability` plutôt que d'en ouvrir une neuve sans
    #: le dire. Le runtime le lit avant de nommer la session d'une tâche, pour la
    #: reprendre après une limite d'usage (#1543) — sans lui, la tâche repart de son
    #: message entier, dans le même espace de travail.
    rouvre_les_sessions: ClassVar[bool] = False

    @property
    def commandes_sur_le_poste(self) -> bool:
        """Les commandes de l'agent s'exécutent-elles sur ce poste (#1403) ?

        C'est la condition pour que les faits que Maestro constate ici — système,
        shell, temporaire, programmes (`maestro.machine`) — soient ceux de l'agent.
        Vrai par défaut ; un fournisseur qui fait travailler son agent ailleurs (le
        conteneur jetable du mode isolé, #108) le dit, et son agent ne reçoit alors
        aucun fait du poste plutôt que ceux d'une autre machine.
        """
        return True

    @property
    def integrite_basse(self) -> bool:
        """Les commandes de l'agent tournent-elles à l'intégrité basse (#1515) ?

        C'est ce qui fait dire à l'agent, sous « La machine », ce que le poste borne
        (`maestro.machine.LIGNE_INTEGRITE_BASSE`). Faux par défaut : un fournisseur
        qui ne lance aucune commande sur le poste n'a rien à abaisser.
        """
        return False

    @property
    def courtier_conteneur(self) -> bool:
        """Une session abaissée reçoit-elle le courtier de conteneur (#1725, docs/57) ?

        C'est ce qui fait dire à l'agent, sous « La machine », comment jouer une commande
        dans un conteneur sans ouvrir le moteur (`maestro.machine.LIGNE_COURTIER`). Faux
        par défaut.
        """
        return False

    def versions_du_fournisseur(self) -> Mapping[str, str]:
        """Ce sur quoi tourne cet adaptateur, lu maintenant : une ligne par composant (#1312).

        Le journal du run l'écrit une fois par run (`maestro.engine.executor`), pour
        qu'un run dise sur quel SDK et quel CLI il a tourné. Clés et valeurs sont ce
        que la personne lit. Vide par défaut : un adaptateur qui ne pilote aucun
        composant versionné à lui n'a rien à déclarer. La lecture peut lancer un
        processus (un `--version`) : l'appelant la joue hors de la boucle.
        """
        return {}

    #: Les façons d'atteindre ce fournisseur depuis le poste (#1609), déclarées
    #: sur la classe comme la gamme : le catalogue les lit sans rien construire.
    ACCES: ClassVar[tuple[AccesFournisseur, ...]] = ()

    @classmethod
    def catalogue(cls) -> FournisseurDisponible:
        """La fiche de ce fournisseur pour le catalogue (#253) — sans rien construire."""
        return FournisseurDisponible(
            nom=cls.name,
            modeles=cls.MODELES,
            modeles_libres=cls.MODELES_LIBRES,
            acces=cls.ACCES,
            outille=serves_tools(cls),
            images=cls.generate_with_images is not ModelProvider.generate_with_images,
        )

    @classmethod
    def acces_retenu(cls, settings: Settings) -> str | None:
        """L'accès (`AccesFournisseur.id`) que ces réglages font emprunter, None s'il ne se dit pas.

        C'est ce qui permet à l'écran de marquer l'accès **utilisé maintenant**,
        qu'il vienne du choix du poste ou d'un `.env`.
        """
        return None

    @classmethod
    def configure(cls, settings: Settings) -> bool:
        """Ces réglages donnent-ils à ce fournisseur un accès renseigné (#1758) ?

        C'est ce qui refuse, avant l'exécution, un agent confié à un fournisseur que
        le poste n'atteint pas. Vrai par défaut : un fournisseur dont la
        construction suffit à dire l'accès (une clé manquante y lève `ConfigError`)
        n'a rien à ajouter.
        """
        return True

    async def eprouver(self, model: str) -> Epreuve:
        """Demande une réponse au modèle, et dit pourquoi elle n'est pas venue (#1609).

        Le défaut ne sait qualifier qu'un succès ou une limite d'usage : un
        fournisseur dont les échecs portent des champs typés surcharge ce verbe
        pour les lire. Il ne lit jamais le texte d'une erreur.
        """
        try:
            await self.generate(PROMPT_EPREUVE, model=model)
        except LimiteUsageAtteinte:
            return Epreuve("limite")
        except Exception as exc:  # noqa: BLE001 — l'échec devient un verdict, pas une panne
            return Epreuve("inconnu", type(exc).__name__)
        return Epreuve("ok")

    @classmethod
    def efforts_admis(cls, model: str) -> tuple[str, ...]:
        """Les niveaux d'effort que ce fournisseur admet sur `model` (vide : aucun).

        Vide aussi pour un modèle **hors gamme** — on ne sait rien de ce qu'il
        admet, et supposer serait le seul moyen d'envoyer un réglage qu'un
        endpoint refuserait.
        """
        for modele in cls.MODELES:
            if modele.nom == model:
                return modele.efforts
        return ()

    @classmethod
    def effort_admis(cls, model: str, effort: str | None) -> str | None:
        """`effort` s'il est admis sur `model`, sinon `None` — le **filtre unique** (#253).

        C'est ici, et nulle part ailleurs, que se décide « ce fournisseur
        connaît-il cet effort ? ». Ses deux appelants — le runtime outillé et
        l'exécuteur texte — ne transmettent le réglage au fournisseur **que**
        lorsque ce verbe rend une valeur : un fournisseur qui n'expose aucun
        effort n'en reçoit donc jamais, et l'ignorer proprement ne dépend pas de
        sa bonne volonté mais de la construction. Un effort inconnu (valeur
        obsolète restée sur la définition d'un agent, modèle changé depuis) suit
        exactement le même chemin : il est écarté, sans erreur — le réglage est
        un **conseil**, jamais une condition d'exécution.
        """
        if not effort:
            return None
        return effort if effort in cls.efforts_admis(model) else None

    @abstractmethod
    def supports(self, model: str) -> bool:
        """Le fournisseur sait-il servir ce modèle ?"""
        raise NotImplementedError

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: str | None = None,
        effort: str | None = None,
    ) -> str:
        """Exécute un appel modèle et renvoie le texte assemblé de la réponse.

        La couture minimale du POC, et le seul appel que tout fournisseur doit
        savoir servir. Le **streaming** est venu s'ajouter à côté d'elle
        (`generate_stream`, #693) plutôt qu'à sa place : rendre le texte d'un
        bloc reste la façon normale de demander une réponse dont on n'a rien à
        faire avant qu'elle soit entière.

        `effort` (#253) est le niveau d'effort demandé au modèle, tel qu'il est
        porté par la définition de l'agent. Il n'arrive ici **que s'il est
        admis** — l'appelant le passe au tamis de `effort_admis`, qui est le seul
        endroit où la question se tranche — si bien qu'un fournisseur sans
        `MODELES` n'en voit jamais un seul. C'est aussi pourquoi il porte un
        défaut : un fournisseur tiers qui l'ignore reste conforme sans changer
        une ligne, et le réglage n'est jamais une condition d'exécution.
        """
        raise NotImplementedError

    async def generate_stream(
        self,
        prompt: str,
        *,
        model: str,
        system_prompt: str | None = None,
        effort: str | None = None,
    ) -> AsyncIterator[str]:
        """Le même appel que `generate`, rendu **par incréments** (#693).

        La frontière expose ici ce que `generate` ne pouvait pas dire : une
        réponse qui s'écrit. L'appelant reçoit les morceaux dans l'ordre où le
        fournisseur les produit, et **la concaténation des morceaux est
        exactement ce que `generate` aurait rendu** — c'est le seul invariant du
        canal, et celui dont dépend le contrat de la trame `fin` du flux de chat
        (`maestro.controltower.chat`, docs/05 §6.5) : un client qui recolle les
        `delta` doit retomber sur le message complet, sans un caractère de plus
        ni de moins, sans réordonnancement.

        **Capacité optionnelle, et honorée par tous** — c'est ce qui la distingue
        de `run_agent`, qui se refuse (`UnsupportedCapability`) quand un
        fournisseur ne sait pas l'exécuter. Ici l'implémentation par défaut *est*
        une réponse valide : elle appelle `generate` et rend le texte entier en
        **un seul** morceau. Un fournisseur qui ne sait pas streamer continue donc
        de fonctionner sans être modifié, et l'appelant n'a aucune capacité à
        tester avant d'appeler — il consomme des incréments, il y en a un ou
        cent. C'est le pendant exact, à l'étage fournisseur, de ce que
        `RepondeurChat.produire` fait à l'étage répondeur.

        Un texte vide ne rend **aucun** morceau plutôt qu'un morceau vide : « le
        modèle n'a rien dit » se lit à l'absence d'incréments, et non à un
        fragment qui ferait croire à un début de réponse.

        Un fournisseur qui **échoue en cours de flux** lève, comme `generate` :
        les morceaux déjà rendus l'ont été, et c'est à l'appelant de décider ce
        qu'il en fait — les publier puis se taire est précisément ce que le canal
        de chat interdit (`Redaction.interruption`, #693). La frontière ne
        rattrape rien et ne rejoue rien : elle ne sait pas si ce qui est déjà
        parti a été montré à quelqu'un.
        """
        # Le mot-clé ne voyage que s'il a quelque chose à dire (#253) : sans
        # effort demandé, l'appel est **au bit près** celui d'avant ce lot, et un
        # fournisseur qui n'a pas surchargé `generate` avec ce paramètre continue
        # de streamer sans changer une ligne.
        reglage = {"effort": effort} if effort else {}
        texte = await self.generate(
            prompt, model=model, system_prompt=system_prompt, **reglage
        )
        if texte:
            yield texte

    async def generate_with_images(
        self,
        prompt: str,
        *,
        images: Sequence[ImageJointe],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        """Le même appel que `generate`, avec des **images** montrées au modèle (#1163).

        Ce qui fait lire une maquette, un schéma ou une photo de tableau blanc
        joints à un objectif : le modèle les regarde et en rend le texte
        (`maestro.sources.images`). Le prompt et les images partent dans le **même**
        message, les images d'abord — c'est l'ordre que recommandent les
        fournisseurs qui les acceptent.

        **Capacité optionnelle, et refusée par défaut** — comme `run_agent` et à
        l'inverse de `generate_stream` : un fournisseur qui ne sait pas voir ne
        peut pas simuler la vue, et rendre du texte sans l'image serait pire que
        rien, puisque le brief croirait l'avoir lue. Il lève donc
        `UnsupportedCapability`, que la lecture des sources mue en ligne
        « image non regardée » du rapport, **avec le nom du fournisseur** : c'est
        l'agnosticisme de modèle (O7) — dire ce qu'on ne peut pas faire ici plutôt
        que le taire. Un fournisseur qui la surcharge peut encore échouer sur un
        modèle qui ne voit pas (un endpoint qui refuse l'image) : l'erreur remonte
        alors telle quelle, et c'est l'endpoint qui a jugé, pas une liste.
        """
        raise UnsupportedCapability(
            f"Le fournisseur {self.name!r} ne sait pas montrer une image au modèle."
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
        on_blocage: Signaleur | None = None,
        on_decision: Consigneur | None = None,
        credit_arbitrage: CreditArbitrage | None = None,
        on_courrier: Courrier | None = None,
        on_question: Questionneur | None = None,
        on_processus: Callable[[ReleveConfinement], None] | None = None,
        plafond_tours: int | None = PLAFOND_TOURS_DEFAUT,
        projet: Project | None = None,
        effort: str | None = None,
        session: SessionAgent | None = None,
    ) -> str:
        """Exécution *agentique outillée* : renvoie le compte-rendu final de l'agent.

        Le modèle dispose des outils `tools` (fichiers, shell…) et travaille dans
        `workspace`, son **répertoire de travail isolé** (cf. `maestro.sandbox`), où
        il produit un livrable concret (des fichiers). Là où `generate` rend du texte,
        `run_agent` *agit* dans un espace dédié.

        `projet` (#226) est le projet dans lequel la tâche travaille — `workspace`
        est alors l'espace **dérivé** de ce projet (#224 : worktree ou copie), et
        non plus un répertoire jetable. Un fournisseur qui **isole** l'exécution
        s'en sert pour monter cet espace sans jamais monter la racine du projet,
        et pour que les exclusions du périmètre tiennent jusque dans le conteneur
        (`maestro.sandbox.container`). Les autres n'ont rien à en faire :
        l'exécution voit le même `workspace` dans les deux cas.

        `mcp_serveurs` (#104) sont les serveurs MCP déclarés par l'agent, **déjà
        résolus** (`maestro.agents.mcp.resolus` — plus aucune référence
        `${VAR}`) : un fournisseur qui honore la capacité les monte sur la
        session (et rien d'autre — aucune configuration MCP ambiante), ou lève
        `McpServerUnavailable` si l'un d'eux est injoignable. La déclaration
        reste agnostique : la traduction vers le format natif vit ici, jamais
        dans la logique d'agent.

        `politique` (#110) est la politique allow/deny de l'agent, **déjà
        appliquée en amont** au montage (outils filtrés, serveurs MCP refusés
        non montés) : le fournisseur qui la reçoit doit en plus **refuser au
        vol** tout appel d'outil qu'elle interdit (ex. un outil MCP refusé
        individuellement sur un serveur monté) — refus propre servi au modèle,
        qui poursuit sa tâche ; la violation n'est jamais fatale au run. Chaque
        refus est signalé via `on_refus(outil, raison)` quand il est fourni —
        c'est le canal de traçage de l'appelant (journal, fil temps réel) ; un
        échec du callback ne doit jamais casser l'exécution observée.

        `on_arbitrage_acte` (#583) est le canal du **troisième cran** de cette
        même politique (`ask`, #580) : un appel qu'elle soumet à arbitrage est
        **suspendu**, l'outil et ses arguments partent sur ce canal, et l'issue
        décide — `(True, détail)` laisse l'appel passer, `(False, détail)` le
        refuse avec son motif. C'est l'appelant qui compose la demande et la
        soumet au validateur configuré : le fournisseur ne connaît ni la tâche,
        ni le run. Il dit en revanche **quel cran** vaut pour cet appel — le
        décideur de la politique, ou le défaut quand l'appel sort de la portée
        de son entrée (#1226) —, et ce décideur part avec la demande (#1278) :
        lui seul voit les arguments dont le cran dépend.

        Deux exigences pèsent sur le fournisseur qui l'honore, et aucune n'est
        négociable. Il doit **refuser** un appel à arbitrer quand le canal est
        absent ou en panne — jamais l'approuver par défaut (EF-08, ENF-04) — et
        il doit **borner son attente sous la borne de son propre runtime**, de
        sorte que l'issue vienne toujours de lui et jamais d'une échéance. Un
        runtime qui borne la durée d'un point de contrôle (c'est le cas du CLI
        Claude Code, 60 s par défaut) déciderait sinon du sort d'un acte sensible
        par un comportement qui n'est pas le nôtre. À l'expiration, le
        fournisseur rend un refus **motivé par l'attente** — la demande, elle,
        reste en vol.

        ⚠ Ce canal-ci et `on_arbitrage` (#582, plus bas) aboutissent au même
        validateur mais ne transportent pas la même chose, et ce n'est pas un
        doublon : l'un porte **l'acte qu'on a intercepté**, l'autre **la raison
        qu'un agent a rédigée**. Le second est un canal *de plus*, dont le
        silence ne dispense de rien (cadrage du parent #573).

        `on_activite` (#479) est le canal de « ce que l'agent fait **pendant**
        qu'il le fait » : le fournisseur l'appelle avec une ligne déjà composée
        (`maestro.providers.activite`) chaque fois qu'il a quelque chose à dire —
        appel d'outil et sa cible, jalon de texte — **pendant** l'exécution, et
        non à son issue. Sans lui, une tâche de dix minutes produit dix minutes
        de silence : le moteur ne consigne que le début et la fin, et rien entre
        les deux, quelle que soit la durée.

        Deux exigences pèsent sur le fournisseur qui l'honore, et elles ne sont
        pas symétriques. Il doit signaler **chaque occurrence**, sans
        déduplication : savoir *quels* outils ont servi, mais ni combien de fois
        ni dans quel ordre, ne dit pas ce qu'un agent est en train de faire. Il
        doit en revanche **borner le débit** de ce qu'il publie — un agent
        outillé émet vite, et republier tout tel quel noierait le bus comme le
        flot d'une ligne par outil noyait la console du pilote (#240). Les deux
        tiennent ensemble parce que le regroupement se fait **après**
        l'observation, jamais à sa place : `RegulateurActivite` voit tous les
        gestes et n'en publie qu'un compte rendu périodique, qui annonce son
        propre regroupement.

        Même règle que `on_refus` sur les échecs : un callback qui lève ne doit
        jamais casser l'exécution observée.

        `on_etapes` (#489) est le canal de la **checklist** de la tâche : le
        fournisseur l'appelle avec l'état complet de la liste de l'agent chaque
        fois que celui-ci la pose ou la met à jour. L'état **complet** et non un
        delta, à dessein — c'est `maestro.detail_tache.SuiviChecklist` qui décide
        de ce qui progresse, et lui confier des deltas l'obligerait à
        reconstituer un état que l'agent vient de donner en entier.

        Depuis #1291, un fournisseur qui l'honore expose à l'agent le **verbe de
        Maestro** `tenir_checklist(etapes)` et en sert le contrat tel quel
        (`maestro.providers.checklist.servir` : entrée, fautes dites à l'agent,
        accusé) — il ne **lit** plus la liste dans un outil qui lui serait propre.
        C'était le cas du fournisseur Claude, qui la lisait dans l'outil
        `TodoWrite` de son CLI, et c'est ce qui a laissé toutes les checklists à
        0/N le jour où le CLI a changé d'outil (docs/44).

        Capacité **optionnelle au second degré** : un fournisseur peut honorer
        `run_agent` sans jamais appeler ce canal, s'il ne sert pas d'outils. La
        tâche reste alors exactement ce qu'elle est sans lui — pas de checklist
        vide, pas de bloc qui promette un contenu absent (règle de #246).

        Même règle que les deux autres canaux sur les échecs : un callback qui
        lève ne casse jamais l'exécution observée.

        `on_arbitrage` (#582, `maestro.providers.arbitrage`) est le seul canal
        des quatre qui aille **dans l'autre sens** : les trois précédents
        rapportent ce que le fournisseur observe, celui-ci porte une question de
        l'agent et rapporte la réponse. Un fournisseur qui l'honore expose à
        l'agent un outil `demander_arbitrage(raison)`, appelle ce canal quand
        l'agent s'en sert, **attend** la décision et la lui rend — approuvée, il
        poursuit ; refusée, il reçoit un motif exploitable et poursuit sans
        l'action. Capacité optionnelle au second degré, comme `on_etapes` : un
        fournisseur sans outillage n'expose rien et le moteur ne s'en aperçoit
        pas.

        L'exigence n'est pas non plus la même : ici, un callback qui lève ne
        peut pas être avalé en silence — le fournisseur doit rendre à l'agent un
        **refus** motivé (`maestro.providers.arbitrage.CANAL_EN_ERREUR`). Une
        panne d'observation ne coûte qu'une ligne de journal ; une panne du
        canal de décision laisserait l'agent sans réponse devant l'action même
        qu'il jugeait irréversible.

        `on_blocage` (#719, `maestro.providers.blocage`) part lui aussi **de**
        l'agent, et c'est le seul des cinq qui n'en revienne pas : un fournisseur
        qui l'honore expose un outil `signaler_blocage(raison)`, appelle ce canal
        quand l'agent s'en sert, et **rend la main immédiatement**. Rien n'est
        soumis à personne, rien n'est attendu, l'agent n'est jamais suspendu — un
        verbe qui attendrait serait un troisième canal d'arbitrage à tenir
        d'accord avec les deux autres (docs/31 §3.1), et c'est exactement ce que
        la signature synchrone de `Signaleur` rend inexprimable.

        Il **n'a donc pas de fenêtre de crédit** (`credit_arbitrage` ci-dessous)
        et n'en aura jamais : on ne mesure que les attentes, et celle-ci n'existe
        pas. Capacité optionnelle au second degré, comme `on_etapes` et
        `on_arbitrage`.

        `on_decision` (#1024, `maestro.providers.decision`) part de l'agent et
        n'en revient pas non plus : un fournisseur qui l'honore expose un outil
        `consigner_decision(decision, raison)` et appelle ce canal quand l'agent
        s'en sert. Il dit ce que l'agent a **tranché seul** et pourquoi, au
        moment où il le tranche ; l'appelant l'écrit au journal du run.

        C'est la seconde moitié du régime de docs/37 §2.2 — ce qui demande un
        humain se demande (les deux canaux d'arbitrage plus haut), **tout le
        reste se tranche seul et se consigne** —, et c'est pourquoi ce canal ne
        transporte ni décision à rendre, ni attente : rien n'est soumis à
        personne. Mêmes exigences que `on_blocage`, au mot près, y compris sur
        l'échec (l'agent attend un accusé, pas une réponse) : le fournisseur lui
        dit que sa décision **n'a pas** été consignée
        (`maestro.providers.decision.CANAL_EN_ERREUR`) au lieu d'avaler
        l'exception, faute de quoi il la croit écrite et ne la répète pas dans
        son compte-rendu final, seul endroit qui lui reste.

        L'exigence sur l'échec est celle du canal d'arbitrage et non celle des
        canaux d'observation, pour une raison qui leur est commune : l'agent
        **attend un accusé**, même s'il n'attend pas de réponse. Un callback qui
        lève ne remonte donc pas (il tuerait la tâche à l'instant où l'agent
        coopère) mais ne se tait pas non plus — le fournisseur lui dit que sa
        raison **n'a pas** été consignée
        (`maestro.providers.blocage.CANAL_EN_ERREUR`), faute de quoi il la croit
        transmise et ne la répète pas dans son compte-rendu final, seul endroit
        qui lui reste.

        `credit_arbitrage` (#584, `maestro.deliberation`) est le seul canal qui
        ne transporte ni observation ni décision : il transporte du **temps**. Le
        fournisseur qui honore l'un ou l'autre des deux canaux d'arbitrage
        ci-dessus **ouvre une fenêtre** (`credit.attente()`) autour de l'attente
        elle-même, et rien d'autre. L'appelant, lui, en déduit ce temps du délai
        qu'il a posé sur la tâche : un `timeout_s` ne tue jamais une tâche
        suspendue à une question adressée à un humain.

        C'est le fournisseur qui mesure parce qu'il est le seul à savoir, et
        l'écart n'est pas un détail de précision : il **cesse d'attendre** à sa
        propre borne pendant que la demande reste en vol (voir plus haut). Une
        mesure prise là où la demande est composée — dans le moteur — continuerait
        donc de courir pendant que l'agent a déjà repris son travail, et rendrait
        à la tâche du délai qu'elle a passé à travailler.

        Capacité optionnelle : sans ce canal, l'arbitrage fonctionne exactement
        comme avant et son temps reste compté dans celui de la tâche.

        `on_courrier` (#720, `maestro.providers.courrier`) est un canal de plus
        qui va **vers** l'agent : un fournisseur qui l'honore lui expose un outil
        `ecrire_a_un_pair(destinataire, message)` et appelle ce canal quand
        l'agent s'en sert. Il ne transporte **rien en retour** — l'appelant
        consigne le mot au journal du run et le publie en best-effort sur la
        boîte du destinataire, puis rend la main : l'agent n'attend pas, et
        aucune décision ne lui est due.

        Deux exigences, et elles ne ressemblent à aucune des précédentes. Le
        fournisseur doit **refuser lui-même** ce qui n'est pas adressable — un
        destinataire vide vaut *diffusion* côté transport, et l'identité de la
        boucle n'est pas un pair — parce que ces refus se répondent à l'agent et
        non à l'appelant. Et un callback qui lève **ne peut pas être avalé en
        silence** : la seule promesse de ce verbe étant l'écriture, son échec est
        la seule nouvelle qui change quelque chose pour l'agent
        (`maestro.providers.courrier.CANAL_EN_ERREUR`) — mais il ne doit pas
        pour autant tuer la tâche.

        Ce qui est promis à l'agent est une **trace adressée**, jamais une
        livraison : le transport est un pub/sub éphémère (pas de rejeu, abonné
        requis avant publication) et un agent n'existe que pendant sa tâche. Un
        fournisseur qui expose ce verbe doit donc le présenter ainsi — c'est la
        réserve de docs/31 §3.2, et elle est dans la description de l'outil.

        Capacité optionnelle au second degré, comme `on_etapes` et
        `on_arbitrage` : un fournisseur sans outillage n'expose rien et le moteur
        ne s'en aperçoit pas.

        `on_question` (#1023, `maestro.providers.question`) est le **second canal
        qui suspend l'agent**, et le seul dont la réponse soit du **texte** : un
        fournisseur qui l'honore expose `poser_une_question(question, hypothese,
        choix)` et suspend l'appel jusqu'à ce que ce canal rende la réponse
        humaine — ou `None`, quand personne n'a répondu.

        Trois exigences, et la troisième est le contraire de celle de
        l'arbitrage. Le fournisseur **ouvre la fenêtre de crédit** autour de
        l'attente, comme pour `on_arbitrage` : c'est le même temps humain, il n'a
        pas plus à être facturé à la tâche. Il **exige l'hypothèse** — ce que
        l'agent fera sans réponse — avant de poser quoi que ce soit : une attente
        bornée sans issue annoncée finirait sur un silence. Et il **ne borne
        rien** : la borne vit chez l'appelant, seul à pouvoir consigner les deux
        issues, si bien qu'un `None` ne s'invente pas ici — il se reçoit.

        ⚠ Ce canal n'autorise **aucun acte**. Il ne traverse pas le point de
        contrôle des appels d'outil, ne compose aucune demande de validation, et
        ce qu'un humain y écrit n'est jamais lu comme une approbation : un outil
        classé `ask` sans canal d'arbitrage reste refusé, qu'une question ait été
        posée ou non (EF-08, ENF-04).

        Capacité optionnelle comme les précédentes : sans ce canal, le verbe n'est
        pas exposé du tout — plutôt qu'exposé sans aboutir.

        `on_processus` (#1279, `maestro.sandbox.confinement`) ne part pas de
        l'agent : il part de sa **session**, une fois fermée. Ce qu'un agent lance
        pendant sa tâche — un serveur, un navigateur headless qui ouvre un port de
        débogage — ne doit pas survivre à cette tâche, qu'elle réussisse, échoue,
        soit relancée ou annulée : un fournisseur qui honore `run_agent` range
        tout ce que sa session lance dans un même arbre et l'arrête à la clôture.
        Il rend alors sur ce canal un `ReleveConfinement` — ce qui vivait encore et
        qu'il a arrêté, ce qui a **résisté** (nom et pid, que le journal du run
        doit dire), ou pourquoi la session n'a pas pu être confinée —, et rien
        quand il n'y a rien à dire.

        Un fournisseur dont la session ne lance aucun processus (un endpoint
        distant sans outils locaux) n'a rien à confiner et n'appelle jamais ce
        canal. Même règle que les canaux d'observation sur les échecs : un
        callback qui lève ne casse jamais l'exécution observée.

        `plafond_tours` (#239) borne la boucle agentique — dépassé ⇒
        `TurnLimitReached`. Il est **fourni par l'appelant** (le profil de
        l'agent, via `AgentRuntime`) et non lu dans une constante du fournisseur :
        un tour n'a pas de coût stable d'un rôle à l'autre (facteur 7 mesuré entre
        une tâche de validation et une tâche de conception), donc une borne unique
        protège mal les uns en bridant les autres. Un appel qui n'en fournit pas
        n'est **pas borné** (#494, `PLAFOND_TOURS_DEFAUT` valant `None`) : le
        défaut est l'absence de borne, et un fournisseur ne doit donc pas en
        inventer une — celui qui en veut une la reçoit.

        `effort` (#253) est le niveau d'effort demandé au modèle, porté par la
        définition de l'agent et passé par le runtime. Comme sur `generate`, il
        n'arrive ici **que s'il est admis** (`effort_admis`), et le runtime ne
        transmet même pas le mot-clé quand il n'y a rien à transmettre : un
        fournisseur outillé qui ne connaît pas ce réglage — le nôtre d'hier, ou
        celui d'un tiers — n'a rien à changer pour rester conforme.

        `session` (#1513) rouvre une conversation : la première exécution l'ouvre
        sous l'identifiant que Maestro a choisi (`SessionAgent`), les suivantes la
        reprennent avec ce qu'elle contenait. Sans `session`, chaque exécution part
        d'une conversation neuve. Le banc comparatif s'en sert pour l'agent seul, qui
        reprend le lendemain sa session de la veille comme le ferait une personne ;
        une tâche d'un run, pour reprendre la conversation que la limite d'usage a
        coupée (#1543). Un fournisseur qui ne sait pas rouvrir une conversation lève
        `UnsupportedCapability` plutôt que d'en ouvrir une neuve sans le dire, et le
        déclare (`rouvre_les_sessions`).

        Une **limite d'usage** du fournisseur lève `LimiteUsageAtteinte`, son instant
        de reprise compris quand il le donne : c'est le signal natif de l'adaptateur,
        mué dans les mots de Maestro, et jamais un message à relire.

        Capacité **optionnelle** : la base la refuse (`UnsupportedCapability`) ; un
        fournisseur outillé (Claude via l'Agent SDK) la surcharge. Le moteur reste
        agnostique — il teste la capacité, il ne présume pas du fournisseur.
        """
        raise UnsupportedCapability(
            f"Le fournisseur {self.name!r} n'expose pas d'exécution agentique outillée."
        )
