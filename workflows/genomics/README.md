# Workflows: genomics

Genome-to-mechanism analysis (workflow C).

| Workflow | Module | Spec |
|---|---|---|
| `genomics.build_reference_index` | `modules/domain_03_omni_genome_x` | `genomics.build_reference_index.yaml` |
| `genomics.enrichment` | `modules/domain_03_omni_genome_x` | `genomics.enrichment.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
