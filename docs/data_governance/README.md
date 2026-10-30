# Data governance

* **Registration first:** analyses only accept registered dataset versions. A version records its portable URI, SHA-256 checksum, size, license, permitted uses, steward and lineage. Versions are immutable: a changed file needs a new version.
* **Permitted use:** before scheduling, the execution policy compares each input dataset's `permitted_uses` with the workflow's purpose (default `research`) and denies a mismatch.
* **Read-only sources:** source files are opened read-only and never rewritten. Outputs go to `GENESIS_RESULTS_ROOT` and `GENESIS_ARTIFACTS_ROOT`.
* **Approvals:** consequential workflows (costly, irreversible, laboratory, restricted export) require approval by someone other than the requester. Agents can prepare but never approve.
* **Audit:** every write is logged in a hash-chained table. Secrets in audit details are redacted. Run `genesis-x audit verify` periodically.
* **Secrets:** API keys live only in environment variables or a secret manager and are compared by hash. `.env` files are git-ignored.
* **Planned:** consent tracking, retention and deletion schedules, encryption-at-rest configuration, SSO.
