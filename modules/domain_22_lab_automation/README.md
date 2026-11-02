# Domain 22: Laboratory automation (Human-Supervised Self-Driving Lab Controller)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/lab`
- Dashboard: `/lab`
- Source: `modules/domain_22_lab_automation`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

It plans, checks and simulates bench work; people do the bench work. **No instrument is driven.**

**Plate protocols** (`protocol.py`)
- A protocol is a deck: labware in slots, pipettes with tip racks and an optional temperature module.
- It also holds the reagents loaded into source tubes, every well's assignment and an ordered list of transfer blocks.
- `check_protocol` runs the interlocks below. Any failure blocks the protocol.
  - deck slots and known labware;
  - pipettes fitting their tip racks;
  - temperature within the module's range;
  - every well exists on its labware;
  - every transfer and mix within the pipette's volume range;
  - enough tips, and a reused tip only dispenses into empty wells;
  - no well over capacity, and no source drawn into its dead volume;
  - positive, no-RT and no-template controls for every assay;
  - the reference gene measured on every sample;
  - technical replicates for every sample and assay;
  - every well receives exactly its assay mix and its template.

**Layouts** (`layout.py`)
- Reactions are placed by a seeded random permutation of the usable wells of a 96- or 384-well plate.
- The outer ring of edge wells can be left out.
- The layout reports where each group's wells ended up, and refuses (with the alternatives) when the reactions do not fit.

**qPCR plates** (`qpcr.py`)
- A planned Domain 08 qPCR experiment (or, for a preview, a ranked candidate) becomes a plate.
- Every animal is measured with the target assay and the reference-gene assay in technical replicates.
- Each assay gets its three control types.
- The deck, source tubes, volumes (with overage and dead volume) and transfer blocks follow from the layout:
  - each assay mix goes into its empty wells with one tip;
  - then each template goes in with a fresh tip and is mixed.

**Export and dry run** (`export.py`)
- `to_opentrons` writes an Opentrons Python API v2 script. Its header carries the protocol's SHA-256 fingerprint and either `DRAFT: NOT RELEASED` or the release record.
- `dry_run` executes that same script against `SimulatedRobot`, which tracks every tip, aspiration, dispense and mix.
- The simulated robot refuses impossible steps:
  - no tip;
  - out of range;
  - over capacity;
  - dead volume;
  - a contaminated tip going back into a source;
  - temperatures out of range;
  - any import other than `opentrons`.
- It then compares the filled plate and the tip count with the plan.
- The exported 96- and 384-well scripts were also run in the official Opentrons simulator (see `TEST_REPORT.md`).

**Release** (`service.py`)
- A protocol is stored as `Experiment(kind="plate_protocol")`. Its statuses are `blocked`, `draft`, `awaiting_release`, `released` and `rejected`.
- Asking for release re-runs the interlocks and the dry run, and creates an approval bound to the protocol's fingerprint.
- Only a reviewer who is not the requester can approve, never an agent (`genesis_x_governance.approvals`).
- Release checks that the approved fingerprint still matches. Only then does the script carry a release header.

**Campaigns** (`campaigns.py`, `optimizer.py`)
- An optimisation campaign is `Experiment(kind="optimization_campaign")`: an objective, up to six parameter ranges, a budget and a seed.
- Suggestions start with a Latin hypercube, then come from a Gaussian process (Matern 5/2 with a length scale per parameter) maximising expected improvement.
- People run the conditions and record the measurements.
- The view shows the best so far and the model's slices through the best point. These are labelled as predictions, not measurements.

**Benchmark** (`workflows.py`)
- `lab.optimizer_benchmark` runs the optimiser and random search on the same seeds and budget on Branin and Hartmann-3, whose minima are known.
- It reports regret curves, wins per seed and a Wilcoxon signed-rank test.
- It is a software test, not lab data.

```bash
genesis-x run lab.optimizer_benchmark
```

**API (`/api/v1/lab`)**

| Area | Routes |
|---|---|
| Status and configuration | `status`, `instruments` |
| Plate preview (nothing stored) | `plates/preview?candidate_id=&plate_format=96\|384&avoid_edges=&seed=` |
| Protocols | `protocols` (list and create)<br>`protocols/{id}` with `dry-run`, `script`, `worklist`, `request-release`, `release` |
| Campaigns | `campaigns` (list and create)<br>`campaigns/{id}` with `suggest`, `observations`, `close` |
| Optimiser | `benchmark`, `sandbox/surface`, `sandbox/run` |
| Read-only replay | `protocols/{id}/simulate` (nothing recorded) |

**Dashboard (`/lab`)**
- **Hologram.** A plate-and-pipette view of the simulated OT-2 deck.
  - The dry run is replayed: tips leave their racks, the pipette draws from the cold reagent block and the sample tubes, and each well fills in its group's or control's colour.
  - The eleven interlocks are lights on an arc.
  - The "Optimiser landscape" view draws the sandbox's test function as a terrain, with the probes the optimiser placed.
- **Panels:**
  - an interactive plate map (hovering a well lights it in the hologram) and the per-group position report;
  - the interlock checklist and the deck and tube loading list;
  - the dry-run summary with the script to read, copy or download;
  - the release flow: store a plate for a planned experiment, record a dry run, request release, release once approved;
  - stored protocols;
  - campaigns: create, suggest, record, close; best-so-far and model slices;
  - the benchmark's regret curves;
  - the optimiser sandbox.
- **Controls:** the plate format, edge avoidance, the layout seed and the candidate are all page controls.

## Configuration

Defaults are in `config.yaml`: pipette ranges, labware geometry and volumes, dead volumes, temperature limits, the qPCR reference gene, replicates, controls and per-format volumes, and the benchmark settings. Override a workflow default per run with `--param key=value` (CLI) or `parameters` (API); the run records the values it used.

## Example

```bash
python modules/domain_22_lab_automation/examples/example_workflow.py
```

Builds a synthetic two-group qPCR plate, checks and dry-runs it, then runs a small optimiser benchmark in a throwaway sandbox.

## Tests

- `modules/domain_22_lab_automation/tests`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| A protocol missing a control, over-filling a well, out of a pipette's range or short of tips is blocked | passed | `modules/domain_22_lab_automation/tests/test_lab.py` |
| The exported script, executed on the simulated robot, fills the plate exactly as planned | passed | `modules/domain_22_lab_automation/tests/test_lab.py` |
| Exported 96- and 384-well qPCR scripts run cleanly in the Opentrons simulator (opentrons 8.3.0) with the planned tips and transfers | passed | `TEST_REPORT.md` |
| A protocol is released only after a different person approves it, and only while its fingerprint matches | passed | `modules/domain_22_lab_automation/tests/test_lab.py` |
| On Branin and Hartmann-3 the GP optimiser's median final regret is below random search's at the same budget | passed | `TEST_REPORT.md` |

## Known limitations

- No instrument is driven; the dry run checks logic and volumes, not liquid-handling accuracy.
- Interlock limits are configured from labware definitions, not calibration data.
- The reference gene is a configured default whose stability across age is not checked here.
- The optimiser benchmark uses analytic functions; it tests the software, not lab performance.

## Gaps

- multichannel pipettes, OT-2 GEN1 and Flex hardware definitions
- plate protocols other than two-group qPCR (serial dilutions, ELISA, normalisation)
- instrument adapters (deliberately absent; the platform never drives hardware)
- importing qPCR instrument exports (Cq values) back into the Domain 08 closed loop
- constraints and costs in campaign optimisation (batch suggestions after the start, infeasible regions)
