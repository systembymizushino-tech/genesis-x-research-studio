# Implementation status

Generated from each module's `module.yaml` by `scripts/generate_docs.py` (master prompt, Part 15). Test results are in `TEST_REPORT.md`, the queue in `TASK_BACKLOG.md`, decisions in `DECISIONS.md`.

**15 of 25 domains are partially implemented; 10 are planned. None is complete.** A domain is never marked complete because its folder exists: its manifest lists what is implemented, what is missing and how it was validated.

Key: ✓ done for the implemented slice; partial; — not started.

| # | Domain | Architecture | Schemas | Backend | Models / integrations | API | Frontend | Tests | Scientific validation | Documentation |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Biological data and multi-omics intelligence | ✓ | ✓ | partial | partial | ✓ | ✓ `/datasets` | ✓ | software tested | ✓ |
| 02 | AGE-X: aging and cellular resilience | ✓ | ✓ | partial | partial | ✓ | ✓ `/biology` | ✓ | evaluated on real data, exploratory | ✓ |
| 03 | OMNI-GENOME-X: genomics and systems biology | ✓ | ✓ | partial | partial | ✓ | ✓ `/genome` | ✓ | evaluated on real data, exploratory | ✓ |
| 04 | Causal biology and mechanism discovery | ✓ | ✓ | partial | partial | ✓ | ✓ `/causal` | ✓ | evaluated on real data, exploratory | ✓ |
| 05 | Target intelligence and validation | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 06 | Molecular AI, therapeutic design and protein structures | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 07 | Pharmacology, ADMET and safety | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 08 | Experimental science and validation | ✓ | ✓ | partial | partial | ✓ | ✓ `/experiments` | ✓ | software tested | ✓ |
| 09 | Quantum computing and advanced computation | ✓ | ✓ | partial | partial | ✓ | ✓ `/quantum` | ✓ | validated for its stated scope | ✓ |
| 10 | Biological digital twins and simulation | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 11 | Knowledge graphs and scientific intelligence | ✓ | ✓ | partial | partial | ✓ | ✓ `/knowledge` | ✓ | evaluated on real data, exploratory | ✓ |
| 12 | AI scientist and research agents | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 13 | Literature, patents and competitive intelligence | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 14 | Biomarkers, precision medicine and clinical translation | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 15 | Synthetic biology and cellular engineering | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 16 | Evolution, microbiome and exposome | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 17 | Resistance and systems-level treatment design | ✓ | — | — | — | — (501) | — | — | not started | stub |
| 18 | Statistics and model reliability | ✓ | ✓ | partial | partial | ✓ | ✓ `/models` | ✓ | software tested | ✓ |
| 19 | Negative results and scientific integrity | ✓ | ✓ | partial | partial | ✓ | ✓ `/governance` | ✓ | software tested | ✓ |
| 20 | Privacy, security, ethics and governance | ✓ | partial | partial | partial | ✓ | ✓ `/governance` | ✓ | software tested | ✓ |
| 21 | Compute infrastructure and MLOps | ✓ | partial | partial | partial | ✓ | ✓ `/workflows` | ✓ | software tested | ✓ |
| 22 | Laboratory automation | ✓ | ✓ | partial | partial | ✓ | ✓ `/lab` | ✓ | software tested | ✓ |
| 23 | Product, manufacturing and therapeutic development | ✓ | ✓ | partial | partial | ✓ | ✓ `/readiness` | ✓ | software tested | ✓ |
| 24 | Research orchestration and decision intelligence | ✓ | ✓ | partial | partial | ✓ | ✓ `/` | ✓ | software tested | ✓ |
| 25 | Frontier research extensions | ✓ | ✓ | partial | partial | ✓ | ✓ `/frontier` | ✓ | software tested | ✓ |

## Remaining dependencies

| # | Domain | Waiting for |
|---|---|---|
| 02 | AGE-X: aging and cellular resilience | TMS all tissues (tier 2) (missing) |
| 03 | OMNI-GENOME-X: genomics and systems biology | GWAS Catalog (tier 2) (missing); STRING (tier 2) (missing) |
| 04 | Causal biology and mechanism discovery | an independent cohort (missing) |
| 05 | Target intelligence and validation | Open Targets, HPA, GTEx (tier 2) (missing) |
| 06 | Molecular AI, therapeutic design and protein structures | ChEMBL (tier 3) (missing); RDKit (missing); AlphaFold DB (tier 3) (missing) |
| 07 | Pharmacology, ADMET and safety | TDC and openFDA (tier 3) (missing) |
| 08 | Experimental science and validation | laboratory measurements (missing) |
| 09 | Quantum computing and advanced computation | quantum hardware (unavailable); Qiskit or PennyLane (not configured) |
| 10 | Biological digital twins and simulation | BioModels API (not configured) |
| 11 | Knowledge graphs and scientific intelligence | PrimeKG, STRING (tier 2) (missing) |
| 12 | AI scientist and research agents | language-model provider (API key) (not configured) |
| 13 | Literature, patents and competitive intelligence | Europe PMC and ClinicalTrials.gov APIs (not configured) |
| 14 | Biomarkers, precision medicine and clinical translation | TMS all tissues, GTEx, HPA (tier 2) (missing) |
| 15 | Synthetic biology and cellular engineering | GENCODE coding sequences (missing) |
| 16 | Evolution, microbiome and exposome | Alliance orthology and CTD (missing) |
| 17 | Resistance and systems-level treatment design | STRING (tier 2) (missing) |
| 22 | Laboratory automation | laboratory instruments (unavailable) |
| 23 | Product, manufacturing and therapeutic development | Domain 05 (target tractability) (missing); Domains 06 and 07, manufacturing, IP and regulatory data (missing) |
| 25 | Frontier research extensions | Domains 10 and 12 (missing) |

## Known limitations

Per domain in `docs/KNOWN_LIMITATIONS.md` and each module's README.

## Shared packages

All 15 packages of the master prompt (Part 4) exist under `packages/`: `genesis_x_agents`, `genesis_x_compute`, `genesis_x_connectors`, `genesis_x_core`, `genesis_x_data`, `genesis_x_evidence`, `genesis_x_governance`, `genesis_x_knowledge_graph`, `genesis_x_models`, `genesis_x_monitoring`, `genesis_x_provenance`, `genesis_x_reporting`, `genesis_x_security`, `genesis_x_validation`, `genesis_x_workflows`. `genesis_x_agents` states that it is planned and fails clearly when called.
