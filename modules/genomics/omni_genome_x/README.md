# OMNI-GENOME-X (Domain C): genomics and systems biology

- Status: **partially implemented**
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

## Limits

Annotations reflect the downloaded releases and their curation biases. Symbols are matched case-insensitively; aliases are not resolved. Enrichment among genes chosen by a classifier says which annotations those genes share, not that a pathway changes with age.

Planned: variant interpretation, multi-omics integration, network inference, the Genome-to-Mechanism Engine.
