"""Guardrails whose person agrees: what a test of the text path runs under (#1759).

A provider double without `run_agent` cannot act, and the engine now asks before falling
back on a text deliverable (`maestro.engine.text_fallback`); with no one to ask, the
guardrail refuses and the task stops. A test about something else (retries, playbooks,
effort, parallelism) that uses such a double states here that the person agreed, rather
than relying on a fallback that used to be silent. The request itself is proven in
`tests/test_text_fallback_consent.py`.
"""

from __future__ import annotations

from maestro.engine.guardrails import DemandeValidation, Guardrails
from maestro.providers.base import serves_tools


def agrees(_request: DemandeValidation) -> bool:
    """The person approves every request shown to them."""
    return True


#: Guardrails with a validator that approves: the text fallback happens, named.
AGREED = Guardrails(validateur=agrees)


def text_by_design(provider: object) -> dict | None:
    """The `runtimes` of an engine whose double may not act: none, so the text path by design.

    A test about something else than tools, run on a text-only double, states that its
    agents run text by design (`runtimes={}`): no fallback, so nothing to agree to. A
    tooled double keeps the engine's own runtimes (`None`).
    """
    return None if serves_tools(provider) else {}
