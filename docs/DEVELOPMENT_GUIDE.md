# Development guide

## Set up

Python 3.11+ (3.13 is used in development) and Node.js 20.9+. In WSL on the owner's machine:

```bash
uv venv --python 3.13 ~/.venvs/genesis-x && source ~/.venvs/genesis-x/bin/activate
uv pip install -r requirements/lock.txt && uv pip install -e . --no-deps
export PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages
python -m pytest -q                        # every test: tests/ and modules/*/tests
python -m pytest modules/domain_04_causal_biology   # one module on its own
```

`DEPLOYMENT_GUIDE.md` covers the API, worker, dashboard and the Vercel snapshot.

## Where things go

| You are adding | Put it in |
|---|---|
| Domain science (a model, a statistic, a pipeline) | `modules/domain_NN_<name>/`: code, `schemas.py`, `config.yaml`, `tests/`, `examples/example_workflow.py`, and update `module.yaml` and `README.md` |
| Something two or more domains need | a shared package in `packages/` (do not import one domain module from another unless it consumes that domain's published results) |
| An adapter to an external service or file source | `packages/genesis_x_connectors` |
| A workflow | register it in the module's `workflows.py` (`register()`), add it to `workflows/__init__.py:load_all`, write its spec in `workflows/<category>/<id>.yaml`, and list it in the module's `module.yaml` |
| An API route | `apps/api/app/api/v1/<namespace>.py`, included in `apps/api/app/main.py`; add the namespace to `IMPLEMENTED` in `planned.py` |
| A dashboard page | `apps/web/src/app/<route>/page.tsx`, a hologram scene in `components/holo/scenes/`, and an entry in `lib/domains.ts` |
| A database change | a new Alembic migration in `migrations/versions/` (never edit an applied one) |

## The module standard

Every `modules/domain_*` folder has `__init__.py`, `module.yaml`, `README.md` (with Status and Known limitations sections). An implemented module also has `config.yaml`, `schemas.py` for its result files, `tests/` and `examples/example_workflow.py`, and its README has Validation, Example and Tests sections. `tests/contracts/test_module_standard.py` enforces this, including that `module.yaml` and `modules/catalog.yaml` agree and that every registered workflow belongs to exactly one module.

## Rules that the code and tests enforce

- Inputs are registered dataset versions by id; load them with `modules.domain_01_biological_data.loading` (refuses changed files).
- Every workflow writes a reproducibility passport that says what the result establishes and does not.
- Every JSON result has a schema; `tests/support.run_workflow` validates results against it on every run in the tests.
- Workflow defaults live in the module's `config.yaml`, not in code.
- Evaluations report baselines and use donor- or group-aware splits (`genesis_x_validation.splitters`).
- No claim is promoted automatically; nothing writes to the evidence engine above E0 without a reviewer.
- An unavailable dataset, service or instrument is reported as unavailable. Nothing is simulated and presented as real; test data are labelled synthetic.

## Trying things safely

`genesis_x_workflows.sandbox.Sandbox` gives a throwaway database and data, artifacts and results folders. Every module's example uses it:

```bash
python modules/domain_09_quantum_research/examples/example_workflow.py
```

## Documentation

Write the narrative docs by hand. Regenerate the parts that come from code (domain catalog, known limitations, API routes, permission matrix, validation table, workflow list) with `python scripts/generate_docs.py`; `tests/contracts/test_docs.py` fails if they are stale. Record decisions in `DECISIONS.md`, changes in `CHANGELOG.md`, the backlog in `TASK_BACKLOG.md`, status in `IMPLEMENTATION_STATUS.md` and test results in `TEST_REPORT.md`.

## Old import paths

Code moved on 1 Nov 2026 (for example `modules.aging.age_x` to `modules.domain_02_age_x`, `genesis_x_core.provenance` to `genesis_x_provenance`). `genesis_x_core.aliases` redirects the old dotted paths to the new modules, so old scripts keep working; new code uses the new paths.
