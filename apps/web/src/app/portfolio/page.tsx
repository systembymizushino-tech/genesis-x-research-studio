import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { PortfolioLane } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface Item { lane: string; id: string; title: string; metric: number | null; unit: string; why: string; action: string; href: string | null; refs: string[]; tied: boolean }
interface Programme {
  number: number; id: string; name: string; status: string; validation: string; dashboard: string | null; implemented: number; gaps: number; workflows: number; runs: number;
  last_run: { id: string; workflow_id: string; state: string; created_at: string } | null; missing: string[];
}
interface Claim { id: string; statement: string; maturity: string; status: string; claim_type: string; next_step: string | null; created_at: string; evidence: Record<string, number> }
interface Portfolio {
  lanes: { id: string; title: string; items: Item[]; measure: string }[]; next: Item[]; headline: Item | null; policy: { lane_order: string[]; statement: string };
  programmes: Programme[]; claims: Claim[]; counts: { domains: number; implemented: number; datasets_registered: number; runs: number; claims: number };
  readiness_levels: Record<string, number> | null; limitations: string[];
}

const LANE_TONE: Record<string, string> = { decisions: "valid", integrity: "fault", experiments: "live", evidence_gaps: "warn", data: "ghost" };

function Act({ item }: { item: Item }) {
  return item.action.startsWith("genesis-x ") ? <code className="cmd">{item.action}</code> : <span>{item.action}</span>;
}

export default async function PortfolioPage() {
  const r = await api<Portfolio>("/system/portfolio");
  if (!r.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Portfolio" lede="The research portfolio comes from the platform API, which isn't answering.">
          <ApiError code={r.code} message={r.message} />
        </Hero>
      </>
    );
  }
  const d = r.data;
  const lanes: PortfolioLane[] = d.lanes.map((l) => ({ id: l.id, title: l.title, items: l.items.map((i) => ({ id: i.id, title: i.title, metric: i.metric, unit: i.unit, why: i.why, action: i.action, href: i.href })) }));
  const built = d.programmes.filter((p) => p.status !== "planned").length;
  const exp = d.lanes.find((l) => l.id === "experiments")?.items ?? [];
  const tied = exp.filter((i) => i.tied).length;
  const data = d.lanes.find((l) => l.id === "data")?.items ?? [];
  const readings = [
    { value: `${built} of ${d.programmes.length}`, label: "domains with working code" },
    { value: d.headline ? d.lanes.find((l) => l.id === d.headline!.lane)?.title ?? "Next" : "Nothing waiting", label: d.headline ? `next: ${d.headline.title.length > 48 ? `${d.headline.title.slice(0, 46)}…` : d.headline.title}` : "the board is empty", tone: "valid" as const },
    { value: String(exp.length), label: tied > 1 ? `experiments worth running; the top ${tied} tie` : "experiments worth running" },
    { value: String(data.length), label: "datasets that would unblock domains" },
  ];
  return (
    <>
      <Projection spec={{ scene: "portfolio", lanes, headline: d.headline?.title ?? null, callouts: leftColumn(readings.map((x, i) => ({ id: `p${i}`, value: x.value, label: x.label, tone: x.tone ?? "live" })), -2.7, 2.0, 1.2) }} />
      <Hero
        title="Portfolio"
        lede="Where the next unit of effort should go. Each spoke is a lane of the decision board, its beads ordered by that lane's own measure and sized by it. The order between lanes is a stated policy, not a score: decisions waiting on a person come first."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Next" caption={d.policy.statement}>
          {d.next.length === 0 ? <Empty>Nothing is waiting: no pending decisions, integrity issues, ranked experiments, evidence gaps or missing datasets.</Empty> : (
            <ol className="next-list">
              {d.next.map((i) => (
                <HighlightOnHover key={i.id} id={`bead-${i.id}`} as="li">
                  <div className="next-head">
                    <span className={`pill tone-${LANE_TONE[i.lane] ?? "live"}`}>{d.lanes.find((l) => l.id === i.lane)?.title}</span>
                    <strong>{i.href ? <a href={i.href}>{i.title}</a> : i.title}</strong>
                    {i.metric !== null ? <span className="muted">{i.metric} {i.unit}{i.tied ? " (tied)" : ""}</span> : null}
                  </div>
                  <p className="muted">{i.why}</p>
                  <p><Act item={i} /></p>
                </HighlightOnHover>
              ))}
            </ol>
          )}
        </Panel>

        <div className="lane-grid">
          {d.lanes.map((l) => (
            <Panel key={l.id} title={l.title} caption={l.items.length ? (l.measure ? `Ordered by ${l.measure}` : "As found") : "Nothing here"}
              action={<span className={`pill tone-${l.items.length ? LANE_TONE[l.id] ?? "live" : "quiet"}`}>{l.items.length}</span>}>
              {l.items.length ? (
                <ul className="list">
                  {l.items.map((i) => (
                    <HighlightOnHover key={i.id} id={`bead-${i.id}`} as="li">
                      <div className="next-head">
                        <span>{i.href ? <a href={i.href}>{i.title}</a> : i.title}</span>
                        {i.metric !== null ? <span className="num">{i.metric}</span> : null}
                      </div>
                      <span className="muted">{i.why}</span>
                    </HighlightOnHover>
                  ))}
                </ul>
              ) : <Empty>{l.id === "decisions" ? "No approvals, conclusions or releases are waiting on anyone." : l.id === "integrity" ? "Every recorded result verifies and no failed run is left." : "None."}</Empty>}
            </Panel>
          ))}
        </div>

        <Panel title="Programmes" caption="Each domain as a programme: what is built, what is missing and what it last ran">
          <table>
            <thead><tr><th>Domain</th><th>Status</th><th>Built</th><th>Gaps</th><th>Runs</th><th>Last run</th><th>Waiting for</th></tr></thead>
            <tbody>
              {d.programmes.map((p) => (
                <tr key={p.number}>
                  <td>{p.dashboard ? <a href={p.dashboard}>{p.number}. {p.name}</a> : `${p.number}. ${p.name}`}<span className="id">{p.validation.replaceAll("_", " ")}</span></td>
                  <td><Status value={p.status} /></td>
                  <td className="num">{p.implemented}</td>
                  <td className="num">{p.gaps}</td>
                  <td className="num">{p.runs}</td>
                  <td className="muted">{p.last_run ? `${p.last_run.workflow_id}, ${when(p.last_run.created_at)} (${p.last_run.state})` : "—"}</td>
                  <td className="muted">{p.missing.join("; ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="Hypothesis registry" caption="Every claim, its maturity (E0 proposed to E5 translation-specific), status, evidence and next step">
          {d.claims.length === 0 ? (
            <Empty>No claims recorded yet. Claims are created when a falsification verdict, an enrichment result or a concluded experiment is recorded as evidence (Causal, Genome and Experiment value pages).</Empty>
          ) : (
            <table>
              <thead><tr><th>Claim</th><th>Maturity</th><th>Status</th><th>Evidence</th><th>Next step</th></tr></thead>
              <tbody>
                {d.claims.map((c) => (
                  <tr key={c.id}>
                    <td>{c.statement}<span className="id">{c.id}</span></td>
                    <td className="num">{c.maturity}</td>
                    <td><Status value={c.status} /></td>
                    <td className="muted">{Object.entries(c.evidence).map(([k, v]) => `${v} ${k}`).join(", ") || "none"}</td>
                    <td className="muted">{c.next_step ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <Panel title="What the board can and can't say" caption={`Policy: ${d.policy.lane_order.join(", ")} (modules/domain_24_research_orchestration/config.yaml)`}>
          <ul className="notes">{d.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
