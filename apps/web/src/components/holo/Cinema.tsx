"use client";

import { Billboard, Html, MeshReflectorMaterial } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { forwardRef, useMemo, useRef } from "react";
import * as THREE from "three";

import { EMITTER_Y, emitterPulse } from "./Emitter";
import { motion } from "./interact";
import { PALETTE, shared } from "./materials";
import { useHolo } from "./store";

function radialAlpha() {
  // Soft round edge so the floor ends in darkness instead of a visible horizon.
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const g = canvas.getContext("2d");
  if (g) {
    const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    grad.addColorStop(0, "#fff");
    grad.addColorStop(0.45, "#bbb");
    grad.addColorStop(1, "#000");
    g.fillStyle = grad;
    g.fillRect(0, 0, size, size);
  }
  return new THREE.CanvasTexture(canvas);
}

/** A dark, glossy floor under the projector: the holograms and the beam reflect in it, and it fades out at the edge. */
export function Floor() {
  const alpha = useMemo(radialAlpha, []);
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, EMITTER_Y - 0.02, 0]}>
      <circleGeometry args={[9, 96]} />
      <MeshReflectorMaterial
        blur={[420, 120]}
        resolution={1024}
        mixBlur={1}
        mixStrength={3.2}
        roughness={0.9}
        depthScale={1.1}
        minDepthThreshold={0.35}
        maxDepthThreshold={1.4}
        color="#03070f"
        metalness={0.65}
        mirror={0.7}
        alphaMap={alpha}
        transparent
        depthWrite={false}
      />
    </mesh>
  );
}

/** The bright core of the projector; the light-ray effect radiates from it. */
export const Sun = forwardRef<THREE.Mesh>(function Sun(_, ref) {
  const material = useMemo(() => new THREE.MeshBasicMaterial({ color: new THREE.Color(PALETTE.beamHot), transparent: true, opacity: 0.9, depthWrite: false }), []);
  return (
    <mesh ref={ref} position={[0, EMITTER_Y + 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]} material={material}>
      <circleGeometry args={[0.55, 48]} />
    </mesh>
  );
});

const STREAK_FRAG = /* glsl */ `
  uniform float uPulse;
  uniform float uBoot;
  uniform vec3 uColor;
  varying vec2 vUv;
  void main() {
    float y = abs(vUv.y - 0.5) * 2.0;
    float x = abs(vUv.x - 0.5) * 2.0;
    float line = exp(-y * 26.0) * exp(-x * 4.2);
    float halo = exp(-y * 6.0) * exp(-x * 6.0) * 0.25;
    float a = (line + halo) * (0.55 + uPulse * 1.4) * uBoot;
    gl_FragColor = vec4(uColor * (1.5 + uPulse), a);
    #include <colorspace_fragment>
  }
`;
const STREAK_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
`;

/** Anamorphic lens streak across the projector core, flaring on every new projection. */
export function Streak() {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: STREAK_VERT,
        fragmentShader: STREAK_FRAG,
        uniforms: { uPulse: emitterPulse, uBoot: shared.uBoot, uColor: { value: new THREE.Color("#6fd8ff") } },
        transparent: true,
        depthWrite: false,
        depthTest: false,
        blending: THREE.AdditiveBlending,
      }),
    [],
  );
  return (
    <Billboard position={[0, EMITTER_Y + 0.05, 0]}>
      <mesh material={material} renderOrder={10}>
        <planeGeometry args={[11, 0.8]} />
      </mesh>
    </Billboard>
  );
}

const BOKEH_VERT = /* glsl */ `
  attribute float aSeed;
  uniform float uTime;
  uniform float uPixelRatio;
  varying float vSeed;
  void main() {
    vec3 p = position;
    p.x += sin(uTime * 0.05 + aSeed * 20.0) * 0.6;
    p.y += cos(uTime * 0.04 + aSeed * 13.0) * 0.4;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (30.0 + aSeed * 60.0) * uPixelRatio * (3.0 / -mv.z);
    vSeed = aSeed;
  }
`;
const BOKEH_FRAG = /* glsl */ `
  varying float vSeed;
  void main() {
    float d = length(gl_PointCoord - 0.5) * 2.0;
    if (d > 1.0) discard;
    float disc = smoothstep(1.0, 0.82, d);
    float rim = smoothstep(0.7, 0.95, d) * disc;
    vec3 col = mix(vec3(0.38, 0.9, 1.0), vec3(0.66, 0.55, 1.0), step(0.6, vSeed));
    gl_FragColor = vec4(col, (disc * 0.028 + rim * 0.045) * (0.6 + vSeed * 0.6));
    #include <colorspace_fragment>
  }
`;

/** Out-of-focus light in front of the lens: large soft discs drifting slowly. */
export function Bokeh({ count = 46 }: { count?: number }) {
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(count * 3);
    const seeds = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      // Keep the out-of-focus light around the projection, away from the page title on the left.
      pos[i * 3] = 1.5 + Math.random() * 6;
      pos[i * 3 + 1] = (Math.random() - 0.5) * 6;
      pos[i * 3 + 2] = 4 + Math.random() * 4.5;
      seeds[i] = Math.random();
    }
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
    return g;
  }, [count]);
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: BOKEH_VERT,
        fragmentShader: BOKEH_FRAG,
        uniforms: { uTime: shared.uTime, uPixelRatio: shared.uPixelRatio },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [],
  );
  return <points geometry={geometry} material={material} frustumCulled={false} />;
}

/** Targeting reticle that locks onto whatever the pointer is over, with its read-out. */
export function Reticle() {
  const hover = useHolo((s) => s.hover);
  const group = useRef<THREE.Group>(null);
  const spin = useRef<THREE.Group>(null);
  const born = useRef(0);
  const lastId = useRef<string | null>(null);
  const mats = useMemo(
    () => ({
      ring: new THREE.MeshBasicMaterial({ color: new THREE.Color(PALETTE.beamHot), transparent: true, opacity: 0.9, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }),
      tick: new THREE.MeshBasicMaterial({ color: new THREE.Color(PALETTE.beam), transparent: true, opacity: 0.85, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }),
    }),
    [],
  );
  useFrame((state, dt) => {
    if (!group.current) return;
    if (hover?.id !== lastId.current) {
      lastId.current = hover?.id ?? null;
      born.current = state.clock.elapsedTime;
    }
    const age = state.clock.elapsedTime - born.current;
    // Lock-on: the reticle snaps in from a larger ring.
    const s = hover ? 1 + Math.max(0, 1 - age * 4) * 1.6 : 0.001;
    group.current.scale.setScalar(THREE.MathUtils.damp(group.current.scale.x, s, 18, dt));
    if (spin.current) spin.current.rotation.z += dt * 1.4 * Math.max(motion.scale, 0.2);
  });
  return (
    <group position={hover?.position ?? [0, -100, 0]}>
      <Billboard>
        <group ref={group} renderOrder={20}>
          <mesh material={mats.ring}>
            <ringGeometry args={[0.26, 0.275, 64]} />
          </mesh>
          <group ref={spin}>
            {[0, 1, 2, 3].map((i) => (
              <mesh key={i} material={mats.tick} rotation={[0, 0, (i * Math.PI) / 2]} position={[Math.cos((i * Math.PI) / 2) * 0.36, Math.sin((i * Math.PI) / 2) * 0.36, 0]}>
                <planeGeometry args={[0.12, 0.012]} />
              </mesh>
            ))}
            <mesh material={mats.tick}>
              <ringGeometry args={[0.4, 0.41, 64, 1, 0.2, 1.1]} />
            </mesh>
            <mesh material={mats.tick}>
              <ringGeometry args={[0.4, 0.41, 64, 1, Math.PI + 0.2, 1.1]} />
            </mesh>
          </group>
        </group>
      </Billboard>
      {hover ? (
        <Html zIndexRange={[20, 10]} style={{ pointerEvents: "none" }}>
          <div className="holo-tip" role="status">
            <span className="holo-tip-line" />
            <strong>{hover.title}</strong>
            <span>{hover.detail}</span>
          </div>
        </Html>
      ) : null}
    </group>
  );
}
