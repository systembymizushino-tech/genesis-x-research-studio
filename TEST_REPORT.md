# Test report

## 1 Nov 2026, end of the Domain 08 (H) session

**Result: 105 passed, 0 failed, 0 skipped** (`python -m pytest tests -p no:cacheprovider -W ignore`, 30 s). The run used Python 3.13.18, Node 22.23.4, Next.js 15.5 and three.js 0.186.1, in a Linux cloud copy of the repository. It was repeated on the owner's machine (WSL, `~/gxvenv`) after the patch was applied.

| Suite | File | Tests |
|---|---|---|
| Unit | `test_acquisition.py` | 16 |
| Unit | `test_core.py` | 7 |
| Unit | `test_evidence.py` | 6 |
| Unit | `test_experiment_value.py` (new) | 6 |
| Unit | `test_falsification.py` | 8 |
| Unit | `test_genomics.py` | 4 |
| Unit | `test_governance.py` | 4 |
| Unit | `test_knowledge_graph.py` | 2 |
| Unit | `test_model_registry.py` | 3 |
| Unit | `test_quantum.py` | 6 |
| Unit | `test_validation_services.py` | 10 |
| Unit | `test_workflow_engine.py` | 9 |
| Contracts | `test_contracts.py` | 5 |
| Security | `test_security.py` | 5 |
| Leakage | `test_no_leakage.py` | 2 |
| Scientific | `test_age_x.py` | 6 |
| Integration | `test_worker_and_migrations.py` | 2 |
| End to end | `test_research_flow.py` | 4 |

### What the new Domain 08 tests check

- **Power and sample size against a textbook value:** d = 0.8 needs 26 animals per group for 80% power (Cohen 1988).
- **Bayes' rule in closed form:** a test no better than chance (power = α) teaches 0 bits.
- **Conservative planning effects:** a huge effect on 4 against 2 donors is capped. An effect that can't be told from zero plans as zero. With many donors, the lower bound approaches the estimate.
- **The closed loop in the service layer:** replicates are averaged per animal; a non-finite value is flagged and excluded; the comparison follows the registered order (old against young); concluding is idempotent; a concluded experiment refuses new data.
- **The full API loop on synthetic data:**
  - gene-stability audit, then the ranking (priors 0.5 with no falsification report);
  - the evaluator (26 animals for d = 0.8);
  - 404 for an unknown candidate, 403 for a reviewer planning an experiment;
  - plan, then 24 measurements, then conclude: positive, supporting evidence, direction matches;
  - the claim stays at E0 with a maximum supported level of E1;
  - re-ranking starts from the posterior and expects fewer bits.

### Other checks this session

- **Dashboard:** `next build` passes, including lint and type checks.
- **Rendering:** `/experiments` rendered in headless Chromium against the real ranking, checked by screenshot.
- **Browser flow on a throwaway database copy:** plan Pla2g4a, paste 37 test measurements as CSV, conclude. The result: positive, old against young t = 15.43, belief 35% to 90%, evidence linked, no page errors. The copy was deleted afterwards.
- **Real data:** `experiments.value_ranking` on TMS liver Smart-seq2 (hepatocytes) succeeded with 16 candidates (see `modules/experimental_science/README.md`).

### Not covered by automated tests

- No frontend unit or component tests exist yet. The dashboard is checked by build, type checks and screenshots only.
- The decision-tree hologram's interaction (click a candidate, plan from the panel) was not driven in a test; the same action from the table was.
