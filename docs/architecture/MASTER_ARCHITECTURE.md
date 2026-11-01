# GENESIS-X Complete Master Architecture (v1.0) — implementation reference

The authoritative blueprint is the document "GENESIS-X Research Studio — Complete Master Architecture" (version 1.0, 30 Oct 2026). This file records how each blueprint section is realised in this repository and what remains planned.

| Blueprint section | Realised in | State |
|---|---|---|
| 1 Vision and five principles | whole repository; principles enforced as invariants (see `ARCHITECTURE.md`) | in force |
| 2 Nine layers, modular monolith | `apps/`, `packages/`, `modules/` | in force |
| 3 Domain inventory A–Y | `modules/catalog.yaml` (+ F2 structures) | 10 domains partially implemented (C added in phase 03), 16 planned |
| 4 Repository structure | this tree | in force |
| 5 Shared data architecture | `genesis_x_core.entities`, `storage/orm.py`, `schemas/` | entities and metadata implemented; ontology mapping services planned |
| 6 Evidence architecture, E0–E5 | `genesis_x_evidence` | implemented (rules, promotion gates, contradictions reported) |
| 7 Workflow and compute orchestration | `genesis_x_workflows`, `apps/worker` | local execution implemented; compute broker and GPU/cloud/quantum backends planned |
| 8 Workflows 1–6 | `workflows/templates/*.yaml`; executable: `aging.*`, `genomics.build_reference_index`, `genomics.enrichment`, `data.dataset_qc`, `system.selfcheck` | stages mapped; most stages planned |
| 9 API architecture | `apps/api/app/api/v1` | all 22 namespaces exist; 12 implemented (genomics added), the rest answer 501 |
| 10 Model registry and lifecycle | `genesis_x_models` | implemented; drift monitoring planned |
| 11 Frontend | `apps/web` | overview, registry, workflows, evidence, models/AGE-X, datasets, biology tour, genome map, governance, each with a live WebGL projection of its data; the other blueprint screens are planned |
| 12 Database schema | `storage/orm.py`, `migrations/versions/0001_initial*` | all essential entities |
| 13 Validation gates and AGE-X checks | `genesis_x_validation`, `modules/aging/age_x` | implemented (see `docs/validation/VALIDATION_GATES.md`) |
| 14 Security and governance | `genesis_x_governance`, `apps/api/app/core` | RBAC, API keys, approvals, policies, audit; SSO, consent tracking and encryption at rest planned |
| 15 Deployment | `docs/operations/RUNNING.md`, `infra/` | development stage; research deployment documented |
| 16 Testing | `tests/` | 83 tests across all ten levels except a separate integration-with-Postgres job |
| 17 Roadmap | below | phases 01–02 complete, 03 in progress |
| 18 Module status registry | `modules/catalog.yaml`, `GET /api/v1/system/modules` | implemented |
| 19 Definition of done | `docs/architecture/DEFINITION_OF_DONE.md` | in force |
| 20 Ten foundational services | `catalog.yaml` `services:` | 9 partially implemented, closed-loop learning planned |

## Roadmap position

* **01 Foundation and preservation — done.** Versioned schemas, module registry, reproducible workflow records, migrations. The preservation clause was deliberately overridden: the owner chose a clean rebuild with permanent deletion of the old files (30 Oct 2026). The project is now under git.
* **02 Scientific validation foundation — done for AGE-X.** Donor-aware validation, leakage prevention, model registry, evaluation reports and reproducibility passports. Exit criterion met: the AGE-X workflows were rerun on the real TMS liver dataset on 30 Oct 2026 and reproduce the historical results (`docs/validation/AGE_X_RERUN_2026-10-30.md`).
* **03 Biological data and mechanism intelligence — in progress.** Done: dataset acquisition and registration for the tier 1 references, the OMNI-GENOME-X reference index with provenance, gene lookup, ageing genes on the genome, and the first mechanism workflow (`genomics.enrichment`: pathway, GO and ageing-gene over-representation among AGE-X's stable genes), whose results a person can record as E0 claims linked to the run. On the real TMS liver data none of the 5,002 GO processes or 1,086 Reactome pathways reaches FDR 0.05 for the 37 genes selected in every fold. Planned: multi-omics workflows, network and causal analysis, replication in an independent cohort.
* **04–07** planned.
