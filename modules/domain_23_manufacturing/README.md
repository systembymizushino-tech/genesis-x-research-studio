# Domain 23: Product, manufacturing and therapeutic development (Candidate-to-Development Readiness Model)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/manufacturing`
- Dashboard: `/readiness`
- Source: `modules/domain_23_manufacturing`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

How far is each candidate from development, and what is in the way? The Readiness Model scores every candidate against a ten-rung ladder. Candidates are AGE-X's every-fold genes, plus the genes on the Experiment Value ranking. The score uses only evidence the platform holds.

| Rung | Criterion | Evidence it reads |
|---|---|---|
| 0 | Nominated | gene-stability audit, Experiment Value ranking |
| 1 | Reproducible computational signal | selected in every leave-one-donor-out fold (Domain 02) |
| 2 | Survives falsification | the pre-registered stability, matched-random-set and sex tests (Domain 04) |
| 3 | Biological plausibility | a human ortholog plus a GenAge/CellAge annotation or a Hetionet disease link (Domains 03, 11) |
| 4 | Decisive experiment ready | a planned experiment with at least 80% power and a released plate protocol (Domains 08, 22) |
| 5 | Experimental support | a concluded experiment, positive and in the predicted direction (Domain 08) |
| 6 | Independent replication | the falsification replication test, or a linked claim at maturity E2 or above |
| 7 | Target tractability | Domain 05: **no source yet** |
| 8 | Chemical matter | compounds binding the human target in Hetionet (DrugBank-derived) |
| 9 | Safety and developability | Domain 07, synthesis, IP and regulatory data: **no source yet** |

Each criterion has one of four statuses: `met`, `not_met`, `contradicted` (evidence against it) or `no_source`.

- **Evidence:** every status cites its record (run, result, experiment, protocol, claim or graph link).
- **Level:** the highest rung met with every rung below it met. Criteria above the level are still shown.
- **Blocker:** each candidate gets its blocker and a next step.
- **Levers:** for each criterion, the model asks how many candidates would rise if it were met. This is a thought experiment about where evidence would matter, not a forecast. A rung with no source can never be lifted this way.

`readiness.assess` records a dated snapshot with a reproducibility passport. The live view recomputes from the current records and lists what changed since the snapshot.

```bash
genesis-x run readiness.assess
```

API (`/api/v1/manufacturing`):
- `readiness`: newest snapshot.
- `readiness/live`: computed now; stores nothing.
- `readiness/candidates/{symbol}`.
- `readiness/ladder`.

Dashboard (`/readiness`):
- **Hologram:** each candidate is a tower of ten rings.
  - Lit rings are met.
  - Red rings are contradicted.
  - Dim rings are not met.
  - Violet wireframe rings have no source.
  - A gold cap marks the level reached.
- **Panels:**
  - the level distribution and the biggest lever with its what-if levels;
  - a candidates-by-criteria matrix;
  - a selected candidate's evidence and next step;
  - the ladder definitions.

## Configuration

`config.yaml`: the planned power at which an experiment counts as decisive (default 0.8). Override per run with `--param key=value` (CLI) or `parameters` (API); the run records the values it used.

## Example

```bash
python modules/domain_23_manufacturing/examples/example_workflow.py
```

Scores synthetic candidates from a synthetic gene-stability run in a throwaway sandbox.

## Tests

- `modules/domain_23_manufacturing/tests`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| A falsified gene list blocks every AGE-X candidate at rung 2 while higher rungs are still reported | passed | `modules/domain_23_manufacturing/tests/test_readiness.py` |
| Levels climb only as evidence is linked (planned, released, concluded, corroborated) and stop at a rung with no source | passed | `modules/domain_23_manufacturing/tests/test_readiness.py` |
| A rung with no data source is never counted as met, even in a what-if | passed | `modules/domain_23_manufacturing/tests/test_readiness.py` |
| On the owner's records, every status matches its source record (37 AGE-X candidates) | passed | `TEST_REPORT.md` |

## Known limitations

- Levels summarise linked evidence; they are not a probability of success or a regulatory grade.
- Gene-list falsification verdicts apply to every AGE-X candidate; they do not test any single gene.
- Hetionet compound binding says nothing about potency, selectivity or safety.

## Gaps

- target tractability, safety, synthesis (CMC), IP and regulatory criteria need their data domains (05, 06, 07) and sources
- candidates beyond AGE-X genes (compounds, constructs) once Domains 06 and 15 produce them
- weighting or uncertainty on levels (deliberately absent; levels are gated, not scored)
