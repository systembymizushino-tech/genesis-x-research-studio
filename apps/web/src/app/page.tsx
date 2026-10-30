import { ApiError, Empty, PageHeader, Panel, Status, when } from "@/components/ui";
import { api, type Approval, type Claim, type Registry, type Run } from "@/lib/api";

export const dynamic = "force-dynamic";

const SEGMENTS: { key: string; label: string; color: string }[] = [
  { key: "validated_for_scope", label: "Validated for scope", color: "var(--mint)" },
  { key: "partially_implemented", label: "Partially implemented", color: "var(--cyan)" },
  { key: "experimental", label: "Experimental", color: "var(--amber)" },
  { key: "planned", label: "Planned", color: "#2b4256" },
];

export default async function Home() {
  const [registry, runs, approvals, claims] = await Promise.all([
    api<Registry>("/system/modules"),
    api<{ items: Run[] }>("/workflows/runs?limit=8"),
    api<{ items: Approval[] }>("/governance/approvals?decision=pending"),
    api<{ items: Claim[] }>("/evidence/claims?status=proposed&limit=6"),
  ]);
  if (!registry.ok) {
    return (
      <>
        <PageHeader eyebrow="Research home" title="GENESIS-X Research Studio" />
        <ApiError code={registry.code} message={registry.message} />
      </>
    );
  }
  const counts = registry.data.counts;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const failed = runs.ok ? runs.data.items.filter((r) => r.state === "failed").length : 0;

  return (
    <>
      <PageHeader eyebrow="Research home" title="What exists, what is running, what needs review">
        Every result traces to a registered dataset, a versioned workflow and a model lifecycle state. Planned capabilities are listed but never presented as working.
      </PageHeader>

      <div className="grid grid-4">
        <div className="panel stat">
          <div className="stat-label">Modules and services working (partially or fully)</div>
          <div className="stat-value">{(counts.partially_implemented ?? 0) + (counts.validated_for_scope ?? 0)}<span className="muted"> / {total}</span></div>
          <div className="stat-foot">registry updated {registry.data.updated}</div>
        </div>
        <div className="panel stat">
          <div className="stat-label">Approvals waiting</div>
          <div className="stat-value">{approvals.ok ? approvals.data.items.length : "—"}</div>
          <div className="stat-foot">separation of duties enforced</div>
        </div>
        <div className="panel stat">
          <div className="stat-label">Claims awaiting evidence review</div>
          <div className="stat-value">{claims.ok ? claims.data.items.length : "—"}</div>
          <div className="stat-foot">status: proposed</div>
        </div>
        <div className="panel stat">
          <div className="stat-label">Failed runs (latest 8)</div>
          <div className="stat-value">{runs.ok ? failed : "—"}</div>
          <div className="stat-foot">see Workflows for errors</div>
        </div>
      </div>

      <Panel title="Platform build-out" caption={`${total} registered services and domains by status`}>
        <div className="bar" aria-hidden>
          {SEGMENTS.map((s) => (counts[s.key] ? <span key={s.key} style={{ width: `${(100 * counts[s.key]) / total}%`, background: s.color }} /> : null))}
        </div>
        <div className="legend">
          {SEGMENTS.map((s) => (
            <span key={s.key}>
              <i style={{ background: s.color }} />
              {s.label}: {counts[s.key] ?? 0}
            </span>
          ))}
        </div>
      </Panel>

      <div className="grid grid-2">
        <Panel title="Recent workflow runs" caption="Long-running analyses execute in the worker">
          {!runs.ok ? <ApiError code={runs.code} message={runs.message} /> : runs.data.items.length === 0 ? (
            <Empty>No runs yet. Start the platform self-check from Workflows.</Empty>
          ) : (
            <table>
              <thead><tr><th>Workflow</th><th>State</th><th>By</th><th>Created</th></tr></thead>
              <tbody>
                {runs.data.items.map((r) => (
                  <tr key={r.id}><td>{r.workflow_id}<div className="mono">{r.id}</div></td><td><Status value={r.state} /></td><td>{r.requested_by}</td><td className="mono">{when(r.created_at)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
        <Panel title="Needs your attention" caption="Pending approvals">
          {!approvals.ok ? <ApiError code={approvals.code} message={approvals.message} /> : approvals.data.items.length === 0 ? (
            <Empty>Nothing is waiting for approval.</Empty>
          ) : (
            <ul className="list">
              {approvals.data.items.map((a) => (
                <li key={a.id}>{a.action} — requested by {a.requested_by}<div className="mono">{a.reasons.join("; ")}</div></li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}
