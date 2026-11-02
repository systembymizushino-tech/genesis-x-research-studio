"use client";

import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { type MutableRefObject, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { LAB_COLORS } from "@/lib/labColors";

import { sound } from "../audio";
import { motion, selectStandIn, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { LabCheck, LabDeckItem, LabMove, LabSurface, LabWell, SceneSpec, Target } from "../types";

type LabSpec = Extract<SceneSpec, { scene: "lab" }>;

// The OT-2 deck: slots 1-3 at the front, 10-12 at the back (12 is the fixed trash).
const SW = 1.32;
const SD = 0.92;
const GAP = 0.08;
const DECK_POS = new THREE.Vector3(0.3, -0.5, -0.75);
const DECK_SCALE = 1.12;
const DECK_TILT = 0.5;
const HOVER = 0.78;
const RATE = 7; // dry-run commands per second of hologram time
const HOLD = 3.5; // seconds the finished plate rests before the replay starts again

const ROLE_NAME: Record<LabWell["role"], string> = { sample: "Sample", ntc: "No-template control", no_rt: "No-RT control", positive: "Positive control" };

export function wellColor(w: LabWell, groups: string[]) {
  if (w.role === "sample") return groups.indexOf(w.group ?? "") === 1 ? LAB_COLORS.g1 : LAB_COLORS.g0;
  return LAB_COLORS[w.role];
}

function slotCenter(slot: number) {
  const col = (slot - 1) % 3;
  const row = Math.floor((slot - 1) / 3);
  return new THREE.Vector3((col - 1) * (SW + GAP), 0, (1.5 - row) * (SD + GAP));
}

function rowIndex(well: string) {
  return "ABCDEFGHIJKLMNOP".indexOf(well[0]);
}

/** Deck-local position of a well (or tip) in a labware item. */
function wellPosition(item: LabDeckItem, well: string, temperatureSlot: number | null) {
  const center = slotCenter(item.slot ?? temperatureSlot ?? 3);
  const lift = item.slot === null ? 0.14 : 0;
  const pitch = Math.min((SW * 0.86) / item.cols, (SD * 0.86) / item.rows);
  const r = rowIndex(well);
  const c = Number(well.slice(1)) - 1;
  return new THREE.Vector3(center.x + (c - (item.cols - 1) / 2) * pitch, lift, center.z + (r - (item.rows - 1) / 2) * pitch);
}

function tipWell(n: number, rows: number) {
  const k = n - 1;
  return `${"ABCDEFGHIJKLMNOP"[k % rows]}${Math.floor(k / rows) + 1}`;
}

function rect(cx: number, cz: number, w: number, d: number, y = 0) {
  const pts = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2], [-w / 2, -d / 2]];
  return pts.map(([x, z]) => new THREE.Vector3(cx + x, y, cz + z));
}

function wellTarget(w: LabWell, reactionUl: number): Target {
  const who = w.role === "sample" ? `${w.sample} (${w.group})` : ROLE_NAME[w.role];
  return {
    id: `well-${w.well}`,
    kind: `Well: ${ROLE_NAME[w.role].toLowerCase()}`,
    title: `${w.well}: ${who}`,
    detail: `${w.assay} assay, replicate ${w.replicate}. Receives the ${w.assay} mix, then ${w.role === "sample" ? `${w.sample}'s cDNA` : ROLE_NAME[w.role].toLowerCase()}, to ${reactionUl} µL.`,
    rows: [["Assay", w.assay], ["Contents", who], ["Replicate", String(w.replicate)], ["Reaction", `${reactionUl} µL`],
      ...(w.role === "sample" ? ([["Group", w.group ?? ""]] as [string, string][]) : [])],
    href: `#well-${w.well}`,
    hrefLabel: "Show on the plate map",
  };
}

interface Replay {
  /** Positions (deck-local) of each command, its kind and colour. */
  points: THREE.Vector3[];
  kinds: LabMove[0][];
  colors: THREE.Color[];
  /** For each command: the plate well index it fills and the fill fraction afterwards (-1 if none). */
  fill: [number, number][];
  /** For each command: tip consumed (rack name, index in that rack) on a pick. */
  picks: ([string, number] | null)[];
  duration: number;
}

function buildReplay(spec: LabSpec, plate: LabDeckItem | undefined): Replay {
  const byName = new Map(spec.deck.map((d) => [d.name, d]));
  const wellIndex = new Map(spec.wells.map((w, i) => [w.well, i]));
  const filled = new Float32Array(spec.wells.length);
  const sourceColor = new Map<string, string>();
  for (const s of spec.sources) {
    const key = `${s.labware}|${s.well}`;
    if (s.name.startsWith("mix:")) sourceColor.set(key, LAB_COLORS.mix);
    else if (s.name.startsWith("control:")) sourceColor.set(key, LAB_COLORS[s.name.slice(8) as "ntc" | "no_rt" | "positive"] ?? LAB_COLORS.ntc);
    else {
      const sample = s.name.slice(9);
      const group = spec.wells.find((w) => w.sample === sample)?.group ?? null;
      const groups = [...new Set(spec.wells.filter((w) => w.group).map((w) => w.group as string))];
      sourceColor.set(key, groups.indexOf(group ?? "") === 1 ? LAB_COLORS.g1 : LAB_COLORS.g0);
    }
  }
  const points: THREE.Vector3[] = [];
  const kinds: LabMove[0][] = [];
  const colors: THREE.Color[] = [];
  const fill: [number, number][] = [];
  const picks: ([string, number] | null)[] = [];
  let carrying = new THREE.Color(LAB_COLORS.mix);
  let last = new THREE.Vector3(0, HOVER, 0);
  for (const [kind, lw, where, volume] of spec.path) {
    const item = byName.get(lw);
    let p = last.clone();
    if (kind === "drop") p = slotCenter(12).setY(0.1);
    else if (item) p = wellPosition(item, kind === "pick" ? tipWell(Number(where), item.rows) : where, spec.temperature?.slot ?? null);
    if (kind === "asp") carrying = new THREE.Color(sourceColor.get(`${lw}|${where}`) ?? LAB_COLORS.mix);
    let f: [number, number] = [-1, 0];
    if (kind === "disp" && item && plate && lw === plate.name && wellIndex.has(where)) {
      const i = wellIndex.get(where)!;
      filled[i] += volume;
      f = [i, Math.min(1, filled[i] / spec.reactionUl)];
    }
    picks.push(kind === "pick" && item ? [lw, Number(where) - 1] : null);
    points.push(p);
    kinds.push(kind);
    colors.push(carrying.clone());
    fill.push(f);
    last = p;
  }
  return { points, kinds, colors, fill, picks, duration: spec.path.length / RATE + HOLD };
}

/** The deck: slot outlines with numbers, and the trash. */
function Deck() {
  const lines = useMemo(() => {
    const pts: THREE.Vector3[][] = [];
    for (let s = 1; s <= 12; s++) {
      const c = slotCenter(s);
      pts.push(rect(c.x, c.z, SW, SD));
    }
    const geo = new THREE.BufferGeometry();
    const flat: number[] = [];
    pts.forEach((ring) => ring.slice(0, -1).forEach((a, i) => flat.push(a.x, a.y, a.z, ring[i + 1].x, ring[i + 1].y, ring[i + 1].z)));
    geo.setAttribute("position", new THREE.Float32BufferAttribute(flat, 3));
    return { geo, mat: pulseLineMaterial(PALETTE.quiet, 0.05, 0.55) };
  }, []);
  const border = useMemo(() => polylineGeometry(rect(0, 0, 3 * SW + 4 * GAP, 4 * SD + 5 * GAP, -0.01)), []);
  const borderMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.12, 0.5), []);
  return (
    <group>
      <lineSegments geometry={lines.geo} material={lines.mat} />
      <lineSegments geometry={border} material={borderMat} />
      {Array.from({ length: 12 }, (_, i) => {
        const c = slotCenter(i + 1);
        return <Tag key={i} position={[c.x - SW / 2 + 0.1, 0.02, c.z + SD / 2 - 0.1]} tone="quiet">{i === 11 ? "12 trash" : String(i + 1)}</Tag>;
      })}
    </group>
  );
}

/** Plate wells (outlines) and the liquid in them, filled as the dry run replays. */
function Plate({ spec, item, replay, clock }: { spec: LabSpec; item: LabDeckItem; replay: Replay; clock: MutableRefObject<number> }) {
  const outline = useRef<THREE.InstancedMesh>(null);
  const liquid = useRef<THREE.InstancedMesh>(null);
  const probe = useRef<THREE.Group>(null);
  const setHover = useHolo((s) => s.setHover);
  const groups = useMemo(() => [...new Set(spec.wells.filter((w) => w.group).map((w) => w.group as string))], [spec.wells]);
  const tSlot = spec.temperature?.slot ?? null;
  const pitch = Math.min((SW * 0.86) / item.cols, (SD * 0.86) / item.rows);
  const radius = pitch * 0.36;
  const height = pitch * 0.9;
  const all = useMemo(() => {
    const out: string[] = [];
    for (let r = 0; r < item.rows; r++) for (let c = 1; c <= item.cols; c++) out.push(`${"ABCDEFGHIJKLMNOP"[r]}${c}`);
    return out;
  }, [item.rows, item.cols]);
  const assigned = useMemo(() => new Map(spec.wells.map((w) => [w.well, w])), [spec.wells]);
  const mats = useMemo(() => ({
    outline: holoMaterial({ color: PALETTE.quiet, intensity: 1.1, base: 0.25, fresnel: 1.4, irid: 0.2 }),
    liquid: holoMaterial({ intensity: 1.9, base: 0.55, fresnel: 1.2, irid: 0.25 }),
    plate: pulseLineMaterial(PALETTE.beamHot, 0.15, 0.7),
  }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const colors = useMemo(() => spec.wells.map((w) => new THREE.Color(wellColor(w, groups))), [spec.wells, groups]);
  const state = useRef({ applied: -1, fills: new Float32Array(spec.wells.length), lastHighlight: null as string | null });

  useLayoutEffect(() => {
    const mesh = outline.current;
    if (!mesh) return;
    const dim = new THREE.Color(PALETTE.quiet);
    all.forEach((well, i) => {
      const p = wellPosition(item, well, tSlot);
      tmp.position.set(p.x, height / 2, p.z);
      tmp.scale.set(radius, height, radius);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
      const w = assigned.get(well);
      mesh.setColorAt(i, w ? (w.role === "ntc" ? new THREE.Color(LAB_COLORS.ntc) : dim) : dim.clone().multiplyScalar(0.45));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [all, item, tSlot, radius, height, tmp, assigned]);

  useFrame(() => {
    const mesh = liquid.current;
    if (!mesh) return;
    const k = Math.floor(clock.current);
    const st = state.current;
    const highlight = useHolo.getState().highlight;
    let dirty = false;
    if (k < st.applied) {
      st.fills.fill(0);
      st.applied = -1;
      dirty = true;
    }
    for (let j = st.applied + 1; j <= Math.min(k, replay.fill.length - 1); j++) {
      const [i, f] = replay.fill[j];
      if (i >= 0) st.fills[i] = f;
      dirty = true;
    }
    st.applied = Math.max(st.applied, Math.min(k, replay.fill.length - 1));
    if (!dirty && highlight === st.lastHighlight && st.applied >= 0) return;
    st.lastHighlight = highlight;
    spec.wells.forEach((w, i) => {
      const p = wellPosition(item, w.well, tSlot);
      const f = st.fills[i];
      const hot = highlight === `well-${w.well}`;
      const h = Math.max(0.0005, height * 0.92 * f);
      tmp.position.set(p.x, h / 2 + 0.002, p.z);
      tmp.scale.set(radius * (hot ? 1.5 : 0.82), hot ? Math.max(h, height) * 1.4 : h, radius * (hot ? 1.5 : 0.82));
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
      const c = f < 0.999 ? colors[i].clone().multiplyScalar(0.35) : colors[i];
      mesh.setColorAt(i, hot ? new THREE.Color(PALETTE.gold) : c);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  });

  const pick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined || !probe.current) return;
    const w = spec.wells[e.instanceId];
    const p = wellPosition(item, w.well, tSlot);
    const marker = new THREE.Object3D();
    marker.position.set(p.x, height, p.z);
    probe.current.add(marker);
    document.body.style.cursor = "";
    setHover(null);
    selectStandIn(wellTarget(w, spec.reactionUl), marker, "lab-well");
  };
  const c = slotCenter(item.slot ?? 1);
  const frame = useMemo(() => polylineGeometry(rect(c.x, c.z, SW * 0.94, SD * 0.94, 0.001)), [c.x, c.z]);
  return (
    <group ref={probe}>
      <lineSegments geometry={frame} material={mats.plate} />
      <instancedMesh ref={outline} args={[undefined, mats.outline, all.length]} frustumCulled={false} userData={{ noSample: true }}>
        <cylinderGeometry args={[1, 1, 1, 10, 1, true]} />
      </instancedMesh>
      <instancedMesh
        ref={liquid}
        args={[undefined, mats.liquid, Math.max(spec.wells.length, 1)]}
        frustumCulled={false}
        onPointerMove={(e) => {
          e.stopPropagation();
          if (e.instanceId === undefined) return;
          const w = spec.wells[e.instanceId];
          const target = wellTarget(w, spec.reactionUl);
          document.body.style.cursor = "pointer";
          if (useHolo.getState().hover?.id !== target.id) {
            setHover({ id: target.id, title: target.title, detail: target.detail, position: [e.point.x, e.point.y, e.point.z] });
            sound.tick();
          }
        }}
        onPointerOut={() => {
          document.body.style.cursor = "";
          setHover(null);
        }}
        onClick={pick}
      >
        <cylinderGeometry args={[1, 1, 1, 12, 1]} />
      </instancedMesh>
      <Tag position={[c.x, 0.05, c.z + SD / 2 + 0.08]} tone="live">{`${item.label}`}</Tag>
    </group>
  );
}

/** Source tubes (cold block and sample racks), their liquid falling as the replay draws from them. */
function Tubes({ spec, item, replay, clock }: { spec: LabSpec; item: LabDeckItem; replay: Replay; clock: MutableRefObject<number> }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const tSlot = spec.temperature?.slot ?? null;
  const sources = useMemo(() => spec.sources.filter((s) => s.labware === item.name), [spec.sources, item.name]);
  const pitch = Math.min((SW * 0.86) / item.cols, (SD * 0.86) / item.rows);
  const draws = useMemo(() => {
    // Cumulative volume drawn from each source tube after each command.
    const index = new Map(sources.map((s, i) => [s.well, i]));
    const out: [number, number][] = [];
    spec.path.forEach(([kind, lw, well, volume]) => out.push(kind === "asp" && lw === item.name && index.has(well) ? [index.get(well)!, volume] : [-1, 0]));
    return out;
  }, [spec.path, item.name, sources]);
  const mat = useMemo(() => holoMaterial({ intensity: 1.2, base: 0.35, fresnel: 1.4, irid: 0.3 }), []);
  const glass = useMemo(() => holoMaterial({ color: PALETTE.beamHot, intensity: 0.5, base: 0.05, fresnel: 2.4, irid: 0.8, wireframe: true }), []);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const st = useRef({ applied: -1, drawn: new Float32Array(sources.length) });
  const colors = useMemo(() => sources.map((s) => {
    if (s.name.startsWith("mix:")) return new THREE.Color(LAB_COLORS.mix);
    if (s.name.startsWith("control:")) return new THREE.Color(LAB_COLORS[s.name.slice(8) as "ntc" | "no_rt" | "positive"] ?? LAB_COLORS.ntc);
    const groups = [...new Set(spec.wells.filter((w) => w.group).map((w) => w.group as string))];
    const group = spec.wells.find((w) => w.sample === s.name.slice(9))?.group ?? "";
    return new THREE.Color(groups.indexOf(group) === 1 ? LAB_COLORS.g1 : LAB_COLORS.g0);
  }), [sources, spec.wells]);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    colors.forEach((c, i) => mesh.setColorAt(i, c));
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [colors]);
  useFrame(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const k = Math.min(Math.floor(clock.current), draws.length - 1);
    const s = st.current;
    if (k < s.applied) {
      s.drawn.fill(0);
      s.applied = -1;
    }
    if (k === s.applied && s.applied >= 0) return;
    for (let j = s.applied + 1; j <= k; j++) if (draws[j][0] >= 0) s.drawn[draws[j][0]] += draws[j][1];
    s.applied = k;
    sources.forEach((src, i) => {
      const p = wellPosition(item, src.well, tSlot);
      const frac = Math.max(0.02, 1 - s.drawn[i] / src.loadUl);
      const h = pitch * 1.6 * frac;
      tmp.position.set(p.x, p.y + h / 2, p.z);
      tmp.scale.set(pitch * 0.22, h, pitch * 0.22);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  });
  const c = slotCenter(item.slot ?? tSlot ?? 3);
  return (
    <group>
      {sources.map((s) => {
        const p = wellPosition(item, s.well, tSlot);
        return (
          <mesh key={s.well} position={[p.x, p.y + pitch * 0.8, p.z]} material={glass} userData={{ noSample: true }}>
            <cylinderGeometry args={[pitch * 0.36, pitch * 0.3, pitch * 1.6, 8, 1, true]} />
          </mesh>
        );
      })}
      <instancedMesh ref={ref} args={[undefined, mat, Math.max(sources.length, 1)]} frustumCulled={false}>
        <cylinderGeometry args={[1, 1, 1, 10, 1]} />
      </instancedMesh>
      <Tag position={[c.x, (item.slot === null ? 0.14 : 0) + 0.05, c.z + SD / 2 + 0.08]} tone={item.slot === null ? "valid" : "live"}>
        {item.slot === null && spec.temperature ? `${item.label.replace(/ at .*/, "")}, ${spec.temperature.celsius} °C` : item.label}
      </Tag>
    </group>
  );
}

/** Tip racks: tips disappear as the replay picks them up. */
function TipRack({ item, replay, clock, tSlot }: { item: LabDeckItem; replay: Replay; clock: MutableRefObject<number>; tSlot: number | null }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const n = item.rows * item.cols;
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const mat = useMemo(() => holoMaterial({ color: PALETTE.violet, intensity: 1.3, base: 0.3, fresnel: 1.8, irid: 0.5 }), []);
  const st = useRef({ applied: -2, used: new Uint8Array(n) });
  const pitch = Math.min((SW * 0.86) / item.cols, (SD * 0.86) / item.rows);
  useFrame(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const k = Math.min(Math.floor(clock.current), replay.picks.length - 1);
    const s = st.current;
    if (k < s.applied) {
      s.used.fill(0);
      s.applied = -1;
    } else if (k === s.applied) return;
    for (let j = Math.max(0, s.applied + 1); j <= k; j++) {
      const pk = replay.picks[j];
      if (pk && pk[0] === item.name && pk[1] < n) s.used[pk[1]] = 1;
    }
    s.applied = k;
    for (let i = 0; i < n; i++) {
      const p = wellPosition(item, tipWell(i + 1, item.rows), tSlot);
      tmp.position.set(p.x, pitch * 0.45, p.z);
      const scale = s.used[i] ? 0.0001 : 1;
      tmp.scale.set(pitch * 0.22 * scale, pitch * 0.9 * scale, pitch * 0.22 * scale);
      tmp.rotation.set(Math.PI, 0, 0);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
  });
  const c = slotCenter(item.slot ?? 4);
  return (
    <group>
      <instancedMesh ref={ref} args={[undefined, mat, n]} frustumCulled={false} userData={{ noSample: true }}>
        <coneGeometry args={[1, 1, 6, 1, true]} />
      </instancedMesh>
      <Tag position={[c.x, 0.05, c.z + SD / 2 + 0.08]} tone="ghost">{item.label}</Tag>
    </group>
  );
}

/** The temperature module: a cold glow under the reagent block. */
function ColdBlock({ slot }: { slot: number }) {
  const c = slotCenter(slot);
  const mat = useMemo(() => holoMaterial({ color: "#7fd4ff", intensity: 1.2, base: 0.22, fresnel: 2.2, irid: 0.6 }), []);
  const ring = useMemo(() => polylineGeometry(rect(c.x, c.z, SW * 0.9, SD * 0.9, 0.13)), [c.x, c.z]);
  const ringMat = useMemo(() => pulseLineMaterial("#7fd4ff", 0.6, 0.8), []);
  return (
    <group>
      <mesh position={[c.x, 0.06, c.z]} material={mat} userData={{ noSample: true }}>
        <boxGeometry args={[SW * 0.9, 0.12, SD * 0.9]} />
      </mesh>
      <lineSegments geometry={ring} material={ringMat} />
    </group>
  );
}

/** The pipette: travels at hover height, dips to each well, carries the liquid's colour. */
function Pipette({ replay, clock }: { replay: Replay; clock: MutableRefObject<number> }) {
  const head = useRef<THREE.Group>(null);
  const drop = useRef<THREE.Mesh>(null);
  const ripple = useRef<THREE.Mesh>(null);
  const beam = useRef<THREE.Mesh>(null);
  const mats = useMemo(() => ({
    body: holoMaterial({ color: PALETTE.beamHot, intensity: 1.5, base: 0.18, fresnel: 2.4, irid: 1 }),
    tip: holoMaterial({ color: PALETTE.violet, intensity: 2.0, base: 0.4 }),
    drop: holoMaterial({ color: LAB_COLORS.mix, intensity: 3.6, base: 0.9, irid: 0.1 }),
    ripple: holoMaterial({ color: PALETTE.gold, intensity: 3, base: 0.8 }),
    beam: holoMaterial({ color: PALETTE.beam, intensity: 1.2, base: 0.25, fresnel: 1, irid: 0 }),
  }), []);
  const pos = useMemo(() => new THREE.Vector3(), []);
  useFrame(() => {
    const g = head.current;
    if (!g || replay.points.length === 0) return;
    const t = clock.current;
    const k = Math.min(Math.floor(t), replay.points.length - 1);
    const f = Math.min(1, t - k);
    const to = replay.points[k];
    const from = replay.points[Math.max(0, k - 1)];
    const travel = Math.min(1, f / 0.55);
    const e = travel * travel * (3 - 2 * travel);
    pos.lerpVectors(from, to, e);
    const dip = f < 0.55 ? 0 : Math.sin(((f - 0.55) / 0.45) * Math.PI);
    const kind = replay.kinds[k];
    const floor = kind === "drop" ? 0.35 : 0.16;
    pos.y = HOVER - (HOVER - floor - to.y) * dip - Math.sin(e * Math.PI) * -0.12;
    if (t > replay.points.length) pos.set(0, HOVER + 0.35, 0.2); // parked while the finished plate rests
    g.position.copy(pos);
    const holding = kind === "asp" || kind === "mix";
    if (drop.current) {
      drop.current.visible = holding && t <= replay.points.length;
      (mats.drop.uniforms.uColor.value as THREE.Color).copy(replay.colors[k]);
    }
    if (ripple.current) {
      const show = kind === "disp" && f > 0.6 && t <= replay.points.length;
      ripple.current.visible = show;
      if (show) {
        const s = 0.04 + (f - 0.6) * 0.5;
        ripple.current.position.set(to.x, to.y + 0.08, to.z);
        ripple.current.scale.set(s, s, s);
      }
    }
    if (beam.current) beam.current.scale.y = 0.6 + 0.4 * Math.sin(holoTime() * 6);
  });
  return (
    <group>
      <group ref={head}>
        <mesh position={[0, 0.34, 0]} material={mats.body}>
          <cylinderGeometry args={[0.055, 0.045, 0.42, 12, 1, true]} />
        </mesh>
        <mesh position={[0, 0.07, 0]} rotation={[Math.PI, 0, 0]} material={mats.tip}>
          <coneGeometry args={[0.026, 0.14, 8, 1, true]} />
        </mesh>
        <mesh ref={drop} position={[0, 0.05, 0]} material={mats.drop}>
          <sphereGeometry args={[0.026, 10, 8]} />
        </mesh>
        <mesh ref={beam} position={[0, 1.2, 0]} material={mats.beam} userData={{ noSample: true }}>
          <cylinderGeometry args={[0.006, 0.006, 1.3, 4, 1, true]} />
        </mesh>
      </group>
      <mesh ref={ripple} rotation={[-Math.PI / 2, 0, 0]} material={mats.ripple} visible={false}>
        <torusGeometry args={[1, 0.08, 6, 24]} />
      </mesh>
    </group>
  );
}

/** Interlock lights in an arc behind the deck: solid when passed, red when they block the protocol. */
function Interlocks({ checks, status }: { checks: LabCheck[]; status: string }) {
  const interact = useInteract();
  const mats = useMemo(() => ({
    pass: holoMaterial({ color: PALETTE.beam, intensity: 2.6, base: 0.7 }),
    fail: holoMaterial({ color: PALETTE.fault, intensity: 3.4, base: 0.9 }),
  }), []);
  const spin = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (spin.current) spin.current.children.forEach((c, i) => (c.rotation.y += dt * (0.6 + (i % 3) * 0.2) * motion.scale));
  });
  const n = checks.length;
  const arc = useMemo(() => polylineGeometry(ringPoints(2.95, 0, 120, Math.PI * 0.62, Math.PI * 1.19)), []);
  const arcMat = useMemo(() => pulseLineMaterial(status === "blocked" ? PALETTE.fault : PALETTE.beam, 0.3, 0.45), [status]);
  return (
    <group position={[0.3, 1.2, -1.9]}>
      <lineSegments geometry={arc} material={arcMat} rotation={[Math.PI / 2, 0, 0]} scale={[1, 1, 0.35]} />
      <group ref={spin}>
        {checks.map((c, i) => {
          const a = Math.PI * 1.19 + (i + 0.5) * ((Math.PI * 0.62) / n);
          const x = Math.cos(a) * 2.95;
          const y = Math.sin(a) * 2.95 * 0.35;
          const t: Target = {
            id: `check-${c.id}`, kind: c.passed ? "Interlock: passed" : "Interlock: BLOCKS the protocol", title: c.label,
            detail: c.passed ? (c.detail || "Passed.") : `${c.problems.length} problem${c.problems.length === 1 ? "" : "s"}: ${c.problems.slice(0, 3).join("; ")}`,
            rows: c.problems.slice(0, 8).map((p, j) => [`Problem ${j + 1}`, p] as [string, string]),
            href: `#check-${c.id}`, hrefLabel: "Show in the checklist",
          };
          return (
            <group key={c.id} position={[x, -y, 0]} {...interact(t)}>
              <mesh material={c.passed ? mats.pass : mats.fail}>
                <octahedronGeometry args={[c.passed ? 0.07 : 0.11, 0]} />
              </mesh>
              {!c.passed ? <Tag position={[0, 0.2, 0]} tone="fault">{c.label}</Tag> : null}
            </group>
          );
        })}
      </group>
      <Tag position={[0, 0.42, 0]} tone={status === "blocked" ? "fault" : status === "released" ? "valid" : "warn"}>
        {`${checks.filter((c) => c.passed).length} of ${n} interlocks pass: ${status.replaceAll("_", " ")}`}
      </Tag>
    </group>
  );
}

function PlateScene({ spec }: { spec: LabSpec }) {
  const plate = spec.deck.find((d) => d.kind === "plate");
  const replay = useMemo(() => buildReplay(spec, plate), [spec, plate]);
  const clock = useRef(0);
  const start = useRef(holoTime());
  useFrame(() => {
    const elapsed = (holoTime() - start.current - 1.2) % Math.max(replay.duration, 1);
    clock.current = Math.max(0, elapsed) * RATE;
  });
  const tSlot = spec.temperature?.slot ?? null;
  return (
    <group>
      <group position={DECK_POS} rotation={[DECK_TILT, 0, 0]} scale={DECK_SCALE}>
        <Deck />
        {spec.temperature ? <ColdBlock slot={spec.temperature.slot} /> : null}
        {plate ? <Plate spec={spec} item={plate} replay={replay} clock={clock} /> : null}
        {spec.deck.filter((d) => d.kind === "tubes" || d.kind === "reservoir").map((d) => <Tubes key={d.name} spec={spec} item={d} replay={replay} clock={clock} />)}
        {spec.deck.filter((d) => d.kind === "tips").map((d) => <TipRack key={d.name} item={d} replay={replay} clock={clock} tSlot={tSlot} />)}
        <Pipette replay={replay} clock={clock} />
      </group>
      <Interlocks checks={spec.checks} status={spec.status} />
    </group>
  );
}

/** The optimiser sandbox: the test function as a landscape, the probes it placed rising in order. */
function SurfaceScene({ surface }: { surface: LabSurface }) {
  const interact = useInteract();
  const W = 4.2;
  const H = 1.6;
  const { geometry, toWorld } = useMemo(() => {
    const nx = surface.x.length;
    const ny = surface.y.length;
    const lift = (v: number) => Math.log10(Math.max(v - surface.minimum, 0) + 0.1);
    let lo = Infinity;
    let hi = -Infinity;
    surface.z.forEach((row) => row.forEach((v) => {
      lo = Math.min(lo, lift(v));
      hi = Math.max(hi, lift(v));
    }));
    const height = (v: number) => ((lift(v) - lo) / Math.max(hi - lo, 1e-9)) * H;
    const geo = new THREE.PlaneGeometry(W, W, nx - 1, ny - 1);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position as THREE.BufferAttribute;
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) pos.setY(j * nx + i, height(surface.z[ny - 1 - j][i]));
    pos.needsUpdate = true;
    const [x0, x1] = [surface.x[0], surface.x[nx - 1]];
    const [y0, y1] = [surface.y[0], surface.y[ny - 1]];
    const toWorld = (x: number, y: number, v: number) => new THREE.Vector3(((x - x0) / (x1 - x0) - 0.5) * W, height(v) + 0.04, (0.5 - (y - y0) / (y1 - y0)) * W);
    return { geometry: geo, toWorld };
  }, [surface]);
  const mats = useMemo(() => ({
    wire: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 0.9, base: 0.35, irid: 0.5, opacity: 0.7 }),
    start: holoMaterial({ color: LAB_COLORS.no_rt, intensity: 3, base: 0.85 }),
    model: holoMaterial({ color: surface.method === "random" ? LAB_COLORS.g1 : LAB_COLORS.g0, intensity: 3.2, base: 0.9 }),
    best: holoMaterial({ color: PALETTE.gold, intensity: 4, base: 1 }),
  }), [surface.method]);
  const pins = useMemo(() => surface.points.map(([x, y, v], i) => ({ i, v, p: toWorld(x, y, v), lhs: surface.method !== "random" && i < surface.initial })), [surface, toWorld]);
  const bestIndex = useMemo(() => pins.reduce((b, p) => (p.v < pins[b].v ? p.i : b), 0), [pins]);
  const trail = useMemo(() => (pins.length > 1 ? { g: polylineGeometry(pins.map((p) => p.p.clone().setY(p.p.y + 0.02))), m: pulseLineMaterial(PALETTE.beamHot, 0.5, 0.35) } : null), [pins]);
  const group = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  useFrame(() => {
    const g = group.current;
    if (!g) return;
    const age = (holoTime() - born.current) % (pins.length * 0.45 + 4);
    g.children.forEach((child, i) => {
      const s = Math.min(1, Math.max(0, (age - i * 0.45) / 0.35));
      child.scale.setScalar(s < 1e-3 ? 1e-3 : s);
    });
  });
  return (
    <group position={[0.4, -1.3, -0.6]} rotation={[0.18, -0.35, 0]}>
      <mesh geometry={geometry} material={mats.wire} userData={{ noSample: true }} />
      {trail ? <lineSegments geometry={trail.g} material={trail.m} /> : null}
      <group ref={group}>
        {pins.map((p) => (
          <group key={p.i} position={p.p} {...interact({
            id: `probe-${p.i + 1}`, kind: p.lhs ? "Latin hypercube start" : surface.method === "random" ? "Random search" : "Chosen by expected improvement",
            title: `Evaluation ${p.i + 1}`, detail: `Value ${p.v.toFixed(4)}; ${(p.v - surface.minimum).toFixed(4)} above the known minimum.`,
            rows: [["x", surface.points[p.i][0].toFixed(3)], ["y", surface.points[p.i][1].toFixed(3)], ["Value", p.v.toFixed(4)]],
          })}>
            <mesh material={p.i === bestIndex ? mats.best : p.lhs ? mats.start : mats.model}>
              <octahedronGeometry args={[p.i === bestIndex ? 0.09 : 0.055, 0]} />
            </mesh>
          </group>
        ))}
      </group>
      <Tag position={[0, H + 0.45, 0]} tone="ghost">{`${surface.label}: a test function, not lab data`}</Tag>
      <Tag position={[pins[bestIndex]?.p.x ?? 0, (pins[bestIndex]?.p.y ?? 0) + 0.25, pins[bestIndex]?.p.z ?? 0]} tone="valid">
        {`best ${pins[bestIndex] ? (pins[bestIndex].v - surface.minimum).toFixed(3) : ""} above the minimum`}
      </Tag>
    </group>
  );
}

export function LabScene({ spec }: { spec: LabSpec }) {
  return (
    <group>
      {spec.mode === "surface" && spec.surface ? <SurfaceScene surface={spec.surface} /> : <PlateScene spec={spec} />}
      <Callouts items={spec.callouts} />
    </group>
  );
}
