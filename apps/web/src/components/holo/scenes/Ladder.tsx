"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract, when, words } from "../interact";
import { holoMaterial, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, segmentsGeometry, toneMaterial, toneOf } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, LadderClaim, Tone } from "../types";

export const LEVELS = [
  { id: "E0", name: "proposed" },
  { id: "E1", name: "computationally supported" },
  { id: "E2", name: "independently corroborated" },
  { id: "E3", name: "experimentally supported" },
  { id: "E4", name: "replicated in context" },
  { id: "E5", name: "translation evidence" },
];

const LEVEL_RULES: Record<string, string> = {
  E0: "A stated claim with no supporting evidence yet.",
  E1: "At least one supporting analysis, model output, dataset or publication.",
  E2: "Support from at least two independent sources. Promotion needs a reviewer.",
  E3: "At least one supporting experimental observation.",
  E4: "Experimental support replicated in at least two independent contexts.",
  E5: "Clinical evidence plus an approved translational review.",
};

function level(i: number) {
  return { y: -2.15 + i * 0.95, r: 3.0 - i * 0.4 };
}

/** Evidence maturity as a narrowing tower of rings; each claim orbits the ring of its current level. */
export function LadderScene({ claims, callouts }: { claims: LadderClaim[]; callouts: Callout[] }) {
  const rings = useRef<(THREE.Group | null)[]>([]);
  const interact = useInteract();
  const ringMats = useMemo(() => LEVELS.map((_, i) => pulseLineMaterial(i < 2 ? PALETTE.beam : i < 4 ? PALETTE.violet : PALETTE.rose, 0.04 + i * 0.015, 0.85)), []);
  const ringGeos = useMemo(() => LEVELS.map((_, i) => polylineGeometry(ringPoints(level(i).r, 0, 200))), []);
  const discMat = useMemo(() => holoMaterial({ color: PALETTE.beam, intensity: 0.6, base: 0.05, opacity: 0.35, fresnel: 3 }), []);
  const struts = useMemo(() => {
    const pairs: [THREE.Vector3, THREE.Vector3][] = [];
    for (let k = 0; k < 4; k++) {
      const a = (k / 4) * Math.PI * 2 + Math.PI / 4;
      for (let i = 0; i < LEVELS.length - 1; i++) {
        const lo = level(i);
        const hi = level(i + 1);
        pairs.push([new THREE.Vector3(Math.cos(a) * lo.r, lo.y, Math.sin(a) * lo.r), new THREE.Vector3(Math.cos(a) * hi.r, hi.y, Math.sin(a) * hi.r)]);
      }
    }
    return segmentsGeometry(pairs, 10);
  }, []);
  const strutMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.3, 0.45), []);

  const byLevel = useMemo(() => {
    const groups = LEVELS.map(() => [] as { claim: LadderClaim; tone: Tone }[]);
    for (const claim of claims) {
      const i = Math.max(0, LEVELS.findIndex((l) => l.id === claim.maturity));
      groups[i].push({ claim, tone: toneOf(claim.status) });
    }
    return groups;
  }, [claims]);
  const materials = useMemo(() => {
    const cache = new Map<Tone, THREE.ShaderMaterial>();
    byLevel.flat().forEach(({ tone }) => {
      if (!cache.has(tone)) cache.set(tone, toneMaterial(tone === "ghost" ? "live" : tone));
    });
    return cache;
  }, [byLevel]);

  useFrame((_, dt) => {
    rings.current.forEach((g, i) => {
      if (g) g.rotation.y += dt * (0.08 + i * 0.05) * (i % 2 ? -1 : 1) * motion.scale;
    });
  });

  return (
    <group>
      <lineSegments geometry={struts} material={strutMat} />
      {LEVELS.map((l, i) => {
        const { y, r } = level(i);
        const golden = Math.PI * (3 - Math.sqrt(5));
        return (
          <group key={l.id} position={[0, y, 0]}>
            <mesh
              rotation={[-Math.PI / 2, 0, 0]}
              material={discMat}
              {...interact({
                id: `level-${l.id}`,
                title: `${l.id}: ${l.name}`,
                kind: "Evidence level",
                detail: `${byLevel[i].length} claim${byLevel[i].length === 1 ? "" : "s"} at this level`,
                body: LEVEL_RULES[l.id],
                rows: [["Claims here", String(byLevel[i].length)]],
              })}
            >
              <ringGeometry args={[r * 0.82, r, 96, 1]} />
            </mesh>
            <Tag position={[r + 0.15, 0.12, 0]} tone={i < 2 ? "live" : "ghost"}>{`${l.id} ${l.name}`}</Tag>
            <group ref={(g) => { rings.current[i] = g; }}>
              <lineSegments geometry={ringGeos[i]} material={ringMats[i]} />
              {byLevel[i].map(({ claim, tone }, k) => {
                const a = k * golden;
                return (
                  <mesh
                    key={claim.id}
                    position={[Math.cos(a) * r, 0, Math.sin(a) * r]}
                    material={materials.get(tone)}
                    {...interact({
                      id: claim.id,
                      title: `${claim.maturity}: ${words(claim.status)}`,
                      kind: "Claim",
                      detail: claim.statement.length > 120 ? `${claim.statement.slice(0, 117)}...` : claim.statement,
                      href: `/evidence#${claim.id}`,
                      body: claim.statement,
                      rows: [
                        ["Maturity", `${claim.maturity} (${LEVELS.find((l) => l.id === claim.maturity)?.name ?? "?"})`],
                        ["Status", words(claim.status)],
                        ...(claim.claimType ? ([["Type", claim.claimType.replaceAll("_", " ")]] as [string, string][]) : []),
                        ["Recorded by", claim.createdBy ?? "—"],
                        ["Recorded", when(claim.created)],
                      ],
                    })}
                  >
                    <octahedronGeometry args={[0.13, 0]} />
                  </mesh>
                );
              })}
            </group>
          </group>
        );
      })}
      <Callouts items={callouts} />
    </group>
  );
}
