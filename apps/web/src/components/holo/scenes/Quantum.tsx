"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, segmentsGeometry } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, QuantumCurve, QuantumView } from "../types";

const MOL = new THREE.Vector3(-1.65, 0.75, 0.2); // molecule centre
const ANGSTROM = 1.15; // world units per Å
const RADIUS: Record<string, number> = { H: 0.2, He: 0.24, Li: 0.36, O: 0.3 };
const COLOR: Record<string, string> = { H: PALETTE.beamHot, He: PALETTE.amber, Li: PALETTE.violet, O: PALETTE.fault };
const COVALENT: Record<string, number> = { H: 0.31, He: 0.28, Li: 1.28, O: 0.66 };
const METHOD_COLOR: Record<string, string> = { hartree_fock: PALETTE.violet, mp2: PALETTE.quiet, ccsd: PALETTE.beam, ccsd_t: PALETTE.beam, vqe: PALETTE.amber, fci: PALETTE.gold };

/** The molecule at its real geometry, with an electron cloud and electrons in orbit. */
function Molecule({ view }: { view: QuantumView }) {
  const interact = useInteract();
  const spin = useRef<THREE.Group>(null);
  const electrons = useRef<THREE.InstancedMesh>(null);
  const centred = useMemo(() => {
    const c = new THREE.Vector3();
    view.atoms.forEach((a) => c.add(new THREE.Vector3(...a.xyz)));
    c.divideScalar(Math.max(view.atoms.length, 1));
    return view.atoms.map((a) => ({ ...a, p: new THREE.Vector3(...a.xyz).sub(c).multiplyScalar(ANGSTROM) }));
  }, [view.atoms]);
  const bonds = useMemo(() => {
    const out: [THREE.Vector3, THREE.Vector3][] = [];
    centred.forEach((a, i) =>
      centred.slice(i + 1).forEach((b) => {
        const limit = 1.3 * ((COVALENT[a.element] ?? 0.7) + (COVALENT[b.element] ?? 0.7)) * ANGSTROM;
        if (a.p.distanceTo(b.p) <= limit) out.push([a.p, b.p]);
      }),
    );
    return out;
  }, [centred]);
  const mats = useMemo(
    () => ({
      atoms: Object.fromEntries(Object.entries(COLOR).map(([el, c]) => [el, holoMaterial({ color: c, intensity: 2.6, base: 0.55, irid: 0.5 })])) as Record<string, THREE.ShaderMaterial>,
      cloud: holoMaterial({ color: PALETTE.beam, intensity: 1.2, base: 0.02, fresnel: 2.8, irid: 1, opacity: 0.6 }),
      bond: holoMaterial({ color: PALETTE.beamHot, intensity: 1.8, base: 0.4 }),
      electron: holoMaterial({ color: PALETTE.beamHot, intensity: 3.6, base: 1 }),
    }),
    [],
  );
  const tmp = useMemo(() => new THREE.Object3D(), []);
  useFrame(() => {
    const t = holoTime();
    if (spin.current) spin.current.rotation.y = t * 0.25 * Math.min(1, motion.scale + 0.0001);
    const mesh = electrons.current;
    if (!mesh) return;
    for (let i = 0; i < view.electrons; i++) {
      const atom = centred[i % centred.length];
      const r = (RADIUS[atom.element] ?? 0.25) * 1.9;
      const phase = t * (1.6 + (i % 3) * 0.4) + i * 2.1;
      tmp.position.set(atom.p.x + Math.cos(phase) * r, atom.p.y + Math.sin(phase * 0.7) * r * 0.8, atom.p.z + Math.sin(phase) * r);
      tmp.scale.setScalar(1);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  });
  return (
    <group position={MOL}>
      <group ref={spin}>
        <group {...interact({
          id: "molecule", kind: "Molecule", title: `${view.title} (${view.molecule})`, detail: `${view.electrons} electrons, bond length ${view.bondLength} Å, STO-3G basis`,
          rows: view.atoms.map((a, i) => [`${a.element}${i + 1}`, a.xyz.map((v) => v.toFixed(3)).join(", ") + " Å"] as [string, string]),
          body: "Change the bond length on the page to recompute every method at the new geometry.",
        })}>
          {centred.map((a, i) => (
            <group key={i} position={a.p}>
              <mesh material={mats.atoms[a.element] ?? mats.atoms.H}>
                <sphereGeometry args={[RADIUS[a.element] ?? 0.25, 28, 18]} />
              </mesh>
              <mesh material={mats.cloud} scale={1.9}>
                <sphereGeometry args={[RADIUS[a.element] ?? 0.25, 28, 18]} />
              </mesh>
            </group>
          ))}
          {bonds.map(([a, b], i) => {
            const mid = a.clone().add(b).multiplyScalar(0.5);
            const dir = b.clone().sub(a);
            const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
            return (
              <mesh key={i} position={mid} quaternion={q} material={mats.bond}>
                <cylinderGeometry args={[0.035, 0.035, dir.length(), 10, 1]} />
              </mesh>
            );
          })}
        </group>
        <instancedMesh ref={electrons} args={[undefined, mats.electron, Math.max(view.electrons, 1)]} frustumCulled={false}>
          <sphereGeometry args={[0.028, 8, 6]} />
        </instancedMesh>
      </group>
    </group>
  );
}

/** One qubit per spin orbital (Jordan-Wigner); lit where the Hartree-Fock state puts an electron. */
function Register({ view }: { view: QuantumView }) {
  const interact = useInteract();
  const ring = useMemo(() => polylineGeometry(ringPoints(1.55, 0, 120)), []);
  const ringMat = useMemo(() => pulseLineMaterial(PALETTE.violet, 0.25, 0.6), []);
  const mats = useMemo(() => ({ on: holoMaterial({ color: PALETTE.amber, intensity: 3, base: 0.8 }), off: holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.4, base: 0.6, irid: 0.2 }) }), []);
  const hf = useMemo(() => {
    const occ = new Set<number>();
    const half = view.electrons / 2;
    for (let k = 0; k < half; k++) {
      occ.add(2 * k);
      occ.add(2 * k + 1);
    }
    return occ;
  }, [view.electrons]);
  const group = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (group.current) group.current.rotation.y -= dt * 0.12 * motion.scale;
  });
  return (
    <group position={[MOL.x, -1.45, MOL.z]}>
      <lineSegments geometry={ring} material={ringMat} />
      <group ref={group}>
        {Array.from({ length: view.qubits }, (_, k) => {
          const a = (k / view.qubits) * Math.PI * 2;
          const occupied = hf.has(k);
          return (
            <mesh
              key={k}
              position={[Math.cos(a) * 1.55, 0, Math.sin(a) * 1.55]}
              material={occupied ? mats.on : mats.off}
              {...interact({
                id: `qubit-${k}`, kind: "Qubit", title: `Qubit ${k}`,
                detail: `Spin orbital ${Math.floor(k / 2)}${k % 2 ? "β" : "α"}; ${occupied ? "occupied" : "empty"} in the Hartree-Fock reference.`,
                body: "Under the Jordan-Wigner mapping each qubit holds the occupation of one spin orbital. The VQE circuit starts from the Hartree-Fock state and entangles these qubits.",
              })}
            >
              <sphereGeometry args={[0.09, 18, 12]} />
            </mesh>
          );
        })}
      </group>
      <Tag position={[0, -0.32, 1.55]} tone="ghost">{`${view.qubits} qubits`}</Tag>
    </group>
  );
}

/** The VQE state: its most probable determinants as columns of light (height on a square-root scale). */
function StateBars({ view }: { view: QuantumView }) {
  const interact = useInteract();
  const mats = useMemo(() => [holoMaterial({ color: PALETTE.amber, intensity: 2.6, base: 0.6 }), holoMaterial({ color: PALETTE.beam, intensity: 2.2, base: 0.45 })], []);
  return (
    <group position={[0.15, -2.25, -0.2]}>
      {view.state.slice(0, 6).map((s, i) => {
        const h = Math.max(0.03, Math.sqrt(s.probability) * 2.6);
        return (
          <group key={s.determinant} position={[i * 0.36, 0, 0]}>
            <mesh position={[0, h / 2, 0]} material={mats[i === 0 ? 0 : 1]}
              {...interact({ id: `det-${s.determinant}`, kind: "Determinant in the VQE state", title: s.determinant, detail: `Probability ${(s.probability * 100).toFixed(2)}%`,
                body: "Occupation of each spatial orbital: 2 doubly occupied, a or b singly occupied (α or β), 0 empty. The first is the Hartree-Fock determinant; the others carry the electron correlation the VQE captures." })}>
              <boxGeometry args={[0.2, h, 0.2]} />
            </mesh>
            <Tag position={[0, h + 0.14, 0]} tone={i === 0 ? "warn" : "live"}>{`${(s.probability * 100).toFixed(s.probability > 0.1 ? 0 : 2)}%`}</Tag>
          </group>
        );
      })}
      <Tag position={[0.9, -0.22, 0.2]} tone="quiet">VQE state</Tag>
    </group>
  );
}

/** Each method's error against the exact answer, on a log scale, above a glowing chemical-accuracy band. */
function Ladder({ view }: { view: QuantumView }) {
  const interact = useInteract();
  const band = useMemo(() => holoMaterial({ color: PALETTE.beam, intensity: 1.4, base: 0.25, opacity: 0.6, irid: 0.6 }), []);
  const mats = useMemo(() => Object.fromEntries(Object.entries(METHOD_COLOR).map(([k, c]) => [k, holoMaterial({ color: c, intensity: 2.6, base: 0.6 })])), []);
  const axis = useMemo(() => segmentsGeometry([[new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 3.6, 0)]], 24), []);
  const axisMat = useMemo(() => pulseLineMaterial(PALETTE.beamHot, 0.3, 0.5), []);
  const y = (errorHa: number) => Math.min(3.5, Math.log10(1 + Math.abs(errorHa) * 1000 / 0.01) * 0.62);
  return (
    <group position={[2.75, -2.1, -0.3]}>
      <lineSegments geometry={axis} material={axisMat} />
      <mesh position={[0, y(1.6e-3) / 2, 0]} material={band}>
        <boxGeometry args={[0.9, y(1.6e-3), 0.06]} />
      </mesh>
      <Tag position={[-0.75, y(1.6e-3) / 2, 0]} tone="live">chemical accuracy</Tag>
      {view.energies.filter((e) => e.method !== "fci").map((e, i) => (
        <group key={e.method} position={[0, y(e.error), 0]}>
          <mesh material={mats[e.method] ?? mats.mp2}
            {...interact({ id: `method-${e.method}`, kind: "Method", title: e.label, detail: `${(e.error * 1000).toFixed(3)} mHa from exact, ${(e.seconds * 1000).toFixed(0)} ms`,
              rows: [["Energy", `${e.energy.toFixed(6)} Ha`], ["Error vs full CI", `${(e.error * 1000).toFixed(4)} mHa`], ["Time", `${(e.seconds * 1000).toFixed(1)} ms`]] })}>
            <boxGeometry args={[0.7 - i * 0.04, 0.035, 0.18]} />
          </mesh>
          <Tag position={[-0.75, 0, 0]} tone={e.method === "vqe" ? "warn" : "quiet"}>{`${e.label} ${Math.abs(e.error * 1000) < 0.01 ? "<0.01" : (e.error * 1000).toFixed(2)} mHa`}</Tag>
        </group>
      ))}
      <Tag position={[0, 3.85, 0]} tone="valid">error vs exact</Tag>
    </group>
  );
}

/** Energy along the bond stretch on a pane of light: mean field drifts away, the VQE tracks the exact curve. */
function Curve({ curve, bondLength }: { curve: QuantumCurve; bondLength: number }) {
  const W = 2.2;
  const Hh = 1.35;
  const { lines, dots, marker } = useMemo(() => {
    const rs = curve.points.map((p) => p.r);
    const all = curve.points.flatMap((p) => [p.hartree_fock, p.fci, p.ccsd_t]);
    const lo = Math.min(...all);
    const hi = Math.max(...all);
    const x = (r: number) => -W / 2 + ((r - Math.min(...rs)) / (Math.max(...rs) - Math.min(...rs) || 1)) * W;
    const y = (e: number) => ((e - lo) / (hi - lo || 1)) * Hh;
    const line = (key: "hartree_fock" | "fci" | "ccsd_t") => polylineGeometry(curve.points.map((p) => new THREE.Vector3(x(p.r), y(p[key]), 0)));
    return {
      lines: [
        { geo: line("hartree_fock"), color: PALETTE.violet },
        { geo: line("ccsd_t"), color: PALETTE.beam },
        { geo: line("fci"), color: PALETTE.gold },
      ],
      dots: curve.points.map((p) => new THREE.Vector3(x(p.r), y(p.vqe), 0)),
      marker: x(Math.min(Math.max(bondLength, Math.min(...rs)), Math.max(...rs))),
    };
  }, [curve, bondLength]);
  const mats = useMemo(() => ({ dot: holoMaterial({ color: PALETTE.amber, intensity: 3.2, base: 0.9 }), pane: holoMaterial({ color: PALETTE.beam, intensity: 0.6, base: 0.04, opacity: 0.5, fresnel: 1 }) }), []);
  const lineMats = useMemo(() => lines.map((l) => pulseLineMaterial(l.color, 0.25, 0.95)), [lines]);
  const markerGeo = useMemo(() => segmentsGeometry([[new THREE.Vector3(marker, -0.05, 0), new THREE.Vector3(marker, Hh + 0.1, 0)]], 12), [marker]);
  const markerMat = useMemo(() => pulseLineMaterial(PALETTE.amber, 0.8, 0.9), []);
  return (
    <group position={[0.95, 0.55, -1.4]}>
      <mesh position={[0, Hh / 2, -0.02]} material={mats.pane}>
        <planeGeometry args={[W + 0.4, Hh + 0.4]} />
      </mesh>
      {lines.map((l, i) => (
        <lineSegments key={i} geometry={l.geo} material={lineMats[i]} />
      ))}
      {dots.map((p, i) => (
        <mesh key={i} position={p} material={mats.dot}>
          <sphereGeometry args={[0.035, 10, 8]} />
        </mesh>
      ))}
      <lineSegments geometry={markerGeo} material={markerMat} />
      <Tag position={[0, Hh + 0.3, 0]} tone="valid">{`${curve.molecule} bond stretch`}</Tag>
    </group>
  );
}

function Benchmarks({ benchmarks, current }: { benchmarks: { molecule: string; title: string; qubits: number; accurate: boolean }[]; current: string }) {
  const interact = useInteract();
  const mats = useMemo(() => ({ on: holoMaterial({ color: PALETTE.amber, intensity: 2.4, base: 0.55 }), off: holoMaterial({ color: PALETTE.beam, intensity: 1.6, base: 0.3 }) }), []);
  return (
    <group position={[-1.5, -2.42, 1.45]}>
      {benchmarks.map((b, i) => (
        <group key={b.molecule} position={[(i - (benchmarks.length - 1) / 2) * 0.62, 0, 0]}>
          <mesh material={b.molecule === current ? mats.on : mats.off}
            {...interact({ id: `bench-${b.molecule}`, kind: "Benchmark", title: `${b.title} (${b.molecule})`, detail: `${b.qubits} qubits; simulated VQE ${b.accurate ? "within" : "outside"} chemical accuracy`,
              href: `/quantum?molecule=${encodeURIComponent(b.molecule)}`, hrefLabel: "Show this molecule" })}>
            <cylinderGeometry args={[0.22, 0.25, 0.08, 36]} />
          </mesh>
          <Tag position={[0, 0.2, 0]} tone={b.molecule === current ? "warn" : "live"}>{b.molecule}</Tag>
        </group>
      ))}
    </group>
  );
}

export function QuantumScene({ view, curve, benchmarks, callouts }: { view: QuantumView; curve: QuantumCurve | null; benchmarks: { molecule: string; title: string; qubits: number; accurate: boolean }[]; callouts: Callout[] }) {
  return (
    <group>
      <Molecule view={view} />
      <Register view={view} />
      <StateBars view={view} />
      <Ladder view={view} />
      {curve ? <Curve curve={curve} bondLength={view.bondLength} /> : null}
      <Benchmarks benchmarks={benchmarks} current={view.molecule} />
      <Tag position={[-1.0, 2.55, 0]} tone="fault">{view.verdict.summary}</Tag>
      <Callouts items={callouts} />
    </group>
  );
}
