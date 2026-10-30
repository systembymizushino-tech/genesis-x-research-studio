# Architecture in one page

The full blueprint is `docs/architecture/MASTER_ARCHITECTURE.md`. This page maps it to code.

## Pattern

A **modular monolith** with a separate worker process. Layers talk through explicit contracts (`genesis_x_core.entities`, `schemas/*.schema.json`, versioned REST routes), never through ad-hoc imports across modules. Services are extracted only when performance, reliability, security or scaling require it.

## Nine layers → code

| Layer | Name | Implementation |
|---|---|---|
| L1 | Research experience | `apps/web` (Next.js, server-side API calls; no key reaches the browser) |
| L2 | API and access | `apps/api/app` (FastAPI, API keys, roles, structured errors, idempotency keys, request IDs) |
| L3 | Research orchestration | `packages/genesis_x_workflows` + `apps/worker` |
| L4 | Scientific domain modules | `modules/*` (AGE-X and experiment readiness implemented; others registered as planned) |
| L5 | AI and computation | module code; compute broker and quantum/simulation backends planned |
| L6 | Data and knowledge | `packages/genesis_x_data`, `packages/genesis_x_evidence` |
| L7 | Validation and learning | `packages/genesis_x_validation`, `packages/genesis_x_models` |
| L8 | Governance and safety | `packages/genesis_x_governance` |
| L9 | Infrastructure | `packages/genesis_x_core/storage`, `migrations/`, `infra/` |

## Invariants enforced in code

1. Every workflow input is a registered, checksummed dataset version; a changed file is refused.
2. Every model artifact is checksum-verified before loading. Inference eligibility depends on lifecycle: research needs `evaluated` or later, production needs `approved_for_use`.
3. Evaluations must include a baseline and documented leakage controls. Approval must state a scope, and "validated" statuses need an independent evaluation.
4. Claim maturity can never exceed what linked evidence supports. Agents cannot promote evidence or change lifecycle state. E2 and above need a reviewer.
5. Mechanistic knowledge-graph edges must cite a claim and inherit its live status, so a prediction stays a prediction.
6. Requesters never approve their own actions. Every write is in a hash-chained audit log (`genesis-x audit verify`).
7. Planned modules fail closed (`501 module_not_implemented`). The experiment simulator never fabricates predictions.
8. Provenance uses portable URIs (`data://`, `artifacts://`, `results://`), not machine-specific absolute paths.
