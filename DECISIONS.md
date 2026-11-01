# Decisions

Architectural and scientific decisions, with the reason for each. Newest last.

## D-001: Keep the letter-based module layout; map it to the master prompt's numbering

The master prompt proposes `modules/domain_01_biological_data/` and so on. The repository already had working, tested modules under `modules/aging/age_x`, `modules/genomics/omni_genome_x`, `modules/causal_biology` and others, keyed by blueprint letters A–Y. Renaming them would break imports, migrations, stored result paths and the published snapshot, and rule 9 forbids silently replacing working code. The mapping lives in `IMPLEMENTATION_STATUS.md`. A rename can happen later as one deliberate, tested change if the owner wants it.

## D-002: Fold some proposed packages into existing ones until they carry their own weight

The knowledge graph lives in `genesis_x_evidence` (graphs are built from claims and evidence), provenance in `genesis_x_core`, and security in `genesis_x_governance`. `genesis_x_compute`, `genesis_x_agents`, `genesis_x_reporting`, `genesis_x_monitoring` and `genesis_x_connectors` will be created when the domains that need them are built (21, 12, 24, 21, and 05–07 respectively), not as empty folders. This follows rule 15 (no premature infrastructure).

## D-003: SQLite and an in-process or local worker, not PostgreSQL and Redis, for now

Single-user research on one workstation. The SQLAlchemy models and Alembic migrations are database-agnostic, so PostgreSQL is a configuration change (`GENESIS_DATABASE_URL`) when it is needed.

## D-004: Quantum chemistry on an exact statevector simulator written in NumPy, not Qiskit or PennyLane

The suite's question is whether a quantum method would beat fair classical baselines. An exact, noiseless statevector in the particle-conserving sector is the most favourable case for the quantum method; if it shows no advantage, no noisy hardware will. PySCF provides the integrals and the classical baselines. Qiskit and PennyLane adapters remain on the backlog for noise models and hardware access (Domain 09 gaps).

## D-005: Experiment Value Calculator plans from conservative effect sizes

Effects measured on 6 pseudobulked donors, on genes chosen because they differed, came out at d = 10–40. Planning on those numbers would recommend 2 mice per group. Plans therefore use the lower end of the 90% confidence interval for d (non-central t inversion), capped at d = 2, with at least 3 animals per group. All three are lab-editable settings in `configs/experiments/costs.yaml`. The resulting 12-way tie at the top is reported as a tie and broken by the uncapped lower bound.

## D-006: Closed-loop conclusions link evidence but never promote a claim

Concluding an experiment links its outcome to the claim as `experimental_observation` evidence and updates the belief used for ranking. The claim's maturity (E0–E5) moves only through a reviewer's promotion, per the master prompt's Part 8: "Never automatically promote a computational prediction into an experimental finding." Maturity stages are cumulative, so one experiment alone supports at most E1 until a second independent source gives E2.

## D-007: Test interactive flows that write data on a throwaway database

Browser tests that plan experiments and enter test measurements run against a copy of the database, which is deleted afterwards. Test measurements never reach the real database or the published snapshot (rule 11: no invented experimental results).
