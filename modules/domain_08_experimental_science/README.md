# Domain 08: Experimental science and validation (Experiment Value Calculator)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/experiments`
- Dashboard: `/experiments`
- Source: `modules/domain_08_experimental_science`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

**Experiment Value Calculator** (`value.py`, `candidates.py`, workflow `experiments.value_ranking`). Ranks the experiments worth doing next by the expected information each would give about its claim, per unit cost.

- Candidates come from the platform's own findings: one qPCR comparison of young against old liver for each gene AGE-X selected in every fold, and a replication of the AGE-X classifier in an independent cohort.
- **Effect.** Cohen's d between donor-level pseudobulk profiles in the registered data.
- **Cautious plan.** Effects from a few pseudobulked donors, on genes chosen because they differed, are inflated (winner's curse). The plan assumes the lower end of the 90% confidence interval for d, from inverting the non-central t, capped at d = 2, and never fewer than 3 animals per group. All three settings are in `configs/experiments/costs.yaml`.
- **Power and sample size.** A two-sided two-sample t-test (non-central t). The replication's power comes from an exact binomial test against the majority baseline.
- **Belief.** Set from the falsification verdicts (Domain D) by a stated rule, then updated by Bayes' rule for each outcome.
- **Value.** The expected drop in entropy of the claim in bits, averaged over outcomes, per 100 cost units. Costs are planning weights relative to one qPCR sample.

**Closed-loop learning** (`closed_loop.py`, `service.py`).

1. Plan an experiment from a ranked candidate. The experiment records its claim, design, pre-registered test, belief, power and expected direction.
2. Record observations: group, animal and value, with optional replicate, unit and notes. A value that is missing or not a number is kept but flagged and left out of the analysis.
3. Conclude. This runs the pre-registered Welch t-test on per-animal means, in the registered group order, updates belief by Bayes' rule, and links the outcome to the claim as `experimental_observation` evidence. The claim stays at its maturity; promotion is a reviewer's decision.
4. Re-run the ranking. A tested candidate starts from its posterior, so the next choice reflects what was learned.

**Readiness gate** (`readiness.py`). A fail-closed check on experiment specifications; it never fabricates a simulation.

## API (`/api/v1/experiments`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/experiments/value` | Newest ranking and the experiments planned from it |
| POST | `/experiments/value/evaluate` | Value any design: belief, power or (effect, group size), cost |
| POST | `/experiments/value/candidates/{id}/plan` | Plan an experiment from a candidate (researcher or admin) |
| GET | `/experiments/{id}` | One experiment with its observations |
| POST | `/experiments/{id}/observations` | Record measurements |
| POST | `/experiments/{id}/conclude` | Run the pre-registered test, update belief, link evidence |
| GET, POST | `/experiments`, `/experiments/validate`, `/experiments/simulate` | Records and the readiness gate |

## Run it

```bash
genesis-x run aging.gene_stability_audit --dataset tms_liver_smartseq2     # if not done
genesis-x run causal.falsification_battery --dataset tms_liver_smartseq2   # sets the beliefs
genesis-x run experiments.value_ranking --dataset tms_liver_smartseq2
```

Dashboard: `/experiments` (decision-tree hologram, ranking, planning, measurement entry, conclusions, a calculator for your own designs).

## Result on the registered data (1 Nov 2026)

TMS liver Smart-seq2, hepatocytes, 4 donors at 3 months against 2 at 20 months and over.

- 16 candidates. 12 qPCR comparisons tie at the top (6 mice per group, 88% power, 0.549 bits for 324 cost units).
- Beliefs start at 35%, because the falsification engine found the every-fold gene list no better than shuffled labels.
- Three genes (Fbxl6, Asxl1, Gimap4) would teach nothing: the donors cannot tell their effects from zero.
- The independent-cohort replication ranks 13th. It would teach 0.325 bits for 1,800 units, but it tests the classifier itself.

## Tests

`tests/unit/test_experiment_value.py`: textbook power and sample size, Bayes' rule, conservative planning effects, the cost file, the closed loop in the service layer, and the full API loop on synthetic data (rank, plan, measure, conclude, re-rank).

## Known limitations and gaps
- No experiment has been run: every ranking is a plan. The closed loop has only been exercised with test data in tests and on a throwaway database.
- Effect sizes come from 6 pseudobulked donors; even the cautious plan may misjudge real power.
- Costs are weights, not prices. Beliefs come from a rule, not expert elicitation.
- Not yet built: assay and plate QC, plate and batch effects in the analysis, protocol versioning beyond a version field, dose-response, CRISPR and imaging analysis, and observations feeding model retraining.

## Workflows

- `experiments.value_ranking`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: ExperimentValueReport

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_08_experimental_science/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Power and sample size match textbook values | passed | `modules/domain_08_experimental_science/tests/test_experiment_value.py` |
| The closed loop runs end to end through the API | passed | `modules/domain_08_experimental_science/tests/test_experiment_value.py` |
| Ranking runs on the real data | passed | `modules/domain_08_experimental_science/README.md` |
| A real experiment planned, measured and concluded | not evaluated | needs a lab |

## Dependencies

- tms_liver_smartseq2: registered (for effect sizes)
- laboratory measurements: missing (no experiment has been run)

## Gaps

- assay and plate QC, plate and batch effects
- protocol versioning beyond a version field
- dose-response, CRISPR, imaging and flow analyses
- observations feeding model retraining
