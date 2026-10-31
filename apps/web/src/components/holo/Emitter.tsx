"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { PALETTE, shared } from "./materials";

export const EMITTER_Y = -2.75;
const BEAM_HEIGHT = 7.2;

const RING_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uSpeed;
  uniform float uDashes;
  uniform float uDuty;
  uniform float uOpacity;
  uniform float uPulse;
  uniform float uBoot;
  uniform float uIndex;
  uniform vec3 uColor;
  varying vec3 vLocal;
  void main() {
    float angle = atan(vLocal.z, vLocal.x) / 6.28318 + 0.5;
    float dash = step(uDuty, fract(angle * uDashes + uTime * uSpeed));
    // Ignition: rings light one after another, each sweeping around once.
    float on = clamp(uBoot * 5.0 - uIndex * 0.7, 0.0, 1.0);
    if (angle > on) discard;
    float a = (0.25 + dash * 0.75) * uOpacity * (1.0 + uPulse * 2.5);
    gl_FragColor = vec4(uColor * (1.4 + uPulse * 2.0), a);
    #include <colorspace_fragment>
  }
`;

const RING_VERT = /* glsl */ `
  varying vec3 vLocal;
  void main() {
    vLocal = position.xzy;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const BEAM_VERT = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  void main() {
    vUv = uv;
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vViewDir = normalize(-mv.xyz);
    vNormalV = normalize(normalMatrix * normal);
    gl_Position = projectionMatrix * mv;
  }
`;

const BEAM_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uOpacity;
  uniform float uPulse;
  uniform float uBoot;
  uniform vec3 uColor;
  varying vec2 vUv;
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  void main() {
    float power = smoothstep(0.55, 1.0, uBoot);
    if (vUv.y > power * 1.02) discard;
    float rim = pow(1.0 - abs(dot(normalize(vNormalV), normalize(vViewDir))), 1.4);
    float height = pow(1.0 - vUv.y, 1.7);
    float streak = 0.55 + 0.45 * sin(vUv.x * 6.28318 * 34.0 + uTime * 0.6) * sin(vUv.x * 6.28318 * 7.0 - uTime * 0.25);
    float a = height * (0.05 + rim * 0.16) * (0.7 + 0.3 * streak) * uOpacity * (1.0 + uPulse * 1.5) * power;
    gl_FragColor = vec4(uColor, a);
    #include <colorspace_fragment>
  }
`;

const DUST_VERT = /* glsl */ `
  attribute float aSeed;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uHeight;
  uniform float uBase;
  varying float vSeed;
  varying float vFade;
  void main() {
    vec3 p = position;
    float h = mod(p.y + uTime * (0.05 + aSeed * 0.12), uHeight);
    float spin = uTime * (0.03 + aSeed * 0.05);
    float c = cos(spin), s = sin(spin);
    p.xz = mat2(c, -s, s, c) * p.xz;
    p.y = uBase + h;
    vSeed = aSeed;
    vFade = smoothstep(0.0, 0.6, h) * (1.0 - smoothstep(uHeight * 0.6, uHeight, h));
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_PointSize = (0.8 + aSeed * 2.2) * uPixelRatio * (9.0 / -mv.z);
    gl_Position = projectionMatrix * mv;
  }
`;

const DUST_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uBoot;
  varying float vSeed;
  varying float vFade;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float soft = smoothstep(0.5, 0.0, d);
    float twinkle = 0.55 + 0.45 * sin(uTime * (1.5 + vSeed * 4.0) + vSeed * 40.0);
    vec3 cyan = vec3(0.39, 0.96, 1.0);
    vec3 violet = vec3(0.63, 0.55, 1.0);
    vec3 col = mix(cyan, violet, step(0.78, vSeed));
    gl_FragColor = vec4(col * 1.2, soft * twinkle * vFade * 0.38 * smoothstep(0.6, 1.0, uBoot));
    #include <colorspace_fragment>
  }
`;

function ringMaterial(color: string, dashes: number, duty: number, speed: number, opacity: number, index: number) {
  return new THREE.ShaderMaterial({
    vertexShader: RING_VERT,
    fragmentShader: RING_FRAG,
    uniforms: {
      uTime: shared.uTime,
      uPulse: emitterPulse,
      uBoot: shared.uBoot,
      uIndex: { value: index },
      uSpeed: { value: speed },
      uDashes: { value: dashes },
      uDuty: { value: duty },
      uOpacity: { value: opacity },
      uColor: { value: new THREE.Color(color) },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
}

/** Flares when a new projection starts. */
export const emitterPulse = { value: 0 };

export function Emitter({ dust }: { dust: number }) {
  const rings = useMemo(
    () => [
      { inner: 1.18, outer: 1.24, mat: ringMaterial(PALETTE.beam, 1, 0.0, 0, 0.9, 0) },
      { inner: 1.36, outer: 1.46, mat: ringMaterial(PALETTE.beam, 48, 0.55, 0.035, 0.75, 1) },
      { inner: 1.62, outer: 1.66, mat: ringMaterial(PALETTE.violet, 6, 0.3, -0.02, 0.6, 2) },
      { inner: 2.05, outer: 2.08, mat: ringMaterial(PALETTE.beam, 120, 0.7, 0.012, 0.35, 3) },
      { inner: 2.9, outer: 2.92, mat: ringMaterial(PALETTE.violet, 1, 0.0, 0, 0.18, 4) },
    ],
    [],
  );
  const beam = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: BEAM_VERT,
        fragmentShader: BEAM_FRAG,
        uniforms: { uTime: shared.uTime, uPulse: emitterPulse, uBoot: shared.uBoot, uOpacity: { value: 1 }, uColor: { value: new THREE.Color(PALETTE.beam) } },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        side: THREE.DoubleSide,
      }),
    [],
  );
  const dustGeometry = useMemo(() => {
    const positions = new Float32Array(dust * 3);
    const seeds = new Float32Array(dust);
    for (let i = 0; i < dust; i++) {
      const y = Math.random() * BEAM_HEIGHT;
      const spread = 1.2 + (y / BEAM_HEIGHT) * 2.9;
      const r = Math.sqrt(Math.random()) * spread;
      const t = Math.random() * Math.PI * 2;
      positions[i * 3] = Math.cos(t) * r;
      positions[i * 3 + 1] = y;
      positions[i * 3 + 2] = Math.sin(t) * r;
      seeds[i] = Math.random();
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
    geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, BEAM_HEIGHT / 2, 0), BEAM_HEIGHT);
    return geometry;
  }, [dust]);
  const dustMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: DUST_VERT,
        fragmentShader: DUST_FRAG,
        uniforms: { uTime: shared.uTime, uBoot: shared.uBoot, uPixelRatio: shared.uPixelRatio, uHeight: { value: BEAM_HEIGHT }, uBase: { value: 0 } },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [],
  );
  const spinner = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (spinner.current) spinner.current.rotation.y += dt * 0.05;
    emitterPulse.value = Math.max(0, emitterPulse.value - dt * 0.9);
  });

  return (
    <group position={[0, EMITTER_Y, 0]}>
      <group ref={spinner}>
        {rings.map((r, i) => (
          <mesh key={i} rotation={[-Math.PI / 2, 0, 0]} material={r.mat}>
            <ringGeometry args={[r.inner, r.outer, 160, 1]} />
          </mesh>
        ))}
      </group>
      <mesh position={[0, BEAM_HEIGHT / 2, 0]} material={beam}>
        <cylinderGeometry args={[4.4, 1.2, BEAM_HEIGHT, 96, 1, true]} />
      </mesh>
      <points geometry={dustGeometry} material={dustMaterial} />
    </group>
  );
}
