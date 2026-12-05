"use client";

import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { AtlasHallmark, Callout, ClockSample, Target } from "../types";

const CENTER = new THREE.Vector3(0.9, 0.05, -0.6);
const R = 2.05; // hallmark ring
const INNER = 1.25; // where the context beads end
const DIAL = 0.82; // clock dial radius
const GROUP_COLOR: Record<string, string> = { primary: PALETTE.rose, antagonistic: PALETTE.amber, integrative: PALETTE.violet };
const UP = new THREE.Color("#ff6fb0");
const DOWN = new THREE.Color(PALETTE.beam);
const FLAT = new THREE.Color(PALETTE.quiet);
const SAMPLE_COLORS = ["#1ba6b8", "#d55181", "#9085e9", "#c98500"];
const AGE_MIN = 15;
const AGE_MAX = 105;

function angleOf(i: number, n: number) {
  return Math.PI / 2 - (i / n) * Math.PI * 2; // clockwise from the top
}

function onRing(radius: number, a: number, z = 0) {
  return new THREE.Vector3(CENTER.x + Math.cos(a) * radius, CENTER.y + Math.sin(a) * radius, CENTER.z + z);
}

function hallmarkTarget(h: AtlasHallmark): Target {
  const scored = h.contexts.length;
  return {
    id: `hall-${h.id}`,
    kind: `Hallmark of ageing, ${h.group}`,
    title: h.title,
    detail: h.noSource ?? (scored
      ? `${h.up} context(s) rise and ${h.down} fall with age beyond matched random gene sets, of ${scored} scored. ${h.genes} genes in its GO terms.`
      : "No context could be scored: too few of its genes are expressed, or its GO terms are missing."),
    rows: [["Genes", String(h.genes)], ["Contexts scored", String(scored)], ["Rise beyond random", String(h.up)], ["Fall beyond random", String(h.down)],
      ["Lifespan-tested compounds", String(h.interventions)]],
    href: `/ageing?hallmark=${encodeURIComponent(h.id)}#hallmark`,
    hrefLabel: "Open its evidence",
  };
}

function Hallmark({ h, index, n, selected }: { h: AtlasHallmark; index: number; n: number; selected: boolean }) {
  const interact = useInteract();
  const ref = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const a = angleOf(index, n);
  const pos = useMemo(() => onRing(R, a), [a]);
  const color = GROUP_COLOR[h.group] ?? PALETTE.beam;
  const size = h.noSource ? 0.07 : 0.07 + 0.025 * Math.log10(Math.max(h.genes, 1));
  const mats = useMemo(() => ({
    shell: holoMaterial({ color, intensity: h.noSource ? 0.9 : 1.5, base: 0.25, fresnel: 2.2, irid: 0.7, wireframe: Boolean(h.noSource), opacity: h.noSource ? 0.7 : 1 }),
    core: holoMaterial({ color: h.up + h.down ? PALETTE.beamHot : color, intensity: 2.8, base: 0.85 }),
  }), [color, h.noSource, h.up, h.down]);
  const spoke = useMemo(() => ({
    geometry: polylineGeometry([onRing(R - size - 0.03, a), onRing(INNER - 0.04, a)]),
    material: pulseLineMaterial(color, 0.3, h.contexts.length ? 0.35 : 0.08),
  }), [a, color, size, h.contexts.length]);
  useFrame((_, dt) => {
    const g = ref.current;
    if (!g) return;
    const hot = useHolo.getState().highlight === `hall-${h.id}` || selected;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - 0.3 - index * 0.08) / 0.6));
    g.scale.setScalar(Math.max(0.001, grow * (hot ? 1.5 : 1)));
    g.rotation.y += dt * 0.5 * motion.scale;
  });
  const handlers = interact(hallmarkTarget(h));
  const label = new THREE.Vector3().subVectors(pos, CENTER).normalize().multiplyScalar(0.36).add(pos);
  return (
    <group>
      <lineSegments geometry={spoke.geometry} material={spoke.material} />
      <group position={pos} {...handlers} ref={(o: THREE.Group | null) => { handlers.ref(o); ref.current = o; }}>
        <mesh material={mats.shell}><icosahedronGeometry args={[size, 1]} /></mesh>
        <mesh material={mats.core} scale={0.4}><octahedronGeometry args={[size, 0]} /></mesh>
      </group>
      <Tag position={[label.x, label.y, label.z]} tone={h.noSource ? "ghost" : selected ? "valid" : h.up + h.down ? "live" : "quiet"}>{h.title}</Tag>
    </group>
  );
}

/** Every hallmark's contexts as beads along its spoke: teal falls with age beyond random sets, pink rises, dim is within the random range. */
function Beads({ hallmarks }: { hallmarks: AtlasHallmark[] }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const probe = useRef<THREE.Group>(null);
  const setHover = useHolo((s) => s.setHover);
  const items = useMemo(() => {
    const out: { h: AtlasHallmark; c: AtlasHallmark["contexts"][number]; pos: THREE.Vector3; size: number }[] = [];
    hallmarks.forEach((h, i) => {
      const a = angleOf(i, hallmarks.length);
      const sorted = [...h.contexts].sort((x, y) => y.delta - x.delta);
      const span = R - 0.2 - INNER;
      sorted.forEach((c, k) => {
        const t = sorted.length > 1 ? k / (sorted.length - 1) : 0.5;
        const sideways = (k % 2 ? 1 : -1) * 0.035;
        const p = onRing(R - 0.2 - t * span, a, 0.02);
        p.add(new THREE.Vector3(-Math.sin(a) * sideways, Math.cos(a) * sideways, 0));
        out.push({ h, c, pos: p, size: 0.016 + Math.min(0.03, Math.abs(c.delta) * 0.05) * (c.beyond ? 1.4 : 0.7) });
      });
    });
    return out;
  }, [hallmarks]);
  const mat = useMemo(() => holoMaterial({ intensity: 1.2, base: 0.6, fresnel: 1.2 }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const born = useRef(holoTime());
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    items.forEach((it, i) => {
      const col = (it.c.beyond ? (it.c.delta > 0 ? UP : DOWN) : FLAT).clone();
      if (!it.c.beyond) col.multiplyScalar(0.5);
      mesh.setColorAt(i, col);
    });
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [items]);
  const last = useRef<string | null | undefined>(undefined);
  useFrame(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const age = holoTime() - born.current;
    const hl = useHolo.getState().highlight;
    if (age > 3 && last.current === hl) return;
    last.current = hl;
    items.forEach((it, i) => {
      const grow = Math.min(1, Math.max(0, (age - 0.9 - i * 0.002) / 0.5));
      const hot = hl === `hall-${it.h.id}` || hl === `ctx-${it.c.key}`;
      tmp.position.copy(it.pos);
      tmp.scale.setScalar(Math.max(0.001, it.size * grow * (hot ? 1.7 : 1)));
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  });
  const target = (i: number): Target => {
    const { h, c } = items[i];
    const [tissue, cell] = c.key.split("|");
    return {
      id: `bead-${h.id}-${c.key}`, kind: `${h.title} in one context`, title: `${cell} (${tissue})`,
      detail: c.beyond ? `${c.delta > 0 ? "Rises" : "Falls"} with age more than matched random gene sets (rho ${c.rho.toFixed(2)}; ${c.delta > 0 ? "+" : ""}${c.delta.toFixed(2)} against random).`
        : `Within the range of matched random gene sets (rho ${c.rho.toFixed(2)}; ${c.delta > 0 ? "+" : ""}${c.delta.toFixed(2)} against random).`,
      rows: [["Hallmark", h.title], ["Spearman rho with age", c.rho.toFixed(2)], ["Against random sets", `${c.delta > 0 ? "+" : ""}${c.delta.toFixed(2)}`]],
      href: `/ageing?hallmark=${encodeURIComponent(h.id)}#hallmark`, hrefLabel: "Open the hallmark",
    };
  };
  const hover = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined) return;
    const t = target(e.instanceId);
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
    marker.position.copy(items[e.instanceId].pos);
    probe.current.add(marker);
    setHover(null);
    selectStandIn(target(e.instanceId), marker, "atlas-bead");
  };
  return (
    <group ref={probe}>
      <instancedMesh ref={ref} args={[undefined, mat, Math.max(items.length, 1)]} frustumCulled={false} onPointerMove={hover} onClick={pick}
        onPointerOut={() => { document.body.style.cursor = ""; setHover(null); }}>
        <sphereGeometry args={[1, 10, 8]} />
      </instancedMesh>
    </group>
  );
}

/** The epigenetic clock as a dial: each person sits at their age around the circle, pushed out when the clock reads them older and in when younger. */
function Dial({ clock, label, groups }: { clock: ClockSample[]; label: string | null; groups: string[] }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const spin = useRef<THREE.Group>(null);
  const toAngle = (age: number) => Math.PI / 2 - ((age - AGE_MIN) / (AGE_MAX - AGE_MIN)) * Math.PI * 1.9;
  const rings = useMemo(() => [DIAL, DIAL - 0.25, DIAL + 0.25].map((r, i) => ({
    geometry: polylineGeometry(ringPoints(r, 0, 120).map((p) => new THREE.Vector3(p.x, p.z, 0))),
    material: pulseLineMaterial(i === 0 ? PALETTE.gold : PALETTE.quiet, 0.25, i === 0 ? 0.55 : 0.18),
  })), []);
  const ticks = [20, 40, 60, 80, 100];
  const mat = useMemo(() => holoMaterial({ intensity: 1.1, base: 0.65, fresnel: 0.8 }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const born = useRef(holoTime());
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    clock.forEach((s, i) => {
      const k = Math.max(0, groups.indexOf(s.group));
      mesh.setColorAt(i, new THREE.Color(SAMPLE_COLORS[k % SAMPLE_COLORS.length]));
    });
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [clock, groups]);
  useFrame(() => {
    const mesh = ref.current;
    if (spin.current) spin.current.rotation.z = Math.sin(holoTime() * 0.2) * 0.02 * motion.scale;
    if (!mesh) return;
    const age = holoTime() - born.current;
    if (age > 4) return;
    clock.forEach((s, i) => {
      const grow = Math.min(1, Math.max(0, (age - 1.4 - (i % 80) * 0.01) / 0.6));
      const r = DIAL + Math.max(-0.24, Math.min(0.24, (s.predicted - s.age) * 0.022)) * grow;
      const a = toAngle(s.age);
      tmp.position.set(Math.cos(a) * r, Math.sin(a) * r, 0);
      tmp.scale.setScalar(Math.max(0.001, 0.012 * grow));
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  });
  if (!clock.length) return null;
  return (
    <group position={CENTER} ref={spin}>
      {rings.map((g, i) => <lineSegments key={i} geometry={g.geometry} material={g.material} />)}
      <instancedMesh ref={ref} args={[undefined, mat, clock.length]} frustumCulled={false}>
        <sphereGeometry args={[1, 6, 5]} />
      </instancedMesh>
      {ticks.map((t) => {
        const a = toAngle(t);
        return <Tag key={t} position={[Math.cos(a) * (DIAL - 0.38), Math.sin(a) * (DIAL - 0.38), 0]} tone="quiet">{String(t)}</Tag>;
      })}
      {label ? <Tag position={[0, -0.05, 0.05]} tone="valid">{label}</Tag> : null}
    </group>
  );
}

function GroupArcs({ hallmarks }: { hallmarks: AtlasHallmark[] }) {
  const arcs = useMemo(() => {
    const n = hallmarks.length;
    const out: { group: string; geometry: THREE.BufferGeometry; material: THREE.ShaderMaterial }[] = [];
    let start = 0;
    for (let i = 1; i <= n; i++) {
      if (i === n || hallmarks[i].group !== hallmarks[start].group) {
        const a0 = angleOf(start, n) + Math.PI / n * 0.8;
        const a1 = angleOf(i - 1, n) - Math.PI / n * 0.8;
        const pts: THREE.Vector3[] = [];
        for (let k = 0; k <= 40; k++) pts.push(onRing(R + 0.2, a0 + (a1 - a0) * (k / 40), -0.05));
        out.push({ group: hallmarks[start].group, geometry: polylineGeometry(pts), material: pulseLineMaterial(GROUP_COLOR[hallmarks[start].group] ?? PALETTE.beam, 0.4, 0.55) });
        start = i;
      }
    }
    return out;
  }, [hallmarks]);
  return (
    <>
      {arcs.map((a) => <lineSegments key={a.group} geometry={a.geometry} material={a.material} />)}
    </>
  );
}

export function AtlasScene({ hallmarks, selected, clock, clockLabel, groups, callouts }: {
  hallmarks: AtlasHallmark[]; selected: string | null; clock: ClockSample[]; clockLabel: string | null; groups: string[]; callouts: Callout[];
}) {
  return (
    <group>
      <GroupArcs hallmarks={hallmarks} />
      {hallmarks.map((h, i) => <Hallmark key={h.id} h={h} index={i} n={hallmarks.length} selected={selected === h.id} />)}
      <Beads hallmarks={hallmarks} />
      <Dial clock={clock} label={clockLabel} groups={groups} />
      <Callouts items={callouts} />
    </group>
  );
}
