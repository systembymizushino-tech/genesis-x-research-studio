import { ApiError, Empty, PageHeader, Panel, Status, when } from "@/components/ui";
import { api, type Claim } from "@/lib/api";

export const dynamic = "force-dynamic";

const STAGES = [
  ["E0", "Proposed"],
  ["E1", "Computationally supported"],
  ["E2", "Independently corroborated"],
  ["E3", "Experimentally supported"],
  ["E4", "Replicated and contextually validated"],
  ["E5", "Translation-specific evidence"],
];

export default async function EvidencePage() {
  const claims = await api<{ items: Claim[] }>("/evidence/claims?limit=100");
  return (
    <>
      <PageHeader eyebrow="Evidence center" title="Claims, their evidence and maturity">
        A claim never exceeds what its linked evidence supports. Agents cannot promote; E2 and above need a reviewer.
      </PageHeader>
      <Panel title="Evidence maturity stages" caption="Internal organisational stages, not a regulatory grade">
        <table>
          <tbody>
            {STAGES.map(([code, label]) => (
              <tr key={code}><td className="mono">{code}</td><td>{label}</td></tr>
            ))}
          </tbody>
        </table>
      </Panel>
      <Panel title="Claims" caption="Newest first">
        {!claims.ok ? <ApiError code={claims.code} message={claims.message} /> : claims.data.items.length === 0 ? (
          <Empty>No claims recorded yet. Create them through POST /api/v1/evidence/claims.</Empty>
        ) : (
          <table>
            <thead><tr><th>Claim</th><th>Type</th><th>Maturity</th><th>Status</th><th>By</th><th>Created</th></tr></thead>
            <tbody>
              {claims.data.items.map((c) => (
                <tr key={c.id}>
                  <td>{c.statement}<div className="mono">{c.id}</div></td>
                  <td className="muted">{c.claim_type.replace(/_/g, " ")}</td>
                  <td className="mono">{c.maturity}</td>
                  <td><Status value={c.status} /></td>
                  <td>{c.created_by}</td>
                  <td className="mono">{when(c.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}
