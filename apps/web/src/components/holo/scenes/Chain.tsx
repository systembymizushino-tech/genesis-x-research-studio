"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract, when } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial } from "../materials";
import { Callouts } from "../Overlay";
import type { AuditEntry, Callout } from "../types";

const MAX_LINKS = 180;

/** The hash-chained audit log as a chain of links; links after a broken hash turn red. Pending approvals hover above as beacons. */
export function ChainScene({ events, firstInvalid, pending, callouts, recent = [] }: { events: number; firstInvalid: number | null; pending: number; callouts: Callout[]; recent?: AuditEntry[] }) {
  const group = useRef<THREE.Group>(null);
  const beacons = useRef<THREE.Group>(null);
  const interact = useInteract();
  const count = Math.min(events, MAX_LINKS);
  const offset = events - count; // when the log is long, show its newest links

  const links = useMemo(() => {
    const out: { seq: number; pos: THREE.Vector3; rot: THREE.Euler; broken: boolean }[] = [];
    const n = Math.max(count, 1);
    for (let i = 0; i < count; i++) {
      const t = n === 1 ? 0.5 : i / (n - 1);
      const angle = t * Math.PI * 2 * Math.max(1.2, n / 22);
      const radius = 1.15 + 0.35 * Math.sin(t * Math.PI);
      const pos = new THREE.Vector3(Math.cos(angle) * radius, -2.2 + t * 4.8, Math.sin(angle) * radius);
      const seq = offset + i + 1;
      out.push({ seq, pos, rot: new THREE.Euler(i % 2 ? Math.PI / 2 : 0, -angle, 0.5), broken: firstInvalid !== null && seq >= firstInvalid });
    }
    return out;
  }, [count, offset, firstInvalid]);

  const mats = useMemo(() => ({
    ok: holoMaterial({ color: PALETTE.beam, intensity: 2.0, base: 0.3, fresnel: 1.3 }),
    head: holoMaterial({ color: PALETTE.beamHot, intensity: 3.2, base: 0.8, irid: 0.3 }),
    broken: holoMaterial({ color: PALETTE.fault, intensity: 2.4, base: 0.4, irid: 0.1 }),
    beacon: holoMaterial({ color: PALETTE.amber, intensity: 2.8, base: 0.6, irid: 0.2 }),
  }), []);
  const thread = useMemo(() => polylineGeometry(links.map((l) => l.pos)), [links]);
  const threadMat = useMemo(() => pulseLineMaterial(firstInvalid === null ? PALETTE.beam : PALETTE.fault, 0.35, 0.5), [firstInvalid]);

  useFrame((_, dt) => {
    if (group.current) group.current.rotation.y += dt * 0.1 * motion.scale;
    if (beacons.current) {
      beacons.current.rotation.y -= dt * 0.5 * motion.scale;
      beacons.current.position.y = 3.15 + Math.sin(holoTime() * 1.4) * 0.08 * Math.min(1, motion.scale);
    }
  });

  return (
    <group>
      <group ref={group}>
        {links.length > 1 ? <lineSegments geometry={thread} material={threadMat} /> : null}
        {links.map((l, i) => (
          <mesh
            key={l.seq}
            position={l.pos}
            rotation={l.rot}
            material={l.broken ? mats.broken : i === links.length - 1 ? mats.head : mats.ok}
            {...(() => {
              const e = recent.find((r) => r.seq === l.seq);
              return interact({
                id: `seq-${l.seq}`,
                title: e ? `${l.seq}: ${e.operation}` : `Audit event ${l.seq}`,
                kind: "Audit event",
                detail: l.broken ? "Hash does not match the chain from here on" : e ? `${e.actor}, ${e.outcome}` : "Hash matches the previous event",
                rows: e
                  ? [
                      ["Operation", e.operation],
                      ["Actor", e.actor],
                      ["Outcome", e.outcome],
                      ["Object", e.object],
                      ["When", when(e.created)],
                      ["Hash link", l.broken ? "broken" : "intact"],
                    ]
                  : [["Hash link", l.broken ? "broken" : "intact"]],
                body: "Each event stores a hash of its content and of the event before it, so editing history breaks every later link.",
              });
            })()}
          >
            <torusGeometry args={[0.17, 0.036, 10, 32]} />
          </mesh>
        ))}
      </group>
      <group ref={beacons} position={[0, 3.15, 0]}>
        {Array.from({ length: Math.min(pending, 12) }, (_, i) => {
          const a = (i / Math.min(pending, 12)) * Math.PI * 2;
          return (
            <mesh key={i} position={[Math.cos(a) * 0.9, 0, Math.sin(a) * 0.9]} material={mats.beacon} {...interact({ id: `approval-${i}`, title: "Approval waiting", detail: "Decide it in the list below", href: "/governance#approvals" })}>
              <octahedronGeometry args={[0.14, 0]} />
            </mesh>
          );
        })}
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
