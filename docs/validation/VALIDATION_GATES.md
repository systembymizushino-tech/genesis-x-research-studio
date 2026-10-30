# Validation and scientific quality gates (blueprint section 13)

| Category | Checks | Implementation |
|---|---|---|
| Data quality | missingness, invalid values, schema, duplicates, metadata | `genesis_x_validation.quality`, `genesis_x_data.quality.run_anndata_qc` |
| Statistical validity | unit of analysis, multiple folds, uncertainty | group-level metrics, `summarize_folds(overlapping=True)`, `effective_sample_size` |
| Leakage prevention | donor/sample/group-aware splitting | `genesis_x_validation.splitters` (every split asserts no group overlap); `tests/leakage` |
| Generalization | independent datasets, external cohorts | evaluation records carry `independent`; "validated" statuses require one |
| Model reliability | calibration, error analysis, OOD | `genesis_x_validation.calibration`; OOD detection planned |
| Biological validity | plausibility, cell-type context, competing mechanisms | composition audit flags potential confounders; claims carry alternatives and contradictions |
| Molecular validity | identity, structure, assay context | planned with Domains F/G |
| Experimental validity | controls, protocol versions | experiment readiness gate; experiment records; full assay QC planned |
| Operational reliability | API compatibility, failed-job recovery, reproducible builds | contract tests, resumable workflows, `requirements/lock.txt` |
| Governance | permissions, licenses, approvals, audit | `genesis_x_governance`, dataset permitted uses checked before scheduling |

## AGE-X specific checks (all enforced)

- Donor identity is recorded and checked: each donor must map to a single label.
- Cross-validation folds are summarised with an explicit "not independent" note. Independent validation is a separate evaluation record.
- Cell-type composition differences are flagged as **potential confounders**, never assigned as the cause of errors.
- Undefined or infinite F-scores are counted per fold. They are ranked by a documented procedure: NaN goes last, and +inf is kept and reported.
- Feature-selection frequency is reported with the caveat that it is not biological importance.
- Chronological age-stage prediction is labelled as such in every response, separately from biological age, senescence and rejuvenation.
- Inference compatibility (checksum and lifecycle) is checked separately from evaluation.
- A claim cannot pass E1 without independent evidence, or E2 without experimental evidence.
