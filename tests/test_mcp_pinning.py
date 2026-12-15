"""Every MCP server the library launches by `npx`/`uvx` runs at a pinned version (#1772).

The rule the repository already wrote for the browser server (#1313, `VERSION_PLAYWRIGHT_MCP`)
holds for the whole allowlist: a version taken at launch runs, under every task, code nobody has
seen. This suite reads, without running anything, every `stdio` entry launched by `npx` or `uvx`
in the seed of `maestro/agents/mcp_registry.py` and in the declarations of `core/mcp/*.json`,
and classifies its package reference as pinned or floating:

* pinned: an exact version, `name@1.2.3` (npx, uvx) or `name==1.2.3` (uvx);
* floating: a bare name, `@latest`, a tag, a range (`^1`, `~1.2`, `1.x`, `>=1`).

A floating entry is allowed only if the inventory below names it with its reason, and the count
of floating entries is a ratchet that never rises. A pinned version is one that was seen running
(`scripts/mcp/probe_server.py`, docs/44 §8). The idea of classifying references without running
anything comes from the `mcp-dependency-review` skill of ECC; ECC is not installed.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
from pathlib import Path

import pytest
from cliquet import Cliquet, CliquetRemonte, verifier_cliquet

from maestro.agents.mcp_registry import SEED

ROOT = Path(__file__).resolve().parent.parent
RUNNERS = ("npx", "uvx")

#: The floating entries that remain, each with the reason it is not pinned. A new floating entry
#: fails until it is pinned or named here; an entry pinned since must leave this inventory.
_NO_UV = "uvx: uv is on neither this host nor the isolated mode's image, never seen running"
FLOATING: dict[str, str] = {"seed:fetch": _NO_UV, "seed:git": _NO_UV, "seed:time": _NO_UV}

#: Each count of floating entries shipped on `main`, oldest first. The first is the day this
#: suite entered: 3 floating out of 17 launched entries. A line is only added lower than the
#: previous one, and the first one is never rewritten.
FLOATING_SHIPPED: tuple[tuple[str, int], ...] = (("#1772", 3),)

FLOATING_RATCHET = Cliquet(
    registre="FLOATING_SHIPPED",
    valeur="The count of floating MCP entries",
    unite="entries",
    livre="shipped",
    regle=(
        "MCP versions are pinned (#1772), the floating count never rises: a new entry is "
        "launched at a version seen running (scripts/mcp/probe_server.py)."
    ),
    decision="#1772",
)

_VERSION = r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?"
_NPM_PINNED = re.compile(rf"^(?:@[a-z0-9][\w.-]*/)?[a-z0-9][\w.-]*@{_VERSION}$")
_PYPI_PINNED = re.compile(rf"^[A-Za-z0-9][\w.-]*(?:==|@){_VERSION}$")


def package_of(runner: str, args: tuple[str, ...] | list[str]) -> str:
    """The package reference a runner launches: `--from` first, else the first non-option."""
    args = list(args)
    if "--from" in args and args.index("--from") + 1 < len(args):
        return args[args.index("--from") + 1]
    for arg in args:
        if not arg.startswith("-"):
            return arg
    return ""


def is_pinned(runner: str, reference: str) -> bool:
    pattern = _NPM_PINNED if runner == "npx" else _PYPI_PINNED
    return bool(pattern.match(reference))


def launched_entries(root: Path = ROOT) -> dict[str, tuple[str, str]]:
    """Every `npx`/`uvx` stdio entry: its key -> (runner, package reference)."""
    found = {
        f"seed:{entry.id}": (entry.commande, package_of(entry.commande, entry.args))
        for entry in SEED
        if entry.transport == "stdio" and entry.commande in RUNNERS
    }
    for path in sorted((root / "core" / "mcp").glob("*.json")):
        for server in json.loads(path.read_text(encoding="utf-8")).get("serveurs", []):
            if server.get("type") == "stdio" and server.get("commande") in RUNNERS:
                key = f"core/mcp/{path.name}:{server['nom']}"
                found[key] = (server["commande"], package_of(server["commande"], server["args"]))
    return found


def floating(root: Path = ROOT) -> dict[str, str]:
    return {
        key: reference
        for key, (runner, reference) in launched_entries(root).items()
        if not is_pinned(runner, reference)
    }


@pytest.mark.parametrize(
    ("runner", "reference", "pinned"),
    [
        ("npx", "@modelcontextprotocol/server-memory@2.2.3", True),
        ("npx", "tavily-mcp@0.2.22", True),
        ("npx", "@modelcontextprotocol/server-slack@2025.4.25", True),
        ("npx", "some-server@1.0.0-beta.2", True),
        ("npx", "@modelcontextprotocol/server-memory", False),
        ("npx", "@supabase/mcp-server-supabase@latest", False),
        ("npx", "some-server@next", False),
        ("npx", "some-server@^1.2.0", False),
        ("npx", "some-server@~1.2", False),
        ("npx", "some-server@1.x", False),
        ("npx", "some-server@1", False),
        ("uvx", "mcp-server-fetch", False),
        ("uvx", "mcp-server-fetch==2025.4.7", True),
        ("uvx", "mcp-server-fetch@2025.4.7", True),
        ("uvx", "mcp-server-fetch>=2025", False),
        ("uvx", "mcp-server-fetch@latest", False),
    ],
)
def test_a_reference_is_pinned_only_at_an_exact_version(
    runner: str, reference: str, pinned: bool
) -> None:
    assert is_pinned(runner, reference) is pinned


def test_the_package_is_the_first_argument_that_is_not_an_option() -> None:
    assert package_of("npx", ("-y", "@playwright/mcp@0.0.78", "--headless")) == (
        "@playwright/mcp@0.0.78"
    )
    assert package_of("uvx", ("--from", "mcp-server-git==1.0.0", "mcp-server-git")) == (
        "mcp-server-git==1.0.0"
    )


def test_the_survey_reads_the_seed_and_the_agent_declarations() -> None:
    entries = launched_entries()

    assert entries["seed:playwright"][0] == "npx"
    assert entries["seed:fetch"] == ("uvx", "mcp-server-fetch")
    assert "core/mcp/devops.json:slack" in entries
    assert len(entries) == 17, sorted(entries)


def test_every_floating_entry_is_named_in_the_inventory() -> None:
    found = floating()

    unnamed = sorted(set(found) - set(FLOATING))
    assert not unnamed, (
        f"floating MCP entries: {', '.join(f'{k} ({found[k]})' for k in unnamed)}. Pin them at a "
        "version seen running (scripts/mcp/probe_server.py, docs/44 §8), or name them in "
        "FLOATING with the reason they cannot be pinned."
    )
    stale = sorted(set(FLOATING) - set(found))
    assert not stale, f"pinned since, remove them from FLOATING: {', '.join(stale)}"
    assert all(reason.strip() for reason in FLOATING.values())


def test_the_floating_count_never_rises() -> None:
    assert FLOATING_SHIPPED[0] == ("#1772", 3), "the first line of the register is never rewritten"
    verifier_cliquet(len(floating()), FLOATING_SHIPPED, FLOATING_RATCHET)


def test_a_new_floating_entry_is_refused(tmp_path: Path) -> None:
    """The faulty sample: a declaration launching a bare package must fail the inventory."""
    (tmp_path / "core" / "mcp").mkdir(parents=True)
    (tmp_path / "core" / "mcp" / "intruder.json").write_text(json.dumps({"serveurs": [
        {"nom": "x", "type": "stdio", "commande": "npx", "args": ["-y", "some-server"]}]}))

    found = floating(tmp_path)

    assert found["core/mcp/intruder.json:x"] == "some-server"
    assert set(found) - set(FLOATING) == {"core/mcp/intruder.json:x"}
    with pytest.raises(CliquetRemonte):
        verifier_cliquet(len(found), FLOATING_SHIPPED, FLOATING_RATCHET)


def test_the_inventory_is_written_in_the_registry_documentation() -> None:
    doc = (ROOT / "docs" / "44-decision-maestro-possede-ses-contrats.md").read_text(
        encoding="utf-8"
    )
    for key in FLOATING:
        assert f"`{key.split(':', 1)[1]}`" in doc, f"docs/44 §8 must name {key}"


#: The variable that asks for the probes: `1` runs them, any other value skips them. They download
#: each package and start a container: the CI does not pay for it, the one who moves a version does.
PROBE_KEY = "MAESTRO_TESTS_MCP_PROBE"
PROBE_IMAGE = "node:22-bookworm-slim"


def _probe_module():
    spec = importlib.util.spec_from_file_location(
        "probe_server", ROOT / "scripts" / "mcp" / "probe_server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.skipif(
    os.environ.get(PROBE_KEY) != "1" or shutil.which("docker") is None,
    reason=f"a real probe: {PROBE_KEY}=1 and docker run it (docs/44 §8)",
)
@pytest.mark.parametrize(
    "entry_id",
    sorted(
        key.split(":", 1)[1]
        for key, (runner, reference) in launched_entries().items()
        if key.startswith("seed:") and runner == "npx" and is_pinned(runner, reference)
    ),
)
def test_a_pinned_server_answers_initialize_and_tools_list(entry_id: str) -> None:
    """Seen running: the entry, launched as the seed declares it, without any secret."""
    probe = _probe_module()
    argv, env = probe.command_of(entry_id, PROBE_IMAGE)

    result = probe.probe(argv, env, timeout=300.0)

    assert result["ok"], result
    assert result["server"] and result["server"].get("name"), result
    assert result["tools"], result
