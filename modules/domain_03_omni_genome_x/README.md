# Domain 03: OMNI-GENOME-X: genomics and systems biology (Genome-to-Mechanism Engine)

## Status

- Implementation: **partially implemented** (module version 1.0)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/genomics`
- Dashboard: `/genome`
- Source: `modules/domain_03_omni_genome_x`
- Manifest: `module.yaml`, configuration: `config.yaml`

- API namespace: `/api/v1/genomics`
- Additional module: Genome-to-Mechanism Engine (planned)

## What works

| Piece | Where |
|---|---|
| Reference index: one SQLite file built from the registered tier 1 sources (GENCODE M39 and v50 genes, MGI mouse-human orthology, GO terms and annotations, Reactome pathways and hierarchy, HAGR GenAge and CellAge), with the source checksums recorded | `reference.py`, workflow `genomics.build_reference_index` |
| Gene search and detail (location, biotype, orthologs, GO terms, Reactome pathways, ageing-gene annotations, including via orthologs) | `index.py`, `GET /api/v1/genomics/genes`, `/genes/{symbol}` |
| Chromosome map with protein-coding gene density | `GET /api/v1/genomics/chromosomes` |
| Ageing genes placed on the mouse genome | `GET /api/v1/genomics/aging-genes` |
| AGE-X's stable genes placed on the genome, with their latest enrichment (`?details=true` adds orthologs, ageing annotations, pathways and GO processes) | `GET /api/v1/genomics/agex-genes` |
| How often AGE-X selected any one gene | `GET /api/v1/genomics/agex-genes/{symbol}` |
| Genome map hologram, gene lookup, enrichment tables, record an enrichment result as an E0 claim | dashboard `/genome` |
| Over-representation analysis (hypergeometric, Benjamini-Hochberg) against GO, Reactome, GenAge and CellAge; background = genes detected in the analysed cells | `enrichment.py`, workflow `genomics.enrichment`, `POST /api/v1/genomics/enrichment` |

## Run it

```bash
genesis-x data fetch --tier 1 --register          # the reference files
genesis-x run genomics.build_reference_index      # about a minute
genesis-x run genomics.enrichment                 # uses the latest aging.gene_stability_audit run
```

## Known limitations
Annotations reflect the downloaded releases and their curation biases. Symbols are matched case-insensitively; aliases are not resolved. Enrichment among genes chosen by a classifier says which annotations those genes share, not that a pathway changes with age.

Planned: variant interpretation, multi-omics integration, network inference, the Genome-to-Mechanism Engine.

## Workflows

- `genomics.build_reference_index`
- `genomics.enrichment`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: EnrichmentReport

## Configuration

Defaults are in `config.yaml`; override any per run with `--param key=value` (CLI) or `parameters` (API). The run records the values it used.

## Example

```bash
python modules/domain_03_omni_genome_x/examples/example_workflow.py
```

Runs in a throwaway sandbox on clearly labelled synthetic or miniature data and prints what it found.

## Tests

- `modules/domain_03_omni_genome_x/tests`

## Validation

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Enrichment p-values match the hypergeometric distribution and BH correction | passed | `modules/domain_03_omni_genome_x/tests/test_genomics.py` |
| Recovers a planted pathway in synthetic data | passed | `modules/domain_03_omni_genome_x/tests/test_genomics.py` |
| Index answers concurrent queries safely | passed | `modules/domain_03_omni_genome_x/tests/test_genomics.py` |

## Dependencies

- gencode_mouse_m39, gencode_human_v50, mgi_mouse_human_orthologs, go_basic, go_annotations_mouse, reactome_pathways, reactome_hierarchy, reactome_ensembl, genage_human, genage_models: registered
- GWAS Catalog (tier 2): missing (for human genetic support)
- STRING (tier 2): missing (for protein interaction networks)

## Gaps

- variant annotation and GWAS integration
- protein interaction and co-expression networks
- regulatory networks and transcription-factor activity
- donor-aware differential expression
- CRISPR perturbation and essentiality evidence
- splicing, noncoding RNA, RNA editing
