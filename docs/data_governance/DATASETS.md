# Datasets

`datasets/manifest.yaml` lists every external dataset the platform plans to use: domain, source, access level, license and how it was verified. `genesis-x data fetch` downloads the open ones, records a SHA-256 for each file in `<data root>/genesis-x-downloads.json`, and can register them as dataset versions with `--register`.

**Registration and controlled-access sources are never downloaded automatically.** They are listed so that planning, licensing and approvals are visible.

## Run it on your computer (WSL)

The download has to run where the internet is open, which means your computer, not this cloud session. CELLxGENE Census needs Linux or macOS, so on Windows use WSL.

```bash
cd /mnt/c/Users/presi/Projects/genesis-x-research-studio
source ~/.venvs/genesis-x/bin/activate            # see docs/operations/RUNNING.md to create it
uv pip install -r requirements/lock.txt -e . 'cellxgene-census>=1.16'
export GENESIS_DATA_ROOT=/mnt/c/Users/presi/AGE-X/data   # Windows-visible, linked to Claude
genesis-x data fetch --tier 1 --dry-run           # what would be downloaded, with sizes and a total
genesis-x data fetch --tier 1 --register          # about 0.5 GB
genesis-x data fetch --tier 2 --dry-run           # check disk space first
```

Sizes measured by the dry run of 31 Oct 2026 (manifest 2026-10-30):

* **Tier 1:** about 0.33 GB of files whose servers report a size. Reactome does not report sizes. The HAGR zips are each under 50 KB.
* **Tier 2 on top of tier 1:** about 4.8 GB of reported sizes. Most of it is GTEx v10 TPM (2.26 GB), the Hannum series matrix (1.24 GB) and Open Targets associations (0.84 GB in 14 parquet parts). PrimeKG's size is not reported (roughly 1 GB). The Tabula Muris Senis all-tissue Census export comes on top, several GB.

Behavior worth knowing:

* **Existing files are never overwritten without `--force`.** A file that is already at its destination but was not downloaded by the fetcher is left untouched and is not registered again; the status is `kept`. This protects `processed/tms_liver_smartseq2.h5ad`, the checksummed input of the AGE-X validation runs.
* **Error pages are rejected.** A download whose first bytes do not match its format (zip, gzip, bzip2, parquet, H5AD), or an HTML page where data was expected, fails instead of being saved.
* **The all-tissue Census export is written one H5AD per tissue** (`processed/tms_facs_all_tissues/<tissue>.h5ad`). Peak memory is the largest tissue, not the whole atlas. If the fetch is interrupted, rerunning it resumes at the next tissue.
* After a Census download, the fetcher compares the cell and donor counts with the expected values (2,859 cells and 9 donors for the liver dataset) and warns on any mismatch.

## Catalog

### Tier 1: needed now

| ID | Dataset | Domains | Access | Method | License |
|---|---|---|---|---|---|
| `tms_liver_smartseq2` | Tabula Muris Senis liver, Smart-seq2 (FACS), primary cells | A Data, B AGE-X | open | census | CC BY 4.0 |
| `genage_human` | GenAge human ageing-related genes | B AGE-X | open | http | CC BY 3.0 |
| `genage_models` | GenAge model-organism longevity genes | B AGE-X | open | http | CC BY 3.0 |
| `cellage_genes` | CellAge cellular senescence genes | B AGE-X | open | http | CC BY 3.0 |
| `cellage_signatures` | CellAge senescence expression signatures | B AGE-X | open | http | CC BY 3.0 |
| `drugage` | DrugAge lifespan-extending compounds | B AGE-X, F Molecules | open | http | CC BY 3.0 |
| `longevitymap` | LongevityMap human longevity variants | B AGE-X, C Genomics | open | http | CC BY 3.0 |
| `gencode_mouse_m39` | GENCODE mouse M39 comprehensive annotation (GRCm39) | A Data, C Genomics | open | http | EMBL-EBI terms of use (open) |
| `gencode_human_v50` | GENCODE human release 50 comprehensive annotation (GRCh38.p14) | A Data, C Genomics | open | http | EMBL-EBI terms of use (open) |
| `mgi_mouse_human_orthologs` | MGI mouse-human homology classes | C Genomics | open | http | MGI copyright notice (free use with citation) |
| `go_basic` | Gene Ontology (go-basic.obo) | C Genomics, K Knowledge graph | open | http | CC BY 4.0 |
| `go_annotations_mouse` | GO annotations, mouse (MOD-centric GAF) | C Genomics, K Knowledge graph | open | http | CC BY 4.0 |
| `go_annotations_human` | GO annotations, human (UniProt-centric GAF) | C Genomics, K Knowledge graph | open | http | CC BY 4.0 |
| `cell_ontology` | Cell Ontology (CL) | A Data, K Knowledge graph | open | http | CC BY 4.0 |
| `uberon` | Uberon anatomy ontology | A Data, K Knowledge graph | open | http | CC BY 3.0 |
| `reactome_pathways` | Reactome pathway list | C Genomics, K Knowledge graph | open | http | Creative Commons (see https://reactome.org/license) |
| `reactome_hierarchy` | Reactome pathway hierarchy | C Genomics, K Knowledge graph | open | http | Creative Commons (see https://reactome.org/license) |
| `reactome_ensembl` | Ensembl gene to lowest-level Reactome pathway | C Genomics, K Knowledge graph | open | http | Creative Commons (see https://reactome.org/license) |

### Tier 2: next roadmap phases

| ID | Dataset | Domains | Access | Method | License |
|---|---|---|---|---|---|
| `tms_facs_all_tissues` | Tabula Muris Senis, all tissues, Smart-seq2 (FACS), primary cells | A Data, B AGE-X | open | census | CC BY 4.0 |
| `gtex_v10_gene_tpm` | GTEx v10 gene TPM, all tissues (open access) | B AGE-X, C Genomics, N Clinical | open | gcs | GTEx open-access data use policy |
| `gtex_v10_annotations` | GTEx v10 sample attributes and subject phenotypes (age brackets) | B AGE-X, N Clinical | open | gcs | GTEx open-access data use policy |
| `hannum_methylation` | Hannum et al. blood DNA methylation (GSE40279), series matrix | B AGE-X | open | http | NCBI GEO (no NCBI restrictions; submitter terms may apply) |
| `string_mouse` | STRING v12.5 mouse protein links | C Genomics, K Knowledge graph | open | http | CC BY 4.0 |
| `string_human` | STRING v12.5 human protein links | C Genomics, K Knowledge graph | open | http | CC BY 4.0 |
| `gwas_catalog_associations` | NHGRI-EBI GWAS Catalog associations with ontology annotations | C Genomics, D Causal | open | http | EMBL-EBI terms of use |
| `gwas_catalog_studies` | NHGRI-EBI GWAS Catalog studies | C Genomics, D Causal | open | http | EMBL-EBI terms of use |
| `opentargets_associations` | Open Targets Platform overall direct target-disease associations (latest release) | E Targets | open | listing | CC0 1.0 |
| `opentargets_targets` | Open Targets Platform target annotations (latest release) | E Targets | open | listing | CC0 1.0 |
| `hpa_proteinatlas` | Human Protein Atlas v25.1 summary table | E Targets, N Clinical | open | http | CC BY 4.0 |
| `hetionet` | Hetionet v1.0 knowledge graph (JSON) | K Knowledge graph | open | http | CC0 1.0 (repository); integrated sources keep their own licenses per edge |
| `primekg` | PrimeKG precision-medicine knowledge graph (kg.csv) | K Knowledge graph, N Clinical | open | http | see Harvard Dataverse record (not stated on the repository page) |
| `msigdb` | MSigDB gene set collections | C Genomics | registration | manual | collection-specific (CC BY 4.0 for many; some collections restricted) |

### Tier 3: later phases

| ID | Dataset | Domains | Access | Method | License |
|---|---|---|---|---|---|
| `chembl_sqlite` | ChEMBL (latest) SQLite | F Molecules, G ADMET | open | listing | CC BY-SA 3.0 |
| `alphafold_mouse` | AlphaFold DB mouse proteome structures | F Molecules | open | listing | CC BY 4.0 |
| `alphafold_human` | AlphaFold DB human proteome structures | F Molecules | open | listing | CC BY 4.0 |
| `tdc_admet` | Therapeutics Data Commons ADMET benchmark group | G ADMET | open | manual | per-dataset (see TDC documentation) |
| `depmap_crispr` | DepMap CRISPR gene effect (latest public release) | E Targets | open | manual | see DepMap release terms (public releases are typically CC BY 4.0) |
| `replogle_perturbseq` | Replogle et al. (2022) genome-scale Perturb-seq, processed | H Experiments, D Causal | open | manual | see figshare record |
| `qm9` | QM9 small-molecule quantum chemistry benchmark | I Quantum | open | manual | see original figshare record (Ramakrishnan et al. 2014) |
| `biomodels` | BioModels curated mechanistic models (SBML) | J Digital twins | open | api | CC0 1.0 (curated models) |
| `clinicaltrials_gov` | ClinicalTrials.gov registry (API v2) | N Clinical, M Literature | open | api | public domain (U.S. NLM); see ClinicalTrials.gov terms |
| `openfda_faers` | FDA adverse event reports (openFDA) | G ADMET, N Clinical | open | api | CC0 / public domain (openFDA) |
| `europe_pmc` | Europe PMC literature search and open-access full text | M Literature | open | api | per article (open-access subset licenses vary) |
| `curated_metagenomic` | curatedMetagenomicData human microbiome profiles | P Microbiome | open | manual | Artistic-2.0 (package); per-study data terms |
| `drugbank` | DrugBank full database | F Molecules, G ADMET | registration | manual | DrugBank license agreement |
| `gtex_protected` | GTEx protected data (genotypes, raw reads) via dbGaP phs000424 | C Genomics, N Clinical | controlled | manual | dbGaP data use certification |
| `tcga_controlled` | TCGA controlled-access data via GDC | N Clinical, Q Resistance | controlled | manual | dbGaP data use certification |
| `uk_biobank` | UK Biobank | B AGE-X, C Genomics, N Clinical | controlled | manual | UK Biobank material transfer and access agreement |

## Attribution

Each source's citation is in the manifest (`attribution`) and copied into the lock file. Cite them in any publication that uses the data. HAGR asks users to contact its maintainers before retrieving large amounts of data. The fetcher makes one request at a time.
