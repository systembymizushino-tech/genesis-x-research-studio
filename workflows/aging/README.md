# Workflows: aging

Aging mechanism discovery (workflow B): AGE-X training and donor-aware evaluation, the Aging Mechanism Atlas, senescence scores, tissue ageing signatures and the methylation clock.

| Workflow | Module | Spec |
|---|---|---|
| `aging.evaluate_all_donor_splits` | `modules/domain_02_age_x` | `aging.evaluate_all_donor_splits.yaml` |
| `aging.gene_stability_audit` | `modules/domain_02_age_x` | `aging.gene_stability_audit.yaml` |
| `aging.mechanism_atlas` | `modules/domain_02_age_x` | `aging.mechanism_atlas.yaml` |
| `aging.methylation_clock` | `modules/domain_02_age_x` | `aging.methylation_clock.yaml` |
| `aging.pseudobulk_evaluation` | `modules/domain_02_age_x` | `aging.pseudobulk_evaluation.yaml` |
| `aging.senescence_scores` | `modules/domain_02_age_x` | `aging.senescence_scores.yaml` |
| `aging.tissue_signatures` | `modules/domain_02_age_x` | `aging.tissue_signatures.yaml` |
| `aging.train_stage_classifier` | `modules/domain_02_age_x` | `aging.train_stage_classifier.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
