"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { formatBytes } from "@/lib/format";

import { motion, useInteract } from "../interact";
import type { TargetAction } from "../types";
import { holoMaterial, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, toneMaterial } from "../materials";
import { Callouts } from "../Overlay";
import type { Callout, CellCloud, VaultDataset } from "../types";
import { CellCloudView } from "./CellCloud";

const FLOOR = -2.45;

/** Registered datasets as light columns: height grows with size on a log scale; colour shows whether commercial use is allowed. */
export function VaultScene({ datasets, callouts, cloud = null }: { datasets: VaultDataset[]; callouts: Callout[]; cloud?: CellCloud | null }) {
  const group = useRef<THREE.Group>(null);
  const interact = useInteract();
  const slots = Math.max(datasets.length, 12);
  const rings = slots > 20 ? 2 : 1;
  const placed = useMemo(() => {
    const out: { d: VaultDataset | null; pos: THREE.Vector3; h: number }[] = [];
    for (let i = 0; i < slots; i++) {
      const ringIndex = rings === 2 && i % 2 ? 1 : 0;
      const perRing = Math.ceil(slots / rings);
      const k = rings === 2 ? Math.floor(i / 2) : i;
      const a = (k / perRing) * Math.PI * 2;
      const r = ringIndex ? 3.2 : 2.3;
      const d = datasets[i] ?? null;
      const h = d ? 0.3 + Math.max(0, Math.log10(Math.max(d.bytes, 1e3) / 1e3)) * 0.42 : 0.2;
      out.push({ d, pos: new THREE.Vector3(Math.cos(a) * r, FLOOR + h / 2, Math.sin(a) * r), h });
    }
    return out;
  }, [datasets, slots, rings]);

  const mats = useMemo(() => ({
    commercial: holoMaterial({ color: PALETTE.beam, intensity: 1.25, base: 0.1, fresnel: 1.8 }),
    research: holoMaterial({ color: PALETTE.violet, intensity: 1.35, base: 0.12, fresnel: 1.8 }),
    empty: toneMaterial("ghost"),
    cap: holoMaterial({ color: PALETTE.beamHot, intensity: 3, base: 0.9, irid: 0 }),
  }), []);
  const floorGeos = useMemo(() => [polylineGeometry(ringPoints(2.3, FLOOR, 180)), polylineGeometry(ringPoints(3.2, FLOOR, 180)), polylineGeometry(ringPoints(1.2, FLOOR, 120))], []);
  const floorMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.05, 0.5), []);
  const coreMat = useMemo(() => holoMaterial({ color: PALETTE.beam, intensity: 1.2, base: 0.1, opacity: 0.5, fresnel: 2.5 }), []);

  useFrame((_, dt) => {
    if (group.current) group.current.rotation.y += dt * 0.07 * motion.scale;
  });

  return (
    <group>
      <group ref={group}>
        {floorGeos.map((g, i) => (
          <lineSegments key={i} geometry={g} material={floorMat} />
        ))}
        {cloud ? null : (
          <mesh position={[0, FLOOR + 0.7, 0]} material={coreMat}>
            <icosahedronGeometry args={[0.32, 1]} />
          </mesh>
        )}
        {placed.map(({ d, pos, h }, i) =>
          d ? (
            <group key={d.id} position={pos}>
              <mesh
                material={d.commercial ? mats.commercial : mats.research}
                {...interact({
                  id: d.id,
                  title: d.name,
                  kind: "Dataset",
                  detail: `${formatBytes(d.bytes)}, ${d.versions} version${d.versions === 1 ? "" : "s"}, ${d.license}`,
                  href: `/datasets#${d.id}`,
                  body: d.description ?? undefined,
                  rows: [
                    ["License", d.license],
                    ["Permitted uses", d.uses?.join(", ") || "—"],
                    ["Size on disk", formatBytes(d.bytes)],
                    ["Versions", String(d.versions)],
                    ...(d.versionLabel ? ([["Latest version", d.versionLabel]] as [string, string][]) : []),
                    ...(d.sha ? ([["SHA-256", `${d.sha.slice(0, 16)}…`]] as [string, string][]) : []),
                    ...(d.qc ? ([["Quality check", d.qc.replaceAll("_", " ")]] as [string, string][]) : []),
                    ...(d.uri ? ([["Location", d.uri]] as [string, string][]) : []),
                  ],
                  actions: d.versionId
                    ? ([
                        { kind: "verify", id: d.versionId, label: "Verify checksum" },
                        // The quality check reads single-cell AnnData files only.
                        ...(d.uri?.endsWith(".h5ad") ? [{ kind: "qc", id: d.versionId, label: "Run quality check" } as const] : []),
                      ] satisfies TargetAction[])
                    : undefined,
                })}
              >
                <cylinderGeometry args={[0.12, 0.12, h, 6, Math.max(2, Math.round(h * 6))]} />
              </mesh>
              <mesh position={[0, h / 2 + 0.04, 0]} material={mats.cap}>
                <cylinderGeometry args={[0.13, 0.13, 0.02, 6]} />
              </mesh>
            </group>
          ) : (
            <mesh key={`slot-${i}`} position={pos} material={mats.empty}>
              <cylinderGeometry args={[0.12, 0.12, h, 6, 1]} />
            </mesh>
          ),
        )}
      </group>
      {cloud ? <CellCloudView cloud={cloud} /> : null}
      <Callouts items={callouts} />
    </group>
  );
}
