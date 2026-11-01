import Link from "next/link";

import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { GraphEdge, GraphNode, LineageNode } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel } from "@/components/ui";
import { api, type KgAgex, type KgNeighbor, type KgNode, type KgPathStep, type KgStatus, type LineageGraph } from "@/lib/api";
import { when } from "@/lib/format";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const fmt = new Intl.NumberFormat("en-IN");

// How each Hetionet relationship reads in each direction along a path.
const FORWARD: Record<string, string> = {
  associates: "is associated with", interacts: "interacts with", participates: "takes part in", covaries: "covaries with", localizes: "localizes to",
  "is a": "is a", "part of": "is part of",
};
const BACKWARD: Record<string, string> = {
  associates: "is associated with", interacts: "interacts with", participates: "includes", covaries: "covaries with", resembles: "resembles",
  binds: "is bound by", treats: "is treated by", palliates: "is palliated by", causes: "is caused by", expresses: "is expressed in",
  upregulates: "is upregulated by", downregulates: "is downregulated by", regulates: "is regulated by", presents: "is presented by",
  localizes: "is the site of", includes: "is included in", "is a": "has subtype", "part of": "has part",
};
const verbText = (verb: string, direction: "in" | "out") => (direction === "out" ? FORWARD[verb] ?? verb : BACKWARD[verb] ?? `${verb} (reverse)`);
const KIND_WORD: Record<string, string> = {
  dataset: "Dataset", dataset_version: "Dataset version", run: "Workflow run", result: "Result", model_version: "Model version", evidence_source: "Evidence source", claim: "Claim",
};

function lineageRows(n: LineageGraph["nodes"][number]): [string, string][] {
  const rows: [string, string][] = [["Kind", KIND_WORD[n.kind] ?? n.kind], ["ID", n.id]];
  for (const key of ["state", "created_at", "requested_by", "uri", "sha256", "license", "lifecycle", "maturity", "status", "source_type"]) {
    const v = n[key];
    if (typeof v === "string" && v) rows.push([key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()), key === "sha256" ? `${v.slice(0, 16)}…` : key === "created_at" ? when(v) : v]);
  }
  return rows;
}

// Example connections (the snapshot script records these, so they also work on the read-only copy).
const PATH_EXAMPLES: [string, string][] = [["CDKN2A", "breast cancer"], ["MAPT", "Alzheimer's disease"], ["ADAMTS5", "osteoarthritis"], ["PPARGC1B", "obesity"], ["ABCC1", "Docetaxel"], ["CDKN2A", "MAPT"]];

async function resolveNode(text: string): Promise<KgNode | null> {
  if (!text) return null;
  if (text.includes("::")) {
    const r = await api<KgNode>(`/knowledge-graph/reference/nodes/${encodeURIComponent(text)}?limit=1`);
    return r.ok ? r.data : null;
  }
  const r = await api<{ items: KgNode[] }>(`/knowledge-graph/reference/search?q=${encodeURIComponent(text)}&limit=1`);
  return r.ok ? r.data.items[0] ?? null : null;
}

export default async function KnowledgePage({ searchParams }: { searchParams: Promise<{ node?: string; from?: string; to?: string; trace?: string }> }) {
  const params = await searchParams;
  const status = await api<KgStatus>("/knowledge-graph/reference/status");
  if (!status.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Knowledge graph" lede="The knowledge graph comes from the platform API, which isn't answering.">
          <ApiError code={status.code} message={status.message} />
        </Hero>
      </>
    );
  }
  const [agex, lineage] = await Promise.all([api<KgAgex>("/knowledge-graph/agex"), api<LineageGraph>("/knowledge-graph/lineage")]);
  const fromText = (params.from ?? "").trim().slice(0, 120);
  const toText = (params.to ?? "").trim().slice(0, 120);
  const [fromNode, toNode] = status.data.available ? await Promise.all([resolveNode(fromText), resolveNode(toText)]) : [null, null];
  const pathResult = fromNode && toNode
    ? await api<{ paths: KgPathStep[][] }>(`/knowledge-graph/reference/paths?source=${encodeURIComponent(fromNode.id)}&target=${encodeURIComponent(toNode.id)}`)
    : null;
  const paths = pathResult?.ok ? pathResult.data.paths : [];
  const nodeRecord = params.node && status.data.available
    ? await api<KgNode & { degree: Record<string, number>; neighbors: KgNeighbor[] }>(`/knowledge-graph/reference/nodes/${encodeURIComponent(params.node)}?limit=80`)
    : null;
  const trace = params.trace ? await api<{ object: LineageGraph["nodes"][number]; upstream: LineageGraph["nodes"]; downstream: LineageGraph["nodes"] }>(`/knowledge-graph/lineage/${encodeURIComponent(params.trace)}`) : null;

  // Graph for the hologram: AGE-X's neighbourhood, plus the first path found (highlighted).
  const mapping = agex.ok && agex.data.available ? agex.data.mapping ?? [] : [];
  const mouseOf = new Map<string, string>();
  mapping.forEach((m) => m.nodes.forEach((id) => mouseOf.set(id, m.mouse)));
  const nodes = new Map<string, GraphNode>();
  const edges: GraphEdge[] = [];
  if (agex.ok && agex.data.available) {
    for (const n of agex.data.nodes ?? []) nodes.set(n.id, { id: n.id, kind: n.kind, name: n.name, seed: Boolean(n.seed), mouse: mouseOf.get(n.id) ?? null, onPath: false });
    for (const e of agex.data.edges ?? []) edges.push({ ...e, onPath: false });
  }
  const best = paths[0];
  if (best) {
    for (const step of best) {
      for (const end of [step.from, step.to]) {
        const existing = nodes.get(end.id);
        nodes.set(end.id, existing ? { ...existing, onPath: true } : { id: end.id, kind: end.kind, name: end.name, seed: false, mouse: null, onPath: true });
      }
      const [a, b] = step.direction === "out" ? [step.from.id, step.to.id] : [step.to.id, step.from.id];
      edges.push({ source: a, target: b, metaedge: step.metaedge, onPath: true });
    }
  }
  const lineageNodes: LineageNode[] = lineage.ok ? lineage.data.nodes.map((n) => ({ id: n.id, kind: n.kind, label: n.label, rows: lineageRows(n) })) : [];
  const stabilityResult = lineage.ok && agex.ok && agex.data.stability_run_id
    ? lineage.data.edges.find((e) => e.source === agex.data.stability_run_id && e.relation === "produced")?.target ?? null
    : null;

  const seeds = [...nodes.values()].filter((n) => n.seed);
  const counts = status.data.counts ?? {};
  const readings = [
    { value: status.data.available ? fmt.format(Object.entries(counts).filter(([k]) => k.endsWith("nodes") || k.endsWith("terms")).reduce((s, [, v]) => s + v, 0)) : "—", label: "nodes in the reference graph" },
    { value: status.data.available ? fmt.format(Object.entries(counts).filter(([k]) => k.endsWith("edges") || k.endsWith("relations")).reduce((s, [, v]) => s + v, 0)) : "—", label: "relationships" },
    { value: `${mapping.filter((m) => m.nodes.length).length} of ${mapping.length || "—"}`, label: "AGE-X genes found in Hetionet" },
    { value: lineage.ok ? String(lineage.data.nodes.length) : "—", label: "objects in the discovery lineage" },
  ];

  return (
    <>
      <Projection
        spec={{
          scene: "graph",
          nodes: [...nodes.values()],
          edges,
          lineage: { nodes: lineageNodes, edges: lineage.ok ? lineage.data.edges : [] },
          bridge: stabilityResult ? { from: stabilityResult, to: seeds.map((s) => s.id) } : null,
          callouts: [],
        }}
      />
      <Hero
        title="Knowledge graph"
        lede="Right: AGE-X's genes inside Hetionet, with the drugs, diseases, pathways and partner genes published relationships connect them to. Left: the discovery lineage, every dataset, run, result and claim on this platform and what each came from. The amber bridge joins the gene-stability result to the genes it named."
        readings={readings}
        showReadings
      >
        <form className="gene-search path-search" action="/knowledge" method="get" role="search">
          <label htmlFor="from">Find how two things connect</label>
          <div>
            <input id="from" name="from" defaultValue={fromText} placeholder="From, e.g. CDKN2A" autoComplete="off" />
            <input name="to" defaultValue={toText} placeholder="To, e.g. breast cancer" aria-label="To" autoComplete="off" />
            <button type="submit" className="btn">Find paths</button>
          </div>
          <p className="path-examples">
            Try{" "}
            {PATH_EXAMPLES.map(([from, to], i) => (
              <span key={`${from}-${to}`}>
                {i ? ", " : ""}
                <Link href={`/knowledge?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}#paths`}>{from} to {to}</Link>
              </span>
            ))}
          </p>
        </form>
      </Hero>

      <div className="stack">
        {!status.data.available ? (
          <Panel title="Reference graph not built">
            <div className="steps">
              <p>Run these from WSL, in the project folder:</p>
              <pre>{"genesis-x data fetch --only hetionet,hetionet_nodes --register\ngenesis-x run knowledge.build_reference_graph"}</pre>
            </div>
          </Panel>
        ) : null}

        {fromText || toText ? (
          <Panel id="paths" title={best ? `${fromNode?.name} to ${toNode?.name}` : "No connection found"}
            caption={fromNode && toNode ? `Shortest paths up to three steps, skipping expression and GO-membership edges. ${paths.length} found.` : `Could not find ${!fromNode ? `"${fromText}"` : `"${toText}"`} in the graph.`}>
            {paths.length ? (
              <ol className="paths">
                {paths.slice(0, 12).map((p, i) => (
                  <li key={i}>
                    {p.map((s, j) => (
                      <span key={j}>
                        {j === 0 ? <Link href={`/knowledge?node=${encodeURIComponent(s.from.id)}#node`}>{s.from.name}</Link> : null}
                        <span className="muted"> {verbText(s.verb, s.direction)} </span>
                        <Link href={`/knowledge?node=${encodeURIComponent(s.to.id)}#node`}>{s.to.name}</Link>
                      </span>
                    ))}
                  </li>
                ))}
              </ol>
            ) : (
              <Empty>Try names as Hetionet writes them (human gene symbols such as CDKN2A, drug names, disease names) or an identifier like Gene::1029.</Empty>
            )}
          </Panel>
        ) : null}

        {nodeRecord?.ok ? (
          <Panel id="node" title={nodeRecord.data.name} caption={`${nodeRecord.data.kind}, ${nodeRecord.data.id}, from ${nodeRecord.data.source}`}>
            <table>
              <thead><tr><th>Relationship</th><th>Node</th><th>Kind</th></tr></thead>
              <tbody>
                {nodeRecord.data.neighbors.map((n, i) => (
                  <tr key={i}>
                    <td className="muted">{verbText(n.verb, n.direction)}</td>
                    <td><Link href={`/knowledge?node=${encodeURIComponent(n.node.id)}#node`}>{n.node.name}</Link></td>
                    <td className="muted">{n.node.kind}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="note muted">All relationships by type: {Object.entries(nodeRecord.data.degree).map(([k, v]) => `${k} ${fmt.format(v)}`).join(", ")}.</p>
          </Panel>
        ) : null}

        <Panel title="AGE-X genes in Hetionet" caption="Mouse genes reach Hetionet through their MGI human orthologs. Hover a row to light the gene in the graph.">
          {mapping.length ? (
            <table>
              <thead><tr><th>AGE-X gene</th><th>Human ortholog</th><th>Drugs that bind it</th><th>Diseases</th><th>Pathways</th><th>Partners</th></tr></thead>
              <tbody>
                {mapping.map((m) => {
                  const id = m.nodes[0];
                  const around = edges.filter((e) => e.source === id || e.target === id);
                  const count = (metaedge: string) => around.filter((e) => e.metaedge === metaedge).length;
                  return (
                    <HighlightOnHover key={m.mouse} id={id ? `kg-${id}` : `none-${m.mouse}`}>
                      <td><strong>{m.mouse}</strong></td>
                      <td>{id ? <Link href={`/knowledge?node=${encodeURIComponent(id)}#node`}>{m.human.join(", ")}</Link> : <span className="muted">{m.human.join(", ") || "no ortholog in MGI"}{m.human.length ? " (not in Hetionet)" : ""}</span>}</td>
                      <td>{id ? count("CbG") : "—"}</td>
                      <td>{id ? count("DaG") : "—"}</td>
                      <td>{id ? count("GpPW") : "—"}</td>
                      <td>{id ? count("GiG") : "—"}</td>
                    </HighlightOnHover>
                  );
                })}
              </tbody>
            </table>
          ) : (
            <Empty>{agex.ok ? agex.data.message ?? "No AGE-X genes to show." : agex.message}</Empty>
          )}
          <p className="note muted">The graph shows up to six drugs, six diseases, five pathways and five partners per gene, and drugs that treat those diseases. Counts above are for what is drawn.</p>
        </Panel>

        <div className="grid-2">
          <Panel id="trace" title={trace?.ok ? `Lineage of ${trace.data.object.label}` : "Discovery lineage"} caption={trace?.ok ? `${KIND_WORD[trace.data.object.kind] ?? trace.data.object.kind} ${trace.data.object.id}` : "Click an object in the lineage tower and choose Open it to trace it."}>
            {trace?.ok ? (
              <div className="trace">
                <section>
                  <h3>Came from ({trace.data.upstream.length})</h3>
                  <ul>{trace.data.upstream.map((n) => <li key={n.id}><Link href={`/knowledge?trace=${n.id}#trace`}>{n.label}</Link> <span className="id">{KIND_WORD[n.kind] ?? n.kind}</span></li>)}</ul>
                </section>
                <section>
                  <h3>Built on it ({trace.data.downstream.length})</h3>
                  <ul>{trace.data.downstream.map((n) => <li key={n.id}><Link href={`/knowledge?trace=${n.id}#trace`}>{n.label}</Link> <span className="id">{KIND_WORD[n.kind] ?? n.kind}</span></li>)}</ul>
                </section>
              </div>
            ) : lineage.ok ? (
              <table>
                <tbody>
                  {Object.entries(lineage.data.counts).map(([k, v]) => <tr key={k}><td>{KIND_WORD[k] ?? k}</td><td>{v}</td></tr>)}
                  <tr><td>Links between them</td><td>{lineage.data.edges.length}</td></tr>
                </tbody>
              </table>
            ) : (
              <Empty>{lineage.message}</Empty>
            )}
          </Panel>
          <Panel title="Reference graph" caption={status.data.available ? `Built ${when(status.data.built_at)} by run ${status.data.run_id}` : "Not built yet"}>
            {status.data.available ? (
              <table>
                <thead><tr><th>Kind</th><th>Nodes</th></tr></thead>
                <tbody>{(status.data.kinds ?? []).map((k) => <tr key={k.kind}><td>{k.kind}</td><td>{fmt.format(k.nodes)}</td></tr>)}</tbody>
              </table>
            ) : (
              <Empty>{status.data.message}</Empty>
            )}
            <ul className="limits">{(status.data.limitations ?? []).map((l) => <li key={l}>{l}</li>)}</ul>
          </Panel>
        </div>
      </div>
    </>
  );
}
