# Domain 24: Research orchestration and decision intelligence (Research Portfolio Intelligence Engine)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/system`
- Dashboard: `/` (overview) and `/portfolio` (Research Portfolio Intelligence Engine)
- Source: `modules/domain_24_research_orchestration`, `apps/web`, `modules/registry.py`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

The researcher's view of everything: a holographic dashboard (`apps/web`) with a page for each implemented domain, an explore mode whose information panel can rerun workflows, verify checksums, plan experiments and record evidence, and the module registry (`modules/catalog.yaml` and each module's `module.yaml`, served at `/api/v1/system/modules`). A read-only snapshot is published on Vercel.

### Research Portfolio Intelligence Engine (`portfolio.py`)

Where should the next unit of effort go? The engine reads the platform's records and lays them out as a decision board in five lanes:

| Lane | What it lists | Ordered by |
|---|---|---|
| Waiting on a person | Pending approvals, experiments with measurements to conclude, approved protocols not yet released | days waiting, measurements recorded |
| Integrity | Results whose files changed since recorded, files the audit could not reach, failed runs never rerun | (as found) |
| Experiments worth running | The Experiment Value ranking (Domain 08), excluding experiments already planned | expected bits per 100 cost units; ties flagged |
| Evidence gaps | Readiness criteria that block the most candidates (Domain 23 levers) | candidates that would rise |
| Data that would unblock the most | Unregistered datasets from `datasets/manifest.yaml` | number of domains that list them |

Lanes are never put on a common scale. The order between lanes is a stated, editable policy (`config.yaml`: `portfolio.lane_order`): people's pending decisions come first because they are cheap and unblock work. Every item cites its records and says how to act on it. No probability is invented.

- **Programme view:** each domain is a programme: built capabilities, gaps, runs and missing dependencies.
- **Hypothesis registry view:** every claim with its maturity, status, evidence counts and next step.
- **Workflow:** `portfolio.review` records a dated board with a passport.
- **API:** `GET /api/v1/system/portfolio` computes it now and stores nothing; `/portfolio/snapshot` serves the newest stored board.
- **Dashboard:** `/portfolio` shows the board as a decision compass hologram.

```bash
genesis-x run portfolio.review
```

## Run it

```bash
cd apps/web && npm install && npm run dev            # http://localhost:3000, against the API at GENESIS_API_URL
```

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_24_research_orchestration/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_24_research_orchestration/tests`
- `tests/contracts/test_module_standard.py`
- `tests/contracts/test_contracts.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Lanes are ordered only by the stated policy and items by their lane's own measure; no common score is invented | passed | `modules/domain_24_research_orchestration/tests/test_portfolio.py` |
| With no records the board is empty except for what the dataset manifest states | passed | `modules/domain_24_research_orchestration/tests/test_portfolio.py` |
| Every module has a manifest consistent with the registry | passed | `tests/contracts/test_module_standard.py` |

## Dependencies

- Vercel: available (read-only snapshot at https://genesis-x-research-studio.vercel.app)

## Known limitations

- The dashboard is checked by build, type checks and screenshots; there are no component tests.
- The portfolio board's lane order is a policy, not an optimisation; a dataset's value is how many domains list it, not what it would show.

## Gaps

- project manager views (owners, deadlines, resources)
- cross-lane prioritisation with explicit costs (deliberately absent until costs exist for every lane)
- natural-language research interface
- frontend component tests
