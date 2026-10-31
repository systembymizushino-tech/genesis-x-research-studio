"use client";

import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, type Target, useInteract, words } from "../interact";
import { holoMaterial, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, segmentsGeometry, toneMaterial, toneOf } from "../materials";
import { Callouts, Tag } from "../Overlay";
import { useHolo } from "../store";
import type { Callout, CoreNode, Tone } from "../types";

const PAIRS = 132;
const HELIX_BOTTOM = -2.3;
const HELIX_TOP = 2.9;
const HELIX_RADIUS = 0.82;
const TURNS = 3.4;

/** The platform's genome: a double helix carrying every service and domain as an organelle in orbit. */
export function CoreScene({ nodes, callouts, labels }: { nodes: CoreNode[]; callouts: Callout[]; labels: boolean }) {
  const helix = useRef<THREE.Group>(null);
  const orbit = useRef<THREE.Group>(null);
  const strandRef = useRef<THREE.InstancedMesh>(null);
  const rungRef = useRef<THREE.InstancedMesh>(null);

  const strandMat = useMemo(() => holoMaterial({ intensity: 1.45, base: 0.2, fresnel: 1.6 }), []);
  const rungMat = useMemo(() => holoMaterial({ intensity: 1.0, base: 0.2, opacity: 0.5 }), []);
  const axisMat = useMemo(() => pulseLineMaterial(PALETTE.beamHot, 0.25, 0.7), []);
  const axisGeo = useMemo(() => polylineGeometry([new THREE.Vector3(0, HELIX_BOTTOM - 0.4, 0), new THREE.Vector3(0, HELIX_TOP + 0.4, 0)]), []);

  useEffect(() => {
    const strands = strandRef.current;
    const rungs = rungRef.current;
    if (!strands || !rungs) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    const a = new THREE.Vector3();
    const b = new THREE.Vector3();
    const cyan = new THREE.Color(PALETTE.beam);
    const violet = new THREE.Color(PALETTE.violet);
    const rose = new THREE.Color(PALETTE.rose);
    for (let i = 0; i < PAIRS; i++) {
      const t = i / (PAIRS - 1);
      const y = HELIX_BOTTOM + t * (HELIX_TOP - HELIX_BOTTOM);
      const angle = t * TURNS * Math.PI * 2;
      a.set(Math.cos(angle) * HELIX_RADIUS, y, Math.sin(angle) * HELIX_RADIUS);
      b.set(Math.cos(angle + Math.PI) * HELIX_RADIUS, y, Math.sin(angle + Math.PI) * HELIX_RADIUS);
      const s = 0.85 + 0.3 * Math.sin(t * 40);
      strands.setMatrixAt(i * 2, m.compose(a, q.identity(), new THREE.Vector3(s, s, s)));
      strands.setMatrixAt(i * 2 + 1, m.compose(b, q.identity(), new THREE.Vector3(s, s, s)));
      strands.setColorAt(i * 2, cyan);
      strands.setColorAt(i * 2 + 1, violet);
      const mid = a.clone().add(b).multiplyScalar(0.5);
      const dir = b.clone().sub(a);
      q.setFromUnitVectors(up, dir.clone().normalize());
      rungs.setMatrixAt(i, m.compose(mid, q, new THREE.Vector3(1, dir.length(), 1)));
      rungs.setColorAt(i, i % 3 === 0 ? rose : cyan);
    }
    strands.instanceMatrix.needsUpdate = true;
    rungs.instanceMatrix.needsUpdate = true;
    if (strands.instanceColor) strands.instanceColor.needsUpdate = true;
    if (rungs.instanceColor) rungs.instanceColor.needsUpdate = true;
  }, []);

  const placed = useMemo(() => {
    const services = nodes.filter((n) => n.kind === "service");
    const domains = nodes.filter((n) => n.kind === "domain");
    const out: { node: CoreNode; pos: THREE.Vector3; tone: Tone; size: number }[] = [];
    services.forEach((node, i) => {
      const t = (i / services.length) * Math.PI * 2;
      out.push({ node, pos: new THREE.Vector3(Math.cos(t) * 2.0, 0.35 + Math.sin(t * 2) * 0.12, Math.sin(t) * 2.0), tone: toneOf(node.status), size: 0.13 });
    });
    // Domains on a flattened Fibonacci shell around the helix.
    const golden = Math.PI * (3 - Math.sqrt(5));
    domains.forEach((node, i) => {
      const y = 1 - ((i + 0.5) / domains.length) * 2;
      const r = Math.sqrt(1 - y * y);
      const t = i * golden;
      out.push({ node, pos: new THREE.Vector3(Math.cos(t) * r * 3.25, 0.3 + y * 2.35, Math.sin(t) * r * 3.25), tone: toneOf(node.status), size: 0.17 });
    });
    return out;
  }, [nodes]);

  const materials = useMemo(() => {
    const cache = new Map<Tone, THREE.ShaderMaterial>();
    for (const p of placed) if (!cache.has(p.tone)) cache.set(p.tone, toneMaterial(p.tone));
    return cache;
  }, [placed]);
  const coreMat = useMemo(() => holoMaterial({ color: PALETTE.beamHot, intensity: 3.2, base: 0.9, irid: 0 }), []);

  const links = useMemo(() => {
    const working = placed.filter((p) => p.tone === "live" || p.tone === "valid" || p.tone === "warn");
    return segmentsGeometry(working.map((p) => [p.pos, new THREE.Vector3(0, p.pos.y, 0)]), 12);
  }, [placed]);
  const linkMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.35, 0.55), []);
  const orbitGeo = useMemo(() => polylineGeometry(ringPoints(2.0, 0.35, 180)), []);
  const orbitMat = useMemo(() => pulseLineMaterial(PALETTE.violet, 0.05, 0.45), []);

  const highlight = useHolo((s) => s.highlight);
  const interact = useInteract();
  const nodeRefs = useRef(new Map<string, THREE.Object3D>());

  useFrame((_, dt) => {
    if (helix.current) helix.current.rotation.y += dt * 0.32 * motion.scale;
    if (orbit.current) orbit.current.rotation.y -= dt * 0.045 * motion.scale;
    nodeRefs.current.forEach((obj, id) => {
      const target = id === highlight ? 1.8 : 1;
      const s = THREE.MathUtils.damp(obj.scale.x, target, 8, dt);
      obj.scale.setScalar(s);
      obj.rotation.y += dt * 0.6 * motion.scale;
      obj.rotation.x += dt * 0.25 * motion.scale;
    });
  });

  return (
    <group>
      <group ref={helix}>
        <instancedMesh ref={strandRef} args={[undefined, strandMat, PAIRS * 2]} frustumCulled={false}>
          <sphereGeometry args={[0.07, 14, 10]} />
        </instancedMesh>
        <instancedMesh ref={rungRef} args={[undefined, rungMat, PAIRS]} frustumCulled={false}>
          <cylinderGeometry args={[0.012, 0.012, 1, 6, 1, true]} />
        </instancedMesh>
      </group>
      <lineSegments geometry={axisGeo} material={axisMat} />
      <group ref={orbit}>
        <lineSegments geometry={orbitGeo} material={orbitMat} />
        <lineSegments geometry={links} material={linkMat} />
        {placed.map(({ node, pos, tone, size }) => {
          const detail = `${node.kind === "service" ? "Foundation service" : `Domain ${node.id}`}: ${words(node.status)}`;
          const target: Target = {
            id: node.id,
            title: node.kind === "domain" ? `${node.id}  ${node.name}` : node.name,
            kind: node.kind === "service" ? "Foundation service" : "Scientific domain",
            detail,
            href: node.href,
            rows: [
              ["Status", words(node.status)],
              ["Code", node.location ?? "none yet"],
              ...(node.api ? ([["API", `/api/v1/${node.api}`]] as [string, string][]) : []),
              ...(node.layer ? ([["Layer", node.layer]] as [string, string][]) : []),
              ...(node.related ? ([["Related module", node.related]] as [string, string][]) : []),
            ],
            body: [
              node.implemented?.length ? `Implemented: ${node.implemented.join(", ")}.` : "",
              node.gaps?.length ? `Gaps: ${node.gaps.join(", ")}.` : "",
              node.status === "planned" ? "Planned: its API namespace answers 501 until it ships." : "",
            ].filter(Boolean).join(" ") || undefined,
          };
          const handlers = interact(target);
          return (
            <group key={node.id} position={pos}>
              <mesh
                {...handlers}
                ref={(obj) => {
                  if (obj) nodeRefs.current.set(node.id, obj);
                  else nodeRefs.current.delete(node.id);
                  handlers.ref(obj);
                }}
                material={materials.get(tone)}
              >
                <icosahedronGeometry args={[size, tone === "ghost" || tone === "quiet" ? 0 : 1]} />
              </mesh>
              {tone === "live" || tone === "valid" ? (
                <mesh material={coreMat}>
                  <sphereGeometry args={[size * 0.38, 10, 8]} />
                </mesh>
              ) : null}
              {node.id === highlight ? (
                <Tag position={[0, size + 0.26, 0]} tone={tone}>
                  {node.kind === "domain" ? `${node.id} ${node.name}` : node.name}
                </Tag>
              ) : labels && node.kind === "domain" ? (
                <Tag position={[0, size + 0.2, 0]} tone={tone}>
                  {node.id}
                </Tag>
              ) : null}
            </group>
          );
        })}
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
