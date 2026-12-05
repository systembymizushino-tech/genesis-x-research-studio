# Workflows: multiomics

Multi-omics discovery (master prompt workflow A). Data entry: registration, verified loading, quality control, audits and harmonisation across datasets.

| Workflow | Module | Spec |
|---|---|---|
| `data.dataset_qc` | `modules/domain_01_biological_data` | `data.dataset_qc.yaml` |
| `data.single_cell_audit` | `modules/domain_01_biological_data` | `data.single_cell_audit.yaml` |
| `data.compatibility` | `modules/domain_01_biological_data` | `data.compatibility.yaml` |
| `data.harmonised_pseudobulk` | `modules/domain_01_biological_data` | `data.harmonised_pseudobulk.yaml` |
| `data.methylation_qc` | `modules/domain_01_biological_data` | `data.methylation_qc.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
