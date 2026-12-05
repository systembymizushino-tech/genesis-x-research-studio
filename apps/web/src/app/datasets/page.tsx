import { GroupedBars, Histogram } from "@/components/DataCharts";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { CellCloud } from "@/components/holo/types";
import { QuerySwitch } from "@/components/QuerySwitch";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api, type Dataset } from "@/lib/api";
import { SERIES_COLORS } from "@/lib/chartColors";
import { formatBytes } from "@/lib/format";
import { leftColumn, noSignal } from "@/lib/projection";
import { byStage, mix, stageShort } from "@/lib/stage";

export const dynamic = "force-dynamic";

interface AuditSummary { dataset_version_id: string; result_id: string; run_id: string; created_at: string; summary: Record<string, unknown> }
interface DonorQc { donor_id: string; n_cells: number; median_total_counts: number; median_genes: number; flagged: number }
interface DonorDoublets { donor_id: string; n_cells: number; scored: boolean; reason?: string; threshold?: number | null; called?: number; detectable_fraction?: number; estimated_rate?: number | null; separation?: number }
interface Hist { edges: number[]; counts: number[]; log10: boolean }
interface VE { weighted_r2: number }
interface Mix { ratio: number | null; reason?: string }
interface Audit {
  available: boolean; message?: string; run_id: string; created_at: string; n_cells: number; n_genes: number; label_column: string; group_column: string;
  cell_qc: { flagged: Record<string, number>; available: Record<string, boolean>; notes: string[]; nmads: number; per_donor: DonorQc[]; per_cell_type: { cell_type: string; n_cells: number; flagged: number }[]; histograms: Record<string, Hist> };
  doublets: { expected_rate: number; n_called: number; n_scored: number; donors_scored: number; per_donor: DonorDoublets[]; histogram: { edges: number[]; observed: number[]; simulated: number[] } };
  batch: {
    overall: Record<string, VE>; conclusions: string[];
    within_cell_type: { cell_type: string; n_cells: number; n_donors: number; variance_explained: Record<string, VE>; mixing: Record<string, Mix> }[];
    confounding: { n_donors: number; nested_in_donor: Record<string, boolean>; cramers_v: { a: string; b: string; v: number | null }[] };
    donor_table: Record<string, string>[];
  };
  embedding: { n_total: number; n_shown: number; points: [number, number, number][]; donor: string[]; label: string[]; cell_type?: string[]; sex?: string[]; tissue?: string[]; outlier: boolean[]; doublet: boolean[]; doublet_score: number[]; explained_variance_ratio: number[] };
  limitations: string[];
}
interface Req { id: string; text: string; status: "met" | "unmet" | "not_checkable"; detail: string }
interface Pair { a: string; b: string; requirements: Req[]; uses: Record<string, { ok: boolean; unmet: string[]; not_checkable: string[] }>; shared_stages: string[]; shared_donors: string[]; gene_jaccard: number }
interface Profile { key: string; dataset: string; version: string; n_cells: number; organism: string | null; assays: string[]; tissues: string[]; is_primary_data: string[]; donors: string[]; stages: { source: string; canonical: string | null }[]; cell_type_map: { label: string; cl_id: string | null }[] }
interface Compat { available: boolean; message?: string; run_id: string; created_at: string; datasets: Profile[]; pairs: Pair[]; stage_harmonisation: { source: string; months: number | null; open_upper: boolean; canonical: string | null }[]; limitations: string[] }
interface Pseudo { available: boolean; message?: string; run_id: string; created_at: string; n_profiles: number; n_genes_shared: number; groups: { tissue: string; cell_type: string; profiles: number; donors: number; stages: number }[]; stages: { stage: string; months: number }[]; min_cells: number }
interface Meth {
  available: boolean; message?: string; run_id: string; created_at: string; qc_status: string; n_samples: number; n_probes: number; age_column: string | null; series: Record<string, string>;
  missing: { total_fraction: number; probes_over_threshold: number; samples_over_threshold: string[] }; atypical_samples: string[]; warnings: string[];
  metadata: Record<string, { kind: string; min?: number; median?: number; max?: number; histogram?: { edges: number[]; counts: number[] }; levels?: Record<string, number>; n_levels?: number }>;
  beta_histogram: { counts: number[]; edges: number[] };
}

const MODES = [
  { value: "stage", label: "Age" }, { value: "donor", label: "Donor" }, { value: "cell_type", label: "Cell type" }, { value: "sex", label: "Sex" }, { value: "tissue", label: "Depot" },
  { value: "quality", label: "QC flags" }, { value: "doublet", label: "Doublet score" },
];

function modesFor(a: Audit | null) {
  return MODES.filter((m) => (m.value === "sex" ? !!a?.embedding.sex : m.value === "tissue" ? !!a?.embedding.tissue : m.value === "cell_type" ? !!a?.embedding.cell_type : true));
}
const USE_LABEL: Record<string, string> = { pool: "Pool", independent_replication: "Replicate", paired_cross_tissue: "Pair by donor" };
const COV_LABEL = (k: string, label: string) => (k === label ? "age stage" : k === "log_depth" ? "sequencing depth" : k.replaceAll("_", " "));

function profileName(d: Profile) {
  if (d.version.includes("#")) return d.version.split("#")[1].replaceAll("_", " ");
  return d.tissues.length === 1 ? d.tissues[0] : d.dataset;
}

function totalBytes(d: Dataset) {
  return d.versions.reduce((sum, v) => sum + (v.size_bytes ?? 0), 0);
}

function cloudOf(a: Audit, title: string, mode: string): CellCloud {
  const e = a.embedding;
  const stages = [...new Set(e.label)].sort(byStage);
  const stageColor = Object.fromEntries(stages.map((s, i) => [s, SERIES_COLORS[i % SERIES_COLORS.length]]));
  const donorsByStage = stages.map((s) => [...new Set(e.donor.filter((_, i) => e.label[i] === s))].sort());
  const donorColor: Record<string, string> = {};
  donorsByStage.forEach((ds, si) => ds.forEach((d, k) => { donorColor[d] = mix(SERIES_COLORS[si % SERIES_COLORS.length], k % 2 ? "#ffffff" : "#000000", 0.12 + 0.5 * (k / Math.max(ds.length, 1))); }));
  const types = e.cell_type ? Object.entries(e.cell_type.reduce<Record<string, number>>((m, t) => ({ ...m, [t]: (m[t] ?? 0) + 1 }), {})).sort((x, y) => y[1] - x[1]).map(([t]) => t) : [];
  const typeColor = Object.fromEntries(types.map((t, i) => [t, i < SERIES_COLORS.length ? SERIES_COLORS[i] : "#5d7390"]));
  const maxScore = Math.max(...e.doublet_score, 0.01);
  const cats = (values: string[] | undefined) => [...new Set(values ?? [])].sort();
  const sexColor = Object.fromEntries(cats(e.sex).map((v, i) => [v, SERIES_COLORS[(i + 2) % SERIES_COLORS.length]]));
  const tissueColor = Object.fromEntries(cats(e.tissue).map((v, i) => [v, SERIES_COLORS[i % SERIES_COLORS.length]]));
  const color = (i: number) => {
    if (mode === "donor") return donorColor[e.donor[i]];
    if (mode === "cell_type" && e.cell_type) return typeColor[e.cell_type[i]];
    if (mode === "sex" && e.sex) return sexColor[e.sex[i]];
    if (mode === "tissue" && e.tissue) return tissueColor[e.tissue[i]];
    if (mode === "quality") return e.doublet[i] ? "#c98500" : e.outlier[i] ? "#d55181" : "#1ba6b8";
    if (mode === "doublet") return e.doublet_score[i] < 0 ? "#4f6683" : mix("#173f57", "#ffc76e", Math.min(1, e.doublet_score[i] / maxScore));
    return stageColor[e.label[i]];
  };
  const legend = mode === "donor" ? Object.entries(donorColor).slice(0, 16).map(([label, c]) => ({ label, color: c }))
    : mode === "cell_type" ? types.slice(0, 7).map((t) => ({ label: t, color: typeColor[t] }))
    : mode === "sex" && e.sex ? Object.entries(sexColor).map(([label, c]) => ({ label, color: c }))
    : mode === "tissue" && e.tissue ? Object.entries(tissueColor).map(([label, c]) => ({ label, color: c }))
    : mode === "quality" ? [{ label: "passes", color: "#1ba6b8" }, { label: "flagged by QC", color: "#d55181" }, { label: "called doublet", color: "#c98500" }]
    : mode === "doublet" ? [{ label: "low score", color: "#173f57" }, { label: "high score", color: "#ffc76e" }, { label: "donor not scored", color: "#4f6683" }]
    : stages.map((s) => ({ label: stageShort(s), color: stageColor[s] }));
  return {
    title, mode: MODES.find((m) => m.value === mode)?.label.toLowerCase() ?? mode, points: e.points, colors: e.points.map((_, i) => color(i)), legend,
    ids: e.points.map((_, i) => String(i)),
    labels: e.points.map((_, i) => [e.cell_type?.[i] ?? "Cell", `Donor: ${e.donor[i]}`, `Stage: ${stageShort(e.label[i])}`, ...(e.tissue ? [`Depot: ${e.tissue[i]}`] : []), ...(e.sex ? [`Sex: ${e.sex[i]}`] : []),
      `Doublet score: ${e.doublet_score[i] < 0 ? "not scored" : e.doublet_score[i].toFixed(3)}${e.doublet[i] ? " (called)" : ""}`, `QC: ${e.outlier[i] ? "flagged" : "passes"}`].join("\n")),
  };
}

export default async function DatasetsPage({ searchParams }: { searchParams: Promise<{ audit?: string; color?: string }> }) {
  const q = await searchParams;
  const [datasets, audits, compat, pseudo, meth] = await Promise.all([
    api<{ items: Dataset[] }>("/datasets"), api<{ items: AuditSummary[] }>("/datasets/audits"), api<Compat>("/datasets/compatibility"),
    api<Pseudo>("/datasets/pseudobulk"), api<Meth>("/datasets/methylation"),
  ]);
  if (!datasets.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Datasets" lede="The dataset registry comes from the platform API, which isn't answering.">
          <ApiError code={datasets.code} message={datasets.message} />
        </Hero>
      </>
    );
  }
  const items = [...datasets.data.items].sort((a, b) => totalBytes(b) - totalBytes(a));
  const versionName = new Map(items.flatMap((d) => d.versions.map((v) => [v.id, `${d.name}${d.versions.length > 1 ? ` ${v.version.split("#")[1] ?? v.version}` : ""}`] as const)));
  const audited = audits.ok ? audits.data.items : [];
  const preferred = audited.find((a) => a.dataset_version_id === q.audit) ?? audited.find((a) => versionName.get(a.dataset_version_id)?.startsWith("tms_liver")) ?? audited[0];
  const auditR = preferred ? await api<Audit>(`/datasets/audits/${preferred.dataset_version_id}`) : null;
  const audit = auditR?.ok && auditR.data.available ? auditR.data : null;
  const mode = modesFor(audit).some((m) => m.value === q.color) ? q.color! : "stage";
  const title = preferred ? versionName.get(preferred.dataset_version_id) ?? preferred.dataset_version_id : "";
  const cloud = audit ? cloudOf(audit, title, mode) : null;
  const c = compat.ok && compat.data.available ? compat.data : null;
  const pb = pseudo.ok && pseudo.data.available ? pseudo.data : null;
  const m = meth.ok && meth.data.available ? meth.data : null;
  const bytes = items.reduce((s, d) => s + totalBytes(d), 0);
  const replicable = c ? c.pairs.filter((p) => p.uses.independent_replication.ok).length : null;
  const readings = [
    { value: String(items.length), label: `datasets registered (${bytes ? formatBytes(bytes) : "0 B"})`, tone: "live" as const },
    { value: `${audited.length}`, label: audited.length === 1 ? "dataset audited cell by cell" : "datasets audited cell by cell", tone: "live" as const },
    audit ? { value: `${audit.cell_qc.flagged.any} of ${audit.n_cells.toLocaleString("en-US")}`, label: `cells QC-flagged, ${audit.doublets.n_called} likely doublets (${title.replace("tms_facs_all_tissues ", "").replace("tms_", "").replace("_smartseq2", "")})`, tone: "warn" as const }
      : { value: "no audit", label: "run data.single_cell_audit on a dataset", tone: "ghost" as const },
    c ? { value: replicable ? `${replicable} pair(s)` : "none", label: replicable ? "dataset pairs that can replicate each other" : "replication pairs: every pair shares mice", tone: (replicable ? "valid" : "fault") as "valid" | "fault" }
      : { value: "unchecked", label: "dataset compatibility (data.compatibility)", tone: "ghost" as const },
  ];
  const label = audit?.label_column ?? "development_stage";
  const covs = audit ? Object.keys(audit.batch.overall).filter((k) => k !== "cell_type") : [];

  return (
    <>
      <Projection
        spec={{
          scene: "vault", cloud,
          datasets: items.map((d) => {
            const latest = d.versions[d.versions.length - 1];
            return {
              id: d.id, name: d.name, license: d.license, bytes: totalBytes(d), versions: d.versions.length, commercial: d.permitted_uses.includes("commercial"),
              description: d.description, uses: d.permitted_uses, versionId: latest?.id, versionLabel: latest?.version, sha: latest?.checksum_sha256, qc: latest?.qc_status, uri: latest?.uri,
            };
          }),
          callouts: leftColumn(readings.map((r, i) => ({ id: `d${i}`, value: r.value, label: r.label, tone: r.tone })), -2.5, 1.9, 1.15),
        }}
      />
      <Hero
        title="Datasets"
        lede={cloud ? `Columns around the ring are registered datasets: height grows with size, cyan where commercial use is allowed, violet where it is research only. Floating in the middle are ${audit!.embedding.n_shown.toLocaleString("en-US")} of ${title}'s cells in their first three principal components, coloured by ${cloud.mode}.`
          : "Each column is a registered dataset. Height grows with its size on disk; cyan where the license allows commercial use, violet where it is limited to research."}
        readings={readings}
      />
      <div className="stack">
        <Panel title="Registered datasets" caption="Every version is immutable and checksummed; workflows refuse a version whose checksum no longer matches">
          {items.length === 0 ? (
            <Empty>No datasets yet. Download and register the tier 1 sources from WSL with genesis-x data fetch --tier 1 --register.</Empty>
          ) : (
            <table>
              <thead><tr><th>Dataset</th><th>License and uses</th><th>Versions</th><th>Size</th><th>QC</th></tr></thead>
              <tbody>
                {items.map((d) => {
                  const latest = d.versions[d.versions.length - 1];
                  return (
                    <HighlightOnHover key={d.id} id={d.id}>
                      <td>{d.name}<span className="muted">{d.description ? ` ${d.description}` : ""}</span><span className="id">{latest?.uri ?? d.id}</span></td>
                      <td>{d.license}<span className="muted">{` ${d.permitted_uses.join(", ")}`}</span></td>
                      <td>
                        {d.versions.length}
                        {d.versions.map((v) => {
                          const a = audited.find((x) => x.dataset_version_id === v.id);
                          return <span key={v.id} className="id">{v.version}, sha256 {v.checksum_sha256?.slice(0, 12) ?? "pending"}{a ? <> · <a href={`/datasets?audit=${v.id}#audit`}>audit</a></> : null}</span>;
                        })}
                      </td>
                      <td className="num">{formatBytes(totalBytes(d))}</td>
                      <td>{latest ? <Status value={latest.qc_status} /> : null}</td>
                    </HighlightOnHover>
                  );
                })}
              </tbody>
            </table>
          )}
        </Panel>

        {audit && cloud ? (
          <>
            <Panel id="audit" title={`Cell audit: ${title}`} caption={`Run ${audit.run_id}, ${when(audit.created_at)}. ${audit.n_cells.toLocaleString("en-US")} cells, ${audit.n_genes.toLocaleString("en-US")} genes. Outliers are judged against each donor's own cells (${audit.cell_qc.nmads} median absolute deviations).`}
              action={audited.length > 1 ? <QuerySwitch path="/datasets" param="audit" label="Dataset audited" hash="#audit" current={preferred!.dataset_version_id} fallback="" options={audited.map((a) => ({ value: a.dataset_version_id, label: versionName.get(a.dataset_version_id)?.replace("tms_facs_all_tissues ", "").replace("tms_", "") ?? a.dataset_version_id }))} /> : undefined}>
              <div className="lab-controls">
                <span className="muted">Colour the cells by</span>
                <QuerySwitch path="/datasets" param="color" label="Colour cells by" hash="#audit" current={mode} fallback="stage" options={modesFor(audit)} />
              </div>
              <p className="frontier-legend">{cloud.legend.map((l) => <span key={l.label}><i style={{ background: l.color }} />{l.label}</span>)}</p>
              <div className="grid-2">
                <Histogram edges={audit.cell_qc.histograms.total_counts.edges} series={[{ name: "cells", counts: audit.cell_qc.histograms.total_counts.counts }]} log10
                  xLabel="counts per cell (log scale)" caption={`Library size. ${audit.cell_qc.flagged.total_counts} cells fall below their donor's lower bound.`} />
                <Histogram edges={audit.cell_qc.histograms.n_genes.edges} series={[{ name: "cells", counts: audit.cell_qc.histograms.n_genes.counts }]}
                  xLabel="genes detected per cell" caption={`Genes detected. ${audit.cell_qc.flagged.n_genes} cells fall below their donor's lower bound.`} />
              </div>
              {audit.cell_qc.notes.length ? <ul className="notes">{audit.cell_qc.notes.map((n) => <li key={n}>{n}</li>)}</ul> : null}
              <table className="frontier-sets">
                <thead><tr><th>Donor</th><th>Stage</th><th>Cells</th><th>Median counts</th><th>Median genes</th><th>QC flags</th><th>Doublets</th><th>Detectable</th></tr></thead>
                <tbody>
                  {audit.cell_qc.per_donor.map((d) => {
                    const dd = audit.doublets.per_donor.find((x) => x.donor_id === d.donor_id);
                    const stage = audit.batch.donor_table.find((r) => r.donor_id === d.donor_id)?.[label];
                    return (
                      <tr key={d.donor_id}>
                        <td>{d.donor_id}</td>
                        <td className="muted">{stage ? stageShort(stage) : "—"}</td>
                        <td className="num">{d.n_cells}</td>
                        <td className="num">{Math.round(d.median_total_counts).toLocaleString("en-US")}</td>
                        <td className="num">{Math.round(d.median_genes).toLocaleString("en-US")}</td>
                        <td className="num">{d.flagged}</td>
                        <td className="num">{!dd?.scored ? <span className="muted" title={dd?.reason}>not scored</span> : dd.threshold === null ? <span className="muted" title={dd.reason}>no threshold</span> : dd.called}</td>
                        <td className="num">{dd?.scored && dd.threshold !== null && dd.detectable_fraction !== undefined ? `${Math.round(dd.detectable_fraction * 100)}%` : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="caption">&quot;Detectable&quot; is the share of simulated doublets that would be called at that donor&apos;s threshold, so called doublets are a lower bound. &quot;No threshold&quot;: that donor&apos;s simulated doublets did not form a separate mode, so no cell is called. Expected rate used for scoring: {Math.round(audit.doublets.expected_rate * 100)}%.</p>
              <div className="grid-2">
                <Histogram edges={audit.doublets.histogram.edges} share xLabel="doublet score"
                  series={[{ name: "observed cells", counts: audit.doublets.histogram.observed, color: "#1ba6b8" }, { name: "simulated doublets", counts: audit.doublets.histogram.simulated, color: "#c98500" }]}
                  caption={`Doublet scores of ${audit.doublets.n_scored.toLocaleString("en-US")} scored cells against simulated doublets (shares within each). ${audit.doublets.n_called} cells were called across ${audit.doublets.donors_scored} donors.`} />
                <div className="frontier-calc">
                  <p>Each donor&apos;s cells are paired at random and added together to simulate doublets. A real cell whose nearest neighbours are mostly simulated doublets scores high.</p>
                  <p>The simulated scores split into a low mode (pairs of the same cell type, which look like one deeper cell) and a high mode (pairs of different types). The threshold sits between them, so only doublets of two different types can be called.</p>
                  <p className="caption">Smart-seq2 sorts single cells into plate wells, so few doublets are expected; a high call rate here would point at a problem with sorting or annotation rather than at biology.</p>
                </div>
              </div>
            </Panel>

            <Panel title="Batch effects" caption="How much of the expression structure follows each covariate, overall and within cell types (share of PCA variance), and how cells mix with other donors">
              <ul className="notes">{audit.batch.conclusions.map((x) => <li key={x}>{x}</li>)}</ul>
              <div className="grid-2">
                <GroupedBars max={Math.max(0.3, ...audit.batch.within_cell_type.flatMap((w) => covs.map((k) => w.variance_explained[k]?.weighted_r2 ?? 0)))}
                  caption="Share of PCA variance explained within each major cell type"
                  groups={[{ label: "all cells", values: [...covs, "cell_type"].map((k) => ({ name: COV_LABEL(k, label), value: audit.batch.overall[k]?.weighted_r2 ?? 0 })) },
                    ...audit.batch.within_cell_type.map((w) => ({ label: w.cell_type, values: covs.map((k) => ({ name: COV_LABEL(k, label), value: w.variance_explained[k]?.weighted_r2 ?? 0 })) }))]} />
                <div>
                  <table>
                    <thead><tr><th>Cell type</th><th>Donors</th>{["donor", label, "sex"].filter((k) => covs.includes(k)).map((k) => <th key={k}>Clustered by {COV_LABEL(k, label)}</th>)}</tr></thead>
                    <tbody>
                      {audit.batch.within_cell_type.map((w) => (
                        <tr key={w.cell_type}>
                          <td>{w.cell_type}<span className="id">{w.n_cells} cells</span></td>
                          <td className="num">{w.n_donors}</td>
                          {["donor", label, "sex"].filter((k) => covs.includes(k)).map((k) => {
                            const r = w.mixing[k]?.ratio;
                            return <td key={k} className="num">{r === null || r === undefined ? <span className="muted">{w.mixing[k]?.reason ?? "—"}</span> : <span className={r > 2 ? "tone-text-fault" : ""}>{r.toFixed(1)}×</span>}</td>;
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="caption">How many times more often a cell's 30 nearest neighbours share its donor (or stage, or sex) than random mixing would give. 1× is well mixed.</p>
                  <p className="caption">
                    Donor level ({audit.batch.confounding.n_donors} donors): {Object.entries(audit.batch.confounding.nested_in_donor).filter(([, v]) => v).map(([k]) => COV_LABEL(k, label)).join(", ") || "nothing"} fixed within each donor.{" "}
                    {audit.batch.confounding.cramers_v.filter((r) => r.v !== null).map((r) => `${COV_LABEL(r.a, label)} and ${COV_LABEL(r.b, label)}: Cramer's V ${r.v!.toFixed(2)}`).join("; ")}.
                  </p>
                </div>
              </div>
            </Panel>
          </>
        ) : (
          <Panel id="audit" title="Cell audit">
            <Empty>No single-cell audit yet. Run <code className="cmd">genesis-x run data.single_cell_audit --dataset tms_liver_smartseq2</code>.</Empty>
          </Panel>
        )}

        <Panel title="Can these datasets be combined?" caption={c ? `Run ${c.run_id}, ${when(c.created_at)}. Each use has stated requirements; a pair qualifies only if all are met. Read from metadata only.` : undefined}>
          {c ? (
            <>
              <table>
                <thead><tr><th>Pair</th>{Object.keys(USE_LABEL).map((u) => <th key={u}>{USE_LABEL[u]}</th>)}<th>Shared</th></tr></thead>
                <tbody>
                  {c.pairs.map((p) => {
                    const A = c.datasets.find((d) => d.key === p.a)!;
                    const B = c.datasets.find((d) => d.key === p.b)!;
                    const name = profileName;
                    return (
                      <tr key={`${p.a}-${p.b}`}>
                        <td>{name(A)} and {name(B)}<span className="id">{A.dataset} · {B.dataset}</span></td>
                        {Object.keys(USE_LABEL).map((u) => {
                          const v = p.uses[u];
                          const why = [...v.unmet, ...v.not_checkable].map((id) => p.requirements.find((r) => r.id === id)).filter(Boolean).map((r) => `${r!.status === "unmet" ? "fails" : "can't check"} "${r!.text}": ${r!.detail}`).join("; ");
                          return <td key={u}>{v.ok ? <span className="pill tone-live">Yes</span> : <span className="pill tone-fault" title={why}>No</span>}{v.ok ? null : <span className="id">{why}</span>}</td>;
                        })}
                        <td className="muted">{p.shared_donors.length} donors, {p.shared_stages.length} stages, genes {Math.round(p.gene_jaccard * 100)}%</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <div className="grid-2">
                <div>
                  <h3 className="frontier-sub">Stage labels harmonised</h3>
                  <table>
                    <thead><tr><th>As written</th><th>Harmonised</th></tr></thead>
                    <tbody>{c.stage_harmonisation.map((s) => <tr key={s.source}><td><code>{s.source}</code></td><td>{s.canonical ?? <span className="muted">not parsed</span>}</td></tr>)}</tbody>
                  </table>
                </div>
                <div>
                  <h3 className="frontier-sub">Cell types mapped to the Cell Ontology</h3>
                  <table>
                    <thead><tr><th>Dataset</th><th>Mapped</th><th>Unmapped</th></tr></thead>
                    <tbody>
                      {c.datasets.map((d) => {
                        const un = d.cell_type_map.filter((x) => !x.cl_id);
                        return <tr key={d.key}><td>{profileName(d)}<span className="id">{d.n_cells.toLocaleString("en-US")} cells, {d.donors.length} donors{d.is_primary_data.includes("False") ? ", not primary data (also published elsewhere in CELLxGENE)" : ""}</span></td>
                          <td className="num">{d.cell_type_map.length - un.length} of {d.cell_type_map.length}</td><td className="muted">{un.map((x) => x.label).join(", ") || "none"}</td></tr>;
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : <Empty>No compatibility report yet. Run <code className="cmd">genesis-x run data.compatibility</code>.</Empty>}
        </Panel>

        <Panel title="Harmonised pseudobulk" caption={pb ? `Run ${pb.run_id}, ${when(pb.created_at)}. ${pb.n_profiles} donor-level profiles on ${pb.n_genes_shared.toLocaleString("en-US")} shared genes; groups need at least ${pb.min_cells} cells.` : undefined}>
          {pb ? (
            <table>
              <thead><tr><th>Tissue</th><th>Cell type</th><th>Profiles</th><th>Donors</th><th>Stages</th></tr></thead>
              <tbody>{[...pb.groups].sort((a, b) => b.donors - a.donors || a.tissue.localeCompare(b.tissue)).slice(0, 24).map((g) => (
                <tr key={`${g.tissue}-${g.cell_type}`}><td>{g.tissue}</td><td>{g.cell_type}</td><td className="num">{g.profiles}</td><td className="num">{g.donors}</td><td className="num">{g.stages}</td></tr>
              ))}</tbody>
            </table>
          ) : <Empty>No harmonised pseudobulk yet. Run <code className="cmd">genesis-x run data.harmonised_pseudobulk</code>.</Empty>}
        </Panel>

        <Panel title="DNA methylation arrays" caption={m ? `Run ${m.run_id}, ${when(m.created_at)}. ${m.series.title ?? ""} (${m.series.geo_accession ?? ""}).` : undefined}>
          {m ? (
            <>
              <p className="nested-verdict"><Status value={m.qc_status} /> {m.n_samples} samples, {m.n_probes.toLocaleString("en-US")} probes; {(m.missing.total_fraction * 100).toFixed(2)}% of values missing; {m.missing.probes_over_threshold.toLocaleString("en-US")} probes and {m.missing.samples_over_threshold.length} samples over the missingness limit; {m.atypical_samples.length} atypical samples.</p>
              <div className="grid-2">
                {m.age_column && m.metadata[m.age_column]?.histogram ? (
                  <Histogram edges={m.metadata[m.age_column].histogram!.edges} series={[{ name: "people", counts: m.metadata[m.age_column].histogram!.counts }]} xLabel="age (years)"
                    caption={`Ages ${m.metadata[m.age_column].min} to ${m.metadata[m.age_column].max}, median ${m.metadata[m.age_column].median}.`} />
                ) : null}
                <Histogram edges={m.beta_histogram.edges} series={[{ name: "values", counts: m.beta_histogram.counts }]} xLabel="beta value" share caption="Beta values pile up near 0 and 1, as a working 450k array should." />
              </div>
              <table>
                <thead><tr><th>Sample attribute</th><th>Levels</th></tr></thead>
                <tbody>{Object.entries(m.metadata).filter(([, v]) => v.kind === "category").map(([k, v]) => (
                  <tr key={k}><td>{k.replaceAll("_", " ")}</td><td className="muted">{Object.entries(v.levels ?? {}).slice(0, 10).map(([l, n]) => `${l} ${n}`).join(", ")}{(v.n_levels ?? 0) > 10 ? ", …" : ""}</td></tr>
                ))}</tbody>
              </table>
            </>
          ) : <Empty>No methylation array checked yet. Register the GSE40279 series matrix and run <code className="cmd">genesis-x run data.methylation_qc --dataset hannum_methylation</code>.</Empty>}
        </Panel>

        {audit ? (
          <Panel title="What the audit can and can't say">
            <ul className="notes">{[...audit.limitations, ...(c?.limitations ?? [])].map((l) => <li key={l}>{l}</li>)}</ul>
          </Panel>
        ) : null}

        <Panel title="Getting more data" caption="Downloads run on your computer (WSL); the manifest lists 48 sources with their licenses">
          <ul className="notes">
            <li>See sizes before downloading: <span className="cmd">genesis-x data fetch --tier 2 --dry-run</span></li>
            <li>Download and register: <span className="cmd">genesis-x data fetch --tier 1 --register</span></li>
            <li>Choose one file of a multi-file dataset with <span className="cmd">--version</span>, for example <span className="cmd">genesis-x run data.single_cell_audit --dataset tms_facs_all_tissues --version bone_marrow</span>.</li>
            <li>Files already on disk are never overwritten without --force, and error pages are rejected instead of saved.</li>
          </ul>
        </Panel>
      </div>
    </>
  );
}
