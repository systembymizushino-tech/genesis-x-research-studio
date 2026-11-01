import Link from "next/link";

import { ActionButton, ObservationForm } from "@/components/ExperimentActions";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { ExperimentNode } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel } from "@/components/ui";
import { api, type ExperimentRecord, type ExperimentValueReport, type ValueCandidate } from "@/lib/api";
import { when } from "@/lib/format";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const pct = (v: number) => `${Math.round(v * 100)}%`;
const bits = (v: number) => (v < 0.0005 ? "0" : v.toFixed(3));
const fmtD = (v: number | null) => (v === null ? "—" : Math.abs(v) >= 10 ? v.toFixed(0) : v.toFixed(1));
const STATUS: Record<string, string> = { planned: "Planned", running: "Measuring", concluded: "Concluded", draft: "Draft" };
const TONE: Record<string, string> = { planned: "warn", running: "live", concluded: "valid", draft: "ghost" };

function label(c: ValueCandidate) {
  return c.gene ? `${c.gene} qPCR` : "Replication cohort";
}

function rows(c: ValueCandidate): [string, string][] {
  return [
    ["Claim", c.claim],
    ["Design", c.design],
    ...(c.effect_size_d !== null
      ? ([
          ["Effect in the data", `d = ${fmtD(c.effect_size_d)} (${c.direction})`],
          ["Effect the plan assumes", `d = ${c.planning_effect_d?.toFixed(2)}`],
        ] as [string, string][])
      : []),
    ["Power", `${pct(c.power)} at α = ${c.alpha}`],
    ["Belief now", `${pct(c.prior)}: ${c.prior_reason}`],
    ["After a positive result", `${pct(c.posterior_if_positive)} (happens with probability ${pct(c.probability_positive)})`],
    ["After a negative result", pct(c.posterior_if_negative)],
    ["Expected information", `${bits(c.expected_bits)} bits`],
    ["Cost", `${Math.round(c.cost)} units, about ${c.weeks} weeks`],
  ];
}

function toNode(c: ValueCandidate, planned: ExperimentRecord[]): ExperimentNode {
  const exp = planned.find((e) => e.design.candidate_id === c.id) ?? null;
  return {
    id: c.id,
    rank: c.rank,
    label: label(c),
    replication: c.kind === "independent_cohort_scrnaseq",
    bits: c.expected_bits,
    value: c.bits_per_100_cost,
    cost: c.cost,
    prior: c.prior,
    pPositive: c.probability_positive,
    postPositive: c.posterior_if_positive,
    postNegative: c.posterior_if_negative,
    rows: rows(c),
    experiment: exp ? { id: exp.id, status: exp.status, outcome: exp.design.conclusion?.analysis.outcome ?? null } : null,
  };
}

function Evaluator({ params, result }: { params: Record<string, string | undefined>; result: Awaited<ReturnType<typeof evaluate>> }) {
  return (
    <Panel id="evaluate" title="Value an experiment of your own" caption="The same arithmetic as the ranking, for any design: give your belief in the claim, the effect you expect and the group size.">
      <form className="value-form" action="/experiments#evaluate" method="get">
        <label>Belief now (0 to 1)<input name="prior" defaultValue={params.prior ?? "0.5"} inputMode="decimal" /></label>
        <label>Effect size d<input name="d" defaultValue={params.d ?? "1.0"} inputMode="decimal" /></label>
        <label>Animals per group<input name="n" defaultValue={params.n ?? "8"} inputMode="numeric" /></label>
        <label>Cost (units)<input name="cost" defaultValue={params.cost ?? "400"} inputMode="decimal" /></label>
        <button type="submit" className="btn">Value it</button>
      </form>
      {result === null ? null : result.ok ? (
        <dl className="value-result">
          <div><dt>Power</dt><dd>{pct(result.data.power)}</dd></div>
          <div><dt>After a positive result</dt><dd>{pct(result.data.posterior_if_positive)}</dd></div>
          <div><dt>After a negative result</dt><dd>{pct(result.data.posterior_if_negative)}</dd></div>
          <div><dt>Expected information</dt><dd>{bits(result.data.expected_bits)} bits</dd></div>
          <div><dt>Per 100 cost units</dt><dd>{result.data.bits_per_100_cost.toFixed(3)} bits</dd></div>
          <div><dt>Animals for 80% power</dt><dd>{result.data.n_for_80_percent_power ?? "more than 500"}</dd></div>
        </dl>
      ) : (
        <p className="muted">{result.message}</p>
      )}
    </Panel>
  );
}

async function evaluate(params: Record<string, string | undefined>) {
  if (!params.prior) return null;
  const body = { prior: Number(params.prior), effect_size_d: Number(params.d), n_per_group: Math.round(Number(params.n)), cost: Number(params.cost) };
  return api<{ power: number; posterior_if_positive: number; posterior_if_negative: number; expected_bits: number; bits_per_100_cost: number; n_for_80_percent_power: number | null }>(
    "/experiments/value/evaluate",
    { method: "POST", body },
  );
}

function ExperimentDetail({ exp }: { exp: ExperimentRecord }) {
  const c = exp.design.conclusion;
  const obs = exp.observations ?? [];
  const groups = [...new Set(obs.map((o) => String(o.conditions.group ?? "")))].filter(Boolean);
  return (
    <Panel id="experiment" title={exp.title} caption={`Experiment ${exp.id}, ${STATUS[exp.status] ?? exp.status}, planned ${when(exp.created_at)}`}>
      <dl className="value-result">
        <div><dt>Claim</dt><dd>{String(exp.design.claim ?? "")}</dd></div>
        <div><dt>Design</dt><dd>{String(exp.design.design ?? "")}</dd></div>
        <div><dt>Pre-registered test</dt><dd>{String(exp.design.test ?? "")}</dd></div>
        <div><dt>Belief before</dt><dd>{pct(Number(exp.design.prior ?? 0.5))}</dd></div>
      </dl>
      {c ? (
        <div className="conclusion">
          <p>
            <span className={`pill tone-${c.analysis.outcome === "positive" ? "live" : "fault"}`}>{c.analysis.outcome === "positive" ? "Positive" : "Negative"}</span>{" "}
            {c.analysis.comparison ? `${c.analysis.comparison}: ` : ""}t = {c.analysis.statistic.toFixed(2)}, p = {c.analysis.p_value.toPrecision(3)}, d = {c.analysis.effect_size_d.toFixed(2)}{c.analysis.direction_observed ? `, ${c.analysis.direction_observed}` : ""} (
            {Object.entries(c.analysis.groups).map(([g, v]) => `${g}: ${v.n} animals, mean ${v.mean.toFixed(2)}`).join("; ")}).
            Belief moved from {pct(c.prior)} to <strong>{pct(c.posterior)}</strong>, and the outcome is linked to{" "}
            <Link href="/evidence">claim {c.claim_id}</Link> as {c.relation} evidence.
          </p>
          {c.analysis.direction_matches === false ? (
            <p className="claim-error">The difference runs the other way from what the registered data predicted ({c.analysis.direction_expected}; measured {c.analysis.direction_observed}). The pre-registered test is two-sided, so the result still counts, but the mismatch deserves a look before anyone builds on it.</p>
          ) : null}
          <p className="muted">{c.next_step}</p>
        </div>
      ) : (
        <>
          <ObservationForm experimentId={exp.id} />
          {obs.length ? (
            <p>
              {obs.length} measurement{obs.length === 1 ? "" : "s"} so far ({groups.join(", ") || "no groups yet"}).{" "}
              <ActionButton kind="conclude" reference={exp.id} label="Conclude: run the pre-registered test" busy="Testing…" />
            </p>
          ) : (
            <Empty>No measurements yet.</Empty>
          )}
        </>
      )}
      {obs.length ? (
        <table>
          <thead><tr><th>Group</th><th>Animal</th><th>Replicate</th><th>{obs[0].measurement}</th><th>Quality</th><th>Recorded</th></tr></thead>
          <tbody>
            {obs.slice(0, 200).map((o) => (
              <tr key={o.id}>
                <td>{String(o.conditions.group ?? "")}</td>
                <td>{String(o.conditions.animal ?? "")}</td>
                <td>{o.replicate ?? "—"}</td>
                <td>{o.value === null ? "—" : o.value}</td>
                <td>{o.quality_status === "passed" ? "passed" : <span className="pill tone-fault">{o.quality_status.replaceAll("_", " ")}</span>}</td>
                <td className="muted">{o.recorded_by} {when(o.recorded_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </Panel>
  );
}

export default async function ExperimentsPage({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const params = await searchParams;
  const report = await api<ExperimentValueReport>("/experiments/value");
  if (!report.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Experiment value" lede="The experiment rankings come from the platform API, which isn't answering.">
          <ApiError code={report.code} message={report.message} />
        </Hero>
      </>
    );
  }
  const r = report.data;
  if (!r.available || !r.candidates) {
    return (
      <>
        <Projection spec={{ scene: "nosignal", callouts: [{ id: "none", value: "No ranking", label: "experiment value not computed yet", anchor: [-1.9, 0.5, 0], side: "left", tone: "ghost" }] }} />
        <Hero title="Experiment value" lede="Ranks the experiments worth doing next by how much each should change what we believe, per unit cost. Nothing has been ranked on this machine yet.">
          <div className="steps">
            <p>Run this from WSL, in the project folder, after the gene-stability audit and the falsification battery:</p>
            <pre>{"genesis-x run experiments.value_ranking --dataset tms_liver_smartseq2"}</pre>
          </div>
        </Hero>
      </>
    );
  }
  const cands = r.candidates;
  const planned = r.planned ?? [];
  const nodes = cands.map((c) => toNode(c, planned));
  const top = cands[0];
  const ties = cands.filter((c) => Math.abs(c.bits_per_100_cost - top.bits_per_100_cost) < 1e-9).length;
  const useless = cands.filter((c) => c.expected_bits < 1e-6);
  const replication = cands.find((c) => c.kind === "independent_cohort_scrnaseq");
  const selected = params.experiment ? await api<ExperimentRecord>(`/experiments/${encodeURIComponent(params.experiment)}`) : null;
  const evaluation = await evaluate(params);
  const summary = `${cands.length} candidates. The best value is ${top.title.toLowerCase()} (${top.bits_per_100_cost.toFixed(3)} bits per 100 cost units)${ties > 1 ? `, tied with ${ties - 1} other${ties > 2 ? "s" : ""} under the planning assumptions` : ""}. ${useless.length} would teach nothing.`;
  const readings = [
    { value: String(cands.length), label: "candidate experiments" },
    { value: `${bits(top.expected_bits)} bits`, label: `expected from the best, for ${Math.round(top.cost)} cost units` },
    { value: String(ties), label: ties > 1 ? "tied at the top" : "clear winner" },
    { value: String(useless.length), label: "would teach nothing" },
  ];

  return (
    <>
      <Projection spec={{ scene: "experiments", candidates: nodes, resultId: r.result_id ?? null, summary, callouts: [] }} />
      <Hero
        title="Experiment value"
        lede="Which experiment should come next? Each crystal is a candidate, sized by what it would teach; the brighter its beam, the more it teaches per unit cost. Below each, two columns show where belief in its claim would land after a positive or a negative result, the amber ring marking belief today."
        readings={readings}
        showReadings
      >
        <p className="prereg">Ranked {when(r.created_at)} from {r.dataset_ref?.uri?.split("/").pop() ?? "the registered data"}: {r.cell_type} cells, {r.young} against {r.old}.</p>
      </Hero>

      <div className="stack">
        {selected?.ok ? <ExperimentDetail exp={selected.data} /> : selected && !selected.ok ? <ApiError code={selected.code} message={selected.message} /> : null}

        <Panel title="Ranking" caption={`Run ${r.run_id}. Value is expected information (bits of entropy removed from the claim) per 100 cost units. Hover a row to find its crystal.`}>
          <table>
            <thead><tr><th>#</th><th>Experiment</th><th>Animals per group</th><th>Effect: data → plan</th><th>Power</th><th>Belief now → after +/−</th><th>Bits</th><th>Cost</th><th>Bits / 100</th><th /></tr></thead>
            <tbody>
              {cands.map((c) => {
                const exp = planned.find((e) => e.design.candidate_id === c.id);
                return (
                  <HighlightOnHover key={c.id} id={`cand-${c.id}`}>
                    <td id={`cand-${c.id}`}>{c.rank}</td>
                    <td><strong>{label(c)}</strong><span className="id">{c.claim}</span></td>
                    <td>{c.animals_per_group}</td>
                    <td>{c.effect_size_d === null ? "—" : `${fmtD(c.effect_size_d)} → ${c.planning_effect_d?.toFixed(1)}`}</td>
                    <td>{pct(c.power)}</td>
                    <td>{pct(c.prior)} → {pct(c.posterior_if_positive)} / {pct(c.posterior_if_negative)}</td>
                    <td>{bits(c.expected_bits)}</td>
                    <td>{Math.round(c.cost)}</td>
                    <td><strong>{c.bits_per_100_cost.toFixed(3)}</strong></td>
                    <td>
                      {exp ? (
                        <Link href={`/experiments?experiment=${encodeURIComponent(exp.id)}#experiment`} className={`pill tone-${TONE[exp.status] ?? "ghost"}`}>{STATUS[exp.status] ?? exp.status}</Link>
                      ) : c.expected_bits > 1e-6 && r.result_id ? (
                        <ActionButton kind="plan" reference={`${r.result_id}|${c.id}`} label="Plan" busy="Planning…" done="Planned" />
                      ) : null}
                    </td>
                  </HighlightOnHover>
                );
              })}
            </tbody>
          </table>
        </Panel>

        <div className="grid-2">
          <Panel title="What the ranking says">
            <ul className="verdict-list">
              <li>
                <strong>{ties > 1 ? `${ties} qPCR comparisons tie at the top.` : `${top.title}.`}</strong>{" "}
                {ties > 1
                  ? `Every one of them plans ${top.animals_per_group} animals per group at the capped effect, so their power and cost are the same; ${label(top)} is listed first because its effect has the largest lower confidence bound.`
                  : top.prior_reason}
              </li>
              <li>
                <strong>Belief starts at {pct(top.prior)}.</strong> {top.prior_reason} A positive result would take it to {pct(top.posterior_if_positive)}, a negative one to {pct(top.posterior_if_negative)}.
              </li>
              {replication ? (
                <li>
                  <strong>The replication cohort ranks #{replication.rank}.</strong> It would test the classifier itself ({pct(replication.prior)} belief now) but costs {Math.round(replication.cost)} units against {Math.round(top.cost)}, so it teaches less per unit cost, though it answers a broader question than any single gene.
                </li>
              ) : null}
              {useless.length ? (
                <li>
                  <strong>{useless.map((c) => c.gene ?? label(c)).join(", ")} would teach nothing.</strong> The registered donors cannot tell their effects from zero, so even {useless[0].animals_per_group} animals per group would have no real power.
                </li>
              ) : null}
            </ul>
          </Panel>
          <Panel title="Planned experiments" caption="From plan to measurements to a conclusion that updates belief and the evidence on the claim.">
            {planned.length ? (
              <ul className="verdict-list">
                {planned.map((e) => (
                  <li key={e.id}>
                    <span className={`pill tone-${TONE[e.status] ?? "ghost"}`}>{STATUS[e.status] ?? e.status}</span>{" "}
                    <Link href={`/experiments?experiment=${encodeURIComponent(e.id)}#experiment`}>{e.title}</Link>
                    {e.design.conclusion ? ` — belief ${pct(e.design.conclusion.prior)} → ${pct(e.design.conclusion.posterior)}` : ""}
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>None yet. Plan one from the ranking: it records the claim, the pre-registered test, the belief and the power, then waits for measurements.</Empty>
            )}
          </Panel>
        </div>

        <Evaluator params={params} result={evaluation} />

        <Panel title="How the value is computed" caption="Every number in the ranking comes from these rules">
          <ol className="method-list">
            <li><strong>Effect.</strong> For each gene AGE-X selected, the difference between young and old donors in the registered data, as Cohen&apos;s d on donor-level log CPM.</li>
            <li>
              <strong>A cautious plan.</strong> Those effects come from {r.costs?.planning ? "a handful of" : "few"} pseudobulked donors and from genes chosen because they differed, so they are inflated. The plan assumes the lower end of the {pct(r.costs?.planning?.confidence ?? 0.9)} confidence interval, capped at d = {r.costs?.planning?.max_effect_size_d ?? 2}, and never fewer than {r.costs?.planning?.min_animals_per_group ?? 3} animals per group.
            </li>
            <li><strong>Power.</strong> The smallest group size reaching 80% power for a two-sided t-test at α = 0.05 (non-central t), up to {r.costs?.designs?.qpcr_age_comparison?.max_animals_per_group ?? 20} animals.</li>
            <li><strong>Belief.</strong> Set by a stated rule from the falsification verdicts, then updated by Bayes&apos; rule: after a positive result, belief × power ÷ P(positive); after a negative one, belief × (1 − power) ÷ P(negative).</li>
            <li><strong>Value.</strong> The expected drop in uncertainty about the claim, in bits, averaged over both outcomes, per 100 cost units.</li>
          </ol>
          {r.costs ? (
            <table>
              <thead><tr><th>Cost item</th><th>Units</th></tr></thead>
              <tbody>
                {Object.entries(r.costs.items).map(([k, v]) => (
                  <tr key={k}><td>{k.replaceAll("_", " ")}</td><td>{v}</td></tr>
                ))}
              </tbody>
            </table>
          ) : null}
          <p className="note muted">Costs are planning weights relative to one qPCR sample ({r.costs?.unit}), kept in <code>configs/experiments/costs.yaml</code> so a lab can enter its own.</p>
          <ul className="limits">{r.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
