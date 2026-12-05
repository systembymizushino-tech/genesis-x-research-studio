# Domain 03: OMNI-GENOME-X: genomics and systems biology (Genome-to-Mechanism Engine)

## Status

- Implementation: **partially implemented** (module version 1.1)
- Validation: **evaluated on real data, exploratory**
- API: `/api/v1/genomics`
- Dashboards: `/genome` (reference and enrichment), `/expression` (ageing genes, networks and genetics)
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
| Donor-level differential expression with age in every tissue x cell-type context of Domain 01's harmonised pseudobulk: donors are the replicates; moderated linear model with an expression-dependent prior (limma-trend style); sex as a covariate when it varies and is not collinear with age; Benjamini-Hochberg FDR per context | `de.py`, `de_workflow.py`, workflow `genomics.pseudobulk_de`, `GET /api/v1/genomics/de`, `/de/context` |
| STRING (v12.5, combined score 700 or more) subnetwork of each context's age-associated genes, compared with degree-matched random gene sets; modules and hubs | `network.py`, workflow `genomics.network_genetics`, `GET /api/v1/genomics/networks`, `/networks/context` |
| Human genetic evidence: overlap of each context's age-associated genes (through MGI orthologs) with genome-wide significant GWAS Catalog trait groups and LongevityMap, hypergeometric with FDR; Human Protein Atlas annotations | `gwas.py`, workflow `genomics.network_genetics` |
| Ageing genes page: the subnetwork hologram of a chosen context, context table, volcano plot, top genes and genetic overlaps | dashboard `/expression` |

## Run it

```bash
genesis-x data fetch --tier 1 --register          # the reference files
genesis-x run genomics.build_reference_index      # about a minute
genesis-x run genomics.enrichment                 # uses the latest aging.gene_stability_audit run
genesis-x run genomics.pseudobulk_de              # after data.harmonised_pseudobulk
genesis-x run genomics.network_genetics           # after genomics.pseudobulk_de; needs STRING, GWAS Catalog, HPA registered
```

## Known limitations
Annotations reflect the downloaded releases and their curation biases. Symbols are matched case-insensitively; aliases are not resolved. Enrichment among genes chosen by a classifier says which annotations those genes share, not that a pathway changes with age.

- Differential expression has 2 to 7 donors per stage. In simulation at that size the moderated test is mildly liberal: about 5.5% of null p-values fall below 0.05, and false discoveries average about 7% at a nominal 5%.
- STRING links mix experimental, database and text-mining evidence. Dense networks among ribosomal or mitochondrial genes are expected, and a high ratio over random does not make them new.
- A gene near a GWAS hit is a positional candidate, not the causal gene.

Planned: variant interpretation, multi-omics integration, regulatory network inference, the Genome-to-Mechanism Engine.

## Workflows

- `genomics.build_reference_index`
- `genomics.enrichment`
- `genomics.pseudobulk_de`
- `genomics.network_genetics`

## Data schemas

Result files are validated against these in the tests:

- `schemas.py`: EnrichmentReport, PseudobulkDE, NetworkGenetics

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
| Differential expression recovers planted genes with measured calibration and calls almost nothing without signal | passed | `modules/domain_03_omni_genome_x/tests/test_expression.py` |
| A planted interaction module beats degree-matched random sets; GWAS groups use genome-wide significance and exact trait matches | passed | `modules/domain_03_omni_genome_x/tests/test_expression.py` |

## Dependencies

- gencode_mouse_m39, gencode_human_v50, mgi_mouse_human_orthologs, go_basic, go_annotations_mouse, reactome_pathways, reactome_hierarchy, reactome_ensembl, genage_human, genage_models: registered
- string_mouse, gwas_catalog_associations, hpa_proteinatlas, longevitymap: registered
- Domain 01 harmonised pseudobulk: available

## Gaps

- variant annotation (VEP-style consequences) and fine-mapping
- co-expression networks
- regulatory networks and transcription-factor activity
- CRISPR perturbation and essentiality evidence
- splicing, noncoding RNA, RNA editing
