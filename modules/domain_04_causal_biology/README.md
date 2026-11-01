# Domain 04: Causal biology and mechanism discovery (Scientific Falsification Engine)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/causal`
- Dashboard: `/causal`
- Source: `modules/domain_04_causal_biology`
- Manifest: `module.yaml`, configuration: `config.yaml`


## Purpose and intended use

A finding should be trusted only after it has survived serious attempts to break it. The Scientific Falsification Engine pre-registers such attempts against AGE-X's findings, runs them on the registered data and reports a verdict for each, which a person can attach to a claim as supporting or contradicting evidence.

It is for checking exploratory machine-learning findings before anyone builds on them. It does not show causation: every test asks whether a statistical signal is distinguishable from chance or from a known confounder.

## The tests

| Test | Finding it challenges | Decision rule |
|---|---|---|
| Shuffled labels: accuracy | the classifier detects age signal across donors | exact permutation over every distinct assignment of the age labels to donors (Monte Carlo above `max_exact`); survives if p < 0.05 |
| Shuffled labels: gene stability | genes chosen in every fold are a stable age signature | same null, statistic = number of every-fold genes |
| Expression-matched random gene sets | the every-fold genes share GO processes | random sets of the same size and expression-decile make-up; survives if p < 0.05 |
| Sex balance | the age signal is not a sex difference | every age group has both sexes and Cramér's V < 0.5 |
| Cell composition | the signal is in expression, not in which cells were captured | expression accuracy beats a classifier on cell-type proportions |
| Independent cohort | the classifier generalises | accuracy on a separately collected cohort beats the majority class; not run until one is registered |

Before any statistic is computed, the workflow writes `preregistration.json` (the tests, null hypotheses, predictions, decision rules and every setting) and stores its SHA-256 in the report and the reproducibility passport.

## Inputs, outputs, provenance

- Input: a registered H5AD dataset version (checksum verified); optional `replication_dataset_version_id`; the genome reference index for the gene-set test.
- Outputs per run: `preregistration.json`, `falsification-report.json`, `permutation-null.csv`, `reproducibility-passport.json` (with `establishes` and `does_not_establish`), and a `falsification_report` result record.

## Run it

```bash
genesis-x run causal.falsification_battery --dataset tms_liver_smartseq2
```

About three minutes on two cores for the TMS liver data (1,260 exact label assignments). Settings: `max_exact`, `n_random`, `n_gene_sets`, `n_jobs`, `seed`, `cell_type`, `sex_column`.

## API

- `GET /causal/tests`: the test catalogue with decision rules.
- `GET /causal/falsification[?result_id=]`: the newest (or a given) report, with null distributions.
- `GET /causal/falsification/history`
- `POST /causal/falsification/{result_id}/tests/{test_id}/evidence`: attach the verdict to a claim (`claim_id`), or to a claim stating the tested finding, created at E0 if needed. Survived supports, falsified contradicts; repeating it does not duplicate anything.

## Known limitations and evaluation
The permutation null reuses AGE-X's own pipeline (`fit_pipeline`), and a unit test checks that it reproduces AGE-X's accuracy and every-fold gene count exactly. Unit tests plant a strong signal (must survive) and no signal (must be falsified).

- A survived test fails to refute a finding; it does not prove it.
- With few donors, power is low and there are few distinct label assignments.
- Confounder checks cover only recorded covariates (sex, cell-type composition).

## Planned

Network propagation from AGE-X's genes over STRING, human genetic support from the GWAS Catalog, and contradiction detection across claims.

## Workflows

- `causal.falsification_battery`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: FalsificationReport

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_04_causal_biology/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_04_causal_biology/tests`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| The pre-registration hash is fixed before any statistic | passed | `modules/domain_04_causal_biology/tests/test_falsification.py` |
| The null pipeline reproduces AGE-X exactly | passed | `modules/domain_04_causal_biology/tests/test_falsification.py` |
| Runs on the real data with every verdict recorded (2 survived, 3 falsified, 1 not run) | passed | `modules/domain_04_causal_biology/README.md` |
| Independent replication | not evaluated | no second cohort |

## Dependencies

- tms_liver_smartseq2: registered
- an independent cohort: missing (needed for the replication test)
- genomics reference index (Domain 03): available (for expression-matched random gene sets)

## Gaps

- causal graphical models and Bayesian causal inference
- Mendelian randomisation
- mediation, sensitivity and hidden-confounding analysis
- network propagation from AGE-X genes
