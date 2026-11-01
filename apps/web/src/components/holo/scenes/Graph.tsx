"use client";

import { Html } from "@react-three/drei";
import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn, selectTarget, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, GraphEdge, GraphNode, LineageEdge, LineageNode, Target } from "../types";

const SPHERE = new THREE.Vector3(1.3, 0.35, 0);
const TOWER_X = -2.75;
const SHELL: Record<string, number> = { seed: 0.55, Gene: 1.45, Pathway: 1.9, Compound: 2.05, Disease: 2.2 };
const KIND_COLOR: Record<string, string> = { Gene: PALETTE.violet, Pathway: PALETTE.beam, Compound: PALETTE.rose, Disease: PALETTE.fault };
const EDGE_COLOR: Record<string, string> = { GiG: PALETTE.violet, GpPW: PALETTE.beam, CbG: PALETTE.rose, DaG: PALETTE.fault, CtD: PALETTE.amber };
const VERB: Record<string, string> = { GiG: "interacts with", GpPW: "takes part in", CbG: "binds", DaG: "is associated with", CtD: "treats" };

const LAYERS: { kinds: string[]; label: string; color: string }[] = [
  { kinds: ["dataset"], label: "datasets", color: PALETTE.quiet },
  { kinds: ["dataset_version"], label: "checksummed versions", color: PALETTE.beam },
  { kinds: ["run"], label: "workflow runs", color: PALETTE.violet },
  { kinds: ["result"], label: "results", color: PALETTE.gold },
  { kinds: ["model_version", "evidence_source"], label: "models and evidence", color: PALETTE.amber },
  { kinds: ["claim"], label: "claims", color: PALETTE.rose },
];

function hash(s: string) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967295;
}

/** A small deterministic 3D force layout: springs along edges, repulsion between all nodes, and a pull towards each kind's shell. */
function layout(nodes: GraphNode[], edges: GraphEdge[]) {
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const pos = nodes.map((n) => {
    const u = hash(n.id) * 2 - 1;
    const t = hash(n.id + "t") * Math.PI * 2;
    const r = SHELL[n.seed ? "seed" : n.kind] ?? 1.6;
    const s = Math.sqrt(1 - u * u);
    return new THREE.Vector3(Math.cos(t) * s * r, u * r * 0.85, Math.sin(t) * s * r);
  });
  const links = edges.map((e) => [index.get(e.source), index.get(e.target)]).filter((l): l is [number, number] => l[0] !== undefined && l[1] !== undefined);
  const force = nodes.map(() => new THREE.Vector3());
  const d = new THREE.Vector3();
  for (let iter = 0; iter < 220; iter++) {
    const cool = 1 - iter / 220;
    force.forEach((f) => f.set(0, 0, 0));
    for (let i = 0; i < pos.length; i++) {
      for (let j = i + 1; j < pos.length; j++) {
        d.subVectors(pos[i], pos[j]);
        const dist2 = Math.max(d.lengthSq(), 0.0025);
        d.multiplyScalar(0.012 / dist2);
        force[i].add(d);
        force[j].sub(d);
      }
    }
    for (const [a, b] of links) {
      d.subVectors(pos[b], pos[a]);
      const len = d.length() || 1e-6;
      d.multiplyScalar((len - 0.5) * 0.06 / len);
      force[a].add(d);
      force[b].sub(d);
    }
    nodes.forEach((n, i) => {
      const target = SHELL[n.seed ? "seed" : n.kind] ?? 1.6;
      const len = pos[i].length() || 1e-6;
      force[i].addScaledVector(pos[i], ((target - len) * 0.08) / len);
      pos[i].addScaledVector(force[i].clampLength(0, 0.2), cool);
    });
  }
  // Fit the cloud inside the projection area, whatever repulsion did.
  const reach = Math.max(...pos.map((p) => p.length()), 1e-6);
  const fit = Math.min(1, 2.1 / reach);
  pos.forEach((p) => p.multiplyScalar(fit));
  return pos;
}

function nodeTarget(n: GraphNode, links: { verb: string; name: string }[]): Target {
  const rows: [string, string][] = [["Kind", n.kind], ["Identifier", n.id.split("::")[1] ?? n.id]];
  if (n.mouse) rows.push(["AGE-X mouse gene", n.mouse]);
  const grouped = new Map<string, string[]>();
  links.forEach((l) => grouped.set(l.verb, [...(grouped.get(l.verb) ?? []), l.name]));
  grouped.forEach((names, verb) => rows.push([verb, names.slice(0, 8).join(", ") + (names.length > 8 ? ` and ${names.length - 8} more` : "")]));
  return {
    id: `kg-${n.id}`,
    kind: n.seed ? "AGE-X gene (human ortholog)" : `${n.kind} in Hetionet`,
    title: n.name,
    detail: n.seed ? `Human ortholog of ${n.mouse}, one of the genes AGE-X selected in every fold.` : `${links.length} connection${links.length === 1 ? "" : "s"} shown here.`,
    rows,
    body: "Hetionet relationships are published associations from 29 sources (2017). A link shows that a relationship was reported, not that it is causal.",
    href: `/knowledge?node=${encodeURIComponent(n.id)}#node`,
    hrefLabel: "Open the node record",
  };
}

function Instanced({ nodes, positions, kind, links, probe }: { nodes: GraphNode[]; positions: THREE.Vector3[]; kind: string; links: Map<string, { verb: string; name: string }[]>; probe: React.RefObject<THREE.Group | null> }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const setHover = useHolo((s) => s.setHover);
  const material = useMemo(() => holoMaterial({ color: KIND_COLOR[kind] ?? PALETTE.violet, intensity: 2.2, base: 0.5, irid: 0.4 }), [kind]);
  const geometry = useMemo(() => {
    if (kind === "Compound") return new THREE.OctahedronGeometry(0.055, 0);
    if (kind === "Disease") return new THREE.IcosahedronGeometry(0.075, 0);
    if (kind === "Pathway") return new THREE.TorusGeometry(0.05, 0.014, 6, 18);
    return new THREE.SphereGeometry(0.04, 12, 8);
  }, [kind]);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const tmp = new THREE.Object3D();
    nodes.forEach((n, i) => {
      tmp.position.copy(positions[i]);
      tmp.rotation.set(hash(n.id) * 3, hash(n.id + "r") * 3, 0);
      tmp.scale.setScalar(n.onPath ? 1.9 : 1);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [nodes, positions]);
  if (!nodes.length) return null;
  const pick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined || !probe.current) return;
    const n = nodes[e.instanceId];
    const marker = new THREE.Object3D();
    marker.position.copy(positions[e.instanceId]);
    probe.current.add(marker);
    setHover(null);
    document.body.style.cursor = "";
    selectStandIn(nodeTarget(n, links.get(n.id) ?? []), marker, "kg");
  };
  return (
    <instancedMesh
      ref={ref}
      args={[geometry, material, nodes.length]}
      frustumCulled={false}
      onClick={pick}
      onPointerMove={(e) => {
        e.stopPropagation();
        if (e.instanceId === undefined) return;
        const n = nodes[e.instanceId];
        document.body.style.cursor = "pointer";
        if (useHolo.getState().hover?.id !== n.id) {
          setHover({ id: n.id, title: n.name, detail: n.kind, position: [e.point.x, e.point.y, e.point.z] });
          sound.tick();
        }
      }}
      onPointerOut={() => {
        document.body.style.cursor = "";
        setHover(null);
      }}
    />
  );
}

function Seed({ node, position, links }: { node: GraphNode; position: THREE.Vector3; links: { verb: string; name: string }[] }) {
  const interact = useInteract();
  const ref = useRef<THREE.Mesh>(null);
  const mat = useMemo(() => holoMaterial({ color: PALETTE.amber, intensity: 3.2, base: 0.85, irid: 0.2 }), []);
  const handlers = interact(nodeTarget(node, links));
  useFrame(() => {
    if (ref.current) ref.current.scale.setScalar((node.onPath ? 1.6 : 1) * (1 + Math.sin(holoTime() * 2 + hash(node.id) * 6) * 0.08));
  });
  return (
    <group position={position}>
      <mesh
        {...handlers}
        ref={(o: THREE.Mesh | null) => {
          handlers.ref(o);
          ref.current = o;
        }}
        material={mat}
      >
        <sphereGeometry args={[0.075, 18, 12]} />
      </mesh>
      <Label text={node.mouse ?? node.name} id={`kg-${node.id}`} always={node.onPath} />
    </group>
  );
}

function Label({ text, id, always = false }: { text: string; id: string; always?: boolean }) {
  const labels = useHolo((s) => s.labels);
  const explore = useHolo((s) => s.explore);
  if (!labels || (!always && !explore)) return null;
  return (
    <Html position={[0.09, 0.06, 0]} zIndexRange={[4, 0]} style={{ pointerEvents: "none" }}>
      <button type="button" className="holo-tag holo-tag-button tone-warn" onClick={() => selectTarget(id)}>
        {text}
      </button>
    </Html>
  );
}

function Edges({ groups }: { groups: { color: string; pairs: [THREE.Vector3, THREE.Vector3][]; hot: boolean }[] }) {
  const built = useMemo(
    () =>
      groups.map((g) => {
        const positions: number[] = [];
        const ts: number[] = [];
        for (const [a, b] of g.pairs) {
          positions.push(a.x, a.y, a.z, b.x, b.y, b.z);
          ts.push(0, 1);
        }
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
        geometry.setAttribute("aT", new THREE.Float32BufferAttribute(ts, 1));
        return { geometry, material: pulseLineMaterial(g.color, g.hot ? 1.2 : 0.35, g.hot ? 1.2 : 0.7) };
      }),
    [groups],
  );
  return (
    <>
      {built.map((b, i) => (
        <lineSegments key={i} geometry={b.geometry} material={b.material} />
      ))}
    </>
  );
}

/** The discovery lineage as a tower of rings: data at the bottom, claims at the top, every link rising. */
function LineageTower({ nodes, edges, positions }: { nodes: LineageNode[]; edges: LineageEdge[]; positions: Map<string, THREE.Vector3> }) {
  const interact = useInteract();
  const mats = useMemo(() => LAYERS.map((l) => holoMaterial({ color: l.color, intensity: 2.4, base: 0.6, irid: 0.3 })), []);
  const ringGeos = useMemo(() => LAYERS.map((_, i) => polylineGeometry(ringPoints(0.95, -2.05 + i * 0.82, 96))), []);
  const ringMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.06, 0.28), []);
  const pairs = useMemo(
    () => edges.map((e) => [positions.get(e.source), positions.get(e.target)]).filter((p): p is [THREE.Vector3, THREE.Vector3] => Boolean(p[0] && p[1])),
    [edges, positions],
  );
  const layerOf = (kind: string) => Math.max(0, LAYERS.findIndex((l) => l.kinds.includes(kind)));
  return (
    <group position={[TOWER_X, 0, 0]}>
      {ringGeos.map((g, i) => (
        <lineSegments key={i} geometry={g} material={ringMat} />
      ))}
      {LAYERS.map((l, i) => (
        <Tag key={l.label} position={[-1.2, -2.05 + i * 0.82, 0]} tone="quiet">{l.label}</Tag>
      ))}
      <Edges groups={[{ color: PALETTE.beamHot, pairs: pairs.map(([a, b]) => [a.clone().sub(new THREE.Vector3(TOWER_X, 0, 0)), b.clone().sub(new THREE.Vector3(TOWER_X, 0, 0))]), hot: false }]} />
      {nodes.map((n) => {
        const p = positions.get(n.id);
        if (!p) return null;
        const href = n.kind === "run" ? `/workflows#${n.id}` : n.kind.startsWith("dataset") ? "/datasets" : n.kind === "claim" ? "/evidence" : `/knowledge?trace=${n.id}#trace`;
        return (
          <mesh
            key={n.id}
            position={[p.x - TOWER_X, p.y, p.z]}
            material={mats[layerOf(n.kind)]}
            {...interact({ id: `lin-${n.id}`, kind: n.kind.replaceAll("_", " "), title: n.label, detail: n.id, rows: n.rows, href, hrefLabel: "Open it", body: "Click the trace link to see everything this object came from and everything built on it." })}
          >
            {n.kind === "claim" ? <octahedronGeometry args={[0.07, 0]} /> : n.kind === "run" ? <boxGeometry args={[0.08, 0.08, 0.08]} /> : <sphereGeometry args={[0.05, 14, 10]} />}
          </mesh>
        );
      })}
    </group>
  );
}

export function GraphScene({ nodes, edges, lineage, bridge, callouts }: { nodes: GraphNode[]; edges: GraphEdge[]; lineage: { nodes: LineageNode[]; edges: LineageEdge[] }; bridge: { from: string; to: string[] } | null; callouts: Callout[] }) {
  const sphere = useRef<THREE.Group>(null);
  const probe = useRef<THREE.Group>(null);
  const positions = useMemo(() => layout(nodes, edges), [nodes, edges]);
  const byId = useMemo(() => new Map(nodes.map((n, i) => [n.id, { node: n, pos: positions[i] }])), [nodes, positions]);
  const links = useMemo(() => {
    const out = new Map<string, { verb: string; name: string }[]>();
    for (const e of edges) {
      const a = byId.get(e.source)?.node;
      const b = byId.get(e.target)?.node;
      if (!a || !b) continue;
      const verb = VERB[e.metaedge] ?? e.metaedge;
      out.set(a.id, [...(out.get(a.id) ?? []), { verb, name: b.name }]);
      out.set(b.id, [...(out.get(b.id) ?? []), { verb: `${verb} (from)`, name: a.name }]);
    }
    return out;
  }, [edges, byId]);
  const edgeGroups = useMemo(() => {
    const groups = new Map<string, [THREE.Vector3, THREE.Vector3][]>();
    const hot: [THREE.Vector3, THREE.Vector3][] = [];
    for (const e of edges) {
      const a = byId.get(e.source)?.pos;
      const b = byId.get(e.target)?.pos;
      if (!a || !b) continue;
      if (e.onPath) hot.push([a, b]);
      else groups.set(e.metaedge, [...(groups.get(e.metaedge) ?? []), [a, b]]);
    }
    return [...[...groups].map(([m, pairs]) => ({ color: EDGE_COLOR[m] ?? PALETTE.quiet, pairs, hot: false })), ...(hot.length ? [{ color: PALETTE.beamHot, pairs: hot, hot: true }] : [])];
  }, [edges, byId]);
  const lineagePositions = useMemo(() => {
    const out = new Map<string, THREE.Vector3>();
    LAYERS.forEach((layer, li) => {
      const members = lineage.nodes.filter((n) => layer.kinds.includes(n.kind));
      members.forEach((n, i) => {
        const a = (i / Math.max(members.length, 1)) * Math.PI * 2 + li * 0.4;
        out.set(n.id, new THREE.Vector3(TOWER_X + Math.cos(a) * 0.95, -2.05 + li * 0.82, Math.sin(a) * 0.95));
      });
    });
    return out;
  }, [lineage.nodes]);
  const bridgeGeo = useMemo(() => {
    if (!bridge) return null;
    const from = lineagePositions.get(bridge.from);
    if (!from) return null;
    const pairs: [THREE.Vector3, THREE.Vector3][] = [];
    for (const id of bridge.to) {
      const to = byId.get(id)?.pos;
      if (to) pairs.push([from, to.clone().add(SPHERE)]);
    }
    return pairs.length ? pairs : null;
  }, [bridge, lineagePositions, byId]);

  // The graph holds still (the bridge from the lineage tower is anchored to it); light pulses along every edge instead.
  useFrame(() => {
    if (sphere.current) sphere.current.position.y = SPHERE.y + Math.sin(holoTime() * 0.5) * 0.04 * Math.min(1, motion.scale);
  });
  const kinds = ["Gene", "Pathway", "Compound", "Disease"];
  const seeds = nodes.filter((n) => n.seed);
  return (
    <group>
      <group ref={sphere} position={SPHERE}>
        <group ref={probe} />
        <Edges groups={edgeGroups} />
        {kinds.map((k) => {
          const list = nodes.filter((n) => !n.seed && n.kind === k);
          return <Instanced key={k} kind={k} nodes={list} positions={list.map((n) => byId.get(n.id)!.pos)} links={links} probe={probe} />;
        })}
        {seeds.map((n) => (
          <Seed key={n.id} node={n} position={byId.get(n.id)!.pos} links={links.get(n.id) ?? []} />
        ))}
        {nodes.filter((n) => n.onPath && !n.seed).map((n) => {
          const p = byId.get(n.id)!.pos;
          return <Tag key={n.id} position={[p.x + 0.1, p.y + 0.1, p.z]} tone="valid">{n.name}</Tag>;
        })}
      </group>
      <Tag position={[SPHERE.x, SPHERE.y + 2.65, 0]} tone="warn">{`AGE-X genes in Hetionet: ${seeds.length} genes, ${nodes.length - seeds.length} neighbours`}</Tag>
      <LineageTower nodes={lineage.nodes} edges={lineage.edges} positions={lineagePositions} />
      <Tag position={[TOWER_X, 2.95, 0]} tone="live">Discovery lineage</Tag>
      {bridgeGeo ? <Edges groups={[{ color: PALETTE.amber, pairs: bridgeGeo, hot: false }]} /> : null}
      <Callouts items={callouts} />
    </group>
  );
}
