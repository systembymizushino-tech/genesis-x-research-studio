# Domain 02: AGE-X: aging and cellular resilience (Aging Mechanism Atlas)

## Status

- Implementation: **partially implemented** (module version 1.1)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/aging`
- Dashboards: `/ageing` (the Aging Mechanism Atlas and the clock), `/biology` (gene-to-protein tour)
- Source: `modules/domain_02_age_x`
- Manifest: `module.yaml`, configuration: `config.yaml`

Age-stage classification from single-cell expression with donor-aware validation, the Aging Mechanism Atlas across tissues, senescence scores, tissue ageing signatures and an epigenetic clock.

| Workflow | What it does |
|---|---|
| `aging.train_stage_classifier` | QC → one-donor-per-class held-out training with a majority-class baseline, calibration and passport → registers the model version as `evaluated` |
| `aging.evaluate_all_donor_splits` | every one-donor-per-class held-out split (overlapping folds) |
| `aging.pseudobulk_evaluation` | cell-type pseudobulk (default hepatocyte), leave-one-donor-out |
| `aging.gene_stability_audit` | how often each gene is selected across leave-one-donor-out folds |
| `aging.mechanism_atlas` | the twelve hallmarks of ageing as GO term sets, each with curated and genetic evidence, donor-level scores with age in every tissue and cell type, and interventions |
| `aging.senescence_scores` | CellAge senescence sets and a SASP proxy scored per donor and tested against age |
| `aging.tissue_signatures` | genes age-associated in several tissues versus one, and how fold changes agree between contexts |
| `aging.methylation_clock` | an elastic-net clock on blood DNA methylation with nested held-out evaluation |

Inference: `POST /api/v1/aging/predict` takes gene → log1p(CPM) for the model's selected genes. It serves only checksum-verified versions in an eligible lifecycle state.

**Scope:** recorded chronological age-stage labels and chronological age. Not biological age validated against outcomes, causal mechanisms, rejuvenation or clinical prediction.

### The Aging Mechanism Atlas

Each hallmark (Lopez-Otin et al., Cell 2023) is a set of named GO terms. A term is looked up by exact name in the registered GO release and expanded to its descendants (is_a and part_of); a missing name is reported, never guessed. Dysbiosis has no source: it needs microbiome data, and no host gene set stands in for it. Each hallmark has these layers:

- **Curated and genetic evidence:** GenAge (human and model organisms), CellAge, LongevityMap and AGE-X's stable genes among its genes.
- **Expression with age:** in every tissue x cell-type context of Domain 01's harmonised pseudobulk with enough donors, each donor's score is the mean z-scored log-CPM of the set's expressed genes. The score is tested against age (Spearman, donor-label permutations) and against 200 random gene sets matched on size and expression level.
- **Interventions:** DrugAge compounds that bind the hallmark's genes in Hetionet.

Most gene sets fall with age in these data, and so do random ones. A hallmark therefore counts only when it is outside the random sets' 95% range.

### Senescence, tissue signatures and the clock

- **Senescence:** CellAge inducers, inhibitors and the over- and under-expressed meta-signatures. The SASP is a proxy: senescence genes whose proteins the Human Protein Atlas lists as secreted.
- **Tissue signatures:** read Domain 03's donor-level differential expression. A gene is shared when it is significant in the same direction in at least two tissues.
- **Epigenetic clock:** chronological age from whole-blood DNA methylation (GSE40279, 656 adults), only after `data.methylation_qc` passed and its cached matrix verifies.
  - The CpG screen (top 20,000 by correlation) and the elastic-net penalty are chosen inside each of 10 outer training parts, so held-out error is honest.
  - The report gives that error against a mean-age baseline, calibration, acceleration by sex and recruitment site, an ethnicity transfer check and how often each CpG was selected.

```bash
genesis-x run aging.mechanism_atlas
genesis-x run aging.senescence_scores
genesis-x run aging.tissue_signatures          # after genomics.pseudobulk_de
genesis-x run aging.methylation_clock --dataset hannum_methylation   # after data.methylation_qc
```

API (`/api/v1/aging`): `atlas`, `senescence`, `signatures` and `clock` return the newest report of each.

Dashboard (`/ageing`):
- **Hologram:** the hallmark wheel. Spokes are hallmarks, beads are contexts: pink rises beyond random, teal falls, dim stays in range. The clock's people ring the centre, pushed outward when their blood reads older than their age.
- **Panels:**
  - the hallmark x context matrix, and a chosen hallmark's evidence, genes and interventions;
  - senescence strips;
  - shared and tissue-specific genes;
  - the clock's predicted-against-actual plot, coloured by ethnicity, sex or site.

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: TrainingReport, AllDonorReport, PseudobulkReport, GeneStabilityReport, MechanismAtlas, SenescenceScores, TissueSignatures, MethylationClock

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
| A planted gene set is beyond matched random sets; a global shift of every gene is not | passed | `modules/domain_02_age_x/tests/test_mechanisms.py` |
| The clock finds planted CpGs, has no skill on random ages, and never sees held-out samples while screening or fitting | passed | `modules/domain_02_age_x/tests/test_mechanisms.py` |
| On GSE40279 the clock's held-out error beats the mean-age baseline (MAE 3.3 against 11.9 years) | passed | `TEST_REPORT.md` |

## Dependencies

- tms_liver_smartseq2: registered (9 donors: 4 at 3 months, 3 at 18 months, 2 at 20 months and over)
- scikit-learn>=1.8: available (artifacts pickled with 1.8+ fail under 1.7)
- tms_facs_all_tissues: registered (adipose and bone marrow, through Domain 01's harmonised pseudobulk)
- hannum_methylation: registered (GSE40279, 656 whole-blood methylation arrays)
- Domains 01 and 03: the harmonised pseudobulk, the reference index and donor-level differential expression
- TMS tissues beyond adipose, bone marrow and liver: missing (not downloaded)

## Known limitations

- Nine donors from one tissue; the oldest group has two donors and both are male.
- Predicts recorded chronological age-stage labels, not biological age or senescence.
- Accuracy survives an exact label permutation (p = 0.011), but the every-fold gene list is no more stable than under shuffled labels (p = 0.535).
- Most gene sets fall with age in the pseudobulk, and so do random sets of matched expression; hallmark scores are read against the random median, not zero.
- The clock is one whole-blood cohort without cell-composition adjustment; it predicts chronological age, and its residual is called acceleration only by convention.

## Gaps

- biological-age estimation validated against outcomes
- proteomic and metabolomic clocks
- longitudinal ageing (every cohort here is cross-sectional)
- blood cell-composition adjustment for the clock
- microbiome data for the dysbiosis hallmark
- independent-cohort replication
