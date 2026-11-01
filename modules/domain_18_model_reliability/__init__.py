"""Domain 18 (R): statistics and model reliability. Status: partially implemented.

The statistical machinery (donor-aware splits, leakage guards, metrics, calibration, composition
audits) lives in the shared package ``genesis_x_validation``; the Scientific Evidence Maturity Score in
``genesis_x_evidence.maturity``. This module owns the benchmark registry: declared protocols, baselines and
metrics that every result claiming performance must be measured against.
"""
MODULE_ID = "R"
NUMBER = 18
