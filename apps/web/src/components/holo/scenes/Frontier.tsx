"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, FrontierCriterion, FrontierDonor, FrontierStar, FrontierStatus, Target } from "../types";

const WORD: Record<FrontierStatus, string> = { met: "met", not_met: "not met", triggered: "triggered", not_triggered: "not triggered", no_source: "no source yet", needs_person: "needs a person" };
const COLOR: Record<FrontierStatus, string> = { met: PALETTE.beam, not_met: PALETTE.quiet, triggered: PALETTE.fault, not_triggered: PALETTE.quiet, no_source: PALETTE.violet, needs_person: PALETTE.gold };
const ORBIT = 0.42;
const STRIP_Y = -1.45;
const STAGE_STEP = 0.21;
const X0 = -1.15;

function starPosition(i: number, n: number) {
  const t = n <= 1 ? 0.5 : i / (n - 1);
  // Alternate rows so neighbouring labels never share a line.
  return new THREE.Vector3(-1.55 + t * 4.7, 0.95 + (i % 2 ? -0.5 : 0.5) + Math.sin(i * 1.7) * 0.08, -0.5 - Math.cos(i * 1.3) * 0.3);
}

function satellitePosition(star: THREE.Vector3, k: number, of: number, side: "advance" | "kill") {
  // Advance criteria fan over the top of the star, kill criteria under it.
  const spread = Math.min(Math.PI * 0.75, 0.6 * Math.max(of - 1, 0) + 0.001);
  const mid = side === "advance" ? Math.PI / 2 : -Math.PI / 2;
  const a = of <= 1 ? mid : mid - spread / 2 + (k / (of - 1)) * spread;
  return star.clone().add(new THREE.Vector3(Math.cos(a) * ORBIT, Math.sin(a) * ORBIT, 0.05));
}

function starTarget(s: FrontierStar): Target {
  const scored = s.criteria.filter((c) => c.status !== "no_source" && c.status !== "needs_person").length;
  return {
    id: `star-${s.id}`,
    kind: `Horizon entry, ${s.field}`,
    title: s.title,
    detail: s.flag === "kill_criteria_triggered" ? "Every kill criterion the records can score has triggered: a person should decide whether to pause or retire it."
      : s.flag === "advance_criteria_met" ? "Every advance criterion is met: a person should decide whether to move it forward."
      : `${scored} of ${s.criteria.length} criteria can be scored from the records.`,
    rows: s.criteria.map((c) => [`${c.side === "advance" ? "Advance" : "Kill"}, ${WORD[c.status]}`, c.text] as [string, string]),
    href: `/frontier?entry=${encodeURIComponent(s.id)}#entry`,
    hrefLabel: "Open its criteria",
  };
}

function criterionTarget(s: FrontierStar, c: FrontierCriterion, k: number): Target {
  return { id: `crit-${s.id}-${c.side}-${k}`, kind: `${c.side === "advance" ? "Advance" : "Kill"} criterion, ${WORD[c.status]}`, title: c.text, detail: c.summary, rows: [["Entry", s.title]], href: `/frontier?entry=${encodeURIComponent(s.id)}#entry`, hrefLabel: "Open the entry" };
}

function Satellite({ star, c, k, pos, delay }: { star: FrontierStar; c: FrontierCriterion; k: number; pos: THREE.Vector3; delay: number }) {
  const interact = useInteract();
  const ref = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const lit = c.status === "met" || c.status === "triggered";
  const mats = useMemo(() => ({
    solid: holoMaterial({ color: COLOR[c.status], intensity: lit ? 2.6 : c.status === "no_source" ? 1.2 : 0.7, base: lit ? 0.8 : 0.25, fresnel: 1.8, wireframe: c.status === "no_source", opacity: c.status === "no_source" ? 0.75 : 1 }),
  }), [c.status, lit]);
  const ring = useMemo(() => polylineGeometry(ringPoints(0.07, 0, 40)), []);
  const ringMat = useMemo(() => pulseLineMaterial(PALETTE.gold, 0.4, 0.8), []);
  useFrame((_, dt) => {
    const g = ref.current;
    if (!g) return;
    const hot = useHolo.getState().highlight === `star-${star.id}`;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - delay) / 0.5));
    const pulse = c.status === "triggered" ? 1 + Math.sin(holoTime() * 4) * 0.12 * motion.scale : 1;
    g.scale.setScalar(Math.max(0.001, grow * pulse * (hot ? 1.5 : 1)));
    g.rotation.y += dt * 0.8 * motion.scale;
  });
  const handlers = interact(criterionTarget(star, c, k));
  return (
    <group position={pos} {...handlers} ref={(o: THREE.Group | null) => { handlers.ref(o); ref.current = o; }}>
      {c.status === "needs_person" ? (
        <lineSegments geometry={ring} material={ringMat} rotation={[Math.PI / 2, 0, 0]} />
      ) : (
        <mesh material={mats.solid}>
          <octahedronGeometry args={[lit ? 0.065 : 0.05, 0]} />
        </mesh>
      )}
    </group>
  );
}

function Star({ star, pos, index }: { star: FrontierStar; pos: THREE.Vector3; index: number }) {
  const interact = useInteract();
  const ref = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const color = star.flag === "kill_criteria_triggered" ? PALETTE.fault : star.flag === "advance_criteria_met" ? PALETTE.gold : PALETTE.beam;
  const scored = star.criteria.filter((c) => c.status !== "no_source" && c.status !== "needs_person").length;
  const size = 0.085 + 0.03 * scored;
  const mats = useMemo(() => ({
    shell: holoMaterial({ color, intensity: 1.5, base: 0.25, fresnel: 2.2, irid: 0.8 }),
    core: holoMaterial({ color: star.flag ? color : PALETTE.beamHot, intensity: 3.2, base: 0.9 }),
  }), [color, star.flag]);
  const advance = star.criteria.filter((c) => c.side === "advance");
  const kill = star.criteria.filter((c) => c.side === "kill");
  const sats = useMemo(() => [
    ...advance.map((c, k) => ({ c, k, pos: satellitePosition(pos, k, advance.length, "advance") })),
    ...kill.map((c, k) => ({ c, k: advance.length + k, pos: satellitePosition(pos, k, kill.length, "kill") })),
  ], [advance, kill, pos]);
  const spokes = useMemo(() => sats.map(({ c, pos: p }) => ({
    geometry: polylineGeometry([pos.clone().lerp(p, 0.35), p.clone().lerp(pos, 0.2)]),
    material: pulseLineMaterial(COLOR[c.status], c.status === "triggered" ? 0.9 : 0.35, c.status === "met" || c.status === "triggered" ? 0.7 : 0.25),
  })), [sats, pos]);
  useFrame((_, dt) => {
    const g = ref.current;
    if (!g) return;
    const hot = useHolo.getState().highlight === `star-${star.id}`;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - 0.4 - index * 0.14) / 0.6));
    g.scale.setScalar(Math.max(0.001, grow * (hot ? 1.45 : 1)));
    g.rotation.y += dt * 0.4 * motion.scale;
    g.rotation.z = Math.sin(holoTime() * 0.6 + index) * 0.2;
  });
  const handlers = interact(starTarget(star));
  return (
    <group>
      <group position={pos} {...handlers} ref={(o: THREE.Group | null) => { handlers.ref(o); ref.current = o; }}>
        <mesh material={mats.shell}><icosahedronGeometry args={[size, 1]} /></mesh>
        <mesh material={mats.core} scale={0.45}><octahedronGeometry args={[size, 0]} /></mesh>
      </group>
      {spokes.map((s, i) => <lineSegments key={i} geometry={s.geometry} material={s.material} />)}
      {sats.map(({ c, k, pos: p }) => <Satellite key={`${c.side}-${k}`} star={star} c={c} k={k} pos={p} delay={0.9 + index * 0.14 + k * 0.08} />)}
      <Tag position={[pos.x, pos.y + (kill.length ? -ORBIT - 0.2 : -0.26), pos.z]} tone={star.flag === "kill_criteria_triggered" ? "fault" : star.flag ? "valid" : "live"}>{star.short}</Tag>
    </group>
  );
}

/** Faint links between entries that draw on the same domain. */
function Links({ stars, positions }: { stars: FrontierStar[]; positions: THREE.Vector3[] }) {
  const lines = useMemo(() => {
    const out: { geometry: THREE.BufferGeometry; key: string }[] = [];
    stars.forEach((a, i) => stars.forEach((b, j) => {
      if (j <= i || !a.domains.some((d) => b.domains.includes(d))) return;
      out.push({ key: `${a.id}-${b.id}`, geometry: polylineGeometry([positions[i], positions[j]]) });
    }));
    return out;
  }, [stars, positions]);
  const material = useMemo(() => pulseLineMaterial(PALETTE.violet, 0.2, 0.22), []);
  return <>{lines.map((l) => <lineSegments key={l.key} geometry={l.geometry} material={material} />)}</>;
}

function donorTarget(d: FrontierDonor, classes: string[], alphaLabel: string): Target {
  return {
    id: `donor-${d.id}`,
    kind: `Held-out donor, ${alphaLabel}`,
    title: d.id,
    detail: !d.finite ? `Too few calibration donors for a finite threshold, so the set holds every stage. True stage: ${d.label}.`
      : d.set.length === 0 ? `No stage is plausible enough at this threshold: an empty set, counted as a miss. True stage: ${d.label}.`
      : `Set: ${d.set.join(", ")}. True stage: ${d.label} (${d.covered ? "covered" : "missed"}).`,
    rows: classes.map((c) => [c, `p = ${(d.probabilities[c] ?? 0).toFixed(2)}${d.set.includes(c) ? ", in the set" : ""}`] as [string, string]),
    href: `#donors`,
    hrefLabel: "See the sets table",
  };
}

function Donor({ d, classes, x, alphaLabel, index }: { d: FrontierDonor; classes: string[]; x: number; alphaLabel: string; index: number }) {
  const interact = useInteract();
  const ref = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const tone = d.covered ? PALETTE.beam : PALETTE.fault;
  const mats = useMemo(() => ({
    inSet: holoMaterial({ color: tone, intensity: 2.2, base: 0.7, fresnel: 1.6 }),
    out: holoMaterial({ color: PALETTE.quiet, intensity: 0.5, base: 0.15, wireframe: true, opacity: 0.6 }),
  }), [tone]);
  const truth = useMemo(() => polylineGeometry(ringPoints(0.105, 0, 48)), []);
  const truthMat = useMemo(() => pulseLineMaterial(d.covered ? PALETTE.gold : PALETTE.fault, 0.5, 0.9), [d.covered]);
  useFrame(() => {
    const g = ref.current;
    if (!g) return;
    const hot = useHolo.getState().highlight === `donor-${d.id}`;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - 1.2 - index * 0.07) / 0.5));
    g.scale.setScalar(Math.max(0.001, grow * (hot ? 1.3 : 1)));
  });
  const handlers = interact(donorTarget(d, classes, alphaLabel));
  return (
    <group position={[x, STRIP_Y, 0.3]} {...handlers} ref={(o: THREE.Group | null) => { handlers.ref(o); ref.current = o; }}>
      {classes.map((c, k) => (
        <group key={c} position={[0, k * STAGE_STEP, 0]}>
          <mesh material={d.set.includes(c) ? mats.inSet : mats.out} rotation={[0.5, 0.6, 0]}>
            <boxGeometry args={[0.1, 0.1, 0.1]} />
          </mesh>
          {c === d.label ? <lineSegments geometry={truth} material={truthMat} rotation={[Math.PI / 2, 0, 0]} /> : null}
        </group>
      ))}
    </group>
  );
}

/** A slot for a donor the study does not have: the one more needed before 90% sets can be finite. */
function MissingSlot({ x, classes }: { x: number; classes: string[] }) {
  const ref = useRef<THREE.Group>(null);
  const mat = useMemo(() => holoMaterial({ color: PALETTE.violet, intensity: 1.4, base: 0.3, wireframe: true, opacity: 0.8 }), []);
  useFrame(() => {
    if (ref.current) ref.current.scale.setScalar(1 + Math.sin(holoTime() * 2.4) * 0.08 * motion.scale);
  });
  return (
    <group position={[x, STRIP_Y, 0.3]} ref={ref}>
      {classes.map((c, k) => (
        <mesh key={c} material={mat} position={[0, k * STAGE_STEP, 0]} rotation={[0.5, 0.6, 0]}>
          <boxGeometry args={[0.1, 0.1, 0.1]} />
        </mesh>
      ))}
    </group>
  );
}

function Strip({ donors, classes, needed, alphaLabel }: { donors: FrontierDonor[]; classes: string[]; needed: number | null; alphaLabel: string }) {
  const slots = Math.max(donors.length, needed ?? 0);
  const x0 = X0;
  const dx = Math.min(0.4, 3.7 / Math.max(slots - 1, 1));
  const rail = useMemo(() => polylineGeometry([new THREE.Vector3(x0 - 0.2, STRIP_Y - 0.16, 0.3), new THREE.Vector3(x0 + (slots - 1) * dx + 0.2, STRIP_Y - 0.16, 0.3)]), [slots, dx]);
  const railMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.3, 0.35), []);
  const short = (c: string) => c.replace(/-?month-old stage/i, " months").replace(/ and over/i, "+").replace(/\s+/g, " ").trim();
  return (
    <group>
      <lineSegments geometry={rail} material={railMat} />
      {donors.map((d, i) => <Donor key={d.id} d={d} classes={classes} x={x0 + i * dx} alphaLabel={alphaLabel} index={i} />)}
      {Array.from({ length: slots - donors.length }, (_, k) => <MissingSlot key={k} x={x0 + (donors.length + k) * dx} classes={classes} />)}
      {classes.map((c, k) => <Tag key={c} position={[x0 - 0.48, STRIP_Y + k * STAGE_STEP, 0.3]} tone="live">{short(c)}</Tag>)}
      <Tag position={[x0 + ((slots - 1) * dx) / 2, STRIP_Y + classes.length * STAGE_STEP + 0.04, 0.3]} tone="live">{`Conformal sets per held-out donor, ${alphaLabel}`}</Tag>
      {slots > donors.length ? <Tag position={[x0 + (slots - 1) * dx, STRIP_Y - 0.36, 0.3]} tone="ghost">{`donor ${donors.length + 1}: needed for 90% sets`}</Tag> : null}
    </group>
  );
}

export function FrontierScene({ stars, donors, classes, needed, alphaLabel, callouts }: { stars: FrontierStar[]; donors: FrontierDonor[]; classes: string[]; needed: number | null; alphaLabel: string; callouts: Callout[] }) {
  const positions = useMemo(() => stars.map((_, i) => starPosition(i, stars.length)), [stars]);
  return (
    <group>
      <Links stars={stars} positions={positions} />
      {stars.map((s, i) => <Star key={s.id} star={s} pos={positions[i]} index={i} />)}
      {donors.length ? <Strip donors={donors} classes={classes} needed={needed} alphaLabel={alphaLabel} /> : null}
      <Callouts items={callouts} />
    </group>
  );
}
