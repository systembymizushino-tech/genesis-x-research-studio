"""Domain 19 (S): negative results and scientific integrity. Status: partially implemented.

Shared machinery: reproducibility passports (``genesis_x_validation.reproducibility``), dataset and artifact
checksums (``genesis_x_data``, ``genesis_x_models``) and the tamper-evident audit chain (``genesis_x_governance.audit``).
This module adds the reproducibility audit: one workflow that re-checks all of them at once.
"""
MODULE_ID = "S"
NUMBER = 19
