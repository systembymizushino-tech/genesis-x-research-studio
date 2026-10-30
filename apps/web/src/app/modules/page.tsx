import { ApiError, PageHeader, Panel, Status } from "@/components/ui";
import { api, type Registry } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function ModulesPage() {
  const registry = await api<Registry>("/system/modules");
  if (!registry.ok) return <ApiError code={registry.code} message={registry.message} />;
  const { services, domains, baseline } = registry.data;
  return (
    <>
      <PageHeader eyebrow="Module status registry" title="What exists versus what is proposed">
        Source of truth: <span className="mono">modules/catalog.yaml</span>. A status changes only with evidence: tests, an evaluation record or a review.
      </PageHeader>
      <Panel title="Foundation services" caption="Blueprint section 20: build these before the long tail of modules">
        <table>
          <thead><tr><th>Service</th><th>Status</th><th>Implemented</th><th>Gaps</th></tr></thead>
          <tbody>
            {services.map((s) => (
              <tr key={s.id}>
                <td>{s.name}<div className="mono">{s.location ?? "—"}</div></td>
                <td><Status value={s.status} /></td>
                <td className="muted">{s.implemented.join(", ") || "—"}</td>
                <td className="muted">{s.gaps.join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
      <Panel title="Scientific domains A–Y" caption="Planned namespaces answer 501 module_not_implemented">
        <table>
          <thead><tr><th>ID</th><th>Domain</th><th>Status</th><th>API</th><th>Additional module</th></tr></thead>
          <tbody>
            {domains.map((d) => (
              <tr key={d.id}>
                <td className="mono">{d.id}</td>
                <td>{d.name}<div className="mono">{d.location ?? "—"}</div></td>
                <td><Status value={d.status} /></td>
                <td className="mono">{d.api_namespace ? `/api/v1/${d.api_namespace}` : "—"}</td>
                <td className="muted">{d.additional_module ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
      <Panel title="Baseline before the rebuild" caption="Retired components keep their history">
        <table>
          <thead><tr><th>Component</th><th>Status</th><th>Note</th></tr></thead>
          <tbody>
            {baseline.map((b) => (
              <tr key={b.id}><td>{b.name}</td><td><Status value={b.status} /></td><td className="muted">{b.note}</td></tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </>
  );
}
