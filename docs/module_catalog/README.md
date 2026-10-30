# Module catalog

The machine-readable catalog is `modules/catalog.yaml`. It is served at `GET /api/v1/system/modules`, shown on the dashboard's Module registry page, and printed by `genesis-x registry show`.

To start a planned module:

1. Read the domain's capability list in the master architecture (section 3).
2. Meet `docs/architecture/DEFINITION_OF_DONE.md`, building on the shared packages rather than re-implementing splits, registries or audit.
3. Register its workflows in `workflows/__init__.py:load_all` and add its router to `apps/api/app/main.py`. Then remove the namespace from the planned list by adding it to `IMPLEMENTED` in `apps/api/app/api/v1/planned.py`.
4. Change its status in `catalog.yaml` with a short note of the evidence (tests, evaluation, review).

The suggested order follows blueprint section 17: OMNI-GENOME-X (C), then causal biology (D), target intelligence (E), molecular AI (F) and ADMET (G).
