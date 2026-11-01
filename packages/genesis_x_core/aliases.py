"""Old import paths that keep working after the 1 Nov 2026 restructure into the master prompt's layout.

Modules moved (for example ``modules.aging.age_x`` became ``modules.domain_02_age_x``). Scripts,
notebooks or saved objects that still use an old dotted path get the module at its new place: the
same module object, not a copy, so both names see the same state.
"""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
from types import ModuleType

MOVED: dict[str, str] = {
    "modules.aging.age_x": "modules.domain_02_age_x",
    "modules.aging": "modules.domain_02_age_x",
    "modules.genomics.omni_genome_x": "modules.domain_03_omni_genome_x",
    "modules.genomics": "modules.domain_03_omni_genome_x",
    "modules.causal_biology": "modules.domain_04_causal_biology",
    "modules.target_intelligence": "modules.domain_05_target_intelligence",
    "modules.molecular_ai": "modules.domain_06_molecular_ai",
    "modules.pharmacology_admet": "modules.domain_07_pharmacology_admet",
    "modules.experimental_science": "modules.domain_08_experimental_science",
    "modules.quantum_research": "modules.domain_09_quantum_research",
    "modules.digital_twins": "modules.domain_10_digital_twins",
    "modules.research_agents": "modules.domain_12_research_agents",
    "modules.literature_intelligence": "modules.domain_13_literature_intelligence",
    "modules.biomarkers": "modules.domain_14_precision_medicine",
    "modules.clinical_translation": "modules.domain_14_precision_medicine",
    "modules.synthetic_biology": "modules.domain_15_synthetic_biology",
    "modules.microbiome_exposome": "modules.domain_16_evolution_microbiome_exposome",
    "modules.resistance_systems": "modules.domain_17_resistance_analysis",
    "modules.laboratory_automation": "modules.domain_22_lab_automation",
    "modules.manufacturing": "modules.domain_23_manufacturing",
    "modules.frontier": "modules.domain_25_frontier_research",
    "genesis_x_evidence.knowledge_graph": "genesis_x_knowledge_graph.claim_graph",
    "genesis_x_evidence.reference_graph": "genesis_x_knowledge_graph.reference_graph",
    "genesis_x_evidence.lineage": "genesis_x_knowledge_graph.lineage",
    "genesis_x_evidence.graph_workflows": "modules.domain_11_knowledge_graph.workflows",
    "genesis_x_core.provenance": "genesis_x_provenance.core",
}


class _Redirect(importlib.abc.Loader):
    def __init__(self, target: str) -> None:
        self.target = target

    def create_module(self, spec):  # noqa: ANN001 - importlib protocol
        return None

    def exec_module(self, module: ModuleType) -> None:
        # The import system returns sys.modules[name] after this call, so the old name resolves to the real module.
        sys.modules[module.__name__] = importlib.import_module(self.target)


class _MovedModules(importlib.abc.MetaPathFinder):
    def __init__(self, moved: dict[str, str]) -> None:
        self.moved = sorted(moved.items(), key=lambda kv: -len(kv[0]))  # most specific prefix first

    def find_spec(self, fullname, path=None, target=None):  # noqa: ANN001 - importlib protocol
        for old, new in self.moved:
            if fullname == old or fullname.startswith(old + "."):
                return importlib.util.spec_from_loader(fullname, _Redirect(new + fullname[len(old):]))
        return None


def install() -> None:
    """Idempotent: put the redirect first on the import path once per interpreter."""
    if not any(isinstance(f, _MovedModules) for f in sys.meta_path):
        sys.meta_path.insert(0, _MovedModules(MOVED))
