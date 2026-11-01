# Implementation roadmap

Started 1 Nov 2026 at the owner's request to implement every phase and domain of the master architecture, give each a working hologram, and publish the result to Vercel.

The rule that governs all of it is blueprint section 19 (`DEFINITION_OF_DONE.md`): a capability is marked built only when it runs on real inputs, has tests, a workflow with a reproducibility passport, an API and a dashboard view, and says what its results do and do not establish. Parts that need equipment, hardware or data this project cannot obtain (a robotic lab, quantum hardware, GPUs, controlled patient data, a wet lab) are built up to that boundary and listed as gaps. They are never simulated and presented as real.

Blueprint section 17 names phases 04–07 but their text is not in the repository; this plan sequences them along the chain in section 21 (data, patterns, hypotheses, causal evidence, targets, candidates, pharmacology, experiments, validation, translation).

## Phases

The master build prompt's phases (Part 14), with the blueprint's earlier phase names where they differ.

| Phase | Scope | State |
|---|---|---|
| 0 Repository and environment audit | inspect, back up, architecture documents, implementation registry | done (30 Oct 2026; restructured into the prompt's layout 1 Nov 2026) |
| 1 Core platform foundation | packages, configuration, database and migrations, API, auth, logging, workflows, registries, audit, tests, frontend shell | done |
| 2 AGE-X from scratch | real data processing, donor-aware evaluation, reports, visualisation | done for the age-stage slice; reproduced on the real data (`docs/validation/AGE_X_RERUN_2026-10-30.md`) |
| 3 OMNI-GENOME-X from scratch | genomics and systems biology | in progress: reference index, enrichment, genome view done |
| 4 Biological and causal intelligence | AGE-X and OMNI-GENOME-X joined through evidence, causal tests and knowledge graphs | in progress: Falsification Engine (04) and knowledge graphs (11) done for their slices |
| 5 Target intelligence | prioritisation, dossiers, tractability, safety | not started (waits for tier-2 data) |
| 6 Molecular AI and drug discovery | representation, retrieval, structures, candidate evaluation, ADMET | not started (waits for tier-3 data) |
| 7 Experimental science | planning, lab interfaces, QC, feedback | in progress: Experiment Value Calculator and closed loop (08) done; lab controller (22) next |
| 8 Quantum and digital twins | independent, reproducible experimental modules | quantum (09) done for its slice; digital twins (10) not started |
| 9 AI scientist and frontier research | agents, literature, debate, adaptive benchmarks | not started |
| 10 Translational and governance systems | biomarkers, clinical evidence, manufacturing, security, governance, portfolio | governance (20) partial; the rest not started |
| 11 Complete integration and hardening | full test suites, migrations, workflows, permissions, provenance, backups, documentation | continuous: every module meets the module standard and passes the contract tests |

## Domains

Data: **have** = registered now; **t2/t3** = in `datasets/manifest.yaml`, downloaded by the owner in WSL; **new** = to add to the manifest; **api** = queried at run time.

| Domain | What gets built | Data | Hologram |
|---|---|---|---|
| D Causal biology, Scientific Falsification Engine | Pre-registered falsification tests for claims and models (label permutation, matched random gene sets, donor-holdout replication, negative controls), results recorded as supporting or contradicting evidence; network propagation from AGE-X genes; human genetic support from GWAS | have, t2 (STRING, GWAS Catalog) | Hypothesis under test: predictions as beams, null distributions as particle clouds |
| E Target intelligence, Target Readiness Scorecard | Per-gene scorecard: ageing evidence, genetic association, tissue specificity, tractability, safety, known chemistry, each with its source | t2 (Open Targets, HPA, GTEx) | Radar scorecards in orbit |
| F Molecular AI, Design-to-Assay Loop | Ligands per target, fingerprints and descriptors, scaffold-split QSAR with a baseline, generative analogues scored for activity, ADMET and synthesizability, assay recommendations | t3 (ChEMBL) | Molecules assembling atom by atom |
| F2 Protein structures | AlphaFold models for target proteins, confidence profiles, contacts, pockets | t3 (AlphaFold) | The real Cα trace as a ribbon, coloured by confidence |
| G Pharmacology, ADMET, Therapeutic Liability Engine | Rule filters (Lipinski, Veber, PAINS, Brenk), trained ADMET models with baselines, adverse-event disproportionality | t3 (TDC, openFDA), ChEMBL | Liability rings around a compound |
| H Experimental science, Experiment Value Calculator | Protocol registry, expected value of information per proposed experiment, results ingestion | have | Decision tree of experiments |
| I Quantum, Quantum Advantage Verification Suite | Electronic structure for small molecules, VQE on a simulated statevector against exact and classical baselines, advantage claims tested and recorded | none needed (QM9 optional) | Qubit register and molecular orbitals |
| J Digital twins, Digital-Twin Credibility Index | Mechanistic ODE models (SBML), simulation, sensitivity analysis, calibration to data, credibility assessment | api (BioModels) | Model species and fluxes over time |
| K Knowledge graph, Discovery Lineage Graph | Hetionet and ontology import, path queries, lineage from data to decision | have (CL, UBERON, GO), t2 (Hetionet, PrimeKG) | Force-directed graph |
| L Research agents, Multi-Agent Scientific Debate | Proposer, critic and judge agents over platform evidence with read-only tools; outputs recorded as E0 for human review | needs an LLM API key | Debate arena |
| M Literature, Living Evidence Review | Europe PMC search (papers and patents), screening, change tracking, links to claims; ClinicalTrials.gov | api | Citation constellation |
| N Biomarkers and translation, Clinical Evidence Bridge | Age-associated genes across tissues, human relevance in GTEx, secreted proteins detectable in blood, evidence level per candidate | t2 (TMS all tissues, GTEx, HPA) | Body map with tissues lighting up |
| O Synthetic biology, DBTL Registry | Construct design and checks (GC, restriction sites, repeats), codon optimisation, design-build-test-learn records | new (GENCODE CDS) | Plasmid map |
| P Evolution, microbiome, exposome | Ortholog conservation across model organisms, chemical exposures linked to ageing genes, microbiome where data allow | new (Alliance orthology, CTD) | Tree of life |
| Q Resistance and systems treatment, Robust Intervention Planner | Bypass paths when a target is inhibited, combinations that cover a mechanism under knockouts | t2 (STRING), K | Network with knockouts and rerouting |
| V Laboratory automation, Human-Supervised Self-Driving Lab Controller | Protocols, plate layouts, interlocks, human approval gates, Bayesian optimisation loop, export to robot formats; no instrument is driven | none | Plate and pipette rig |
| W Manufacturing and development, Candidate-to-Development Readiness Model | Readiness levels across target, chemistry, safety, synthesis, IP and regulatory evidence | from E, F, G, M | Readiness ladder |
| X Research orchestration, Research Portfolio Intelligence Engine | Portfolio of hypotheses and programmes, evidence maturity, value and cost of next steps | all | Portfolio galaxy |
| Y Frontier research extensions | Horizon scanning with kill criteria and evidence tracking | from M | Frontier constellation |

## Foundational service gaps

| Service | Gap to close |
|---|---|
| Evidence engine | contradiction detection across claims; living review (with M) |
| Workflow engine | per-step resource limits (time, memory) |
| Dataset registry | public dataset discovery, compatibility scoring |
| Model registry | drift monitoring |
| Identifiers | Ensembl, UniProt and ontology mapping services |
| Validation and falsification | the falsification engine (D) |
| Compute orchestrator | compute broker with cost accounting; local CPU only, GPU and quantum backends listed as unavailable |
| Governance | consent tracking, encryption-at-rest configuration, single sign-on configuration |
| Knowledge graph | ontology import (with K) |
| Closed-loop learning | observations into model updates, active-learning recommendations |

## Progress

Each row moves to `partially_implemented` in `modules/catalog.yaml` only when it meets the definition of done for its slice. Progress is recorded here as it happens.

### Checkpoint, 1 Nov 2026 (11:55 IST)

Saved so work can resume in a new session from the repository alone. Full suite: 103 tests passing.

| Domain | State at checkpoint |
|---|---|
| C Genomics | done for this slice: Genome-to-Mechanism Engine, `/genome` hologram (karyogram, LocusZoom), claims and verdicts from the hologram |
| D Causal | done for this slice: Scientific Falsification Engine (`causal.falsification_battery`, six pre-registered tests), `/causal` hologram, verdicts recorded as evidence. Findings: accuracy survives an exact permutation test (p = 0.011); the every-fold gene list does not beat shuffled labels (p = 0.535); enrichment does not beat matched random sets (p = 0.164); the oldest group is all male; composition alone gives 44% against 78% from expression |
| K Knowledge graph | done for this slice: Hetionet reference graph with CL, UBERON and GO; path queries; Discovery Lineage Graph; `/knowledge` hologram. 30 of 37 AGE-X genes map into Hetionet |
| I Quantum | done for this slice: Quantum Advantage Verification Suite (`quantum.advantage_verification`, PySCF plus a simulated statevector VQE on H2, HeH+, LiH, H4, H2O); `/quantum` hologram. VQE within 0.1 mHa of exact everywhere; verdict "no advantage" because exact classical answers exist |
| H Experiments | in progress. Built and tested: migration 0002 (experiment kind; observation conditions, replicate, recorded_by, notes), `value.py` (power, sample size, Bayesian information gain), `candidates.py` (qPCR per AGE-X gene, independent-cohort replication), `configs/experiments/costs.yaml`, workflow `experiments.value_ranking` (registered), `closed_loop.py` (plan from a candidate, record observations, conclude with the pre-registered test, posterior, evidence on the claim), `service.py`; re-ranking starts from concluded experiments' posteriors. Not yet done: API routes (`GET /experiments/value`, `POST /experiments/value/evaluate`, `POST /experiments/value/{result}/candidates/{id}/plan`, `GET/POST /experiments/{id}/observations`, `POST /experiments/{id}/conclude`), the `/experiments` decision-tree hologram, catalog and README updates, closed-loop service entry in the catalog |

Next, in order:

1. Finish H (above), then V: `modules/domain_22_lab_automation/` with `protocol.py` (interlocks: pipette volume ranges, well capacity, tip counts, temperature ranges, required controls), `layout.py` (randomised 96-well layout with controls), `export.py` (Opentrons API v2 script text, never executed), `optimizer.py` (Gaussian process with expected improvement, Latin hypercube start), campaigns as `Experiment(kind="optimization_campaign")`, release only through `request_approval` with separation of duties; workflow `lab.optimizer_benchmark` on Branin and Hartmann-3, labelled as a software test; `/api/v1/lab`; `/lab` plate-and-pipette hologram.
2. L (needs an LLM key: build to that boundary), W, X, Y, O (needs a GENCODE CDS manifest entry).
3. Tier-2 domains E, N, Q, P and D genetics once the owner's downloads are registered (`genesis-x fetch hetionet,hetionet_nodes` on this machine as well).
4. Tier-3 domains F, F2, G, J, M.
5. Service gaps, a run-every-workflow script for WSL, the full test suite, a fresh snapshot (`npm run build`, `npm run snapshot`), then `cmd.exe /c 'scripts\deploy-vercel.cmd'` from `apps/web`.

Before the next deploy, on this machine: `pip install -r requirements/lock.txt` (adds pyscf), `alembic upgrade head` (migration 0002), restart the API so it has `GENESIS_RESULTS_ROOT`, and run the new workflows so the snapshot has their results.

### 1 Nov 2026 (15:30 IST): Domain H finished for this slice

H now has its API, the `/experiments` decision-tree hologram, closed-loop learning (plan, measure, conclude, re-rank), cautious planning effects and tests. The closed-loop service is `partially_implemented`. From here on, progress is tracked against the master prompt's 25-domain numbering in `IMPLEMENTATION_STATUS.md`, with the queue in `TASK_BACKLOG.md`. The next task is Domain V (22).

### 1 Nov 2026 (evening IST): restructured to the master prompt

The code now follows the master prompt's repository layout: 25 `modules/domain_NN_*` folders and 15 shared packages. Each implemented module has a manifest, configuration, schemas, tests and an example, and every workflow has a documented spec. The 12 documents exist, with the code-derived parts generated. Domain 19 gained the reproducibility audit. All 173 tests pass, and every workflow was re-run on the real data with the restructured code. The next task is unchanged: Domain 22 (V), the lab controller.
