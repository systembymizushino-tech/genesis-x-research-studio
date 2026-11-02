import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { ReadinessTower } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel, when } from "@/components/ui";
import { api } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

type St = "met" | "not_met" | "contradicted" | "no_source";
interface Evidence { kind: string; ref: string | null; detail?: string }
interface Criterion { level: number; id: string; title: string; question: string; source: string; status: St; summary: string; evidence: Evidence[]; next_step: string | null }
interface Candidate {
  symbol: string; level: number; level_title: string; blocker: string | null; blocker_status: St | null; next_step: string | null; contradicted: string[];
  met_above_level: string[]; criteria: Criterion[]; facts: { selected_folds?: number; mean_rank?: number; human_orthologs?: string[]; candidate_rank?: number };
}
interface Lever { criterion: string; title: string; level: number; candidates_rising: number; mean_gain: number; max_level_after: number; levels_after: Record<string, number> }
interface Readiness {
  available: boolean; message?: string; ladder: { level: number; id: string; title: string; question: string; source: string }[]; candidates: Candidate[]; n_candidates: number;
  levels: Record<string, number>; blockers: Record<string, number>; levers: Lever[]; status_by_criterion: Record<string, Record<string, number>>;
  highest_leverage: { criterion: string; title: string; candidates_blocked: number; of: number; action: string; status: St } | null;
  limitations: string[]; sources: { kind: string; id: string; what: string }[];
  snapshot: { result_id: string; run_id: string; created_at: string; changed: { symbol: string; before: number | null; now: number }[] } | null;
}

const GLYPH: Record<St, string> = { met: "✓", not_met: "–", contradicted: "✕", no_source: "○" };
const WORD: Record<St, string> = { met: "Met", not_met: "Not met", contradicted: "Contradicted", no_source: "No source yet" };
const TONE: Record<St, string> = { met: "live", not_met: "quiet", contradicted: "fault", no_source: "ghost" };

function evidenceLink(e: Evidence): string | null {
  if (!e.ref) return null;
  if (e.kind === "experiment") return `/experiments?experiment=${encodeURIComponent(e.ref)}#experiment`;
  if (e.kind === "plate_protocol") return `/lab?protocol=${encodeURIComponent(e.ref)}#plate`;
  if (e.kind === "falsification_test") return "/causal";
  if (e.kind === "workflow_run") return `/workflows#${e.ref}`;
  if (e.kind === "claim") return `/evidence#${e.ref}`;
  if (e.kind === "hetionet_compound" || e.kind === "hetionet_disease") return null;
  return null;
}

function Bars({ values, max, label }: { values: [string, number][]; max: number; label: string }) {
  return (
    <div className="ready-bars" role="img" aria-label={label}>
      {values.map(([k, v]) => (
        <div key={k} className="ready-bar">
          <span className="ready-bar-key">{k}</span>
          <span className="ready-bar-track"><span style={{ width: `${max ? (v / max) * 100 : 0}%` }} /></span>
          <span className="num">{v}</span>
        </div>
      ))}
    </div>
  );
}

export default async function ReadinessPage({ searchParams }: { searchParams: Promise<{ gene?: string }> }) {
  const q = await searchParams;
  const r = await api<Readiness>("/manufacturing/readiness/live");
  if (!r.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Readiness" lede="Candidate readiness comes from the platform API, which isn't answering.">
          <ApiError code={r.code} message={r.message} />
        </Hero>
      </>
    );
  }
  const d = r.data;
  if (!d.available || !d.candidates.length) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Readiness" lede="How far each candidate is from development, rung by rung."><Empty>{d.message ?? "No candidates yet."}</Empty></Hero>
      </>
    );
  }
  const rungs = d.ladder.map((l) => l.title);
  const towers: ReadinessTower[] = d.candidates.map((c) => ({ symbol: c.symbol, level: c.level, blocker: c.blocker, statuses: c.criteria.map((x) => x.status), summaries: c.criteria.map((x) => x.summary) }));
  const top = d.highest_leverage;
  const topLever = d.levers[0] ?? null;
  const highest = Math.max(...d.candidates.map((c) => c.level));
  const plausible = d.status_by_criterion.biological_plausibility?.met ?? 0;
  const chem = d.status_by_criterion.chemical_matter?.met ?? 0;
  const blockerLevel = top ? d.ladder.find((l) => l.id === top.criterion)?.level ?? null : null;
  const readings = [
    { value: String(d.n_candidates), label: "candidates scored from linked evidence" },
    { value: `level ${highest}`, label: `highest reached: ${rungs[highest].toLowerCase()}` },
    { value: top ? `${top.candidates_blocked} of ${top.of}` : "none", label: top ? `blocked at "${top.title.toLowerCase()}"` : "blocked", tone: top?.status === "contradicted" ? ("fault" as const) : ("warn" as const) },
    { value: `${plausible} and ${chem}`, label: "with biological plausibility, and with known binders" },
  ];
  const selected = d.candidates.find((c) => c.symbol.toUpperCase() === (q.gene ?? "").toUpperCase()) ?? d.candidates[0];
  const maxLevel = Math.max(...Object.values(d.levels), 1);
  const ruleIds = d.ladder.slice(1).map((l) => l.id);

  return (
    <>
      <Projection
        spec={{
          scene: "readiness", towers, rungs, blockerLevel,
          blockerLabel: top ? `${top.title}: blocks ${top.candidates_blocked} of ${top.of}` : null,
          callouts: leftColumn(readings.map((x, i) => ({ id: `r${i}`, value: x.value, label: x.label, tone: x.tone ?? "live" })), -2.7, 2.0, 1.2),
        }}
      />
      <Hero
        title="Readiness"
        lede="Every candidate as a tower of ten rungs, from a reproducible signal to safety and developability. Lit rings are met, red ones contradicted, dim ones not met, violet wireframes have no data source yet. The gold cap is the level reached; nothing above a gap counts."
        readings={readings}
      />
      <div className="stack">
        <div className="grid-2">
          <Panel title="Where the candidates stand" caption={`Levels from the platform's records now. ${d.snapshot ? `Last snapshot: run ${d.snapshot.run_id}, ${when(d.snapshot.created_at)}; ${d.snapshot.changed.length ? `${d.snapshot.changed.length} level(s) changed since.` : "nothing changed since."}` : "No stored snapshot yet (workflow readiness.assess)."}`}>
            <Bars values={d.ladder.map((l) => [`${l.level} ${l.title}`, d.levels[String(l.level)] ?? 0])} max={maxLevel} label="Number of candidates at each readiness level" />
          </Panel>
          <Panel title="What would move the most candidates" caption="A what-if, not a forecast: lifting a criterion takes real data. A rung with no source can never be lifted by assumption.">
            {top ? (
              <>
                <p className="nested-verdict">
                  <span className={`pill tone-${TONE[top.status]}`}>{WORD[top.status]}</span> {top.title} blocks {top.candidates_blocked} of {top.of} candidates. {top.action}
                </p>
                {topLever ? (
                  <>
                    <p className="caption">If it were met for all of them, {topLever.candidates_rising} would rise, up to level {topLever.max_level_after}:</p>
                    <Bars values={d.ladder.filter((l) => (topLever.levels_after[String(l.level)] ?? 0) > 0).map((l) => [`${l.level} ${l.title}`, topLever.levels_after[String(l.level)]])} max={Math.max(...Object.values(topLever.levels_after), 1)} label="Levels if the top blocker were lifted" />
                  </>
                ) : null}
                {d.levers.length > 1 ? (
                  <ul className="notes" style={{ marginTop: 12 }}>
                    {d.levers.slice(1, 4).map((lv) => <li key={lv.criterion}>{lv.title}: {lv.candidates_rising} candidate(s) would rise.</li>)}
                  </ul>
                ) : null}
              </>
            ) : <Empty>Nothing blocks any candidate.</Empty>}
          </Panel>
        </div>

        <Panel title="Criteria by candidate" caption="Hover a row to light its tower; click a gene for its evidence. The first rung that is not met caps the level.">
          <p className="ready-legend">
            {(["met", "not_met", "contradicted", "no_source"] as St[]).map((s) => <span key={s}><span className={`ready-cell s-${s}`} aria-hidden>{GLYPH[s]}</span>{WORD[s]}</span>)}
          </p>
          <table className="ready-matrix">
            <thead>
              <tr>
                <th scope="col">Candidate</th><th scope="col">Level</th>
                {d.ladder.slice(1).map((l) => <th key={l.id} scope="col" title={l.question}><span className="ready-rung">{l.level}</span> {l.title}</th>)}
              </tr>
            </thead>
            <tbody>
              {d.candidates.map((c) => (
                <HighlightOnHover key={c.symbol} id={`cand-${c.symbol}`}>
                  <td><a href={`/readiness?gene=${encodeURIComponent(c.symbol)}#candidate`}>{c.symbol}</a>{c.facts.candidate_rank ? <span className="id">ranked #{c.facts.candidate_rank}</span> : null}</td>
                  <td className="num">{c.level}</td>
                  {ruleIds.map((id) => {
                    const x = c.criteria.find((k) => k.id === id)!;
                    return <td key={id} className="ready-td"><span className={`ready-cell s-${x.status}`} title={`${x.title}: ${WORD[x.status]}. ${x.summary}`}>{GLYPH[x.status]}<span className="sr-only">{WORD[x.status]}</span></span></td>;
                  })}
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel id="candidate" title={`${selected.symbol}: level ${selected.level}, ${selected.level_title.toLowerCase()}`}
          caption={`${selected.facts.human_orthologs?.length ? `Human ortholog ${selected.facts.human_orthologs.join(", ")}. ` : ""}${selected.facts.selected_folds !== undefined ? `Selected in ${selected.facts.selected_folds} folds. ` : ""}${selected.next_step ? `Next: ${selected.next_step}` : ""}`}>
          <ol className="ready-steps">
            {selected.criteria.map((c) => (
              <li key={c.id} className={`s-${c.status}${c.level <= selected.level ? " reached" : ""}`}>
                <div className="ready-step-head">
                  <span className={`ready-cell s-${c.status}`} aria-hidden>{GLYPH[c.status]}</span>
                  <strong>{c.level}. {c.title}</strong>
                  <span className={`pill tone-${TONE[c.status]}`}>{WORD[c.status]}</span>
                </div>
                <p>{c.summary}</p>
                {c.evidence.length ? (
                  <ul className="notes">
                    {c.evidence.slice(0, 8).map((e, i) => {
                      const href = evidenceLink(e);
                      const text = `${e.kind.replaceAll("_", " ")}: ${e.ref ?? ""}${e.detail ? ` (${e.detail})` : ""}`;
                      return <li key={i}>{href ? <a href={href}>{text}</a> : text}</li>;
                    })}
                    {c.evidence.length > 8 ? <li>and {c.evidence.length - 8} more</li> : null}
                  </ul>
                ) : null}
                {c.next_step && c.status !== "met" ? <p className="caption">To meet it: {c.next_step}</p> : null}
                <p className="caption">Source: {c.source}</p>
              </li>
            ))}
          </ol>
        </Panel>

        <Panel title="The ladder" caption="Each rung names the domain that supplies its evidence">
          <table>
            <thead><tr><th>Rung</th><th>Question</th><th>Evidence</th><th>Status across candidates</th></tr></thead>
            <tbody>
              {d.ladder.map((l) => (
                <tr key={l.id}>
                  <td><span className="ready-rung">{l.level}</span> {l.title}</td>
                  <td className="muted">{l.question}</td>
                  <td className="muted">{l.source}</td>
                  <td>{Object.entries(d.status_by_criterion[l.id] ?? {}).map(([s, n]) => <span key={s} className={`pill tone-${TONE[s as St]}`} style={{ marginRight: 6 }}>{n} {WORD[s as St].toLowerCase()}</span>)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="What the levels can and can't say" caption={`Sources read: ${d.sources.map((s) => s.what).join(", ")}`}>
          <ul className="notes">{d.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
