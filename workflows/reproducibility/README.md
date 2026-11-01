# Workflows: reproducibility

Reproducibility audit (workflow P), model-reliability checks (Domain 18) and platform self-checks.

| Workflow | Module | Spec |
|---|---|---|
| `integrity.reproducibility_audit` | `modules/domain_19_scientific_integrity` | `integrity.reproducibility_audit.yaml` |
| `reliability.nested_cv` | `modules/domain_18_model_reliability` | `reliability.nested_cv.yaml` |
| `system.selfcheck` | `modules/domain_21_mlops` | `system.selfcheck.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
