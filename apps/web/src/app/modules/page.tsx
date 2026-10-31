import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { ApiError, Hero, Legend, Panel, Status } from "@/components/ui";
import { api, type Registry } from "@/lib/api";
import { leftColumn, noSignal, registryNodes } from "@/lib/projection";

export const dynamic = "force-dynamic";

export default async function ModulesPage() {
  const registry = await api<Registry>("/system/modules");
  if (!registry.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Module registry" lede="The registry comes from the platform API, which isn't answering.">
          <ApiError code={registry.code} message={registry.message} />
        </Hero>
      </>
    );
  }
  const { services, domains, baseline, counts } = registry.data;
  const readings = [
    { value: String(counts.partially_implemented ?? 0), label: "partially implemented" },
    { value: String((counts.validated_for_scope ?? 0) + (counts.existing_verified ?? 0)), label: "validated or verified" },
    { value: String(counts.experimental ?? 0), label: "experimental" },
    { value: String(counts.planned ?? 0), label: "planned, not built yet" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "core",
          labels: true,
          nodes: registryNodes(registry.data),
          callouts: leftColumn(readings.map((r, i) => ({ id: `m${i}`, ...r, tone: (["live", "valid", "warn", "ghost"] as const)[i] }))),
        }}
      />
      <Hero
        title="Module registry"
        lede="The 10 foundation services orbit the helix and the 26 scientific domains form the outer shell. A status changes only with evidence: tests, an evaluation record or a review. Point at a row to find it in the projection."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Foundation services" caption="Build these before the long tail of domain modules">
          <table>
            <thead><tr><th>Service</th><th>Status</th><th>Implemented</th><th>Gaps</th></tr></thead>
            <tbody>
              {services.map((s) => (
                <HighlightOnHover key={s.id} id={s.id}>
                  <td>{s.name}<span className="id">{s.location ?? "no code yet"}</span></td>
                  <td><Status value={s.status} /></td>
                  <td className="muted">{s.implemented.join(", ") || "—"}</td>
                  <td className="muted">{s.gaps.join(", ") || "—"}</td>
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
        </Panel>
        <Panel title="Scientific domains A–Y" caption="Planned domains have an API namespace that answers 501 until they ship">
          <table>
            <thead><tr><th>Domain</th><th>Status</th><th>API</th><th>Related module</th></tr></thead>
            <tbody>
              {domains.map((d) => (
                <HighlightOnHover key={d.id} id={d.id}>
                  <td><span className="num">{d.id}</span> {d.name}<span className="id">{d.location ?? "no code yet"}</span></td>
                  <td><Status value={d.status} /></td>
                  <td><code>{d.api_namespace ? `/api/v1/${d.api_namespace}` : "—"}</code></td>
                  <td className="muted">{d.additional_module ?? "—"}</td>
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
        </Panel>
        <div className="grid-2">
          <Panel title="Before the rebuild" caption="Retired components keep their history">
            <table>
              <thead><tr><th>Component</th><th>Status</th><th>Note</th></tr></thead>
              <tbody>
                {baseline.map((b) => (
                  <tr key={b.id}><td>{b.name}</td><td><Status value={b.status} /></td><td className="muted">{b.note}</td></tr>
                ))}
              </tbody>
            </table>
          </Panel>
          <Panel title="How to read the projection">
            <Legend />
          </Panel>
        </div>
      </div>
    </>
  );
}
