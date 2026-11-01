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
    from genesis_x_evidence.graph_workflows import register as register_knowledge
    from modules.quantum_research.workflows import register as register_quantum
    from modules.experimental_science.workflows import register as register_experiments
    from modules.genomics.omni_genome_x.workflows import register as register_genomics
    from workflows.builtin import register as register_builtin

    register_builtin()
    register_aging()
    register_genomics()
    register_causal()
    register_knowledge()
    register_quantum()
    register_experiments()
    _LOADED = True
