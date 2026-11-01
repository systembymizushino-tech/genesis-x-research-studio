"""Miniature, clearly synthetic reference files in the real formats (GENCODE GTF, MGI report, GO OBO and GAF, Reactome, GenAge).

Used by the module's tests and its example workflow, so the index and enrichment can be exercised
offline. Ten genes on chromosomes 1, 2 and X; a GO term planted on Gene0-Gene9, matching the age signal
planted in the synthetic liver dataset (Gene0-Gene5).
"""
from __future__ import annotations

import gzip
import zipfile
from pathlib import Path

# Gene0-Gene9 on the mouse genome; the synthetic liver plants an age signal in Gene0-Gene5.
MOUSE_GENES = [("1", 1_000_000 + i * 3_000_000, f"Gene{i}", "protein_coding") for i in range(6)] + [
    ("2", 2_000_000, "Gene6", "protein_coding"), ("2", 9_000_000, "Gene7", "lncRNA"), ("X", 5_000_000, "Gene8", "protein_coding"), ("X", 7_000_000, "Gene9", "protein_coding"),
]


def write_reference(root: Path) -> dict[str, Path]:
    ref = root / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    gtf = ref / "mouse.gtf.gz"
    with gzip.open(gtf, "wt") as f:
        f.write("##description: synthetic\n")
        for i, (chrom, start, name, biotype) in enumerate(MOUSE_GENES):
            attrs = f'gene_id "ENSMUSG{i:011d}.1"; gene_type "{biotype}"; gene_name "{name}"; mgi_id "MGI:{i}";'
            f.write(f"chr{chrom}\tHAVANA\tgene\t{start}\t{start + 5000}\t.\t+\t.\t{attrs}\n")
            f.write(f"chr{chrom}\tHAVANA\ttranscript\t{start}\t{start + 5000}\t.\t+\t.\t{attrs}\n")
    human = ref / "human.gtf.gz"
    with gzip.open(human, "wt") as f:
        f.write(f'chr7\tHAVANA\tgene\t100\t900\t.\t-\t.\tgene_id "ENSG00000000001.3"; gene_type "protein_coding"; gene_name "GENE1"; hgnc_id "HGNC:1";\n')
    mgi = ref / "orthologs.rpt"
    mgi.write_text(
        "DB Class Key\tCommon Organism Name\tNCBI Taxon ID\tSymbol\tEntrezGene ID\tMouse MGI ID\tHGNC ID\n"
        "100\tmouse, laboratory\t10090\tGene1\t11\tMGI:1\t\n100\thuman\t9606\tGENE1\t21\t\tHGNC:1\n"
    )
    obo = ref / "go.obo"
    obo.write_text(
        "format-version: 1.2\n\n[Term]\nid: GO:0000001\nname: planted age process\nnamespace: biological_process\n\n"
        "[Term]\nid: GO:0000002\nname: unrelated process\nnamespace: biological_process\n\n"
        "[Term]\nid: GO:0000003\nname: retired process\nnamespace: biological_process\nis_obsolete: true\n\n[Typedef]\nid: part_of\n"
    )
    gaf = ref / "mouse.gaf.gz"
    with gzip.open(gaf, "wt") as f:
        f.write("!gaf-version: 2.2\n")
        for g in range(10):  # planted term: the six signal genes plus four others
            f.write(f"MGI\tMGI:{g}\tGene{g}\tinvolved_in\tGO:0000001\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
        for g in range(10, 40):
            f.write(f"MGI\tMGI:{g}\tGene{g}\tinvolved_in\tGO:0000002\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
        f.write("MGI\tMGI:7\tGene7\tNOT|involved_in\tGO:0000002\tPMID:1\tIDA\t\tP\t\t\tprotein\ttaxon:10090\t20260101\tMGI\t\t\n")
    pathways = ref / "pathways.txt"
    pathways.write_text("R-MMU-1\tPlanted pathway\tMus musculus\nR-BTA-9\tCow pathway\tBos taurus\n")
    hierarchy = ref / "hierarchy.txt"
    hierarchy.write_text("R-MMU-0\tR-MMU-1\n")
    ens = ref / "ensembl2reactome.txt"
    ens.write_text("".join(f"ENSMUSG{i:011d}\tR-MMU-1\turl\tPlanted pathway\tIEA\tMus musculus\n" for i in range(3)) + "ENSG00000000001\tR-HSA-1\turl\tX\tTAS\tHomo sapiens\n")
    genage = ref / "genage_human.zip"
    with zipfile.ZipFile(genage, "w") as z:
        z.writestr("genage_human.csv", "GenAge ID,symbol,name,entrez gene id,uniprot,why\n1,GENE1,gene one,21,X,mammal\n")
    models = ref / "genage_models.zip"
    with zipfile.ZipFile(models, "w") as z:
        z.writestr("genage_models.csv", "GenAge ID,symbol,name,organism,entrez gene id,avg lifespan change (max obsv),lifespan effect,longevity influence\n"
                   "1,Gene8,eight,Mus musculus,8,10,Increase,Pro-Longevity\n2,daf-2,worm,Caenorhabditis elegans,9,,Increase,Anti-Longevity\n")
    return {"gencode_mouse": gtf, "gencode_human": human, "orthologs": mgi, "go_terms": obo, "go_mouse": gaf, "reactome_pathways": pathways,
            "reactome_hierarchy": hierarchy, "reactome_genes": ens, "genage_human": genage, "genage_models": models}


# Registered dataset names the index build looks for (datasets/manifest.yaml ids), keyed like write_reference's output.
DATASET_NAMES = {"gencode_mouse": "gencode_mouse_m39", "gencode_human": "gencode_human_v50", "orthologs": "mgi_mouse_human_orthologs", "go_terms": "go_basic",
                 "go_mouse": "go_annotations_mouse", "reactome_pathways": "reactome_pathways", "reactome_hierarchy": "reactome_hierarchy",
                 "reactome_genes": "reactome_ensembl", "genage_human": "genage_human", "genage_models": "genage_models"}
