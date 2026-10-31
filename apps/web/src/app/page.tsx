import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { ApiError, Empty, Hero, Legend, Panel, Status, when } from "@/components/ui";
import { api, type Approval, type Claim, type Dataset, type Registry, type Run } from "@/lib/api";
import { leftColumn, noSignal, registryNodes } from "@/lib/projection";

export const dynamic = "force-dynamic";

const WORKING = ["partially_implemented", "validated_for_scope", "existing_verified", "existing_unverified"];

export default async function Overview() {
  const [registry, runs, approvals, claims, datasets] = await Promise.all([
    api<Registry>("/system/modules"),
    api<{ items: Run[] }>("/workflows/runs?limit=8"),
    api<{ items: Approval[] }>("/governance/approvals?decision=pending"),
    api<{ items: Claim[] }>("/evidence/claims?status=proposed&limit=100"),
    api<{ items: Dataset[] }>("/datasets"),
  ]);

  if (!registry.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title={<><span className="nobr">GENESIS-X</span> Research Studio</>} lede="The projection draws on the live platform API, which isn't answering.">
          <ApiError code={registry.code} message={registry.message} />
        </Hero>
      </>
    );
  }

  const all = [...registry.data.services, ...registry.data.domains];
  const working = all.filter((m) => WORKING.includes(m.status)).length;
  const waiting = approvals.ok ? approvals.data.items.length : null;
  const toReview = claims.ok ? claims.data.items.length : null;
  const datasetCount = datasets.ok ? datasets.data.items.length : null;
  const readings = [
    { value: `${working} of ${all.length}`, label: "services and domains working" },
    { value: waiting === null ? "—" : String(waiting), label: waiting === 1 ? "approval waiting" : "approvals waiting" },
    { value: toReview === null ? "—" : String(toReview), label: toReview === 1 ? "claim to review" : "claims to review" },
    { value: datasetCount === null ? "—" : String(datasetCount), label: datasetCount === 1 ? "dataset registered" : "datasets registered" },
  ];

  return (
    <>
      <Projection
        spec={{
          scene: "core",
          labels: false,
          nodes: registryNodes(registry.data),
          callouts: leftColumn(readings.map((r, i) => ({ id: `r${i}`, ...r, tone: i === 1 && waiting ? "warn" : "live" }))),
        }}
      />
      <Hero
        title={<><span className="nobr">GENESIS-X</span> Research Studio</>}
        lede="Every foundation service and scientific domain, projected from the live module registry. Point at a node for its status; click it to open it in the registry."
        readings={readings}
      />
      <div className="stack">
        <Panel title="How to read the projection" caption={`Registry updated ${registry.data.updated}. The helix is the shared platform core; services orbit it, domains form the outer shell.`}>
          <Legend />
        </Panel>
        <div className="grid-2">
          <Panel title="Recent workflow runs" caption="The worker runs long analyses and records a reproducibility passport for each">
            {!runs.ok ? <ApiError code={runs.code} message={runs.message} /> : runs.data.items.length === 0 ? (
              <Empty>No runs yet. Start the platform self-check from Workflows.</Empty>
            ) : (
              <table>
                <thead><tr><th>Workflow</th><th>State</th><th>Created</th></tr></thead>
                <tbody>
                  {runs.data.items.map((r) => (
                    <HighlightOnHover key={r.id} id={r.id}>
                      <td><a href={`/workflows#${r.id}`}>{r.workflow_id}</a><span className="id">{r.id}</span></td>
                      <td><Status value={r.state} /></td>
                      <td className="muted">{when(r.created_at)}</td>
                    </HighlightOnHover>
                  ))}
                </tbody>
              </table>
            )}
          </Panel>
          <Panel title="Waiting for you" caption="Approvals need someone other than the requester">
            {!approvals.ok ? <ApiError code={approvals.code} message={approvals.message} /> : approvals.data.items.length === 0 ? (
              <Empty>Nothing is waiting for a decision.</Empty>
            ) : (
              <ul className="list">
                {approvals.data.items.map((a) => (
                  <li key={a.id}>
                    <a href="/governance#approvals">{a.action}</a>, requested by {a.requested_by}
                    <span className="id">{a.reasons.join("; ")}</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}
