# Scientific validation

## Evidence maturity (master prompt, Part 8)

| Stage | Meaning | What it takes (cumulative) |
|---|---|---|
| E0 | Proposed hypothesis | a claim |
| E1 | Computationally supported | at least one supporting analysis, model output, dataset or publication |
| E2 | Independently corroborated | supporting evidence from at least two independent sources |
| E3 | Experimentally supported | at least one supporting experimental observation |
| E4 | Independently replicated and contextually validated | experimental support in at least two independent contexts |
| E5 | Supported for a specified translational use | clinical evidence plus an approved translational review |

Claims can also be contradicted, inconclusive, retired or restricted to a context. Stages are internal evidence-management stages, not regulatory classifications. A claim's maturity never exceeds what its linked evidence supports, and nothing is promoted automatically: a reviewer promotes, and E2 and above need a reviewer who is not the author (`genesis_x_evidence.maturity`).

## Validation gates

| Category | Checks | Implementation |
|---|---|---|
| Data quality | missingness, invalid values, schema, duplicates, metadata | `genesis_x_validation.quality`, `genesis_x_data.quality`, `data.dataset_qc` |
| Statistical validity | unit of analysis, folds, uncertainty | donor-level metrics, `summarize_folds(overlapping=True)`, `effective_sample_size` |
| Leakage | donor- and group-aware splits | `genesis_x_validation.splitters` asserts no group overlap; `tests/leakage` |
| Generalisation | independent cohorts | evaluation records carry `independent`; "validated" needs one |
| Model reliability | calibration, error analysis | `genesis_x_validation.calibration`; out-of-distribution detection planned |
| Biological validity | plausibility, composition, competing explanations | composition audit; claims carry alternatives; the Scientific Falsification Engine (Domain 04) |
| Experimental validity | pre-registered tests, controls | the Domain 08 closed loop concludes by the test fixed at planning |
| Quantum claims | fair classical baselines | Domain 09 compares with exact full CI and CCSD(T) and claims no advantage when a classical method matches |
| Reproducibility | checksums, passports, audit chain | every workflow writes a passport; `integrity.reproducibility_audit` re-checks everything |
| Software | contracts, schemas, examples | `tests/contracts` (module standard, workflow specs, examples), result schemas checked on every workflow run in the tests |

## AGE-X specific checks

- Donor identity is recorded and checked: each donor maps to a single label.
- Cross-validation folds are summarised with an explicit "not independent" note; independent validation is a separate evaluation record.
- Cell-type composition differences are flagged as potential confounders, never assigned as the cause of errors.
- Undefined or infinite F-scores are counted per fold and ranked by a documented rule.
- Feature-selection frequency is reported with the caveat that it is not biological importance.
- Chronological age-stage prediction is labelled as such, separately from biological age, senescence and rejuvenation.
- Hyperparameter tuning must be nested and donor-level (`reliability.nested_cv`). Nested leave-one-donor-out keeps every class in every training set only if every class has at least 3 donors. The TMS liver data has 4, 3 and 2 donors, so nested tuning is reported as infeasible there: 2 of 9 outer folds cannot keep the 20+ month stage in an inner training set. No folds are skipped and no nested estimate is reported. The pre-specified 500-gene setting stays the primary analysis.
- Gene-count sweeps are descriptive only (`selection_permitted: false`); a setting picked from them would be optimistically biased.
- The fixed 500-gene result is rechecked by a separate evaluation loop that shares Domain 02's model-fitting code. That checks the computation, not the science; it is not an independent replication.

## Validation status by domain

<!-- generated:validation -->
| # | Domain | Validation | Acceptance criteria passed | Not yet evaluated |
|---|---|---|---|---|
| 01 | Biological data and multi-omics intelligence | software tested | 10 of 10 | — |
| 02 | AGE-X: aging and cellular resilience | evaluated on real data, exploratory | 6 of 7 | Generalises to an independent cohort |
| 03 | OMNI-GENOME-X: genomics and systems biology | evaluated on real data, exploratory | 5 of 5 | — |
| 04 | Causal biology and mechanism discovery | evaluated on real data, exploratory | 3 of 4 | Independent replication |
| 08 | Experimental science and validation | software tested | 3 of 4 | A real experiment planned, measured and concluded |
| 09 | Quantum computing and advanced computation | validated for its stated scope | 3 of 3 | — |
| 11 | Knowledge graphs and scientific intelligence | evaluated on real data, exploratory | 3 of 3 | — |
| 18 | Statistics and model reliability | software tested | 7 of 7 | — |
| 19 | Negative results and scientific integrity | software tested | 1 of 1 | — |
| 20 | Privacy, security, ethics and governance | software tested | 2 of 2 | — |
| 21 | Compute infrastructure and MLOps | software tested | 2 of 2 | — |
| 22 | Laboratory automation | software tested | 5 of 5 | — |
| 23 | Product, manufacturing and therapeutic development | software tested | 4 of 4 | — |
| 24 | Research orchestration and decision intelligence | software tested | 3 of 3 | — |
| 25 | Frontier research extensions | software tested | 4 of 4 | — |
<!-- /generated -->

Definitions: *software tested* means the code is tested but no scientific claim is made from real data; *evaluated on real data, exploratory* means results exist on real data and are reported as exploratory; *validated for its stated scope* means results were checked against exact or independent references within a stated scope. No domain is validated beyond its scope. A module's definition of done is in `docs/architecture/DEFINITION_OF_DONE.md`.
