# Changelog

## 3 Nov 2026: Domains 01, 02 and 03 completed against the owner's tier-2 data

Added, Domain 01 (`modules/domain_01_biological_data/`):

- `cellqc.py`: per-cell library size, genes detected, and mitochondrial, ribosomal and spike-in fractions. Outliers are flagged within each donor by median absolute deviations, and a metric whose features carry no counts is reported as unavailable.
- `doublets.py`: Scrublet-style doublet scores against simulated doublets, within each donor. A threshold is set only when the simulated scores form two separated modes.
- `batch.py`: PCA variance explained by donor, age, sex, depot and depth, overall and within cell types; neighbourhood mixing; donor-level nesting and Cramer's V.
- `harmonise.py`: stage labels harmonised to months, cell types mapped to the Cell Ontology by exact name or synonym, and pairwise requirements for pooling, replication and paired analysis.
- `methylation.py`: streaming GEO series-matrix reader (contact fields dropped), beta-value QC and a checksummed cached matrix.
- Workflows `data.single_cell_audit`, `data.compatibility`, `data.harmonised_pseudobulk` and `data.methylation_qc`, with schemas, specs, `service.py` and `GET /api/v1/datasets/audits`, `/audits/{version_id}`, `/compatibility`, `/pseudobulk` and `/methylation`.
- `/datasets`: a 3D cell cloud in the dataset vault (coloured by age, donor, cell type, sex, depot, QC flags or doublet score), plus audit panels, batch charts, the compatibility table, the pseudobulk inventory and the methylation QC.
- `genesis-x run --version`: picks one file of a multi-file dataset (one TMS tissue) by name.

Added, Domain 02 (`modules/domain_02_age_x/`):

- `genesets.py`: donor-level gene-set scores tested against age with permutations and against matched random gene sets.
- `atlas.py`: the twelve hallmarks of ageing as GO term sets, plus their evidence layers.
- `mechanisms.py`, with three workflows:
  - `aging.mechanism_atlas`: hallmark evidence, expression with age in 40 tissue x cell-type contexts, and DrugAge compounds through Hetionet;
  - `aging.senescence_scores`: CellAge sets and a SASP proxy;
  - `aging.tissue_signatures`: shared versus tissue-specific ageing genes.
- `clock.py`, `clock_workflow.py`: `aging.methylation_clock`, an elastic-net clock with screening and penalty chosen inside each outer fold; acceleration by sex and site; an ethnicity transfer check; CpG stability.
- `GET /api/v1/aging/atlas`, `/senescence`, `/signatures`, `/clock` and the `/ageing` dashboard: the hallmark-wheel hologram with the clock at its centre, the hallmark x context matrix, senescence strips, signatures and the clock plot.

Added, Domain 03 (`modules/domain_03_omni_genome_x/`):

- `de.py`, `de_workflow.py`: `genomics.pseudobulk_de`. Donor-level differential expression with a moderated linear model (limma-trend style), sex as a covariate when possible, and FDR per context.
- `network.py`, `gwas.py`, `network_workflow.py`: `genomics.network_genetics`.
  - STRING subnetworks against degree-matched random sets.
  - GWAS Catalog trait groups and LongevityMap overlaps, with FDR.
  - Human Protein Atlas annotations.
- `GET /api/v1/genomics/de`, `/de/context`, `/networks`, `/networks/context` and the `/expression` dashboard: the subnetwork hologram, context table, volcano plot, top genes and genetic overlaps.

Tests: `test_audit.py` (12), `test_mechanisms.py` (7), `test_expression.py` (6).

Changed:

- Panel headers wrap, segmented switches scroll and drop-downs shrink at phone width.
- The snapshot recorder visits the new pages and every audited dataset.
- Domain 02's dashboard is now `/ageing` (the gene-to-protein tour stays at `/biology`).

## 2 Nov 2026: Domain 25 (Y), Frontier research extensions

Added:

- `packages/genesis_x_validation/conformal.py`, a conformal prediction engine:
  - split conformal and leave-one-out cross-conformal sets with LAC and APS scores;
  - the finite-sample rule (`min_calibration_size`): below it the threshold is infinite and every set is full;
  - empty sets reported and counted as misses, never padded;
  - a Clopper-Pearson interval for observed coverage.
- `modules/domain_25_frontier_research/`:
  - `horizon.yaml`, the horizon register: seven frontier directions, each with a question, advance criteria and kill criteria;
  - `horizon.py`: criteria evaluated against the records (quantum report, falsification battery, optimiser benchmark and campaigns, module registry, conformal report) as met, not met, triggered, not triggered, no source or needs a person, each citing its record; review flags never change a status;
  - `conformal_agex.py`: out-of-fold probabilities per AGE-X donor from Domain 02's pipeline, then cross-conformal sets per error rate and score.
- Workflows `frontier.conformal_agex` and `frontier.horizon_review` (`workflows.py`, `schemas.py` with `ConformalReport` and `HorizonReview`, `workflows/frontier/`), config, example, README and manifest.
- `/api/v1/frontier`: `horizon`, `horizon/{entry_id}`, `conformal` and `conformal/calibration-size`.
- Dashboard `/frontier`:
  - the frontier-constellation hologram: a star per horizon entry with its criteria orbiting it, links between entries that share a domain, and a strip of held-out donors whose lit cubes are the stages in each set, with an empty slot for the tenth donor that 90% sets need;
  - the register table, the selected entry's criteria with evidence, per-donor sets with an error-rate and score switch, coverage and set-size charts, the calibration-size table and calculator, and limitations;
  - a "Frontier" entry in the Domains menu, and the page in the snapshot.
- Tests: `modules/domain_25_frontier_research/tests/test_frontier.py` (9).

## 1 Nov 2026: Domain 24 (X), Research Portfolio Intelligence Engine

Added (`modules/domain_24_research_orchestration/`):

- `portfolio.py`:
  - `board`, a pure function: five lanes, each item with its own measure, records, reason and how to act; lane order from `config.yaml` (`portfolio.lane_order`).
  - `programmes`: every domain with built capabilities, gaps, runs and missing dependencies.
  - `gather` reads:
    - pending approvals, running experiments and approved-but-unreleased protocols;
    - the integrity audit and failed runs;
    - the Experiment Value ranking and the readiness assessment;
    - unregistered datasets from `datasets/manifest.yaml`;
    - claims with their evidence counts.
- Workflow `portfolio.review` (`workflows.py`, `schemas.py` with `PortfolioReview`, `workflows/orchestration/`).
- `GET /api/v1/system/portfolio` (live; stores nothing) and `/api/v1/system/portfolio/snapshot`.
- Dashboard `/portfolio`:
  - the decision-compass hologram: a spoke per lane, beads sized by the lane's measure, the hub labelled with the next step;
  - the ordered "Next" list, the lanes, programmes, the hypothesis registry, the policy and limitations;
  - a "Decisions" group in the Domains menu, and the page in the snapshot.
- Tests: `modules/domain_24_research_orchestration/tests/test_portfolio.py` (4).

Changed: captions wrap long unbroken text (paths, ids), so no page scrolls sideways on phones.

## 1 Nov 2026: Domain 23 (W), Candidate-to-Development Readiness Model

Added (`modules/domain_23_manufacturing/`):

- `readiness.py`: the ten-rung ladder (`LADDER`), plus:
  - `assess_candidate` and `assess`: statuses met, not met, contradicted or no source, each with its evidence records; gated levels, blockers, next steps, the portfolio summary and what-if levers;
  - `gather`: reads the stability audit, Experiment Value ranking, falsification battery, reference index, Hetionet, experiments, plate protocols and claims.
- Workflow `readiness.assess` (`workflows.py`, `schemas.py` with `ReadinessReport`, `workflows/target_discovery/readiness.assess.yaml`), config, example, README and manifest.
- `/api/v1/manufacturing/readiness`:
  - the snapshot;
  - `live`, which stores nothing and lists changes since the snapshot;
  - `candidates/{symbol}` and `ladder`.
- Dashboard `/readiness`:
  - candidate towers in the hologram (ten rings per candidate, coloured by status, gold cap at the level, the shared blocker as a red ring);
  - level distribution and the biggest lever with its what-if levels;
  - the criteria matrix, per-candidate evidence with links, and the ladder.
- The page is in the Domains menu and in the snapshot.
- Tests: `modules/domain_23_manufacturing/tests/test_readiness.py` (6).

Changed: Domain 23 is `partially_implemented` in `modules/catalog.yaml`, and `/api/v1/manufacturing` no longer answers 501.

## 1 Nov 2026: Domain 22 (V) dashboard, `/lab`

Added:

- `apps/web/src/app/lab/page.tsx`.
- `components/holo/scenes/Lab.tsx`. The hologram:
  - the OT-2 deck with the plate, cold reagent block, sample rack and tip racks;
  - the dry run replayed command by command: tips are taken, the pipette draws and dispenses, and wells fill in their group's or control's colour;
  - the interlocks as lights on an arc (each clickable for its problems);
  - an "Optimiser landscape" view of the sandbox function, with the optimiser's probes.
- `components/LabControls.tsx`:
  - plate format, edge avoidance, layout seed and candidate;
  - storing a plate for a planned experiment, recording dry runs, requesting release, releasing;
  - campaign creation, suggestions, measurements and closing;
  - the sandbox choices;
  - the script viewer with download.
- `components/LabCharts.tsx`: regret curves with interquartile bands, best-so-far and model slices, and the sandbox heatmap with numbered probes, all with hover readouts. Series colours were validated for the dark surface.
- `app/lab-actions.ts`: server actions for the writes.
- `lib/labColors.ts`.
- `/lab` in the Domains menu.
- API: `GET /api/v1/lab/protocols/{id}/simulate` (a dry run for viewing, not recorded). The sandbox run is now `GET /api/v1/lab/sandbox/run` (it computes and stores nothing), so the read-only snapshot can record it. The dry-run path now includes tip pick-ups, mixes and drops.
- The snapshot script records `/lab`: every qPCR candidate, both formats, the layout seeds the shuffle button steps through, every sandbox choice, and stored protocols and campaigns.

Tests: 208 passed. The release test also checks that viewing a simulation records nothing.

## 1 Nov 2026: Domain 22 (V) backend, Human-Supervised Self-Driving Lab Controller

Added (`modules/domain_22_lab_automation/`):

- `protocol.py`: the plate-protocol model and `check_protocol`, with eleven blocking interlocks. They cover:
  - deck;
  - pipettes and tip racks;
  - temperature;
  - wells;
  - volume ranges;
  - tips and tip reuse;
  - capacity and dead volume;
  - controls;
  - reference gene;
  - replicates;
  - plate map.
- `layout.py`: seeded randomised 96- and 384-well layouts with optional edge avoidance and a per-group position report.
- `qpcr.py`: qPCR plates from planned Domain 08 experiments (target and reference assays, technical replicates, positive, no-RT and no-template controls, volumes with overage and dead volume).
- `export.py`: Opentrons Python API v2 export (draft or released header with the protocol fingerprint) and `SimulatedRobot`, which executes the exported script step by step.
- `service.py`: protocols as `Experiment(kind="plate_protocol")`, dry runs, the worklist, release requests through governance approvals, and release bound to the approved fingerprint.
- `optimizer.py` and `campaigns.py`: Latin hypercube, then a Gaussian process with expected improvement; campaigns as `Experiment(kind="optimization_campaign")`; Branin and Hartmann-3.
- Workflow `lab.optimizer_benchmark` (`workflows.py`, `schemas.py`, `workflows/experimental_validation/lab.optimizer_benchmark.yaml`).
- `/api/v1/lab`: status, instruments, plate preview, protocols (create, view, dry run, script, worklist, request release, release), campaigns (create, suggest, observations, close), benchmark, sandbox surface and run.
- Tests (19), an example, README, `config.yaml`; `DECISIONS.md` D-012.

Changed:

- Domain 22 is `partially_implemented` in `modules/catalog.yaml`, and `/api/v1/lab` no longer answers 501.

Tests: 208 passed (188 before).

## 1 Nov 2026: R-1 on the dashboard; backend and frontend built together again

Added:

- `GET /api/v1/benchmarks/nested-cv` (`modules/domain_18_model_reliability/service.py`): the newest nested cross-validation report, read-only, or one by `result_id`.
- `/models`: the R-1 view (`apps/web/src/components/NestedCv.tsx`):
  - the fold plan as a donor-by-fold grid, grouped by stage, with blocked folds marked and each fold's inner folds on demand;
  - donors and cells per stage;
  - the 500-gene check, labelled as an evaluation-loop check that shares Domain 02's model-fitting code, with every recorded run it was compared with;
  - the gene-count sweep in its pre-set order, with no setting highlighted;
  - the report's limitations.
- `/models`: the benchmark registry.

Removed:

- `HANDOFF_TO_WEB.md`. The split between a backend-only track and the web app has ended (`DECISIONS.md`, D-011); its one entry is now built.

Tests: the R-1 workflow test also checks the new route.

## 1 Nov 2026: Domain 18 (R) slice R-1, nested donor-level cross-validation

Added:

- `packages/genesis_x_validation/nested.py`:
  - `plan_group_cv` and `plan_nested_group_cv`: every outer and inner fold with its donors, donors per class and a feasibility verdict with reason codes;
  - `group_cv_fixed` (one pre-specified setting);
  - `group_cv_sweep` (descriptive only, selects nothing);
  - `nested_group_cv` (balanced accuracy selects, accuracy secondary, grid-order tie-break, majority baseline, descriptive naive comparison).
  Infeasible designs are refused before anything is fitted; no fold is skipped.
- `modules/domain_18_model_reliability/nested_cv.py`, `workflows.py`, `schemas.py` (`NestedCVReport`): workflow `reliability.nested_cv` on AGE-X pseudobulk profiles, with a fixed 500-gene check against recorded `aging.pseudobulk_evaluation` runs (read-only, checksums re-verified) and a descriptive sweep over 50, 100, 250, 500 and 1000 genes.
- `workflows/reproducibility/reliability.nested_cv.yaml`; a protocol line in `benchmarks/biological/age_x_tms_liver_stage.yaml`.
- Tests: `modules/domain_18_model_reliability/tests/test_nested_cv.py` (15).
- `HANDOFF_TO_WEB.md`: what the `/models` page could show.
- `DECISIONS.md` D-010.

Changed:

- Domain 18 manifest, config, README and example; `modules/registry.py` lists the Domain 18 schemas; `workflows/__init__.py` registers the workflow.
- `docs/SCIENTIFIC_VALIDATION.md` (AGE-X checks); generated docs.
- `TASK_BACKLOG.md`: R-1 placed above Domain 22 and done; Domain 22 is next again.

No change to `apps/web`, Domain 02 code, datasets or recorded results.

Tests: 188 passed (173 before).

## 1 Nov 2026: restructure into the master prompt's layout

Moved, not rewritten (see `DECISIONS.md`, D-008):

- `modules/domain_01_biological_data` to `modules/domain_25_frontier_research`, one per domain; old dotted import paths redirect to the new modules (`genesis_x_core.aliases`).
- 15 shared packages. New ones hold code split out of others:
  - `genesis_x_knowledge_graph` from evidence;
  - `genesis_x_provenance` from core;
  - `genesis_x_security` (API keys) from the API app;
  - `genesis_x_monitoring` (logging, readiness);
  - `genesis_x_reporting` (run reports);
  - `genesis_x_connectors` (download transport);
  - `genesis_x_compute` (a new, measured compute inventory);
  - `genesis_x_agents`, marked as planned.

Added:

- Every module:
  - `module.yaml` manifests for all 25 domains, validated and cross-checked against `modules/catalog.yaml` (which gained the prompt's domain numbers).
  - For implemented modules: `config.yaml` (workflow defaults moved out of code, identical before and after), `schemas.py` for result files, `tests/` inside the module, and `examples/example_workflow.py` running in a new sandbox (`genesis_x_workflows.sandbox`).
- Domain 01: owns verified dataset loading, the dataset-QC workflow (now with a reproducibility passport) and the synthetic test data.
- Domain 18: the benchmark registry, with schema checks; new benchmark definitions for the falsification battery and the quantum suite.
- Domain 19: workflow `integrity.reproducibility_audit` and `GET /api/v1/reports/integrity`. It re-hashes every passport output, dataset file and model artifact and recomputes the audit chain; it reports changes and repairs nothing.
- `workflows/<category>/` folders with a spec for each of the 13 workflows (inputs, parameters, outputs, dependencies, validation, failure handling, provenance).
- Documents:
  - `docs/`: MASTER_ARCHITECTURE, IMPLEMENTATION_ROADMAP, TECHNOLOGY_STACK, DATA_ARCHITECTURE, API_SPECIFICATION, SCIENTIFIC_VALIDATION, SECURITY_AND_GOVERNANCE, RESEARCH_WORKFLOWS, DEPLOYMENT_GUIDE, DEVELOPMENT_GUIDE, DOMAIN_CATALOG, KNOWN_LIMITATIONS.
  - Code-derived parts, and `IMPLEMENTATION_STATUS.md`, are generated by `scripts/generate_docs.py`.
- Contract tests: module standard, workflow specs, examples, documents. Every workflow run in the tests validates its result files against their schemas.
- The API app adds the repository's packages to the import path when an older editable install lacks a new package.

Removed (merged into the new documents):

- `ARCHITECTURE.md`
- `docs/architecture/MASTER_ARCHITECTURE.md`
- `docs/api/README.md`
- `docs/validation/VALIDATION_GATES.md`
- `docs/module_catalog/README.md`
- the empty `modules/clinical_translation` stub (same domain as biomarkers, 14)

Tests: 173 passed (105 before).

## 1 Nov 2026: Domain 08 (H), Experiment Value Calculator and closed-loop learning

Added:

- `modules/experimental_science/value.py`: power for two-sample t-tests and exact binomial tests, required sample size, conservative planning effect (non-central t lower bound, capped), and Bayesian information gain in bits.
- `modules/experimental_science/candidates.py`: qPCR candidates per AGE-X gene, and independent-cohort replication of the classifier.
- `modules/experimental_science/workflows.py`: workflow `experiments.value_ranking`, with a reproducibility passport and beliefs taken from falsification verdicts and concluded experiments.
- `modules/experimental_science/closed_loop.py`: plan from a candidate, record observations, conclude by the pre-registered Welch test in the registered group order, update belief, link evidence.
- `modules/experimental_science/service.py`: rankings, concluded beliefs and experiment views.
- `configs/experiments/costs.yaml`: cost weights and planning settings.
- `migrations/versions/0002_experiment_conditions.py`: experiment kind; observation conditions, replicate, recorded_by and notes.
- API: `GET /experiments/value`, `POST /experiments/value/evaluate`, `POST /experiments/value/candidates/{id}/plan`, `GET /experiments/{id}`, `POST /experiments/{id}/observations`, `POST /experiments/{id}/conclude`.
- Dashboard: `/experiments` page with the decision-tree hologram, ranking, planning, CSV measurement entry, conclusions and a calculator for any design; added to the Domains menu.
- Tests: `tests/unit/test_experiment_value.py` (6 tests).
- `IMPLEMENTATION_STATUS.md`, `TASK_BACKLOG.md`, `DECISIONS.md`, `CHANGELOG.md`, `TEST_REPORT.md`.

Changed:

- `svc.closed_loop_learning` is now `partially_implemented` in `modules/catalog.yaml`.
- Two tests that hard-coded "at least 15 planned modules" now read the expected counts from the catalog.
- The README's status table now covers Domains 04, 09, 11 and 08.

Fixed during the session:

- The ranking's effect sizes were taken at face value (d up to 41), which would have planned 2 mice per group. Plans now use conservative effects.
- The closed-loop analysis compared groups alphabetically ("old" before "young"), which reversed the sign of t and d. It now uses the registered group order and reports whether the direction matches the prediction.

## 1 Nov 2026: Vercel snapshot with Domains 04, 11 and 09

- The snapshot covers `/causal`, `/knowledge` (every AGE-X gene and neighbour, lineage traces, example paths) and `/quantum` (every slider position): 750 recorded answers.
- The quantum page reuses report benchmarks at a molecule's default geometry. The knowledge page offers example connections.

## 1 Nov 2026: Domains 04 (D), 11 (K) and 09 (I)

- Scientific Falsification Engine: six pre-registered tests, verdicts recorded as evidence.
- Hetionet reference graph with Cell Ontology, UBERON and GO; path queries; Discovery Lineage Graph.
- Quantum Advantage Verification Suite: PySCF baselines against a simulated VQE on five molecules.

## 31 Oct 2026: Domain 03 (C) and the read-only Vercel deployment

## 30 Oct 2026: Rebuild to the Complete Master Architecture v1.0; AGE-X reproduced
