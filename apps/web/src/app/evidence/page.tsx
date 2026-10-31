import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api, type Claim } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const LEVELS = [
  { id: "E0", name: "Proposed", rule: "A stated claim with no supporting evidence yet." },
  { id: "E1", name: "Computationally supported", rule: "At least one supporting analysis, model output, dataset or publication." },
  { id: "E2", name: "Independently corroborated", rule: "Support from at least two independent sources (different independence groups)." },
  { id: "E3", name: "Experimentally supported", rule: "At least one supporting experimental observation." },
  { id: "E4", name: "Replicated in context", rule: "Experimental support replicated in at least two independent contexts." },
  { id: "E5", name: "Translation evidence", rule: "Clinical evidence plus an approved translational review." },
];

export default async function EvidencePage() {
  const claims = await api<{ items: Claim[] }>("/evidence/claims?limit=300");
  if (!claims.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Evidence" lede="Claims come from the platform API, which isn't answering.">
          <ApiError code={claims.code} message={claims.message} />
        </Hero>
      </>
    );
  }
  const items = claims.data.items;
  const atLeast = (n: number) => items.filter((c) => Number(c.maturity.slice(1)) >= n).length;
  const readings = [
    { value: String(items.length), label: items.length === 1 ? "claim recorded" : "claims recorded" },
    { value: String(atLeast(1)), label: "at E1 or above" },
    { value: String(atLeast(2)), label: "independently corroborated (E2+)" },
    { value: String(items.filter((c) => c.status === "under_review").length), label: "under review" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "ladder",
          claims: items.map((c) => ({ id: c.id, statement: c.statement, maturity: c.maturity, status: c.status, claimType: c.claim_type, createdBy: c.created_by, created: c.created_at })),
          callouts: leftColumn(readings.map((r, i) => ({ id: `e${i}`, ...r, tone: i === 3 ? "warn" : "live" })), -2.6, 2.0, 1.2),
        }}
      />
      <Hero
        title="Evidence"
        lede="Each ring is a maturity level, from E0 at the base to E5 at the top, and each claim orbits the ring it has reached. A claim climbs only as independent evidence accumulates; agents can't promote one, and E2 and above need a reviewer."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Claims" caption="Every claim keeps its context, method, uncertainty and the next step that would test it">
          {items.length === 0 ? (
            <Empty>No claims yet. Record one with POST /api/v1/evidence/claims, then link the analyses and datasets that support or contradict it.</Empty>
          ) : (
            <table>
              <thead><tr><th>Claim</th><th>Level</th><th>Status</th><th>Recorded</th></tr></thead>
              <tbody>
                {items.map((c) => (
                  <HighlightOnHover key={c.id} id={c.id}>
                    <td>{c.statement}<span className="id">{c.id}</span></td>
                    <td className="num">{c.maturity}</td>
                    <td><Status value={c.status} /></td>
                    <td className="muted">{c.created_by}, {when(c.created_at)}</td>
                  </HighlightOnHover>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
        <Panel title="What each level requires" caption="Internal organisational stages, not a regulatory grade">
          <table>
            <thead><tr><th>Level</th><th>Name</th><th>Rule</th></tr></thead>
            <tbody>
              {LEVELS.map((l) => (
                <tr key={l.id}><td className="num">{l.id}</td><td>{l.name}</td><td className="muted">{l.rule}</td></tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>
    </>
  );
}
