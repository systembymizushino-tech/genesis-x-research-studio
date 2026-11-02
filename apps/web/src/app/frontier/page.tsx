import { CoverageChart, type CoveragePoint, SetSizeChart } from "@/components/FrontierCharts";
import { CalibrationCalculator, ConformalSwitch } from "@/components/FrontierControls";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { FrontierDonor, FrontierStar, FrontierStatus } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface Criterion { kind: string; text: string; status: FrontierStatus; summary: string; evidence: string[] }
interface Entry {
  id: string; title: string; short?: string; field: string; domains: number[]; status: string; question: string; notes: string | null;
  advance: Criterion[]; kill: Criterion[]; advance_met: number; advance_total: number; kill_triggered: number; kill_total: number;
  review_flag: "kill_criteria_triggered" | "advance_criteria_met" | null; review_reason: string | null;
}
interface Horizon { entries: Entry[]; n_entries: number; flags: Record<string, string>; limitations: string[] }
interface Item { id: string; label: string; score: number; threshold: number | null; finite: boolean; set: string[]; covered: boolean; size: number; probabilities: Record<string, number> }
interface Run {
  alpha: number; score: string; n: number; calibration_n_per_item: number; target_coverage: number; empirical_coverage: number; covered: number; mean_set_size: number;
  informative_sets: number; empty_sets?: number; all_thresholds_infinite: boolean; minimum_n_for_finite_threshold: number; coverage_interval_95: [number, number]; items: Item[];
}
interface Loo { donor_id: string; label: string; predicted: string; probabilities: number[] }
interface Conformal {
  available: boolean; message?: string; result_id?: string; run_id?: string; created_at?: string; cell_type?: string; classes: string[]; n_donors: number; calibration_n_per_donor: number;
  alphas: number[]; scores: string[]; runs: Run[]; finite_threshold_alphas: number[]; minimum_donors_needed: Record<string, number>; verdict: string; loo_predictions: Loo[]; limitations: string[];
}
interface CalSize { alpha: number; minimum_calibration_items: number; minimum_items_with_one_held_out: number; rule: string }

const WORD: Record<FrontierStatus, string> = { met: "Met", not_met: "Not met", triggered: "Triggered", not_triggered: "Not triggered", no_source: "No source yet", needs_person: "Needs a person" };
const TONE: Record<FrontierStatus, string> = { met: "live", not_met: "quiet", triggered: "fault", not_triggered: "quiet", no_source: "ghost", needs_person: "valid" };
const RULE_ALPHAS = [0.05, 0.1, 0.2, 0.3];

function stage(c: string) {
  return c.replace(/-?month-old stage/i, " months").replace(/ and over/i, "+").replace(/\s+/g, " ").trim();
}

function domainHref(n: number): string | null {
  return ({ 2: "/models", 4: "/causal", 8: "/experiments", 9: "/quantum", 18: "/models", 22: "/lab", 23: "/readiness", 24: "/portfolio" } as Record<number, string>)[n] ?? null;
}

function CriterionRow({ c }: { c: Criterion }) {
  return (
    <li className={`frontier-crit s-${c.status}`}>
      <div className="next-head">
        <span className={`pill tone-${TONE[c.status]}`}>{WORD[c.status]}</span>
        <strong>{c.text}</strong>
      </div>
      <p className="muted">{c.summary}</p>
      {c.evidence.length ? <p className="caption">Evidence: {c.evidence.map((e) => <code key={e} className="frontier-ref">{e}</code>)}</p> : null}
    </li>
  );
}

export default async function FrontierPage({ searchParams }: { searchParams: Promise<{ entry?: string; alpha?: string; score?: string }> }) {
  const q = await searchParams;
  const [h, c, ...sizes] = await Promise.all([
    api<Horizon>("/frontier/horizon"),
    api<Conformal>("/frontier/conformal"),
    ...RULE_ALPHAS.map((a) => api<CalSize>(`/frontier/conformal/calibration-size?alpha=${a}`)),
  ]);
  if (!h.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Frontier" lede="The horizon register comes from the platform API, which isn't answering.">
          <ApiError code={h.code} message={h.message} />
        </Hero>
      </>
    );
  }
  const hz = h.data;
  const conf = c.ok && c.data.available ? c.data : null;
  const alpha = conf?.alphas.includes(Number(q.alpha)) ? Number(q.alpha) : conf?.alphas.includes(0.2) ? 0.2 : conf?.alphas[0] ?? 0.2;
  const score = conf?.scores.includes(q.score ?? "") ? q.score! : conf?.scores.includes("lac") ? "lac" : conf?.scores[0] ?? "lac";
  const run = conf?.runs.find((r) => r.alpha === alpha && r.score === score) ?? null;
  // Stages in age order (the report sorts them as text).
  const classes = [...(conf?.classes ?? [])].sort((a, b) => (parseFloat(a) || 0) - (parseFloat(b) || 0));
  const loo = new Map((conf?.loo_predictions ?? []).map((l) => [l.donor_id, l]));

  const stars: FrontierStar[] = hz.entries.map((e) => ({
    id: e.id, title: e.title, short: e.short ?? e.title, field: e.field, domains: e.domains, flag: e.review_flag,
    criteria: [...e.advance.map((x) => ({ side: "advance" as const, text: x.text, status: x.status, summary: x.summary })), ...e.kill.map((x) => ({ side: "kill" as const, text: x.text, status: x.status, summary: x.summary }))],
  }));
  const donors: FrontierDonor[] = (run?.items ?? []).map((it) => ({ id: it.id, label: it.label, set: it.set, covered: it.covered, finite: it.finite, probabilities: it.probabilities }));
  const needed90 = conf ? conf.minimum_donors_needed["0.1"] ?? null : null;
  const all = hz.entries.flatMap((e) => [...e.advance, ...e.kill]);
  const scored = all.filter((x) => x.status !== "no_source" && x.status !== "needs_person").length;
  const flagged = hz.entries.filter((e) => e.review_flag);
  const points: CoveragePoint[] = (conf?.runs ?? []).map((r) => ({
    score: r.score, alpha: r.alpha, coverage: r.empirical_coverage, lo: r.coverage_interval_95[0], hi: r.coverage_interval_95[1], covered: r.covered, n: r.n,
    meanSize: r.mean_set_size, empty: r.empty_sets ?? r.items.filter((i) => i.size === 0).length, finite: !r.all_thresholds_infinite,
  }));
  const readings = [
    { value: `${hz.n_entries}`, label: "frontier directions on the horizon register", tone: "live" as const },
    { value: `${scored} of ${all.length}`, label: "criteria the platform's records can score", tone: "live" as const },
    { value: flagged.length ? `${flagged.length} flagged` : "none flagged", label: flagged.length ? `for review: ${flagged.map((e) => e.title.toLowerCase()).join("; ")}` : "no entry has met or failed all its criteria", tone: flagged.some((e) => e.review_flag === "kill_criteria_triggered") ? ("fault" as const) : ("valid" as const) },
    conf
      ? { value: conf.finite_threshold_alphas.length ? `α ≥ ${Math.min(...conf.finite_threshold_alphas)}` : "none", label: `informative conformal sets with ${conf.n_donors} donors; 90% sets need ${needed90}`, tone: "warn" as const }
      : { value: "not run", label: "conformal sets for AGE-X donors", tone: "ghost" as const },
  ];
  const selected = hz.entries.find((e) => e.id === q.entry) ?? flagged[0] ?? hz.entries[0];
  const alphaLabel = `α = ${alpha}, ${score.toUpperCase()}`;
  const calSizes = sizes.filter((s): s is { ok: true; data: CalSize } => s.ok).map((s) => s.data);
  const wrong = (conf?.loo_predictions ?? []).filter((l) => l.predicted !== l.label);

  return (
    <>
      <Projection
        spec={{
          scene: "frontier", stars, donors, classes, needed: needed90, alphaLabel,
          callouts: leftColumn(readings.map((x, i) => ({ id: `f${i}`, value: x.value, label: x.label, tone: x.tone })), -2.7, 2.0, 1.2),
        }}
      />
      <Hero
        title="Frontier"
        lede="Frontier directions as a constellation. Each star is an entry on the horizon register, with its advance criteria above it and its kill criteria below. Teal criteria are met, red ones triggered, violet wireframes have no data source yet, gold rings need a person. Below, each held-out AGE-X donor gets a conformal stage set: lit cubes are the stages it cannot rule out, the ring marks the true stage."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Horizon register" caption="Criteria are evaluated against the platform's records now. A flag asks a person to decide; statuses change only when someone edits horizon.yaml.">
          <table>
            <thead><tr><th>Direction</th><th>Status</th><th>Advance met</th><th>Kill triggered</th><th>Domains</th><th>Review</th></tr></thead>
            <tbody>
              {hz.entries.map((e) => (
                <HighlightOnHover key={e.id} id={`star-${e.id}`}>
                  <td><a href={`/frontier?entry=${encodeURIComponent(e.id)}#entry`}>{e.title}</a><span className="id">{e.field}</span></td>
                  <td><Status value={e.status} /></td>
                  <td className="num">{e.advance_met} of {e.advance_total}</td>
                  <td className="num">{e.kill_triggered} of {e.kill_total}</td>
                  <td className="muted">{e.domains.map((d, i) => {
                    const href = domainHref(d);
                    return <span key={d}>{i ? ", " : ""}{href ? <a href={href}>{d}</a> : d}</span>;
                  })}</td>
                  <td>{e.review_flag ? <span className={`pill tone-${e.review_flag === "kill_criteria_triggered" ? "fault" : "valid"}`}>{e.review_flag === "kill_criteria_triggered" ? "Kill criteria triggered" : "Advance criteria met"}</span> : <span className="muted">—</span>}</td>
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel id="entry" title={selected.title} caption={selected.question}>
          {selected.review_reason ? <p className="nested-verdict"><span className={`pill tone-${selected.review_flag === "kill_criteria_triggered" ? "fault" : "valid"}`}>Review</span> {selected.review_reason}</p> : null}
          <div className="grid-2">
            <div>
              <h3 className="frontier-sub">What would advance it</h3>
              <ul className="frontier-crits">{selected.advance.map((x, i) => <CriterionRow key={i} c={x} />)}</ul>
            </div>
            <div>
              <h3 className="frontier-sub">What would retire it</h3>
              <ul className="frontier-crits">{selected.kill.map((x, i) => <CriterionRow key={i} c={x} />)}</ul>
            </div>
          </div>
          {selected.notes ? <p className="caption">{selected.notes}</p> : null}
          <p className="caption">To change its status from <strong>{selected.status}</strong>, edit <code>modules/domain_25_frontier_research/horizon.yaml</code>; the change is reviewed like code. Record a dated review with <code className="cmd">genesis-x run frontier.horizon_review</code>.</p>
        </Panel>

        {conf && run ? (
          <>
            <Panel id="donors" title="Conformal stage sets for each held-out donor"
              caption={`Run ${conf.run_id}, ${when(conf.created_at!)}. ${conf.cell_type} pseudobulk, one profile per donor; each donor's probabilities come from a model trained on the other ${conf.n_donors - 1}, and its set is calibrated on their scores.`}
              action={<ConformalSwitch alphas={conf.alphas} scores={conf.scores} alpha={alpha} score={score} />}>
              <p className="nested-verdict">
                <span className={`pill tone-${run.all_thresholds_infinite ? "ghost" : "live"}`}>{run.all_thresholds_infinite ? "Infinite threshold" : "Finite threshold"}</span>{" "}
                {run.all_thresholds_infinite
                  ? `At α = ${alpha}, ${run.calibration_n_per_item} calibration scores are too few (a finite threshold needs ${run.minimum_n_for_finite_threshold}), so every set holds all ${conf.classes.length} stages. Coverage is ${run.covered} of ${run.n} by construction, not by skill.`
                  : `At α = ${alpha}, ${run.covered} of ${run.n} sets hold the true stage (target ${Math.round(run.target_coverage * 100)}%; 95% interval ${run.coverage_interval_95[0].toFixed(2)} to ${run.coverage_interval_95[1].toFixed(2)}). Mean set size ${run.mean_set_size.toFixed(2)} of ${conf.classes.length}; ${run.informative_sets} set(s) rule at least one stage out${(run.empty_sets ?? 0) ? `; ${run.empty_sets} empty set(s) count as misses` : ""}.`}
              </p>
              <table className="frontier-sets">
                <thead>
                  <tr><th scope="col">Donor</th><th scope="col">True stage</th><th scope="col">Top guess (held out)</th>{classes.map((k) => <th key={k} scope="col">{stage(k)}</th>)}<th scope="col">Covered</th></tr>
                </thead>
                <tbody>
                  {run.items.map((it) => {
                    const l = loo.get(it.id);
                    return (
                      <HighlightOnHover key={it.id} id={`donor-${it.id}`}>
                        <td>{it.id}</td>
                        <td>{stage(it.label)}</td>
                        <td className={l && l.predicted !== it.label ? "frontier-miss" : "muted"}>{l ? stage(l.predicted) : "—"}</td>
                        {classes.map((k) => (
                          <td key={k} className="frontier-td">
                            <span className={`frontier-chip${it.set.includes(k) ? " in" : ""}${k === it.label ? " truth" : ""}`} title={`p = ${(it.probabilities[k] ?? 0).toFixed(3)}${it.set.includes(k) ? ", in the set" : ", ruled out"}`}>
                              {(it.probabilities[k] ?? 0).toFixed(2)}
                            </span>
                            <span className="sr-only">{it.set.includes(k) ? "in the set" : "ruled out"}{k === it.label ? ", true stage" : ""}</span>
                          </td>
                        ))}
                        <td>{it.covered ? <span className="pill tone-live">Yes</span> : <span className="pill tone-fault">{it.size === 0 ? "Empty set" : "No"}</span>}</td>
                      </HighlightOnHover>
                    );
                  })}
                </tbody>
              </table>
              <p className="caption">Each cell is the held-out probability of that stage. Highlighted cells are in the set; the outlined one is the true stage. {wrong.length ? `The top guess is wrong for ${wrong.map((w) => `${w.donor_id} (${stage(w.label)} called ${stage(w.predicted)})`).join(" and ")}; a set can still cover them.` : "The top guess is right for every donor."}</p>
            </Panel>

            <div className="grid-2">
              <Panel title="Coverage against the target" caption="Filled points have finite thresholds; hollow ones are full sets. Bars are 95% Clopper-Pearson intervals, which are wide for nine donors.">
                <CoverageChart points={points} caption={`Observed coverage of ${conf.n_donors} held-out donors at each error rate, by score`} />
              </Panel>
              <Panel title="How much each set rules out" caption="Smaller is more informative, as long as coverage holds. Faded bars come from infinite thresholds.">
                <SetSizeChart points={points} classes={conf.classes.length} caption={`Mean number of stages per conformal set, out of ${conf.classes.length}`} />
              </Panel>
            </div>

            <Panel title={`Why ${conf.n_donors} donors cannot give a 90% set`} caption={calSizes[0]?.rule ?? "The threshold is the ceil((n + 1)(1 - alpha))-th smallest calibration score."}>
              <p className="nested-verdict">{conf.verdict}</p>
              <div className="grid-2">
                <table>
                  <thead><tr><th>α</th><th>Coverage asked</th><th>Calibration scores needed</th><th>Donors needed</th><th>Here ({conf.n_donors})</th></tr></thead>
                  <tbody>
                    {calSizes.map((s) => {
                      const ok = conf.n_donors >= s.minimum_items_with_one_held_out;
                      return (
                        <tr key={s.alpha}>
                          <td className="num">{s.alpha}</td>
                          <td className="num">{Math.round((1 - s.alpha) * 100)}%</td>
                          <td className="num">{s.minimum_calibration_items}</td>
                          <td className="num">{s.minimum_items_with_one_held_out}</td>
                          <td>{ok ? <span className="pill tone-live">Finite</span> : <span className="pill tone-ghost">Every set full</span>}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <CalibrationCalculator donors={conf.n_donors} />
              </div>
            </Panel>
          </>
        ) : (
          <Panel id="donors" title="Conformal stage sets for AGE-X donors">
            <Empty>{c.ok ? c.data.message ?? "No conformal evaluation yet." : `The conformal report could not be read (${c.code}).`} The command is <code className="cmd">genesis-x run frontier.conformal_agex --dataset tms_liver_smartseq2</code>.</Empty>
          </Panel>
        )}

        <Panel title="What this page can and can't say">
          <ul className="notes">
            {[...hz.limitations, ...(conf?.limitations ?? [])].map((l) => <li key={l}>{l}</li>)}
          </ul>
        </Panel>
      </div>
    </>
  );
}
