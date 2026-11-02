"""Workflow catalogue: built-in workflows, module workflows and blueprint templates."""
from __future__ import annotations

_LOADED = False


def load_all() -> None:
    """Register every implemented workflow exactly once."""
    global _LOADED
    if _LOADED:
        return
    from modules.domain_01_biological_data.workflows import register as register_data
    from modules.domain_02_age_x.workflows import register as register_aging
    from modules.domain_04_causal_biology.workflows import register as register_causal
    from modules.domain_11_knowledge_graph.workflows import register as register_knowledge
    from modules.domain_09_quantum_research.workflows import register as register_quantum
    from modules.domain_08_experimental_science.workflows import register as register_experiments
    from modules.domain_03_omni_genome_x.workflows import register as register_genomics
    from modules.domain_18_model_reliability.workflows import register as register_reliability
    from modules.domain_19_scientific_integrity.audit import register as register_integrity
    from modules.domain_22_lab_automation.workflows import register as register_lab
    from modules.domain_23_manufacturing.workflows import register as register_readiness
    from modules.domain_24_research_orchestration.workflows import register as register_portfolio
    from modules.domain_25_frontier_research.workflows import register as register_frontier
    from workflows.builtin import register as register_builtin

    register_builtin()
    register_data()
    register_aging()
    register_genomics()
    register_causal()
    register_knowledge()
    register_quantum()
    register_experiments()
    register_reliability()
    register_integrity()
    register_lab()
    register_readiness()
    register_portfolio()
    register_frontier()
    _LOADED = True
