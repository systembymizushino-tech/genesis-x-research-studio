"use client";

import { useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, segmentsGeometry } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, FalsificationTest, Target, TargetAction } from "../types";

const FLOOR = -2.3;
const W = 0.98; // station width
const H = 2.3; // tallest bar
const SPAN = 2.8; // half the width of the row of stations
const CRYSTAL: [number, number, number] = [0, 1.95, 0.35];

/** Stations in a shallow arc, the middle ones further back. */
function stationPosition(i: number, n: number): [number, number, number] {
  const x = n > 1 ? -SPAN + (2 * SPAN * i) / (n - 1) : 0;
  return [x, FLOOR, -0.95 + 0.085 * x * x];
}

const VERDICT: Record<FalsificationTest["verdict"], { color: string; tone: string; word: string }> = {
  survived: { color: PALETTE.beam, tone: "live", word: "Survived" },
  falsified: { color: PALETTE.fault, tone: "fault", word: "Falsified" },
  not_run: { color: PALETTE.violet, tone: "ghost", word: "Not run" },
};

const SHORT: Record<string, string> = {
  label_permutation_accuracy: "Shuffled labels: accuracy",
  label_permutation_stability: "Shuffled labels: gene stability",
  matched_random_gene_sets: "Random gene sets",
  sex_confounding: "Sex balance",
  composition_baseline: "Cell composition",
  independent_replication: "Independent cohort",
};

const fmtP = (p: number | null) => (p === null ? "—" : p >= 0.001 ? p.toFixed(3) : p.toExponential(1));

function testTarget(t: FalsificationTest, resultId: string | null): Target {
  const action: TargetAction[] =
    resultId && t.verdict !== "not_run"
      ? [{ kind: "verdict", id: `${resultId}|${t.id}`, label: t.verdict === "survived" ? "Record as supporting evidence" : "Record as contradicting evidence" }]
      : [];
  return {
    id: `test-${t.id}`,
    kind: "Pre-registered falsification test",
    title: t.title,
    detail: `${VERDICT[t.verdict].word}${t.pValue !== null ? `, p = ${fmtP(t.pValue)}` : ""}. ${t.claim}`,
    rows: [
      ["Finding tested", t.claim],
      ["Null hypothesis", t.nullHypothesis],
      ["Prediction", t.prediction],
      ["Decision rule", t.criterion],
      ["Statistic", t.statistic],
      ...(t.method ? ([["Method", t.method]] as [string, string][]) : []),
      ["p-value", fmtP(t.pValue)],
      ["Verdict", VERDICT[t.verdict].word],
    ],
    body: t.result,
    href: `/causal#${t.id}`,
    hrefLabel: "Show in the table",
    actions: action,
  };
}

/** The null distribution as a bar chart standing in light, the observed value as a beam through it. */
function Histogram({ test }: { test: FalsificationTest }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const born = useRef(holoTime());
  const h = test.histogram!;
  const { lo, hi } = useMemo(() => {
    const lo = Math.min(...h.x, h.observed);
    const hi = Math.max(...h.x, h.observed);
    return { lo, hi: hi > lo ? hi : lo + 1 };
  }, [h]);
  const toX = (v: number) => -W / 2 + ((v - lo) / (hi - lo)) * W;
  const peak = Math.max(...h.counts, 1);
  const barW = Math.max(0.006, (W / Math.max(h.x.length, 1)) * 0.78);
  const material = useMemo(() => holoMaterial({ intensity: 1.9, base: 0.55, fresnel: 1.3, irid: 0.4 }), []);
  const colors = useMemo(() => {
    const tail = new THREE.Color(PALETTE.amber);
    const body = new THREE.Color(PALETTE.beam);
    return h.x.map((x) => (x >= h.observed - 1e-9 ? tail : body));
  }, [h]);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    colors.forEach((c, i) => mesh.setColorAt(i, c));
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [colors]);
  const tmp = useMemo(() => new THREE.Object3D(), []);
  useFrame(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const age = holoTime() - born.current;
    if (age > 4 && mesh.userData.done) return;
    h.counts.forEach((count, i) => {
      const grow = Math.min(1, Math.max(0, (age - 0.4 - i * (1.2 / h.counts.length)) / 0.9));
      const e = 1 - Math.pow(1 - grow, 3);
      const height = Math.max(0.002, (count / peak) * H * e);
      tmp.position.set(toX(h.x[i]), height / 2, 0);
      tmp.scale.set(barW, height, barW * 1.6);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    if (age > 4) mesh.userData.done = true;
  });
  const beam = useMemo(() => holoMaterial({ color: PALETTE.amber, intensity: 3.4, base: 0.9, irid: 0.1 }), []);
  const axis = useMemo(() => polylineGeometry([new THREE.Vector3(-W / 2 - 0.05, 0, 0), new THREE.Vector3(W / 2 + 0.05, 0, 0)]), []);
  const axisMat = useMemo(() => pulseLineMaterial(PALETTE.beamHot, 0.2, 0.6), []);
  const ox = toX(h.observed);
  return (
    <group>
      <instancedMesh ref={ref} args={[undefined, material, h.counts.length]} frustumCulled={false}>
        <boxGeometry args={[1, 1, 1]} />
      </instancedMesh>
      <lineSegments geometry={axis} material={axisMat} />
      <mesh position={[ox, H * 0.5 + 0.05, 0]} material={beam}>
        <cylinderGeometry args={[0.012, 0.012, H + 0.1, 6, 1, true]} />
      </mesh>
      <mesh position={[ox, H + 0.14, 0]} material={beam}>
        <octahedronGeometry args={[0.06, 0]} />
      </mesh>

    </group>
  );
}

/** Donors as spheres, one column per age group, coloured by sex. */
function SexGroups({ test }: { test: FalsificationTest }) {
  const mats = useMemo(() => ({ female: holoMaterial({ color: PALETTE.rose, intensity: 2.6, base: 0.6 }), male: holoMaterial({ color: PALETTE.beam, intensity: 2.6, base: 0.6 }) }), []);
  const groups = test.groups ?? [];
  return (
    <group>
      {groups.map((g, gi) => {
        const x = groups.length > 1 ? -W / 2 + 0.15 + (gi * (W - 0.3)) / (groups.length - 1) : 0;
        const balls: string[] = Object.entries(g.sexes).flatMap(([sex, n]) => Array.from({ length: n }, () => sex));
        return (
          <group key={g.label} position={[x, 0, 0]}>
            {balls.map((sex, i) => (
              <mesh key={i} position={[0, 0.16 + i * 0.27, 0]} material={sex.startsWith("f") ? mats.female : mats.male}>
                <sphereGeometry args={[0.1, 18, 12]} />
              </mesh>
            ))}
            <Tag position={[0, -0.18, 0.1]} tone="quiet">{g.label.replace(/ month-old stage/, "m").replace(" and over", "+")}</Tag>
          </group>
        );
      })}
    </group>
  );
}

/** Two accuracies side by side. */
function Bars({ test }: { test: FalsificationTest }) {
  const mats = useMemo(() => [holoMaterial({ color: PALETTE.beam, intensity: 2.2, base: 0.45 }), holoMaterial({ color: PALETTE.violet, intensity: 2.2, base: 0.45 })], []);
  const bars = test.bars ?? [];
  return (
    <group>
      {bars.map((b, i) => {
        const h = Math.max(0.02, b.value * H);
        const x = (i - (bars.length - 1) / 2) * 0.46;
        return (
          <group key={b.label} position={[x, 0, 0]}>
            <mesh position={[0, h / 2, 0]} material={mats[i % 2]}>
              <boxGeometry args={[0.26, h, 0.26]} />
            </mesh>
            <Tag position={[0, h + 0.16, 0]} tone={i === 0 ? "live" : "ghost"}>{`${b.label} ${Math.round(b.value * 100)}%`}</Tag>
          </group>
        );
      })}
    </group>
  );
}

function Station({ test, position, resultId, lift }: { test: FalsificationTest; position: [number, number, number]; resultId: string | null; lift: number }) {
  const interact = useInteract();
  const ring = useRef<THREE.Mesh>(null);
  const v = VERDICT[test.verdict];
  const mats = useMemo(
    () => ({
      ring: holoMaterial({ color: v.color, intensity: 2.6, base: 0.5, irid: 0.3 }),
      plinth: holoMaterial({ color: v.color, intensity: 1.2, base: 0.12, fresnel: 2.4, opacity: 0.7 }),
      ghost: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.1, base: 0.5, opacity: 0.5, irid: 0.2 }),
      hit: new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
    }),
    [v.color],
  );
  useFrame((_, dt) => {
    if (ring.current) ring.current.rotation.z += dt * 0.4 * motion.scale;
  });
  return (
    <group position={position} rotation={[0, -position[0] * 0.07, 0]}>
      <group {...interact(testTarget(test, resultId))}>
        <mesh position={[0, H / 2 + 0.2, 0]} material={mats.hit} userData={{ noSample: true }}>
          <boxGeometry args={[W + 0.2, H + 0.6, 0.5]} />
        </mesh>
        <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]} material={mats.ring}>
          <torusGeometry args={[W * 0.62, 0.016, 8, 72]} />
        </mesh>
        <mesh position={[0, 0.05, 0]} material={mats.plinth}>
          <cylinderGeometry args={[W * 0.6, W * 0.66, 0.08, 48, 1]} />
        </mesh>
        <group position={[0, 0.12, 0]}>
          {test.histogram ? <Histogram test={test} /> : test.groups ? <SexGroups test={test} /> : test.bars ? <Bars test={test} /> : (
            <mesh position={[0, H / 2, 0]} material={mats.ghost}>
              <boxGeometry args={[W * 0.8, H * 0.9, 0.3, 4, 8, 1]} />
            </mesh>
          )}
        </group>
      </group>
      <Tag position={[0, H + 0.72 + lift, 0]} tone={v.tone}>{`${SHORT[test.id] ?? test.title}: ${v.word.toLowerCase()}`}</Tag>
    </group>
  );
}

/** The finding under test, with a beam to it from every test: light where a test survived, a red fracture where one falsified it. */
function Crystal({ tests, finding, anchors }: { tests: FalsificationTest[]; finding: string; anchors: THREE.Vector3[] }) {
  const interact = useInteract();
  const spin = useRef<THREE.Group>(null);
  const mats = useMemo(
    () => ({
      shell: holoMaterial({ color: PALETTE.beamHot, intensity: 1.6, base: 0.1, fresnel: 2.2, irid: 1 }),
      wire: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.4, base: 0.5, irid: 0.4, opacity: 0.6 }),
      core: holoMaterial({ color: PALETTE.gold, intensity: 3.4, base: 0.9 }),
    }),
    [],
  );
  const beams = useMemo(
    () =>
      tests.map((t, i) => ({
        geometry: segmentsGeometry([[anchors[i], new THREE.Vector3(...CRYSTAL)]], 30),
        material: pulseLineMaterial(VERDICT[t.verdict].color, t.verdict === "not_run" ? 0.08 : 0.5, t.verdict === "not_run" ? 0.25 : 0.85),
      })),
    [tests, anchors],
  );
  const orbit = useMemo(() => polylineGeometry(ringPoints(0.62, 0, 120)), []);
  const orbitMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.15, 0.5), []);
  useFrame((_, dt) => {
    if (!spin.current) return;
    spin.current.rotation.y += dt * 0.35 * motion.scale;
    spin.current.rotation.x = Math.sin(holoTime() * 0.4) * 0.15;
  });
  const counts = { survived: 0, falsified: 0, not_run: 0 };
  tests.forEach((t) => counts[t.verdict]++);
  const handlers = interact({
    id: "finding",
    kind: "Finding under test",
    title: "AGE-X's age-stage findings",
    detail: `${counts.survived} tests survived, ${counts.falsified} falsified, ${counts.not_run} not run.`,
    body: finding,
  });
  return (
    <group>
      {beams.map((b, i) => (
        <lineSegments key={i} geometry={b.geometry} material={b.material} />
      ))}
      <group position={CRYSTAL}>
        <group
          {...handlers}
          ref={(o: THREE.Group | null) => {
            handlers.ref(o);
            spin.current = o;
          }}
        >
          <mesh material={mats.shell}>
            <icosahedronGeometry args={[0.42, 0]} />
          </mesh>
          <mesh material={mats.wire} scale={1.18}>
            <icosahedronGeometry args={[0.42, 1]} />
          </mesh>
          <mesh material={mats.core}>
            <octahedronGeometry args={[0.13, 0]} />
          </mesh>
        </group>
        <lineSegments geometry={orbit} material={orbitMat} rotation={[0.3, 0, 0.2]} />
      </group>
    </group>
  );
}

export function CausalScene({ tests, resultId, finding, callouts }: { tests: FalsificationTest[]; resultId: string | null; finding: string; callouts: Callout[] }) {
  const positions = useMemo(() => tests.map((_, i) => stationPosition(i, tests.length)), [tests]);
  const anchors = useMemo(() => positions.map(([x, y, z]) => new THREE.Vector3(x, y + H + 1.15, z)), [positions]);
  return (
    <group>
      {tests.map((t, i) => (
        <Station key={t.id} test={t} position={positions[i]} resultId={resultId} lift={i % 2 ? 0.3 : 0} />
      ))}
      <Crystal tests={tests} finding={finding} anchors={anchors} />
      <Callouts items={callouts} />
    </group>
  );
}
