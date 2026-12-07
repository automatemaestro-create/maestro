"""What the run says when a task meant to act is given to a provider that cannot act (#1759).

Every agent of the catalogue runs its tasks in its own workspace, through the provider's
`run_agent`: it reads and writes the project's files, runs commands, mounts its MCP
servers. A provider that does not serve that verb (`serves_tools`) can only return text.
Falling back on that text without a word made a task "succeed" with nothing done: the run
now asks **before** the task executes, and the fallback only happens on consent.

The three sentences live here, at one address, because the engine writes them and the
tests read them back: the request a person decides on, the journal line once they agreed,
the error of a task whose fallback was refused. They are what the person reads, hence in
French.
"""

from __future__ import annotations

from collections.abc import Sequence

#: Name of the journaled validation step, before the task title. The thread renders it
#: as « Accord donné : Repli texte — … » / « Accord refusé : … ».
TEXT_FALLBACK_STEP_NAME = "Repli texte"


def _proposal(tooled: Sequence[str]) -> str:
    """The provider(s) the person can hand the agent to instead, or that there is none."""
    if not tooled:
        return (
            "aucun fournisseur outillé n'est configuré sur ce poste : renseignez-en un "
            "dans les Paramètres"
        )
    noms = ", ".join(f"« {nom} »" for nom in tooled)
    return f"confiez l'agent à un fournisseur outillé ({noms}) dans son éditeur"


def text_fallback_request(agent: str, provider: str, model: str, tooled: Sequence[str]) -> str:
    """Why the run stops before the task, and what it proposes — the `raison` of the request."""
    return (
        f"L'agent « {agent} » est réglé sur le fournisseur « {provider} » (modèle "
        f"« {model} »), qui ne sait pas agir : il ne lit ni n'écrit les fichiers du "
        "projet, ne lance aucune commande et ne monte aucun serveur MCP. Cette tâche "
        "devait s'exécuter dans son espace de travail. Ce qui est proposé : approuver un "
        "livrable texte seul, assumé comme tel — aucun fichier ne sera écrit ; ou refuser, "
        f"puis {_proposal(tooled)}, et relancer."
    )


def text_fallback_sentence(provider: str) -> str:
    """The journal line of a fallback that was agreed to, named as such."""
    return (
        f"Repli texte accordé : livrable texte seul sur le fournisseur « {provider} », "
        "sans fichier écrit, sans commande ni serveur MCP."
    )


def text_fallback_refused(detail: str, agent: str, provider: str, tooled: Sequence[str]) -> str:
    """The error of a task stopped because its text fallback was not agreed to."""
    return (
        f"Repli texte refusé ({detail}) : l'agent « {agent} » tourne sur « {provider} », "
        f"qui ne sait pas agir. Pour exécuter cette tâche, {_proposal(tooled)}, puis "
        "relancez. Tâche stoppée avant exécution."
    )
