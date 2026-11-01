# GENESIS-X master architecture

GENESIS-X Research Studio connects biological data to understanding, mechanisms, causal hypotheses, targets, candidates, experiments, replication and translation, and keeps computational predictions apart from experimentally supported findings at every step. The project specification is the master build prompt (25 domains). Its predecessor, blueprint v1.0 (30 Oct 2026), gave the domains their letters, which the registry keeps as ids.

## Pattern

A **modular monolith** with a separate worker process. Layers talk through explicit contracts (`genesis_x_core.entities`, `schemas/*.schema.json`, module `schemas.py`, versioned REST routes), never through ad-hoc imports across modules. Services are extracted only when performance, reliability, security or scaling demand it.

## Repository layout

```
apps/        web (Next.js dashboard), api (FastAPI), worker
packages/    15 shared packages: genesis_x_core, _data, _models, _workflows, _evidence, _knowledge_graph,
             _validation, _provenance, _governance, _security, _compute, _agents, _reporting, _monitoring, _connectors
modules/     domain_01_biological_data ... domain_25_frontier_research (one folder per domain), catalog.yaml, registry.py
workflows/   one folder per workflow category, each with a documented spec per workflow; templates/ (blueprint templates)
schemas/ benchmarks/ configs/ datasets/ migrations/ scripts/ docs/ infra/ tests/
var/         data, artifacts and results roots (not in git)
```

Each domain module has `module.yaml` (manifest), `config.yaml`, `README.md` (status, validation, limitations), its source, `schemas.py`, `tests/` and `examples/example_workflow.py` once implemented. `tests/contracts/test_module_standard.py` enforces this. The apps directory has no separate `research-workbench`: the dashboard's explore mode and pages play that role (see `DECISIONS.md`).

## Layers to code

| Layer | Name | Implementation |
|---|---|---|
| L1 | Research experience | `apps/web`: server-side API calls, no key reaches the browser; Domain 24 |
| L2 | API and access | `apps/api/app`: FastAPI, API keys (`genesis_x_security`), roles, structured errors, idempotency keys, request IDs |
| L3 | Orchestration | `genesis_x_workflows`, `apps/worker`, `genesis_x_compute`; Domain 21 |
| L4 | Scientific domain modules | `modules/domain_*` |
| L5 | AI and computation | module code; quantum simulation in Domain 09; GPU, cloud and quantum hardware backends not configured |
| L6 | Data and knowledge | `genesis_x_data`, `genesis_x_connectors`, `genesis_x_evidence`, `genesis_x_knowledge_graph` |
| L7 | Validation and learning | `genesis_x_validation`, `genesis_x_models`, `genesis_x_reporting`; Domains 18 and 19 |
| L8 | Governance and safety | `genesis_x_governance`, `genesis_x_security`; Domain 20 |
| L9 | Infrastructure | `genesis_x_core/storage`, `genesis_x_provenance`, `genesis_x_monitoring`, `migrations/`, `infra/` |

## Invariants enforced in code

1. Every workflow input is a registered, checksummed dataset version; a changed file is refused.
2. Every model artifact is checksum-verified before loading. Research inference needs lifecycle `evaluated` or later; production needs `approved_for_use`.
3. Evaluations include a baseline and documented leakage controls; "validated" statuses need an independent evaluation.
4. Claim maturity never exceeds what linked evidence supports, and nothing is promoted automatically. Agents cannot promote evidence or change lifecycle state. E2 and above need a reviewer.
5. Knowledge-graph mechanistic edges cite a claim and inherit its status, so a prediction stays a prediction.
6. Requesters never approve their own actions; agents never approve. Every write is in a hash-chained audit log.
7. Planned modules fail closed (`501 module_not_implemented`); simulators never fabricate predictions; unavailable integrations say so.
8. Provenance uses portable URIs (`data://`, `artifacts://`, `results://`), not machine-specific paths. Every result has a reproducibility passport.

## Related documents

`IMPLEMENTATION_ROADMAP.md` (phases), `DOMAIN_CATALOG.md` (the 25 domains), `DATA_ARCHITECTURE.md`, `API_SPECIFICATION.md`, `RESEARCH_WORKFLOWS.md`, `SCIENTIFIC_VALIDATION.md`, `SECURITY_AND_GOVERNANCE.md`, `TECHNOLOGY_STACK.md`, `DEPLOYMENT_GUIDE.md`, `DEVELOPMENT_GUIDE.md`, `KNOWN_LIMITATIONS.md`; at the repository root `IMPLEMENTATION_STATUS.md`, `TASK_BACKLOG.md`, `DECISIONS.md`, `CHANGELOG.md`, `TEST_REPORT.md`.
