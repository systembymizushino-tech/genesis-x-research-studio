# Implementation status

Last updated: 1 Nov 2026, end of the Domain 08 (H) session. The full test suite passes: 105 of 105 tests (see `TEST_REPORT.md`).

This file tracks the 25 domains of the master build prompt. The machine-readable registry is `modules/catalog.yaml`, served at `GET /api/v1/system/modules`; this file adds the per-domain checklist the prompt asks for. A domain is never marked complete because its folder exists. `partial` means a working, tested slice exists and the listed gaps remain.

**Key:** ✓ done for the implemented slice · partial · — not started.

## Domain numbering

The repository predates the master prompt's numbering and uses letters (blueprint v1.0). Folders were not renamed, because rule 9 forbids silently replacing working code (see `DECISIONS.md`, D-001).

| # | Domain | Letter | Code | API | Dashboard |
|---|---|---|---|---|---|
| 01 | Biological data and multi-omics | A | `packages/genesis_x_data` | `/datasets` (`/omics` answers 501) | `/datasets` |
| 02 | AGE-X | B | `modules/aging/age_x` | `/aging` | `/biology`, `/models` |
| 03 | OMNI-GENOME-X | C | `modules/genomics/omni_genome_x` | `/genomics` | `/genome` |
| 04 | Causal biology | D | `modules/causal_biology` | `/causal` | `/causal` |
| 05 | Target intelligence | E | `modules/target_intelligence` | `/targets` (501) | — |
| 06 | Molecular AI and structures | F, F2 | `modules/molecular_ai` | `/molecules`, `/structures` (501) | — |
| 07 | Pharmacology and ADMET | G | `modules/pharmacology_admet` | `/pharmacology` (501) | — |
| 08 | Experimental science | H | `modules/experimental_science` | `/experiments` | `/experiments` |
| 09 | Quantum and advanced computation | I | `modules/quantum_research` | `/quantum` | `/quantum` |
| 10 | Digital twins | J | `modules/digital_twins` | `/digital-twins` (501) | — |
| 11 | Knowledge graphs | K | `packages/genesis_x_evidence` | `/knowledge-graph` | `/knowledge` |
| 12 | Research agents | L | `modules/research_agents` | `/agents` (501) | — |
| 13 | Literature and patents | M | `modules/literature_intelligence` | `/literature` (501) | — |
| 14 | Biomarkers and translation | N | `modules/biomarkers`, `modules/clinical_translation` | `/biomarkers` (501) | — |
| 15 | Synthetic biology | O | `modules/synthetic_biology` | `/synthetic-biology` (501) | — |
| 16 | Evolution, microbiome, exposome | P | `modules/microbiome_exposome` | `/microbiome` (501) | — |
| 17 | Resistance and systems treatment | Q | `modules/resistance_systems` | `/resistance` (501) | — |
| 18 | Statistics and model reliability | R | `packages/genesis_x_validation` | `/benchmarks` | `/models` |
| 19 | Negative results and integrity | S | `packages/genesis_x_validation/reproducibility.py`, audit chain | `/reports` | `/governance`, `/workflows` |
| 20 | Security, privacy, governance | T | `packages/genesis_x_governance` | `/governance` | `/governance` |
| 21 | Compute and MLOps | U | `packages/genesis_x_workflows`, `apps/worker` | `/workflows` | `/workflows` |
| 22 | Laboratory automation | V | `modules/laboratory_automation` | `/lab` (501) | — |
| 23 | Manufacturing and development | W | `modules/manufacturing` | `/manufacturing` (501) | — |
| 24 | Research orchestration | X | `apps/web` | `/system` | `/`, `/modules` |
| 25 | Frontier research | Y | `modules/frontier` | `/frontier` (501) | — |

## Per-domain checklist

| # | Arch. | Schemas | Backend | Models / integrations | API | Frontend | Tests | Scientific validation | Docs | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | ✓ | ✓ | partial | CELLxGENE Census, 48-source manifest | partial | ✓ | ✓ | partial (QC) | ✓ | partially implemented |
| 02 | ✓ | ✓ | partial | age-stage classifier (registered, exploratory) | ✓ | ✓ | ✓ | ✓ donor-aware, composition audit, falsification | ✓ | partially implemented |
| 03 | ✓ | ✓ | partial | GENCODE, MGI, GO, Reactome, GenAge, CellAge | ✓ | ✓ | ✓ | partial (enrichment, FDR) | ✓ | partially implemented |
| 04 | ✓ | ✓ | partial | Falsification Engine (6 tests) | ✓ | ✓ | ✓ | ✓ pre-registered, exact permutation | ✓ | partially implemented |
| 05 | ✓ | — | — | needs Open Targets, HPA, GTEx | — | — | — | — | stub | planned |
| 06 | ✓ | — | — | needs ChEMBL, AlphaFold, RDKit | — | — | — | — | stub | planned |
| 07 | ✓ | — | — | needs TDC, openFDA | — | — | — | — | stub | planned |
| 08 | ✓ | ✓ | partial | Experiment Value Calculator, closed loop | ✓ | ✓ | ✓ | partial: textbook power checks; no real experiment run | ✓ | partially implemented |
| 09 | ✓ | ✓ | partial | PySCF, own statevector VQE | ✓ | ✓ | ✓ | ✓ against full CI and CCSD(T) | ✓ | partially implemented |
| 10 | ✓ | — | — | needs BioModels | — | — | — | — | stub | planned |
| 11 | ✓ | ✓ | partial | Hetionet, CL, UBERON, GO | ✓ | ✓ | ✓ | partial | ✓ | partially implemented |
| 12 | ✓ | — | — | needs an LLM API key | — | — | — | — | stub | planned |
| 13 | ✓ | — | — | needs Europe PMC, ClinicalTrials.gov | — | — | — | — | stub | planned |
| 14 | ✓ | — | — | needs TMS all tissues, GTEx, HPA | — | — | — | — | stub | planned |
| 15 | ✓ | — | — | needs GENCODE CDS | — | — | — | — | stub | planned |
| 16 | ✓ | — | — | needs Alliance orthology, CTD | — | — | — | — | stub | planned |
| 17 | ✓ | — | — | needs STRING | — | — | — | — | stub | planned |
| 18 | ✓ | ✓ | partial | splits, metrics, calibration, maturity score | ✓ | partial | ✓ | ✓ | partial | partially implemented |
| 19 | ✓ | ✓ | partial | passports, checksums, audit chain | ✓ | partial | ✓ | ✓ | partial | partially implemented |
| 20 | ✓ | ✓ | partial | roles, API keys, approvals, policies | ✓ | ✓ | ✓ | n/a | partial | partially implemented |
| 21 | ✓ | ✓ | partial | workflow engine, worker, model registry | ✓ | ✓ | ✓ | n/a | partial | partially implemented |
| 22 | ✓ | partial (migration 0002) | — | simulated adapters only (no instrument) | — | — | — | — | stub | planned, **next** |
| 23 | ✓ | — | — | needs E, F, G outputs | — | — | — | — | stub | planned |
| 24 | ✓ | ✓ | partial | dashboard, holograms, Vercel snapshot | ✓ | ✓ | build and type checks only | n/a | partial | partially implemented |
| 25 | ✓ | — | — | — | — | — | — | — | stub | planned |

## Remaining dependencies and known limitations

| # | Remaining dependencies | Known limitations |
|---|---|---|
| 01 | Owner's tier-2 and tier-3 downloads to register | Only scRNA-seq (AnnData) is ingested. Other omics, doublet and batch detection, dataset discovery and federation are not built. |
| 02 | TMS all-tissue data (tier 2); an independent cohort | One tissue and 9 donors. No biological-age, methylation or proteomic clocks. The Aging Mechanism Atlas is not built. |
| 03 | GWAS Catalog and STRING (tier 2) | No variant interpretation, regulatory networks or differential expression. |
| 04 | GWAS for Mendelian randomisation; a second cohort | Independent replication cannot run. No causal graphs, mediation or sensitivity analysis. |
| 08 | Real measurements from a lab | Rankings are plans only. Effects come from 6 donors. Costs are weights. No plate or batch QC. |
| 09 | None (quantum hardware is out of reach) | STO-3G only. Noiseless simulation. No QAOA or hardware adapters. |
| 11 | PrimeKG and STRING imports | Hetionet is from 2017. No contradiction detection across claims. |
| 12 | An LLM API key | Will be built up to that boundary and marked not running without a key. |
| 18–21 | None | Drift monitoring, compute broker, consent tracking and SSO are not built. |
| 22 | None (simulated adapter) | No instrument is driven. Exports are text for a human to review and run. |
| 24 | None | Portfolio Intelligence Engine not built. The Vercel copy is a read-only snapshot. |

## Shared packages (master prompt, Part 4)

Present: `genesis_x_core` (identifiers, schemas, storage, provenance, paths), `genesis_x_data`, `genesis_x_models`, `genesis_x_workflows`, `genesis_x_evidence` (it also holds the knowledge graph and lineage), `genesis_x_validation`, `genesis_x_governance`.

Not yet separate packages: `genesis_x_knowledge_graph` (in `genesis_x_evidence`), `genesis_x_provenance` (in `genesis_x_core`), `genesis_x_security` (in `genesis_x_governance`), `genesis_x_compute`, `genesis_x_agents`, `genesis_x_reporting`, `genesis_x_monitoring`, `genesis_x_connectors`. See `DECISIONS.md`, D-002.

## Workflows (master prompt, Part 11)

| Workflow | State | Registered workflows |
|---|---|---|
| B Aging mechanism discovery | partial | `aging.train_stage_classifier`, `aging.evaluate_all_donor_splits`, `aging.pseudobulk_evaluation`, `aging.gene_stability_audit` |
| C Genome-to-mechanism | partial | `genomics.build_reference_index`, `genomics.enrichment` |
| D Causal hypothesis falsification | partial | `causal.falsification_battery` |
| J Experimental design and validation | partial | `experiments.value_ranking`, plus the closed-loop API |
| K Active-learning experiment selection | partial | `experiments.value_ranking` (re-ranks from concluded experiments) |
| M Quantum-classical benchmarking | partial | `quantum.advantage_verification` |
| P Reproducibility audit | partial | a passport for every workflow result, `data.dataset_qc` |
| T Closed-loop scientific learning | partial | the plan, observe, conclude and re-rank API |
| Knowledge graph build | partial | `knowledge.build_reference_graph` |
| A, E, F, G, H, I, L, N, O, Q, R, S | not started | — |
