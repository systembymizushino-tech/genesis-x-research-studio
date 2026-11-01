"""Workflow catalogue: built-in workflows, module workflows and blueprint templates."""
from __future__ import annotations

_LOADED = False


def load_all() -> None:
    """Register every implemented workflow exactly once."""
    global _LOADED
    if _LOADED:
        return
    from modules.aging.age_x.workflows import register as register_aging
    from modules.causal_biology.workflows import register as register_causal
    from modules.genomics.omni_genome_x.workflows import register as register_genomics
    from workflows.builtin import register as register_builtin

    register_builtin()
    register_aging()
    register_genomics()
    register_causal()
    _LOADED = True
