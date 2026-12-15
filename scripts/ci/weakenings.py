"""Name every weakening of the safety net that a diff brings, without blocking it (#1775).

A diff can satisfy a check by loosening the check: a test removed from a guarded suite, a
`skip`/`xfail`/`.only` added, a `# noqa` or `# type: ignore` added, a lint or typing key relaxed.
This script lists each of them, with `path:line`, for the diff between a base and the working tree
(uncommitted work included: it is what the push will carry). It never fails a build: the decision
stays human ("les mécanismes disent, la décision reste humaine"). The pattern comes from the
`loop-design-check` skill of ECC (Everything Claude Code), failure mode 3, which BLOCKS it by a
hook; here it is only named. ECC is not installed.

Callers: `scripts/ci/local.sh` prints the plain list before its verdict, and
`lib.sh criteres-note` appends the `--markdown` table to the closing report of the ticket.

How a weakening is recognised, without reading any prose:

* tests: the test functions of a file, read by `ast` in the base and in the working tree (pytest
  conventions: `test*` functions, `Test*` classes). A name gone from a file and added to none of the
  changed files is a removed test; one that moved elsewhere is not. JS/TS suites are read by the
  call syntax `it("…")` / `test("…")`.
* skips: `pytest.mark.skip`/`skipif`/`xfail`, `pytest.skip()`/`xfail()`/`importorskip()` and the
  `unittest` equivalents, read by `ast` (never inside a string), plus `.skip`/`.only`/`.todo` and
  `xit`/`fit` in JS/TS. A marker counts when its (test, kind) pair outnumbers the base.
* waivers: `noqa`, `type: ignore`, `pyright: ignore`, `pragma: no cover` and `mypy:` directives in
  Python COMMENT tokens (`tokenize`, never inside a string), `eslint-disable`, `@ts-ignore`,
  `@ts-expect-error`, `@ts-nocheck` and coverage ignores in JS/TS, `shellcheck disable=` in shell.
  A waiver counts when its (marker, code) pair is more frequent than in the base. The `noqa` codes
  that a ratchet already counts are left out, so they are not counted twice.
* configuration: the `[tool.ruff]`, `[tool.mypy]`, `[tool.coverage]` and `[tool.pytest]` tables of
  `pyproject.toml` and the `tsconfig*.json` files are compared as data, key by key. The direction of
  a change is read from the documented meaning of the key (a rule removed from `select`, an entry
  added to `ignore`, `strict` turned off, a `max-*` raised, a `fail_under` lowered). A change whose
  direction is not known is still named, as "sens non classé": a signal too many is cheaper than a
  loosening missed. ESLint configuration files (JavaScript, not data) and the CI workflows are read
  by line.

Known limits, said rather than hidden: a parametrize case removed is not seen (the test name
stays); a waiver moved inside a file is not one (the count is unchanged); JS/TS and shell markers
are matched by line, so a marker quoted inside a string counts.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import io
import json
import re
import subprocess
import sys
import tokenize
import tomllib
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

# --- What is reported -----------------------------------------------------------------------------

KIND_TEST_REMOVED = "test retiré"
KIND_TEST_DISABLED = "test désactivé"
KIND_WAIVER = "dérogation ajoutée"
KIND_RELAXED = "contrôle relâché"
KIND_CHANGED = "contrôle modifié"

#: The `noqa` codes that a ratchet already counts, with the suite that counts them. The ticket asks
#: not to count them twice (#1775): a new one already turns that suite red.
RATCHETED_NOQA = {
    "C901": "tests/test_complexite.py",
    "S110": "tests/test_swallowed_exceptions.py",
    "S112": "tests/test_swallowed_exceptions.py",
}


@dataclass(frozen=True, order=True)
class Weakening:
    """One weakening of the net: where it is, and what it is."""

    path: str
    line: int
    kind: str
    detail: str
    #: True when `line` reads in the BASE version (a removed test has no line in the new one).
    before: bool = False

    def where(self) -> str:
        return f"{self.path}:{self.line}" + (" (avant)" if self.before else "")


# --- Reading the diff -----------------------------------------------------------------------------


class GitError(RuntimeError):
    """git could not answer: no base, not a repository."""


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f"git {' '.join(args)} a échoué")
    return result.stdout


def default_base(root: Path) -> str:
    return git(root, "merge-base", "origin/main", "HEAD").strip()


def changed_paths(root: Path, base: str, head: str | None = None) -> list[str]:
    """The paths changed from `base` to `head`; without `head`, to the working tree, uncommitted
    and untracked work included."""
    if head is not None:
        return sorted(
            path.strip()
            for path in git(
                root, "diff", "--no-renames", "--name-only", base, head, "--"
            ).splitlines()
            if path.strip()
        )
    tracked = git(root, "diff", "--no-renames", "--name-only", base, "--").splitlines()
    untracked = git(root, "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({path.strip() for path in (*tracked, *untracked) if path.strip()})


def revision_text(root: Path, revision: str, path: str) -> str | None:
    try:
        return git(root, "show", f"{revision}:{path}")
    except GitError:
        return None


def head_text(root: Path, path: str, head: str | None = None) -> str | None:
    if head is not None:
        return revision_text(root, head, path)
    target = root / path
    if not target.is_file():
        return None
    return target.read_text(encoding="utf-8", errors="replace")


def added_lines(before: str | None, after: str | None) -> set[int]:
    """The 1-based line numbers of `after` that are new or changed compared with `before`."""
    old = (before or "").splitlines()
    new = (after or "").splitlines()
    lines: set[int] = set()
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "insert"):
            lines.update(range(j1 + 1, j2 + 1))
    return lines


def changed_hunks(
    before: str | None, after: str | None
) -> Iterator[tuple[int, list[str], list[str]]]:
    """Each changed hunk: its first line in `after` (1-based), the removed and the added lines."""
    old = (before or "").splitlines()
    new = (after or "").splitlines()
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            yield (min(j1 + 1, max(len(new), 1)), old[i1:i2], new[j1:j2])


def extra_occurrences(
    base: Counter[tuple[str, str]],
    head: list[tuple[tuple[str, str], int]],
    fresh: set[int],
) -> Iterator[tuple[tuple[str, str], int]]:
    """The occurrences of `head` beyond what `base` already had, key by key.

    When a key gains k occurrences, the k reported are taken first among the lines the diff touches:
    the old ones did not move, so the new ones are there.
    """
    by_key: dict[tuple[str, str], list[int]] = {}
    for key, line in head:
        by_key.setdefault(key, []).append(line)
    for key, lines in by_key.items():
        extra = len(lines) - base.get(key, 0)
        if extra <= 0:
            continue
        ranked = sorted(lines, key=lambda line: (line not in fresh, line))
        for line in sorted(ranked[:extra]):
            yield key, line


# --- Python ---------------------------------------------------------------------------------------


def is_python_test_file(path: str) -> bool:
    name = PurePosixPath(path).name
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def is_python_skip_scope(path: str) -> bool:
    return is_python_test_file(path) or PurePosixPath(path).name == "conftest.py"


def python_tests(source: str | None) -> dict[str, int]:
    """`{qualified name: line}` of the test functions pytest would collect from this source."""
    if not source:
        return {}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    found: dict[str, int] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test"
        ):
            found[node.name] = node.lineno
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for member in node.body:
                if isinstance(
                    member, ast.FunctionDef | ast.AsyncFunctionDef
                ) and member.name.startswith("test"):
                    found[f"{node.name}::{member.name}"] = member.lineno
    return found


#: Dotted names that disable or expect the failure of a test.
PYTHON_SKIPS = {
    "pytest.mark.skip": "pytest.mark.skip",
    "pytest.mark.skipif": "pytest.mark.skipif",
    "pytest.mark.xfail": "pytest.mark.xfail",
    "mark.skip": "pytest.mark.skip",
    "mark.skipif": "pytest.mark.skipif",
    "mark.xfail": "pytest.mark.xfail",
    "pytest.skip": "pytest.skip()",
    "pytest.xfail": "pytest.xfail()",
    "pytest.importorskip": "pytest.importorskip()",
    "unittest.skip": "unittest.skip",
    "unittest.skipIf": "unittest.skipIf",
    "unittest.skipUnless": "unittest.skipUnless",
    "unittest.expectedFailure": "unittest.expectedFailure",
    "self.skipTest": "self.skipTest()",
}


def dotted(node: ast.AST) -> str | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def python_skips(source: str | None) -> list[tuple[tuple[str, str], int]]:
    """`((scope, marker), line)` for each skip marker, `scope` being the enclosing def or class."""
    if not source:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    found: list[tuple[tuple[str, str], int]] = []

    def visit(node: ast.AST, scope: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            inner = f"{scope}::{node.name}" if scope != "<module>" else node.name
            for decorator in node.decorator_list:
                visit(decorator, inner)
            for child in node.body:
                visit(child, inner)
            return
        if isinstance(node, ast.Attribute):
            name = dotted(node)
            if name in PYTHON_SKIPS:
                found.append(((scope, PYTHON_SKIPS[name]), node.lineno))
                return
        for child in ast.iter_child_nodes(node):
            visit(child, scope)

    visit(tree, "<module>")
    return found


NOQA = re.compile(
    r"#\s*(?P<file>ruff\s*:\s*)?noqa\b(?:\s*:\s*(?P<codes>[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*))?",
    re.IGNORECASE,
)
TYPE_IGNORE = re.compile(r"#\s*(?P<tool>type|pyright)\s*:\s*ignore(?:\[(?P<codes>[^\]]*)\])?")
NO_COVER = re.compile(r"#\s*pragma\s*:\s*no\s*cover", re.IGNORECASE)
MYPY_DIRECTIVE = re.compile(r"#\s*mypy\s*:\s*(?P<what>[\w-]+)")


def python_comments(source: str | None) -> list[tuple[int, str]]:
    """`(line, text)` of each COMMENT token: a marker quoted in a string is not a comment."""
    if not source:
        return []
    try:
        return [
            (token.start[0], token.string)
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type == tokenize.COMMENT
        ]
    except (tokenize.TokenError, SyntaxError):
        # Unparsable source: fall back to the lines, which may over-count a quoted marker.
        return [(number, line) for number, line in enumerate(source.splitlines(), 1) if "#" in line]


def split_codes(codes: str | None) -> list[str]:
    if not codes:
        return ["*"]
    return [code.strip() for code in re.split(r"[\s,]+", codes) if code.strip()] or ["*"]


def python_waivers(source: str | None) -> list[tuple[tuple[str, str], int]]:
    found: list[tuple[tuple[str, str], int]] = []
    for line, comment in python_comments(source):
        for match in NOQA.finditer(comment):
            marker = "ruff: noqa (fichier entier)" if match.group("file") else "noqa"
            for code in split_codes(match.group("codes")):
                if code.upper() not in RATCHETED_NOQA:
                    found.append(((marker, code.upper()), line))
        for match in TYPE_IGNORE.finditer(comment):
            for code in split_codes(match.group("codes")):
                found.append(((f"{match.group('tool')}: ignore", code), line))
        if NO_COVER.search(comment):
            found.append((("pragma: no cover", "*"), line))
        for match in MYPY_DIRECTIVE.finditer(comment):
            found.append((("mypy:", match.group("what")), line))
    return found


# --- JavaScript / TypeScript and shell ------------------------------------------------------------

JS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
JS_TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
JS_TEST_NAME = re.compile(r"\b(?:it|test)(?:\.\w+)?\s*\(\s*(['\"`])(?P<name>(?:\\.|(?!\1).)*)\1")
JS_SKIP = re.compile(
    r"\b(?P<fn>it|test|describe)\.(?P<mod>skip|only|todo|fails)\b"
    r"|(?<![\w.])(?P<alias>xit|xtest|xdescribe|fit|fdescribe)\s*\("
)
ESLINT_DISABLE = re.compile(
    r"eslint-disable(?P<scope>-next-line|-line)?(?![\w-])(?P<rules>[^\n*]*)"
)
TS_DIRECTIVE = re.compile(r"@ts-(?P<what>ignore|expect-error|nocheck)\b")
JS_NO_COVER = re.compile(r"\b(?P<tool>istanbul|c8|v8)\s+ignore\b")
SHELLCHECK_DISABLE = re.compile(r"#\s*shellcheck\s+disable=(?P<codes>[A-Za-z0-9,\s]+)")


def is_js(path: str) -> bool:
    return path.endswith(JS_SUFFIXES)


def is_js_test_file(path: str) -> bool:
    return bool(JS_TEST.search(path))


def is_shell(path: str, source: str | None) -> bool:
    return path.endswith(".sh") or bool(
        source and source.startswith("#!") and "sh" in source.split("\n", 1)[0]
    )


def js_tests(source: str | None) -> dict[str, int]:
    found: dict[str, int] = {}
    for number, line in enumerate((source or "").splitlines(), 1):
        for match in JS_TEST_NAME.finditer(line):
            found.setdefault(match.group("name"), number)
    return found


def js_skips(source: str | None) -> list[tuple[tuple[str, str], int]]:
    found: list[tuple[tuple[str, str], int]] = []
    for number, line in enumerate((source or "").splitlines(), 1):
        for match in JS_SKIP.finditer(line):
            marker = match.group("alias") or f"{match.group('fn')}.{match.group('mod')}"
            found.append((("", marker), number))
    return found


def eslint_rules(raw: str) -> list[str]:
    rules = raw.split("--", 1)[0]
    names = [rule.strip() for rule in rules.split(",") if rule.strip()]
    return names or ["*"]


def js_waivers(source: str | None) -> list[tuple[tuple[str, str], int]]:
    found: list[tuple[tuple[str, str], int]] = []
    for number, line in enumerate((source or "").splitlines(), 1):
        for match in ESLINT_DISABLE.finditer(line):
            marker = "eslint-disable" + (match.group("scope") or "")
            for rule in eslint_rules(match.group("rules")):
                found.append(((marker, rule), number))
        for match in TS_DIRECTIVE.finditer(line):
            found.append(((f"@ts-{match.group('what')}", "*"), number))
        for match in JS_NO_COVER.finditer(line):
            found.append(((f"{match.group('tool')} ignore", "*"), number))
    return found


def shell_waivers(source: str | None) -> list[tuple[tuple[str, str], int]]:
    found: list[tuple[tuple[str, str], int]] = []
    for number, line in enumerate((source or "").splitlines(), 1):
        for match in SHELLCHECK_DISABLE.finditer(line):
            for code in split_codes(match.group("codes")):
                found.append((("shellcheck disable", code), number))
    return found


# --- Configuration --------------------------------------------------------------------------------

#: The `[tool.*]` tables of `pyproject.toml` that configure a check.
PYPROJECT_TABLES = ("ruff", "mypy", "coverage", "pytest")

#: Keys whose entries, when ADDED, check less (normalised: lower case, `-` read as `_`).
ADDING_RELAXES = {
    "ignore",
    "extend_ignore",
    "exclude",
    "extend_exclude",
    "per_file_ignores",
    "extend_per_file_ignores",
    "omit",
    "untyped_calls_exclude",
    "exclude_lines",
    "exclude_also",
    "disable_error_code",
    "norecursedirs",
    "unfixable_rules_ignored",
}
#: Keys whose entries, when REMOVED, check less.
REMOVING_RELAXES = {
    "select",
    "extend_select",
    "testpaths",
    "enable_error_code",
    "python_files",
    "python_functions",
    "python_classes",
    "files",
    "include",
}
#: Booleans that check MORE when true; by prefix as well (`disallow_*`, `warn_*`…).
TRUE_IS_STRICT = {
    "strict",
    "check_untyped_defs",
    "extra_checks",
    "branch",
    "local_partial_types",
    "exactoptionalpropertytypes",
    "forceconsistentcasinginfilenames",
}
TRUE_IS_STRICT_PREFIXES = (
    "disallow_",
    "warn_",
    "strict",
    "no_implicit_",
    "noimplicit",
    "nounused",
    "nofallthrough",
    "nounchecked",
    "nopropertyaccessfromindexsignature",
)
#: Booleans that check LESS when true; by prefix as well (`allow_*`).
TRUE_IS_LOOSE = {
    "ignore_missing_imports",
    "ignore_errors",
    "implicit_optional",
    "implicit_reexport",
    "skiplibcheck",
    "allowunreachablecode",
    "allowunusedlabels",
    "suppressimplicitanyindexerrors",
    "suppressexcesspropertyerrors",
}
TRUE_IS_LOOSE_PREFIXES = ("allow_",)
#: Numbers that check less when RAISED, and when LOWERED.
HIGHER_RELAXES = {"max_complexity", "line_length"}
HIGHER_RELAXES_PREFIXES = ("max_",)
LOWER_RELAXES = {"fail_under"}

Path_ = tuple[str, ...]
ABSENT = object()


def normalise(key: str) -> str:
    return key.lower().replace("-", "_")


def flatten(value: object, prefix: Path_ = ()) -> dict[Path_, object]:
    """`{key path: leaf}` — tables become paths; a list of tables (`[[tool.mypy.overrides]]`) is
    keyed by its `module` entries, so a reordering is not a change."""
    if isinstance(value, dict):
        flat: dict[Path_, object] = {}
        for key, inner in value.items():
            flat.update(flatten(inner, (*prefix, str(key))))
        return flat
    if isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
        flat = {}
        for index, table in enumerate(value):
            modules = table.get("module", f"#{index + 1}")
            rest = {key: inner for key, inner in table.items() if key != "module"}
            for module in modules if isinstance(modules, list) else [modules]:
                flat.update(flatten(rest, (*prefix, str(module))))
        return flat
    return {prefix: value}


def unclassified(name: str, before: object, after: object) -> tuple[str, str]:
    return KIND_CHANGED, f"{name} : {render(before)} → {render(after)} (sens non classé)"


def classify_list(
    name: str, components: set[str], before: object, after: object
) -> Iterator[tuple[str, str]]:
    if any(value is not ABSENT and not isinstance(value, list) for value in (before, after)):
        yield unclassified(name, before, after)
        return
    old = before if isinstance(before, list) else []
    new = after if isinstance(after, list) else []
    if components & ADDING_RELAXES:
        yield from (
            (KIND_RELAXED, f"{name} : {render(item)} ajouté") for item in new if item not in old
        )
    elif components & REMOVING_RELAXES:
        yield from (
            (KIND_RELAXED, f"{name} : {render(item)} retiré") for item in old if item not in new
        )
    else:
        yield unclassified(name, before, after)


def classify_bool(name: str, key: str, before: object, after: object) -> Iterator[tuple[str, str]]:
    strict = key in TRUE_IS_STRICT or key.startswith(TRUE_IS_STRICT_PREFIXES)
    loose = key in TRUE_IS_LOOSE or key.startswith(TRUE_IS_LOOSE_PREFIXES)
    if (strict and after is not True and before is not False) or (loose and after is True):
        yield KIND_RELAXED, f"{name} : {render(before)} → {render(after)}"
    elif not (strict or loose):
        yield unclassified(name, before, after)


def classify_number(
    name: str, key: str, before: object, after: object
) -> Iterator[tuple[str, str]]:
    higher = key in HIGHER_RELAXES or key.startswith(HIGHER_RELAXES_PREFIXES)
    if not higher and key not in LOWER_RELAXES:
        yield unclassified(name, before, after)
        return
    if after is ABSENT or before is ABSENT:
        relaxed = after is ABSENT
    else:
        moved = float(str(after)) - float(str(before))
        relaxed = moved > 0 if higher else moved < 0
    if relaxed:
        yield KIND_RELAXED, f"{name} : {render(before)} → {render(after)}"


def classify(path: Path_, before: object, after: object) -> Iterator[tuple[str, str]]:
    """`(kind, detail)` for a key that changed; nothing when it checks no less."""
    key = normalise(path[-1])
    name = ".".join(path)
    values = (before, after)
    if any(isinstance(value, list) for value in values):
        yield from classify_list(name, {normalise(part) for part in path}, before, after)
    elif any(isinstance(value, bool) for value in values):
        yield from classify_bool(name, key, before, after)
    elif all(isinstance(value, int | float) or value is ABSENT for value in values):
        yield from classify_number(name, key, before, after)
    else:
        yield unclassified(name, before, after)


def render(value: object) -> str:
    if value is ABSENT:
        return "absent"
    return json.dumps(value, ensure_ascii=False)


def locate(text: str | None, path: Path_, detail: str) -> int:
    """The line of a key in its file: each component of its path, searched in order."""
    lines = (text or "").splitlines()
    start = 0
    for part in path:
        for index in range(start, len(lines)):
            if part in lines[index]:
                start = index
                break
    quoted = re.findall(r'"[^"]+"', detail.split(":", 1)[-1])
    for item in quoted[:1]:
        for index in range(start, len(lines)):
            if item in lines[index]:
                return index + 1
    return start + 1 if lines else 1


def compare_tables(
    path: str, before_text: str | None, after_text: str | None, old: dict, new: dict
) -> Iterator[Weakening]:
    flat_old, flat_new = flatten(old), flatten(new)
    for key in sorted(set(flat_old) | set(flat_new)):
        before = flat_old.get(key, ABSENT)
        after = flat_new.get(key, ABSENT)
        if before == after:
            continue
        for kind, detail in classify(key, before, after):
            in_base = after is ABSENT
            text = before_text if in_base else after_text
            yield Weakening(path, locate(text, key, detail), kind, detail, before=in_base)


def pyproject_weakenings(path: str, before: str | None, after: str | None) -> Iterator[Weakening]:
    try:
        old = tomllib.loads(before or "")
        new = tomllib.loads(after or "")
    except tomllib.TOMLDecodeError as error:
        yield Weakening(path, 1, KIND_CHANGED, f"TOML illisible ({error}) : sens non classé")
        return

    def checks(document: dict) -> dict:
        tool = document.get("tool", {})
        return {"tool": {name: tool[name] for name in PYPROJECT_TABLES if name in tool}}

    yield from compare_tables(path, before, after, checks(old), checks(new))


def loose_json(text: str | None) -> dict | None:
    """A `tsconfig.json`, which allows comments and trailing commas."""
    if not text:
        return {}
    for candidate in (
        text,
        re.sub(
            r",(\s*[}\]])", r"\1", re.sub(r"/\*.*?\*/|(?<![:\"])//[^\n]*", "", text, flags=re.S)
        ),
    ):
        try:
            loaded = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        return loaded if isinstance(loaded, dict) else None
    return None


def tsconfig_weakenings(path: str, before: str | None, after: str | None) -> Iterator[Weakening]:
    old, new = loose_json(before), loose_json(after)
    if old is None or new is None:
        yield from unclassified_hunks(path, before, after, "tsconfig illisible")
        return
    keep = ("compilerOptions", "include", "exclude", "files")
    yield from compare_tables(
        path,
        before,
        after,
        {key: old[key] for key in keep if key in old},
        {key: new[key] for key in keep if key in new},
    )


ESLINT_LOOSENING = re.compile(r"""["'](?:off|warn)["']|:\s*[01]\b|\bignores?\b|globalIgnores""")


def eslint_weakenings(path: str, before: str | None, after: str | None) -> Iterator[Weakening]:
    for line, _removed, added in changed_hunks(before, after):
        if any(ESLINT_LOOSENING.search(text) for text in added):
            yield Weakening(
                path, line, KIND_RELAXED, "règle eslint coupée, abaissée ou fichiers ignorés"
            )
        else:
            yield Weakening(
                path, line, KIND_CHANGED, "configuration eslint modifiée (sens non classé)"
            )


def unclassified_hunks(
    path: str, before: str | None, after: str | None, why: str
) -> Iterator[Weakening]:
    hunks = list(changed_hunks(before, after))
    if hunks:
        yield Weakening(path, hunks[0][0], KIND_CHANGED, f"{why} (sens non classé)")


COV_FAIL_UNDER = re.compile(r"--cov-fail-under[= ](\d+(?:\.\d+)?)")
SHELLCHECK_SEVERITY = re.compile(r"--severity[= ](error|warning|info|style)")
SEVERITY_ORDER = {"style": 0, "info": 1, "warning": 2, "error": 3}
CONTINUE_ON_ERROR = re.compile(r"continue-on-error\s*:\s*true")
SILENCED = re.compile(r"\|\|\s*true\b")


def workflow_weakenings(path: str, before: str | None, after: str | None) -> Iterator[Weakening]:
    old_lines, new_lines = (before or "").splitlines(), (after or "").splitlines()
    fresh = added_lines(before, after)

    def values(lines: list[str], pattern: re.Pattern[str]) -> list[tuple[int, str]]:
        return [
            (number, match.group(1))
            for number, line in enumerate(lines, 1)
            for match in pattern.finditer(line)
        ]

    old_cov = [float(value) for _n, value in values(old_lines, COV_FAIL_UNDER)]
    for number, value in values(new_lines, COV_FAIL_UNDER):
        if old_cov and float(value) < min(old_cov):
            yield Weakening(
                path, number, KIND_RELAXED, f"--cov-fail-under : {min(old_cov):g} → {value}"
            )
    old_severity = [SEVERITY_ORDER[value] for _n, value in values(old_lines, SHELLCHECK_SEVERITY)]
    for number, value in values(new_lines, SHELLCHECK_SEVERITY):
        if old_severity and SEVERITY_ORDER[value] > max(old_severity):
            yield Weakening(path, number, KIND_RELAXED, f"shellcheck --severity : relevé à {value}")
    for pattern, label in (
        (CONTINUE_ON_ERROR, "continue-on-error: true"),
        (SILENCED, "échec rendu muet (|| true)"),
    ):
        base = Counter({("", label): sum(len(pattern.findall(line)) for line in old_lines)})
        head = [
            (("", label), number)
            for number, line in enumerate(new_lines, 1)
            for _ in pattern.findall(line)
        ]
        for _key, number in extra_occurrences(base, head, fresh):
            yield Weakening(path, number, KIND_RELAXED, label)


#: Configuration files that are not read as data: any change is named, direction unknown.
OTHER_CHECK_CONFIGS = re.compile(
    r"(^|/)(ruff\.toml|\.ruff\.toml|mypy\.ini|\.mypy\.ini|setup\.cfg|tox\.ini|pytest\.ini|"
    r"\.coveragerc|\.flake8|\.pylintrc|\.shellcheckrc|(vitest|jest)\.config\.[cm]?[jt]s)$"
)
ESLINT_CONFIG = re.compile(r"(^|/)(eslint\.config\.[cm]?[jt]s|\.eslintrc(\.\w+)?)$")
TSCONFIG = re.compile(r"(^|/)tsconfig(\.[\w-]+)?\.json$")
WORKFLOW = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$")


def config_weakenings(path: str, before: str | None, after: str | None) -> Iterator[Weakening]:
    if path == "pyproject.toml" or path.endswith("/pyproject.toml"):
        yield from pyproject_weakenings(path, before, after)
    elif TSCONFIG.search(path):
        yield from tsconfig_weakenings(path, before, after)
    elif ESLINT_CONFIG.search(path):
        yield from eslint_weakenings(path, before, after)
    elif WORKFLOW.search(path):
        yield from workflow_weakenings(path, before, after)
    elif OTHER_CHECK_CONFIGS.search(path):
        yield from unclassified_hunks(path, before, after, "configuration d'un contrôle modifiée")


# --- The whole diff -------------------------------------------------------------------------------


def counted(items: Iterable[tuple[tuple[str, str], int]]) -> Counter[tuple[str, str]]:
    return Counter(key for key, _line in items)


Marker = tuple[tuple[str, str], int]


@dataclass
class FileReading:
    """What one file of the diff says: its weakenings, the tests it loses and gains, and the
    markers it gains and loses, which are balanced across the whole diff."""

    found: list[Weakening] = field(default_factory=list)
    removed_tests: list[tuple[str, str, int]] = field(default_factory=list)
    added_tests: set[str] = field(default_factory=set)
    gained: list[tuple[tuple[str, ...], Weakening]] = field(default_factory=list)
    lost: Counter[tuple[str, ...]] = field(default_factory=Counter)
    #: The diff deletes the file, or creates it.
    deleted: bool = False
    created: bool = False


def read_markers(
    reading: FileReading,
    path: str,
    kind: str,
    before: list[Marker],
    after: list[Marker],
    fresh: set[int],
) -> None:
    """A skip is keyed `(scope, marker)`, a waiver `(marker, code)`; both are said the same way.

    Across files, a skip balances on its marker alone (a test renamed keeps its skip) and a waiver
    on `(marker, code)`: what one file gains and another loses moved, it was not added.
    """

    def balance(key: tuple[str, str]) -> tuple[str, ...]:
        return (kind, key[1]) if kind == KIND_TEST_DISABLED else (kind, *key)

    for (first, second), line in extra_occurrences(counted(before), after, fresh):
        if kind == KIND_TEST_DISABLED:
            detail = second + (f" ({first})" if first and first != "<module>" else "")
        else:
            detail = first if second == "*" else f"{first} {second}"
        reading.gained.append((balance((first, second)), Weakening(path, line, kind, detail)))
    old, new = counted(before), counted(after)
    for key, count in old.items():
        if count > new.get(key, 0):
            reading.lost[balance(key)] += count - new.get(key, 0)


def test_changes(
    path: str, old_tests: dict[str, int], new_tests: dict[str, int], reading: FileReading
) -> None:
    reading.removed_tests += [
        (path, name, line) for name, line in old_tests.items() if name not in new_tests
    ]
    reading.added_tests |= {name.split("::")[-1] for name in new_tests if name not in old_tests}


def read_python(path: str, before: str | None, after: str | None, reading: FileReading) -> None:
    fresh = added_lines(before, after)
    if is_python_test_file(path):
        test_changes(path, python_tests(before), python_tests(after), reading)
    if is_python_skip_scope(path):
        read_markers(
            reading, path, KIND_TEST_DISABLED, python_skips(before), python_skips(after), fresh
        )
    read_markers(reading, path, KIND_WAIVER, python_waivers(before), python_waivers(after), fresh)


def read_js(path: str, before: str | None, after: str | None, reading: FileReading) -> None:
    fresh = added_lines(before, after)
    if is_js_test_file(path):
        test_changes(path, js_tests(before), js_tests(after), reading)
        read_markers(reading, path, KIND_TEST_DISABLED, js_skips(before), js_skips(after), fresh)
    if not ESLINT_CONFIG.search(path):
        read_markers(reading, path, KIND_WAIVER, js_waivers(before), js_waivers(after), fresh)


def read_file(path: str, before: str | None, after: str | None) -> FileReading:
    reading = FileReading(deleted=after is None, created=before is None)
    if path.endswith(".py"):
        read_python(path, before, after, reading)
    elif is_js(path):
        read_js(path, before, after, reading)
    elif is_shell(path, after or before):
        fresh = added_lines(before, after)
        read_markers(reading, path, KIND_WAIVER, shell_waivers(before), shell_waivers(after), fresh)
    reading.found += config_weakenings(path, before, after)
    return reading


def balanced(readings: list[FileReading]) -> list[Weakening]:
    """The markers gained, less those another file of the diff lost: a move adds nothing."""
    lost: Counter[tuple[str, ...]] = sum((reading.lost for reading in readings), Counter())
    kept: list[Weakening] = []
    for key, item in sorted(
        (pair for reading in readings for pair in reading.gained), key=lambda pair: pair[1]
    ):
        if lost[key] > 0:
            lost[key] -= 1
            continue
        kept.append(item)
    return kept


def removed_tests(readings: list[FileReading]) -> list[Weakening]:
    """The test names the diff makes disappear, file by file.

    A test that moved to another file of the diff is not removed: its name is matched there. A test
    RENAMED is not matched without reading prose, and the English translation of a package renames
    every test of its suites, in place or in new files. So each file is balanced on its own: when
    it loses more test names than it gains, each lost name is said, it is the weakening this list is
    for; when it gains as many as it loses, one line says so, to be checked, rather than hundreds
    nobody reads. A deleted file is balanced against the names of the files the diff creates.
    """
    added = set().union(*(reading.added_tests for reading in readings))
    removed = {
        name.split("::")[-1] for reading in readings for _p, name, _l in reading.removed_tests
    }
    created = set().union(*(reading.added_tests for reading in readings if reading.created))
    found: list[Weakening] = []
    for reading in readings:
        gone = [item for item in reading.removed_tests if item[1].split("::")[-1] not in added]
        if not gone:
            continue
        pool = len((created if reading.deleted else reading.added_tests) - removed)
        if len(gone) > pool:
            found += [
                Weakening(path, line, KIND_TEST_REMOVED, name, True) for path, name, line in gone
            ]
            continue
        path, name, line = min(gone, key=lambda item: item[2])
        where = "avec leur fichier" if reading.deleted else "de ce fichier"
        detail = (
            f"{len(gone)} nom(s) de test disparu(s) {where}, {pool} apparu(s) : renommage ou "
            f"remplacement, à vérifier (dont {name})"
        )
        found.append(Weakening(path, line, KIND_TEST_REMOVED, detail, before=True))
    return found


def weakenings(root: Path, base: str, head: str | None = None) -> list[Weakening]:
    """Every weakening of the diff from `base` to the working tree, sorted by place."""
    readings = [
        read_file(path, before, after)
        for path in changed_paths(root, base, head)
        for before, after in [(revision_text(root, base, path), head_text(root, path, head))]
        if before is not None or after is not None
    ]
    found = [item for reading in readings for item in reading.found]
    found += balanced(readings)
    found += removed_tests(readings)
    return sorted(set(found))


# --- Rendering ------------------------------------------------------------------------------------


def render_text(items: list[Weakening]) -> str:
    if not items:
        return ""
    width = max(len(item.kind) for item in items)
    lines = [
        "Affaiblissements du diff (#1775) — signalés, jamais bloquants : la décision reste humaine"
    ]
    lines += [f"  · {item.kind:<{width}}  {item.where()} — {item.detail}" for item in items]
    return "\n".join(lines) + "\n"


def render_markdown(items: list[Weakening]) -> str:
    if not items:
        return ""
    lines = [
        "### Affaiblissements du diff",
        "",
        "Relevés par `scripts/ci/weakenings.py` (#1775) : signalés, jamais bloquants.",
        "",
        "| Nature | Où | Quoi |",
        "|---|---|---|",
    ]
    for item in items:
        detail = item.detail.replace("|", "\\|")
        lines.append(f"| {item.kind} | `{item.where()}` | {detail} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--base", help="révision de base (défaut : merge-base origin/main HEAD)")
    parser.add_argument("--head", help="révision de tête (défaut : l'arbre de travail)")
    parser.add_argument(
        "--root", default=".", help="racine du dépôt (défaut : le répertoire courant)"
    )
    parser.add_argument(
        "--markdown", action="store_true", help="tableau pour le constat de clôture"
    )
    args = parser.parse_args(argv)
    # The callers read UTF-8 (bash, the forge) whatever the console code page of the machine.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(args.root)
    try:
        root = Path(git(root, "rev-parse", "--show-toplevel").strip())
        base = args.base or default_base(root)
        items = weakenings(root, base, args.head)
    except GitError as error:
        print(f"weakenings : {error}", file=sys.stderr)
        return 1
    output = render_markdown(items) if args.markdown else render_text(items)
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
