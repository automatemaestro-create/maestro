"""The exercise a session builds for what it has just implemented (#1569).

    .venv/Scripts/python.exe -m maestro.scenarios.exercise <verbe> [options]

    ouvrir --oracle <fichier> [--personne <fichier>] [--titre <titre>]
    semer <dossier> [--nom <nom>] [--versionner] [--equipe]
    naitre <fichier-de-la-demande> [--nom <nom>] [--versionner]
    dire <fichier-du-message>
    repondre
    arbitrer approuver|refuser|attendre
    suivre [--jusqu-a issue|demande|question|statut=<statut>] [--delai <s>] [--run <id>]
    relever
    sauver
    conclure vert|rouge|empeche <fichier-du-motif>

Each verb takes `--exercice <id>`; without it, it is the last one opened.

There is **no fixed scenario** (#1568): when a change needs to be seen on the real stack,
the session that wrote it **builds** the exercise that exercises it — the message to give
Maestro, what the person will answer, what must be observed — then plays it action by
action, one command per action. No list of paths lives here: this module provides
**verbs**, and the session decides their order.

Everything goes through **the real front door** — the Control Tower API, through the
orchestrator's chat — and through the actions shared with the comparison
(`maestro.scenarios.actions`), taken as they are.

## The oracle is written before playing

`ouvrir` refuses an exercise without an oracle, and keeps its fingerprint: what must be
observed, written **before** the first action. Each following verb checks it against the
file, and refuses (`5`) a retouched oracle — an oracle written after the fact is cut to fit
what the product did, and proves nothing any more. Whoever wants another oracle opens
another exercise.

## The person

`--personne` is their **sheet**: what they answer when asked something, written in
advance, in their own words. They always answer with the **whole** sheet, never with the
line that would seem to fit — choosing a line by its words would be judging a sentence by
a lexicon (#746), and it is up to the product to read its answer there. Without a sheet,
the person has no opinion: they keep what Maestro recommends, let the chat choose, and do
not answer the agents. They accept what they are shown — the proposed project, the
proposed team, the proposed run — and settle approvals according to their **approval
policy** (`arbitrer`, `approuver` by default; `attendre` leaves them waiting).

## The readout

`.maestro/exercices/<id>/`: `oracle.md` and `personne.md` (written before), `prompt.md`
(what was said to Maestro), `deroule.md` (each action and what the stack returned),
`faits.json` and `faits.md` (`relever`: cards, statuses, journal, approvals, questions,
chat, ledger cost, the project's files and commits, duration, `run_id`) and `verdict.md`
(`conclure`). The exercise's identifier is that of its workshop — its projects live under
the trials' workshop (`maestro.scenarios.projects`), which keeps the latest ones
(`retain_on_workstation`, on opening), and its saved state goes there too:
`start.sh --etat-banc` reopens it (`sauver`, on an API served by the copy's bench dataset).

## Time

`suivre` is bounded (`--delai`, 480 s by default) **under the ceiling of a Bash call**
(10 min): a longer run is followed over several calls, and `6` says it is still in
flight. Never a wait that holds the session beyond what a call leaves it.

Codes: `0` done · `1` an action did not complete (the API refused, or the chat did not do
what was asked of it — the cause is stated) · `2` usage · `3` API silent · `4` no
exercise, or what is missing to play this action (project, run) · `5` refused (retouched
oracle, API outside the bench, state not saved) · `6` the `suivre` timeout has passed, the
run is still in flight.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn, TextIO

from maestro.controltower.donnees import Donnees, donnees_du_banc
from maestro.controltower.state import (
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    QUESTION_EN_ATTENTE,
    STATUTS_EXECUTION_TERMINAUX,
)
from maestro.scenarios.actions import (
    NO_PRECISION_ANSWER,
    Context,
    Responder,
    accept_project,
    amount,
    answer_to,
    ask,
    assign_team,
    create_in_workshop,
    declare_project,
    excerpt,
    grant,
    ledger_cost,
    run_of,
    tool_in_chat,
    validate_team,
)
from maestro.scenarios.api import (
    APIClient,
    APIError,
    HTTPTransport,
    answer_agents,
    local_base,
    wait_for_run,
)
from maestro.scenarios.judge import Judge, ModelJudge
from maestro.scenarios.projects import WORKSHOP_VARIABLE, Workshop, retain_on_workstation
from maestro.scenarios.report import Journal, Outcome, Report, ScenarioResult, timestamp

#: Where the exercises live — under `.maestro/`, as a relative path (#234).
EXERCISES_ROOT = Path(".maestro") / "exercices"

STATE_FILE = "exercice.json"
ORACLE_FILE = "oracle.md"
PERSON_SHEET_FILE = "personne.md"
PROMPT_FILE = "prompt.md"
TRANSCRIPT_FILE = "deroule.md"
FACTS_FILE = "faits.json"
READABLE_FACTS_FILE = "faits.md"
VERDICT_FILE = "verdict.md"

FORMAT_VERSION = 1

#: What `suivre` waits at most in one call: 8 min, under the 10 min ceiling of a Bash
#: call, with the margin of what the verb does before and after the follow-up.
FOLLOW_TIMEOUT_S = 480.0

#: What the person does with an approval request: grant it, refuse it, or leave it
#: waiting (the run stays suspended until an action or its approval bound).
APPROVAL_POLICIES = {"approuver": True, "refuser": False, "attendre": None}
DEFAULT_APPROVAL_POLICY = "approuver"

#: The points where `suivre` hands back before the outcome — besides `statut=<statut>`,
#: any run status as the API names it.
STOP_AT_OUTCOME = "issue"
STOP_AT_REQUEST = "demande"
STOP_AT_QUESTION = "question"
STATUS_PREFIX = "statut="

VERDICTS = ("vert", "rouge", "empeche")

#: What the readout of the project's files leaves out: dependencies, caches, the git
#: repository (its commits are read separately). The rest is the deliverable.
FOLDERS_OUTSIDE_READOUT = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".next",
    }
)
#: What a seeded copy does not take along: dependencies that reinstall.
COPY_WITHOUT = ("node_modules", ".venv", "__pycache__")
READOUT_FILES_MAX = 500
READOUT_COMMITS_MAX = 30
READOUT_EVENTS_MAX = 50
#: What `faits.md` shows of a chat message — the JSON keeps it whole.
CHAT_EXCERPT = 1200

STACK_ACTION = "bash scripts/controltower/start.sh --etat-neuf --no-browser"
REOPEN_ACTION = "bash scripts/controltower/start.sh --etat-banc"

CODE_DONE = 0
CODE_ACTION = 1
CODE_USAGE = 2
CODE_API_SILENT = 3
CODE_MISSING = 4
CODE_REFUSED = 5
CODE_IN_FLIGHT = 6


class _Refusal(Exception):
    """A verb that stops before acting, with its code and its reason."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


#: The keys of `exercice.json`, field by field, in the order they are written. The file is
#: a stored state: its keys keep their value whatever the fields are called (docs/55 §4,
#: rule 3), and `Exercise.read` takes back exactly these keys.
_STATE_KEYS: tuple[tuple[str, str], ...] = (
    ("identifier", "identifiant"),
    ("opened_at", "ouvert_le"),
    ("api", "api"),
    ("namespace", "espace"),
    ("workshop", "atelier"),
    ("oracle_sha256", "oracle_sha256"),
    ("title", "titre"),
    ("conversation", "conversation"),
    ("project_id", "projet_id"),
    ("root", "racine"),
    ("runs", "runs"),
    ("approval_policy", "consigne"),
    ("actions", "gestes"),
    ("conclusion", "conclusion"),
)


@dataclass
class Exercise:
    """The state of an exercise, read back and rewritten at each verb (`exercice.json`)."""

    identifier: str
    folder: Path
    opened_at: str
    api: str
    namespace: str
    workshop: str
    oracle_sha256: str
    title: str = ""
    conversation: str = ""
    project_id: str = ""
    root: str = ""
    runs: list[str] = field(default_factory=list)
    approval_policy: str = DEFAULT_APPROVAL_POLICY
    actions: list[dict[str, Any]] = field(default_factory=list)
    conclusion: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def read(cls, folder: Path) -> Exercise | None:
        """The exercise stored in `folder`, or `None` if there is no readable one there."""
        try:
            data = json.loads((folder / STATE_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("version") != FORMAT_VERSION:
            return None
        data.pop("version")
        names = {key: name for name, key in _STATE_KEYS}
        if any(key not in names for key in data):
            return None
        try:
            return cls(folder=folder, **{names[key]: value for key, value in data.items()})
        except TypeError:
            return None

    def write(self) -> None:
        """Rewrites `exercice.json` — beside it, then renamed, never half-written."""
        fields = asdict(self)
        data = {"version": FORMAT_VERSION, **{key: fields[name] for name, key in _STATE_KEYS}}
        partial = self.folder / f"{STATE_FILE}.partiel"
        partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        partial.replace(self.folder / STATE_FILE)

    @property
    def person_sheet(self) -> str:
        """The person's sheet, whole — `""` if they have none."""
        try:
            return (self.folder / PERSON_SHEET_FILE).read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    @property
    def duration_s(self) -> float:
        """The time spent in the exercise's actions, waits included."""
        return sum(float(action.get("duree_s") or 0.0) for action in self.actions)


@dataclass
class _World:
    """What the verbs need from the world — injectable for the tests."""

    client: APIClient
    root: Path
    out: TextIO
    err: TextIO
    judge: Judge | None = None
    workshop: Path | None = None
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    redis_client: Any = None
    bench_data: Donnees | None = None

    def say(self, line: str) -> None:
        print(line, file=self.out)

    def reserve(self) -> Workshop:
        """The exercise's workshop, its own — its name is the exercise's identifier."""
        environment = None if self.workshop is None else {WORKSHOP_VARIABLE: str(self.workshop)}
        return Workshop.reserve(timestamp(), environment=environment)


# ── The verbs ─────────────────────────────────────────────────────────────────


def _open(world: _World, args: argparse.Namespace) -> int:
    """Opens an exercise: the oracle first, the person's sheet, a fresh conversation."""
    oracle = _file_text(args.oracle, "l'oracle")
    person_sheet = _file_text(args.personne, "la feuille de la personne") if args.personne else ""
    _require_api(world)
    workshop = world.reserve()
    if world.workshop is None:
        # After the reservation: the exercise that starts counts among the latest, and
        # has already named itself in its workshop. An injected workshop does no cleanup.
        retain_on_workstation(world.say)
    folder = world.root / workshop.trial
    folder.mkdir(parents=True)
    (folder / ORACLE_FILE).write_text(oracle + "\n", encoding="utf-8")
    if person_sheet:
        (folder / PERSON_SHEET_FILE).write_text(person_sheet + "\n", encoding="utf-8")
    (folder / PROMPT_FILE).write_text(
        f"# Ce qui a été dit à Maestro — exercice {workshop.trial}\n", encoding="utf-8"
    )
    (folder / TRANSCRIPT_FILE).write_text(
        f"# Déroulé — exercice {workshop.trial}\n", encoding="utf-8"
    )
    start = world.clock()
    exercise = Exercise(
        identifier=workshop.trial,
        folder=folder,
        opened_at=datetime.now(UTC).isoformat(timespec="seconds"),
        api=local_base(),
        namespace=world.client.namespace(),
        workshop=str(workshop.root),
        oracle_sha256=_fingerprint(folder / ORACLE_FILE),
        title=args.titre or "",
        conversation=world.client.open_conversation(),
    )
    exercise.actions.append(_action("ouvrir", start, world.clock(), CODE_DONE))
    exercise.write()
    world.say(
        f"Exercice {exercise.identifier} ouvert — oracle écrit avant de jouer "
        f"({exercise.oracle_sha256[:12]}), "
        f"{'feuille de la personne' if person_sheet else 'personne sans feuille (sans avis)'}, "
        f"conversation {exercise.conversation}, API {exercise.api} "
        f"(espace « {exercise.namespace or '?'} »)."
    )
    world.say(f"  Relevé : {folder}")
    world.say(f"  Projets : {workshop.root}")
    world.say(
        "  Suite : `semer <dossier>` ou `naitre <fichier>`, puis `dire`, `suivre`, "
        "`relever`, `conclure`."
    )
    return CODE_DONE


def _seed(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Seeds a copy of an existing project into the workshop and declares it."""
    _without_project(ex)
    source = Path(args.dossier)
    if not source.is_dir():
        raise _Refusal(CODE_USAGE, f"aucun dossier à semer : {source}")
    name = args.nom or source.resolve().name
    root = _free_folder(Path(ex.workshop), name)
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(*COPY_WITHOUT))
    ctx.note("projet semé", f"copie de {source} dans {root}")
    project_id = declare_project(ctx, name, root, origin="existant")
    if args.versionner:
        record = world.client.version_project(project_id)
        if not record.get("vcs"):
            ctx.note("versionnement refusé", str(record.get("versionnement_refuse") or "—"))
            world.say("Le projet semé n'a pas pu être versionné par le geste de l'écran Projets.")
            return CODE_ACTION
        ctx.note("projet versionné", "par `POST /api/projets/{id}/versionner`")
    if args.equipe:
        assign_team(ctx, project_id)
    world.say(f"Projet {project_id} semé et déclaré — {root}")
    return CODE_DONE


def _birth(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Brings a project to life in the chat, placed in the workshop, then accepts and tools it."""
    _without_project(ex)
    request = _file_text(args.demande, "la demande")
    root = _free_folder(Path(ex.workshop), args.nom or "projet")
    root.mkdir(parents=True)
    _record_prompt(ex, "naitre", request)
    outcome = create_in_workshop(
        ctx,
        ex.conversation,
        request,
        root,
        "l'exercice",
        precision=ex.person_sheet or NO_PRECISION_ANSWER,
    )
    if outcome is not None:
        return _not_completed(world, outcome)
    inception = accept_project(
        ctx,
        ex.conversation,
        root,
        versioned=args.versionner,
        respond=_responder(ex),
    )
    if isinstance(inception, Outcome):
        return _not_completed(world, inception)
    project_id, written = inception
    world.say(
        f"Projet {project_id} né dans le fil — {root} ; outillage écrit : {', '.join(written)}"
    )
    return CODE_DONE


def _say(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Says a message to the chat, and does what a person who accepts what they are shown would."""
    _with_project(ex)
    text = _file_text(args.message, "le message")
    _record_prompt(ex, "dire", text)
    reply = ask(ctx, ex.conversation, ex.project_id, text)
    if reply.get("recrutement"):
        recruitment = validate_team(ctx, ex.conversation, ex.project_id)
        if isinstance(recruitment, Outcome):
            return _not_completed(world, recruitment)
        reply = recruitment[2]
    if _tooling_request(reply):
        world.say("Le fil pose une question ou propose une pièce d'outillage : `repondre`.")
        return CODE_DONE
    if not reply.get("proposition"):
        world.say(f"Le fil a répondu sans rien proposer : {excerpt(reply)}")
        return CODE_DONE
    run_id = run_of(grant(ctx, ex.conversation, ex.project_id))
    if not run_id:
        world.say("L'accord n'a ouvert aucun run.")
        return CODE_ACTION
    ex.runs.append(run_id)
    world.say(f"Run {run_id} ouvert sur accord — suite : `suivre`.")
    return CODE_DONE


def _answer(world: _World, ex: Exercise, ctx: Context, _args: argparse.Namespace) -> int:
    """Answers, with the sheet, what awaits an answer: the chat's tooling, then the agents."""
    answered = False
    chat = world.client.chat(ex.conversation) if ex.conversation else []
    if chat and _tooling_request(chat[-1]):
        written, unfinished = tool_in_chat(ctx, ex.conversation, chat[-1], respond=_responder(ex))
        answered = True
        if written:
            world.say(f"Outillage écrit : {', '.join(written)}")
        if unfinished:
            world.say(unfinished)
            return CODE_ACTION
    sheet = ex.person_sheet
    for run_id in ex.runs:
        pending = _pending_questions(world.client, ex.project_id, run_id)
        if pending and not sheet:
            for question in pending:
                ctx.note("question d'un agent, laissée sans réponse", _question_in_words(question))
            world.say(
                f"{len(pending)} question(s) d'agent sur {run_id} : la personne n'a pas de "
                "feuille, elle ne répond pas."
            )
            continue
        if pending:
            answer_agents(world.client, run_id, ex.project_id, lambda _q: sheet, ctx.note)
            answered = True
            world.say(
                f"{len(pending)} question(s) d'agent sur {run_id}, répondue(s) par la feuille."
            )
    if not answered:
        world.say("Rien n'attend de réponse de la personne.")
    return CODE_DONE


def _approve(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Sets the person's approval policy, and settles by it what is already waiting."""
    ex.approval_policy = args.consigne
    ctx.note("consigne d'arbitrage", ex.approval_policy)
    approve = APPROVAL_POLICIES[ex.approval_policy]
    settled = 0
    if approve is not None and ex.project_id:
        for run_id in ex.runs:
            before = len(ctx.approvals)
            # A single reading (zero timeout): the follow-up machinery settles what is
            # waiting, request by request and act by act, then hands back.
            wait_for_run(
                world.client,
                run_id,
                project_id=ex.project_id,
                timeout_s=0.0,
                note=ctx.note,
                clock=world.clock,
                sleep=world.sleep,
                approvals=ctx.approvals,
                approve=approve,
            )
            settled += len(ctx.approvals) - before
    world.say(
        f"Consigne « {ex.approval_policy} » posée ; {settled} demande(s) en attente tranchée(s)."
    )
    return CODE_DONE


def _follow(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Follows a run to its outcome or to the named point — bounded under a call's ceiling."""
    run_id = args.run or (ex.runs[-1] if ex.runs else "")
    if not run_id:
        raise _Refusal(CODE_MISSING, "aucun run à suivre : `dire` en ouvre un sur accord")
    stop_point = args.jusqu_a
    target = stop_point[len(STATUS_PREFIX) :] if stop_point.startswith(STATUS_PREFIX) else ""
    if stop_point == STOP_AT_REQUEST:
        target = EXECUTION_EN_ATTENTE_ARBITRAGE
    reached: list[str] = []

    def stop(detail: Mapping[str, Any]) -> bool:
        status = str(detail.get("statut") or "")
        if target and status == target:
            reached.append(f"statut « {status} »")
        elif stop_point == STOP_AT_QUESTION and _pending_questions(
            world.client, ex.project_id, run_id
        ):
            reached.append("une question d'agent attend la personne")
        return bool(reached)

    sheet = ex.person_sheet
    answer = (lambda _q: sheet) if sheet and stop_point != STOP_AT_QUESTION else None
    ctx.note(
        "suivi",
        f"{run_id} jusqu'à « {stop_point} », {args.delai:g} s au plus, consigne « "
        f"{ex.approval_policy} »",
    )
    detail = wait_for_run(
        world.client,
        run_id,
        project_id=ex.project_id,
        timeout_s=args.delai,
        note=ctx.note,
        clock=world.clock,
        sleep=world.sleep,
        approvals=ctx.approvals,
        approve=APPROVAL_POLICIES[ex.approval_policy],
        stop=None if stop_point == STOP_AT_OUTCOME else stop,
        answer=answer,
    )
    status = str(detail.get("statut") or "")
    if status in STATUTS_EXECUTION_TERMINAUX:
        ctx.note(
            "run soldé",
            f"statut « {status} », cause « {detail.get('cause') or '—'} », "
            f"{detail.get('nb_taches')} tâche(s), {amount(detail)}",
        )
        world.say(f"Run {run_id} soldé : « {status} » ({amount(detail)}).")
        return CODE_DONE
    if reached:
        ctx.note("moment atteint", reached[0])
        world.say(f"Run {run_id} : {reached[0]} — la main est rendue.")
        return CODE_DONE
    ctx.note("délai passé", f"run encore en vol (statut « {status} »)")
    world.say(
        f"Run {run_id} encore en vol après {args.delai:g} s (statut « {status} ») — "
        "rejouer `suivre`."
    )
    return CODE_IN_FLIGHT


def _readout(world: _World, ex: Exercise, ctx: Context, _args: argparse.Namespace) -> int:
    """Reads the exercise's facts from the stack and the project — `faits.json`, `faits.md`."""
    facts = _facts(world.client, ex)
    (ex.folder / FACTS_FILE).write_text(
        json.dumps(facts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ex.folder / READABLE_FACTS_FILE).write_text(_facts_in_words(facts), encoding="utf-8")
    cost = facts["cout"]
    ctx.note("faits relevés", f"{len(facts['runs'])} run(s), coût {_dollars(cost['usd'])}")
    world.say(
        f"Faits relevés : {ex.folder / READABLE_FACTS_FILE} — {len(facts['runs'])} run(s), "
        f"coût {_dollars(cost['usd'])} ({cost['source']}), {len(facts['fichiers'])} fichier(s)."
    )
    return CODE_DONE


def _save(world: _World, ex: Exercise, ctx: Context, _args: argparse.Namespace) -> int:
    """Saves the stack state that `start.sh --etat-banc` reopens — that of the copy's bench."""
    # Lazy, as in the bench: `python -m maestro.scenarios.bench_state` loads this package.
    from maestro.scenarios import bench_state

    bench = world.bench_data or donnees_du_banc()
    namespace = world.client.namespace()
    if namespace != bench.espace.nom:
        raise _Refusal(
            CODE_REFUSED,
            f"l'API sert l'espace « {namespace or '?'} », pas le banc de cette copie "
            f"(« {bench.espace.nom} ») : l'état sauvé ne serait pas celui de l'exercice. "
            f"Jouer l'exercice sur le banc : {STACK_ACTION}",
        )
    conclusion = ex.conclusion
    result = ScenarioResult(
        identifier="exercice",
        title=ex.title or f"exercice {ex.identifier}",
        verdict=str(conclusion.get("verdict") or "non conclu"),
        reason=str(conclusion.get("motif") or ""),
        duration_s=ex.duration_s,
        run_id=ex.runs[-1] if ex.runs else "",
        project_id=ex.project_id,
        root=ex.root,
        cost_usd=_readout_cost(ex),
    )
    try:
        snapshot = bench_state.save(
            Report(timestamp=ex.identifier, results=(result,)),
            Path(ex.workshop),
            bench,
            world.redis_client or bench_state.redis_client(),
        )
    except Exception as exc:  # Redis or disk: the exercise itself is intact
        raise _Refusal(CODE_REFUSED, f"état NON sauvé : {exc}") from exc
    ctx.note("état sauvé", str(snapshot.folder))
    world.say(
        f"État sauvé : {snapshot.folder} ({snapshot.events} événement(s), "
        f"{snapshot.projects} projet(s)) — rouvrable sans rien rejouer : {REOPEN_ACTION}"
    )
    return CODE_DONE


def _conclude(world: _World, ex: Exercise, ctx: Context, args: argparse.Namespace) -> int:
    """Reads the facts, then returns the verdict against the oracle written before playing."""
    reason = _file_text(args.motif, "le motif du verdict")
    _readout(world, ex, ctx, args)
    facts = json.loads((ex.folder / FACTS_FILE).read_text(encoding="utf-8"))
    ex.conclusion = {
        "verdict": args.verdict,
        "motif": reason,
        "le": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    oracle = (ex.folder / ORACLE_FILE).read_text(encoding="utf-8").strip()
    runs = ", ".join(ex.runs) or "aucun"
    lines = [
        f"# Exercice {ex.identifier} — {args.verdict}",
        "",
        f"## Oracle (écrit avant de jouer, {ex.oracle_sha256[:12]})",
        "",
        oracle,
        "",
        "## Verdict",
        "",
        reason,
        "",
        "## Pièces",
        "",
        f"- run(s) : {runs}",
        f"- projet : {ex.project_id or '—'} — {ex.root or '—'}",
        f"- coût : {_dollars(facts['cout']['usd'])} ({facts['cout']['source']})",
        f"- durée des gestes : {ex.duration_s:.0f} s",
        f"- relevé : {READABLE_FACTS_FILE}, {TRANSCRIPT_FILE}, {PROMPT_FILE}",
        "",
    ]
    (ex.folder / VERDICT_FILE).write_text("\n".join(lines), encoding="utf-8")
    ctx.note("verdict", f"{args.verdict} — {reason.splitlines()[0] if reason else ''}")
    world.say(
        f"Exercice {ex.identifier} : {args.verdict} — run(s) {runs}, coût "
        f"{_dollars(facts['cout']['usd'])}, gestes {ex.duration_s:.0f} s, relevé {ex.folder}"
    )
    return CODE_DONE


#: The verbs that play on an open exercise, in the order the help names them.
VERBS: dict[str, Callable[[_World, Exercise, Context, argparse.Namespace], int]] = {
    "semer": _seed,
    "naitre": _birth,
    "dire": _say,
    "repondre": _answer,
    "arbitrer": _approve,
    "suivre": _follow,
    "relever": _readout,
    "sauver": _save,
    "conclure": _conclude,
}


# ── The facts ─────────────────────────────────────────────────────────────────


def _facts(client: APIClient, ex: Exercise) -> dict[str, Any]:
    """What the stack and the project say about the exercise, read and never rebuilt."""
    project: dict[str, Any] = {}
    runs: list[dict[str, Any]] = []
    approvals: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    last: Mapping[str, Any] = {}
    if ex.project_id:
        project = next((p for p in client.projects() if str(p.get("id")) == ex.project_id), {})
        for run_id in ex.runs:
            detail = dict(client.run(run_id, project_id=ex.project_id))
            events = list(detail.get("evenements") or [])
            detail["evenements"] = events[-READOUT_EVENTS_MAX:]
            detail["evenements_total"] = len(events)
            detail["cartes"] = client.tasks(run_id, project_id=ex.project_id)
            runs.append(detail)
            last = detail
        approvals = [
            v
            for v in client.approvals(project_id=ex.project_id)
            if str(v.get("run_id") or "") in ex.runs
        ]
        questions = [
            q
            for q in client.questions(project_id=ex.project_id)
            if str(q.get("run_id") or "") in ex.runs
        ]
    total, source, cost_entries = ledger_cost(client, ex.project_id, last)
    root = Path(ex.root) if ex.root else None
    return {
        "exercice": ex.identifier,
        "releve_le": datetime.now(UTC).isoformat(timespec="seconds"),
        "projet": project or {"id": ex.project_id, "racine": ex.root},
        "run_ids": list(ex.runs),
        "runs": runs,
        "validations": approvals,
        "questions": questions,
        "fil": client.chat(ex.conversation) if ex.conversation else [],
        "cout": {"usd": total, "source": source, "postes": cost_entries},
        "fichiers": list(_files(root)) if root is not None else [],
        "commits": _commits(root) if root is not None else [],
        "duree": {"ouvert_le": ex.opened_at, "gestes_s": round(ex.duration_s, 1)},
        "consigne": ex.approval_policy,
    }


def _files(root: Path) -> Iterator[dict[str, Any]]:
    """The deliverable's files, as relative paths — dependencies and caches left out."""
    if not root.is_dir():
        return
    seen = 0
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in FOLDERS_OUTSIDE_READOUT for part in relative.parts) or not path.is_file():
            continue
        if seen >= READOUT_FILES_MAX:
            yield {"chemin": "…", "octets": 0, "tronque": True}
            return
        seen += 1
        yield {"chemin": relative.as_posix(), "octets": path.stat().st_size}


def _commits(root: Path) -> list[str]:
    """The project's latest commits, if it is under Git — `hash subject`, most recent first."""
    if not (root / ".git").exists():
        return []
    git = shutil.which("git")
    if git is None:
        return []
    try:
        completed = subprocess.run(  # noqa: S603 - the workstation's git, on the exercise's project
            [git, "-C", str(root), "log", f"-n{READOUT_COMMITS_MAX}", "--format=%h %s"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [line for line in (completed.stdout or "").splitlines() if line.strip()]


def _facts_in_words(facts: Mapping[str, Any]) -> str:
    """The facts in Markdown, to read with the naked eye — `faits.json` keeps them whole."""
    project = facts["projet"]
    cost = facts["cout"]
    lines = [
        f"# Faits — exercice {facts['exercice']}",
        "",
        f"Relevés le {facts['releve_le']} · consigne d'arbitrage « {facts['consigne']} »",
        "",
        "## Projet",
        "",
        f"- {project.get('nom') or '—'} ({project.get('id') or '—'}) — "
        f"{project.get('racine') or '—'}",
        "",
        "## Runs",
        "",
    ]
    if not facts["runs"]:
        lines.append("- aucun")
    for run in facts["runs"]:
        lines.append(
            f"- **{run.get('run_id')}** — statut « {run.get('statut')} », cause "
            f"« {run.get('cause') or '—'} », {run.get('nb_taches')} tâche(s), {amount(run)}"
        )
        for card in run.get("cartes") or []:
            lines.append(
                f"  - {card.get('statut') or '—'} · {card.get('titre') or card.get('id')}"
                f" ({card.get('agent') or '—'})"
            )
    lines += ["", "## Arbitrages", ""]
    lines += [
        f"- {v.get('statut')} · {v.get('titre') or v.get('outil') or v.get('tache_id')}"
        for v in facts["validations"]
    ] or ["- aucun"]
    lines += ["", "## Questions des agents", ""]
    lines += [
        f"- {q.get('statut')} · {_question_in_words(q)}"
        + (f" → {' '.join(str(q.get('reponse')).split())[:300]}" if q.get("reponse") else "")
        for q in facts["questions"]
    ] or ["- aucune"]
    lines += ["", "## Fil", ""]
    for message in facts["fil"]:
        cards = [key for key in _CHAT_CARDS if message.get(key)]
        content = " ".join(str(message.get("contenu") or "").split())
        if len(content) > CHAT_EXCERPT:
            content = f"{content[: CHAT_EXCERPT - 1]}…"
        lines.append(
            f"- **{message.get('auteur') or '—'}**"
            f"{' · run ' + str(message['run_id']) if message.get('run_id') else ''}"
            f"{' · ' + ', '.join(cards) if cards else ''} — {content}"
        )
    entries = ", ".join(f"{name} {_dollars(usd)}" for name, usd in cost["postes"].items())
    lines += [
        "",
        "## Coût",
        "",
        f"- {_dollars(cost['usd'])} — {cost['source']}{' (' + entries + ')' if entries else ''}",
        "",
        "## Fichiers du projet",
        "",
    ]
    lines += [f"- {f['chemin']} ({f['octets']} o)" for f in facts["fichiers"]] or ["- aucun"]
    lines += ["", "## Commits", ""]
    lines += [f"- {commit}" for commit in facts["commits"]] or ["- aucun"]
    duration = facts["duree"]
    lines += [
        "",
        "## Durée",
        "",
        f"- ouvert le {duration['ouvert_le']}, {duration['gestes_s']:.0f} s dans les gestes",
        "",
    ]
    return "\n".join(lines)


#: What a chat message can carry, which `faits.md` names beside its text.
_CHAT_CARDS = (
    "projet_propose",
    "projet_cree",
    "question",
    "piece",
    "piece_ecrite",
    "recrutement",
    "proposition",
)


# ── The plumbing ──────────────────────────────────────────────────────────────


def _play(world: _World, verb: str, args: argparse.Namespace) -> int:
    """Plays a verb on the targeted exercise: oracle checked, actions recorded, state rewritten."""
    ex = _exercise(world.root, args.exercice)
    _oracle_untouched(ex)
    _require_api(world)
    journal = Journal(echo=lambda step: world.say(_live(step)))
    ctx = Context(
        client=world.client,
        workshop=Workshop(Path(ex.workshop)),
        judge=world.judge or ModelJudge(),
        journal=journal,
        clock=world.clock,
        sleep=world.sleep,
        project_id=ex.project_id,
        root=Path(ex.root) if ex.root else None,
    )
    start = world.clock()
    try:
        code = VERBS[verb](world, ex, ctx, args)
    except APIError as refusal:
        ctx.note("refusé par l'API", str(refusal))
        world.say(f"La stack a refusé le geste : {refusal}")
        code = CODE_ACTION
    finally:
        ex.project_id = ctx.project_id
        ex.root = str(ctx.root) if ctx.root is not None else ex.root
    ex.actions.append(_action(verb, start, world.clock(), code))
    _record_transcript(ex, verb, journal, code)
    ex.write()
    return code


def _exercise(root: Path, identifier: str | None) -> Exercise:
    """The named exercise, or the last one opened — `_Refusal(4)` if there is none."""
    if identifier:
        ex = Exercise.read(root / identifier)
        if ex is None:
            raise _Refusal(CODE_MISSING, f"aucun exercice lisible sous {root / identifier}")
        return ex
    folders = (
        sorted((d for d in root.iterdir() if (d / STATE_FILE).is_file()), key=lambda d: d.name)
        if root.is_dir()
        else []
    )
    for folder in reversed(folders):
        ex = Exercise.read(folder)
        if ex is not None:
            return ex
    raise _Refusal(CODE_MISSING, f"aucun exercice sous {root} : `ouvrir --oracle <fichier>`")


def _oracle_untouched(ex: Exercise) -> None:
    """Refuses (`5`) to play if the oracle has moved since the opening."""
    path = ex.folder / ORACLE_FILE
    if not path.is_file() or _fingerprint(path) != ex.oracle_sha256:
        raise _Refusal(
            CODE_REFUSED,
            f"l'oracle de l'exercice {ex.identifier} a changé depuis son ouverture : un "
            "oracle s'écrit avant de jouer. Pour un autre oracle, ouvrir un autre exercice.",
        )


def _require_api(world: _World) -> None:
    if not world.client.health():
        raise _Refusal(
            CODE_API_SILENT,
            f"l'API de la Control Tower ne répond pas sur {local_base()} — l'exercice passe "
            f"par la porte d'entrée réelle. Démarrer la stack sur le banc : {STACK_ACTION}",
        )


def _without_project(ex: Exercise) -> None:
    if ex.project_id:
        raise _Refusal(
            CODE_MISSING,
            f"l'exercice a déjà son projet ({ex.project_id}) : un autre projet, un autre exercice",
        )


def _with_project(ex: Exercise) -> None:
    if not ex.project_id:
        raise _Refusal(CODE_MISSING, "l'exercice n'a pas de projet : `semer` ou `naitre` d'abord")


def _responder(ex: Exercise) -> Responder:
    """What the person answers to a tooling question: their whole sheet, or no opinion."""
    sheet = ex.person_sheet
    if not sheet:
        return answer_to
    return lambda _question: (sheet, True)


def _tooling_request(message: Mapping[str, Any]) -> bool:
    """Does the message carry a tooling question or item to settle?"""
    question, item = message.get("question"), message.get("piece")
    return (isinstance(question, Mapping) and bool(question.get("cle"))) or (
        isinstance(item, Mapping) and bool(item.get("chemin"))
    )


def _pending_questions(client: APIClient, project_id: str, run_id: str) -> list[dict[str, Any]]:
    if not project_id:
        return []
    return [
        q
        for q in client.questions(project_id=project_id)
        if str(q.get("run_id") or "") == run_id
        and str(q.get("statut") or "") == QUESTION_EN_ATTENTE
    ]


def _question_in_words(question: Mapping[str, Any]) -> str:
    text = " ".join(str(question.get("question") or "").split())[:300]
    return f"{question.get('agent') or '—'} ({question.get('tache_id') or '—'}) : {text}"


def _not_completed(world: _World, outcome: Outcome) -> int:
    nature = "empêché" if outcome.impeded else "pas abouti"
    world.say(f"Geste {nature} : {outcome.reason}")
    return CODE_ACTION


def _readout_cost(ex: Exercise) -> float | None:
    try:
        facts = json.loads((ex.folder / FACTS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    usd = facts.get("cout", {}).get("usd")
    return None if usd is None else float(usd)


def _free_folder(workshop: Path, name: str) -> Path:
    """A folder of the workshop that does not exist yet — `<name>`, then `<name>-2`…"""
    rank = 1
    while True:
        path = workshop / (name if rank == 1 else f"{name}-{rank}")
        if not path.exists():
            return path
        rank += 1


def _file_text(path: str, what: str) -> str:
    """The text of a file passed as an argument — a long text travels by a file (#233)."""
    try:
        text = Path(path).read_text(encoding="utf-8").strip()
    except OSError as error:
        raise _Refusal(CODE_USAGE, f"{what} illisible ({path}) : {error}") from error
    if not text:
        raise _Refusal(CODE_USAGE, f"{what} est vide ({path})")
    return text


def _fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _action(verb: str, start: float, end: float, code: int) -> dict[str, Any]:
    return {
        "verbe": verb,
        "le": datetime.now(UTC).isoformat(timespec="seconds"),
        "duree_s": round(max(end - start, 0.0), 1),
        "code": code,
    }


def _record_prompt(ex: Exercise, verb: str, text: str) -> None:
    with (ex.folder / PROMPT_FILE).open("a", encoding="utf-8") as file:
        file.write(f"\n## {verb} — {datetime.now():%H:%M:%S}\n\n{text}\n")


def _record_transcript(ex: Exercise, verb: str, journal: Journal, code: int) -> None:
    with (ex.folder / TRANSCRIPT_FILE).open("a", encoding="utf-8") as file:
        file.write(f"\n## {verb} — {datetime.now():%H:%M:%S} — code {code}\n\n")
        for step in journal.steps:
            file.write(f"- **{step.label}**{' — ' + step.detail if step.detail else ''}\n")


def _live(step: Any) -> str:
    return f"  · {step.label}{' — ' + step.detail if step.detail else ''}"


def _dollars(usd: float | None) -> str:
    return "non rapporté" if usd is None else f"{usd:.4f} $"


class _Parser(argparse.ArgumentParser):
    """A parser that hands back instead of exiting the process."""

    def error(self, message: str) -> NoReturn:
        raise _Refusal(CODE_USAGE, message)


def _parser() -> _Parser:
    parser = _Parser(
        prog="python -m maestro.scenarios.exercise",
        description="L'exercice qu'une session construit pour ce qu'elle vient d'implémenter.",
    )
    verbs = parser.add_subparsers(dest="verbe", required=True)

    def verb(name: str, help_text: str) -> argparse.ArgumentParser:
        sub = verbs.add_parser(name, help=help_text)
        if name != "ouvrir":
            sub.add_argument("--exercice", help="l'exercice visé (le dernier ouvert sinon)")
        return sub

    open_verb = verb("ouvrir", "ouvre un exercice, oracle écrit d'abord")
    open_verb.add_argument("--oracle", required=True, help="ce qu'on doit constater (fichier)")
    open_verb.add_argument("--personne", help="la feuille de la personne (fichier)")
    open_verb.add_argument("--titre", help="ce que l'exercice exerce, en une ligne")
    seed_verb = verb("semer", "sème une copie d'un projet existant et la déclare")
    seed_verb.add_argument("dossier")
    seed_verb.add_argument("--nom")
    seed_verb.add_argument("--versionner", action="store_true")
    seed_verb.add_argument(
        "--equipe", action="store_true", help="dote le projet de l'équipe proposée"
    )
    birth_verb = verb("naitre", "fait naître un projet dans le fil, puis l'outille")
    birth_verb.add_argument("demande", help="la phrase de la personne (fichier)")
    birth_verb.add_argument("--nom")
    birth_verb.add_argument("--versionner", action="store_true")
    say_verb = verb("dire", "dit un message au fil et accepte ce qu'il propose")
    say_verb.add_argument("message", help="le message (fichier)")
    verb("repondre", "répond par la feuille à ce qui attend la personne")
    approve_verb = verb("arbitrer", "pose la consigne d'arbitrage et tranche ce qui attend")
    approve_verb.add_argument("consigne", choices=tuple(APPROVAL_POLICIES))
    follow_verb = verb("suivre", "suit un run jusqu'à son issue ou un moment nommé")
    follow_verb.add_argument("--jusqu-a", dest="jusqu_a", default=STOP_AT_OUTCOME, type=_stop_point)
    follow_verb.add_argument("--delai", type=float, default=FOLLOW_TIMEOUT_S)
    follow_verb.add_argument("--run")
    verb("relever", "relève les faits de l'exercice")
    verb("sauver", "sauve l'état de la stack, que start.sh --etat-banc rouvre")
    conclude_verb = verb("conclure", "relève les faits et rend le verdict contre l'oracle")
    conclude_verb.add_argument("verdict", choices=VERDICTS)
    conclude_verb.add_argument("motif", help="pourquoi, pièces à l'appui (fichier)")
    return parser


def _stop_point(raw: str) -> str:
    stop_point = raw.strip()
    if stop_point in (STOP_AT_OUTCOME, STOP_AT_REQUEST, STOP_AT_QUESTION):
        return stop_point
    if stop_point.startswith(STATUS_PREFIX) and stop_point[len(STATUS_PREFIX) :]:
        return stop_point
    raise argparse.ArgumentTypeError(
        f"moment inconnu « {raw} » : issue, demande, question ou statut=<statut>"
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    client: APIClient | None = None,
    judge: Judge | None = None,
    root: Path | None = None,
    workshop: Path | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    redis_client: Any = None,
    bench_data: Donnees | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """Entry point: see the module header for the verbs and the codes.

    Everything that touches the world is injectable **for the tests** — a fake API, a
    disposable workshop and exercises folder, no real wait. An injected workshop does not
    run the workstation retention (`projects.retain_on_workstation`).
    """
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        args = _parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    except _Refusal as refusal:
        print(f"Usage : {refusal}", file=err)
        return refusal.code
    except SystemExit as help_exit:  # `--help`: the help is already written
        return int(help_exit.code or 0)
    world = _World(
        client=client or APIClient(HTTPTransport(local_base())),
        root=root or EXERCISES_ROOT,
        out=out,
        err=err,
        judge=judge,
        workshop=workshop,
        clock=clock,
        sleep=sleep,
        redis_client=redis_client,
        bench_data=bench_data,
    )
    try:
        if args.verbe == "ouvrir":
            return _open(world, args)
        return _play(world, args.verbe, args)
    except _Refusal as refusal:
        print(f"Exercice refusé : {refusal}", file=err)
        return refusal.code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
