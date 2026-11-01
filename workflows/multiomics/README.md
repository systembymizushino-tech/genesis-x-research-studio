# Workflows: multiomics

Multi-omics discovery (master prompt workflow A). Data entry: registration, verified loading and quality control.

| Workflow | Module | Spec |
|---|---|---|
| `data.dataset_qc` | `modules/domain_01_biological_data` | `data.dataset_qc.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
