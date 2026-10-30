import { revalidatePath } from "next/cache";

import { ApiError, Empty, PageHeader, Panel, Status, when } from "@/components/ui";
import { api, type Approval } from "@/lib/api";

export const dynamic = "force-dynamic";

async function decide(formData: FormData) {
  "use server";
  const id = String(formData.get("approval_id") ?? "");
  const approve = formData.get("decision") === "approve";
  const rationale = String(formData.get("rationale") ?? "");
  await api(`/governance/approvals/${encodeURIComponent(id)}/decide`, { method: "POST", body: { approve, rationale } });
  revalidatePath("/governance");
}

export default async function GovernancePage() {
  const [approvals, audit] = await Promise.all([
    api<{ items: Approval[] }>("/governance/approvals?decision=pending"),
    api<{ valid: boolean; events_checked: number; first_invalid_seq: number | null }>("/governance/audit/verify"),
  ]);
  return (
    <>
      <PageHeader eyebrow="Governance center" title="Approvals and the tamper-evident audit trail">
        Requesters can never approve their own actions, and agents can never approve anything. Every write is recorded in a hash-chained audit log.
      </PageHeader>
      <Panel title="Audit chain" caption="Each event hashes its content with the previous hash">
        {!audit.ok ? <ApiError code={audit.code} message={audit.message} /> : (
          <p className="muted">
            <Status value={audit.data.valid ? "succeeded" : "failed"} /> {audit.data.valid ? "Intact" : `Broken at event ${audit.data.first_invalid_seq}`} · {audit.data.events_checked} events checked
          </p>
        )}
      </Panel>
      <Panel title="Pending approvals">
        {!approvals.ok ? <ApiError code={approvals.code} message={approvals.message} /> : approvals.data.items.length === 0 ? (
          <Empty>Nothing is waiting for a decision.</Empty>
        ) : (
          <table>
            <thead><tr><th>Action</th><th>Reasons</th><th>Requested</th><th>Decision</th></tr></thead>
            <tbody>
              {approvals.data.items.map((a) => (
                <tr key={a.id}>
                  <td>{a.action}<div className="mono">{a.subject_type} {a.subject_id}</div></td>
                  <td className="muted">{a.reasons.join("; ")}</td>
                  <td>{a.requested_by}<div className="mono">{when(a.created_at)}</div></td>
                  <td>
                    <form action={decide} className="form-row">
                      <input type="hidden" name="approval_id" value={a.id} />
                      <input type="text" name="rationale" required minLength={10} placeholder="Rationale (10+ characters)" aria-label="Rationale" />
                      <button className="btn" type="submit" name="decision" value="approve">Approve</button>
                      <button className="btn btn-danger" type="submit" name="decision" value="reject">Reject</button>
                    </form>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}
