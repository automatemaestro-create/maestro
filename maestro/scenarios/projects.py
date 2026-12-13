"""The **disposable** workshops of trials: where they are born, what is read there, what is kept.

An exercise (`maestro.scenarios.exercice`), like a comparison
(`maestro.scenarios.comparatif`), needs projects of its own: it creates or seeds them in
its **workshop**, and nothing is played on a project of the user.

**Where.** Under `~/.maestro/ateliers/scenarios/<timestamp>/<project>` (#1457), and
nowhere else, for two reasons that add up: `validate_root` refuses Maestro's own
repository (EF-38) and refuses `AppData`, hence the `TMPDIR` of a Windows workstation
(#221). The workstation state passes both, and it is one of the three roots where
Maestro writes anything (`maestro.emplacements`, #1454).
`MAESTRO_SCENARIOS_ATELIER` moves it for whoever wants another disk. This folder
belongs to the **workstation**, not to a working copy: a trial **reserves** its
workshop there (`Workshop.reserve`, #1365), and two copies that open one in the same
second each get their own.

**What stays after the trial.** The folders, by default: they are the **evidence**
of the verdict, what makes a red verdict understandable by looking.

**But not every trial** (#1457). Keeping every workshop piles up hundreds of them,
full projects and `node_modules` included, and their versioned projects in turn keep,
through their worktrees, the task namespaces left under the disposable root: the
sweep (#992) keeps a worktree **as long as its repository exists**, hence forever.
Every trial that reserves its workshop therefore runs the workstation **retention**
(`retain_on_workstation`): the last `KEPT_TRIALS` stay, plus the one that
`start.sh --etat-banc` reopens, whatever its rank; and removing a trial first removes
the worktrees of its tasks (`Workshop.remove`), then the **declarations** of its
projects (#1477) in every repository of the workstation. The legacy workshop
(`~/maestro-scenarios`) is **taken over** by the same rule as long as it holds trials:
its most recent ones count among the last, its saved state stays reopenable, and it
disappears once it holds nothing — what does not have the shape of a trial is named
there, never touched.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from maestro.emplacements import maison, occupant, racine_ateliers, se_nommer_occupant
from maestro.fichiers import retirer_arbre
from maestro.projects.store import ProjectStore
from maestro.sandbox.ramassage import (
    PREFIXE_COMMUN,
    pid_dans,
    pid_vivant,
    racine_des_espaces,
    racines_connues,
)

#: The folder where disposable projects are born — movable, never guessed.
WORKSHOP_VARIABLE = "MAESTRO_SCENARIOS_ATELIER"

#: The name of the trials' workshop under the workstation's workshops root (see the header).
WORKSHOP_NAME = "scenarios"

#: The legacy workshop, at the root of the profile — taken over by `retain` (#1457).
LEGACY_WORKSHOP_NAME = "maestro-scenarios"

#: How many trials the retention keeps, the one `start.sh --etat-banc` reopens set
#: aside (`retain`). A decision, not a measurement: enough to read the evidence of the
#: last red verdicts and compare two trials around a fix, without a workstation that
#: exercises every day piling up hundreds.
KEPT_TRIALS = 5

#: The setting of the number above; `0` turns the retention off (nothing is removed).
KEPT_TRIALS_VARIABLE = "MAESTRO_SCENARIOS_PASSAGES_GARDES"

#: The shape of a trial's name — the one `Workshop.reserve` gives: the timestamp, and
#: its rank when the second was taken. Any other folder of the workshop (an attempt
#: put there by hand) is not a trial, and the retention does not touch it.
_TRIAL_NAME = re.compile(r"^(\d{8}-\d{6})(?:-(\d+))?$")

#: Where a project of the trial records its worktrees: `<project>/.git/worktrees/<name>/gitdir`
#: names the worktree's `.git`. The projects of a trial are its direct children
#: (`Workshop.folder`).
_GITDIR_PATTERN = "*/.git/worktrees/*/gitdir"


def workshop_root(environment: Mapping[str, str] | None = None) -> Path:
    """The workshop: `MAESTRO_SCENARIOS_ATELIER`, otherwise `~/.maestro/ateliers/scenarios`."""
    env = os.environ if environment is None else environment
    setting = (env.get(WORKSHOP_VARIABLE) or "").strip()
    return Path(setting).expanduser() if setting else racine_ateliers() / WORKSHOP_NAME


def legacy_workshop_root(environment: Mapping[str, str] | None = None) -> Path | None:
    """`~/maestro-scenarios`, the legacy workshop (#1457) — `None` when the workshop is set.

    Whoever sets `MAESTRO_SCENARIOS_ATELIER` has chosen where their workshop lives: the
    legacy default is no longer theirs, and nothing there is read or removed.
    """
    env = os.environ if environment is None else environment
    if (env.get(WORKSHOP_VARIABLE) or "").strip():
        return None
    return maison() / LEGACY_WORKSHOP_NAME


def trial_roots(environment: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    """Where the workstation's trials live: the workshop, then the legacy one while it exists."""
    roots = [workshop_root(environment)]
    legacy = legacy_workshop_root(environment)
    if legacy is not None and legacy.is_dir() and _key(legacy) != _key(roots[0]):
        roots.append(legacy)
    return tuple(roots)


def kept_trials(environment: Mapping[str, str] | None = None) -> int:
    """How many trials the retention keeps — the setting when readable, `0` turns it off."""
    env = os.environ if environment is None else environment
    raw = (env.get(KEPT_TRIALS_VARIABLE) or "").strip()
    return int(raw) if raw.isdigit() else KEPT_TRIALS


def _key(path: Path) -> str:
    """A path comparable to another: absolute, resolved, in the file system's case."""
    try:
        resolved = path.resolve()
    except OSError:  # pragma: no cover - path that cannot be represented
        resolved = path
    return os.path.normcase(str(resolved))


def _trial_rank(name: str) -> tuple[str, int] | None:
    """`(timestamp, rank)` of a trial name — the order of trials; `None` otherwise.

    The rank and not the name: `…-123609-10` comes after `…-123609-9`, which lexical
    order would place before it.
    """
    found = _TRIAL_NAME.match(name)
    if found is None:
        return None
    return found.group(1), int(found.group(2) or 1)


def leftover_worktrees(
    trial: Path, environment: Mapping[str, str] | None = None
) -> tuple[Path, ...]:
    """The task namespaces under the disposable root that hold a worktree of a trial's project.

    Read in each project's repository, without calling Git: `<project>/.git/worktrees/
    <name>/gitdir` names the worktree's `.git`, absolute (Git's default) or relative to
    its own folder. Returns the folder **that wraps it** — the one
    `maestro.sandbox.projet.espace_de_travail` opens through `jetable` and removes on
    the way out —, and only when it is where the product opens them: under the
    disposable root, or under a former location with the common prefix. A worktree the
    person opened elsewhere is never returned.
    """
    disposable = {_key(racine_des_espaces(environment))}
    former = {_key(root) for root in racines_connues(environment)}
    envelopes: dict[str, Path] = {}
    for file in sorted(trial.glob(_GITDIR_PATTERN)):
        try:
            raw = file.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if not raw:
            continue
        target = Path(raw)
        if not target.is_absolute():
            target = file.parent / target
        envelope = target.parent.parent
        parent = _key(envelope.parent)
        if parent in disposable or (parent in former and envelope.name.startswith(PREFIXE_COMMUN)):
            envelopes.setdefault(_key(envelope), envelope)
    return tuple(envelopes.values())


def _envelope_in_use(envelope: Path) -> bool:
    """Is a live task still working in this namespace? — the pid in its name."""
    pid = pid_dans(envelope.name)
    return pid is not None and pid_vivant(pid)


def trial_in_use(trial: Path, environment: Mapping[str, str] | None = None) -> bool:
    """Does a live process still hold this trial — whoever plays it, or one of its tasks?

    Whoever plays names itself in the trial it reserves (`TEMOIN_PID`); a task of a
    versioned project names itself in its worktree's namespace. A recycled pid keeps
    one trial too many: the only direction in which the error is acceptable.
    """
    named = occupant(trial)
    if named is not None and pid_vivant(named):
        return True
    return any(_envelope_in_use(e) for e in leftover_worktrees(trial, environment))


class Workshop:
    """The disposable roots of a trial: one folder per project, under the timestamp."""

    def __init__(self, root: Path) -> None:
        self._root = root
        # How many times each name has already been served: this gives the replay its
        # own folder (see `folder`).
        self._served: dict[str, int] = {}

    @classmethod
    def named_for(cls, timestamp: str, *, environment: Mapping[str, str] | None = None) -> Workshop:
        """The workshop of a dated trial — named, not reserved (see `reserve`)."""
        return cls(workshop_root(environment) / timestamp)

    @classmethod
    def reserve(cls, timestamp: str, *, environment: Mapping[str, str] | None = None) -> Workshop:
        """The workshop of a trial, **its own** — created, never taken over (#1365).

        ⚠ The workshops folder belongs to the **workstation**: every working copy starts
        its trials there. The timestamp is to the second, so two copies starting one in
        the same second would get the same name, hence the same workshop, and seed,
        clear and replay the same folders (#1365).

        The folder is therefore **created exclusively** (`mkdir` without `exist_ok`,
        which the system refuses when the name is taken): reading "does it exist?" and
        then creating it would let the race through. When it is taken, the trial takes
        `<timestamp>-2`, then `-3`… The first keeps its bare name, for the same reason
        as in `folder`, and lexical order holds: `…-123609-2` comes after `…-123609`
        and before `…-123610`. The retained name **is** the trial's identifier
        (`trial`): report, workshop and saved state are found through it.

        Whoever reserves it **names itself** there (`TEMOIN_PID`, #1457): this keeps the
        retention of another copy away from a trial in progress (`trial_in_use`).
        """
        parent = workshop_root(environment)
        parent.mkdir(parents=True, exist_ok=True)
        rank = 1
        while True:
            path = parent / (timestamp if rank == 1 else f"{timestamp}-{rank}")
            try:
                path.mkdir()
            except FileExistsError:
                rank += 1
                continue
            se_nommer_occupant(path)
            return cls(path)

    @property
    def root(self) -> Path:
        """The workshop's folder."""
        return self._root

    @property
    def trial(self) -> str:
        """The identifier of the trial the workshop holds — the name of its folder."""
        return self._root.name

    def folder(self, name: str) -> Path:
        """A project's folder, created when missing — empty, ready to be seeded.

        ⚠ **One folder per call**: an already declared root makes the declaration
        **refused** (`POST /api/projets` → 422, « racine déjà déclarée par le projet
        … »), and a second project of the same name would die on its first call.

        The second call therefore returns `<name>-2`, the third `<name>-3`. The first
        keeps its bare name: the evidence of a red verdict reads at a glance, and
        renaming the nominal case for the convenience of the replay would make the
        reader pay for a rare case.
        """
        self._served[name] = self._served.get(name, 0) + 1
        rank = self._served[name]
        path = self._root / (name if rank == 1 else f"{name}-{rank}")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def remove(self, *, environment: Mapping[str, str] | None = None) -> Removal:
        """Erases the workshop, and first the worktrees its tasks left behind (#1457).

        Played by `retain` for the trials that leave the retention — never on its own
        on a trial that is kept.

        **Worktrees first**, because the project's repository is what names them:
        removing it first would lose their address. They are under the disposable
        root, which the sweep does not empty as long as their repository exists — its
        standing refusal ("uncommitted work") —, and that work belongs to the trial,
        which takes it along. A namespace a live task still occupies is not touched;
        once the repository is gone, the sweep takes it back like any leftover.

        Through `retirer_arbre` and not a bare `rmtree`: a project the run put under
        Git holds read-only objects, which an `rmtree` leaves behind, silently
        truncating the tree (#707, #992). The action lives once in `maestro.fichiers`,
        never copied here.
        """
        removed = remaining = 0
        for envelope in leftover_worktrees(self._root, environment):
            if not _envelope_in_use(envelope) and retirer_arbre(envelope):
                removed += 1
            else:
                remaining += 1
        return Removal(
            trial=retirer_arbre(self._root), worktrees=removed, remaining_worktrees=remaining
        )


@dataclass(frozen=True)
class Removal:
    """What removing a trial did: the trial itself, and the worktrees of its tasks."""

    trial: bool
    worktrees: int = 0
    remaining_worktrees: int = 0

    def __bool__(self) -> bool:
        """True when the trial's folder is gone — what remains is told alongside."""
        return self.trial


@dataclass(frozen=True)
class Retention:
    """What the retention did with the workstation's trials — enough to announce it in a line."""

    kept: int = 0
    removed: tuple[str, ...] = ()
    worktrees: int = 0
    #: The trial `start.sh --etat-banc` reopens, kept outside the count.
    reopened: str | None = None
    in_use: tuple[str, ...] = ()
    failures: tuple[str, ...] = ()
    #: The legacy workshop (`~/maestro-scenarios`) when it existed at the start…
    legacy: Path | None = None
    #: … whether it is gone, for holding nothing more…
    legacy_removed: bool = False
    #: … and otherwise, how many of its trials remain among the kept ones…
    legacy_trials: int = 0
    #: … and what remains there that is not a trial.
    foreign: tuple[str, ...] = ()
    #: The project declarations forgotten because their trial no longer exists (#1477).
    declarations: int = 0
    #: Those that resisted being forgotten, by their file.
    stubborn_declarations: tuple[str, ...] = ()

    def lines(self) -> list[str]:  # noqa: C901
        """The announcement: nothing when there was nothing to do, else what left and stayed."""
        lines: list[str] = []
        if self.removed or self.failures or self.in_use:
            parts = [
                f"{len(self.removed)} passage(s) retiré(s) au-delà des {self.kept} derniers gardés"
            ]
            if self.worktrees:
                parts.append(f"avec {self.worktrees} worktree(s) de tâches sous la racine jetable")
            if self.reopened:
                parts.append(f"{self.reopened} gardé pour start.sh --etat-banc")
            if self.in_use:
                parts.append(f"{len(self.in_use)} encore en cours, gardé(s)")
            if self.failures:
                parts.append(f"{len(self.failures)} résistant(s) : {', '.join(self.failures)}")
            lines.append("Ateliers des passages : " + " · ".join(parts) + ".")
        if self.declarations or self.stubborn_declarations:
            parts = [
                f"{self.declarations} déclaration(s) de projet oubliée(s) : leur passage "
                "n'existe plus"
            ]
            if self.stubborn_declarations:
                parts.append(
                    f"{len(self.stubborn_declarations)} résistante(s) : "
                    + ", ".join(self.stubborn_declarations)
                )
            lines.append("Ateliers des passages : " + " · ".join(parts) + ".")
        if self.legacy is None:
            return lines
        if self.legacy_removed:
            lines.append(f"Ancien atelier {self.legacy} retiré : il ne portait plus rien.")
            return lines
        parts = []
        if self.legacy_trials:
            parts.append(
                f"repris par la rétention — {self.legacy_trials} de ses passages restent "
                "parmi les gardés"
            )
        if self.foreign:
            preview = ", ".join(self.foreign[:5])
            if len(self.foreign) > 5:
                preview += f", … ({len(self.foreign)} en tout)"
            parts.append(
                f"{len(self.foreign)} dossier(s) qui ne sont pas des passages y restent, "
                f"jamais touchés (à retirer à la main) : {preview}"
            )
        if parts:
            lines.append(f"Ancien atelier {self.legacy} : " + " ; ".join(parts) + ".")
        return lines


def retain(  # noqa: C901
    *,
    reopened: Path | None = None,
    environment: Mapping[str, str] | None = None,
    before: Callable[[int], None] = lambda _count: None,
    declarations: Sequence[Path] = (),
) -> Retention:
    """Keeps only the workstation's last trials — and the one being reopened (#1457).

    The trials of the workshop **and** of the legacy one (`trial_roots`) are ordered
    together, from the most recent to the oldest: the first `kept_trials` stay, the
    others leave through `Workshop.remove` — worktrees of their tasks included. Two
    exceptions, never removed whatever their rank: `reopened`, the trial whose state
    `start.sh --etat-banc` reopens (replaying it costs the real model), and a trial a
    live process still holds (`trial_in_use`) — the one another copy is playing.

    `before` receives the number of trials to remove before the first removal: the
    first retention of a workstation that kept two hundred trials takes time, and that
    time is announced (#418). Best-effort end to end: a trial that resists is named and
    stays for next time.

    The **declarations** of the projects of a removed trial leave with it (#1477): in
    each repository of `declarations` — the caller names them,
    `maestro.menage.depots_de_declarations` for `retain_on_workstation` —, those whose
    root lives in a trial that no longer exists are forgotten through
    `ProjectStore.delete`, the verb of `DELETE /api/projets`.
    A trial already gone counts: this settles those that earlier retentions left. Nothing
    else is touched — neither a kept, in-use or resisting trial (its folder is still
    there), nor a project outside the trials, even gone: that is for the cleanup
    (`maestro.menage`) to judge, on a "yes".
    """
    env = os.environ if environment is None else environment
    kept = kept_trials(env)
    if kept <= 0:
        return Retention()
    legacy = legacy_workshop_root(env)
    legacy = legacy if legacy is not None and legacy.is_dir() else None
    roots = trial_roots(env)
    trials: list[tuple[tuple[str, int], Path]] = []
    for root in roots:
        for path in _subfolders(root):
            rank = _trial_rank(path.name)
            if rank is not None:
                trials.append((rank, path))
    trials.sort(key=lambda pair: pair[0], reverse=True)
    reopened_key = None if reopened is None else _key(reopened)

    to_remove: list[Path] = []
    kept_reopened: str | None = None
    in_use: list[str] = []
    for _rank, path in trials[kept:]:
        if reopened_key is not None and _key(path) == reopened_key:
            kept_reopened = path.name
        elif trial_in_use(path, env):
            in_use.append(path.name)
        else:
            to_remove.append(path)

    if to_remove:
        before(len(to_remove))
    removed: list[str] = []
    failures: list[str] = []
    worktrees = 0
    for path in to_remove:
        removal = Workshop(path).remove(environment=env)
        worktrees += removal.worktrees
        (removed if removal else failures).append(path.name)
    forgotten, stubborn = _forget_declarations(declarations, roots)

    legacy_removed = False
    legacy_trials = 0
    foreign: tuple[str, ...] = ()
    if legacy is not None:
        remaining = sorted(child.name for child in _entries(legacy))
        if not remaining:
            try:
                legacy.rmdir()
                legacy_removed = True
            except OSError:
                pass
        legacy_trials = sum(1 for name in remaining if _trial_rank(name) is not None)
        foreign = tuple(name for name in remaining if _trial_rank(name) is None)
    return Retention(
        kept=kept,
        removed=tuple(removed),
        worktrees=worktrees,
        reopened=kept_reopened,
        in_use=tuple(in_use),
        failures=tuple(failures),
        legacy=legacy,
        legacy_removed=legacy_removed,
        legacy_trials=legacy_trials,
        foreign=foreign,
        declarations=forgotten,
        stubborn_declarations=stubborn,
    )


def retain_on_workstation(say: Callable[[str], None]) -> None:
    """The workstation retention, played by every trial that reserves its workshop (#1457).

    The trial `start.sh --etat-banc` would reopen is kept whatever its rank
    (`maestro.scenarios.bench_state.latest`), and the declarations of removed trials are
    forgotten in every repository of the workstation (`maestro.menage.depots_de_declarations`,
    #1477) — nothing is looked up when the retention is off. What leaves, and what
    resists, is told through `say`. Best-effort: the retention never makes a trial fail.
    """
    from maestro import menage
    from maestro.scenarios import bench_state

    reopened = bench_state.latest()
    repositories = menage.depots_de_declarations()[0] if kept_trials() > 0 else ()
    retention = retain(
        reopened=None if reopened is None else reopened.folder.parent,
        before=lambda count: say(
            f"Ateliers des passages : {count} passage(s) au-delà des derniers gardés — "
            "retrait en cours, worktrees de leurs tâches compris…"
        ),
        declarations=repositories,
    )
    for line in retention.lines():
        say(line)


def trial_gone(project_root: Path | str, roots: Sequence[Path]) -> bool:
    """Does a project's root live in a trial of the workshop that no longer exists?

    The trial is the child of one of the `roots` (`trial_roots`) that leads to the
    project, and it must have its shape (`_TRIAL_NAME`): an attempt put by hand in the
    workshop is not a trial. A folder that cannot be read is not "gone".
    """
    key = _key(Path(project_root))
    for root in roots:
        base = _key(root)
        if not key.startswith(base + os.sep):
            continue
        name = key[len(base) + 1 :].split(os.sep, 1)[0]
        if _trial_rank(name) is None:
            return False
        try:
            return not (root / name).exists()
        except OSError:  # pragma: no cover - unreadable folder: it is not gone
            return False
    return False


def _forget_declarations(
    repositories: Sequence[Path], roots: Sequence[Path]
) -> tuple[int, tuple[str, ...]]:
    """Forgets, in each repository, the projects whose trial no longer exists (see `retain`).

    Best-effort like the rest: an unreadable declaration is not ours to judge — the
    cleanup names it —, and one that resists removal is named by its file.
    """
    forgotten = 0
    stubborn: list[str] = []
    for repository in repositories:
        store = ProjectStore(repository)
        for id_ in store.ids():
            try:
                project = store.read(id_)
            except (OSError, ValueError, TypeError, KeyError):
                continue
            if project is None or not trial_gone(project.root, roots):
                continue
            try:
                store.delete(id_)
            except OSError:
                stubborn.append(str(store.file(id_)))
                continue
            forgotten += 1
    return forgotten, tuple(stubborn)


def _entries(root: Path) -> Iterator[Path]:
    """The entries of `root` — nothing when it is missing or unreadable."""
    try:
        yield from root.iterdir()
    except OSError:
        return


def _subfolders(root: Path) -> list[Path]:
    """The subfolders of `root`, sorted — empty when it is missing or unreadable."""
    folders: list[Path] = []
    for path in sorted(_entries(root)):
        try:
            if path.is_dir():
                folders.append(path)
        except OSError:  # pragma: no cover - unreadable entry
            continue
    return folders


# --- What is read in its repository (#1408) ---------------------------------
#
# A versioned project holds its work in Git: each task on its branch, and the delivered
# project on its own (#705). A trial **reads** this repository and never writes to it —
# it only clones it elsewhere, in its workshop, as anyone would to try what the run
# delivered.

#: What a local Git read is given: an anomaly bound, not a budget.
GIT_TIMEOUT_S = 60.0


def being_written(root: Path, branch: str) -> tuple[str, ...]:
    """What the worktree holding `branch` shows as uncommitted — empty when there is none.

    A task's work **while** it writes it (#1392): a versioned project makes it work in a
    worktree of its branch, outside the root, and what it wrote there without
    committing can only be read in it (`dirty_files`) — and work saved by the shutdown
    is no longer pending there. Raises `OSError` when Git does not answer.

    A worktree Git calls `prunable` has nothing to show (#1447): its address is empty,
    or no longer has a `.git` — the shell an interrupted teardown leaves ("not a git
    repository"). What was there is pending nowhere: the branch tells whether it was
    saved.
    """
    listing = _git(root, "worktree", "list", "--porcelain")
    if listing.returncode != 0:
        raise OSError(f"`git worktree list` illisible dans {root} : {_message(listing)}")
    for block in listing.stdout.split("\n\n"):
        lines = block.splitlines()
        if any(line.split(" ", 1)[0] == "prunable" for line in lines):
            continue
        fields = dict(line.split(" ", 1) for line in lines if " " in line)
        if fields.get("branch") == f"refs/heads/{branch}" and "worktree" in fields:
            return dirty_files(Path(fields["worktree"]))
    return ()


def clone(root: Path, target: Path) -> None:
    """Clones what the project **committed** into `target` — empty or missing. Raises `OSError`.

    This is what a person retrieves from the project, and the only thing that is its
    deliverable: neither what lies uncommitted in the root, nor what an agent's
    commands left there.
    """
    result = subprocess.run(  # noqa: S603 - git, on two bench paths
        ["git", "clone", "--quiet", "--no-hardlinks", str(root), str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=GIT_TIMEOUT_S,
        check=False,
    )
    if result.returncode != 0:
        raise OSError(f"`git clone` du projet refusé : {_message(result)}")


#: The identity of the snapshot commit: that of a workstation without a Git identity (#333).
SNAPSHOT_IDENTITY: tuple[str, ...] = (
    "-c",
    "user.name=banc",
    "-c",
    "user.email=banc@maestro.invalid",
    "-c",
    "commit.gpgsign=false",
)
SNAPSHOT_MESSAGE = "instantané du dossier livré, pris par le banc"

#: What the snapshot of a whole folder is given: a deliverable that does not ignore its
#: dependencies records all of them, and that takes longer than a Git read.
SNAPSHOT_TIMEOUT_S = 600.0


def snapshot(folder: Path, repository: Path, target: Path) -> None:
    """Clones into `target` what the unversioned `folder` delivers — minus what it ignores (#1513).

    What a person retrieves from a project they did not ask to be under Git is its
    folder. The bench records it in a separate repository (`repository`), whose working
    tree is `folder`: nothing is written into the delivered folder — neither `.git` nor
    index —, and what its `.gitignore` files exclude is not taken, such as an installed
    dependency or a build. Then it clones that repository as it would clone a
    versioned project (`clone`). Raises `OSError` when Git refuses.
    """
    repository.mkdir(parents=True, exist_ok=True)
    tree = ("--git-dir", str(repository / ".git"), "--work-tree", str(folder))
    commit = ("commit", "--allow-empty", "--quiet", "-m", SNAPSHOT_MESSAGE)
    for arguments in (
        ("init", "--quiet", str(repository)),
        (*tree, "add", "-A"),
        (*tree, *SNAPSHOT_IDENTITY, *commit),
    ):
        try:
            done = subprocess.run(  # noqa: S603 - git, argv built here
                ["git", *arguments],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=SNAPSHOT_TIMEOUT_S,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise OSError(
                f"l'instantané du dossier n'a pas abouti en {SNAPSHOT_TIMEOUT_S:g} s"
            ) from exc
        if done.returncode != 0:
            raise OSError(f"l'instantané du dossier est refusé par Git : {_message(done)}")
    clone(repository, target)


def tracked_files(folder: Path) -> tuple[str, ...]:
    """What the repository of `folder` tracks — `git ls-files`, as POSIX paths (#1512).

    What the comparison bench shows of a replayed deliverable: what was committed, and
    nothing its commands rebuilt. Raises `OSError` when Git does not answer.
    """
    result = _git(folder, "ls-files", "-z")
    if result.returncode != 0:
        raise OSError(f"`git ls-files` illisible dans {folder} : {_message(result)}")
    return tuple(path for path in result.stdout.split("\0") if path)


def commit_messages(folder: Path, *, count: int, since: str = "") -> tuple[str, ...]:
    """The full messages of the last `count` commits of `folder`, from the most recent to the
    oldest — subject, body and trailer, as Git keeps them (#1512, #1681).

    The full message, not its subject: a convention that requires a mention (`Refs #<iid>`)
    often wants it in the body. `since` bounds the history to what `HEAD` adds to that
    commit (`since..HEAD`): the deliverable of a ticket on an existing repository, without
    the history of earlier ones (#1544). Empty on a repository without a commit. Raises
    `OSError` when Git does not answer.
    """
    span = (f"{since}..HEAD",) if since else ()
    # `-z` separates commits with a null byte: a message holds line breaks.
    result = _git(folder, "log", f"-n{count}", "-z", "--format=%B", *span)
    if result.returncode != 0:
        # A repository without a commit: `git log` says so by failing, and there is nothing to read.
        if _git(folder, "rev-parse", "--verify", "--quiet", "HEAD").returncode != 0:
            return ()
        raise OSError(f"`git log` illisible dans {folder} : {_message(result)}")
    return tuple(message.strip() for message in result.stdout.split("\0") if message.strip())


def commit_of(folder: Path, reference: str) -> str | None:
    """The full commit `reference` designates in `folder` — `None` when it designates none.

    A reference that starts with a dash designates none: Git would read it as an
    option. Raises `OSError` when Git does not answer.
    """
    if not reference or reference.startswith("-"):
        return None
    result = _git(folder, "rev-parse", "--verify", "--quiet", f"{reference}^{{commit}}")
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


#: The states of a file in a diff, in words (`git diff --name-status`).
DIFF_STATES: dict[str, str] = {"A": "ajouté", "M": "modifié", "D": "supprimé", "T": "modifié"}


def changes_since(folder: Path, base: str) -> tuple[tuple[str, str], ...]:
    """What `HEAD` changes since `base`: `(state, path)` per file, as POSIX paths (#1544).

    The state is the one of `DIFF_STATES`; a rename reads as a deletion and an
    addition. Raises `OSError` when Git does not answer.
    """
    result = _git(folder, "diff", "--name-status", "--no-renames", "-z", base, "HEAD")
    if result.returncode != 0:
        raise OSError(f"`git diff` illisible dans {folder} : {_message(result)}")
    parts = [part for part in result.stdout.split("\0") if part]
    return tuple(
        (DIFF_STATES.get(state[:1], state), path)
        for state, path in zip(parts[::2], parts[1::2], strict=False)
    )


def dirty_files(folder: Path) -> tuple[str, ...]:
    """What the repository of `folder` shows as changed or unknown — `git status --porcelain`.

    Empty: nothing tracked moved, and everything that appeared is ignored by the project.
    Raises `OSError` when Git does not answer: an unreadable tree is not a clean tree.
    """
    result = _git(folder, "status", "--porcelain", "--untracked-files=normal")
    if result.returncode != 0:
        raise OSError(f"`git status` illisible dans {folder} : {_message(result)}")
    return tuple(line.rstrip() for line in result.stdout.splitlines() if line.strip())


def _git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """A Git read in `folder` — returns the result, raises only when Git is missing."""
    try:
        return subprocess.run(  # noqa: S603 - git, argv built here
            ["git", "-C", str(folder), *arguments],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise OSError(f"`git {arguments[0]}` sans réponse en {GIT_TIMEOUT_S:g} s") from exc


def _message(result: subprocess.CompletedProcess[str]) -> str:
    """What Git said, on one line."""
    text = ((result.stderr or "") + (result.stdout or "")).strip()
    return " ".join(text.split())[:300] or f"code {result.returncode}"
