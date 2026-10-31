import { type Chapter, Journey } from "@/components/Journey";
import { Projection } from "@/components/holo/Projection";
import { ApiError, Hero, Panel, Status } from "@/components/ui";
import { api, type Dataset, type Registry, type RunDetail, type RunReport } from "@/lib/api";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const fmt = new Intl.NumberFormat("en-IN");

function statusWords(status: string | undefined) {
  return status ? status.replaceAll("_", " ") : "unknown";
}

const SHORT_STATUS: Record<string, string> = { partially_implemented: "Partly built", planned: "Planned", validated_for_scope: "Validated", experimental: "Experimental", existing_verified: "Verified" };

function shortStatus(status: string | undefined) {
  return status ? SHORT_STATUS[status] ?? statusWords(status) : "Unknown";
}

async function latestRun(workflow: string) {
  const runs = await api<{ items: RunDetail[] }>(`/workflows/runs?workflow_id=${encodeURIComponent(workflow)}&state=succeeded&limit=1`);
  return runs.ok ? runs.data.items[0] ?? null : null;
}

const GLOSSARY: [string, string][] = [
  ["DNA", "Two strands of nucleotides (A, T, G, C) wound into a double helix; A pairs with T and G with C."],
  ["Gene", "A stretch of DNA that is transcribed into RNA. Protein-coding genes are made of exons, kept in the mRNA, and introns, spliced out."],
  ["Chromosome", "One very long DNA molecule packed with proteins. Mice have 20 pairs, humans 23."],
  ["Nucleosome", "About 147 base pairs of DNA wrapped around a core of eight histone proteins: the first level of packing."],
  ["mRNA", "Messenger RNA: the copy of a gene that leaves the nucleus and is read by ribosomes. RNA uses U instead of T."],
  ["Codon", "Three consecutive mRNA bases. 61 of the 64 codons specify an amino acid; three mean stop."],
  ["tRNA", "Transfer RNA: an L-shaped adaptor whose anticodon pairs with a codon and which carries the matching amino acid."],
  ["rRNA", "Ribosomal RNA: the core of the ribosome. It holds the mRNA in place and catalyses the bond between amino acids."],
  ["Ribosome", "The protein factory: a small and a large subunit, each made of rRNA and proteins, with A, P and E sites for tRNAs."],
  ["Protein", "A chain of amino acids folded into a 3D shape of helices, sheets and loops; the shape determines what it does."],
];

export default async function BiologyPage() {
  const [registry, datasets, trainRun, stabilityRun] = await Promise.all([
    api<Registry>("/system/modules"),
    api<{ items: Dataset[] }>("/datasets"),
    latestRun("aging.train_stage_classifier"),
    latestRun("aging.gene_stability_audit"),
  ]);
  if (!registry.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="From gene to protein" lede="This tour draws its numbers from the platform API, which isn't answering.">
          <ApiError code={registry.code} message={registry.message} />
        </Hero>
      </>
    );
  }

  const domain = (id: string) => registry.data.domains.find((d) => d.id === id);
  const names = new Set(datasets.ok ? datasets.data.items.map((d) => d.name) : []);
  const train = trainRun ? await api<RunDetail>(`/workflows/runs/${trainRun.id}`) : null;
  const qc = (train?.ok ? train.data.outputs?.steps : undefined) as { quality_control?: { dataset?: { description?: { n_observations?: number; n_variables?: number } } } } | undefined;
  const described = qc?.quality_control?.dataset?.description;
  const stabilityReport = stabilityRun ? await api<RunReport>(`/reports/runs/${stabilityRun.id}`) : null;
  const stability = (stabilityReport?.ok ? stabilityReport.data.results.find((r) => r.result_type === "age_x_gene_stability_audit")?.summary : undefined) as
    | { n_folds?: number; genes_selected_in_every_fold?: number; features_selected_per_fold?: number; unique_genes_selected?: number }
    | undefined;

  const cells = described?.n_observations ? fmt.format(described.n_observations) : "—";
  const genes = described?.n_variables ? fmt.format(described.n_variables) : "—";
  const every = stability?.genes_selected_in_every_fold !== undefined ? String(stability.genes_selected_in_every_fold) : "—";
  const folds = stability?.n_folds ?? 9;
  const perFold = stability?.features_selected_per_fold ?? 500;
  const gencode = names.has("gencode_mouse_m39");

  const chapters: Chapter[] = [
    {
      id: "cell",
      title: "Inside a cell",
      body: "Every instruction starts in the nucleus, where the cell keeps its DNA. Ribosomes in the cytoplasm and on the endoplasmic reticulum build proteins, and mitochondria supply the energy.",
      platform: `AGE-X works one cell at a time: each of the ${cells} liver cells in its dataset was sequenced on its own.`,
      readings: [
        { value: cells, label: "liver cells profiled" },
        { value: "9", label: "mice in three age groups" },
      ],
    },
    {
      id: "chromosome",
      title: "Chromosomes",
      body: "DNA wraps around histone proteins into nucleosomes and coils further into chromosomes. Before a cell divides, each chromosome is copied into two sister chromatids joined at the centromere. A mouse cell has 20 pairs: 19 pairs of autosomes plus the sex chromosomes.",
      platform: gencode
        ? "GENCODE M39, registered in the dataset registry, gives the chromosome position of every mouse gene."
        : "GENCODE M39 (tier 1 of the dataset manifest) maps every mouse gene to its chromosome position. It is not registered yet.",
      readings: [
        { value: "20 pairs", label: "chromosomes in a mouse cell" },
        { value: gencode ? "Registered" : "Not yet", label: "GENCODE M39 gene map" },
      ],
    },
    {
      id: "dna",
      title: "DNA and genes",
      body: "Two strands wind into a double helix, held together by base pairs: A with T and G with C. A gene is a stretch of DNA that is copied into RNA. Its promoter marks where copying starts; exons are kept and introns are spliced out.",
      bases: ["A", "T", "G", "C"],
      platform: `AGE-X's liver dataset measures ${genes} gene features. Each validation fold keeps the ${perFold} most informative; ${every} genes were chosen in all ${folds} folds.`,
      readings: [
        { value: genes, label: "gene features measured" },
        { value: every, label: `genes chosen in all ${folds} folds` },
      ],
    },
    {
      id: "transcription",
      title: "Transcription: DNA to mRNA",
      body: "RNA polymerase II opens the helix at a gene and copies the template strand into messenger RNA, using U where DNA has T. The transcript gets a 5′ cap and a poly-A tail, is spliced, and leaves the nucleus through a pore.",
      bases: ["A", "U", "G", "C"],
      platform: "This is the layer AGE-X reads: Smart-seq2 sequencing counts each gene's mRNA in every cell, and the model learns age-stage patterns from those counts.",
      readings: [
        { value: "mRNA", label: "what AGE-X measures" },
        { value: shortStatus(domain("B")?.status), label: "AGE-X status" },
      ],
    },
    {
      id: "translation",
      title: "Translation: ribosomes, rRNA and tRNA",
      body: "A ribosome, built from ribosomal RNA and proteins, reads the mRNA three bases at a time. A transfer RNA whose anticodon matches each codon delivers one amino acid, and the rRNA joins it to the growing chain as tRNAs move through the A, P and E sites.",
      platform: "Nothing in GENESIS-X measures translation directly yet. Protein-level data from the Human Protein Atlas is in tier 2 of the dataset manifest.",
      readings: [
        { value: "61", label: "codons for amino acids" },
        { value: "20", label: "standard amino acids" },
      ],
    },
    {
      id: "protein",
      title: "Protein folding",
      body: "The finished chain folds into a three-dimensional shape: alpha helices and beta sheets packed together, joined by loops. The fold creates pockets such as an active site, which decide what the protein does.",
      platform: `Protein structures (domain F2) are ${statusWords(domain("F2")?.status)} and target discovery (domain E) is ${statusWords(domain("E")?.status)}. Open Targets associations are in tier 2 of the dataset manifest.`,
      readings: [
        { value: shortStatus(domain("F2")?.status), label: "protein structure module" },
        { value: shortStatus(domain("E")?.status), label: "target discovery module" },
      ],
    },
  ];

  const layers = [
    { layer: "DNA and genes", module: domain("C"), data: gencode ? "GENCODE M39 (registered)" : "GENCODE M39 (tier 1, not registered)" },
    { layer: "mRNA in single cells", module: domain("B"), data: names.has("tms_liver_smartseq2") ? "Tabula Muris Senis liver (registered)" : "Tabula Muris Senis liver" },
    { layer: "Proteins and structures", module: domain("F2"), data: "Human Protein Atlas (tier 2), AlphaFold (tier 3)" },
    { layer: "Drug targets", module: domain("E"), data: "Open Targets (tier 2)" },
  ];

  return (
    <>
      <Hero title="From gene to protein" lede="A guided projection of how a cell turns a gene into a working protein. Shapes are schematic and not to scale.">
        <Journey chapters={chapters} />
      </Hero>
      <div className="stack">
        <div className="grid-2">
          <Panel title="Where GENESIS-X works on this" caption="Which module covers each layer, and the data behind it">
            <table>
              <thead><tr><th>Layer</th><th>Module</th><th>Status</th><th>Data</th></tr></thead>
              <tbody>
                {layers.map((l) => (
                  <tr key={l.layer}>
                    <td>{l.layer}</td>
                    <td>{l.module ? `${l.module.id} ${l.module.name}` : "—"}</td>
                    <td>{l.module ? <Status value={l.module.status} /> : null}</td>
                    <td className="muted">{l.data}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <Panel title="Glossary">
            <table>
              <tbody>
                {GLOSSARY.map(([term, meaning]) => (
                  <tr key={term}><td><strong>{term}</strong></td><td className="muted">{meaning}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>
    </>
  );
}
