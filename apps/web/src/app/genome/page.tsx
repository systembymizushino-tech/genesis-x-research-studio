import Link from "next/link";

import { RecordClaim, ShowOnGenome } from "@/components/GenomeActions";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { AgingTick, GenomeChrom, GenomeGene, GenomeTerm, SceneSpec } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel } from "@/components/ui";
import {
  type AgexGenes,
  type AgingAnnotation,
  api,
  type ChromosomeRow,
  type EnrichmentCollection,
  type GeneDetail,
  type GeneRow,
  type GenomicsStatus,
  snapshotPaths,
  type StableGene,
} from "@/lib/api";
import { when } from "@/lib/format";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const fmt = new Intl.NumberFormat("en-IN");
const coord = new Intl.NumberFormat("en-US"); // genome coordinates use thousands grouping
const mb = (bp: number) => `${(bp / 1e6).toFixed(bp >= 1e7 ? 1 : 2)} Mb`;
const sci = (v: number) => (v >= 0.001 ? v.toFixed(3) : v.toExponential(1));

const COLLECTIONS: { key: GenomeTerm["collection"]; title: string; draw: number; show: number }[] = [
  { key: "go_bp", title: "GO biological processes", draw: 6, show: 8 },
  { key: "reactome", title: "Reactome pathways", draw: 4, show: 6 },
  { key: "genage", title: "GenAge ageing genes", draw: 1, show: 1 },
  { key: "cellage", title: "CellAge senescence genes", draw: 1, show: 1 },
];

const SOURCE_NAMES: Record<string, string> = {
  gencode_mouse: "GENCODE M39 mouse genes",
  gencode_human: "GENCODE v50 human genes",
  orthologs: "MGI mouse–human orthologs",
  go_terms: "Gene Ontology terms",
  go_mouse: "GO annotations, mouse",
  go_human: "GO annotations, human",
  reactome_pathways: "Reactome pathways",
  reactome_hierarchy: "Reactome hierarchy",
  reactome_genes: "Reactome gene mappings",
  genage_human: "GenAge human",
  genage_models: "GenAge model organisms",
  cellage: "CellAge",
  cellage_signatures: "CellAge signatures",
};

function agingText(a: AgingAnnotation) {
  return `${a.source}: ${a.detail}${a.via ? ` (via ${a.via})` : ""}`;
}

function toGene(row: GeneRow, id: string, extra: Partial<GenomeGene> = {}): GenomeGene {
  return {
    id, symbol: row.symbol, chrom: row.chrom, start: row.start, end: row.end, strand: row.strand, biotype: row.biotype, geneId: row.gene_id, xref: row.xref,
    orthologs: [], aging: [], pathways: [], processes: [], ...extra,
  };
}

function stableToGene(g: StableGene, nFolds: number): GenomeGene | null {
  if (!g.locus?.chrom) return null;
  return toGene(g.locus, `gene-${g.symbol}`, {
    symbol: g.symbol,
    folds: g.selected_folds,
    nFolds,
    rank: g.mean_selection_rank,
    orthologs: (g.orthologs ?? []).map((o) => o.symbol),
    aging: (g.aging ?? []).map(agingText),
    pathways: (g.pathways ?? []).map((p) => p.name),
    processes: (g.processes ?? []).map((p) => p.name),
  });
}

function selectionText(s: { available: boolean; selected_folds?: number; n_folds?: number; mean_selection_rank?: number | null } | null) {
  if (!s?.available) return "no gene-stability run yet";
  if (!s.selected_folds) return `not selected in any of the ${s.n_folds} folds`;
  return `chosen in ${s.selected_folds} of ${s.n_folds} folds, mean rank ${s.mean_selection_rank?.toFixed(1)}`;
}

const TESTED: Record<string, string> = { go_bp: "processes", reactome: "pathways" };

function GeneSearch({ value }: { value: string }) {
  return (
    <form className="gene-search" action="/genome" method="get" role="search">
      <label htmlFor="gene">Look up a mouse gene</label>
      <div>
        <input id="gene" name="gene" defaultValue={value} placeholder="Symbol or Ensembl ID, e.g. Cdkn2a" autoComplete="off" spellCheck={false} />
        <button type="submit" className="btn">Look up</button>
      </div>
    </form>
  );
}

function Key() {
  return (
    <ul className="genome-key" aria-label="How to read the genome map">
      <li><i className="gk gk-band" />Brighter bands: more protein-coding genes per 2 Mb</li>
      <li><i className="gk gk-agex" />Amber rings: genes AGE-X chose in every fold</li>
      <li><i className="gk gk-genage" />Pink ticks: GenAge ageing genes</li>
      <li><i className="gk gk-cellage" />Violet ticks: CellAge senescence genes</li>
      <li><i className="gk gk-term" />Nodes below: annotations the genes share; wireframe means not significant</li>
    </ul>
  );
}

export default async function GenomePage({ searchParams }: { searchParams: Promise<{ gene?: string }> }) {
  const { gene: rawQuery } = await searchParams;
  const query = (rawQuery ?? "").trim().slice(0, 60);
  const status = await api<GenomicsStatus>("/genomics/status");
  if (!status.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Genome map" lede="The genome reference comes from the platform API, which isn't answering.">
          <ApiError code={status.code} message={status.message} />
        </Hero>
      </>
    );
  }
  if (!status.data.available) {
    return (
      <>
        <Projection
          spec={{ scene: "nosignal", callouts: [{ id: "index", value: "No index", label: "genome reference not built yet", anchor: [-1.9, 0.5, 0], side: "left", tone: "ghost" }] }}
        />
        <Hero title="Genome map" lede="The genome reference index hasn't been built on this machine yet. It is made from the tier 1 reference downloads: GENCODE, MGI orthologs, Gene Ontology, Reactome, GenAge and CellAge.">
          <div className="steps">
            <p>Run these from WSL, in the project folder:</p>
            <pre>{"genesis-x data fetch --tier 1 --register\ngenesis-x run genomics.build_reference_index\ngenesis-x run genomics.enrichment"}</pre>
          </div>
        </Hero>
      </>
    );
  }

  const [chromosomes, agex, aging, lookup] = await Promise.all([
    api<{ items: ChromosomeRow[] }>("/genomics/chromosomes?species=mouse&bin_mb=2"),
    api<AgexGenes>("/genomics/agex-genes?details=true"),
    api<{ items: (GeneRow & { sources: string[] })[] }>("/genomics/aging-genes?species=mouse"),
    query ? api<GeneDetail>(`/genomics/genes/${encodeURIComponent(query)}`) : Promise.resolve(null),
  ]);
  // A hosted read-only snapshot holds gene records only for the genes it was captured with.
  const outsideSnapshot = Boolean(lookup && !lookup.ok && lookup.code === "not_in_snapshot");
  const snapshotGenes = outsideSnapshot
    ? snapshotPaths("/genomics/genes/").map((k) => decodeURIComponent(k.slice("/genomics/genes/".length))).sort((a, b) => a.localeCompare(b))
    : [];
  const suggestions = query && lookup && !lookup.ok && !outsideSnapshot ? await api<{ items: GeneRow[] }>(`/genomics/genes?q=${encodeURIComponent(query)}&limit=8`) : null;
  const selection = lookup?.ok
    ? await api<{ available: boolean; selected_folds?: number; n_folds?: number; mean_selection_rank?: number | null }>(`/genomics/agex-genes/${encodeURIComponent(lookup.data.symbol)}`)
    : null;

  const stable = agex.ok && agex.data.available ? agex.data : null;
  const nFolds = stable?.n_folds ?? 0;
  const stableGenes = stable?.genes ?? [];
  const genes = stableGenes.map((g) => stableToGene(g, nFolds)).filter((g): g is GenomeGene => g !== null);
  const unplaced = stableGenes.filter((g) => !g.locus?.chrom).map((g) => g.symbol);
  const bySymbol = new Map(stableGenes.map((g) => [g.symbol.toUpperCase(), g.symbol]));
  const enrichment = stable?.enrichment ?? null;
  const collections = new Map<string, EnrichmentCollection>((enrichment?.collections ?? []).map((c) => [c.collection, c]));

  const toTerm = (key: GenomeTerm["collection"], r: EnrichmentCollection["results"][number]): GenomeTerm => ({
    id: `term-${key}-${r.id}`, collection: key, setId: r.id, name: r.name, overlap: r.overlap, setSize: r.set_size, expected: r.expected, fold: r.fold_enrichment,
    p: r.p_value, q: r.q_value, genes: r.genes.map((s) => bySymbol.get(s) ?? s),
  });
  const terms = COLLECTIONS.flatMap(({ key, draw }) => (collections.get(key)?.results ?? []).filter((r) => r.overlap > 0).slice(0, draw).map((r) => toTerm(key, r)));
  const significant = (enrichment?.collections ?? []).reduce((n, c) => n + c.results.filter((r) => r.q_value < 0.05).length, 0);

  const agingItems = aging.ok ? aging.data.items : [];
  const ticks: AgingTick[] = agingItems
    .filter((g) => g.chrom !== "M")
    .map((g) => [g.chrom, g.start, g.symbol, (g.sources.some((s) => s.startsWith("GenAge")) ? 1 : 0) | (g.sources.some((s) => s.startsWith("CellAge")) ? 2 : 0)]);

  const chromRows = chromosomes.ok ? chromosomes.data.items.filter((c) => c.chrom !== "M") : [];
  const chroms: GenomeChrom[] = chromRows.map((c) => ({
    chrom: c.chrom, span: c.span, genes: c.genes, coding: c.protein_coding, binSize: c.bin_size, density: c.density,
    agex: genes.filter((g) => g.chrom === c.chrom).length,
    aging: ticks.filter((t) => t[0] === c.chrom).length,
  }));
  const coding = chroms.reduce((n, c) => n + c.coding, 0);

  const detail = lookup?.ok ? lookup.data : null;
  const inStable = detail ? stableGenes.find((g) => g.symbol.toUpperCase() === detail.symbol.toUpperCase()) : undefined;
  const foundId = detail ? (inStable ? `gene-${inStable.symbol}` : `found-${detail.symbol}`) : null;
  const found: GenomeGene | null = detail && foundId
    ? toGene(detail, foundId, {
        orthologs: detail.orthologs.map((o) => o.symbol),
        aging: detail.aging.map(agingText),
        pathways: detail.pathways.map((p) => p.name),
        processes: (detail.go.biological_process ?? []).map((t) => t.name),
        ...(selection?.ok && selection.data.selected_folds
          ? { folds: selection.data.selected_folds, nFolds: selection.data.n_folds, rank: selection.data.mean_selection_rank ?? undefined }
          : {}),
      })
    : null;

  const readings = [
    { value: fmt.format(coding), label: `protein-coding genes on ${chroms.length} chromosomes` },
    { value: stable ? String(genes.length + unplaced.length) : "—", label: stable ? `genes AGE-X chose in all ${nFolds} folds` : "no gene-stability run yet" },
    { value: enrichment ? String(significant) : "—", label: enrichment ? "annotations at FDR below 0.05" : "enrichment not run yet" },
    { value: fmt.format(ticks.length), label: "ageing-annotated genes placed" },
  ];
  const spec: SceneSpec = {
    scene: "genome",
    chromosomes: chroms,
    genes,
    terms,
    aging: ticks,
    found,
    context: { runId: stable?.run_id ?? null, enrichmentRun: enrichment?.run_id ?? null, cellType: stable?.cell_type ?? null, universe: enrichment?.universe_size ?? 0, nFolds },
    // The karyotype fills the whole projection area, so the readings sit in the page title instead of on callouts.
    callouts: [],
  };

  const go = collections.get("go_bp");
  const verdict = !enrichment
    ? null
    : significant
      ? `${significant} annotation${significant === 1 ? "" : "s"} reach a false discovery rate below 0.05.`
      : `No GO process or Reactome pathway reaches a false discovery rate below 0.05: with ${fmt.format(go?.sets_tested ?? 0)} GO processes tested, overlaps of two or three genes are expected by chance.`;

  return (
    <>
      <Projection spec={spec} />
      <Hero
        title="Genome map"
        lede="Every mouse chromosome from GENCODE M39, drawn to scale. Amber rings mark the genes AGE-X relies on; the nodes beneath are annotations those genes share."
        readings={readings}
        showReadings
      >
        <GeneSearch value={query} />
        <Key />
      </Hero>

      <div className="stack">
        {query ? (
          <Panel
            id="gene"
            title={detail ? `${detail.symbol}` : outsideSnapshot ? `"${query}" isn't in this snapshot` : `No gene called "${query}"`}
            caption={
              detail
                ? `${detail.biotype.replaceAll("_", " ")} on chromosome ${detail.chrom}, ${mb(detail.start)}`
                : outsideSnapshot
                  ? "This read-only copy can look up only the genes it was captured with. The dashboard on your own computer looks up any mouse gene."
                  : "Nothing in the mouse reference matches that symbol or ID exactly"
            }
            action={detail && foundId && detail.chrom !== "M" ? <ShowOnGenome id={foundId} /> : null}
          >
            {detail ? (
              <div className="gene-record">
                <dl className="facts">
                  <div><dt>Location</dt><dd>chr{detail.chrom}:{coord.format(detail.start)}-{coord.format(detail.end)} ({detail.strand})</dd></div>
                  <div><dt>Ensembl</dt><dd className="mono">{detail.gene_id}</dd></div>
                  {detail.xref ? <div><dt>MGI</dt><dd className="mono">{detail.xref}</dd></div> : null}
                  <div><dt>Human ortholog</dt><dd>{detail.orthologs.map((o) => `${o.symbol}${o.xref ? ` (${o.xref})` : ""}`).join(", ") || "none in MGI"}</dd></div>
                  <div><dt>AGE-X selection</dt><dd>{selectionText(selection?.ok ? selection.data : null)}</dd></div>
                </dl>
                <div className="gene-lists">
                  <section>
                    <h3>Ageing annotations</h3>
                    {detail.aging.length ? <ul>{detail.aging.map((a, i) => <li key={i}>{agingText(a)}</li>)}</ul> : <p className="muted">No GenAge or CellAge entry for this gene or its human ortholog.</p>}
                  </section>
                  <section>
                    <h3>Reactome pathways</h3>
                    {detail.pathways.length ? <ul>{detail.pathways.slice(0, 12).map((p) => <li key={p.id}>{p.name} <span className="id">{p.id}</span></li>)}</ul> : <p className="muted">None mapped.</p>}
                  </section>
                  <section>
                    <h3>GO biological processes</h3>
                    {detail.go.biological_process?.length ? <ul>{detail.go.biological_process.slice(0, 14).map((t) => <li key={t.id}>{t.name} <span className="id">{t.id}</span></li>)}</ul> : <p className="muted">None annotated.</p>}
                  </section>
                </div>
              </div>
            ) : outsideSnapshot ? (
              <p className="gene-links">
                {snapshotGenes.map((g, i) => (
                  <span key={g}>
                    {i ? ", " : ""}
                    <Link href={`/genome?gene=${encodeURIComponent(g)}#gene`}>{g}</Link>
                  </span>
                ))}
              </p>
            ) : suggestions?.ok && suggestions.data.items.length ? (
              <p>
                Did you mean{" "}
                {suggestions.data.items.map((s, i) => (
                  <span key={s.gene_id}>
                    {i ? ", " : ""}
                    <Link href={`/genome?gene=${encodeURIComponent(s.symbol)}#gene`}>{s.symbol}</Link>
                  </span>
                ))}
                ?
              </p>
            ) : (
              <Empty>Try the official MGI symbol (for example Cdkn2a) or an Ensembl ID (ENSMUSG…). Aliases are not resolved yet.</Empty>
            )}
          </Panel>
        ) : null}

        <Panel
          id="stable"
          title="Genes AGE-X chose in every fold"
          caption={stable ? `Gene-stability run ${stable.run_id}, ${stable.cell_type ?? "all"} cells. Hover a row to find it on the genome.` : "Run aging.gene_stability_audit to see which genes the classifier relies on."}
        >
          {!stable ? (
            <Empty>{agex.ok ? agex.data.message : agex.message}</Empty>
          ) : (
            <>
              <table>
                <thead><tr><th>Gene</th><th>Location</th><th>Biotype</th><th>Folds</th><th>Mean rank</th><th>Human ortholog</th><th>Ageing annotation</th></tr></thead>
                <tbody>
                  {stableGenes.map((g) => (
                    <HighlightOnHover key={g.symbol} id={`gene-${g.symbol}`}>
                      <td><Link href={`/genome?gene=${encodeURIComponent(g.symbol)}#gene`}><strong>{g.symbol}</strong></Link></td>
                      <td className="mono">{g.locus?.chrom ? `chr${g.locus.chrom}: ${mb(g.locus.start)}` : "not in GENCODE M39"}</td>
                      <td className="muted">{g.locus?.chrom ? g.locus.biotype.replaceAll("_", " ") : "—"}</td>
                      <td>{g.selected_folds}/{nFolds}</td>
                      <td>{g.mean_selection_rank.toFixed(1)}</td>
                      <td>{g.orthologs?.map((o) => o.symbol).join(", ") || "—"}</td>
                      <td className="muted">{g.aging?.length ? [...new Set(g.aging.map((a) => a.source))].join(", ") : "—"}</td>
                    </HighlightOnHover>
                  ))}
                </tbody>
              </table>
              {unplaced.length ? <p className="muted note">{unplaced.join(" and ")} {unplaced.length === 1 ? "is" : "are"} measured in the dataset but not annotated in GENCODE M39, so {unplaced.length === 1 ? "it isn't" : "they aren't"} drawn.</p> : null}
            </>
          )}
        </Panel>

        <Panel
          id="enrichment"
          title="What these genes share"
          caption={
            enrichment
              ? `Hypergeometric over-representation with Benjamini–Hochberg correction, run ${enrichment.run_id}. Background: the ${fmt.format(enrichment.universe_size)} genes detected in the analysed cells.`
              : "Run genomics.enrichment after the gene-stability audit."
          }
        >
          {!enrichment ? (
            <Empty>No enrichment run yet. Run genesis-x run genomics.enrichment from WSL.</Empty>
          ) : (
            <>
              <p className={`verdict ${significant ? "verdict-yes" : "verdict-no"}`}>{verdict}</p>
              {COLLECTIONS.map(({ key, title, show }) => {
                const c = collections.get(key);
                if (!c) return null;
                const rows = c.results.filter((r) => r.overlap > 0).slice(0, show);
                return (
                  <section key={key} className="enrich-block">
                    <h3>{title}</h3>
                    <p className="muted enrich-meta">
                      {TESTED[key]
                        ? `${fmt.format(c.sets_tested)} ${TESTED[key]} tested; ${c.hits_annotated} of the ${stableGenes.length} genes have at least one`
                        : `One curated list, tested against all ${fmt.format(c.universe_annotated)} detected genes`}
                    </p>
                    {rows.length ? (
                      <table>
                        <thead><tr><th>Annotation</th><th>Overlap</th><th>Expected</th><th>Fold</th><th>p</th><th>q (FDR)</th><th>Genes</th><th /></tr></thead>
                        <tbody>
                          {rows.map((r) => (
                            <HighlightOnHover key={r.id} id={`term-${key}-${r.id}`}>
                              <td>{r.name}<span className="id">{r.id}</span></td>
                              <td>{r.overlap} of {r.set_size}</td>
                              <td>{r.expected.toFixed(2)}</td>
                              <td>{r.fold_enrichment ? `${r.fold_enrichment.toFixed(1)}×` : "—"}</td>
                              <td>{sci(r.p_value)}</td>
                              <td className={r.q_value < 0.05 ? "q-yes" : "q-no"}>{sci(r.q_value)}</td>
                              <td>{r.genes.map((s) => bySymbol.get(s) ?? s).join(", ")}</td>
                              <td><RecordClaim reference={`${enrichment.run_id}|${key}|${r.id}`} /></td>
                            </HighlightOnHover>
                          ))}
                        </tbody>
                      </table>
                    ) : (
                      <p className="muted">None of the genes fall in this collection.</p>
                    )}
                  </section>
                );
              })}
              <ul className="limits">
                {enrichment.limitations.map((l) => <li key={l}>{l}</li>)}
              </ul>
            </>
          )}
        </Panel>

        <Panel title="Reference index" caption={`Built ${when(status.data.built_at)} by run ${status.data.run_id}; every source is a checksum-verified registered dataset version`}>
          <table>
            <thead><tr><th>Source</th><th>Dataset version</th><th>Rows</th><th>SHA-256</th></tr></thead>
            <tbody>
              {Object.entries(status.data.sources ?? {}).map(([key, s]) => (
                <tr key={key}>
                  <td>{SOURCE_NAMES[key] ?? key}<span className="id">{s.dataset}</span></td>
                  <td className="mono">{s.version}</td>
                  <td>{fmt.format(status.data.counts?.[key] ?? 0)}</td>
                  <td className="mono">{s.sha256 ? `${s.sha256.slice(0, 12)}…` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {status.data.skipped?.length ? <p className="muted note">Not registered, so not in the index: {status.data.skipped.join(", ")}.</p> : null}
        </Panel>
      </div>
    </>
  );
}
