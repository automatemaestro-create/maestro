/**
 * Les aides partagées des tests de la Control Tower (#124) : ce que jsdom ne
 * fournit pas, les fabriques d'objets du domaine, et le rendu d'un composant
 * dans le contexte que le shell lui donne en vrai.
 *
 * Principe des fabriques : **des valeurs par défaut complètes, un `Partial` en
 * argument**. Un test ne pose que le champ qui l'intéresse (le statut d'une
 * validation, le coût d'un agent) et reste lisible ; ajouter un champ au type
 * côté backend ne casse pas trente tests, seulement la fabrique.
 */

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { render, type RenderResult } from "@testing-library/react";
import type { ReactNode } from "react";

import { FournisseurEtatGlobal } from "@/lib/etatGlobal";
import { AGENT_ORCHESTRATION } from "@/lib/orchestration";
import { ecrireProjetActifId, marquerEntreeDeSession } from "@/lib/projetActif";
// `import type` et pas autrement : `lib/useChat` importe `lib/api`, dont ce
// fichier ne doit **jamais** provoquer l'évaluation (voir l'avertissement de
// `tests/setup.ts` — un module déjà évalué rend les mocks locaux inopérants).
// Le type est effacé à la compilation, donc rien n'est importé à l'exécution :
// c'est déjà ce que fait `ControlTower` juste en dessous.
import type { ReponseEnCours } from "@/lib/useChat";
import type { ControlTower } from "@/lib/useControlTower";
import {
  AGENT_SOURCE_DEFAUT,
  CHAT_CONVERSATION_ORIGINE,
  ETAT_BILAN_ABSENT,
  EVENEMENT_TACHE_STATUT,
  EXECUTION_ANNULEE,
  EXECUTION_EN_COURS,
  ORIGINE_TRANCHEE,
  QUESTION_EN_ATTENTE,
  TAILLE_PAGE_JOURNAL_MAX,
} from "@/lib/types";
import type {
  AccesFournisseur,
  AgentCatalogue,
  AreteGraphe,
  BilanRun,
  CatalogueFournisseurs,
  ConnexionAcces,
  ConstatPoste,
  DemandeFournisseurDefaut,
  Epreuve,
  EtatConnexion,
  EtatAccueil,
  EtatInstallation,
  EtatFournisseurDefaut,
  RepertoireProjets,
  ResultatEpreuve,
  CoutExecution,
  CoutTache,
  CoutTacheAgregee,
  ConversationChat,
  CouloirFrise,
  Decision,
  DecisionPiece,
  DecisionsRun,
  DossierExplorateur,
  EntreeFrise,
  EntreeJournal,
  EtatAgent,
  Evenement,
  FriseRun,
  GrapheRun,
  MessageChat,
  NoeudGraphe,
  PageExplorateur,
  PageJournal,
  Projet,
  Question,
  ReponseBilan,
  ResumeExecution,
  RoleValideEquipe,
  SourceDeclaree,
  Tache,
  Usage,
  Validation,
} from "@/lib/types";

// --- Préférence système (thème #118) ---------------------------------------

const REQUETE_SOMBRE = "(prefers-color-scheme: dark)";

type EcouteurMedia = (evenement: MediaQueryListEvent) => void;

let ecouteursMedia = new Set<EcouteurMedia>();
let systemeSombre = false;

/**
 * La largeur de fenêtre que voient les requêtes `(min-width: …)` (#1107).
 *
 * jsdom n'a pas de mise en page : `window.innerWidth` vaut 1024 et ne dit rien
 * de ce qu'un `lg:` rendrait. Or le défaut de la colonne de conversation s'y
 * adosse — ouverte au large, fermée en dessous de `lg` —, et un `matchMedia` qui
 * répondrait toujours « non » ferait passer les tests du shell **par accident**,
 * en ne montrant jamais le cas nominal.
 *
 * Le défaut est donc **large** : c'est le poste de bureau, celui que docs/35
 * décrit et que la plupart des suites entendent monter. Un test qui veut la
 * fenêtre étroite le dit — `poserLargeurFenetre(420)`.
 */
const LARGEUR_PAR_DEFAUT = 1440;
const MIN_WIDTH = /^\(min-width:\s*([\d.]+)(rem|px)\)$/;
let largeurFenetre = LARGEUR_PAR_DEFAUT;

/** La largeur que rendront les requêtes `(min-width: …)`, en pixels CSS. */
export function poserLargeurFenetre(pixels: number): void {
  largeurFenetre = pixels;
}

/**
 * Change la largeur **en cours de session** et notifie les abonnés : la fenêtre
 * qu'on redimensionne au-delà d'un seuil, que l'écran doit suivre sans recharger.
 * Les abonnés ne sont pas rangés par requête : chacun relit la sienne.
 */
export function basculerLargeurFenetre(pixels: number): void {
  largeurFenetre = pixels;
  for (const ecouteur of [...ecouteursMedia]) {
    ecouteur({ media: "largeur" } as MediaQueryListEvent);
  }
}

/** Évalue une requête média contre l'état posé par les aides ci-dessus. */
function evaluerRequete(requete: string): boolean {
  if (requete === REQUETE_SOMBRE) return systemeSombre;
  const seuil = MIN_WIDTH.exec(requete);
  if (seuil === null) return false;
  const valeur = Number(seuil[1]);
  // 16 px par rem : le pas par défaut du navigateur, que le socle ne change pas.
  return largeurFenetre >= (seuil[2] === "rem" ? valeur * 16 : valeur);
}

/**
 * Installe le `matchMedia` que jsdom n'a pas. Appelé avant chaque test
 * (`setup.ts`) : l'OS y est en clair par défaut, la fenêtre large, et sans
 * écouteur hérité du test précédent.
 */
export function installerMatchMedia(): void {
  ecouteursMedia = new Set();
  systemeSombre = false;
  largeurFenetre = LARGEUR_PAR_DEFAUT;
  window.matchMedia = ((requete: string) => ({
    media: requete,
    // Getter et non valeur figée : une bascule d'OS — ou de largeur — doit être
    // vue par les appels suivants sans qu'on ait à réinstaller quoi que ce soit.
    get matches() {
      return evaluerRequete(requete);
    },
    addEventListener: (_type: string, ecouteur: EcouteurMedia) => {
      ecouteursMedia.add(ecouteur);
    },
    removeEventListener: (_type: string, ecouteur: EcouteurMedia) => {
      ecouteursMedia.delete(ecouteur);
    },
    // L'API dépréciée, au cas où une dépendance s'en sert encore.
    addListener: (ecouteur: EcouteurMedia) => ecouteursMedia.add(ecouteur),
    removeListener: (ecouteur: EcouteurMedia) => ecouteursMedia.delete(ecouteur),
    onchange: null,
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}

/** Règle la préférence de l'OS **sans** prévenir personne (état de départ). */
export function poserPreferenceSysteme(sombre: boolean): void {
  systemeSombre = sombre;
}

/**
 * Bascule la préférence de l'OS **en cours de session** et notifie les
 * abonnés — le cas que le mode « système » doit suivre (coucher du soleil,
 * réglage changé dans une autre fenêtre).
 */
export function basculerPreferenceSysteme(sombre: boolean): void {
  systemeSombre = sombre;
  for (const ecouteur of [...ecouteursMedia]) {
    ecouteur({ matches: sombre, media: REQUETE_SOMBRE } as MediaQueryListEvent);
  }
}

// --- Chemin courant et routeur (navigation #117, visite guidée #122) -------

let chemin = "/";

/** Le chemin que `usePathname` rendra — le mock vit dans `setup.ts`. */
export function poserChemin(nouveau: string): void {
  chemin = nouveau;
}

export function cheminCourant(): string {
  return chemin;
}

/**
 * Les navigations demandées par `router.push` depuis le dernier test. La visite
 * guidée s'en sert pour amener l'utilisateur sur la page d'une étape : c'est
 * l'observable qui dit qu'elle l'a fait.
 */
export const navigations: string[] = [];

/** Le routeur factice de `next/navigation` — poussée enregistrée, pas jouée. */
export function routeurFactice() {
  return {
    push: (url: string) => {
      navigations.push(url);
      chemin = url;
    },
    replace: (url: string) => {
      navigations.push(url);
      chemin = url;
    },
    back: () => {},
    forward: () => {},
    refresh: () => {},
    prefetch: () => {},
  };
}

// --- Fil de l'assistant (assistance #123) ----------------------------------

/** Ce que `useChat` rendra au panneau d'assistance — réglé par le test. */
export type FilFactice = {
  messages: MessageChat[];
  connecte: boolean;
  chargement: boolean;
  erreur: string | null;
  envoi: boolean;
  /** La réponse en train de s'écrire (#695) — `null` quand rien ne coule. */
  reponseEnCours: ReponseEnCours | null;
  /** Depuis #482 l'envoi porte aussi les **sources** déclarées du message. */
  envoyer: (contenu: string, sources?: SourceDeclaree[]) => Promise<void>;
  /** L'arrêt d'une génération en vol (#695) — noté, jamais joué. */
  interrompre: () => void;
  /** Le geste qui tranche une demande de cadrage (#943) — accord, refus, amendement. */
  trancherCadrage: (approuve: boolean, objectif?: string | null) => Promise<void>;
  /** Le geste qui répond à une question d'outillage (#1031) — l'option retenue. */
  repondreQuestion: (valeur: string) => Promise<void>;
  /** Le geste qui valide ou décline l'équipe proposée (#1146). */
  recruter: (
    approuve: boolean,
    roles?: RoleValideEquipe[],
    propositionId?: string,
  ) => Promise<void>;
  /** Le geste qui accepte ou refuse le projet proposé (#1294). */
  declarerProjet: (approuve: boolean) => Promise<void>;
  /** Le geste qui écrit, passe ou reporte une pièce d'outillage (#1161). */
  trancherPiece: (decision: DecisionPiece, empreinte: string) => Promise<void>;
  /** Le geste qui confirme ou écarte un geste sur un run (#1179). */
  trancherGeste: (approuve: boolean) => Promise<void>;
  /** Le geste qui confirme ou écarte le règlement d'une attente (#1183). */
  trancherReglement: (approuve: boolean) => Promise<void>;
  /** La conversation ouverte du fil (#696) — `""` tant que rien n'a été servi. */
  conversation: string;
  /** Les conversations du fil, la plus récente d'abord (#696). */
  conversations: ConversationChat[];
  /** Le geste « Nouvelle conversation » (#696). */
  nouvelleConversation: () => Promise<void>;
  /** Le retour sur une conversation existante (#696). */
  ouvrirConversation: (id: string) => void;
};

// Le défaut porte **une** conversation et non zéro : l'API n'en rend jamais
// aucune (un agent a toujours son `origine`, §6.14), et un défaut vide ferait
// auditer une colonne de propriétés amputée de son historique — le même piège
// que le pool MCP vide de `ecrans-reseau` (« un écran vide n'a presque pas de
// balises »).
function filParDefaut(): FilFactice {
  return {
    messages: [],
    connecte: true,
    chargement: false,
    erreur: null,
    envoi: false,
    reponseEnCours: null,
    envoyer: async () => {},
    interrompre: () => {},
    trancherCadrage: async () => {},
    repondreQuestion: async () => {},
    recruter: async () => {},
    declarerProjet: async () => {},
    trancherPiece: async () => {},
    trancherGeste: async () => {},
    trancherReglement: async () => {},
    conversation: CHAT_CONVERSATION_ORIGINE,
    conversations: [conversationFactice()],
    nouvelleConversation: async () => {},
    ouvrirConversation: () => {},
  };
}

/** Une carte de conversation, réduite à ce dont la colonne de propriétés se sert. */
export function conversationFactice(
  partiel: Partial<ConversationChat> = {},
): ConversationChat {
  return {
    agent: AGENT_ORCHESTRATION,
    id: CHAT_CONVERSATION_ORIGINE,
    titre: "Ajoute la pagination à la liste des projets",
    debut: "2026-07-28T10:00:00Z",
    derniere: "2026-07-28T10:12:00Z",
    messages: 4,
    ...partiel,
  };
}

let fil: FilFactice = filParDefaut();

export function poserFilAssistance(partiel: Partial<FilFactice> = {}): void {
  fil = { ...filParDefaut(), ...partiel };
}

export function filAssistanceCourant(): FilFactice {
  return fil;
}

/**
 * Les canaux passés à `useChat` depuis le début du test (#273).
 *
 * Même dessin que `porteesDemandees` (#281), et pour la même raison : le hook
 * est factice — son va-et-vient réseau ne peut pas être observé —, mais **ce
 * qu'on lui demande** l'est, et c'est là qu'est la promesse du chat global
 * (#269). « `@dev` change de destinataire, il ne recopie rien » ne se vérifie
 * qu'au nom du fil lu, le contenu rendu venant de `poserFilAssistance` quoi
 * qu'il arrive. Une liste et non la dernière valeur : c'est l'enchaînement qui
 * compte quand on bascule d'un interlocuteur à l'autre.
 */
export const canauxDemandes: string[] = [];

export function noterCanal(canal: string): void {
  canauxDemandes.push(canal);
}

/** Le dernier fil demandé — le destinataire courant de l'écran. */
export function canalCourant(): string | undefined {
  return canauxDemandes[canauxDemandes.length - 1];
}

/**
 * Les projets passés à `useChat` depuis le début du test (#683).
 *
 * Le pendant de `canauxDemandes` pour l'autre moitié de l'appel : le hook est
 * factice, mais **ce que l'écran lui donne** est observable, et c'est là qu'est
 * la promesse du lot — un run dicté au fil appartient au projet de la fenêtre,
 * faute de quoi il n'entre dans la vue d'aucun projet et devient introuvable.
 */
export const projetsDuFil: (string | null)[] = [];

export function noterProjetDuFil(projetId: string | null): void {
  projetsDuFil.push(projetId);
}

/** Le dernier projet passé au fil — celui de la fenêtre au moment de l'envoi. */
export function projetDuFilCourant(): string | null | undefined {
  return projetsDuFil[projetsDuFil.length - 1];
}

export function messageFactice(partiel: Partial<MessageChat> = {}): MessageChat {
  return {
    agent: "assistance",
    auteur: "utilisateur",
    contenu: "Bonjour",
    horodatage: "2026-07-28T10:00:00Z",
    // Ce qu'un message rattache (#268) : vide par défaut, comme dans un fil
    // ordinaire — seule une réponse de l'orchestration en porte.
    run_id: "",
    tache_id: "",
    ...partiel,
  };
}

// --- État temps réel (contexte du shell) -----------------------------------

function etatParDefaut(): ControlTower {
  return {
    taches: [],
    agents: [],
    evenements: [],
    validations: [],
    // Les questions d'agents (#1025) : aucune par défaut, comme les validations
    // — un écran qui n'en exerce pas ne doit pas en voir arriver une.
    questions: [],
    executions: [],
    couts: [],
    // Ce que le fil a dépensé (#1534) : rien de mesuré par défaut — le coût
    // cumulé reste la seule somme des grands livres, comme avant ce lot.
    fil: null,
    connecte: true,
    // Le pouls du shell (#475) : immobile par défaut, parce qu'un état factice ne
    // recharge rien. Un test qui exerce une vue abonnée au pouls
    // (`lib/useTachesRun`) le fait avancer d'un `poserEtatGlobal` au suivant —
    // c'est le seul observable qui distingue « rien n'a bougé » d'un rechargement.
    revision: 0,
    chargement: false,
    erreur: null,
    reassigner: async () => {},
    decider: async () => {},
    trancherBrief: async () => {},
    repondreAuBrief: async () => {},
    repondreAUneQuestion: async () => {},
    // La décision au plafond (#1182) : rien à trancher par défaut — un test qui
    // exerce le geste passe le sien (`vi.fn()`).
    trancherPlafond: async () => {},
    // Rend le **nouveau** run, comme la vraie : c'est lui qui porte `reprise_de`,
    // et un test qui n'en veut rien peut ignorer la valeur.
    relancerRun: async (runId: string) => ({
      run_id: `suite-de-${runId}`,
      objectif: "# Brief",
      statut: EXECUTION_EN_COURS,
      nb_taches: 0,
      cout_usd: null,
      ticket: null,
      projet_id: null,
      reprise_de: runId,
      debut: "2026-07-28T10:00:00Z",
      fin: null,
    }),
    // Les deux ordres de pause (#477) rendent le run **tel quel**, drapeau posé
    // ou retiré : la vraie implémentation rend le résumé relu après l'ordre, et
    // c'est ce que l'appelant en attend. Un test qui exerce le geste passe le
    // sien (`vi.fn()`), comme il le fait déjà de `relancerRun`.
    suspendreRun: async (runId: string) => ({
      ...runFactice({ run_id: runId }),
      en_pause: true,
    }),
    reprendreRun: async (runId: string) => ({
      ...runFactice({ run_id: runId }),
      en_pause: false,
    }),
    // L'interruption (#467) rend le run **soldé**, `fin` posée : c'est ce que la
    // route rend, et ce qui fait disparaître le bouton au rendu suivant. Un test
    // qui exerce le geste passe le sien (`vi.fn()`).
    interrompreRun: async (runId: string) => ({
      ...runFactice({ run_id: runId }),
      statut: EXECUTION_ANNULEE,
      fin: "2026-07-28T10:05:00Z",
    }),
    reglerCapacite: async () => {},
    // Le double ne relit rien : son état est celui qu'on pose (#1217).
    relire: () => {},
  };
}

/**
 * Un résumé de run minimal — le socle des doubles ci-dessus, et **exporté**
 * depuis #480 : trois écrans du chantier #472 en rendent (la liste, la vue d'un
 * run, l'état des runs au tableau de bord), et chacun réécrivait le sien.
 *
 * Les champs facultatifs du contrat (`vitalite`, `progression`, `en_pause`,
 * `cause`, `attente_depuis`…) restent **absents** plutôt que posés à une valeur
 * neutre : c'est ce que rend un backend antérieur au lot qui les a ajoutés, donc
 * le cas qu'un écran doit savoir traiter. Un test qui les veut les passe.
 */
export function runFactice(
  partiel: Partial<ResumeExecution> = {},
): ResumeExecution {
  return {
    run_id: "run-1",
    objectif: "objectif",
    statut: EXECUTION_EN_COURS,
    nb_taches: 0,
    cout_usd: null,
    ticket: null,
    projet_id: null,
    debut: "2026-07-28T10:00:00Z",
    fin: null,
    ...partiel,
  };
}

let etatGlobal: ControlTower = etatParDefaut();

/** Règle ce que le hook temps réel (mocké dans `setup.ts`) va rendre. */
export function poserEtatGlobal(partiel: Partial<ControlTower> = {}): void {
  etatGlobal = { ...etatParDefaut(), ...partiel };
}

export function etatGlobalCourant(): ControlTower {
  return etatGlobal;
}

/**
 * Les portées passées à `useControlTower` depuis le début du test (#281).
 *
 * Le hook est mocké — son va-et-vient réseau ne peut donc pas être observé —,
 * mais **ce qu'on lui demande** l'est, et c'est là qu'est la promesse du lot :
 * « aucun écran ne montre autre chose que le projet actif » se vérifie au
 * paramètre de la lecture, pas au contenu d'une réponse factice. Une liste et
 * non la dernière valeur : c'est l'enchaînement qui compte quand on change de
 * projet.
 */
export const porteesDemandees: string[] = [];

export function noterPortee(portee: string): void {
  porteesDemandees.push(portee);
}

// --- Projets déclarés et projet actif (porte d'entrée #279) ----------------

let projets: Projet[] = [];

/**
 * Ce que `chargerProjets` rendra — le mock vit dans `setup.ts`, au même titre
 * que celui des hooks temps réel : la porte d'entrée du shell lit cette liste à
 * chaque montage, aucun test n'a donc à monter de faux serveur pour elle.
 */
export function poserProjets(liste: Projet[]): void {
  projets = liste;
}

export function projetsDeclares(): Projet[] {
  return projets;
}

// --- Catalogue des fournisseurs, éclairé par le poste (#487) ---------------

/**
 * Le catalogue par défaut : **un poste nu**, deux fournisseurs au registre et
 * rien de détecté. C'est le contrat de la sonde (« un poste sans aucun outil
 * rend une liste vide sans erreur »), donc l'état à partir duquel tout test
 * d'avant #487 continue de dire vrai.
 *
 * Les colonnes du **registre** (#253) restent peuplées dans cet état : un poste
 * nu ne vide pas la gamme que Maestro annonce, c'est précisément ce que les deux
 * moitiés de la fiche distinguent.
 */
/**
 * Les accès que les deux fournisseurs du registre déclarent (#1609), recopiés de
 * `ClaudeProvider.ACCES` et `OpenAICompatProvider.ACCES` : ce que l'API sert.
 */
export const ACCES_CLAUDE: AccesFournisseur[] = [
  {
    id: "abonnement",
    libelle: "Abonnement Claude, par Claude Code sur ce poste",
    secret: null,
    cle_requise: false,
    adresse: null,
    adresse_defaut: null,
    temoins: ["cli:claude", "cle:CLAUDE_CODE_OAUTH_TOKEN"],
    connexion: '"C:\\Program Files\\Maestro\\python\\maestro-connexion.exe"',
    opens_login: true,
  },
  {
    id: "cle",
    libelle: "Clé d'API Anthropic",
    secret: "ANTHROPIC_API_KEY",
    cle_requise: true,
    adresse: null,
    adresse_defaut: null,
    temoins: ["cle:ANTHROPIC_API_KEY"],
    connexion: null,
    opens_login: false,
  },
];

export const ACCES_OPENAI: AccesFournisseur[] = [
  {
    id: "local",
    libelle: "Serveur de modèles sur ce poste, comme Ollama",
    secret: null,
    cle_requise: false,
    adresse: "OPENAI_BASE_URL",
    adresse_defaut: "http://localhost:11434/v1",
    temoins: ["serveur:ollama", "serveur:openai-configure"],
    connexion: null,
    opens_login: false,
  },
  {
    id: "cle",
    libelle: "Service compatible OpenAI, avec une clé",
    secret: "OPENAI_API_KEY",
    cle_requise: true,
    adresse: "OPENAI_BASE_URL",
    adresse_defaut: "https://api.openai.com/v1",
    temoins: ["cle:OPENAI_API_KEY"],
    connexion: null,
    opens_login: false,
  },
];

export const CATALOGUE_POSTE_NU: CatalogueFournisseurs = {
  fournisseurs: [
    {
      nom: "claude",
      modeles: [
        { nom: "claude-opus-5", libelle: "Opus 5", efforts: ["high", "xhigh"] },
        { nom: "claude-sonnet-5", libelle: "Sonnet 5", efforts: ["high"] },
      ],
      modeles_libres: true,
      acces: ACCES_CLAUDE,
      outille: true,
      images: true,
      supporte: true,
      present_ici: false,
      utilisable_ici: false,
      modeles_ici: [],
      constats: [],
    },
    {
      // Gamme vide **et** libre : « saisis le nom que sert ton endpoint »,
      // jamais « rien à proposer » (#253).
      nom: "openai",
      modeles: [],
      modeles_libres: true,
      acces: ACCES_OPENAI,
      outille: false,
      images: true,
      supporte: true,
      present_ici: false,
      utilisable_ici: false,
      modeles_ici: [],
      constats: [],
    },
  ],
  hors_registre: [],
  incertitudes: [],
};

// --- Fournisseur par défaut du poste (#1609) -------------------------------

/**
 * L'état d'un poste où **rien n'a été choisi** : l'exécution suit son défaut,
 * Claude par l'abonnement, et aucune variable ne l'impose.
 */
export const ETAT_FOURNISSEUR_DEFAUT_NU: EtatFournisseurDefaut = {
  choix: null,
  effectif: {
    fournisseur: "claude",
    acces: "abonnement",
    modele: null,
    modele_par_defaut: "claude-opus-5",
  },
  environnement: [],
  cles: [],
};

let etatFournisseurDefaut: EtatFournisseurDefaut = ETAT_FOURNISSEUR_DEFAUT_NU;
let verdictEpreuve: Epreuve = { ok: true, motif: "ok", precision: "" };
let panneFournisseurDefaut: string | null = null;
let coupureFournisseurDefaut: unknown = null;

/** Ce que l'écran a éprouvé, puis enregistré — dans l'ordre, pour les assertions. */
export const demandesEprouvees: DemandeFournisseurDefaut[] = [];
export const demandesEnregistrees: DemandeFournisseurDefaut[] = [];

/** Ce que `chargerFournisseurDefaut` rendra — le mock vit dans `setup.ts`. */
export function poserFournisseurDefaut(
  partiel: Partial<EtatFournisseurDefaut> = {},
): void {
  etatFournisseurDefaut = { ...ETAT_FOURNISSEUR_DEFAUT_NU, ...partiel };
  verdictEpreuve = { ok: true, motif: "ok", precision: "" };
  panneFournisseurDefaut = null;
  coupureFournisseurDefaut = null;
  demandesEprouvees.length = 0;
  demandesEnregistrees.length = 0;
  connexionCourante = null;
  connexionsOuvertes.length = 0;
}

// --- La connexion d'un accès, ouverte par l'API (#1704) ---------------------

/** La page d'autorisation que la double rend, comme l'API rend celle du CLI. */
export const PAGE_CONNEXION = "https://claude.example/oauth/authorize?redirect_uri=localhost";

let connexionCourante: ConnexionAcces | null = null;

/** Les connexions que l'écran a ouvertes, dans l'ordre : `[fournisseur, accès]`. */
export const connexionsOuvertes: [string, string][] = [];

/** La double de `POST /api/fournisseurs/login` : une connexion en attente, sa page rendue. */
export function ouvertureConnexionFactice(fournisseur: string, acces: string): ConnexionAcces {
  if (coupureFournisseurDefaut !== null) throw coupureFournisseurDefaut;
  connexionsOuvertes.push([fournisseur, acces]);
  connexionCourante = {
    provider: fournisseur,
    access: acces,
    state: "pending",
    url: PAGE_CONNEXION,
    detail: "",
  };
  return connexionCourante;
}

/** La double de `GET /api/fournisseurs/login` : la connexion en cours, ou `null`. */
export function connexionDuPoste(): ConnexionAcces | null {
  return connexionCourante;
}

/** La double de `DELETE /api/fournisseurs/login` : une connexion en attente est annulée. */
export function annulationConnexionFactice(): ConnexionAcces | null {
  if (connexionCourante?.state === "pending") {
    connexionCourante = { ...connexionCourante, state: "cancelled", url: null };
  }
  return connexionCourante;
}

/**
 * L'issue que la connexion en cours prend — ce que la personne a fait dans son
 * navigateur ; `null` : l'API ne sert plus de connexion (redémarrée).
 */
export function poserIssueConnexion(etat: EtatConnexion | null, detail = ""): void {
  connexionCourante =
    etat === null || connexionCourante === null
      ? null
      : { ...connexionCourante, state: etat, url: etat === "pending" ? PAGE_CONNEXION : null, detail };
}

/**
 * L'API ne reçoit plus les gestes : l'épreuve et l'enregistrement lèvent cette
 * erreur. Le test la construit lui-même, `ErreurApi` comprise : ce module ne doit
 * pas importer `@/lib/api` (voir `setup.ts`).
 */
export function poserCoupureFournisseurDefaut(erreur: unknown): void {
  coupureFournisseurDefaut = erreur;
}

/** Le verdict que la prochaine épreuve rendra — et que l'enregistrement opposera. */
export function poserVerdictEpreuve(verdict: Epreuve): void {
  verdictEpreuve = verdict;
}

/** L'API ne répond plus : la lecture du fournisseur par défaut lève ce message. */
export function poserPanneFournisseurDefaut(message: string): void {
  panneFournisseurDefaut = message;
}

export function fournisseurDefautDuPoste(): EtatFournisseurDefaut {
  if (panneFournisseurDefaut !== null) throw new Error(panneFournisseurDefaut);
  return etatFournisseurDefaut;
}

/** La double de `POST /api/fournisseurs/epreuve` : le verdict posé, et le modèle demandé. */
export function epreuveFactice(demande: DemandeFournisseurDefaut): ResultatEpreuve {
  if (coupureFournisseurDefaut !== null) throw coupureFournisseurDefaut;
  demandesEprouvees.push(demande);
  return {
    epreuve: verdictEpreuve,
    modele: demande.modele ?? etatFournisseurDefaut.effectif.modele_par_defaut ?? "",
  };
}

/**
 * La double de `PUT /api/fournisseurs/defaut` : refusé avec le verdict quand
 * l'épreuve échoue, sinon le choix devient l'état — sans environnement qui
 * l'impose, c'est aussi ce que l'exécution utilise.
 */
export function enregistrementFactice(
  demande: DemandeFournisseurDefaut,
): { etat: EtatFournisseurDefaut } | { refus: Epreuve } {
  if (coupureFournisseurDefaut !== null) throw coupureFournisseurDefaut;
  demandesEnregistrees.push(demande);
  if (!verdictEpreuve.ok) return { refus: verdictEpreuve };
  const acces = (demande.fournisseur === "claude" ? ACCES_CLAUDE : ACCES_OPENAI).find(
    (candidat) => candidat.id === demande.acces,
  );
  const secret = acces?.secret;
  etatFournisseurDefaut = {
    ...etatFournisseurDefaut,
    choix: {
      fournisseur: demande.fournisseur,
      acces: demande.acces,
      modele: demande.modele,
      // Comme l'API : une adresse laissée vide est enregistrée sous celle de l'accès.
      adresse: acces?.adresse ? (demande.adresse ?? acces.adresse_defaut) : null,
      eprouve_le: "2026-11-09T10:00:00+00:00",
      pose_le: "2026-11-09T10:00:00+00:00",
    },
    effectif:
      etatFournisseurDefaut.environnement.length > 0
        ? etatFournisseurDefaut.effectif
        : {
            ...etatFournisseurDefaut.effectif,
            fournisseur: demande.fournisseur,
            acces: demande.acces,
            modele: demande.modele,
          },
    cles:
      demande.cle === null || !secret
        ? etatFournisseurDefaut.cles
        : [...new Set([...etatFournisseurDefaut.cles, secret])],
  };
  return { etat: etatFournisseurDefaut };
}

/** Un constat de sonde, valeurs par défaut complètes (patron des fabriques). */
export function constatPosteFactice(
  champs: Partial<ConstatPoste> = {},
): ConstatPoste {
  return {
    genre: "cli",
    cle: "cli:claude",
    libelle: "Claude Code",
    fournisseur: "claude",
    utilisable: true,
    detail: "runtime des agents Claude",
    origine: "/usr/local/bin/claude",
    modeles: [],
    incertitude: null,
    ...champs,
  };
}

let cataloguePoste: CatalogueFournisseurs = CATALOGUE_POSTE_NU;

/**
 * Ce que `chargerFournisseurs` rendra — le mock vit dans `setup.ts`, au même
 * titre que celui des hooks temps réel : le formulaire d'agent lit ce catalogue
 * à chaque montage, aucun test n'a donc à monter de faux serveur pour lui.
 */
export function poserFournisseurs(catalogue: CatalogueFournisseurs): void {
  cataloguePoste = catalogue;
}

export function fournisseursDuPoste(): CatalogueFournisseurs {
  return cataloguePoste;
}

// --- Premier lancement et répertoire des projets (#642, #1022) -------------

/**
 * Un poste dont le premier lancement est **terminé** : le défaut, pour que tout
 * test écrit avant #642 dise encore vrai — une liste vide ouvre la création.
 */
export const ACCUEIL_TERMINE: EtatAccueil = {
  a_faire: false,
  termine_le: "2026-11-01T09:00:00+00:00",
};

let accueilPose: EtatAccueil = ACCUEIL_TERMINE;
let panneAccueil: string | null = null;

/** Combien de fois l'écran a noté la fin du parcours (`POST /api/accueil/terminer`). */
export const finsDuPremierLancement = { nombre: 0 };

/** Ce que `chargerAccueil` rendra — le mock vit dans `setup.ts`. */
export function poserAccueil(partiel: Partial<EtatAccueil> = {}): void {
  accueilPose = { ...ACCUEIL_TERMINE, ...partiel };
  panneAccueil = null;
  finsDuPremierLancement.nombre = 0;
}

/** L'API ne répond plus : la lecture du premier lancement lève ce message. */
export function poserPanneAccueil(message: string): void {
  panneAccueil = message;
}

export function accueilDuPoste(): EtatAccueil {
  if (panneAccueil !== null) throw new Error(panneAccueil);
  return accueilPose;
}

/**
 * Une installation cohérente (#1622) : le produit à sa version, et le CLI que son
 * SDK embarque — ce qu'une installation neuve sert.
 */
export const INSTALLATION_COHERENTE: EtatInstallation = {
  forme: "installation",
  produit: { version: "0.1.0", releve: "" },
  cli_claude: {
    provenance: "paquet",
    chemin:
      "C:/Users/camille/AppData/Local/Programs/Maestro/resources/produit/runtime/python/Lib/site-packages/claude_agent_sdk/_bundled/claude.exe",
    version: "2.1.281",
  },
};

let installationPosee: EtatInstallation = INSTALLATION_COHERENTE;
let panneInstallation: string | null = null;

/** Ce que `chargerInstallation` rendra — le mock vit dans `setup.ts`. */
export function poserInstallation(
  partiel: Partial<EtatInstallation> = {},
): void {
  installationPosee = { ...INSTALLATION_COHERENTE, ...partiel };
  panneInstallation = null;
}

/** L'API ne répond plus : la lecture de l'installation lève ce message. */
export function poserPanneInstallation(message: string): void {
  panneInstallation = message;
}

export function installationDuPoste(): EtatInstallation {
  if (panneInstallation !== null) throw new Error(panneInstallation);
  return installationPosee;
}

/** La double de `POST /api/accueil/terminer` : le parcours est fini, une fois noté. */
export function finDuPremierLancementFactice(): EtatAccueil {
  finsDuPremierLancement.nombre += 1;
  accueilPose = { a_faire: false, termine_le: accueilPose.termine_le ?? "2026-11-11T09:00:00+00:00" };
  return accueilPose;
}

/** Le répertoire que Maestro propose, déjà créé : l'étape du dossier est faite. */
export const REPERTOIRE_PROPOSE: RepertoireProjets = {
  chemin: "C:/Users/essai/Maestro",
  par_defaut: true,
  existe: true,
  cree: false,
  refus: null,
};

let repertoirePose: RepertoireProjets = REPERTOIRE_PROPOSE;
let repertoireRetenu: Promise<void> | null = null;

/** Ce que `chargerRepertoireProjets` rendra — le mock vit dans `setup.ts`. */
export function poserRepertoire(partiel: Partial<RepertoireProjets> = {}): void {
  repertoirePose = { ...REPERTOIRE_PROPOSE, ...partiel };
  repertoireRetenu = null;
}

/**
 * Retient les lectures du répertoire jusqu'à ce que la fonction rendue les
 * relâche : sur la vraie stack, les réglages reviennent chacun à son heure, et
 * un écran qui en lit plusieurs doit tenir quel que soit l'ordre.
 */
export function retenirRepertoire(): () => void {
  let relacher = () => {};
  repertoireRetenu = new Promise<void>((resoudre) => {
    relacher = resoudre;
  });
  return () => {
    repertoireRetenu = null;
    relacher();
  };
}

export function repertoireDuPoste(): RepertoireProjets | Promise<RepertoireProjets> {
  if (repertoireRetenu === null) return repertoirePose;
  return repertoireRetenu.then(() => repertoirePose);
}

// --- Catalogue des agents (rôles connus, vocabulaire — #255, #256) ----------

let catalogueAgentsPose: AgentCatalogue[] = [];

/**
 * Ce que `chargerCatalogue` rendra — le mock vit dans `setup.ts`, au même titre
 * que celui des fournisseurs.
 *
 * Le défaut est **vide**, comme `poserProjets`/`poserJournal` et contrairement à
 * `CATALOGUE_POSTE_NU` : un poste nu garde une gamme (le registre ne dépend pas
 * de la machine), là où un catalogue d'agents vide est un état parfaitement
 * ordinaire. Un test qui regarde les rôles proposés pose le sien.
 *
 * Sans ce point d'entrée, tout test montant le formulaire d'agent partirait sur
 * un vrai `fetch` depuis #255, qui y lit les rôles déjà portés par le catalogue.
 * #256 lit la **même** réponse pour en tirer le vocabulaire des compétences
 * déjà en usage : deux lectures du formulaire, une seule fixture.
 */
export function poserCatalogueAgents(fiches: AgentCatalogue[]): void {
  catalogueAgentsPose = fiches;
  panneCatalogueAgents = null;
}

let panneCatalogueAgents: string | null = null;

/** `chargerCatalogue` échouera avec ce message, jusqu'au prochain `poserCatalogueAgents`. */
export function poserPanneCatalogueAgents(message: string): void {
  panneCatalogueAgents = message;
}

export function catalogueAgents(): AgentCatalogue[] {
  if (panneCatalogueAgents !== null) throw new Error(panneCatalogueAgents);
  return catalogueAgentsPose;
}

// --- Journal persisté (#478) -----------------------------------------------

let entreesJournal: EntreeJournal[] = [];

/**
 * Ce que `chargerJournal` rendra — le mock vit dans `setup.ts`, au même titre
 * que celui des hooks temps réel.
 *
 * Depuis #478 la page Journal et la vue d'un run **partent de l'historique
 * persisté** au lieu du seul WebSocket : sans ce point d'entrée, tout test qui
 * les rend taperait le réseau, et son premier rendu resterait figé sur « Lecture
 * du journal… » — un écran de chargement qu'aucune assertion ne cherche.
 * L'historique par défaut est **vide**, ce qui rend exactement ce que rendait un
 * fil sans événement avant ce lot : les tests d'avant continuent de dire vrai.
 */
export function poserJournal(entrees: EntreeJournal[]): void {
  entreesJournal = entrees;
}

/** Une page de journal factice — le `total` suit ce qui a été posé. */
export function pageJournalCourante(): PageJournal {
  return {
    entrees: entreesJournal,
    total: entreesJournal.length,
    page: 1,
    taille: TAILLE_PAGE_JOURNAL_MAX,
    pages: entreesJournal.length > 0 ? 1 : 0,
  };
}

/**
 * Une entrée de journal, réduite à ce qu'un test nomme — le reste vide, comme
 * une vraie entrée dont l'événement ne renseignait pas tout.
 */
export function entreeJournalFactice(
  partiel: Partial<EntreeJournal> = {},
): EntreeJournal {
  return {
    id: "j-0001",
    type: EVENEMENT_TACHE_STATUT,
    run_id: "",
    tache_id: "",
    titre: "",
    agent: "",
    role: "",
    statut: "",
    detail: "",
    description: "",
    projet_id: null,
    horodatage: "2026-07-28T10:00:00+00:00",
    ...partiel,
  };
}

/**
 * Le projet ouvert dans cette session : **déclaré**, **mémorisé** et **entré**,
 * les trois conditions pour que la garde du shell laisse entrer (#279, #1293).
 * Sans lui, tout rendu du `Shell` s'arrête à la porte — ce qui est le
 * comportement voulu au démarrage, mais pas ce que la plupart des tests
 * observent : ils regardent un écran **pendant** une session, comme un
 * rechargement le retrouve. Le démarrage lui-même est couvert par
 * `projet-actif.test.tsx` et `demarrage.test.tsx`.
 */
export function poserProjetActif(projet: Projet = projetFactice()): Projet {
  poserProjets([projet]);
  ecrireProjetActifId(projet.id);
  marquerEntreeDeSession();
  return projet;
}

/**
 * Rend un composant sous le fournisseur d'état du shell — le contexte qu'il a
 * en vrai. Le fournisseur est le **vrai** (`lib/etatGlobal`) : seule la source
 * temps réel sous lui est factice, si bien que ce qu'il calcule lui-même (le
 * coût cumulé) reste exercé.
 *
 * Le **projet** lui est donné ici comme le shell le donne en vrai (#281) : sans
 * lui, aucun écran ne saurait nommer le vide qu'il affiche. Un test qui regarde
 * ce nom passe le sien en troisième argument ; les autres n'ont rien à changer.
 *
 * ⚠ Le `rerender` rendu est celui de Testing Library, **tel quel** : il remplace
 * tout l'arbre par ce qu'on lui passe, fournisseur compris. Un test qui re-rend
 * un composant lisant l'état global doit donc remonter le fournisseur lui-même
 * (`regions-live.test.tsx` le fait depuis toujours ; `agent-chat.test.tsx` a dû
 * s'y mettre quand `FilChat` a commencé à lire les questions d'agents, #1025).
 * Le faire **ici** aurait paru plus commode et aurait doublé le fournisseur chez
 * tous ceux qui l'enveloppent déjà — c'est-à-dire monté deux `useControlTower`
 * sur le même projet, et fait taire les régions live qu'ils exercent (mesuré :
 * 6 tests de `regions-live` muets).
 */
export function rendreAvecEtat(
  ui: ReactNode,
  partiel: Partial<ControlTower> = {},
  projet: Projet = projetFactice(),
): RenderResult {
  poserEtatGlobal(partiel);
  return render(
    <FournisseurEtatGlobal projet={projet}>{ui}</FournisseurEtatGlobal>,
  );
}

// --- Fabriques du domaine --------------------------------------------------

export function agentFactice(partiel: Partial<EtatAgent> = {}): EtatAgent {
  return {
    nom: "dev",
    role: "Développeur",
    statut: "libre",
    tache_courante: "",
    taches_en_cours: [],
    taches_terminees: 0,
    taches_echouees: 0,
    cout_usd: null,
    derniere_activite: "2026-07-28T10:00:00Z",
    actif: true,
    instances: 1,
    ...partiel,
  };
}

export function tacheFactice(partiel: Partial<Tache> = {}): Tache {
  return {
    id: "T-1",
    run_id: "run-1",
    titre: "Écrire les tests",
    statut: "assignee",
    agent: "dev",
    role: "Développeur",
    cout_usd: null,
    usage: null,
    // Le cas courant est l'absence de ticket externe (#192) : les fabriques
    // partent de là, un test qui en veut un le passe en `partiel`.
    ticket: null,
    // Idem pour le projet (#222) : le cas courant est la tâche hors projet.
    projet_id: null,
    horodatage: "2026-07-28T10:00:00Z",
    ...partiel,
  };
}

/** Un nœud du graphe d'un run (#490) — n'a pas démarré, sans dépendance. */
export function noeudGrapheFactice(
  partiel: Partial<NoeudGraphe> = {},
): NoeudGraphe {
  return {
    id: "T-1",
    titre: "Écrire les tests",
    dependances: [],
    dependants: [],
    niveau: 0,
    rang: 0,
    // Le défaut du contrat : un nœud du plan que rien n'a encore touché.
    statut: "backlog",
    compartiment: "a_faire",
    agent: "dev",
    role: "Développeur",
    cout_usd: null,
    duree_ms: null,
    etapes: [],
    ...partiel,
  };
}

/**
 * Le graphe d'un run (#490), **dérivé de ses nœuds** : `niveaux` regroupe sur le
 * `niveau` que chaque nœud porte déjà, et les compteurs se comptent. Rien n'y
 * est retrié — le tri topologique appartient au backend, et une fabrique qui le
 * rejouerait finirait par le contredire.
 *
 * `plan_connu` suit la présence de nœuds et `plat` l'absence d'arêtes : ce sont
 * les deux cas courants. Un test qui veut l'un sans l'autre — un run sans plan
 * publié, un graphe plat malgré des nœuds — les pose explicitement.
 */
export function grapheFactice(partiel: Partial<GrapheRun> = {}): GrapheRun {
  const noeuds: NoeudGraphe[] = partiel.noeuds ?? [];
  const aretes: AreteGraphe[] = partiel.aretes ?? [];
  const parNiveau = new Map<number, string[]>();
  for (const noeud of noeuds) {
    const rangee = parNiveau.get(noeud.niveau);
    if (rangee) rangee.push(noeud.id);
    else parNiveau.set(noeud.niveau, [noeud.id]);
  }
  const niveaux = [...parNiveau.entries()]
    .sort(([a], [b]) => a - b)
    .map(([, ids]) => ids);
  return {
    run_id: "run-1",
    plan_connu: noeuds.length > 0,
    plat: aretes.length === 0,
    nb_noeuds: noeuds.length,
    nb_aretes: aretes.length,
    profondeur: niveaux.length,
    largeur: Math.max(0, ...niveaux.map((niveau) => niveau.length)),
    noeuds,
    aretes,
    niveaux,
    ...partiel,
  };
}

/** Une entrée de la frise d'activité d'un run (#355) — un message par défaut. */
export function entreeFriseFactice(
  partiel: Partial<EntreeFrise> = {},
): EntreeFrise {
  return {
    id: "j-0001",
    type: "message.inter_agents",
    couloir: "developpeur",
    agent: "developpeur",
    role: "Développeur",
    tache_id: "T-1",
    titre: "Schéma",
    statut: "",
    objet: "handoff de developpeur à qa : à toi",
    horodatage: "2026-08-28T10:00:00+00:00",
    ...partiel,
  };
}

/**
 * La frise d'un run (#355), **dérivée de ses entrées** : les couloirs se
 * déduisent du `couloir` que chaque entrée porte déjà, dans leur ordre
 * d'apparition, et le repli ferme la liste.
 *
 * Rien n'y est retrié — le tri (instant, puis rang du journal) appartient au
 * backend, et une fabrique qui le rejouerait finirait par le contredire. C'est
 * la même règle que `grapheFactice`, et elle a ici une conséquence utile : un
 * test qui veut vérifier que le front **n'invente pas d'ordre** pose ses entrées
 * dans l'ordre qu'il veut lire.
 *
 * `total` suit le nombre d'entrées et `tronquee` s'en déduit : un test qui veut
 * une frise bornée pose `total` explicitement.
 */
export function friseFactice(partiel: Partial<FriseRun> = {}): FriseRun {
  const entrees: EntreeFrise[] = partiel.entrees ?? [];
  const parCouloir = new Map<string, CouloirFrise>();
  for (const entree of entrees) {
    const couloir = parCouloir.get(entree.couloir);
    if (couloir) couloir.entrees.push(entree.id);
    else
      parCouloir.set(entree.couloir, {
        agent: entree.couloir,
        role: entree.couloir === "" ? "" : entree.role,
        repli: entree.couloir === "",
        entrees: [entree.id],
      });
  }
  const couloirs = [...parCouloir.values()].sort(
    (a, b) => Number(a.repli) - Number(b.repli),
  );
  const total = partiel.total ?? entrees.length;
  return {
    run_id: "run-1",
    entrees,
    couloirs,
    total,
    plafond: 500,
    tronquee: total > entrees.length,
    ...partiel,
  };
}

/**
 * L'usage d'une ligne de coût — tout à zéro, rien de rapporté. Un test qui
 * regarde un montant pose `cout_usd` ; les autres n'ont pas à s'en soucier.
 */
export function usageFactice(partiel: Partial<Usage> = {}): Usage {
  return {
    appels: 0,
    tokens_entree: 0,
    tokens_sortie: 0,
    tokens_total: 0,
    cout_usd: null,
    duree_ms: null,
    duree_api_ms: null,
    tours: 0,
    outils: [],
    ...partiel,
  };
}

/** Une ligne du grand livre d'un run (`PanneauCouts`). */
export function coutTacheFactice(partiel: Partial<CoutTache> = {}): CoutTache {
  return {
    tache_id: "T-1",
    nom: "Écrire les tests",
    agent: "dev",
    role: "Développeur",
    statut: "terminee",
    usage: usageFactice(),
    ticket: null,
    projet_id: null,
    ...partiel,
  };
}

/** Le grand livre d'une exécution (`GET /api/executions/{run_id}/cout`). */
export function coutExecutionFactice(
  partiel: Partial<CoutExecution> = {},
): CoutExecution {
  return {
    run_id: "run-1",
    planification: usageFactice(),
    brief: usageFactice(),
    total: usageFactice(),
    taches: [],
    ...partiel,
  };
}

/** Une ligne « par tâche » de la vue analytics (table de la page Coûts). */
export function coutTacheAgregeeFactice(
  partiel: Partial<CoutTacheAgregee> = {},
): CoutTacheAgregee {
  return {
    tache_id: "T-1",
    nom: "Écrire les tests",
    agent: "dev",
    role: "Développeur",
    statut: "terminee",
    executions: 1,
    usage: usageFactice(),
    ticket: null,
    projet_id: null,
    ...partiel,
  };
}

/** Une fiche du catalogue, telle que la liste des agents (#190) la rend. */
export function ficheCatalogueFactice(
  partiel: Partial<AgentCatalogue> = {},
): AgentCatalogue {
  return {
    nom: "dev",
    role: "Développeur",
    competences: [],
    modele: null,
    fournisseur: null,
    effort: null,
    source: AGENT_SOURCE_DEFAUT,
    // Par défaut la fiche d'un agent du code **non surchargé** (#259) : les
    // trois réglages viennent du code, donc les trois sont hérités.
    herite: ["fournisseur", "modele", "effort"],
    reglages_du_code: { fournisseur: null, modele: null, effort: null },
    cree_le: null,
    modifie_le: null,
    mcp_serveurs: [],
    mcp_herites: [],
    mcp_erreur: null,
    mcp_pool: [],
    mcp_pool_erreur: null,
    mcp_activations: [],
    permissions: null,
    permissions_erreur: null,
    permissions_outils: [],
    ...partiel,
  };
}

export function evenementFactice(partiel: Partial<Evenement> = {}): Evenement {
  return {
    type: "tache.statut",
    run_id: "run-1",
    tache_id: "T-1",
    titre: "Écrire les tests",
    agent: "dev",
    role: "Développeur",
    statut: "en_cours",
    detail: "",
    description: "",
    cout_usd: null,
    usage: null,
    instances: null,
    ticket: null,
    projet_id: null,
    horodatage: "2026-07-28T10:00:00Z",
    ...partiel,
  };
}

/**
 * Une **question libre** posée par un agent (#1023, §6.17), en attente.
 *
 * Les défauts décrivent le cas le plus courant du canal : une question à choix,
 * avec son hypothèse et la phrase d'attente que l'API compose — c'est-à-dire
 * tout ce que la carte du fil a besoin de rendre. `echeance` est **vide** par
 * défaut, comme sur une question publiée avant #1025 : c'est ce que rend un
 * backend antérieur au lot, donc le cas qu'un écran doit savoir traiter (il dit
 * alors « en attente » sans dire jusqu'à quand). Un test qui joue la borne la
 * pose.
 */
export function questionFactice(partiel: Partial<Question> = {}): Question {
  return {
    question_id: "t2:9f1c0a4bd3",
    tache_id: "t2",
    titre: "Rédiger le schéma de données",
    question: "Postgres ou SQLite pour la démo ?",
    hypothese: "je pars sur SQLite, plus simple à embarquer",
    choix: ["Postgres", "SQLite"],
    agent: "bdd",
    role: "Base de données",
    attente:
      "sans réponse d'ici 240 s, l'agent reprendra sur son hypothèse : je pars sur SQLite, plus simple à embarquer",
    echeance: "",
    statut: QUESTION_EN_ATTENTE,
    reponse: "",
    projet_id: null,
    run_id: "run-1",
    horodatage: "2026-09-20T09:12:31+00:00",
    ...partiel,
  };
}

/** Une décision qu'un agent a tranchée **seul** (#1026) — famille `tranchee`. */
export function decisionFactice(partiel: Partial<Decision> = {}): Decision {
  return {
    id: "j-0031",
    origine: ORIGINE_TRANCHEE,
    hypothese: false,
    tache_id: "api-crud",
    tache: "API CRUD",
    agent: "developpeur",
    role: "Développeur",
    decision: "Pagination en curseur plutôt qu'en offset",
    raison: "la liste est triée par date et l'offset dérive à chaque insertion",
    horodatage: "2026-09-20T17:04:11+00:00",
    ...partiel,
  };
}

/**
 * Les décisions d'un run (#1026), **dérivées de ses entrées** : `total` et
 * `hypotheses` se comptent sur ce qu'on lui passe, `tronquee` s'en déduit.
 *
 * Rien n'y est retrié — le tri (du plus récent au plus ancien) appartient au
 * backend, et une fabrique qui le rejouerait finirait par le contredire. C'est
 * la règle de `friseFactice` et de `grapheFactice`, et elle a ici la même
 * conséquence utile : un test qui veut vérifier que le front **n'invente pas
 * d'ordre** pose ses entrées dans l'ordre qu'il veut lire.
 */
export function decisionsRunFactice(
  partiel: Partial<DecisionsRun> = {},
): DecisionsRun {
  const entrees: Decision[] = partiel.entrees ?? [];
  const total = partiel.total ?? entrees.length;
  return {
    run_id: "run-1",
    entrees,
    total,
    hypotheses: entrees.filter((entree) => entree.hypothese).length,
    plafond: 200,
    tronquee: total > entrees.length,
    ...partiel,
  };
}

/**
 * La réponse de `GET /api/executions/{run_id}/bilan` (#1285) : **absent** par
 * défaut, sans raison — ce que rend un run soldé avant que Maestro ne rende des
 * bilans. C'est le défaut des écrans qui ne regardent pas le bilan : un run soldé
 * y porte la ligne « aucun bilan », ce que l'API réelle servirait.
 */
export function reponseBilanFactice(
  partiel: Partial<ReponseBilan> = {},
): ReponseBilan {
  return {
    run_id: "run-1",
    bilan: null,
    etat: ETAT_BILAN_ABSENT,
    raison: "",
    ...partiel,
  };
}

/**
 * Un bilan rendu (#1284) — sans constat par défaut ; un test pose ceux qu'il
 * regarde, et les pièces qu'ils citent.
 */
export function bilanFactice(partiel: Partial<BilanRun> = {}): BilanRun {
  return {
    run_id: "run-1",
    statut: "echec",
    fin: "2026-09-27T16:41:02+00:00",
    constats: [],
    ecartes: [],
    pieces: [],
    pieces_offertes: 0,
    entrees_lues: 0,
    pieces_laissees: 0,
    ...partiel,
  };
}

export function validationFactice(partiel: Partial<Validation> = {}): Validation {
  return {
    tache_id: "T-1",
    titre: "Publier la version 1.2",
    description: "Pousser l'image en production",
    agent: "devops",
    role: "Ops",
    raison: "Action irréversible",
    statut: "en_attente",
    decision: "",
    diff: null,
    projet_id: null,
    run_id: "",
    // Sans acte par défaut (#581) : c'est la demande d'avant le chantier #573 —
    // une tâche classée sensible sur son texte —, donc celle dont l'écran doit
    // continuer à rendre le titre. Un test qui veut l'acte le passe.
    outil: "",
    arguments: null,
    horodatage: "2026-07-28T10:00:00Z",
    ...partiel,
  };
}

/** Un projet déclaré (#225) — versionné par défaut, c'est le cas courant. */
export function projetFactice(partiel: Partial<Projet> = {}): Projet {
  return {
    id: "prj-7f3a1c2b",
    nom: "Dépensio",
    racine: "D:/projets/depensio",
    origine: "existant",
    vcs: { type: "git", branche_base: "main", distant: null },
    perimetre: {
      inclus: ["."],
      exclus: [".git", "node_modules", ".env", "**/secrets/**"],
    },
    cree_le: "2026-08-05T09:00:00+00:00",
    modifie_le: "2026-08-05T09:00:00+00:00",
    ...partiel,
  };
}

/** Un dossier rendu par l'explorateur (#225). */
export function dossierFactice(
  partiel: Partial<DossierExplorateur> = {},
): DossierExplorateur {
  return {
    nom: "depensio",
    chemin: "D:/projets/depensio",
    depot_git: false,
    projet_id: null,
    // `null` par défaut : le cas courant est un sous-dossier énuméré, qui n'a
    // pas d'origine — seule la page d'entrée en porte une (#278).
    origine: null,
    ...partiel,
  };
}

/** Une page de l'explorateur (#225) — le point d'entrée par défaut. */
export function pageExplorateurFactice(
  partiel: Partial<PageExplorateur> = {},
): PageExplorateur {
  return {
    chemin: null,
    parent: null,
    racines: ["D:/projets"],
    dossiers: [dossierFactice({ nom: "projets", chemin: "D:/projets" })],
    tronque: false,
    ...partiel,
  };
}

/**
 * La réserve du bouton flottant (#123), **lue dans `Shell.tsx`** et rendue en
 * rem : le `after:h-*` de `main`, dernier élément du flux depuis #888. Les
 * colonnes de propriétés collantes (`/chat`, `/couts`) doivent la retrancher de
 * leur plafond — c'est elle qui bornait mal la rangée de `/chat`, qui s'étirait
 * de 80 px dans la bande et y emportait le composeur —, et un plafond recopié
 * en dur cesserait de la suivre le jour où elle change : d'où une lecture
 * plutôt qu'un chiffre. Le pas de Tailwind est 0,25 rem (`h-24` = 6 rem).
 */
export function reserveDuFlottantRem(): number {
  const source = readFileSync(
    path.join(
      path.dirname(fileURLToPath(import.meta.url)),
      "../components/Shell.tsx",
    ),
    "utf8",
  );
  const reserve = source.match(/(?:^|[\s"])after:h-(\d+)(?=[\s"])/);
  if (reserve === null) {
    throw new Error(
      "Shell.tsx : aucun `after:h-*` sur `main` — la réserve du flottant (#888) a bougé",
    );
  }
  return Number(reserve[1]) / 4;
}
