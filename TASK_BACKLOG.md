# Task backlog

One complete, tested module at a time. "Done" means it meets `docs/architecture/DEFINITION_OF_DONE.md`: it runs on real inputs, has tests, a workflow with a reproducibility passport, an API and a dashboard view, and states what its results do and do not establish. Ordered by priority; the first open item is the next task.

## Next task

**Domain 22 (V): Human-Supervised Self-Driving Lab Controller.** R-1 (Domain 18) was placed above it on 1 Nov 2026 at the owner's request and is now done. It needs no external data, and it closes the loop that Domain 08 opened: a planned experiment becomes a validated plate protocol.

All new code goes in `modules/domain_22_lab_automation/`, following the module standard (`docs/DEVELOPMENT_GUIDE.md`): `module.yaml`, `config.yaml`, `schemas.py`, `tests/`, `examples/example_workflow.py`, and a workflow spec under `workflows/experimental_validation/`.

1. `modules/domain_22_lab_automation/protocol.py`: a protocol schema with interlocks for pipette volume ranges, well capacity, tip counts, temperature ranges and required controls (positive, negative, no-template, reference gene). A violation blocks the protocol.
2. `layout.py`: a randomised 96-well (and 384-well) layout with controls and technical replicates, optional edge avoidance, and a seed.
3. `export.py`: Opentrons Python API v2 protocol text, never executed by the platform; a simulated instrument adapter that dry-runs it step by step for development.
4. `optimizer.py`: a Gaussian process with expected improvement and a Latin hypercube start, for optimisation campaigns.
5. Campaigns stored as `Experiment(kind="optimization_campaign")`; a protocol is released only through `request_approval`, with separation of duties.
6. Workflow `lab.optimizer_benchmark` on Branin and Hartmann-3 against random search, labelled as a software test, not lab data.
7. A qPCR plate generated from a planned Domain 08 experiment.
8. API `/api/v1/lab`; dashboard `/lab` with a plate-and-pipette hologram; tests; README, catalog and status updates.

Resume (WSL, in the project folder, virtual environment active):

```bash
cd /mnt/c/Users/presi/Projects/genesis-x-research-studio
source ~/.venvs/genesis-x/bin/activate
uv pip install -e . --no-deps        # once after the restructure: registers the new packages
genesis-x db upgrade                 # migration 0002
PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -q          # expect 188 passed
```

## Queue after that

| Priority | Domain | Task | Blocked on |
|---|---|---|---|
| 2 | 23 (W) | Candidate-to-Development Readiness Model: readiness levels from the evidence each candidate has | best after 05, 06, 07; a scaffold can start now |
| 3 | 24 (X) | Research Portfolio Intelligence Engine: hypotheses and programmes, maturity, value of next steps (reuses 08's information gain) | — |
| 4 | 25 (Y) | Frontier extensions: horizon register with kill criteria; conformal prediction for AGE-X | — |
| 5 | 12 (L) | Multi-Agent Scientific Debate: proposer, critic and judge over platform evidence, outputs recorded as E0 | an LLM API key; built to that boundary without one |
| 6 | 15 (O) | DBTL Registry: construct checks (GC, restriction sites, repeats), codon optimisation | a GENCODE CDS entry in `datasets/manifest.yaml` |
| 7 | 05 (E) | Target Readiness Scorecard | owner's tier-2 download registered (Open Targets, HPA, GTEx) |
| 8 | 14 (N) | Clinical Evidence Bridge | tier 2 (TMS all tissues, GTEx, HPA) |
| 9 | 17 (Q) | Robust Intervention Planner | tier 2 (STRING) |
| 10 | 16 (P) | Environment-Genome-Phenotype Atlas | Alliance orthology and CTD manifest entries |
| 11 | 04 (D) | Genetic evidence: network propagation, GWAS support | tier 2 (STRING, GWAS Catalog) |
| 12 | 06 (F, F2) | Design-to-Assay Loop; AlphaFold structures | tier 3 (ChEMBL, AlphaFold), RDKit |
| 13 | 07 (G) | Therapeutic Liability Engine | tier 3 (TDC, openFDA) |
| 14 | 10 (J) | Digital-Twin Credibility Index | BioModels API |
| 15 | 13 (M) | Living Evidence Review | Europe PMC and ClinicalTrials.gov APIs |
| 16 | services | Drift monitoring, compute broker, consent tracking, contradiction detection, identifier mapping | — |
| 17 | all | Integration and hardening (Phase 11): run every workflow, refresh the snapshot, redeploy | — |

## Owner actions pending

- Rerun R-1 on this machine's own database, so the passport records this machine's commit (the recorded run was made on the cloud copy): `genesis-x run reliability.nested_cv --dataset tms_liver_smartseq2`, or, with the API running, `POST /api/v1/workflows/runs` with `{"workflow_id": "reliability.nested_cv", "inputs": {"dataset_version_id": "dsv_03h58g5kztsz73hrlq2mgx83z"}}`. Expect `nested_tuning_infeasible` and a fixed 500-gene check that matches the recorded pseudobulk runs.
- Register the tier-2 download (`genesis-x data fetch`, then registration) so 05, 14, 17 and 16 can start.
- On this machine, before the next local run: `pip install -r requirements/lock.txt` (adds pyscf), `genesis-x db upgrade` (migration 0002), restart the API, then run the new workflows (`causal.falsification_battery`, `knowledge.build_reference_graph` after `genesis-x data fetch hetionet,hetionet_nodes`, `quantum.advantage_verification`, `experiments.value_ranking`).
- To publish Domain 08 and the restructured registry on Vercel: `npm run build && npm run snapshot` in `apps/web` with the API running, then `scripts\deploy-vercel.cmd`.

## Done (most recent first)

- 1 Nov 2026, Domain 18 (R) slice R-1 (placed above Domain 22 by the owner): nested donor-level cross-validation engine with strict feasibility planning (`genesis_x_validation.nested`) and workflow `reliability.nested_cv`. On the TMS liver data nested tuning is infeasible (4, 3 and 2 donors per stage); the fixed 500-gene result matched both recorded pseudobulk runs exactly; the gene-count sweep is descriptive only. Its `/models` view and `GET /api/v1/benchmarks/nested-cv` followed the same day, when backend and dashboard work were rejoined (D-011).
- 1 Nov 2026: restructure into the master prompt's layout. 25 `modules/domain_NN_*` folders, 15 shared packages, a manifest, configuration, schemas, tests and examples for every implemented module, a documented spec for every workflow, the 12 required documents, and the reproducibility audit (Domain 19). Every workflow was re-run on the real data (see `TEST_REPORT.md`).
- 1 Nov 2026, Domain 08 (H): Experiment Value Calculator and closed-loop learning, with the `/experiments` decision tree.
- 1 Nov 2026: Vercel snapshot refreshed with Domains 04, 11 and 09 (750 recorded answers).
- 1 Nov 2026, Domain 09 (I): Quantum Advantage Verification Suite.
- 1 Nov 2026, Domain 11 (K): Hetionet reference graph and Discovery Lineage Graph.
- 1 Nov 2026, Domain 04 (D): Scientific Falsification Engine.
- 31 Oct 2026, Domain 03 (C): Genome-to-Mechanism Engine and `/genome`.
- 30 Oct 2026, Phases 01–02: platform rebuild; AGE-X reproduced.
