# API v1

Interactive documentation: `http://127.0.0.1:8000/docs` (OpenAPI at `/openapi.json`).

## Conventions

* **Auth:** `Authorization: Bearer <key>` or `X-API-Key`. Only `GET /api/v1/system/health` is unauthenticated.
* **Errors:** every error is `{"error": {"code", "message", "details"}, "request_id"}`, and every response carries `X-Request-ID`. Internals never leak: an unexpected error returns `internal_error`.
* **Long-running work:** `POST /api/v1/workflows/runs` returns `202` with a run in state `queued`, `requires_approval`, `running`, `succeeded`, `failed` or `cancelled`. Poll `GET /api/v1/workflows/runs/{id}`.
* **Idempotency:** send `Idempotency-Key` on `POST /datasets`, `POST /evidence/claims` and `POST /workflows/runs`. Reusing a key with a different body returns `409 idempotency_key_reused`.
* **Paths:** server-side file paths must be inside `GENESIS_DATA_ROOT` (datasets) or `GENESIS_ARTIFACTS_ROOT` (models).

## Namespaces

| Namespace | State | Main operations |
|---|---|---|
| `/system` | implemented | health, readiness, capabilities, module registry |
| `/datasets` | implemented | register, versions, checksum verify, QC job |
| `/models` | implemented | register, versions, evaluations, lifecycle transitions |
| `/evidence` | implemented | claims, sources, links, promotion, status |
| `/knowledge-graph` | implemented | edges, neighbours with maturity filter |
| `/workflows` | implemented | definitions, blueprint templates, runs, cancel, rerun |
| `/governance` | implemented | approvals, audit, audit verification, permission matrix |
| `/aging` | implemented | AGE-X health, prediction, workflows |
| `/experiments` | implemented | records, readiness validation, fail-closed simulation |
| `/reports` | implemented | run report with passport and output re-verification |
| `/benchmarks` | implemented (definitions) | benchmark specifications |
| `/omics`, `/genomics`, `/causal`, `/targets`, `/molecules`, `/structures`, `/pharmacology`, `/biomarkers`, `/digital-twins`, `/quantum`, `/agents`, `/literature`, `/synthetic-biology`, `/microbiome`, `/resistance`, `/lab`, `/manufacturing`, `/frontier` | planned | `501 module_not_implemented` with the registry entry |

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

Every value comes from the registry and the model. Probabilities are never fabricated, and with no eligible model the endpoint returns `409 no_eligible_model`.
