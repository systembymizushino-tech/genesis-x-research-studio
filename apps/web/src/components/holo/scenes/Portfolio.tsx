"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, PortfolioBead, PortfolioLane, Target } from "../types";

const CENTER = new THREE.Vector3(0.25, -0.35, -0.6);
const LANE_COLOR: Record<string, string> = { decisions: PALETTE.gold, integrity: PALETTE.fault, experiments: PALETTE.beam, evidence_gaps: PALETTE.rose, data: PALETTE.violet };
const TONE: Record<string, string> = { decisions: "valid", integrity: "fault", experiments: "live", evidence_gaps: "warn", data: "ghost" };
const SHORT: Record<string, string> = { decisions: "Waiting on people", integrity: "Integrity", experiments: "Experiments", evidence_gaps: "Evidence gaps", data: "Data" };
const FIRST = 0.75;
const GAP = 0.36;

function direction(i: number, n: number) {
  // Spokes fan across the upper half and the sides, leaving the lower front for the page.
  const a = Math.PI * (1.0 - (i / Math.max(n - 1, 1)) * 0.95);
  return new THREE.Vector3(Math.cos(a), Math.sin(a) * 0.62, -Math.abs(Math.sin(a)) * 0.35);
}

function beadTarget(lane: PortfolioLane, b: PortfolioBead, rank: number): Target {
  return {
    id: `bead-${b.id}`,
    kind: `${lane.title}, #${rank}`,
    title: b.title,
    detail: b.why,
    rows: [...(b.metric !== null ? ([["Measure", `${b.metric} ${b.unit}`]] as [string, string][]) : []), ["How to act", b.action]],
    href: b.href ?? undefined,
    hrefLabel: "Go there",
  };
}

function Bead({ lane, bead, rank, pos, size, color, delay }: { lane: PortfolioLane; bead: PortfolioBead; rank: number; pos: THREE.Vector3; size: number; color: string; delay: number }) {
  const interact = useInteract();
  const ref = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const mats = useMemo(() => ({
    shell: holoMaterial({ color, intensity: 1.6, base: 0.3, fresnel: 2, irid: 0.7 }),
    core: holoMaterial({ color, intensity: 3, base: 0.85 }),
  }), [color]);
  useFrame((_, dt) => {
    const g = ref.current;
    if (!g) return;
    const hot = useHolo.getState().highlight === `bead-${bead.id}`;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - delay) / 0.6));
    g.scale.setScalar(Math.max(0.001, grow * (hot ? 1.7 : 1)));
    g.rotation.y += dt * 0.5 * motion.scale;
  });
  const handlers = interact(beadTarget(lane, bead, rank));
  return (
    <group
      position={pos}
      {...handlers}
      ref={(o: THREE.Group | null) => {
        handlers.ref(o);
        ref.current = o;
      }}
    >
      <mesh material={mats.shell}>
        <icosahedronGeometry args={[size, 0]} />
      </mesh>
      <mesh material={mats.core} scale={0.4}>
        <octahedronGeometry args={[size, 0]} />
      </mesh>
    </group>
  );
}

function Spoke({ lane, index, n }: { lane: PortfolioLane; index: number; n: number }) {
  const dir = useMemo(() => direction(index, n), [index, n]);
  const color = LANE_COLOR[lane.id] ?? PALETTE.beam;
  const count = lane.items.length;
  const gap = Math.min(GAP, 1.45 / Math.max(count - 1, 1));
  const length = FIRST + Math.max(count - 1, 0) * gap + 0.35;
  const line = useMemo(() => ({
    geometry: polylineGeometry([CENTER.clone().addScaledVector(dir, 0.35), CENTER.clone().addScaledVector(dir, Math.max(length, 1.0))]),
    material: pulseLineMaterial(color, count ? 0.5 : 0.08, count ? 0.6 : 0.18),
  }), [dir, length, color, count]);
  const metrics = lane.items.map((b) => (typeof b.metric === "number" ? Math.abs(b.metric) : 0));
  const max = Math.max(...metrics, 1e-9);
  const tip = CENTER.clone().addScaledVector(dir, Math.max(length, 1.0) + 0.25);
  return (
    <group>
      <lineSegments geometry={line.geometry} material={line.material} />
      {lane.items.map((b, i) => (
        <Bead key={b.id} lane={lane} bead={b} rank={i + 1} color={color} delay={0.6 + index * 0.15 + i * 0.08}
          pos={CENTER.clone().addScaledVector(dir, FIRST + i * gap)} size={0.05 + 0.07 * (metrics[i] / max)} />
      ))}
      <Tag position={[tip.x, tip.y, tip.z]} tone={count ? TONE[lane.id] ?? "live" : "quiet"}>{`${SHORT[lane.id] ?? lane.title}${count ? ` (${count})` : ": none"}`}</Tag>
    </group>
  );
}

function Hub({ headline }: { headline: string | null }) {
  const spin = useRef<THREE.Group>(null);
  const mats = useMemo(() => ({
    shell: holoMaterial({ color: PALETTE.beamHot, intensity: 1.5, base: 0.15, fresnel: 2.4, irid: 1 }),
    wire: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.2, base: 0.45, opacity: 0.6 }),
    core: holoMaterial({ color: PALETTE.gold, intensity: 3.4, base: 0.9 }),
  }), []);
  const rings = useMemo(() => [0.45, 0.6].map((r) => polylineGeometry(ringPoints(r, 0, 90))), []);
  const ringMat = useMemo(() => pulseLineMaterial(PALETTE.gold, 0.35, 0.45), []);
  useFrame((_, dt) => {
    if (!spin.current) return;
    spin.current.rotation.y += dt * 0.35 * motion.scale;
    spin.current.rotation.x = Math.sin(holoTime() * 0.4) * 0.15;
  });
  return (
    <group position={CENTER}>
      <group ref={spin}>
        <mesh material={mats.shell}><icosahedronGeometry args={[0.24, 1]} /></mesh>
        <mesh material={mats.wire} scale={1.3}><icosahedronGeometry args={[0.24, 0]} /></mesh>
        <mesh material={mats.core}><octahedronGeometry args={[0.08, 0]} /></mesh>
        {rings.map((g, i) => <lineSegments key={i} geometry={g} material={ringMat} rotation={[Math.PI / 2 + i * 0.5, 0, i * 0.4]} />)}
      </group>
      <Tag position={[0, -0.45, 0]} tone="valid">{headline ? `Next: ${headline.length > 60 ? `${headline.slice(0, 57)}...` : headline}` : "Nothing waiting"}</Tag>
    </group>
  );
}

export function PortfolioScene({ lanes, headline, callouts }: { lanes: PortfolioLane[]; headline: string | null; callouts: Callout[] }) {
  return (
    <group>
      <Hub headline={headline} />
      {lanes.map((l, i) => <Spoke key={l.id} lane={l} index={i} n={lanes.length} />)}
      <Callouts items={callouts} />
    </group>
  );
}
