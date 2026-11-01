# Domain 21: Compute infrastructure and MLOps (Compute Broker)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/workflows`
- Dashboard: `/workflows`
- Source: `modules/domain_21_mlops`, `packages/genesis_x_workflows`, `packages/genesis_x_models`, `packages/genesis_x_compute`, `packages/genesis_x_monitoring`, `apps/worker`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Runs the work and keeps it reproducible: versioned workflow definitions with checkpointed, resumable steps, retries, cancellation and reruns (`genesis_x_workflows`), a separate worker (`apps/worker`), a model registry with lifecycle states, evaluation records and checksum-verified loading (`genesis_x_models`), a measured compute inventory (`genesis_x_compute`), and structured logs and readiness checks (`genesis_x_monitoring`).

## Run it

```bash
genesis-x run system.selfcheck
genesis-x worker                                     # a separate worker for queued runs
```

## Workflows

- `system.selfcheck`

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_21_mlops/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `tests/unit/test_workflow_engine.py`
- `tests/unit/test_model_registry.py`
- `tests/integration/test_worker_and_migrations.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| A queued run is executed by a separate worker on a migrated database | passed | `tests/integration/test_worker_and_migrations.py` |
| Steps checkpoint, retry and resume | passed | `tests/unit/test_workflow_engine.py` |

## Known limitations

- Local CPU only; no GPU was detected on the development machines.

## Gaps

- Compute Broker with GPU, cloud and quantum backends
- resource quotas and cost monitoring
- experiment tracking (MLflow-style) and drift alerts
- CI/CD, backup and recovery
