# Test report

## 3 Nov 2026, Domains 01, 02 and 03

**Result: 254 passed, 0 failed, 0 skipped** in the cloud copy (229 before; 25 new: 12 in Domain 01, 7 in Domain 02, 6 in Domain 03).

### New tests

| File | What it checks |
|---|---|
| `domain_01/tests/test_audit.py` (12) | <ul><li>Low libraries are flagged within their donor, and missing metrics are reported.</li><li>Planted heterotypic doublets score above singlets.</li><li>One mode of simulated scores sets no threshold; too few cells are not scored; Otsu splits two modes.</li><li>A planted donor effect is found and age nested in donor is reported.</li><li>Stage labels harmonise to months; cell types map by exact name or synonym only; compatibility requirements per use.</li><li>Series-matrix parsing drops contact fields; QC fails on truncation and non-beta values.</li><li>All four workflows run end to end on synthetic data.</li></ul> |
| `domain_02/tests/test_mechanisms.py` (7) | <ul><li>A planted set is beyond matched random sets; a global shift of every gene is not.</li><li>Up and down are read against random sets, not the sign of rho.</li><li>The clock finds planted CpGs and has no skill on random ages.</li><li>Screening and fitting never see held-out samples.</li><li>Acceleration removes regression to the mean.</li><li>The clock needs a passed QC.</li><li>The atlas, senescence and signature workflows report what they cannot score.</li></ul> |
| `domain_03/tests/test_expression.py` (6) | <ul><li>Over six simulations, planted genes are recovered (power above 0.7, false discoveries below 10%, 4 to 7% of null p-values below 0.05).</li><li>No signal gives almost no calls.</li><li>STRING ids map through GENCODE.</li><li>A planted module beats degree-matched sets.</li><li>GWAS groups use genome-wide significance and exact matches.</li><li>The workflows and API run end to end.</li></ul> |

### Real data (cloud copy of the owner's records)

Data: TMS liver Smart-seq2 (2,859 cells, 9 mice), TMS adipose (12,398 cells, 15 mice, four depots) and bone marrow (14,517 cells, 13 mice), and GSE40279 (656 blood methylation arrays). STRING v12.5, the GWAS Catalog, the Human Protein Atlas and DrugAge were copied from the owner's data folder. Each file's SHA-256 matched the owner's download record.

**Domain 01**

| Workflow | Result |
|---|---|
| `data.single_cell_audit` | <ul><li>Liver: 136 cells flagged, 3 doublets.</li><li>Adipose: 295 flagged, 6 doublets.</li><li>Bone marrow: 418 flagged, 17 doublets.</li><li>Cell type explains 60 to 67% of PCA variance, donor 6 to 17% and age 2 to 5%.</li><li>In every dataset each donor has one age, so donor and age effects cannot be separated (reported, not corrected).</li></ul> |
| `data.compatibility` | <ul><li>Every cell type maps to the Cell Ontology.</li><li>All three datasets share mice (adipose and bone marrow share 13), so none can replicate another.</li><li>Gene overlap 0.96 to 1.0.</li></ul> |
| `data.harmonised_pseudobulk` | 477 donor x tissue x cell-type profiles on 51,790 shared genes, in six tissues |
| `data.methylation_qc` (`run_03h62mrdwxjci7u60q8c1t0cu`) | Passed: 656 samples, 473,034 probes, no missing values, ages 19 to 101. The cached matrix is recorded by SHA-256. |

**Domain 02**

| Workflow | Result |
|---|---|
| `aging.methylation_clock` (`run_03h62mx69uk9hjhvopheo8i2u`) | <ul><li>Held-out MAE 3.32 years against 11.91 for the mean-age baseline; r = 0.949; calibration slope 0.90.</li><li>Final model: 878 CpGs. 121 CpGs were chosen in all 10 outer folds.</li><li>Age-adjusted acceleration differs by site (ANOVA p = 0.0035) and by ethnicity (1.5 years, p = 1.4e-5), not by sex (p = 0.12).</li><li>Trained on one ethnicity, MAE is 3.6 and 6.1 years on the other.</li><li>The cached matrix verified; an earlier run on the same matrix gave identical predictions.</li></ul> |
| `aging.mechanism_atlas` (`run_03h62r2e3b3fef79ognu1enl8`) | <ul><li>11 hallmarks scored in 40 contexts; dysbiosis has no source.</li><li>Nearly every set falls with age, and so do matched random sets (median rho about -0.48 for both), so hallmarks are read against random.</li><li>55 of 440 hallmark-context pairs are beyond random: 28 above and 27 below.</li><li>Mitochondrial dysfunction moves most: 10 below random and 5 above.</li></ul> |
| `aging.senescence_scores` (`run_03h62r56g7echlpgmm64wainr`) | <ul><li>CellAge inducers are above random in 8 of 40 contexts and below in none.</li><li>The SASP proxy is above in 4 and below in 1.</li></ul> |
| `aging.tissue_signatures` (`run_03h62jggok8zijg8un06w6hd2`) | <ul><li>4,163 genes significant somewhere.</li><li>188 are shared across tissues in the same direction (for example Cfl1, up in 14 contexts across four tissues).</li><li>5 of AGE-X's stable genes are age-associated in another tissue.</li></ul> |

**Domain 03**

| Workflow | Result |
|---|---|
| `genomics.pseudobulk_de` (`run_03h62iyfl2igfqxt5de3q7vzv`) | <ul><li>36 contexts tested (20+ months against 3 months); 25 skipped for too few donors.</li><li>5,431 gene changes at FDR 0.05.</li><li>Bone marrow haematopoietic stem cells have the most: 391 up, 1,342 down.</li></ul> |
| `genomics.network_genetics` (`run_03h62izglhs3018oto9e3sh3h`) | <ul><li>97.5% of STRING mouse proteins map to genes.</li><li>12 of 15 contexts' age-associated genes interact more than degree-matched random sets. Liver hepatocytes: 593 links among 104 genes, 5.9 times random.</li><li>Of 120 genetic tests, one passes FDR 0.05: type 2 diabetes GWAS genes in bone marrow stem cells (1.25-fold, FDR 0.017).</li><li>Longevity and ageing-rate GWAS genes are not enriched in any context.</li></ul> |

**Spot checks against sources**

- **STRING links:** recounted independently from the raw STRING and GENCODE files, the liver hepatocyte hits have the same 593 links among the same 104 genes.
- **Clock error:** recomputed from the per-sample prediction file, it gives the same MAE and r.

**Safety:** every historical result file had the same SHA-256 before and after these runs.

### Fixes made while checking

- The shared dataset QC step had stopped recording its result inside other workflows, which broke the end-to-end test; restored.
- The atlas counted "up" and "down" by the sign of rho while the dashboard used the side of the random distribution; both now use the random distribution (new test).
- The clock's first real runs used a QC run made before cached-matrix checksums existed; QC and clock were rerun, and the cache now verifies.
- The `/expression` network collapsed into one clump; it is now laid out by module.
- At 390 px, `/datasets`, `/expression` and `/ageing` overflowed by up to 249 px (segmented switches, a wide drop-down); the overflow is now 2 px, as on other pages.

### Dashboard

- **Build:** `npx tsc --noEmit` passed and `npm run build` succeeded.
- **Pages:** `/datasets`, `/ageing` and `/expression` rendered in production with no console errors.

## 2 Nov 2026, Domain 25 (Y): Frontier research extensions

**Result: 229 passed, 0 failed, 0 skipped** in the cloud copy (219 before; 9 new module tests and 1 new example test).

### New tests (`modules/domain_25_frontier_research/tests/test_frontier.py`, 9)

| Test | What it checks |
|---|---|
| Finite-sample rule | `min_calibration_size` is 9, 4 and 19 at α = 0.10, 0.20 and 0.05. With 8 scores at α = 0.10 the threshold is infinite (rank 9 of 8); with 9 it is the 9th smallest. |
| Scores and sets | LAC and APS scores by hand; a finite threshold rules labels out, an infinite one keeps all |
| Coverage, LAC and APS | Over 300 synthetic draws (30 calibration, 20 test, an informative but imperfect model), observed coverage at α = 0.20 is at least 0.79 and at most the theoretical upper bound plus 0.02; mean set size is between 1 and 3 |
| Too few items | Nine items at α = 0.10: every threshold infinite, every set full, no empty sets, and a coverage interval whose lower end is below 0.7 |
| Empty sets | A donor whose score exceeds the others' threshold gets an empty set, counted as a miss and in `empty_sets` |
| Horizon criteria | No record gives `no_source`; zero advantages in five benchmarks triggers the kill criterion and flags the entry without changing its status; a found advantage meets the advance criterion; a manual kill criterion blocks the automatic flag |
| Register | Every entry has both kinds of criteria. With crafted facts: the ageing clock has 1 of 2 kill criteria triggered and no flag; 9 donors do not meet the 10 needed for 90% sets; Domain 12 is `no_source`; organoid criteria need a person. |
| API and workflows | On synthetic data: no report before the run; the calibration-size endpoint; the conformal report (finite only at α 0.2 and 0.3, full sets at 0.1); the horizon criterion cites the conformal result; a 404 for an unknown entry; `frontier.horizon_review` succeeds |

### Real data (cloud copy of the owner's records)

`frontier.conformal_agex` on TMS liver Smart-seq2, hepatocyte pseudobulk, 9 donors (`run_03h5soh7j6whmmuz0p4wcuru9`):

| Score, α | Covered | 95% interval | Mean set size (of 3) | Empty sets |
|---|---|---|---|---|
| LAC and APS, 0.10 | 9 of 9 | 0.66 to 1.00 | 3.00: infinite threshold, every set full | 0 |
| LAC, 0.20 | 8 of 9 | 0.52 to 1.00 | 1.33 | 0 |
| LAC, 0.30 | 7 of 9 | 0.40 to 0.97 | 1.22 | 0 |
| APS, 0.20 | 8 of 9 | 0.52 to 1.00 | 1.78 | 1 (24_59_M) |
| APS, 0.30 | 7 of 9 | 0.40 to 0.97 | 1.44 | 2 (24_59_M, 3_11_M) |

- **Verdict:** informative sets are possible only at α ≥ 0.2 with 9 donors; 90% sets need at least 10.
- **Held-out top guesses:** wrong for 18_46_F (18 months, called 20 months and over) and 24_58_M (20 months and over, called 3 months), right for the other 7. With LAC at α = 0.2 the set still covers 18_46_F; it misses 24_58_M.
- **APS empty sets:** the two most confident donors (p = 1.00 and 0.99) score above the threshold from the other donors, so non-randomised APS gives them empty sets. LAC has none here.
- **Determinism:** an earlier run of the same code before `empty_sets` was added (`run_03h5sk163jv4mgmcv8d7dvaz3`) gave identical probabilities and sets.
- **Safety:** every historical result file had the same SHA-256 before and after both runs.

`frontier.horizon_review` (`run_03h5soigtxpkbgalzrdoz6oo2`):

| Entry | Result |
|---|---|
| Quantum advantage | Kill criterion triggered: 5 benchmarks up to 14 qubits, advantage in 0. **Flagged for review**; status unchanged. |
| Ageing clock | Accuracy beats shuffled labels (p = 0.0111, met); gene stability falsified (p = 0.535, triggered); replication not run. 1 of 2 kill criteria, no flag. |
| Self-driving lab | Optimiser beats random on both functions (20 of 20 paired seeds each, met); no campaign has measurements yet |
| Conformal sets | 9 donors; 10 needed (not met). The kill criterion needs a person. |
| AI debate, liver twin | `no_source`: Domains 12 and 10 are not built |
| Organoids | Every criterion needs a person |

### Dashboard

- **Build:** `npx tsc --noEmit` passed and `npm run build` succeeded.
- **Production check:** `/frontier`, `/frontier?alpha=0.1` and `/frontier?entry=organoid_ageing_models` rendered with no console errors.
- **Hologram:** seven stars with their criteria. The quantum star is red (flagged). The donor strip shows full sets at α = 0.1 and the missed donor in red at 0.2, with an empty slot for the tenth donor.
- **Interaction:** hovering a star shows its tooltip; clicking it opens the information panel in explore mode (34 objects).
- **Phone width:** at 390 px the tables scroll inside their panels and page overflow is 2 px, as on `/portfolio` and `/readiness`.

## 1 Nov 2026, Domain 24 (X): Research Portfolio Intelligence Engine

**Result: 219 passed, 0 failed, 0 skipped**, both in the cloud copy and on the owner's machine (215 before; 4 new). On the owner's machine, Domains 23 and 24 were applied together and run in seven batches, counted from JUnit reports: 24, 23, 27, 62, 6, 8 and 69.

| Test | What it checks |
|---|---|
| Empty records | No headline and no items: nothing is invented |
| Policy and value | A pending approval comes first by policy. Experiments come next by bits per 100 cost; already-planned and zero-value candidates are excluded and ties are flagged. Reordering the policy reorders the lanes. |
| Other lanes | Integrity lists changed files, unreachable files and failed runs never rerun. Evidence gaps come from the readiness levers. The data lane lists datasets by domains served; controlled-access sources are never offered for download. |
| API and workflow | On synthetic records: the live board and programmes for all 25 domains; the readiness gap appears once a stability run exists; the `portfolio.review` snapshot is schema-checked |

**Real data** (`run_03h5or35f5cfgwlfh8zw38s4g`, cloud copy of the owner's records):

- **Headline:** "1 recorded file not reachable on this host" (the DrugAge file the integrity audit could not open here).
- **Experiments:** 8, all tied at 0.1695 bits per 100 cost units.
- **Evidence gap:** 1, "Survives falsification", where 37 candidates would rise.
- **Data:** 8 datasets. The top one is GTEx v10 gene TPM, which serves 3 domains.
- **Safety:** historical result files were unchanged; only the new run's 3 files were added.

**Dashboard:**
- `npx tsc --noEmit` passed.
- `/portfolio` rendered with the hologram and every panel.
- At 390 px, the page's horizontal overflow is 2 px on `/portfolio`, `/readiness` and `/lab`.

## 1 Nov 2026, Domain 23 (W): Candidate-to-Development Readiness Model

**Result: 215 passed, 0 failed, 0 skipped** in the cloud copy (208 before; 6 new module tests and 1 new example test). On the owner's machine it was tested together with Domain 24 (219 passed; see above).

### New tests (`modules/domain_23_manufacturing/tests/test_readiness.py`, 6)

| Test | What it checks |
|---|---|
| Ladder | Ten rungs; tractability and safety are `no_source`; every criterion carries an evidence list |
| Falsified gene list | Blocks a strong candidate at level 1 as `contradicted`, cites the p-values, and still reports the plausibility and chemical-matter rungs above it |
| Climbing | Each step raises the level only once its evidence is linked: <ol><li>planned without a released plate: still 3;</li><li>released plate: 4;</li><li>concluded positive: 5;</li><li>E2 claim: 6, then stops at the no-source rung.</li></ol>A negative conclusion is `contradicted`. |
| Partial evidence | Selection in 6 of 9 folds blocks at rung 1; no ortholog means not met; no graph means `no_source` |
| Portfolio | Level counts, the highest-leverage blocker, what-if levels, and a no-source rung that cannot be lifted by assumption |
| Workflow and API | On synthetic data: <ol><li>live view before and after a stability run;</li><li>the `readiness.assess` snapshot (schema-checked);</li><li>"changed since snapshot" is empty;</li><li>per-candidate view, a 404 for a non-candidate, and the ladder.</li></ol> |

### Real data (`run_03h5omv9ooj9p8ephobgungzf`, cloud copy of the owner's records)

| Item | Result |
|---|---|
| Candidates | 37 AGE-X every-fold genes. The 15 Experiment Value candidates are among them. |
| Levels | All 37 are at level 1: reproducible signal, selected in 9 of 9 folds. |
| Blocker | Rung 2 is `contradicted` for all 37. The falsification battery found: <ul><li>the every-fold list is no better than shuffled labels (p = 0.535);</li><li>it is no more coherent than matched random gene sets (p = 0.164);</li><li>sex balance across age groups is falsified.</li></ul> |
| Above the blocker | 11 have biological plausibility (a human ortholog plus an ageing annotation or Hetionet disease link). 5 have compounds binding the human target in Hetionet: Pla2g4a 9, Mapt 3, Abcc1 46, Prkg2 1, Slc1a4 1. |
| Lever | If rung 2 were met for all 37: 26 would reach level 2 and 11 level 3. |
| Spot check | MAPT's Hetionet compound neighbours (`Gene::4137`, CbG) are docetaxel, lansoprazole and paclitaxel, the same 3 the report lists. |
| Safety | Every historical result file had the same SHA-256 before and after the run. |

### Dashboard

- **Build:** `npx tsc --noEmit` passed and `npm run build` succeeded.
- **Production check:** `/readiness` rendered with no console errors.
- **Hologram:** 37 towers; the shared blocker is drawn as a red ring at rung 2.
- **Panels:** levels and what-if, the criteria matrix with hover linking, per-candidate evidence with links, and the ladder.
- **Phone width:** at 390 px the matrix scrolls inside its panel and page overflow is 2 px.

## 1 Nov 2026, Domain 22 (V) dashboard `/lab`

**Result: 208 passed, 0 failed, 0 skipped**, in the cloud copy and on the owner's machine. On the owner's machine the batches, counted from JUnit reports, were 37, 27, 62, 6, 7 and 69; the connection dropped before the last one and it was rerun the next morning. No test was added. The release test now also checks that `GET .../simulate` returns the same path as a recorded dry run and records nothing.

Dashboard checks, run in the cloud copy against the API on the copy of the owner's database:

- **Build and console:** `npx tsc --noEmit` passed and `npm run build` succeeded. `/lab` (96-well, and 384-well without edges) rendered in the production build with no console errors.
- **Hologram:** the deck, the replay, the eleven interlock lights and the optimiser landscape were checked by screenshot.
- **Phone width:** at 390 px the plate map scrolls inside its panel. Page overflow is 2 px, the same as other pages.
- **Write flow** on a throwaway copy of the database, deleted afterwards (D-007). In the browser, as the dashboard's principal:
  1. a Domain 08 candidate was planned;
  2. its 96-well plate was stored ("Draft: interlocks pass");
  3. a dry run was recorded (645 steps, 92 tips, matches the plan);
  4. release was requested.

  A separate reviewer key approved it through the API. "Release the approved protocol" then released it, and the page showed the release record and "Download the released script".

  Finding: just after release, the page refreshed in place more slowly than the 3-second check allowed. A fresh load showed the released state.
- **Pre-existing warning:** a duplicate React key warning ("high") appears in development on `/quantum` as well as `/lab`. It does not come from this change.

## 1 Nov 2026, Domain 22 (V) backend: Human-Supervised Self-Driving Lab Controller

**Result: 208 passed, 0 failed, 0 skipped**, both in the cloud copy and on the owner's machine (188 before; 19 new module tests and 1 new example test). On the owner's machine it ran in six batches, counted from JUnit reports: 37 (Domains 18 and 22), 27, 62, 6 and 7 (examples, split), and 69.

### New tests (`modules/domain_22_lab_automation/tests/test_lab.py`, 19)

| Test | What it checks |
|---|---|
| Both formats | A 12-animal qPCR plate passes all 11 interlocks on 96 wells and on 384 wells (with and without edges): 90 reactions (72 sample wells and 18 control wells). On 96 wells without edges (60 usable) it is refused, and the refusal suggests 384 wells. |
| Seeded layouts | The same seed gives the same layout and a different seed a different one; each group's wells are reported |
| Interlocks (9 cases) | Each of these blocks the protocol, through the expected check: <ul><li>a missing no-template control</li><li>a transfer above the pipette's range</li><li>too few tips</li><li>2 °C on a 4–95 °C module</li><li>two items in one slot</li><li>a source loaded into its dead volume</li><li>a reused tip touching liquid</li><li>a well with no template</li><li>an extra mix</li></ul> |
| Overfill and reference gene | Wells ending above the reaction volume and a sample without the reference gene are caught |
| Export equals plan | The exported 96- and 384-well scripts, executed on the simulated robot, fill every well to the reaction volume with the planned tips, dispenses and mixes |
| Tampered scripts | Each of these is refused: <ul><li>a changed dispense volume</li><li>an `import os`</li><li>an over-range aspiration</li><li>one tip used across templates</li><li>a temperature out of range</li></ul> |
| Release | Through the API: <ol><li>create the protocol from a planned experiment;</li><li>dry run;</li><li>read the draft script;</li><li>release refused before any request and before approval;</li><li>the requester and an agent cannot approve;</li><li>a reviewer approves;</li><li>release;</li><li>the script carries the approval id.</li></ol>A rejected request leaves its protocol rejected. |
| Refusals | Non-qPCR or missing experiments, and a preview without a Domain 08 ranking |
| Campaign | Latin hypercube start, then GP-EI suggestions; measurements validated against the ranges; model slices; budget enforced; closing |
| Optimiser | Branin and Hartmann-3 minima reproduced; GP-EI below random search on a small paired run; best-so-far never worsens |
| Workflow and sandbox | `lab.optimizer_benchmark` runs and passes its schema; `/lab/benchmark`, the test-function surface and a sandbox run |

### Outside cross-check: the official Opentrons simulator

The exported 96-well (no edge avoidance) and 384-well (edges avoided) scripts for a 12-animal plate were run with `opentrons_simulate` from opentrons 8.3.0 (Python 3.10, in a separate environment on the owner's machine; opentrons 10.1.0 failed to import there under Python 3.10).

| Plate | Exit | Tips picked up | Aspirations | Dispenses | Mixes |
|---|---|---|---|---|---|
| 96-well | 0 | 92 | 450 | 450 | 90 |
| 384-well | 0 | 92 | 450 | 450 | 90 |

The counts agree with the GENESIS-X dry run: 92 tips, 180 transfers and 90 mixes of 3 repetitions. The Opentrons log counts each mix repetition as an aspiration and a dispense, so 180 + 90 × 3 = 450.

### Optimiser benchmark, default settings (`run_03h5ocu46nru6kjf6bm24rvw6`, cloud copy)

30 evaluations (6 Latin hypercube points, then GP-EI), 20 paired seeds, 2,000 candidates per step. This is a software test on analytic functions, not lab data.

| Function | GP-EI median final regret | Random search median final regret | GP-EI better |
|---|---|---|---|
| Branin-Hoo (2-D) | 0.0030 | 0.988 | 20 of 20 seeds |
| Hartmann-3 (3-D) | 0.0018 | 0.506 | 20 of 20 seeds |

The Wilcoxon signed-rank p was 1.9 × 10⁻⁶ for both: with 20 wins in 20 pairs, this is the smallest p-value that test can give.

## 1 Nov 2026, R-1 dashboard view and `GET /api/v1/benchmarks/nested-cv`

**Result: 188 passed, 0 failed, 0 skipped**, both in the cloud copy and on the owner's machine (five batches there: 18, 27, 62, 12 and 69 tests, counted from JUnit reports). No test was added; the R-1 workflow test now also checks the new route: it answers `available: false` before any run and for an unknown result id, and afterwards serves the same fold plan and sweep as the recorded file.

Dashboard checks (cloud copy, against the API on the copy of the owner's database with the real R-1 run `run_03h5n5jjd5s2w37wh2s4m3aoa`):

- `npx tsc --noEmit` passed and `npm run build` succeeded.
- In the production build, `/models` rendered with no console errors. The fold plan showed 9 outer folds, with folds 4 and 5 (24_58_M and 24_59_M held out) marked "Not possible".
- The 500-gene check showed "2 of 2 recorded runs match".
- The sweep lists the five settings in grid order with no highlighting.
- At 390 px wide, the fold-plan table scrolls inside its panel. The page's horizontal overflow is 2 px, the same as on `/causal` and `/experiments` before this change.

## 1 Nov 2026, Domain 18 slice R-1: nested donor-level cross-validation

**Result: 188 passed, 0 failed, 0 skipped** in the cloud copy (`PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -p no:cacheprovider -W ignore`, Python 3.13.18). That is the 173 baseline tests plus 15 new ones. The run on the owner's machine is recorded in the device section below.

**Baseline before any change:** 173 passed on the owner's machine at `dad22f5`, with a clean working tree, run in six batches because each command there is limited to 3 minutes. The same 173 passed in the cloud copy, which was identical to that commit.

### New tests (`modules/domain_18_model_reliability/tests/test_nested_cv.py`, 15)

| Test | What it checks |
|---|---|
| AGE-X layout plan | With 4/3/2 groups: 9 outer and 72 inner folds; exactly the 2 outer folds that hold out a 2-group-class donor are infeasible, each through exactly one inner fold; single-level plan feasible |
| Boundary (4 cases) | 3/3/3 nested feasible; 3/3/2 and 2/2 nested infeasible; a 1-group class makes even single-level infeasible |
| Refusal | Infeasible nested, fixed and sweep runs raise `ReadinessError` with the plan, and the model is never called |
| Leakage | Recording model, 3 rows per group: no group on both sides of any call; every inner call misses exactly the outer held-out group; whole groups only; call counts match the design |
| Determinism and ties | Identical JSON for the same seed; when settings tie, the first in grid order wins every fold |
| Selection metric | The chosen setting has the best pooled inner balanced accuracy; accuracy and recall per class are reported |
| Invalid configurations | Empty, non-list, duplicated, mismatched or empty-setting grids; unknown metric or scheme; non-integer seed; wrong prediction count; row/label mismatch; missing labels; a donor with two labels; one class |
| No signal | 60 noise data sets (6 donors per class): nested balanced accuracy mean 0.304 (SE 0.022), below the 1/3 + 3 SE bound of 0.399. Naive best-of-grid mean 0.419; it exceeded nested in 51 of 60 data sets (reported, not asserted) |
| Planted signal | Nested balanced accuracy 0.944 on 18 donors; the same setting was chosen in all 18 outer folds |
| Fixed-setting equivalence | On the synthetic 4/3/2 pseudobulk, `group_cv_fixed` matches `pseudobulk_leave_one_donor_out` prediction for prediction and metric for metric; a tampered record is caught |
| Feasible report | On a synthetic 3/3/3 design the report runs nested tuning; the sweep is `descriptive_only`, `selection_permitted: false`, with no winner field |
| Workflow | Through the API on the synthetic dataset: `nested_tuning_infeasible`, the two 24-month folds listed, the fixed check matched the recorded run (checksum verified), the recorded result file unchanged |

### Real data: `reliability.nested_cv` on the registered TMS liver Smart-seq2 dataset

This ran on the cloud copy of the owner's database and data (`dsv_03h58g5kztsz73hrlq2mgx83z`, SHA-256 `9e38dbb1…`, verified by the workflow). The run was `run_03h5n5jjd5s2w37wh2s4m3aoa`. An earlier development run, `run_03h5n4vztog9b81ziooiu6wqn`, gave identical fold plans, predictions and sweep. Its report lacks only the baseline note added afterwards.

| Item | Result |
|---|---|
| Effective sample size | 9 donors, 1,162 hepatocytes: 3 months 4 donors (401 cells), 18 months 3 (383), 20 months and over 2 (378) |
| Nested plan | Infeasible. 2 of 9 outer folds (held out 24_58_M or 24_59_M) leave one 20+ donor, and the inner fold that validates on it has no 20+ donor in training (2 of 72 inner folds). No nested estimate reported; no fold skipped |
| Fixed 500-gene check | Matches both recorded `aging.pseudobulk_evaluation` runs (`run_03h58g909udgrb2acx6ob2lif`, 30 Oct; `run_03h5mp5bakygns8uxj605lr7t`, 1 Nov): all 9 predictions and all metrics identical, stored checksums verified. Accuracy 0.778, balanced accuracy 0.722; 18_46_F predicted 20+, 24_58_M predicted 3 months. This is an independent evaluation-loop check that shares Domain 02's model-fitting code; it is not an independent scientific replication |
| Majority baseline | 0 of 9 under leave-one-donor-out, by construction (holding a donor out lowers its own class count); reported with that note |
| Descriptive sweep (no selection) | 50 genes: balanced 0.667, accuracy 0.667; 100: 0.667, 0.667; 250: 0.778, 0.778; 500: 0.722, 0.778; 1000: 0.722, 0.778. Scored on the same folds, so no setting is selected or promoted |

**Mismatches:** none.

**Safety checks:**
- All 91 historical result files in the cloud results store had the same SHA-256 before and after both runs.
- The dataset file is unchanged.
- The database gained only the new runs' rows.

**One caveat:** the passport's code version is the cloud copy's own git state, not the owner's commit. The owner's copy has no access to the dataset from the device shell, so a rerun there is listed under the resume commands.

### Device run

On the owner's machine (WSL), on branch `chatgpt/domain-18-nested-cv` with the patch applied over `dad22f5`: **188 passed, 0 failed, 0 errors, 0 skipped**, counted from pytest's JUnit reports in five batches (each command there is limited to 3 minutes):

| Batch | Tests | Result |
|---|---|---|
| `modules/domain_18_model_reliability` | 18 (3 existing, 15 new) | passed |
| Modules 01, 02, 03, 04, 08 | 27 | passed |
| Modules 09, 11, 19 and contract tests except examples | 62 | passed |
| `tests/contracts/test_examples.py` | 12 | passed |
| Unit, security, leakage, integration, end to end | 69 | passed |

The 25 changed or added files are byte-identical to the cloud copy (one combined SHA-256 over all of them). `apps/web`, `.env*` files, `var/` (results and database) and registered datasets have no changes. The real-data workflow was not rerun on this machine: the dataset is not reachable from the device shell. The resume commands in `TASK_BACKLOG.md` include that rerun.

## 1 Nov 2026, after the restructure into the master prompt's layout

**Result: 173 passed, 0 failed, 0 skipped** (`PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -p no:cacheprovider -W ignore`, 39 s in the cloud copy; Python 3.13.18). It was repeated on the owner's machine (WSL) after the patch was applied; see the device section below.

| Location | File | Tests |
|---|---|---|
| Module 01 | `modules/domain_01_biological_data/tests/test_data.py` (new) | 3 |
| Module 02 | `modules/domain_02_age_x/tests/test_age_x.py` (moved from `tests/scientific`) | 6 |
| Module 03 | `modules/domain_03_omni_genome_x/tests/test_genomics.py` (moved) | 4 |
| Module 04 | `modules/domain_04_causal_biology/tests/test_falsification.py` (moved) | 8 |
| Module 08 | `modules/domain_08_experimental_science/tests/test_experiment_value.py` (moved) | 6 |
| Module 09 | `modules/domain_09_quantum_research/tests/test_quantum.py` (moved) | 6 |
| Module 11 | `modules/domain_11_knowledge_graph/tests/test_knowledge_graph.py` (moved) | 2 |
| Module 18 | `modules/domain_18_model_reliability/tests/test_benchmarks.py` (new) | 3 |
| Module 19 | `modules/domain_19_scientific_integrity/tests/test_integrity_audit.py` (new) | 1 |
| Contracts | `tests/contracts/test_contracts.py` | 5 |
| Contracts | `tests/contracts/test_module_standard.py` (new: all 25 modules, catalog agreement, workflow ownership) | 27 |
| Contracts | `tests/contracts/test_workflow_specs.py` (new) | 2 |
| Contracts | `tests/contracts/test_examples.py` (new: the 12 module examples) | 12 |
| Contracts | `tests/contracts/test_docs.py` (new: 12 documents, tracking files, generated docs current) | 19 |
| Unit | `test_acquisition.py` 16, `test_core.py` 8 (one new: old import paths), `test_evidence.py` 6, `test_governance.py` 4, `test_model_registry.py` 3, `test_validation_services.py` 10, `test_workflow_engine.py` 9 | 56 |
| Security | `tests/security/test_security.py` | 5 |
| Leakage | `tests/leakage/test_no_leakage.py` | 2 |
| Integration | `tests/integration/test_worker_and_migrations.py` | 2 |
| End to end | `tests/end_to_end/test_research_flow.py` | 4 |

In addition, every workflow run inside the tests now validates its JSON result files against the owning module's `schemas.py` (`tests/support.run_workflow`).

### Real-data re-run with the restructured code

All 13 registered workflows were re-run on the cloud copy of the owner's database and data (TMS liver Smart-seq2 and the registered reference sources). Each new result was validated against its schema and compared with the previous run on the same data.

| Workflow | Time | Result against the previous run |
|---|---|---|
| `system.selfcheck` | 1 s | succeeded |
| `data.dataset_qc` | 1 s | identical: passed with 3 warnings |
| `aging.train_stage_classifier` | 4 s | identical: held-out donors 18_45_M, 24_59_M, 3_57_F; donor accuracy 0.667 against baseline 0.333 |
| `aging.evaluate_all_donor_splits` | 21 s | identical: mean 0.75, sd 0.177, min 0.333, max 1.0 over 24 splits |
| `aging.pseudobulk_evaluation` | 3 s | identical: accuracy 0.778, balanced 0.722 |
| `aging.gene_stability_audit` | 3 s | identical: 37 genes in every fold, 2,399 selected at least once |
| `genomics.build_reference_index` | 45 s | identical counts (78,289 mouse and 78,733 human GENCODE genes, 46,521 orthologs) |
| `genomics.enrichment` | 4 s | identical: 37 hits, universe 15,741, smallest q = 0.52 |
| `knowledge.build_reference_graph` | 12 s | identical counts (47,031 nodes, 2,250,197 edges) |
| `causal.falsification_battery` | 170 s | identical verdicts and p-values: accuracy survived (0.0111), gene stability falsified (0.5349), matched random sets falsified (0.1642), sex falsified, composition survived, replication not run |
| `quantum.advantage_verification` | 5 s | identical VQE errors (mHa): H2 0.0000, HeH+ 0.0000, H4 0.0853, LiH 0.0106, H2O 0.0976 |
| `experiments.value_ranking` | 2 s | identical: 16 candidates, top three tie at 0.1695 bits per 100 units |
| `integrity.reproducibility_audit` | 10 s | new: intact. 19 dataset versions, 2 model artifacts and 23 passports verified; audit chain valid; 1 dataset file (DrugAge) not present on this host, reported as unreachable |

### Other checks

- Workflow defaults moved from code to each module's `config.yaml`: all 13 workflows' defaults were compared before and after, and are identical.
- The 12 module examples also run as standalone scripts (`python modules/<domain>/examples/example_workflow.py`).
- The installed `genesis-x` command works with an editable install made before the restructure (the API app adds the repository's packages to the import path); a reinstall (`pip install -e . --no-deps`) is still recommended.

### Not covered by automated tests

- No frontend unit or component tests exist yet; the dashboard is checked by build, type checks and screenshots. The dashboard code did not change in this restructure.
- The decision-tree hologram's in-panel "Plan" action is not driven in a test (planning from the table was, on 1 Nov).

## Earlier: 1 Nov 2026, Domain 08 session

105 passed. Covered the Experiment Value Calculator and the closed loop, including a browser run of plan, measurements and conclusion on a throwaway database.
