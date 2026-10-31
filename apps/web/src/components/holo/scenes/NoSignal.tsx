"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion } from "../interact";
import { PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Callouts } from "../Overlay";
import type { Callout } from "../types";

/** Shown when the API cannot be reached: the projection has no source, so only broken rings remain. */
export function NoSignalScene({ callouts }: { callouts: Callout[] }) {
  const group = useRef<THREE.Group>(null);
  const arcs = useMemo(
    () =>
      [0, 1, 2, 3, 4].map((i) => ({
        geo: polylineGeometry(ringPoints(0.9 + i * 0.42, 0, 60, Math.PI * (0.55 + (i % 3) * 0.2), i * 1.3)),
        mat: pulseLineMaterial(i % 2 ? PALETTE.fault : PALETTE.quiet, 0.2 + i * 0.05, 0.8),
        tilt: (i - 2) * 0.25,
      })),
    [],
  );
  useFrame((state, dt) => {
    if (!group.current) return;
    group.current.rotation.y += dt * 0.2 * motion.scale;
    group.current.position.x = Math.random() < 0.04 * motion.scale ? (Math.random() - 0.5) * 0.08 : 0;
    group.current.visible = Math.sin(state.clock.elapsedTime * 13) > -0.92;
  });
  return (
    <group>
      <group ref={group} position={[0, 0.4, 0]}>
        {arcs.map((a, i) => (
          <group key={i} rotation={[Math.PI / 2 + a.tilt, 0, 0]}>
            <lineSegments geometry={a.geo} material={a.mat} />
          </group>
        ))}
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
