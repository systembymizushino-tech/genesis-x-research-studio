"""Research agents (Domain 12). Status: planned; nothing in this package runs yet.

The agents will work over platform evidence with read-only tools, record what they produce as E0
proposals for human review, and never invent results or citations (master prompt, Domain 12). They
need a language-model provider; until one is configured, any request for an agent fails with
``AgentUnavailableError`` naming the missing dependency, instead of returning made-up output.
"""
from __future__ import annotations

STATUS = "planned"


class AgentUnavailableError(RuntimeError):
    """No language-model provider is configured, so no agent can run."""


def require_provider() -> None:
    raise AgentUnavailableError("Research agents are not implemented yet and need a language-model provider (an API key); see TASK_BACKLOG.md.")
