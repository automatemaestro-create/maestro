"""A person's actions on the real stack, and what they ask of the workstation (#1569).

What the comparative bench and the constructed exercise share: saying a message to the chat,
bringing a project into being in the conversation and placing it, conducting its tooling,
validating the proposed team, granting a run and following it to its outcome, resuming an
interrupted run — then, on the workstation side, running a written command as an agent would
run it and serving a deliverable to probe its pages.

Everything goes through **the real front door**: the Control Tower API, over HTTP, through the
orchestrator's chat (`maestro.scenarios.api`). Nothing here chooses a path: this module
provides actions, and whoever composes them decides the order — a side-by-side measurement
(`maestro.scenarios.comparatif`), or the exercise a session builds for what it has just
implemented (`maestro.scenarios.exercice`). No fixed path composes them (#1568): their
docstrings keep the reason for each, and the defects it has learned to avoid on the real stack.
"""

from __future__ import annotations

import os
import socket
import threading
import time
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from maestro.controltower.battement import VITALITE_ORPHELIN
from maestro.controltower.chat import DECISION_ECRIRE, DECISION_PASSER
from maestro.controltower.state import STATUTS_EXECUTION_TERMINAUX
from maestro.lanceur.lanceur import HOTE_DEFAUT
from maestro.lanceur.systeme import Systeme
from maestro.outillage.questionnaire import PROPOSITION_RETENUE
from maestro.outillage.verification import Delais
from maestro.sandbox import verification as execution
from maestro.scenarios.api import (
    RUN_TIMEOUT_S,
    APIClient,
    APIError,
    validated_team,
    wait_for_run,
)
from maestro.scenarios.judge import Judge
from maestro.scenarios.projects import Workshop
from maestro.scenarios.report import Journal, Outcome, impeded, red
from maestro.scenarios.restart import restart_api

#: What the final recap is given to appear in the chat, and the interval between two
#: readings (#1224). The recap leaves **after** the run is settled — writing it is a model
#: call —, so reading it only once would miss it on a product that works. Two minutes: the
#: margin of a single model call on a bounded context, not that of a run.
RECAP_WAIT_S = 120.0
RECAP_INTERVAL_S = 2.0


#: What the end of a tooled run is given to appear (#1343): the recap, and the tooling
#: reviewed on the built project — the commands are replayed there while the model writes,
#: and the message only leaves with both. The recap plus a whole verification
#: (`Delais.total_s`, read and not copied).
REVIEW_WAIT_S = RECAP_WAIT_S + Delais().total_s


#: The encoding under which Maestro's stack runs a project's commands — the one that
#: `start.sh` and `maestro.lanceur` export (#141). See `run_command`.
COMMAND_ENCODING = ("PYTHONIOENCODING", "utf-8")


#: What a test doubles to run a written command: `(command, folder, timeout)`
#: → what it returned, in the shape of `maestro.sandbox.verification.jouer`.
CommandRunner = Callable[[str, Path, float], execution.Execution]


#: What the person answers to a tooling question: the question as the chat serves it
#: → `(value, free_form)`, `free_form` when they answer in their own words rather than
#: with an option of the card (`tool_in_chat`).
Responder = Callable[[Mapping[str, Any]], tuple[str, bool]]


API_FOLDER = "_api"


#: The person's answer to a question from the chat: they know nothing more, and let
#: Maestro choose. An action cannot guess what it will be asked; it can say what someone
#: with no opinion would say.
NO_PRECISION_ANSWER = (
    "Je n'ai pas d'autre précision : choisissez ce qui vous paraît le mieux et "
    "proposez-moi le projet."
)


#: How many turns the chat has to reach a proposal — the first one, then the corrected
#: one. "At most the questions that are missing" (#1294): three turns is already two
#: questions for a showcase site; beyond that, the chat is not proposing, it is
#: interrogating.
PROPOSAL_TURNS = 3


#: How many actions the tooling has to build itself in the conversation — questions and
#: items together. A recommendation today writes a handful of files (`AGENTS.md`, one skill
#: per observed use): twenty actions is enough to ask the missing questions then write each
#: item, not a conversation that never ends.
TOOLING_ACTIONS = 20


#: What the person answers to a tooling question that recommends nothing: they have no
#: opinion. A question that recommends one receives **its** recommendation, just as the
#: proposed team is taken as is (`validated_team`): a bench that chose in place of the
#: product would judge something other than what it proposes.
TOOLING_ANSWER = "Je n'ai pas d'avis là-dessus : choisissez ce qui convient le mieux à ce projet."


@dataclass
class Context:
    """Everything the actions need to know about the world — and nothing else.

    Each dependency is **injectable**, and that is what lets the tests play the actions
    against a fake API and a fake provider, without network, without a real clock and
    without launching a subprocess.

    `project_id` and `root` are **written by the actions** that declare a project, and
    read back by whoever composes them: they name the throwaway project, and the report
    needs them even when the path stops before its outcome — that is where the evidence
    remained.

    `approvals` (#1226) is what the trial **decided in the person's place**: one tool per
    approved request. It fills up while the run is followed, and the report counts it.

    `restarter` and `page_probe` (#1408) are the two actions that touch the world outside
    the API: shutting down then restarting the API that serves the bench
    (`maestro.scenarios.restart`), and requesting a page from the served deliverable.
    """

    client: APIClient
    workshop: Workshop
    judge: Judge
    journal: Journal = field(default_factory=Journal)
    run_timeout_s: float = RUN_TIMEOUT_S
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    restarter: Callable[[], str] | None = None
    page_probe: Callable[[str], int | None] | None = None
    project_id: str = ""
    root: Path | None = None
    approvals: list[str] = field(default_factory=list)

    def note(self, label: str, detail: str = "") -> None:
        """Records a step of the run log."""
        self.journal.note(label, detail)

    def cycle_api(self) -> str:
        """Shuts down then restarts the API serving the bench — the real process, unless injected.

        The restarted API's log goes into the trial's workshop: it is evidence for the
        verdict, and the launcher that started the first one knows nothing of it.
        """
        if self.restarter is not None:
            return self.restarter()
        log = self.workshop.root / API_FOLDER / f"api-{datetime.now():%H%M%S}.log"
        return restart_api(self.client, log=log)

    def probe_page(self, url: str) -> int | None:
        """The HTTP status of a served deliverable's page — the real request, unless injected."""
        probe = self.page_probe or probe_page
        return probe(url)


def run_command(command: str, folder: Path, timeout_s: float) -> execution.Execution:
    """Runs a command written by the tooling, **as an agent would run it** (#1162).

    Through the agents' bash — Git Bash under Windows, never WSL's `bash.exe` —, found and
    launched by the mechanics of the product's verification (`maestro.sandbox.verification`):
    a start stopped at the timeout is stopped with its descendants, and that is a mechanism
    of the system, not a verdict. The **verdict** belongs to whoever replays
    (`maestro.scenarios.rubric`). Without bash on the workstation, `OSError`: the replay
    could not be played, it is not the product that was wrong.

    ⚠ **In the stack's environment, not in that of the terminal that launches the replay.**
    Maestro runs a project's commands — its verification (#1160) as well as its agents —
    under `PYTHONIOENCODING=utf-8`, which `start.sh` and the launcher export (#141); without
    it, the replay would measure its terminal, and tests green for the agent that wrote them
    would turn red on a cp1252 output (#1162). The setting never replaces an explicit choice
    of the environment.
    """
    interpreter = execution.interprete()
    if interpreter is None:
        raise OSError(
            "aucun bash n'a été trouvé sur ce poste pour rejouer les commandes — celui des "
            "agents (Git Bash sous Windows)"
        )
    os.environ.setdefault(*COMMAND_ENCODING)
    return execution.jouer(command, folder, interprete=interpreter, delai_s=timeout_s)


def declare_project(ctx: Context, name: str, root: Path, *, origin: str) -> str:
    """Declares the trial's throwaway project and keeps it in the context."""
    project_id = ctx.client.declare_project(name, str(root), origin=origin)
    ctx.project_id, ctx.root = project_id, root
    ctx.note("projet déclaré", f"{project_id} — {root}")
    return project_id


def assign_team(ctx: Context, project_id: str) -> int:
    """Creates the team that the project's analysis recommends — **setup**, not the oracle.

    Through the project's team route (#1039, #1040), and not through the chat: what is
    measured starts afterwards. The proposed team is taken **as is** (`validated_team`),
    because a user discovering the product accepts what they are shown.
    """
    proposal = ctx.client.team_proposal(project_id)
    validated = validated_team(proposal)
    ctx.client.create_team(project_id, validated)
    names = ", ".join(str(role["nom"]) for role in validated["roles"])
    ctx.note("équipe créée", f"{len(validated['roles'])} rôle(s) : {names}")
    return len(validated["roles"])


def ask(ctx: Context, conversation: str, project_id: str, text: str) -> dict[str, Any]:
    """Sends the work request to the chat and returns the orchestrator's response."""
    response = ctx.client.send(text, project_id=project_id, conversation=conversation)
    ctx.note("demande envoyée", text)
    ctx.note("réponse du fil", excerpt(response))
    return response


def grant(
    ctx: Context,
    conversation: str,
    project_id: str,
    *,
    bounds: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Gives agreement to the proposed framing and returns the response that opens the run."""
    response = ctx.client.decide_framing(
        conversation=conversation, project_id=project_id, bounds=bounds
    )
    ctx.note("accord donné", excerpt(response))
    return response


def follow(
    ctx: Context,
    run_id: str,
    project_id: str,
    *,
    approve: bool = True,
    requests: list[dict[str, Any]] | None = None,
    timeout_s: float | None = None,
) -> dict[str, Any]:
    """Follows the run to its outcome and notes what it was.

    `approve` and `requests` are those of `wait_for_run`: the person who refuses, and what
    they refused. `timeout_s` replaces the per-run timeout when part of it has already
    been waited.
    """
    detail = wait_for_run(
        ctx.client,
        run_id,
        project_id=project_id,
        timeout_s=ctx.run_timeout_s if timeout_s is None else timeout_s,
        note=ctx.note,
        clock=ctx.clock,
        sleep=ctx.sleep,
        approvals=ctx.approvals,
        approve=approve,
        pending_items=requests,
    )
    ctx.note(
        "run soldé",
        f"statut « {detail.get('statut')} », cause « {detail.get('cause') or '—'} », "
        f"{detail.get('nb_taches')} tâche(s), {amount(detail)}",
    )
    return detail


def excerpt(message: Mapping[str, Any], length: int = 300) -> str:
    """The content of a chat message, bounded — the report is read with the naked eye."""
    content = str(message.get("contenu") or "").strip().replace("\n", " ")
    return content if len(content) <= length else f"{content[: length - 1]}…"


def amount(detail: Mapping[str, Any]) -> str:
    """The run's cost in words, or the fact that none was reported."""
    cost = detail.get("cout_usd")
    return "coût non rapporté" if cost is None else f"{float(cost):.4f} $"


def cost(detail: Mapping[str, Any] | None) -> float | None:
    """The run's cost, as the API aggregates it — `None` when nothing is known."""
    if not detail:
        return None
    cost = detail.get("cout_usd")
    return None if cost is None else float(cost)


def run_of(response: Mapping[str, Any]) -> str:
    """The run that the chat's response opened — empty string if it opened none."""
    return str(response.get("run_id") or "")


def chat_proposal(
    ctx: Context,
    conversation: str,
    response: dict[str, Any],
    *,
    precision: str = NO_PRECISION_ANSWER,
) -> dict[str, Any] | None:
    """The project card that the chat lays down, answering its questions — `None` otherwise.

    `precision` is what the person answers when the chat asks them something before
    proposing: no opinion by default, their sheet for the exercise (#1569).
    """
    for turn in range(PROPOSAL_TURNS):
        proposed = response.get("projet_propose")
        if isinstance(proposed, Mapping) and proposed.get("racine"):
            return dict(proposed)
        if turn + 1 >= PROPOSAL_TURNS:
            break
        response = ask(ctx, conversation, "", precision)
    return None


def same_folder(a: str, b: Path) -> bool:
    """Two spellings of the same folder recognise each other — the API returns canonical POSIX."""
    try:
        return Path(a).resolve() == b.resolve()
    except OSError:  # pragma: no cover - path unreadable for the OS
        return False


def project_in_words(proposed: Mapping[str, Any]) -> str:
    """A project proposal in one line — the run log's evidence."""
    return (
        f"« {proposed.get('nom')} » — {proposed.get('racine')} — origine "
        f"{proposed.get('origine') or '—'}, versionner : {proposed.get('versionner')}"
    )


def create_in_workshop(
    ctx: Context,
    conversation: str,
    request: str,
    root: Path,
    scenario: str,
    *,
    mount: Callable[[], AbstractContextManager[object]] = nullcontext,
    precision: str = NO_PRECISION_ANSWER,
) -> Outcome | None:
    """Has the chat **without a project** propose a new project, placed in `root`.

    Returns `None` when the proposed project is placed there.

    The first half of the inception (#1294): the person's sentence, the proposal, and the
    correction in words that places the folder in the trial's workshop. Nothing is declared
    yet: the agreement does that (`launch_in_chat`). A correction that does not take is an
    **impediment** — the trial declares nothing anywhere but in the workshop.

    `mount` (#1512) wraps this correction, and it alone: it is an action of the bench,
    which places the project where it will read it back, and not an action of the person,
    who would have accepted the proposed folder. The comparative bench suspends its count
    of actions there (`maestro.scenarios.comparatif.ClientCompteur.montage`).

    `precision` is what the person answers if the chat questions them before proposing
    (`chat_proposal`).
    """
    proposed = chat_proposal(
        ctx, conversation, ask(ctx, conversation, "", request), precision=precision
    )
    if proposed is None:
        return red(
            f"le fil n'a proposé aucun projet en {PROPOSAL_TURNS} tours pour « {request} »",
            cost_usd=None,
        )
    ctx.note("projet proposé", project_in_words(proposed))
    if same_folder(str(proposed.get("racine") or ""), root):
        return None
    with mount():
        corrected = chat_proposal(
            ctx,
            conversation,
            ask(ctx, conversation, "", f"Mets-le plutôt dans le dossier {root.as_posix()}."),
        )
    if corrected is None or not same_folder(str(corrected.get("racine") or ""), root):
        return impeded(
            "le projet n'a pas pu être rangé dans l'atelier du banc (proposé : "
            f"{(corrected or proposed).get('racine')}) : {scenario} ne déclare rien ailleurs",
            cost_usd=None,
        )
    ctx.note("dossier rangé dans l'atelier", project_in_words(corrected))
    return None


@dataclass(frozen=True)
class Launch:
    """A project born in the chat, tooled and staffed, and the run its work opened.

    A person's path from the first word to the run (`launch_in_chat`), and what is read
    afterwards: the written items, the team the analysis proposed and the one that was
    validated.
    """

    project_id: str
    run_id: str
    written: tuple[str, ...]
    proposal: Mapping[str, Any]
    validated: Mapping[str, Any]

    @property
    def team(self) -> str:
        """The recruited roles, by name."""
        return ", ".join(str(role["nom"]) for role in self.validated["roles"])


def launch_in_chat(
    ctx: Context,
    conversation: str,
    root: Path,
    work: str,
    *,
    versioned: bool = False,
    respond: Responder | None = None,
) -> Launch | Outcome:
    """The agreement, the tooling, the team, then the run — the launch, or why it did not happen.

    Everything goes through the chat, in the order a person lives it (#1162): they accept
    the proposed project, decide each tooling item the conversation shows them, request a
    first piece of work, validate the team they are proposed, then grant the run.

    `versioned` (#1408) requests a project **under Git** before the work: versioned at its
    inception when the chat proposed it, otherwise by the Projects screen's action
    (`POST …/versionner`) — a workstation that cannot version is an impediment, never a
    red of the product.

    `respond` is the person who answers the tooling questions (`tool_in_chat`): no opinion
    by default, their own choices for the comparative bench (#1512).
    """
    inception = accept_project(ctx, conversation, root, versioned=versioned, respond=respond)
    if isinstance(inception, Outcome):
        return inception
    project_id, written = inception

    response = ask(ctx, conversation, project_id, work)
    if not response.get("recrutement"):
        return red(
            "le fil n'a proposé aucune équipe sur un projet qui n'en a pas "
            f"(proposition de run : {str(response.get('proposition') or '—')!r})",
            run_id=run_of(response),
            cost_usd=None,
        )
    recruitment = validate_team(ctx, conversation, project_id)
    if isinstance(recruitment, Outcome):
        return recruitment
    proposal, validated, follow_up = recruitment
    if not follow_up.get("proposition"):
        return red("l'équipe validée, le fil n'a pas reproposé le travail demandé", cost_usd=None)
    run_id = run_of(grant(ctx, conversation, project_id))
    if not run_id:
        return red("l'accord n'a ouvert aucun run", cost_usd=None)
    return Launch(project_id, run_id, written, proposal, validated)


def accept_project(
    ctx: Context,
    conversation: str,
    root: Path,
    *,
    versioned: bool = False,
    respond: Responder | None = None,
) -> tuple[str, tuple[str, ...]] | Outcome:
    """Accepts the project the chat proposes, then conducts its tooling — `(project, written)`.

    The second half of the inception (#1294), after `create_in_workshop`: the agreement
    declares the project, the conversation tools it item after item (`tool_in_chat`), and
    `versioned` puts it under Git — see `launch_in_chat`, which then chains the work, and
    the exercise (#1569), which stops there.
    """
    agreement = ctx.client.declare_through_chat(conversation=conversation)
    ctx.note("accord donné", excerpt(agreement))
    created = agreement.get("projet_cree")
    if not isinstance(created, Mapping) or not created.get("id"):
        return red(f"l'accord n'a déclaré aucun projet : {excerpt(agreement)}", cost_usd=None)
    project_id = str(created["id"])
    ctx.project_id, ctx.root = project_id, root

    written, unfinished = tool_in_chat(ctx, conversation, agreement, respond=respond)
    if unfinished:
        return red(unfinished, cost_usd=None)
    if not written:
        return red(
            "aucune pièce d'outillage ne s'est écrite dans la conversation : le projet né "
            "n'a reçu ni instructions ni commandes",
            cost_usd=None,
        )
    ctx.note("outillage écrit sur accord", ", ".join(written))

    if versioned:
        if created.get("versionne"):
            ctx.note("projet versionné", "dès sa naissance, comme le fil l'a proposé")
        else:
            record = ctx.client.version_project(project_id)
            if not record.get("vcs"):
                return impeded(
                    "le projet né dans le fil n'a pas pu être versionné par le geste de "
                    f"l'écran Projets ({created.get('versionnement_refuse') or 'sans cause dite'})",
                    cost_usd=None,
                )
            ctx.note("projet versionné", "par `POST /api/projets/{id}/versionner`")
    return project_id, tuple(written)


def validate_team(
    ctx: Context, conversation: str, project_id: str
) -> tuple[Mapping[str, Any], Mapping[str, Any], dict[str, Any]] | Outcome:
    """Validates in the chat the team the analysis proposes — `(proposed, validated, follow-up)`.

    The action that answers a recruitment request (#1146): the team is taken **as is**
    (`validated_team`), as a person accepts what they are shown.
    """
    proposal = ctx.client.team_proposal(project_id)
    validated = validated_team(proposal)
    if not validated["roles"]:
        return red("l'analyse du projet n'a proposé aucun rôle", cost_usd=None)
    follow_up = ctx.client.recruit(conversation=conversation, validated=validated)
    names = ", ".join(str(role["nom"]) for role in validated["roles"])
    ctx.note("équipe validée dans le fil", f"{names} — {excerpt(follow_up)}")
    return proposal, validated, follow_up


def final_message(
    ctx: Context, conversation: str, run_id: str, wait_s: float
) -> Mapping[str, Any] | None:
    """The message the run's **end** wrote in the chat — `None` if it does not come.

    The recap is recognised by its place and its attachment, never by its words: a message
    from the orchestrator, carrying this `run_id`, and which is not the first — the first
    being the response that opened the run (#268). Judging on the content would amount to
    looking for a lexicon (#746) in what the model wrote, which is precisely what this bench
    exists not to do.

    ⚠ **It must be waited for**, and that is a property of the product, not a convenience
    of the bench: the recap is written when the end **passes**, and writing it is a model
    call that leaves *after* the run is settled. Measured on 2026-09-23 on trial
    `20260923-185330` — the run was finished, the chat read right after still carried only
    the launch, and the recap arrived a few seconds later. Reading only once returns a red
    on a product that works, which is the worst of verdicts.

    The wait is **bounded and stated**: past `wait_s`, `None` is returned and the oracle
    decides. It goes through the context's clock and sleep, like following a run — the
    tests therefore play this path without waiting.
    """
    deadline = ctx.clock() + wait_s
    while True:
        carriers = [
            message
            for message in ctx.client.chat(conversation)
            if str(message.get("run_id") or "") == run_id
            and str(message.get("auteur") or "") != "utilisateur"
        ]
        if len(carriers) > 1:
            return carriers[-1]
        if ctx.clock() >= deadline:
            return None
        ctx.sleep(RECAP_INTERVAL_S)


def post_run_review(
    ctx: Context, conversation: str, run_id: str, *, respond: Responder | None = None
) -> str:
    """Decides the tooling the run's end reviewed — `""`, or why it did not settle.

    #1343: what a new project could not run is run **as soon as the project allows it**,
    and it is the run's end that proposes it — the reviewed item travels on the recap
    message (`maestro.controltower.recit`). The bench decides it like any item, as a person
    with no opinion (`tool_in_chat`), **before** replaying: what it replays afterwards is
    what the manifest says once the tooling is reviewed.

    The wait is that of the recap **plus** that of a whole verification: the review replays
    the project's commands while the model writes, and the message only leaves with both. An
    end that does not come is not a red here: the replay decides on the manifest as it is.
    """
    ending = final_message(ctx, conversation, run_id, REVIEW_WAIT_S)
    if ending is None:
        ctx.note("fin du run", f"aucun message de fin dans le fil en {REVIEW_WAIT_S:g} s")
        return ""
    if not isinstance(ending.get("piece"), Mapping):
        return ""
    reviewed, unfinished = tool_in_chat(ctx, conversation, ending, respond=respond)
    if reviewed:
        ctx.note("outillage revu après le run", ", ".join(reviewed))
    return unfinished


def tool_in_chat(
    ctx: Context,
    conversation: str,
    message: Mapping[str, Any],
    *,
    respond: Responder | None = None,
) -> tuple[list[str], str]:
    """Conducts the tooling the chat opens, action after action — returns the written items (#1161).

    The bench answers what **the last message** asks, and nothing else — the channel's rule
    (`question_en_attente`, `piece_en_attente`): a question receives its answer (`respond`,
    no opinion by default: `answer_to`), an item is written as the card shows it, by its
    fingerprint, or skipped if this version cannot be written. The last message that no
    longer asks anything closes the tooling.

    Returns the **written** paths — read on the fact the response carries (`piece_ecrite`),
    never on the proposed item —, and a reason when the tooling did not settle in
    `TOOLING_ACTIONS` actions.
    """
    respond = respond or answer_to
    written: list[str] = []
    for _action in range(TOOLING_ACTIONS):
        question = message.get("question")
        item = message.get("piece")
        if isinstance(question, Mapping) and question.get("cle"):
            value, free_form = respond(question)
            ctx.note(
                "question d'outillage",
                f"« {question.get('intitule')} » → {value}"
                f"{' (avec ses mots)' if free_form else ''}",
            )
            message = ctx.client.answer_question(
                conversation=conversation, value=value, free_form=free_form
            )
            continue
        if isinstance(item, Mapping) and item.get("chemin"):
            decision = DECISION_ECRIRE if item.get("ecrivable", True) else DECISION_PASSER
            message = ctx.client.decide_item(
                conversation=conversation,
                decision=decision,
                item=str(item.get("empreinte") or ""),
            )
            done = message.get("piece_ecrite")
            state = str(done.get("etat") or "—") if isinstance(done, Mapping) else "—"
            ctx.note(
                "pièce d'outillage",
                f"{item.get('chemin')} ({item.get('nature') or '—'}, pièce "
                f"{item.get('rang')}/{item.get('total')}) — {decision} → {state} ; "
                f"commandes : {verdicts_in_words(item.get('verifications'))}"
                f"{proposed_in_words(item)}",
            )
            if isinstance(done, Mapping) and done.get("ecrite"):
                path = str(done.get("chemin") or item.get("chemin"))
                if path not in written:
                    written.append(path)
            continue
        ctx.note("outillage soldé", excerpt(message))
        return written, ""
    return written, (
        f"l'outillage ne s'est pas soldé en {TOOLING_ACTIONS} gestes : la conversation "
        "proposait encore une question ou une pièce"
    )


def answer_to(question: Mapping[str, Any]) -> tuple[str, bool]:
    """The bench's answer to a tooling question — `(value, free_form)`.

    The question's recommendation when it carries one that is one of its options;
    otherwise, in its own words, that it has no opinion (`TOOLING_ANSWER`). The proposal of
    the whole tooling (#1533), a person with no opinion **keeps** it, in one action: it is
    Maestro's recommendation, made as a block.
    """
    if question.get("proposition"):
        return PROPOSITION_RETENUE, False
    options = {
        str(option.get("valeur") or "")
        for option in question.get("options") or []
        if isinstance(option, Mapping)
    }
    recommended = str(question.get("recommande") or "")
    if recommended and recommended in options:
        return recommended, False
    return TOOLING_ANSWER, True


def proposed_in_words(item: Mapping[str, Any]) -> str:
    """The commands Maestro proposes in this item (#1381), and where it read them.

    The run log's evidence that says a command comes neither from the born project nor
    from the person: the post-run review read it in the built project and ran it.
    """
    proposed = item.get("proposees")
    if not isinstance(proposed, list) or not proposed:
        return ""
    read_in = item.get("lues_dans")
    where = ", ".join(str(c) for c in read_in) if isinstance(read_in, list) and read_in else "—"
    commands = ", ".join(f"`{c}`" for c in proposed)
    return f" ; proposée(s) par Maestro : {commands}, lue(s) dans {where}"


def verdicts_in_words(checks: Any) -> str:
    """The verdicts an item carries, in one line — « aucune » without a command."""
    if not isinstance(checks, list) or not checks:
        return "aucune"
    return " ; ".join(
        f"`{v.get('commande')}` {v.get('etat')}" for v in checks[:6] if isinstance(v, Mapping)
    )


def runs_in_flight(ctx: Context) -> tuple[str, ...]:
    """The stack's runs that the shutdown would settle — unsettled, and whose host is not dead.

    An **orphan** run (#348) has no host left: the shutdown does not touch it.
    """
    return tuple(
        str(summary.get("run_id") or "")
        for summary in ctx.client.runs()
        if str(summary.get("statut") or "") not in STATUTS_EXECUTION_TERMINAUX
        and str(summary.get("vitalite") or "") != VITALITE_ORPHELIN
    )


def resume(ctx: Context, run_id: str) -> tuple[str, str]:
    """The "Resume" action on the interrupted run — returns the continuing run, and the action.

    It is **one** action, the screen's (#1391): `…/reprendre` continues on its plan a run
    that the shutdown settled, pause included — the button of the *Runs qui n'avancent
    plus* panel and the one in the run view both call it. A refusal comes back as is — it
    is the run that does not resume, and the oracle says so.
    """
    resumed = ctx.client.resume(run_id)
    return str(resumed.get("run_id") or run_id), "reprise (`…/reprendre`)"


#: The entries of a project's ledger that the report details: what Maestro spends outside
#: the agents — conducting the runs (#1028) and the chat (#1534). They are the field names
#: of the Coûts & analytics view, and the report takes them as they are.
LEDGER_ENTRIES: tuple[str, ...] = ("orchestration", "fil")


def ledger_cost(
    client: APIClient, project_id: str, detail: Mapping[str, Any]
) -> tuple[float | None, str, dict[str, float]]:
    """What the project cost, and its entries — read in the project's ledger, the run's otherwise.

    The total of the Coûts & analytics view counts (#1534) what the chat spends for the
    project and what the attempts cut in flight cost. It is the product's account, what it
    sees and nothing more: what the ledger does not see is not invented (the comparative
    bench, #1512, then the exercise, #1569).
    """
    if project_id:
        try:
            view = client.costs(project_id)
        except APIError:
            view = {}
        total = view.get("total")
        if isinstance(total, Mapping) and total.get("cout_usd") is not None:
            return (
                float(total["cout_usd"]),
                "grand livre du projet (Coûts & analytics)",
                _entries(view),
            )
    if detail.get("cout_usd") is not None:
        return float(detail["cout_usd"]), "grand livre du run", {}
    return None, "non rapporté", {}


def _entries(view: Mapping[str, Any]) -> dict[str, float]:
    """The cost of each entry the view reports — an entry without a measured cost is left out."""
    entries: dict[str, float] = {}
    for name in LEDGER_ENTRIES:
        entry = view.get(name)
        usage = entry.get("usage") if isinstance(entry, Mapping) else None
        if isinstance(usage, Mapping) and usage.get("cout_usd") is not None:
            entries[name] = float(usage["cout_usd"])
    return entries


#: What the deliverable's commands receive: they run as in continuous integration, without
#: a terminal — Vitest does not go into watch mode there, and nothing stops on a question.
NO_TERMINAL = "CI=1"


#: What `npm start` is given to start and serve each page. The window is waited for in
#: full: the server, which never hands back control, is stopped with its descendants at its
#: end (`maestro.sandbox.verification.jouer`). It is not the start window of the product's
#: verification (`Delais.demarrage_s`), which observes that a service **is running**: here
#: we wait for it to **answer**.
SERVE_TIMEOUT_S = 60.0
SERVE_INTERVAL_S = 1.0
PAGE_PROBE_TIMEOUT_S = 5.0


#: The port from which the bench looks for where to serve the deliverable — far from those
#: of the workstation's stacks (8000 and 3000, then those the worktrees derive from their
#: ticket).
SERVE_PORT = 4600


#: The status of a served page.
PAGE_SERVED = 200


def probe_page(url: str) -> int | None:
    """The HTTP status `url` returns — `None` if nobody answers.

    A `404` or a `500` **answer**, and it is their status that is returned: the oracle
    tells an absent page from a mute server.
    """
    try:
        with urlopen(url, timeout=PAGE_PROBE_TIMEOUT_S) as response:  # noqa: S310 - local loop
            return int(response.status)
    except HTTPError as error:
        return int(error.code)
    except (URLError, OSError, ValueError):
        return None


class Workstation(Protocol):
    """What serving a deliverable asks of the workstation: run, probe, wait (#1512).

    `Context` satisfies it; the comparative bench has one of its own, which talks to no
    API (`maestro.scenarios.rubric`).
    """

    @property
    def clock(self) -> Callable[[], float]: ...

    @property
    def sleep(self) -> Callable[[float], None]: ...

    def run(self, command: str, folder: Path, timeout_s: float) -> execution.Execution: ...

    def probe_page(self, url: str) -> int | None: ...


def _should_retry(status: int | None, expected: int) -> bool:
    """Must the page be requested again? As long as it lacks its status — except an absent one.

    A **served** page is requested again until it returns `200`: a starting server may
    answer something else while it gets ready. A page that must **not** exist is judged on
    its **first answer**, and is requested again only while nobody answers (#1512).
    Measured on the C3 replay on 2026-10-15: an unknown record returns `200` on the first
    visit — the false 404 of the review —, then `404` once cached; requesting again until
    the `404` erases the defect the person sees.
    """
    if status == expected:
        return False
    return expected == PAGE_SERVED or status is None


#: How many ports the bench tries, from the first one, to serve a deliverable.
SERVE_PORT_ATTEMPTS = 50


def serve_port(start: int = SERVE_PORT) -> int | None:
    """The port where to serve a deliverable, from `start` — `None` if there is none.

    ⚠ **Free in IPv4 as in IPv6** (#1512). Binding to `127.0.0.1` is not enough: under
    Windows, the bind succeeds while a Node server listens in dual stack on `::` — which
    `next start` does. Measured on the C3 replay on 2026-10-15: port 4600, judged free, was
    held; the deliverable fell on `EADDRINUSE :::4600`, and the probe queried someone
    else's server, whose statuses it returned as those of the deliverable. The chosen port
    therefore binds in both families. By binding only, without a test connection: under
    Windows, a refused connection waits its whole timeout, and a sweep would open one per
    port (`Systeme.port_libre_depuis`). On a workstation without IPv6, only the IPv4 family
    counts.
    """
    system = Systeme()
    for port in range(start, min(start + SERVE_PORT_ATTEMPTS, 65536)):
        if system.attachable(HOTE_DEFAUT, port) and _free_on_ipv6(port):
            return port
    return None


def _free_on_ipv6(port: int) -> bool:
    """Can one listen on `[::]:port` **in dual stack**, like Node? True without IPv6.

    In dual stack (`IPV6_V6ONLY` at 0) and not IPv6 only: that is how Node binds, and under
    Windows an IPv6-only bind does not collide with a server that holds the port in dual
    stack — measured: the held port passed.
    """
    if not socket.has_ipv6:
        return True
    try:
        with _dual_stack_socket() as sock:
            sock.bind(("::", 0))
    except OSError:
        return True  # IPv6 unavailable: nobody listens there
    try:
        with _dual_stack_socket() as sock:
            sock.bind(("::", port))
    except OSError:
        return False
    return True


def _dual_stack_socket() -> socket.socket:
    """An IPv6 socket that also accepts IPv4 — the option ignored where it does not exist."""
    sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    except (AttributeError, OSError):
        pass
    return sock


def serve(
    workstation: Workstation, copy: Path, *, command: str, expected: Mapping[str, int]
) -> tuple[dict[str, int | None], str]:
    """Serves `copy` by `command` and probes its pages — their statuses, and its output's tail.

    `expected` gives, page by page, the status it must return: `200` for a served page,
    `404` for a page that must not exist (the comparative bench, #1512). The port is given
    to `command` through the `PORT` variable, **exported** before it: an assignment as a
    prefix (`PORT=4600 command`) only enters the command's environment, and `"$PORT"` would
    expand empty in its own arguments (`runserver "$PORT"`, `--port "$PORT"`, #1746).

    The server runs in a separate thread, bounded by `SERVE_TIMEOUT_S` and stopped with its
    descendants at its end; the pages are probed meanwhile, until they have all returned
    their expected status, the server has stopped, or the window has passed. A probe always
    takes place, even on a server already down: that is what says "no answer" rather than
    nothing.
    """
    port = serve_port()
    seen: dict[str, int | None] = dict.fromkeys(expected)
    if port is None:
        return seen, f"aucun port libre à partir de {SERVE_PORT} pour le servir"
    results: list[execution.Execution] = []
    served_command = f"export PORT={port}; {command}"
    server = threading.Thread(
        target=lambda: results.append(workstation.run(served_command, copy, SERVE_TIMEOUT_S)),
        daemon=True,
    )
    server.start()
    deadline = workstation.clock() + SERVE_TIMEOUT_S
    while True:
        for page, page_expected in expected.items():
            if not _should_retry(seen[page], page_expected):
                continue
            seen[page] = workstation.probe_page(f"http://{HOTE_DEFAUT}:{port}{page}")
        answered = all(not _should_retry(seen[page], status) for page, status in expected.items())
        if answered or not server.is_alive() or workstation.clock() >= deadline:
            break
        workstation.sleep(SERVE_INTERVAL_S)
    server.join(timeout=SERVE_TIMEOUT_S + PAGE_PROBE_TIMEOUT_S)
    output = " ".join(results[0].sortie.split())[-300:] if results else ""
    return seen, output
