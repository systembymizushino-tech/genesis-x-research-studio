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

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_18_model_reliability/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_18_model_reliability/tests`
- `tests/unit/test_validation_services.py`
- `tests/leakage/test_no_leakage.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Splits never put a donor on both sides | passed | `tests/leakage/test_no_leakage.py` |
| Every benchmark declares baselines and names registered workflows | passed | `modules/domain_18_model_reliability/tests/test_benchmarks.py` |

## Known limitations

- Statistical tools are exercised mainly on AGE-X's nine-donor design.

## Gaps

- hierarchical and mixed-effects models
- nested cross-validation
- conformal and prediction intervals
- out-of-distribution detection
- drift monitoring
