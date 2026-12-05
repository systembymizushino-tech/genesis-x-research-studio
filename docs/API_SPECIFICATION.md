# API specification (v1)

Interactive documentation runs with the API: `http://127.0.0.1:8000/docs` (OpenAPI at `/openapi.json`).

## Conventions

- **Authentication:** `Authorization: Bearer <key>` or `X-API-Key`. Only `GET /api/v1/system/health` is unauthenticated. In development (`GENESIS_AUTH_MODE=dev`) a request without a key acts as a development admin; that mode is refused outside `GENESIS_ENV=development`.
- **Authorisation:** every route checks a permission from the role table (`SECURITY_AND_GOVERNANCE.md`).
- **Errors:** every error is `{"error": {"code", "message", "details"}, "request_id"}`, and every response carries `X-Request-ID`. Validation errors are `422`, readiness failures `422 readiness_blocked`, conflicts `409`, missing records `404`, unimplemented domains `501 module_not_implemented`. Internals never leak: an unexpected error returns `500 internal_error`.
- **Long-running work:** `POST /api/v1/workflows/runs` returns `202` with a run in state `queued`, `requires_approval`, `running`, `succeeded`, `failed` or `cancelled`. Poll `GET /api/v1/workflows/runs/{id}`; cancel and rerun where safe.
- **Idempotency:** send `Idempotency-Key` on `POST /datasets`, `POST /evidence/claims` and `POST /workflows/runs`. Reusing a key with a different body returns `409 idempotency_key_reused`.
- **Paths:** server-side file paths must be inside `GENESIS_DATA_ROOT` (datasets) or `GENESIS_ARTIFACTS_ROOT` (models).
- **Versioning:** routes live under `/api/v1`; breaking changes get a new prefix. `tests/contracts` checks the namespace set and response shapes.

## Namespaces

<!-- generated:namespaces -->
| Namespace | Domain | State |
|---|---|---|
| `/system` | 24 | implemented |
| `/datasets` | 01 | implemented |
| `/models` | 21 | implemented |
| `/evidence` | shared service | implemented |
| `/workflows` | 21 | implemented |
| `/governance` | 20 | implemented |
| `/reports` | 19 | implemented |
| `/aging` | 02 | implemented |
| `/genomics` | 03 | implemented |
| `/causal` | 04 | implemented |
| `/targets` | 05 | planned: answers 501 module_not_implemented |
| `/molecules` | 06 | planned: answers 501 module_not_implemented |
| `/structures` | 06 | planned: answers 501 module_not_implemented |
| `/pharmacology` | 07 | planned: answers 501 module_not_implemented |
| `/experiments` | 08 | implemented |
| `/quantum` | 09 | implemented |
| `/digital-twins` | 10 | planned: answers 501 module_not_implemented |
| `/knowledge-graph` | 11 | implemented |
| `/agents` | 12 | planned: answers 501 module_not_implemented |
| `/literature` | 13 | planned: answers 501 module_not_implemented |
| `/biomarkers` | 14 | planned: answers 501 module_not_implemented |
| `/synthetic-biology` | 15 | planned: answers 501 module_not_implemented |
| `/microbiome` | 16 | planned: answers 501 module_not_implemented |
| `/resistance` | 17 | planned: answers 501 module_not_implemented |
| `/benchmarks` | 18 | implemented |
| `/lab` | 22 | implemented |
| `/manufacturing` | 23 | implemented |
| `/frontier` | 25 | implemented |
| `/omics` | 01 | planned: answers 501 module_not_implemented |
<!-- /generated -->

## Routes

<!-- generated:routes -->
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/aging/atlas` | The newest Aging Mechanism Atlas: the twelve hallmarks with gene sets, evidence, expression with age and interventions |
| GET | `/api/v1/aging/clock` | The newest epigenetic clock: held-out error, acceleration by group, transfer check and the CpGs it uses |
| GET | `/api/v1/aging/health` | Health |
| POST | `/api/v1/aging/predict` | Age-stage classification. Not a clinical prediction; see `limitations` in the response |
| GET | `/api/v1/aging/senescence` | The newest senescence and SASP scores by donor in every tissue and cell type |
| GET | `/api/v1/aging/signatures` | The newest comparison of age-associated genes across tissues (shared and tissue-specific) |
| GET | `/api/v1/aging/workflows` | Workflows |
| GET | `/api/v1/benchmarks` | List Benchmarks |
| GET | `/api/v1/benchmarks/nested-cv` | The newest nested cross-validation report (or one by result id): fold plan, feasibility, fixed-setting check and descriptive sweep |
| GET | `/api/v1/causal/falsification` | The newest falsification report (or one by result id), with every verdict and null distribution |
| GET | `/api/v1/causal/falsification/history` | History |
| POST | `/api/v1/causal/falsification/{result_id}/tests/{test_id}/evidence` | Attach a verdict to a claim as evidence: a survived test supports it, a falsified one contradicts it |
| GET | `/api/v1/causal/tests` | The falsification tests the engine can pre-register, with their decision rules |
| GET | `/api/v1/datasets` | List Datasets |
| POST | `/api/v1/datasets` | Create Dataset |
| GET | `/api/v1/datasets/audits` | The newest single-cell audit of each dataset version (workflow data.single_cell_audit), summaries only |
| GET | `/api/v1/datasets/audits/{version_id}` | The newest full single-cell audit of one dataset version: cell QC, doublets, batch diagnostics and an embedding sample |
| GET | `/api/v1/datasets/compatibility` | The newest dataset compatibility report (workflow data.compatibility) |
| GET | `/api/v1/datasets/methylation` | The newest methylation-array QC (workflow data.methylation_qc) |
| GET | `/api/v1/datasets/pseudobulk` | The newest harmonised pseudobulk report (workflow data.harmonised_pseudobulk) |
| GET | `/api/v1/datasets/versions/{version_id}` | Get Version |
| POST | `/api/v1/datasets/versions/{version_id}/qc` | Run Qc |
| POST | `/api/v1/datasets/versions/{version_id}/verify` | Verify Version |
| GET | `/api/v1/datasets/{dataset_id}` | Get Dataset |
| POST | `/api/v1/datasets/{dataset_id}/versions` | Add Version |
| GET | `/api/v1/evidence/claims` | List Claims |
| POST | `/api/v1/evidence/claims` | Create Claim |
| GET | `/api/v1/evidence/claims/{claim_id}` | Get Claim |
| POST | `/api/v1/evidence/claims/{claim_id}/links` | Link |
| POST | `/api/v1/evidence/claims/{claim_id}/promote` | Promote |
| POST | `/api/v1/evidence/claims/{claim_id}/status` | Change Status |
| POST | `/api/v1/evidence/sources` | Create Source |
| GET | `/api/v1/experiments` | List Experiments |
| POST | `/api/v1/experiments` | Create Experiment |
| POST | `/api/v1/experiments/simulate` | Fail closed: never fabricate predictions when no eligible model exists |
| POST | `/api/v1/experiments/validate` | Validate |
| GET | `/api/v1/experiments/value` | The newest ranking of candidate experiments by expected information per unit cost, with the experiments planned from it |
| POST | `/api/v1/experiments/value/candidates/{candidate_id}/plan` | Create a planned experiment from a ranked candidate, carrying its claim, pre-registered test, prior and power |
| POST | `/api/v1/experiments/value/evaluate` | Value one proposed experiment: power, posterior after each outcome, expected bits and bits per 100 cost units |
| GET | `/api/v1/experiments/{experiment_id}` | Get Experiment |
| POST | `/api/v1/experiments/{experiment_id}/conclude` | Run the pre-registered test, update the belief by Bayes' rule and attach the outcome to the claim as experimental evidence |
| POST | `/api/v1/experiments/{experiment_id}/observations` | Record measurements; non-finite values are kept but marked failed and left out of analysis |
| GET | `/api/v1/frontier/conformal` | The newest AGE-X conformal evaluation (workflow frontier.conformal_agex) |
| GET | `/api/v1/frontier/conformal/calibration-size` | How many calibration items split conformal needs before its threshold is finite at this error rate |
| GET | `/api/v1/frontier/horizon` | Every horizon entry with its advance and kill criteria evaluated against the records now. Stores nothing |
| GET | `/api/v1/frontier/horizon/{entry_id}` | Horizon Entry |
| GET | `/api/v1/genomics/agex-genes` | AGE-X's most stable genes (selected in every fold by default), placed on the mouse genome, with the latest enrichment |
| GET | `/api/v1/genomics/agex-genes/{symbol}` | How often AGE-X's gene-stability audit selected one gene (0 when it was never selected) |
| GET | `/api/v1/genomics/aging-genes` | Aging Genes |
| GET | `/api/v1/genomics/chromosomes` | Chromosomes |
| GET | `/api/v1/genomics/de` | The newest donor-level differential expression: one summary per tissue and cell type (no gene lists) |
| GET | `/api/v1/genomics/de/context` | One context of the newest differential expression, with its top genes and volcano sample. ``key`` is ``tissue|cell type`` |
| POST | `/api/v1/genomics/enrichment` | Over-representation (hypergeometric, BH FDR). Pass the measured genes as ``universe`` for a fair background |
| GET | `/api/v1/genomics/genes` | Search Genes |
| GET | `/api/v1/genomics/genes/{query}` | Gene |
| GET | `/api/v1/genomics/networks` | The newest interaction networks and genetic evidence: context summaries and tests (subnetworks via /networks/context) |
| GET | `/api/v1/genomics/networks/context` | One context's interaction subnetwork with HPA annotations of its genes' human orthologs |
| GET | `/api/v1/genomics/status` | Status |
| GET | `/api/v1/governance/approvals` | List Approvals |
| POST | `/api/v1/governance/approvals/{approval_id}/decide` | Decide |
| GET | `/api/v1/governance/audit` | Audit |
| GET | `/api/v1/governance/audit/verify` | Audit Verify |
| GET | `/api/v1/governance/permissions` | Permissions |
| GET | `/api/v1/knowledge-graph/agex` | AGE-X's every-fold genes, mapped to their human orthologs, and what Hetionet connects them to |
| POST | `/api/v1/knowledge-graph/edges` | Add Edge |
| GET | `/api/v1/knowledge-graph/lineage` | Every dataset version, run, result, model version, evidence source and claim, with how each came from the others |
| GET | `/api/v1/knowledge-graph/lineage/{object_id}` | Lineage Trace |
| GET | `/api/v1/knowledge-graph/neighbors` | Neighbors |
| GET | `/api/v1/knowledge-graph/reference/nodes/{node_id}` | Node |
| GET | `/api/v1/knowledge-graph/reference/paths` | Shortest paths between two nodes. Expression and GO-membership edges are skipped unless include_bulk is set |
| GET | `/api/v1/knowledge-graph/reference/search` | Search |
| GET | `/api/v1/knowledge-graph/reference/status` | Status |
| GET | `/api/v1/lab/benchmark` | The newest lab.optimizer_benchmark report |
| GET | `/api/v1/lab/campaigns` | List Campaigns |
| POST | `/api/v1/lab/campaigns` | Create Campaign |
| GET | `/api/v1/lab/campaigns/{campaign_id}` | Get Campaign |
| POST | `/api/v1/lab/campaigns/{campaign_id}/close` | Close |
| POST | `/api/v1/lab/campaigns/{campaign_id}/observations` | Record |
| POST | `/api/v1/lab/campaigns/{campaign_id}/suggest` | The next condition(s) to try: Latin hypercube first, then the Gaussian process. A proposal, not an instruction |
| GET | `/api/v1/lab/instruments` | The simulated OT-2's pipettes, labware, modules and deck slots that the interlocks check against |
| GET | `/api/v1/lab/plates/preview` | A qPCR plate for a ranked candidate (or a planned experiment), checked and dry-run. Nothing is stored |
| GET | `/api/v1/lab/protocols` | List Protocols |
| POST | `/api/v1/lab/protocols` | Generate, check and store a qPCR plate protocol for a planned experiment |
| GET | `/api/v1/lab/protocols/{protocol_id}` | Get Protocol |
| POST | `/api/v1/lab/protocols/{protocol_id}/dry-run` | Run the exported script on the simulated robot and compare the plate it fills with the plan |
| POST | `/api/v1/lab/protocols/{protocol_id}/release` | Release an approved protocol, if the approved fingerprint still matches |
| POST | `/api/v1/lab/protocols/{protocol_id}/request-release` | Ask a reviewer to approve release. The requester can never approve it (separation of duties) |
| GET | `/api/v1/lab/protocols/{protocol_id}/script` | The Opentrons script. Drafts are marked DRAFT: NOT RELEASED; only a released protocol carries its release header |
| GET | `/api/v1/lab/protocols/{protocol_id}/simulate` | The same dry run as POST .../dry-run, for viewing: nothing is recorded on the protocol |
| GET | `/api/v1/lab/protocols/{protocol_id}/worklist` | Protocol Worklist |
| GET | `/api/v1/lab/sandbox/run` | Run the optimiser on a test function and return every evaluation, to watch how it searches. Computes; stores nothing |
| GET | `/api/v1/lab/sandbox/surface` | A test function on a grid (2-D; Hartmann-3 sliced at the third coordinate of its minimum), for display |
| GET | `/api/v1/lab/status` | What the controller can do, what it is configured for, and how many protocols and campaigns exist |
| GET | `/api/v1/manufacturing/readiness` | The newest stored readiness snapshot (workflow readiness.assess) |
| GET | `/api/v1/manufacturing/readiness/candidates/{symbol}` | Candidate |
| GET | `/api/v1/manufacturing/readiness/ladder` | The readiness rungs, what each asks and which domain supplies its evidence |
| GET | `/api/v1/manufacturing/readiness/live` | Every candidate scored from the platform's records now. Computes; stores nothing |
| GET | `/api/v1/models` | List Models |
| POST | `/api/v1/models` | Create Model |
| GET | `/api/v1/models/versions/{version_id}` | Get Version |
| GET | `/api/v1/models/versions/{version_id}/evaluations` | List Evaluations |
| POST | `/api/v1/models/versions/{version_id}/evaluations` | Add Evaluation |
| POST | `/api/v1/models/versions/{version_id}/transition` | Transition |
| GET | `/api/v1/models/{model_id}` | Get Model |
| POST | `/api/v1/models/{model_id}/versions` | Add Version |
| GET | `/api/v1/quantum/compute` | One benchmark on demand (well under a second for these molecules): classical baselines, simulated VQE and the verdict |
| GET | `/api/v1/quantum/molecules` | Molecules |
| GET | `/api/v1/quantum/report` | Report |
| GET | `/api/v1/reports/integrity` | The newest reproducibility audit: what was re-checked and anything that changed since it was recorded |
| GET | `/api/v1/reports/runs/{run_id}` | Run, results, and its reproducibility passport with output re-verification |
| GET | `/api/v1/system/capabilities` | Capabilities |
| GET | `/api/v1/system/health` | Liveness only; unauthenticated so load balancers can probe it |
| GET | `/api/v1/system/modules` | Modules |
| GET | `/api/v1/system/modules/{module_id}` | Module |
| GET | `/api/v1/system/portfolio` | The Research Portfolio decision board, computed from the records now. Stores nothing |
| GET | `/api/v1/system/portfolio/snapshot` | The newest stored decision board (workflow portfolio.review) |
| GET | `/api/v1/system/readiness` | Readiness |
| GET | `/api/v1/workflows/definitions` | Definitions |
| GET | `/api/v1/workflows/definitions/{workflow_id}` | Definition |
| GET | `/api/v1/workflows/runs` | List Runs |
| POST | `/api/v1/workflows/runs` | Submit |
| GET | `/api/v1/workflows/runs/{run_id}` | Get Run |
| POST | `/api/v1/workflows/runs/{run_id}/cancel` | Cancel |
| POST | `/api/v1/workflows/runs/{run_id}/rerun` | Rerun |
| GET | `/api/v1/workflows/templates` | Templates |
<!-- /generated -->

## Prediction response contract (`POST /api/v1/aging/predict`)

```json
{
  "request_id": "req_…",
  "status": "completed",
  "module": "aging",
  "model_version": "age-x-stage-classifier:r…",
  "model_version_id": "mdv_…",
  "prediction": {"label": "3 month-old stage", "probabilities": {"…": 0.0}},
  "validation": {"status": "exploratory", "independent_validation": false, "summary": null, "lifecycle": "evaluated"},
  "provenance": {"training_dataset_versions": ["dsv_…"], "artifact_sha256": "…", "workflow_run_id": "run_…"},
  "limitations": ["Predicts recorded chronological age-stage labels only; …", "Not a clinical prediction.", "…"]
}
```

Every value comes from the registry and the model. Probabilities are never fabricated; with no eligible model the endpoint returns `409 no_eligible_model`.
