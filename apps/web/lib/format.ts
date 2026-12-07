/** Formatages partagés de l'UI : coûts, heures, libellés de statut. */

import {
  CAUSE_ANNULATION,
  CAUSE_EXTINCTION,
  CAUSE_HOTE_NON_DEMARRE,
  CAUSE_LIMITE_USAGE,
  CAUSE_PLAFOND_COUT,
  CAUSE_PLAFOND_TOURS,
  CAUSE_TACHES_EN_ECHEC,
  EXECUTION_ANNULEE,
  EXECUTION_ECHEC,
  EXECUTION_EN_ATTENTE_ARBITRAGE,
  EXECUTION_EN_ATTENTE_BRIEF,
  EXECUTION_EN_ATTENTE_PLAFOND,
  EXECUTION_EN_ATTENTE_REPONSES,
  EXECUTION_EN_COURS,
  EXECUTION_TERMINEE,
} from "./types";

/**
 * Les montants se lisent à **deux décimales** (#247) : c'est la précision d'un
 * relevé de dépense. Quatre décimales rendaient « 1,2345 $US » partout — tuile
 * Dépense, cartes du Kanban, Coûts & analytics, répartition par agent —, un
 * chiffre qu'on déchiffre au lieu de le lire.
 *
 * Ce module est la **source unique** du rendu des montants : un composant qui
 * reformate dans son coin fait diverger l'écran de lui-même.
 */
const FORMAT_COUT = new Intl.NumberFormat("fr-FR", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/**
 * Le plus petit montant que deux décimales savent écrire. En dessous de sa
 * moitié, l'arrondi rendrait « 0,00 $US » — indiscernable d'une dépense nulle,
 * alors que le cas est **courant** sur un fournisseur local (#113), où un appel
 * coûte quelques dix-millièmes de dollar.
 */
const CENTIME = 0.01;

/**
 * Un coût en dollars, ou « — » si aucun coût n'a été rapporté (inconnu ≠ nul).
 *
 * Trois cas distincts, et c'est le point : « — » (rien n'a été rapporté),
 * « 0,00 $US » (zéro rapporté, une vraie mesure) et « < 0,01 $US » (une dépense
 * réelle mais trop petite pour ce format). Les confondre ferait passer un
 * fournisseur bon marché pour un fournisseur gratuit.
 */
export function formatCout(cout: number | null): string {
  if (cout === null) return "—";
  if (cout > 0 && cout < CENTIME / 2) return `< ${FORMAT_COUT.format(CENTIME)}`;
  return FORMAT_COUT.format(cout);
}

/** Le nombre seul, au format des montants — pour une borne dont l'unité suit. */
const FORMAT_MONTANT = new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/**
 * Une **fourchette estimée** de dépense : « ≈ 2,22 à 5,46 $US » — l'unité une
 * fois, à la fin (#1182).
 *
 * Née de la relecture des variantes de #1182 : écrite « ≈ 2,22 $US à 5,46 $US »,
 * la fourchette se tronquait dans sa tuile (« 5,46… »), et c'est précisément le
 * chiffre qui répond à « que coûtera la fin » qui disparaissait. Le « ≈ » dit
 * l'estimation, la fourchette dit qu'elle n'est pas un montant — les deux
 * restent, seul le « $US » répété part.
 */
export function formatFourchetteCout(bas: number, haut: number): string {
  return `≈ ${FORMAT_MONTANT.format(bas)} à ${FORMAT_COUT.format(haut)}`;
}

/** Le qualificatif d'un montant qui ne couvre pas tout ce qui a été consommé (#1280). */
export const MENTION_COUT_PARTIEL = "coût partiel";

/** Ce qu'on lit à la place de « — » quand des tokens ont été consommés sans aucun prix (#1280). */
export const MENTION_COUT_NON_TARIFE = "coût non tarifé";

/**
 * Les mêmes états, **sans le mot « coût »**, là où le libellé le porte déjà —
 * « Coût cumulé : 0,21 $US · partiel ». Nés de la relecture visuelle de #1280 :
 * dans la barre supérieure, la forme longue redisait « coût » et, à côté de la
 * pastille « Reconnexion… », faisait tronquer le titre de la page.
 */
export const MENTION_COUT_PARTIEL_COURTE = "partiel";
export const MENTION_COUT_NON_TARIFE_COURTE = "non tarifé";

/** Un montant et son état, séparés pour que chaque surface garde son ton (#1280). */
export type PartiesCout = {
  /** Le montant tarifé (`formatCout`) — `null` quand aucun n'est à montrer. */
  montant: string | null;
  /** L'état du montant, en mots — `null` quand il est complet. */
  mention: string | null;
};

/**
 * Le montant et l'état d'un coût partiel, en deux parties (#1280).
 *
 * La règle vit ici et une seule fois ; ce que l'appelant en fait n'est que du
 * ton : la relecture visuelle de #1280 a vu le qualificatif prendre le **gras**
 * du montant dans la barre supérieure et sa **taille** dans les Paramètres —
 * c'est-à-dire peser autant que le chiffre, là où il doit se lire au ton de la
 * ligne. Une chaîne unique ne laissait pas d'autre choix ; deux parties, si.
 * `court` retire le mot « coût » quand le libellé le porte déjà.
 */
export function partiesCoutPartiel(
  cout: number | null,
  partiel: boolean,
  { court = false }: { court?: boolean } = {},
): PartiesCout {
  if (!partiel) return { montant: formatCout(cout), mention: null };
  if (cout === null) {
    return {
      montant: null,
      mention: court ? MENTION_COUT_NON_TARIFE_COURTE : MENTION_COUT_NON_TARIFE,
    };
  }
  return {
    montant: formatCout(cout),
    mention: court ? MENTION_COUT_PARTIEL_COURTE : MENTION_COUT_PARTIEL,
  };
}

/**
 * Pourquoi un montant n'est que partiel — ce que l'infobulle du qualificatif dit.
 * Deux causes, et la phrase les couvre toutes les deux parce que le drapeau du
 * backend ne les distingue pas : un relevé en cours (#835) et des tokens restés
 * sans prix (#1280).
 */
export const RAISON_COUT_PARTIEL =
  "Le montant ne compte que ce qui a été tarifé : des tokens consommés n'ont pas de prix — une tâche encore en cours, ou une session interrompue avant d'être facturée.";

/**
 * Un montant, avec l'**état** qui dit qu'il n'est qu'un plancher (#1280).
 *
 * Le quatrième verdict des montants, à côté des trois de `formatCout` : le
 * montant **reste** ce qui a été tarifé — Maestro n'invente aucun prix —, et
 * l'état est **nommé en mots**, collé au montant, dans la même ligne de faits :
 * « 0,21 $US · coût partiel ». C'est la variante B de #1280, retenue par le
 * regard neuf contre le signe « ≥ » (un glyphe qu'on manque au coup d'œil) et
 * contre une icône seule (qui se lisait comme l'alerte de l'échec) — d'après le
 * « PARTIAL COST » de Datadog LLM Observability.
 *
 * Sans aucun montant tarifé mais des tokens consommés, « — » mentirait : il dit
 * « rien rapporté ». On lit alors « coût non tarifé » — le « COST UNAVAILABLE »
 * de la même référence.
 *
 * Une chaîne et non un composant : elle se lit à l'identique dans une ligne de
 * faits ou une annonce, et c'est l'appelant qui l'enveloppe de l'infobulle
 * (`RAISON_COUT_PARTIEL`) là où la raison doit être atteignable. Une surface
 * qui donne au montant un autre ton que sa ligne (une tuile, une valeur de
 * réglage, la barre supérieure) prend les deux parties (`partiesCoutPartiel`).
 */
export function formatCoutPartiel(
  cout: number | null,
  partiel: boolean,
  options: { court?: boolean } = {},
): string {
  const { montant, mention } = partiesCoutPartiel(cout, partiel, options);
  return [montant, mention].filter((partie) => partie !== null).join(" · ");
}

/**
 * Les graduations d'un axe de coûts vivent ici aussi, bien qu'elles ne suivent
 * pas la règle des deux décimales : c'est le seul endroit où elle ne tient pas —
 * sur une série de quelques millièmes de dollar, **toutes** les graduations
 * tomberaient sur « 0,00 » et l'axe ne dirait plus rien. L'exception est
 * déclarée ici plutôt que laissée au composant qui dessine (#247).
 */
const FORMAT_MONTANT_AXE = new Intl.NumberFormat("fr-FR", {
  maximumFractionDigits: 4,
});

/**
 * La graduation d'un axe de coûts, symbole compris (« 0,25 $ »). L'espace y est
 * insécable : une graduation ne se coupe pas en deux.
 */
export function formatCoutAxe(valeur: number): string {
  return `${FORMAT_MONTANT_AXE.format(valeur)} $`;
}

const FORMAT_TOKENS = new Intl.NumberFormat("fr-FR");

/** Un compte de tokens avec séparateur de milliers (« 12 345 »). */
export function formatTokens(tokens: number): string {
  return FORMAT_TOKENS.format(tokens);
}

const FORMAT_SECONDES = new Intl.NumberFormat("fr-FR", {
  maximumFractionDigits: 1,
});

/** Une durée en millisecondes rendue lisible, ou « — » si non rapportée. */
export function formatDuree(dureeMs: number | null): string {
  if (dureeMs === null) return "—";
  if (dureeMs < 1000) return `${dureeMs} ms`;
  const secondesTotales = Math.round(dureeMs / 1000);
  if (secondesTotales < 60) return `${FORMAT_SECONDES.format(dureeMs / 1000)} s`;
  const minutes = Math.floor(secondesTotales / 60);
  const secondes = secondesTotales % 60;
  return `${minutes} min ${String(secondes).padStart(2, "0")} s`;
}

/** L'heure locale d'un horodatage ISO du backend (chaîne vide si absent). */
export function formatHeure(horodatage: string): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  return date.toLocaleTimeString("fr-FR");
}

/**
 * L'heure **à la minute** d'un horodatage ISO — l'horodatage d'une bulle du fil
 * (#697), et le seul endroit du produit qui renonce aux secondes.
 *
 * Ce n'est pas une variante de goût de `formatHeure` : les deux répondent à des
 * questions différentes. Une ligne de journal, une entrée de frise et un
 * événement d'activité se **corrèlent** — l'ordre à la seconde y est
 * l'information, et deux entrées de la même seconde disent quelque chose. Une
 * bulle de conversation se **situe** : « 10:03:47 » y donne trois chiffres de
 * précision que personne ne lit, sur la ligne même qui doit s'effacer devant le
 * message. La seconde n'est pas perdue pour autant — l'infobulle de la bulle
 * porte la date et l'heure complètes (`formatDateHeure`).
 */
export function formatHeureCourte(horodatage: string): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  return date.toLocaleTimeString("fr-FR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** La date et l'heure locales d'un horodatage ISO du backend (chaîne vide si absent). */
export function formatDateHeure(horodatage: string): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  return date.toLocaleString("fr-FR");
}

const SECONDE_MS = 1_000;
const MINUTE_MS = 60 * SECONDE_MS;
const HEURE_MS = 60 * MINUTE_MS;
const JOUR_MS = 24 * HEURE_MS;
const SEMAINE_MS = 7 * JOUR_MS;

/**
 * L'âge d'un horodatage, dit **relativement au-delà de la minute** (#250) — « il
 * y a 3 min », « il y a 2 h ». Sous la minute l'heure exacte reste plus parlante
 * qu'un « à l'instant » (c'est la ligne qui vient d'arriver, on veut son heure) ;
 * au-delà de la semaine on repasse à la date complète, « il y a 23 j » ne
 * situant plus rien.
 *
 * `maintenant` est passé par l'appelant plutôt que lu ici : c'est ce qui rend la
 * fonction pure (donc testable sans horloge truquée) et ce qui permet à une
 * liste entière de partager le même instant. `null` signifie « pas encore
 * d'horloge » — rendu serveur ou première image avant l'hydratation, où
 * `Date.now()` diffère des deux côtés (voir `useHorloge`) : on rend alors
 * l'heure absolue, qui, elle, est la même partout.
 */
export function formatHeureRelative(
  horodatage: string,
  maintenant: number | null,
): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  if (maintenant === null) return formatHeure(horodatage);
  // Un âge négatif (horloges désaccordées entre le poste et le backend) tombe
  // dans le même cas que « à la minute » : on n'écrit pas « il y a -2 min ».
  const age = maintenant - date.getTime();
  if (age < MINUTE_MS) return formatHeure(horodatage);
  if (age < HEURE_MS) return `il y a ${Math.floor(age / MINUTE_MS)} min`;
  if (age < JOUR_MS) return `il y a ${Math.floor(age / HEURE_MS)} h`;
  if (age < SEMAINE_MS) return `il y a ${Math.floor(age / JOUR_MS)} j`;
  return formatDateHeure(horodatage);
}

/**
 * L'**ancienneté d'un signe de vie** (#837) — « à l'instant », « il y a 12 s »,
 * puis « il y a 3 min » comme `formatHeureRelative`.
 *
 * Le seul format de temps du module qui descende **sous la minute**, et c'est ce
 * qui le justifie : un signe de vie (#836) est le dernier geste d'un agent sur
 * une tâche qui travaille, et ces gestes tombent toutes les 5 à 15 secondes —
 * « il y a 12 s » dit « ça bouge », « il y a 3 min » dit « ça s'est peut-être
 * arrêté », et c'est cette différence qu'on lit d'un coup d'œil. Sous la minute,
 * `formatHeureRelative` rendait l'heure absolue (juste pour une ligne de journal,
 * qu'on corrèle) ; ici l'heure absolue obligerait à faire la soustraction, ce
 * que le format existe pour éviter — même raison que `formatAttente`.
 *
 * Sous la seconde, on dit « à l'instant » : un âge négatif (horloges désaccordées
 * entre le poste et le backend) tombe dans le même cas, on n'écrit pas « il y a
 * -2 s ». Au-delà de la minute, on **délègue** à `formatHeureRelative` plutôt que
 * de recopier ses paliers : deux tables de paliers finiraient par diverger.
 *
 * `maintenant` vient de l'appelant (`useHorlogeFine`, au pas de la seconde) pour
 * les raisons qui valent déjà au-dessus : fonction pure, un seul instant partagé
 * par tous les signes de l'écran, et `null` tant que l'horloge n'a pas démarré —
 * on rend alors l'heure absolue, identique sur le serveur et dans le navigateur.
 */
export function formatAnciennete(
  horodatage: string,
  maintenant: number | null,
): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  if (maintenant === null) return formatHeure(horodatage);
  const age = maintenant - date.getTime();
  if (age < SECONDE_MS) return "à l'instant";
  if (age < MINUTE_MS) return `il y a ${Math.floor(age / SECONDE_MS)} s`;
  return formatHeureRelative(horodatage, maintenant);
}

/**
 * Depuis **combien de temps** quelque chose attend (#272) — « depuis 3 min »,
 * « depuis 2 h ».
 *
 * Voisine de `formatHeureRelative` et pourtant distincte, parce que la question
 * n'est pas la même : « il y a 3 min » situe un fait passé (une ligne du fil, un
 * événement), « depuis 3 min » mesure une attente **qui dure**. Sur une demande
 * de validation, qui met un moteur en pause, c'est la seconde qui décide — et
 * écrire « il y a 3 min » à côté de « en attente » ferait lire l'heure d'arrivée
 * là où on cherche l'ancienneté.
 *
 * Sous la minute, on dit « depuis moins d'une minute » plutôt que l'heure exacte
 * (l'inverse du choix de `formatHeureRelative`) : sur une file, l'heure absolue
 * oblige à faire la soustraction soi-même, et c'est justement ce que ce format
 * évite. Au-delà de la semaine on repasse à la date complète, une attente de
 * plusieurs semaines n'étant plus une attente mais un oubli qu'il faut dater.
 *
 * `maintenant` vient de l'appelant (`useHorloge`) pour les mêmes raisons qu'au-
 * dessus : fonction pure, un seul instant partagé par toute une liste, et `null`
 * tant que l'horloge n'a pas démarré — on rend alors l'heure absolue, identique
 * sur le serveur et dans le navigateur.
 */
export function formatAttente(
  horodatage: string,
  maintenant: number | null,
): string {
  if (!horodatage) return "";
  const date = new Date(horodatage);
  if (Number.isNaN(date.getTime())) return horodatage;
  if (maintenant === null) return `depuis ${formatHeure(horodatage)}`;
  // Une attente négative (horloges désaccordées entre le poste et le backend)
  // tombe dans le même cas que « à la minute » : on n'écrit pas « depuis -2 min ».
  const age = maintenant - date.getTime();
  if (age < MINUTE_MS) return "depuis moins d'une minute";
  if (age < HEURE_MS) return `depuis ${Math.floor(age / MINUTE_MS)} min`;
  if (age < JOUR_MS) return `depuis ${Math.floor(age / HEURE_MS)} h`;
  if (age < SEMAINE_MS) return `depuis ${Math.floor(age / JOUR_MS)} j`;
  return `depuis le ${formatDateHeure(horodatage)}`;
}

/**
 * **Combien de temps un run a tourné** (#709) — « 12 min », « 1 h 04 », « 3 j 04 h ».
 *
 * Troisième format de temps du module, et le seul qui mesure un **intervalle
 * entre deux faits du run** plutôt qu'un écart à maintenant : `formatHeureRelative`
 * situe un fait passé (« il y a 1 h »), `formatAttente` mesure une attente qui
 * dure (« depuis 3 min »), celui-ci répond à « combien de temps ». La carte d'un
 * run portait les deux premiers et pas le troisième, si bien que « démarré il y a
 * 1 h » tenait lieu de durée — vrai par accident sur un run en cours, faux dès
 * qu'il est soldé, où l'âge du **départ** n'a plus rien à voir avec le temps passé.
 *
 * Le terme est `fin` quand le run est soldé — la durée est alors un **fait figé**,
 * calculable sans horloge, ce qui est le cas de la majorité d'une liste — et
 * `maintenant` tant qu'il tourne. D'où le seul cas qui rend la **chaîne vide** :
 * un run **en cours** avant que l'horloge n'ait démarré (rendu serveur, première
 * image). `formatHeureRelative` retombe là sur l'heure absolue ; ici il n'existe
 * aucun repli — une durée vivante n'a pas d'équivalent immobile —, donc on n'écrit
 * rien plutôt qu'un zéro, et la durée paraît au premier battement.
 *
 * Sous la minute on écrit « < 1 min » et jamais « 0 min » : les deux se lisent
 * différemment, et un run qui vient de partir n'a pas tourné zéro minute. Au-delà
 * de l'heure les minutes sont **sur deux chiffres** (« 1 h 04 ») — c'est une durée
 * qu'on lit comme une horloge, pas un nombre qu'on additionne.
 */
export function formatDureeRun(
  debut: string,
  fin: string | null,
  maintenant: number | null,
): string {
  if (!debut) return "";
  const depart = new Date(debut).getTime();
  if (Number.isNaN(depart)) return "";
  const terme = fin ? new Date(fin).getTime() : maintenant;
  if (terme === null || Number.isNaN(terme)) return "";
  // Une durée négative (horloges désaccordées entre le poste et le backend, ou
  // une `fin` antérieure au `debut`) tombe dans le même cas que « à la minute ».
  const duree = terme - depart;
  if (duree < MINUTE_MS) return "< 1 min";
  if (duree < HEURE_MS) return `${Math.floor(duree / MINUTE_MS)} min`;
  if (duree < JOUR_MS) {
    const heures = Math.floor(duree / HEURE_MS);
    const minutes = Math.floor((duree % HEURE_MS) / MINUTE_MS);
    return `${heures} h ${String(minutes).padStart(2, "0")}`;
  }
  const jours = Math.floor(duree / JOUR_MS);
  const heures = Math.floor((duree % JOUR_MS) / HEURE_MS);
  return `${jours} j ${String(heures).padStart(2, "0")} h`;
}

/**
 * Libellés français des statuts de tâche (machine à états docs/03 §3).
 *
 * `en_attente_validation` s'y est ajouté avec la frise d'activité (#355), et
 * c'est le seul de la table que le **moteur** n'émet pas : la frise le résout
 * depuis `validation.demande`, qui est l'instant où la tâche s'arrête sur un
 * humain. Sans lui, le statut du troisième critère se serait affiché brut —
 * « en_attente_validation », en toutes lettres et sans accent, à côté de
 * « Bloquée » et « En cours ».
 */
const LIBELLES_STATUT: Record<string, string> = {
  // Les deux statuts d'une tâche que le plan a déclarée et que personne ne porte
  // encore (#924). Ils manquaient à cette table alors que la machine à états les
  // nomme depuis toujours (docs/03 §3) : sans eux la carte d'une tâche non
  // démarrée affichait « backlog » en toutes lettres, c'est-à-dire le repli qui
  // existe pour un flux enrichi, sur un statut parfaitement connu.
  backlog: "À faire",
  prete: "Prête",
  assignee: "Assignée",
  en_cours: "En cours",
  en_attente_validation: "Attente humaine",
  // Arrêtée en vol quand son run a été soldé (#1390) — ni échec ni acquis.
  interrompue: "Interrompue",
  bloquee: "Bloquée",
  terminee: "Terminée",
  echec: "Échec",
  approuve: "Approuvée",
  refuse: "Refusée",
  refus_outil: "Outil refusé",
  arbitrage_outil: "Outil arbitré",
  // Ce qui bute sur une tâche sans la faire changer de colonne : l'agent déclare
  // qu'il bute en travaillant encore (#719), ou aucun rôle de l'équipe du projet
  // ne sait seulement la prendre (#1041). Deux mots parce que ce n'est pas la
  // même personne qu'il faut — quelqu'un qui débloque, ou quelqu'un à recruter.
  blocage_signale: "Blocage signalé",
  role_manquant: "Rôle manquant",
  // #1759: the provider cannot act, and the person agreed to a text deliverable.
  text_fallback: "Repli texte accordé",
  // Ce qui est arrivé au **projet** quand la tâche s'est soldée (#705). Trois
  // libellés parce qu'il y a trois issues, et « rien à fusionner » en est une :
  // la taire rendrait invisible un run vert sur un projet resté vide (#568).
  fusion_faite: "Projet mis à jour",
  fusion_sans_objet: "Rien à fusionner",
  fusion_refusee: "Fusion refusée",
  // Les issues que #705 laissait muettes (#839) : la tâche est tombée avant la
  // fusion, l'agent a écrit **dans la racine** d'un projet non versionné (ou n'y
  // a rien déposé), la tâche nomme un projet que le dépôt ne connaît plus.
  fusion_non_tentee: "Fusion non tentée",
  // L'accord humain d'écrire dans le projet n'a pas été donné (#706) — refusé,
  // refusé par défaut, ou jamais rendu : le projet est intact et la branche
  // conserve le travail. Ni une erreur ni un refus de Git : une décision, ou
  // son absence, et la phrase porte la cause.
  fusion_non_accordee: "Fusion non accordée",
  ecriture_en_place: "Projet écrit en place",
  ecriture_sans_objet: "Rien d'écrit dans le projet",
  projet_introuvable: "Projet introuvable",
  // Ce que la session de l'agent laissait tourner à la clôture de la tâche
  // (#1279) : arrêté, arrêté sauf ce qui a résisté — nommé avec son pid —, ou une
  // session qui n'a pas pu être confinée. La phrase du moteur porte les processus.
  processus_arretes: "Processus arrêtés",
  processus_survivants: "Processus non arrêtés",
  session_non_confinee: "Session non confinée",
  // Ce que la vérification d'une livraison a rendu (#1177) : ses critères
  // tiennent, au moins un ne tient pas — la preuve revient à l'agent —, ou rien
  // n'a pu être vérifié en entier. La phrase du moteur porte le compte.
  verification_tenue: "Vérifiée",
  verification_non_tenue: "Vérification non tenue",
  verification_impossible: "Vérification impossible",
  // A text the person agreed to keep as text, which holds (#1764): neither done
  // (nothing is in the project) nor a failure.
  verification_text_to_report: "Rendu en texte, à reporter dans le projet",
  recette_text_to_report: "Rendu en partie en texte, à reporter dans le projet",
  // Pourquoi les tâches d'un run passent une à une, et ce qu'est devenue la
  // proposition de versionner le projet (#1298, `maestro/engine/cadence.py`). La
  // phrase du moteur porte la cause ; le libellé dit seulement de quoi il s'agit.
  une_a_une: "Une tâche à la fois",
  projet_versionne: "Projet versionné",
  versionnement_decline: "Versionnement décliné",
  versionnement_sans_reponse: "Versionnement sans réponse",
  versionnement_echoue: "Versionnement en échec",
  versionnement_sans_suite: "Versionnement sans suite",
  // Les issues d'une question posée dans le fil (#1023), qu'un journal de run
  // montrait brutes (« en_attente », « repondue ») — plus visibles depuis que le
  // run lui-même y pose une proposition (#1298) —, et celle qu'il a retirée du
  // fil faute de réponse à temps.
  en_attente: "En attente de réponse",
  repondue: "Répondue",
  retiree: "Retirée sans réponse",
};

/** Le libellé d'un statut, ou le statut brut si le flux s'est enrichi. */
export function libelleStatut(statut: string): string {
  return LIBELLES_STATUT[statut] ?? statut;
}

/**
 * Libellés français des statuts d'**exécution** (`EXECUTION_*`, #185/#320/#321).
 *
 * Distincts de ceux des tâches ci-dessus, et pas seulement par prudence : les deux
 * machines à états partagent le mot `en_cours` sans partager sa portée — une tâche
 * en cours est portée par un agent, un run en cours peut n'attendre qu'un humain.
 * Une seule table les confondrait au premier statut ajouté d'un côté.
 */
const LIBELLES_STATUT_EXECUTION: Record<string, string> = {
  [EXECUTION_EN_COURS]: "En cours",
  [EXECUTION_TERMINEE]: "Terminée",
  [EXECUTION_ANNULEE]: "Annulée",
  [EXECUTION_ECHEC]: "Échec",
  [EXECUTION_EN_ATTENTE_BRIEF]: "Brief à valider",
  [EXECUTION_EN_ATTENTE_REPONSES]: "Questions en attente",
  // Le libellé de la table `ATTENTES` (`components/runs/EtatRun`) au mot près
  // (#571) : c'est le même fait, et deux formulations pour un run selon qu'on lit
  // son badge ou son statut brut feraient chercher deux états.
  [EXECUTION_EN_ATTENTE_ARBITRAGE]: "Validation en attente",
  // Même règle (#1182) : le libellé de la table `ATTENTES`, et celui que le fil
  // dit du même statut (`maestro/controltower/orchestration.py`), au mot près.
  [EXECUTION_EN_ATTENTE_PLAFOND]: "Budget atteint",
};

/** Le libellé d'un statut de run, ou le statut brut si le flux s'est enrichi. */
export function libelleStatutExecution(statut: string): string {
  return LIBELLES_STATUT_EXECUTION[statut] ?? statut;
}

/**
 * Ce que **dit** chaque cause d'arrêt d'un run (#479, `CAUSE_*`).
 *
 * Une phrase et non une étiquette : la question à laquelle cette ligne répond est
 * « pourquoi s'est-il arrêté ? », et « Plafond de tours » y répond moins bien que
 * « Plafond de tours atteint ». C'est le même parti pris que la table `ATTENTES`
 * (`components/runs/EtatRun`), qui porte une `phrase` à côté de son `libelle`.
 *
 * Ces phrases restent **génériques** : le chiffre — quelle borne, quel montant —
 * vit dans le `detail` de l'événement d'issue, que le fil d'activité rend. Les
 * recopier ici demanderait de faire voyager un second champ pour un gain nul.
 */
const LIBELLES_CAUSE: Record<string, string> = {
  [CAUSE_PLAFOND_TOURS]: "Plafond de tours atteint",
  [CAUSE_PLAFOND_COUT]: "Plafond de dépense atteint",
  [CAUSE_LIMITE_USAGE]: "Limite d'usage du fournisseur",
  [CAUSE_HOTE_NON_DEMARRE]: "L'hôte du run n'a pas démarré",
  [CAUSE_ANNULATION]: "Interrompu",
  // #486 — la phrase dit **qui** a arrêté, parce que c'est ce qui distingue cette
  // cause de la précédente : le statut consigné est le même (« annulée »), et
  // « Interrompu » tout court ferait chercher qui a cliqué sur quoi.
  [CAUSE_EXTINCTION]: "Maestro s'est éteint",
  [CAUSE_TACHES_EN_ECHEC]: "Des tâches ont échoué",
};

/**
 * Le libellé d'une cause d'arrêt — `null` quand il n'y a rien à dire.
 *
 * `null` couvre **deux** cas qu'on ne cherche pas à distinguer : le backend n'a
 * pas su classer l'échec (chaîne vide), ou il a émis un code que ce front ne
 * connaît pas encore. Dans les deux cas la bonne conduite est la même — ne rien
 * afficher plutôt qu'un code brut, le `detail` de l'issue restant lisible au fil
 * d'activité. Rendre `cause` tel quel afficherait « hote_non_demarre » à
 * quelqu'un le jour où le backend prendrait de l'avance sur le front.
 */
export function libelleCause(cause: string | undefined): string | null {
  return cause ? (LIBELLES_CAUSE[cause] ?? null) : null;
}
