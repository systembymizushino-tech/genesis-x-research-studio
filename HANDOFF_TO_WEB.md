# Handoff to the web app

Backend changes the dashboard (`apps/web`) does not show yet. The backend track does not edit `apps/web`; each entry says what exists, where to read it, and what a page must not imply.

## 1 Nov 2026: Domain 18 R-1, `reliability.nested_cv`

**What exists:** the workflow `reliability.nested_cv` (owned by Domain 18) and the result type `reliability_nested_cv_report` (schema `modules/domain_18_model_reliability/schemas.py:NestedCVReport`). There is no new API route.

**How to get the data with existing routes:**

- Submit: `POST /api/v1/workflows/runs` with `{"workflow_id": "reliability.nested_cv", "inputs": {"dataset_version_id": "..."}}`.
- Results of a run: `GET /api/v1/reports/runs/{run_id}`. The JSON is the result whose `result_type` is `reliability_nested_cv_report`.
- The protocol is listed under `bench.age_x.tms_liver_stage` at `GET /api/v1/benchmarks`.

**Fields a page would use** (in `nested-cv-report.json`):

| Field | Meaning |
|---|---|
| `status` | `nested_tuning_infeasible` or `completed_nested_evaluation` |
| `effective_sample_size` | donors, cells, donors and cells per class |
| `feasibility.nested.outer[]` | every outer fold: held-out donor, training donors per class, `feasible`, `reasons`, and its `inner[]` folds |
| `feasibility.infeasible_outer_folds` and `feasibility.explanation` | the folds that block nesting, and why |
| `fixed_configuration_check` | the 500-gene rerun: `status`, `metrics`, `predictions`, and `comparisons[]` (one per recorded run, with `payload_sha256_verified`, `predictions_identical`, `metrics_identical`) |
| `descriptive_sweep.settings[]` | balanced accuracy, accuracy and recall per class for each gene count; `descriptive_only: true`, `selection_permitted: false` |
| `nested` | `null` when infeasible; otherwise per-fold choices, inner scores, outer metrics and `naive_comparison` |
| `limitations` | shown with any number |

**A natural place:** the `/models` page (Domain 18's dashboard).

**What a page must not imply:**

- No winner in the sweep. Don't highlight, sort to the top or badge the best gene count.
- On AGE-X there is no nested accuracy. Show the infeasibility and its reason, not an empty metric.
- Label the fixed-setting check "independent evaluation-loop check (shares Domain 02's model-fitting code)", never "replication".
- The majority-class baseline scores 0 under leave-one-donor-out by construction; show its `note`.

The Vercel snapshot needs the run recorded (`npm run snapshot`) before the read-only site can show it.
