"""An exception swallowed by `pass` or `continue` names its reason (#1773).

Ruff's S110 (try-except-pass) and S112 (try-except-continue) are in `ruff check .`, so in the
`python-lint` job and in the local net. A swallow the code means to keep carries, on the line of its
`except`, a `noqa` that names the rule followed by its reason: the waiver is read where the code
is read. Before #1773 the seven swallows of the repository already wrote a reason, under a
`noqa: BLE001` that no selected rule read: nothing stopped an eighth from entering without one.

Three guards, on the mechanism of the C901 ratchet (`tests/test_complexite.py`, docs/53 §5):

- `TestLintSeesTheSwallow`: a new swallow under each root of the code fails `ruff check` through
  the repository's configuration; its twin that names its waiver and its reason passes.
- `TestEachWaiverServesAndSaysWhy`: the waivers that name S110/S112 are exactly the swallows ruff
  reports once every waiver is removed (`--isolated --ignore-noqa`), each one says why, and a
  waiver that no longer serves fails.
- `TestTheCountDoesNotRise`: the number of waivers follows `SWALLOW_WAIVERS_SHIPPED`, a registry
  that only goes down (`tests/cliquet.py`).

Out of scope, named in the ticket: a handler that only `return`s is often a deliberate best-effort
fallback, and is not judged by a lint rule.
"""

from __future__ import annotations

import io
import json
import re
import tokenize
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pytest
from cliquet import Cliquet, CliquetRemonte, verifier_cliquet
from test_complexite import RACINE, RACINES_DU_CODE, Site, _site, fichiers_juges, ruff

#: The rules this suite guards, and the statement each one reports.
RULES = {"S110": "pass", "S112": "continue"}

#: Each count of S110/S112 waivers shipped on `main`, oldest first: the ticket that set it, and
#: its value. The first is the survey of the day the rules entered the lint: 7 swallows, 6 under
#: `maestro/` and 1 under `scripts/`. A line is only added lower than the previous one, and the
#: first one is never rewritten.
SWALLOW_WAIVERS_SHIPPED: tuple[tuple[str, int], ...] = (("#1773", 7),)

SWALLOW_RATCHET = Cliquet(
    registre="SWALLOW_WAIVERS_SHIPPED",
    valeur="The count of S110/S112 waivers in the repository",
    unite="waivers",
    livre="shipped",
    regle=(
        "S110/S112 waivers are a ratchet (#1773), their number never rises: a new swallowed "
        "exception says it fails (a log line, a named fallback) instead of carrying a waiver."
    ),
    decision="#1773",
)

#: A ruff `noqa` directive in a comment, with its codes and what follows them on the line.
_DIRECTIVE = re.compile(
    r"#\s*(?i:noqa)(?::\s*(?P<codes>[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*))?(?P<rest>.*)$"
)


@dataclass(frozen=True)
class Waiver:
    """A `noqa` that names S110 or S112 on a line, with the codes it names and its reason."""

    codes: frozenset[str]
    reason: str


def parse_waiver(comment: str) -> Waiver | None:
    """The waiver a comment carries, or None if it names neither S110 nor S112.

    An anonymous `noqa` names no rule. The reason is what follows the codes, once the separator
    (a dash or a colon) is removed.
    """
    for directive in _DIRECTIVE.finditer(comment):
        codes = frozenset(re.split(r"\s*,\s*", directive["codes"] or "")) - {""}
        if codes & RULES.keys():
            reason = directive["rest"].strip().lstrip("—–-:").strip()
            return Waiver(codes, reason)
    return None


def swallows(root: Path = RACINE) -> dict[Site, str]:
    """The swallows ruff reports once every waiver is removed, each with its rule code.

    `--isolated` drops `pyproject.toml`, so a `per-file-ignores`; `--ignore-noqa` drops the `noqa`
    and the file exemptions (`# ruff: noqa`).
    """
    judged = ruff(
        "check",
        "--isolated",
        "--no-cache",
        "--select",
        ",".join(RULES),
        "--ignore-noqa",
        "--exit-zero",
        "--output-format",
        "json",
        ".",
        racine=root,
    )
    assert judged.returncode == 0, f"ruff did not judge {root}: {judged.stderr}"
    return {
        _site(diagnostic["filename"], diagnostic["location"]["row"], root): diagnostic["code"]
        for diagnostic in json.loads(judged.stdout)
        if diagnostic["code"] in RULES
    }


def waivers(root: Path = RACINE) -> dict[Site, Waiver]:
    """The waivers that name S110/S112, in the comments of the files ruff judges.

    Read by `tokenize`, not searched in the text: a docstring or a string that quotes a waiver, as
    this suite does, is not one.
    """
    found: dict[Site, Waiver] = {}
    for path in fichiers_juges(root):
        data = path.read_bytes()
        if not any(code.encode() in data for code in RULES):
            continue
        for token in tokenize.tokenize(io.BytesIO(data).readline):
            if token.type == tokenize.COMMENT and (waiver := parse_waiver(token.string)):
                found[_site(path, token.start[0], root)] = waiver
    return found


@dataclass(frozen=True)
class Confrontation:
    """What ruff reports without waivers, confronted with the waivers written."""

    #: The swallows without a waiver naming their rule on the line of their `except`.
    silent: dict[Site, str]
    #: The waivers that no swallow justifies.
    useless: frozenset[Site]
    #: The waivers that name their rule but give no reason.
    unexplained: frozenset[Site]
    #: The number of waivers written.
    count: int


def confront(root: Path = RACINE) -> Confrontation:
    reported = swallows(root)
    written = waivers(root)
    return Confrontation(
        silent={
            site: code
            for site, code in reported.items()
            if site not in written or code not in written[site].codes
        },
        useless=frozenset(site for site in written if site not in reported),
        unexplained=frozenset(site for site, waiver in written.items() if not waiver.reason),
        count=len(written),
    )


@cache
def repository_confrontation() -> Confrontation:
    return confront(RACINE)


def swallowing_function(rule: str, waiver: str = "") -> str:
    """A function clean for every rule of the repository, whose `except` swallows by `pass`
    (S110) or `continue` (S112), with `waiver` as its comment."""
    comment = f"  {waiver}" if waiver else ""
    if rule == "S110":
        return (
            "def sample(value: int) -> None:\n"
            "    try:\n"
            "        print(value)\n"
            f"    except Exception:{comment}\n"
            "        pass\n"
        )
    return (
        "def sample(values: list[int]) -> None:\n"
        "    for value in values:\n"
        "        try:\n"
        "            print(value)\n"
        f"        except Exception:{comment}\n"
        "            continue\n"
    )


#: The line of the `except` in each sample.
EXCEPT_LINE = {"S110": 4, "S112": 5}


# ─────────────────────────────────────────────────────────────────────────────────────────────────
# 1. The lint sees the swallow
# ─────────────────────────────────────────────────────────────────────────────────────────────────


class TestLintSeesTheSwallow:
    """A new swallow fails `ruff check` under every root of the code, by the repository config."""

    @pytest.mark.parametrize("rule", sorted(RULES))
    @pytest.mark.parametrize("code_root", RACINES_DU_CODE)
    def test_a_new_swallow_fails_and_its_named_twin_passes(self, code_root: str, rule: str) -> None:
        """The faulty sample, posed under the root by `--stdin-filename`, goes through the
        repository's configuration (selection, `per-file-ignores`) as under `ruff check .`. It
        fails, and its rule is the only reason. Its twin that names the waiver and says why
        passes."""
        path = f"{code_root}/_sample_{rule.lower()}.py"
        red = ruff(
            "check",
            "--no-cache",
            "--output-format",
            "json",
            "--stdin-filename",
            path,
            "-",
            entree=swallowing_function(rule),
        )
        assert red.returncode == 1, red.stderr
        reported = [(d["code"], d["location"]["row"]) for d in json.loads(red.stdout)]
        assert reported == [(rule, EXCEPT_LINE[rule])]
        twin = swallowing_function(rule, f"# noqa: {rule} — the sample says why")
        green = ruff("check", "--no-cache", "--stdin-filename", path, "-", entree=twin)
        assert green.returncode == 0, green.stdout + green.stderr


# ─────────────────────────────────────────────────────────────────────────────────────────────────
# 2. Each waiver serves, and says why
# ─────────────────────────────────────────────────────────────────────────────────────────────────


def _write(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        (root / name).write_text(content, encoding="utf-8")


class TestEachWaiverServesAndSaysWhy:
    """The S110/S112 waivers of the repository are exactly its swallows, and each one says why."""

    def test_each_swallow_carries_its_waiver_and_each_waiver_serves(self) -> None:
        confrontation = repository_confrontation()
        assert confrontation.count > 0, "the guard found no waiver: it judged nothing"
        silent = sorted(confrontation.silent.items())
        assert not silent, (
            "Swallowed exceptions without a waiver naming their rule on the line of the except:\n"
            + "\n".join(f"  {site} — {code} ({RULES[code]})" for site, code in silent)
            + "\nSay the failure (a log line, a named fallback). A waiver kept on purpose names "
            "the rule and its reason, and raises the count (#1773)."
        )
        assert not confrontation.useless, (
            "S110/S112 waivers without a swallow:\n"
            + "\n".join(f"  {site}" for site in sorted(confrontation.useless))
            + "\nThe swallow is gone: remove its waiver, then record the decrease in "
            "SWALLOW_WAIVERS_SHIPPED (tests/test_swallowed_exceptions.py)."
        )

    def test_each_waiver_says_why(self) -> None:
        unexplained = sorted(repository_confrontation().unexplained)
        assert not unexplained, (
            "S110/S112 waivers without a reason after their codes:\n"
            + "\n".join(f"  {site}" for site in unexplained)
            + "\nWrite why the exception is swallowed, on the same line, after the codes."
        )

    def test_the_confrontation_sees_each_fault(self, tmp_path: Path) -> None:
        """One fault per file. Three ways to silence a swallow without naming it: the anonymous
        `noqa`, the file exemption, and a `per-file-ignores` in `pyproject.toml`. A waiver naming
        the other rule. A waiver without reason, a useless waiver. And two witnesses that are not
        faults: the waiver naming its rule among other codes, and the string that quotes one."""
        named = "# noqa: BLE001, S110 — the observer never breaks the observed"
        _write(
            tmp_path,
            {
                "pyproject.toml": (
                    "[tool.ruff.lint]\n"
                    'select = ["S110", "S112"]\n'
                    'per-file-ignores = {"setting.py" = ["S110"]}\n'
                ),
                "silent.py": swallowing_function("S110"),
                "anonymous.py": swallowing_function("S110", "# noqa"),
                "exempt.py": "# ruff: noqa: S110\n" + swallowing_function("S110"),
                "setting.py": swallowing_function("S110"),
                "other_rule.py": swallowing_function("S112", "# noqa: S110 — wrong rule"),
                "no_reason.py": swallowing_function("S110", "# noqa: S110"),
                "useless.py": "def simple() -> int:  # noqa: S110 — nothing to swallow\n"
                "    return 1\n",
                "named.py": swallowing_function("S110", named),
                "quoted.py": '"""A waiver is written `# noqa: S110 — why` on the except."""\n',
            },
        )
        confrontation = confront(tmp_path)
        assert confrontation.silent == {
            Site("silent.py", 4): "S110",
            Site("anonymous.py", 4): "S110",
            Site("exempt.py", 5): "S110",
            Site("setting.py", 4): "S110",
            Site("other_rule.py", 5): "S112",
        }
        assert confrontation.useless == {Site("useless.py", 1)}
        assert confrontation.unexplained == {Site("no_reason.py", 4)}
        assert confrontation.count == 4

    @pytest.mark.parametrize(
        ("comment", "expected"),
        [
            ("# noqa: BLE001, S110 — never breaks", ({"BLE001", "S110"}, "never breaks")),
            ("# noqa: BLE001, S112 - a dash", ({"BLE001", "S112"}, "a dash")),
            ("# noqa: S110", ({"S110"}, "")),
            ("# noqa: BLE001 — another rule", None),
            ("# noqa", None),
        ],
    )
    def test_a_waiver_is_read_with_its_reason(
        self, comment: str, expected: tuple[set[str], str] | None
    ) -> None:
        waiver = parse_waiver(comment)
        if expected is None:
            assert waiver is None
        else:
            assert waiver == Waiver(frozenset(expected[0]), expected[1])


# ─────────────────────────────────────────────────────────────────────────────────────────────────
# 3. The count does not rise
# ─────────────────────────────────────────────────────────────────────────────────────────────────


class TestTheCountDoesNotRise:
    """The number of S110/S112 waivers is a ratchet, on the registry `SWALLOW_WAIVERS_SHIPPED`."""

    def test_the_count_follows_the_registry(self) -> None:
        """The first line is the survey of #1773, pinned: rewriting it would let a rise pass."""
        assert SWALLOW_WAIVERS_SHIPPED[:1] == (("#1773", 7),)
        verifier_cliquet(repository_confrontation().count, SWALLOW_WAIVERS_SHIPPED, SWALLOW_RATCHET)

    def test_one_more_waiver_fails(self) -> None:
        _, last = SWALLOW_WAIVERS_SHIPPED[-1]
        with pytest.raises(CliquetRemonte) as raised:
            verifier_cliquet(last + 1, SWALLOW_WAIVERS_SHIPPED, SWALLOW_RATCHET)
        assert f"{last + 1} waivers, au-dessus des {last} shipped" in str(raised.value)

    def test_raising_the_registry_fails(self) -> None:
        _, last = SWALLOW_WAIVERS_SHIPPED[-1]
        for survey in (last + 1, last):
            registry = (*SWALLOW_WAIVERS_SHIPPED, ("#9999", survey))
            with pytest.raises(CliquetRemonte, match="#9999 pose"):
                verifier_cliquet(survey, registry, SWALLOW_RATCHET)

    def test_a_decrease_is_recorded(self) -> None:
        _, last = SWALLOW_WAIVERS_SHIPPED[-1]
        lower = last - 1
        verifier_cliquet(lower, (*SWALLOW_WAIVERS_SHIPPED, ("#9999", lower)), SWALLOW_RATCHET)
        with pytest.raises(CliquetRemonte, match="sans sa ligne"):
            verifier_cliquet(lower, SWALLOW_WAIVERS_SHIPPED, SWALLOW_RATCHET)
