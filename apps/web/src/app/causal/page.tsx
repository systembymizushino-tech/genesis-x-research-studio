import Link from "next/link";

import { RecordClaim } from "@/components/GenomeActions";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { FalsificationTest } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel } from "@/components/ui";
import { api, type FalsificationReport, type FalsificationTestRecord } from "@/lib/api";
import { when } from "@/lib/format";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const WORD = { survived: "Survived", falsified: "Falsified", not_run: "Not run" } as const;
const TONE = { survived: "live", falsified: "fault", not_run: "ghost" } as const;
const fmtP = (p: number | null) => (p === null ? "—" : p >= 0.001 ? p.toFixed(3) : p.toExponential(1));

function ageOrder(label: string) {
  const n = parseFloat(label);
  return Number.isFinite(n) ? n : 999;
}

function toScene(t: FalsificationTestRecord): FalsificationTest {
  let histogram: FalsificationTest["histogram"] = null;
  const h = t.null?.histogram;
  if (h && t.observed !== null) {
    const x = h.values ?? (h.edges ? h.edges.slice(0, -1).map((e, i) => (e + h.edges![i + 1]) / 2) : []);
    const logScale = t.id === "matched_random_gene_sets";
    histogram = { x, counts: h.counts, observed: logScale ? -Math.log10(Math.max(t.observed, 1e-300)) : t.observed, scale: t.null?.scale ?? t.statistic };
  }
  const details = (t.details ?? {}) as { table?: Record<string, Record<string, number>>; expression_accuracy?: number; composition_accuracy?: number };
  const groups = t.id === "sex_confounding" && details.table
    ? Object.entries(details.table).sort(([a], [b]) => ageOrder(a) - ageOrder(b)).map(([label, sexes]) => ({ label, sexes }))
    : null;
  const bars = t.id === "composition_baseline" && details.expression_accuracy !== undefined
    ? [{ label: "Expression", value: details.expression_accuracy }, { label: "Composition", value: details.composition_accuracy ?? 0 }]
    : null;
  return {
    id: t.id, title: t.title, claim: t.claim, nullHypothesis: t.null_hypothesis, prediction: t.prediction, criterion: t.criterion, statistic: t.statistic,
    verdict: t.verdict, result: t.result, pValue: t.p_value, method: t.method ?? null, histogram, groups, bars,
  };
}

export default async function CausalPage() {
  const report = await api<FalsificationReport>("/causal/falsification");
  if (!report.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Falsification engine" lede="The falsification reports come from the platform API, which isn't answering.">
          <ApiError code={report.code} message={report.message} />
        </Hero>
      </>
    );
  }
  const r = report.data;
  if (!r.available || !r.tests) {
    return (
      <>
        <Projection spec={{ scene: "nosignal", callouts: [{ id: "none", value: "No report", label: "falsification battery not run yet", anchor: [-1.9, 0.5, 0], side: "left", tone: "ghost" }] }} />
        <Hero title="Falsification engine" lede="Pre-registered tests that try to break AGE-X's findings. None has run on this machine yet.">
          <div className="steps">
            <p>Run this from WSL, in the project folder:</p>
            <pre>{"genesis-x run causal.falsification_battery --dataset tms_liver_smartseq2"}</pre>
          </div>
        </Hero>
      </>
    );
  }
  const tests = r.tests;
  const counts = r.counts ?? { survived: 0, falsified: 0, not_run: 0 };
  const accuracy = tests.find((t) => t.id === "label_permutation_accuracy");
  const readings = [
    { value: String(counts.survived), label: counts.survived === 1 ? "test survived" : "tests survived" },
    { value: String(counts.falsified), label: counts.falsified === 1 ? "test falsified a finding" : "tests falsified a finding" },
    { value: String(counts.not_run), label: "not run yet" },
    { value: accuracy?.null ? `${accuracy.null.n.toLocaleString("en-IN")}` : "—", label: accuracy?.method?.startsWith("exact") ? "label assignments, every one tried" : "label assignments sampled" },
  ];
  const finding = `AGE-X classifies the age stage of ${r.n_donors} donors from their ${r.cell_type} expression with ${Math.round((r.observed_accuracy ?? 0) * 100)}% leave-one-donor-out accuracy, and selects ${r.every_fold_genes?.length ?? 0} genes in every fold.`;
  const survived = tests.filter((t) => t.verdict === "survived");
  const falsified = tests.filter((t) => t.verdict === "falsified");

  return (
    <>
      <Projection spec={{ scene: "causal", tests: tests.map(toScene), resultId: r.result_id ?? null, finding, callouts: [] }} />
      <Hero
        title="Falsification engine"
        lede="Six tests, registered before they ran, that try to break what AGE-X found. Each tower is a null distribution; the amber beam is the real result. A test that survives fails to refute the finding; a falsified one shows where the finding does not hold."
        readings={readings}
        showReadings
      >
        <p className="prereg">
          Pre-registration <code>{r.preregistration_sha256?.slice(0, 16)}…</code>, run {when(r.created_at)}
        </p>
      </Hero>

      <div className="stack">
        <Panel title="Verdicts" caption={`Report ${r.result_id} from run ${r.run_id}, on ${r.dataset_ref?.uri ?? "the registered dataset"}. Hover a row to find its tower.`}>
          <table>
            <thead><tr><th>Test</th><th>Verdict</th><th>p</th><th>Result</th><th /></tr></thead>
            <tbody>
              {tests.map((t) => (
                <HighlightOnHover key={t.id} id={`test-${t.id}`}>
                  <td id={t.id}>
                    <strong>{t.title}</strong>
                    <span className="id">{t.claim}</span>
                  </td>
                  <td><span className={`pill tone-${TONE[t.verdict]}`}>{WORD[t.verdict]}</span></td>
                  <td>{fmtP(t.p_value)}</td>
                  <td className="muted">{t.result}</td>
                  <td>{t.verdict !== "not_run" && r.result_id ? <RecordClaim kind="verdict" reference={`${r.result_id}|${t.id}`} label="Record as evidence" /> : null}</td>
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
        </Panel>

        <div className="grid-2">
          <Panel title="What held up">
            {survived.length ? (
              <ul className="verdict-list">{survived.map((t) => <li key={t.id}><strong>{t.title}.</strong> {t.result}</li>)}</ul>
            ) : (
              <Empty>No test survived.</Empty>
            )}
          </Panel>
          <Panel title="What did not">
            {falsified.length ? (
              <ul className="verdict-list">{falsified.map((t) => <li key={t.id}><strong>{t.title}.</strong> {t.result}</li>)}</ul>
            ) : (
              <Empty>No test falsified a finding.</Empty>
            )}
          </Panel>
        </div>

        <Panel title="The rules, as registered" caption="Frozen and hashed before any statistic was computed">
          <table>
            <thead><tr><th>Test</th><th>Null hypothesis</th><th>Prediction</th><th>Decision rule</th></tr></thead>
            <tbody>
              {tests.map((t) => (
                <tr key={t.id}>
                  <td><strong>{t.title}</strong></td>
                  <td className="muted">{t.null_hypothesis}</td>
                  <td className="muted">{t.prediction}</td>
                  <td className="muted">{t.criterion}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul className="limits">{(r.limitations ?? []).map((l) => <li key={l}>{l}</li>)}</ul>
          <p className="note muted">
            Record a verdict as evidence to attach it to a claim on the <Link href="/evidence">Evidence</Link> page: a survived test supports the finding, a falsified one contradicts it.
          </p>
        </Panel>
      </div>
    </>
  );
}
