# Workflows: aging

Aging mechanism discovery (workflow B): AGE-X training and donor-aware evaluation.

| Workflow | Module | Spec |
|---|---|---|
| `aging.evaluate_all_donor_splits` | `modules/domain_02_age_x` | `aging.evaluate_all_donor_splits.yaml` |
| `aging.gene_stability_audit` | `modules/domain_02_age_x` | `aging.gene_stability_audit.yaml` |
| `aging.pseudobulk_evaluation` | `modules/domain_02_age_x` | `aging.pseudobulk_evaluation.yaml` |
| `aging.train_stage_classifier` | `modules/domain_02_age_x` | `aging.train_stage_classifier.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
