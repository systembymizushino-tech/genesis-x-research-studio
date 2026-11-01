import { Empty, Panel, Status, when } from "@/components/ui";
import { pct } from "@/lib/format";

/* Domain 18, R-1: the nested cross-validation report served at /benchmarks/nested-cv. */

type Counts = Record<string, number>;

interface InnerFold {
  index: number;
  validation_groups: string[];
  train_groups: string[];
  train_groups_per_class: Counts;
  feasible: boolean;
  reasons: string[];
}

interface OuterFold {
  index: number;
  heldout_groups: string[];
  heldout_classes: string[];
  train_groups: string[];
  train_groups_per_class: Counts;
  feasible: boolean;
  reasons: string[];
  inner: InnerFold[];
}

interface Plan {
  classes: string[];
  feasible: boolean;
  group_labels: Record<string, string>;
  groups_per_class: Counts;
  n_outer_folds: number;
  n_inner_folds: number;
  n_infeasible_inner_folds: number;
  requirement: string;
  outer: OuterFold[];
}

interface Metrics {
  n: number;
  accuracy: number;
  balanced_accuracy: number;
  per_class_recall: Record<string, number>;
}

interface Comparison {
  reference_run_id: string;
  recorded_at?: string;
  status: string;
  payload_sha256_verified: boolean;
  settings_match: boolean;
  predictions_identical: boolean;
  metrics_identical: boolean;
  prediction_differences: unknown[];
  metric_differences: unknown[];
}

export interface NestedCvReport {
  available: boolean;
  message?: string;
  run_id?: string;
  created_at?: string;
  status: string;
  cell_type: string;
  selection_metric: string;
  secondary_metric: string;
  effective_sample_size: { n_donors: number; n_cells: number; donors_per_class: Counts; cells_per_class: Counts; note: string };
  feasibility: { explanation: string; nested: Plan; single_level: Plan };
  fixed_configuration_check: {
    status: string;
    description: string;
    params: { max_features: number };
    metrics: Metrics;
    baseline: Metrics & { note?: string };
    n_recorded_runs_compared: number;
    comparisons: Comparison[];
    predictions: { group_id?: string; donor_id?: string; observed_label: string; predicted_label: string; correct: boolean }[];
  };
  descriptive_sweep: { descriptive_only: boolean; selection_permitted: boolean; note: string; settings: { params: { max_features: number }; metrics: Metrics }[] };
  nested: {
    metrics: Metrics;
    choice_stability: { distinct_settings_chosen: number; times_chosen: { params: { max_features?: number }; outer_folds: number }[] };
    naive_comparison?: { naive_best_of_grid: number; optimism_gap: number; note: string };
  } | null;
  limitations: string[];
}

/** "20 month-old stage and over" -> "20+ mo"; unknown label shapes pass through. */
export function shortStage(label: string): string {
  return label.replace(/ month-old stage and over$/, "+ mo").replace(/ month-old stage$/, " mo");
}

function byAge(a: string, b: string) {
  return (parseInt(a, 10) || 0) - (parseInt(b, 10) || 0) || a.localeCompare(b);
}

function perClass(counts: Counts, classes: string[]) {
  return classes.map((c) => counts[c] ?? 0).join(" / ");
}

const REASON: Record<string, string> = {
  inner_training_lacks_class: "an inner training set has no donor of",
  outer_training_lacks_class: "the training set has no donor of",
  inner_validation_lacks_class: "no inner validation donor of",
};

function reasonText(reason: string) {
  const [code, cls] = reason.split(":");
  return `${REASON[code] ?? code.replaceAll("_", " ")}${cls ? ` ${shortStage(cls)}` : ""}`;
}

/** Donor columns grouped by stage; rows are outer folds. */
function FoldPlan({ plan }: { plan: Plan }) {
  const classes = [...plan.classes].sort(byAge);
  const donors = classes.flatMap((c) => Object.keys(plan.group_labels).filter((g) => plan.group_labels[g] === c).sort());
  return (
    <table className="fold-plan">
      <caption className="sr-only">Outer folds by donor. Each row holds out one donor; the last column says whether tuning inside that fold keeps every stage in training.</caption>
      <thead>
        <tr>
          <th rowSpan={2} scope="col">Outer fold</th>
          {classes.map((c) => (
            <th key={c} colSpan={plan.groups_per_class[c]} scope="colgroup" className="fold-stage">{shortStage(c)}</th>
          ))}
          <th rowSpan={2} scope="col">Training donors per stage<br /><span className="muted">{classes.map(shortStage).join(" / ")}</span></th>
          <th rowSpan={2} scope="col">Tuning inside this fold</th>
        </tr>
        <tr>
          {donors.map((d) => <th key={d} scope="col" className="fold-donor">{d}</th>)}
        </tr>
      </thead>
      <tbody>
        {plan.outer.map((f) => {
          const thinnest = Math.min(...f.inner.flatMap((i) => classes.map((c) => i.train_groups_per_class[c] ?? 0)));
          const blocked = f.inner.filter((i) => !i.feasible);
          return (
            <tr key={f.index} className={f.feasible ? undefined : "fold-blocked"}>
              <td className="num">{f.index}</td>
              {donors.map((d) => (
                <td key={d} className="fold-cell">
                  {f.heldout_groups.includes(d)
                    ? <span className="fold-mark fold-out" title={`${d} held out`}><span className="sr-only">held out</span></span>
                    : <span className="fold-mark fold-train" title={`${d} in training`}><span className="sr-only">training</span></span>}
                </td>
              ))}
              <td className="num">{perClass(f.train_groups_per_class, classes)}</td>
              <td>
                {f.feasible ? <span className="pill tone-live">Possible</span> : <span className="pill tone-fault">Not possible</span>}
                <details className="fold-inner">
                  <summary>{f.inner.length} inner folds{f.feasible ? `; thinnest stage has ${thinnest} training donor${thinnest === 1 ? "" : "s"}` : `; ${blocked.length} blocked`}</summary>
                  <ul className="notes">
                    {f.inner.map((i) => (
                      <li key={i.index} className={i.feasible ? undefined : "fold-inner-blocked"}>
                        Validate on {i.validation_groups.join(", ")}; train on {perClass(i.train_groups_per_class, classes)}
                        {i.feasible ? "" : `: ${i.reasons.map(reasonText).join("; ")}`}
                      </li>
                    ))}
                  </ul>
                </details>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function NestedCvPanels({ report }: { report: NestedCvReport | null }) {
  if (!report || !report.available) {
    return (
      <Panel title="Can AGE-X's settings be tuned without fooling ourselves?" caption="Nested donor-level cross-validation (Domain 18)">
        <Empty>{report?.message ?? "No nested cross-validation report yet. Run reliability.nested_cv on the registered liver dataset."}</Empty>
      </Panel>
    );
  }
  const plan = report.feasibility.nested;
  const classes = [...plan.classes].sort(byAge);
  const ess = report.effective_sample_size;
  const fixed = report.fixed_configuration_check;
  const sweep = report.descriptive_sweep;
  const infeasible = report.status === "nested_tuning_infeasible";
  const matched = fixed.comparisons.filter((c) => c.predictions_identical && c.metrics_identical && c.payload_sha256_verified).length;

  return (
    <>
      <Panel
        title="Can AGE-X's settings be tuned without fooling ourselves?"
        caption={<>Nested cross-validation picks a setting using only the training donors of each fold, then scores it on the held-out donor. It needs at least 3 donors in every stage. Run <code>{report.run_id}</code>, {when(report.created_at ?? "")}.</>}
        action={infeasible ? <span className="pill tone-fault">Nested tuning not possible here</span> : <Status value="evaluated" />}
      >
        <p className="nested-verdict">
          {infeasible
            ? `${plan.outer.filter((f) => !f.feasible).length} of ${plan.n_outer_folds} outer folds can't keep every stage in training while tuning, so no nested accuracy is reported. No fold was skipped.`
            : `Every one of the ${plan.n_outer_folds} outer folds keeps every stage in training while tuning.`}
        </p>
        <dl className="ess">
          <div><dt>Independent units</dt><dd>{ess.n_donors} donors</dd></div>
          <div><dt>{report.cell_type.charAt(0).toUpperCase() + report.cell_type.slice(1)} cells</dt><dd>{ess.n_cells.toLocaleString("en")}</dd></div>
          {classes.map((c) => (
            <div key={c}><dt>{shortStage(c)}</dt><dd>{ess.donors_per_class[c]} donors, {ess.cells_per_class[c]} cells</dd></div>
          ))}
        </dl>
        <FoldPlan plan={plan} />
        <p className="caption" style={{ marginTop: 12 }}>
          <span className="fold-mark fold-out" aria-hidden /> held out&ensp;<span className="fold-mark fold-train" aria-hidden /> training.{" "}
          Leaving one donor out at both levels keeps every stage in every inner training set only if every stage has at least 3 donors; here the stages have{" "}
          {classes.map((c) => `${plan.groups_per_class[c]} (${shortStage(c)})`).join(", ")}. {ess.note}
        </p>
        {report.nested ? (
          <>
            <div className="meter" style={{ marginTop: 16 }}>
              <span>Nested balanced accuracy (primary)</span><span className="num">{pct(report.nested.metrics.balanced_accuracy)}</span>
              <span>Nested accuracy (secondary)</span><span className="num">{pct(report.nested.metrics.accuracy)}</span>
            </div>
            <p className="caption">
              Settings chosen inside the folds:{" "}
              {report.nested.choice_stability.times_chosen.map((t) => `${t.params.max_features ?? JSON.stringify(t.params)} genes in ${t.outer_folds} fold${t.outer_folds === 1 ? "" : "s"}`).join(", ")}.
              {report.nested.naive_comparison ? ` Picking the best setting on the same folds would have reported ${pct(report.nested.naive_comparison.naive_best_of_grid)}. ${report.nested.naive_comparison.note}` : ""}
            </p>
          </>
        ) : null}
      </Panel>

      <div className="grid-2">
        <Panel
          title={`The recorded ${fixed.params.max_features}-gene result, rechecked`}
          caption="An independent evaluation-loop check that shares Domain 02's model-fitting code. It is not an independent scientific replication: same data, same model code."
          action={<span className={`pill tone-${fixed.status === "matches_all_recorded_runs" ? "live" : "fault"}`}>{matched} of {fixed.n_recorded_runs_compared} recorded runs match</span>}
        >
          <div className="meter">
            <span>Balanced accuracy, held-out donors</span><span className="num">{pct(fixed.metrics.balanced_accuracy)}</span>
          </div>
          <div className="meter">
            <span>Accuracy, held-out donors</span><span className="num">{pct(fixed.metrics.accuracy)}</span>
          </div>
          <div className="meter">
            <span>Majority-class baseline</span><span className="num">{pct(fixed.baseline.accuracy)}</span>
          </div>
          {fixed.baseline.note ? <p className="caption">{fixed.baseline.note}</p> : null}
          <table style={{ marginTop: 14 }}>
            <thead><tr><th>Held-out donor</th><th>Recorded stage</th><th>Predicted</th></tr></thead>
            <tbody>
              {fixed.predictions.map((p) => {
                const donor = p.donor_id ?? p.group_id ?? "";
                return (
                  <tr key={donor}>
                    <td>{donor}</td>
                    <td className="muted">{shortStage(p.observed_label)}</td>
                    <td>{p.correct ? shortStage(p.predicted_label) : <span className="pill tone-warn">{shortStage(p.predicted_label)}</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <ul className="notes" style={{ marginTop: 14 }}>
            {fixed.comparisons.map((c) => (
              <li key={c.reference_run_id}>
                <code>{c.reference_run_id}</code>{c.recorded_at ? ` (${when(c.recorded_at)})` : ""}:{" "}
                {c.payload_sha256_verified ? "file checksum verified" : "file checksum not verified"};{" "}
                {c.predictions_identical ? "every prediction identical" : `${c.prediction_differences.length} predictions differ`};{" "}
                {c.metrics_identical ? "metrics identical" : `${c.metric_differences.length} metrics differ`}.
              </li>
            ))}
          </ul>
        </Panel>

        <Panel
          title="Gene count, swept for description only"
          caption="Each setting is scored on the same held-out donors, so this table can't pick a setting: the best-looking row would be optimistically biased. No setting is selected or promoted."
          action={<span className="pill tone-quiet">Descriptive only</span>}
        >
          <table>
            <thead>
              <tr>
                <th>Genes kept</th><th>Balanced accuracy</th><th>Accuracy</th>
                {classes.map((c) => <th key={c}>Recall, {shortStage(c)}</th>)}
              </tr>
            </thead>
            <tbody>
              {sweep.settings.map((s) => (
                <tr key={s.params.max_features}>
                  <td className="num">{s.params.max_features.toLocaleString("en")}</td>
                  <td className="num">{pct(s.metrics.balanced_accuracy)}</td>
                  <td className="num">{pct(s.metrics.accuracy)}</td>
                  {classes.map((c) => <td key={c} className="muted">{pct(s.metrics.per_class_recall[c] ?? 0)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="caption" style={{ marginTop: 12 }}>
            Listed in the order the grid was fixed before the run. {sweep.selection_permitted ? "" : "Selection is not permitted from this table."}
          </p>
        </Panel>
      </div>

      <Panel title="What this check can and can't support" caption="Exploratory evaluation, not a performance claim">
        <ul className="notes">
          {report.limitations.map((l) => <li key={l}>{l}</li>)}
        </ul>
      </Panel>
    </>
  );
}
