"""The provider and model chosen for an agent are the ones that run it (#1758).

Two halves, one per acceptance criterion:

1. **honoured** — an agent's provider and model reach execution: a task routed to
   an agent that chose the OpenAI-compatible provider is answered by that endpoint,
   with the chosen model, while the run is wired on another provider; an agent that
   chooses nothing keeps the run's default, as before;
2. **refused before execution** — an unknown model, an unknown provider or a
   provider the workstation has not configured fail the task with a readable reason,
   without a single model call.

The endpoint is a real local HTTP server speaking chat completions: the agent's
provider is built by the factory from the workstation settings, exactly as at run
time. The run provider is a double that records what it is asked.
"""

from __future__ import annotations

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from agreed_text_fallback import AGREED

from maestro.agents.catalog import Agent
from maestro.config import Settings
from maestro.engine.executor import STATUT_ECHEC, STATUT_TERMINEE, LocalExecutor
from maestro.orchestrator.schema import Task
from maestro.providers.base import ModelProvider
from maestro.providers.claude import ClaudeProvider
from maestro.providers.factory import ReglageAgentRefuse, executant_de_l_agent
from maestro.providers.openai_compat import OpenAICompatProvider
from maestro.telemetry import RunJournal


def _settings(**overrides) -> Settings:
    values = dict(
        anthropic_api_key=None,
        anthropic_model="claude-opus-4-8",
        claude_auth_mode=None,
        claude_oauth_token=None,
        database_url=None,
        redis_url=None,
    )
    values.update(overrides)
    return Settings(**values)


class _RunProvider(ModelProvider):
    """The run's provider: named `claude`, serves `claude-*`, records every call."""

    name = "claude"

    def __init__(self) -> None:
        self.models: list[str] = []

    def supports(self, model: str) -> bool:
        return model.startswith("claude-")

    async def generate(self, prompt, *, model, system_prompt=None, effort=None):
        self.models.append(model)
        return f"RUN ({model})"


class _ChatCompletions(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        self.server.models.append(body.get("model"))
        content = f"ENDPOINT ({body['model']})"
        payload = {
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 4},
        }
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture()
def endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ChatCompletions)
    server.models = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.base_url = f"http://127.0.0.1:{server.server_address[1]}/v1"
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def _agent(**overrides) -> Agent:
    values = dict(
        nom="dev",
        role="Développeur",
        competences=frozenset({"backend"}),
        modele="claude-opus-4-8",
        prompt_systeme="Tu développes.",
    )
    values.update(overrides)
    return Agent(**values)


def _task() -> Task:
    return Task(
        id="t1",
        title="Écrire le module",
        description="Écrire le module d'API.",
        required_competencies=["backend"],
        output_format="markdown",
        dependencies=[],
    )


def _execute(run: ModelProvider, agent: Agent, settings: Settings):
    # The person agreed (#1759): an agent on a text-only provider then falls back.
    executor = LocalExecutor(run, agents=(agent,), reglages=lambda: settings, guardrails=AGREED)
    return asyncio.run(executor.execute(_task(), [], RunJournal()))


# --- ① the choice is read at execution and honoured -----------------------------------


def test_the_agent_runs_on_the_provider_and_model_chosen_for_it(endpoint):
    run = _RunProvider()
    agent = _agent(fournisseur="openai", modele="llama3:8b", modele_choisi=True)

    result = _execute(run, agent, _settings(openai_base_url=endpoint.base_url))

    assert result.statut == STATUT_TERMINEE
    assert "ENDPOINT (llama3:8b)" in result.sortie
    assert endpoint.models == ["llama3:8b"]
    assert run.models == []  # the run's provider was never asked


def test_without_a_choice_the_run_default_applies_as_before(endpoint):
    run = _RunProvider()

    result = _execute(run, _agent(), _settings(openai_base_url=endpoint.base_url))

    assert result.statut == STATUT_TERMINEE
    assert run.models == ["claude-opus-4-8"]
    assert endpoint.models == []


def test_a_chosen_model_on_the_run_provider_is_the_one_asked():
    run = _RunProvider()

    result = _execute(
        run, _agent(modele="claude-haiku-4-5", modele_choisi=True), _settings()
    )

    assert result.statut == STATUT_TERMINEE
    assert run.models == ["claude-haiku-4-5"]


def test_the_resolution_builds_the_chosen_provider_from_the_workstation_settings(endpoint):
    provider, model = executant_de_l_agent(
        _RunProvider(),
        fournisseur="openai",
        modele="qwen2.5",
        modele_choisi=True,
        reglages=lambda: _settings(openai_base_url=endpoint.base_url),
    )

    assert isinstance(provider, OpenAICompatProvider)
    assert provider.base_url == endpoint.base_url
    assert model == "qwen2.5"


def test_claude_chosen_without_a_model_takes_its_own_default():
    run = OpenAICompatProvider.from_settings(_settings(openai_base_url="http://localhost:1/v1"))

    provider, model = executant_de_l_agent(
        run,
        fournisseur="claude",
        modele="llama3:8b",  # the run's default, which Claude does not serve
        modele_choisi=False,
        reglages=_settings,
    )

    assert isinstance(provider, ClaudeProvider)
    assert model == "claude-opus-4-8"


# --- ② an unusable choice is refused before execution, with a reason ------------------


@pytest.mark.parametrize(
    ("agent", "settings", "reason"),
    [
        pytest.param(
            _agent(modele="gpt-4o", modele_choisi=True),
            _settings(),
            "ne sert pas le modèle 'gpt-4o'",
            id="model-unknown-to-the-run-provider",
        ),
        pytest.param(
            _agent(fournisseur="openai", modele="llama3:8b", modele_choisi=True),
            _settings(),
            "n'est pas configuré sur ce poste",
            id="provider-not-configured",
        ),
        pytest.param(
            _agent(fournisseur="mistral", modele="mistral-large", modele_choisi=True),
            _settings(),
            "n'existe pas",
            id="provider-unknown",
        ),
        pytest.param(
            _agent(fournisseur="openai"),
            _settings(openai_api_key="sk-test"),
            "Aucun modèle n'est choisi",
            id="provider-without-default-model",
        ),
        pytest.param(
            _agent(fournisseur="openai", modele=" ", modele_choisi=True),
            _settings(openai_api_key="sk-test"),
            "ne sert pas le modèle",
            id="model-unknown-to-the-chosen-provider",
        ),
        pytest.param(
            _agent(fournisseur="claude", modele="claude-opus-4-8", modele_choisi=True),
            _settings(claude_auth_mode="api_key"),
            "ANTHROPIC_API_KEY",
            id="provider-refusing-its-configuration",
        ),
    ],
)
def test_an_unusable_choice_fails_the_task_before_any_model_call(agent, settings, reason):
    run = _RunProvider()
    run.name = "openai-run" if agent.fournisseur == "claude" else "claude"

    result = _execute(run, agent, settings)

    assert result.statut == STATUT_ECHEC
    assert reason in result.erreur
    # A setting to fix, not a hazard: the run asks the person instead of retrying it.
    assert result.rattrapable is False
    assert run.models == []


def test_the_refusal_is_typed_for_whoever_resolves():
    with pytest.raises(ReglageAgentRefuse, match="n'est pas configuré"):
        executant_de_l_agent(
            _RunProvider(),
            fournisseur="openai",
            modele="llama3:8b",
            modele_choisi=True,
            reglages=_settings,
        )
