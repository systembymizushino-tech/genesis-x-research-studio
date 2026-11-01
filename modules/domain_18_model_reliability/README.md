# Domain 18: Statistics and model reliability (Scientific Evidence Maturity Score)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/benchmarks`
- Dashboard: `/models`
- Source: `modules/domain_18_model_reliability`, `packages/genesis_x_validation`, `packages/genesis_x_evidence/maturity.py`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Statistical machinery every domain uses to avoid fooling itself: donor- and group-aware splits that refuse leakage, metrics reported against baselines, calibration, composition audits and effective sample sizes (`genesis_x_validation`), and the Scientific Evidence Maturity Score (`genesis_x_evidence.maturity`). This module owns the benchmark registry: each benchmark declares its dataset, unit of analysis, protocol workflows, baselines and metrics before any result claims performance.

### Nested donor-level cross-validation (R-1)

`genesis_x_validation.nested` plans single-level and nested leave-one-group-out before anything is fitted. The plan lists every outer and inner fold, the donors on each side and the donors per class. A design is refused (`ReadinessError`, with the whole plan) when any training set would lack a class; folds are never skipped. Nested leave-one-group-out is feasible only with at least 3 groups in every class.

- `group_cv_fixed`: one pre-specified setting, no tuning.
- `group_cv_sweep`: every grid setting on the same folds, labelled `descriptive_only: true`, `selection_permitted: false`; nothing is selected.
- `nested_group_cv`: each outer fold picks its setting by pooled inner-validation balanced accuracy (accuracy is secondary; ties go to the first setting in grid order), then scores the held-out group once. The best-of-grid "naive" score is reported as a descriptive optimism gap, which can be negative.

The engine passes only row slices to `fit_predict(X_train, y_train, X_eval, params, seed)`, so every fitted transform runs inside the training fold.

Workflow `reliability.nested_cv` applies this to AGE-X hepatocyte pseudobulk profiles (one per donor). On the TMS liver data (4, 3 and 2 donors per stage) it reports `nested_tuning_infeasible`. It also reruns the fixed 500-gene analysis and compares it, prediction by prediction, with every recorded `aging.pseudobulk_evaluation` run on the same dataset version and settings. That is an independent evaluation-loop check that shares Domain 02's model-fitting implementation, not an independent scientific replication. Recorded results are read after their stored checksum is re-verified and never modified. Finally it sweeps 50, 100, 250, 500 and 1000 genes descriptively.

```bash
genesis-x run reliability.nested_cv --dataset tms_liver_smartseq2
```

Outputs: `nested-cv-report.json` (schema `NestedCVReport`), `fold-plan.csv`, `fixed-setting-predictions.csv`, `descriptive-sweep.csv`, `donors.csv` and a reproducibility passport.

The newest report is served read-only at `GET /api/v1/benchmarks/nested-cv` (add `?result_id=` for an older one). The `/models` page shows it: the fold plan with every donor's side in every outer fold (expand a fold for its inner folds), the donors and cells per stage, the fixed-setting check with each recorded run it was compared with, and the gene-count sweep in its pre-set grid order, with no setting highlighted.

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_18_model_reliability/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_18_model_reliability/tests` (benchmarks; nested cross-validation)
- `tests/unit/test_validation_services.py`
- `tests/leakage/test_no_leakage.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Splits never put a donor on both sides | passed | `tests/leakage/test_no_leakage.py` |
| Every benchmark declares baselines and names registered workflows | passed | `modules/domain_18_model_reliability/tests/test_benchmarks.py` |
| No donor is on both sides of any outer or inner split; inner folds never see the outer held-out donor | passed | `modules/domain_18_model_reliability/tests/test_nested_cv.py` |
| Infeasible nested designs are refused before fitting, with every fold and reason listed; no fold is skipped | passed | `modules/domain_18_model_reliability/tests/test_nested_cv.py` |
| On pure-noise data the nested balanced accuracy is not above chance by more than 3 standard errors | passed | `modules/domain_18_model_reliability/tests/test_nested_cv.py` |
| The fixed-setting loop reproduces Domain 02's pseudobulk evaluation prediction for prediction | passed | `modules/domain_18_model_reliability/tests/test_nested_cv.py` |
| On the registered TMS liver data, the fixed 500-gene check matches every recorded pseudobulk run, and nested tuning is reported infeasible | passed | `TEST_REPORT.md` |

On the registered TMS liver data (see `TEST_REPORT.md`), nested tuning is infeasible, and the fixed 500-gene check matched both recorded pseudobulk runs exactly.

## Known limitations

- Statistical tools are exercised mainly on AGE-X's nine-donor design.
- Nested leave-one-donor-out needs at least 3 donors per class; on the AGE-X liver data (4, 3 and 2 donors) nested tuning is infeasible and no nested estimate exists.
- The fixed-setting check shares Domain 02's model-fitting code and data; it checks reproducibility of the computation, not the science.

## Gaps

- hierarchical and mixed-effects models
- nested cross-validation for designs other than leave-one-group-out at both levels
- conformal and prediction intervals
- out-of-distribution detection
- drift monitoring
