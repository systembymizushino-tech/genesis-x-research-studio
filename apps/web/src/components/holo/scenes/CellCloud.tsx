"use client";

import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints } from "../materials";
import { Tag } from "../Overlay";
import { useHolo } from "../store";
import type { CellCloud, Target } from "../types";

const CENTER = new THREE.Vector3(0, -0.15, 0);
const SCALE = 1.25;

function cellTarget(cloud: CellCloud, i: number): Target {
  const [who, ...rest] = cloud.labels[i].split("\n");
  return { id: `cell-${cloud.ids[i]}`, kind: `Cell in ${cloud.title}`, title: who, detail: rest.join(". "), rows: rest.map((r) => r.split(": ") as [string, string]).filter((r) => r.length === 2) };
}

/** A dataset's cells in the first three principal components; each point is one cell, coloured by the chosen view. */
export function CellCloudView({ cloud }: { cloud: CellCloud }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const spin = useRef<THREE.Group>(null);
  const probe = useRef<THREE.Group>(null);
  const born = useRef(holoTime());
  const setHover = useHolo((s) => s.setHover);
  const material = useMemo(() => holoMaterial({ intensity: 0.75, base: 0.62, fresnel: 0.6, irid: 0 }), []);
  const n = cloud.points.length;
  const tmp = useMemo(() => new THREE.Object3D(), []);
  const axes = useMemo(() => ({
    rings: [0.9, 1.35].map((r) => polylineGeometry(ringPoints(r, -1.05, 120))),
    ring: pulseLineMaterial(PALETTE.beam, 0.25, 0.3),
  }), []);

  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    cloud.colors.forEach((c, i) => mesh.setColorAt(i, new THREE.Color(c)));
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [cloud]);

  useFrame((_, dt) => {
    const mesh = ref.current;
    if (spin.current) spin.current.rotation.y += dt * 0.12 * motion.scale;
    if (!mesh) return;
    const age = holoTime() - born.current;
    const e = Math.min(1, Math.max(0, (age - 0.6) / 1.4));
    const ease = 1 - Math.pow(1 - e, 3);
    if (e >= 1 && mesh.userData.settled) return;
    for (let i = 0; i < n; i++) {
      const [x, y, z] = cloud.points[i];
      const delay = (i % 97) / 97;
      const k = Math.min(1, Math.max(0, ease * 1.6 - delay * 0.6));
      tmp.position.set(x * k, y * k, z * k);
      tmp.scale.setScalar(0.019 * Math.max(k, 0.001));
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    mesh.userData.settled = e >= 1;
  });

  const hover = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined) return;
    const t = cellTarget(cloud, e.instanceId);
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
    const [x, y, z] = cloud.points[e.instanceId];
    marker.position.set(x, y, z);
    probe.current.add(marker);
    setHover(null);
    document.body.style.cursor = "";
    selectStandIn(cellTarget(cloud, e.instanceId), marker, "cell");
  };
  const out = () => {
    document.body.style.cursor = "";
    setHover(null);
  };

  return (
    <group position={CENTER}>
      {axes.rings.map((g, i) => <lineSegments key={i} geometry={g} material={axes.ring} />)}
      <group ref={spin} scale={SCALE}>
        <group ref={probe}>
          <instancedMesh ref={ref} args={[undefined, material, Math.max(n, 1)]} frustumCulled={false} onPointerMove={hover} onPointerOut={out} onClick={pick}>
            <icosahedronGeometry args={[1, 0]} />
          </instancedMesh>
        </group>
      </group>
      <Tag position={[0, 1.75, 0]} tone="live">{`${cloud.title}: ${n.toLocaleString("en-US")} cells in PC 1 to 3, coloured by ${cloud.mode}`}</Tag>
    </group>
  );
}
