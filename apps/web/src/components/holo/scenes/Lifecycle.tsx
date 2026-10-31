"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { motion, useInteract, when, words } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial, ringPoints, toneMaterial } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, GaugeMetric, LifecycleVersion } from "../types";

const STAGE_MEANING: Record<string, string> = {
  registered: "Recorded in the registry with its artifact checksum; not yet usable.",
  reproduced: "Retrained or re-run and shown to give the same results.",
  evaluated: "Has evaluation records with baselines and leakage controls; usable for research inference.",
  reviewed: "Evaluation reviewed by someone other than the owner.",
  approved_for_use: "Approved for a stated scope; the only stage usable for production inference.",
  monitored: "In use, with drift monitoring.",
  retired: "No longer used; kept for provenance.",
  superseded: "Replaced by a newer version.",
};

export const STAGES = ["registered", "reproduced", "evaluated", "reviewed", "approved_for_use", "monitored", "retired", "superseded"];
const STATION_R = 3.05;
const TILT = 0.32;

/**
 * Model lifecycle as a ring of stations (each version orbits its current station), around the
 * AGE-X validation gauge: one arc per metric, against a full-circle track, with the 9 donors.
 */
export function LifecycleScene({ versions, gauge, donors, callouts }: { versions: LifecycleVersion[]; gauge: GaugeMetric[]; donors: { id: string; heldout: boolean }[]; callouts: Callout[] }) {
  const ring = useRef<THREE.Group>(null);
  const gaugeRef = useRef<THREE.Group>(null);
  const sats = useRef<THREE.Group[]>([]);
  const interact = useInteract();

  const stationPos = useMemo(() => STAGES.map((_, i) => {
    const a = (i / STAGES.length) * Math.PI * 2 - Math.PI / 2;
    return new THREE.Vector3(Math.cos(a) * STATION_R, 0, Math.sin(a) * STATION_R);
  }), []);
  const trackGeo = useMemo(() => polylineGeometry(ringPoints(STATION_R, 0, 220)), []);
  const trackMat = useMemo(() => pulseLineMaterial(PALETTE.beam, 0.06, 0.6), []);
  const occupied = useMemo(() => new Set(versions.map((v) => v.lifecycle)), [versions]);
  const stationMats = useMemo(() => ({ on: toneMaterial("live"), off: toneMaterial("ghost") }), []);
  const satMat = useMemo(() => holoMaterial({ color: PALETTE.beamHot, intensity: 3, base: 0.8, irid: 0.4 }), []);

  const arcs = useMemo(() => gauge.map((m, i) => {
    const radius = 0.55 + i * 0.26;
    const arc = Math.PI * 2 * Math.min(1, Math.max(m.value, 0.004));
    return {
      metric: m,
      radius,
      arc,
      mat: toneMaterial(m.tone === "warn" ? "warn" : "live"),
      track: polylineGeometry(ringPoints(radius, 0, 160)),
      trackMat: pulseLineMaterial(PALETTE.quiet, 0.0, 0.35),
    };
  }), [gauge]);
  const outer = 0.55 + gauge.length * 0.26 + 0.12;
  const donorMats = useMemo(() => ({ held: holoMaterial({ color: PALETTE.amber, intensity: 2.6, base: 0.6, irid: 0.2 }), train: holoMaterial({ color: PALETTE.beam, intensity: 1.2, base: 0.25, opacity: 0.7 }) }), []);

  useFrame((_, dt) => {
    if (ring.current) ring.current.rotation.y += dt * 0.06 * motion.scale;
    if (gaugeRef.current) gaugeRef.current.rotation.z = Math.sin(holoTime() * 0.3) * 0.05 * Math.min(1, motion.scale);
    sats.current.forEach((g, i) => {
      if (g) g.rotation.y += dt * (1.1 + i * 0.2) * motion.scale;
    });
  });

  return (
    <group>
      <group rotation={[TILT, 0, 0]} position={[0, -0.6, 0]}>
        <group ref={ring}>
          <lineSegments geometry={trackGeo} material={trackMat} />
          {STAGES.map((stage, i) => {
            const here = versions.filter((v) => v.lifecycle === stage);
            const on = occupied.has(stage);
            return (
              <group key={stage} position={stationPos[i]}>
                <mesh
                  material={on ? stationMats.on : stationMats.off}
                  {...interact({
                    id: stage,
                    title: words(stage),
                    kind: "Lifecycle stage",
                    detail: on ? `${here.length} model version${here.length === 1 ? "" : "s"} here` : "No model version at this stage",
                    body: STAGE_MEANING[stage],
                    rows: [["Versions here", here.map((v) => v.label).join(", ") || "none"]],
                  })}
                >
                  <octahedronGeometry args={[on ? 0.2 : 0.14, 0]} />
                </mesh>
                <Tag position={[0, 0.42, 0]} tone={on ? "live" : "ghost"}>{words(stage)}</Tag>
                {here.map((v, k) => (
                  <group key={v.id} ref={(g) => { if (g) sats.current[i * 10 + k] = g; }} rotation={[0, (k / Math.max(here.length, 1)) * Math.PI * 2, 0]}>
                    <mesh
                      position={[0.42, 0.05, 0]}
                      material={satMat}
                      {...interact({
                        id: v.id,
                        title: v.label,
                        kind: "Model version",
                        detail: `Lifecycle: ${words(v.lifecycle)}`,
                        href: `/models#${v.id}`,
                        rows: [
                          ["Lifecycle", words(v.lifecycle)],
                          ["Validation", v.validation ?? "—"],
                          ["Artifact", v.artifact ?? "—"],
                          ["Created", when(v.created)],
                          ["Version ID", v.id],
                        ],
                        body: v.limitations?.length ? `Limitations: ${v.limitations.slice(0, 3).join(" ")}` : undefined,
                        actions: [{ kind: "evaluations", id: v.id, label: "Show evaluation records" }],
                      })}
                    >
                      <sphereGeometry args={[0.07, 12, 10]} />
                    </mesh>
                  </group>
                ))}
              </group>
            );
          })}
        </group>
      </group>
      {gauge.length ? (
        <group ref={gaugeRef} position={[0, 0.9, 0]}>
          {arcs.map(({ metric, radius, arc, mat, track, trackMat: tm }) => (
            <group key={metric.id}>
              <group rotation={[Math.PI / 2, 0, 0]}>
                <lineSegments geometry={track} material={tm} />
              </group>
              {/* Arc runs clockwise from twelve o'clock, like a gauge. */}
              <mesh
                rotation={[0, 0, Math.PI / 2 - arc]}
                material={mat}
                {...interact({ id: metric.id, title: metric.label, kind: "AGE-X validation measure", detail: `${Math.round(metric.value * 100)}%`, rows: [["Value", `${(metric.value * 100).toFixed(1)}%`]], body: metric.explain })}
              >
                <torusGeometry args={[radius, 0.035, 8, Math.max(12, Math.round(120 * metric.value)), arc]} />
              </mesh>
            </group>
          ))}
          {donors.map((d, i) => {
            const a = (i / donors.length) * Math.PI * 2 + Math.PI / 2;
            return (
              <mesh key={d.id} position={[Math.cos(a) * outer, Math.sin(a) * outer, 0]} material={d.heldout ? donorMats.held : donorMats.train} {...interact({
                  id: d.id,
                  title: `Donor ${d.id}`,
                  kind: "Mouse (donor)",
                  detail: d.heldout ? "Held out in the single-split evaluation" : "Training donor in the single-split evaluation",
                  rows: [["Role in the single split", d.heldout ? "held out for testing" : "training"]],
                  body: "Every cell from one donor stays on one side of a split, so the model is always tested on mice it has never seen.",
                })}>
                <sphereGeometry args={[d.heldout ? 0.085 : 0.06, 12, 10]} />
              </mesh>
            );
          })}
        </group>
      ) : null}
      <Callouts items={callouts} />
    </group>
  );
}
