# Domain 01: Biological data and multi-omics intelligence (Biological Data Compiler)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **software tested (no scientific evaluation claimed)**
- API: `/api/v1/datasets`
- Dashboard: `/datasets`
- Source: `modules/domain_01_biological_data`, `packages/genesis_x_data`, `packages/genesis_x_connectors`
- Manifest: `module.yaml`, configuration: `config.yaml`

## What it does

Loads registered datasets for every domain, checks them, and produces clearly labelled synthetic data for tests. A dataset is always a registered, checksummed version with a licence and permitted uses, never a bare path, and a file whose checksum changed is refused. The registry, acquisition and download transport live in the shared packages `genesis_x_data` and `genesis_x_connectors`; this folder holds the domain's workflow, loading, synthetic data and module files.

## Run it

```bash
genesis-x run data.dataset_qc --dataset tms_liver_smartseq2
```

## Workflows

- `data.dataset_qc`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: DatasetQcReport

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_01_biological_data/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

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

## Dependencies

- tms_liver_smartseq2: registered (TMS liver Smart-seq2, 2,859 cells, 9 donors)
- datasets/manifest.yaml: available (48 public sources across the domains; tier 2 and 3 downloaded by the owner)
- cellxgene-census: available (the [data] extra; Linux, macOS or WSL only)

## Known limitations

- Only single-cell RNA-seq in AnnData (H5AD) is ingested and checked.
- Quality control checks structure and counts; it cannot detect mislabelled samples or batch effects.

## Gaps

- bulk RNA-seq, scATAC-seq, WGS and WES, variants, methylation, proteomics, metabolomics, spatial and long-read data
- doublet detection, batch-effect detection and harmonisation across datasets
- dataset discovery and compatibility scoring
- federated analysis
