# Definition of done for a GENESIS-X module (blueprint section 19)

A module is not complete because a script runs. Before changing a module's status in `modules/catalog.yaml` from `planned` to anything else, it must have:

- [ ] A documented scientific purpose and intended use (module README).
- [ ] Versioned input and output schemas (contracts in `genesis_x_core.entities` or the module, exported to `schemas/`).
- [ ] Inputs taken from registered dataset versions; provenance requirements documented.
- [ ] A working implementation and unit tests.
- [ ] Integration and contract tests (API namespace, schema, migration).
- [ ] A baseline and a documented evaluation protocol using `genesis_x_validation`.
- [ ] Known limitations and uncertainty handling, surfaced in every response.
- [ ] Reproducible execution through a registered workflow, with saved outputs and a reproducibility passport.
- [ ] Logging, structured errors and resource limits.
- [ ] Permission checks through `genesis_x_governance` and audit events for every write.
- [ ] API and dashboard integration where appropriate.
- [ ] Documentation and an updated registry entry.
- [ ] An acceptance decision recorded by a reviewer other than the author.

For research modules, also write down what the results **do and do not establish**. The reproducibility passport has `establishes` and `does_not_establish` fields for this.
