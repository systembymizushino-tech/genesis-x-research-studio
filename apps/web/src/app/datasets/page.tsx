import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import { ApiError, Empty, Hero, Panel, Status } from "@/components/ui";
import { api, type Dataset } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

function totalBytes(d: Dataset) {
  return d.versions.reduce((sum, v) => sum + (v.size_bytes ?? 0), 0);
}

export default async function DatasetsPage() {
  const datasets = await api<{ items: Dataset[] }>("/datasets");
  if (!datasets.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Datasets" lede="The dataset registry comes from the platform API, which isn't answering.">
          <ApiError code={datasets.code} message={datasets.message} />
        </Hero>
      </>
    );
  }
  const items = [...datasets.data.items].sort((a, b) => totalBytes(b) - totalBytes(a));
  const bytes = items.reduce((s, d) => s + totalBytes(d), 0);
  const researchOnly = items.filter((d) => !d.permitted_uses.includes("commercial")).length;
  const readings = [
    { value: String(items.length), label: items.length === 1 ? "dataset registered" : "datasets registered" },
    { value: bytes ? formatBytes(bytes) : "—", label: "in registered versions" },
    { value: String(items.reduce((s, d) => s + d.versions.length, 0)), label: "checksummed versions" },
    { value: String(researchOnly), label: "limited to research use" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "vault",
          datasets: items.map((d) => {
            const latest = d.versions[d.versions.length - 1];
            return {
              id: d.id, name: d.name, license: d.license, bytes: totalBytes(d), versions: d.versions.length, commercial: d.permitted_uses.includes("commercial"),
              description: d.description, uses: d.permitted_uses, versionId: latest?.id, versionLabel: latest?.version, sha: latest?.checksum_sha256, qc: latest?.qc_status, uri: latest?.uri,
            };
          }),
          callouts: leftColumn(readings.map((r, i) => ({ id: `d${i}`, ...r, tone: i === 3 ? "ghost" : "live" })), -2.5, 1.9, 1.15),
        }}
      />
      <Hero
        title="Datasets"
        lede="Each column is a registered dataset. Height grows with its size on disk; cyan where the license allows commercial use, violet where it is limited to research. Empty outlines are free slots."
        readings={readings}
      />
      <div className="stack">
        <Panel title="Registered datasets" caption="Every version is immutable and checksummed; workflows refuse a version whose checksum no longer matches">
          {items.length === 0 ? (
            <Empty>No datasets yet. Download and register the tier 1 sources from WSL with genesis-x data fetch --tier 1 --register.</Empty>
          ) : (
            <table>
              <thead><tr><th>Dataset</th><th>License and uses</th><th>Versions</th><th>Size</th><th>QC</th></tr></thead>
              <tbody>
                {items.map((d) => {
                  const latest = d.versions[d.versions.length - 1];
                  return (
                    <HighlightOnHover key={d.id} id={d.id}>
                      <td>{d.name}<span className="muted">{d.description ? ` ${d.description}` : ""}</span><span className="id">{latest?.uri ?? d.id}</span></td>
                      <td>{d.license}<span className="muted">{` ${d.permitted_uses.join(", ")}`}</span></td>
                      <td>{d.versions.length}<span className="id">{latest ? `${latest.version}, sha256 ${latest.checksum_sha256?.slice(0, 12) ?? "pending"}` : "none"}</span></td>
                      <td className="num">{formatBytes(totalBytes(d))}</td>
                      <td>{latest ? <Status value={latest.qc_status} /> : null}</td>
                    </HighlightOnHover>
                  );
                })}
              </tbody>
            </table>
          )}
        </Panel>
        <Panel title="Getting more data" caption="Downloads run on your computer (WSL); the manifest lists 48 sources with their licenses">
          <ul className="notes">
            <li>See sizes before downloading: <span className="cmd">genesis-x data fetch --tier 2 --dry-run</span></li>
            <li>Download and register: <span className="cmd">genesis-x data fetch --tier 1 --register</span></li>
            <li>Files already on disk are never overwritten without --force, and error pages are rejected instead of saved.</li>
          </ul>
        </Panel>
      </div>
    </>
  );
}
