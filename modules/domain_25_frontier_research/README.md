# Domain 25: Frontier research extensions

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/frontier`
- Dashboard: `/frontier`
- Source: `modules/domain_25_frontier_research`, `packages/genesis_x_validation/conformal.py`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

The domain tracks frontier directions with explicit kill criteria and tries one frontier method on real data.

### The horizon register

`horizon.yaml` lists the frontier directions the platform watches. Each entry has a question, the advance criteria that would move it forward and the kill criteria that would retire it. Criteria of a known kind are read from the platform's own records:

| Kind | Reads |
|---|---|
| `quantum_advantage_found`, `quantum_no_advantage` | the newest quantum advantage report (Domain 09) |
| `falsification_survived`, `falsification_falsified` | one test of the falsification battery (Domain 04) |
| `optimizer_beats_random` | the optimiser benchmark (Domain 22) |
| `campaign_improves`, `campaign_no_improvement` | optimisation campaigns with passed measurements (Domain 22) |
| `module_built` | the module registry |
| `conformal_finite` | the conformal report, or the AGE-X donor count |
| `manual` | nothing: a person decides |

Each criterion is `met` or `not_met` (advance), `triggered` or `not_triggered` (kill), `no_source` when the domain that would supply it is not built, or `needs_person`. Every status cites its record. An entry is flagged for review when every automatically evaluable kill criterion triggers (and none needs a person), or when every advance criterion is met. **The platform never changes a status:** a person edits `horizon.yaml`, and the change is reviewed like code.

```bash
genesis-x run frontier.horizon_review
```

### Conformal prediction sets for AGE-X donors

A classifier's top guess says nothing about how sure it is. A conformal prediction set gives each donor every stage the model cannot rule out, so that, over exchangeable donors, the set holds the true stage with probability at least 1 − α.

1. Each donor's hepatocyte pseudobulk profile gets class probabilities from a model trained on the other donors (Domain 02's pipeline, 500 genes, leave-one-donor-out).
2. Cross-conformal evaluation gives each donor a set whose threshold comes from the other donors' scores: the ⌈(n + 1)(1 − α)⌉-th smallest score, with LAC (1 − p(true stage)) or APS (cumulative probability) scores.
3. With n calibration scores, the threshold is finite only when n ≥ ⌈1/α⌉ − 1. With 9 donors each set is calibrated on 8 scores, so at α = 0.10 every set holds every stage. The report says so instead of presenting a small set.
4. A set can be empty when no stage is plausible enough at that threshold. It counts as a miss and is reported, never padded with the top guess.
5. Observed coverage gets a Clopper-Pearson interval, which is wide for 9 donors.

```bash
genesis-x run frontier.conformal_agex --dataset tms_liver_smartseq2
```

API (`/api/v1/frontier`):
- `horizon`: every entry evaluated now; stores nothing.
- `horizon/{entry_id}`.
- `conformal`: the newest conformal report.
- `conformal/calibration-size?alpha=`: the smallest calibration set for a finite threshold.

Dashboard (`/frontier`):
- **Hologram:** the frontier constellation. Each entry is a star placed by field and sized by how many of its criteria the records can score. Kill-triggered criteria glow red, met criteria teal, criteria without a source are violet wireframes, and criteria that need a person are hollow.
- **Panels:**
  - each entry's criteria, statuses and evidence;
  - the conformal sets per donor at each error rate;
  - observed coverage against the target, with intervals;
  - the calibration-size rule.

## Configuration

`config.yaml`: the register file and the conformal defaults (label, donor, gene and cell-type columns, 500 genes, seed 42, α in 0.1, 0.2, 0.3, LAC and APS scores). Override per run with `--param key=value` (CLI) or `parameters` (API); the run records the values it used.

## Example

```bash
python modules/domain_25_frontier_research/examples/example_workflow.py
```

Runs the conformal workflow and the horizon review on a synthetic dataset in a throwaway sandbox.

## Tests

- `modules/domain_25_frontier_research/tests`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Split-conformal sets keep at least 1 − α coverage on exchangeable synthetic data, and not much more | passed | `modules/domain_25_frontier_research/tests/test_frontier.py` |
| Below the minimum calibration size the threshold is infinite and the report says so | passed | `modules/domain_25_frontier_research/tests/test_frontier.py` |
| A criterion without a source or needing a person is never scored; a manual kill criterion blocks an automatic flag | passed | `modules/domain_25_frontier_research/tests/test_frontier.py` |
| On the TMS liver data, the report matches the leave-one-donor-out predictions (finite sets only at α 0.2 and 0.3) | passed | `TEST_REPORT.md` |

## Known limitations

- With 9 donors, every 90% set holds every stage; informative sets exist only at α ≥ 0.2.
- Coverage is marginal over exchangeable donors, not per donor, and its estimate from 9 donors is very uncertain.
- Non-randomised APS can give a near-certain donor an empty set (on the TMS data, 24_59_M at α = 0.2, and 3_11_M as well at α = 0.3). The set is reported as empty and counted as a miss.
- The probabilities come from the 500-gene classifier whose gene list the falsification battery found no more stable than under shuffled labels.
- Horizon criteria read only this platform's records; outside literature is not scored.

## Gaps

- literature-driven horizon scanning
- conformal sets for other classifiers and for regression
- Mondrian (class-conditional) conformal sets, which need more donors per class
- the digital-twin, debate and organoid directions stay without a source until Domains 10 and 12 and organoid data exist
