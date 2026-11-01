# Domain 24: Research orchestration and decision intelligence (Research Portfolio Intelligence Engine)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/system`
- Dashboard: `/`
- Source: `modules/domain_24_research_orchestration`, `apps/web`, `modules/registry.py`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

The researcher's view of everything: a holographic dashboard (`apps/web`) with a page for each implemented domain, an explore mode whose information panel can rerun workflows, verify checksums, plan experiments and record evidence, and the module registry (`modules/catalog.yaml` and each module's `module.yaml`, served at `/api/v1/system/modules`). A read-only snapshot is published on Vercel.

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

- `tests/contracts/test_module_standard.py`
- `tests/contracts/test_contracts.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Every module has a manifest consistent with the registry | passed | `tests/contracts/test_module_standard.py` |

## Dependencies

- Vercel: available (read-only snapshot at https://genesis-x-research-studio.vercel.app)

## Known limitations

- The dashboard is checked by build, type checks and screenshots; there are no component tests.

## Gaps

- Research Portfolio Intelligence Engine
- hypothesis registry and project manager views
- natural-language research interface
- frontend component tests
