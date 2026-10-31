"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { holoTime } from "../materials";
import { motion, type Target, useInteract, when, words } from "../interact";
import { holoMaterial, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, toneMaterial, toneOf } from "../materials";
import { Callouts } from "../Overlay";
import type { Callout, PipelineRun, Tone } from "../types";

const BOTTOM = -2.2;
const TOP = 3.0;

/** Workflow runs as capsules climbing a spiral in time order; the newest run sits at the top. */
export function PipelineScene({ runs, definitions, callouts }: { runs: PipelineRun[]; definitions: number; callouts: Callout[] }) {
  const group = useRef<THREE.Group>(null);
  const interact = useInteract();
  const ordered = useMemo(() => [...runs].sort((a, b) => a.created.localeCompare(b.created)), [runs]);

  const placed = useMemo(() => {
    const n = Math.max(ordered.length, 2);
    return ordered.map((run, i) => {
      const t = i / (n - 1);
      const angle = i * 0.78;
      const radius = 1.55 + t * 0.9;
      const pos = new THREE.Vector3(Math.cos(angle) * radius, BOTTOM + 0.3 + t * (TOP - BOTTOM - 0.6), Math.sin(angle) * radius);
      return { run, pos, angle, tone: toneOf(run.state) };
    });
  }, [ordered]);

  const spiral = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    const n = Math.max(ordered.length, 2);
    for (let i = 0; i <= 240; i++) {
      const t = i / 240;
      const k = t * (n - 1);
      const angle = k * 0.78;
      const radius = 1.55 + t * 0.9;
      pts.push(new THREE.Vector3(Math.cos(angle) * radius, BOTTOM + 0.3 + t * (TOP - BOTTOM - 0.6), Math.sin(angle) * radius));
    }
    return polylineGeometry(pts);
  }, [ordered.length]);
  const spiralMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.12, 0.6), []);
  const spineGeo = useMemo(() => polylineGeometry([new THREE.Vector3(0, BOTTOM - 0.3, 0), new THREE.Vector3(0, TOP + 0.3, 0)]), []);
  const spineMat = useMemo(() => pulseLineMaterial(PALETTE.beamHot, 0.6, 0.9), []);
  const coreMat = useMemo(() => holoMaterial({ color: PALETTE.beam, intensity: 0.9, base: 0.04, opacity: 0.35, fresnel: 3 }), []);
  const materials = useMemo(() => {
    const cache = new Map<Tone, THREE.ShaderMaterial>();
    for (const p of placed) if (!cache.has(p.tone)) cache.set(p.tone, toneMaterial(p.tone));
    return cache;
  }, [placed]);
  const deckMats = useMemo(() => Array.from({ length: Math.max(definitions, 1) }, (_, i) => pulseLineMaterial(i % 2 ? PALETTE.violet : PALETTE.beam, 0.08 + i * 0.01, 0.55)), [definitions]);
  const deckGeos = useMemo(() => Array.from({ length: Math.max(definitions, 1) }, (_, i) => polylineGeometry(ringPoints(0.45 + i * 0.12, BOTTOM - 0.15 + i * 0.03, 96))), [definitions]);
  const pulsing = useRef<THREE.Mesh[]>([]);

  useFrame((_, dt) => {
    if (group.current) group.current.rotation.y += dt * 0.12 * motion.scale;
    const t = holoTime();
    pulsing.current.forEach((m, i) => m.scale.setScalar(1 + 0.25 * Math.sin(t * 5 + i) * motion.scale));
  });

  return (
    <group>
      <group ref={group}>
        <lineSegments geometry={spineGeo} material={spineMat} />
        <mesh position={[0, (BOTTOM + TOP) / 2, 0]} material={coreMat}>
          <cylinderGeometry args={[0.16, 0.16, TOP - BOTTOM, 24, 1, true]} />
        </mesh>
        <lineSegments geometry={spiral} material={spiralMat} />
        {deckGeos.map((g, i) => (
          <lineSegments key={i} geometry={g} material={deckMats[i]} />
        ))}
        {placed.map(({ run, pos, angle, tone }, i) => {
          const active = ["queued", "running", "requires_approval"].includes(run.state);
          const target: Target = {
            id: run.id,
            title: run.workflow,
            kind: "Workflow run",
            detail: `${words(run.state)}, ${when(run.created)}`,
            href: `/workflows#${run.id}`,
            rows: [
              ["State", words(run.state)],
              ["Run ID", run.id],
              ...(run.version ? ([["Workflow version", run.version]] as [string, string][]) : []),
              ["Requested by", run.requestedBy ?? "—"],
              ["Created", when(run.created)],
              ["Finished", when(run.finished)],
            ],
            body: run.error ? `Error: ${run.error}` : undefined,
            actions: active ? [{ kind: "cancel", id: run.id, label: "Cancel run" }] : [{ kind: "rerun", id: run.id, label: "Run again" }],
          };
          const handlers = interact(target);
          return (
            <mesh
              key={run.id}
              {...handlers}
              position={pos}
              rotation={[Math.PI / 2, 0, -angle]}
              material={materials.get(tone)}
              ref={(m) => {
                if (m && (run.state === "running" || run.state === "queued")) pulsing.current[i] = m;
                handlers.ref(m);
              }}
            >
              <capsuleGeometry args={[0.085, 0.26, 6, 14]} />
            </mesh>
          );
        })}
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
