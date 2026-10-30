import { ApiError, Empty, PageHeader, Panel, Status, when } from "@/components/ui";
import { api, type Model } from "@/lib/api";

export const dynamic = "force-dynamic";

interface AgingHealth {
  predictions_enabled: boolean;
  status: string;
  message?: string;
  model_version_id?: string;
  lifecycle?: string;
  validation?: { status: string; independent_validation: boolean };
}

export default async function ModelsPage() {
  const [models, aging] = await Promise.all([api<{ items: Model[] }>("/models"), api<AgingHealth>("/aging/health")]);
  return (
    <>
      <PageHeader eyebrow="Model registry · AGE-X" title="Models, lifecycle and validated scope">
        Presence in the registry never authorizes use. Research inference needs an evaluated version; production needs one approved for a stated scope.
      </PageHeader>
      <Panel title="AGE-X age-stage prediction" caption="Recorded chronological age-stage labels only — not biological age, senescence or rejuvenation">
        {!aging.ok ? <ApiError code={aging.code} message={aging.message} /> : aging.data.predictions_enabled ? (
          <p className="muted">
            Ready: version <span className="mono">{aging.data.model_version_id}</span> · <Status value={aging.data.lifecycle ?? ""} /> · validation{" "}
            <span className="mono">{aging.data.validation?.status}</span>
            {aging.data.validation?.independent_validation ? "" : " (no independent validation)"}
          </p>
        ) : (
          <Empty>{aging.data.message}</Empty>
        )}
      </Panel>
      <Panel title="Registered models">
        {!models.ok ? <ApiError code={models.code} message={models.message} /> : models.data.items.length === 0 ? (
          <Empty>No models yet. Run the aging.train_stage_classifier workflow on a registered dataset version.</Empty>
        ) : (
          <table>
            <thead><tr><th>Model / version</th><th>Lifecycle</th><th>Validation</th><th>Artifact</th><th>Created</th></tr></thead>
            <tbody>
              {models.data.items.flatMap((m) =>
                m.versions.map((v) => (
                  <tr key={v.id}>
                    <td>{m.name} <span className="mono">{v.version}</span><div className="muted">{m.intended_use}</div></td>
                    <td><Status value={v.lifecycle} /></td>
                    <td className="mono">{v.validation.status}{v.validation.independent_validation ? " · independent" : ""}</td>
                    <td className="mono">{v.artifact_uri}</td>
                    <td className="mono">{when(v.created_at)}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}
