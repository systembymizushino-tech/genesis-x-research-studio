# Workflows: knowledge graph

Knowledge-graph construction used by genomics, causal and target workflows.

| Workflow | Module | Spec |
|---|---|---|
| `knowledge.build_reference_graph` | `modules/domain_11_knowledge_graph` | `knowledge.build_reference_graph.yaml` |

Each spec documents inputs, parameters, outputs, dependencies, validation requirements, failure handling and provenance; `tests/contracts/test_workflow_specs.py` checks it against the registered definition.
