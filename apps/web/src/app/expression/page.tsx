import { Scatter } from "@/components/AgeingCharts";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { NetNode } from "@/components/holo/types";
import { QuerySelect } from "@/components/QuerySwitch";
import { ApiError, Empty, Hero, Panel, when } from "@/components/ui";
import { api } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface DeContext {
  key: string; tissue: string; cell_type: string; n_donors: number; donors_per_stage: Record<string, number>; design: string[]; n_tested: number; prior_df: number | null;
  up: number; down: number; biotypes_significant: Record<string, number>;
}
interface De { available: boolean; message?: string; run_id: string; created_at: string; baseline_stage: string; contrast_stage: string; fdr: number; n_contexts: number; contexts: DeContext[]; skipped: { key: string; reason: string }[]; limitations: string[] }
interface Gene { symbol: string; gene_id: string; log2fc: number; fdr: number; biotype: string }
interface DeOne extends DeContext { top_up: Gene[]; top_down: Gene[]; volcano: [number, number, string, number][] }
interface Enrichment { tested: boolean; reason?: string; n_hits_in_network: number; n_background: number; observed_edges?: number; expected_edges?: number; ratio?: number | null; p?: number; fdr?: number }
interface NetContext { key: string; tissue: string; cell_type: string; n_tested: number; n_hits: number; up: number; down: number; enrichment: Enrichment; components: { size: number; hubs: string[] }[]; n_edges: number }
interface Test { group: string; context: string; overlap: number; hits: number; trait_genes_in_background: number; background: number; expected: number; fold: number | null; p: number; fdr: number; genes: string[] }
interface Nets {
  available: boolean; message?: string; run_id: string; created_at: string; fdr: number; contexts: NetContext[];
  string: { proteins_in_file: number; proteins_mapped: number; min_score: number; edges: number; genes_in_network: number; mapping_coverage: number };
  genetics: { gwas: { rows_read: number; p_max: number; groups: Record<string, { n_genes: number; n_studies: number; traits: Record<string, number>; mouse_orthologs: number }> } | null; longevitymap: { human_genes: number; mouse_orthologs: number } | null; tests: Test[] };
  limitations: string[];
}
interface NetOne extends NetContext {
  subnetwork: { nodes: NetNode[]; edges: { a: string; b: string; score: number }[]; components: { size: number; hubs: string[] }[]; n_edges: number; n_isolated: number };
  annotations: Record<string, { human: string[]; "RNA tissue specificity"?: string; "Secretome location"?: string; "Protein class"?: string; "Subcellular main location"?: string }>;
  tests: Test[];
}

const GROUP_TITLE: Record<string, string> = {
  longevity: "Longevity and lifespan", ageing_rate: "Ageing rate and epigenetic age", frailty: "Frailty", alzheimers: "Alzheimer's disease",
  coronary_artery_disease: "Coronary artery disease", type_2_diabetes: "Type 2 diabetes", osteoporosis: "Osteoporosis", longevitymap: "LongevityMap (curated longevity genetics)",
};

function label(key: string) {
  const [tissue, cell] = key.split("|");
  return `${cell} (${tissue})`;
}

function ratioText(e: Enrichment) {
  return e.tested && e.ratio ? `${e.observed_edges} links, ${e.ratio.toFixed(1)}x random (FDR ${e.fdr?.toPrecision(2)})` : null;
}

export default async function ExpressionPage({ searchParams }: { searchParams: Promise<{ context?: string }> }) {
  const q = await searchParams;
  const [dR, nR] = await Promise.all([api<De>("/genomics/de"), api<Nets>("/genomics/networks")]);
  if (!dR.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Ageing genes" lede="Differential expression comes from the platform API, which isn't answering."><ApiError code={dR.code} message={dR.message} /></Hero>
      </>
    );
  }
  const de = dR.data.available ? dR.data : null;
  const nets = nR.ok && nR.data.available ? nR.data : null;
  if (!de) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Ageing genes" lede="Genes that differ between the oldest and youngest donors, tissue by tissue."><Empty>{dR.data.message}</Empty></Hero>
      </>
    );
  }
  const netBy = new Map((nets?.contexts ?? []).map((c) => [c.key, c]));
  const showcase = [...(nets?.contexts ?? [])].filter((c) => c.enrichment.tested && (c.enrichment.fdr ?? 1) < 0.05 && c.n_hits >= 30).sort((a, b) => (b.enrichment.ratio ?? 0) - (a.enrichment.ratio ?? 0))[0];
  const key = de.contexts.some((c) => c.key === q.context) ? q.context! : showcase?.key ?? de.contexts[0].key;
  const [oneR, netR] = await Promise.all([
    api<DeOne>(`/genomics/de/context?key=${encodeURIComponent(key)}`),
    netBy.has(key) ? api<NetOne>(`/genomics/networks/context?key=${encodeURIComponent(key)}`) : Promise.resolve(null),
  ]);
  const one = oneR.ok ? oneR.data : null;
  const net = netR && netR.ok ? netR.data : null;
  const total = de.contexts.reduce((n, c) => n + c.up + c.down, 0);
  const tested = (nets?.contexts ?? []).filter((c) => c.enrichment.tested);
  const beyond = tested.filter((c) => (c.enrichment.fdr ?? 1) < 0.05).length;
  const genetic = (nets?.genetics.tests ?? []).filter((t) => t.fdr < 0.05);
  const readings = [
    { value: total.toLocaleString("en"), label: `gene changes in ${de.n_contexts} contexts, FDR ${de.fdr}`, tone: "live" as const },
    { value: nets ? `${beyond} of ${tested.length}` : "—", label: "networks beyond random connectivity", tone: "valid" as const },
    { value: nets ? String(genetic.length) : "—", label: nets ? `genetic overlaps at FDR 0.05, of ${nets.genetics.tests.length}` : "no genetics yet", tone: genetic.length ? ("warn" as const) : ("quiet" as const) },
    { value: nets ? `${(100 * nets.string.mapping_coverage).toFixed(1)}%` : "—", label: "STRING proteins mapped to genes", tone: "ghost" as const },
  ];
  const sub = net?.subnetwork;
  const hubs = sub ? [...sub.nodes].sort((a, b) => b.degree - a.degree).slice(0, 10).map((n) => n.id) : [];
  const groups = nets?.genetics.gwas ? Object.entries(nets.genetics.gwas.groups) : [];

  return (
    <>
      <Projection
        spec={{
          scene: "network", title: label(key), nodes: sub?.nodes ?? [], edges: (sub?.edges ?? []).map((e) => [e.a, e.b] as [string, string]), hubs,
          enrichment: net ? ratioText(net.enrichment) : null,
          callouts: leftColumn(readings.map((x, i) => ({ id: `e${i}`, value: x.value, label: x.label, tone: x.tone })), -2.7, 2.0, 1.2),
        }}
      />
      <Hero
        title="Ageing genes"
        lede="Genes that differ between the oldest and youngest mice, with donors as the replicates, in every tissue and cell type with enough animals. The hologram shows the selected context's genes that interact in STRING. Pink genes are higher in old animals, teal ones lower, and larger genes have more partners. Contexts are compared with random genes of the same connectivity, because hub genes link up by chance."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Contexts" caption={`Run ${de.run_id}, ${when(de.created_at)}. Moderated linear model on donor pseudobulk; FDR ${de.fdr}. ${de.skipped.length} contexts were skipped for too few donors at one of the stages.`}>
          <table>
            <thead><tr><th>Context</th><th>Donors ({de.baseline_stage} vs {de.contrast_stage})</th><th>Genes tested</th><th>Up</th><th>Down</th><th>Interaction network</th></tr></thead>
            <tbody>
              {de.contexts.map((c) => {
                const n = netBy.get(c.key);
                return (
                  <HighlightOnHover key={c.key} id={`ctx-${c.key}`}>
                    <td><a href={`/expression?context=${encodeURIComponent(c.key)}#context`} aria-current={c.key === key ? "true" : undefined}>{c.cell_type}</a><span className="id">{c.tissue}</span></td>
                    <td className="num">{c.donors_per_stage[de.baseline_stage] ?? "?"} vs {c.donors_per_stage[de.contrast_stage] ?? "?"}</td>
                    <td className="num">{c.n_tested.toLocaleString("en")}</td>
                    <td className="num">{c.up}</td>
                    <td className="num">{c.down}</td>
                    <td className="muted">{n ? (n.enrichment.tested ? `${n.enrichment.ratio?.toFixed(1)}x random, FDR ${n.enrichment.fdr?.toPrecision(2)}` : n.enrichment.reason) : "fewer hits than the network needs"}</td>
                  </HighlightOnHover>
                );
              })}
            </tbody>
          </table>
        </Panel>

        <Panel id="context" title={label(key)} caption={one ? `${Object.entries(one.donors_per_stage).map(([s, n]) => `${n} donors at ${s}`).join(", ")}; model ${one.design.join(" + ")}; ${one.prior_df ? `${one.prior_df.toFixed(1)} prior degrees of freedom` : ""}.` : undefined}
          action={<QuerySelect path="/expression" param="context" hash="#context" label="Context" current={key} options={de.contexts.map((c) => ({ value: c.key, label: label(c.key) }))} />}>
          {one ? (
            <div className="grid-2">
              <Scatter
                points={one.volcano.map(([fc, lp, sym, sig]) => ({ x: fc, y: lp, color: sig ? (fc > 0 ? "#d55181" : "#1ba6b8") : "#4f6683", lines: [sym, `log2 fold change ${fc}`, `-log10 p ${lp}`, sig ? `FDR < ${de.fdr}` : "not significant"],
                  label: sig && (one.top_up.slice(0, 4).some((g) => g.symbol === sym) || one.top_down.slice(0, 4).some((g) => g.symbol === sym)) ? sym : undefined }))}
                xLabel={`log2 fold change, ${de.contrast_stage} vs ${de.baseline_stage}`} yLabel="-log10 p" vlines={[0]}
                legend={[{ label: "higher in old", color: "#d55181" }, { label: "lower in old", color: "#1ba6b8" }, { label: "not significant", color: "#4f6683" }]}
                caption={`Every significant gene plus a random sample of the rest (${one.volcano.length} shown of ${one.n_tested.toLocaleString("en")} tested).`}
              />
              <div className="grid-2">
                <div>
                  <h3 className="frontier-sub">Higher in old ({one.up})</h3>
                  <table><tbody>{one.top_up.slice(0, 15).map((g) => <tr key={g.gene_id}><td><a href={`/genome?gene=${encodeURIComponent(g.symbol)}`}>{g.symbol}</a>{g.biotype !== "protein_coding" ? <span className="id">{g.biotype.replaceAll("_", " ")}</span> : null}</td><td className="num">{g.log2fc.toFixed(2)}</td></tr>)}</tbody></table>
                </div>
                <div>
                  <h3 className="frontier-sub">Lower in old ({one.down})</h3>
                  <table><tbody>{one.top_down.slice(0, 15).map((g) => <tr key={g.gene_id}><td><a href={`/genome?gene=${encodeURIComponent(g.symbol)}`}>{g.symbol}</a>{g.biotype !== "protein_coding" ? <span className="id">{g.biotype.replaceAll("_", " ")}</span> : null}</td><td className="num">{g.log2fc.toFixed(2)}</td></tr>)}</tbody></table>
                </div>
              </div>
            </div>
          ) : <Empty>This context's genes could not be read.</Empty>}
          {net ? (
            <div className="grid-2" style={{ marginTop: 18 }}>
              <div>
                <h3 className="frontier-sub">Interaction network</h3>
                <p>{net.enrichment.tested
                  ? <>{net.enrichment.n_hits_in_network} of the {net.n_hits} age-associated genes are in STRING. They share <strong>{net.enrichment.observed_edges}</strong> high-confidence links, where random genes of the same connectivity share {net.enrichment.expected_edges?.toFixed(1)} on average (p = {net.enrichment.p?.toPrecision(2)}, FDR {net.enrichment.fdr?.toPrecision(2)}).</>
                  : net.enrichment.reason}</p>
                <ul className="list">
                  {net.subnetwork.components.slice(0, 6).map((c, i) => <li key={i}><div className="next-head"><span>Module {i + 1}</span><span className="muted">{c.size} genes</span></div><span className="muted">Hubs: {c.hubs.join(", ")}</span></li>)}
                </ul>
                <p className="caption">{net.subnetwork.n_isolated} hit genes have no high-confidence partner among the others; the hologram shows the largest modules, up to 120 genes.</p>
              </div>
              <div>
                <h3 className="frontier-sub">The hubs in the Human Protein Atlas</h3>
                <table>
                  <thead><tr><th>Gene</th><th>Tissue specificity</th><th>Protein class</th><th>Secreted</th></tr></thead>
                  <tbody>
                    {hubs.map((g) => {
                      const a = net.annotations[g];
                      return (
                        <HighlightOnHover key={g} id={`gene-${g}`}>
                          <td>{g}{a?.human.length ? <span className="id">{a.human.join(", ")}</span> : <span className="id">no human ortholog</span>}</td>
                          <td className="muted">{a?.["RNA tissue specificity"] || "—"}</td>
                          <td className="muted">{(a?.["Protein class"] || "—").split(",").slice(0, 2).join(", ")}</td>
                          <td className="muted">{a?.["Secretome location"] || "—"}</td>
                        </HighlightOnHover>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ) : <p className="caption" style={{ marginTop: 14 }}>Too few age-associated genes here for the network test.</p>}
        </Panel>

        {nets ? (
          <Panel title="Human genetic evidence" caption={`Run ${nets.run_id}, ${when(nets.created_at)}. Genes near genome-wide significant (p ≤ ${nets.genetics.gwas?.p_max ?? "5e-8"}) GWAS Catalog hits for each trait group, and LongevityMap's significant genes, mapped to mouse through MGI. Each context's hits are tested against the genes tested there (hypergeometric), with FDR across all ${nets.genetics.tests.length} tests.`}>
            <div className="grid-2">
              <table>
                <thead><tr><th>Trait group</th><th>Human genes</th><th>Mouse</th><th>Studies</th><th>Traits matched</th></tr></thead>
                <tbody>
                  {groups.map(([g, v]) => (
                    <tr key={g}><td>{GROUP_TITLE[g] ?? g}</td><td className="num">{v.n_genes}</td><td className="num">{v.mouse_orthologs}</td><td className="num">{v.n_studies}</td>
                      <td className="muted">{Object.keys(v.traits).slice(0, 3).join("; ")}</td></tr>
                  ))}
                  {nets.genetics.longevitymap ? <tr><td>{GROUP_TITLE.longevitymap}</td><td className="num">{nets.genetics.longevitymap.human_genes}</td><td className="num">{nets.genetics.longevitymap.mouse_orthologs}</td><td className="num">—</td><td className="muted">significant associations</td></tr> : null}
                </tbody>
              </table>
              <table>
                <thead><tr><th>Trait group</th><th>Context</th><th>Overlap</th><th>Expected</th><th>FDR</th></tr></thead>
                <tbody>
                  {nets.genetics.tests.slice(0, 12).map((t) => (
                    <tr key={`${t.group}-${t.context}`}>
                      <td>{GROUP_TITLE[t.group] ?? t.group}</td>
                      <td className="muted"><a href={`/expression?context=${encodeURIComponent(t.context)}#context`}>{label(t.context)}</a></td>
                      <td className="num" title={t.genes.slice(0, 30).join(", ")}>{t.overlap}</td>
                      <td className="num">{t.expected.toFixed(1)}</td>
                      <td><span className={`pill tone-${t.fdr < 0.05 ? "warn" : "quiet"}`}>{t.fdr.toPrecision(2)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {net && net.tests.some((t) => t.overlap) ? (
              <p className="caption">In {label(key)}: {net.tests.filter((t) => t.overlap).map((t) => `${GROUP_TITLE[t.group] ?? t.group} ${t.overlap} (${t.genes.slice(0, 6).join(", ")}${t.genes.length > 6 ? ", …" : ""})`).join("; ")}.</p>
            ) : null}
          </Panel>
        ) : null}

        <Panel title="What this page can and can't say">
          <ul className="notes">{[...de.limitations, ...(nets?.limitations ?? [])].map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
