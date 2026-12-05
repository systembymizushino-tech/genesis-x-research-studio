# Known limitations

Generated from each module's `module.yaml` by `scripts/generate_docs.py`, after the platform-wide limits.

## Platform

- One workstation: SQLite, a local worker, local CPUs. No GPU, cloud or quantum-hardware backend is configured.
- Most scientific results rest on one cohort (TMS liver Smart-seq2, 9 donors). No independent cohort is registered, so nothing is replicated.
- No laboratory is connected: experiment rankings are plans, and no experimental observation exists.
- The hosted Vercel copy is a read-only snapshot; actions work only against a running API.
- The dashboard has no frontend component tests; it is checked by build, type checks and screenshots.
- 13 of 25 domains are not started; their API namespaces answer 501.

## 01 Biological data and multi-omics intelligence (partially implemented)

- Single-cell RNA-seq (H5AD) and GEO methylation series matrices are ingested and checked; other data types are not.
- Doublet scores see only doublets of two different cell types, and plate-based Smart-seq2 is expected to have few.
- In every registered single-cell dataset each donor has one age, so donor and age effects cannot be separated; all three share mice, so none can replicate another.

## 02 AGE-X: aging and cellular resilience (partially implemented)

- Nine donors from one tissue; the oldest group has two donors and both are male.
- Predicts recorded chronological age-stage labels, not biological age or senescence.
- Accuracy survives an exact label permutation (p = 0.011), but the every-fold gene list is no more stable than under shuffled labels (p = 0.535).
- Most gene sets fall with age in the pseudobulk, and so do random sets of matched expression; hallmark scores are read against the random median, not zero.
- The methylation clock is one whole-blood cohort without cell-composition adjustment; its residual is called acceleration only by convention.

## 03 OMNI-GENOME-X: genomics and systems biology (partially implemented)

- On the real data no annotation is enriched among AGE-X's 37 stable genes at FDR 0.05.
- Annotation sets favour well-studied genes.
- Differential expression has 2 to 7 donors per stage; the moderated test is mildly liberal at that size in simulation (about 7% false discoveries at a nominal 5%).
- A gene near a GWAS hit is a positional candidate, not the causal gene.

## 04 Causal biology and mechanism discovery (partially implemented)

- Nine donors: the exact null has few distinct label assignments.
- Independent replication cannot run without a second cohort.

## 05 Target intelligence and validation (planned)

- Not implemented: /api/v1/targets answers 501 module_not_implemented.

## 06 Molecular AI, therapeutic design and protein structures (planned)

- Not implemented: /api/v1/molecules answers 501 module_not_implemented.

## 07 Pharmacology, ADMET and safety (planned)

- Not implemented: /api/v1/pharmacology answers 501 module_not_implemented.

## 08 Experimental science and validation (partially implemented)

- Rankings are plans; no experiment has been run.
- Effects come from 6 pseudobulked donors.
- Costs are planning weights, not prices.

## 09 Quantum computing and advanced computation (partially implemented)

- Scope: STO-3G ground states of H2, HeH+, LiH, H4 and H2O, at most 14 qubits.
- Noiseless simulation; every case has an exact classical answer, so no advantage can be shown.

## 10 Biological digital twins and simulation (planned)

- Not implemented: /api/v1/digital-twins answers 501 module_not_implemented.

## 11 Knowledge graphs and scientific intelligence (partially implemented)

- Hetionet dates from 2017; newer findings are missing.
- 7 of 37 AGE-X genes have no human ortholog in Hetionet.

## 12 AI scientist and research agents (planned)

- Not implemented: /api/v1/agents answers 501 module_not_implemented.

## 13 Literature, patents and competitive intelligence (planned)

- Not implemented: /api/v1/literature answers 501 module_not_implemented.

## 14 Biomarkers, precision medicine and clinical translation (planned)

- Not implemented: /api/v1/biomarkers answers 501 module_not_implemented.

## 15 Synthetic biology and cellular engineering (planned)

- Not implemented: /api/v1/synthetic-biology answers 501 module_not_implemented.

## 16 Evolution, microbiome and exposome (planned)

- Not implemented: /api/v1/microbiome answers 501 module_not_implemented.

## 17 Resistance and systems-level treatment design (planned)

- Not implemented: /api/v1/resistance answers 501 module_not_implemented.

## 18 Statistics and model reliability (partially implemented)

- Statistical tools are exercised mainly on AGE-X's nine-donor design.
- Nested leave-one-donor-out needs at least 3 donors per class; on the AGE-X liver data (4, 3 and 2 donors) nested tuning is infeasible and no nested estimate exists.
- The fixed-setting check shares Domain 02's model-fitting code and data; it checks reproducibility of the computation, not the science.

## 19 Negative results and scientific integrity (partially implemented)

- A matching checksum shows a file is unchanged, not that it was right.

## 20 Privacy, security, ethics and governance (partially implemented)

- Designed for one workstation; no multi-tenant isolation.

## 21 Compute infrastructure and MLOps (partially implemented)

- Local CPU only; no GPU was detected on the development machines.

## 22 Laboratory automation (partially implemented)

- No instrument is driven; the dry run checks logic and volumes, not liquid-handling accuracy.
- Interlock limits are configured from labware definitions, not calibration data.
- The reference gene is a configured default whose stability across age is not checked here.
- The optimiser benchmark uses analytic functions; it tests the software, not lab performance.

## 23 Product, manufacturing and therapeutic development (partially implemented)

- Levels summarise linked evidence; they are not a probability of success or a regulatory grade.
- Gene-list falsification verdicts apply to every AGE-X candidate; they do not test any single gene.
- Hetionet compound binding says nothing about potency, selectivity or safety.

## 24 Research orchestration and decision intelligence (partially implemented)

- The dashboard is checked by build, type checks and screenshots; there are no component tests.
- The portfolio board's lane order is a policy, not an optimisation; a dataset's value is how many domains list it, not what it would show.

## 25 Frontier research extensions (partially implemented)

- With 9 donors, each cross-conformal set is calibrated on 8 scores; at alpha = 0.10 the threshold is infinite and every set holds every stage.
- Coverage is marginal over exchangeable donors and its estimate from 9 donors is very uncertain.
- Non-randomised APS can give a near-certain donor an empty set; it is reported and counted as a miss, never padded.
- Horizon criteria read only this platform's records; nothing from outside literature is scored.
