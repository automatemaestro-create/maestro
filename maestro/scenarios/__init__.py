"""Maestro played on the **real stack**, through its real front door (docs/52).

Nothing here runs in CI: a trial costs real model calls. Two uses, and no fixed
journey (#1568):

- `exercice` — the exercise a session **builds** for what it has just implemented:
  one command per action, the oracle written before playing, a record under
  `.maestro/exercices/<id>/` (`python -m maestro.scenarios.exercice`, #1569);
- `comparatif` — the comparative bench: one objective (`objectifs/*.toml`) played on
  Maestro and on a lone agent, over several trials, side by side
  (`python -m maestro.scenarios.comparatif`, #1512).

What they share, each on one question:

- `api` — the front door: the Control Tower API, over HTTP;
- `actions` — a person's actions on the real stack (#1569);
- `projects` — the trials' disposable workshops, their retention, and what is read in
  a project's repository after a run;
- `restart` — cutting then bringing back up the API that serves the bench (#1408);
- `judge` — what is judged on a sentence, answered by a model and never by a
  lexicon (#746);
- `rubric` and `criteria_coverage` — a deliverable replayed on a clean clone, line by
  line, and the objective's criteria it covers (#1512);
- `bench_state` — the state an exercise saved, which `start.sh --etat-banc` reopens
  (#1164);
- `report` — the verdict's inert objects.
"""

from maestro.scenarios.actions import Context
from maestro.scenarios.report import (
    VERDICT_GREEN,
    VERDICT_RED,
    Report,
    ScenarioResult,
)

__all__ = [
    "VERDICT_GREEN",
    "VERDICT_RED",
    "Context",
    "Report",
    "ScenarioResult",
]
