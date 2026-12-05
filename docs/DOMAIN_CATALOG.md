# Domain catalog

The 25 domains of the master build prompt, generated from each module's `module.yaml` by `scripts/generate_docs.py`.
Per-domain detail is in `modules/<domain>/README.md`; the live registry is `GET /api/v1/system/modules`.

| # | Domain | Additional module | Status | Validation | API | Dashboard |
|---|---|---|---|---|---|---|
| 01 | [Biological data and multi-omics intelligence](../modules/domain_01_biological_data/README.md) | Biological Data Compiler | partially implemented | software tested | `/api/v1/datasets` | `/datasets` |
| 02 | [AGE-X: aging and cellular resilience](../modules/domain_02_age_x/README.md) | Aging Mechanism Atlas | partially implemented | evaluated on real data, exploratory | `/api/v1/aging` | `/ageing` |
| 03 | [OMNI-GENOME-X: genomics and systems biology](../modules/domain_03_omni_genome_x/README.md) | Genome-to-Mechanism Engine | partially implemented | evaluated on real data, exploratory | `/api/v1/genomics` | `/genome` |
| 04 | [Causal biology and mechanism discovery](../modules/domain_04_causal_biology/README.md) | Scientific Falsification Engine | partially implemented | evaluated on real data, exploratory | `/api/v1/causal` | `/causal` |
| 05 | [Target intelligence and validation](../modules/domain_05_target_intelligence/README.md) | Target Readiness Scorecard | planned | not started | `/api/v1/targets` | — |
| 06 | [Molecular AI, therapeutic design and protein structures](../modules/domain_06_molecular_ai/README.md) | Design-to-Assay Loop | planned | not started | `/api/v1/molecules` | — |
| 07 | [Pharmacology, ADMET and safety](../modules/domain_07_pharmacology_admet/README.md) | Therapeutic Liability Engine | planned | not started | `/api/v1/pharmacology` | — |
| 08 | [Experimental science and validation](../modules/domain_08_experimental_science/README.md) | Experiment Value Calculator | partially implemented | software tested | `/api/v1/experiments` | `/experiments` |
| 09 | [Quantum computing and advanced computation](../modules/domain_09_quantum_research/README.md) | Quantum Advantage Verification Suite | partially implemented | validated for its stated scope | `/api/v1/quantum` | `/quantum` |
| 10 | [Biological digital twins and simulation](../modules/domain_10_digital_twins/README.md) | Digital-Twin Credibility Index | planned | not started | `/api/v1/digital-twins` | — |
| 11 | [Knowledge graphs and scientific intelligence](../modules/domain_11_knowledge_graph/README.md) | Discovery Lineage Graph | partially implemented | evaluated on real data, exploratory | `/api/v1/knowledge-graph` | `/knowledge` |
| 12 | [AI scientist and research agents](../modules/domain_12_research_agents/README.md) | Multi-Agent Scientific Debate | planned | not started | `/api/v1/agents` | — |
| 13 | [Literature, patents and competitive intelligence](../modules/domain_13_literature_intelligence/README.md) | Living Evidence Review | planned | not started | `/api/v1/literature` | — |
| 14 | [Biomarkers, precision medicine and clinical translation](../modules/domain_14_precision_medicine/README.md) | Clinical Evidence Bridge | planned | not started | `/api/v1/biomarkers` | — |
| 15 | [Synthetic biology and cellular engineering](../modules/domain_15_synthetic_biology/README.md) | Design-Build-Test-Learn Registry | planned | not started | `/api/v1/synthetic-biology` | — |
| 16 | [Evolution, microbiome and exposome](../modules/domain_16_evolution_microbiome_exposome/README.md) | Environment-Genome-Phenotype Atlas | planned | not started | `/api/v1/microbiome` | — |
| 17 | [Resistance and systems-level treatment design](../modules/domain_17_resistance_analysis/README.md) | Robust Intervention Planner | planned | not started | `/api/v1/resistance` | — |
| 18 | [Statistics and model reliability](../modules/domain_18_model_reliability/README.md) | Scientific Evidence Maturity Score | partially implemented | software tested | `/api/v1/benchmarks` | `/models` |
| 19 | [Negative results and scientific integrity](../modules/domain_19_scientific_integrity/README.md) | Reproducibility Passport | partially implemented | software tested | `/api/v1/reports` | `/governance` |
| 20 | [Privacy, security, ethics and governance](../modules/domain_20_governance/README.md) | Policy-Aware Execution Gateway | partially implemented | software tested | `/api/v1/governance` | `/governance` |
| 21 | [Compute infrastructure and MLOps](../modules/domain_21_mlops/README.md) | Compute Broker | partially implemented | software tested | `/api/v1/workflows` | `/workflows` |
| 22 | [Laboratory automation](../modules/domain_22_lab_automation/README.md) | Human-Supervised Self-Driving Lab Controller | partially implemented | software tested | `/api/v1/lab` | `/lab` |
| 23 | [Product, manufacturing and therapeutic development](../modules/domain_23_manufacturing/README.md) | Candidate-to-Development Readiness Model | partially implemented | software tested | `/api/v1/manufacturing` | `/readiness` |
| 24 | [Research orchestration and decision intelligence](../modules/domain_24_research_orchestration/README.md) | Research Portfolio Intelligence Engine | partially implemented | software tested | `/api/v1/system` | `/` |
| 25 | [Frontier research extensions](../modules/domain_25_frontier_research/README.md) | — | partially implemented | software tested | `/api/v1/frontier` | `/frontier` |

## What each implemented domain does today

### 01 Biological data and multi-omics intelligence

- dataset registry: licences, permitted uses, immutable checksummed versions, portable URIs
- 48-source acquisition manifest with resumable checksummed downloads and CELLxGENE Census queries
- verified loading for every domain: a file whose checksum changed is refused
- AnnData quality-control workflow with a reproducibility passport
- synthetic single-cell datasets for software testing, labelled as synthetic
- per-cell QC (library size, genes detected, mitochondrial, ribosomal and spike-in fractions) with outliers flagged within each donor by median absolute deviations; metrics without counts reported as unavailable
- doublet scores by comparison with simulated doublets within each donor, with the detectable fraction reported
- batch-effect diagnostics: PCA variance explained by donor, age, sex, depot and depth, overall and within cell types; neighbourhood mixing ratios; donor-level nesting and Cramer's V
- dataset compatibility: metadata profiles, stage labels harmonised to months, cell types mapped to the Cell Ontology, pairwise requirements for pooling, independent replication and paired cross-tissue analysis
- harmonised donor x tissue x cell-type pseudobulk across datasets on shared Ensembl genes
- DNA methylation arrays: GEO series-matrix parsing (contact fields dropped), beta-value QC and a cached matrix
- choosing one file of a multi-file dataset by name (genesis-x run --version)
- /datasets dashboard: the dataset vault with a 3D cloud of an audited dataset's cells (coloured by age, donor, cell type, sex, depot, QC flags or doublet score), audit panels, batch-effect charts, the compatibility table, the pseudobulk inventory and the methylation QC

Gaps: bulk RNA-seq, scATAC-seq, WGS and WES, variants, proteomics, metabolomics, spatial and long-read data; batch correction (deliberately absent while donor and age are nested); discovery of datasets outside the manifest; federated analysis.

### 02 AGE-X: aging and cellular resilience

- chronological age-stage classifier with within-fold feature selection
- donor-held-out evaluation over all 24 one-donor-per-class splits
- hepatocyte pseudobulk leave-one-donor-out evaluation
- gene-stability audit across folds
- model registry entry with evaluation records against a majority-class baseline
- checksum-verified inference
- gene-to-protein biology tour hologram
- Aging Mechanism Atlas: the twelve hallmarks (Lopez-Otin 2023) as GO term sets expanded to descendants, each with GenAge, CellAge, LongevityMap and AGE-X evidence, donor-level scores with age in every tissue and cell type against matched random gene sets, and DrugAge compounds reaching its genes through Hetionet
- senescence and SASP: CellAge inducers, inhibitors and meta-signatures, and a SASP proxy (senescence genes whose proteins HPA lists as secreted), scored per donor against matched random sets
- tissue ageing signatures: genes age-associated in several tissues in the same direction versus one tissue, fold-change correlations between contexts, overlap with AGE-X stable genes
- epigenetic clock: elastic net on blood DNA methylation with CpG screening and penalty chosen inside each outer fold, held-out error against a mean-age baseline, calibration, age acceleration by sex and site, an ethnicity transfer check and CpG selection stability
- API: /api/v1/aging/atlas, /senescence, /signatures and /clock
- /ageing dashboard: the hallmark wheel hologram with the clock at its centre, a hallmark x context matrix, senescence strips, signature tables and the clock's predicted-against-actual plot

Gaps: biological-age estimation validated against outcomes (the clock predicts chronological age); proteomic and metabolomic clocks; longitudinal ageing (every cohort here is cross-sectional); blood cell-composition adjustment for the methylation clock; microbiome data for the dysbiosis hallmark; independent-cohort replication.

### 03 OMNI-GENOME-X: genomics and systems biology

- genome reference index: GENCODE mouse and human, MGI orthologs, GO, Reactome, GenAge, CellAge
- gene lookup with locus, orthologs, pathways and ageing-gene status
- AGE-X's stable genes placed on the genome
- hypergeometric enrichment with Benjamini-Hochberg correction
- genome hologram with karyogram and zoomable locus view
- donor-aware differential expression: pseudobulk counts per donor, a moderated linear model with an expression-dependent prior (limma-trend style), sex as a covariate when it is not collinear with age, Benjamini-Hochberg FDR in each tissue x cell-type context
- STRING interaction networks of each context's age-associated genes, tested against degree-matched random gene sets, with modules and hubs
- human genetic evidence: overlap of age-associated genes (through orthologs) with genome-wide significant GWAS Catalog trait groups and LongevityMap, hypergeometric with FDR
- Human Protein Atlas annotations (tissue specificity, secretion) for network genes
- API: /api/v1/genomics/de, /de/context, /networks and /networks/context
- /expression dashboard: the subnetwork hologram of a chosen context, context table, volcano plot, top genes and genetic overlaps

Gaps: variant annotation (VEP-style consequences) and fine-mapping; co-expression networks; regulatory networks and transcription-factor activity; CRISPR perturbation and essentiality evidence; splicing, noncoding RNA, RNA editing.

### 04 Causal biology and mechanism discovery

- six pre-registered tests hashed before any statistic: exact label permutation for accuracy and gene stability, expression-matched random gene sets, sex confounding, composition baseline, independent replication
- verdicts recorded as supporting or contradicting evidence on claims
- falsification-chamber hologram

Gaps: causal graphical models and Bayesian causal inference; Mendelian randomisation; mediation, sensitivity and hidden-confounding analysis; network propagation from AGE-X genes.

### 08 Experimental science and validation

- Experiment Value Calculator: power, cautious planning effects, Bayesian information gain per cost
- closed loop: plan, record observations, conclude by the pre-registered test, update belief, link evidence, re-rank
- fail-closed readiness gate
- decision-tree hologram with planning, measurement entry and a calculator

Gaps: assay and plate QC, plate and batch effects; protocol versioning beyond a version field; dose-response, CRISPR, imaging and flow analyses; observations feeding model retraining.

### 09 Quantum computing and advanced computation

- Hartree-Fock, MP2, CCSD, CCSD(T) and full CI baselines (PySCF)
- UCCSD-VQE on an exact particle-conserving statevector with adjoint gradients
- resource estimates (CNOTs, shots for chemical accuracy)
- advantage verdicts that require beating exact classical answers
- bond-dissociation curves
- quantum-bench hologram

Gaps: QAOA and quantum machine-learning benchmarks; noise models and hardware adapters; larger basis sets and active spaces.

### 11 Knowledge graphs and scientific intelligence

- Hetionet reference graph with Cell Ontology, UBERON and GO hierarchies
- search, neighbours and shortest paths
- AGE-X genes mapped into the graph through MGI orthologs
- claim-backed mechanistic edges filtered by evidence maturity
- Discovery Lineage Graph from datasets to claims
- graph hologram

Gaps: PrimeKG and STRING imports; publication and clinical-trial graphs; contradiction detection across claims; temporal evidence tracking.

### 18 Statistics and model reliability

- group-aware and donor-aware splits with leakage guards
- metrics with per-class recall and baselines
- calibration (expected calibration error)
- composition audit
- effective sample size
- Scientific Evidence Maturity Score (E0-E5)
- benchmark registry with declared protocols, baselines and metrics
- fold-plan feasibility for single-level and nested leave-one-group-out, refusing infeasible designs with every fold listed
- nested leave-one-group-out tuning (balanced accuracy for selection, accuracy secondary, grid-order tie-break)
- descriptive grid sweep that never selects a setting
- fixed-setting evaluation-loop check of recorded AGE-X pseudobulk runs
- API GET /api/v1/benchmarks/nested-cv and the /models view (fold plan by donor, effective sample size, the fixed-setting check and the descriptive sweep, with no winner shown)

Gaps: hierarchical and mixed-effects models; nested cross-validation for designs other than leave-one-group-out at both levels; conformal and prediction intervals; out-of-distribution detection; drift monitoring.

### 19 Negative results and scientific integrity

- a reproducibility passport for every workflow result
- dataset and model-artifact checksums
- tamper-evident audit chain
- reproducibility audit that re-checks every passport output, dataset file, model artifact and the audit chain
- negative results kept: falsified verdicts are recorded as contradicting evidence

Gaps: negative-results and failed-experiment registry views; citation verification; retraction and correction tracking; integrity audit on the dashboard.

### 20 Privacy, security, ethics and governance

- role-based access for researchers, reviewers, admins, services and agents
- API keys stored as SHA-256 hashes, compared in constant time
- approvals with separation of duties; agents never approve
- Policy-Aware Execution Gateway: permitted uses checked before a workflow runs
- tamper-evident audit chain

Gaps: consent tracking; encryption-at-rest configuration; single sign-on; differential privacy and federated learning; threat model and dependency scanning.

### 21 Compute infrastructure and MLOps

- versioned workflow definitions with checkpointed, resumable steps, retries, cancellation and reruns
- local worker and inline execution
- model registry: lifecycle states, evaluation records, checksum-verified loading
- compute inventory (CPUs, memory, GPUs, backends) at /api/v1/system/capabilities
- structured logs and readiness checks
- database migrations (Alembic)

Gaps: Compute Broker with GPU, cloud and quantum backends; resource quotas and cost monitoring; experiment tracking (MLflow-style) and drift alerts; CI/CD, backup and recovery.

### 22 Laboratory automation

- plate protocol model: deck, pipettes, tip racks, temperature module, reagents, well assignments and transfer blocks
- interlocks that block a protocol: deck slots, pipette and tip-rack fit, temperature range, wells exist, pipette volume range, tip count and tip reuse, well capacity, source dead volume, positive / no-RT / no-template controls per assay, reference gene per sample, technical replicates, each well receiving exactly its mix and template
- randomised 96- and 384-well layouts with optional edge avoidance, a seed and a per-group position report
- qPCR plates from planned Domain 08 experiments, and previews from ranked candidates
- Opentrons Python API v2 export, marked draft until released
- simulated robot that executes the exported script step by step and compares the filled plate with the plan
- release only through a reviewer's approval (separation of duties), bound to the protocol's SHA-256 fingerprint
- pipetting worklist
- optimisation campaigns: Latin hypercube start, Gaussian process with expected improvement, measurements recorded by people, model slices through the best point
- optimiser benchmark against random search on Branin and Hartmann-3 (workflow lab.optimizer_benchmark)
- optimiser sandbox on test functions
- /lab dashboard: plate hologram with the dry run replayed, interlocks, release flow, campaigns and the benchmark

Gaps: multichannel pipettes, OT-2 GEN1 and Flex hardware definitions; plate protocols other than two-group qPCR (serial dilutions, ELISA, normalisation); instrument adapters (deliberately absent; the platform never drives hardware); importing qPCR instrument exports (Cq values) back into the Domain 08 closed loop; constraints and costs in campaign optimisation (batch suggestions after the start, infeasible regions).

### 23 Product, manufacturing and therapeutic development

- a ten-rung readiness ladder: nominated, reproducible signal, survives falsification, biological plausibility, decisive experiment ready, experimental support, independent replication, tractability, chemical matter, safety and developability
- every criterion met, not met, contradicted or without a source, each citing the record it rests on
- levels gated from the bottom; the blocker and the next step for each candidate
- what-if levers: how many candidates would rise if one criterion were met
- workflow readiness.assess (dated snapshot with a passport) and a live view that reports changes since the last snapshot
- API /api/v1/manufacturing/readiness (snapshot, live, per candidate, ladder)
- /readiness dashboard: candidate towers in the hologram, the criteria matrix, levers and per-candidate evidence

Gaps: target tractability, safety, synthesis (CMC), IP and regulatory criteria need their data domains (05, 06, 07) and sources; candidates beyond AGE-X genes (compounds, constructs) once Domains 06 and 15 produce them; weighting or uncertainty on levels (deliberately absent; levels are gated, not scored).

### 24 Research orchestration and decision intelligence

- holographic dashboard with a page per implemented domain and a Domains menu
- explore mode with an information panel and actions (rerun, verify, plan, conclude, record evidence)
- module registry API and per-module manifests
- read-only snapshot deployed on Vercel
- Research Portfolio Intelligence Engine: a decision board in five lanes (waiting on a person, integrity, experiments worth running, evidence gaps, data that would unblock the most), each ordered by its own measure, lanes ordered by a stated policy
- programme view of every domain (built, gaps, runs, missing dependencies) and a hypothesis registry view of claims
- workflow portfolio.review (dated board with a passport) and GET /api/v1/system/portfolio
- /portfolio dashboard: the decision compass hologram, next steps, lanes, programmes and claims

Gaps: project manager views (owners, deadlines, resources); cross-lane prioritisation with explicit costs (deliberately absent until costs exist for every lane); natural-language research interface; frontend component tests.

### 25 Frontier research extensions

- a horizon register (horizon.yaml): seven frontier directions, each with a question, advance criteria and kill criteria
- criteria evaluated against the platform's records as met, not met, triggered, not triggered, no source or needs a person, each citing its record
- a review flag when every kill criterion triggers or every advance criterion is met; statuses change only when a person edits the register
- conformal prediction engine (packages/genesis_x_validation/conformal.py): split and leave-one-out cross-conformal sets, LAC and APS scores, the finite-sample threshold rule and a Clopper-Pearson interval for observed coverage
- workflow frontier.conformal_agex: a stage set for each held-out AGE-X donor at each error rate, stating where nine donors are too few
- workflow frontier.horizon_review (dated review with a passport)
- API /api/v1/frontier (horizon, per entry, conformal report, calibration size)
- /frontier dashboard: the frontier constellation hologram, criteria per entry, conformal sets per donor and coverage against the error rate

Gaps: literature-driven horizon scanning (needs a literature source; criteria read only this platform's records); conformal sets for other classifiers and regression (only the AGE-X donor classifier is wired); Mondrian (class-conditional) conformal sets, which need more donors per class than exist; frontier directions that need Domains 10, 12 and organoid data stay without a source.

## Planned domains and what they wait for

| # | Domain | Waiting for |
|---|---|---|
| 05 | Target intelligence and validation | Open Targets, HPA, GTEx (tier 2) (missing) |
| 06 | Molecular AI, therapeutic design and protein structures | ChEMBL (tier 3) (missing); RDKit (missing); AlphaFold DB (tier 3) (missing) |
| 07 | Pharmacology, ADMET and safety | TDC and openFDA (tier 3) (missing) |
| 10 | Biological digital twins and simulation | BioModels API (not configured) |
| 12 | AI scientist and research agents | language-model provider (API key) (not configured) |
| 13 | Literature, patents and competitive intelligence | Europe PMC and ClinicalTrials.gov APIs (not configured) |
| 14 | Biomarkers, precision medicine and clinical translation | TMS all tissues, GTEx, HPA (tier 2) (missing) |
| 15 | Synthetic biology and cellular engineering | GENCODE coding sequences (missing) |
| 16 | Evolution, microbiome and exposome | Alliance orthology and CTD (missing) |
| 17 | Resistance and systems-level treatment design | STRING (tier 2) (missing) |

## Starting a planned domain

1. Read its capability list in the master build prompt and meet `docs/architecture/DEFINITION_OF_DONE.md`, building on the shared packages.
2. Add its code, `schemas.py`, `config.yaml`, `tests/` and `examples/example_workflow.py` in its folder; register its workflows in `workflows/__init__.py` and give each a spec under `workflows/<category>/`.
3. Add its router in `apps/api/app/main.py` and its namespace to `IMPLEMENTED` in `apps/api/app/api/v1/planned.py`.
4. Update `module.yaml` and `modules/catalog.yaml` together (the tests require them to agree), then run `python scripts/generate_docs.py`.
