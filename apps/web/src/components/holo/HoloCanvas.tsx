"use client";

import { AdaptiveDpr, PerformanceMonitor } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Bloom, ChromaticAberration, EffectComposer, Noise, Vignette } from "@react-three/postprocessing";
import { BlendFunction } from "postprocessing";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

import { Emitter, emitterPulse } from "./Emitter";
import { motion } from "./interact";
import { shared } from "./materials";
import { HoverTip } from "./Overlay";
import { ChainScene } from "./scenes/Chain";
import { CoreScene } from "./scenes/Core";
import { LadderScene } from "./scenes/Ladder";
import { LifecycleScene } from "./scenes/Lifecycle";
import { NoSignalScene } from "./scenes/NoSignal";
import { PipelineScene } from "./scenes/Pipeline";
import { VaultScene } from "./scenes/Vault";
import { type Quality, useHolo } from "./store";
import type { SceneSpec } from "./types";

const DUST: Record<Quality, number> = { ultra: 42000, high: 18000, eco: 6000 };
const DPR: Record<Quality, [number, number]> = { ultra: [1, 2], high: [1, 1.5], eco: [1, 1] };
const REVEAL_SECONDS = 1.7;

function Scene({ spec }: { spec: SceneSpec }) {
  switch (spec.scene) {
    case "core":
      return <CoreScene nodes={spec.nodes} callouts={spec.callouts} labels={spec.labels} />;
    case "pipeline":
      return <PipelineScene runs={spec.runs} definitions={spec.definitions} callouts={spec.callouts} />;
    case "ladder":
      return <LadderScene claims={spec.claims} callouts={spec.callouts} />;
    case "lifecycle":
      return <LifecycleScene versions={spec.versions} gauge={spec.gauge} donors={spec.donors} callouts={spec.callouts} />;
    case "vault":
      return <VaultScene datasets={spec.datasets} callouts={spec.callouts} />;
    case "chain":
      return <ChainScene events={spec.events} firstInvalid={spec.firstInvalid} pending={spec.pending} callouts={spec.callouts} />;
    case "nosignal":
      return <NoSignalScene callouts={spec.callouts} />;
  }
}

/** Advances shared uniforms, plays the projection reveal on every scene change, and eases the camera after the pointer. */
function Director({ specKey, reduced }: { specKey: string; reduced: boolean }) {
  const reveal = useRef(1);
  const { camera, gl } = useThree();
  const pointer = useRef(new THREE.Vector2());

  useEffect(() => {
    reveal.current = reduced ? 1 : 0;
    emitterPulse.value = reduced ? 0 : 1;
  }, [specKey, reduced]);

  useEffect(() => {
    const onMove = (e: PointerEvent) => pointer.current.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  useFrame((state, dt) => {
    shared.uTime.value = state.clock.elapsedTime;
    shared.uPixelRatio.value = gl.getPixelRatio();
    if (reveal.current < 1) reveal.current = Math.min(1, reveal.current + dt / REVEAL_SECONDS);
    // Ease-out so the scan slows as it reaches the top of the specimen.
    shared.uReveal.value = 1 - Math.pow(1 - reveal.current, 3);
    const k = reduced ? 0 : 1;
    const tx = pointer.current.x * 0.9 * k;
    const ty = 0.7 + pointer.current.y * 0.45 * k;
    camera.position.x = THREE.MathUtils.damp(camera.position.x, tx, 2.5, dt);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, ty, 2.5, dt);
    camera.lookAt(0, 0.15, 0);
  });
  return null;
}

/**
 * Places the specimen in the right-hand part of the screen on wide layouts, leaving the left for the
 * page title, and centres it behind the title on narrow ones.
 */
function Stage({ children }: { children: React.ReactNode }) {
  const { size, viewport } = useThree();
  // Phones: small, in the top half of the screen, above the title.
  let x = 0;
  let y = 1.6;
  let scale = 0.55;
  if (size.width >= 1100) {
    const region = viewport.width * 0.56;
    scale = Math.min(1, region / 7.6);
    x = viewport.width / 2 - region / 2;
    y = 0;
  } else if (size.width >= 760) {
    x = viewport.width * 0.27;
    y = 0.15;
    scale = 0.72;
  }
  return (
    <group position={[x, y, 0]} scale={scale}>
      {children}
    </group>
  );
}

function Effects({ quality }: { quality: Quality }) {
  if (quality === "eco") return null;
  if (quality === "high") {
    return (
      <EffectComposer multisampling={0}>
        <Bloom mipmapBlur intensity={1.05} luminanceThreshold={0.22} luminanceSmoothing={0.3} radius={0.7} />
        <Vignette offset={0.28} darkness={0.72} />
      </EffectComposer>
    );
  }
  return (
    <EffectComposer multisampling={4}>
      <Bloom mipmapBlur intensity={1.35} luminanceThreshold={0.16} luminanceSmoothing={0.28} radius={0.82} levels={8} />
      <ChromaticAberration offset={new THREE.Vector2(0.0011, 0.0007)} radialModulation modulationOffset={0.35} />
      <Noise premultiply blendFunction={BlendFunction.SCREEN} opacity={0.18} />
      <Vignette offset={0.26} darkness={0.78} />
    </EffectComposer>
  );
}

export default function HoloCanvas() {
  const spec = useHolo((s) => s.spec);
  const specKey = useHolo((s) => s.specKey);
  const quality = useHolo((s) => s.quality);
  const setWebgl = useHolo((s) => s.setWebgl);
  const [reduced, setReduced] = useState(false);
  const [dprCap, setDprCap] = useState(1);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => {
      setReduced(media.matches);
      motion.scale = media.matches ? 0 : 1;
      shared.uGlitch.value = media.matches ? 0 : 1;
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  const [lo, hi] = DPR[quality];
  return (
    <Canvas
      dpr={[lo, Math.max(lo, hi * dprCap)]}
      flat
      gl={{ antialias: quality !== "ultra", alpha: true, powerPreference: "high-performance" }}
      camera={{ position: [0, 0.7, 11.5], fov: 40, near: 0.1, far: 80 }}
      onCreated={({ gl }) => {
        gl.setClearColor(0x000000, 0);
        setWebgl("ok");
      }}
      aria-hidden
    >
      <PerformanceMonitor onDecline={() => setDprCap(0.75)} onIncline={() => setDprCap(1)} flipflops={3} onFallback={() => setDprCap(0.6)} />
      <AdaptiveDpr pixelated={false} />
      <Director specKey={specKey} reduced={reduced} />
      <Stage>
        <Emitter key={quality} dust={DUST[quality]} />
        {spec ? <Scene key={specKey} spec={spec} /> : null}
      </Stage>
      <HoverTip />
      <Effects quality={quality} />
    </Canvas>
  );
}
