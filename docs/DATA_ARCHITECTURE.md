# Data architecture

## Canonical entities (master prompt, Part 7)

| Entity | Storage | Notes |
|---|---|---|
| Project | `projects` | optional grouping for datasets, claims and runs |
| Dataset, DatasetVersion | `datasets`, `dataset_versions` | licence, permitted uses, steward; versions are immutable, checksummed (SHA-256) and addressed by portable URI |
| Sample, Donor | `samples`; donors as `donor_id` in AnnData obs | donor is the biological unit for splitting and statistics |
| BiologicalEntity, Gene, Transcript, Protein, CellType, Tissue, Pathway, Phenotype | genome reference index (Domain 03) and reference graph (Domain 11), both SQLite files with checksummed sources | stable source identifiers kept (Ensembl, MGI, HGNC, Entrez, GO, Reactome, CL, UBERON, Hetionet ids); `identifier_mappings` records cross-namespace mappings |
| Variant | not yet stored | arrives with GWAS integration (Domain 03 gap) |
| Target, Compound | `targets`, `target_evidence`, `compounds`, `compound_targets` | tables exist; populated by Domains 05 and 06 (planned) |
| Experiment, Observation | `experiments` (kind: experiment or optimization_campaign), `observations` (conditions, replicate, recorded by, quality status) | Domain 08 closed loop |
| Hypothesis | `claims` with claim_type hypothesis | the evidence engine treats hypotheses as claims at E0 |
| EvidenceSource, EvidenceLink | `evidence_sources`, `evidence_links` | sources carry an independence group; links carry relation and strength |
| Model, ModelVersion | `models`, `model_versions`, `model_evaluations` | lifecycle states, checksummed artifacts, evaluations with baselines |
| Workflow, WorkflowRun | definitions in code (`register_workflow`), specs in `workflows/<category>/`; `workflow_runs`, `step_runs` | runs record parameters, code version and environment |
| Result | `results` | type, portable URI and SHA-256 of the payload, summary, lineage |
| Review, Approval | `reviews`, `approvals` | separation of duties |
| AuditEvent | `audit_events` | hash-chained |
| Knowledge edges | `knowledge_edges` | claim-backed mechanistic edges |

The ORM is `packages/genesis_x_core/storage/orm.py`; migrations are in `migrations/versions/` (0001 initial schema, 0002 experiment kinds and observation conditions). JSON schemas for the main entities are in `schemas/`; result payload schemas are in each module's `schemas.py`.

## Identifiers

Every platform identifier is `<prefix>_<25 base-36 characters>`, time-sortable, with a prefix naming the entity kind (`ds_`, `dsv_`, `run_`, `res_`, `clm_` and so on; `genesis_x_core.identifiers`). An identifier of one kind can never be mistaken for another.

## Files and provenance

- Data, artifacts and results live under three roots (`GENESIS_DATA_ROOT`, `GENESIS_ARTIFACTS_ROOT`, `GENESIS_RESULTS_ROOT`; default `var/` in the project). Records store portable URIs (`data://`, `artifacts://`, `results://`), so moving the project does not break them (`genesis_x_provenance`).
- Source datasets are never overwritten; results are written once per run into `results/<run_id>/`.
- Every result carries a reproducibility passport; the Domain 19 audit re-checks all of them.
- The Discovery Lineage Graph (Domain 11) links each dataset version, run, result, model version, evidence source and claim to what it came from.

## Datasets

`datasets/manifest.yaml` lists 48 public sources in three tiers with licences and permitted uses; `docs/data_governance/DATASETS.md` describes them.
