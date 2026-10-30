# AGE-X results before the 30 Oct 2026 rebuild (historical record)

> **Reproduced on 30 Oct 2026.** The rebuilt platform reran all four analyses on the byte-identical dataset. Pseudobulk and gene stability match exactly; the single-split and 24-split numbers match to within 0.01 because of a library-level optimizer difference. See `AGE_X_RERUN_2026-10-30.md`.

The model artifacts, prediction CSVs and JSON reports summarised here were **permanently deleted** at the owner's request during the rebuild. Only this text record remains. These numbers cannot be re-verified from files in this repository. Treat them as a reference to reproduce, not as current evidence.

**Dataset:** Tabula Muris Senis liver, Smart-seq2, read from `/home/geronet/AGE-X/data/processed/tms_liver_smartseq2.h5ad` (inside WSL). It has 2,859 cells, 52,392 genes and 9 donors:

| Stage | Donors |
|---|---|
| 3 month-old stage | 3_9_M, 3_11_M, 3_56_F, 3_57_F |
| 18 month-old stage | 18_45_M, 18_46_F, 18_53_M |
| 20 month-old stage and over | 24_58_M, 24_59_M |

**Protocol (all analyses):** log1p(CPM), then variance filter, SelectKBest (F-test, 500 genes), scaling and balanced logistic regression, all fitted on training donors only.

| Analysis | Unit | Result |
|---|---|---|
| v2 single split (held out 18_45_M, 24_59_M, 3_57_F) | cells (794) | accuracy 0.480, balanced 0.540 |
| v2 single split | donors (3) | 2 of 3 correct (18-month donor misclassified) |
| All 24 one-donor-per-class splits | cells, per fold | accuracy 0.525 ± 0.055, balanced 0.575 ± 0.079 |
| All 24 splits | donors, per fold | accuracy 0.764 ± 0.183 (range 0.33–1.00) |
| Hepatocyte pseudobulk, leave-one-donor-out | donors (9) | 7 of 9 correct; accuracy 0.778, balanced 0.722 (18_46_F → 20+; 24_58_M → 3-month) |
| Hepatocyte gene-stability audit (1,162 cells, 9 folds × 500 genes) | genes | 2,399 unique genes selected; 37 in every fold; 181 in ≥ 75% of folds |

**Caveats recorded at the time:**
- Predicts observed age-stage labels only, not biological age, senescence, causality or rejuvenation.
- Nine donors: every estimate is highly uncertain. The 24 folds overlap and are not independent studies.
- Cells within a donor are correlated, so cell-level metrics overstate the effective sample size.
- Selection frequency is not biological importance. F-scores were unstable with few donors: folds 4 and 5 raised runtime warnings.
- Not clinical or production validation.

**Software note:** the deleted v1/v2 artifacts loaded only under scikit-learn ≥ 1.8. Under 1.7 they failed with `LogisticRegression has no attribute multi_class`.

## How to reproduce in the rebuilt platform

1. Register the dataset and version (from WSL, with `GENESIS_DATA_ROOT=/home/geronet/AGE-X/data`):
   `POST /api/v1/datasets`, then `POST /api/v1/datasets/{id}/versions` with `path` set to the H5AD.
2. Submit `aging.train_stage_classifier`, `aging.evaluate_all_donor_splits`, `aging.pseudobulk_evaluation` and `aging.gene_stability_audit` with `{"dataset_version_id": ...}` and `seed: 42`.
3. Compare the new reports with the table above. Differences can come from the scikit-learn version and from the stratified seed handling in the v2 protocol (the new holdout picks donors with `numpy.random.default_rng(seed)`, as before).
