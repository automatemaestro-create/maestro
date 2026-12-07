"use client";

/**
 * La **vue pipeline** d'un run (#491, lot 3 de #488, docs/05 §6.12) : le flux
 * plutôt que l'inventaire — l'action en cours, ce qu'elle enchaîne, ce qui part
 * en parallèle, et sa checklist qui se coche sous les yeux.
 *
 * C'est la vue qui a motivé le chantier : on suit un run comme un pipeline
 * GitHub Actions ou un flux n8n. Le Kanban (#475) dit « combien dans quel
 * état », la barre de progression « où en est-on », celle-ci **« quoi après
 * quoi »** — et l'arbitrage entre les deux écrans est écrit dans `lib/vuesRun`,
 * pas ici.
 *
 * Quatre décisions la tiennent :
 *
 * - **Rien n'est recalculé.** `niveaux`, `niveau`/`rang`, `compartiment`,
 *   `plat`/`profondeur`/`largeur` sont **servis** par #490 ; un niveau est une
 *   colonne, un nœud une boîte, et le tri topologique n'est pas réécrit ici.
 *   Ce que ce fichier ajoute — l'attente humaine, la disponibilité, la branche
 *   courante — vit dans `lib/graphe`, hors du JSX.
 * - **Les branches parallèles sont les colonnes.** Deux tâches sans dépendance
 *   entre elles tombent au même niveau (le niveau est le *plus long chemin* qui
 *   mène au nœud, pas un rang de tri) : elles s'empilent donc dans la même
 *   colonne et se lisent comme simultanées. Une file les aurait mises l'une
 *   derrière l'autre, ce que le deuxième critère interdit.
 * - **Les arêtes sont dessinées, pas listées.** Un `<svg>` en fond, une courbe
 *   par dépendance, mesurée sur les boîtes réelles : c'est le seul moyen qu'un
 *   lien soit *orienté* et qu'on voie lequel s'allume. Aucune dépendance de
 *   rendu de graphe n'a été ajoutée — `apps/web` tient en trois paquets
 *   (`next`, `react`, `react-dom`) et le précédent local du SVG à la main est
 *   `components/GraphiqueEvolutionCout`.
 * - **Ce qui attend un humain est teinté et immobile ; ce qui travaille bat.**
 *   C'est la règle du badge d'un run (`components/runs/EtatRun`), reprise telle
 *   quelle : la pastille ne pulse que pour ce qui avance. Le troisième critère
 *   du ticket est là, et c'est le défaut d'origine du chantier — le 2026-08-14,
 *   une attente de décision est restée 53 minutes indiscernable d'un travail en
 *   cours (#355).
 * - **Le nœud en cours vit, et lui seul** (#837, lot 3 de #834). Entre `en_cours`
 *   et son issue, une boîte ne changeait pas d'un pixel pendant toute la durée
 *   de sa tâche — douze minutes mesurées sur un run réel — alors que son agent
 *   consignait un geste toutes les quelques secondes. Le nœud porte donc le
 *   **signe de vie** que #836 sert (`activite` : dernier geste et son
 *   ancienneté, `components/SigneDeVie`), à une condition de plus, posée ici et
 *   non côté serveur : que la boîte soit dessinée **en cours** — l'attente
 *   humaine l'emporte sur le signe comme elle l'emporte sur l'état
 *   (`lib/graphe.etatDuNoeud`), une tâche arrêtée sur quelqu'un ne « bougeant »
 *   pas quel qu'ait été son dernier geste. Rien d'autre n'a bougé sur la boîte,
 *   et un run soldé rend le dessin d'avant ce lot.
 * - **Une flèche se lit, et ne passe jamais sous une carte** (#1297). Le retour
 *   d'expérience du 2026-09-24 demandait si une flèche disait « un lien
 *   logique ? une dépendance ? un parallélisme ? », et en montrait une qui
 *   « semblait venir d'ailleurs » : une dépendance **redondante**, tracée sous la
 *   carte du milieu. Une légende dit désormais, au-dessus du dessin, ce qu'est
 *   une flèche et une colonne ; le tracé contourne les cartes
 *   (`lib/graphe.tracerArete`) ; et une flèche survolée ou focalisée se nomme
 *   sous le cadre. Variante retenue sur pièces par le regard neuf, consignée sur
 *   le ticket.
 * - **Seules les dépendances directes sont dessinées, et un éventail se lit d'un
 *   seul geste** (#1393). ⚠ Renversement de #1297, qui disait « une redondante
 *   se dit, elle ne se retire pas » et la pâlissait : sur le plan de p5 (neuf
 *   tâches, dix-huit à vingt-deux enchaînements), les pâlies restaient un
 *   écheveau — « pas besoin d'afficher toutes les relations de dépendance, il
 *   faut surtout que ce soit lisible ». Une dépendance redondante (servie par
 *   le graphe) n'est plus tracée ; elle reste **dite**, dans « en toutes
 *   lettres », avec la chaîne qui l'implique, et la légende dit combien le
 *   dessin en tait. Et les éventails **exacts** entre deux colonnes voisines
 *   partagent un **tronc** (`lib/graphe.troncsDesEventails`) : la charte qui sert
 *   cinq pages est un peigne, plus cinq courbes. Variante retenue sur pièces
 *   par le regard neuf, d'après GitHub Actions, consignée sur le ticket.
 *
 * ⚠ Un graphe **ne se lit pas s'il déborde** (note technique du ticket). Deux
 * réponses, et aucune ne consiste à tout montrer plus petit : le dessin vit dans
 * un cadre **borné qui défile chez lui** — jamais la page, dont le corps ne
 * défile pas horizontalement —, et une bascule cadre sur la **branche courante**,
 * c'est-à-dire ce qui tourne, ce qui y mène et ce qui en découle.
 */

import {
  useLayoutEffect,
  useRef,
  useState,
  type MouseEvent,
  type ReactNode,
} from "react";

import {
  GesteValidation,
  type ArbitrageSurPlace,
} from "@/components/CarteValidation";
import { AvancementEtapes } from "@/components/EtapesTache";
import {
  IconeAgent,
  IconeArbitrage,
  IconeChrono,
  IconeFichier,
  IconeGraphe,
  IconePuce,
  IconeStatutAssignee,
  IconeStatutBloquee,
  IconeStatutEchec,
  IconeStatutEnCours,
  IconeStatutInterrompue,
  IconeStatutTerminee,
} from "@/components/Icones";
import { PanneauDetailTache } from "@/components/PanneauDetailTache";
import {
  BadgeEtat,
  Carte,
  EnTeteSection,
  EtatVide,
  type Icone,
  type TonBadge,
  type TonCarte,
} from "@/components/Primitives";
import type { Reassigner } from "@/components/SelecteurReassignation";
import { ChronoEnVol, LigneSigneDeVie } from "@/components/SigneDeVie";
import {
  aReporterDansLeProjet,
  detailDe,
  normaliserEtapes,
} from "@/lib/detailTache";
import { formatCout, formatDuree, libelleStatut } from "@/lib/format";
import {
  amorcesDeBranche,
  brancheCourante,
  comptesEtapes,
  etapeCourante,
  etatsDesNoeuds,
  niveauxRetenus,
  NOEUD_A_FAIRE,
  NOEUD_ATTENTE_HUMAIN,
  NOEUD_AUTRE,
  NOEUD_BLOQUE,
  NOEUD_ECHEC,
  NOEUD_EN_COURS,
  NOEUD_INTERROMPU,
  NOEUD_PRET,
  NOEUD_TERMINE,
  tracerArete,
  tracerDansTronc,
  tracerTroncs,
  troncsDesEventails,
  type EtatNoeud,
  type TraceArete,
  type TraceTronc,
  type Tronc,
} from "@/lib/graphe";
import {
  ARETE_ATTENDUE,
  ARETE_FRANCHIE,
  ARETE_ROMPUE,
  type AreteGraphe,
  type EtatAgent,
  type GrapheRun,
  type NoeudGraphe,
  type Tache,
  VERIFICATION_TEXT_TO_REPORT,
} from "@/lib/types";
import { useGrapheRun } from "@/lib/useGrapheRun";

/* ------------------------------------------------------------------ *
 * Les tables d'apparence — un état, une lecture
 * ------------------------------------------------------------------ */

type ApparenceNoeud = {
  libelle: string;
  ton: TonBadge;
  /**
   * La surface de la boîte, et il n'y en a que **trois** : `attention` pour ce
   * qui réclame un geste — la seule teinte du dessin, comme `fondDe` n'en
   * accorde qu'une au régime suspendu d'un run —, `creuse` pour ce qui n'a pas
   * commencé (en retrait, pas absent), `pleine` pour tout ce qui a vécu. Un
   * quatrième ton se discuterait dans `Primitives`, pas ici.
   */
  surface: TonCarte;
  icone: Icone;
  /** La pastille bat — et seulement pour ce qui travaille vraiment. */
  pulse: boolean;
};

const APPARENCE: Record<EtatNoeud, ApparenceNoeud> = {
  [NOEUD_ATTENTE_HUMAIN]: {
    libelle: "Attente humaine",
    ton: "attention",
    surface: "attention",
    icone: IconeArbitrage,
    pulse: false,
  },
  [NOEUD_EN_COURS]: {
    libelle: "En cours",
    ton: "info",
    surface: "pleine",
    icone: IconeStatutEnCours,
    pulse: true,
  },
  [NOEUD_PRET]: {
    // « Prête à partir » et non « À faire » : c'est le deuxième critère du
    // ticket. Sur un plan déclaré d'avance, la suite ne peut pas *apparaître* —
    // la boîte était là depuis le début —, elle **sort du retrait** : surface
    // pleine au lieu de creuse, et un badge qui la nomme.
    libelle: "Prête à partir",
    ton: "info",
    surface: "pleine",
    icone: IconeStatutAssignee,
    pulse: false,
  },
  [NOEUD_A_FAIRE]: {
    libelle: "À faire",
    ton: "neutre",
    surface: "creuse",
    icone: IconePuce,
    pulse: false,
  },
  [NOEUD_INTERROMPU]: {
    // Neutre et pleine (#1390) : elle a vécu, mais elle n'a ni abouti ni échoué —
    // le rouge dirait le contraire, et c'est le constat de p5 qu'on corrige.
    libelle: "Interrompue",
    ton: "neutre",
    surface: "pleine",
    icone: IconeStatutInterrompue,
    pulse: false,
  },
  [NOEUD_BLOQUE]: {
    libelle: "Bloquée",
    // Le violet d'avant #912, conservé au pixel : un état qui emprunte le ton
    // de la provenance, comme dans `Kanban` et `FriseRun`.
    ton: "provenance",
    surface: "pleine",
    icone: IconeStatutBloquee,
    pulse: false,
  },
  [NOEUD_TERMINE]: {
    libelle: "Terminée",
    ton: "positif",
    surface: "pleine",
    icone: IconeStatutTerminee,
    pulse: false,
  },
  [NOEUD_ECHEC]: {
    libelle: "Échec",
    ton: "alerte",
    surface: "pleine",
    icone: IconeStatutEchec,
    pulse: false,
  },
  [NOEUD_AUTRE]: {
    libelle: "Autre",
    ton: "neutre",
    surface: "creuse",
    icone: IconePuce,
    pulse: false,
  },
};

/** L'ordre de la légende : du vivant à l'acquis, comme la barre de progression. */
const ORDRE_LEGENDE: EtatNoeud[] = [
  NOEUD_ATTENTE_HUMAIN,
  NOEUD_EN_COURS,
  NOEUD_PRET,
  NOEUD_INTERROMPU,
  NOEUD_BLOQUE,
  NOEUD_TERMINE,
  NOEUD_ECHEC,
  NOEUD_A_FAIRE,
  NOEUD_AUTRE,
];

type ApparenceArete = {
  /** Le trait — `stroke-*`, et son variant sombre. */
  trait: string;
  /** La pointe, qui suit le trait (`fill-*`). */
  pointe: string;
  /** Pointillés tant que rien n'est passé ; plein une fois la main passée. */
  tirets?: string;
  /** Ce qu'un lecteur d'écran en dit, dans la liste textuelle des arêtes. */
  phrase: string;
  /** Ce que la légende des flèches en dit — l'état, et ce qu'il veut dire pour l'aval. */
  legende?: string;
};

const APPARENCE_ARETE: Record<string, ApparenceArete> = {
  [ARETE_FRANCHIE]: {
    trait: "stroke-emerald-500",
    pointe: "fill-emerald-500",
    phrase: "franchie",
    legende: "franchie : le livrable est rendu",
  },
  [ARETE_ATTENDUE]: {
    trait: "stroke-neutral-300 dark:stroke-neutral-700",
    pointe: "fill-neutral-300 dark:fill-neutral-700",
    tirets: "5 5",
    phrase: "en attente",
    legende: "en attente : pas encore rendu",
  },
  [ARETE_ROMPUE]: {
    trait: "stroke-rose-400 dark:stroke-rose-500",
    pointe: "fill-rose-400 dark:fill-rose-500",
    tirets: "2 4",
    phrase: "rompue",
    legende: "rompue : l'amont a échoué, l'aval ne partira pas",
  },
};

const APPARENCE_ARETE_INCONNUE: ApparenceArete = {
  trait: "stroke-neutral-300 dark:stroke-neutral-700",
  pointe: "fill-neutral-300 dark:fill-neutral-700",
  tirets: "5 5",
  phrase: "état inconnu",
};

function apparenceArete(etat: string): ApparenceArete {
  return APPARENCE_ARETE[etat] ?? APPARENCE_ARETE_INCONNUE;
}

/** L'ordre de la légende des flèches : ce qui est passé, ce qui attend, ce qui a cassé. */
const ORDRE_LEGENDE_FLECHES = [ARETE_FRANCHIE, ARETE_ATTENDUE, ARETE_ROMPUE];

const cleArete = (arete: AreteGraphe) => `${arete.de}→${arete.vers}`;

/**
 * Pourquoi une dépendance redondante n'est pas dessinée, en titres (#1393) :
 * « non dessinée, déjà impliquée par la chaîne via A → B ». C'est la seule place
 * où elle se lit — la liste « en toutes lettres » —, et elle y dit d'un même
 * mouvement qu'elle existe et pourquoi le dessin la tait.
 */
function viaEnToutesLettres(arete: AreteGraphe, titre: (id: string) => string): string {
  const via = arete.via ?? [];
  return via.length > 0
    ? ` · non dessinée, déjà impliquée par la chaîne via ${via.map(titre).join(" → ")}`
    : "";
}

/**
 * Ce qu'une flèche veut dire, en une phrase (#1297) : « *B* attend le livrable de
 * *A* — franchie ». C'est ce que la ligne sous le dessin affiche quand on survole
 * ou focalise la flèche, et le nom accessible de sa cible clavier.
 */
function phraseDuLien(arete: AreteGraphe, titre: (id: string) => string): string {
  return `${titre(arete.vers)} attend le livrable de ${titre(arete.de)} — ${
    apparenceArete(arete.etat).phrase
  }`;
}

/**
 * L'état d'un trait **partagé** par plusieurs dépendances (#1393) — le tronc d'un
 * éventail et ses arrivées : rompu dès qu'une l'est (l'aval ne partira pas),
 * franchi seulement quand toutes le sont (l'aval peut partir), en attente sinon.
 * Une amorce de départ, elle, ne porte que les dépendances d'une même source,
 * qui partagent son état : il se lit dans l'amont (`graphe.py`).
 */
function etatCommun(aretes: readonly AreteGraphe[]): string {
  if (aretes.some((arete) => arete.etat === ARETE_ROMPUE)) return ARETE_ROMPUE;
  if (aretes.length > 0 && aretes.every((arete) => arete.etat === ARETE_FRANCHIE)) {
    return ARETE_FRANCHIE;
  }
  return ARETE_ATTENDUE;
}

/**
 * Le préfixe des identifiants de marqueur SVG. Constant et non `useId()` : la
 * valeur de `useId` porte des délimiteurs (`:R1:`, `«r0»`) qui ne franchissent
 * pas proprement un `url(#…)` selon les moteurs, et il n'y a qu'un pipeline par
 * écran — la vue d'un run en monte un, jamais deux.
 */
const MARQUEUR = "pipeline-arete";

/* ------------------------------------------------------------------ *
 * Le cadrage : tout, ou la branche courante
 * ------------------------------------------------------------------ */

const CADRAGE_TOUT = "tout";
const CADRAGE_BRANCHE = "branche";
type Cadrage = typeof CADRAGE_TOUT | typeof CADRAGE_BRANCHE;

/* ------------------------------------------------------------------ *
 * La vue
 * ------------------------------------------------------------------ */

type Boite = { x: number; y: number; largeur: number; hauteur: number };

export function VuePipeline({
  runId,
  taches,
  agents,
  reassigner,
  enAttenteHumaine,
  arbitrer,
  revision,
  messageVide,
}: {
  runId: string;
  /**
   * Les tâches du run (`lib/useTachesRun`), pour **ouvrir un nœud**. Un
   * `NoeudGraphe` porte de quoi le dessiner mais pas de quoi le détailler : ni
   * description, ni liens, ni `usage`, ni ticket. Croiser par identifiant permet
   * de rouvrir le panneau qui existe déjà (#251) au lieu d'en écrire un second —
   * et un nœud dont la tâche n'a jamais démarré reste inerte, exactement comme
   * une carte de Kanban sans détail.
   */
  taches: Tache[];
  agents: EtatAgent[];
  reassigner: Reassigner;
  /** Les tâches dont une validation dort (`lib/execution`) — le troisième critère. */
  enAttenteHumaine: ReadonlySet<string>;
  /**
   * De quoi **trancher sans quitter le graphe** (#1228) : les demandes qui
   * dorment, par tâche, et le décideur. Absent → le nœud est celui d'avant ce
   * ticket, qui se contentait de dire qu'il attendait.
   */
  arbitrer?: ArbitrageSurPlace;
  /** Le pouls du shell : une lecture du graphe par battement. */
  revision: number;
  /** Ce que dit le graphe **vide**, nommé par l'appelant comme pour le Kanban. */
  messageVide: string;
}) {
  const { graphe, chargement, erreur } = useGrapheRun(runId, revision);
  const [cadrage, setCadrage] = useState<Cadrage>(CADRAGE_TOUT);

  if (erreur !== null && graphe === null) {
    return (
      <SectionPipeline>
        <EtatVide
          icone={IconeGraphe}
          message={`Le graphe de ce run n'a pas pu être lu : ${erreur}`}
        />
      </SectionPipeline>
    );
  }

  if (graphe === null) {
    return (
      <SectionPipeline>
        <p className="text-corps text-neutral-500">
          {chargement ? "Chargement du graphe…" : messageVide}
        </p>
      </SectionPipeline>
    );
  }

  if (graphe.nb_noeuds === 0) {
    return (
      <SectionPipeline>
        <EtatVide icone={IconeGraphe} message={messageVide} />
      </SectionPipeline>
    );
  }

  return (
    <GraphePipeline
      graphe={graphe}
      taches={taches}
      agents={agents}
      reassigner={reassigner}
      enAttenteHumaine={enAttenteHumaine}
      arbitrer={arbitrer}
      cadrage={cadrage}
      cadrer={setCadrage}
    />
  );
}

function SectionPipeline({
  children,
  aside,
}: {
  children: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <section data-guide="pipeline" aria-label="Pipeline du run">
      <EnTeteSection
        titre="Pipeline"
        icone={IconeGraphe}
        className="mb-2"
        aside={aside}
      />
      {children}
    </section>
  );
}

function GraphePipeline({
  graphe,
  taches,
  agents,
  reassigner,
  enAttenteHumaine,
  arbitrer,
  cadrage,
  cadrer,
}: {
  graphe: GrapheRun;
  taches: Tache[];
  agents: EtatAgent[];
  reassigner: Reassigner;
  enAttenteHumaine: ReadonlySet<string>;
  arbitrer?: ArbitrageSurPlace;
  cadrage: Cadrage;
  cadrer: (cadrage: Cadrage) => void;
}) {
  const etats = etatsDesNoeuds(graphe, enAttenteHumaine);
  const amorces = amorcesDeBranche(graphe, etats);
  // Pas d'amorce, pas de cadrage : un run entièrement soldé n'a pas de « branche
  // courante », et en désigner une au hasard vaudrait moins que de tout montrer.
  const cadrable = amorces.length > 0;
  const retenus =
    cadrable && cadrage === CADRAGE_BRANCHE
      ? brancheCourante(graphe, amorces)
      : null;
  const niveaux = niveauxRetenus(graphe, retenus);
  const visibles = new Set(niveaux.flat());
  // Toutes les dépendances du cadrage, pour « en toutes lettres » ; seules les
  // directes au dessin (#1393) — une redondante n'y apprendrait rien de plus.
  const toutes = graphe.aretes.filter(
    (arete) => visibles.has(arete.de) && visibles.has(arete.vers),
  );
  const aretes = toutes.filter((arete) => !arete.redondante);
  const implicites = toutes.length - aretes.length;
  const parId = new Map(graphe.noeuds.map((noeud) => [noeud.id, noeud]));
  const tacheParId = new Map(taches.map((tache) => [tache.id, tache]));

  // Le panneau est tenu ici et non dans le nœud, même raison que le Kanban : il
  // est modal (une tâche à la fois) et un nœud est une carte au fond d'une
  // colonne qui défile.
  const [ouverte, setOuverte] = useState<Tache | null>(null);
  const declencheur = useRef<HTMLElement | null>(null);
  const [survole, setSurvole] = useState<string | null>(null);

  const ouvrir = (tache: Tache, depuis: HTMLElement | null) => {
    declencheur.current = depuis;
    setOuverte(tache);
  };
  const fermer = () => {
    setOuverte(null);
    declencheur.current?.focus();
  };
  // La tâche affichée suit le flux : le panneau reste ouvert sur le même nœud
  // pendant que le run avance, avec des étapes qui se cochent sous les yeux.
  const affichee =
    ouverte === null
      ? null
      : (taches.find((tache) => tache.id === ouverte.id) ?? ouverte);

  const { toile, refPour, boites } = useMesureDesBoites();

  // La flèche qu'on survole ou qu'on focalise (#1297) : elle passe devant, les
  // autres s'estompent, et la ligne sous le dessin la nomme.
  const [lienActif, setLienActif] = useState<string | null>(null);
  const titre = (id: string) => parId.get(id)?.titre || id;

  // Les éventails exacts partagent un tronc (#1393) ; les autres flèches se
  // tracent une à une, deux flèches d'un même couloir l'une à côté de l'autre.
  const troncs = troncsDesEventails(aretes, niveaux);
  const troncDe = new Map(
    troncs.flatMap((tronc) => tronc.aretes.map((arete) => [cleArete(arete), tronc] as const)),
  );
  const voies = new Map<string, number>();
  const tracesLibres = new Map(
    aretes
      .filter((arete) => !troncDe.has(cleArete(arete)))
      .map((arete) => [
        cleArete(arete),
        tracerArete(arete.de, arete.vers, niveaux, boites, voies),
      ]),
  );
  const tracesTroncs = tracerTroncs(
    troncs,
    niveaux,
    boites,
    [...tracesLibres.values()].filter((trace): trace is TraceArete => trace !== null),
  );
  // Une flèche d'un tronc a, elle aussi, son tracé à elle : celui qui s'allume
  // quand on la regarde, et la cible qu'on survole ou qu'on focalise.
  const traces = new Map(
    aretes.map((arete) => {
      const cle = cleArete(arete);
      const tronc = troncDe.get(cle);
      if (tronc === undefined) return [cle, tracesLibres.get(cle) ?? null] as const;
      const trace = tracesTroncs.get(tronc.cle);
      return [cle, trace ? tracerDansTronc(arete.de, arete.vers, trace.x, boites) : null] as const;
    }),
  );
  const areteActive =
    aretes.find((arete) => cleArete(arete) === lienActif && traces.get(cleArete(arete))) ??
    null;
  const lienRegarde = areteActive === null ? null : cleArete(areteActive);

  // Un couloir qui longe **la plus haute** colonne passe sous le bas de la
  // toile : on lui réserve la place, plutôt que de le laisser frôler le cadre.
  const fondDesCartes = Math.max(0, ...[...boites.values()].map((b) => b.y + b.hauteur));
  const couloirSousLeDessin = [...traces.values()].some(
    (trace) => trace !== null && trace.bas > fondDesCartes,
  );

  // La légende suit le **cadrage**, pas le graphe entier : cadrer sur la branche
  // courante retire des nœuds, et laisser leur état dans la légende ferait
  // chercher des boîtes qu'on vient soi-même de masquer.
  const presents = ORDRE_LEGENDE.filter((etat) =>
    [...visibles].some((id) => etats.get(id) === etat),
  );

  return (
    <SectionPipeline
      aside={
        <BasculeCadrage
          cadrage={cadrage}
          cadrer={cadrer}
          actif={cadrable}
          nbBranche={retenus?.size ?? 0}
        />
      }
    >
      <ChiffresDuGraphe graphe={graphe} />
      <NoteDeLecture graphe={graphe} />
      {aretes.length > 0 && (
        <LegendeFleches tronc={troncs.length > 0} implicites={implicites} />
      )}

      {/* Le cadre borne le dessin et **défile chez lui** : c'est ce qui empêche
          le corps de la page de défiler horizontalement (#306/#308 — le banc de
          mise en page est le seul à voir cette classe de défaut). */}
      <div className="mt-3 max-h-[34rem] overflow-auto rounded-lg border border-neutral-200 bg-neutral-50 p-4 dark:border-neutral-800 dark:bg-neutral-950">
        <div
          ref={toile}
          className={`relative flex w-max items-start gap-16${couloirSousLeDessin ? " pb-5" : ""}`}
        >
          <svg className="pointer-events-none absolute inset-0 size-full overflow-visible">
            {/* Le tracé n'a rien à annoncer : il est `aria-hidden`, et « en
                toutes lettres » reste l'alternative textuelle (exemption #537). */}
            <g aria-hidden="true">
              <defs>
                {Object.entries(APPARENCE_ARETE).map(([etat, apparence]) => (
                  <marker
                    key={etat}
                    id={`${MARQUEUR}-${etat}`}
                    viewBox="0 0 10 10"
                    refX="9"
                    refY="5"
                    markerWidth="5"
                    markerHeight="5"
                    orient="auto-start-reverse"
                  >
                    <path d="M0 0 L10 5 L0 10 Z" className={apparence.pointe} />
                  </marker>
                ))}
              </defs>
              {troncs.map((tronc) => (
                <TroncDessine
                  key={tronc.cle}
                  tronc={tronc}
                  trace={tracesTroncs.get(tronc.cle) ?? null}
                  regard={survole !== null || lienRegarde !== null}
                />
              ))}
              {/* Les flèches libres passent **par-dessus** les troncs : là où
                  l'une en franchit un sans y entrer, le tronc s'interrompt sous
                  elle (`tracerTroncs`). */}
              {aretes
                .filter((arete) => !troncDe.has(cleArete(arete)))
                .map((arete) => (
                  <Arete
                    key={cleArete(arete)}
                    arete={arete}
                    trace={traces.get(cleArete(arete)) ?? null}
                    survole={survole}
                    lienActif={lienRegarde}
                  />
                ))}
              {/* D'un tronc, seules s'allument les flèches qu'on regarde — la
                  sienne, ou celles de la tâche survolée —, chacune par son propre
                  tracé : jamais le tronc entier (réserve du regard neuf). */}
              {aretes
                .filter((arete) => troncDe.has(cleArete(arete)))
                .map((arete) => (
                  <Arete
                    key={cleArete(arete)}
                    arete={arete}
                    trace={traces.get(cleArete(arete)) ?? null}
                    survole={survole}
                    lienActif={lienRegarde}
                    seulementRegardee
                  />
                ))}
            </g>
            {/* La **cible** de chaque flèche (#1297) : le même tracé, transparent
                et large, qu'on survole à la souris et qu'on atteint au clavier.
                Le précédent est la zone de visée de `GraphiqueEvolutionCout` —
                `role="img"`, parce qu'un élément SVG sans rôle n'a pas le droit
                de porter un `aria-label` (axe : `aria-prohibited-attr`). Elle est
                **hors** du groupe masqué : un élément focalisable sous
                `aria-hidden` est, lui, une faute (`aria-hidden-focus`). */}
            {aretes.map((arete) => {
              const trace = traces.get(cleArete(arete));
              if (!trace) return null;
              return (
                <path
                  key={`cible-${cleArete(arete)}`}
                  data-fleche={cleArete(arete)}
                  d={trace.d}
                  fill="none"
                  stroke="transparent"
                  strokeWidth={12}
                  role="img"
                  tabIndex={0}
                  aria-label={phraseDuLien(arete, titre)}
                  onPointerEnter={() => setLienActif(cleArete(arete))}
                  onPointerLeave={() => setLienActif(null)}
                  onFocus={() => setLienActif(cleArete(arete))}
                  onBlur={() => setLienActif(null)}
                  onKeyDown={(evenement) => {
                    // WCAG 1.4.13 : ce qui apparaît au focus se referme sur Échap.
                    if (evenement.key === "Escape") setLienActif(null);
                  }}
                  className="pointer-events-auto cursor-help outline-none focus-visible:stroke-accent/20"
                />
              );
            })}
          </svg>

          {niveaux.map((niveau, rang) => (
            <ol
              // `relative` : les colonnes se posent **au-dessus** du calque des
              // arêtes, qui est absolu. La mesure, elle, passe par
              // `getBoundingClientRect` et ne dépend pas de ce positionnement.
              key={niveau.join("|") || rang}
              aria-label={`Niveau ${rang + 1}`}
              className="relative flex w-64 shrink-0 flex-col gap-3"
            >
              {niveau.map((id) => {
                const noeud = parId.get(id);
                if (noeud === undefined) return null;
                return (
                  <li key={id} ref={refPour(id)}>
                    <NoeudCarte
                      noeud={noeud}
                      etat={etats.get(id) ?? NOEUD_AUTRE}
                      tache={tacheParId.get(id)}
                      ouvrir={ouvrir}
                      survoler={setSurvole}
                      arbitrer={arbitrer}
                    />
                  </li>
                );
              })}
            </ol>
          ))}
        </div>
      </div>

      {/* Le lien nommé **sous** le dessin, jamais sur lui (variante retenue de
          #1297) : une bulle posée sur la flèche recouvrait la carte qu'elle
          contourne. La ligne garde **deux lignes de haut** du repos au survol —
          sinon tout ce qui suit sauterait à chaque flèche —, et l'échantillon du
          tracé actif la relie à la flèche qu'on regarde. Pas de région vivante :
          au clavier, la cible porte déjà la même phrase pour nom accessible. */}
      {aretes.length > 0 && (
        <p
          data-lien-nomme=""
          className="mt-1.5 flex min-h-8 items-start gap-1.5 text-annexe text-texte-secondaire"
        >
          {areteActive !== null ? (
            <>
              <EchantillonFleche etat={areteActive.etat} className="mt-1" />
              <LienNomme arete={areteActive} titre={titre} />
            </>
          ) : (
            "Survolez une flèche, ou parcourez-les au clavier, pour lire le lien qu'elle porte."
          )}
        </p>
      )}

      {/* Le graphe **en toutes lettres**, pour qui ne voit pas les courbes : le
          tracé est `aria-hidden`, un dessin n'ayant rien à annoncer. Replié par
          défaut. Il garde **toutes** les dépendances déclarées — celles que le
          dessin tait comprises (#1393), chacune avec la chaîne qui l'implique :
          c'est ce qui tient l'alternative textuelle, donc l'exemption #537. */}
      {toutes.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-annexe text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100">
            {`Les ${toutes.length} enchaînement${toutes.length > 1 ? "s" : ""} en toutes lettres`}
          </summary>
          <ul className="mt-1.5 space-y-1 text-annexe text-neutral-600 dark:text-neutral-400">
            {toutes.map((arete) => (
              <li key={`texte-${arete.de}→${arete.vers}`}>
                {`${parId.get(arete.de)?.titre ?? arete.de} → ${
                  parId.get(arete.vers)?.titre ?? arete.vers
                } — ${apparenceArete(arete.etat).phrase}${viaEnToutesLettres(arete, titre)}`}
              </li>
            ))}
          </ul>
        </details>
      )}

      <Legende etats={presents} />

      {affichee !== null && (
        <PanneauDetailTache
          tache={affichee}
          agents={agents}
          reassigner={reassigner}
          fermer={fermer}
          // Le partage retenu par #1112 : le nœud dit **combien** d'étapes ne
          // sont pas rapportées, le panneau dit **lesquelles**. Le verdict vient
          // de la même table que la boîte, jamais d'un second jugement sur le
          // statut brut.
          soldee={etats.get(affichee.id) === NOEUD_TERMINE}
        />
      )}
    </SectionPipeline>
  );
}

/* ------------------------------------------------------------------ *
 * La mesure des boîtes — ce qui permet de tracer entre elles
 * ------------------------------------------------------------------ */

/**
 * Où se trouve chaque nœud **dans la toile**, en pixels.
 *
 * `getBoundingClientRect` et non `offsetLeft` : les colonnes sont positionnées
 * (pour passer devant le calque des arêtes), ce qui change l'`offsetParent` des
 * cartes et rendrait les décalages faux sans qu'aucun test ne le voie. La
 * différence de deux rectangles, elle, est vraie quel que soit le positionnement
 * — et invariante au défilement du cadre, les deux se déplaçant ensemble.
 *
 * L'effet tourne **à chaque rendu** et le résultat est gardé **par égalité** :
 * une mesure identique ne remplace pas l'état, donc ne déclenche pas de rendu.
 * C'est ce qui rend l'observateur de taille sûr — sans cette garde, redessiner
 * en réponse à sa propre mesure serait une boucle.
 */
function useMesureDesBoites() {
  const toile = useRef<HTMLDivElement>(null);
  const elements = useRef(new Map<string, HTMLElement>());
  const [boites, setBoites] = useState<Map<string, Boite>>(new Map());

  /**
   * L'élément qui porte ce nœud. Le rappel est **recréé à chaque rendu**, donc
   * React le rejoue (`null` puis l'élément) : c'est voulu, et c'est ce qui rend
   * l'inscription juste sans mémoïser une table de rappels — l'effet de mesure
   * passe après, et lit une table à jour.
   */
  const refPour = (id: string) => (element: HTMLElement | null) => {
    if (element === null) elements.current.delete(id);
    else elements.current.set(id, element);
  };

  const mesurer = () => {
    const conteneur = toile.current;
    if (conteneur === null) return;
    const base = conteneur.getBoundingClientRect();
    const prochaines = new Map<string, Boite>();
    for (const [id, element] of elements.current) {
      if (!conteneur.contains(element)) continue;
      const cadre = element.getBoundingClientRect();
      prochaines.set(id, {
        x: cadre.left - base.left,
        y: cadre.top - base.top,
        largeur: cadre.width,
        hauteur: cadre.height,
      });
    }
    setBoites((anciennes) =>
      memesBoites(anciennes, prochaines) ? anciennes : prochaines,
    );
  };

  // La mesure la plus fraîche, gardée par une référence : l'observateur ne
  // s'abonne qu'une fois, il ne doit pas se réabonner à chaque rendu — et il
  // couvre ce qu'aucun rendu n'annonce, la fenêtre qui change de taille.
  const derniereMesure = useRef(mesurer);

  // Sans tableau de dépendances : le dessin doit suivre **tout** ce qui déplace
  // une boîte — un nœud qui arrive, une checklist qui s'allonge, un cadrage qui
  // referme une colonne. La garde par égalité ci-dessus est ce qui rend ce choix
  // tenable.
  useLayoutEffect(() => {
    derniereMesure.current = mesurer;
    mesurer();
  });

  useLayoutEffect(() => {
    const conteneur = toile.current;
    if (conteneur === null || typeof ResizeObserver === "undefined") return;
    const observateur = new ResizeObserver(() => derniereMesure.current());
    observateur.observe(conteneur);
    return () => observateur.disconnect();
  }, []);

  return { toile, refPour, boites };
}

function memesBoites(
  anciennes: Map<string, Boite>,
  prochaines: Map<string, Boite>,
): boolean {
  if (anciennes.size !== prochaines.size) return false;
  for (const [id, boite] of prochaines) {
    const avant = anciennes.get(id);
    if (avant === undefined) return false;
    if (
      avant.x !== boite.x ||
      avant.y !== boite.y ||
      avant.largeur !== boite.largeur ||
      avant.hauteur !== boite.hauteur
    ) {
      return false;
    }
  }
  return true;
}

/* ------------------------------------------------------------------ *
 * Une arête
 * ------------------------------------------------------------------ */

/**
 * Une dépendance, tracée du **bord droit de l'amont** au **bord gauche de
 * l'aval** : le sens du flux, jamais celui de la déclaration.
 *
 * Des courbes de Bézier à tangentes horizontales plutôt que des segments : c'est
 * ce qui rend lisible un faisceau de liens qui partent du même nœud vers
 * plusieurs niveaux, là où des droites se superposeraient. **Par où** passe le
 * tracé se décide hors du JSX (`lib/graphe.tracerArete`, #1297) : jamais sous
 * une carte, une arête qui saute une colonne la traversant par un couloir libre.
 *
 * Une flèche d'un **tronc** (#1393) ne se dessine pas seule au repos — le tronc
 * la porte avec ses voisines (`TroncDessine`) — : elle ne paraît que regardée
 * (`seulementRegardee`), par son propre tracé, pour s'allumer seule.
 *
 * Ne rend rien tant que les deux boîtes ne sont pas mesurées (`trace` nul) : un
 * tracé vers `(0,0)` traverserait le dessin le temps d'une image.
 */
function Arete({
  arete,
  trace,
  survole,
  lienActif,
  seulementRegardee = false,
}: {
  arete: AreteGraphe;
  trace: TraceArete | null;
  survole: string | null;
  lienActif: string | null;
  seulementRegardee?: boolean;
}) {
  if (trace === null) return null;
  const apparence = apparenceArete(arete.etat);

  // Survoler un nœud met **ses** arêtes en avant et estompe les autres : sur un
  // faisceau dense, c'est la seule façon de suivre un lien du regard. Survoler ou
  // focaliser une **flèche** (#1297) fait de même pour elle seule, et l'emporte.
  // `null` : rien n'est regardé — le dessin au repos.
  const enAvant =
    lienActif !== null
      ? lienActif === cleArete(arete)
      : survole !== null
        ? survole === arete.de || survole === arete.vers
        : null;
  if (seulementRegardee && enAvant !== true) return null;
  const opacite = enAvant === false ? "opacity-20" : "opacity-100";

  return (
    <path
      d={trace.d}
      data-fleche-dessinee={cleArete(arete)}
      fill="none"
      strokeWidth={enAvant === true ? 2.5 : 1.5}
      strokeDasharray={apparence.tirets}
      markerEnd={`url(#${MARQUEUR}-${arete.etat})`}
      className={`${apparence.trait} transition-opacity motion-reduce:transition-none ${opacite}`}
    />
  );
}

/**
 * Un **tronc** (#1393) : l'éventail exact entre deux colonnes, dessiné d'un seul
 * geste — une amorce par source, un trait vertical dans la gouttière (interrompu
 * là où une autre flèche l'enjambe), une arrivée fléchée sur chaque cible.
 *
 * Chaque amorce de départ porte l'état de **sa** source — les dépendances qui en
 * partent le partagent ; le trait et les arrivées portent l'état commun du tronc
 * (`etatCommun`) : chaque cible y attend toutes les sources, donc il ne franchit
 * que quand toutes ont rendu leur livrable.
 *
 * Dès qu'on regarde quelque chose — une tâche, une flèche —, le tronc entier
 * recule ; ce qui en concerne le regard se redessine par-dessus, flèche par
 * flèche (`Arete`, `seulementRegardee`). `null` tant qu'une boîte n'est pas
 * mesurée.
 */
function TroncDessine({
  tronc,
  trace,
  regard,
}: {
  tronc: Tronc;
  trace: TraceTronc | null;
  regard: boolean;
}) {
  if (trace === null) return null;
  const commun = apparenceArete(etatCommun(tronc.aretes));
  const trait = (apparence: ApparenceArete) => ({
    fill: "none",
    strokeWidth: 1.5,
    strokeDasharray: apparence.tirets,
    className: apparence.trait,
  });
  return (
    <g
      data-tronc={tronc.cle}
      className={`transition-opacity motion-reduce:transition-none ${regard ? "opacity-20" : "opacity-100"}`}
    >
      {trace.departs.map(({ id, d }) => (
        <path
          key={`depart-${id}`}
          d={d}
          {...trait(apparenceArete(etatCommun(tronc.aretes.filter((arete) => arete.de === id))))}
        />
      ))}
      {trace.morceaux.map((d) => (
        <path key={d} d={d} {...trait(commun)} />
      ))}
      {trace.arrivees.map(({ id, d }) => (
        <path
          key={`arrivee-${id}`}
          d={d}
          markerEnd={`url(#${MARQUEUR}-${etatCommun(tronc.aretes)})`}
          {...trait(commun)}
        />
      ))}
    </g>
  );
}

/* ------------------------------------------------------------------ *
 * Un nœud
 * ------------------------------------------------------------------ */

function NoeudCarte({
  noeud,
  etat,
  tache,
  ouvrir,
  survoler,
  arbitrer,
}: {
  noeud: NoeudGraphe;
  etat: EtatNoeud;
  tache: Tache | undefined;
  ouvrir: (tache: Tache, declencheur: HTMLElement | null) => void;
  survoler: (id: string | null) => void;
  arbitrer?: ArbitrageSurPlace;
}) {
  const declencheur = useRef<HTMLButtonElement>(null);
  // A task rendered as text by agreement (#1764) stays `terminee`: its badge says
  // it is to report in the project, never done — the word of its Kanban card.
  const apparence =
    etat === NOEUD_TERMINE && tache !== undefined && aReporterDansLeProjet(tache)
      ? {
          ...APPARENCE[etat],
          libelle: libelleStatut(VERIFICATION_TEXT_TO_REPORT),
          ton: "info" as const,
          icone: IconeFichier,
        }
      : APPARENCE[etat];
  const nom = noeud.titre || noeud.id;
  const etapes = normaliserEtapes(noeud.etapes);
  const { faites, total } = comptesEtapes(etapes);
  const courante = etapeCourante(etapes);
  // Ce que la boîte ne savait pas dire (#1112) : la tâche est soldée, et son
  // relevé ne la suit pas. Le verdict vient du moteur et ne se réécrit pas ici,
  // le compteur non plus — seul l'**écart** s'ajoute, comme #944 l'a tranché
  // côté journal. `NOEUD_TERMINE` et lui seul : sur un échec, une checklist
  // inachevée n'apprend rien, c'est ce qu'un échec veut dire.
  const soldee = etat === NOEUD_TERMINE;
  const ecartAuVerdict = soldee && total > 0 && faites < total;

  // Y a-t-il seulement quelque chose à ouvrir ? Même règle que la carte du
  // Kanban : un nœud dont la tâche n'a pas démarré, ou qui n'a ni description ni
  // lien, reste strictement inerte — rien n'annonce un panneau qui serait vide.
  const ouvrable = tache !== undefined && !detailDe(tache).vide;

  // Depuis combien de temps cette tâche travaille (#894) — sous **la même**
  // réserve que le signe de vie juste en dessous, et pas une réserve à elle :
  // les deux temps disent « ça travaille », donc ils se taisent ensemble dès
  // que la boîte est dessinée autrement qu'« En cours » (l'attente humaine
  // l'emporte, cf. `lib/graphe.etatDuNoeud`). Le second temps voyage dans la
  // valeur du premier, si bien qu'il n'y a rien de plus à aller chercher.
  const travailleDepuis =
    (etat === NOEUD_EN_COURS && noeud.activite?.travaille_depuis) || null;

  // Ce que la boîte affiche d'une tâche soldée (#989) : son **travail**, jamais
  // son horloge. Le repli couvre un backend d'avant ce ticket, qui ne sert pas
  // encore la décomposition — exactement le repli de la carte du Kanban.
  const dureeSoldee = noeud.duree_execution_ms ?? noeud.duree_ms;

  const surClic = (evenement: MouseEvent<HTMLElement>) => {
    if (!ouvrable || tache === undefined) return;
    // `[role='dialog']` depuis #1228 : le panneau qui tranche une validation est
    // monté **dans** ce nœud, et un clic dedans rouvrirait le détail de la tâche
    // par-dessus lui. Même exception qu'à la carte du Kanban (`SANS_OUVERTURE`).
    if (
      (evenement.target as HTMLElement).closest(
        "a, select, option, button, [role='dialog']",
      )
    ) {
      return;
    }
    ouvrir(tache, declencheur.current);
  };

  return (
    <Carte
      densite="compacte"
      ton={apparence.surface}
      onClick={surClic}
      onMouseEnter={() => survoler(noeud.id)}
      onMouseLeave={() => survoler(null)}
      onFocusCapture={() => survoler(noeud.id)}
      onBlurCapture={() => survoler(null)}
      className={
        "text-corps" +
        (ouvrable
          ? " cursor-pointer transition motion-reduce:transition-none hover:border-neutral-300 hover:shadow dark:hover:border-neutral-700"
          : "")
      }
    >
      <div className="flex items-start justify-between gap-2">
        {ouvrable && tache !== undefined ? (
          <button
            ref={declencheur}
            type="button"
            onClick={() => ouvrir(tache, declencheur.current)}
            aria-haspopup="dialog"
            aria-label={`Ouvrir le détail de la tâche ${nom}`}
            title={noeud.id}
            className="min-w-0 flex-1 rounded text-left font-medium hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600 dark:focus-visible:outline-sky-400"
          >
            {nom}
          </button>
        ) : (
          <p className="min-w-0 flex-1 font-medium" title={noeud.id}>
            {nom}
          </p>
        )}
        <apparence.icone className="mt-0.5 size-4 shrink-0 text-neutral-400 dark:text-neutral-500" />
      </div>

      <BadgeEtat
        ton={apparence.ton}
        pastille
        pulse={apparence.pulse}
        className="mt-1.5"
      >
        {apparence.libelle}
      </BadgeEtat>

      {/* ⚠ **Renversement de #1228.** Le geste était **ailleurs** et le nœud y
          menait — « un arbitrage se tranche sur l'écran qui montre de quoi
          trancher, pas dans une boîte de 16 rem ». La prémisse tenait et tient
          encore : la boîte n'a toujours pas la place d'un diff, d'arguments et
          d'un champ de motif. C'est la **conclusion** qui était fausse — on en
          déduisait qu'il fallait *partir*, alors que le socle sait montrer ce
          qui ne tient pas dans une carte sans la quitter (#251). Le nœud porte
          donc le geste, et le panneau porte la lecture. */}
      {etat === NOEUD_ATTENTE_HUMAIN && (
        <div className="mt-1.5">
          <GesteValidation tacheId={noeud.id} arbitrer={arbitrer} />
        </div>
      )}

      <p className="mt-1.5 flex items-center gap-1 truncate text-annexe text-neutral-500 dark:text-neutral-400">
        <IconeAgent className="size-3.5 shrink-0" />
        {noeud.agent || "Agent non assigné"}
        {noeud.role ? ` · ${noeud.role}` : ""}
      </p>

      {/* Le signe de vie (#837) — sur la boîte dessinée **en cours**, et sur
          elle seule : le serveur ne le sert déjà que pour une tâche `en_cours`,
          et la vue y ajoute sa propre réserve, l'attente humaine, qui l'emporte
          sur le signe comme sur l'état. Une ligne dans la place existante ; une
          boîte qui ne travaille pas est la boîte d'avant ce lot. */}
      {etat === NOEUD_EN_COURS && noeud.activite && (
        <LigneSigneDeVie signe={noeud.activite} className="mt-1.5" />
      )}

      {/* La checklist qui se coche en direct — premier critère du ticket. La
          rangée dit *combien*, la ligne dessous dit *quoi* ; la liste entière
          s'ouvre dans le panneau, un nœud n'ayant pas la place de la porter.

          Depuis #1112, cette ligne dit une seconde chose, et sur une tâche
          soldée elle la dit **à la place** de l'étape courante : le libellé
          d'une étape courante y annoncerait une suite qui ne viendra pas —
          c'est le troisième signal que le bouclage du 2026-09-21 a relevé, sous
          un badge « Terminée » et à côté d'un compteur qui n'atteint pas son
          total.

          La mention **ne porte aucun nombre, et ne se lit pas comme un compte** :
          le compteur est juste à gauche, et « 0/3 non cochées » — le premier
          essai — se lisait « 0 sur 3 non cochées », c'est-à-dire l'inverse de ce
          que la boîte veut dire (constat du regard neuf sur l'état « charge »).
          « relevé incomplet » qualifie la **liste**, pas une quantité, et reprend
          le vocabulaire de la ligne que le moteur consigne déjà au journal dans
          ce cas (#944, « Checklist incomplète à la clôture… »). */}
      {total > 0 && (
        <div className="mt-2">
          <AvancementEtapes
            etapes={etapes}
            faites={faites}
            taille="compacte"
            soldee={soldee}
          />
          <p className="chiffre mt-1 flex items-baseline gap-1.5 text-annexe text-neutral-500 dark:text-neutral-400">
            <span>{`${faites}/${total}`}</span>
            {ecartAuVerdict ? (
              <span className="min-w-0 truncate text-attention-texte">
                · relevé incomplet
              </span>
            ) : (
              courante !== null && (
                <span className="min-w-0 truncate">{courante.libelle}</span>
              )
            )}
          </p>
        </div>
      )}

      {/* La ligne chrono, et les **deux** durées qu'elle peut porter (#894) :
          celle d'une tâche soldée (un fait figé) et, tant qu'elle travaille, le
          temps qu'elle y passe — compté en direct dans la place existante,
          jamais dans une ligne de plus. Les deux ne coexistent pas : la durée
          d'une tâche soldée n'arrive qu'à l'issue, quand plus rien ne travaille.

          Depuis #989, la durée soldée est le **travail** (`duree_execution_ms`)
          et non l'horloge : une tâche restée douze minutes à attendre son
          atelier se lisait ici comme une tâche de treize minutes. Les attentes
          se lisent à part, dans le panneau de détail — le nœud garde sa place
          compacte, comme la carte du Kanban (variante retenue de #989). Le
          repli sur `duree_ms` couvre un backend d'avant ce ticket. */}
      {(noeud.cout_usd !== null || dureeSoldee !== null || travailleDepuis !== null) && (
        <p className="chiffre mt-1 flex justify-between gap-2 text-annexe text-neutral-500 dark:text-neutral-400">
          <span>{noeud.cout_usd === null ? "" : formatCout(noeud.cout_usd)}</span>
          {travailleDepuis !== null ? (
            <span className="inline-flex items-center gap-1">
              <IconeChrono className="size-3.5 shrink-0" />
              <ChronoEnVol depuis={travailleDepuis} />
            </span>
          ) : (
            dureeSoldee !== null && (
              <span className="inline-flex items-center gap-1">
                <IconeChrono className="size-3.5 shrink-0" />
                <span className="sr-only">Travail </span>
                {formatDuree(dureeSoldee)}
              </span>
            )
          )}
        </p>
      )}
    </Carte>
  );
}

/* ------------------------------------------------------------------ *
 * Ce qui entoure le dessin
 * ------------------------------------------------------------------ */

/**
 * La forme du graphe **avant de l'avoir parcouru** : combien de nœuds, combien
 * d'enchaînements, en combien de niveaux, et combien de front.
 *
 * `largeur` dit ce que le plan **autorise**, jamais ce que le run fera (le
 * parallélisme du moteur peut être plus étroit, et un run en pause ne démarre
 * rien) — d'où « jusqu'à N de front » et non « N en parallèle ».
 *
 * Et ce qui l'en empêche se dit **à côté** (#1298) : « une tâche à la fois : projet
 * non versionné ». Les causes viennent du moteur, qui les a constatées (`cadence`) ;
 * l'écran n'en devine aucune et ne compose pas leurs mots. Aucune cause, aucune
 * mention : un plan large sur un projet versionné n'a rien à expliquer.
 */
function ChiffresDuGraphe({ graphe }: { graphe: GrapheRun }) {
  const morceaux = [
    `${graphe.nb_noeuds} tâche${graphe.nb_noeuds > 1 ? "s" : ""}`,
    graphe.nb_aretes === 0
      ? "aucun enchaînement"
      : `${graphe.nb_aretes} enchaînement${graphe.nb_aretes > 1 ? "s" : ""}`,
    `${graphe.profondeur} niveau${graphe.profondeur > 1 ? "x" : ""}`,
  ];
  if (graphe.largeur > 1) morceaux.push(`jusqu'à ${graphe.largeur} de front`);
  const causes = (graphe.cadence ?? []).filter((cause) => cause.mention !== "");
  return (
    <p className="chiffre text-annexe text-neutral-500 dark:text-neutral-400">
      {morceaux.join(" · ")}
      {causes.map((cause) => (
        <span key={cause.cle}>
          {" — "}
          {cause.mention}
        </span>
      ))}
    </p>
  );
}

/**
 * Ce qu'on a le droit de conclure de ce dessin — et il y a **deux** cas à ne pas
 * confondre (docs/05 §6.11).
 *
 * `plan_connu: false` d'abord, parce qu'il recouvre l'autre : un run qui n'a
 * jamais publié son plan rend forcément un graphe plat, et dire « aucune
 * dépendance déclarée » là où la vraie phrase est « on ne les connaît pas »
 * serait exactement l'erreur que deux booléens existent pour éviter.
 *
 * Et depuis #1298, un graphe plat dont les tâches passent **quand même** une à
 * une ne dit plus « elles peuvent toutes partir en même temps » juste sous la
 * mention qui explique pourquoi elles ne le font pas : la relecture l'a lu comme
 * une contradiction. La note parle alors de ce que le **plan** laisserait faire,
 * et renvoie à la cause, dite au-dessus.
 */
function NoteDeLecture({ graphe }: { graphe: GrapheRun }) {
  if (!graphe.plan_connu) {
    return (
      <p className="mt-2 text-annexe text-amber-800 dark:text-amber-300">
        Ce run n&apos;a pas publié son plan : les nœuds sont reconstruits de ses
        seules tâches vues, et aucun enchaînement n&apos;est connu. Le dessin est
        le même, ce qu&apos;on en conclut ne l&apos;est pas.
      </p>
    );
  }
  if (graphe.plat) {
    const retenues = (graphe.cadence ?? []).some((cause) => cause.mention !== "");
    return (
      <p className="mt-2 text-annexe text-neutral-500 dark:text-neutral-400">
        {retenues
          ? "Aucune dépendance déclarée : le plan les laisserait toutes partir en même temps, et ce qui les retient est dit juste au-dessus."
          : "Aucune dépendance déclarée : ces tâches peuvent toutes partir en même temps."}{" "}
        C&apos;est un graphe plat, pas un graphe vide.
      </p>
    );
  }
  return null;
}

/** La bascule de cadrage — tout le graphe, ou la seule branche courante. */
function BasculeCadrage({
  cadrage,
  cadrer,
  actif,
  nbBranche,
}: {
  cadrage: Cadrage;
  cadrer: (cadrage: Cadrage) => void;
  actif: boolean;
  nbBranche: number;
}) {
  const commun =
    "rounded-md px-2.5 py-1 text-annexe font-medium transition-colors motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50";
  const choisi =
    "bg-white text-neutral-900 shadow-sm dark:bg-neutral-800 dark:text-neutral-100";
  const autre =
    "text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100";

  return (
    <div
      role="group"
      aria-label="Cadrage du graphe"
      className="inline-flex gap-0.5 rounded-lg bg-neutral-100 p-0.5 dark:bg-neutral-900"
    >
      <button
        type="button"
        aria-pressed={cadrage === CADRAGE_TOUT}
        onClick={() => cadrer(CADRAGE_TOUT)}
        className={`${commun} ${cadrage === CADRAGE_TOUT ? choisi : autre}`}
      >
        Tout le graphe
      </button>
      <button
        type="button"
        aria-pressed={cadrage === CADRAGE_BRANCHE}
        disabled={!actif}
        onClick={() => cadrer(CADRAGE_BRANCHE)}
        // Ce que le cadrage montre — et, désactivé, pourquoi il ne montre rien
        // — a rejoint le nom accessible (#536) : le `title` d'un bouton
        // `disabled` n'apparaît pas dans plusieurs navigateurs.
        aria-label={
          actif
            ? "Branche courante — ce qui tourne, ce qui y mène et ce qui en découle"
            : "Branche courante — indisponible : aucune tâche en cours ni prête, il n'y a pas de branche à suivre"
        }
        className={`${commun} ${cadrage === CADRAGE_BRANCHE ? choisi : autre}`}
      >
        Branche courante
        {cadrage === CADRAGE_BRANCHE && nbBranche > 0 && (
          <span className="chiffre ml-1 font-normal">{nbBranche}</span>
        )}
      </button>
    </div>
  );
}

/**
 * La phrase d'un lien, **mise en page** : les deux tâches et l'état en relief,
 * les mots de liaison en retrait. C'est `phraseDuLien` mot pour mot — le nom
 * accessible de la cible —, mais un titre de tâche commence souvent par un verbe
 * (« Écrire… attend le livrable de Concevoir… ») : d'une seule graisse, on ne
 * voyait pas où finit une tâche et où commence l'autre (constat du regard neuf à
 * la relecture de #1297).
 */
function LienNomme({
  arete,
  titre,
}: {
  arete: AreteGraphe;
  titre: (id: string) => string;
}) {
  return (
    <span>
      <span className="font-medium text-texte">{titre(arete.vers)}</span>
      {" attend le livrable de "}
      <span className="font-medium text-texte">{titre(arete.de)}</span>
      {" — "}
      <span className="font-medium text-texte">{apparenceArete(arete.etat).phrase}</span>
    </span>
  );
}

/**
 * Un échantillon de flèche, tracé par **la même table** que les arêtes du dessin
 * (`APPARENCE_ARETE`) et coiffé de la même pointe : une légende qui dessinerait à
 * part finirait par ne plus ressembler au dessin. Le trait est un peu plus épais
 * que sur le graphe — sur 24 px, des tirets gris à 1,5 px se lisaient à peine
 * (constat du regard neuf sur les variantes de #1297).
 */
function EchantillonFleche({
  etat,
  className = "",
}: {
  etat: string;
  className?: string;
}) {
  const apparence = apparenceArete(etat);
  return (
    <svg
      aria-hidden="true"
      width="28"
      height="8"
      className={`shrink-0 overflow-visible ${className}`}
    >
      <line
        x1="0"
        y1="4"
        x2="24"
        y2="4"
        strokeWidth={2}
        strokeDasharray={apparence.tirets}
        markerEnd={`url(#${MARQUEUR}-${etat})`}
        className={apparence.trait}
      />
    </svg>
  );
}

/**
 * Ce que disent une flèche et une colonne (#1297) — la légende qui manquait :
 * celle des nœuds ne couvre que leurs états, et le sens d'une flèche ne se
 * lisait que dans « en toutes lettres », replié.
 *
 * **Au-dessus du dessin**, sous ses chiffres : la variante retenue sur pièces,
 * d'après la phrase que GitLab pose au-dessus de son graphe de dépendances — on
 * sait ce qu'est une flèche avant d'en suivre une. Les **trois** états sont
 * toujours dits, même absents du graphe, à l'inverse de la légende des nœuds :
 * c'est un vocabulaire de trois mots, et savoir ce que voudra dire le vert quand
 * la première tâche aura rendu son livrable est justement la question.
 *
 * Deux phrases de plus, chacune seulement quand le dessin la rend nécessaire
 * (#1393) : ce qu'est un **tronc**, sur sa propre ligne — ajoutée au bout de la
 * définition d'une flèche, elle courait sur toute la largeur du bloc (constat du
 * regard neuf) — ; et **combien de dépendances le dessin tait**, avec l'endroit
 * où elles se lisent. Un dessin qui retire sans le dire ferait croire à un plan
 * plus simple qu'il n'est.
 */
function LegendeFleches({ tronc, implicites }: { tronc: boolean; implicites: number }) {
  const plusieurs = implicites > 1;
  return (
    <div className="mt-2 space-y-1 text-annexe text-texte-secondaire">
      <p>
        <span className="font-medium text-texte">Une flèche est une dépendance</span>
        {" : la tâche où elle arrive attend le livrable de celle d'où elle part. "}
        <span className="font-medium text-texte">Une colonne</span>
        {" : des tâches qui peuvent tourner de front."}
      </p>
      <ul aria-label="Les états d'une flèche" className="flex flex-wrap gap-x-4 gap-y-1">
        {ORDRE_LEGENDE_FLECHES.map((etat) => (
          <li key={etat} className="inline-flex items-center gap-1.5">
            <EchantillonFleche etat={etat} />
            {apparenceArete(etat).legende}
          </li>
        ))}
      </ul>
      {tronc && (
        <p>
          <span className="font-medium text-texte">Un tronc</span>
          {" : chaque tâche qui y entre est attendue par chacune de celles qu'il dessert."}
        </p>
      )}
      {implicites > 0 && (
        <p>
          {`Seules les dépendances directes sont dessinées : ${implicites} autre${
            plusieurs ? "s" : ""
          }, déjà impliquée${plusieurs ? "s" : ""} par une chaîne, se ${
            plusieurs ? "lisent" : "lit"
          } en toutes lettres sous le dessin.`}
        </p>
      )}
    </div>
  );
}

/**
 * La légende, **bornée à ce que ce graphe contient** : lister huit états dont
 * six absents ferait chercher des boîtes qui n'existent pas.
 */
function Legende({ etats }: { etats: EtatNoeud[] }) {
  if (etats.length === 0) return null;
  return (
    <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
      {etats.map((etat) => (
        <li key={etat}>
          <BadgeEtat
            ton={APPARENCE[etat].ton}
            contour
            pastille
            pulse={APPARENCE[etat].pulse}
          >
            {APPARENCE[etat].libelle}
          </BadgeEtat>
        </li>
      ))}
    </ul>
  );
}
