# Workflows: experimental validation

Experimental design and validation, active-learning experiment selection, closed-loop learning (workflows J, K, T).

| Workflow | Module | Spec |
|---|---|---|
| `experiments.value_ranking` | `modules/domain_08_experimental_science` | `experiments.value_ranking.yaml` |
| `lab.optimizer_benchmark` | `modules/domain_22_lab_automation` | `lab.optimizer_benchmark.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
