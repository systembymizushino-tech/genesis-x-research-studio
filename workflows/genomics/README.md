# Workflows: genomics

Genome-to-mechanism analysis (workflow C): the reference index, enrichment, donor-level differential expression with age, interaction networks and human genetics.

| Workflow | Module | Spec |
|---|---|---|
| `genomics.build_reference_index` | `modules/domain_03_omni_genome_x` | `genomics.build_reference_index.yaml` |
| `genomics.enrichment` | `modules/domain_03_omni_genome_x` | `genomics.enrichment.yaml` |
| `genomics.network_genetics` | `modules/domain_03_omni_genome_x` | `genomics.network_genetics.yaml` |
| `genomics.pseudobulk_de` | `modules/domain_03_omni_genome_x` | `genomics.pseudobulk_de.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
