import { Scatter, Strips } from "@/components/AgeingCharts";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { AtlasHallmark, ClockSample } from "@/components/holo/types";
import { QuerySelect, QuerySwitch } from "@/components/QuerySwitch";
import { ApiError, Empty, Hero, Panel, when } from "@/components/ui";
import { api } from "@/lib/api";
import { SERIES_COLORS } from "@/lib/chartColors";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface SetScore { scored: boolean; n_genes: number; rho?: number; p?: number; random_percentile?: number; random_rho_median?: number; beyond_random?: boolean; reason?: string | null }
interface Expr extends SetScore { key: string; tissue: string; cell_type: string; n_donors: number; de_up: number; de_down: number }
interface Compound { compound: string; hetionet_id: string; binds: string[]; drugage_experiments: number; species: string[]; median_avg_lifespan_change: number | null; significant_positive: number; itp: boolean }
interface Hallmark {
  id: string; title: string; group: "primary" | "antagonistic" | "integrative"; go_terms: { name: string; id: string }[]; missing_terms: string[]; n_terms_with_descendants: number;
  no_source: string | null; evidence: { genes: number; genage_human: number; genage_models: number; cellage: number; longevitymap: number | null; agex_stable: string[] };
  expression: Expr[]; interventions: { binders: number; in_drugage: number; compounds: Compound[] } | null;
  summary: { contexts_scored: number; up_beyond_random: number; down_beyond_random: number; median_rho: number | null; median_rho_vs_random?: number | null };
}
interface Atlas { available: boolean; message?: string; run_id: string; created_at: string; hallmarks: Hallmark[]; contexts: { key: string; tissue: string; cell_type: string; n_donors: number }[]; limitations: string[] }
interface Senescence {
  available: boolean; message?: string; run_id: string; created_at: string; sasp_available: boolean; limitations: string[];
  sets: { id: string; title: string; human_genes: number; mouse_genes: number; examples: string[] }[];
  contexts: { key: string; tissue: string; cell_type: string; n_donors: number; sets: Record<string, SetScore> }[];
}
interface Signatures {
  available: boolean; message?: string; run_id: string; created_at: string; fdr: number; active_contexts: string[]; n_shared: number; n_genes_significant: number; limitations: string[];
  correlations: { a: string; b: string; n_genes: number; spearman: number }[];
  shared: { gene: string; contexts: number; tissues: string[]; direction: string; where: string[] }[];
  tissue_specific: Record<string, { n: number; top: string[] }>; agex_stable_overlap: { gene: string; where: string[]; direction: string }[];
}
interface Metrics { n: number; mae: number; median_ae: number; rmse: number; pearson_r: number | null; r2: number | null; mean_error: number }
interface GroupCompare { levels: Record<string, { n: number; mean: number; sd: number }>; difference?: number; welch_t?: number; anova_f?: number; p?: number; test?: string }
interface Clock {
  available: boolean; message?: string; run_id: string; created_at: string; n_samples: number; n_probes: number; age: { min: number; median: number; max: number };
  design: { outer_folds: number; inner_folds: number; top_k: number; l1_ratio: number }; metrics: Metrics; baseline: Metrics;
  calibration: { slope_predicted_on_actual: number; intercept: number; note: string }; per_fold: { fold: number; n_cpgs: number; alpha: number; mae: number; pearson_r: number }[];
  acceleration_by: Record<string, { column: string; raw: GroupCompare; adjusted: GroupCompare; error: Record<string, Metrics> }>;
  transfer: ({ train_on: string; test_on: string[]; n_train: number; skipped?: boolean; reason?: string; n_cpgs?: number } & Partial<Metrics>)[];
  stability: { cpgs_ever_selected: number; selected_in_every_fold: number; selected_in_half_or_more: number };
  final_model: { n_cpgs: number; alpha: number; n_usable_probes: number; top: { cpg: string; coef: number; r_with_age: number; folds_selected: number }[] };
  predictions: ({ sample: string; age: number; predicted: number; acceleration: number; adjusted_acceleration: number; fold: number } & Record<string, string | number>)[];
  limitations: string[];
}

const SHORT: Record<string, string> = {
  genomic_instability: "Genome", telomere_attrition: "Telomeres", epigenetic_alterations: "Epigenome", loss_of_proteostasis: "Proteostasis", disabled_macroautophagy: "Autophagy",
  deregulated_nutrient_sensing: "Nutrients", mitochondrial_dysfunction: "Mitochondria", cellular_senescence: "Senescence", stem_cell_exhaustion: "Stem cells",
  altered_intercellular_communication: "Signalling", chronic_inflammation: "Inflammation", dysbiosis: "Dysbiosis",
};
const SET_SHORT: Record<string, string> = { cellage_inducers: "Inducers", cellage_inhibitors: "Inhibitors", senescence_up: "Signature up", senescence_down: "Signature down", sasp: "SASP" };
const GROUP_WORD = { primary: "Primary: causes of damage", antagonistic: "Antagonistic: responses to damage", integrative: "Integrative: culprits of the phenotype" };

function delta(s: SetScore) {
  return s.scored && s.rho !== undefined && s.random_rho_median !== undefined ? s.rho - s.random_rho_median : null;
}

function Cell({ s, label }: { s: SetScore | undefined; label: string }) {
  if (!s) return <td className="atlas-td"><span className="atlas-cell s-none" title={`${label}: not scored`}>·</span></td>;
  if (!s.scored) return <td className="atlas-td"><span className="atlas-cell s-none" title={`${label}: ${s.reason ?? "not scored"}`}>·<span className="sr-only">not scored</span></span></td>;
  const d = delta(s) ?? 0;
  const cls = s.beyond_random ? (d > 0 ? "s-up" : "s-down") : "s-flat";
  const glyph = s.beyond_random ? (d > 0 ? "▲" : "▼") : "–";
  const text = `${label}: rho ${s.rho!.toFixed(2)}, random sets ${s.random_rho_median!.toFixed(2)} (${d > 0 ? "+" : ""}${d.toFixed(2)}); percentile ${(100 * (s.random_percentile ?? 0)).toFixed(0)}${s.beyond_random ? ", beyond random" : ""}`;
  return (
    <td className="atlas-td">
      <span className={`atlas-cell ${cls}`} style={{ opacity: s.beyond_random ? 1 : 0.35 + Math.min(0.5, Math.abs(d)) }} title={text}>{glyph}</span>
      <span className="sr-only">{text}</span>
    </td>
  );
}

function ctxLabel(key: string) {
  const [tissue, cell] = key.split("|");
  return { tissue, cell };
}

export default async function AgeingPage({ searchParams }: { searchParams: Promise<{ hallmark?: string; color?: string }> }) {
  const q = await searchParams;
  const [aR, sR, gR, cR] = await Promise.all([api<Atlas>("/aging/atlas"), api<Senescence>("/aging/senescence"), api<Signatures>("/aging/signatures"), api<Clock>("/aging/clock")]);
  if (!aR.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Ageing atlas" lede="The ageing atlas comes from the platform API, which isn't answering."><ApiError code={aR.code} message={aR.message} /></Hero>
      </>
    );
  }
  const atlas = aR.data.available ? aR.data : null;
  const sen = sR.ok && sR.data.available ? sR.data : null;
  const sig = gR.ok && gR.data.available ? gR.data : null;
  const clock = cR.ok && cR.data.available ? cR.data : null;
  const hallmarks = atlas?.hallmarks ?? [];
  const selected = hallmarks.find((h) => h.id === q.hallmark) ?? hallmarks.find((h) => h.summary.up_beyond_random + h.summary.down_beyond_random > 0) ?? hallmarks[0] ?? null;
  const contexts = [...(atlas?.contexts ?? [])].sort((a, b) => a.tissue.localeCompare(b.tissue) || a.cell_type.localeCompare(b.cell_type));
  const colorKey = clock ? (["ethnicity", "gender", "source"].includes(q.color ?? "") ? q.color! : "ethnicity") : "ethnicity";
  const groups = clock ? [...new Set(clock.predictions.map((p) => String(p[colorKey] ?? "unknown")))].sort() : [];
  const holo: AtlasHallmark[] = hallmarks.map((h) => ({
    id: h.id, title: h.title, group: h.group, genes: h.evidence.genes, noSource: h.no_source,
    contexts: h.expression.filter((e) => e.scored && e.rho !== undefined && e.random_rho_median !== undefined).map((e) => ({ key: e.key, rho: e.rho!, delta: e.rho! - e.random_rho_median!, beyond: Boolean(e.beyond_random) })),
    up: h.summary.up_beyond_random, down: h.summary.down_beyond_random, interventions: h.interventions?.compounds.length ?? 0,
  }));
  const samples: ClockSample[] = clock ? clock.predictions.map((p) => ({ age: p.age, predicted: p.predicted, group: String(p[colorKey] ?? "unknown") })) : [];
  const moved = hallmarks.reduce((n, h) => n + h.summary.up_beyond_random + h.summary.down_beyond_random, 0);
  const sasp = sen ? sen.contexts.filter((c) => c.sets.sasp?.scored) : [];
  const saspUp = sasp.filter((c) => c.sets.sasp.beyond_random && (delta(c.sets.sasp) ?? 0) > 0).length;
  const readings = [
    { value: atlas ? `${moved}` : "—", label: atlas ? `hallmark-context pairs beyond random, of ${hallmarks.reduce((n, h) => n + h.summary.contexts_scored, 0)}` : "no atlas yet", tone: "live" as const },
    { value: clock ? `${clock.metrics.mae.toFixed(1)} years` : "—", label: clock ? `clock error on unseen people (r ${clock.metrics.pearson_r?.toFixed(2)})` : "no clock yet", tone: "valid" as const },
    { value: sen && sen.sasp_available ? `${saspUp} of ${sasp.length}` : "—", label: "contexts where the SASP rises", tone: "warn" as const },
    { value: sig ? String(sig.n_shared) : "—", label: sig ? `genes shared across tissues, of ${sig.n_genes_significant.toLocaleString("en")}` : "no tissue comparison yet", tone: "live" as const },
  ];
  const sel = selected;
  const scoredExpr = sel ? sel.expression.filter((e) => e.scored).sort((a, b) => (delta(b) ?? 0) - (delta(a) ?? 0)) : [];
  const limitations = [...new Set([...(atlas?.limitations ?? []), ...(sen?.limitations ?? []), ...(sig?.limitations ?? []), ...(clock?.limitations ?? [])])];

  return (
    <>
      <Projection
        spec={{
          scene: "atlas", hallmarks: holo, selected: sel?.id ?? null, clock: samples, groups,
          clockLabel: clock ? `Clock: ${clock.metrics.mae.toFixed(1)} y error` : null,
          callouts: leftColumn(readings.map((x, i) => ({ id: `a${i}`, value: x.value, label: x.label, tone: x.tone })), -2.7, 2.0, 1.2),
        }}
      />
      <Hero
        title="Ageing atlas"
        lede="The twelve hallmarks of ageing around a wheel, coloured by kind: primary, antagonistic and integrative. Beads along each spoke are tissue and cell-type contexts. Pink beads rise with age beyond matched random gene sets, teal ones fall, and dim ones stay within the random range. At the centre is the epigenetic clock: each person sits at their age, pushed outward when their blood methylation reads older."
        readings={readings}
      />
      <div className="stack">
        {atlas ? (
          <Panel title="Hallmarks across tissues and cell types" caption={`Run ${atlas.run_id}, ${when(atlas.created_at)}. Each cell compares a hallmark's donor-level score with age (Spearman rho) against matched random gene sets. ▲ and ▼ mark scores outside the random sets' 95% range. Most sets fall with age, and so do random ones, so a cell is read against the random median, not against zero.`}>
            <div className="atlas-scroll">
              <table className="atlas-matrix">
                <thead>
                  <tr>
                    <th scope="col">Context</th><th scope="col">Donors</th>
                    {hallmarks.map((h) => <th key={h.id} scope="col" className={`g-${h.group}`}><a href={`/ageing?hallmark=${h.id}#hallmark`} title={h.title}>{SHORT[h.id] ?? h.title}</a></th>)}
                  </tr>
                </thead>
                <tbody>
                  {contexts.map((c) => (
                    <HighlightOnHover key={c.key} id={`ctx-${c.key}`}>
                      <td><span className="atlas-cellname">{c.cell_type}</span><span className="id">{c.tissue}</span></td>
                      <td className="num">{c.n_donors}</td>
                      {hallmarks.map((h) => <Cell key={h.id} s={h.expression.find((e) => e.key === c.key)} label={`${h.title} in ${c.cell_type} (${c.tissue})`} />)}
                    </HighlightOnHover>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="ready-legend"><span><span className="atlas-cell s-up">▲</span>rises beyond random</span><span><span className="atlas-cell s-down">▼</span>falls beyond random</span><span><span className="atlas-cell s-flat">–</span>within the random range</span><span><span className="atlas-cell s-none">·</span>not scored</span></p>
          </Panel>
        ) : <Panel title="Hallmarks across tissues"><Empty>{aR.data.message}</Empty></Panel>}

        {sel ? (
          <Panel id="hallmark" title={sel.title} caption={GROUP_WORD[sel.group]}
            action={<QuerySelect path="/ageing" param="hallmark" hash="#hallmark" label="Hallmark" current={sel.id} options={hallmarks.map((h) => ({ value: h.id, label: h.title }))} />}>
            {sel.no_source ? <p className="nested-verdict"><span className="pill tone-ghost">No source</span> {sel.no_source}</p> : null}
            <div className="grid-2">
              <div>
                <h3 className="frontier-sub">How it is defined</h3>
                <p>{sel.go_terms.length ? <>Gene Ontology terms {sel.go_terms.map((t) => `${t.name} (${t.id})`).join(", ")} and their {sel.n_terms_with_descendants} descendant terms: <strong>{sel.evidence.genes}</strong> mouse genes.</> : "No GO terms."}</p>
                {sel.missing_terms.length ? <p className="caption">Missing from the registered GO release and left out, not guessed: {sel.missing_terms.join(", ")}.</p> : null}
                <h3 className="frontier-sub">Evidence the platform holds</h3>
                <table>
                  <tbody>
                    <tr><td>GenAge human genes (via orthologs)</td><td className="num">{sel.evidence.genage_human}</td></tr>
                    <tr><td>GenAge model-organism genes</td><td className="num">{sel.evidence.genage_models}</td></tr>
                    <tr><td>CellAge senescence genes</td><td className="num">{sel.evidence.cellage}</td></tr>
                    <tr><td>Significant in LongevityMap (human genetics)</td><td className="num">{sel.evidence.longevitymap ?? "no source"}</td></tr>
                    <tr><td>AGE-X genes selected in every fold</td><td className="num">{sel.evidence.agex_stable.length ? sel.evidence.agex_stable.join(", ") : "none"}</td></tr>
                  </tbody>
                </table>
              </div>
              <div>
                <h3 className="frontier-sub">Where it moves most</h3>
                {scoredExpr.length ? (
                  <ul className="list">
                    {[...scoredExpr.slice(0, 5), ...scoredExpr.slice(-5).filter((e) => !scoredExpr.slice(0, 5).includes(e))].map((e) => {
                      const d = delta(e) ?? 0;
                      return (
                        <HighlightOnHover key={e.key} id={`ctx-${e.key}`} as="li">
                          <div className="next-head">
                            <span>{e.cell_type} <span className="muted">({e.tissue})</span></span>
                            <span className={`pill tone-${e.beyond_random ? (d > 0 ? "warn" : "live") : "quiet"}`}>{d > 0 ? "+" : ""}{d.toFixed(2)} vs random</span>
                          </div>
                          <span className="muted">rho {e.rho!.toFixed(2)} over {e.n_donors} donors, {e.n_genes} genes; {e.de_up} up and {e.de_down} down at FDR 5% (oldest vs youngest)</span>
                        </HighlightOnHover>
                      );
                    })}
                  </ul>
                ) : <Empty>No context could be scored for this hallmark.</Empty>}
              </div>
            </div>
            <h3 className="frontier-sub" style={{ marginTop: 18 }}>Lifespan-tested compounds that touch it</h3>
            {sel.interventions && sel.interventions.compounds.length ? (
              <>
                <p className="caption">{sel.interventions.binders} compounds bind one of its human genes in Hetionet; {sel.interventions.in_drugage} of them have DrugAge lifespan experiments. Binding does not show that the lifespan effect works through this hallmark.</p>
                <table>
                  <thead><tr><th>Compound</th><th>Binds</th><th>DrugAge experiments</th><th>Significant extensions</th><th>Median lifespan change</th><th>Species</th></tr></thead>
                  <tbody>
                    {sel.interventions.compounds.map((c) => (
                      <tr key={c.hetionet_id}>
                        <td><a href={`/knowledge?node=${encodeURIComponent(c.hetionet_id)}`}>{c.compound}</a>{c.itp ? <span className="pill tone-valid" style={{ marginLeft: 6 }}>ITP</span> : null}</td>
                        <td className="muted">{c.binds.join(", ")}</td>
                        <td className="num">{c.drugage_experiments}</td>
                        <td className="num">{c.significant_positive}</td>
                        <td className="num">{c.median_avg_lifespan_change === null ? "—" : `${c.median_avg_lifespan_change > 0 ? "+" : ""}${c.median_avg_lifespan_change}%`}</td>
                        <td className="muted">{c.species.join(", ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            ) : <Empty>{sel.interventions === null ? "Needs Hetionet and DrugAge registered." : "No DrugAge compound binds its genes in Hetionet."}</Empty>}
          </Panel>
        ) : null}

        {sen ? (
          <Panel title="Senescence and the SASP" caption={`Run ${sen.run_id}, ${when(sen.created_at)}. CellAge sets and the senescence meta-signature (human, mapped to mouse), and a SASP proxy: genes up in senescence whose proteins the Human Protein Atlas lists as secreted.`}>
            <div className="grid-2">
              <div className="atlas-scroll">
                <table className="atlas-matrix">
                  <thead><tr><th scope="col">Context</th>{sen.sets.map((s) => <th key={s.id} scope="col" title={s.title}>{SET_SHORT[s.id] ?? s.id}</th>)}</tr></thead>
                  <tbody>
                    {[...sen.contexts].sort((a, b) => a.key.localeCompare(b.key)).map((c) => (
                      <HighlightOnHover key={c.key} id={`ctx-${c.key}`}>
                        <td><span className="atlas-cellname">{c.cell_type}</span><span className="id">{c.tissue}, {c.n_donors} donors</span></td>
                        {sen.sets.map((s) => <Cell key={s.id} s={c.sets[s.id]} label={`${s.title} in ${c.cell_type} (${c.tissue})`} />)}
                      </HighlightOnHover>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="list">
                {sen.sets.map((s) => {
                  const scored = sen.contexts.filter((c) => c.sets[s.id]?.scored);
                  const up = scored.filter((c) => c.sets[s.id].beyond_random && (delta(c.sets[s.id]) ?? 0) > 0).length;
                  const down = scored.filter((c) => c.sets[s.id].beyond_random && (delta(c.sets[s.id]) ?? 0) < 0).length;
                  return (
                    <li key={s.id}>
                      <div className="next-head"><strong>{s.title}</strong><span className="muted">{s.human_genes} human, {s.mouse_genes} mouse genes</span></div>
                      <span className="muted">Rises beyond random in {up} and falls in {down} of {scored.length} contexts. For example: {s.examples.slice(0, 10).join(", ")}.</span>
                    </li>
                  );
                })}
              </ul>
            </div>
          </Panel>
        ) : null}

        {sig ? (
          <Panel title="Shared and tissue-specific ageing genes" caption={`Run ${sig.run_id}, ${when(sig.created_at)}. Genes significant (FDR ${sig.fdr}) between the oldest and youngest donors, compared across ${sig.active_contexts.length} contexts with enough hits.`}>
            <div className="grid-2">
              <div>
                <h3 className="frontier-sub">Same direction in two or more tissues ({sig.n_shared})</h3>
                <table>
                  <thead><tr><th>Gene</th><th>Direction</th><th>Tissues</th><th>Contexts</th></tr></thead>
                  <tbody>
                    {sig.shared.slice(0, 25).map((g) => (
                      <tr key={g.gene}>
                        <td><a href={`/genome?gene=${encodeURIComponent(g.gene)}`}>{g.gene}</a></td>
                        <td><span className={`pill tone-${g.direction === "up" ? "warn" : "live"}`}>{g.direction === "up" ? "▲ up" : "▼ down"}</span></td>
                        <td className="muted">{g.tissues.join(", ")}</td>
                        <td className="num">{g.contexts}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div>
                <h3 className="frontier-sub">Seen in one tissue only</h3>
                <table>
                  <thead><tr><th>Tissue</th><th>Genes</th><th>Most frequent</th></tr></thead>
                  <tbody>{Object.entries(sig.tissue_specific).map(([t, v]) => <tr key={t}><td>{t}</td><td className="num">{v.n}</td><td className="muted">{v.top.slice(0, 8).join(", ")}</td></tr>)}</tbody>
                </table>
                <h3 className="frontier-sub" style={{ marginTop: 16 }}>Most similar contexts (fold changes, Spearman)</h3>
                <ul className="notes">
                  {[...sig.correlations].sort((a, b) => b.spearman - a.spearman).slice(0, 6).map((c) => (
                    <li key={`${c.a}-${c.b}`}>{ctxLabel(c.a).cell} ({ctxLabel(c.a).tissue}) and {ctxLabel(c.b).cell} ({ctxLabel(c.b).tissue}): {c.spearman.toFixed(2)} over {c.n_genes} genes</li>
                  ))}
                </ul>
                {sig.agex_stable_overlap.length ? <p className="caption">AGE-X every-fold genes among them: {sig.agex_stable_overlap.map((g) => `${g.gene} (${g.direction})`).join(", ")}.</p> : null}
              </div>
            </div>
          </Panel>
        ) : null}

        {clock ? (
          <Panel id="clock" title="Epigenetic clock" caption={`Run ${clock.run_id}, ${when(clock.created_at)}. Elastic net on ${clock.n_probes.toLocaleString("en")} CpGs in the blood of ${clock.n_samples} adults aged ${clock.age.min} to ${clock.age.max} (Hannum et al., GSE40279). Every number below comes from people the model never saw: ${clock.design.outer_folds} held-out folds, with CpG screening and the penalty chosen inside each training part.`}
            action={<QuerySwitch path="/ageing" param="color" hash="#clock" label="Colour by" current={colorKey} fallback="ethnicity" options={[{ value: "ethnicity", label: "Ethnicity" }, { value: "gender", label: "Sex" }, { value: "source", label: "Site" }]} />}>
            <div className="grid-2">
              <Scatter
                points={clock.predictions.map((p) => ({ x: p.age, y: p.predicted, color: SERIES_COLORS[groups.indexOf(String(p[colorKey] ?? "unknown")) % SERIES_COLORS.length], lines: [`${p.sample}: age ${p.age}`, `clock ${p.predicted.toFixed(1)} (${p.acceleration > 0 ? "+" : ""}${p.acceleration.toFixed(1)})`, String(p[colorKey] ?? "")] }))}
                xLabel="chronological age (years)" yLabel="epigenetic age, held out (years)" identity legend={groups.map((g, i) => ({ label: g, color: SERIES_COLORS[i % SERIES_COLORS.length] }))}
                caption={`Predicted against actual age; the dashed line is perfect agreement. Slope ${clock.calibration.slope_predicted_on_actual.toFixed(2)}: ${clock.calibration.note}`}
              />
              <div>
                <table>
                  <thead><tr><th>Held-out error</th><th>Clock</th><th>Mean-age guess</th></tr></thead>
                  <tbody>
                    <tr><td>Mean absolute error (years)</td><td className="num">{clock.metrics.mae.toFixed(2)}</td><td className="num">{clock.baseline.mae.toFixed(2)}</td></tr>
                    <tr><td>Median absolute error</td><td className="num">{clock.metrics.median_ae.toFixed(2)}</td><td className="num">{clock.baseline.median_ae.toFixed(2)}</td></tr>
                    <tr><td>Root mean square error</td><td className="num">{clock.metrics.rmse.toFixed(2)}</td><td className="num">{clock.baseline.rmse.toFixed(2)}</td></tr>
                    <tr><td>Pearson r</td><td className="num">{clock.metrics.pearson_r?.toFixed(3)}</td><td className="num">—</td></tr>
                    <tr><td>R²</td><td className="num">{clock.metrics.r2?.toFixed(3)}</td><td className="num">{clock.baseline.r2?.toFixed(3)}</td></tr>
                  </tbody>
                </table>
                <h3 className="frontier-sub" style={{ marginTop: 16 }}>Does it carry over between groups?</h3>
                <table>
                  <thead><tr><th>Trained on</th><th>Tested on</th><th>MAE</th><th>r</th><th>CpGs</th></tr></thead>
                  <tbody>
                    {clock.transfer.map((t) => (
                      <tr key={t.train_on}>
                        <td>{t.train_on} <span className="id">n = {t.n_train}</span></td><td>{t.test_on.join(", ")}</td>
                        {t.skipped ? <td colSpan={3} className="muted">{t.reason}</td> : <><td className="num">{t.mae?.toFixed(2)}</td><td className="num">{t.pearson_r?.toFixed(3)}</td><td className="num">{t.n_cpgs}</td></>}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="caption">Same study, laboratory and array: a transfer check, not an independent replication.</p>
              </div>
            </div>
            <div className="grid-2">
              {Object.entries(clock.acceleration_by).filter(([k]) => k !== "group").map(([k, v]) => {
                const levels = Object.keys(v.adjusted.levels).sort();
                return (
                  <div key={k}>
                    <Strips
                      groups={levels.map((lv, i) => ({ label: lv, color: SERIES_COLORS[i % SERIES_COLORS.length], values: clock.predictions.filter((p) => String(p[v.column]) === lv).map((p) => p.adjusted_acceleration) }))}
                      yLabel="age acceleration (years, adjusted)"
                      caption={`Acceleration by ${k === "sex" ? "sex" : "recruitment site"}, after removing the clock's pull towards the mean age. ${v.adjusted.test}: ${v.adjusted.difference !== undefined ? `difference ${v.adjusted.difference.toFixed(2)} years, ` : ""}p = ${v.adjusted.p?.toPrecision(2)}.`}
                    />
                  </div>
                );
              })}
            </div>
            <div className="grid-2">
              <div>
                <h3 className="frontier-sub">The CpGs it relies on</h3>
                <p className="caption">The final model uses {clock.final_model.n_cpgs} CpGs. Across the {clock.design.outer_folds} training folds, {clock.stability.selected_in_every_fold} CpGs were chosen every time and {clock.stability.cpgs_ever_selected} at least once.</p>
                <table>
                  <thead><tr><th>CpG</th><th>Weight (years per unit beta)</th><th>r with age</th><th>Folds chosen</th></tr></thead>
                  <tbody>{clock.final_model.top.slice(0, 15).map((c) => <tr key={c.cpg}><td><code>{c.cpg}</code></td><td className="num">{c.coef.toFixed(1)}</td><td className="num">{c.r_with_age.toFixed(2)}</td><td className="num">{c.folds_selected} of {clock.design.outer_folds}</td></tr>)}</tbody>
                </table>
              </div>
              <div>
                <h3 className="frontier-sub">Each held-out fold</h3>
                <table>
                  <thead><tr><th>Fold</th><th>CpGs</th><th>MAE</th><th>r</th></tr></thead>
                  <tbody>{clock.per_fold.map((f) => <tr key={f.fold}><td>{f.fold + 1}</td><td className="num">{f.n_cpgs}</td><td className="num">{f.mae.toFixed(2)}</td><td className="num">{f.pearson_r.toFixed(3)}</td></tr>)}</tbody>
                </table>
              </div>
            </div>
          </Panel>
        ) : <Panel id="clock" title="Epigenetic clock"><Empty>{cR.ok ? cR.data.message : "The clock could not be read."}</Empty></Panel>}

        <Panel title="What this page can and can't say">
          <ul className="notes">{limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
