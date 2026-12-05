# Task backlog

One complete, tested module at a time. "Done" means it meets `docs/architecture/DEFINITION_OF_DONE.md`: it runs on real inputs, has tests, a workflow with a reproducibility passport, an API and a dashboard view, and states what its results do and do not establish. Ordered by priority; the first open item is the next task.

## Next task

**Domain 12 (L): Multi-Agent Scientific Debate.** A proposer, a critic and a judge argue over platform evidence, and the outputs are recorded as E0 claims. Built up to the boundary of an LLM key: the debate protocol, the evidence packets, the transcript schema, scoring rules and the dashboard. Without a key, nothing pretends to be a model's answer.

After 12, the queue continues with Domain 15 (DBTL registry and construct checks).

Resume (WSL, in the project folder, virtual environment active):

```bash
cd /mnt/c/Users/presi/Projects/genesis-x-research-studio
source ~/.venvs/genesis-x/bin/activate
PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -q          # expect 254 passed
genesis-x run frontier.horizon_review
genesis-x run frontier.conformal_agex --dataset tms_liver_smartseq2
```

## Queue after that

| Priority | Domain | Task | Blocked on |
|---|---|---|---|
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

- Register the tier-2 files on this machine so Domains 01 to 03 run on its own records (they ran on the cloud copy): `tms_facs_all_tissues` (adipose, bone marrow), `string_mouse`, `gwas_catalog_associations`, `hpa_proteinatlas`, `drugage` and `hannum_methylation` (`genesis-x data fetch --tier 2 --register` registers what it finds downloaded). Then run, in order: `data.single_cell_audit` (per dataset), `data.compatibility`, `data.harmonised_pseudobulk`, `data.methylation_qc --dataset hannum_methylation`, `genomics.pseudobulk_de`, `genomics.network_genetics`, `aging.mechanism_atlas`, `aging.senescence_scores`, `aging.tissue_signatures`, `aging.methylation_clock --dataset hannum_methylation`.
- Run the Domain 25 workflows on this machine's own records (the recorded runs were made on the cloud copy): `genesis-x run frontier.conformal_agex --dataset tms_liver_smartseq2`, then `genesis-x run frontier.horizon_review`. Expect informative sets only at α 0.2 and 0.3, and the quantum entry flagged for review.
- Rerun R-1 on this machine's own database, so the passport records this machine's commit (the recorded run was made on the cloud copy): `genesis-x run reliability.nested_cv --dataset tms_liver_smartseq2`, or, with the API running, `POST /api/v1/workflows/runs` with `{"workflow_id": "reliability.nested_cv", "inputs": {"dataset_version_id": "dsv_03h58g5kztsz73hrlq2mgx83z"}}`. Expect `nested_tuning_infeasible` and a fixed 500-gene check that matches the recorded pseudobulk runs.
- Register the tier-2 download (`genesis-x data fetch`, then registration) so 05, 14, 17 and 16 can start.
- On this machine, before the next local run: `pip install -r requirements/lock.txt` (adds pyscf), `genesis-x db upgrade` (migration 0002), restart the API, then run the new workflows (`causal.falsification_battery`, `knowledge.build_reference_graph` after `genesis-x data fetch hetionet,hetionet_nodes`, `quantum.advantage_verification`, `experiments.value_ranking`).
- To publish Domain 08 and the restructured registry on Vercel: `npm run build && npm run snapshot` in `apps/web` with the API running, then `scripts\deploy-vercel.cmd`.

## Done (most recent first)

- 3 Nov 2026, Domains 01, 02 and 03 against the tier-2 data.
  - Domain 01: per-cell QC, doublets, batch diagnostics, dataset compatibility, harmonised pseudobulk across tissues and methylation QC.
  - Domain 02: the Aging Mechanism Atlas (hallmarks across 40 tissue x cell-type contexts), senescence and SASP scores, tissue signatures and an epigenetic clock (held-out MAE 3.3 years).
  - Domain 03: donor-level differential expression, STRING networks and GWAS / LongevityMap genetics.
  - Dashboards `/datasets`, `/ageing` and `/expression`.
- 2 Nov 2026, Domain 25 (Y): Frontier research extensions.
  - The horizon register: seven frontier directions with advance and kill criteria evaluated against the records; review flags, never automatic status changes.
  - A conformal prediction engine and `frontier.conformal_agex`: per-donor stage sets for AGE-X. With 9 donors, informative sets exist only at α ≥ 0.2; 90% sets need 10 donors.
  - `/api/v1/frontier` and the `/frontier` constellation hologram with the donor strip.
- 1 Nov 2026, Domain 24 (X): Research Portfolio Intelligence Engine.
  - A decision board in five lanes (waiting on a person, integrity, experiments worth running, evidence gaps, data that would unblock the most). Each lane is ordered by its own measure, and lanes are ordered by a stated policy.
  - A programme view of all 25 domains and the hypothesis registry.
  - Workflow `portfolio.review`, `GET /api/v1/system/portfolio` and the `/portfolio` decision-compass hologram.
- 1 Nov 2026, Domain 23 (W): Candidate-to-Development Readiness Model.
  - A ten-rung ladder scored from linked evidence; every status cites its record.
  - Levels are gated, with blockers, next steps and what-if levers.
  - Workflow `readiness.assess`, `/api/v1/manufacturing/readiness` and the `/readiness` hologram of candidate towers.
  - On the owner's records, all 37 AGE-X candidates are at level 1, blocked by the falsified gene list; 11 have biological plausibility and 5 have known binders.
- 1 Nov 2026, Domain 22 (V) dashboard `/lab`: plate-and-pipette hologram replaying the dry run, interlock lights, optimiser landscape; plate map, release flow, campaigns, benchmark curves and the optimiser sandbox.
- 1 Nov 2026, Domain 22 (V) backend: plate protocols with eleven interlocks, randomised 96/384 layouts, qPCR plates from Domain 08 experiments, Opentrons export with a simulated dry run (cross-checked in the Opentrons simulator), release through a reviewer's approval bound to the protocol fingerprint, optimisation campaigns (Latin hypercube, then GP with expected improvement), the `lab.optimizer_benchmark` workflow and `/api/v1/lab`.
- 1 Nov 2026, Domain 18 (R) slice R-1 (placed above Domain 22 by the owner): nested donor-level cross-validation engine with strict feasibility planning (`genesis_x_validation.nested`) and workflow `reliability.nested_cv`. On the TMS liver data nested tuning is infeasible (4, 3 and 2 donors per stage); the fixed 500-gene result matched both recorded pseudobulk runs exactly; the gene-count sweep is descriptive only. Its `/models` view and `GET /api/v1/benchmarks/nested-cv` followed the same day, when backend and dashboard work were rejoined (D-011).
- 1 Nov 2026: restructure into the master prompt's layout. 25 `modules/domain_NN_*` folders, 15 shared packages, a manifest, configuration, schemas, tests and examples for every implemented module, a documented spec for every workflow, the 12 required documents, and the reproducibility audit (Domain 19). Every workflow was re-run on the real data (see `TEST_REPORT.md`).
- 1 Nov 2026, Domain 08 (H): Experiment Value Calculator and closed-loop learning, with the `/experiments` decision tree.
- 1 Nov 2026: Vercel snapshot refreshed with Domains 04, 11 and 09 (750 recorded answers).
- 1 Nov 2026, Domain 09 (I): Quantum Advantage Verification Suite.
- 1 Nov 2026, Domain 11 (K): Hetionet reference graph and Discovery Lineage Graph.
- 1 Nov 2026, Domain 04 (D): Scientific Falsification Engine.
- 31 Oct 2026, Domain 03 (C): Genome-to-Mechanism Engine and `/genome`.
- 30 Oct 2026, Phases 01–02: platform rebuild; AGE-X reproduced.
