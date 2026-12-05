# Research workflows

The master prompt names twenty end-to-end workflows (Part 11). Each implemented workflow has a spec under `workflows/<category>/<id>.yaml` documenting its inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` keeps the specs in step with the code.

## The twenty workflows

| | Workflow | State | Implemented by |
|---|---|---|---|
| A | Multi-omics discovery | partial: data entry only | `data.dataset_qc` |
| B | Aging mechanism discovery | partial | `aging.*` (4 workflows) |
| C | Genome-to-mechanism analysis | partial | `genomics.build_reference_index`, `genomics.enrichment` |
| D | Causal hypothesis generation and falsification | partial: falsification | `causal.falsification_battery` |
| E | Therapeutic target prioritisation | not started | Domain 05 |
| F | Target-to-compound discovery | not started | Domain 06 |
| G | Protein structure and interaction analysis | not started | Domain 06 |
| H | Molecular candidate evaluation | not started | Domains 06, 07 |
| I | ADMET and pharmacology evaluation | not started | Domain 07 |
| J | Experimental design and validation | partial | `experiments.value_ranking` and the experiment API |
| K | Active-learning experiment selection | partial | re-ranking from concluded experiments |
| L | Biological digital twin simulation | not started | Domain 10 |
| M | Quantum-classical benchmarking | partial | `quantum.advantage_verification` |
| N | Literature and patent intelligence | not started | Domain 13 |
| O | AI research agent collaboration | not started | Domain 12 (needs a language-model provider) |
| P | Reproducibility audit | partial | `integrity.reproducibility_audit` |
| Q | Biomarker discovery | not started | Domain 14 |
| R | Cross-species evidence translation | not started | MGI orthologs exist (Domain 03); the workflow does not |
| S | Research portfolio optimisation | not started | Domain 24 |
| T | Closed-loop scientific learning | partial | plan, observe, conclude and re-rank (Domain 08) |

## Registered workflows

<!-- generated:workflows -->
| Workflow | Module | Inputs | Spec |
|---|---|---|---|
| `aging.evaluate_all_donor_splits` | `modules/domain_02_age_x` | dataset_version_id | `workflows/aging/aging.evaluate_all_donor_splits.yaml` |
| `aging.gene_stability_audit` | `modules/domain_02_age_x` | dataset_version_id | `workflows/aging/aging.gene_stability_audit.yaml` |
| `aging.mechanism_atlas` | `modules/domain_02_age_x` | none | `workflows/aging/aging.mechanism_atlas.yaml` |
| `aging.methylation_clock` | `modules/domain_02_age_x` | dataset_version_id | `workflows/aging/aging.methylation_clock.yaml` |
| `aging.pseudobulk_evaluation` | `modules/domain_02_age_x` | dataset_version_id | `workflows/aging/aging.pseudobulk_evaluation.yaml` |
| `aging.senescence_scores` | `modules/domain_02_age_x` | none | `workflows/aging/aging.senescence_scores.yaml` |
| `aging.tissue_signatures` | `modules/domain_02_age_x` | none | `workflows/aging/aging.tissue_signatures.yaml` |
| `aging.train_stage_classifier` | `modules/domain_02_age_x` | dataset_version_id | `workflows/aging/aging.train_stage_classifier.yaml` |
| `causal.falsification_battery` | `modules/domain_04_causal_biology` | dataset_version_id | `workflows/causal_discovery/causal.falsification_battery.yaml` |
| `data.compatibility` | `modules/domain_01_biological_data` | none | `workflows/multiomics/data.compatibility.yaml` |
| `data.dataset_qc` | `modules/domain_01_biological_data` | dataset_version_id | `workflows/multiomics/data.dataset_qc.yaml` |
| `data.harmonised_pseudobulk` | `modules/domain_01_biological_data` | none | `workflows/multiomics/data.harmonised_pseudobulk.yaml` |
| `data.methylation_qc` | `modules/domain_01_biological_data` | dataset_version_id | `workflows/multiomics/data.methylation_qc.yaml` |
| `data.single_cell_audit` | `modules/domain_01_biological_data` | dataset_version_id | `workflows/multiomics/data.single_cell_audit.yaml` |
| `experiments.value_ranking` | `modules/domain_08_experimental_science` | dataset_version_id | `workflows/experimental_validation/experiments.value_ranking.yaml` |
| `frontier.conformal_agex` | `modules/domain_25_frontier_research` | dataset_version_id | `workflows/frontier/frontier.conformal_agex.yaml` |
| `frontier.horizon_review` | `modules/domain_25_frontier_research` | none | `workflows/frontier/frontier.horizon_review.yaml` |
| `genomics.build_reference_index` | `modules/domain_03_omni_genome_x` | none | `workflows/genomics/genomics.build_reference_index.yaml` |
| `genomics.enrichment` | `modules/domain_03_omni_genome_x` | none | `workflows/genomics/genomics.enrichment.yaml` |
| `genomics.network_genetics` | `modules/domain_03_omni_genome_x` | none | `workflows/genomics/genomics.network_genetics.yaml` |
| `genomics.pseudobulk_de` | `modules/domain_03_omni_genome_x` | none | `workflows/genomics/genomics.pseudobulk_de.yaml` |
| `integrity.reproducibility_audit` | `modules/domain_19_scientific_integrity` | none | `workflows/reproducibility/integrity.reproducibility_audit.yaml` |
| `knowledge.build_reference_graph` | `modules/domain_11_knowledge_graph` | none | `workflows/knowledge_graph/knowledge.build_reference_graph.yaml` |
| `lab.optimizer_benchmark` | `modules/domain_22_lab_automation` | none | `workflows/experimental_validation/lab.optimizer_benchmark.yaml` |
| `portfolio.review` | `modules/domain_24_research_orchestration` | none | `workflows/orchestration/portfolio.review.yaml` |
| `quantum.advantage_verification` | `modules/domain_09_quantum_research` | none | `workflows/quantum_benchmarks/quantum.advantage_verification.yaml` |
| `readiness.assess` | `modules/domain_23_manufacturing` | none | `workflows/target_discovery/readiness.assess.yaml` |
| `reliability.nested_cv` | `modules/domain_18_model_reliability` | dataset_version_id | `workflows/reproducibility/reliability.nested_cv.yaml` |
| `system.selfcheck` | `modules/domain_21_mlops` | none | `workflows/reproducibility/system.selfcheck.yaml` |
<!-- /generated -->

## Running a workflow

```bash
genesis-x run <workflow_id> --dataset <registered name> --param key=value
```

or `POST /api/v1/workflows/runs` with `{"workflow_id", "inputs", "parameters"}`. To try one without touching real data, use the sandbox (`genesis_x_workflows.sandbox.Sandbox`) as each module's `examples/example_workflow.py` does.
