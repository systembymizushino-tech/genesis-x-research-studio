"""Domain 01 (A): biological data and multi-omics intelligence. Status: partially implemented.

The Biological Data Compiler's foundations: the dataset registry, checksummed versions, provenance
and acquisition live in ``genesis_x_data`` and ``genesis_x_connectors``; this module loads registered
datasets for every domain (refusing any whose checksum no longer matches), runs dataset quality control,
and generates clearly labelled synthetic datasets for software testing.
"""
MODULE_ID = "A"
NUMBER = 1
