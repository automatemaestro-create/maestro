"""The real entry point of trials: the Control Tower API, over HTTP (#1148).

A trial — an exercise (`maestro.scenarios.exercice`) or the comparative bench
(`maestro.scenarios.comparatif`) — **does not import** the application. It talks
to the running API, through the exact calls the screen sends —
`POST /api/chat/orchestrateur/messages`, the approval, the run polling. What a
user does goes through the network, the chat and the real provider; a
`TestClient` would mount a stack that only *looks like* it, and such a stack
misses defects like #1146.

Two layers, and the boundary between them is what makes a trial testable
without a network:

- `Transport` — "send this request, return this status and this body", and
  nothing more. `HTTPTransport` is the real implementation (`httpx2`, already
  in the base dependencies); tests substitute a fake API that answers what it
  is told;
- `APIClient` — the **bench verbs** on top of a transport: declare a project,
  open a conversation, send a message, validate the team, give the approval,
  read a run. Paths and body shapes live here, once, and this is all the
  trials know of the API.

## Two ways to receive a chat reply (#1265)

`send` reads the pair that `POST …/messages` returns: **what** was answered,
never **how** it arrived. That is enough for any oracle about a reply; it is
not enough for live streaming (#1222), which is a property of the arrival
itself. `send_streaming` therefore takes the screen's route
(`POST …/flux`, `apps/web/lib/useChat.ts`) and returns an `Exchange`: every
SSE frame, timestamped **on receipt** by the transport. The product serves
both routes from the same exchange (`ServiceChat.envoyer`/`diffuser`): what
differs between them is the rendering, never the reply.

⚠ **No channel name is copied.** The orchestration chat is addressed through
`NOM_ORCHESTRATION`, the port through the purge's `port_api`, the frame types
through the channel's `FRAGMENT_CHAT_*`: a constant copied across a boundary
ends up designating something else without anything saying so (#830).
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from maestro.controltower.acces import entetes_client
from maestro.controltower.chat import (
    FRAGMENT_CHAT_DELTA,
    FRAGMENT_CHAT_ERREUR,
    FRAGMENT_CHAT_ETAPE,
    FRAGMENT_CHAT_FIN,
    FRAGMENT_CHAT_INTERROMPU,
)
from maestro.controltower.orchestration import NOM_ORCHESTRATION
from maestro.controltower.purge import port_api
from maestro.controltower.state import (
    EXECUTION_EN_ATTENTE_ARBITRAGE,
    EXECUTION_EN_ATTENTE_PLAFOND,
    QUESTION_EN_ATTENTE,
    STATUTS_EXECUTION_TERMINAUX,
    VALIDATION_EN_ATTENTE,
)
from maestro.engine.plafond import GESTE_ARRETER
from maestro.providers.arbitrage import acte_trace

#: The path of the orchestrator chat — the only launch door a screen offers
#: (#666), hence the only one the bench may take.
ORCHESTRATION_CHAT = f"/api/chat/{NOM_ORCHESTRATION}"

#: Timeout of an **ordinary** HTTP request: a reply the API returns without the
#: model — declare, read, create, decide. Short on purpose: a frozen API must
#: stop the scenario quickly, and say so. Polling a run does not depend on this
#: timeout: it relies on repeated short reads (`wait_for_run`).
REQUEST_TIMEOUT_S = 30.0

#: The time a run is given to settle. Forty minutes: a real run decomposes,
#: executes and aggregates with the real model, and that model is the latest
#: Opus for every agent (#1270), slower and more careful than Sonnet; a run
#: that recruits, draws, animates then checks its rendering takes over half an
#: hour. This is not a spending cap — it is the bound past which the bench
#: stops waiting and says so (`--delai` sets it).
#:
#: It is also the bound of a request whose **reply the model drafts**
#: (`APIClient`, #1232): the screen imposes none on those routes, and the bench
#: does not invent a second figure for them — it grants them what it already
#: grants the model for a whole run.
RUN_TIMEOUT_S = 2400.0

#: The interval between two reads of an in-flight run. One second: the run
#: lasts minutes, and polling more often would only load the API being measured.
POLL_INTERVAL_S = 1.0

#: The duration of one screen frame, at 60 Hz — the grain at which a person
#: **sees** a reply being written (#1265). Two increments received within the
#: same frame are displayed together: to the viewer, they are one. This is what
#: separates live streaming from a block flushed in a burst — a transport that
#: buffered everything returns its frames microseconds apart, a model that
#: drafts them spaces them by tens of milliseconds. It is not a threshold picked
#: for the bench: it is the person's screen, at the most common refresh rate —
#: and the most lenient one towards a burst.
SCREEN_FRAME_S = 1 / 60


class APIError(RuntimeError):
    """The API refused, or did not answer what the bench expected.

    Carries the HTTP `status` (0 when nothing answered) and the targeted `path`:
    a red scenario must be able to say *where* it stopped, not only that it
    stopped.
    """

    def __init__(self, message: str, *, status: int = 0, path: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.path = path


@dataclass(frozen=True)
class Response:
    """What a transport returns: the status, the decoded body, the raw text."""

    status: int
    body: Any = None
    text: str = ""

    @property
    def ok(self) -> bool:
        """Did the request succeed (2xx)?"""
        return 200 <= self.status < 300


@dataclass(frozen=True)
class StreamFrame:
    """One frame of a reply's stream, and the instant the bench **received** it (#1265).

    `data` is the `FragmentChat` as the API serialized it (`data: <json>`),
    with nothing re-judged. `instant` is read on receipt, on the transport's
    clock: neither the `POST …/messages` pair nor the re-read chat provide it,
    and it is all that tells a reply written before one's eyes from a reply
    dropped at once.
    """

    instant: float
    data: Mapping[str, Any]

    @property
    def type(self) -> str:
        """The frame type — one of the channel's `FRAGMENT_CHAT_*`."""
        return str(self.data.get("type") or "")


@dataclass(frozen=True)
class Exchange:
    """A reply received **through the stream**, frame by frame — what the screen sees (#1265).

    `sent_at` is the instant the request left, on the same clock as the
    frames: the wait is measured from there. `status` and `text` carry a
    refusal — a 422 leaves before the first frame, as an HTTP status like on
    any route.

    Measurements are **structural** and read no word (#746): `fragment` frames
    that carry text, `etape` frames, and their instants.
    """

    status: int
    sent_at: float = 0.0
    frames: tuple[StreamFrame, ...] = ()
    text: str = ""

    @property
    def ok(self) -> bool:
        """Did the stream open (2xx)?"""
        return 200 <= self.status < 300

    @property
    def closing(self) -> StreamFrame | None:
        """The last frame — the one that says how the exchange ended."""
        return self.frames[-1] if self.frames else None

    @property
    def response(self) -> dict[str, Any]:
        """The agent's message, as the `fin` frame carries it — `{}` without it.

        This is the **persisted** message (`ServiceChat._repondre`): the same as
        the second half of the `POST …/messages` pair.
        """
        closing = self.closing
        if closing is None or closing.type != FRAGMENT_CHAT_FIN:
            return {}
        message = closing.data.get("message")
        return dict(message) if isinstance(message, Mapping) else {}

    @property
    def increments(self) -> tuple[StreamFrame, ...]:
        """The frames that **add text** to the screen — an empty `fragment` adds none."""
        return tuple(
            frame
            for frame in self.frames
            if frame.type == FRAGMENT_CHAT_DELTA and str(frame.data.get("delta") or "")
        )

    @property
    def steps(self) -> tuple[dict[str, str], ...]:
        """The steps published live (#1223) — those that carry a label.

        A step without a label would have nothing to display, and the screen
        skips it (`etapes_depuis` does the same on reload): counting it would
        say "it read" about a read nobody saw.
        """
        seen: list[dict[str, str]] = []
        for frame in self.frames:
            step = frame.data.get("etape")
            if frame.type != FRAGMENT_CHAT_ETAPE or not isinstance(step, Mapping):
                continue
            label = str(step.get("libelle") or "")
            if label:
                seen.append({"libelle": label, "detail": str(step.get("detail") or "")})
        return tuple(seen)

    @property
    def screen_frames(self) -> int:
        """In how many screen frames the reply's text appeared — 0 without an increment.

        Each increment falls in the frame its instant designates, counted from
        the **first** one: anchoring there, not on an absolute clock, keeps a
        burst of a few microseconds from straddling two frames by chance. The
        rank is rounded to the micro-frame before being truncated: in floating
        point, "one frame later" is 0.999… frame, and would fall back into the
        previous one.
        """
        instants = [frame.instant for frame in self.increments]
        if not instants:
            return 0
        first = instants[0]
        return len({math.floor(round((i - first) / SCREEN_FRAME_S, 6)) for i in instants})

    @property
    def wait_s(self) -> float | None:
        """From sending to the first increment — what the waiting indicator covers.

        `None` when no text came: the wait never ended.
        """
        increments = self.increments
        return increments[0].instant - self.sent_at if increments else None

    @property
    def writing_s(self) -> float:
        """From the first increment to the last — the time during which the text is written."""
        increments = self.increments
        return increments[-1].instant - increments[0].instant if increments else 0.0


class Transport(Protocol):
    """What the bench asks of an HTTP transport — and nothing more.

    A protocol rather than a concrete client, for the same reason as the one in
    `maestro.controltower.purge`: it lets the tests play the whole run against
    a fake API, with no network and no server.

    Two actions: a request whose whole reply is awaited (`request`), and a
    request whose reply is **listened to** as it comes (`stream`, #1265). The
    second is not a detail of the first: the transport timestamps each frame,
    and a timestamp taken after the fact would say nothing about live streaming.
    """

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, str] | None = None,
        timeout_s: float | None = None,
    ) -> Response:
        """Play the request — `timeout_s` bounds it, `None` keeps the transport's timeout."""
        ...

    def stream(
        self,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        timeout_s: float | None = None,
    ) -> Exchange:
        """Post `body` to an SSE route and return the exchange, each frame dated on receipt."""
        ...


class HTTPTransport:
    """The real transport: `httpx2` on the loopback, synchronous.

    Synchronous on purpose: the bench is a sequence, not a server — it does one
    thing after the other and waits each time to know what happened.

    It carries the **local API token** (#638) on every request, resolved by
    `maestro.controltower.acces`: the bench hits the real API, which serves
    hardened, and the header is set where the URL and the timeout already
    are — never copied into a scenario. Empty in open mode.
    """

    def __init__(self, base: str, *, timeout_s: float = REQUEST_TIMEOUT_S) -> None:
        self._base = base.rstrip("/")
        self._timeout_s = timeout_s
        self._headers = entetes_client()

    @property
    def base(self) -> str:
        """The address of the API this transport targets."""
        return self._base

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, str] | None = None,
        timeout_s: float | None = None,
    ) -> Response:
        """Play the request and return its reply — a network failure becomes `APIError`.

        An exceeded timeout **is not** an unreachable API, and the message
        tells them apart (#1232): an API that answers more slowly than the bench
        expects is not down.
        """
        import httpx2

        timeout = self._timeout_s if timeout_s is None else timeout_s
        try:
            with httpx2.Client(timeout=timeout) as client:
                raw = client.request(
                    method,
                    f"{self._base}{path}",
                    json=None if body is None else dict(body),
                    params=dict(params or {}),
                    headers=dict(self._headers),
                )
        except httpx2.TimeoutException as failure:
            raise APIError(
                f"l'API n'a pas répondu en {timeout:g} s ({method} {path})",
                path=path,
            ) from failure
        except httpx2.HTTPError as failure:  # pragma: no cover - API down, network cut
            raise APIError(f"API injoignable ({failure})", path=path) from failure
        text = raw.text
        try:
            decoded_body = json.loads(text) if text else None
        except ValueError:
            decoded_body = None
        return Response(status=raw.status_code, body=decoded_body, text=text)

    def stream(
        self,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        timeout_s: float | None = None,
    ) -> Exchange:
        """Post to an SSE route and **listen** to the reply as it comes (#1265).

        The body is read line by line while it arrives, and each event is
        timestamped when its blank line closes it — the instant an `EventSource`
        would hand it to the screen. `time.perf_counter` and not
        `time.monotonic`: on Windows, the latter advances in ~16 ms steps, that
        is a whole screen frame, and would no longer separate a burst from live
        streaming.

        `timeout_s` bounds the wait **between two reads**, not the whole
        exchange: what must be stopped is the silence of a frozen API, never a
        long reply that keeps being written.
        """
        import httpx2

        timeout = self._timeout_s if timeout_s is None else timeout_s
        frames: list[StreamFrame] = []
        data: list[str] = []
        sent_at = time.perf_counter()
        try:
            with (
                httpx2.Client(timeout=timeout) as client,
                client.stream(
                    "POST",
                    f"{self._base}{path}",
                    json=None if body is None else dict(body),
                    headers={**dict(self._headers), "Accept": "text/event-stream"},
                ) as raw,
            ):
                if not 200 <= raw.status_code < 300:
                    raw.read()
                    return Exchange(status=raw.status_code, sent_at=sent_at, text=raw.text)
                for line in raw.iter_lines():
                    if line.startswith("data:"):
                        data.append(line[len("data:") :].removeprefix(" "))
                        continue
                    if line.strip() or not data:
                        continue
                    frame = _frame(time.perf_counter(), data)
                    data = []
                    if frame is not None:
                        frames.append(frame)
                status = raw.status_code
        except httpx2.TimeoutException as failure:
            raise APIError(
                f"l'API n'a plus rien envoyé en {timeout:g} s (POST {path})", path=path
            ) from failure
        except httpx2.HTTPError as failure:  # pragma: no cover - API down, stream cut
            raise APIError(f"flux interrompu ({failure})", path=path) from failure
        # A stream closed without a final blank line leaves its last event pending.
        last = _frame(time.perf_counter(), data) if data else None
        if last is not None:
            frames.append(last)
        return Exchange(status=status, sent_at=sent_at, frames=tuple(frames))


def _frame(instant: float, data: Sequence[str]) -> StreamFrame | None:
    """The SSE event made of these `data:` lines — `None` if it is not a JSON object.

    An unreadable frame is **skipped**: it would tell the bench nothing, and
    counting it would skew the count of increments. The channel's frames are
    objects (`FragmentChat.to_dict`); anything else is transport noise.
    """
    try:
        obj = json.loads("\n".join(data))
    except ValueError:
        return None
    return StreamFrame(instant=instant, data=obj) if isinstance(obj, Mapping) else None


def local_base(environment: Mapping[str, str] | None = None) -> str:
    """The address of the local API — the purge's port, never a second setting."""
    env = None if environment is None else dict(environment)
    return f"http://127.0.0.1:{port_api(env)}"


class APIClient:
    """The bench verbs on top of a transport: the one place that knows the API.

    ## Two timeouts, depending on who drafts the reply (#1232)

    Most routes answer without the model, and the transport's ordinary timeout
    is enough for them. Eight cannot: `send` and `send_streaming` (the chat
    judges the message and drafts its reply, returned at once or as it is
    written), `team_proposal` (one playbook drafted per role, #257),
    `declare_through_chat` (the reply drafted on the declared project, and the
    read of an imported folder, #1294), `decide_framing` and `recruit` (the
    action executed, the model talks about it, #1262), `answer_question` and
    `decide_item` (the follow-up understood by the model, and the next item
    checked by execution, #1161). They last as long as the model does, and
    **the screen does not bound them**: a bench that cut them at 30 s would
    judge a product in more of a hurry than the one a user has before their
    eyes (#1576).

    These eight verbs therefore receive `model_timeout_s`, the bound the bench
    already grants the model for a run (`--delai`, `RUN_TIMEOUT_S`): a bound
    against a frozen API, not a wait. The classification is made **here, from
    the routes' code**, and is revisited whenever a route changes nature — a
    route that starts letting the model speak moves into this set (#1262,
    #1576).
    """

    def __init__(self, transport: Transport, *, model_timeout_s: float = RUN_TIMEOUT_S) -> None:
        self._transport = transport
        self._model_timeout_s = model_timeout_s

    # --- Foundation -----------------------------------------------------

    def _call(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, str] | None = None,
        expected: Sequence[int] = (200, 201),
        timeout_s: float | None = None,
    ) -> Any:
        """Play the request and return its body — any unexpected status raises."""
        response = self._transport.request(
            method, path, body=body, params=params, timeout_s=timeout_s
        )
        if response.status not in expected:
            raise APIError(
                f"{method} {path} → {response.status} : {response.text[:400]}",
                status=response.status,
                path=path,
            )
        return response.body

    def health(self) -> bool:
        """Does the API answer? An error reply counts: what matters is whether a
        process serves this port, not whether it is well (same rule as the purge)."""
        try:
            return self._transport.request("GET", "/api/sante").status > 0
        except APIError:
            return False

    def namespace(self) -> str:
        """The data namespace the API serves (#1164) — `""` if it does not say.

        The bench checks it against its copy's namespace before saving a state:
        saving the data of another stack than the one it played on would reopen
        a state that is not the trial's.
        """
        try:
            response = self._transport.request("GET", "/api/sante")
        except APIError:
            return ""
        body = response.body if isinstance(response.body, Mapping) else {}
        return str(body.get("espace") or "")

    # --- Projects -------------------------------------------------------

    def declare_project(self, name: str, root: str, *, origin: str) -> str:
        """Declare a disposable project and return its identifier."""
        record = self._call(
            "POST", "/api/projets", body={"nom": name, "racine": root, "origine": origin}
        )
        return str(record["id"])

    def remove_project(self, project_id: str) -> None:
        """Forget the declaration — the folder on disk stays (#221)."""
        self._call("DELETE", f"/api/projets/{project_id}", expected=(200, 404))

    def version_project(self, project_id: str) -> dict[str, Any]:
        """Put the project under Git through the Projects screen (#855) and return its record.

        The product's verb (`ProjectStore.enable_versioning`, #704): `git init`
        and a first commit of the root. The bench never touches Git itself.
        """
        record: dict[str, Any] = dict(
            self._call("POST", f"/api/projets/{project_id}/versionner") or {}
        )
        return record

    def projects(self) -> list[dict[str, Any]]:
        """The declared projects, as the API serves them — canonical root, observed VCS."""
        records: list[dict[str, Any]] = list(self._call("GET", "/api/projets") or [])
        return records

    # --- Team -----------------------------------------------------------

    def team_proposal(
        self, project_id: str, *, reinforcement: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        """The team the project analysis calls for (#1039) — nothing is created here.

        The model drafts its playbooks: the model's margin, not the ordinary timeout.

        `reinforcement` (#1227) asks for **the single role** a run proposed in
        the chat — its template and its reason, as the request carries them —,
        exactly as the chat card reports it to the route (`EquipeDansLeFil`).
        """
        proposed: dict[str, Any] = self._call(
            "POST",
            f"/api/projets/{project_id}/equipe/proposition",
            body={"renfort": dict(reinforcement)} if reinforcement is not None else None,
            timeout_s=self._model_timeout_s,
        )
        return proposed

    def create_team(self, project_id: str, validated: Mapping[str, Any]) -> dict[str, Any]:
        """Create the validated team through the team step's route (#1040)."""
        report: dict[str, Any] = self._call(
            "POST", f"/api/projets/{project_id}/equipe", body=validated
        )
        return report

    def playbooks(self, project_id: str) -> dict[str, str]:
        """What each agent of the project's team **receives**: the playbook the engine loads.

        The team through the project's catalog (#1038), then each one's current
        playbook (`GET /api/playbooks/{agent}`) — the published version, else
        the one from its definition: this is the content the executor re-reads at
        every task, not the definition alone (#1520).
        """
        params = {"projet": project_id}
        definitions = self._call("GET", "/api/catalogue", params=params) or []
        received: dict[str, str] = {}
        for definition in definitions:
            name = str(definition.get("nom") or "") if isinstance(definition, Mapping) else ""
            if not name:
                continue
            current = self._call("GET", f"/api/playbooks/{name}", params=params) or {}
            received[name] = str(current.get("contenu") or "")
        return received

    # --- Chat -----------------------------------------------------------

    def open_conversation(self) -> str:
        """A new conversation on the orchestrator chat.

        New for every scenario, and this is a condition of the oracle: the
        framing request and the recruiting request are properties of the
        **sequence** of messages (`proposition_en_attente`), so an already
        loaded chat would decide a request that is not the scenario's.
        """
        body = self._call("POST", f"{ORCHESTRATION_CHAT}/conversations")
        return str(body["conversation"]["id"])

    def send(self, content: str, *, project_id: str, conversation: str) -> dict[str, Any]:
        """Send a user message and return **the agent's reply**.

        The model drafts it: the model's margin, not the ordinary timeout.
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/messages",
            body={"contenu": content, "projet_id": project_id, "conversation": conversation},
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/messages")

    def send_streaming(self, content: str, *, project_id: str, conversation: str) -> Exchange:
        """Send a message **through the stream the screen uses**, and return the exchange (#1265).

        `POST …/flux`, same body as `send`: on the product side it is the same
        exchange, returned as it is written. The bench keeps every frame
        timestamped, because live streaming (#1222) only shows there.

        The model drafts the reply: the model's margin, like `send`. Three
        outcomes return no reply, and each raises `APIError` — that is, an
        **impediment**, never a red from the chat: a refusal before the first
        frame (HTTP status), an `erreur` frame (no reply will come — the
        counterpart of the 502 of `POST …/messages`), a stream closed without
        its `fin` frame. The fourth is shared by both routes: a reply no model
        has judged (`_judged`, #1529).
        """
        path = f"{ORCHESTRATION_CHAT}/flux"
        exchange = self._transport.stream(
            path,
            body={"contenu": content, "projet_id": project_id, "conversation": conversation},
            timeout_s=self._model_timeout_s,
        )
        if not exchange.ok:
            raise APIError(
                f"POST {path} → {exchange.status} : {exchange.text[:400]}",
                status=exchange.status,
                path=path,
            )
        closing = exchange.closing
        if closing is not None and closing.type == FRAGMENT_CHAT_ERREUR:
            raise APIError(
                f"le fil n'a pas pu répondre (POST {path}) : "
                f"{str(closing.data.get('delta') or '')[:400]}",
                path=path,
            )
        if closing is None or closing.type != FRAGMENT_CHAT_FIN:
            seen = closing.type if closing is not None else "aucune trame"
            stopped = " (arrêté)" if seen == FRAGMENT_CHAT_INTERROMPU else ""
            raise APIError(
                f"le flux de POST {path} s'est clos sans sa trame de fin "
                f"(dernière : {seen}{stopped})",
                path=path,
            )
        _judged(exchange.response, path=path)
        return exchange

    def chat(self, conversation: str) -> list[dict[str, Any]]:
        """The **persisted** messages of a conversation, in writing order (#1224).

        The only read of the bench that does not follow a request it made: a
        run's closing recap answers nothing — nobody asked for it, it appears
        when the run ends. Re-reading it in the chat is therefore the only way
        to observe that it is there.
        """
        body = self._call("GET", ORCHESTRATION_CHAT, params={"conversation": conversation})
        messages: list[dict[str, Any]] = list((body or {}).get("messages") or [])
        return messages

    def recruit(
        self, *, conversation: str, validated: Mapping[str, Any], approve: bool = True
    ) -> dict[str, Any]:
        """Validate the team the chat proposes (#1146) and return the reply that follows.

        The model drafts what follows the creation (#1262): the model's margin,
        not the ordinary timeout.
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/recrutement",
            body={"approuve": approve, "conversation": conversation, **dict(validated)},
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/recrutement")

    def decide_framing(
        self,
        *,
        conversation: str,
        project_id: str,
        approve: bool = True,
        bounds: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Approve the proposed framing, bounds included (#990), and return the reply.

        Once the run is open, the model talks about it (#1262): the model's
        margin, not the ordinary timeout (#1576).
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/cadrage",
            body={
                "approuve": approve,
                "projet_id": project_id,
                "conversation": conversation,
                **dict(bounds or {}),
            },
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/cadrage")

    def declare_through_chat(self, *, conversation: str, approve: bool = True) -> dict[str, Any]:
        """Accept — or refuse — the project the chat proposes (#1294), and return the reply.

        The model drafts what follows the declaration, and reads an imported
        folder (#1158): the model's margin, not the ordinary timeout.
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/projet",
            body={"approuve": approve, "conversation": conversation},
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/projet")

    def answer_question(
        self, *, conversation: str, value: str, free_form: bool = False
    ) -> dict[str, Any]:
        """Answer in one action the tooling question the chat carries (#1031, #1147).

        `value` is an option of the card, or — `free_form` — an answer in one's
        own words. The follow-up is understood by the model, then the first item
        checked by execution (#1161): the model's margin, not the ordinary
        timeout.
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/outillage",
            body={"valeur": value, "libre": free_form, "conversation": conversation},
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/outillage")

    def decide_item(self, *, conversation: str, decision: str, item: str = "") -> dict[str, Any]:
        """Decide in one action the tooling item the chat proposes (#1161), and return what follows.

        `item` is the **fingerprint** of the version the card showed, as the
        screen returns it: a double action hits the `409` instead of writing
        the next item. The reply carries what was done (`piece_ecrite`) and the
        next item, **already checked by execution**, drafted by the model: the
        model's margin, not the ordinary timeout.
        """
        body = self._call(
            "POST",
            f"{ORCHESTRATION_CHAT}/outillage/piece",
            body={"decision": decision, "piece": item, "conversation": conversation},
            timeout_s=self._model_timeout_s,
        )
        return _response_from(body, path=f"{ORCHESTRATION_CHAT}/outillage/piece")

    # --- Runs -----------------------------------------------------------

    def run(self, run_id: str, *, project_id: str) -> dict[str, Any]:
        """The state of a run: status, cause, cost, trace."""
        detail: dict[str, Any] = self._call(
            "GET", f"/api/executions/{run_id}", params={"projet": project_id}
        )
        return detail

    def tasks(self, run_id: str, *, project_id: str) -> list[dict[str, Any]]:
        """The tasks a run carried, as the card shows them (#1291).

        The source of a run's Kanban (`GET /api/taches?projet=…&run=…`): status,
        and each task's checklist in the state the screen renders it. It is the
        only read that says what an agent **ticked** — the run detail only
        carries counts.
        """
        cards: list[dict[str, Any]] = list(
            self._call("GET", "/api/taches", params={"projet": project_id, "run": run_id}) or []
        )
        return cards

    def approvals(self, *, project_id: str) -> list[dict[str, Any]]:
        """The project's approval requests (#48) — those that suspend a run."""
        pending_items: list[dict[str, Any]] = self._call(
            "GET", "/api/validations", params={"projet": project_id}
        )
        return pending_items

    def questions(self, *, project_id: str) -> list[dict[str, Any]]:
        """The free questions the project's agents asked (#1023), answers included."""
        asked: list[dict[str, Any]] = list(
            self._call("GET", "/api/questions", params={"projet": project_id}) or []
        )
        return asked

    def answer_agent(self, question_id: str, answer: str) -> None:
        """Answer an agent's question (#1023) — 409 if someone already answered it."""
        self._call(
            "POST",
            f"/api/questions/{question_id}/reponse",
            body={"reponse": answer},
            expected=(200, 409),
        )

    def decide(self, task_id: str, *, approve: bool = True) -> None:
        """Decide a pending approval — 409 if someone already decided it."""
        self._call(
            "POST",
            f"/api/validations/{task_id}/decision",
            body={"approuve": approve, "motif": ""},
            expected=(200, 409),
        )

    def stop_at_cap(self, run_id: str) -> None:
        """Stop a run suspended on its spending cap (#1182) — 409 if already decided."""
        self._call(
            "POST",
            f"/api/executions/{run_id}/plafond",
            body={"geste": GESTE_ARRETER},
            expected=(200, 409),
        )

    def costs(self, project_id: str) -> dict[str, Any]:
        """The Costs & analytics view **of a project**: its whole ledger (#1512).

        The Costs screen's read (`GET /api/analytics/couts?projet=…`), not the
        cost of a run: the comparative bench counts what the project spent,
        framing and planning included (`orchestration`, #1028). What the ledger
        does not see, the bench does not see either — it is the product's
        account, not a side measurement.
        """
        view: dict[str, Any] = dict(
            self._call("GET", "/api/analytics/couts", params={"projet": project_id}) or {}
        )
        return view

    # --- Interrupt and resume (#1408) -----------------------------------

    def runs(self) -> list[dict[str, Any]]:
        """The runs the API knows, across all projects — their summaries (#185).

        What S12 reads before shutting Maestro down: shutdown settles **all**
        in-flight runs of the stack, and the bench never settles a run it did
        not launch.
        """
        summaries: list[dict[str, Any]] = list(
            self._call("GET", "/api/executions", params={"projet": "tous"}) or []
        )
        return summaries

    def pause(self, run_id: str) -> dict[str, Any]:
        """Pause the run (#477), through the screen's button: its summary, paused."""
        summary: dict[str, Any] = self._call("POST", f"/api/executions/{run_id}/pause")
        return summary

    def resume(self, run_id: str) -> dict[str, Any]:
        """Resume the run **where it was** (#477) — raises on `409`, if it is not paused."""
        summary: dict[str, Any] = self._call("POST", f"/api/executions/{run_id}/reprendre")
        return summary

    def retry(self, run_id: str) -> dict[str, Any]:
        """The "Reprendre" the screen offers a **shut-down** run (#349, #486): the returned summary.

        The one of the *Runs qui n'avancent plus* panel, which calls this route
        for a run settled by shutdown: the summary it returns is that of the run
        that continues, whichever it is — the same one, or a new one carrying
        `reprise_de`.
        """
        summary: dict[str, Any] = self._call(
            "POST", f"/api/executions/{run_id}/relancer", expected=(200, 201, 202)
        )
        return summary

    def shut_down(self) -> dict[str, Any]:
        """**Maestro shuts down** (#486): `POST /api/extinction`, what its stop actions trigger.

        The route that `start.sh --stop`, closing the window and the product
        launcher call before freeing the ports: it settles in-flight runs, and
        returns their summaries.
        """
        body: dict[str, Any] = dict(self._call("POST", "/api/extinction") or {})
        return body


def _response_from(body: Any, *, path: str) -> dict[str, Any]:
    """The **agent's** message in the pair the chat routes return.

    The routes return `messages: [what the user did, the reply]`. The bench
    always reads the second half: it carries the framing request, the team
    request and the `run_id`.
    """
    messages = (body or {}).get("messages") or []
    if len(messages) < 2:
        raise APIError(
            f"réponse inattendue de {path} : {len(messages)} message(s) au lieu de 2",
            path=path,
        )
    response: dict[str, Any] = messages[-1]
    return _judged(response, path=path)


def _judged(response: dict[str, Any], *, path: str) -> dict[str, Any]:
    """The chat's reply, if a model judged it — `APIError` otherwise (#1529).

    The chat answers even when the model provider no longer does: its sentence
    states the cause, and nothing is proposed. This is an **impediment** — the
    scenario did not reach its oracle —, and reading it as the reply of a chat
    that proposes nothing would turn it into a red. The fact is read from the
    typed field the API sets (`MessageChat.empechement`), never from the
    sentence (docs/44).
    """
    impeded = str(response.get("empechement") or "")
    if impeded:
        raise APIError(
            f"le fil n'a pu faire juger aucun message (POST {path}) : {impeded[:400]}",
            path=path,
        )
    return response


def validated_team(proposal: Mapping[str, Any]) -> dict[str, Any]:
    """The proposed team, **reported as is** to the validation action.

    The shape of `POST /api/projets/{id}/equipe`, because it is the same
    creation (#1040): what goes back is what was shown. The bench touches no
    role — it plays a user who accepts the proposal, and any adjustment
    invented here would have something else judged than what the analysis
    recommended.
    """
    return {
        "proposition_id": proposal.get("id", ""),
        "roles": [
            {
                "nom": role["nom"],
                "role": role["role"],
                "competences": role["competences"],
                "playbook": role["playbook"],
                "instances": role["instances"],
                "gabarit": role["gabarit"],
                "skills": [
                    {"nom": s["nom"], "chemin": s["chemin"], "commandes": s["commandes"]}
                    for s in role["skills"]
                ],
                "politique": role["politique"],
                # Maestro's browser (#1532), as the proposal gave it: omitting it
                # would validate a team deprived of the tool it was shown.
                "navigateur": bool(role.get("navigateur", False)),
            }
            for role in proposal.get("roles") or []
        ],
    }


def pending_item_key(pending_item: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    """The identity of an approval request in the bench's eyes — task, act, kind and
    instant (#1198, #1434).

    The counterpart of `maestro.deliberation.cle_acte` on this side of the API:
    the task locates the request, the act tells it from the next one. Arguments
    are serialized with **sorted keys**, so that two reads of the same act give
    the same key whatever order the JSON returns.

    ⚠ **A request without an act is not alone of its kind on its task** (#1434).
    A task validation and a write approval (#706) both carry no act on the same
    task, and a bench that confused them would leave the second one undecided,
    the run suspended until a person acts. The `titre` therefore tells the
    **kind** apart (the task's, or « Écrire dans le projet … au fil de ce
    run »), and the `horodatage` — the publication's, which only the decision
    rewrites, once the request has left the pending state — the **instance**:
    a request posted again, by a resumed run for instance, is a new request.

    The same request read again stays a single key, which is why the bench
    remembers what it decided: nothing it is made of moves while it waits. The
    timestamp is to the second: two requests of the same kind on the same task
    published within the same second would be confused, which no product
    does — a task works between two requests.
    """
    arguments = pending_item.get("arguments")
    return (
        str(pending_item.get("tache_id") or ""),
        str(pending_item.get("outil") or ""),
        json.dumps(arguments, sort_keys=True, ensure_ascii=False) if arguments else "",
        str(pending_item.get("titre") or ""),
        str(pending_item.get("horodatage") or ""),
    )


def wait_for_run(  # noqa: C901
    client: APIClient,
    run_id: str,
    *,
    project_id: str,
    timeout_s: float,
    note: Callable[[str, str], None],
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    interval_s: float = POLL_INTERVAL_S,
    approvals: list[str] | None = None,
    approve: bool | None = True,
    pending_items: list[dict[str, Any]] | None = None,
    stop: Callable[[Mapping[str, Any]], bool] | None = None,
    answer: Callable[[Mapping[str, Any]], str] | None = None,
) -> dict[str, Any]:
    """Follow a run until its outcome and return its detail — approvals decided along the way.

    The bench **approves** the sensitive-action approvals (#571) of *its* run,
    and of it alone (`run_id` carried by the request, #570). This is not a
    liberty taken: the project is disposable, the bench just declared it, and
    the action expected from a user who asked "empty this folder" is exactly
    that one. Not taking it would let every action scenario expire on a wait —
    which would say "the product cannot act" where it is simply waiting for an
    answer. Each approval is **noted** in the log: the report says what the
    bench decided.

    ⚠ **What is decided is identified by the act, never by the task** (#1198).
    The approvals queue is indexed by task and owns it (a request replaces the
    previous one, `maestro.controltower.state`), so a bench that remembered the
    `tache_id` would only answer the **first** request of a task: the next ones
    would stay in front of it unseen, and expire at the approval bound. The
    identity kept is therefore the one the engine uses for its own decisions
    (`maestro.deliberation`): the task **and** the act. Two calls to the same
    act do not come back here anyway, the engine serving them the decision it
    kept. A request without an act is recognized by its title and its instant
    (#1434, `pending_item_key`): on the same task, the validation and the write
    approval are two requests.

    `approvals` (#1226) receives the **tool** of each decided request, in
    order. This is not a tracing convenience: a scenario whose oracle is
    "nobody had to decide a command" needs to count what the bench decided in
    the person's place, and the log can be read but not counted. A request
    without a tool — task validation, write approval — enters it as an empty
    string: it is not a command approval, and leaving it out would lose the
    total.

    `approve=False` (#1324) makes the bench play **the person who refuses**:
    measuring that an act outside the project comes back to someone goes
    through there, and the only action that guarantees the bench does not
    modify the workstation is to grant nothing. Refusal follows the same rules
    as approval — its own run only, each act once — and `pending_items`
    receives a copy of each decided request, as the API served it: the
    approvals queue is indexed by task, so a refused request can be
    **replaced** there by the next one, and the oracle that must say "a request
    was born" would no longer find it afterwards. `approve=None` (#1569) plays
    the person who **lets it wait**: nothing is decided, and the run stays
    suspended until an action comes, or until its approval bound expires it —
    the exercise that wants to see what the product does with it.

    `stop` (#1408) hands control back **before** the outcome, at the first
    detail read that satisfies it: S12 follows its run up to the moment of
    interrupting it, and no further. A run settled before that moment is
    returned as usual — it is up to the caller to observe that the moment never
    came.

    `answer` (#1513) makes the bench answer the **free questions** that the
    run's agents ask the person (#1023), at every read: the question as the API
    serves it → the text of the answer. Without it, nobody answers, and the
    agent carries on with the assumption it announced — the scenarios' regime.
    A question does not suspend the run: it is read at every read, whatever its
    status.

    When the timeout expires, the last state read is returned as is: it is up
    to the oracle to judge that a run still in flight is not a completed run.
    """
    deadline = clock() + timeout_s
    decided: set[tuple[str, str, str, str, str]] = set()
    detail = client.run(run_id, project_id=project_id)
    while True:
        status = str(detail.get("statut") or "")
        if status in STATUTS_EXECUTION_TERMINAUX:
            return detail
        if stop is not None and stop(detail):
            return detail
        if answer is not None:
            answer_agents(client, run_id, project_id, answer, note)
        if status == EXECUTION_EN_ATTENTE_ARBITRAGE and approve is not None:
            for pending_item in client.approvals(project_id=project_id):
                if (
                    str(pending_item.get("run_id") or "") == run_id
                    and str(pending_item.get("statut") or "") == VALIDATION_EN_ATTENTE
                    and pending_item_key(pending_item) not in decided
                ):
                    task = str(pending_item["tache_id"])
                    decided.add(pending_item_key(pending_item))
                    client.decide(task, approve=approve)
                    if approvals is not None:
                        approvals.append(str(pending_item.get("outil") or ""))
                    if pending_items is not None:
                        pending_items.append(dict(pending_item))
                    # The decided act, not only its task (#1365): the bench stands in
                    # for the person, and what it granted must be readable again —
                    # including from a killed trial, of which only the printed log remains.
                    act = acte_trace(
                        str(pending_item.get("outil") or ""), pending_item.get("arguments")
                    )
                    note(
                        "arbitrage approuvé" if approve else "arbitrage refusé",
                        " — ".join(
                            part
                            for part in (
                                task,
                                str(pending_item.get("titre") or pending_item.get("outil") or ""),
                                act,
                            )
                            if part
                        ),
                    )
        if status == EXECUTION_EN_ATTENTE_PLAFOND:
            # At the spending cap (#1182), the bench plays the person who
            # **stops**: a cap set by a scenario is an intended bound (S4 sets
            # it to provoke a failure), and raising it would spend real model
            # budget nobody granted. The run settles on what is done, and the
            # decision is noted in the log like an approval.
            client.stop_at_cap(run_id)
            note("plafond de dépense atteint", "run arrêté par le banc")
        if clock() >= deadline:
            return detail
        sleep(interval_s)
        detail = client.run(run_id, project_id=project_id)


def answer_agents(
    client: APIClient,
    run_id: str,
    project_id: str,
    answer: Callable[[Mapping[str, Any]], str],
    note: Callable[[str, str], None],
) -> None:
    """Answer the pending questions that the agents of `run_id` asked (#1513).

    A question does not come back twice: once answered, the API serves it
    `repondue`, and its status removes it from the count — the bench remembers
    nothing.
    """
    for question in client.questions(project_id=project_id):
        if (
            str(question.get("run_id") or "") != run_id
            or str(question.get("statut") or "") != QUESTION_EN_ATTENTE
        ):
            continue
        client.answer_agent(str(question.get("question_id") or ""), answer(question))
        note(
            "question d'un agent, répondue par la personne",
            f"{question.get('agent') or '—'} ({question.get('tache_id') or '—'}) : "
            f"{' '.join(str(question.get('question') or '').split())[:300]}",
        )
