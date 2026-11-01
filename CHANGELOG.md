# Changelog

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
