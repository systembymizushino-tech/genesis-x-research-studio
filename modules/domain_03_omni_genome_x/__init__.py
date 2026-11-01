"""OMNI-GENOME-X: genomics and systems biology (Domain C) - status: partially implemented.

Current scope: a checksummed genome reference index built from the registered tier 1 sources
(GENCODE M39 and v50 genes, MGI mouse-human orthology, Gene Ontology annotations, Reactome
pathways, HAGR GenAge and CellAge), gene lookup and chromosome maps over it, and
over-representation analysis of AGE-X's stable genes. Variant interpretation, multi-omics
integration and network inference are still planned.
"""

MODULE_ID = "C"
STATUS = "partially_implemented"

LIMITATIONS = [
    "Annotations reflect the downloaded releases (GENCODE M39/v50, current GO and Reactome, HAGR) and their curation biases.",
    "Gene symbols are matched case-insensitively; aliases and retired symbols are not resolved.",
    "Ageing-gene membership comes from GenAge and CellAge curation; inclusion is evidence of study, not of effect size.",
]
