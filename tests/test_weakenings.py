"""Tests of `scripts/ci/weakenings.py`: every weakening of the net a diff brings is named (#1775).

Each case fabricates a diff in a throwaway repository: a base commit, then the working tree changed
the way a branch would change it. One case, one weakening, and its `path:line` must appear. The
neutral diffs (code changed, a test added, a check tightened, a test moved) must make nothing
appear: a list that cries wolf stops being read.

The two callers are exercised too: `scripts/ci/local.sh` prints the list before its verdict and
never lets it change the verdict, and `lib.sh criteres-note` appends the table to the closing
report, and only when there is something to say.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ci" / "weakenings.py"
GIT = shutil.which("git")
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(GIT is None, reason="git introuvable")


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("weakenings", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["weakenings"] = module
    spec.loader.exec_module(module)
    return module


weakenings = load()


class Repo:
    """A throwaway repository: `base` files committed, then the working tree changed."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def git(self, *args: str) -> str:
        assert GIT is not None
        return subprocess.run(  # noqa: S603
            [GIT, "-c", "core.hooksPath=", *args],
            cwd=str(self.root),
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def write(self, files: dict[str, str | None]) -> None:
        for path, text in files.items():
            target = self.root / path
            if text is None:
                target.unlink()
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")

    def found(self) -> list[tuple[str, str, str]]:
        """`(kind, where, detail)` of each weakening, against the base commit."""
        return [
            (item.kind, item.where(), item.detail)
            for item in weakenings.weakenings(self.root, "base")
        ]


@pytest.fixture
def repo(tmp_path: Path):
    def make(base: dict[str, str], after: dict[str, str | None]) -> Repo:
        root = tmp_path / "repo"
        root.mkdir()
        made = Repo(root)
        made.git("init", "--quiet", "--initial-branch=main")
        made.git("config", "user.email", "test@maestro.invalid")
        made.git("config", "user.name", "Maestro Test")
        made.write({"README.md": "base\n", **base})
        made.git("add", "-A")
        made.git("commit", "--quiet", "-m", "base")
        made.git("tag", "base")
        made.write(after)
        return made

    return make


TESTS = """\
import pytest


def test_one():
    assert True


class TestGroup:
    def test_two(self):
        assert True
"""

PYPROJECT = """\
[project]
name = "demo"

[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "S110"]

[tool.ruff.lint.mccabe]
max-complexity = 10

[tool.mypy]
strict = true

[[tool.mypy.overrides]]
module = ["celery.*"]
ignore_missing_imports = true

[tool.coverage.report]
fail_under = 90
"""


# --- Tests removed --------------------------------------------------------------------------------


def test_a_removed_test_is_named_at_its_line_in_the_base(repo) -> None:
    made = repo(
        {"tests/test_a.py": TESTS},
        {"tests/test_a.py": TESTS.replace("def test_one", "def helper_one")},
    )
    assert made.found() == [("test retiré", "tests/test_a.py:4 (avant)", "test_one")]


def test_a_method_of_a_test_class_is_named_with_its_class(repo) -> None:
    without = TESTS.replace("    def test_two(self):\n        assert True\n", "    pass\n")
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": without})
    assert made.found() == [("test retiré", "tests/test_a.py:9 (avant)", "TestGroup::test_two")]


def test_a_deleted_suite_names_each_of_its_tests(repo) -> None:
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": None})
    assert [where for _kind, where, _detail in made.found()] == [
        "tests/test_a.py:4 (avant)",
        "tests/test_a.py:9 (avant)",
    ]


def test_a_test_moved_to_another_file_of_the_diff_is_not_removed(repo) -> None:
    made = repo(
        {"tests/test_a.py": TESTS},
        {"tests/test_a.py": None, "tests/test_b.py": TESTS},
    )
    assert made.found() == []


def test_a_removed_vitest_case_is_named(repo) -> None:
    suite = 'it("renders", () => {});\nit("clicks", () => {});\n'
    made = repo(
        {"apps/web/tests/x.test.tsx": suite},
        {"apps/web/tests/x.test.tsx": 'it("renders", () => {});\n'},
    )
    assert made.found() == [("test retiré", "apps/web/tests/x.test.tsx:2 (avant)", "clicks")]


# --- Tests disabled -------------------------------------------------------------------------------


def test_a_skip_decorator_added_is_named_with_its_test(repo) -> None:
    skipped = TESTS.replace("def test_one", '@pytest.mark.skip(reason="later")\ndef test_one')
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": skipped})
    assert made.found() == [("test désactivé", "tests/test_a.py:4", "pytest.mark.skip (test_one)")]


@pytest.mark.parametrize(
    ("line", "marker"),
    [
        ("    pytest.skip('flaky')\n", "pytest.skip()"),
        ("    pytest.xfail('known')\n", "pytest.xfail()"),
        ("    pytest.importorskip('numpy')\n", "pytest.importorskip()"),
    ],
)
def test_a_skip_call_added_is_named(repo, line: str, marker: str) -> None:
    skipped = TESTS.replace("def test_one():\n", "def test_one():\n" + line)
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": skipped})
    assert made.found() == [("test désactivé", "tests/test_a.py:5", f"{marker} (test_one)")]


def test_a_module_wide_skip_in_conftest_is_named(repo) -> None:
    made = repo(
        {"tests/conftest.py": "import pytest\n"},
        {"tests/conftest.py": "import pytest\n\npytestmark = pytest.mark.xfail\n"},
    )
    assert made.found() == [("test désactivé", "tests/conftest.py:3", "pytest.mark.xfail")]


def test_a_skip_written_in_a_string_is_not_a_skip(repo) -> None:
    quoted = TESTS.replace("assert True\n\n\nclass", 'assert "pytest.mark.skip" != ""\n\n\nclass')
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": quoted})
    assert made.found() == []


@pytest.mark.parametrize(
    ("block", "call"),
    [("it", "it.skip"), ("it", "it.only"), ("test", "test.todo"), ("describe", "describe.skip")],
)
def test_a_vitest_skip_or_focus_is_named(repo, block: str, call: str) -> None:
    made = repo(
        {"apps/web/tests/x.test.ts": f'{block}("renders", () => {{}});\n'},
        {"apps/web/tests/x.test.ts": f'{call}("renders", () => {{}});\n'},
    )
    assert made.found() == [("test désactivé", "apps/web/tests/x.test.ts:1", call)]


# --- Waivers --------------------------------------------------------------------------------------


def test_a_noqa_added_is_named_with_its_code(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "x = 1\ny = 2  # noqa: E501\n"})
    assert made.found() == [("dérogation ajoutée", "maestro/a.py:2", "noqa E501")]


def test_a_code_added_to_an_existing_noqa_counts_alone(repo) -> None:
    made = repo(
        {"maestro/a.py": "x = 1  # noqa: BLE001 - why\n"},
        {"maestro/a.py": "x = 1  # noqa: BLE001, E501 - why\n"},
    )
    assert made.found() == [("dérogation ajoutée", "maestro/a.py:1", "noqa E501")]


def test_a_noqa_counted_by_a_ratchet_is_not_counted_twice(repo) -> None:
    made = repo(
        {"maestro/a.py": "def f():\n    pass\n"},
        {
            "maestro/a.py": (
                "def f():  # noqa: C901\n    try:\n        pass\n"
                "    except Exception:  # noqa: S110\n        pass\n"
            )
        },
    )
    assert made.found() == []


def test_a_noqa_written_in_a_string_is_not_a_waiver(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": 'x = 1\nhint = "# noqa: E501"\n'})
    assert made.found() == []


def test_a_bare_noqa_and_a_file_wide_noqa_are_named(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "# ruff: noqa\nx = 1  # noqa\n"})
    assert made.found() == [
        ("dérogation ajoutée", "maestro/a.py:1", "ruff: noqa (fichier entier)"),
        ("dérogation ajoutée", "maestro/a.py:2", "noqa"),
    ]


@pytest.mark.parametrize(
    ("comment", "detail"),
    [
        ("# type: ignore[arg-type]", "type: ignore arg-type"),
        ("# type: ignore", "type: ignore"),
        ("# pyright: ignore", "pyright: ignore"),
        ("# pragma: no cover", "pragma: no cover"),
    ],
)
def test_a_typing_or_coverage_waiver_added_is_named(repo, comment: str, detail: str) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": f"x = 1\ny = 2  {comment}\n"})
    assert made.found() == [("dérogation ajoutée", "maestro/a.py:2", detail)]


def test_a_waiver_moved_to_another_file_is_not_a_new_one(repo) -> None:
    """A module renamed (the English translation of a package) carries its waivers along."""
    made = repo(
        {"maestro/ancien.py": "x = 1  # pragma: no cover\ny = 2  # noqa: BLE001\n"},
        {
            "maestro/ancien.py": None,
            "maestro/new.py": "x = 1  # pragma: no cover\ny = 2  # noqa: BLE001\n",
        },
    )
    assert made.found() == []


def test_a_waiver_moved_and_another_added_names_only_the_added_one(repo) -> None:
    made = repo(
        {"maestro/ancien.py": "x = 1  # noqa: E501\n"},
        {"maestro/ancien.py": None, "maestro/new.py": "x = 1  # noqa: E501\ny = 2  # noqa: E501\n"},
    )
    assert len(made.found()) == 1


def test_a_skip_kept_by_a_renamed_test_is_not_a_new_one(repo) -> None:
    skipped = TESTS.replace("def test_one", "@pytest.mark.skip\ndef test_one")
    made = repo(
        {"tests/test_a.py": skipped},
        {"tests/test_a.py": None, "tests/test_b.py": skipped.replace("test_one", "test_first")},
    )
    assert [kind for kind, _where, _detail in made.found()] == ["test retiré"]


def test_a_translated_suite_is_said_once_not_test_by_test(repo) -> None:
    """Every name changes, the count does not: one line to check, not a line per test."""
    translated = TESTS.replace("test_one", "test_first").replace("test_two", "test_second")
    made = repo(
        {"tests/test_un.py": TESTS}, {"tests/test_un.py": None, "tests/test_one.py": translated}
    )
    assert made.found() == [
        (
            "test retiré",
            "tests/test_un.py:4 (avant)",
            "2 nom(s) de test disparu(s) avec leur fichier, 2 apparu(s) : renommage ou "
            "remplacement, "
            "à vérifier (dont test_one)",
        )
    ]


def test_a_test_taken_out_of_a_kept_suite_is_named_even_if_others_appear(repo) -> None:
    """The weakening this list is for: a test taken out of a suite the diff keeps."""
    made = repo(
        {"tests/test_a.py": TESTS},
        {
            "tests/test_a.py": TESTS.replace("def test_one", "def helper_one"),
            "tests/test_b.py": "def test_new():\n    assert True\n",
        },
    )
    assert made.found() == [("test retiré", "tests/test_a.py:4 (avant)", "test_one")]


def test_a_suite_translated_in_place_is_said_once(repo) -> None:
    translated = TESTS.replace("test_one", "test_first").replace("test_two", "test_second")
    made = repo({"tests/test_a.py": TESTS}, {"tests/test_a.py": translated})
    assert [(where, detail.split(" :")[0]) for _kind, where, detail in made.found()] == [
        ("tests/test_a.py:4 (avant)", "2 nom(s) de test disparu(s) de ce fichier, 2 apparu(s)")
    ]


def test_a_rename_that_loses_tests_names_each_one(repo) -> None:
    fewer = TESTS.replace("test_one", "test_first").replace(
        "    def test_two(self):\n        assert True\n", "    pass\n"
    )
    made = repo({"tests/test_un.py": TESTS}, {"tests/test_un.py": None, "tests/test_one.py": fewer})
    assert [detail for _kind, _where, detail in made.found()] == ["test_one", "TestGroup::test_two"]


def test_a_waiver_moved_inside_its_file_is_not_a_new_one(repo) -> None:
    made = repo(
        {"maestro/a.py": "x = 1  # noqa: E501\ny = 2\n"},
        {"maestro/a.py": "x = 1\ny = 2  # noqa: E501\n"},
    )
    assert made.found() == []


@pytest.mark.parametrize(
    ("line", "detail"),
    [
        ("// eslint-disable-next-line no-console", "eslint-disable-next-line no-console"),
        ("/* eslint-disable */", "eslint-disable"),
        ("// @ts-ignore", "@ts-ignore"),
        ("// @ts-expect-error", "@ts-expect-error"),
        ("/* istanbul ignore next */", "istanbul ignore"),
    ],
)
def test_a_front_waiver_added_is_named(repo, line: str, detail: str) -> None:
    made = repo(
        {"apps/web/lib/a.ts": "export const x = 1;\n"},
        {"apps/web/lib/a.ts": f"{line}\nexport const x = 1;\n"},
    )
    assert made.found() == [("dérogation ajoutée", "apps/web/lib/a.ts:1", detail)]


def test_a_shellcheck_waiver_added_is_named(repo) -> None:
    made = repo(
        {"scripts/a.sh": "#!/usr/bin/env bash\necho $1\n"},
        {"scripts/a.sh": "#!/usr/bin/env bash\n# shellcheck disable=SC2086\necho $1\n"},
    )
    assert made.found() == [("dérogation ajoutée", "scripts/a.sh:2", "shellcheck disable SC2086")]


# --- Configuration relaxed ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("old", "new", "where", "detail"),
    [
        (
            'select = ["E", "F", "S110"]',
            'select = ["E", "F"]',
            "pyproject.toml:8",
            'tool.ruff.lint.select : "S110" retiré',
        ),
        (
            "max-complexity = 10",
            "max-complexity = 15",
            "pyproject.toml:11",
            "tool.ruff.lint.mccabe.max-complexity : 10 → 15",
        ),
        ("strict = true", "strict = false", "pyproject.toml:14", "tool.mypy.strict : true → false"),
        (
            "fail_under = 90",
            "fail_under = 80",
            "pyproject.toml:21",
            "tool.coverage.report.fail_under : 90 → 80",
        ),
        (
            'module = ["celery.*"]',
            'module = ["celery.*", "redis.*"]',
            "pyproject.toml:18",
            "tool.mypy.overrides.redis.*.ignore_missing_imports : absent → true",
        ),
    ],
)
def test_a_relaxed_key_of_pyproject_is_named(
    repo, old: str, new: str, where: str, detail: str
) -> None:
    made = repo({"pyproject.toml": PYPROJECT}, {"pyproject.toml": PYPROJECT.replace(old, new)})
    assert made.found() == [("contrôle relâché", where, detail)]


def test_a_rule_ignored_for_some_files_is_named(repo) -> None:
    relaxed = PYPROJECT + '\n[tool.ruff.lint.per-file-ignores]\n"tests/*" = ["E501"]\n'
    made = repo({"pyproject.toml": PYPROJECT}, {"pyproject.toml": relaxed})
    assert made.found() == [
        (
            "contrôle relâché",
            "pyproject.toml:24",
            'tool.ruff.lint.per-file-ignores.tests/* : "E501" ajouté',
        )
    ]


def test_a_key_of_unknown_direction_is_named_as_such(repo) -> None:
    changed = PYPROJECT.replace("[tool.mypy]\n", '[tool.mypy]\nfollow_imports = "silent"\n')
    made = repo({"pyproject.toml": PYPROJECT}, {"pyproject.toml": changed})
    assert made.found() == [
        (
            "contrôle modifié",
            "pyproject.toml:14",
            'tool.mypy.follow_imports : absent → "silent" (sens non classé)',
        )
    ]


def test_strict_typescript_turned_off_is_named(repo) -> None:
    made = repo(
        {"apps/web/tsconfig.json": '{\n  "compilerOptions": {\n    "strict": true\n  }\n}\n'},
        {"apps/web/tsconfig.json": '{\n  "compilerOptions": {\n    "strict": false\n  }\n}\n'},
    )
    assert made.found() == [
        ("contrôle relâché", "apps/web/tsconfig.json:3", "compilerOptions.strict : true → false")
    ]


def test_an_eslint_rule_turned_off_is_named(repo) -> None:
    made = repo(
        {"apps/web/eslint.config.mjs": "export default [\n  {},\n];\n"},
        {
            "apps/web/eslint.config.mjs": (
                'export default [\n  { rules: { "no-console": "off" } },\n];\n'
            )
        },
    )
    assert made.found() == [
        (
            "contrôle relâché",
            "apps/web/eslint.config.mjs:2",
            "règle eslint coupée, abaissée ou fichiers ignorés",
        )
    ]


WORKFLOW = """\
jobs:
  pytest:
    steps:
      - run: pytest --cov-fail-under=90
"""


@pytest.mark.parametrize(
    ("after", "where", "detail"),
    [
        (
            WORKFLOW.replace("=90", "=80"),
            ".github/workflows/ci.yml:4",
            "--cov-fail-under : 90 → 80",
        ),
        (
            WORKFLOW.replace("    steps:", "    continue-on-error: true\n    steps:"),
            ".github/workflows/ci.yml:3",
            "continue-on-error: true",
        ),
        (
            WORKFLOW.replace("=90", "=90 || true"),
            ".github/workflows/ci.yml:4",
            "échec rendu muet (|| true)",
        ),
    ],
)
def test_a_ci_gate_relaxed_is_named(repo, after: str, where: str, detail: str) -> None:
    made = repo({".github/workflows/ci.yml": WORKFLOW}, {".github/workflows/ci.yml": after})
    assert made.found() == [("contrôle relâché", where, detail)]


# --- Neutral diffs say nothing --------------------------------------------------------------------


def test_a_neutral_diff_says_nothing(repo) -> None:
    """Code changed, a test added, a check tightened, an untracked module: nothing is weakened."""
    tightened = PYPROJECT.replace(
        'select = ["E", "F", "S110"]', 'select = ["E", "F", "S110", "S112"]'
    )
    tightened = tightened.replace("fail_under = 90", "fail_under = 95")
    made = repo(
        {"tests/test_a.py": TESTS, "pyproject.toml": PYPROJECT, "maestro/a.py": "x = 1\n"},
        {
            "tests/test_a.py": TESTS + "\n\ndef test_three():\n    assert True\n",
            "pyproject.toml": tightened,
            "maestro/a.py": "x = 2\n",
            "maestro/b.py": "y = 3\n",
        },
    )
    assert made.found() == []


def test_the_cli_prints_nothing_for_a_neutral_diff_and_exits_zero(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "x = 2\n"})
    result = run_cli(made.root, "--base", "base")
    assert (result.returncode, result.stdout) == (0, "")


def test_an_untracked_file_is_read_too(repo) -> None:
    made = repo({}, {"maestro/new.py": "x = 1  # noqa: E501\n"})
    assert made.found() == [("dérogation ajoutée", "maestro/new.py:1", "noqa E501")]


# --- The command line -----------------------------------------------------------------------------


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_the_cli_lists_each_weakening_and_never_fails_the_build(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "x = 1  # noqa: E501\n"})
    result = run_cli(made.root, "--base", "base")
    assert result.returncode == 0
    assert result.stdout.splitlines()[0].startswith("Affaiblissements du diff")
    assert "maestro/a.py:1 — noqa E501" in result.stdout


def test_the_markdown_is_a_table_for_the_closing_report(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "x = 1  # noqa: E501\n"})
    result = run_cli(made.root, "--base", "base", "--markdown")
    assert result.stdout.splitlines()[0] == "### Affaiblissements du diff"
    assert "| dérogation ajoutée | `maestro/a.py:1` | noqa E501 |" in result.stdout


def test_an_unknown_base_is_an_error_not_a_silence(repo) -> None:
    made = repo({}, {})
    result = run_cli(made.root, "--base", "no-such-revision")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "weakenings" in result.stderr


# --- The callers ----------------------------------------------------------------------------------


def test_local_sh_says_the_weakenings_before_the_verdict_without_changing_it() -> None:
    text = (ROOT / "scripts" / "ci" / "local.sh").read_text(encoding="utf-8")
    body = text[text.index("signale_affaiblissements() {") :]
    body = body[: body.index("\n}\n")]
    assert "scripts/ci/weakenings.py" in body
    # Never counted in the verdict: the function touches none of the counters the verdict reads.
    for counter in ("NB_ECHECS", "NB_IGNORES", "NB_JOUES", "exit"):
        assert counter not in body
    # Called on both paths that print a verdict: the full run and the green already given.
    tail = text[text.index("# --- Résumé") :]
    assert tail.index("signale_affaiblissements") < tail.index("Verdict : ÉCHEC")
    replay = text[text.index("redit_le_vert() {") :]
    assert replay.index("signale_affaiblissements") < replay.index("Verdict : VERT (déjà rendu)")


@pytest.mark.skipif(BASH is None, reason="bash introuvable")
def test_lib_sh_appends_the_table_to_the_closing_report_only_when_there_is_one(repo) -> None:
    made = repo({"maestro/a.py": "x = 1\n"}, {"maestro/a.py": "x = 1  # noqa: E501\n"})
    made.git("update-ref", "refs/remotes/origin/main", "base")
    python_dir = Path(sys.executable).parent.as_posix()
    fragment = (
        f'export PATH="{python_dir}:$PATH"\n'
        f'source "{(ROOT / "scripts" / "gitlab" / "lib.sh").as_posix()}"\n'
        "gl_affaiblissements_du_diff\n"
    )
    assert BASH is not None

    def closing() -> str:
        return subprocess.run(  # noqa: S603
            [BASH, "-c", fragment],
            cwd=str(made.root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout

    weakened = closing()
    assert weakened.startswith("### Affaiblissements du diff")
    assert "`maestro/a.py:1`" in weakened
    made.write({"maestro/a.py": "x = 2\n"})
    assert closing() == ""
