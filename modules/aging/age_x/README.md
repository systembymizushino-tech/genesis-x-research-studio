# AGE-X (Domain B) — partially implemented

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
