"""`journal.sh gestes` says, ticket by ticket, whether the closing gestures ran in order (#1777).

`tests/test_audit_commandes.py` guards what the commands SAY; nothing checked what sessions DO.
These tests fabricate `<iid>.jsonl` streams (the `stream-json` the pilot keeps since #176) with
hand-set timestamps, and check what the report names:

* the expected order is READ from the fenced blocks of `/ticket-ship` and `/ticket-finish`, never
  copied by hand: moving a step in a command moves the expectation;
* an order kept is said kept, a deviation is named with the gesture that ran too early and the
  ones it skipped ahead of;
* a gesture that is only CITED (in a quoted string, a heredoc body, an `echo`) is not a gesture
  played; a gesture in a multi-line command or a call left open is one;
* compressed streams read like plain ones, through the stream selection shared with `audit`.

The sandbox is a plain directory holding `journal.sh`, `permissions.sh` and the two real commands:
outside any git repository, `journal.sh` reads `.maestro/orchestrate/` under its own root.
"""

from __future__ import annotations

import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from harnais_forge import BASH, RACINE

COMMANDS = ("ticket-ship", "ticket-finish")


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    scripts = tmp_path / "scripts" / "orchestrate"
    scripts.mkdir(parents=True)
    for name in ("journal.sh", "permissions.sh"):
        shutil.copy(RACINE / "scripts" / "orchestrate" / name, scripts / name)
    commands = tmp_path / ".claude" / "commands"
    commands.mkdir(parents=True)
    for name in COMMANDS:
        shutil.copy(RACINE / ".claude" / "commands" / f"{name}.md", commands / f"{name}.md")
    return tmp_path


def _gestures(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, "scripts/orchestrate/journal.sh", "gestes", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )


def _ts(seconds: int) -> str:
    m, s = divmod(seconds, 60)
    return f"2026-12-15T15:{m:02d}:{s:02d}.000Z"


def _line(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"


def _stream(commands: list[str], *, open_last: bool = False) -> str:
    """One Bash call per command, ten seconds apart, each answered unless `open_last`."""
    out = []
    for rank, command in enumerate(commands):
        ident = f"toolu_{rank:04d}"
        use = {"type": "tool_use", "id": ident, "name": "Bash", "input": {"command": command}}
        out.append(_line({"type": "assistant", "timestamp": _ts(rank * 10), "message": {
            "role": "assistant", "content": [use]}}))
        if open_last and rank == len(commands) - 1:
            break
        out.append(_line({"type": "user", "timestamp": _ts(rank * 10 + 5), "message": {
            "role": "user", "content": [
                {"tool_use_id": ident, "type": "tool_result", "content": "ok"}]}}))
    return "".join(out)


def _write(root: Path, run: str, iid: int, stream: str, *, compressed: bool = False) -> None:
    folder = root / ".maestro" / "orchestrate" / run
    folder.mkdir(parents=True, exist_ok=True)
    if compressed:
        with gzip.open(folder / f"{iid}.jsonl.gz", "wt", encoding="utf-8", newline="\n") as f:
            f.write(stream)
    else:
        (folder / f"{iid}.jsonl").write_text(stream, encoding="utf-8", newline="\n")


WT = 'cd "/d/Maestro/maestro/.claude/worktrees/42-x" && '
IN_ORDER = [
    WT + "bash scripts/gitlab/lib.sh require && bash scripts/gitlab/lib.sh close-guard 42",
    WT + "git add -A && git commit -F .maestro/session/commit-42.txt",
    WT + "bash scripts/gitlab/lib.sh criteres 42",
    WT + "bash scripts/gitlab/lib.sh criteres-note 42 .maestro/session/criteres-42.md",
    WT + "timeout 3000 bash scripts/ci/local.sh 2>&1 | tail -40",
    WT + 'bash scripts/gitlab/lib.sh behind-main; echo "behind=$?"',
    WT + "git push -u origin feat/42-x",
    WT + "bash scripts/gitlab/lib.sh create-mr 42 .maestro/session/mr-42.md",
    WT + "gh pr ready 1800",
    WT + "bash scripts/gitlab/lib.sh merge-mr 42",
]


def _expected(root: Path) -> list[str]:
    r = _gestures(root, "--attendu")
    assert r.returncode == 0, r.stderr
    return [line.split(". ", 1)[1] for line in r.stdout.splitlines() if ". " in line]


def test_the_expected_order_is_read_from_the_closing_commands(sandbox: Path) -> None:
    order = _expected(sandbox)

    # The three orders the ticket names, as the real commands write them.
    assert order.index("lib.sh close-guard") < order.index("git commit")
    assert order.index("local.sh") < order.index("git push")
    assert order.index("lib.sh criteres-note") < order.index("lib.sh create-mr")
    assert len(order) == len(set(order)), "each gesture appears once, at its first mention"


def test_moving_a_step_in_a_command_moves_the_expectation(sandbox: Path) -> None:
    finish = sandbox / ".claude" / "commands" / "ticket-finish.md"
    text = finish.read_text(encoding="utf-8")
    net = "   bash scripts/ci/local.sh\n"
    assert text.count(net) == 1
    # The net moved to the very end of the command, after the cleanup.
    finish.write_text(text.replace(net, "") + "\n```\n" + net + "```\n", encoding="utf-8")

    order = _expected(sandbox)

    assert order[-1] == "local.sh"
    assert order.index("git push") < order.index("local.sh")


def test_an_order_kept_is_said_kept(sandbox: Path) -> None:
    _write(sandbox, "20261215-100000", 42, _stream(IN_ORDER))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    assert "#42 (run 20261215-100000)" in r.stdout
    assert "ordre : lib.sh close-guard → git commit → lib.sh criteres" in r.stdout, r.stdout
    assert "✓ ordre tenu" in r.stdout, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "1 ticket(s) lu(s) : 0 avec écart, 0 sans geste de clôture." in r.stdout


def test_a_push_before_the_net_is_named(sandbox: Path) -> None:
    played = list(IN_ORDER)
    push = played.pop(6)
    played.insert(3, push)   # pushed right after `criteres`, before criteres-note and local.sh
    _write(sandbox, "20261215-100000", 42, _stream(played))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    deviations = [line.strip() for line in r.stdout.splitlines() if "✗" in line]
    assert deviations == [
        "✗ git push joué avant lib.sh criteres-note, local.sh, lib.sh behind-main",
    ], r.stdout
    assert "1 avec écart" in r.stdout


def test_a_gesture_replayed_later_is_judged_on_its_first_run(sandbox: Path) -> None:
    """The #1775 session ran the net before `criteres-note`, then again after: still a deviation.

    A push sent before the net escaped it even if the net ran later; the first run is the one
    that counts, and the `ordre` line names each gesture once.
    """
    played = list(IN_ORDER)
    played.insert(3, WT + "timeout 3000 bash scripts/ci/local.sh 2>&1 | tail -40")
    _write(sandbox, "20261215-100000", 42, _stream(played))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    assert "→ lib.sh criteres → local.sh → lib.sh criteres-note → lib.sh behind-main →" in r.stdout
    assert r.stdout.count("local.sh") == 3, "the expected line, the order line, the deviation"
    deviations = [line.strip() for line in r.stdout.splitlines() if "✗" in line]
    assert deviations == ["✗ local.sh joué avant lib.sh criteres-note"], r.stdout


def test_a_compressed_stream_reads_like_a_plain_one(sandbox: Path) -> None:
    played = list(IN_ORDER)
    played[1], played[0] = played[0], played[1]   # committed before close-guard
    _write(sandbox, "plain", 42, _stream(played))
    _write(sandbox, "packed", 42, _stream(played), compressed=True)

    plain = _gestures(sandbox, "plain")
    packed = _gestures(sandbox, "packed")

    assert packed.returncode == 0, packed.stderr
    assert "✗ git commit joué avant lib.sh close-guard" in packed.stdout, packed.stdout
    assert packed.stdout.replace("packed", "plain") == plain.stdout


def test_a_cited_gesture_is_not_a_played_one(sandbox: Path) -> None:
    citations = [
        WT + 'grep -rn "Pousse la branche\\|git push -u origin" tests/ | head',
        WT + "echo bash scripts/ci/local.sh",
        WT + "python - <<'EOF'\nimport subprocess\nsubprocess.run('git push', shell=True)\nEOF",
        WT + "git log --oneline -3",
    ]
    _write(sandbox, "20261215-100000", 42, _stream(citations + IN_ORDER))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    assert "✓ ordre tenu" in r.stdout, r.stdout


def test_a_multiline_command_and_a_call_left_open_both_count(sandbox: Path) -> None:
    played = [
        WT + "bash scripts/gitlab/lib.sh close-guard 42",
        "cd /d/Maestro/maestro/.claude/worktrees/42-x\ngit commit -F f\ngit push -u origin b",
        WT + "bash scripts/ci/local.sh",   # the session died during the net
    ]
    _write(sandbox, "20261215-100000", 42, _stream(played, open_last=True))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    assert "ordre : lib.sh close-guard → git commit → git push → local.sh" in r.stdout, r.stdout
    assert "✗ git push joué avant local.sh" in r.stdout, r.stdout


def test_every_ticket_of_the_run_is_read_even_without_a_gesture(sandbox: Path) -> None:
    _write(sandbox, "20261215-100000", 42, _stream(IN_ORDER))
    _write(sandbox, "20261215-100000", 43, _stream([WT + "git status"]))

    r = _gestures(sandbox)

    assert r.returncode == 0, r.stderr
    assert "#43 (run 20261215-100000) — aucun geste de clôture joué" in r.stdout, r.stdout
    assert "2 ticket(s) lu(s) : 0 avec écart, 1 sans geste de clôture." in r.stdout


def test_an_unknown_run_is_refused_and_an_empty_journal_is_said(sandbox: Path) -> None:
    empty = _gestures(sandbox)
    assert empty.returncode == 0, empty.stderr
    assert "aucun run n'a encore tourné ici" in empty.stdout

    _write(sandbox, "20261215-100000", 42, _stream(IN_ORDER))
    unknown = _gestures(sandbox, "19990101-000000")
    assert unknown.returncode == 2
    assert "run inconnu — 19990101-000000" in unknown.stderr
