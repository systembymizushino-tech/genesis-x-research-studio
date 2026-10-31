"use client";

import * as THREE from "three";

import type { Tone } from "./types";

/** Uniforms shared by every hologram material, advanced once per frame by the canvas. */
export const shared = {
  uTime: { value: 0 },
  uReveal: { value: 1 }, // 0..1: the projection "prints" upward from the emitter
  uRevealMin: { value: -3.0 },
  uRevealMax: { value: 4.2 },
  uGlitch: { value: 1 },
  uPixelRatio: { value: 1 },
  uPointer: { value: new THREE.Vector3(0, -100, 0) }, // where the pointer meets the projection plane (world)
  uTouch: { value: 0 }, // 0..1, eases in while the pointer is over the canvas
  uMorph: { value: 1 }, // particle assembly progress
  uRest: { value: 0.2 }, // brightness of landed particles
  uBoot: { value: 1 }, // projector ignition on first load
};

/** Hologram time in seconds: follows the speed control (slow motion, pause). */
export function holoTime() {
  return shared.uTime.value;
}

/** Light colours of the projection (sRGB hex). Working capability = beam cyan; planned = ghost violet. */
export const PALETTE = {
  beam: "#63f5ff",
  beamHot: "#d9fdff",
  violet: "#a08cff",
  rose: "#ff8ae2",
  amber: "#ffc76e",
  fault: "#ff5a78",
  quiet: "#4f6683",
  gold: "#f3f7ff",
};

export const TONE_COLOR: Record<Tone, string> = {
  live: PALETTE.beam,
  valid: PALETTE.gold,
  ghost: PALETTE.violet,
  warn: PALETTE.amber,
  fault: PALETTE.fault,
  quiet: PALETTE.quiet,
};

export function toneOf(status: string): Tone {
  switch (status) {
    case "validated_for_scope":
    case "existing_verified":
    case "approved_for_use":
    case "replicated":
      return "valid";
    case "partially_implemented":
    case "existing_unverified":
    case "succeeded":
    case "evaluated":
    case "reviewed":
    case "reproduced":
    case "monitored":
    case "supported":
    case "running":
      return "live";
    case "experimental":
    case "requires_approval":
    case "under_review":
    case "pending":
      return "warn";
    case "failed":
    case "contradicted":
      return "fault";
    case "retired":
    case "superseded":
    case "cancelled":
      return "quiet";
    default:
      return "ghost"; // planned, queued, proposed, registered, unknown
  }
}

const HOLO_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uGlitch;
  uniform vec3 uColor;
  uniform vec3 uPointer;
  uniform float uTouch;
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  varying vec3 vWorld;
  varying vec3 vColor;
  varying float vTouch;
  void main() {
    vec4 local = vec4(position, 1.0);
    vec3 n = normal;
    #ifdef USE_INSTANCING
      local = instanceMatrix * local;
      n = mat3(instanceMatrix) * n;
    #endif
    vec4 world = modelMatrix * local;
    // Rare horizontal slice displacement: the "unstable projection" glitch.
    float tick = floor(uTime * 7.0);
    float band = floor(world.y * 7.0);
    float r = fract(sin(band * 91.7 + tick * 13.1) * 43758.5453);
    world.x += step(0.982, r) * (r - 0.982) * 7.0 * uGlitch;
    // Touch: the projection ripples and brightens around the pointer.
    float pd = distance(world.xyz, uPointer);
    float touch = uTouch * exp(-pd * pd * 1.4);
    vec3 nw = normalize(mat3(modelMatrix) * n);
    world.xyz += nw * touch * 0.07 * sin(uTime * 13.0 - pd * 10.0);
    vTouch = touch;
    vWorld = world.xyz;
    vec4 mv = viewMatrix * world;
    vViewDir = normalize(-mv.xyz);
    vNormalV = normalize(mat3(viewMatrix) * mat3(modelMatrix) * n);
    #ifdef USE_INSTANCING_COLOR
      vColor = instanceColor;
    #else
      vColor = uColor;
    #endif
    gl_Position = projectionMatrix * mv;
  }
`;

const HOLO_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uOpacity;
  uniform float uReveal;
  uniform float uRevealMin;
  uniform float uRevealMax;
  uniform float uFresnel;
  uniform float uIrid;
  uniform float uIntensity;
  uniform float uBase;
  varying vec3 vNormalV;
  varying vec3 vViewDir;
  varying vec3 vWorld;
  varying vec3 vColor;
  varying float vTouch;
  vec3 film(float t) {
    // Thin-film interference: the colour shifts with viewing angle, like a real hologram foil.
    return 0.5 + 0.5 * cos(6.28318 * (vec3(0.02, 0.36, 0.68) + t));
  }
  void main() {
    float revealY = mix(uRevealMin, uRevealMax, uReveal);
    if (vWorld.y > revealY) discard;
    float edge = (1.0 - step(0.999, uReveal)) * smoothstep(0.45, 0.0, revealY - vWorld.y);
    float facing = abs(dot(normalize(vNormalV), normalize(vViewDir)));
    float fres = pow(1.0 - facing, uFresnel);
    float scan = 0.72 + 0.28 * sin(vWorld.y * 92.0 - uTime * 3.2);
    float bands = 0.82 + 0.18 * step(0.5, fract(vWorld.y * 2.6 - uTime * 0.3));
    float flicker = 0.93 + 0.07 * sin(uTime * 41.0 + vWorld.x * 2.0);
    vec3 irid = film(fres * 0.55 + vWorld.y * 0.07 + uTime * 0.025);
    vec3 col = mix(vColor, vColor * 0.55 + irid * 0.75, uIrid * fres);
    float a = (uBase + fres * 1.15) * scan * bands * flicker * uOpacity;
    col = col * uIntensity + vec3(0.8, 1.0, 1.0) * edge * 2.2 + vec3(0.55, 1.0, 1.0) * vTouch * 1.4;
    gl_FragColor = vec4(col, clamp(a + edge + vTouch * 0.35, 0.0, 1.0));
    #include <colorspace_fragment>
  }
`;

export interface HoloOptions {
  color?: string;
  opacity?: number;
  fresnel?: number;
  irid?: number;
  intensity?: number;
  base?: number;
  wireframe?: boolean;
  instanced?: boolean;
}

export function holoMaterial(opts: HoloOptions = {}) {
  const material = new THREE.ShaderMaterial({
    vertexShader: HOLO_VERT,
    fragmentShader: HOLO_FRAG,
    uniforms: {
      uTime: shared.uTime,
      uGlitch: shared.uGlitch,
      uReveal: shared.uReveal,
      uRevealMin: shared.uRevealMin,
      uRevealMax: shared.uRevealMax,
      uPointer: shared.uPointer,
      uTouch: shared.uTouch,
      uColor: { value: new THREE.Color(opts.color ?? PALETTE.beam) },
      uOpacity: { value: opts.opacity ?? 1 },
      uFresnel: { value: opts.fresnel ?? 2.0 },
      uIrid: { value: opts.irid ?? 0.8 },
      uIntensity: { value: opts.intensity ?? 1.6 },
      uBase: { value: opts.base ?? 0.16 },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    wireframe: opts.wireframe ?? false,
  });
  return material;
}

/** Tone-specific node material: working = solid light, planned = wireframe ghost. */
export function toneMaterial(tone: Tone) {
  switch (tone) {
    case "valid":
      return holoMaterial({ color: PALETTE.gold, intensity: 2.4, base: 0.45, irid: 1 });
    case "live":
      return holoMaterial({ color: PALETTE.beam, intensity: 2.1, base: 0.32 });
    case "warn":
      return holoMaterial({ color: PALETTE.amber, intensity: 2.0, base: 0.3, irid: 0.3 });
    case "fault":
      return holoMaterial({ color: PALETTE.fault, intensity: 2.2, base: 0.35, irid: 0.2 });
    case "quiet":
      return holoMaterial({ color: PALETTE.quiet, wireframe: true, intensity: 0.9, base: 0.4, irid: 0 });
    case "ghost":
    default:
      return holoMaterial({ color: PALETTE.violet, wireframe: true, intensity: 1.1, base: 0.55, irid: 0.2, opacity: 0.55 });
  }
}

const LINE_VERT = /* glsl */ `
  attribute float aT;
  varying float vT;
  varying vec3 vWorld;
  void main() {
    vT = aT;
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xyz;
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

const LINE_FRAG = /* glsl */ `
  uniform float uTime;
  uniform float uSpeed;
  uniform float uOpacity;
  uniform float uReveal;
  uniform float uRevealMin;
  uniform float uRevealMax;
  uniform vec3 uColor;
  varying float vT;
  varying vec3 vWorld;
  void main() {
    if (vWorld.y > mix(uRevealMin, uRevealMax, uReveal)) discard;
    float pulse = pow(fract(vT * 2.0 - uTime * uSpeed), 6.0);
    float a = (0.16 + pulse * 0.9) * uOpacity;
    gl_FragColor = vec4(uColor * (1.0 + pulse * 2.0), a);
    #include <colorspace_fragment>
  }
`;

/** Lines with light pulses travelling along them (attribute aT runs 0..1 along each line). */
export function pulseLineMaterial(color: string = PALETTE.beam, speed = 0.45, opacity = 1) {
  return new THREE.ShaderMaterial({
    vertexShader: LINE_VERT,
    fragmentShader: LINE_FRAG,
    uniforms: {
      uTime: shared.uTime,
      uReveal: shared.uReveal,
      uRevealMin: shared.uRevealMin,
      uRevealMax: shared.uRevealMax,
      uSpeed: { value: speed },
      uOpacity: { value: opacity },
      uColor: { value: new THREE.Color(color) },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
}

/** Build a LineSegments geometry with a per-vertex aT running from 0 at `from` to 1 at `to`. */
export function segmentsGeometry(pairs: [THREE.Vector3, THREE.Vector3][], steps = 16) {
  const positions: number[] = [];
  const ts: number[] = [];
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  for (const [from, to] of pairs) {
    for (let i = 0; i < steps; i++) {
      a.lerpVectors(from, to, i / steps);
      b.lerpVectors(from, to, (i + 1) / steps);
      positions.push(a.x, a.y, a.z, b.x, b.y, b.z);
      ts.push(i / steps, (i + 1) / steps);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("aT", new THREE.Float32BufferAttribute(ts, 1));
  return geometry;
}

/** Points along a polyline, with aT along its length, for LineSegments. */
export function polylineGeometry(points: THREE.Vector3[]) {
  const positions: number[] = [];
  const ts: number[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    positions.push(points[i].x, points[i].y, points[i].z, points[i + 1].x, points[i + 1].y, points[i + 1].z);
    ts.push(i / (points.length - 1), (i + 1) / (points.length - 1));
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("aT", new THREE.Float32BufferAttribute(ts, 1));
  return geometry;
}

export function ringPoints(radius: number, y = 0, segments = 160, arc = Math.PI * 2, start = 0) {
  const points: THREE.Vector3[] = [];
  for (let i = 0; i <= segments; i++) {
    const t = start + (arc * i) / segments;
    points.push(new THREE.Vector3(Math.cos(t) * radius, y, Math.sin(t) * radius));
  }
  return points;
}
