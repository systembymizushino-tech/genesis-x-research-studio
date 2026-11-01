# Domain 19: Negative results and scientific integrity (Reproducibility Passport)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/reports`
- Dashboard: `/governance`
- Source: `modules/domain_19_scientific_integrity`, `packages/genesis_x_validation/reproducibility.py`, `packages/genesis_x_governance/audit.py`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Keeps results honest after they are made. Every workflow result carries a reproducibility passport (inputs, outputs and their checksums, configuration, seeds, environment, code version, what it establishes and what it does not). The audit chain records every consequential action in a hash chain. The reproducibility audit re-checks all of it at once, every passport output, dataset file and model artifact plus the chain, and reports anything that changed. It never repairs or overwrites.

## Run it

```bash
genesis-x run integrity.reproducibility_audit
```

## Workflows

- `integrity.reproducibility_audit`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: IntegrityAudit

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_19_scientific_integrity/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_19_scientific_integrity/tests`
- `tests/unit/test_core.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| The audit detects an edited result file and a changed dataset, and repairs neither | passed | `modules/domain_19_scientific_integrity/tests/test_integrity_audit.py` |

## Known limitations

- A matching checksum shows a file is unchanged, not that it was right.

## Gaps

- negative-results and failed-experiment registry views
- citation verification
- retraction and correction tracking
- integrity audit on the dashboard
