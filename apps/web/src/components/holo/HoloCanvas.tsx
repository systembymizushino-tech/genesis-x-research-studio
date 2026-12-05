"use client";

import { AdaptiveDpr, PerformanceMonitor } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Bloom, ChromaticAberration, EffectComposer, Glitch, GodRays, Noise, Scanline, ShockWave, ToneMapping, Vignette } from "@react-three/postprocessing";
import { BlendFunction, type GlitchEffect, GlitchMode, type ShockWaveEffect, ToneMappingMode } from "postprocessing";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

import { sound } from "./audio";
import { Bokeh, Floor, Reticle, Streak, Sun } from "./Cinema";
import { Capture, ExploreControls } from "./Controls";
import { Emitter, EMITTER_Y, emitterPulse } from "./Emitter";
import { motion } from "./interact";
import { shared } from "./materials";
import { CausalScene } from "./scenes/Causal";
import { ChainScene } from "./scenes/Chain";
import { CoreScene } from "./scenes/Core";
import { DogmaScene } from "./scenes/Dogma";
import { ExperimentsScene } from "./scenes/Experiments";
import { GenomeScene } from "./scenes/Genome";
import { GraphScene } from "./scenes/Graph";
import { LabScene } from "./scenes/Lab";
import { LadderScene } from "./scenes/Ladder";
import { LifecycleScene } from "./scenes/Lifecycle";
import { NoSignalScene } from "./scenes/NoSignal";
import { PipelineScene } from "./scenes/Pipeline";
import { AtlasScene } from "./scenes/Atlas";
import { FrontierScene } from "./scenes/Frontier";
import { NetworkScene } from "./scenes/Network";
import { PortfolioScene } from "./scenes/Portfolio";
import { QuantumScene } from "./scenes/Quantum";
import { ReadinessScene } from "./scenes/Readiness";
import { VaultScene } from "./scenes/Vault";
import { type Quality, useHolo } from "./store";
import { Swarm } from "./Swarm";
import type { SceneName, SceneSpec } from "./types";

const DUST: Record<Quality, number> = { cinematic: 30000, ultra: 30000, high: 14000, eco: 6000 };
const SWARM: Record<Quality, number> = { cinematic: 140000, ultra: 70000, high: 24000, eco: 0 };
const DPR: Record<Quality, [number, number]> = { cinematic: [1, 2], ultra: [1, 2], high: [1, 1.5], eco: [1, 1] };

/** Timeline of a projection change, in seconds from the moment the page's data arrives. */
const T = { morph: 2.0, revealStart: 1.0, reveal: 1.5, restStart: 2.4, rest: 1.8, shock: 1.55 };
const T_PLAIN = { revealStart: 0, reveal: 1.7 };
const BOOT_SECONDS = 1.6;

/** Camera framing per scene: [camera y, camera z, look-at y]. The x position stays put so the layout holds. */
const SHOTS: Record<SceneName, [number, number, number]> = {
  core: [0.5, 11.2, 0.2],
  pipeline: [-0.4, 10.8, 0.5],
  ladder: [-1.2, 10.6, 0.5],
  lifecycle: [1.5, 10.8, 0.25],
  vault: [1.9, 10.6, -0.9],
  chain: [0.3, 10.2, 0.3],
  dogma: [0.35, 10.4, 0.25],
  genome: [0.15, 10.9, 0.1],
  causal: [0.3, 11.0, -0.35],
  graph: [0.4, 11.2, 0.2],
  quantum: [0.4, 11.0, 0.1],
  experiments: [2.3, 10.9, -0.25],
  lab: [3.1, 10.2, -0.55],
  readiness: [1.6, 10.6, 0.1],
  portfolio: [1.2, 10.8, 0.1],
  frontier: [0.9, 10.8, 0.15],
  atlas: [0.5, 10.9, 0.15],
  network: [0.6, 10.6, 0.1],
  nosignal: [0.6, 11.4, 0.2],
};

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
      return <VaultScene datasets={spec.datasets} callouts={spec.callouts} cloud={spec.cloud ?? null} />;
    case "chain":
      return <ChainScene events={spec.events} firstInvalid={spec.firstInvalid} pending={spec.pending} callouts={spec.callouts} recent={spec.recent} />;
    case "dogma":
      return <DogmaScene chapter={spec.chapter} callouts={spec.callouts} />;
    case "genome":
      return <GenomeScene chromosomes={spec.chromosomes} genes={spec.genes} terms={spec.terms} aging={spec.aging} found={spec.found} enrichmentRun={spec.context.enrichmentRun} callouts={spec.callouts} />;
    case "causal":
      return <CausalScene tests={spec.tests} resultId={spec.resultId} finding={spec.finding} callouts={spec.callouts} />;
    case "graph":
      return <GraphScene nodes={spec.nodes} edges={spec.edges} lineage={spec.lineage} bridge={spec.bridge} callouts={spec.callouts} />;
    case "quantum":
      return <QuantumScene view={spec.view} curve={spec.curve} benchmarks={spec.benchmarks} callouts={spec.callouts} />;
    case "experiments":
      return <ExperimentsScene candidates={spec.candidates} resultId={spec.resultId} summary={spec.summary} callouts={spec.callouts} />;
    case "lab":
      return <LabScene spec={spec} />;
    case "readiness":
      return <ReadinessScene towers={spec.towers} rungs={spec.rungs} blockerLevel={spec.blockerLevel} blockerLabel={spec.blockerLabel} callouts={spec.callouts} />;
    case "portfolio":
      return <PortfolioScene lanes={spec.lanes} headline={spec.headline} callouts={spec.callouts} />;
    case "frontier":
      return <FrontierScene stars={spec.stars} donors={spec.donors} classes={spec.classes} needed={spec.needed} alphaLabel={spec.alphaLabel} callouts={spec.callouts} />;
    case "atlas":
      return <AtlasScene hallmarks={spec.hallmarks} selected={spec.selected} clock={spec.clock} clockLabel={spec.clockLabel} groups={spec.groups} callouts={spec.callouts} />;
    case "network":
      return <NetworkScene title={spec.title} nodes={spec.nodes} edges={spec.edges} hubs={spec.hubs} enrichment={spec.enrichment} callouts={spec.callouts} />;
    case "nosignal":
      return <NoSignalScene callouts={spec.callouts} />;
  }
}

function smooth(t: number) {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
}

let booted = false; // the projector ignites once per visit

/**
 * Runs the show: shared uniforms, the projection timeline (particles fly, then the hologram
 * materialises), the projector ignition, camera moves, pointer tracking and the frame counter.
 */
function Director({ specKey, scene, reduced, particles, explore, speed, onShock, onGlitch }: { specKey: string; scene: SceneName | null; reduced: boolean; particles: boolean; explore: boolean; speed: number; onShock: () => void; onGlitch: (on: boolean) => void }) {
  const { camera, gl } = useThree();
  const setFps = useHolo((s) => s.setFps);
  const start = useRef(-1);
  const bootStart = useRef(-1);
  const shocked = useRef(false);
  const glitching = useRef(false);
  const pointer = useRef(new THREE.Vector2(0, 0));
  const inside = useRef(false);
  const frames = useRef({ n: 0, t: 0 });
  const ray = useRef(new THREE.Raycaster());
  const plane = useRef(new THREE.Plane(new THREE.Vector3(0, 0, 1), 0));
  const hit = useRef(new THREE.Vector3());

  useEffect(() => {
    start.current = -1; // set on the next frame
    shocked.current = false;
    if (specKey) sound.transition();
  }, [specKey]);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      pointer.current.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
      // The pointer "touches" the projection only where nothing on the page covers it.
      const target = e.target as HTMLElement | null;
      inside.current = Boolean(target?.closest(".holo-layer"));
    };
    const onLeave = () => {
      inside.current = false;
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    document.addEventListener("pointerleave", onLeave);
    return () => {
      window.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  useFrame((state, dt) => {
    const now = state.clock.elapsedTime;
    // Hologram time runs at the chosen speed (slow motion, pause, double speed).
    shared.uTime.value += dt * (reduced ? 0 : speed);
    shared.uPixelRatio.value = gl.getPixelRatio();

    // Projector ignition, once per visit.
    if (bootStart.current < 0) bootStart.current = now;
    shared.uBoot.value = reduced || booted ? 1 : smooth((now - bootStart.current) / BOOT_SECONDS);
    if (shared.uBoot.value >= 1) booted = true;

    // Projection timeline.
    if (start.current < 0 && scene) start.current = now + (booted ? 0 : BOOT_SECONDS * 0.6);
    const t = start.current < 0 ? 0 : now - start.current;
    if (reduced) {
      shared.uMorph.value = 1;
      shared.uReveal.value = 1;
      shared.uRest.value = 0.15;
    } else if (particles) {
      shared.uMorph.value = Math.min(1, Math.max(0, t / T.morph));
      shared.uReveal.value = 1 - Math.pow(1 - smooth((t - T.revealStart) / T.reveal), 2);
      shared.uRest.value = THREE.MathUtils.lerp(0.55, 0.14, smooth((t - T.restStart) / T.rest));
      if (!shocked.current && t > T.shock && scene) {
        shocked.current = true;
        emitterPulse.value = 1;
        onShock();
      }
    } else {
      shared.uMorph.value = 1;
      shared.uReveal.value = 1 - Math.pow(1 - smooth((t - T_PLAIN.revealStart) / T_PLAIN.reveal), 3);
      if (!shocked.current && t > 0 && scene) {
        shocked.current = true;
        emitterPulse.value = 1;
      }
    }
    const glitchNow = !reduced && t > 0 && t < 0.28;
    if (glitchNow !== glitching.current) {
      glitching.current = glitchNow;
      onGlitch(glitchNow);
    }

    // Camera: each scene has its framing; a slow push-in after every change, a gentle drift, pointer parallax.
    // In explore mode the visitor drives the camera instead.
    const [cy, cz, ly] = SHOTS[scene ?? "core"];
    if (explore) {
      ray.current.setFromCamera(pointer.current, camera);
      if (ray.current.ray.intersectPlane(plane.current, hit.current)) shared.uPointer.value.copy(hit.current);
      shared.uTouch.value = THREE.MathUtils.damp(shared.uTouch.value, inside.current && !reduced ? 1 : 0, 6, dt);
      frames.current.n++;
      if (now - frames.current.t >= 0.5) {
        setFps(Math.round(frames.current.n / (now - frames.current.t)));
        frames.current = { n: 0, t: now };
      }
      return;
    }
    const push = reduced ? 0 : (1 - smooth(t / 3.2)) * 1.6;
    const drift = reduced ? 0 : Math.sin(now * 0.11) * 0.25;
    const k = reduced ? 0 : 1;
    camera.position.x = THREE.MathUtils.damp(camera.position.x, pointer.current.x * 0.8 * k + drift, 2.2, dt);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, cy + pointer.current.y * 0.4 * k, 2.2, dt);
    camera.position.z = THREE.MathUtils.damp(camera.position.z, cz + push, 2.2, dt);
    camera.lookAt(0, ly, 0);

    // Where the pointer meets the projection plane, for the touch ripple.
    ray.current.setFromCamera(pointer.current, camera);
    if (ray.current.ray.intersectPlane(plane.current, hit.current)) shared.uPointer.value.copy(hit.current);
    shared.uTouch.value = THREE.MathUtils.damp(shared.uTouch.value, inside.current && !reduced ? 1 : 0, 6, dt);

    frames.current.n++;
    if (now - frames.current.t >= 0.5) {
      setFps(Math.round(frames.current.n / (now - frames.current.t)));
      frames.current = { n: 0, t: now };
    }
  });
  return null;
}

/**
 * Places the specimen in the right-hand part of the screen on wide layouts, leaving the left for the
 * page title, and above the title on phones.
 */
function Stage({ children, stageRef }: { children: React.ReactNode; stageRef: React.RefObject<THREE.Group | null> }) {
  const { size, viewport } = useThree();
  const placed = useRef(false);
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
  useFrame((_, dt) => {
    const g = stageRef.current;
    if (!g) return;
    if (!placed.current) {
      g.position.set(x, y, 0);
      g.scale.setScalar(scale);
      placed.current = true;
      return;
    }
    // Glide to the new layout when the window is resized.
    g.position.x = THREE.MathUtils.damp(g.position.x, x, 4, dt);
    g.position.y = THREE.MathUtils.damp(g.position.y, y, 4, dt);
    g.scale.setScalar(THREE.MathUtils.damp(g.scale.x, scale, 4, dt));
  });
  return <group ref={stageRef}>{children}</group>;
}

function Effects({ quality, sun, shockRef, glitchRef }: { quality: Quality; sun: THREE.Mesh | null; shockRef: React.RefObject<ShockWaveEffect | null>; glitchRef: React.RefObject<GlitchEffect | null> }) {
  if (quality === "eco") return null;
  if (quality === "high") {
    return (
      <EffectComposer multisampling={0}>
        <Bloom mipmapBlur intensity={1.05} luminanceThreshold={0.22} luminanceSmoothing={0.3} radius={0.7} />
        <Vignette offset={0.28} darkness={0.72} />
      </EffectComposer>
    );
  }
  if (quality === "ultra") {
    return (
      <EffectComposer multisampling={4}>
        <Bloom mipmapBlur intensity={1.35} luminanceThreshold={0.16} luminanceSmoothing={0.28} radius={0.82} levels={8} />
        <ShockWave ref={shockRef} speed={1.6} maxRadius={0.55} waveSize={0.18} amplitude={0.035} />
        <ChromaticAberration offset={new THREE.Vector2(0.0011, 0.0007)} radialModulation modulationOffset={0.35} />
        <Noise premultiply blendFunction={BlendFunction.SCREEN} opacity={0.18} />
        <Vignette offset={0.26} darkness={0.78} />
      </EffectComposer>
    );
  }
  // Cinematic: light rays from the projector, heavy bloom, a shock ripple and glitch on every
  // change, scanlines, grain and filmic tone mapping.
  const effects = [
    sun ? <GodRays key="rays" sun={sun} samples={60} density={0.94} decay={0.93} weight={0.38} exposure={0.42} clampMax={1} blur /> : null,
    <Bloom key="bloom" mipmapBlur intensity={1.6} luminanceThreshold={0.12} luminanceSmoothing={0.3} radius={0.85} levels={9} />,
    <ShockWave key="shock" ref={shockRef} speed={1.4} maxRadius={0.7} waveSize={0.22} amplitude={0.045} />,
    <Glitch key="glitch" ref={glitchRef} mode={GlitchMode.DISABLED} delay={new THREE.Vector2(1e5, 1e5)} duration={new THREE.Vector2(0.1, 0.25)} strength={new THREE.Vector2(0.06, 0.16)} ratio={0.9} />,
    <ChromaticAberration key="ca" offset={new THREE.Vector2(0.0015, 0.0009)} radialModulation modulationOffset={0.25} />,
    <Scanline key="scan" density={1.35} opacity={0.06} blendFunction={BlendFunction.OVERLAY} />,
    <Noise key="noise" premultiply blendFunction={BlendFunction.SCREEN} opacity={0.22} />,
    <ToneMapping key="tone" mode={ToneMappingMode.NEUTRAL} />,
    <Vignette key="vignette" offset={0.22} darkness={0.85} />,
  ].filter((e): e is React.JSX.Element => e !== null);
  return <EffectComposer multisampling={4}>{effects}</EffectComposer>;
}

export default function HoloCanvas() {
  const spec = useHolo((s) => s.spec);
  const specKey = useHolo((s) => s.specKey);
  const quality = useHolo((s) => s.quality);
  const setWebgl = useHolo((s) => s.setWebgl);
  const explore = useHolo((s) => s.explore);
  const speed = useHolo((s) => s.speed);
  const requestFocus = useHolo((s) => s.requestFocus);
  const setExplore = useHolo((s) => s.setExplore);
  const [reduced, setReduced] = useState(false);
  const [dprCap, setDprCap] = useState(1);
  const [sun, setSun] = useState<THREE.Mesh | null>(null);
  const stageRef = useRef<THREE.Group>(null);
  const sceneRoot = useRef<THREE.Group>(null);
  const shockRef = useRef<ShockWaveEffect | null>(null);
  const glitchRef = useRef<GlitchEffect | null>(null);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => {
      setReduced(media.matches);
      shared.uGlitch.value = media.matches ? 0 : 1;
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  useEffect(() => {
    motion.scale = reduced ? 0 : speed;
    shared.uGlitch.value = reduced || speed === 0 ? 0 : 1;
  }, [reduced, speed]);

  const cinematic = quality === "cinematic";
  const particles = SWARM[quality] > 0;
  const [lo, hi] = DPR[quality];
  return (
    <Canvas
      dpr={[lo, Math.max(lo, hi * dprCap)]}
      flat
      gl={{ antialias: quality === "high" || quality === "eco", alpha: true, powerPreference: "high-performance" }}
      camera={{ position: [0, 0.6, 12.5], fov: 40, near: 0.1, far: 90 }}
      onCreated={({ gl }) => {
        gl.setClearColor(0x000000, 0);
        setWebgl("ok");
      }}
      aria-hidden
    >
      {cinematic ? <fog attach="fog" args={["#01040c", 13, 34]} /> : null}
      <PerformanceMonitor onDecline={() => setDprCap(0.75)} onIncline={() => setDprCap(1)} flipflops={3} onFallback={() => setDprCap(0.6)} />
      <AdaptiveDpr pixelated={false} />
      <Director
        specKey={specKey}
        scene={spec?.scene ?? null}
        reduced={reduced}
        particles={particles}
        explore={explore}
        speed={speed}
        onShock={() => {
          const shock = shockRef.current;
          if (!shock) return;
          const p = new THREE.Vector3(0, EMITTER_Y + 1.2, 0);
          if (stageRef.current) stageRef.current.localToWorld(p);
          shock.position.copy(p);
          shock.explode();
        }}
        onGlitch={(on) => {
          if (glitchRef.current) glitchRef.current.mode = on ? GlitchMode.CONSTANT_MILD : GlitchMode.DISABLED;
        }}
      />
      {explore ? <ExploreControls stageRef={stageRef} sceneRoot={sceneRoot} /> : null}
      <Stage stageRef={stageRef}>
        {cinematic ? <Floor /> : null}
        {cinematic ? <Sun ref={setSun} /> : null}
        <Emitter key={quality} dust={DUST[quality]} />
        {cinematic || quality === "ultra" ? <Streak /> : null}
        <group
          ref={sceneRoot}
          onDoubleClick={(e) => {
            // Double-click zooms toward the point under the pointer.
            e.stopPropagation();
            if (!explore) setExplore(true);
            requestFocus([e.point.x, e.point.y, e.point.z], 0.7);
          }}
        >
          {spec ? <Scene key={specKey} spec={spec} /> : null}
        </group>
        {particles ? <Swarm key={quality} count={SWARM[quality]} root={sceneRoot} frame={stageRef} specKey={specKey} size={cinematic ? 1.05 : 1.2} /> : null}
      </Stage>
      {cinematic ? <Bokeh /> : null}
      <Reticle />
      <Effects quality={quality} sun={cinematic ? sun : null} shockRef={shockRef} glitchRef={glitchRef} />
      <Capture afterComposer={quality !== "eco"} />
    </Canvas>
  );
}
