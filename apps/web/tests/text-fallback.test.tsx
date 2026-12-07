/**
 * A task given to a provider that cannot act (#1759): the run asks before executing it,
 * and the text fallback, once agreed to, is named in the journal and the run view.
 *
 * Three readings: the request as the thread and the run view show it (`CarteValidation`,
 * the reason carrying what is proposed); the sentence of the agreed fallback
 * (`resumeEvenement`), read with the decisions; and the journal that lists it.
 */

import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import PageJournal from "@/app/journal/page";
import { CarteValidation } from "@/components/CarteValidation";
import { NIVEAU_DECISION, niveauEvenement, resumeEvenement } from "@/lib/evenements";
import { libelleStatut } from "@/lib/format";
import { EVENEMENT_AGENT_ACTIVITE, STATUT_TEXT_FALLBACK } from "@/lib/types";

import { evenementFactice, rendreAvecEtat, validationFactice } from "./aides";

/** The engine's request reason (`maestro.engine.text_fallback.text_fallback_request`). */
const REQUEST =
  "L'agent « dev » est réglé sur le fournisseur « openai » (modèle « qwen2.5:3b »), qui ne " +
  "sait pas agir : il ne lit ni n'écrit les fichiers du projet, ne lance aucune commande et " +
  "ne monte aucun serveur MCP. Cette tâche devait s'exécuter dans son espace de travail. Ce " +
  "qui est proposé : approuver un livrable texte seul, assumé comme tel — aucun fichier ne " +
  "sera écrit ; ou refuser, puis confiez l'agent à un fournisseur outillé (« claude ») dans " +
  "son éditeur, et relancer.";

/** The engine's journal line once agreed (`text_fallback_sentence`). */
const FALLBACK =
  "Repli texte accordé : livrable texte seul sur le fournisseur « openai », sans fichier " +
  "écrit, sans commande ni serveur MCP.";

const fallbackEvent = () =>
  evenementFactice({
    type: EVENEMENT_AGENT_ACTIVITE,
    agent: "dev",
    tache_id: "ecrire-module",
    titre: "Écrire le module",
    statut: STATUT_TEXT_FALLBACK,
    detail: FALLBACK,
  });

describe("before the task: the request says why, and what is proposed", () => {
  it("shows the reason with both proposals, and asks for a decision", async () => {
    const decider = vi.fn().mockResolvedValue(undefined);
    const utilisateur = userEvent.setup();
    render(
      <CarteValidation
        validation={validationFactice({
          tache_id: "ecrire-module",
          titre: "Écrire le module",
          description: "Créer le fichier calcul.py.",
          agent: "dev",
          raison: REQUEST,
        })}
        decider={decider}
        maintenant={null}
      />,
    );

    expect(screen.getByText(/Motif : L'agent « dev » est réglé sur le fournisseur « openai »/))
      .toBeInTheDocument();
    expect(screen.getByText(/approuver un livrable texte seul/)).toBeInTheDocument();
    expect(screen.getByText(/fournisseur outillé \(« claude »\)/)).toBeInTheDocument();

    // Nothing is decided until someone answers.
    expect(decider).not.toHaveBeenCalled();
    await utilisateur.click(screen.getByRole("button", { name: "Approuver" }));
    expect(decider).toHaveBeenCalledWith("ecrire-module", true);
  });
});

describe("after consent: the fallback is named", () => {
  it("renders the engine's sentence, provider included, never as a gesture", () => {
    const phrase = resumeEvenement(fallbackEvent());

    expect(phrase).toBe(`dev · ${FALLBACK}`);
    expect(phrase).toContain("« openai »");
  });

  it("is read with the decisions, under its own label", () => {
    expect(niveauEvenement(fallbackEvent())).toBe(NIVEAU_DECISION);
    expect(libelleStatut(STATUT_TEXT_FALLBACK)).toBe("Repli texte accordé");
  });

  it("appears in the journal, beside the task's other lines", () => {
    rendreAvecEtat(<PageJournal />, {
      evenements: [
        evenementFactice({
          type: "tache.statut",
          agent: "dev",
          tache_id: "ecrire-module",
          titre: "Écrire le module",
          statut: "terminee",
        }),
        fallbackEvent(),
      ],
    });

    const fil = screen.getByRole("region", { name: "Activité en direct" });
    expect(within(fil).getAllByText(/Repli texte accordé : livrable texte seul/).length)
      .toBeGreaterThan(0);
  });

  it("an activity of a tooled provider is still rendered as a gesture", () => {
    const geste = resumeEvenement(
      evenementFactice({
        type: EVENEMENT_AGENT_ACTIVITE,
        agent: "dev",
        statut: "activite",
        detail: "Write · calcul.py",
      }),
    );

    expect(geste).toBe("dev · Write · calcul.py");
    expect(geste).not.toContain("Repli texte");
  });
});
