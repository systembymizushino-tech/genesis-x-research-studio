import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api, type Run } from "@/lib/api";
import { leftColumn, noSignal } from "@/lib/projection";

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
  const selfCheck = (
    <form action={runSelfCheck}>
      <button className="btn" type="submit">Run the self-check</button>
    </form>
  );
  if (!runs.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Workflow runs" lede="Runs come from the platform API, which isn't answering.">
          <ApiError code={runs.code} message={runs.message} />
        </Hero>
      </>
    );
  }
  const items = runs.data.items;
  const count = (state: string) => items.filter((r) => r.state === state).length;
  const readings = [
    { value: String(count("succeeded")), label: "runs succeeded" },
    { value: String(count("failed")), label: "runs failed" },
    { value: String(count("requires_approval") + count("queued") + count("running")), label: "queued, running or waiting" },
    { value: defs.ok ? String(defs.data.items.length) : "—", label: "executable workflows" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "pipeline",
          runs: items.map((r) => ({ id: r.id, workflow: r.workflow_id, state: r.state, created: r.created_at, version: r.workflow_version, finished: r.finished_at, requestedBy: r.requested_by, error: r.error?.message ?? null })),
          definitions: defs.ok ? defs.data.items.length : 0,
          callouts: leftColumn(readings.map((r, i) => ({ id: `w${i}`, ...r, tone: i === 1 && count("failed") ? "fault" : i === 2 ? "warn" : "live" }))),
        }}
      />
      <Hero
        title="Workflow runs"
        lede="Each capsule is a run, oldest at the bottom of the spiral and newest at the top, lit by its outcome. The rings at the base are the workflows the worker can execute."
        readings={readings}
      >
        {selfCheck}
      </Hero>
      <div className="stack">
        <Panel title="Runs" caption="Newest first. Submit long analyses with the API or genesis-x run; the worker executes them.">
          {items.length === 0 ? <Empty>No runs yet. Run the self-check to test the worker end to end.</Empty> : (
            <table>
              <thead><tr><th>Workflow</th><th>State</th><th>Requested by</th><th>Created</th><th>Finished</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>
                {items.map((r) => (
                  <HighlightOnHover key={r.id} id={r.id}>
                    <td>{r.workflow_id} <span className="muted">v{r.workflow_version}</span><span className="id">{r.id}</span>{r.error?.message ? <span className="muted">{r.error.message}</span> : null}</td>
                    <td><Status value={r.state} /></td>
                    <td>{r.requested_by}</td>
                    <td className="muted">{when(r.created_at)}</td>
                    <td className="muted">{when(r.finished_at)}</td>
                    <td>
                      {["queued", "running", "requires_approval"].includes(r.state) ? (
                        <form action={cancelRun}><input type="hidden" name="run_id" value={r.id} /><button className="btn btn-danger" type="submit">Cancel run</button></form>
                      ) : null}
                    </td>
                  </HighlightOnHover>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
        <div className="grid-2">
          <Panel title="Executable workflows" caption="Registered, versioned definitions">
            {!defs.ok ? <ApiError code={defs.code} message={defs.message} /> : (
              <table>
                <thead><tr><th>Workflow</th><th>Steps</th><th>Needs</th></tr></thead>
                <tbody>
                  {defs.data.items.map((d) => (
                    <tr key={d.id}>
                      <td>{d.title}<span className="id">{d.id} v{d.version}</span></td>
                      <td className="muted">{d.steps.map((s) => s.id.replaceAll("_", " ") + (s.requires_approval ? " (approval)" : "")).join(", then ")}</td>
                      <td><code>{Object.keys(d.required_inputs).join(", ") || "nothing"}</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Panel>
          <Panel title="Blueprint workflows 1–6" caption="Stages without a working service behind them are planned">
            {!templates.ok ? <ApiError code={templates.code} message={templates.message} /> : (
              <div>
                {templates.data.items.map((t) => {
                  const done = t.stages.filter((s) => s.implemented_by).length;
                  return (
                    <div className="meter" key={t.id}>
                      <span>{t.title}</span>
                      <span className="muted">{done} of {t.stages.length} stages</span>
                      <div className={`meter-bar${done ? "" : " tone-ghost"}`}><span style={{ width: `${Math.max(done ? 4 : 100, (100 * done) / t.stages.length)}%` }} /></div>
                    </div>
                  );
                })}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}
