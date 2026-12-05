# Decisions

Architectural and scientific decisions, with the reason for each. Newest last.

## D-001 (superseded by D-008): keep the letter-based module layout

Recorded on 1 Nov 2026 before the owner asked for the prompt's layout. Superseded the same day.

## D-002 (superseded by D-008): fold proposed packages into existing ones

Superseded the same day: all 15 packages now exist, each holding real code moved out of the others or the API app, except `genesis_x_agents`, which states that it is planned and fails clearly when called.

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

## D-008: Restructure into the master prompt's layout by moving code, not rewriting it

On 1 Nov 2026 the owner asked for the completed domains to be rebuilt the way the master prompt specifies. The working, tested code was moved into `modules/domain_01_...` to `domain_25_...` and 15 shared packages. Nothing was rewritten from scratch: rewriting would have thrown away code that passed 105 tests and produced the recorded results. The changes:

- Python modules were moved (`git mv` on the device), imports rewritten, and `genesis_x_core.aliases` redirects every old dotted path to its new module.
- New packages hold code split out of existing ones: the knowledge graph out of evidence, provenance out of core, API-key handling (security), logging and readiness (monitoring), run reports (reporting), and the download transport (connectors). Compute inventory is new.
- Each module gained a manifest, configuration with its workflow defaults, result schemas, tests and an example; contract tests enforce the standard.
- Workflow defaults moved from code into each module's `config.yaml`. All 13 workflows' defaults were compared before and after and are identical.
- Model artifacts store only scikit-learn objects and records store portable URIs, so nothing on disk depended on the old layout.
- The dashboard has no separate `apps/research-workbench`: the dashboard's explore mode and per-domain pages fill that role. A separate app would duplicate them.

## D-009: Generate the documentation that describes code

The domain catalog, known limitations, API route table, permission matrix, validation table and workflow list are generated from the code by `scripts/generate_docs.py`, and a test fails when they are stale. Narrative documents are written by hand.

## D-010: Report nested tuning as infeasible rather than relax the design (Domain 18, R-1)

The TMS liver hepatocyte data has 4, 3 and 2 donors per stage. With leave-one-donor-out at both levels, every inner training set keeps every class only if every class has at least 3 donors. Here, 2 of the 9 outer folds (holding out a 20+ month donor) leave a single 20+ donor, and the inner fold that validates on it trains without that class. The alternatives were rejected:

- Skipping that inner fold would tune on a two-class problem and never validate on the 20+ class.
- Holding out one donor per class in the inner loop fails in the same folds.
- Cell-level inner splits put a donor on both sides.
- Dropping the 2 outer folds means no 20+ donor is scored, so three-class balanced accuracy is undefined.

So the engine plans every fold first, refuses an infeasible design with the full plan, and never skips folds. On AGE-X the pre-specified 500-gene setting stays the primary analysis. The gene-count sweep is reported as `descriptive_only` with `selection_permitted: false`. The fixed-setting rerun is described as an independent evaluation-loop check that shares Domain 02's model-fitting code, not as an independent replication. Regularisation strength is not tuned. Merging stages into two classes would make nesting feasible but asks a different question; it is not done unless the owner asks.

## D-011: One builder for the backend and the dashboard

On 1 Nov 2026 the owner ended the split in which a second assistant would build backend modules only and leave `apps/web` to this one. Each module is again built end to end in one session: backend, API, dashboard view, tests and documents. `HANDOFF_TO_WEB.md` existed only to pass work across that split and has been removed. Its single entry (R-1 on `/models`) was built, keeping its rules: no winner in the sweep, infeasibility shown instead of an empty metric, and the fixed-setting check never called a replication.

## D-012: Lab protocols and campaigns are experiment records; release is bound to a fingerprint

Domain 22 stores plate protocols as `Experiment(kind="plate_protocol")` and optimisation campaigns as `Experiment(kind="optimization_campaign")`, with measurements as `Observation` rows. The existing tables and their audit trail already fit, so no migration was needed. Release goes through the governance approvals: the approval's scope holds the protocol's SHA-256 fingerprint, release refuses if the fingerprint changed, and only a released protocol's script carries a release header. Drafts stay readable and dry-runnable, because a reviewer has to read the script to approve it.

The dry run executes the exported script itself, not a parallel model of it, against a simulated robot in a namespace that allows only `import opentrons`. A script that drifts from the plan therefore fails the dry run. The official Opentrons simulator is used as an outside cross-check in a separate environment (`TEST_REPORT.md`), not as a platform dependency: it pins older pydantic versions than the platform uses.

## D-013: Horizon statuses are decisions; conformal sets are never adjusted to look better

Domain 25's register (`horizon.yaml`) holds each frontier direction's status. The platform evaluates the advance and kill criteria and raises a review flag, but only a person changes a status, by editing the file, so the change is reviewed like code. Criteria whose source domain is not built are `no_source`, and manual criteria are `needs_person`; neither is ever scored.

Conformal sets are reported as computed. Below the minimum calibration size the threshold is infinite and every set is full; that is shown, not hidden behind a smaller heuristic set. A non-randomised APS set can be empty; it is counted as a miss rather than padded with the top label. Coverage from nine donors is always shown with its interval.

## D-014: Ageing is tested at the donor level, and gene sets against matched random sets

Every age test in Domains 01 to 03 uses the donor as the unit. Cells are summed per donor, tissue and cell type (the harmonised pseudobulk) before differential expression or gene-set scoring, so thousands of cells from a few mice are never treated as independent. The registered datasets share mice and each mouse has one age, so donor and age are not separated or corrected for. That limit is reported.

In these data nearly every gene set's score falls with age, and so do random sets of the same size and expression level. A hallmark or senescence set is therefore judged by where its correlation with age falls among matched random sets, and "up" and "down" mean above and below that distribution, not the sign of the correlation.
