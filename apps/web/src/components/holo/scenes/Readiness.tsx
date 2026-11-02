"use client";

import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, ReadinessTower, Target } from "../types";

const STEP = 0.26; // height per rung
const BASE_Y = -1.85;
const RX = 3.3;
const RZ = 1.6;
const ZC = -0.9;
const ARC = Math.PI * 1.15;

const COLOR = { met: PALETTE.beam, contradicted: PALETTE.fault, not_met: PALETTE.quiet, no_source: PALETTE.violet } as const;
const WORD = { met: "met", not_met: "not met", contradicted: "contradicted", no_source: "no source yet" } as const;

function place(i: number, n: number) {
  const a = n <= 1 ? 0 : -ARC / 2 + (i / (n - 1)) * ARC;
  return new THREE.Vector3(RX * Math.sin(a), BASE_Y, ZC + RZ * Math.cos(a));
}

function towerTarget(t: ReadinessTower, rungs: string[]): Target {
  return {
    id: `cand-${t.symbol}`,
    kind: `Readiness level ${t.level}: ${rungs[t.level]}`,
    title: t.symbol,
    detail: t.blocker ? `Blocked at "${rungs[t.statuses.findIndex((s, i) => i > 0 && s !== "met")] ?? t.blocker}": ${t.summaries[t.statuses.findIndex((s, i) => i > 0 && s !== "met")] ?? ""}` : "Every rung with a source is met.",
    rows: rungs.map((r, i) => [`${i} ${r}`, WORD[t.statuses[i]]] as [string, string]).slice(1),
    href: `/readiness?gene=${encodeURIComponent(t.symbol)}#candidate`,
    hrefLabel: "Open its evidence",
  };
}

/** Every candidate's ten rungs as stacked rings, one tower per candidate along an arc. */
function Towers({ towers, rungs }: { towers: ReadinessTower[]; rungs: string[] }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const caps = useRef<THREE.InstancedMesh>(null);
  const probe = useRef<THREE.Group>(null);
  const setHover = useHolo((s) => s.setHover);
  const n = towers.length;
  const R = rungs.length;
  const positions = useMemo(() => towers.map((_, i) => place(i, n)), [towers, n]);
  const mats = useMemo(() => ({
    ring: holoMaterial({ intensity: 0.75, base: 0.22, fresnel: 1.6, irid: 0.25 }),
    cap: holoMaterial({ color: PALETTE.gold, intensity: 2.6, base: 0.8, irid: 0.2 }),
  }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const born = useRef(holoTime());
  const last = useRef<{ highlight: string | null; grown: boolean }>({ highlight: null, grown: false });

  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    towers.forEach((t, i) => t.statuses.forEach((s, r) => {
      const c = new THREE.Color(COLOR[s]);
      if (s === "not_met") c.multiplyScalar(0.2);
      if (s === "no_source") c.multiplyScalar(0.45);
      if (s === "contradicted") c.multiplyScalar(1.6);
      mesh.setColorAt(i * R + r, c);
    }));
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [towers, R]);

  useFrame(() => {
    const mesh = ref.current;
    const capMesh = caps.current;
    if (!mesh || !capMesh) return;
    const age = holoTime() - born.current;
    const highlight = useHolo.getState().highlight;
    const grown = age > 3.2;
    if (grown && last.current.grown && highlight === last.current.highlight) return;
    last.current = { highlight, grown };
    towers.forEach((t, i) => {
      const p = positions[i];
      const hot = highlight === `cand-${t.symbol}`;
      for (let r = 0; r < R; r++) {
        const s = t.statuses[r];
        const appear = Math.min(1, Math.max(0, (age - 0.5 - r * 0.12 - i * 0.012) / 0.5));
        const e = 1 - Math.pow(1 - appear, 3);
        const size = (s === "met" ? 0.062 : s === "contradicted" ? 0.072 : 0.05) * (hot ? 1.6 : 1) * Math.max(e, 0.001);
        tmp.position.set(p.x, p.y + r * STEP, p.z);
        tmp.rotation.set(Math.PI / 2, 0, 0);
        tmp.scale.set(size, size, s === "no_source" ? 0.4 : 1);
        tmp.updateMatrix();
        mesh.setMatrixAt(i * R + r, tmp.matrix);
      }
      const grow = Math.min(1, Math.max(0, (age - 1.4 - t.level * 0.12) / 0.6));
      tmp.position.set(p.x, p.y + t.level * STEP + 0.17, p.z);
      tmp.rotation.set(0, age * 0.8 * motion.scale, 0);
      tmp.scale.setScalar(Math.max(0.001, (hot ? 0.07 : 0.045) * grow));
      tmp.updateMatrix();
      capMesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    capMesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    capMesh.computeBoundingSphere();
  });

  const at = (e: ThreeEvent<PointerEvent | MouseEvent>, cap: boolean) => {
    if (e.instanceId === undefined) return null;
    return towers[cap ? e.instanceId : Math.floor(e.instanceId / R)];
  };
  const hover = (cap: boolean) => (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const t = at(e, cap);
    if (!t) return;
    const target = towerTarget(t, rungs);
    document.body.style.cursor = "pointer";
    if (useHolo.getState().hover?.id !== target.id) {
      setHover({ id: target.id, title: target.title, detail: target.detail, position: [e.point.x, e.point.y, e.point.z] });
      sound.tick();
    }
  };
  const pick = (cap: boolean) => (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const t = at(e, cap);
    if (!t || !probe.current) return;
    const i = towers.indexOf(t);
    const marker = new THREE.Object3D();
    marker.position.copy(positions[i]).setY(positions[i].y + t.level * STEP);
    probe.current.add(marker);
    setHover(null);
    document.body.style.cursor = "";
    selectStandIn(towerTarget(t, rungs), marker, "readiness");
  };
  const out = () => {
    document.body.style.cursor = "";
    setHover(null);
  };
  return (
    <group ref={probe}>
      <instancedMesh ref={ref} args={[undefined, mats.ring, Math.max(n * R, 1)]} frustumCulled={false} onPointerMove={hover(false)} onPointerOut={out} onClick={pick(false)}>
        <torusGeometry args={[1, 0.22, 6, 20]} />
      </instancedMesh>
      <instancedMesh ref={caps} args={[undefined, mats.cap, Math.max(n, 1)]} frustumCulled={false} onPointerMove={hover(true)} onPointerOut={out} onClick={pick(true)}>
        <octahedronGeometry args={[1, 0]} />
      </instancedMesh>
      {towers.map((t, i) => (i % Math.max(1, Math.ceil(n / 14)) === 0 || t.level > 1 ? (
        <Tag key={t.symbol} position={[positions[i].x, BASE_Y - 0.22, positions[i].z]} tone={t.level > 1 ? "valid" : "quiet"}>{t.symbol}</Tag>
      ) : null))}
    </group>
  );
}

/** The ladder's rungs as faint rings around all towers, with the shared blocker drawn in red. */
function Rungs({ rungs, blockerLevel, blockerLabel }: { rungs: string[]; blockerLevel: number | null; blockerLabel: string | null }) {
  const rings = useMemo(() => rungs.map((_, r) => ({
    r, geometry: polylineGeometry(ringPoints(1, BASE_Y + r * STEP, 120, ARC + 0.25, Math.PI / 2 - ARC / 2 - 0.125)),
    material: pulseLineMaterial(r === blockerLevel ? PALETTE.fault : r >= 7 ? PALETTE.violet : PALETTE.quiet, r === blockerLevel ? 0.6 : 0.08, r === blockerLevel ? 0.85 : 0.22),
  })), [rungs, blockerLevel]);
  const spin = useRef<THREE.Group>(null);
  useFrame(() => {
    if (spin.current && blockerLevel !== null) spin.current.position.y = Math.sin(holoTime() * 2) * 0.004;
  });
  return (
    <group position={[0, 0, ZC]} ref={spin}>
      {rings.map((g) => <lineSegments key={g.r} geometry={g.geometry} material={g.material} scale={[RX + 0.35, 1, RZ + 0.35]} rotation={[0, 0, 0]} />)}
      {rungs.map((label, r) => (
        <Tag key={label} position={[RX + 0.45, BASE_Y + r * STEP, 0.2]} tone={r === blockerLevel ? "fault" : r >= 7 ? "ghost" : "quiet"}>{String(r)}</Tag>
      ))}
      {blockerLevel !== null && blockerLabel ? <Tag position={[0, BASE_Y + blockerLevel * STEP + 0.3, RZ + 0.5]} tone="fault">{blockerLabel}</Tag> : null}
    </group>
  );
}

export function ReadinessScene({ towers, rungs, blockerLevel, blockerLabel, callouts }: { towers: ReadinessTower[]; rungs: string[]; blockerLevel: number | null; blockerLabel: string | null; callouts: Callout[] }) {
  return (
    <group>
      <group scale={0.82} position={[0.35, -0.2, 0]}>
        <Rungs rungs={rungs} blockerLevel={blockerLevel} blockerLabel={blockerLabel} />
        <Towers towers={towers} rungs={rungs} />
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
