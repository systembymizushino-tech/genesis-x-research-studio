import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { NestedCvPanels, type NestedCvReport } from "@/components/NestedCv";
import type { GaugeMetric } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api, type Model, type RunDetail, type RunReport } from "@/lib/api";
import { pct } from "@/lib/format";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface AgingHealth {
  predictions_enabled: boolean;
  status: string;
  message?: string;
  model_version_id?: string;
  lifecycle?: string;
  validation?: { status: string; independent_validation: boolean };
}

interface TrainingReport {
  protocol: string;
  train_donors: string[];
  heldout_donors: string[];
  classes: string[];
  cell_level_metrics: { n: number; accuracy: number; balanced_accuracy: number };
  donor_level_metrics: { n: number; accuracy: number };
  baseline: { name: string; predicted_label: string; accuracy: number };
  calibration?: { expected_calibration_error_cell_level?: number };
  limitations?: string[];
}

type Num = number | undefined;

interface Benchmark {
  id: string;
  title: string;
  status: string;
  unit_of_analysis: string;
  protocols: { workflow: string; description: string }[];
  baselines: string[];
  metrics: string[];
  limitations: string[];
}

async function latest(workflow: string) {
  const runs = await api<{ items: RunDetail[] }>(`/workflows/runs?workflow_id=${encodeURIComponent(workflow)}&state=succeeded&limit=1`);
  return runs.ok ? runs.data.items[0] ?? null : null;
}

async function summary(runId: string | undefined, resultType: string) {
  if (!runId) return null;
  const report = await api<RunReport>(`/reports/runs/${encodeURIComponent(runId)}`);
  if (!report.ok) return null;
  return (report.data.results.find((r) => r.result_type === resultType)?.summary ?? null) as Record<string, unknown> | null;
}

export default async function ModelsPage() {
  const [models, aging, trainRun, allRun, pbRun, gsRun, nested, benchmarks] = await Promise.all([
    api<{ items: Model[] }>("/models"),
    api<AgingHealth>("/aging/health"),
    latest("aging.train_stage_classifier"),
    latest("aging.evaluate_all_donor_splits"),
    latest("aging.pseudobulk_evaluation"),
    latest("aging.gene_stability_audit"),
    api<NestedCvReport>("/benchmarks/nested-cv"),
    api<{ items: Benchmark[] }>("/benchmarks"),
  ]);
  if (!models.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Models and AGE-X" lede="The model registry comes from the platform API, which isn't answering.">
          <ApiError code={models.code} message={models.message} />
        </Hero>
      </>
    );
  }

  const trainDetail = trainRun ? await api<RunDetail>(`/workflows/runs/${trainRun.id}`) : null;
  const steps = (trainDetail?.ok ? trainDetail.data.outputs?.steps : undefined) as Record<string, { report?: TrainingReport }> | undefined;
  const report = steps?.train_and_evaluate?.report;
  const [allSummary, pbSummary, gsSummary] = await Promise.all([
    summary(allRun?.id, "age_x_all_donor_evaluation"),
    summary(pbRun?.id, "age_x_pseudobulk_evaluation"),
    summary(gsRun?.id, "age_x_gene_stability_audit"),
  ]);
  const allDonor = (allSummary?.donor_level as { accuracy?: { mean?: number; std?: number; n_folds?: number } } | undefined)?.accuracy;
  const pbAccuracy = pbSummary?.accuracy as Num;
  const pbN = pbSummary?.n as Num;

  const gauge: GaugeMetric[] = [];
  if (report) {
    gauge.push({ id: "baseline", label: "Majority-class baseline, held-out donors", value: report.baseline.accuracy, tone: "warn", explain: "Always predicting the most common age class. A useful model has to beat this." });
    gauge.push({ id: "cells", label: "Cells classified correctly, single split", value: report.cell_level_metrics.accuracy, tone: "live", explain: `Share of the ${report.cell_level_metrics.n} cells from the three held-out mice given the right age stage. Cells from one mouse are not independent, so donor-level numbers matter more.` });
    gauge.push({ id: "donors", label: "Held-out donors correct, single split", value: report.donor_level_metrics.accuracy, tone: "live", explain: "Each held-out mouse counts once, by the majority vote of its cells. With three mice this is very uncertain." });
  }
  if (allDonor?.mean !== undefined) gauge.push({ id: "folds", label: `Donors correct, mean of ${allDonor.n_folds ?? 24} splits`, value: allDonor.mean, tone: "live", explain: `Every combination of one held-out mouse per age class, ${allDonor.n_folds ?? 24} in all. The splits share training mice, so they are not independent replications.` });
  if (pbAccuracy !== undefined) gauge.push({ id: "pseudobulk", label: "Donors correct, hepatocyte pseudobulk", value: pbAccuracy, tone: "live", explain: "Hepatocyte expression averaged per mouse, then each mouse left out in turn. Removes cell-count imbalance between mice." });

  const versions = models.data.items.flatMap((m) =>
    m.versions.map((v) => ({
      id: v.id,
      label: `${m.name} ${v.version}`,
      lifecycle: v.lifecycle,
      validation: `${v.validation.status}${v.validation.independent_validation ? ", independent" : ", not independent"}`,
      artifact: v.artifact_uri,
      created: v.created_at,
      limitations: v.limitations,
    })),
  );
  const donors = report ? [...report.train_donors.map((id) => ({ id, heldout: false })), ...report.heldout_donors.map((id) => ({ id, heldout: true }))] : [];
  const readings = [
    { value: aging.ok && aging.data.lifecycle ? aging.data.lifecycle.replaceAll("_", " ") : versions[0]?.lifecycle ?? "none", label: "AGE-X lifecycle stage" },
    { value: report ? `${Math.round(report.donor_level_metrics.accuracy * report.donor_level_metrics.n)} of ${report.donor_level_metrics.n}` : "—", label: "held-out donors correct" },
    { value: allDonor?.mean !== undefined ? pct(allDonor.mean) : "—", label: "mean donor accuracy, all splits" },
    { value: report ? pct(report.baseline.accuracy) : "—", label: "baseline to beat" },
  ];

  return (
    <>
      <Projection
        spec={{
          scene: "lifecycle",
          versions,
          gauge,
          donors,
          callouts: leftColumn(readings.map((r, i) => ({ id: `g${i}`, ...r, tone: i === 3 ? "warn" : "live" })), -2.35, 2.1, 1.25),
        }}
      />
      <Hero
        title="Models and AGE-X"
        lede="Model versions orbit their lifecycle stage on the outer ring. At the centre is AGE-X's validation on nine mice: each arc is one accuracy measure, and the amber arc is the majority-class baseline it has to beat. Amber points are the held-out donors."
        readings={readings}
      />
      <div className="stack">
        <div className="grid-2">
          <Panel title="AGE-X age-stage classifier" caption="Predicts recorded chronological age-stage labels only. It does not measure biological age, senescence or rejuvenation.">
            {!report ? (
              <Empty>No evaluated run yet. Run aging.train_stage_classifier on the registered liver dataset.</Empty>
            ) : (
              <>
                {gauge.slice().reverse().map((m) => (
                  <div className="meter" key={m.id}>
                    <span>{m.label}</span>
                    <span className="num">{pct(m.value)}</span>
                    <div className={`meter-bar${m.tone === "warn" ? " tone-warn" : ""}`}><span style={{ width: `${Math.round(m.value * 100)}%` }} /></div>
                  </div>
                ))}
                <p className="caption" style={{ marginTop: 16 }}>
                  {report.protocol}. Held out: {report.heldout_donors.join(", ")}.
                  {report.calibration?.expected_calibration_error_cell_level !== undefined
                    ? ` Calibration error ${report.calibration.expected_calibration_error_cell_level.toFixed(2)}: the probabilities are overconfident.`
                    : ""}
                </p>
              </>
            )}
          </Panel>
          <Panel title="What the numbers can and can't support" caption="Evidence stage E1: computationally supported, no independent cohort yet">
            <ul className="notes">
              {(report?.limitations ?? []).slice(0, 3).map((l) => <li key={l}>{l}</li>)}
              {gsSummary ? <li>{String(gsSummary.genes_selected_in_every_fold)} genes were selected in every one of {String(gsSummary.n_folds)} leave-one-donor-out folds, out of {String(gsSummary.unique_genes_selected)} ever selected.</li> : null}
              {pbN !== undefined ? <li>The pseudobulk check uses {pbN} donors; with two to four donors per class, none of this generalises yet.</li> : null}
              <li>Moving to E2 needs an independent cohort: the GTEx v10 and Tabula Muris Senis all-tissue downloads.</li>
            </ul>
          </Panel>
        </div>
        <NestedCvPanels report={nested.ok ? nested.data : null} />
        <Panel title="Benchmarks" caption="Each benchmark declares its unit of analysis, protocols, baselines and metrics before any result claims performance">
          {!benchmarks.ok || benchmarks.data.items.length === 0 ? (
            <Empty>No benchmarks are defined.</Empty>
          ) : (
            <table>
              <thead><tr><th>Benchmark</th><th>Unit</th><th>Protocols</th><th>Baselines</th><th>Metrics</th></tr></thead>
              <tbody>
                {benchmarks.data.items.map((b) => (
                  <tr key={b.id}>
                    <td>{b.title}<span className="id">{b.id}</span></td>
                    <td className="muted">{b.unit_of_analysis}</td>
                    <td>
                      <ul className="notes">
                        {b.protocols.map((p) => <li key={p.workflow}><code>{p.workflow}</code></li>)}
                      </ul>
                    </td>
                    <td className="muted">{b.baselines.join(", ").replaceAll("_", " ")}</td>
                    <td className="muted">{b.metrics.join(", ").replaceAll("_", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
        <Panel title="Registered models" caption="Being registered never authorises use: research inference needs an evaluated version, production needs one approved for a stated scope">
          {models.data.items.length === 0 ? (
            <Empty>No models yet. Run the aging.train_stage_classifier workflow on a registered dataset version.</Empty>
          ) : (
            <table>
              <thead><tr><th>Model version</th><th>Lifecycle</th><th>Validation</th><th>Artifact</th><th>Created</th></tr></thead>
              <tbody>
                {models.data.items.flatMap((m) =>
                  m.versions.map((v) => (
                    <HighlightOnHover key={v.id} id={v.id}>
                      <td>{m.name} <span className="muted">{v.version}</span><span className="id">{v.id}</span></td>
                      <td><Status value={v.lifecycle} /></td>
                      <td className="muted">{v.validation.status}{v.validation.independent_validation ? ", independent" : ", not independent"}</td>
                      <td><code>{v.artifact_uri}</code></td>
                      <td className="muted">{when(v.created_at)}</td>
                    </HighlightOnHover>
                  )),
                )}
              </tbody>
            </table>
          )}
        </Panel>
      </div>
    </>
  );
}
