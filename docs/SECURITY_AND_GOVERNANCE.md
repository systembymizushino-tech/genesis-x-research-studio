# Security and governance (Domain 20)

## Identity and access

- Five roles: researcher, reviewer, admin, service and agent (research assistants run as `agent`, so their authority is scoped separately from people's).
- The permission table below is the whole policy: an action missing from it is denied to everyone (`packages/genesis_x_governance/permissions.py`).
- API keys are configured as `name:role:key` (`GENESIS_API_KEYS`), kept only as SHA-256 hashes and compared in constant time (`genesis_x_security`). Keys shorter than 24 characters are refused at startup. Generate one with `genesis-x keys new --name <name> --role <role>`.
- The dashboard calls the API from the server; no key reaches the browser. The hosted Vercel copy is a read-only snapshot with no API behind it.

<!-- generated:permissions -->
| Action | researcher | reviewer | admin | service | agent |
|---|---|---|---|---|---|
| `admin.manage` | — | — | yes | — | — |
| `approval.decide` | — | yes | yes | — | — |
| `approval.read` | yes | yes | yes | yes | yes |
| `audit.read` | — | yes | yes | — | — |
| `dataset.qc` | yes | — | yes | yes | — |
| `dataset.read` | yes | yes | yes | yes | yes |
| `dataset.register` | yes | — | yes | yes | — |
| `evidence.create` | yes | yes | yes | yes | yes |
| `evidence.promote` | yes | yes | yes | — | — |
| `evidence.promote_high` | — | yes | yes | — | — |
| `evidence.read` | yes | yes | yes | yes | yes |
| `experiment.create` | yes | — | yes | — | — |
| `experiment.read` | yes | yes | yes | yes | yes |
| `graph.write` | yes | yes | yes | yes | yes |
| `model.approve` | — | yes | yes | — | — |
| `model.evaluate` | yes | — | yes | yes | — |
| `model.read` | yes | yes | yes | yes | yes |
| `model.register` | yes | — | yes | yes | — |
| `model.retire` | — | yes | yes | — | — |
| `model.review` | — | yes | yes | — | — |
| `module.read` | yes | yes | yes | yes | yes |
| `predict.run` | yes | yes | yes | yes | yes |
| `system.read` | yes | yes | yes | yes | yes |
| `workflow.cancel` | yes | yes | yes | — | — |
| `workflow.read` | yes | yes | yes | yes | yes |
| `workflow.submit` | yes | yes | yes | yes | yes |
<!-- /generated -->

## Approvals and separation of duties

Consequential actions (model lifecycle changes, gated workflows) need an approval. The requester can never approve their own request, agents can never approve anything, and every decision needs a written rationale (`genesis_x_governance.approvals`).

## Policy-Aware Execution Gateway

Before a workflow is scheduled, the gateway checks the permitted uses of every input dataset version against the workflow's purpose (`genesis_x_governance.policies`). A dataset registered for research only cannot feed a workflow declared for another use.

## Audit and integrity

Every write records an audit event in a hash chain: each event's hash covers its content and the previous hash. `genesis-x audit verify` and `GET /api/v1/governance/audit/verify` recompute it. Details that look like secrets are redacted before they are stored. The reproducibility audit (`integrity.reproducibility_audit`, Domain 19) also re-hashes every passport output, dataset file and model artifact.

## Data protection

- Source datasets are never overwritten; dataset versions are immutable.
- `.env*` files are excluded from the Vercel upload (`apps/web/.vercelignore`), and the snapshot recorder removes local file paths before writing.
- No controlled-access or patient data is used; the acquisition manifest never downloads registration-only sources automatically.

## Threat model in brief

| Threat | Control |
|---|---|
| Stolen or guessed API key | long random keys, hashed at rest, constant-time comparison; rotate by editing `GENESIS_API_KEYS` |
| A research agent overreaching | `agent` role cannot approve, promote evidence or change model lifecycle |
| Tampering with results or records | checksums in passports, hash-chained audit log, the reproducibility audit |
| Analysing data outside its licence | permitted uses checked before scheduling |
| Secrets in logs | logs never include bodies, keys or file contents; audit details are redacted |

## Gaps

Consent tracking, encryption-at-rest configuration, single sign-on, differential privacy, federated learning, dependency scanning in CI and an incident-response runbook are not built (Domain 20 manifest).
