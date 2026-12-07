/**
 * A text the person agreed to keep as text, judged good (#1764): rendered as text, to be
 * reported in the project — never shown as done, nor as a failure. The card, the feed and
 * the task's detail say it in words, and the detail shows the text that remains to report.
 */

import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Kanban } from "@/components/Kanban";
import { verificationDe } from "@/lib/detailTache";
import { resumeEvenement } from "@/lib/evenements";
import { evenementDepuisEntree } from "@/lib/journal";
import { libelleStatut } from "@/lib/format";
import {
  CONSTAT_TENU,
  EVENEMENT_AGENT_ACTIVITE,
  VERIFICATION_TEXT_TO_REPORT,
  type VerificationTache,
} from "@/lib/types";

import { agentFactice, evenementFactice, projetFactice, tacheFactice } from "./aides";

const TEXT = "Maestro orchestre des agents pour livrer un projet vérifié.";
const TO_REPORT = "Rendu en texte, à reporter dans le projet";

function verdict(): VerificationTache {
  return {
    statut: VERIFICATION_TEXT_TO_REPORT,
    resume:
      "rendu en texte, à reporter dans le projet — le texte satisfait 1/1 critère(s), et rien n'en est écrit dans le projet",
    empechement: "",
    livraison: 1,
    constats: [
      {
        critere: "le paragraphe présente le projet en français",
        etat: CONSTAT_TENU,
        preuve: "« orchestre des agents »",
        commande: "",
        code: null,
      },
    ],
    text_to_report: TEXT,
  };
}

function kanban() {
  render(
    <Kanban
      taches={[
        tacheFactice({ titre: "Rédiger la présentation", statut: "terminee", verification: verdict() }),
      ]}
      agents={[agentFactice({ nom: "redacteur", role: "Rédaction" })]}
      reassigner={vi.fn()}
      projet={projetFactice()}
    />,
  );
}

describe("a text to report in the project", () => {
  it("has its own words, neither done nor failed", () => {
    expect(libelleStatut(VERIFICATION_TEXT_TO_REPORT)).toBe(TO_REPORT);
  });

  it("keeps its verdict and the text that remains to report", () => {
    const verification = verificationDe(tacheFactice({ verification: verdict() }));

    expect(verification?.statut).toBe(VERIFICATION_TEXT_TO_REPORT);
    expect(verification?.texteAReporter).toBe(TEXT);
  });

  it("says on its card that it is to report, never « Terminée »", () => {
    kanban();
    const carte = screen.getByRole("button", { name: /Ouvrir le détail de la tâche/ });

    expect(within(carte.closest("article") ?? carte).getByText(TO_REPORT)).toBeInTheDocument();
    expect(within(carte.closest("article") ?? carte).queryByText("Terminée")).toBeNull();
  });

  it("shows in its detail the verdict apart and the text to report", async () => {
    kanban();
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /Ouvrir le détail de la tâche/ }));
    const section = within(screen.getByRole("dialog")).getByRole("region", {
      name: "Vérification",
    });

    expect(within(section).getByText(TO_REPORT)).toBeInTheDocument();
    expect(within(section).queryByText("Vérifiée")).toBeNull();
    expect(within(section).getByLabelText("Texte à reporter dans le projet")).toHaveTextContent(
      TEXT,
    );
  });

  it("is said in the feed as rendered in text, to report — on its verification and its issue", () => {
    expect(
      resumeEvenement(
        evenementFactice({
          type: EVENEMENT_AGENT_ACTIVITE,
          statut: VERIFICATION_TEXT_TO_REPORT,
          detail: verdict().resume,
        }),
      ),
    ).toBe(`${TO_REPORT} — ${verdict().resume}`);
    const issue = resumeEvenement(
      evenementFactice({
        titre: "Rédiger la présentation",
        agent: "redacteur",
        statut: "terminee",
        verification: verdict(),
      }),
    );
    expect(issue).toBe("redacteur a rendu « Rédiger la présentation » en texte — à reporter dans le projet");
    expect(issue).not.toMatch(/a terminé/);
  });

  it("is said so in the run's journal, read back from its entry", () => {
    // The journal entry carries the verdict code only (#1764): enough for the
    // phrase, reloaded from the history, never to fall back on « a terminé ».
    const issue = resumeEvenement(
      evenementDepuisEntree({
        id: "j-0024",
        type: "tache.statut",
        run_id: "fc809acfa1b2",
        tache_id: "phrase-herbier",
        titre: "Rédiger la phrase de présentation de l'herbier",
        agent: "redacteur",
        role: "Rédaction",
        statut: "terminee",
        detail: "",
        description: "",
        projet_id: "prj-e5b208d2",
        horodatage: "2026-12-07T11:24:49+00:00",
        verdict: VERIFICATION_TEXT_TO_REPORT,
      }),
    );
    expect(issue).toBe(
      "redacteur a rendu « Rédiger la phrase de présentation de l'herbier » en texte — à reporter dans le projet",
    );
    // The run's acceptance has its words too, never its code, never « tenue ».
    const recette = libelleStatut("recette_text_to_report");
    expect(recette).toMatch(/à reporter dans le projet/);
    expect(recette).not.toMatch(/recette_|tenue/i);
  });
});
