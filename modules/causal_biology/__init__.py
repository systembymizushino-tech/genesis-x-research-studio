"""Causal biology and mechanism discovery (Domain D) - status: partially implemented.

Current scope: the Scientific Falsification Engine. It pre-registers tests that could refute
AGE-X's findings (exact label-permutation tests of the donor-level classifier and of gene
stability, expression-matched random gene sets for the enrichment, sex and cell-composition
confounding, replication in an independent cohort), runs them on the registered data, and
records each verdict so it can be attached to a claim as supporting or contradicting evidence.
Network propagation and human genetic support arrive with the STRING and GWAS Catalog downloads.
"""

MODULE_ID = "D"
STATUS = "partially_implemented"

LIMITATIONS = [
    "A test that survives does not prove the claim; it fails to refute it under the stated null hypothesis.",
    "With few donors, permutation tests have little power and few distinct label assignments.",
    "Confounder checks cover only the recorded covariates (sex, cell-type composition); unrecorded batch effects can remain.",
    "No test here establishes causality; they test whether a statistical signal is distinguishable from chance and from known confounders.",
]
