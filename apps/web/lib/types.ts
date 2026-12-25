/**
 * Miroir TypeScript des formes JSON du backend Control Tower (ticket #46) :
 * `EtatTache.to_dict` / `EtatAgent.to_dict` (REST) et `Event.to_dict` (WebSocket)
 * — voir maestro/controltower/state.py et events.py. Les champs inconnus du
 * front restent des chaînes libres : le flux peut s'enrichir sans casser l'UI.
 */

import type { BornesRun } from "./bornes";

/**
 * La mesure d'usage d'une étape (`StepUsage.to_dict`, #57) : tokens
 * entrée/sortie, coût estimé, durées. `cout_usd` et les durées restent null
 * quand rien n'a été rapporté (inconnu ≠ nul).
 *
 * `duree_ms` est la durée **horloge** — celle qui contient les attentes. Ce que
 * les écrans affichent est `duree_execution_ms`, le **travail** (#989) ; les
 * attentes se lisent à part, chacune par son nom (`duree_arbitrage_ms` #584,
 * `duree_attente_creneau_ms` #86, `duree_attente_atelier_ms` #839) et
 * `duree_attente_ms` en porte le cumul.
 *
 * ⚠ `duree_execution_ms` et `duree_attente_ms` sont **dérivés côté Python** et
 * arrivent calculés, comme `tokens_total`. Ne pas les recalculer ici : la règle
 * « ce qui est du travail, ce qui est de l'attente » n'a qu'un seul endroit où
 * vivre (`maestro/telemetry/usage.py`), et la réécrire ici serait s'en donner
 * deux qui divergeront.
 */
export type Usage = {
  appels: number;
  tokens_entree: number;
  tokens_sortie: number;
  tokens_total: number;
  cout_usd: number | null;
  duree_ms: number | null;
  duree_api_ms: number | null;
  duree_arbitrage_ms?: number | null;
  duree_attente_creneau_ms?: number | null;
  duree_attente_atelier_ms?: number | null;
  duree_attente_ms?: number | null;
  duree_execution_ms?: number | null;
  tours: number;
  outils: string[];
  /**
   * La part de `tokens_total` qu'**aucun coût ne couvre** (#1280) : tous les
   * tokens d'une mesure sans coût, ceux d'une session tuée avant son résultat
   * même quand une relance a fini tarifée. Au-dessus de zéro, `cout_usd` n'est
   * qu'un plancher. Optionnel : une mesure servie avant #1280 n'en porte pas.
   */
  tokens_non_tarifes?: number;
  /**
   * Les deux **parts** de `tokens_entree` servies par le cache du fournisseur
   * (#1398) : relues, puis écrites. Jamais des tokens de plus. Optionnelles : une
   * mesure servie avant #1398 n'en porte pas, et se lit sans cache rapporté.
   */
  tokens_cache_lus?: number;
  tokens_cache_ecrits?: number;
  /**
   * Le **contexte atteint** (#1398) : le plus grand prompt d'un seul appel au
   * modèle — ce que la carte d'une tâche montre. `tokens_total` additionne le
   * contexte de chaque tour, cache relu compris, et se lisait comme une
   * consommation qu'il n'est pas (1,8 M sur p5 pour ≈ 66 k de contexte). `null`
   * ou absent : personne n'a mesuré d'appel isolé — inconnu, jamais zéro.
   */
  contexte_max?: number | null;
  /**
   * Ce que le plafond en tokens compte (#1398) : le total moins le cache relu.
   * **Dérivé côté Python**, comme `tokens_total` — ne pas le recalculer ici.
   */
  tokens_hors_cache_lu?: number;
};

/**
 * L'état du magasin d'événements de l'API (#1206) — `magasin.EtatMagasin` côté
 * serveur. `titre`, `motif`, `geste` et `commande` sont `null` quand rien ne manque.
 */
export type EtatMagasin = {
  disponible: boolean;
  lieu: string | null;
  titre: string | null;
  motif: string | null;
  geste: string | null;
  commande: string | null;
};

/**
 * La réponse de la sonde de vitalité (`GET /api/sante`) : `statut` vaut `"ok"`,
 * ou `"degrade"` quand l'API a perdu son magasin (#1206), que `magasin` détaille.
 */
export type Sante = {
  statut: string;
  espace?: string;
  magasin?: EtatMagasin;
};

/**
 * D'où vient le CLI `claude` que le produit lance (#1622) : `paquet` — celui que
 * le SDK de Maestro embarque, qui suit l'installation —, `poste` — un `claude` du
 * `PATH`, qui a son propre installeur —, ou `absent`.
 */
export type ProvenanceCli = "paquet" | "poste" | "absent";

/**
 * Ce que l'installation fait tourner (`GET /api/installation`, #1622).
 *
 * `forme` dit si le produit est une installation ou un clone du dépôt : c'est ce
 * qui décide du geste à proposer. `produit.version` vaut `null` quand elle ne se
 * lit pas, `releve` dit alors pourquoi. `cli_claude.version` est celle que le
 * binaire a dite — `null` : inconnue, jamais devinée.
 */
export type EtatInstallation = {
  forme: "installation" | "depot";
  produit: { version: string | null; releve: string };
  cli_claude: {
    provenance: ProvenanceCli;
    chemin: string | null;
    version: string | null;
  };
};

/**
 * Une tâche telle que servie par `GET /api/taches` — la carte du Kanban.
 * `ticket` (#183/#187) porte la référence du ticket externe dont elle relève —
 * `null` quand aucune n'a été transportée (inconnu ≠ absent). La vue reste
 * alors strictement inchangée.
 * `projet_id` (#222) porte le projet auquel la tâche appartient — `null` quand
 * elle ne relève d'aucun projet. Le Kanban se restreint à un projet par
 * `GET /api/taches?projet=<id>` ; sans le paramètre, toutes les tâches sortent.
 *
 * `description`, `etapes` et `liens` (#246) portent le **détail** que la carte
 * ouvre sur place (#251). Ils sont déclarés **optionnels**, et c'est un choix :
 * le backend ne les sert pas encore, si bien qu'ils arrivent `undefined` sur
 * chaque tâche d'aujourd'hui — les typer requis mentirait au compilateur et
 * ferait planter la moindre lecture (`tache.etapes.length`). Le front les lit
 * donc toujours par `detailDe()` (lib/detailTache), jamais en direct.
 */
export type Tache = {
  id: string;
  titre: string;
  statut: string;
  agent: string;
  role: string;
  run_id: string;
  cout_usd: number | null;
  /**
   * Le coût ci-dessus est-il **partiel** (#835) ? `true` tant que la tâche
   * tourne et que `cout_usd`/`usage` sont un relevé en cours — ce qu'elle a
   * consommé jusqu'ici —, `false` dès que son issue les a soldés. Trois
   * lectures à ne pas confondre : `cout_usd: 0` avec `cout_partiel: true` est
   * une tâche en cours qui n'a **encore rien consommé** (mesuré), `null` avec
   * `cout_partiel: true` une tâche en cours dont le fournisseur n'a **pas
   * encore tarifé** la dépense (les tokens sont dans `usage`), `null` avec
   * `cout_partiel: false` un coût **inconnu** — aucune télémétrie, jamais.
   * Depuis #1280, une tâche **soldée** reste partielle quand son issue a porté
   * des tokens sans prix (`usage.tokens_non_tarifes`) : soldé n'est pas complet.
   * Optionnel parce qu'une carte servie avant ce lot n'en porte pas.
   */
  cout_partiel?: boolean;
  usage: Usage | null;
  ticket: ReferenceTicket | null;
  projet_id: string | null;
  horodatage: string;
  description?: string | null;
  etapes?: EtapeTache[] | null;
  liens?: LienUtile[] | null;
  /** Le signe de vie (#836) : `null` dès que la tâche ne travaille pas. */
  activite?: SigneDeVie | null;
  /**
   * La dernière vérification de la tâche (#1177) : `null` tant qu'aucune n'a eu
   * lieu. Optionnelle, pour la raison des `etapes` : une carte servie avant ce
   * lot n'en porte pas.
   */
  verification?: VerificationTache | null;
};

/**
 * Le **signe de vie** d'une tâche qui travaille (#836) : l'horodatage et un
 * libellé court du dernier geste de son agent (`agent.activite`). Servi sur la
 * carte de tâche, sur le nœud `en_cours` du graphe et sur le couloir de la
 * frise dont une tâche est en cours — la **même** valeur aux trois endroits,
 * tranchée une fois par le backend (`maestro/controltower/signe_de_vie.py`) —,
 * et `null` sur tout ce qui ne travaille pas : une tâche arrêtée ne « bouge »
 * pas. Entre deux gestes d'agent, deux lectures rendent deux valeurs : c'est ce
 * qui manquait à des vues immobiles pendant toute la durée d'une tâche.
 *
 * `travaille_depuis` (#894) est le **second temps** : l'instant où la tâche a
 * commencé à travailler, `null` tant qu'on ne le sait pas. Les deux ne disent
 * pas la même chose, et le module de formats porte déjà les deux mots avec leur
 * raison — `formatAnciennete` situe un fait passé (« il y a 12 s » : *ça
 * bouge*), `formatAttente` mesure une attente qui dure (« depuis 6 min » : *ça
 * dure*). Seul le second distingue une tâche vivante d'une tâche vivante mais
 * **partie trop loin**. Il voyage dans la même valeur que le geste, jamais à
 * côté : sur le couloir d'un agent multi-instances, deux champs séparés
 * montreraient le geste d'une tâche et l'ancienneté d'une autre.
 *
 * Déclaré **optionnel** sur les trois formes, pour la raison qui vaut déjà des
 * `etapes` d'une `Tache` : un lot additif, que l'écran lit quand il est prêt.
 */
export type SigneDeVie = {
  horodatage: string;
  libelle: string;
  travaille_depuis?: string | null;
};

/**
 * Un agent tel que servi par `GET /api/agents` — la fiche du panneau Agents.
 * `actif` et `instances` (#86, EF-21) portent le contrôle de capacité : un
 * agent désactivé ne reçoit plus de tâches, `instances` plafonne ses
 * exécutions simultanées — `statut` reste l'activité (libre/occupé).
 * `taches_en_cours` (#100) liste les tâches portées en même temps par les
 * instances de l'agent (ordre de démarrage) ; `tache_courante` reste la plus
 * récemment démarrée encore en vol.
 */
export type EtatAgent = {
  nom: string;
  role: string;
  statut: string;
  tache_courante: string;
  taches_en_cours: string[];
  taches_terminees: number;
  taches_echouees: number;
  cout_usd: number | null;
  derniere_activite: string;
  actif: boolean;
  instances: number;
};

/**
 * Un événement du flux `WS /ws/evenements` — la ligne du fil d'activité.
 * `ticket` (#183/#187) accompagne les événements de tâche : la référence de
 * ticket externe voyage avec le flux — `null` quand aucune n'est portée.
 * `projet_id` (#222) voyage de la même façon, sur les événements de tâche comme
 * sur ceux du cycle de vie d'un run — `null` hors de tout projet.
 */
export type Evenement = {
  type: string;
  run_id: string;
  tache_id: string;
  titre: string;
  agent: string;
  role: string;
  statut: string;
  detail: string;
  /**
   * The verdict an event carries (#1177): a verification, or the issue of a task
   * rendered as text by agreement (#1764). Optional: most events carry none.
   */
  verification?: VerificationTache | null;
  description: string;
  cout_usd: number | null;
  usage: Usage | null;
  instances: number | null;
  ticket: ReferenceTicket | null;
  projet_id: string | null;
  /**
   * Ce que portent les événements `brief.*` (#320, #321) — et rien d'autre :
   * `brief` le brief soumis, questionné ou retenu, `reponses` les réponses de
   * clarification appariées par position à **ses** questions, `tour`/`tours_max`
   * l'aller-retour et son plafond.
   *
   * Déclarés **optionnels** parce qu'ils le sont dans les faits : le backend les
   * sérialise sur tous les événements, mais les canaux de clarification n'existent
   * que depuis #321 — une trace relue d'un run antérieur n'en porte pas. C'est
   * `toursDeClarification` (lib/brief) qui les lit, jamais un composant en direct :
   * reconstituer un aller-retour demande d'apparier deux événements, et cette
   * règle-là n'a pas à vivre dans du JSX.
   */
  brief?: Brief | null;
  reponses?: string[] | null;
  tour?: number;
  tours_max?: number;
  /**
   * La cause d'arrêt (#479, `CAUSE_*`) — portée par l'issue d'un run
   * (`execution.statut` terminal) et vide partout ailleurs. Optionnelle pour la
   * même raison que les champs ci-dessus : une trace relue d'un run antérieur au
   * lot n'en porte pas.
   */
  cause?: string;
  /**
   * Le **plan du run** (#490) — porté par le seul `run.plan`, et `null` partout
   * ailleurs. Optionnel pour la même raison que les champs ci-dessus : une trace
   * relue d'un run antérieur au lot n'en porte pas. Un client n'a pas à le
   * recomposer lui-même : `GET /api/executions/{run_id}/graphe` rend le graphe
   * déjà joint à l'état des tâches ; cet événement dit seulement *qu'il a
   * changé*.
   */
  plan?: NoeudPlan[] | null;
  horodatage: string;
};

/** L'entrée « tâche » du grand livre d'un run (`TaskCost.to_dict`, #57). */
export type CoutTache = {
  tache_id: string;
  nom: string;
  agent: string;
  role: string;
  statut: string;
  usage: Usage;
  /** Le ticket externe dont relève la tâche (#187), `null` s'il n'y en a pas. */
  ticket: ReferenceTicket | null;
  /** Le projet auquel la tâche appartient (#222), `null` hors de tout projet. */
  projet_id: string | null;
};

/**
 * Le grand livre d'une exécution, servi par `GET /api/executions/{run_id}/cout`
 * (`RunCost.to_dict`, #57) : la part de planification (l'orchestrateur), le
 * coût par tâche et l'agrégat du run — la matière du panneau Coûts (#58).
 *
 * `brief` (#318) est la part de l'étape de **brief structuré**, comptée à part de
 * la planification : ce sont deux appels modèle distincts, et le brief peut être
 * régénéré par les allers-retours de clarification (#321). Nulle tant qu'aucun run
 * ne passe par cette étape — c'est le lot 6 (#320) qui la branche sur la boucle.
 */
export type CoutExecution = {
  run_id: string;
  planification: Usage;
  brief: Usage;
  /**
   * La **sonde du point de contrôle** (#1398) : jouée pendant la première tâche,
   * elle a sa ligne au run au lieu de tomber dans cette tâche. Optionnelle : un
   * grand livre servi avant #1398 n'en porte pas.
   */
  sonde?: Usage;
  total: Usage;
  taches: CoutTache[];
};

/** Granularité de la série temporelle analytics (maestro/controltower/analytics.py, #87). */
export type PasSerie = "minute" | "heure" | "jour";

/**
 * Ce qu'on peut **demander** comme granularité (#991) : l'une des trois, ou
 * `auto` — le backend la déduit alors de l'étendue réellement couverte.
 *
 * `auto` existe parce que la portée « Tout » n'a pas de fenêtre : l'écran
 * demandait « heure » quoi qu'il arrive, et douze jours d'historique rendaient
 * près de trois cents colonnes horaires presque toutes vides, chacune nommée
 * pour les technologies d'assistance. Le client ne peut pas choisir un pas à
 * partir d'une étendue qu'il ignore ; la projection, elle, la connaît.
 *
 * Il n'entre jamais dans une **réponse** : `AnalyticsCouts.pas` porte toujours
 * le pas retenu, donc l'une des trois valeurs de `PasSerie`.
 */
export type PasDemande = PasSerie | "auto";

/** La ligne « par agent » de la vue analytics (`CoutAgent.to_dict`, #87). */
export type CoutAgentAgrege = {
  agent: string;
  role: string;
  /** Tâches distinctes auxquelles son usage a été attribué (0 : planification). */
  taches: number;
  usage: Usage;
};

/** La ligne « par tâche » de la vue analytics (`CoutTacheAgregee.to_dict`, #87). */
export type CoutTacheAgregee = {
  tache_id: string;
  nom: string;
  agent: string;
  role: string;
  statut: string;
  /** Exécutions où la tâche est apparue (> 1 : re-tentatives, dépense cumulée). */
  executions: number;
  usage: Usage;
  /** Le ticket externe dont relève la tâche (#187), `null` s'il n'y en a pas. */
  ticket: ReferenceTicket | null;
  /** Le projet auquel la tâche appartient (#222), `null` hors de tout projet. */
  projet_id: string | null;
};

/** La ligne « par exécution » de la vue analytics (`CoutExecutionResume.to_dict`, #87). */
export type CoutExecutionResume = {
  run_id: string;
  nb_taches: number;
  debut: string;
  fin: string;
  usage: Usage;
  /** Le projet dans lequel le run travaille (#222), `null` hors de tout projet. */
  projet_id: string | null;
};

/** Un seau de la série temporelle (`PointCout.to_dict`, #87) : usage cumulé sur la période. */
export type PointCout = {
  periode: string;
  usage: Usage;
};

/**
 * La vue coûts & analytics, servie par `GET /api/analytics/couts`
 * (`AnalyticsCouts.to_dict`, #87) : agrégats transverses par tâche, par agent
 * et par exécution, total de la fenêtre et série temporelle du coût.
 * `projet` (#222) rappelle l'identifiant demandé — `null` dès que la vue ne
 * porte pas sur un projet précis. `portee` (#277) lève l'ambiguïté de ce `null` :
 * elle dit **laquelle** des trois lectures a été servie (`tous`, `aucun` ou
 * l'identifiant) — un total ne se lit pas sans savoir de quoi il est le total.
 */
export type AnalyticsCouts = {
  depuis: string | null;
  pas: string;
  projet: string | null;
  portee: string;
  total: Usage;
  executions: CoutExecutionResume[];
  agents: CoutAgentAgrege[];
  /**
   * Ce que **Maestro** a dépensé à cadrer, planifier et conduire les runs de la
   * fenêtre (#1028) — `null` quand il n'a rien coûté de mesuré.
   *
   * Hors d'`agents`, et c'est tout le ticket : l'orchestration dépense, mais
   * elle n'est pas un membre du parc (docs/37 §4.2). Rangée parmi les agents,
   * elle y prenait 21 % d'un parc que `/agents` n'a jamais listé (constat C13 du
   * retex du 2026-09-11). `agents` + `orchestration` + `fil` font toujours `total`.
   */
  orchestration: CoutAgentAgrege | null;
  /**
   * Ce que le **fil** a dépensé pour les projets de la fenêtre (#1534) — leur
   * déclaration, leur outillage, leur équipe, les récits de leurs runs —, `null`
   * quand il n'a rien coûté de mesuré. À part de l'orchestration, qui est la
   * dépense d'un run : le fil n'appartient à aucun, et il n'entre dans aucune
   * ligne d'`executions`. **Absent** d'une API d'avant #1534 : l'écran le lit
   * comme `null`.
   */
  fil?: CoutAgentAgrege | null;
  taches: CoutTacheAgregee[];
  serie: PointCout[];
};

/**
 * Une demande de validation humaine telle que servie par `GET /api/validations`
 * (#48, `EtatValidation.to_dict`) : le contexte pour trancher — tâche, agent,
 * action demandée (description), justification (raison) — puis l'issue.
 * `projet_id` (#277) est le projet de la tâche mise en pause : c'est par lui que
 * `?projet=` filtre le panneau, `null` quand elle ne relève d'aucun projet.
 * `run_id` (#570) est le run que la demande **retient** — vide quand elle ne
 * relève d'aucun run. Les deux voyagent désormais **sur la demande** et ne sont
 * plus déduits à l'arrivée : une demande qui garde le démarrage de sa propre
 * tâche est publiée avant que cette tâche n'existe, et se trouvait donc écartée
 * de toutes les vues (#568).
 *
 * `outil` et `arguments` (#581) portent l'**acte** qui a déclenché la demande —
 * l'outil appelé et ce qu'on lui passe, déjà expurgé côté backend. C'est ce que
 * l'écran d'arbitrage montre en tête quand ils sont là : depuis que le
 * déclencheur est l'acte (#573), le titre de la tâche n'est plus la question
 * qu'on pose — « Rédiger le README » au-dessus d'un `rm -rf` ferait trancher à
 * côté. `outil` vide et `arguments` à `null` pour une demande qui n'en porte pas
 * — validation de tâche (#48), application d'un diff (#227) —, et l'écran retombe
 * alors sur le titre, comme avant ce lot.
 */
export type Validation = {
  tache_id: string;
  titre: string;
  description: string;
  agent: string;
  role: string;
  raison: string;
  statut: string;
  decision: string;
  diff: DiffProjet | null;
  projet_id: string | null;
  run_id: string;
  outil: string;
  arguments: Record<string, string> | null;
  horodatage: string;
};

/**
 * Une **question libre** posée par un agent pendant sa tâche, telle que servie
 * par `GET /api/questions` (#1023, `EtatQuestion.to_dict` ; contrat docs/05
 * §6.17).
 *
 * Ce n'est **pas** une `Validation`, et les deux ne se rejoignent nulle part :
 * là-bas on approuve ou on refuse un **acte**, ici on répond du **texte** à une
 * question. Répondre n'autorise aucun appel d'outil — un outil classé `ask`
 * reste refusé sans arbitrage (EF-08, docs/32 §5).
 *
 * `question_id` est l'identité, **pas** `tache_id` : une tâche en pose
 * plusieurs, et deux peuvent attendre ensemble. `choix` est vide quand l'agent
 * n'en propose aucun — c'est **lui** qui décide des gestes offerts, l'écran n'en
 * fabrique aucun. `hypothese` est ce qu'il fera sans réponse, `attente` la
 * phrase qui le dit borne comprise, et `echeance` (#1025) la même borne en date
 * — la seule chose qu'un écran puisse comparer à son horloge sans lire un
 * chiffre dans une phrase. Vide sur une question d'avant ce lot.
 */
export type Question = {
  question_id: string;
  tache_id: string;
  titre: string;
  question: string;
  hypothese: string;
  choix: string[];
  agent: string;
  role: string;
  attente: string;
  /** L'instant où l'agent reprendra sans réponse (#1025) — vide : inconnu. */
  echeance: string;
  statut: string;
  reponse: string;
  projet_id: string | null;
  run_id: string;
  horodatage: string;
};

/**
 * Un fichier du diff d'application (#227, `FileChange.to_dict`) : le chemin
 * **relatif à la racine du projet**, ce qui lui arrive, et de combien de lignes.
 * `ajouts`/`suppressions` valent 0 quand `binaire` est vrai — on sait alors que
 * le fichier change, pas de combien.
 */
export type ModificationProjet = {
  chemin: string;
  nature: string;
  ajouts: number;
  suppressions: number;
  binaire: boolean;
};

/**
 * Ce qu'une application écrirait dans le projet de l'utilisateur (#227, EF-37,
 * `ProjectDiff.to_dict`) — la pièce jointe d'une demande de validation dont la
 * question est « applique-t-on ceci ? ». `branche` et `base` ne sont renseignées
 * que pour un projet **versionné** : l'accord y vaut fusion de `branche` vers
 * `base`, là où un projet non versionné voit ses fichiers recopiés dans la racine.
 */
export type DiffProjet = {
  modifications: ModificationProjet[];
  branche: string;
  base: string;
  fichiers: number;
  ajouts: number;
  suppressions: number;
};

/** Les natures d'une `ModificationProjet` (miroir des `NATURE_*` du moteur). */
export const NATURE_AJOUT = "ajoute";
export const NATURE_MODIFICATION = "modifie";
export const NATURE_SUPPRESSION = "supprime";

/**
 * La fiche du playbook d'un agent (`GET /api/playbooks`, #76) : version
 * courante et provenance. `version` 0 et `source` « defaut » tant que le
 * playbook n'a jamais été édité (le contenu effectif est le prompt du code).
 */
export type PlaybookFiche = {
  agent: string;
  role: string;
  version: number;
  nb_versions: number;
  source: string;
  cree_le: string | null;
};

/** La fiche avec le contenu effectif (`GET /api/playbooks/{agent}`). */
export type PlaybookDetail = PlaybookFiche & { contenu: string };

/**
 * Une entrée de l'historique d'un playbook
 * (`GET /api/playbooks/{agent}/versions`, EF-25) — métadonnées seules.
 */
export type VersionPlaybook = {
  agent: string;
  version: number;
  cree_le: string;
};

/** Une version passée, contenu compris (`GET .../versions/{version}`). */
export type VersionPlaybookDetail = VersionPlaybook & { contenu: string };

/**
 * Une proposition d'auto-amélioration en brouillon
 * (`GET /api/playbooks/{agent}/propositions`, #111) : une version candidate
 * suggérée à partir des échecs d'un run, jamais courante et jamais chargée par
 * le moteur tant qu'un humain ne l'a pas appliquée. `version` est son numéro de
 * brouillon (numérotation propre, distincte de celle des versions) et
 * `justification` la raison liée aux échecs analysés (absente si le modèle n'en
 * a pas rendu).
 */
export type PropositionPlaybook = {
  agent: string;
  version: number;
  cree_le: string;
  provenance: string;
  justification?: string;
};

/** Une proposition, contenu compris (`GET .../propositions/{numero}`). */
export type PropositionPlaybookDetail = PropositionPlaybook & {
  contenu: string;
};

/**
 * Une entrée du lexique d'écriture (`GET /api/playbooks/lexique`, #261) : un
 * titre de section ou une tournure que les playbooks du dépôt ont en commun.
 *
 * `roles` est le nombre de playbooks livrés où elle figure — l'éditeur s'en sert
 * pour ordonner ses propositions et pour dire d'où elles viennent : une
 * suggestion dont on voit la provenance se refuse en connaissance de cause.
 */
export type EntreeLexique = {
  texte: string;
  roles: number;
};

/**
 * Le lexique servi à l'éditeur (#261). **Dérivé** des documents livrés avec le
 * paquet, jamais recopié ici : `structures` porte les titres de section
 * (`## Mission`, `## Méthode`…), `tournures` les phrases récurrentes du régime
 * de travail commun aux agents.
 */
export type LexiquePlaybook = {
  structures: EntreeLexique[];
  tournures: EntreeLexique[];
};

/**
 * Une réécriture proposée par l'assistant (`POST /api/playbooks/{agent}/redaction`,
 * #261) : le document réécrit **intégral** et ce que le modèle dit en avoir changé.
 *
 * Sans numéro ni date, à la différence d'une `PropositionPlaybook` : ce n'est pas
 * une version, ni même un brouillon stocké, mais un candidat en vol — tant que
 * personne ne l'a appliqué à son brouillon, il n'existe nulle part ailleurs.
 */
export type RedactionPlaybook = {
  contenu: string;
  justification: string;
};

/**
 * Un serveur MCP déclaré pour un agent (`ServeurMcp.to_dict`, #104) : une
 * commande locale (`type` « stdio » : commande + args + env) ou un endpoint
 * distant (« sse »/« http » : url + headers). Forme publique : les valeurs
 * d'env/headers sans référence `${VAR}` sont masquées par le backend.
 * `optionnel` (#125) : serveur omis du montage (sans échec) tant que ses
 * références ne sont pas résolues — capacité activée par un secret fourni
 * par l'humain.
 */
export type ServeurMcp = {
  nom: string;
  type: string;
  commande: string;
  args: string[];
  url: string;
  env: Record<string, string>;
  headers: Record<string, string>;
  optionnel: boolean;
};

/** Les trois modes d'auth classés par la revue #126 (maestro/agents/mcp_registry.py). */
export const MCP_MODE_TOKEN = "token_statique";
export const MCP_MODE_APPAIRAGE = "appairage";
export const MCP_MODE_OAUTH = "oauth_importe";
/**
 * …et le cas dégénéré (#271) : un serveur qui n'émet aucun secret (utilitaire
 * local, endpoint public). Ce n'est pas un quatrième parcours de saisie — c'est
 * l'absence de saisie, et le formulaire de configuration n'a donc aucun champ.
 */
export const MCP_MODE_SANS_SECRET = "sans_secret";

/**
 * Une variable `${VAR}` à fournir pour instancier une entrée du registre
 * (`VariableSecret.to_dict`, #131) : sa clé, une aide de saisie, et si c'est un
 * vrai secret (token, à chiffrer/masquer) ou un identifiant non sensible mais
 * requis (canal d'appairage, ID d'espace de travail).
 */
export type VariableSecret = {
  cle: string;
  description: string;
  secret: boolean;
};

/**
 * La source d'une entrée de bibliothèque : curée à la main (#677), découverte
 * dans le registre officiel (#677), ou **admise** — une découverte qu'un geste
 * humain tracé a fait entrer dans l'allowlist (#678).
 *
 * ⚠ À ne pas confondre avec `curee`, qui est le champ du garde-fou. La source
 * dit **d'où ça vient**, `curee` dit **si c'est montable** : une entrée `admise`
 * est `curee: true`. Pour savoir si on peut l'ajouter au pool, lire `curee` —
 * jamais la source.
 */
export type SourceRegistreMcp = "curee" | "decouverte" | "admise";

/**
 * Les statuts que le registre officiel déclare sur une entrée (#679), et que le
 * champ `statut` d'une entrée d'amont porte.
 *
 * ⚠ Il en existe un troisième, `deleted` (retiré par la modération amont), et
 * il n'a **pas** de constante ici parce qu'il ne peut pas arriver à l'écran : le
 * miroir l'exclut et la traduction le refuse (`maestro/agents/mcp_amont.py`,
 * `mcp_traduction.py`). Une entrée déjà **admise** que l'amont passe `deleted`
 * ne revient pas non plus sous ce statut — elle reste servie figée, avec un
 * `SignalAmontMcp` de genre `amont_supprimee`, qui est la forme sous laquelle
 * l'écran doit la traiter.
 */
export const MCP_STATUT_ACTIF = "active";
export const MCP_STATUT_DEPRECIE = "deprecated";

/**
 * La trace d'une admission (#678) telle qu'elle voyage **sur une entrée** :
 * qui, quand, depuis quelle source amont, et si elle vaut encore.
 *
 * Elle ne porte pas l'entrée qu'elle a figée — c'est celle qui la porte. La
 * forme du journal (`GET /api/mcp/admissions`) l'emboîte dans l'autre sens
 * (`AdmissionMcp`).
 */
export type TraceAdmissionMcp = {
  id: string;
  /** Le nom amont complet (`io.github.alice/serveur`) — la clé stable côté registre. */
  nom_amont: string;
  /** La version **épinglée** au moment de l'admission : c'est elle qu'on monte. */
  version: string;
  editeur: string;
  depot: string;
  /** Le registre moissonné dont l'entrée vient. */
  amont: string;
  /** L'horodatage du miroir au moment de l'admission — l'âge de la matière admise. */
  miroir_le: string;
  par: string;
  le: string;
  note: string;
  /** Faux dès qu'elle est révoquée : c'est ce qui décide du montage. */
  active: boolean;
  revoquee_par: string;
  revoquee_le: string;
  /** Le motif de la **révocation** (vide tant qu'elle est active). */
  motif: string;
};

/** Une admission telle que le journal la rend (#678) : sa trace **et** l'entrée figée. */
export type AdmissionMcp = TraceAdmissionMcp & {
  entree: EntreeRegistreMcp;
};

/**
 * Ce que l'amont dit **aujourd'hui** d'une entrée admise **hier** (#678).
 *
 * Calculé à chaque composition de la bibliothèque, jamais persisté. Aucun de ces
 * signaux ne retire quoi que ce soit : l'entrée reste montable telle qu'elle a
 * été admise, le signal est là pour qu'un humain en décide — « jamais retirée en
 * silence » ne veut pas dire « retirée d'office ».
 */
export type SignalAmontMcp = {
  id: string;
  genre:
    | "amont_depreciee"
    | "amont_supprimee"
    | "amont_disparue"
    | "version_nouvelle";
  message: string;
  /** La version que l'amont sert aujourd'hui (vide si l'entrée a disparu). */
  version_amont: string;
  statut_amont: string;
};

/**
 * Une entrée de la **bibliothèque** de serveurs MCP (`GET /api/mcp/registre`,
 * #131) : un template recherchable portant transport, gabarit `${VAR}`, mode
 * d'auth (docs/21), variables à fournir (`secrets`) et lien de procédure côté
 * outil.
 *
 * La bibliothèque a **trois sources** depuis #678, et deux champs qui ne
 * répondent pas à la même question : `curee` dit si l'entrée appartient à
 * l'allowlist — donc si elle est instanciable (garde-fou supply-chain,
 * docs/19) —, `source` d'où elle vient. Une entrée **découverte** vient du
 * miroir du registre MCP officiel : elle se lit et se cherche, elle ne se monte
 * pas, et elle porte à la place les signaux de confiance de l'amont (`editeur`,
 * `version`, `depot`, `statut`). Une entrée **admise** est la même chose, plus
 * un geste humain tracé qui l'a fait entrer dans l'allowlist : elle est donc
 * `curee: true` tout en venant de l'amont, et porte son `admission`.
 */
export type EntreeRegistreMcp = {
  id: string;
  nom: string;
  description: string;
  mode_auth: string;
  transport: string;
  commande: string;
  args: string[];
  url: string;
  env: Record<string, string>;
  headers: Record<string, string>;
  tags: string[];
  secrets: VariableSecret[];
  procedure_url: string;
  optionnel: boolean;
  /** Qui publie ce serveur (#271) — une intégration se choisit aussi sur son éditeur. */
  editeur: string;
  /** Palier d'usage (#271) : plus grand = plus courant. Clé du tri après la source. */
  popularite: number;
  /** Dans l'allowlist — donc instanciable (#677). Vrai pour une curée **et** une admise (#678). */
  curee: boolean;
  /** D'où elle vient — **pas** la même question que `curee` (#677, #678). */
  source: SourceRegistreMcp;
  /** Version épinglée déclarée par l'amont — vide sur une entrée curée (#677). */
  version: string;
  /** URL du dépôt déclarée par l'amont — vide sur une entrée curée (#677). */
  depot: string;
  /** Statut amont (`active`/`deprecated`) — vide sur une entrée curée (#677). */
  statut: string;
  /**
   * Date de publication déclarée par l'amont (ISO 8601) — vide sur une curée
   * (#679). Le seul des signaux d'amont à répondre à « depuis quand ça
   * existe ? » : une version épinglée dit *quoi*, pas *depuis quand*.
   */
  publie_le: string;
  /** Le geste qui l'a fait entrer dans l'allowlist — null sauf si `source === "admise"` (#678). */
  admission: TraceAdmissionMcp | null;
  /** Ce que l'amont dit d'elle depuis son admission — vide s'il n'a rien à dire (#678). */
  signaux: SignalAmontMcp[];
};

/** Une source citée par la curation (#271) : d'où vient une entrée, où la revérifier. */
export type SourceCitee = {
  libelle: string;
  url: string;
};

/**
 * La provenance de la source **curée** : d'où vient la liste, quand elle a été
 * revue, et combien d'entrées elle sert (#271, #677).
 */
export type ProvenanceCuree = {
  source: "curee";
  resume: string;
  sources: SourceCitee[];
  revue_le: string;
  total: number;
};

/**
 * La provenance de la source **découverte** (#677) : quel registre a été
 * moissonné, quand, et ce qu'il en reste. Elle ne répond pas à la même question
 * que la curée — une liste écrite à la main se date par sa revue humaine, un
 * miroir par son rafraîchissement.
 *
 * `nombre` est ce que le miroir porte, `total` ce que la bibliothèque en sert :
 * l'écart (entrées non traduisibles, collisions avec le seed) est à montrer, pas
 * à masquer. `moissonnee` est faux tant qu'aucune entrée n'en est sortie —
 * c'est-à-dire l'état normal d'un poste qui n'a pas encore moissonné.
 */
export type ProvenanceDecouverte = {
  source: "decouverte";
  amont: string;
  rafraichi_le: string;
  moissonne_le: string;
  nombre: number;
  retenues: number;
  moissonnee: boolean;
  cause: string;
  echoue_le: string;
  total: number;
};

/**
 * La provenance de la source **admise** (#678) : ce qu'un humain a fait entrer
 * dans l'allowlist depuis le registre officiel.
 *
 * Elle ne se date ni par une revue de code (la curée) ni par un
 * rafraîchissement de miroir (la découverte) mais par le **geste** :
 * `derniere_le` est la date de la plus récente admission. `revoquees` compte ce
 * qui a été retiré — gardé au journal et non effacé —, `signaux` ce que l'amont
 * a dit depuis de ce qui reste.
 */
export type ProvenanceAdmise = {
  source: "admise";
  resume: string;
  total: number;
  revoquees: number;
  derniere_le: string;
  signaux: number;
};

/**
 * D'où vient la bibliothèque et quand elle a été revue
 * (`GET /api/mcp/registre/provenance`, #271). `tags` porte les pistes de
 * recherche — ce qu'on propose quand une recherche ne rend rien, plutôt que de
 * répéter qu'elle n'a rien trouvé.
 *
 * Les clés à plat décrivent la source **curée** et n'ont pas bougé de sens
 * (#677) ; `provenances` porte les **trois** sources côte à côte (#678), et
 * `total` couvre l'ensemble de ce que sert `GET /api/mcp/registre` sans filtre —
 * `total_curees`/`total_admises`/`total_decouvertes` le détaillent.
 *
 * ⚠ `total_curees` compte le **seed seul** depuis #678 : une entrée admise
 * bascule dans `total_admises` sans cesser d'être montable. C'est le seul
 * chiffre de ce contrat dont la portée a changé.
 */
export type ProvenanceRegistreMcp = {
  resume: string;
  sources: SourceCitee[];
  revue_le: string;
  tags: string[];
  total: number;
  total_curees: number;
  total_admises: number;
  total_decouvertes: number;
  provenances: [ProvenanceCuree, ProvenanceAdmise, ProvenanceDecouverte];
};

/**
 * L'état d'un secret d'une intégration du pool (#133), sans sa valeur :
 * `present` dit s'il est configuré dans le coffre projet, `valide` s'il est
 * résolvable au montage (un token OAuth expiré ne l'est plus), `ephemere`
 * marque une valeur d'appairage jetable, `expire_le` l'échéance d'un token
 * expirable.
 */
export type EtatSecretPool = {
  cle: string;
  description: string;
  secret: boolean;
  present: boolean;
  valide: boolean;
  ephemere: boolean;
  expire_le: string | null;
};

/**
 * Une intégration du **pool projet** (`GET /api/mcp/pool`, #133) : la
 * déclaration instanciée (`serveur`, secrets masqués) enrichie de son mode
 * d'auth, de sa procédure et de l'état de ses secrets côté coffre projet —
 * jamais une valeur de secret. Le secret est saisi **une seule fois** ici, puis
 * partagé par tout agent qui active l'intégration.
 */
export type IntegrationPoolMcp = {
  id: string;
  serveur: ServeurMcp;
  mode_auth: string | null;
  procedure_url: string;
  curee: boolean;
  /** D'où vient l'entrée qui l'autorise — null si elle n'est plus dans la bibliothèque (#678). */
  source: SourceRegistreMcp | null;
  /** Le geste qui l'autorise, ou celui qui l'a **révoquée** — null pour une curée (#678). */
  admission: TraceAdmissionMcp | null;
  /** Ce que l'amont dit de son entrée depuis l'admission (#678). */
  signaux: SignalAmontMcp[];
  /**
   * Pourquoi ce serveur est monté sans être dans l'allowlist — vide quand tout
   * va bien (#678). Une révocation ne démonte rien : elle laisse cette phrase,
   * qui nomme qui a révoqué, quand, et le geste pour retirer du pool.
   */
  alerte: string;
  secrets: EtatSecretPool[];
};

/** Le pool projet servi par `GET /api/mcp/pool` : ses intégrations + une cause d'erreur. */
export type PoolMcp = {
  integrations: IntegrationPoolMcp[];
  erreur: string | null;
};

/**
 * Ce qu'une migration héritée → pool a fait (`POST /api/mcp/migration/{agent}`,
 * #263) : les intégrations **créées** au pool, celles qui y étaient déjà et ont
 * été **reprises** (même déclaration — le partage entre agents que le pool
 * existe pour permettre), l'ensemble activé de l'agent après coup, et le sort du
 * fichier hérité.
 *
 * Deux listes et non un total : « 2 intégrations ajoutées au projet » serait
 * faux d'une migration qui en a créé une et retrouvé l'autre, et c'est
 * précisément ce que l'écran doit savoir dire.
 */
export type MigrationMcp = {
  agent: string;
  ajoutees: IntegrationPoolMcp[];
  reprises: IntegrationPoolMcp[];
  activations: string[];
  fichier_retire: boolean;
};

/**
 * Le journal des admissions (`GET /api/mcp/admissions`, #678).
 *
 * Deux listes plutôt qu'une à filtrer, parce que ce ne sont pas les mêmes
 * lectures : `admissions` répond à « qu'est-ce qu'on autorise ? », `revoquees` à
 * « qu'a-t-on retiré, et pour quel motif ? ». `politique` nomme qui garde la
 * porte — `defaut: true` veut dire que le geste humain suffit, faux qu'une
 * politique d'entreprise a été branchée. `erreur` porte la cause d'un journal
 * illisible : ce cas-là retire de l'allowlist tout ce qu'il autorisait, il ne se
 * tait pas.
 */
export type JournalAdmissionsMcp = {
  admissions: AdmissionMcp[];
  revoquees: AdmissionMcp[];
  signaux: SignalAmontMcp[];
  politique: { nom: string; module: string; defaut: boolean };
  erreur: string | null;
};

/**
 * Ce qu'une révocation laisse debout (`DELETE /api/mcp/admissions/{id}`, #678).
 *
 * L'entrée sort de l'allowlist, **rien n'est démonté** : `pool.montee` dit si le
 * serveur reste dans le pool projet et `pool.agents` chez qui il est activé.
 * Casser un run en cours pour appliquer une décision d'allowlist serait un
 * remède pire que le mal — ce qui est promis est « jamais sans le dire ».
 */
export type RevocationAdmissionMcp = {
  admission: AdmissionMcp;
  pool: { montee: boolean; agents: string[]; erreur: string | null };
  message: string;
};

/**
 * La politique de permissions d'un agent (`PolitiqueOutils.to_dict`, #110) :
 * allow/ask/deny par outil — noms d'outils intégrés, `mcp__<serveur>` pour un
 * serveur MCP entier, `mcp__<serveur>__<outil>` pour un outil MCP précis.
 * Priorité `deny` > `ask` > `allow` (#580) ; `allow` vide = tout ce que le
 * profil expose est permis ; `ask` suspend l'appel le temps qu'une personne
 * tranche — l'outil n'est pas interdit, il est arbitré. Une politique écrite
 * avant #580 arrive avec `ask` vide, donc sous le régime d'hier.
 *
 * ⚠ `ask` est un **objet** `{outil: décideur}` et non une liste : depuis #586
 * une entrée arbitrée porte **qui la tranche** (`auto` ou `humain`), et
 * `PolitiqueOutils.to_dict` n'émet que cette forme-là — y compris quand toutes
 * ses entrées sont au défaut. Le type disait `string[]` jusqu'à #262, si bien
 * que l'écran plantait à la première politique servie ; la lecture, elle,
 * accepte encore les deux formes côté API.
 *
 * ⚠ `portees` (#1226) **borne** une entrée `ask` : `{"Bash": "projet"}` dit que
 * le cran vaut tant que l'acte reste dans le dossier confié à l'agent, et que
 * le défaut (`humain`) reprend la main dehors. Facultative ici, et à côté
 * d'`ask` plutôt que dans ses valeurs, pour que rien de ce qui lit un décideur
 * n'ait à distinguer deux encodages. Elle se **renvoie telle quelle** quand on
 * réécrit une politique : l'omettre écrit une politique sans portée, ce qui est
 * exactement ce que veut dire « repartir d'une politique vide » et rien d'autre.
 */
export type PolitiquePermissions = {
  allow: string[];
  ask: Record<string, string>;
  portees?: Record<string, string>;
  deny: string[];
};

/**
 * Un outil **réellement exposé** à un agent (`permissions_outils`, #262) : de
 * quoi suggérer une entrée de politique au lieu d'en faire retrouver le nom
 * exact ailleurs. `origine` dit d'où il vient — `integre` (outil du profil du
 * rôle), `maestro` (un verbe du serveur in-process : arbitrage, blocage,
 * courrier) ou `mcp` (un serveur MCP monté pour l'agent, cité en entier, donc
 * couvrant tous ses outils).
 *
 * Une suggestion ne restreint rien : un outil MCP précis se désigne à la
 * frappe, et seule la **forme** de l'entrée est jugée à l'écriture.
 */
export type OutilExpose = {
  nom: string;
  origine: string;
  libelle: string;
};

/**
 * Les trois réglages de modèle d'un agent — ce qu'une surcharge peut porter
 * (#259). `null` n'y est pas un réglage vide mais un réglage **hérité** :
 * l'agent suit ce que le code (ou l'exécution) dit de lui.
 */
export type ReglagesModele = {
  fournisseur: string | null;
  modele: string | null;
  effort: string | null;
};

/**
 * Une fiche du catalogue d'agents (`GET /api/catalogue`, #72) : les agents par
 * défaut du code (`source` « defaut »), ceux du code dont les réglages de
 * modèle ont été **surchargés** (« defaut_surcharge », #259) et les
 * personnalisés persistés (« personnalise »).
 *
 * Les trois réglages servis sont les **effectifs** : la surcharge d'abord, le
 * code ensuite. `herite` nomme ceux qui restent au code — de quoi les marquer
 * comme tels plutôt que de le faire deviner — et `reglages_du_code` dit ce que
 * le code vaut pour chacun, y compris recouvert : c'est ce qu'un retour au
 * défaut rendrait. Sur un agent personnalisé, `herite` est vide et
 * `reglages_du_code` null — il ne tient rien du code, sa définition est son
 * réglage.
 *
 * Les dates : `cree_le` n'est posée que sur les personnalisés ; `modifie_le`
 * porte la date de la définition sur un personnalisé, celle de la surcharge sur
 * un agent du code (null s'il n'en a pas).
 * `modele` null signifie « le modèle par défaut des exécutants » et
 * `fournisseur` est déclaratif au POC (le moteur est mono-fournisseur).
 * `mcp_serveurs` (#104) liste les serveurs MCP **effectifs** montés pour l'agent
 * (héritage `<agent>.json` composé avec le pool activé) ; `mcp_erreur` porte la
 * cause si une source est invalide. `mcp_herites` (#263) porte les serveurs de la
 * **seule** déclaration héritée — ce que la migration ferait passer au pool, servi
 * plutôt que déduit : les retrancher des serveurs montés se fait par leur *nom*,
 * et une intégration renommée à l'ajout ferait alors réapparaître l'héritée.
 * `mcp_pool` (#133) est le **pool projet** des
 * intégrations configurables (avec l'état de leurs secrets), `mcp_pool_erreur`
 * la cause si le pool stocké est invalide, et `mcp_activations` les ids du pool
 * **activés** pour cet agent — de quoi remplacer l'affichage lecture seule par
 * des interrupteurs par agent. `permissions` (#110) porte la politique
 * allow/ask/deny effective appliquée à l'exécution (null : aucune politique —
 * tout permis) ; `permissions_erreur` la cause si la politique stockée est
 * invalide, et `permissions_outils` (#262) les outils réellement exposés à
 * l'agent, servis avec la fiche pour que l'écran suggère ce qu'il y a à
 * désigner.
 * `effort` (#253) est le niveau d'effort demandé au modèle (null : aucun
 * réglage — le régime par défaut du fournisseur) ; ce que le fournisseur retenu
 * admet se lit sur `GET /api/fournisseurs`, jamais dans une liste écrite ici.
 */
export type AgentCatalogue = {
  nom: string;
  role: string;
  competences: string[];
  modele: string | null;
  fournisseur: string | null;
  effort: string | null;
  source: string;
  herite: string[];
  reglages_du_code: ReglagesModele | null;
  cree_le: string | null;
  modifie_le: string | null;
  mcp_serveurs: ServeurMcp[];
  mcp_herites: ServeurMcp[];
  mcp_erreur: string | null;
  mcp_pool: IntegrationPoolMcp[];
  mcp_pool_erreur: string | null;
  mcp_activations: string[];
  permissions: PolitiquePermissions | null;
  permissions_erreur: string | null;
  permissions_outils: OutilExpose[];
  /**
   * Les accords étendus encore en vigueur (#1185) : ce que la personne a approuvé
   * « pour la suite » depuis une validation. Absent d'une API d'avant ce lot, lu
   * alors comme une liste vide.
   */
  permissions_accords?: AccordEtendu[];
};

/**
 * Jusqu'où vaut une approbation (#1185, `maestro.decision_humaine`) : **cet appel**
 * (le défaut, le geste d'avant), ou l'outil pour la suite du **run** ou du
 * **projet**. Choisie par la personne, jamais par défaut.
 */
export type EtendueApprobation = "appel" | "run" | "projet";

/** L'approbation d'un seul appel — le geste par défaut, qui n'envoie rien de plus. */
export const ETENDUE_APPEL: EtendueApprobation = "appel";

/** Les deux étendues qui durent au-delà de l'appel, dans l'ordre de l'écran. */
export const ETENDUES_DURABLES: readonly EtendueApprobation[] = ["run", "projet"];

/**
 * Un **accord étendu** (#1185, `Accord.to_dict`) : cet outil, par cet agent, n'est
 * plus redemandé pour la suite d'un run (`run_id`) ou du projet. `tache_id` est la
 * demande sur laquelle il a été donné, `accorde_le` l'instant (ISO UTC).
 */
export type AccordEtendu = {
  id: string;
  agent: string;
  outil: string;
  etendue: EtendueApprobation;
  run_id: string;
  tache_id: string;
  accorde_le: string;
};

/** La fiche avec sa définition complète (`GET /api/catalogue/{nom}`). */
export type AgentCatalogueDetail = AgentCatalogue & { playbook: string };

/**
 * Un fait mesuré sur le poste par la sonde (#487) : un CLI résolu sur le `PATH`,
 * un serveur de modèles local qui répond, une clé présente dans l'environnement.
 * N'existe que pour ce qui est **présent** — un poste nu rend zéro constat.
 * `utilisable` distingue le présent-et-prêt du présent-mais-empêché (un serveur
 * qui écoute sans répondre, un endpoint distant que la sonde ne joint pas), et
 * `incertitude` dit ce qu'elle ne peut pas savoir plutôt que de le deviner :
 * jamais la valeur d'une clé, jamais la version d'un binaire qu'il faudrait
 * lancer pour la lire.
 */
export type ConstatPoste = {
  /** « cli », « serveur_local » ou « cle ». */
  genre: string;
  cle: string;
  libelle: string;
  fournisseur: string | null;
  utilisable: boolean;
  detail: string;
  origine: string | null;
  modeles: string[];
  incertitude: string | null;
};

/**
 * Un fournisseur du catalogue (`GET /api/fournisseurs`, #253 + #487) : le
 * registre du code dit qu'il est **supporté** et annonce sa gamme, la sonde dit
 * s'il est **présent ici**. Les deux colonnes ne se confondent jamais — c'est ce
 * qui permet de proposer un fournisseur armé sur cette machine sans cacher celui
 * qui ne l'est pas encore, et c'est aussi pourquoi la fiche du registre est
 * **reprise telle quelle** (`Fournisseur`) au lieu d'être recopiée : `modeles`
 * est ce que Maestro annonce, `modeles_ici` ce que la sonde a vu.
 */
export type FournisseurCatalogue = Fournisseur & {
  supporte: boolean;
  present_ici: boolean;
  utilisable_ici: boolean;
  /** Les modèles que la sonde a **vus ici** (un serveur local les nomme). */
  modeles_ici: string[];
  constats: ConstatPoste[];
};

/**
 * Le catalogue complet. `hors_registre` porte ce que le poste a de plus que
 * Maestro — un agent CLI tiers non branché (docs/34) : montré, jamais proposé.
 * `incertitudes` porte ce qui pèse sur les **absences** (le `PATH` du process
 * qui sert l'API n'est pas celui de votre terminal).
 */
export type CatalogueFournisseurs = {
  fournisseurs: FournisseurCatalogue[];
  hors_registre: ConstatPoste[];
  incertitudes: string[];
};

/**
 * Les champs éditables d'un agent personnalisé (#73) : le corps de
 * `POST /api/catalogue` (avec le nom en plus) et de `PUT /api/catalogue/{nom}`
 * (le nom vit dans l'URL — c'est la clé de routage, il ne change pas).
 */
export type DefinitionAgent = {
  role: string;
  competences: string[];
  playbook: string;
  modele: string | null;
  fournisseur: string | null;
  /**
   * Le niveau d'effort demandé au modèle (#253). **Facultatif** dans le corps —
   * l'API le met à null quand il est absent —, le temps que le formulaire le
   * propose ; les valeurs recevables se lisent sur `GET /api/fournisseurs`.
   */
  effort?: string | null;
};

/**
 * Une définition d'agent **proposée** (`POST /api/catalogue/generation`, #257).
 *
 * Ce n'est pas un agent : rien n'a été créé côté backend, et rien ne le sera
 * tant que l'utilisateur n'aura pas cliqué « Créer l'agent » — c'est le principe
 * des propositions de playbook (#111/#140) appliqué à la définition entière. Les
 * champs arrivent donc dans le formulaire comme un **brouillon**, modifiable,
 * régénérable, abandonnable.
 *
 * `nom` est une commodité (libre au moment de la réponse, pas réservé pour
 * autant) ; `fournisseur` et `modele` sont `null` quand le modèle n'a rien
 * proposé que le registre reconnaisse — un champ vide, que le formulaire lit
 * « réglages par défaut », jamais un nom inventé. `intention` est la phrase dont
 * la proposition est née : c'est ce que l'écran ré-affiche pour régénérer.
 */
export type DefinitionAgentProposee = {
  intention: string;
  nom: string;
  role: string;
  competences: string[];
  playbook: string;
  fournisseur: string | null;
  modele: string | null;
};

/**
 * Un modèle annoncé par un fournisseur (`GET /api/fournisseurs`, #253).
 *
 * `nom` est l'identifiant à écrire dans `DefinitionAgent.modele` (la chaîne
 * exacte qu'attend le fournisseur), `libelle` le nom lisible. `efforts` liste
 * les niveaux d'effort admis **sur ce modèle** : une liste vide dit que ce
 * modèle ne se règle pas en effort, pas qu'on l'ignore.
 */
export type ModeleFournisseur = {
  nom: string;
  libelle: string;
  efforts: string[];
};

/**
 * Un fournisseur de modèles disponible (`GET /api/fournisseurs`, #253).
 *
 * La source est le **registre des fournisseurs** du moteur : un fournisseur qui
 * s'y inscrit apparaît ici, donc à l'écran, sans qu'aucune liste ne soit écrite
 * côté front. `nom` est l'identifiant à écrire dans `DefinitionAgent.fournisseur`.
 *
 * `modeles` est la gamme annoncée et `modeles_libres` dit qu'un nom **hors**
 * gamme reste recevable — les deux se lisent ensemble : gamme vide *et* libre
 * (le cas d'`openai`, qui fédère des endpoints aux nommages hétéroclites) veut
 * dire « saisis le nom que sert ton endpoint », là où gamme vide et fermée
 * voudrait dire « rien à proposer ».
 *
 * C'est la **moitié registre** de `FournisseurCatalogue`, qui l'étend des
 * colonnes du poste (#487) : la route en rend une seule ligne par fournisseur,
 * ce type dit ce qu'elle en doit au code plutôt qu'à la machine.
 *
 * `acces` (#1609) sont les chemins par lesquels Maestro sait atteindre ce
 * fournisseur ; `outille` dit s'il fait travailler un agent avec ses outils
 * (lire, écrire, exécuter, serveurs MCP), ou seulement converser ; `images`
 * (#1757) dit s'il sait transmettre une image au modèle.
 */
export type Fournisseur = {
  nom: string;
  modeles: ModeleFournisseur[];
  modeles_libres: boolean;
  acces: AccesFournisseur[];
  outille: boolean;
  images: boolean;
};

/**
 * Un chemin vers un fournisseur (`AccesFournisseur.to_dict`, #1609) : l'abonnement
 * par Claude Code, une clé d'API, un serveur de modèles sur le poste.
 *
 * `secret` est le **nom** de la variable que la clé remplit — jamais sa valeur,
 * qui ne quitte pas le coffre du poste. `adresse` est le nom de la variable de
 * l'adresse quand l'accès en a une, `adresse_defaut` celle qu'il prend sans
 * réglage. `temoins` sont les clés des constats de la sonde du poste
 * (`ConstatPoste.cle`) qui disent l'accès **présent ici** — présent, pas éprouvé.
 * `connexion` est la commande qu'une personne lance dans un terminal pour
 * connecter l'accès sur ce poste, telle que l'API l'a trouvée (#1515), ou `null`
 * quand l'accès n'en demande pas. `opens_login` dit que l'API sait ouvrir cette
 * connexion elle-même, depuis l'écran (#1704, `POST /api/fournisseurs/login`).
 */
export type AccesFournisseur = {
  id: string;
  libelle: string;
  secret: string | null;
  cle_requise: boolean;
  adresse: string | null;
  adresse_defaut: string | null;
  temoins: string[];
  connexion: string | null;
  opens_login: boolean;
};

/** Les états d'une connexion ouverte par l'API (`maestro.providers.login.LOGIN_STATES`). */
export type EtatConnexion = "pending" | "connected" | "failed" | "cancelled";

/**
 * Une connexion d'accès ouverte par l'API (#1704) : `pending` tant que la page
 * d'autorisation attend la personne, puis son issue. `url` est cette page, que
 * l'écran rouvre au besoin ; `detail` est un fait typé (un code de sortie), jamais
 * un texte d'outil.
 */
export type ConnexionAcces = {
  provider: string;
  access: string;
  state: EtatConnexion;
  url: string | null;
  detail: string;
};

/** Les motifs d'une épreuve (`maestro.providers.base.MOTIFS_EPREUVE`). */
export type MotifEpreuve =
  | "ok"
  | "outil-absent"
  | "authentification"
  | "facturation"
  | "limite"
  | "requete"
  | "injoignable"
  | "serveur"
  | "inconnu";

/**
 * Le verdict d'une épreuve (`Epreuve.to_dict`, #1609). Le motif est **lu dans
 * des champs typés** de la réponse du fournisseur, jamais dans un texte ;
 * `precision` dit ce qui l'a établi (un statut HTTP, un type d'erreur).
 */
export type Epreuve = {
  ok: boolean;
  motif: MotifEpreuve;
  precision: string;
};

/** Ce que `POST /api/fournisseurs/epreuve` rend : le verdict, et le modèle interrogé. */
export type ResultatEpreuve = {
  epreuve: Epreuve;
  modele: string;
};

/**
 * Le fournisseur par défaut du poste (`GET /api/fournisseurs/defaut`, #1609).
 *
 * `choix` est ce qui a été enregistré dans les Paramètres (null : rien) ;
 * `effectif` ce que l'exécution utilise **maintenant** — il diffère du choix
 * quand une variable de l'environnement l'impose, et `environnement` dit
 * lesquelles (la valeur, jamais pour une clé). `cles` nomme les clés que le
 * coffre du poste garde.
 */
export type EtatFournisseurDefaut = {
  choix: {
    fournisseur: string;
    acces: string;
    modele: string | null;
    adresse: string | null;
    eprouve_le: string;
    pose_le: string;
  } | null;
  effectif: {
    fournisseur: string;
    acces: string | null;
    modele: string | null;
    modele_par_defaut: string | null;
  };
  environnement: { variable: string; valeur: string | null }[];
  cles: string[];
};

/** Un choix saisi à l'écran : ce qu'on éprouve, puis ce qu'on enregistre. */
export type DemandeFournisseurDefaut = {
  fournisseur: string;
  acces: string;
  modele: string | null;
  adresse: string | null;
  /** Seulement quand la personne vient de la taper : sinon, celle du coffre. */
  cle: string | null;
};

/**
 * Un choix offert par une question d'outillage (`Option.to_dict`, #1031).
 *
 * `raison` est **ce que ce choix-là entraîne**, en une ligne — pas un argument de
 * vente. C'est elle que la carte pose sous le libellé de l'option, et elle y va
 * option par option : la veille de #1031 l'a retenue du sondage de Slack Block Kit,
 * où chaque ligne porte son explication plutôt qu'une légende commune.
 *
 * Depuis #1147 les options sont **écrites pour le projet** par le modèle : `valeur`
 * est la valeur concrète du sujet (une commande, un fichier), pas un code de
 * catalogue — l'écran n'en connaît aucune d'avance.
 */
export type OptionOutillage = {
  valeur: string;
  libelle: string;
  raison: string;
};

/**
 * Une question qui décide de l'outillage d'un projet neuf
 * (`QuestionOutillage.to_dict`, #1031).
 *
 * `recommande` est la valeur que Maestro propose, `pourquoi` **ce qui, dans ce
 * projet, l'a désignée** — les deux voyagent ensemble parce que séparés ils
 * mentent : une recommandation sans sa cause se lit comme un défaut arbitraire.
 *
 * Une question **sans options** (la première, « Qu'est-ce que ce projet ? ») se
 * répond avec ses mots seulement ; toutes les autres le permettent aussi (#1147).
 *
 * Il n'y a plus de `total` : le plafond fixe de #1031 est retiré, le questionnaire
 * s'arrête quand plus rien ne manque. `rang` dit combien de réponses précèdent
 * celle-ci, plus un — jamais combien il en reste, que personne ne sait d'avance.
 *
 * `proposition` (#1533) fait de la question **la proposition de l'outillage entier** :
 * sans options, elle se retient d'un geste (`PROPOSITION_RETENUE`, `lib/outillage`) ou
 * se corrige avec ses mots. Absente d'une question ordinaire.
 */
export type QuestionOutillage = {
  cle: string;
  intitule: string;
  options: OptionOutillage[];
  recommande: string;
  pourquoi: string;
  rang: number;
  proposition?: ElementProposeOutillage[];
};

/**
 * Un élément de la proposition d'outillage (`Proposee.to_dict`, #1533) : ce que Maestro
 * propose pour un sujet que rien de ce qui a été dit ne tranche.
 *
 * `valeur` est ce qui sera écrit (une commande, un fichier), `libelle` le nom qui la
 * lit (« Vitest » pour `npm test`), `raison` ce qui, **dans ce projet**, la désigne.
 * `sujet` et `commande` sont servis par le moteur, comme sur un `ChoixOutillage` ;
 * `absents` nomme les programmes que le poste n'a pas (#1343) — la raison le dit déjà.
 */
export type ElementProposeOutillage = {
  cle: string;
  valeur: string;
  libelle: string;
  raison: string;
  sujet: string;
  commande: boolean;
  outils?: string[];
  absents?: string[];
  pour?: string;
};

/**
 * Une réponse d'outillage, ou un constat compris (`Choix.to_dict`, #1031, #1147).
 *
 * Trois provenances : **cliquée** (une option), **tapée** (`libre` : ce que la
 * personne a dit avec ses mots, enregistré tel quel), **comprise** (`deduit` : ce
 * que le modèle a tiré de tout ce qui a été dit, `parce_que` portant sa cause).
 * `sujet` est le nom du sujet à l'écran (« tests », « forge ») — servi par le
 * moteur, seul à tenir le schéma de l'outillage ; `commande` dit que la valeur est
 * une commande, que l'écran rend en chasse fixe.
 */
export type ChoixOutillage = {
  cle: string;
  valeur: string;
  deduit: boolean;
  parce_que: string;
  libre?: boolean;
  sujet?: string;
  commande?: boolean;
};

/* ⚠ La **recommandation** d'outillage n'a plus de type ici, et ce n'est pas un trou
   (#1161) : l'écran ne lit plus de liste d'entrées à cocher. L'outillage se construit
   dans la conversation, une pièce à la fois (`PieceProposee`, plus bas), et c'est le
   serveur qui tient la recommandation d'où chaque pièce sort. Les routes
   `…/outillage/analyse`, `…/recommandation` et `…/generation` restent servies ;
   aucun écran ne les appelle, et leur donner un client sans lecteur le ferait vieillir
   sans que rien ne le signale. */

/**
 * Un message du fil de chat utilisateur ↔ agent (`MessageChat.to_dict`, #84) :
 * `agent` est le fil d'appartenance (le nom d'agent du catalogue), `auteur`
 * l'émetteur — `utilisateur` ou ce même nom d'agent.
 *
 * Depuis #482 un message peut porter des **sources** — la matière que
 * l'utilisateur y a déposée, telle que la chaîne d'ingestion l'a résolue — et le
 * **rapport de lecture** (#316) de cette matière. Les deux sont facultatifs : un
 * fil écrit avant ce lot n'en a pas, et un message de texte rend `[]` et `null`.
 *
 * Le Markdown extrait, lui, ne vient **pas** : il est fait pour un prompt et non
 * pour un écran (`Lecture.to_dict` applique déjà la même règle). Ce qui se lit
 * ici, c'est ce que Maestro a lu et ce que ça coûte — pas le contenu.
 *
 * `run_id`/`tache_id` (#268) rattachent au message **ce qui en découle** : le run
 * que l'orchestration a ouvert en répondant. Chaînes vides partout ailleurs — un
 * message ordinaire ne rattache rien. Ce que le message **embarque** et ce qu'il
 * **ouvre** sont deux questions distinctes, portées par le même objet.
 *
 * `conversation` (#694) est le fil d'appartenance **à l'intérieur** de l'agent,
 * comme `agent` l'est à l'intérieur du dépôt. L'API le sert toujours ; il est
 * facultatif ici parce que les fils simulés des tests n'ont pas à le porter pour
 * que le composant les rende.
 *
 * `proposition` (#943) est la troisième question que le même objet porte : ce
 * que le message **demande**. C'est l'objectif qu'une réponse de
 * l'orchestration soumet à l'accord — la reformulation qu'elle enverrait au
 * run —, et c'est ce qui fait exister une demande de cadrage ailleurs que dans
 * une phrase. Vide partout ailleurs ; ce n'est **pas** lui qui dit si la
 * demande tient encore (`propositionEnAttente`, `lib/brief`).
 *
 * `question`/`choix` (#1031) sont la **quatrième**, et elle est double parce qu'un
 * questionnaire a deux moitiés : ce qu'un message **demande** (`question`, sur un
 * message d'agent) et ce qu'il **répond** (`choix`, sur un message d'utilisateur).
 * `null` partout ailleurs, et ce n'est pas `question` qui dit si la demande tient
 * encore (`questionEnAttente`, `lib/outillage`).
 *
 * `recrutement` (#1146) est la cinquième : l'**équipe** qu'un message de
 * l'orchestration demande de valider, pour un projet qui n'a encore aucun agent
 * et dont on vient de demander un travail — à la place d'un run qui n'aurait
 * personne pour prendre ses tâches. `null` partout ailleurs, jamais sur le même
 * message qu'une proposition, et l'attente se lit par `recrutementEnAttente`
 * (`lib/equipe`).
 */
/**
 * Une chose que l'interlocuteur a **faite** pour écrire sa réponse (#1223) : une
 * lecture du projet, une recherche, le détail complet d'un run relu.
 *
 * `libelle` est la ligne qui s'affiche — « A lu « README.md » » —, écrite du
 * point de vue de qui le regarde travailler ; `detail` est ce que la lecture a
 * rendu, déjà borné côté canal, et qui ne se lit **qu'au dépli**. Un `detail`
 * vide est normal : une lecture peut n'avoir rien trouvé.
 */
export type EtapeFil = {
  libelle: string;
  detail: string;
};

/**
 * Le projet que l'orchestration propose de déclarer (`chat.DemandeProjet`, #1294),
 * **déjà vérifié** par l'API : la carte le montre tel quel, et l'accord déclare
 * exactement ceci.
 *
 * `racine` est le dossier, absolu et en POSIX comme toute racine servie.
 * `deja_versionne` est constaté sur le disque — un dossier importé qui a déjà son
 * `.git` —, `versionner` est la mise sous Git proposée, jamais imposée. Chaque
 * choix porte sa raison, écrite par le modèle pour ce projet-là.
 *
 * `ajustements` est ce que la vérification a changé à la proposition (un nom
 * pris, un dossier occupé, Git absent), en phrases : c'est un fait du code, à
 * montrer tel quel sur la carte.
 */
export type DemandeProjet = {
  nom: string;
  racine: string;
  origine: string;
  versionner: boolean;
  deja_versionne: boolean;
  raison_nom: string;
  raison_dossier: string;
  raison_versionnement: string;
  ajustements: string[];
};

/**
 * Ce qu'un accord a **déclaré** (`chat.ProjetCree`, #1294) — relu de la fiche que
 * la déclaration a rendue. C'est lui que la porte lit pour **ouvrir** le projet
 * qui vient de naître. `versionnement_refuse` porte la cause quand la mise sous
 * Git proposée a échoué alors que le projet, lui, est déclaré.
 */
export type ProjetCree = {
  id: string;
  nom: string;
  racine: string;
  origine: string;
  versionne: boolean;
  versionnement_refuse: string;
};

/**
 * Ce qu'un run proposé engagerait (`estimation.EstimationRun`, #1184) : les tâches
 * attendues et la fourchette de dépense, découpage compris — la méthode et les
 * coûts de référence d'`estimerSuite` (`lib/estimation`), chiffrés côté API parce
 * que le fil en parle aussi. `estimees` est faux quand le compte n'est que le
 * plancher, faute d'estimation du modèle : ce n'est pas la même chose à dire.
 */
export type EstimationRun = {
  taches: number;
  bas_usd: number;
  haut_usd: number;
  estimees: boolean;
};

/**
 * Le projet d'une proposition de run (`chat.ProjetVise`, #1180) — son identifiant,
 * que l'exécution suit, et le nom et le dossier que la carte affiche, lus sur la
 * fiche au moment de proposer.
 */
export type ProjetVise = {
  id: string;
  nom: string;
  racine: string;
};

/**
 * Une pièce d'outillage que le fil propose d'écrire (`chat.PieceProposee`, #1161),
 * **déjà vérifiée** : ses commandes ont été jouées avant la carte.
 *
 * `texte_avant` est ce que le disque porte aujourd'hui à ce chemin (vide : rien),
 * `texte_apres` ce qu'il portera — le fichier entier ; l'écran en tire le diff
 * (`lib/diff`). `sort` dit ce que le geste fera au chemin : le créer (`cree`),
 * réécrire un fichier que Maestro a posé (`reecrit`), ou ajouter son bloc à un
 * fichier du projet (`bloc`). `correction` est la phrase de la personne que cette
 * version porte ; `echec` n'est pas vide quand une commande **corrigée** a échoué à
 * l'exécution — la version ne s'écrit pas (`ecrivable`). `empreinte` désigne cette
 * version : le geste la rend, et un double clic tombe sur le refus.
 */
export type PieceProposee = {
  projet_id: string;
  projet_nom: string;
  cible: string;
  chemin: string;
  nom: string;
  nature: string;
  raison: string;
  texte_avant: string;
  texte_apres: string;
  sort: "cree" | "reecrit" | "bloc" | string;
  verifications: VerificationOutillage[];
  correction: string;
  echec: string;
  ecrivable: boolean;
  empreinte: string;
  rang: number;
  total: number;
  regime: string;
  /** Les commandes de cette version que la personne a **dites** — absent : aucune. */
  corrigees?: string[];
  /**
   * Les commandes de cette version que **Maestro propose** (#1381) : à la revue d'après
   * un run, celle que l'outillage écrivait avait échoué, il a lu celle que le projet
   * construit montre et l'a jouée avant de la montrer. Absent : aucune.
   */
  proposees?: string[];
  /** Les fichiers du projet où Maestro a lu les commandes qu'il propose — absent : aucun. */
  lues_dans?: string[];
};

/**
 * Ce qu'un geste a fait d'une pièce (`chat.PieceEcrite`, #1161) : écrite, écartée,
 * ou pas écrite avec sa raison. Porté par la réponse, sous la bulle.
 */
export type PieceEcrite = {
  projet_id: string;
  chemin: string;
  nom: string;
  etat: string;
  raison: string;
  cible: string;
  regime: string;
  /** L'empreinte du contenu **proposé** — ce qui garde une pièce tranchée de revenir. */
  empreinte: string;
  ecrite: boolean;
};

/** Les trois décisions qu'un geste rend sur une pièce (`chat.DECISIONS_PIECE`). */
export type DecisionPiece = "ecrire" | "passer" | "plus-tard";

/**
 * Les quatre gestes qu'un run reçoit depuis le fil (`controltower.gestes`, #1179) —
 * les verbes des boutons des écrans des runs, passés par le même service.
 */
export type GesteRun = "pause" | "reprise" | "annulation" | "relance";

/**
 * Un run **tel que le fil l'a montré** (`chat.RunVise`, #1179) : celui qu'une carte
 * vise, ou celui qu'un geste vient de relire. Recopié du résumé au moment où le fil
 * en parle — une carte montre le run sur lequel on dit oui, le fait d'après le geste
 * l'état qu'il a relu. `etat` est cet état en mots, pour le modèle ; l'écran relit
 * `statut`, `en_pause` et `pause_depuis` avec ses propres libellés.
 */
export type RunVise = {
  run_id: string;
  titre: string;
  statut: string;
  en_pause: boolean;
  pause_depuis: string | null;
  etat: string;
};

/**
 * Un geste sur un run **proposé** à la confirmation (`chat.GesteRunPropose`,
 * #1179). `bornes` ne vaut que pour une relance — le seul geste qui ouvre un run —,
 * `null` ailleurs et sur une relance qui n'en change aucune.
 */
export type GesteRunPropose = {
  action: GesteRun | string;
  run: RunVise;
  bornes: BornesRun | null;
};

/**
 * Ce qu'un geste confirmé a **donné** (`chat.GesteRunFait`, #1179) : le run relu
 * juste après, le nouveau run d'une relance, ou le refus du service — alors rien
 * n'a été fait, et `refus` dit pourquoi.
 */
export type GesteRunFait = {
  action: GesteRun | string;
  run: RunVise;
  nouveau: RunVise | null;
  refus: string;
};

/**
 * Les trois règlements qu'une attente reçoit depuis le fil (`controltower.reglements`,
 * #1183) : répondre à la question d'un agent, approuver ou refuser une validation —
 * par le même service que leurs écrans.
 */
export type Reglement = "reponse" | "approbation" | "refus";

/**
 * Une attente **telle que le fil l'a montrée** (`reglements.AttenteVisee`, #1183) : la
 * question d'un agent ou la validation d'un acte, recopiée au moment où le fil en
 * parle. `objet` est ce qu'on tranche en une ligne — la question, ou l'acte (outil et
 * arguments) — ; `outil` n'est rempli que pour un acte ; `hypothese` et `echeance` ne
 * valent que pour une question.
 */
export type AttenteVisee = {
  genre: "question" | "validation" | string;
  identifiant: string;
  agent: string;
  role: string;
  titre: string;
  objet: string;
  run_id: string;
  outil: string;
  hypothese: string;
  echeance: string;
};

/**
 * Le règlement d'une attente **proposé** à la confirmation (`reglements.ReglementPropose`,
 * #1183). `texte` est la réponse que l'agent lira, ou la raison d'un refus — vide sur
 * une approbation et sur un refus sans raison. `suite` est ce que le règlement fera,
 * dit par le service qui le fera — les mots mêmes du fait d'après (`ReglementFait`).
 */
export type ReglementPropose = {
  action: Reglement | string;
  attente: AttenteVisee;
  texte: string;
  suite: string;
};

/**
 * Ce qu'un règlement confirmé a **donné** (`reglements.ReglementFait`, #1183) : ce qui est
 * parti (`texte`), ce que le service dit qu'il en sort (`suite` — « la tâche reprend »),
 * ou le refus du service — alors rien n'est parti, et `refus` dit pourquoi.
 */
export type ReglementFait = {
  action: Reglement | string;
  attente: AttenteVisee;
  texte: string;
  suite: string;
  refus: string;
};

export type MessageChat = {
  agent: string;
  auteur: string;
  contenu: string;
  horodatage: string;
  run_id: string;
  tache_id: string;
  /** Ce que l'interlocuteur a lu pour écrire ce message (#1223) — absent ou vide : rien. */
  etapes?: EtapeFil[];
  /** L'objectif soumis à l'accord par ce message (#943) — vide : aucune demande. */
  proposition?: string;
  /**
   * Le projet où travaillera le run proposé (#1180), écrit au moment de proposer —
   * c'est là que l'accord l'ouvre, quelle que soit la fenêtre du clic. `null` ou
   * absent : aucune proposition, ou une proposition écrite avant ce ticket.
   */
  projet_vise?: ProjetVise | null;
  /** La question d'outillage que ce message pose (#1031) — `null` : aucune. */
  question?: QuestionOutillage | null;
  /** La réponse d'outillage que ce message porte (#1031) — `null` : aucune. */
  choix?: ChoixOutillage | null;
  /**
   * Ce que Maestro a compris du projet à ce tour (#1147) — sur une question
   * d'outillage ou la conclusion du questionnaire ; absent ou vide ailleurs.
   */
  comprehension?: ChoixOutillage[];
  /** L'équipe que ce message demande de valider (#1146) — `null` : aucune. */
  recrutement?: DemandeRecrutement | null;
  /** L'équipe qu'un geste a créée, portée par la réponse (#1262) — `null` : aucune. */
  equipe?: EquipeRecrutee | null;
  /** Le projet que ce message propose de déclarer (#1294) — `null` : aucun. */
  projet_propose?: DemandeProjet | null;
  /** Le projet qu'un accord a déclaré, porté par la réponse (#1294) — `null` : aucun. */
  projet_cree?: ProjetCree | null;
  /** La pièce d'outillage que ce message propose d'écrire (#1161) — `null` : aucune. */
  piece?: PieceProposee | null;
  /** Ce qu'un geste a fait de la pièce d'avant (#1161) — `null` : rien. */
  piece_ecrite?: PieceEcrite | null;
  /** Ce qu'une phrase a corrigé de l'outillage (#1161) — absent ou vide : rien. */
  corrections?: ChoixOutillage[];
  /** Le geste sur un run que ce message propose de confirmer (#1179) — `null` : aucun. */
  geste_run?: GesteRunPropose | null;
  /** Ce qu'un geste confirmé a donné, porté par la réponse (#1179) — `null` : rien. */
  geste_fait?: GesteRunFait | null;
  /** Les runs qu'une demande ambiguë pouvait viser (#1179) — absent ou vide : aucun. */
  runs_candidats?: RunVise[];
  /** Le règlement d'une attente que ce message propose de confirmer (#1183) — `null` : aucun. */
  reglement?: ReglementPropose | null;
  /** Ce qu'un règlement confirmé a donné, porté par la réponse (#1183) — `null` : rien. */
  reglement_fait?: ReglementFait | null;
  /** Les attentes qu'une demande ambiguë pouvait viser (#1183) — absent ou vide : aucune. */
  attentes_candidates?: AttenteVisee[];
  /**
   * Ce que le run proposé engagerait, en ordre de grandeur (#1184) — accompagne
   * `proposition`, chiffré au moment de proposer. `null` ou absent : aucune
   * proposition, ou une proposition écrite avant ce ticket.
   */
  estimation?: EstimationRun | null;
  /**
   * Les bornes **appliquées** au run que ce message a ouvert (#1184) — ce que le
   * lanceur a reçu, « aucune » comprise, qu'un clic ou une phrase les ait posées.
   * `null` ou absent : ce message n'a ouvert aucun run.
   */
  bornes?: BornesRun | null;
  /** La conversation d'appartenance (#694) — `origine` pour celle d'un agent par défaut. */
  conversation?: string;
  /** La matière résolue que le message embarque (#482) — absente ou vide : aucune. */
  sources?: SourceResolue[];
  /** Le rapport de lecture de cette matière (#316) — `null` quand il n'y en a pas. */
  rapport?: RapportLecture | null;
};

/**
 * Une conversation d'un fil (`Conversation.to_dict`, #694) — sa carte, pas son
 * contenu : de quoi peupler un historique sans charger un seul message.
 *
 * `titre` est **dérivé** du premier message et vaut `""` tant que rien n'a été
 * dit — c'est l'écran qui décide comment appeler un fil vierge. `derniere` est
 * la dernière activité, celle qui ordonne : la première conversation servie est
 * donc celle qu'un envoi sans précision rejoindrait.
 *
 * Nommée `ConversationChat` et non `Conversation` — comme `FilChat`,
 * `MessageChat` et `FragmentChat` — parce qu'un composant du dépôt porte déjà
 * ce nom-là (`components/Conversation.tsx`) : l'écran qui affichera l'historique
 * importera les deux.
 */
export type ConversationChat = {
  agent: string;
  id: string;
  titre: string;
  debut: string;
  derniere: string;
  messages: number;
};

/** Les conversations d'un fil (`GET /api/chat/{agent}/conversations`, #694). */
export type ConversationsChat = {
  agent: string;
  role: string;
  /** La plus récente d'abord ; jamais vide — un agent a toujours son `origine`. */
  conversations: ConversationChat[];
};

/** Le fil complet d'un agent (`GET /api/chat/{agent}`, #84). */
export type FilChat = {
  agent: string;
  role: string;
  /** La conversation servie (#694) — celle demandée, sinon la plus récente. */
  conversation?: string;
  messages: MessageChat[];
};

/** La conversation qu'un agent a par défaut (maestro/controltower/chat.py, #694). */
export const CHAT_CONVERSATION_ORIGINE = "origine";

/** L'auteur « humain » d'un message du fil (maestro/controltower/chat.py, #84). */
export const CHAT_AUTEUR_UTILISATEUR = "utilisateur";

/** Provenances d'un playbook (maestro/controltower/app.py, #76). */
export const PLAYBOOK_SOURCE_DEFAUT = "defaut";
export const PLAYBOOK_SOURCE_STOCKAGE = "stockage";

/**
 * Provenances d'une fiche du catalogue d'agents (maestro/agents/store.py, #72).
 * **Trois** depuis #259 : un agent du code dont on a surchargé les réglages de
 * modèle n'est ni tout à fait « du code » — il ne suit plus le code sur ces
 * points-là — ni « personnalisé », puisqu'il n'a pas été dupliqué.
 */
export const AGENT_SOURCE_DEFAUT = "defaut";
export const AGENT_SOURCE_SURCHARGE = "defaut_surcharge";
export const AGENT_SOURCE_PERSONNALISE = "personnalise";

/** Vrai pour un agent défini par le code, surchargé ou non (#259). */
export function estAgentDuCode(source: string): boolean {
  return source === AGENT_SOURCE_DEFAUT || source === AGENT_SOURCE_SURCHARGE;
}

/** Statuts d'agent exposés par l'API (maestro/controltower/state.py). */
export const AGENT_LIBRE = "libre";
export const AGENT_OCCUPE = "occupe";

/** États portés par un événement `agent.capacite` (#86, maestro/controltower/state.py). */
export const CAPACITE_ACTIVE = "active";
export const CAPACITE_DESACTIVE = "desactive";

/** Statuts d'une demande de validation humaine (maestro/controltower/state.py). */
export const VALIDATION_EN_ATTENTE = "en_attente";
export const VALIDATION_APPROUVEE = "approuvee";
export const VALIDATION_REFUSEE = "refusee";

/**
 * Statuts d'une **question d'agent** (#1023, maestro/controltower/state.py).
 *
 * Deux, et non trois : il n'y a rien à refuser — une question ne soumet aucun
 * acte. Et pas de « sans réponse » non plus, alors que l'agent, lui, reprend à
 * la borne : la question **reste posée** tant que personne n'y a répondu, une
 * réponse tardive servant encore. C'est `echeance` qui dit à l'écran que l'agent
 * est reparti, jamais un changement de statut.
 */
export const QUESTION_EN_ATTENTE = "en_attente";
export const QUESTION_REPONDUE = "repondue";

/** Types d'événements diffusés (maestro/controltower/events.py). */
export const EVENEMENT_TACHE_STATUT = "tache.statut";
export const EVENEMENT_TACHE_REASSIGNATION = "tache.reassignation";
/** #187 : rattache une tâche à son ticket externe — ne porte que `ticket`. */
export const EVENEMENT_TACHE_REFERENCE = "tache.reference";
/**
 * #835 : ce qu'une tâche **en cours** a consommé jusqu'ici — `usage` en est le
 * cumul, `cout_usd` le raccourci, `detail` la phrase (« 12 480 tokens · 3
 * tour(s) · coût pas encore tarifé »). Ni statut ni agent ne changent : une
 * tâche qui dépense ne change pas de colonne. Un type à lui parce que son usage
 * est un **cumul** que l'`agent.activite` n'aurait pas su distinguer d'une part.
 */
export const EVENEMENT_TACHE_USAGE = "tache.usage";
/**
 * Ce qui **bute** sur une tâche, sans la faire changer de colonne : le blocage
 * qu'un agent déclare en travaillant encore (#719, statut `blocage_signale`), et
 * le **rôle qui manque** à l'équipe du projet pour seulement la prendre (#1041,
 * statut `role_manquant`). Un seul type parce que c'est un seul fait — ça
 * n'avance pas, et il faut quelqu'un —, deux statuts parce que ce n'est pas la
 * même personne qu'il faut : quelqu'un qui débloque, ou quelqu'un à recruter
 * (hors du run, docs/37 §3.5). La phrase est dans `detail`, composée par le
 * backend.
 */
export const EVENEMENT_TACHE_BLOCAGE = "tache.blocage";
/**
 * #1024 : ce qu'un agent a **tranché seul**, hors de son brief — `detail` la
 * décision, `titre` « Décision de l'agent — <tâche> », `statut`
 * `decision_autonome`. La lecture Décisions (#1026) les liste ; le journal les dit.
 */
export const EVENEMENT_TACHE_DECISION = "tache.decision";
export const EVENEMENT_AGENT_ACTIVITE = "agent.activite";
export const EVENEMENT_AGENT_CAPACITE = "agent.capacite";
export const EVENEMENT_MESSAGE_INTER_AGENTS = "message.inter_agents";
export const EVENEMENT_VALIDATION_DEMANDE = "validation.demande";
export const EVENEMENT_VALIDATION_DECISION = "validation.decision";
/**
 * #1023 : la **question libre** d'un agent, et ce qui lui revient. Canal
 * distinct de `validation.*` — celui-là transporte un booléen sur un acte,
 * celui-ci du texte sur une question, pendant une tâche (docs/32 §5.2).
 */
export const EVENEMENT_QUESTION_DEMANDE = "question.demande";
export const EVENEMENT_QUESTION_REPONSE = "question.reponse";
export const EVENEMENT_CHAT_MESSAGE = "chat.message";
/**
 * #1534 : ce que le **fil** a dépensé pour un projet, hors de tout run — sa
 * déclaration, une question d'outillage, l'équipe, un récit de fin de run.
 * `titre` dit ce qui a été payé, `usage`/`cout_usd` combien. Une part : chaque
 * événement s'ajoute aux autres, au poste `fil` de Coûts & analytics.
 */
export const EVENEMENT_FIL_DEPENSE = "fil.depense";
/**
 * Le cycle de vie d'un run piloté par l'API (#185, `EVENEMENT_EXECUTION_STATUT`
 * côté moteur) : `statut` l'état résultant (`EXECUTION_*`), `titre` l'objectif et
 * `detail` la raison. Le backend le diffuse depuis #185 ; le front l'ignorait
 * jusqu'à #250, où il retombait sur la garde des types inconnus.
 */
export const EVENEMENT_EXECUTION_STATUT = "execution.statut";
/**
 * L'apparition d'une proposition d'auto-amélioration de playbook (#183) : un
 * signal **global** (sans `run_id`) que l'UI badge et pousse en notification —
 * `agent` le fil, `role` son rôle, `statut` le numéro de brouillon, `detail` la
 * justification (cadrage #182, item 9).
 */
export const EVENEMENT_PLAYBOOK_PROPOSITION = "playbook.proposition";
/**
 * Les quatre canaux du **cadrage** d'un run (#320, #321) — le run s'y arrête sur
 * un humain, ce qu'aucun autre événement ne dit.
 *
 * `brief.demande` suspend le run sur sa validation et porte le brief à relire ;
 * `brief.decision` le tranche (approuvé, corrigé ou refusé). `brief.questions` et
 * `brief.reponses` sont l'aller-retour de clarification qui les précède : le
 * premier porte le brief **dont** on pose les questions et le rang du tour, le
 * second les réponses appariées par position. Deux paires distinctes et non une :
 * décider clôt le cadrage, répondre le poursuit.
 */
export const EVENEMENT_BRIEF_DEMANDE = "brief.demande";
export const EVENEMENT_BRIEF_DECISION = "brief.decision";
export const EVENEMENT_BRIEF_QUESTIONS = "brief.questions";
export const EVENEMENT_BRIEF_REPONSES = "brief.reponses";
/**
 * Le **graphe du run** (#490), publié une fois : à l'instant où la décomposition
 * rend son plan. `plan` porte les nœuds et leurs dépendances, `run_id` le run
 * visé (jamais `tache_id` : l'événement porte sur le run entier). Il ne dit rien
 * de l'état — ni agent, ni statut, ni coût —, aucun de ces faits n'existant
 * encore ; c'est `GET /api/executions/{run_id}/graphe` qui joint les deux.
 *
 * Il **double** l'`agent.activite` de la planification, il ne le remplace pas :
 * ce que le cadrage a coûté et ce qu'il a décidé sont deux faits.
 */
export const EVENEMENT_RUN_PLAN = "run.plan";

// ---------------------------------------------------------------------------
// Contrats d'API v2 (#183) — formes JSON figées des routes des Phases 5/6,
// documentées à docs/05 §6 et servies par le backend réel à mesure que leur lot
// a été livré. Les formes des deux routes qui ne répondaient qu'en fixtures du
// mode démo (registre de configuration, propositions de playbook globales) sont
// parties avec lui (#1168).
// ---------------------------------------------------------------------------

/**
 * La référence d'un ticket externe portée par une tâche (`GET /api/taches`,
 * #187) : identifiant lisible + URL. Générique — GitLab, Jira, Linear passent
 * par la même forme (aucun champ propre à un outil). `url` est vide quand seul
 * l'identifiant est connu (l'agent a nommé le ticket sans en donner le lien).
 */
export type ReferenceTicket = {
  id: string;
  url: string;
};

/**
 * L'avancement d'une étape de tâche (#246). Chaîne libre comme tous les statuts
 * du flux : un état inconnu du front n'efface pas l'étape, il la rend « à faire »
 * (même règle que la colonne « Autres » du Kanban).
 */
export const ETAPE_A_FAIRE = "a_faire";
export const ETAPE_EN_COURS = "en_cours";
export const ETAPE_FAITE = "faite";

/**
 * Une étape de la tâche (`GET /api/taches`, #246) — la ligne de checklist du
 * panneau de détail (#251) : ce qu'il y a à faire, et où on en est.
 */
export type EtapeTache = {
  libelle: string;
  etat: string;
};

/**
 * La nature d'un lien utile (#246). C'est elle — et non l'URL — qui décide du
 * rendu côté front (#251) : deviner « Figma » ou « GitLab » d'après le domaine
 * marcherait jusqu'à la première instance auto-hébergée.
 */
export const LIEN_MAQUETTE = "maquette";
export const LIEN_TICKET = "ticket";
export const LIEN_DEPOT = "depot";

/**
 * Un lien utile porté par la tâche (`GET /api/taches`, #246) : maquette Figma,
 * ticket Azure/GitLab, dépôt de code. `libelle` peut être vide (le front retombe
 * alors sur le nom de la nature) ; `url` passe par `lienExterneSur` avant tout
 * `href`, comme celle du ticket externe (#192).
 */
export type LienUtile = {
  libelle: string;
  url: string;
  nature: string;
};

/**
 * Les trois issues d'une vérification (#1177, `maestro/engine/verification.py`) —
 * statut de l'étape `<tâche>:verification`, donc de l'activité que le fil rend et
 * du verdict que la tâche porte. `tenue` : tous les critères tiennent ;
 * `non_tenue` : au moins un a été constaté faux ; `impossible` : rien de faux,
 * mais tout n'a pas pu être vérifié — ce qui n'est pas un vert non plus.
 */
export const VERIFICATION_TENUE = "verification_tenue";
export const VERIFICATION_NON_TENUE = "verification_non_tenue";
export const VERIFICATION_IMPOSSIBLE = "verification_impossible";
/**
 * The verdict apart (#1764): every criterion holds **on a text** the person agreed to
 * keep as text (#1759). Nothing is in the project: never shown as done, nor as a failure
 * — to be reported in the project, with the text that remains to report.
 */
export const VERIFICATION_TEXT_TO_REPORT = "verification_text_to_report";

/** Ce qu'un contrôle a constaté (#1177) : tenu, non tenu, ou pas joué du tout. */
export const CONSTAT_TENU = "tenu";
export const CONSTAT_NON_TENU = "non_tenu";
export const CONSTAT_NON_JOUE = "non_joue";

/**
 * Un contrôle d'une vérification (#1177) : le critère de la tâche, ce qui l'a
 * constaté, et la preuve. `commande` est vide pour une **lecture** du livrable ;
 * `code` est le code de retour d'une commande jouée, `null` sinon ; `preuve` est
 * la fin de sa sortie, ou ce que la lecture a trouvé (ou pas).
 */
export type ConstatVerification = {
  critere: string;
  etat: string;
  preuve: string;
  commande: string;
  code: number | null;
};

/**
 * La dernière vérification d'une tâche (`GET /api/taches`, #1177) : son issue,
 * sa ligne (« 2/3 critère(s) tenu(s) »), et chaque contrôle avec sa preuve.
 * `livraison` numérote la livraison vérifiée — la deuxième est une correction.
 * `renvoi` nomme la tâche de QA qui a renvoyé ce livrable, quand c'est elle qui
 * a jugé. `empechement` dit pourquoi rien n'a pu être vérifié.
 */
export type VerificationTache = {
  statut: string;
  resume: string;
  empechement?: string;
  livraison?: number;
  renvoi?: string;
  constats: ConstatVerification[];
  /** The text left to report in the project (#1764) — empty or absent otherwise. */
  text_to_report?: string;
};

/** Statuts d'une exécution (maestro/controltower/state.py, #185). */
export const EXECUTION_EN_COURS = "en_cours";
export const EXECUTION_TERMINEE = "terminee";
export const EXECUTION_ANNULEE = "annulee";
export const EXECUTION_ECHEC = "echec";
/**
 * Le run s'est arrêté sur son **brief** et attend une décision humaine (#320,
 * décision D5) : aucune tâche n'est créée d'ici là. État **non terminal** — le run
 * reste annulable comme n'importe quel run en vol.
 */
export const EXECUTION_EN_ATTENTE_BRIEF = "en_attente_brief";
/**
 * Le run a **posé les questions** de son brief et attend les réponses (#321), en
 * amont de la validation ci-dessus. Non terminal pour la même raison, et c'est ici
 * la troisième exigence du ticket : une attente de réponses peut durer, un run
 * qu'on ne pourrait plus arrêter pendant ce temps serait indiscernable d'un run
 * planté. Distinct d'`en_attente_brief` parce que ce n'est pas la même question —
 * on répond, on n'approuve pas : proposer « approuver/refuser » à quelqu'un à qui
 * on pose des questions serait une impasse.
 */
export const EXECUTION_EN_ATTENTE_REPONSES = "en_attente_reponses";
/**
 * Le run s'est arrêté sur un **arbitrage de tâche** (#571) : une action sensible
 * attend qu'un humain l'approuve ou la refuse (#48). Non terminal comme les deux
 * autres, et posé par la projection sur la demande elle-même — pas déduit d'un
 * appariement validation → tâche → run, qui arrive trop tard (`lib/execution`).
 *
 * Troisième exemplaire d'un motif qui existait déjà deux fois, et c'est tout le
 * ticket : sans lui, un run bloqué et un run qui travaille rendaient la même
 * réponse — `en_cours`, 0 tâche, coût figé, cœur battant (#568).
 */
export const EXECUTION_EN_ATTENTE_ARBITRAGE = "en_attente_arbitrage";
/**
 * Le run a atteint son **plafond de dépense** et attend qu'une personne relève le
 * plafond, réduise la portée ou arrête (#1182). Quatrième attente, non terminale
 * comme les trois autres : la tâche en vol est mise de côté, rien ne se dépense
 * d'ici la réponse, et le run reste annulable. La question elle-même voyage dans
 * le résumé (`ResumeExecution.plafond`), et la carte du fil la pose.
 */
export const EXECUTION_EN_ATTENTE_PLAFOND = "en_attente_plafond";

/** Les trois réponses au plafond de dépense (#1182), telles que l'API les attend. */
export const GESTE_RELEVER = "relever";
export const GESTE_REDUIRE = "reduire";
export const GESTE_ARRETER = "arreter";
export type GestePlafond =
  | typeof GESTE_RELEVER
  | typeof GESTE_REDUIRE
  | typeof GESTE_ARRETER;

/**
 * Une tâche qui reste à faire quand le run atteint son plafond (#1182).
 * `interrompue` : elle avait commencé — son travail est conservé et elle reprendra
 * là où elle en était ; sinon, elle n'a pas encore démarré.
 */
export type TacheRestante = {
  tache_id: string;
  titre: string;
  interrompue: boolean;
};

/**
 * La **question au plafond de dépense** d'un run (#1182, `DemandePlafond` côté
 * moteur) : des faits, jamais une phrase. `depense_usd` est `null` quand le
 * fournisseur ne tarife pas — seul le plafond en tokens tient alors. Le coût du
 * reste n'y est pas : c'est l'estimation du brief (`lib/estimation`), appliquée
 * par l'écran aux tâches qui restent.
 */
export type DemandePlafond = {
  run_id: string;
  projet_id: string | null;
  objectif: string;
  depense_usd: number | null;
  depense_tokens: number;
  plafond_cout_usd: number | null;
  plafond_tokens: number | null;
  raison: string;
  restantes: TacheRestante[];
};

/**
 * Le corps de `POST /api/executions/{run_id}/plafond` (#1182). Relever et réduire
 * portent le nouveau plafond — dans l'unité que le run a atteinte ; réduire nomme
 * en plus les tâches écartées. Arrêter ne porte rien d'autre.
 */
export type DecisionPlafond = {
  geste: GestePlafond;
  plafond_cout_usd?: number | null;
  plafond_tokens?: number | null;
  ecartees?: string[];
};

/**
 * Les deux **ordres de pause** d'un run (#477), tels qu'ils voyagent dans
 * `execution.statut` sur le flux — le canal de l'annulation, et pas un second.
 *
 * ⚠ Ce ne sont **pas** des statuts, et c'est la décision du lot : une pause ne dit
 * pas où en est le run, elle dit qu'on a cessé de lui donner du travail. Les deux
 * faits coexistent — un run peut être suspendu *et* en attente de son brief —, d'où
 * un drapeau à côté du statut (`ResumeExecution.en_pause`) plutôt qu'une valeur de
 * plus dedans. Ils n'apparaissent donc jamais dans `statut` : les lire ici sert au
 * seul fil d'activité, qui rend l'ordre en toutes lettres.
 */
export const ORDRE_PAUSE = "pause";
export const ORDRE_REPRISE = "reprise";

/**
 * **Pourquoi** un run s'est arrêté (#479, `maestro/controltower/causes.py`).
 *
 * Cinq codes, et pas un de plus : le moteur les *connaissait* déjà — un plafond
 * de tours lève `TurnLimitReached`, un plafond de dépense `PlafondDepenseDepasse`,
 * un hôte qui ne part pas `DemarrageHoteRate` — mais rien ne les acheminait, si
 * bien que la liste des runs disait « Échec » à des pannes qui ne se réparent pas
 * de la même façon.
 *
 * Un run que le backend n'a pas su classer porte la **chaîne vide** plutôt qu'un
 * code fourre-tout de plus : « je n'ai pas su ranger ceci » n'est pas un
 * diagnostic, et son `detail` reste lisible au fil d'activité.
 *
 * Le sixième est arrivé avec #486, et c'est le seul dont l'UI tire une
 * **conséquence** plutôt qu'une phrase : `extinction` dit que Maestro s'est éteint
 * en emportant le run, donc que celui-ci est **reprenable** au redémarrage
 * (`lib/execution`). Un run délibérément annulé ne l'est pas — les confondre
 * ferait reproposer un run que quelqu'un venait d'arrêter.
 */
export const CAUSE_PLAFOND_TOURS = "plafond_tours";
export const CAUSE_PLAFOND_COUT = "plafond_cout";
export const CAUSE_LIMITE_USAGE = "limite_usage";
export const CAUSE_HOTE_NON_DEMARRE = "hote_non_demarre";
export const CAUSE_ANNULATION = "annulation";
export const CAUSE_EXTINCTION = "extinction";
/**
 * Le run est allé au bout de son plan, et des tâches y ont échoué ou n'ont pas pu
 * partir (#1432). Un fait précis, pas un fourre-tout : sans lui, un tel run
 * finissait en « Échec » sans aucune cause, quand tout autre échec en porte une.
 */
export const CAUSE_TACHES_EN_ECHEC = "taches_en_echec";

/**
 * Le statut d'une étape d'**activité** (#479) : ce que l'agent fait pendant que
 * sa tâche dure. Il ne dit rien de l'état de la tâche — il est là pour que le fil
 * rende la salve elle-même (`phraseEtapeAgent`) plutôt que de redire « en cours »,
 * que la carte du Kanban montre déjà.
 */
export const STATUT_ACTIVITE = "activite";

/**
 * The statut of an agreed **text fallback** (#1759): the task's provider cannot act
 * (no files, commands or MCP servers), and the person accepted a text-only
 * deliverable. Its line names that fallback, so a text deliverable is never read as
 * work done in the project.
 */
export const STATUT_TEXT_FALLBACK = "text_fallback";

/**
 * Le **régime du brief** d'un run (#320) : `sans` décompose l'objectif brut (le
 * comportement d'avant ce lot), `auto` rédige le brief et le décompose sans
 * attendre personne (lancement headless), `humain` arrête le run dessus jusqu'à
 * décision. La Control Tower lance en `humain` par défaut : c'est la voie qui a,
 * par construction, quelqu'un devant.
 */
export const MODE_BRIEF_SANS = "sans";
export const MODE_BRIEF_AUTO = "auto";
export const MODE_BRIEF_HUMAIN = "humain";

/**
 * La **vitalité** d'un run non soldé (#348) : son hôte bat-il encore ? Un run
 * lancé depuis la Control Tower vit dans son propre process (#446) : il survit à
 * l'arrêt de l'API, mais pas au sommeil de sa machine — et le journal durable
 * conservant le dernier état publié, un run dont l'hôte est tombé restait
 * `en_cours` **pour toujours**. L'hôte publie donc un battement périodique, et ces
 * trois verdicts en découlent.
 *
 * `orphelin` s'est resserré avec #446 : un hôte publie désormais son **issue** en
 * partant, donc ce verdict ne désigne plus un run terminé dont personne n'a écrit
 * la fin, mais un run mort **sans avoir pu le dire**. C'est exactement celui que
 * le panneau *Runs qui n'avancent plus* propose de relancer (#349).
 *
 * `indetermine` n'est pas une commodité mais le refus explicite de deviner : le run
 * n'a **jamais** battu (trace antérieure à #348, registre injoignable), donc on ne
 * sait pas. Un run soldé, lui, n'en porte aucun (`null`) — la question ne se pose
 * plus pour un run qui a rendu son issue.
 */
export const VITALITE_VIVANT = "vivant";
export const VITALITE_ORPHELIN = "orphelin";
export const VITALITE_INDETERMINE = "indetermine";

/** Les trois types de source d'un objectif (#315, EF-39) — et rien d'autre. */
export const SOURCE_FICHIER = "fichier";
export const SOURCE_DOSSIER = "dossier";
export const SOURCE_URL = "url";

/**
 * Une source **déclarée** au lancement (#315/#317, docs/05 §6.1) : un fichier
 * téléversé (désigné par l'`id` rendu par `POST /api/sources`, à défaut par son
 * `nom` et sa `taille`), un dossier de références (`chemin`) ou une page
 * (`valeur`). Les champs inutiles au type sont simplement absents — c'est la
 * résolution côté backend qui juge, l'écran ne fait que déclarer.
 */
export type SourceDeclaree = {
  type: string;
  id?: string;
  nom?: string;
  chemin?: string;
  valeur?: string;
  taille?: number;
};

/**
 * Une source **résolue** (`Source.to_dict`, #315) : ce qu'une déclaration est
 * devenue une fois confrontée au disque, au réseau et aux plafonds. C'est la
 * forme que rend le backend — un message du fil (#482) la porte telle quelle.
 *
 * À ne pas confondre avec `SourceDeclaree`, qui est ce que l'écran **envoie** :
 * l'une déclare une intention, l'autre constate un résultat. `chemin` est
 * l'emplacement d'ingestion d'un fichier ou le dossier canonicalisé ; `valeur`
 * l'adresse d'une URL ; `taille` les octets d'un fichier, `null` sinon.
 */
export type SourceResolue = {
  type: string;
  nom: string;
  chemin: string;
  valeur: string;
  taille: number | null;
  lecture_seule: boolean;
};

/**
 * La réponse de `POST /api/sources` (#317, docs/05 §6.8) : les fichiers reçus,
 * chacun avec l'`id` à reporter dans `sources[]` au lancement. `nom` est celui
 * que le serveur a assaini et `taille` compte les octets **reçus**, jamais ceux
 * qu'un client annonce.
 */
export type TeleversementSources = {
  sources: { id: string; type: string; nom: string; taille: number }[];
  total_octets: number;
};

/** Les trois états d'une lecture (#316) — « échoué » n'en est pas un. */
export const LECTURE_LUE = "lu";
export const LECTURE_TRONQUEE = "tronque";
export const LECTURE_IGNOREE = "ignore";

/**
 * Ce qu'une source est devenue à la lecture (#316, docs/05 §6.8) : son `etat`,
 * son coût estimé en `tokens`, et selon l'état le `motif`/`message` d'un rejet
 * ou la `limite` atteinte par une troncature. `entrees` porte les lectures
 * **filles** d'un dossier — une par fichier parcouru, avec son propre état.
 */
export type LectureSource = {
  nom: string;
  type: string;
  etat: string;
  tokens: number;
  motif: string;
  message: string;
  limite: string;
  entrees: LectureSource[];
};

/**
 * Le rapport de lecture d'un ensemble de sources : une ligne par source déclarée
 * — y compris celles qui n'ont pas été lues — et le coût estimé de l'ensemble.
 * Rendu par l'aperçu (`POST /api/sources/apercu`, #319) avant de lancer, et par
 * le lancement lui-même (#317).
 */
export type RapportLecture = {
  tokens: number;
  lectures: LectureSource[];
};

/**
 * Le corps de `POST /api/executions` (#185) : l'objectif à décomposer, les
 * garde-fous (chacun `null` laisse le défaut du moteur) et le ticket externe
 * dont part le run (`null` si le run n'en relève d'aucun).
 */
export type LancementExecution = {
  objectif: string;
  plafond_cout_usd: number | null;
  plafond_tokens: number | null;
  timeout_tache_s: number | null;
  parallelisme: number | null;
  ticket: ReferenceTicket | null;
  /** Le projet dans lequel le run travaille (#222) — `null` : aucun projet. */
  projet_id: string | null;
  /**
   * La matière de l'objectif (#317, EF-39) — absente ou vide, le lancement est
   * exactement celui d'avant la Phase 8.
   */
  sources?: SourceDeclaree[];
  /**
   * Le régime du brief (#320, `MODE_BRIEF_*`) — omis ou `null` : `humain`, le
   * défaut de la Control Tower.
   */
  brief?: string | null;
};

/**
 * Le corps de `POST /api/executions/{run_id}/brief/decision` (#320) : approuver
 * — avec un brief **corrigé** qui devient l'entrée de la décomposition, ou sans
 * (`brief: null`) pour approuver tel quel — ou refuser, ce qui solde le run en
 * « annulée » sans qu'aucune tâche ait été créée.
 */
export type DecisionBrief = {
  approuve: boolean;
  brief: Brief | null;
};

/**
 * Le corps de `POST /api/executions/{run_id}/brief/reponses` (#321) : les réponses
 * aux questions de clarification, **appariées par position** aux `questions` du
 * brief que le run attend (`GET /api/executions/{run_id}` → `brief.questions`).
 *
 * Pas de clé ni d'identifiant de question, et c'est une décision (#318) : le brief
 * est régénéré **en entier** à chaque tour, donc une question n'a pas d'identité
 * stable d'une version à l'autre. Le tableau doit faire **exactement** la longueur
 * de `brief.questions`, sans quoi l'API répond 422 — une liste décalée affecterait
 * des réponses aux mauvaises questions en silence. Une chaîne **vide** est licite
 * et vaut « je ne sais pas » : la question partira en hypothèse explicite plutôt
 * que d'être reposée.
 */
export type ReponsesBrief = {
  reponses: string[];
};

/**
 * Le brief structuré (#318) — miroir de `packages/shared/schemas/brief.schema.json`
 * et de `maestro.orchestrator.schema.Brief`. Aucune clé n'est omise : les quatre
 * listes facultatives sont valides vides, ce qui permet à l'écran de validation
 * (#322) de présenter les sept sections sans distinguer « absent » de « vide ».
 */
export type Brief = {
  objectif: string;
  perimetre: string[];
  hors_perimetre: string[];
  contraintes: string[];
  criteres_acceptation: string[];
  hypotheses: string[];
  questions: string[];
};

/**
 * Où en est un run : ses tâches réparties par statut (#473), **comptées par le
 * backend** sur la machine à états du moteur (docs/03 §3) et jamais recomptées
 * ici — le front ne voit que les tâches qu'il a chargées, ce qui ferait d'une
 * barre de progression une mesure de sa propre pagination.
 *
 * Les cinq compartiments sont ceux du Kanban, plus `autres`, qui ramasse un
 * statut que la table du backend ne connaît pas (`maestro/controltower/
 * progression.py`) : sans lui, `total` cesserait d'égaler `nb_taches` sans que
 * rien ne le montre.
 *
 * `total` vaut le `nb_taches` du run et `soldees` compte ce qui ne bougera plus
 * (terminées + échecs + bloquées) : une barre se dessine par `soldees / total`,
 * sans avoir à savoir lesquels des compartiments sont terminaux.
 *
 * `interrompues` (#1390) compte ce qu'un run soldé arrêtait **en vol** — Maestro
 * éteint, le run annulé ou relancé. Ni acquises ni ratées, elles ne sont pas dans
 * `soldees` : leur travail est à reprendre. Optionnel : un backend antérieur ne le
 * sert pas, et une tâche absente d'un compte n'y vaut rien.
 *
 * `total` est **stable** dès que le run a publié son plan (#924) : il compte les
 * tâches que celui-ci déclare, non celles qui ont démarré. Seul le numérateur
 * bouge, et une barre ne peut donc plus paraître presque pleine à mi-parcours
 * parce que son dénominateur grandissait sous les yeux.
 */
export type Progression = {
  a_faire: number;
  en_cours: number;
  interrompues?: number;
  bloquees: number;
  terminees: number;
  echecs: number;
  autres: number;
  soldees: number;
  total: number;
};

/**
 * Le résumé d'une exécution (`GET /api/executions`, `POST /api/executions` et
 * `.../annuler`, #185) : identité, `statut` (`EXECUTION_*`), nombre de tâches et
 * coût cumulé (`null` : aucun coût rapporté, inconnu ≠ nul). `debut` est posé au
 * lancement ; `fin` reste `null` tant que le run est en cours. `ticket` porte la
 * référence externe si le run en relève.
 */
export type ResumeExecution = {
  run_id: string;
  objectif: string;
  /**
   * Le **titre** du run (#991) : la forme courte et bornée de l'objectif —
   * première ligne, coupée au dernier mot entier. C'est ce que la liste des runs
   * et l'en-tête d'un run montrent, `objectif` restant ce qu'on **lit** dans la
   * vue du run.
   *
   * Il existe parce que l'écran ne faisait que tronquer en CSS : un objectif de
   * quinze pages — le cas d'un run relancé, dont le brief approuvé tient lieu
   * d'objectif — était lu en entier par les lecteurs d'écran et pesait autant de
   * fois qu'il y avait de lignes. Optionnel : un résumé servi avant ce lot n'en
   * porte pas, et les appelants retombent alors sur `objectif`.
   */
  titre?: string;
  statut: string;
  nb_taches: number;
  /**
   * La progression du run par statut de tâche (#473) — de quoi dresser une liste
   * de runs utile sans un appel par ligne. Les tâches qu'elle compte sont
   * exactement celles que rend `GET /api/taches?projet=…&run=<run_id>`.
   */
  progression?: Progression;
  cout_usd: number | null;
  /**
   * Le cumul ci-dessus n'est-il qu'un **plancher** ? `true` tant qu'une tâche du
   * run tourne avec un coût partiel (#835) — le montant bouge alors pendant
   * qu'il se dépense —, **et** pour de bon quand une tâche a consommé des tokens
   * que rien n'a tarifés (#1280 : session tuée avant son résultat, fournisseur
   * sans tarif). `false` quand tout ce qui a été consommé est soldé à un prix.
   * L'écran le dit par `formatCoutPartiel` (« coût partiel »). Optionnel : un
   * résumé servi avant #835 n'en porte pas.
   */
  cout_partiel?: boolean;
  ticket: ReferenceTicket | null;
  /** Le projet dans lequel le run travaille (#222), `null` hors de tout projet. */
  projet_id: string | null;
  /**
   * Le régime du brief de ce run (#320, `MODE_BRIEF_*`) — chaîne vide pour un run
   * publié hors de l'API, qui n'annonce aucun mode. Le **brief lui-même** n'est pas
   * dans le résumé mais dans le détail (`GET /api/executions/{run_id}`) : la liste
   * des runs n'a pas à porter sept sections de texte par ligne.
   */
  mode_brief?: string;
  /**
   * Depuis quand ce run attend un geste humain (#321) — horodatage ISO-8601 de
   * l'événement qui l'a suspendu, `null` dès qu'il repart ou qu'il est soldé.
   * C'est l'**ancienneté** de l'attente : sans elle, un run suspendu est
   * indiscernable d'un run planté, et c'est *depuis quand* qui permet d'en juger.
   * Renseignée pour les deux attentes (`en_attente_brief` et
   * `en_attente_reponses`) — une seule question, une seule réponse.
   */
  attente_depuis?: string | null;
  /**
   * Le tour de clarification en cours et le plafond annoncé (#321) — `0` tant que
   * le run n'en a joué aucun. C'est l'annonce de la borne, telle que l'écran la
   * rend : « tour 1 sur 2 ». Les **questions** elles-mêmes ne sont pas ici mais
   * dans le détail (`brief.questions`) : on ne peut pas y répondre depuis une liste.
   */
  tour_clarification?: number;
  tours_clarification_max?: number;
  /**
   * L'hôte de ce run bat-il encore (#348, `VITALITE_*`) ? `null` sur un run soldé :
   * la question ne se pose pas. C'est le seul signal qui distingue un run qui
   * travaille d'un run mort trois jours plus tôt — les deux affichent `en_cours`.
   */
  vitalite?: string | null;
  /**
   * Ce run **attend-il quelqu'un depuis trop longtemps** (#737, `docs/05 §2.6`) ?
   *
   * Le **second** verdict de veille, et il ne répond pas de la même question que
   * le précédent : `vitalite` dit si l'**hôte** du run est encore là, celui-ci si
   * le **run avance**. Un run suspendu sur un humain depuis une heure est
   * `vivant` *et* en souffrance — c'est la paire exacte qu'a portée le run de
   * #568 pendant que rien ne le signalait.
   *
   * Booléen et non ternaire : le troisième état — « il attend, mais pas depuis
   * trop longtemps » — est déjà porté par le `statut`, et le reporter ici serait
   * un second support pour un même fait. Un run soldé rend donc `false` comme un
   * run au travail, si long soit-il : ce verdict juge l'**attente**, jamais la
   * durée.
   *
   * Il est **dérivé de `statut` + `attente_depuis`, jamais stocké** : il se
   * recalcule à chaque lecture et survit à un redémarrage de l'API sans que rien
   * ne soit persisté. Le seuil et ses écarts (horodatage illisible → `true`,
   * l'inverse de `vitalite`) vivent dans `maestro/controltower/souffrance.py` ;
   * l'écran ne les redéduit jamais — `estEnSouffrance` (`lib/execution`) ne fait
   * que lire ce champ. Absent des flux antérieurs au lot, d'où l'optionnel.
   */
  en_souffrance?: boolean;
  /**
   * Le cadrage de ce run a-t-il été **approuvé par un humain** (#349) ? Distinct de
   * « le run a un brief » : dès que le brief est soumis, le détail en porte un —
   * celui qui est *proposé*. Un run mort pendant l'attente en a donc un que personne
   * n'a validé, et il n'y a rien à y rejouer. C'est ce booléen qui dit si la relance
   * a de la matière, sans avoir à charger les sept sections pour le savoir.
   */
  brief_approuve?: boolean;
  /**
   * Le run **dont celui-ci est la suite** (#349) — chaîne vide pour un run qui ne
   * reprend personne. Le lien ne s'écrit que dans ce sens : le run repris n'est
   * jamais réécrit pour désigner son successeur, comme le fichier `reprise-de`
   * entre deux runs d'orchestration (#204).
   */
  reprise_de?: string;
  /**
   * Le run est-il **suspendu** (#477) ? Aucune tâche nouvelle n'est lancée, celles
   * qui étaient en vol sont allées à leur terme. Un drapeau **en plus** du statut,
   * qui ne bouge pas : un run suspendu reste `en_cours`, ou `en_attente_brief`,
   * ou ce qu'il était — c'est ce qu'on regarde pour décider de le reprendre.
   * Absent des flux antérieurs au lot, d'où l'optionnel.
   */
  en_pause?: boolean;
  /**
   * **Depuis quand** il est suspendu (#1179) — horodatage ISO-8601 de l'ordre de
   * pause, `null` dès qu'il est repris ou soldé. C'est ce que le fil dit après le
   * geste (« en pause depuis 14:02 »). Absent des flux antérieurs au lot.
   */
  pause_depuis?: string | null;
  /**
   * **Pourquoi** ce run s'est arrêté (#479, `CAUSE_*`) — chaîne vide tant qu'il
   * n'y a rien à dire, ce qui est le cas d'un run en cours comme d'un run qui a
   * fini normalement. Dans le **résumé** et non dans le seul détail, parce que
   * c'est la liste qui doit distinguer un run à court de budget d'un run dont
   * l'hôte n'a jamais démarré : les deux affichent « Échec » et ne se réparent
   * pas du tout de la même façon.
   *
   * Elle vient **en plus** du `detail` de l'événement d'issue, jamais à sa
   * place : le code dit de quoi il s'agit, le détail ce qui s'est passé (quelle
   * borne, quel montant). Absente des flux antérieurs au lot, d'où l'optionnel.
   */
  cause?: string;
  /**
   * La **question au plafond de dépense** en vol (#1182) — `null` hors de
   * l'attente `en_attente_plafond`. Dans le résumé, parce que c'est de la liste des
   * runs que le fil tire ce qui attend un geste. Absente des flux antérieurs.
   */
  plafond?: DemandePlafond | null;
  debut: string;
  fin: string | null;
  /**
   * Le rapport de lecture des sources (#317) — **seulement** dans la réponse du
   * lancement, jamais dans une relecture : il décrit une lecture, pas un fait du
   * run. Absent quand le run n'a pas de matière.
   */
  rapport?: RapportLecture;
};

/**
 * Le **détail** d'une exécution (`GET /api/executions/{run_id}`, #185) : son
 * résumé, plus ce que le résumé n'a pas — le `brief` soumis ou retenu (#320,
 * `null` si le run n'est pas passé par l'étape), le grand livre (#57) et la trace
 * événement par événement.
 *
 * C'est **la** lecture de l'écran de validation (#322) : le brief à relire et le
 * coût déjà engagé arrivent d'un seul appel, sur le run qu'on est en train de
 * trancher. La liste (`GET /api/executions`) dit lesquels attendent ; celle-ci dit
 * quoi montrer.
 */
export type DetailExecution = ResumeExecution & {
  brief: Brief | null;
  cout: CoutExecution;
  evenements: Evenement[];
};

/**
 * Un nœud du **plan** tel qu'il voyage sur `run.plan` (#490,
 * `maestro/plan_run.py`) : ce que la décomposition a écrit, et rien de plus —
 * ni agent, ni statut, ni coût, aucun de ces faits n'existant au moment du plan.
 * `etapes` est l'**ossature** de la checklist (#489) : des libellés seuls, jamais
 * un état.
 */
export type NoeudPlan = {
  id: string;
  titre: string;
  dependances: string[];
  etapes: string[];
};

/**
 * L'état d'une arête, c'est-à-dire du passage de relais entre deux tâches
 * (#490) : `attendue` tant que l'amont n'a pas rendu son issue, `franchie`
 * quand il a terminé (la main passe), `rompue` quand il a échoué ou a été
 * bloqué — l'aval ne démarrera pas et se bloquera à son tour (#43).
 */
export const ARETE_ATTENDUE = "attendue";
export const ARETE_FRANCHIE = "franchie";
export const ARETE_ROMPUE = "rompue";

/**
 * Un nœud du graphe d'un run (#490) : la tâche du plan **jointe** à là où elle en
 * est. `niveau` est son rang topologique — le plus long chemin qui y mène — et
 * `rang` sa position dans ce niveau : de quoi poser la boîte sans recalculer un
 * tri topologique en TypeScript. `compartiment` est la couleur, lue dans la table
 * partagée de la progression (#473) et non dans une correspondance réinventée
 * ici. `dependances` sont les arêtes entrantes, `dependants` les sortantes.
 *
 * Un nœud qui n'a pas démarré porte le statut `backlog` et une checklist tirée de
 * l'ossature du plan : c'est ce qui rend une tâche lisible **avant** qu'elle
 * tourne, et sur un graphe c'est la moitié des boîtes.
 */
export type NoeudGraphe = {
  id: string;
  titre: string;
  dependances: string[];
  dependants: string[];
  niveau: number;
  rang: number;
  statut: string;
  compartiment: string;
  agent: string;
  role: string;
  cout_usd: number | null;
  /** Le même coût que la carte de la tâche, avec la même réserve (#835, `Tache.cout_partiel`). */
  cout_partiel?: boolean;
  /** L'**horloge** de la tâche — attentes comprises. Ce n'est pas ce que la boîte affiche. */
  duree_ms: number | null;
  /**
   * Le **travail** de la tâche (#989) : l'horloge moins ses attentes. C'est ce
   * que la ligne chrono de la boîte rend, exactement comme la carte du Kanban —
   * une seule règle pour les deux surfaces, jamais deux lectures du même fait.
   */
  duree_execution_ms?: number | null;
  etapes: EtapeTache[];
  /** Le signe de vie du nœud en cours (#836) : `null` sur tout autre nœud. */
  activite?: SigneDeVie | null;
};

/**
 * Une arête du graphe (#490) : `de` l'amont, `vers` l'aval — le sens du flux.
 *
 * `redondante` et `via` (#1297) : l'aval attendait **déjà** l'amont par une
 * autre chaîne du plan, dont `via` nomme les nœuds intermédiaires (la plus
 * courte, dans l'ordre du flux). Calculées une fois côté serveur
 * (`maestro/controltower/graphe.py`), jamais réécrites ici. Optionnelles : un
 * graphe servi avant ce lot n'en porte pas, et toute arête s'y lit alors comme
 * nécessaire.
 */
export type AreteGraphe = {
  de: string;
  vers: string;
  etat: string;
  redondante?: boolean;
  via?: string[];
};

/**
 * Le graphe d'un run, servi par `GET /api/executions/{run_id}/graphe` (#490) :
 * la lecture qui dit **quoi après quoi**, là où le Kanban dit « combien dans
 * quel état » et la progression « où en est-on ».
 *
 * `niveaux` range les identifiants par rang topologique : deux tâches sans
 * dépendance entre elles y tombent au **même** niveau, donc se lisent comme
 * parallèles au lieu de paraître séquentielles. `largeur` est le niveau le plus
 * peuplé — la parallélisation que le plan **autorise**, jamais celle qu'il
 * obtiendra (le `parallelisme` du moteur peut être plus étroit).
 *
 * Deux booléens qu'il ne faut pas confondre. `plat` : aucune arête — le cas
 * courant d'un plan dont les tâches sont indépendantes, et un graphe normal, pas
 * un vide. `plan_connu` : le run a-t-il publié son plan ? À `false`, les nœuds
 * sont reconstruits de ses seules tâches vues et il n'y a **aucune** arête faute
 * de les connaître ; le dessin est le même, ce qu'on a le droit d'en conclure ne
 * l'est pas.
 *
 * `nb_noeuds` vaut `nb_taches`, donc `progression.total` : c'est **le** compte
 * des tâches du run, et les quatre surfaces qui le rendent (ce graphe, le
 * Kanban, la barre de progression, l'écran Coûts) en héritent d'une seule
 * dérivation, côté serveur (#924).
 *
 * ⚠ Ce commentaire affirmait l'inverse jusque-là — « le plan annonce ce qui
 * **sera** fait, le run compte ce qu'il a **porté** », les deux ne se
 * rejoignant qu'à la fin. L'écart était réel et il coûtait cher à l'écran : un
 * même run annoncé « 4 tâches » ici, « 1 carte » au Kanban et « 0/1 soldée »
 * par sa barre, laquelle passait ensuite à « 1/2 », « 2/3 », « 3/4 » — presque
 * pleine à mi-parcours (retex du 2026-09-11, G3). Ce n'est pas le graphe qui a
 * cédé : les autres l'ont rejoint.
 */
export type GrapheRun = {
  run_id: string;
  plan_connu: boolean;
  plat: boolean;
  nb_noeuds: number;
  nb_aretes: number;
  profondeur: number;
  largeur: number;
  noeuds: NoeudGraphe[];
  aretes: AreteGraphe[];
  niveaux: string[][];
  /**
   * Pourquoi les tâches passent **une à une** (#1298) — les causes que le moteur a
   * constatées et qui tiennent encore. Vide quand elles partent de front.
   * Optionnelle : un graphe servi avant ce lot n'en porte pas.
   */
  cadence?: CauseCadence[];
};

/**
 * Une cause qui fait passer les tâches d'un run une à une (#1298) — plan en
 * chaîne, projet non versionné, agent au complet —, telle que le moteur l'a dite
 * (`maestro/engine/cadence.py`). `mention` est ce que la vue affiche à côté des
 * chiffres du graphe, `phrase` la même cause en toutes lettres, celle que le fil
 * lit. Les mots viennent du moteur : l'écran ne les compose pas.
 */
export type CauseCadence = {
  cle: string;
  cause: string;
  agent: string;
  mention: string;
  phrase: string;
};

/**
 * Le statut que la frise résout pour une **attente de validation humaine**
 * (#355) — celui de la machine à états de docs/03 §3, que
 * `maestro/controltower/progression.py` nomme depuis #473 et que le moteur
 * n'émet pas : c'est la frise qui le produit, depuis `validation.demande`.
 *
 * Il est nommé ici parce que c'est **le** statut du troisième critère : une
 * tâche en attente d'un humain doit se distinguer d'une tâche en cours, à
 * l'œil. Le comparer à une chaîne écrite sur place le ferait diverger en
 * silence le jour où le backend changera de mot.
 */
export const STATUT_EN_ATTENTE_VALIDATION = "en_attente_validation";

/**
 * La clé du **couloir de repli** d'une frise (#355) : ce qui n'a pas d'agent
 * résoluble. Une chaîne vide, comme côté serveur — et il y a plus dedans qu'on
 * ne croit : le moteur consigne `agent="—"` sur une tâche **jamais routée**
 * (`_consigne_blocage`, #43), que le backend range ici plutôt que d'ouvrir un
 * couloir nommé « — ».
 */
export const COULOIR_REPLI = "";

/**
 * Ce que le moteur consigne comme agent d'une tâche **jamais routée** (« — »,
 * `maestro/controltower/frise.py`, `AGENT_ABSENT`) : un repère, pas un agent. Une
 * phrase ne le prend pas pour sujet (`lib/evenements`, #1285).
 */
export const AGENT_ABSENT = "—";

/**
 * Une entrée de la frise d'activité d'un run (#355) : un fait daté, attribué à
 * un couloir.
 *
 * `id` est celui du journal requêtable (`j-0007`) : rien n'est créé, et les deux
 * lectures se recoupent entrée par entrée. `type` reste le **type d'événement
 * d'origine** — c'est lui qui sépare les deux flux que la frise mêle
 * (`tache.statut` et `message.inter_agents`, plus les deux temps d'une
 * validation).
 *
 * `statut` est le statut de tâche **résolu** par le backend, vide pour un
 * message : c'est la seule valeur que la frise calcule, et celle qui distingue
 * une tâche bloquée d'une tâche qui attend un humain et d'une tâche en cours.
 *
 * `couloir` est **toujours** l'un des couloirs servis : c'est l'invariant du
 * deuxième critère (aucune entrée perdue faute de couloir), tenu côté serveur.
 * `objet` est ce que l'entrée dit — le détail du journal, ou le titre de la
 * tâche quand une issue réussie ne dit rien d'autre.
 */
export type EntreeFrise = {
  id: string;
  type: string;
  couloir: string;
  agent: string;
  role: string;
  tache_id: string;
  titre: string;
  statut: string;
  objet: string;
  horodatage: string;
};

/**
 * Un couloir de la frise (#355) : un agent, et les **identifiants** des entrées
 * qui lui reviennent — les entrées elles-mêmes vivent une fois, dans `entrees`.
 *
 * Un couloir vide est légitime : un agent du run qui n'a encore rien dit se lit
 * comme tel, là où l'omettre le ferait apparaître en cours de route sans qu'on
 * sache s'il était prévu. `repli` marque le couloir de ce qui n'a pas d'agent —
 * il ferme toujours la liste, et n'existe que s'il a recueilli quelque chose.
 *
 * `activite` (#836) est le **signe de vie** du couloir : le dernier geste de son
 * agent sur une tâche qui travaille, `null` quand aucune ne travaille. C'est un
 * attribut de l'en-tête et jamais une entrée — rien de ce qu'il porte n'est
 * dans `entrees`, et le tri de la frise n'en est pas touché.
 */
export type CouloirFrise = {
  agent: string;
  role: string;
  repli: boolean;
  entrees: string[];
  activite?: SigneDeVie | null;
};

/**
 * La frise d'activité d'un run, servie par
 * `GET /api/executions/{run_id}/frise` (#355) : la lecture qui dit **dans quel
 * ordre**, là où le pipeline dit « quoi après quoi », le Kanban « combien dans
 * quel état » et le journal « qu'a-t-il fait ».
 *
 * `entrees` est la chronologie, triée par le backend (instant, puis rang du
 * journal — les horodatages sont à la seconde, donc deux entrées d'un run
 * parallèle en partagent couramment un). `couloirs` la range par agent sans
 * qu'aucun regroupement ne soit à refaire ici.
 *
 * `total` compte **avant** le plafond et `tronquee` dit s'il a mordu : la frise
 * retient les entrées les plus récentes, et une borne muette ferait passer un
 * run d'une heure pour un run de cinq cents lignes.
 */
export type FriseRun = {
  run_id: string;
  entrees: EntreeFrise[];
  couloirs: CouloirFrise[];
  total: number;
  plafond: number;
  tronquee: boolean;
};

/** Une décision que l'agent a jugée sienne : rien à demander, il a tranché (#1024). */
export const ORIGINE_TRANCHEE = "tranchee";
/** Une décision prise faute de réponse : la question a été posée, personne n'a répondu (#1023). */
export const ORIGINE_HYPOTHESE = "hypothese";

/**
 * Une décision qu'un agent a tranchée **seul** pendant un run (#1026).
 *
 * `decision` et `raison` sont les deux champs que le moteur sépare à
 * l'écriture : le front ne les redécoupe pas, il les rend. `origine` dit
 * laquelle des deux familles — « je n'avais pas à demander » (`tranchee`) ou
 * « j'ai demandé et personne n'a répondu » (`hypothese`) — et `hypothese` en est
 * le raccourci booléen, servi plutôt que recalculé d'une comparaison de chaîne.
 *
 * `tache` est le **titre** de la tâche, résolu par le backend depuis sa
 * projection ; vide quand elle n'est pas connue, et la ligne rend alors
 * `tache_id`, qui reste un renvoi valable.
 */
export type Decision = {
  id: string;
  origine: string;
  hypothese: boolean;
  tache_id: string;
  tache: string;
  agent: string;
  role: string;
  decision: string;
  raison: string;
  horodatage: string;
};

/**
 * Les décisions autonomes d'un run, servies par
 * `GET /api/executions/{run_id}/decisions` (#1026) : la lecture qui dit **ce qui
 * a été décidé sans moi, et pourquoi**.
 *
 * `entrees` va du plus **récent** au plus ancien — comme le journal du run, et
 * non comme la frise : deux lectures chronologiques dans la même bascule doivent
 * aller dans le même sens.
 *
 * `total` et `hypotheses` comptent **avant** le plafond, et `tronquee` dit s'il a
 * mordu : les recompter sur ce qui a été reçu donnerait faux dès que la liste est
 * tronquée.
 */
export type DecisionsRun = {
  run_id: string;
  entrees: Decision[];
  total: number;
  hypotheses: number;
  plafond: number;
  tronquee: boolean;
};

/**
 * Les statuts de l'activité de run qui porte le bilan (`agent.activite`, étape
 * `bilan`) — rendu, réponse du modèle illisible, ou modèle muet (`bilan.py`,
 * `STATUT_BILAN_*`). Le journal les dit en mots.
 */
export const STATUT_BILAN_RENDU = "bilan_rendu";
export const STATUT_BILAN_ILLISIBLE = "bilan_illisible";
export const STATUT_BILAN_MUET = "bilan_muet";

/**
 * Où en est le bilan d'un run (#1285) — le champ `etat` de
 * `GET /api/executions/{run_id}/bilan` (`maestro/controltower/bilan.py`) :
 * `attendu` tant que le run n'est pas soldé, `en_redaction` pendant l'appel au
 * modèle, `rendu` quand il est là, `absent` sinon.
 */
export const ETAT_BILAN_ATTENDU = "attendu";
export const ETAT_BILAN_EN_REDACTION = "en_redaction";
export const ETAT_BILAN_RENDU = "rendu";
export const ETAT_BILAN_ABSENT = "absent";

/**
 * Pourquoi un bilan est absent. Chaque appel qui n'a rien rendu laisse sa ligne au
 * journal, si bien qu'aucune raison (`""`) veut dire qu'aucune rédaction n'a été
 * tentée à la fin du run.
 */
export const RAISON_BILAN_MODELE_MUET = "modele_muet";
export const RAISON_BILAN_REPONSE_ILLISIBLE = "reponse_illisible";

/** Les cinq rubriques d'un bilan (#1284) — ce que chaque constat dit. */
export const RUBRIQUE_LIVRE = "livre";
export const RUBRIQUE_ECHEC = "echec";
export const RUBRIQUE_ACTE = "acte";
export const RUBRIQUE_CONSOMMATION = "consommation";
export const RUBRIQUE_RECOMMANDATION = "recommandation";

/**
 * La famille des pièces d'**usage** (coût du run, usage d'une tâche) — toujours des
 * synthèses, jamais la ligne d'une entrée du journal (`bilan.py`, `FAMILLE_USAGE`).
 */
export const FAMILLE_PIECE_USAGE = "usage";

/** La nature d'un échec, jugée sur pièces par le modèle (#1284) — un échec seulement. */
export const NATURE_ALEA = "alea";
export const NATURE_DETERMINISTE = "deterministe";
export const NATURE_INDETERMINEE = "indeterminee";

/**
 * Un constat du bilan, **vérifié** contre ses pièces (#1284) : ce qu'il dit, et les
 * pièces (`P7`) qui le fondent. `nature` n'a de sens que pour un échec ; `tache` est
 * l'identifiant d'une tâche du run, vide s'il n'en nomme aucune ; `agent` et
 * `revision_playbook` disent qu'une recommandation vise le playbook d'un agent qui
 * a failli dans ce run.
 */
export type ConstatBilan = {
  rubrique: string;
  texte: string;
  pieces: string[];
  nature: string;
  tache: string;
  agent: string;
  revision_playbook: boolean;
};

/** Un constat que la vérification a refusé — gardé avec sa raison, jamais montré comme vrai. */
export type ConstatEcarteBilan = {
  rubrique: string;
  texte: string;
  pieces: string[];
  raison: string;
};

/**
 * Une pièce **citée** par un constat : un fait tiré du journal du run, et les
 * entrées (`j-0042`) dont il vient — celles que `GET /api/journal?ids=` rend.
 *
 * `synthese` (#1285) dit comment la montrer : une pièce d'entrée **est** une ligne
 * du journal, et la vue rend cette ligne telle que le journal la dit (son `texte`
 * est écrit pour le modèle) ; une synthèse (coût du run, usage d'une tâche,
 * tentatives, checklist) n'est la ligne d'aucune entrée, et son `texte` est la
 * phrase à montrer. Absent d'un backend antérieur à #1285.
 */
export type PieceBilan = {
  id: string;
  famille: string;
  texte: string;
  tache_id: string;
  entrees: string[];
  synthese?: boolean;
  /**
   * Une synthèse dite pour une personne (#1285) : des phrases, la tâche par son
   * titre, sans identifiant — le `texte` reste celui que le modèle a lu. Vide pour
   * une pièce d'entrée, et absent d'un bilan rendu avant #1285.
   */
  libelle?: string;
};

/**
 * Le bilan d'un run terminé, rendu sur les pièces de son journal (#1284, docs/05
 * §6.23). `pieces` ne porte que les pièces **citées** ; `pieces_offertes`,
 * `entrees_lues` et `pieces_laissees` disent ce que le modèle a lu et ce que le
 * budget a laissé de côté.
 */
export type BilanRun = {
  run_id: string;
  statut: string;
  fin: string | null;
  constats: ConstatBilan[];
  ecartes: ConstatEcarteBilan[];
  pieces: PieceBilan[];
  pieces_offertes: number;
  entrees_lues: number;
  pieces_laissees: number;
};

/**
 * La réponse de `GET /api/executions/{run_id}/bilan`. `bilan` est nul tant qu'il
 * n'y en a pas ; `etat` et `raison` (#1285) disent pourquoi — absents d'un backend
 * antérieur, qui ne savait rien dire de plus que « pas de bilan ».
 */
export type ReponseBilan = {
  run_id: string;
  bilan: BilanRun | null;
  etat?: string;
  raison?: string;
  /**
   * Le titre de chaque tâche du run, par identifiant (#1285) — servi avec le bilan
   * pour qu'un constat nomme sa tâche sans attendre la liste des tâches, ni
   * dépendre d'une panne qui l'aurait vidée.
   */
  taches?: Record<string, string>;
  /**
   * Ce que l'appel du bilan a coûté (#1285), compté au run après sa fin — `null`
   * quand il n'est pas connu. La tête du run l'inclut ; le bilan cite, lui, le
   * coût « jusqu'à sa fin » : la vue dit l'un pour que l'autre ne le contredise pas.
   */
  cout_bilan?: number | null;
};

/** Clés de tri et sens du journal requêtable (maestro/controltower/journal.py). */
export const TRI_JOURNAL_HORODATAGE = "horodatage";
export const TRI_JOURNAL_AGENT = "agent";
export const TRI_JOURNAL_TYPE = "type";
export const ORDRE_ASC = "asc";
export const ORDRE_DESC = "desc";

/** Plafond dur d'une page de journal (au-delà, le backend refuse en 422). */
export const TAILLE_PAGE_JOURNAL_MAX = 200;

/**
 * Une entrée du journal requêtable (`GET /api/journal`) : un événement persisté
 * doté d'un `id` stable (référençable, triable) — le reste reprend la forme d'un
 * `Evenement` (type, run, tâche, titre, agent, statut, détail, description,
 * projet, horodatage).
 * Le journal se restreint à un projet par `?projet=<id>` (#222) ; une entrée
 * sans `projet_id` ne relève d'aucun et sort donc de toute vue filtrée.
 *
 * `titre` et `description` s'y sont ajoutés en #478, quand la route a cessé
 * d'être une promesse : ce sont eux que la ligne d'activité **prononce**
 * (`resumeEvenement`), et sans eux un fil relu après rechargement dirait « dev a
 * terminé : une étape » là où le direct disait le nom de l'étape. Les charges
 * lourdes d'un `Evenement` (`usage`, `brief`, `sources`, `diff`) restent dehors :
 * aucune ligne ne les montre, et une page en compte jusqu'à 200.
 */
export type EntreeJournal = {
  id: string;
  type: string;
  run_id: string;
  tache_id: string;
  titre: string;
  agent: string;
  role: string;
  statut: string;
  detail: string;
  description: string;
  projet_id: string | null;
  horodatage: string;
  /** The verification code the event carried (#1764) — empty or absent otherwise. */
  verdict?: string;
};

/**
 * Une page du journal requêtable (`GET /api/journal`) : les `entrees` de la
 * page, le `total` (après filtres, **avant** pagination), la `page` courante
 * (1-indexée), la `taille` de page et le nombre de `pages`.
 */
export type PageJournal = {
  entrees: EntreeJournal[];
  total: number;
  page: number;
  taille: number;
  pages: number;
};

/** Types de trame d'un flux SSE de chat (maestro/controltower/chat.py). */
export const FRAGMENT_CHAT_DEBUT = "debut";
export const FRAGMENT_CHAT_DELTA = "fragment";
export const FRAGMENT_CHAT_FIN = "fin";
export const FRAGMENT_CHAT_INTERROMPU = "interrompu";
export const FRAGMENT_CHAT_ERREUR = "erreur";
/** Une **lecture** que l'interlocuteur vient de faire (#1223) — elle n'incrémente rien. */
export const FRAGMENT_CHAT_ETAPE = "etape";

/**
 * Une trame du flux SSE d'un fil de chat (`POST /api/chat/{agent}/flux`, #183) :
 * chaque `data: <json>` du `text/event-stream` en est une. `type` dit son rôle
 * (`debut` ouvre, `fragment` incrémente, `fin` clôt sur la réponse entière,
 * `interrompu` clôt sur ce qui a été persisté d'une réponse **arrêtée** (#695),
 * `erreur` signale qu'aucune réponse ne viendra) ; `auteur` est l'émetteur
 * (l'agent) ; `delta` porte l'incrément de texte — vide hors `fragment`, où il
 * porte la cause sur `erreur`.
 *
 * `message` porte un `MessageChat` complet sur les trames qui **bornent**
 * l'échange : celui de l'utilisateur sur `debut` — avec ses sources et leur
 * rapport de lecture (#692/#316) —, la réponse sur `fin`, et ce qui a été
 * persisté de la réponse arrêtée sur `interrompu` (`null` quand l'arrêt précède
 * le premier incrément). `null` sur `fragment` et `erreur`.
 *
 * `echange` (#695) nomme le flux lui-même et voyage sur **toutes** les trames :
 * c'est lui qu'on rend à `POST …/flux/{echange}/arret` pour arrêter la
 * génération.
 *
 * `conversation` (#694) dit **où** la réponse s'écrit, et voyage elle aussi sur
 * toutes les trames — `debut` comprise : un fil affiché sait dès la première si
 * ce qui arrive est le sien, sans attendre le `MessageChat` de la trame `fin`.
 *
 * `etape` (#1223) porte une **lecture** de l'interlocuteur, sur la seule trame
 * `etape` : elle arrive avant les `fragment` de la réponse et ne touche pas au
 * texte — la concaténation des `delta` reste exactement le message final.
 */
export type FragmentChat = {
  type: string;
  agent: string;
  auteur: string;
  delta: string;
  message: MessageChat | null;
  echange: string;
  conversation?: string;
  /** La lecture que porte la trame `etape` (#1223) — `null` sur toutes les autres. */
  etape?: EtapeFil | null;
};

/**
 * Le gestionnaire de versions d'un projet (docs/05 §6.7) — **détecté** sur le
 * disque, jamais déclaré par le client. `branche_base` est vide en HEAD
 * détaché, `distant` `null` sur un dépôt purement local.
 */
export type VcsProjet = {
  type: string;
  branche_base: string;
  distant: string | null;
};

/**
 * Ce qu'un projet expose aux agents : motifs `inclus` et `exclus`, **relatifs à
 * la racine** (style glob). `exclus` l'emporte sur `inclus`.
 */
export type PerimetreProjet = {
  inclus: string[];
  exclus: string[];
};

/**
 * Où en est l'outillage d'un projet (#1034, docs/37 §4.6, docs/38 §4.1).
 *
 * Trois champs, et ils ne viennent pas du même endroit — c'est la seule chose à
 * retenir ici :
 *
 * - `reporte_le` est une **décision**, persistée dans la fiche : quelqu'un a
 *   répondu « plus tard » à l'étape d'outillage. Vide sinon ;
 * - `genere` est un **constat du disque** : `.maestro/outillage/manifeste.json`
 *   est-il là ? Jamais stocké, pour la raison qui fait constater le `vcs` — un
 *   manifeste peut naître d'une génération relancée, être retiré à la main, ou
 *   venir d'un clone ;
 * - `a_faire` est le croisement des deux, calculé par l'API : reporté **et** pas
 *   encore généré. C'est exactement ce que la carte d'un projet affiche — *un
 *   projet qu'on a choisi d'outiller plus tard le dit, tant qu'il ne l'est pas*
 *   —, et c'est pourquoi l'écran ne le redéduit pas.
 */
export type OutillageProjet = {
  reporte_le: string;
  genere: boolean;
  a_faire: boolean;
};

/**
 * Un projet de l'utilisateur (`GET /api/projets`, #223) : une racine sur le
 * disque et son périmètre. `racine` est **canonicalisée** et rendue en POSIX sur
 * les trois OS ; `vcs` est `null` quand le projet n'est pas versionné — ce qui
 * reste parfaitement déclarable.
 */
export type Projet = {
  id: string;
  nom: string;
  racine: string;
  origine: string;
  vcs: VcsProjet | null;
  perimetre: PerimetreProjet;
  /** Où en est son outillage (#1034) — absent des fiches servies avant ce lot. */
  outillage?: OutillageProjet;
  cree_le: string;
  modifie_le: string;
};

/**
 * Un fichier du projet qui **prouve** un constat (`Piece.to_dict`, #1030).
 *
 * `chemin` est relatif à la racine, en POSIX. C'est lui que l'écran d'équipe
 * affiche sous un rôle proposé : une raison sans le fichier qui la porte est une
 * affirmation, et le ticket #1030 a fait de la preuve un champ plutôt qu'un
 * usage.
 */
export type PieceOutillage = {
  nom: string;
  chemin: string;
  role: string;
};

/**
 * Le verdict d'une commande que l'outillage écrit — jouée avant de l'être (#1160,
 * `maestro.outillage.verification.Verification`).
 *
 * `etat` vaut `verifiee` (jouée, rendue sans erreur — un démarrage : il tournait
 * encore au bout de sa fenêtre), `echouee` (jouée, rendue en erreur : `code` et la
 * fin de `sortie` le disent) ou `a-verifier` (pas jouée, ou sans verdict : `raison`
 * dit pourquoi). Chaîne et non union fermée : un état qu'une API plus récente
 * ajouterait se lit « à vérifier » plutôt que de casser l'écran.
 */
export type VerificationOutillage = {
  usage: string;
  commande: string;
  etat: string;
  raison: string;
  code: number | null;
  sortie: string;
  duree_s: number;
};

// --- L'équipe d'un projet (#1039 la propose, #1040 la crée) ----------------
//
// Les formes servies par `POST …/equipe/proposition` et `POST …/equipe`, docs/37.
// Elles descendent de `maestro.team.model` et de `maestro.team.creation` :
// une **proposition** ne crée rien et le dit (`cree: false`), un **rapport** de
// création dit ce qui existe désormais dans le projet.

/**
 * Une politique d'autorisations telle que l'API la sert et la reçoit
 * (`PolitiqueOutils.to_dict`, #110) — reprise ici sans être retraduite.
 *
 * ⚠ C'est **exactement** l'objet que la proposition a rendu, et qui repart tel
 * quel à la validation : la traduction « autorisations proposées → politique »
 * a lieu une seule fois, côté serveur (`ProposedRole.policy()`). Une seconde,
 * écrite dans l'écran, finirait par ne plus dire la même chose que celle qu'on
 * a montrée.
 */
export type PolitiqueEquipe = {
  allow: string[];
  ask: Record<string, string>;
  portees?: Record<string, string>;
  deny: string[];
};

/**
 * Une autorisation proposée : un outil, son **cran**, et **sa raison**
 * (`ProposedPermission.to_dict`, #1039).
 *
 * `cran` vaut `allow` / `ask` / `deny` ; `decideur` n'a de sens que sur `ask`
 * (#586) et porte alors le décideur **effectif** — `auto` ou `humain`, jamais
 * l'absence. La `raison` est le critère du ticket (#716) : un cran `auto` est
 * une décision humaine prise à froid, et une décision sans sa raison n'est
 * décidée par personne.
 *
 * `portee` (#1226) dit **où** ce cran vaut — `projet` : dans le dossier confié à
 * l'agent, le défaut reprenant la main dehors. Vide : partout. Ce qui la rend
 * décidable à la validation reste la `raison`, qui dit en toutes lettres ce que
 * l'agent fait seul et ce qui revient quand même à la personne.
 */
export type AutorisationEquipe = {
  outil: string;
  cran: string;
  decideur: string | null;
  portee?: string;
  raison: string;
};

/**
 * Un skill de l'outillage du projet que ce rôle branche
 * (`AttachedSkill.to_dict`, #1039).
 *
 * `etat` est celui de l'entrée d'outillage dont il sort : un `a-generer`
 * n'existera qu'une fois l'outillage écrit (#1033), et un rôle branché dessus
 * n'est pas une erreur mais un ordre de marche.
 */
export type SkillEquipe = {
  nom: string;
  chemin: string;
  etat: string;
  raison: string;
  commandes: string[];
};

/**
 * Un rôle que l'analyse propose de recruter (`ProposedRole.to_dict`, #1039).
 *
 * `justification` est **l'endroit du projet** qui fait exister ce rôle — le
 * fichier lu, pas une phrase : c'est ce qui rend la proposition contestable.
 * `gabarit` est le rôle figé dont il descend (docs/37 §2.1), `outils` ce qu'il
 * aura dans les mains (ce n'est **pas** une autorisation : c'est ce sur quoi
 * les autorisations portent), et `politique` les mêmes autorisations sous la
 * forme que la création persiste.
 */
export type RoleEquipe = {
  nom: string;
  role: string;
  gabarit: string;
  competences: string[];
  raison: string;
  justification: PieceOutillage | null;
  instances: number;
  raison_instances: string;
  outils: string[];
  playbook: string;
  /** `genere` : écrit pour ce projet (#257). `gabarit` : repli, dit comme tel. */
  playbook_origine: string;
  playbook_raison: string;
  intention: string;
  skills: SkillEquipe[];
  autorisations: AutorisationEquipe[];
  politique: PolitiqueEquipe;
  /**
   * Le rôle reçoit le navigateur de Maestro (#1532) — proposé par la composition
   * à qui regarde l'écran d'un projet web. Absent d'une proposition servie avant.
   */
  navigateur?: boolean;
};

/**
 * Ce que la personne lit du navigateur de Maestro (`maestro_browser()`,
 * #1532) : son nom et son usage, servis une fois avec la proposition — la face de
 * la carte et la ligne d'un rôle lisent la même phrase.
 */
export type NavigateurDeMaestro = {
  libelle: string;
  usage: string;
};

/**
 * Un rôle que l'analyse a **choisi de ne pas** proposer (`ExcludedRole.to_dict`).
 *
 * L'orchestrateur en fait toujours partie, *par décision* : c'est Maestro, et
 * c'est lui qui recrute (docs/37 §4.2). Sans cette liste, « pas de rôle base de
 * données » se lirait comme un oubli plutôt que comme un fait du projet.
 */
export type RoleEcarteEquipe = {
  nom: string;
  role: string;
  raison: string;
};

/**
 * L'équipe proposée pour un projet
 * (`POST /api/projets/{id}/equipe/proposition`, #1039, docs/37).
 *
 * `cree` est **toujours faux** et `validation` toujours « requise » : ce ne sont
 * pas des réglages mais les deux promesses du ticket rendues lisibles par
 * l'appelant, au patron de `lecture_seule` dans les bornes d'analyse.
 */
export type PropositionEquipe = {
  proposition: number;
  id: string;
  projet_id: string;
  faite_le: string;
  resume: string;
  source: Record<string, unknown> | null;
  /**
   * Qui a composé l'équipe (#1159) : `modele` — le modèle, pour le besoin du
   * projet ; `regles` — les règles des cinq gabarits, le repli quand le modèle
   * n'a pas abouti, `raison` disant pourquoi. Absent d'une proposition servie
   * avant #1159.
   */
  composition?: { origine: string; raison: string };
  /** Le navigateur de Maestro, dit une fois (#1532). Absent avant. */
  navigateur_de_maestro?: NavigateurDeMaestro;
  roles: RoleEquipe[];
  ecartes: RoleEcarteEquipe[];
  instances_total: number;
  cree: boolean;
  validation: string;
};

/**
 * Un rôle de l'équipe **telle que l'étape la montre**, envoyé avec une demande
 * de correction (`MembreEquipeRequete`, #1159) : ce que la personne a pu régler.
 */
export type MembreEquipe = {
  nom: string;
  role: string;
  retenu: boolean;
  instances: number;
  /** Le rôle a, à l'écran, le navigateur de Maestro (#1532). */
  navigateur: boolean;
  /**
   * Le playbook que la carte montre (#1521) : le modèle répond sur ce qu'il a lu,
   * et une convention fixée en mots gagne chaque rôle qu'elle contredit.
   */
  playbook: string;
};

/**
 * Le playbook d'un rôle montré, réécrit pour suivre ce que la personne a fixé
 * (#1521) — nommé comme sur le rôle, pour se poser sur sa ligne tel quel.
 */
export type PlaybookCorrige = Pick<
  RoleEquipe,
  "playbook" | "playbook_origine" | "playbook_raison"
>;

/**
 * Ce qu'une demande en langage naturel change à l'équipe montrée
 * (`POST /api/projets/{id}/equipe/correction`, #1159) — rien n'est créé.
 *
 * `ajouts` sont des rôles proposés de plein droit (playbook écrit pour ce
 * projet) ; `retraits`, `remis` et `instances` ne nomment que des rôles de
 * l'équipe montrée ; `reponse` est la phrase à afficher à la personne.
 */
export type CorrectionEquipe = {
  reponse: string;
  ajouts: RoleEquipe[];
  retraits: string[];
  remis: string[];
  instances: Record<string, number>;
  /**
   * À qui le navigateur de Maestro est donné (`true`) ou retiré (`false`), parmi
   * les rôles montrés (#1532). Absent d'une correction servie avant.
   */
  navigateur?: Record<string, boolean>;
  /**
   * Les playbooks des rôles montrés que la demande contredisait, réécrits pour la
   * suivre (#1521). Absent d'une correction servie avant.
   */
  playbooks?: Record<string, PlaybookCorrige>;
  cree: boolean;
};

/**
 * Ce qu'une demande de recrutement porte (`DemandeRecrutement.to_dict`, #1146) : le
 * travail qui attend une équipe, et le projet qui en manque.
 *
 * `projet_id` est celui **dont le message parle**, et c'est dans lui que l'équipe
 * naît — pas dans le projet de la fenêtre, qui a pu changer depuis. `objectif` est
 * la demande que le fil reprendra, une fois l'équipe créée, sans rien à retaper.
 */
export type DemandeRecrutement = {
  objectif: string;
  projet_id: string;
  /**
   * Le run qui **attend** cette décision (#1227) — vide quand la demande
   * précède tout run (#1146). C'est le témoin qui distingue les deux moments :
   * renseigné, le plan est déjà écrit, un seul rôle est proposé, et accepter ne
   * relance rien puisque le run reprend de lui-même.
   */
  run_id?: string;
  /** Le rôle que le plan appelle et que l'équipe n'a pas (#1227). */
  role?: string;
  /** Le gabarit dont ce rôle sort — ce que la carte rapporte pour l'obtenir. */
  gabarit?: string;
  /** Pourquoi ce rôle : le **plan**, et les tâches qui l'attendent (#1227). */
  raison?: string;
  /** Les tâches du plan qu'il prendrait, par leur intitulé (#1227). */
  taches?: string[];
};

/**
 * Ce qu'un geste de recrutement a **créé** (`EquipeRecrutee.to_dict`, #1262).
 *
 * Le pendant de `DemandeRecrutement` après le geste, et un **fait** : le fil le
 * récitait dans une phrase du code (« Équipe créée : Développeur — 1 agent. »), il
 * voyage désormais sur la réponse et se lit sous sa bulle, comme le run qu'une
 * réponse a ouvert (`run_id`). Lu dans le rapport de création, jamais dans ce qui
 * a été demandé : c'est ce qui existe désormais dans le projet.
 */
export type EquipeRecrutee = {
  projet_id: string;
  roles: { role: string; instances: number }[];
  instances_total: number;
};

/** Un rôle validé, tel qu'il repart à la création (`RoleEquipeRequete`, #1040). */
export type RoleValideEquipe = {
  nom: string;
  role: string;
  competences: string[];
  playbook: string;
  instances: number;
  gabarit: string;
  skills: { nom: string; chemin: string; commandes: string[] }[];
  politique: PolitiqueEquipe | null;
  /** Le rôle reçoit le navigateur de Maestro, tel que la carte l'a montré (#1532). */
  navigateur: boolean;
};

/** Un agent que la validation a créé dans le projet (`CreatedAgent.to_dict`, #1040). */
export type AgentCreeEquipe = {
  nom: string;
  role: string;
  instances: number;
  gabarit: string;
  skills: string[];
  politique: PolitiqueEquipe | null;
};

/**
 * Ce que la validation a créé (`POST /api/projets/{id}/equipe`, #1040).
 *
 * Le pendant du `cree: false` d'une proposition : celui-ci dit ce qui **a** été
 * fait. L'équipe se revoit et se modifie ensuite depuis les écrans d'agents du
 * projet (`/agents`, #1038).
 */
export type RapportCreationEquipe = {
  projet_id: string;
  proposition_id: string;
  cree: boolean;
  agents: AgentCreeEquipe[];
  instances_total: number;
};

/** Corps de `POST`/`PUT /api/projets` — le `vcs` n'y figure pas : il est constaté. */
export type DeclarationProjet = {
  nom: string;
  racine: string;
  origine: string;
  inclus: string[] | null;
  exclus: string[] | null;
};

/**
 * Un dossier listé par l'explorateur : son `nom`, son `chemin` absolu, le
 * marqueur `depot_git` (qui décide du patron d'écriture de #224) et le
 * `projet_id` du projet qui l'a déjà déclaré — `null` sinon.
 */
export type DossierExplorateur = {
  nom: string;
  chemin: string;
  depot_git: boolean;
  projet_id: string | null;
  /**
   * Pourquoi ce dossier est proposé — renseigné sur la **page d'entrée**
   * seulement (#278), `null` pour un sous-dossier énuméré. `repertoire` : le
   * répertoire des projets (#1022) ; `utilisateur` : le dossier utilisateur ;
   * `recent` : le parent d'un projet récemment déclaré ; `projet` : une racine
   * déjà déclarée ; `volume` : un disque du poste ; `configuree` : une racine
   * de `MAESTRO_EXPLORATEUR_RACINES` ; `autorise` : un dossier autorisé depuis
   * l'écran (#1610).
   */
  origine: OrigineDossier | null;
};

/** Les origines qu'un point d'entrée de l'explorateur peut porter (#278). */
export type OrigineDossier =
  | "repertoire"
  | "utilisateur"
  | "recent"
  | "projet"
  | "volume"
  | "configuree"
  | "autorise";

/**
 * Le **premier lancement** du poste (`GET /api/accueil`, #642) : `a_faire` tant
 * qu'aucun projet n'est déclaré et que le parcours n'a jamais été terminé,
 * `termine_le` la date de sa fin (`null` : jamais). Les étapes ne sont pas ici :
 * chacune se lit sur le réglage qu'elle pose.
 */
export type EtatAccueil = {
  a_faire: boolean;
  termine_le: string | null;
};

/**
 * Le **répertoire des projets** (`GET`/`PUT /api/projets/repertoire`, #1022) :
 * où naît un projet neuf. `par_defaut` dit qu'aucun réglage n'a été posé —
 * c'est alors `Maestro` sous le dossier personnel. `cree` dit que **la lecture**
 * a créé le dossier (« créé à la première utilisation ») : l'écran peut le
 * mentionner, il ne le devine pas. `refus` porte le motif quand le répertoire
 * réglé est devenu indéclarable — un disque débranché n'empêche pas de déclarer
 * un projet ailleurs.
 */
export type RepertoireProjets = {
  chemin: string;
  par_defaut: boolean;
  existe: boolean;
  cree: boolean;
  refus: RefusProjet | null;
};

/**
 * L'état du **sélecteur de dossier natif** (`GET /api/projets/selecteur`, #278).
 * `disponible` décide entre un bouton et une phrase : l'écran ne montre jamais
 * un bouton qui échouerait au clic. `motif` porte le code stable
 * (`selecteur-hors-poste` en mode serveur, `selecteur-desactive`,
 * `selecteur-sans-outil`), `outil` le programme qui ouvrira le dialogue.
 */
export type DisponibiliteSelecteur = {
  disponible: boolean;
  motif: string | null;
  message: string;
  outil: string | null;
};

/**
 * Ce qu'EF-38 dit d'un chemin proposé comme racine — le corps de
 * `POST /api/projets/racine` (#938), et le cœur de celui du sélecteur.
 *
 * `chemin` est le dossier **canonicalisé** ; `racine_valide` dit s'il est
 * déclarable tel quel ; sinon `refus` porte le motif (racine de disque, dossier
 * utilisateur nu, chemin qui n'est pas un dossier…), que l'écran **montre** au
 * lieu de le découvrir à la soumission.
 */
export type VerdictRacine = {
  chemin: string | null;
  racine_valide: boolean;
  refus: RefusProjet | null;
};

/**
 * Ce que rend `POST /api/projets/selecteur` (#278) : le verdict ci-dessus, plus
 * `annule`, qui distingue « la fenêtre a été fermée » — un geste normal, pas une
 * erreur — d'un chemin choisi.
 */
export type ChoixSelecteur = VerdictRacine & {
  annule: boolean;
};

/**
 * Une page de l'explorateur de dossiers (`GET /api/projets/explorateur`, #223) :
 * un navigateur ne livre jamais de chemin absolu, c'est le backend qui énumère
 * (docs/05 §2.7). `chemin` est `null` sur la page d'entrée (les racines
 * elles-mêmes) ; `parent` est `null` quand remonter sortirait des racines — la
 * frontière se **voit** dans la réponse au lieu de se découvrir au clic suivant.
 * `tronque` dit qu'au-delà de 500 entrées la liste est coupée.
 */
export type PageExplorateur = {
  chemin: string | null;
  parent: string | null;
  racines: string[];
  dossiers: DossierExplorateur[];
  tronque: boolean;
};

/**
 * Le corps d'erreur des routes projets : un **objet**, pas une phrase. `motif`
 * est un code stable (`chemin-sensible`, `hors-racines-explorables`,
 * `dossier-absent`…) que l'écran peut traduire ou router ; `message` la phrase
 * lisible. Un refus en porte toujours un — l'explorateur ne rend jamais une
 * liste vide à la place (docs/05 §6.7).
 */
export type RefusProjet = {
  motif: string;
  message: string;
  /**
   * Porté par `hors-racines-explorables` seulement (#1610) : le dossier refusé
   * peut-il s'autoriser d'ici ? `refus` à `null` dit que `validate_root`
   * l'accepterait — l'écran propose alors le geste ; sinon il dit pourquoi.
   */
  autorisation?: AutorisationDossier;
};

/** Ce qu'un refus hors frontière dit de son dossier (#1610) : son chemin, et le verdict d'EF-38. */
export type AutorisationDossier = {
  chemin: string;
  refus: RefusProjet | null;
};

/**
 * Un dossier autorisé depuis l'écran (`GET /api/projets/dossiers-autorises`,
 * #1610), avec son verdict du moment : `refus` dit qu'il ne sert plus de
 * frontière (disque débranché, dossier supprimé).
 */
export type DossierAutorise = {
  chemin: string;
  refus: RefusProjet | null;
};

/** La liste des dossiers autorisés, dans l'ordre de leur autorisation (#1610). */
export type DossiersAutorises = {
  dossiers: DossierAutorise[];
};
