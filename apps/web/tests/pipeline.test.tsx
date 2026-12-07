/**
 * La **vue pipeline** d'un run (#491, lot 3 de #488 ; couverte ici par #492,
 * docs/05 §2.4.4).
 *
 * `runs-vue.test.tsx` en garde quatre traits depuis le lot 3 — un par critère —,
 * assez pour qu'une régression de rendu ne passe pas inaperçue en attendant ce
 * lot-ci. Ce fichier est la couverture différée, et il porte les quatre faits que
 * le ticket demande : **le nœud en cours**, **l'étape qui se coche**, **l'arête
 * qui s'allume**, **l'attente humaine distinguée**.
 *
 * Trois étages, du plus pur au plus rendu, parce qu'ils ne se gardent pas de la
 * même façon :
 *
 * ① **Les règles, hors JSX** (`lib/graphe`, `lib/vuesRun`). Le backend sert tout
 *    ce qui se dessine (#490) : ce module ne porte que les trois questions que le
 *    contrat ne pose pas — « ce nœud attend-il un humain ? », « vient-il
 *    d'être débloqué ? », « qu'est-ce que la branche courante ? ». Elles se
 *    testent sans rendu, et l'**ordre** dans lequel elles sont posées *est* la
 *    décision.
 * ② **La checklist rendue** (`components/EtapesTache`) — une case par étape et
 *    jamais un pourcentage : c'est le critère de #489, et la seule brique que le
 *    panneau de détail et le nœud de graphe partagent.
 * ③ **La vue montée** (`components/runs/VuePipeline` dans `VueRun`) — ce qu'on
 *    lit vraiment à l'écran, y compris ce qui bouge quand le run avance.
 *
 * ⚠ **jsdom ne calcule aucune géométrie** : les rectangles y sont tous nuls, donc
 * `Arete` s'abstient de tracer et aucune courbe n'est vérifiable ici. C'est
 * voulu — la géométrie se mesure au skill `/banc-mise-en-page` (#306/#308). Ce
 * qu'on garde de l'arête est donc son **état** : la liste en toutes lettres, que
 * le dessin double à dessein pour qui ne voit pas les courbes.
 */

import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AvancementEtapes, LigneEtape } from "@/components/EtapesTache";
import { VueRun } from "@/components/runs/VueRun";
import type { EtapeAffichee } from "@/lib/detailTache";
import { FournisseurEtatGlobal } from "@/lib/etatGlobal";
import { resumeEvenement } from "@/lib/evenements";
import { libelleStatut } from "@/lib/format";
import {
  amorcesDeBranche,
  aretesEntrantes,
  brancheCourante,
  comptesEtapes,
  DEMI_ENJAMBEE,
  ECART_COULOIR,
  ECART_VOIE,
  etapeCourante,
  etatDuNoeud,
  etatsDesNoeuds,
  niveauxRetenus,
  pointsDuTrace,
  tracerArete,
  tracerDansTronc,
  tracerTroncs,
  troncsDesEventails,
  type Rect,
  NOEUD_A_FAIRE,
  NOEUD_ATTENTE_HUMAIN,
  NOEUD_AUTRE,
  NOEUD_BLOQUE,
  NOEUD_ECHEC,
  NOEUD_EN_COURS,
  NOEUD_INTERROMPU,
  NOEUD_PRET,
  NOEUD_TERMINE,
} from "@/lib/graphe";
import {
  ARETE_ATTENDUE,
  ARETE_FRANCHIE,
  ARETE_ROMPUE,
  ETAPE_A_FAIRE,
  ETAPE_EN_COURS,
  ETAPE_FAITE,
  EVENEMENT_AGENT_ACTIVITE,
  STATUT_EN_ATTENTE_VALIDATION,
  type GrapheRun,
  VERIFICATION_TEXT_TO_REPORT,
  type PageJournal,
  type Tache,
} from "@/lib/types";
import {
  VUES_RUN,
  VUE_BILAN,
  VUE_DECISIONS,
  VUE_FRISE,
  VUE_JOURNAL,
  VUE_KANBAN,
  VUE_PIPELINE,
  VUE_RUN_DEFAUT,
} from "@/lib/vuesRun";

import {
  evenementFactice,
  grapheFactice,
  noeudGrapheFactice,
  pageJournalCourante,
  poserEtatGlobal,
  projetFactice,
  rendreAvecEtat,
  runFactice,
  tacheFactice,
  validationFactice,
} from "./aides";

const RUN = "3ff0bcb065f9";

/** Ce que les fausses lectures rendront — même dispositif que `runs-vue`. */
const lecture = vi.hoisted(() => ({
  taches: [] as Tache[],
  graphe: null as GrapheRun | null,
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const reel = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...reel,
    chargerProjets: async () => [],
    chargerJournal: async (): Promise<PageJournal> => pageJournalCourante(),
    chargerTaches: async () => lecture.taches,
    chargerGrapheExecution: async () => lecture.graphe,
  };
});

beforeEach(() => {
  lecture.taches = [];
  lecture.graphe = null;
});

/* ------------------------------------------------------------------ *
 * Fabriques : le graphe de référence de ce fichier
 * ------------------------------------------------------------------ */

/**
 * Le graphe qu'on relit dans presque tous les contrôles : un amont terminé, deux
 * branches simultanées dessous (dont une qui travaille), une convergence.
 *
 *     schema ──▶ api ────┐
 *        └────▶ ui ──────┴──▶ recette
 */
function grapheDeReference(partiel: Record<string, unknown> = {}): GrapheRun {
  return grapheFactice({
    run_id: RUN,
    noeuds: [
      noeudGrapheFactice({
        id: "schema",
        titre: "Schéma SQL",
        niveau: 0,
        dependants: ["api", "ui"],
        statut: "terminee",
        compartiment: "terminees",
        agent: "bdd",
        role: "Base de données",
        cout_usd: 0.02,
        duree_ms: 12_000,
        etapes: [{ libelle: "Lister les entités", etat: ETAPE_FAITE }],
      }),
      noeudGrapheFactice({
        id: "api",
        titre: "API CRUD",
        niveau: 1,
        rang: 0,
        dependances: ["schema"],
        dependants: ["recette"],
        statut: "en_cours",
        compartiment: "en_cours",
        agent: "developpeur",
        role: "Développeur",
        etapes: [
          { libelle: "Écrire les routes", etat: ETAPE_FAITE },
          { libelle: "Sérialiseurs", etat: ETAPE_EN_COURS },
          { libelle: "Tests d'intégration", etat: ETAPE_A_FAIRE },
        ],
      }),
      noeudGrapheFactice({
        id: "ui",
        titre: "UI liste",
        niveau: 1,
        rang: 1,
        dependances: ["schema"],
        dependants: ["recette"],
      }),
      noeudGrapheFactice({
        id: "recette",
        titre: "Recette",
        niveau: 2,
        dependances: ["api", "ui"],
      }),
    ],
    aretes: [
      { de: "schema", vers: "api", etat: ARETE_FRANCHIE },
      { de: "schema", vers: "ui", etat: ARETE_FRANCHIE },
      { de: "api", vers: "recette", etat: ARETE_ATTENDUE },
      { de: "ui", vers: "recette", etat: ARETE_ATTENDUE },
    ],
    ...partiel,
  });
}

const monter = (partiel = {}) =>
  rendreAvecEtat(
    <VueRun runId={RUN} />,
    { executions: [runFactice({ run_id: RUN, objectif: "Prototyper un mini-CRM" })], ...partiel },
    projetFactice({ id: "prj-7f3a1c2b", nom: "Dépensio" }),
  );

/** Le pipeline, une fois sa lecture aboutie — sinon on tient sa coquille. */
async function pipelineCharge() {
  await screen.findByText("Schéma SQL");
  return screen.getByRole("region", { name: "Pipeline du run" });
}

/* ==================================================================== *
 * ① Les règles, hors JSX
 * ==================================================================== */

describe("l'état auquel un nœud se dessine", () => {
  const noeud = (partiel = {}) => noeudGrapheFactice(partiel);

  it("suit le compartiment servi, sans le réinventer", () => {
    // La correspondance est directe et sans arbitrage : le compartiment **est**
    // la couleur, lue dans la table partagée du backend (#473).
    const table: [string, string][] = [
      ["a_faire", NOEUD_A_FAIRE],
      ["en_cours", NOEUD_EN_COURS],
      // #1390 — ce qu'un run soldé arrêtait en vol : ni « Autre », ni échec.
      ["interrompues", NOEUD_INTERROMPU],
      ["bloquees", NOEUD_BLOQUE],
      ["terminees", NOEUD_TERMINE],
      ["echecs", NOEUD_ECHEC],
      ["autres", NOEUD_AUTRE],
    ];
    for (const [compartiment, attendu] of table) {
      expect(etatDuNoeud(noeud({ compartiment }), false, [])).toBe(attendu);
    }
  });

  it("montre un compartiment qu'il ne connaît pas au lieu de l'escamoter", () => {
    // Un compartiment ajouté au backend n'a pas à faire disparaître une boîte du
    // dessin : elle se rend en « Autre », visible, en attendant sa couleur.
    expect(etatDuNoeud(noeud({ compartiment: "teleporte" }), false, [])).toBe(NOEUD_AUTRE);
  });

  it("fait passer l'attente humaine avant tout le reste", () => {
    // **Le** défaut d'origine du chantier (#355) : un nœud arrêté sur quelqu'un
    // depuis trois heures ne travaille pas, et son compartiment dit pourtant
    // « en cours » — à raison, la tâche est en vol.
    expect(
      etatDuNoeud(noeud({ compartiment: "en_cours" }), true, []),
    ).toBe(NOEUD_ATTENTE_HUMAIN);
  });

  it("lit aussi l'attente sur le statut, le jour où le moteur l'émettra", () => {
    // Le moteur ne l'émet pas encore, mais il est nommé dans le contrat partagé :
    // une vue qui l'ignorerait deviendrait fausse au pire moment.
    expect(
      etatDuNoeud(
        noeud({ statut: STATUT_EN_ATTENTE_VALIDATION, compartiment: "en_cours" }),
        false,
        [],
      ),
    ).toBe(NOEUD_ATTENTE_HUMAIN);
  });

  it("allume ce qui reste à faire quand toutes ses arêtes entrantes sont franchies", () => {
    // « La suite apparaît » ne peut pas vouloir dire qu'une boîte se crée — sur
    // un plan déclaré d'avance, elle était là, grise, depuis le début.
    expect(
      etatDuNoeud(noeud({ compartiment: "a_faire" }), false, [
        { de: "schema", vers: "ui", etat: ARETE_FRANCHIE },
      ]),
    ).toBe(NOEUD_PRET);
  });

  it("n'allume rien tant qu'une seule arête entrante attend", () => {
    expect(
      etatDuNoeud(noeud({ compartiment: "a_faire" }), false, [
        { de: "api", vers: "recette", etat: ARETE_FRANCHIE },
        { de: "ui", vers: "recette", etat: ARETE_ATTENDUE },
      ]),
    ).toBe(NOEUD_A_FAIRE);
  });

  it("n'allume rien derrière une arête rompue", () => {
    expect(
      etatDuNoeud(noeud({ compartiment: "a_faire" }), false, [
        { de: "api", vers: "recette", etat: ARETE_ROMPUE },
      ]),
    ).toBe(NOEUD_A_FAIRE);
  });

  it("ne marque pas « prêt » un nœud qui n'a aucune dépendance", () => {
    // Sur un plan plat, *tout* serait prêt au niveau 0 : le signal ne dirait plus
    // rien, et clignoterait sur l'écran entier.
    expect(etatDuNoeud(noeud({ compartiment: "a_faire" }), false, [])).toBe(NOEUD_A_FAIRE);
  });

  it("ne réveille pas ce qui a déjà vécu", () => {
    // La disponibilité ne se pose que sur ce qui reste à faire : une tâche
    // terminée dont l'amont est franchi reste terminée.
    expect(
      etatDuNoeud(noeud({ compartiment: "terminees" }), false, [
        { de: "schema", vers: "api", etat: ARETE_FRANCHIE },
      ]),
    ).toBe(NOEUD_TERMINE);
  });
});

describe("l'index des arêtes entrantes", () => {
  it("range chaque arête sous son aval", () => {
    // Sans lui, savoir si un nœud est débloqué coûterait un balayage de toutes
    // les arêtes par nœud.
    const index = aretesEntrantes(grapheDeReference());

    expect(index.get("recette")?.map((a) => a.de)).toEqual(["api", "ui"]);
    expect(index.get("schema")).toBeUndefined();
  });

  it("calcule l'état de chaque nœud en une passe", () => {
    const etats = etatsDesNoeuds(grapheDeReference(), new Set(["api"]));

    expect(etats.get("schema")).toBe(NOEUD_TERMINE);
    expect(etats.get("api")).toBe(NOEUD_ATTENTE_HUMAIN);
    expect(etats.get("ui")).toBe(NOEUD_PRET);
    expect(etats.get("recette")).toBe(NOEUD_A_FAIRE);
  });
});

describe("la branche courante", () => {
  it("part de ce qui travaille ou attend quelqu'un", () => {
    const graphe = grapheDeReference();

    expect(amorcesDeBranche(graphe, etatsDesNoeuds(graphe, new Set()))).toEqual(["api"]);
  });

  it("se rabat sur ce qui est sur le point de partir", () => {
    // L'instant qui suit une fin de tâche : rien ne tourne encore, mais la suite
    // est désignée.
    const graphe = grapheDeReference({
      noeuds: grapheDeReference()
        .noeuds.map((noeud) =>
          noeud.id === "api"
            ? { ...noeud, statut: "terminee", compartiment: "terminees" }
            : noeud,
        ),
    });

    expect(amorcesDeBranche(graphe, etatsDesNoeuds(graphe, new Set()))).toEqual(["ui"]);
  });

  it("n'en a aucune sur un run entièrement soldé", () => {
    // Un état normal : le cadrage s'y éteint plutôt que de désigner un nœud au
    // hasard.
    const graphe = grapheDeReference({
      noeuds: grapheDeReference().noeuds.map((noeud) => ({
        ...noeud,
        statut: "terminee",
        compartiment: "terminees",
      })),
    });

    expect(amorcesDeBranche(graphe, etatsDesNoeuds(graphe, new Set()))).toEqual([]);
  });

  it("retient tout ce qui mène à l'amorce et tout ce qui en découle", () => {
    // Les deux moitiés répondent à des questions qu'on se pose ensemble : d'où
    // vient ce qui tourne, et qu'est-ce que ça va déclencher.
    const branche = brancheCourante(grapheDeReference(), ["api"]);

    expect([...branche].sort()).toEqual(["api", "recette", "schema"]);
  });

  it("laisse dehors les branches sœurs — c'est ce qui fait gagner la place", () => {
    expect(brancheCourante(grapheDeReference(), ["api"]).has("ui")).toBe(false);
  });

  it("ne boucle pas sur un plan cyclique relu du bus", () => {
    // Un plan validé n'en porte pas, mais un plan relu du bus ne repasse par
    // aucune validation (#490) : sans le marquage des nœuds vus, le parcours
    // tournerait sans fin.
    const cycle = grapheFactice({
      noeuds: [
        noeudGrapheFactice({ id: "a", dependances: ["b"], dependants: ["b"] }),
        noeudGrapheFactice({ id: "b", dependances: ["a"], dependants: ["a"] }),
      ],
    });

    expect([...brancheCourante(cycle, ["a"])].sort()).toEqual(["a", "b"]);
  });

  it("retire les niveaux devenus vides, sans renuméroter les nœuds", () => {
    // Garder la place d'un niveau dont plus rien n'est retenu rendrait une chaîne
    // de trois tâches avec sept colonnes de trous. Le `niveau` porté par chaque
    // nœud, lui, reste le rang **dans le plan**.
    const graphe = grapheDeReference();
    const retenus = brancheCourante(graphe, ["recette"]);

    expect(niveauxRetenus(graphe, retenus)).toEqual([["schema"], ["api", "ui"], ["recette"]]);
    expect(niveauxRetenus(graphe, new Set(["schema", "recette"]))).toEqual([
      ["schema"],
      ["recette"],
    ]);
  });

  it("rend le graphe entier quand rien n'est cadré", () => {
    const graphe = grapheDeReference();

    expect(niveauxRetenus(graphe, null)).toBe(graphe.niveaux);
  });
});

describe("la checklist d'un nœud", () => {
  const etapes = [
    { libelle: "Écrire les routes", etat: ETAPE_FAITE },
    { libelle: "Sérialiseurs", etat: ETAPE_EN_COURS },
    { libelle: "Tests", etat: ETAPE_A_FAIRE },
  ];

  it("compte ce qui est fait sur ce qui est prévu", () => {
    expect(comptesEtapes(etapes)).toEqual({ faites: 1, total: 3 });
    expect(comptesEtapes([])).toEqual({ faites: 0, total: 0 });
  });

  it("désigne l'étape en cours", () => {
    // Le couple de la lisibilité : la rangée dit *combien*, cette ligne dit *quoi*.
    expect(etapeCourante(etapes)?.libelle).toBe("Sérialiseurs");
  });

  it("se rabat sur la prochaine à faire quand aucune n'est en cours", () => {
    expect(
      etapeCourante([
        { libelle: "Écrire les routes", etat: ETAPE_FAITE },
        { libelle: "Sérialiseurs", etat: ETAPE_A_FAIRE },
      ])?.libelle,
    ).toBe("Sérialiseurs");
  });

  it("ne désigne rien quand tout est coché, ni quand il n'y a rien", () => {
    expect(etapeCourante([{ libelle: "Écrire les routes", etat: ETAPE_FAITE }])).toBeNull();
    expect(etapeCourante([])).toBeNull();
  });
});

describe("l'arbitrage entre les lectures d'un run", () => {
  it("ouvre sur le pipeline", () => {
    // La question du Kanban est déjà à moitié répondue au-dessus de lui (la barre
    // de progression compte par compartiment) : ouvrir dessus, c'est ouvrir sur
    // une redondance et faire du pipeline une vue qu'on n'ouvre jamais.
    expect(VUE_RUN_DEFAUT).toBe(VUE_PIPELINE);
  });

  it("propose les six : le flux, l'inventaire, l'activité, l'autonomie, le bilan, puis le récit", () => {
    // L'ordre *est* la décision. Le journal ferme la rangée (#516) : c'est ce que
    // #478 défendait en le posant sous les tâches — on le consulte après avoir vu
    // où en est le run —, reporté sur la bascule au lieu d'un empilement. La
    // frise (#355) s'insère donc **avant** lui : elle répond encore à « où en
    // est-on ? », dans le sens du temps, là où le journal est ce qu'on ouvre
    // quand la vue d'ensemble ne suffit plus. Les décisions (#1026) s'insèrent à
    // leur tour juste avant le journal, et pour la même raison dans l'autre
    // sens : elles sont la dernière vue d'ensemble, le journal le recours. Le
    // bilan (#1285) les suit : un jugement d'après coup, dont chaque pièce mène
    // au journal voisin.
    expect(VUES_RUN.map((onglet) => onglet.cle)).toEqual([
      VUE_PIPELINE,
      VUE_KANBAN,
      VUE_FRISE,
      VUE_DECISIONS,
      VUE_BILAN,
      VUE_JOURNAL,
    ]);
  });

  it("donne à chaque onglet la question à laquelle il répond", () => {
    // « Pipeline », « Kanban », « Frise », « Décisions » et « Journal » ne disent
    // pas d'eux-mêmes lequel montre quoi, et c'est précisément la confusion que
    // l'arbitrage devait lever. La paire frise/journal est la plus fine des
    // cinq — les deux sont chronologiques —, d'où deux questions qui ne se
    // recouvrent pas : *qui, quand, et à qui* contre *qu'a-t-il fait*. Les
    // décisions en sont une troisième, chronologique elle aussi : ce qui la
    // sépare n'est pas l'ordre mais ce qu'elle retient (#1026).
    const [pipeline, kanban, frise, decisions, bilan, journal] = VUES_RUN;
    expect(pipeline.question).toMatch(/Quoi après quoi/);
    expect(kanban.question).toMatch(/Combien dans quel état/);
    expect(frise.question).toMatch(/Qui, quand, et à qui/);
    expect(decisions.question).toMatch(/décidé sans moi/);
    expect(bilan.question).toMatch(/Ce qui a failli, pourquoi, et que faire/);
    expect(journal.question).toMatch(/Qu'a-t-il fait/);
  });
});

/* ==================================================================== *
 * ② La checklist rendue — une case par étape, jamais un pourcentage
 * ==================================================================== */

describe("l'avancement des étapes", () => {
  it("annonce ce qui est fait sur ce qui est prévu, en toutes lettres", () => {
    render(
      <AvancementEtapes
        etapes={[
          { libelle: "Écrire les routes", etat: ETAPE_FAITE },
          { libelle: "Sérialiseurs", etat: ETAPE_EN_COURS },
        ]}
        faites={1}
      />,
    );

    const jauge = screen.getByRole("progressbar", { name: "Avancement des étapes" });
    expect(jauge).toHaveAttribute("aria-valuenow", "1");
    expect(jauge).toHaveAttribute("aria-valuemax", "2");
    expect(jauge).toHaveAttribute("aria-valuetext", "1 étape terminée sur 2");
  });

  it("rend une case par étape, pas une barre proportionnelle", () => {
    // C'est le critère de #489, et il se garde **au dénominateur** : la checklist
    // est complétée par l'agent en cours de route, donc « 3/5 » peut devenir
    // « 3/8 ». Sur une barre, cet ajout se voit comme un recul ; une case par
    // étape retire au dénominateur son pouvoir de rétracter — la rangée
    // s'allonge, ce qui est acquis reste allumé.
    const { rerender } = render(
      <AvancementEtapes
        etapes={[
          { libelle: "A", etat: ETAPE_FAITE },
          { libelle: "B", etat: ETAPE_A_FAIRE },
        ]}
        faites={1}
      />,
    );
    const cases = () =>
      screen.getByRole("progressbar", { name: "Avancement des étapes" }).children;
    expect(cases()).toHaveLength(2);

    rerender(
      <AvancementEtapes
        etapes={[
          { libelle: "A", etat: ETAPE_FAITE },
          { libelle: "B", etat: ETAPE_A_FAIRE },
          { libelle: "C", etat: ETAPE_A_FAIRE },
        ]}
        faites={1}
      />,
    );

    expect(cases()).toHaveLength(3);
    // Le numérateur n'a pas bougé : rien n'a été perdu, et rien ne le prétend.
    expect(
      screen.getByRole("progressbar", { name: "Avancement des étapes" }),
    ).toHaveAttribute("aria-valuenow", "1");
  });

  it("dit l'écart à voix haute quand la tâche est soldée sans être cochée", () => {
    // #1112 : « Terminée » à 2/4 laisse un lecteur devant deux affirmations
    // contraires sans pouvoir trancher. On ne coche pas d'office et on ne refuse
    // pas le verdict (l'arbitrage de #944) : on **date** le relevé.
    render(
      <AvancementEtapes
        etapes={[
          { libelle: "A", etat: ETAPE_FAITE },
          { libelle: "B", etat: ETAPE_EN_COURS },
          { libelle: "C", etat: ETAPE_A_FAIRE },
        ]}
        faites={1}
        soldee
      />,
    );

    const jauge = screen.getByRole("progressbar", { name: "Avancement des étapes" });
    // Le compteur ne bouge pas : c'est la moitié du contrat.
    expect(jauge).toHaveAttribute("aria-valuenow", "1");
    expect(jauge).toHaveAttribute(
      "aria-valuetext",
      "1 étape terminée sur 3 — 2 non rapportées à la clôture",
    );
  });

  it("ne dit rien de l'écart sur une tâche soldée entièrement cochée", () => {
    // Le silence complet du cas nominal : une tâche qui a tout coché rend
    // exactement la rangée d'avant ce ticket.
    render(
      <AvancementEtapes
        etapes={[{ libelle: "A", etat: ETAPE_FAITE }]}
        faites={1}
        soldee
      />,
    );

    expect(
      screen.getByRole("progressbar", { name: "Avancement des étapes" }),
    ).toHaveAttribute("aria-valuetext", "1 étape terminée sur 1");
  });

  it("distingue à l'œil « non rapportée » de « à faire » et « en cours »", () => {
    // La règle du socle : un état ne se porte jamais par la couleur seule. Les
    // cases non cochées d'une tâche soldée changent donc **de forme** (hachurées,
    // le motif de la barre d'avancement d'un run) en plus de teinte — et les
    // trois lectures ne se confondent pas.
    const etapes: EtapeAffichee[] = [
      { libelle: "A", etat: ETAPE_FAITE },
      { libelle: "B", etat: ETAPE_EN_COURS },
      { libelle: "C", etat: ETAPE_A_FAIRE },
    ];
    const { rerender } = render(<AvancementEtapes etapes={etapes} faites={1} />);
    const cases = () =>
      Array.from(
        screen.getByRole("progressbar", { name: "Avancement des étapes" }).children,
      ) as HTMLElement[];
    const [, enVol, aFaire] = cases();
    expect(enVol.className).not.toBe(aFaire.className);
    expect(enVol.style.backgroundImage).toBe("");

    rerender(<AvancementEtapes etapes={etapes} faites={1} soldee />);

    const [fait, ...restantes] = cases();
    // L'acquis ne change pas — ce qui est coché reste coché.
    expect(fait.className).toContain("bg-emerald-500");
    for (const boite of restantes) {
      expect(boite.className).toContain("bg-attention");
      expect(boite.style.backgroundImage).toContain("repeating-linear-gradient");
    }
  });

  it("garde les cases comptables quand elles sont hachurées", () => {
    // À 2 px de haut, la hachure rend des tirets horizontaux : avec l'interstice
    // ordinaire de 2 px, la rangée d'une tâche soldée se lisait comme **un seul
    // filet tireté** et ses cases ne se comptaient plus — alors que les compter
    // est tout l'objet d'une case par étape (#489). Constat du regard neuf sur
    // le nœud à 0/3 de l'état « charge » (#1112).
    const etapes: EtapeAffichee[] = [
      { libelle: "A", etat: ETAPE_A_FAIRE },
      { libelle: "B", etat: ETAPE_A_FAIRE },
      { libelle: "C", etat: ETAPE_A_FAIRE },
    ];
    const { rerender } = render(<AvancementEtapes etapes={etapes} faites={0} />);
    const rangee = () => screen.getByRole("progressbar", { name: "Avancement des étapes" });
    expect(rangee().className).toContain("gap-0.5");

    rerender(<AvancementEtapes etapes={etapes} faites={0} soldee />);

    expect(rangee().className).toContain("gap-1");
    expect(rangee().className).not.toContain("gap-0.5");
  });

  it("garde la même unité de compte quelle que soit la taille", () => {
    // `compacte` sur un nœud de graphe, `ample` dans un panneau : seule
    // l'épaisseur change, sans quoi les deux écrans ne compteraient pas pareil.
    const etapes: EtapeAffichee[] = [
      { libelle: "A", etat: ETAPE_FAITE },
      { libelle: "B", etat: ETAPE_A_FAIRE },
    ];
    const { rerender } = render(<AvancementEtapes etapes={etapes} faites={1} />);
    const ample = screen.getByRole("progressbar").children.length;

    rerender(<AvancementEtapes etapes={etapes} faites={1} taille="compacte" />);

    expect(screen.getByRole("progressbar").children.length).toBe(ample);
  });
});

describe("une ligne de checklist", () => {
  it("dit son état à voix haute, la case étant décorative", () => {
    // La case n'est pas un `<input>` : l'avancement vient du moteur, il ne se
    // coche pas à la main — un contrôle cliquable promettrait une action qui
    // n'existe pas.
    render(
      <ul>
        <LigneEtape etape={{ libelle: "Écrire les routes", etat: ETAPE_FAITE }} />
      </ul>,
    );

    expect(screen.getByText(/Écrire les routes/)).toHaveTextContent("terminée");
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("nomme l'étape qui n'a pas été rapportée quand la tâche est soldée", () => {
    // Le partage retenu par #1112 : le nœud dit **combien**, cette liste dit
    // **lesquelles**. Et le mot est écrit, pas seulement entendu : « à faire »
    // sous un verdict soldé annonce une suite qui ne viendra pas.
    render(
      <ul>
        <LigneEtape etape={{ libelle: "Tests d'intégration", etat: ETAPE_A_FAIRE }} soldee />
      </ul>,
    );

    const ligne = screen.getByText(/Tests d'intégration/);
    expect(ligne).toHaveTextContent("non rapportée à la clôture");
    // Le mot remplace la mention `sr-only`, il ne s'y ajoute pas : « à faire »
    // et « non rapportée » lus à la suite se contrediraient.
    expect(ligne).not.toHaveTextContent("à faire");
  });

  it("laisse intacte une étape cochée d'une tâche soldée", () => {
    render(
      <ul>
        <LigneEtape etape={{ libelle: "Écrire les routes", etat: ETAPE_FAITE }} soldee />
      </ul>,
    );

    const ligne = screen.getByText(/Écrire les routes/);
    expect(ligne).toHaveTextContent("terminée");
    expect(ligne).not.toHaveTextContent("non rapportée");
  });
});

/* ==================================================================== *
 * ③ La vue montée
 * ==================================================================== */

describe("le nœud, tel qu'on le lit", () => {
  beforeEach(() => {
    lecture.graphe = grapheDeReference();
  });

  it("porte son titre, son agent et son rôle", async () => {
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText("API CRUD")).toBeInTheDocument();
    expect(within(pipeline).getByText(/developpeur · Développeur/)).toBeInTheDocument();
  });

  it("dit ce qui travaille en ce moment", async () => {
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getAllByText("En cours").length).toBeGreaterThan(0);
  });

  it("porte sa checklist : combien, puis quoi", async () => {
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText("1/3")).toBeInTheDocument();
    expect(within(pipeline).getByText("Sérialiseurs")).toBeInTheDocument();
  });

  it("dit « non cochées » plutôt qu'une étape à venir sur un nœud soldé", async () => {
    // Le défaut de #1112, relevé au bouclage du 2026-09-21 : une boîte
    // « Terminée » affichait « 0/2 Lister les entités » — un verdict, un
    // compteur et une étape à venir, tous les trois en désaccord. Le verdict et
    // le compteur restent ; ce qui promettait une suite cède la place à l'écart.
    lecture.graphe = grapheDeReference({
      noeuds: [
        noeudGrapheFactice({
          id: "schema",
          titre: "Schéma SQL",
          niveau: 0,
          statut: "terminee",
          compartiment: "terminees",
          etapes: [
            { libelle: "Lister les entités", etat: ETAPE_FAITE },
            { libelle: "Écrire la migration", etat: ETAPE_A_FAIRE },
          ],
        }),
      ],
      aretes: [],
      niveaux: [["schema"]],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText("1/2")).toBeInTheDocument();
    // La mention ne porte **aucun nombre** et ne se lit pas comme un compte :
    // « 0/3 non cochées », le premier essai, se lisait « 0 sur 3 non cochées »,
    // l'inverse de ce que la boîte dit (constat du regard neuf sur « charge »).
    expect(within(pipeline).getByText("· relevé incomplet")).toBeInTheDocument();
    expect(within(pipeline).queryByText("Écrire la migration")).not.toBeInTheDocument();
  });

  it("se tait quand un nœud soldé a tout coché", async () => {
    // Le nœud `schema` du graphe de référence est terminé à 1/1 : aucune ligne
    // de plus, et la boîte d'avant ce ticket au pixel près.
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText("1/1")).toBeInTheDocument();
    expect(within(pipeline).queryByText("· relevé incomplet")).not.toBeInTheDocument();
  });

  it("porte son coût et sa durée quand ils sont mesurés", async () => {
    monter();

    const pipeline = await pipelineCharge();
    // Inconnu n'est pas zéro : les trois autres nœuds n'affichent rien.
    expect(within(pipeline).getByText("12 s")).toBeInTheDocument();
  });

  it("reste inerte quand il n'y a rien à ouvrir", async () => {
    // Même règle que la carte du Kanban : un nœud dont la tâche n'a pas démarré
    // n'annonce pas un panneau qui serait vide.
    monter();

    await pipelineCharge();
    expect(
      screen.queryByRole("button", { name: /Ouvrir le détail de la tâche/ }),
    ).not.toBeInTheDocument();
  });

  it("ouvre le panneau de détail qui existe déjà, en croisant par identifiant", async () => {
    // Un `NoeudGraphe` porte de quoi le dessiner mais pas de quoi le détailler :
    // ni description, ni liens, ni ticket. Croiser avec la tâche évite d'écrire
    // un second panneau.
    lecture.taches = [
      tacheFactice({ id: "api", titre: "API CRUD", description: "Exposer le CRUD." }),
    ];
    monter();

    await pipelineCharge();
    await userEvent.click(
      await screen.findByRole("button", { name: "Ouvrir le détail de la tâche API CRUD" }),
    );

    expect(await screen.findByRole("dialog")).toHaveTextContent("Exposer le CRUD.");
  });

  it("nomme dans le panneau les étapes que le nœud soldé compte sans les dire", async () => {
    // La seconde moitié du partage de #1112 : le nœud dit **combien**, le
    // panneau dit **lesquelles**. Le verdict vient de la même table que la
    // boîte (`etatDuNoeud`), jamais d'une seconde lecture du statut brut.
    lecture.graphe = grapheDeReference({
      noeuds: [
        noeudGrapheFactice({
          id: "schema",
          titre: "Schéma SQL",
          niveau: 0,
          statut: "terminee",
          compartiment: "terminees",
        }),
      ],
      aretes: [],
      niveaux: [["schema"]],
    });
    lecture.taches = [
      tacheFactice({
        id: "schema",
        titre: "Schéma SQL",
        statut: "terminee",
        description: "Poser la table contacts.",
        etapes: [
          { libelle: "Lister les entités", etat: ETAPE_FAITE },
          { libelle: "Écrire la migration", etat: ETAPE_A_FAIRE },
        ],
      }),
    ];
    monter();

    await pipelineCharge();
    await userEvent.click(
      await screen.findByRole("button", { name: "Ouvrir le détail de la tâche Schéma SQL" }),
    );

    const etapes = within(await screen.findByRole("dialog")).getByRole("region", {
      name: "Étapes",
    });
    expect(within(etapes).getByText(/Écrire la migration/)).toHaveTextContent(
      "non rapportée à la clôture",
    );
    expect(within(etapes).getByText(/Lister les entités/)).toHaveTextContent("terminée");
  });

  it("dit « à reporter » d'un livrable rendu en texte par accord, jamais « Terminée »", async () => {
    // #1764 : la tâche reste `terminee` (aucun état nouveau, docs/45 §5), mais
    // rien n'est écrit dans le projet — son badge le dit, comme sa carte au Kanban.
    lecture.graphe = grapheDeReference({
      noeuds: [
        noeudGrapheFactice({
          id: "schema",
          titre: "Schéma SQL",
          niveau: 0,
          statut: "terminee",
          compartiment: "terminees",
        }),
      ],
      aretes: [],
      niveaux: [["schema"]],
    });
    lecture.taches = [
      tacheFactice({
        id: "schema",
        titre: "Schéma SQL",
        statut: "terminee",
        verification: {
          statut: VERIFICATION_TEXT_TO_REPORT,
          resume: "",
          constats: [],
          text_to_report: "CREATE TABLE contacts (id INTEGER PRIMARY KEY);",
        },
      }),
    ];
    monter();

    const pipeline = await pipelineCharge();
    const badge = await within(pipeline).findByText(
      libelleStatut(VERIFICATION_TEXT_TO_REPORT),
    );
    const noeud = badge.closest("article");
    expect(noeud).not.toBeNull();
    expect(noeud).not.toHaveTextContent("Terminée");
  });
});

describe("les branches parallèles", () => {
  it("rangent au même niveau deux tâches sans dépendance entre elles", async () => {
    // Le deuxième critère du chantier : une file les aurait mises l'une derrière
    // l'autre — vrai comme séquence, faux comme dessin.
    lecture.graphe = grapheDeReference();
    monter();

    await pipelineCharge();
    const niveau = screen.getByRole("list", { name: "Niveau 2" });
    expect(within(niveau).getByText("API CRUD")).toBeInTheDocument();
    expect(within(niveau).getByText("UI liste")).toBeInTheDocument();
  });

  it("annoncent la forme du graphe avant qu'on l'ait parcouru", async () => {
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    // « jusqu'à N de front » et non « N en parallèle » : la largeur dit ce que le
    // plan **autorise**, jamais ce que le run fera.
    expect(within(pipeline).getByText(/4 tâches · 4 enchaînements · 3 niveaux/)).toBeInTheDocument();
    expect(within(pipeline).getByText(/jusqu'à 2 de front/)).toBeInTheDocument();
  });
});

describe("pourquoi les tâches passent une à une (#1298)", () => {
  const NON_VERSIONNE = {
    cle: "projet_non_versionne:",
    cause: "projet_non_versionne",
    agent: "",
    mention: "une tâche à la fois : projet non versionné",
    phrase: "Les tâches de ce run passent une à une : le projet « p3 » n'est pas versionné.",
  };

  it("se dit à côté des chiffres du graphe, dans les mots du moteur", async () => {
    lecture.graphe = grapheDeReference({ cadence: [NON_VERSIONNE] });
    monter();

    const pipeline = await pipelineCharge();
    // La mention prolonge la ligne des chiffres : on la lit d'un même regard que
    // « jusqu'à 2 de front », qu'elle vient justement contredire.
    const chiffres = within(pipeline).getByText(/4 tâches · 4 enchaînements · 3 niveaux/);
    expect(chiffres).toHaveTextContent(
      "jusqu'à 2 de front — une tâche à la fois : projet non versionné",
    );
  });

  it("dit chaque cause qui tient — le projet, puis l'agent au complet", async () => {
    lecture.graphe = grapheDeReference({
      cadence: [
        NON_VERSIONNE,
        {
          cle: "instances:interface",
          cause: "instances",
          agent: "interface",
          mention: "une tâche à la fois pour « interface » : une seule instance",
          phrase: "Les tâches confiées à « interface » passent une à une.",
        },
      ],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText(/4 tâches/)).toHaveTextContent(
      "— une tâche à la fois : projet non versionné — une tâche à la fois pour « interface » : une seule instance",
    );
  });

  it("dit la chaîne quand le plan en est une — rien d'autre à proposer", async () => {
    lecture.graphe = grapheFactice({
      run_id: RUN,
      noeuds: [
        noeudGrapheFactice({ id: "a", titre: "Schéma SQL", niveau: 0, dependants: ["b"] }),
        noeudGrapheFactice({ id: "b", titre: "API CRUD", niveau: 1, dependances: ["a"] }),
      ],
      aretes: [{ de: "a", vers: "b", etat: ARETE_ATTENDUE }],
      cadence: [
        {
          cle: "chaine:",
          cause: "chaine",
          agent: "",
          mention: "une tâche à la fois : chaque tâche attend la précédente",
          phrase: "Le plan est une chaîne.",
        },
      ],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText(/2 tâches · 1 enchaînement · 2 niveaux/)).toHaveTextContent(
      "— une tâche à la fois : chaque tâche attend la précédente",
    );
  });

  it.each([
    ["une_a_une", "Une tâche à la fois"],
    ["projet_versionne", "Projet versionné"],
    ["versionnement_decline", "Versionnement décliné"],
    ["versionnement_sans_reponse", "Versionnement sans réponse"],
    ["versionnement_echoue", "Versionnement en échec"],
    ["versionnement_sans_suite", "Versionnement sans suite"],
  ])("se lit au fil d'activité du run — %s a un libellé en toutes lettres", (statut, libelle) => {
    expect(libelleStatut(statut)).toBe(libelle);
  });

  it("rend au fil d'activité la phrase du moteur, pas le titre de l'étape", () => {
    expect(
      resumeEvenement(
        evenementFactice({
          type: EVENEMENT_AGENT_ACTIVITE,
          agent: "orchestrateur",
          titre: "Cadence du run",
          statut: "une_a_une",
          detail: NON_VERSIONNE.phrase,
        }),
      ),
    ).toBe(`Une tâche à la fois — ${NON_VERSIONNE.phrase}`);
  });

  it("ne dit plus d'un graphe plat retenu que ses tâches « peuvent toutes partir en même temps »", async () => {
    // Vu à la relecture sur la vraie stack : la note, juste sous la mention, se
    // lisait comme une contradiction. Elle parle alors du plan, et renvoie à la cause.
    lecture.graphe = grapheFactice({
      run_id: RUN,
      noeuds: [
        noeudGrapheFactice({ id: "a", titre: "Schéma SQL", niveau: 0 }),
        noeudGrapheFactice({ id: "b", titre: "API CRUD", niveau: 0 }),
      ],
      cadence: [NON_VERSIONNE],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(
      within(pipeline).getByText(/le plan les laisserait toutes partir en même temps/),
    ).toHaveTextContent("ce qui les retient est dit juste au-dessus");
    expect(within(pipeline).queryByText(/peuvent toutes partir/)).not.toBeInTheDocument();
  });

  it.each([
    ["en_attente", "En attente de réponse"],
    ["repondue", "Répondue"],
    ["retiree", "Retirée sans réponse"],
  ])("dit en toutes lettres l'issue d'une question du fil — %s", (statut, libelle) => {
    expect(libelleStatut(statut)).toBe(libelle);
  });

  it("se tait quand les tâches partent de front, ou d'un graphe servi avant ce lot", async () => {
    lecture.graphe = grapheDeReference({ cadence: [] });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).queryByText(/une tâche à la fois/)).not.toBeInTheDocument();
    expect(within(pipeline).getByText(/4 tâches/)).toHaveTextContent(/de front$/);
  });
});

describe("l'arête qui s'allume", () => {
  it("fait sortir du retrait la suite dont l'amont a rendu la main", async () => {
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    // « UI liste » n'a pas démarré, mais sa seule dépendance est franchie. Le
    // badge apparaît deux fois — sur la boîte et dans la légende, qui ne liste
    // que les états réellement présents.
    expect(within(pipeline).getAllByText("Prête à partir")).toHaveLength(2);
  });

  it("rend les enchaînements en toutes lettres, le tracé n'ayant rien à annoncer", async () => {
    // Le `<svg>` est `aria-hidden` : sans cette liste, l'état d'une arête ne
    // serait lisible que par ceux qui voient les courbes.
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    await userEvent.click(
      within(pipeline).getByText("Les 4 enchaînements en toutes lettres"),
    );

    expect(
      within(pipeline).getByText("Schéma SQL → API CRUD — franchie"),
    ).toBeInTheDocument();
    expect(
      within(pipeline).getByText("API CRUD → Recette — en attente"),
    ).toBeInTheDocument();
  });

  it("dit qu'un relais est rompu plutôt que de le laisser en attente", async () => {
    // L'aval ne démarrera pas et se bloquera à son tour (#43) : le confondre avec
    // « en attente » ferait espérer une suite qui ne viendra pas.
    lecture.graphe = grapheDeReference({
      aretes: [{ de: "schema", vers: "api", etat: ARETE_ROMPUE }],
    });
    monter();

    const pipeline = await pipelineCharge();
    await userEvent.click(within(pipeline).getByText("Les 1 enchaînement en toutes lettres"));

    expect(within(pipeline).getByText("Schéma SQL → API CRUD — rompue")).toBeInTheDocument();
  });
});

describe("l'étape qui se coche, sous les yeux", () => {
  it("suit le graphe relu au battement suivant, sans rechargement", async () => {
    // Le graphe n'a pas d'événement à lui : il se recompose à la lecture, et
    // c'est le **pouls** du shell qui déclenche la relecture (`useGrapheRun`).
    lecture.graphe = grapheDeReference();
    const projet = projetFactice({ id: "prj-7f3a1c2b", nom: "Dépensio" });
    const { rerender } = monter();
    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByText("1/3")).toBeInTheDocument();

    lecture.graphe = grapheDeReference({
      noeuds: grapheDeReference().noeuds.map((noeud) =>
        noeud.id === "api"
          ? {
              ...noeud,
              etapes: [
                { libelle: "Écrire les routes", etat: ETAPE_FAITE },
                { libelle: "Sérialiseurs", etat: ETAPE_FAITE },
                { libelle: "Tests d'intégration", etat: ETAPE_EN_COURS },
              ],
            }
          : noeud,
      ),
    });
    // Le pouls du shell avance — un compteur, et non « le tableau a changé
    // d'identité » : la seconde formule marcherait aujourd'hui et cesserait sans
    // bruit le jour où un rechargement comparerait avant de poser son état.
    poserEtatGlobal({ executions: [runFactice({ run_id: RUN })], revision: 1 });
    rerender(
      <FournisseurEtatGlobal projet={projet}>
        <VueRun runId={RUN} />
      </FournisseurEtatGlobal>,
    );

    await waitFor(() =>
      expect(screen.getByRole("region", { name: "Pipeline du run" })).toHaveTextContent("2/3"),
    );
    expect(
      within(screen.getByRole("region", { name: "Pipeline du run" })).getByText(
        "Tests d'intégration",
      ),
    ).toBeInTheDocument();
  });
});

describe("ce qui attend un humain", () => {
  it("ne se lit plus « en cours », alors que c'est bien son compartiment", async () => {
    // Le troisième critère, et le défaut d'origine du chantier : le 2026-08-14,
    // une attente de décision est restée 53 minutes indiscernable d'un travail en
    // cours (#355).
    lecture.graphe = grapheDeReference();
    monter({ validations: [validationFactice({ tache_id: "api", statut: "en_attente" })] });

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getAllByText("Attente humaine").length).toBeGreaterThan(0);
    expect(within(pipeline).queryByText("En cours")).not.toBeInTheDocument();
  });

  it("porte le geste sur le nœud, et n'emmène plus nulle part", async () => {
    // ⚠ **Renversement de #1228.** Le nœud *menait* à `/validations` — « un
    // arbitrage se tranche sur l'écran qui montre de quoi trancher, pas dans une
    // boîte de 16 rem ». La boîte n'a toujours pas la place de le montrer ; le
    // panneau, si, et il s'ouvre sans quitter le graphe.
    lecture.graphe = grapheDeReference();
    monter({ validations: [validationFactice({ tache_id: "api", statut: "en_attente" })] });

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByRole("button", { name: "Trancher" })).toBeTruthy();
    expect(within(pipeline).queryByRole("link", { name: /Trancher/ })).toBeNull();
  });

  it("ne colore rien quand la validation a déjà été tranchée", async () => {
    lecture.graphe = grapheDeReference();
    monter({ validations: [validationFactice({ tache_id: "api", statut: "approuve" })] });

    const pipeline = await pipelineCharge();
    expect(within(pipeline).queryByText("Attente humaine")).not.toBeInTheDocument();
  });
});

describe("le cadrage sur la branche courante", () => {
  it("retire les branches sœurs de l'écran", async () => {
    // La réponse au « un graphe ne se lit pas s'il déborde » du ticket, et elle
    // ne consiste pas à tout montrer plus petit.
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    await userEvent.click(within(pipeline).getByRole("button", { name: /Branche courante/ }));

    expect(within(pipeline).getByText("API CRUD")).toBeInTheDocument();
    expect(within(pipeline).queryByText("UI liste")).not.toBeInTheDocument();
  });

  it("s'éteint quand il n'y a pas de branche à suivre", async () => {
    // Un run entièrement soldé : désigner un nœud au hasard vaudrait moins que de
    // tout montrer.
    lecture.graphe = grapheDeReference({
      noeuds: grapheDeReference().noeuds.map((noeud) => ({
        ...noeud,
        statut: "terminee",
        compartiment: "terminees",
      })),
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).getByRole("button", { name: /Branche courante/ })).toBeDisabled();
  });

  it("borne la légende à ce que le cadrage laisse voir", async () => {
    // Lister un état dont on vient soi-même de masquer les boîtes ferait chercher
    // ce qui n'est plus là.
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    await userEvent.click(within(pipeline).getByRole("button", { name: /Branche courante/ }));

    expect(within(pipeline).queryByText("Prête à partir")).not.toBeInTheDocument();
  });
});

describe("les deux notes de lecture, jamais confondues", () => {
  it("dit qu'un plan plat est un graphe, pas un vide", async () => {
    lecture.graphe = grapheFactice({
      run_id: RUN,
      noeuds: [
        noeudGrapheFactice({ id: "schema", titre: "Schéma SQL" }),
        noeudGrapheFactice({ id: "ui", titre: "UI liste" }),
      ],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(
      within(pipeline).getByText(/Aucune dépendance déclarée/),
    ).toBeInTheDocument();
  });

  it("dit qu'un plan inconnu n'est pas un plan sans dépendance", async () => {
    // Les deux se dessinent pareil ; ce qu'on a le droit d'en conclure ne l'est
    // pas. La première recouvre la seconde, donc elle l'emporte.
    lecture.graphe = grapheFactice({
      run_id: RUN,
      plan_connu: false,
      noeuds: [noeudGrapheFactice({ id: "schema", titre: "Schéma SQL" })],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(
      within(pipeline).getByText(/n'a pas publié son plan/),
    ).toBeInTheDocument();
    expect(
      within(pipeline).queryByText(/Aucune dépendance déclarée/),
    ).not.toBeInTheDocument();
  });
});

describe("quand le graphe n'a rien à montrer", () => {
  /**
   * ⚠ Le run de ces trois contrôles porte `nb_taches: 4` depuis #927, et ce n'est
   * pas un détail de fixture : un run en vol **sans aucune tâche** est désormais
   * un run qui **décompose** (G11), et il a sa phrase à lui — celle-là même que
   * le dernier contrôle vérifie. Sans ce compte, les deux premiers mesureraient
   * l'état d'à côté, et le troisième ne prouverait rien qui lui soit propre.
   */
  const runAvecPlan = () => ({
    executions: [runFactice({ run_id: RUN, nb_taches: 4 })],
  });

  it("nomme le vide sans désigner l'écran d'à côté", async () => {
    lecture.graphe = grapheFactice({ run_id: RUN });
    monter(runAvecPlan());

    expect(
      await screen.findByText(/cette vue se remplira dès qu'il publiera/),
    ).toBeInTheDocument();
  });

  it("dit son vide sans nommer aucune des deux vues", async () => {
    // La phrase est partagée avec le Kanban (#491) : un pipeline vide qui
    // promettrait de remplir « le tableau » désignerait l'écran d'à côté.
    lecture.graphe = null;
    monter(runAvecPlan());

    expect(
      await screen.findByText(/cette vue se remplira dès qu'il publiera/),
    ).toBeInTheDocument();
  });

  it("dit la décomposition en cours plutôt que « Aucune tâche » (#927)", async () => {
    // Le trou que le retex du 2026-09-11 mesure (G11) : pendant les quatre
    // premières minutes d'un run, l'orchestrateur écrit le plan et rien n'existe
    // — l'écran disait « Aucune tâche » pendant que le coût montait à 2,68 $.
    // `runFactice` rend exactement cet état : `en_cours`, `nb_taches: 0`.
    lecture.graphe = grapheFactice({ run_id: RUN });
    monter();

    expect(
      await screen.findByText(/Décomposition en cours/),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/cette vue se remplira dès qu'il publiera/),
    ).not.toBeInTheDocument();
  });
});

/* ==================================================================== *
 * ④ Les flèches se lisent, et ne passent sous aucune carte (#1297)
 * ==================================================================== */

/**
 * La forme du run `3fe501fc0878` que le retour d'expérience du 2026-09-24 a
 * capturée : une chaîne de trois niveaux, et une dépendance **redondante** du
 * premier au troisième — celle qui « semblait venir d'ailleurs », tracée d'une
 * traite sous la carte du milieu.
 *
 *     contenu ──▶ maquette ──▶ integration
 *        └──────────(redondante)──────▲
 */
function grapheRedondant(): GrapheRun {
  return grapheFactice({
    run_id: RUN,
    noeuds: [
      noeudGrapheFactice({
        id: "contenu",
        titre: "Contenu produit",
        niveau: 0,
        dependants: ["maquette", "integration"],
        statut: "terminee",
        compartiment: "terminees",
      }),
      noeudGrapheFactice({
        id: "maquette",
        titre: "Maquette des sections",
        niveau: 1,
        dependances: ["contenu"],
        dependants: ["integration"],
        statut: "terminee",
        compartiment: "terminees",
      }),
      noeudGrapheFactice({
        id: "integration",
        titre: "Intégration front",
        niveau: 2,
        dependances: ["maquette", "contenu"],
      }),
    ],
    aretes: [
      { de: "contenu", vers: "maquette", etat: ARETE_FRANCHIE, redondante: false, via: [] },
      { de: "maquette", vers: "integration", etat: ARETE_FRANCHIE, redondante: false, via: [] },
      {
        de: "contenu",
        vers: "integration",
        etat: ARETE_FRANCHIE,
        redondante: true,
        via: ["maquette"],
      },
    ],
  });
}

/**
 * Une géométrie posée sur jsdom, qui n'en calcule aucune : chaque carte (le
 * `<li>` d'une colonne « Niveau n ») reçoit la boîte qu'aurait sa place — une
 * colonne tous les 320 px, une carte tous les 200 px, 256 × 160 —, et tout le
 * reste, la toile comprise, l'origine. Assez pour que chaque flèche ait un tracé,
 * donc une cible à survoler et à focaliser ; la géométrie **réelle** se mesure au
 * banc de mise en page, jamais ici.
 */
function poserUneGeometrie() {
  return vi
    .spyOn(Element.prototype, "getBoundingClientRect")
    .mockImplementation(function (this: Element) {
      const colonne =
        this.tagName === "LI" ? this.closest("ol[aria-label^='Niveau ']") : null;
      const [x, y, largeur, hauteur] =
        colonne === null
          ? [0, 0, 0, 0]
          : [
              (Number(colonne.getAttribute("aria-label")?.slice("Niveau ".length)) - 1) * 320,
              [...colonne.children].indexOf(this) * 200,
              256,
              160,
            ];
      return {
        x,
        y,
        left: x,
        top: y,
        width: largeur,
        height: hauteur,
        right: x + largeur,
        bottom: y + hauteur,
        toJSON: () => ({}),
      } as DOMRect;
    });
}

/** Les cibles des flèches — une par dépendance dessinée, nommée par son lien. */
async function ciblesDesFleches(pipeline: HTMLElement) {
  return waitFor(() => {
    const cibles = within(pipeline).getAllByRole("img", { name: /attend le livrable de/ });
    expect(cibles.length).toBeGreaterThan(0);
    return cibles;
  });
}

/** La ligne sous le dessin qui nomme la flèche regardée — ou, au repos, invite à en regarder une. */
const ligneDuLien = (pipeline: HTMLElement) =>
  pipeline.querySelector("[data-lien-nomme]") as HTMLElement;

/**
 * Les flèches dessinées **une à une**, dans l'ordre des arêtes — celles qu'aucun
 * tronc ne porte, et, d'un tronc, celles qu'on regarde (#1393).
 */
const traces = (pipeline: HTMLElement) =>
  [...pipeline.querySelectorAll("svg > g[aria-hidden='true'] > path[data-fleche-dessinee]")] as SVGPathElement[];

/** Les troncs dessinés (#1393) — dans le groupe masqué aux lecteurs d'écran. */
const troncsDessines = (pipeline: HTMLElement) =>
  [...pipeline.querySelectorAll("svg > g[aria-hidden='true'] > g[data-tronc]")] as SVGGElement[];

describe("la légende des flèches (#1297)", () => {
  it("dit ce qu'est une flèche et une colonne, au-dessus du dessin", async () => {
    // Le retour d'expérience : « les flèches désignent-elles un lien logique ?
    // une dépendance ? une possibilité de parallélisme ? ». La variante retenue
    // le dit **avant** le dessin, comme GitLab au-dessus de son graphe.
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const cle = within(pipeline).getByText("Une flèche est une dépendance").parentElement;
    expect(cle).toHaveTextContent(
      "Une flèche est une dépendance : la tâche où elle arrive attend le livrable de celle d'où elle part.",
    );
    expect(cle).toHaveTextContent("Une colonne : des tâches qui peuvent tourner de front.");
    const niveau1 = within(pipeline).getByRole("list", { name: "Niveau 1" });
    expect(
      (cle as HTMLElement).compareDocumentPosition(niveau1) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("nomme les trois états d'une flèche, même ceux que le graphe ne montre pas encore", async () => {
    // Le graphe de référence n'a aucun relais rompu : savoir ce que voudra dire le
    // rose avant qu'il n'apparaisse est justement la question.
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const etats = within(pipeline).getByRole("list", { name: "Les états d'une flèche" });
    expect(within(etats).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "franchie : le livrable est rendu",
      "en attente : pas encore rendu",
      "rompue : l'amont a échoué, l'aval ne partira pas",
    ]);
  });

  it("se tait sur un graphe plat, qui n'a aucune flèche à expliquer", async () => {
    lecture.graphe = grapheFactice({
      run_id: RUN,
      noeuds: [
        noeudGrapheFactice({ id: "schema", titre: "Schéma SQL" }),
        noeudGrapheFactice({ id: "ui", titre: "UI liste" }),
      ],
    });
    monter();

    const pipeline = await pipelineCharge();
    expect(within(pipeline).queryByText("Une flèche est une dépendance")).not.toBeInTheDocument();
    expect(within(pipeline).queryByText(/Survolez une flèche/)).not.toBeInTheDocument();
  });

  it("ne dit ce que le dessin tait qu'avec une dépendance redondante dans le plan (#1393)", async () => {
    // Un dessin qui retire sans le dire ferait croire à un plan plus simple.
    lecture.graphe = grapheDeReference();
    const { unmount } = monter();
    let pipeline = await pipelineCharge();
    expect(within(pipeline).queryByText(/Seules les dépendances directes/)).not.toBeInTheDocument();
    unmount();

    lecture.graphe = grapheRedondant();
    monter();
    await screen.findByText("Contenu produit");
    pipeline = screen.getByRole("region", { name: "Pipeline du run" });
    expect(
      within(pipeline).getByText(
        "Seules les dépendances directes sont dessinées : 1 autre, déjà impliquée par une chaîne, se lit en toutes lettres sous le dessin.",
      ),
    ).toBeInTheDocument();
  });

  it("ne dit ce qu'est un tronc qu'avec un tronc à l'écran, sur sa propre ligne (#1393)", async () => {
    // Une chaîne n'a aucun éventail : rien à expliquer.
    lecture.graphe = grapheRedondant();
    const { unmount } = monter();
    await screen.findByText("Contenu produit");
    let pipeline = screen.getByRole("region", { name: "Pipeline du run" });
    expect(within(pipeline).queryByText("Un tronc")).not.toBeInTheDocument();
    unmount();

    // Le losange de référence : un éventail vers les deux branches, un autre
    // vers la recette.
    lecture.graphe = grapheDeReference();
    monter();
    pipeline = await pipelineCharge();
    const ligne = within(pipeline).getByText("Un tronc").parentElement;
    expect(ligne).toHaveTextContent(
      /^Un tronc : chaque tâche qui y entre est attendue par chacune de celles qu'il dessert\.$/,
    );
  });
});

describe("une flèche qu'on regarde se nomme (#1297)", () => {
  let geometrie: ReturnType<typeof poserUneGeometrie>;
  beforeEach(() => {
    geometrie = poserUneGeometrie();
  });
  afterEach(() => {
    geometrie.mockRestore();
  });

  it("donne à chaque flèche une cible atteignable au clavier, nommée par son lien", async () => {
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const cibles = await ciblesDesFleches(pipeline);
    expect(cibles.map((cible) => cible.getAttribute("aria-label"))).toEqual([
      "API CRUD attend le livrable de Schéma SQL — franchie",
      "UI liste attend le livrable de Schéma SQL — franchie",
      "Recette attend le livrable de API CRUD — en attente",
      "Recette attend le livrable de UI liste — en attente",
    ]);
    for (const cible of cibles) expect(cible).toHaveAttribute("tabindex", "0");
    // Le tracé visible, lui, reste muet : « en toutes lettres » est l'alternative.
    // Au repos, les quatre flèches du losange sont portées par deux troncs
    // (#1393) — l'éventail du schéma, celui de la recette.
    expect(troncsDessines(pipeline)).toHaveLength(2);
    expect(traces(pipeline)).toHaveLength(0);
    expect(pipeline.querySelector("svg > g[aria-hidden='true']")).not.toBeNull();
  });

  it("nomme sous le dessin la flèche survolée, l'allume seule et estompe le reste", async () => {
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const [, versUi] = await ciblesDesFleches(pipeline);
    expect(within(pipeline).getByText(/Survolez une flèche/)).toBeInTheDocument();

    await userEvent.hover(versUi);

    expect(ligneDuLien(pipeline)).toHaveTextContent(
      /^UI liste attend le livrable de Schéma SQL — franchie$/,
    );
    // D'un tronc, seule la flèche regardée se redessine, par son propre tracé :
    // jamais le tronc entier, qui recule avec tout le reste (#1393).
    const [versUiTrace] = traces(pipeline);
    expect(traces(pipeline).map((trace) => trace.dataset.flecheDessinee)).toEqual(["schema→ui"]);
    expect(versUiTrace).toHaveClass("opacity-100");
    expect(versUiTrace).toHaveAttribute("stroke-width", "2.5");
    for (const tronc of troncsDessines(pipeline)) expect(tronc).toHaveClass("opacity-20");

    await userEvent.unhover(versUi);
    expect(ligneDuLien(pipeline)).toHaveTextContent(/^Survolez une flèche/);
    expect(traces(pipeline)).toHaveLength(0);
    for (const tronc of troncsDessines(pipeline)) expect(tronc).toHaveClass("opacity-100");
  });

  it("détache les deux tâches et l'état des mots de liaison", async () => {
    // Un titre de tâche commence souvent par un verbe : d'une seule graisse, on
    // ne voyait pas où finit une tâche et où commence l'autre (regard neuf, #1297).
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const [, versUi] = await ciblesDesFleches(pipeline);
    await userEvent.hover(versUi);

    const ligne = ligneDuLien(pipeline);
    for (const relief of ["UI liste", "Schéma SQL", "franchie"]) {
      expect(within(ligne).getByText(relief)).toHaveClass("font-medium");
    }
    expect(within(ligne).getByText(/attend le livrable de/)).not.toHaveClass("font-medium");
  });

  it("ne cache aucune cible aux lecteurs d'écran, et donne à chacune un rôle et un nom", async () => {
    // Deux fautes axe `serious` que ces cibles rendraient possibles : un élément
    // focalisable sous `aria-hidden` (`aria-hidden-focus`) et un `aria-label` sur
    // un élément SVG sans rôle (`aria-prohibited-attr`). ⚠ axe ne les voit pas
    // ici : sous jsdom, sans géométrie, il ne tient pas ces tracés pour
    // focalisables — mesuré en remettant `aria-hidden` sur tout le `<svg>`, que
    // l'audit laissait passer. D'où le contrôle direct de leurs deux conditions.
    lecture.graphe = grapheRedondant();
    monter();
    await screen.findByText("Contenu produit");
    const pipeline = screen.getByRole("region", { name: "Pipeline du run" });
    // Deux cibles : la redondante n'est plus dessinée, donc n'en a pas (#1393).
    await waitFor(() =>
      expect(pipeline.querySelectorAll("path[tabindex='0']")).toHaveLength(2),
    );

    for (const cible of pipeline.querySelectorAll("path[tabindex='0']")) {
      expect(cible.closest("[aria-hidden='true']")).toBeNull();
      expect(cible).toHaveAttribute("role", "img");
      expect(cible.getAttribute("aria-label")).toMatch(/attend le livrable de/);
    }
  });

  it("nomme la flèche focalisée au clavier, et se tait sur Échap", async () => {
    lecture.graphe = grapheDeReference();
    monter();

    const pipeline = await pipelineCharge();
    const [, , apiVersRecette] = await ciblesDesFleches(pipeline);
    act(() => apiVersRecette.focus());

    expect(ligneDuLien(pipeline)).toHaveTextContent(
      /^Recette attend le livrable de API CRUD — en attente$/,
    );

    await userEvent.keyboard("{Escape}");
    expect(ligneDuLien(pipeline)).toHaveTextContent(/^Survolez une flèche/);
  });
});

/**
 * Une dépendance redondante n'est plus dessinée (#1393). ⚠ Renversement de #1297,
 * qui la pâlissait au repos (« une redondante se dit, elle ne se retire pas ») :
 * sur le plan de p5, les pâlies restaient un écheveau. Elle reste **dite** — dans
 * « en toutes lettres », avec la chaîne qui l'implique —, et c'est ce qui tient
 * l'exemption d'accessibilité #537.
 */
describe("une dépendance redondante n'est plus dessinée (#1393)", () => {
  let geometrie: ReturnType<typeof poserUneGeometrie>;
  beforeEach(() => {
    geometrie = poserUneGeometrie();
  });
  afterEach(() => {
    geometrie.mockRestore();
  });

  it("n'a ni tracé ni cible, et la chaîne qui l'implique reste dessinée", async () => {
    lecture.graphe = grapheRedondant();
    monter();
    await screen.findByText("Contenu produit");
    const pipeline = screen.getByRole("region", { name: "Pipeline du run" });
    const cibles = await ciblesDesFleches(pipeline);

    expect(cibles.map((cible) => cible.getAttribute("aria-label"))).toEqual([
      "Maquette des sections attend le livrable de Contenu produit — franchie",
      "Intégration front attend le livrable de Maquette des sections — franchie",
    ]);
    expect(traces(pipeline).map((trace) => trace.dataset.flecheDessinee)).toEqual([
      "contenu→maquette",
      "maquette→integration",
    ]);
  });

  it("reste nommée en toutes lettres, avec la chaîne qui l'implique", async () => {
    // Le graphe reste une alternative textuelle (#537) : « en toutes lettres »
    // garde **toutes** les dépendances déclarées, celles que le dessin tait comprises.
    lecture.graphe = grapheRedondant();
    monter();
    await screen.findByText("Contenu produit");
    const pipeline = screen.getByRole("region", { name: "Pipeline du run" });

    await userEvent.click(within(pipeline).getByText("Les 3 enchaînements en toutes lettres"));

    expect(
      within(pipeline).getByText(
        "Contenu produit → Intégration front — franchie · non dessinée, déjà impliquée par la chaîne via Maquette des sections",
      ),
    ).toBeInTheDocument();
    expect(
      within(pipeline).getByText("Contenu produit → Maquette des sections — franchie"),
    ).toBeInTheDocument();
  });
});

/**
 * Le plan de p5 tel que le moteur l'a publié (run `da0a8ae6f1b2`, 2026-10-01) :
 * neuf tâches, **dix-huit** enchaînements dont **cinq** redondants — le socle vers
 * chaque page, alors que la charte dépend déjà du socle. C'est le plan que la
 * personne a jugé illisible (« les flèches créent un bordel dans l'affichage »).
 * Les `redondante`/`via` sont ceux que `graphe.py` sert pour ce plan
 * (`tests/test_graphe_run.py`).
 *
 *     socle ─┬─▶ charte ──▶ 5 pages ──▶ tests
 *            └─▶ recettes ─────────────────▲
 */
const PAGES_P5 = [
  ["page-accueil", "Réaliser la page d'accueil"],
  ["page-catalogue", "Réaliser le catalogue avec recherche et filtres"],
  ["page-fiche", "Réaliser la fiche recette avec ajustement des portions"],
  ["mode-cuisine", "Réaliser le mode cuisine étape par étape"],
  ["page-favoris", "Réaliser la page des favoris"],
] as const;

function grapheDeP5(): GrapheRun {
  const directe = (de: string, vers: string) => ({
    de,
    vers,
    etat: ARETE_ATTENDUE,
    redondante: false,
    via: [] as string[],
  });
  return grapheFactice({
    run_id: RUN,
    noeuds: [
      noeudGrapheFactice({
        id: "socle-nextjs",
        titre: "Mettre en place le socle Next.js, le modèle de recette et la logique partagée",
        niveau: 0,
        dependants: ["charte-composants", "recettes-demo", ...PAGES_P5.map(([id]) => id)],
        statut: "en_cours",
        compartiment: "en_cours",
      }),
      noeudGrapheFactice({
        id: "charte-composants",
        titre: "Définir la charte, le système d'animation et la carte de recette",
        niveau: 1,
        dependances: ["socle-nextjs"],
        dependants: PAGES_P5.map(([id]) => id),
      }),
      noeudGrapheFactice({
        id: "recettes-demo",
        titre: "Constituer le jeu de recettes de démonstration et leurs photos",
        niveau: 1,
        rang: 1,
        dependances: ["socle-nextjs"],
        dependants: ["tests-recette"],
      }),
      ...PAGES_P5.map(([id, titre], rang) =>
        noeudGrapheFactice({
          id,
          titre,
          niveau: 2,
          rang,
          dependances: ["socle-nextjs", "charte-composants"],
          dependants: ["tests-recette"],
        }),
      ),
      noeudGrapheFactice({
        id: "tests-recette",
        titre: "Tester l'application et vérifier les critères d'acceptation",
        niveau: 3,
        dependances: ["recettes-demo", ...PAGES_P5.map(([id]) => id)],
      }),
    ],
    aretes: [
      directe("socle-nextjs", "charte-composants"),
      directe("socle-nextjs", "recettes-demo"),
      ...PAGES_P5.flatMap(([id]) => [
        { ...directe("socle-nextjs", id), redondante: true, via: ["charte-composants"] },
        directe("charte-composants", id),
      ]),
      directe("recettes-demo", "tests-recette"),
      ...PAGES_P5.map(([id]) => directe(id, "tests-recette")),
    ],
  });
}

describe("le plan de p5 se lit d'un coup d'œil (#1393)", () => {
  let geometrie: ReturnType<typeof poserUneGeometrie>;
  beforeEach(() => {
    geometrie = poserUneGeometrie();
  });
  afterEach(() => {
    geometrie.mockRestore();
  });

  const monterP5 = async () => {
    lecture.graphe = grapheDeP5();
    monter();
    await screen.findByText(PAGES_P5[2][1]);
    return screen.getByRole("region", { name: "Pipeline du run" });
  };

  it("ne dessine que ses 13 dépendances directes, et dit les 5 qu'il tait", async () => {
    // Premier critère : d'environ vingt flèches à la douzaine qui porte
    // l'information. Le plan en déclare 18 ; le dessin en porte 13, une cible
    // chacune.
    const pipeline = await monterP5();
    expect(within(pipeline).getByText(/9 tâches · 18 enchaînements · 4 niveaux/)).toBeInTheDocument();
    const cibles = await ciblesDesFleches(pipeline);
    expect(cibles).toHaveLength(13);
    expect(cibles.some((cible) => /de Mettre en place le socle/.test(cible.getAttribute("aria-label") ?? "")))
      .toBe(true);
    expect(
      cibles.filter((cible) =>
        /^Réaliser .* attend le livrable de Mettre en place le socle/.test(cible.getAttribute("aria-label") ?? ""),
      ),
    ).toHaveLength(0);
    expect(
      within(pipeline).getByText(
        "Seules les dépendances directes sont dessinées : 5 autres, déjà impliquées par une chaîne, se lisent en toutes lettres sous le dessin.",
      ),
    ).toBeInTheDocument();
  });

  it("garde ses 18 enchaînements en toutes lettres, chaque implicite avec sa chaîne", async () => {
    // Deuxième critère : l'alternative textuelle tient, donc l'exemption #537.
    const pipeline = await monterP5();
    await userEvent.click(within(pipeline).getByText("Les 18 enchaînements en toutes lettres"));
    const liste = within(pipeline).getByText("Les 18 enchaînements en toutes lettres")
      .nextElementSibling as HTMLElement;
    const lignes = within(liste).getAllByRole("listitem").map((li) => li.textContent);
    expect(lignes).toHaveLength(18);
    expect(lignes.filter((ligne) => ligne?.includes("non dessinée"))).toEqual(
      PAGES_P5.map(
        ([, titre]) =>
          `Mettre en place le socle Next.js, le modèle de recette et la logique partagée → ${titre} — en attente · non dessinée, déjà impliquée par la chaîne via Définir la charte, le système d'animation et la carte de recette`,
      ),
    );
  });

  it("porte ses éventails en troncs, et la flèche qui saute une colonne une à une", async () => {
    // Le socle vers la charte et les recettes, la charte vers les cinq pages,
    // les cinq pages vers les tests : trois troncs. Les recettes, qui ne servent
    // que les tests, sautent la colonne des pages par un couloir.
    const pipeline = await monterP5();
    await ciblesDesFleches(pipeline);
    expect(troncsDessines(pipeline).map((tronc) => tronc.dataset.tronc)).toEqual([
      "0|socle-nextjs→charte-composants,recettes-demo",
      "1|charte-composants→page-accueil,page-catalogue,page-fiche,mode-cuisine,page-favoris",
      "2|page-accueil,page-catalogue,page-fiche,mode-cuisine,page-favoris→tests-recette",
    ]);
    expect(traces(pipeline).map((trace) => trace.dataset.flecheDessinee)).toEqual([
      "recettes-demo→tests-recette",
    ]);
  });

  it("survoler une tâche n'allume que ses flèches, jamais le tronc entier", async () => {
    // La réserve du regard neuf sur la variante retenue : allumer tout le tronc
    // de la charte au survol de la fiche ne dirait plus lesquels sont les siens.
    const pipeline = await monterP5();
    await ciblesDesFleches(pipeline);

    await userEvent.hover(within(pipeline).getByText(PAGES_P5[2][1]));

    expect(traces(pipeline).map((trace) => trace.dataset.flecheDessinee)).toEqual([
      "recettes-demo→tests-recette",
      "charte-composants→page-fiche",
      "page-fiche→tests-recette",
    ]);
    const [recettes, ...siennes] = traces(pipeline);
    expect(recettes).toHaveClass("opacity-20");
    for (const trace of siennes) {
      expect(trace).toHaveClass("opacity-100");
      expect(trace).toHaveAttribute("stroke-width", "2.5");
    }
    for (const tronc of troncsDessines(pipeline)) expect(tronc).toHaveClass("opacity-20");
  });
});

/* -------------------------------------------------------------------- *
 * Les troncs, hors rendu (#1393)
 * -------------------------------------------------------------------- */

describe("un éventail exact partage un tronc (#1393)", () => {
  const lien = (de: string, vers: string) => ({ de, vers, etat: ARETE_ATTENDUE });

  it("regroupe des sources qui servent exactement les mêmes cibles", () => {
    const troncs = troncsDesEventails(
      [lien("a", "x"), lien("a", "y"), lien("b", "x"), lien("b", "y")],
      [["a", "b"], ["x", "y"]],
    );
    expect(troncs.map(({ cle, sources, cibles }) => ({ cle, sources, cibles }))).toEqual([
      { cle: "0|a,b→x,y", sources: ["a", "b"], cibles: ["x", "y"] },
    ]);
    expect(troncs[0].aretes).toHaveLength(4);
  });

  it("laisse en courbes un recouvrement partiel, qu'un tronc ferait lire de travers", () => {
    // a → {x, y} et b → {y, z} : un trait commun ferait lire « a attend… z ».
    expect(
      troncsDesEventails(
        [lien("a", "x"), lien("a", "y"), lien("b", "y"), lien("b", "z")],
        [["a", "b"], ["x", "y", "z"]],
      ),
    ).toEqual([]);
    // a → {x, y}, et y attend aussi b : l'éventail de a n'est pas exact.
    expect(
      troncsDesEventails(
        [lien("a", "x"), lien("a", "y"), lien("b", "y")],
        [["a", "b"], ["x", "y"]],
      ),
    ).toEqual([]);
  });

  it("ne fait pas de tronc d'une flèche seule, ni d'une flèche qui saute une colonne", () => {
    expect(troncsDesEventails([lien("a", "b")], [["a"], ["b"]])).toEqual([]);
    expect(
      troncsDesEventails(
        [lien("a", "c"), lien("a", "d"), lien("b", "c")],
        [["a"], ["b"], ["c", "d"]],
      ),
    ).toEqual([]);
  });

  /** Une carte de 256 × 160 à la colonne `c` et au rang `r` — le pas de la vue. */
  const carte = (c: number, r: number): Rect => ({ x: c * 320, y: r * 200, largeur: 256, hauteur: 160 });

  it("vit dans la gouttière, et la flèche qu'on regarde n'y touche aucune carte", () => {
    const colonnes = [["a"], ["x", "y", "z"]];
    const boites = new Map([
      ["a", carte(0, 0)],
      ["x", carte(1, 0)],
      ["y", carte(1, 1)],
      ["z", carte(1, 2)],
    ]);
    const [tronc] = troncsDesEventails([lien("a", "x"), lien("a", "y"), lien("a", "z")], colonnes);
    const trace = tracerTroncs([tronc], colonnes, boites).get(tronc.cle);
    expect(trace?.x).toBe(288);
    expect(trace?.morceaux).toEqual(["M 288 80 V 480"]);
    expect(trace?.arrivees.map(({ d }) => d)).toEqual([
      "M 288 80 H 320",
      "M 288 280 H 320",
      "M 288 480 H 320",
    ]);

    const seule = tracerDansTronc("a", "z", 288, boites);
    const dedans = (p: { x: number; y: number }, r: Rect) =>
      p.x > r.x + 0.5 && p.x < r.x + r.largeur - 0.5 && p.y > r.y + 0.5 && p.y < r.y + r.hauteur - 0.5;
    const points = pointsDuTrace(seule!, 48);
    expect([...boites.values()].filter((r) => points.some((p) => dedans(p, r)))).toEqual([]);
    expect(seule?.d).toBe("M 256 80 L 288 80 L 288 480 L 320 480");
  });

  it("s'interrompt sous une flèche qui l'enjambe sans y entrer", () => {
    // La réserve du regard neuf : une ligne qui traverse un tronc à angle droit
    // ne disait pas qu'elle n'y entrait pas.
    const colonnes = [["a"], ["x", "y", "z"]];
    const boites = new Map([
      ["a", carte(0, 0)],
      ["x", carte(1, 0)],
      ["y", carte(1, 1)],
      ["z", carte(1, 2)],
    ]);
    const [tronc] = troncsDesEventails([lien("a", "x"), lien("a", "y"), lien("a", "z")], colonnes);
    const enjambee = {
      segments: [{ forme: "ligne" as const, de: { x: 256, y: 380 }, vers: { x: 320, y: 380 } }],
      d: "M 256 380 L 320 380",
      bas: 380,
    };
    const trace = tracerTroncs([tronc], colonnes, boites, [enjambee]).get(tronc.cle);
    expect(trace?.morceaux).toEqual([
      `M 288 80 V ${380 - DEMI_ENJAMBEE}`,
      `M 288 ${380 + DEMI_ENJAMBEE} V 480`,
    ]);
  });
});

describe("le tracé d'une flèche ne passe sous aucune carte (#1297)", () => {
  /** Une carte de 256 × 160 à la colonne `c` et au rang `r` — le pas de la vue. */
  const carte = (c: number, r: number, hauteur = 160): Rect => ({
    x: c * 320,
    y: r * 200,
    largeur: 256,
    hauteur,
  });

  /** Un point strictement **dans** une carte — son bord, où la flèche part et arrive, n'en est pas. */
  const dedans = (p: { x: number; y: number }, r: Rect) =>
    p.x > r.x + 0.5 && p.x < r.x + r.largeur - 0.5 && p.y > r.y + 0.5 && p.y < r.y + r.hauteur - 0.5;

  function carteTraversee(
    de: string,
    vers: string,
    colonnes: string[][],
    boites: Map<string, Rect>,
  ): string[] {
    const trace = tracerArete(de, vers, colonnes, boites);
    expect(trace).not.toBeNull();
    const points = pointsDuTrace(trace!, 48);
    return [...boites].filter(([, r]) => points.some((p) => dedans(p, r))).map(([id]) => id);
  }

  it("relie deux colonnes voisines d'une seule courbe, dans leur gouttière", () => {
    const boites = new Map([
      ["a", carte(0, 0)],
      ["b", carte(1, 0)],
    ]);
    const trace = tracerArete("a", "b", [["a"], ["b"]], boites);

    expect(trace?.segments.map((s) => s.forme)).toEqual(["courbe"]);
    expect(trace?.d).toBe("M 256 80 C 288 80, 288 80, 320 80");
  });

  it("contourne la carte du milieu — la flèche de 3fe501fc0878", () => {
    // Tracée d'une traite, elle passait à y = 80 d'un bout à l'autre, donc sous
    // « maquette ». Elle doit maintenant passer dessous, par le couloir libre.
    const boites = new Map([
      ["contenu", carte(0, 0)],
      ["maquette", carte(1, 0)],
      ["integration", carte(2, 0)],
    ]);
    const colonnes = [["contenu"], ["maquette"], ["integration"]];

    expect(carteTraversee("contenu", "integration", colonnes, boites)).toEqual([]);
    const trace = tracerArete("contenu", "integration", colonnes, boites);
    expect(trace?.segments.map((s) => s.forme)).toEqual(["courbe", "ligne", "courbe"]);
    // Le couloir sous la dernière carte de la colonne sautée.
    expect(trace?.bas).toBe(160 + ECART_COULOIR);
  });

  it("passe entre deux cartes quand l'intervalle est le couloir le plus direct", () => {
    // Départ et arrivée à la hauteur de l'intervalle : passer dessous serait un
    // détour ; passer d'une traite, traverser une carte.
    const boites = new Map([
      ["a", carte(0, 0, 360)],
      ["m1", carte(1, 0)],
      ["m2", carte(1, 1)],
      ["b", carte(2, 0, 360)],
    ]);
    const colonnes = [["a"], ["m1", "m2"], ["b"]];

    expect(carteTraversee("a", "b", colonnes, boites)).toEqual([]);
    const ligne = tracerArete("a", "b", colonnes, boites)?.segments[1];
    expect(ligne?.forme).toBe("ligne");
    expect(ligne?.de.y).toBe(180);
  });

  it("franchit plusieurs colonnes de suite sans en toucher une", () => {
    // Un plan large : trois colonnes sautées, des hauteurs inégales, et une arête
    // qui part du bas pour arriver en haut.
    const boites = new Map([
      ["a0", carte(0, 0)],
      ["a1", carte(0, 1)],
      ["b0", carte(1, 0, 120)],
      ["b1", carte(1, 1, 200)],
      ["c0", carte(2, 0)],
      ["d0", carte(3, 0, 100)],
      ["d1", carte(3, 1)],
      ["d2", carte(3, 2)],
      ["e0", carte(4, 0)],
    ]);
    const colonnes = [["a0", "a1"], ["b0", "b1"], ["c0"], ["d0", "d1", "d2"], ["e0"]];

    expect(carteTraversee("a1", "e0", colonnes, boites)).toEqual([]);
    expect(carteTraversee("a0", "e0", colonnes, boites)).toEqual([]);
  });

  it("ne trace rien tant que les boîtes ne sont pas mesurées", () => {
    // Un tracé vers (0,0) traverserait le dessin le temps d'une image.
    const boites = new Map([["a", carte(0, 0)]]);
    expect(tracerArete("a", "b", [["a"], ["b"]], boites)).toBeNull();
    expect(
      tracerArete("a", "b", [["a"], ["b"]], new Map([...boites, ["b", { x: 0, y: 0, largeur: 0, hauteur: 0 }]])),
    ).toBeNull();
  });

  it("fait passer côte à côte deux flèches qui choisissent le même couloir (#1393)", () => {
    // Sur le plan de p5 rejoué, « Couvrir par des tests → Intégrer » et
    // « Produire les illustrations → Intégrer » prenaient le même intervalle de
    // la colonne des pages et s'y superposaient : un seul trait pour deux liens
    // (réserve du regard neuf, défaut antérieur au ticket).
    const boites = new Map([
      ["a", carte(0, 0, 360)],
      ["b", carte(0, 2, 360)],
      ["m1", carte(1, 0)],
      ["m2", carte(1, 1)],
      ["c", carte(2, 0, 360)],
    ]);
    const colonnes = [["a", "b"], ["m1", "m2"], ["c"]];
    const couloir = (trace: ReturnType<typeof tracerArete>) => trace?.segments[1].de.y;

    // Sans registre, chaque tracé se calcule seul : le même couloir.
    expect(couloir(tracerArete("a", "c", colonnes, boites))).toBe(180);
    expect(couloir(tracerArete("a", "c", colonnes, boites))).toBe(180);

    const voies = new Map<string, number>();
    const premiere = tracerArete("a", "c", colonnes, boites, voies);
    const seconde = tracerArete("a", "c", colonnes, boites, voies);
    expect(couloir(premiere)).toBe(180);
    expect(couloir(seconde)).toBe(180 + ECART_VOIE);
    for (const trace of [premiere, seconde]) {
      expect(carteTraversee("a", "c", colonnes, boites)).toEqual([]);
      expect(trace).not.toBeNull();
    }
  });
});
