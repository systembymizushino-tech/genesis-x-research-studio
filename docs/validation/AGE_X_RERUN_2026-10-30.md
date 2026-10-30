# AGE-X rerun on the rebuilt platform vs. pre-rebuild results (30 Oct 2026)

**Bottom line:** the rebuilt platform reproduces the pre-rebuild AGE-X results. Two of the four analyses match exactly. The other two match in design (same donors, splits and genes) and differ only in the 3rd decimal, because the logistic-regression optimizer converged to a slightly different solution. No scientific conclusion changes.

## Inputs

| Item | Value |
|---|---|
| Dataset | `tms_liver_smartseq2.h5ad` (Tabula Muris Senis liver, Smart-seq2), 2,859 cells, 9 donors |
| SHA-256 | `9e38dbb199402d34cb5419d4ba1457b01454e45c3e26ab2221b6334df20a58a1`, identical to the checksum recorded inside the deleted v1/v2 model artifacts |
| Registered as | dataset `tms_liver_smartseq2`, version `2026-09-29`, URI `data://processed/tms_liver_smartseq2.h5ad`, license CC BY 4.0 |
| Code | commit `06c04478` (clean working tree) |
| Environment | Python 3.13.18, scikit-learn 1.9.1, SciPy 1.18.1 |
| Seed / features | 42 / 500 genes per fold |

| Workflow | Run ID |
|---|---|
| `aging.train_stage_classifier` | `run_03h58g5lv693yyoxduz4jhvvn` (model version `mdv_03h58g64d0jdcozza8z8809bq`, lifecycle `evaluated`) |
| `aging.evaluate_all_donor_splits` | `run_03h58g64gy5fb8cbeuj63mm9u` |
| `aging.pseudobulk_evaluation` | `run_03h58g909udgrb2acx6ob2lif` |
| `aging.gene_stability_audit` | `run_03h58g969oondea76v9uea3hx` |

Every run folder in `var/results/<run_id>/` has a reproducibility passport with the input and output checksums.

## Comparison

| Analysis | Metric | Before rebuild | Rerun | Match |
|---|---|---|---|---|
| Single split | held-out donors | 18_45_M, 24_59_M, 3_57_F | 18_45_M, 24_59_M, 3_57_F | exact |
| Single split | non-constant training genes | 17,115 | 17,115 | exact |
| Single split | selected genes (500) | — | identical gene list | exact |
| Single split | cell accuracy (794 cells) | 0.4798 | 0.4736 | −0.0063 |
| Single split | cell balanced accuracy | 0.5400 | 0.5328 | −0.0073 |
| Single split | donor accuracy (3 donors) | 2 of 3 (18_45_M wrong) | 2 of 3 (18_45_M wrong) | exact |
| All 24 splits | cell accuracy, mean ± SD | 0.5254 ± 0.0551 | 0.5249 ± 0.0555 | −0.0005 |
| All 24 splits | cell balanced accuracy, mean ± SD | 0.5754 ± 0.0792 | 0.5745 ± 0.0791 | −0.0009 |
| All 24 splits | donor accuracy, mean ± SD | 0.764 ± 0.183 | 0.750 ± 0.177 | 1 of 72 donor-fold calls changed |
| All 24 splits | donor accuracy range | 0.33–1.00 | 0.33–1.00 | exact |
| Hepatocyte pseudobulk | cells / donors | 1,162 / 9 | 1,162 / 9 | exact |
| Hepatocyte pseudobulk | donor accuracy / balanced | 0.778 / 0.722 | 0.778 / 0.722 | exact |
| Hepatocyte pseudobulk | per-donor predictions | 18_46_F → 20+, 24_58_M → 3 mo, others correct | identical | exact |
| Gene stability | unique genes / in every fold / in ≥ 75% of folds | 2,399 / 37 / 181 | 2,399 / 37 / 181 | exact |
| Gene stability | non-constant genes per fold, folds with F-test warnings | as before; folds 4, 5 | identical; folds 4, 5 | exact |

## Why the single-split and 24-split numbers differ slightly

- The pipelines are identical up to the classifier: the same donors are held out, the same 17,115 genes are non-constant and the same 500 genes are selected. The scaling factors are equal.
- Re-scoring the **old v2 model** on the same held-out cells under the current software gives exactly the historical 0.4798. The data and the evaluation are therefore unchanged.
- The difference comes from the fit itself. Logistic regression (L-BFGS) converged in 143 iterations now versus 164 before, and the coefficients differ by at most 0.09. Raising the iteration limit to 10,000 changes nothing.
- scikit-learn is the same version (1.9.1; no version warning when loading the old artifact). The most likely cause is a different SciPy/NumPy build in the old WSL environment. Optimizer tolerances let both solutions count as converged, and 5 of 794 borderline cells flip label.
- Practical consequence: cell-level metrics can move by about 0.01 between environments, so they should always be reported with the environment, which the reproducibility passport now does. Donor-level conclusions are stable.

## What the rerun adds that the old reports lacked

- **Baseline:** a majority-class predictor gets 1 of 3 held-out donors (0.33). The model's 2 of 3 is above it, but with three donors this is not a meaningful margin.
- **Calibration:** expected calibration error at cell level is 0.41. The model's probabilities are strongly overconfident and should not be read as probabilities.
- **QC flags:**
  - the "20 month-old stage and over" class has only 2 independent donors
  - hepatocyte and hepatic sinusoid endothelial proportions differ between age classes; these are flagged as potential confounders, not as causes of error
- **Feature scores:** no undefined or infinite F-scores in the single-split fit.

## Scientific reading (unchanged)

These models classify recorded chronological age-stage labels in nine mice. Two analyses agree that 18_46_F and 24_58_M look atypical for their labels. With three age classes and two to four donors each, none of this generalizes. The claim stays at evidence stage **E1 (computationally supported)** until an independent cohort is evaluated, for example the GTEx human tissues or other TMS tissues in tier 2 of `datasets/manifest.yaml`. Moving to E2 needs that cohort; E3 needs experimental data.
