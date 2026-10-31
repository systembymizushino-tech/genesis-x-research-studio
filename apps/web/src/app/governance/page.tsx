import { revalidatePath } from "next/cache";

import { Projection } from "@/components/holo/Projection";
import { ApiError, Empty, Hero, Panel, when } from "@/components/ui";
import { api, type Approval } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

interface AuditEvent {
  seq: number;
  actor: string;
  actor_role: string;
  operation: string;
  object_type: string;
  object_id: string | null;
  outcome: string;
  created_at: string;
}

async function decide(formData: FormData) {
  "use server";
  const id = String(formData.get("approval_id") ?? "");
  const approve = formData.get("decision") === "approve";
  const rationale = String(formData.get("rationale") ?? "");
  await api(`/governance/approvals/${encodeURIComponent(id)}/decide`, { method: "POST", body: { approve, rationale } });
  revalidatePath("/governance");
}

export default async function GovernancePage() {
  const [approvals, verify, audit] = await Promise.all([
    api<{ items: Approval[] }>("/governance/approvals?decision=pending"),
    api<{ valid: boolean; events_checked: number; first_invalid_seq: number | null }>("/governance/audit/verify"),
    api<{ items: AuditEvent[] }>("/governance/audit?limit=25"),
  ]);
  if (!verify.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Governance" lede="The audit log comes from the platform API, which isn't answering.">
          <ApiError code={verify.code} message={verify.message} />
        </Hero>
      </>
    );
  }
  const pending = approvals.ok ? approvals.data.items : [];
  const { valid, events_checked: events, first_invalid_seq: firstInvalid } = verify.data;
  const readings = [
    { value: valid ? "Intact" : `Broken at ${firstInvalid}`, label: "audit chain" },
    { value: String(events), label: events === 1 ? "event checked" : "events checked" },
    { value: String(pending.length), label: pending.length === 1 ? "approval waiting" : "approvals waiting" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "chain",
          events,
          firstInvalid: valid ? null : firstInvalid,
          pending: pending.length,
          recent: audit.ok ? audit.data.items.map((e) => ({ seq: e.seq, operation: e.operation, actor: `${e.actor} (${e.actor_role})`, outcome: e.outcome, object: `${e.object_type}${e.object_id ? ` ${e.object_id}` : ""}`, created: e.created_at })) : [],
          callouts: leftColumn(readings.map((r, i) => ({ id: `a${i}`, ...r, tone: i === 0 ? (valid ? "live" : "fault") : i === 2 && pending.length ? "warn" : "live" })), -2.6, 1.6, 1.4),
        }}
      />
      <Hero
        title="Governance"
        lede="Every write lands in a hash-chained audit log, drawn here as one link per event. If anyone edits history, the chain turns red from that point on. Amber beacons above it are approvals waiting for a decision; a requester can never approve their own request."
        readings={readings}
      />
      <div className="stack">
        <Panel id="approvals" title="Approvals waiting" caption="Write a rationale of at least 10 characters; it is stored with the decision">
          {!approvals.ok ? <ApiError code={approvals.code} message={approvals.message} /> : pending.length === 0 ? (
            <Empty>Nothing is waiting for a decision.</Empty>
          ) : (
            <ul className="list">
              {pending.map((a) => (
                <li key={a.id} id={a.id}>
                  <strong>{a.action}</strong> on {a.subject_type} <code>{a.subject_id}</code>, requested by {a.requested_by} on {when(a.created_at)}
                  <span className="muted" style={{ display: "block" }}>{a.reasons.join("; ")}</span>
                  <form action={decide} className="decide">
                    <input type="hidden" name="approval_id" value={a.id} />
                    <input type="text" name="rationale" required minLength={10} placeholder="Why you approve or reject" aria-label={`Rationale for ${a.action}`} />
                    <button className="btn" type="submit" name="decision" value="approve">Approve</button>
                    <button className="btn btn-danger" type="submit" name="decision" value="reject">Reject</button>
                  </form>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel title="Latest audit events" caption="Newest first; secrets are redacted before they are hashed">
          {!audit.ok ? <ApiError code={audit.code} message={audit.message} /> : audit.data.items.length === 0 ? <Empty>No events yet.</Empty> : (
            <table>
              <thead><tr><th>Event</th><th>Operation</th><th>Actor</th><th>Outcome</th><th>When</th></tr></thead>
              <tbody>
                {audit.data.items.map((e) => (
                  <tr key={e.seq}>
                    <td className="num">{e.seq}</td>
                    <td>{e.operation}<span className="id">{e.object_type}{e.object_id ? ` ${e.object_id}` : ""}</span></td>
                    <td>{e.actor}<span className="muted"> {e.actor_role}</span></td>
                    <td>{e.outcome}</td>
                    <td className="muted">{when(e.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
      </div>
    </>
  );
}
