"""AGE-X: aging and cellular resilience (Domain B).

Current scope: chronological age-stage classification from single-cell
expression with donor-aware validation, hepatocyte pseudobulk evaluation and
feature-selection stability audits. These predict *recorded age-stage labels*;
they do not estimate biological age, senescence, causality or rejuvenation.
"""

MODULE_ID = "B"
MODULE_NAME = "age_x"
TASK_AGE_STAGE = "aging_stage"

STANDARD_LIMITATIONS = [
    "Predicts recorded chronological age-stage labels only; not biological age, senescence, causal mechanisms or rejuvenation.",
    "Not a clinical prediction.",
    "Cells from one donor are correlated; cell-level metrics overstate the effective sample size.",
]
