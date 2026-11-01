# Domain 02: AGE-X: aging and cellular resilience (Aging Mechanism Atlas)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/aging`
- Dashboard: `/biology`
- Source: `modules/domain_02_age_x`
- Manifest: `module.yaml`, configuration: `config.yaml`

Age-stage classification from single-cell expression with donor-aware validation.

| Workflow | What it does |
|---|---|
| `aging.train_stage_classifier` | QC → one-donor-per-class held-out training with a majority-class baseline, calibration and passport → registers the model version as `evaluated` |
| `aging.evaluate_all_donor_splits` | every one-donor-per-class held-out split (overlapping folds) |
| `aging.pseudobulk_evaluation` | cell-type pseudobulk (default hepatocyte), leave-one-donor-out |
| `aging.gene_stability_audit` | how often each gene is selected across leave-one-donor-out folds |

Inference: `POST /api/v1/aging/predict` takes gene → log1p(CPM) for the model's selected genes. It serves only checksum-verified versions in an eligible lifecycle state.

**Scope:** recorded chronological age-stage labels. Not biological age, senescence, causal mechanisms, rejuvenation or clinical prediction.

**Planned (blueprint Domain B):** biological-age clocks, senescence and SASP signatures, longitudinal trajectories, cross-species comparison, and the Aging Mechanism Atlas.

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: TrainingReport, AllDonorReport, PseudobulkReport, GeneStabilityReport

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_02_age_x/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_02_age_x/tests`
- `tests/leakage/test_no_leakage.py`
- `tests/end_to_end/test_research_flow.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| No donor's cells on both sides of any split | passed | `tests/leakage/test_no_leakage.py` |
| Beats the majority-class baseline on held-out donors (real data) | passed | `docs/validation/AGE_X_RERUN_2026-10-30.md` |
| Accuracy survives an exact label-permutation test (real data) | passed | `modules/domain_04_causal_biology/README.md` |
| Generalises to an independent cohort | not evaluated | no second cohort is registered |

## Dependencies

- tms_liver_smartseq2: registered (9 donors: 4 at 3 months, 3 at 18 months, 2 at 20 months and over)
- scikit-learn>=1.8: available (artifacts pickled with 1.8+ fail under 1.7)
- TMS all tissues (tier 2): missing (for tissue-specific ageing)

## Known limitations

- Nine donors from one tissue; the oldest group has two donors and both are male.
- Predicts recorded chronological age-stage labels, not biological age or senescence.
- Accuracy survives an exact label permutation (p = 0.011), but the every-fold gene list is no more stable than under shuffled labels (p = 0.535).

## Gaps

- biological-age estimation
- DNA methylation, proteomic and metabolomic clocks
- Aging Mechanism Atlas (hallmark to intervention)
- senescence and SASP analyses
- tissue-specific and longitudinal ageing
- independent-cohort replication
