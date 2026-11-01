# Domain 20: Privacy, security, ethics and governance (Policy-Aware Execution Gateway)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/governance`
- Dashboard: `/governance`
- Source: `modules/domain_20_governance`, `packages/genesis_x_governance`, `packages/genesis_x_security`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Who may do what, and proof of what was done. Five roles (researcher, reviewer, admin, service, agent) with an explicit permission table; anything not listed is denied. API keys are stored only as SHA-256 hashes and compared in constant time. Consequential actions need approvals with separation of duties: a requester never approves their own request, and agents never approve anything. The Policy-Aware Execution Gateway checks a dataset's permitted uses before a workflow may run on it. The code is in `genesis_x_governance` and `genesis_x_security`.

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_20_governance/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `tests/unit/test_governance.py`
- `tests/security/test_security.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| A requester cannot approve their own request; agents cannot approve | passed | `tests/unit/test_governance.py` |
| Unauthenticated and wrong-role requests are refused | passed | `tests/security/test_security.py` |

## Known limitations

- Designed for one workstation; no multi-tenant isolation.

## Gaps

- consent tracking
- encryption-at-rest configuration
- single sign-on
- differential privacy and federated learning
- threat model and dependency scanning
