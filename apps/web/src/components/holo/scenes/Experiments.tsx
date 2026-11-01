"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, ExperimentNode, Target, TargetAction } from "../types";

const ROOT = new THREE.Vector3(0, 2.15, -0.2);
const RING_Y = 0.45;
const FLOOR = -2.15;
const COLUMN = 1.6; // a column this tall means certainty that the claim is true
const RX = 2.35;
const RZ = 1.25;
const ZC = -0.7;

/** Rank 1 at the front, then alternating right and left around the ring, so the least valuable sit at the back. */
function slot(index: number, n: number) {
  const step = (2 * Math.PI) / Math.max(n, 1);
  const k = Math.ceil(index / 2);
  const angle = index === 0 ? 0 : (index % 2 ? 1 : -1) * k * step;
  const pos = new THREE.Vector3(RX * Math.sin(angle), RING_Y, ZC + RZ * Math.cos(angle));
  const out = new THREE.Vector3(Math.sin(angle) / RX, 0, Math.cos(angle) / RZ).normalize(); // outward normal of the ellipse
  const along = new THREE.Vector3(out.z, 0, -out.x);
  return { pos, out, along };
}

const pct = (v: number) => `${Math.round(v * 100)}%`;

function curve(a: THREE.Vector3, b: THREE.Vector3, lift: number, steps = 24) {
  const mid = a.clone().lerp(b, 0.5);
  mid.y += lift;
  return new THREE.QuadraticBezierCurve3(a, mid, b).getPoints(steps);
}

function candidateTarget(c: ExperimentNode, resultId: string | null): Target {
  const actions: TargetAction[] = resultId && !c.experiment && c.bits > 1e-6 ? [{ kind: "plan", id: `${resultId}|${c.id}`, label: "Plan this experiment" }] : [];
  const exp = c.experiment;
  return {
    id: `cand-${c.id}`,
    kind: c.replication ? "Candidate: independent replication" : "Candidate: qPCR comparison",
    title: `#${c.rank} ${c.label}`,
    detail: c.bits > 1e-6
      ? `${c.bits.toFixed(3)} bits expected, ${c.value.toFixed(3)} bits per 100 cost units. Belief ${pct(c.prior)} now; ${pct(c.postPositive)} after a positive result, ${pct(c.postNegative)} after a negative one.`
      : "Expected to teach nothing: the registered donors cannot tell this effect from zero, so no affordable design has real power.",
    rows: [...c.rows, ...(exp ? ([["Experiment", `${exp.id} (${exp.status}${exp.outcome ? `, ${exp.outcome}` : ""})`]] as [string, string][]) : [])],
    href: `/experiments${exp ? `?experiment=${encodeURIComponent(exp.id)}` : ""}#${exp ? "experiment" : `cand-${c.id}`}`,
    hrefLabel: exp ? "Open the experiment" : "Show in the ranking",
    actions,
  };
}

/** Where belief would land after each outcome: a column per outcome, its height the posterior, a ring at today's belief. */
function OutcomeColumn({ base, height, prior, color, strength, realised }: { base: THREE.Vector3; height: number; prior: number; color: string; strength: number; realised: boolean | null }) {
  const ref = useRef<THREE.Mesh>(null);
  const born = useRef(holoTime());
  const dim = realised === false ? 0.25 : 1;
  const mats = useMemo(
    () => ({
      column: holoMaterial({ color, intensity: (1.2 + 2.2 * strength) * dim, base: 0.25 + 0.5 * strength * dim, fresnel: 1.6, irid: 0.3 }),
      ring: holoMaterial({ color: PALETTE.amber, intensity: 2.6 * dim, base: 0.8 }),
      cap: holoMaterial({ color: realised ? PALETTE.gold : color, intensity: realised ? 4.2 : 2.8 * dim, base: 0.9 }),
    }),
    [color, strength, dim, realised],
  );
  const h = Math.max(0.03, height * COLUMN);
  const r = 0.018 + 0.03 * strength;
  useFrame(() => {
    if (!ref.current) return;
    const grow = Math.min(1, Math.max(0, (holoTime() - born.current - 0.8) / 1.4));
    const e = 1 - Math.pow(1 - grow, 3);
    ref.current.scale.y = Math.max(0.001, e);
    ref.current.position.y = (h * e) / 2;
  });
  return (
    <group position={base}>
      <mesh ref={ref} material={mats.column}>
        <cylinderGeometry args={[r, r, h, 10, 1, true]} />
      </mesh>
      <mesh position={[0, prior * COLUMN, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.ring}>
        <torusGeometry args={[r + 0.05, 0.008, 6, 28]} />
      </mesh>
      <mesh position={[0, h + 0.05, 0]} material={mats.cap}>
        <octahedronGeometry args={[realised ? 0.075 : 0.045, 0]} />
      </mesh>
    </group>
  );
}

function Candidate({ c, n, index, maxValue, maxBits, resultId, showLabel }: { c: ExperimentNode; n: number; index: number; maxValue: number; maxBits: number; resultId: string | null; showLabel: boolean }) {
  const interact = useInteract();
  const spin = useRef<THREE.Group>(null);
  const { pos, out, along } = useMemo(() => slot(index, n), [index, n]);
  const useless = c.bits <= 1e-6;
  const top = c.rank === 1;
  const strength = maxValue > 0 ? c.value / maxValue : 0;
  const size = 0.06 + 0.11 * (maxBits > 0 ? Math.sqrt(c.bits / maxBits) : 0);
  const color = useless ? PALETTE.quiet : c.replication ? PALETTE.violet : top ? PALETTE.gold : PALETTE.beam;
  const exp = c.experiment;
  const mats = useMemo(
    () => ({
      shell: holoMaterial({ color, intensity: useless ? 0.8 : 1.4 + 1.6 * strength, base: useless ? 0.1 : 0.2 + 0.4 * strength, fresnel: 2.2, irid: 0.9, wireframe: useless }),
      core: holoMaterial({ color: top ? PALETTE.gold : color, intensity: 3.2, base: 0.9 }),
      halo: holoMaterial({ color: exp ? (exp.outcome === "negative" ? PALETTE.fault : exp.outcome === "positive" ? PALETTE.gold : PALETTE.amber) : color, intensity: 2.6, base: 0.7 }),
      hit: new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
    }),
    [color, useless, strength, top, exp],
  );
  const branch = useMemo(() => {
    const points = curve(ROOT, pos, 0.35);
    return { geometry: polylineGeometry(points), material: pulseLineMaterial(useless ? PALETTE.quiet : color, 0.25 + 0.6 * strength, useless ? 0.12 : 0.25 + 0.7 * strength) };
  }, [pos, color, strength, useless]);
  const outcomes = useMemo(() => {
    if (useless) return [];
    const reach = pos.clone().addScaledVector(out, 0.28);
    return [
      { key: "pos", base: new THREE.Vector3(reach.x, FLOOR, reach.z).addScaledVector(along, -0.1), post: c.postPositive, p: c.pPositive, color: PALETTE.beam, outcome: "positive" as const },
      { key: "neg", base: new THREE.Vector3(reach.x, FLOOR, reach.z).addScaledVector(along, 0.1), post: c.postNegative, p: 1 - c.pPositive, color: PALETTE.rose, outcome: "negative" as const },
    ].map((o) => {
      const tip = o.base.clone().setY(FLOOR + Math.max(0.03, o.post * COLUMN) + 0.05);
      const realised = exp?.outcome ? exp.outcome === o.outcome : null;
      return { ...o, realised, line: { geometry: polylineGeometry(curve(pos, tip, 0.15, 18)), material: pulseLineMaterial(o.color, 0.3 + 0.5 * o.p, (realised === false ? 0.08 : 0.15) + 0.6 * o.p) } };
    });
  }, [pos, out, along, c, useless, exp]);
  useFrame((_, dt) => {
    if (spin.current) spin.current.rotation.y += dt * (0.25 + strength * 0.6) * motion.scale;
  });
  return (
    <group>
      <lineSegments geometry={branch.geometry} material={branch.material} />
      <group position={pos}>
        <group {...interact(candidateTarget(c, resultId))}>
          <mesh material={mats.hit} userData={{ noSample: true }}>
            <sphereGeometry args={[0.22, 8, 6]} />
          </mesh>
          <group ref={spin}>
            <mesh material={mats.shell}>
              <octahedronGeometry args={[size, c.replication ? 1 : 0]} />
            </mesh>
            {!useless ? (
              <mesh material={mats.core} scale={0.35}>
                <octahedronGeometry args={[size, 0]} />
              </mesh>
            ) : null}
          </group>
          {exp ? (
            <mesh rotation={[-Math.PI / 2, 0, 0]} material={mats.halo}>
              <torusGeometry args={[size + 0.12, 0.012, 6, 40]} />
            </mesh>
          ) : null}
        </group>
        {showLabel ? (
          <Tag position={[0, size + 0.2, 0]} tone={useless ? "quiet" : top ? "valid" : c.replication ? "ghost" : "live"}>
            {`#${c.rank} ${c.label}`}
          </Tag>
        ) : null}
      </group>
      {outcomes.map((o) => (
        <group key={o.key}>
          <lineSegments geometry={o.line.geometry} material={o.line.material} />
          <OutcomeColumn base={o.base} height={o.post} prior={c.prior} color={o.color} strength={o.p} realised={o.realised} />
        </group>
      ))}
    </group>
  );
}

/** The question at the top of the tree. */
function Root({ summary, count }: { summary: string; count: number }) {
  const interact = useInteract();
  const spin = useRef<THREE.Group>(null);
  const mats = useMemo(
    () => ({
      shell: holoMaterial({ color: PALETTE.beamHot, intensity: 1.6, base: 0.12, fresnel: 2.2, irid: 1 }),
      wire: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.3, base: 0.5, irid: 0.4, opacity: 0.6 }),
      core: holoMaterial({ color: PALETTE.amber, intensity: 3.4, base: 0.9 }),
    }),
    [],
  );
  const orbit = useMemo(() => polylineGeometry(ringPoints(0.5, 0, 100)), []);
  const orbitMat = useMemo(() => pulseLineMaterial(PALETTE.amber, 0.2, 0.5), []);
  useFrame((_, dt) => {
    if (!spin.current) return;
    spin.current.rotation.y += dt * 0.3 * motion.scale;
    spin.current.rotation.z = Math.sin(holoTime() * 0.5) * 0.12;
  });
  const handlers = interact({ id: "value-root", kind: "Decision", title: "Which experiment next?", detail: `${count} candidate experiments, ranked by expected information per unit cost.`, body: summary });
  return (
    <group position={ROOT}>
      <group
        {...handlers}
        ref={(o: THREE.Group | null) => {
          handlers.ref(o);
          spin.current = o;
        }}
      >
        <mesh material={mats.shell}>
          <dodecahedronGeometry args={[0.3, 0]} />
        </mesh>
        <mesh material={mats.wire} scale={1.25}>
          <dodecahedronGeometry args={[0.3, 0]} />
        </mesh>
        <mesh material={mats.core}>
          <octahedronGeometry args={[0.1, 0]} />
        </mesh>
      </group>
      <lineSegments geometry={orbit} material={orbitMat} rotation={[0.35, 0, 0.15]} />
      <Tag position={[0, 0.58, 0]} tone="warn">Which experiment next?</Tag>
    </group>
  );
}

/** A floor scale for belief: rings at 0%, 50% and 100% around the tree. */
function BeliefScale() {
  const lines = useMemo(
    () =>
      [0, 0.5, 1].map((p) => ({
        p,
        geometry: polylineGeometry(ringPoints(1, FLOOR + p * COLUMN, 140)),
        material: pulseLineMaterial(p === 0.5 ? PALETTE.amber : PALETTE.quiet, 0.08, p === 0.5 ? 0.35 : 0.22),
      })),
    [],
  );
  return (
    <group position={[0, 0, ZC]}>
      {lines.map((l) => (
        <lineSegments key={l.p} geometry={l.geometry} material={l.material} scale={[RX + 0.62, 1, RZ + 0.62]} />
      ))}
      <Tag position={[0, FLOOR + 0.5 * COLUMN, -RZ - 0.62]} tone="warn">50% belief</Tag>
      <Tag position={[0, FLOOR + COLUMN, -RZ - 0.62]} tone="quiet">certainly true</Tag>
    </group>
  );
}

export function ExperimentsScene({ candidates, resultId, summary, callouts }: { candidates: ExperimentNode[]; resultId: string | null; summary: string; callouts: Callout[] }) {
  const maxValue = Math.max(...candidates.map((c) => c.value), 1e-9);
  const maxBits = Math.max(...candidates.map((c) => c.bits), 1e-9);
  return (
    <group>
      <Root summary={summary} count={candidates.length} />
      <BeliefScale />
      {candidates.map((c, i) => (
        <Candidate key={c.id} c={c} n={candidates.length} index={i} maxValue={maxValue} maxBits={maxBits} resultId={resultId} showLabel={i < 3 || c.replication || c.experiment !== null} />
      ))}
      <Callouts items={callouts} />
    </group>
  );
}
