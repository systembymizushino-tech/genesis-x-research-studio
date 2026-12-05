# Domain 01: Biological data and multi-omics intelligence (Biological Data Compiler)

## Status

- Implementation: **partially implemented** (module version 1.1)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/datasets`
- Dashboard: `/datasets`
- Source: `modules/domain_01_biological_data`, `packages/genesis_x_data`, `packages/genesis_x_connectors`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Loads registered datasets for every domain, checks them, audits single-cell data cell by cell, says which datasets can be combined, and reads DNA methylation arrays. A dataset is always a registered, checksummed version with a licence and permitted uses, never a bare path, and a file whose checksum changed is refused. The registry, acquisition and download transport live in the shared packages `genesis_x_data` and `genesis_x_connectors`.

| Workflow | What it answers |
|---|---|
| `data.dataset_qc` | Does the file have the structure an analysis needs (labels, donors, genes, counts)? |
| `data.single_cell_audit` | Which cells look poor or like doublets, and how much of the expression structure follows donor, age, sex, depot and depth? |
| `data.compatibility` | Which registered datasets can be pooled, used to replicate each other, or paired by donor, and why not? |
| `data.harmonised_pseudobulk` | One donor x tissue x cell-type matrix across datasets, on shared genes, with harmonised stages and Cell Ontology ids |
| `data.methylation_qc` | Is a GEO methylation series matrix complete and well formed, and who are its samples? |

### The single-cell audit

- **Cell QC.** Library size, genes detected and the mitochondrial, ribosomal-protein and spike-in fractions. A cell is flagged when a metric lies more than 3 median absolute deviations beyond its own donor's median, so donors sequenced at different depths are not mistaken for bad cells. A metric whose features are absent, or present but carrying no counts, is reported as unavailable rather than as zeros. In the TMS files the 37 mitochondrial genes carry no counts at all.
- **Doublets.** Within each donor, random pairs of cells are added together to simulate doublets. Each real cell is scored by how many of its nearest neighbours are simulated doublets (Wolock et al. 2019). The call threshold sits between the two modes of the simulated scores. It is set only when those scores really have two separated modes: a two-component Gaussian mixture must beat one component on BIC, and the components must be apart by Ashman's D of at least 2. Otherwise no cell is called. The share of simulated doublets above the threshold (the detectable fraction) is reported alongside every call. Donors with fewer than 100 cells are not scored. On data with no biological structure, simulated doublets (less noisy than single cells) still separate, so cells that happen to be less noisy can be called; the scores are meant for structured tissue.
- **Batch effects.**
  - The share of PCA variance explained by each covariate, over all cells and within each major cell type.
  - How much more often a cell's 30 nearest neighbours share its donor than random mixing would give.
  - Which covariates are fixed within each donor.

  When age is fixed within donor, as in every registered dataset, the report says that donor and age effects cannot be separated and does not correct for donor.

### Compatibility

Stage labels are parsed into months, so "18 month-old stage" and "18-month-old stage" match and "and over" stays an open bound. Cell types map to Cell Ontology ids by exact name or exact synonym only. Each pair of datasets is checked against stated requirements, and each requirement is met, unmet or not checkable, with its reason:

| Use | Requirements |
|---|---|
| Pool | same organism, at least 90% Ensembl overlap, two or more shared stages, compatible permitted uses |
| Independent replication | the above, plus a shared cell type, no shared donors and different source collections |
| Paired cross-tissue | organism, genes, stages and uses, plus at least three shared donors |

## Run it

```bash
genesis-x run data.dataset_qc --dataset tms_liver_smartseq2
genesis-x run data.single_cell_audit --dataset tms_liver_smartseq2
genesis-x run data.single_cell_audit --dataset tms_facs_all_tissues --version bone_marrow
genesis-x run data.compatibility
genesis-x run data.harmonised_pseudobulk
genesis-x run data.methylation_qc --dataset hannum_methylation
```

`--version` chooses one file of a multi-file dataset by version label, id or part of its path.

API (`/api/v1/datasets`):
- `audits`: the newest audit of each version, summaries only.
- `audits/{version_id}`: one full audit.
- `compatibility`, `pseudobulk` and `methylation`: the newest of each report.

Dashboard (`/datasets`):
- **Hologram:** the dataset vault. In its centre floats a 3D cloud of an audited dataset's cells in their first three principal components, coloured by age, donor, cell type, sex, depot, QC flags or doublet score. Hover or click a cell for its donor, stage and scores.
- **Panels:**
  - library-size and genes-detected histograms;
  - per-donor QC and doublet table;
  - doublet scores against simulated doublets;
  - variance explained by covariate and mixing ratios;
  - the compatibility table, with stage and cell-type harmonisation;
  - the pseudobulk inventory;
  - the methylation QC.

## Workflows

- `data.dataset_qc`
- `data.single_cell_audit`
- `data.compatibility`
- `data.harmonised_pseudobulk`
- `data.methylation_qc`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: DatasetQcReport, SingleCellAudit, CompatibilityReport, HarmonisedPseudobulk, MethylationQc

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_01_biological_data/examples/example_workflow.py
```

Runs dataset QC and the single-cell audit on a clearly labelled synthetic dataset in a throwaway sandbox.

## Tests

- `modules/domain_01_biological_data/tests`
- `tests/unit/test_acquisition.py`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| A dataset is registered with a licence, permitted uses and an immutable checksummed version | passed | `tests/end_to_end/test_research_flow.py` |
| A file whose checksum changed is refused for analysis | passed | `modules/domain_01_biological_data/tests/test_data.py` |
| Quality control runs as a workflow, writes a passport and its report matches the schema | passed | `modules/domain_01_biological_data/tests/test_data.py` |
| Downloads are resumable, checksummed and reject error pages | passed | `tests/unit/test_acquisition.py` |
| Planted doublets of two cell types score higher than singlets; donors with too few cells are not scored | passed | `modules/domain_01_biological_data/tests/test_audit.py` |
| A planted donor effect is detected, nesting of age in donor is reported, and shuffled donors mix | passed | `modules/domain_01_biological_data/tests/test_audit.py` |
| Stage labels written differently harmonise; cell types map by exact name or synonym only | passed | `modules/domain_01_biological_data/tests/test_audit.py` |
| A truncated methylation matrix or non-beta values fail QC; contact fields are never stored | passed | `modules/domain_01_biological_data/tests/test_audit.py` |
| On the owner's three single-cell datasets every cell type maps to the Cell Ontology and every pair shares mice | passed | `TEST_REPORT.md` |

## Known limitations

- Single-cell RNA-seq (H5AD) and GEO methylation series matrices are ingested and checked; other data types are not.
- Doublet scores see only doublets of two different cell types, and plate-based Smart-seq2 is expected to have few.
- In every registered single-cell dataset each donor has one age, so donor and age effects cannot be separated. All three datasets share mice, so none can replicate another.

## Gaps

- bulk RNA-seq, scATAC-seq, WGS and WES, variants, proteomics, metabolomics, spatial and long-read data
- batch correction (deliberately absent while donor and age are nested)
- discovery of datasets outside the manifest
- federated analysis
