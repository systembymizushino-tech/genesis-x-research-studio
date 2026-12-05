"use client";

import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, NetNode, Target } from "../types";

const CENTER = new THREE.Vector3(1.0, 0.15, -0.6);
const RADIUS = 1.9;
const UP = new THREE.Color("#ff6fb0");
const DOWN = new THREE.Color(PALETTE.beam);

/** Deterministic spring layout (Fruchterman-Reingold) of one connected component, normalised to unit radius. */
function springs(n: number, links: [number, number][], seed0: number): THREE.Vector3[] {
  let seed = seed0;
  const rand = () => {
    seed = (seed * 1103515245 + 12345) % 2147483648;
    return seed / 2147483648 - 0.5;
  };
  if (n === 1) return [new THREE.Vector3()];
  const p = Array.from({ length: n }, () => new THREE.Vector3(rand(), rand(), rand() * 0.6));
  const k = Math.cbrt(1 / n) * 0.9;
  const deg = new Array(n).fill(0);
  for (const [a, b] of links) {
    deg[a]++;
    deg[b]++;
  }
  const disp = p.map(() => new THREE.Vector3());
  let t = 0.12;
  for (let it = 0; it < 240; it++) {
    disp.forEach((d) => d.set(0, 0, 0));
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const d = p[i].clone().sub(p[j]);
        const dist = Math.max(d.length(), 1e-3);
        d.multiplyScalar((k * k) / dist / dist);
        disp[i].add(d);
        disp[j].sub(d);
      }
    }
    for (const [a, b] of links) {
      const d = p[a].clone().sub(p[b]);
      const dist = Math.max(d.length(), 1e-3);
      d.multiplyScalar(dist / k / Math.sqrt(Math.max(deg[a], deg[b]))); // a dense module would otherwise pull into a point
      disp[a].sub(d);
      disp[b].add(d);
    }
    for (let i = 0; i < n; i++) {
      const len = disp[i].length();
      if (len > 0) p[i].add(disp[i].multiplyScalar(Math.min(len, t) / len));
      p[i].z *= 0.97; // flatten towards the viewer
    }
    t *= 0.985;
  }
  const c = p.reduce((acc, v) => acc.add(v), new THREE.Vector3()).multiplyScalar(1 / n);
  p.forEach((v) => v.sub(c));
  // Scale by the 75th-percentile radius and pull the few stragglers in, so one far node cannot shrink the rest.
  const lengths = p.map((v) => v.length()).sort((a, b) => a - b);
  const r = Math.max(lengths[Math.floor(0.75 * (lengths.length - 1))], 1e-6);
  return p.map((v) => {
    v.multiplyScalar(0.85 / r);
    if (v.length() > 1) v.setLength(1);
    return v;
  });
}

/**
 * Layout by connected component: each module gets its own spring layout, sized by the square root of its
 * gene count; the largest sits in the middle and the rest ring it, so one dense module neither collapses
 * into a point nor pushes the small ones off the stage.
 */
function layout(nodes: NetNode[], edges: [string, string][]): THREE.Vector3[] {
  const n = nodes.length;
  const index = new Map(nodes.map((d, i) => [d.id, i]));
  const links = edges.map(([a, b]) => [index.get(a), index.get(b)]).filter((e): e is [number, number] => e[0] !== undefined && e[1] !== undefined);
  const parent = Array.from({ length: n }, (_, i) => i);
  const find = (i: number): number => (parent[i] === i ? i : (parent[i] = find(parent[i])));
  for (const [a, b] of links) parent[find(a)] = find(b);
  const groups = new Map<number, number[]>();
  for (let i = 0; i < n; i++) groups.set(find(i), [...(groups.get(find(i)) ?? []), i]);
  const comps = [...groups.values()].sort((a, b) => b.length - a.length || a[0] - b[0]);
  const out: THREE.Vector3[] = Array.from({ length: n }, () => new THREE.Vector3());
  if (!comps.length) return out;
  const biggest = comps[0].length;
  const main = comps.length === 1 ? RADIUS : RADIUS * 0.7;
  const ring = comps.slice(1);
  const radii = ring.map((c) => Math.max(0.1, main * Math.sqrt(c.length / biggest) * 0.8));
  const around = radii.reduce((a, r) => a + 2 * r + 0.08, 0);
  const ringR = Math.max(main + 0.35, around / (2 * Math.PI));
  let angle = Math.PI / 2;
  comps.forEach((c, ci) => {
    const local = new Map(c.map((g, i) => [g, i]));
    const pts = springs(c.length, links.filter(([a, b]) => local.has(a) && local.has(b)).map(([a, b]) => [local.get(a)!, local.get(b)!]), 12345 + ci * 97);
    let centre = new THREE.Vector3();
    let r = main;
    if (ci > 0) {
      r = radii[ci - 1];
      const step = (r + 0.04) / ringR;
      angle += step;
      centre = new THREE.Vector3(Math.cos(angle) * ringR, Math.sin(angle) * ringR * 0.72, -0.2);
      angle += step;
    }
    c.forEach((g, i) => out[g].copy(pts[i]).multiplyScalar(r).add(centre).add(CENTER));
  });
  return out;
}

function nodeTarget(d: NetNode, title: string): Target {
  return {
    id: `gene-${d.id}`, kind: `Gene in the ${title} network`, title: d.id,
    detail: d.log2fc === null ? "Not significant on its own here." : `${d.log2fc > 0 ? "Higher" : "Lower"} in the oldest donors (log2 fold change ${d.log2fc.toFixed(2)}); ${d.degree} high-confidence STRING partner(s) among this context's age-associated genes.`,
    rows: [["Partners in the subnetwork", String(d.degree)], ["log2 fold change", d.log2fc === null ? "—" : d.log2fc.toFixed(2)], ["Module", d.component === null ? "—" : String(d.component + 1)]],
    href: `/genome?gene=${encodeURIComponent(d.id)}`, hrefLabel: "Find it on the genome",
  };
}

export function NetworkScene({ title, nodes, edges, hubs, enrichment, callouts }: {
  title: string; nodes: NetNode[]; edges: [string, string][]; hubs: string[]; enrichment: string | null; callouts: Callout[];
}) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const probe = useRef<THREE.Group>(null);
  const spin = useRef<THREE.Group>(null);
  const setHover = useHolo((s) => s.setHover);
  const pos = useMemo(() => layout(nodes, edges), [nodes, edges]);
  const index = useMemo(() => new Map(nodes.map((d, i) => [d.id, i])), [nodes]);
  const lines = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const arr: number[] = [];
    const ts: number[] = [];
    for (const [a, b] of edges) {
      const i = index.get(a);
      const j = index.get(b);
      if (i === undefined || j === undefined) continue;
      arr.push(pos[i].x, pos[i].y, pos[i].z, pos[j].x, pos[j].y, pos[j].z);
      ts.push(0, 1);
    }
    geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
    geo.setAttribute("aT", new THREE.Float32BufferAttribute(ts, 1));
    return { geometry: arr.length ? geo : polylineGeometry([CENTER, CENTER]), material: pulseLineMaterial(PALETTE.violet, 0.35, 0.32) };
  }, [edges, index, pos]);
  const mat = useMemo(() => holoMaterial({ intensity: 1.4, base: 0.55, fresnel: 1.6, irid: 0.3 }), []);
  const halo = useMemo(() => ({ geometry: polylineGeometry(ringPoints(RADIUS + 0.25, 0, 140).map((q) => new THREE.Vector3(q.x, q.z, 0))), material: pulseLineMaterial(PALETTE.quiet, 0.2, 0.2) }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const born = useRef(holoTime());
  const maxDeg = Math.max(...nodes.map((d) => d.degree), 1);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    nodes.forEach((d, i) => mesh.setColorAt(i, (d.log2fc === null ? new THREE.Color(PALETTE.quiet) : d.log2fc > 0 ? UP : DOWN).clone()));
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [nodes]);
  const last = useRef<string | null | undefined>(undefined);
  useFrame(() => {
    if (spin.current) spin.current.rotation.y = Math.sin(holoTime() * 0.15) * 0.12 * motion.scale;
    const mesh = ref.current;
    if (!mesh) return;
    const age = holoTime() - born.current;
    const hl = useHolo.getState().highlight;
    if (age > 3 && hl === last.current) return;
    last.current = hl;
    nodes.forEach((d, i) => {
      const grow = Math.min(1, Math.max(0, (age - 0.6 - i * 0.008) / 0.5));
      const hot = hl === `gene-${d.id}`;
      tmp.position.copy(pos[i]);
      tmp.scale.setScalar(Math.max(0.001, (0.03 + 0.06 * Math.sqrt(d.degree / maxDeg)) * grow * (hot ? 1.8 : 1)));
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  });
  const hover = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined) return;
    const t = nodeTarget(nodes[e.instanceId], title);
    document.body.style.cursor = "pointer";
    if (useHolo.getState().hover?.id !== t.id) {
      setHover({ id: t.id, title: t.title, detail: t.detail, position: [e.point.x, e.point.y, e.point.z] });
      sound.tick();
    }
  };
  const pick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined || !probe.current) return;
    const marker = new THREE.Object3D();
    marker.position.copy(pos[e.instanceId]);
    probe.current.add(marker);
    setHover(null);
    selectStandIn(nodeTarget(nodes[e.instanceId], title), marker, "network-gene");
  };
  return (
    <group>
      <group ref={spin}>
        <group position={CENTER}>
          <lineSegments geometry={halo.geometry} material={halo.material} />
        </group>
        <lineSegments geometry={lines.geometry} material={lines.material} />
        <group ref={probe}>
          {nodes.length ? (
            <instancedMesh ref={ref} args={[undefined, mat, nodes.length]} frustumCulled={false} onPointerMove={hover} onClick={pick}
              onPointerOut={() => { document.body.style.cursor = ""; setHover(null); }}>
              <icosahedronGeometry args={[1, 1]} />
            </instancedMesh>
          ) : null}
        </group>
        {hubs.map((g) => {
          const i = index.get(g);
          if (i === undefined) return null;
          return <Tag key={g} position={[pos[i].x, pos[i].y + 0.14, pos[i].z]} tone={(nodes[i].log2fc ?? 0) > 0 ? "warn" : "live"}>{g}</Tag>;
        })}
      </group>
      <Tag position={[CENTER.x, CENTER.y - RADIUS - 0.42, CENTER.z]} tone="valid">{enrichment ? `${title}: ${enrichment}` : title}</Tag>
      {!nodes.length ? <Tag position={[CENTER.x, CENTER.y, CENTER.z]} tone="quiet">No connected genes in this context</Tag> : null}
      <Callouts items={callouts} />
    </group>
  );
}
