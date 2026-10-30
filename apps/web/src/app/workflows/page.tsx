import { ApiError, Empty, PageHeader, Panel, Status, when } from "@/components/ui";
import { api, type Run } from "@/lib/api";

import { cancelRun, runSelfCheck } from "./actions";

export const dynamic = "force-dynamic";

interface Definition {
  id: string;
  version: string;
  title: string;
  module: string;
  consequential: boolean;
  required_inputs: Record<string, string>;
  steps: { id: string; requires_approval: boolean }[];
}

interface Template {
  id: string;
  title: string;
  status: string;
  stages: { position: number; name: string; implemented_by: string | null }[];
}

export default async function WorkflowsPage() {
  const [defs, runs, templates] = await Promise.all([
    api<{ items: Definition[] }>("/workflows/definitions"),
    api<{ items: Run[] }>("/workflows/runs?limit=30"),
    api<{ items: Template[] }>("/workflows/templates"),
  ]);
  return (
    <>
      <PageHeader eyebrow="Workflow orchestration" title="Versioned, resumable, auditable runs">
        Submit long analyses through the API or CLI; the worker (<span className="mono">genesis-x worker</span>) executes them and records provenance and a reproducibility passport.
      </PageHeader>
      <Panel
        title="Runs"
        caption="Newest first"
        action={
          <form action={runSelfCheck}>
            <button className="btn" type="submit">Run self-check</button>
          </form>
        }
      >
        {!runs.ok ? <ApiError code={runs.code} message={runs.message} /> : runs.data.items.length === 0 ? <Empty>No runs yet.</Empty> : (
          <table>
            <thead><tr><th>Workflow</th><th>State</th><th>Requested by</th><th>Created</th><th>Finished</th><th /></tr></thead>
            <tbody>
              {runs.data.items.map((r) => (
                <tr key={r.id}>
                  <td>{r.workflow_id} <span className="mono">v{r.workflow_version}</span><div className="mono">{r.id}</div>{r.error?.message ? <div className="muted">{r.error.message}</div> : null}</td>
                  <td><Status value={r.state} /></td>
                  <td>{r.requested_by}</td>
                  <td className="mono">{when(r.created_at)}</td>
                  <td className="mono">{when(r.finished_at)}</td>
                  <td>
                    {["queued", "running", "requires_approval"].includes(r.state) ? (
                      <form action={cancelRun}><input type="hidden" name="run_id" value={r.id} /><button className="btn btn-danger" type="submit">Cancel</button></form>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
      <div className="grid grid-2">
        <Panel title="Executable workflows" caption="Registered definitions">
          {!defs.ok ? <ApiError code={defs.code} message={defs.message} /> : (
            <table>
              <thead><tr><th>Workflow</th><th>Steps</th><th>Inputs</th></tr></thead>
              <tbody>
                {defs.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>{d.title}<div className="mono">{d.id} · v{d.version}</div></td>
                    <td className="muted">{d.steps.map((s) => s.id + (s.requires_approval ? " (approval)" : "")).join(" → ")}</td>
                    <td className="mono">{Object.keys(d.required_inputs).join(", ") || "none"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
        <Panel title="Blueprint workflows 1–6" caption="Stages without an implementation are planned">
          {!templates.ok ? <ApiError code={templates.code} message={templates.message} /> : (
            <ul className="list">
              {templates.data.items.map((t) => {
                const done = t.stages.filter((s) => s.implemented_by).length;
                return (
                  <li key={t.id}>
                    {t.title} — {done}/{t.stages.length} stages backed by working services
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}
