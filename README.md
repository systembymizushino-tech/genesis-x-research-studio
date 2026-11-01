# GENESIS-X Research Studio

An evidence-first research platform connecting AGE-X (aging), OMNI-GENOME-X (genomics) and the wider GENESIS-X domains: targets, molecules, experiments, quantum benchmarking, digital twins, research agents and translation. The platform manages the evidence needed to evaluate predictions, not just the predictions themselves.

This is version 0.2, a from-scratch rebuild (30 Oct 2026) that implements the **Complete Master Architecture v1.0** blueprint. The project specification is the master build prompt (25 domains); see `docs/MASTER_ARCHITECTURE.md` and `docs/DOMAIN_CATALOG.md`.

## What works today

| Area | Status | Where |
|---|---|---|
| Dataset registry: licenses, permitted uses, immutable versions, checksums, portable URIs | partially implemented | `packages/genesis_x_data` |
| Workflow engine: versioned DAGs, checkpointed and resumable steps, retries, cancellation, approval gates, reruns | partially implemented | `packages/genesis_x_workflows`, `apps/worker` |
| Model registry: lifecycle states, evaluation records with baselines, separation of duties, checksum-verified loading | partially implemented | `packages/genesis_x_models` |
| Evidence engine: claims, sources, E0–E5 maturity rules, promotion gates; claim-backed knowledge graph | partially implemented | `packages/genesis_x_evidence` |
| Validation: donor-aware splits, leakage guards, metrics, calibration, composition audit, reproducibility passports | partially implemented | `packages/genesis_x_validation` |
| Governance: API keys and roles, approvals, execution policies, tamper-evident audit chain | partially implemented | `packages/genesis_x_governance` |
| AGE-X: age-stage training and evaluation, all-donor splits, pseudobulk, gene-stability audit, inference | partially implemented | `modules/domain_02_age_x` |
| OMNI-GENOME-X: genome reference index (GENCODE, MGI orthologs, GO, Reactome, GenAge, CellAge), gene lookup, ageing genes on the genome, pathway enrichment of AGE-X's stable genes | partially implemented | `modules/domain_03_omni_genome_x` |
| Causal biology (D): Scientific Falsification Engine, six pre-registered tests (exact label permutation, matched random gene sets, sex confounding, composition baseline, replication), verdicts recorded as evidence | partially implemented | `modules/domain_04_causal_biology` |
| Knowledge graph (K): Hetionet reference graph with Cell Ontology, UBERON and GO; path queries; AGE-X genes mapped in; Discovery Lineage Graph | partially implemented | `packages/genesis_x_evidence` |
| Quantum (I): Quantum Advantage Verification Suite, VQE on an exact statevector simulator against Hartree-Fock, MP2, CCSD, CCSD(T) and full CI (PySCF), advantage verdicts | partially implemented | `modules/domain_09_quantum_research` |
| Experiments (H): Experiment Value Calculator (power, cautious effect sizes, Bayesian information gain per cost), closed-loop learning (plan, record observations, conclude by the pre-registered test, update belief, link evidence, re-rank), fail-closed readiness gate | partially implemented | `modules/domain_08_experimental_science` |
| Research dashboard: cinematic 3D holograms (particle assembly, reflective floor, light rays) of the live registry, runs, evidence, models, datasets and audit chain; a guided gene-to-protein tour (cell, chromosome, DNA, mRNA, ribosome with rRNA and tRNA, protein); a to-scale genome map with AGE-X's genes, ageing genes and enriched annotations; explore mode with zoom, orbit, fly-to, an information panel and actions (rerun, cancel, verify checksum, QC, evaluations, record an enrichment result as a claim); a read-only snapshot mode for hosting on Vercel | partially implemented | `apps/web` |
| Dataset acquisition: 48-source manifest across the domains, checksummed resumable downloads, CELLxGENE Census queries, registration | partially implemented | `datasets/manifest.yaml`, `genesis-x data fetch` |
| 14 other domains (targets, molecules, structures, pharmacology, digital twins, agents, literature, biomarkers, synthetic biology, evolution, resistance, lab automation, manufacturing, frontier) | **planned**: their API namespaces answer `501 module_not_implemented` | `modules/*` |

The live status of every service and domain is in `modules/catalog.yaml` and at `GET /api/v1/system/modules`. Progress against the master prompt's 25 domains, the backlog and test results are in `IMPLEMENTATION_STATUS.md`, `TASK_BACKLOG.md` and `TEST_REPORT.md`.

**No trained model is included.** The pre-rebuild AGE-X v1/v2 artifacts and results were deleted on 30 Oct 2026 at the owner's request. Their metrics are kept as text in `docs/validation/AGE_X_HISTORY.md`. Regenerate them by registering the TMS liver H5AD and running the aging workflows (see `docs/DEPLOYMENT_GUIDE.md`).

## Quick start

Requires Python 3.11+ and Node.js 20.9+. The AGE-X models need scikit-learn 1.8 or newer: artifacts saved with 1.8+ fail to predict under 1.7.

```bash
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements/lock.txt && pip install -e . --no-deps
cp configs/development/.env.example .env && set -a && . ./.env && set +a
genesis-x db upgrade                                      # create/migrate var/genesis_x.db
python scripts/demo_synthetic.py                          # optional: clearly labelled synthetic demo
genesis-x serve                                           # API on http://127.0.0.1:8000/docs
genesis-x worker                                          # second terminal: runs queued workflows
cd apps/web && npm install && npm run dev                 # dashboard on http://localhost:3000
```

Run the tests with `PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest` (173 tests: unit, contract, integration, leakage, security, end-to-end, and each module's own tests under `modules/*/tests`). Each implemented module also has `examples/example_workflow.py`, which runs in a throwaway sandbox.

## Layout

```
apps/api        FastAPI app (L2) + genesis-x CLI       apps/worker   background workflow worker
apps/web        Next.js research dashboard (L1)        packages/     15 shared packages (genesis_x_*)
modules/        domain_01_biological_data ... domain_25_frontier_research, catalog.yaml, registry.py
workflows/      <category>/<workflow>.yaml specs, built-ins, blueprint templates 1-6
schemas/        JSON Schemas generated from contracts  migrations/   Alembic migrations
benchmarks/     benchmark definitions (Domain 18)      docs/         the 12 project documents
configs/        environment templates, lab costs       infra/        container and deployment notes
scripts/        demo data, generate_docs.py            tests/        unit, contracts, integration, leakage, security, end_to_end
```

Each implemented module has `module.yaml`, `config.yaml`, `schemas.py`, `tests/`, `examples/` and a README with its status, validation and limitations (`docs/DEVELOPMENT_GUIDE.md`).

## Scientific boundary

AGE-X predicts recorded chronological age-stage labels. It does not estimate biological age, senescence, causal mechanisms or rejuvenation, and nothing here is a clinical prediction. Nine donors cannot establish generalization; an independent cohort is required before any finding moves past evidence stage E1/E2.
