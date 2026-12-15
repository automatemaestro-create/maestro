"""Sees a stdio MCP server of the library run: `initialize`, then `tools/list` (#1772).

A version is pinned in `maestro/agents/mcp_registry.py` only once it has been seen running. This
probe is that sight, and the gesture to repeat when a version moves up one step:

    .venv/Scripts/python.exe scripts/mcp/probe_server.py memory
    .venv/Scripts/python.exe scripts/mcp/probe_server.py memory --docker node:22-bookworm-slim

It launches the entry exactly as the seed declares it (`commande` + `args`), sends `initialize`,
`notifications/initialized` and `tools/list` over stdio, and prints what the server says it is
and the tools it offers, as JSON. Exit code 0 when both answers came, 1 otherwise.

No secret is ever read. Every `${VAR}` of the entry's environment is replaced by the
`probe-placeholder` value: a server that answers `tools/list` with it runs without a secret; a
server that exits on it cannot be seen running here, and stays floating (docs/44).

`--docker IMAGE` runs the server in a disposable container of that image instead of on this host:
`node:22-bookworm-slim` is the base of the isolated mode's image (`infra/sandbox/Dockerfile`).
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PLACEHOLDER = "probe-placeholder"
PROTOCOL_VERSION = "2025-06-18"
_VARIABLE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")


def command_of(entry_id: str, docker: str | None) -> tuple[list[str], dict[str, str]]:
    """The command line and the environment the entry declares, secrets replaced."""
    sys.path.insert(0, str(ROOT))
    from maestro.agents.mcp_registry import SEED

    entries = {entry.id: entry for entry in SEED}
    if entry_id not in entries:
        raise SystemExit(f"unknown entry: {entry_id} (known: {', '.join(sorted(entries))})")
    entry = entries[entry_id]
    if entry.transport != "stdio":
        raise SystemExit(f"{entry_id} is not a stdio server ({entry.transport})")
    env = {key: _VARIABLE.sub(PLACEHOLDER, value) for key, value in entry.env.items()}
    if docker:
        flags = [item for key, value in env.items() for item in ("-e", f"{key}={value}")]
        return ["docker", "run", "-i", "--rm", *flags, docker, entry.commande, *entry.args], {}
    executable = shutil.which(entry.commande)
    if executable is None:
        raise SystemExit(f"{entry.commande} is not installed on this host")
    return [executable, *entry.args], env


def _reader(stream, lines: queue.Queue) -> None:
    for raw in stream:
        lines.put(raw)
    lines.put(None)


def _answer(lines: queue.Queue, ident: int, deadline: float) -> dict:
    """The JSON-RPC answer to `ident`, skipping notifications and anything that is not JSON."""
    while (left := deadline - time.monotonic()) > 0:
        try:
            raw = lines.get(timeout=left)
        except queue.Empty:
            break
        if raw is None:
            raise RuntimeError("the server exited before answering")
        try:
            message = json.loads(raw)
        except ValueError:
            continue
        if isinstance(message, dict) and message.get("id") == ident:
            return message
    raise RuntimeError(f"no answer to request {ident} in time")


def probe(argv: list[str], env: dict[str, str], timeout: float) -> dict:
    """Launch, ask, and stop the server; what it said, or the error and its stderr."""
    process = subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env={**os.environ, **env},
    )
    lines: queue.Queue = queue.Queue()
    errors: queue.Queue = queue.Queue()
    threading.Thread(target=_reader, args=(process.stdout, lines), daemon=True).start()
    threading.Thread(target=_reader, args=(process.stderr, errors), daemon=True).start()

    def send(message: dict) -> None:
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    deadline = time.monotonic() + timeout
    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL_VERSION, "capabilities": {},
            "clientInfo": {"name": "maestro-probe", "version": "1"}}})
        init = _answer(lines, 1, deadline)
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools = _answer(lines, 2, deadline)
        result = {
            "ok": "result" in init and "result" in tools,
            "server": init.get("result", {}).get("serverInfo"),
            "protocol": init.get("result", {}).get("protocolVersion"),
            "tools": sorted(tool["name"] for tool in tools.get("result", {}).get("tools", [])),
        }
        if not result["ok"]:
            result["error"] = init.get("error") or tools.get("error")
        return result
    except (RuntimeError, OSError) as error:
        stderr = []
        while not errors.empty():
            line = errors.get()
            if line is not None:
                stderr.append(line.rstrip())
        return {"ok": False, "error": str(error), "stderr": stderr[-15:]}
    finally:
        process.kill()
        process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("entry", help="the id of a stdio entry of the seed")
    parser.add_argument("--docker", metavar="IMAGE", help="run in a disposable container")
    parser.add_argument("--timeout", type=float, default=240.0, help="seconds, download included")
    options = parser.parse_args()
    argv, env = command_of(options.entry, options.docker)
    result = {"entry": options.entry, "command": argv, **probe(argv, env, options.timeout)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
