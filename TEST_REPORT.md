# Test report

## 1 Nov 2026, after the restructure into the master prompt's layout

**Result: 173 passed, 0 failed, 0 skipped** (`PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -p no:cacheprovider -W ignore`, 39 s in the cloud copy; Python 3.13.18). It was repeated on the owner's machine (WSL) after the patch was applied; see the device section below.

| Location | File | Tests |
|---|---|---|
| Module 01 | `modules/domain_01_biological_data/tests/test_data.py` (new) | 3 |
| Module 02 | `modules/domain_02_age_x/tests/test_age_x.py` (moved from `tests/scientific`) | 6 |
| Module 03 | `modules/domain_03_omni_genome_x/tests/test_genomics.py` (moved) | 4 |
| Module 04 | `modules/domain_04_causal_biology/tests/test_falsification.py` (moved) | 8 |
| Module 08 | `modules/domain_08_experimental_science/tests/test_experiment_value.py` (moved) | 6 |
| Module 09 | `modules/domain_09_quantum_research/tests/test_quantum.py` (moved) | 6 |
| Module 11 | `modules/domain_11_knowledge_graph/tests/test_knowledge_graph.py` (moved) | 2 |
| Module 18 | `modules/domain_18_model_reliability/tests/test_benchmarks.py` (new) | 3 |
| Module 19 | `modules/domain_19_scientific_integrity/tests/test_integrity_audit.py` (new) | 1 |
| Contracts | `tests/contracts/test_contracts.py` | 5 |
| Contracts | `tests/contracts/test_module_standard.py` (new: all 25 modules, catalog agreement, workflow ownership) | 27 |
| Contracts | `tests/contracts/test_workflow_specs.py` (new) | 2 |
| Contracts | `tests/contracts/test_examples.py` (new: the 12 module examples) | 12 |
| Contracts | `tests/contracts/test_docs.py` (new: 12 documents, tracking files, generated docs current) | 19 |
| Unit | `test_acquisition.py` 16, `test_core.py` 8 (one new: old import paths), `test_evidence.py` 6, `test_governance.py` 4, `test_model_registry.py` 3, `test_validation_services.py` 10, `test_workflow_engine.py` 9 | 56 |
| Security | `tests/security/test_security.py` | 5 |
| Leakage | `tests/leakage/test_no_leakage.py` | 2 |
| Integration | `tests/integration/test_worker_and_migrations.py` | 2 |
| End to end | `tests/end_to_end/test_research_flow.py` | 4 |

In addition, every workflow run inside the tests now validates its JSON result files against the owning module's `schemas.py` (`tests/support.run_workflow`).

### Real-data re-run with the restructured code

All 13 registered workflows were re-run on the cloud copy of the owner's database and data (TMS liver Smart-seq2 and the registered reference sources). Each new result was validated against its schema and compared with the previous run on the same data.

| Workflow | Time | Result against the previous run |
|---|---|---|
| `system.selfcheck` | 1 s | succeeded |
| `data.dataset_qc` | 1 s | identical: passed with 3 warnings |
| `aging.train_stage_classifier` | 4 s | identical: held-out donors 18_45_M, 24_59_M, 3_57_F; donor accuracy 0.667 against baseline 0.333 |
| `aging.evaluate_all_donor_splits` | 21 s | identical: mean 0.75, sd 0.177, min 0.333, max 1.0 over 24 splits |
| `aging.pseudobulk_evaluation` | 3 s | identical: accuracy 0.778, balanced 0.722 |
| `aging.gene_stability_audit` | 3 s | identical: 37 genes in every fold, 2,399 selected at least once |
| `genomics.build_reference_index` | 45 s | identical counts (78,289 mouse and 78,733 human GENCODE genes, 46,521 orthologs) |
| `genomics.enrichment` | 4 s | identical: 37 hits, universe 15,741, smallest q = 0.52 |
| `knowledge.build_reference_graph` | 12 s | identical counts (47,031 nodes, 2,250,197 edges) |
| `causal.falsification_battery` | 170 s | identical verdicts and p-values: accuracy survived (0.0111), gene stability falsified (0.5349), matched random sets falsified (0.1642), sex falsified, composition survived, replication not run |
| `quantum.advantage_verification` | 5 s | identical VQE errors (mHa): H2 0.0000, HeH+ 0.0000, H4 0.0853, LiH 0.0106, H2O 0.0976 |
| `experiments.value_ranking` | 2 s | identical: 16 candidates, top three tie at 0.1695 bits per 100 units |
| `integrity.reproducibility_audit` | 10 s | new: intact. 19 dataset versions, 2 model artifacts and 23 passports verified; audit chain valid; 1 dataset file (DrugAge) not present on this host, reported as unreachable |

### Other checks

- Workflow defaults moved from code to each module's `config.yaml`: all 13 workflows' defaults were compared before and after, and are identical.
- The 12 module examples also run as standalone scripts (`python modules/<domain>/examples/example_workflow.py`).
- The installed `genesis-x` command works with an editable install made before the restructure (the API app adds the repository's packages to the import path); a reinstall (`pip install -e . --no-deps`) is still recommended.

### Not covered by automated tests

- No frontend unit or component tests exist yet; the dashboard is checked by build, type checks and screenshots. The dashboard code did not change in this restructure.
- The decision-tree hologram's in-panel "Plan" action is not driven in a test (planning from the table was, on 1 Nov).

## Earlier: 1 Nov 2026, Domain 08 session

105 passed. Covered the Experiment Value Calculator and the closed loop, including a browser run of plan, measurements and conclusion on a throwaway database.
