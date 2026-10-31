"use client";

import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { EMITTER_Y } from "./Emitter";
import { shared } from "./materials";
import { sampleCloud } from "./sampler";

const VERT = /* glsl */ `
  attribute vec3 aFrom;
  attribute vec3 aTo;
  attribute float aSeed;
  uniform float uTime;
  uniform float uMorph;
  uniform float uRest;
  uniform float uPixelRatio;
  uniform float uSize;
  uniform vec3 uPointer;
  uniform float uTouch;
  varying float vAlpha;
  varying float vSeed;
  varying float vFlight;
  float easeInOut(float t) { return t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) / 2.0; }
  void main() {
    // Lower particles leave first, so the hologram builds upward from the projector.
    float delay = aSeed * 0.3 + clamp((aTo.y + 3.0) / 7.0, 0.0, 1.0) * 0.3;
    float p = clamp((uMorph - delay) / 0.4, 0.0, 1.0);
    float e = easeInOut(p);
    vec3 pos = mix(aFrom, aTo, e);
    float flight = sin(p * 3.14159);
    // A vortex around the beam axis while in flight.
    float ang = flight * (1.2 + aSeed * 2.4);
    float c = cos(ang), s = sin(ang);
    pos.xz = mat2(c, -s, s, c) * pos.xz;
    pos += flight * 0.55 * vec3(sin(aSeed * 91.0 + uTime * 2.1), cos(aSeed * 53.0 + uTime * 1.7), sin(aSeed * 37.0 - uTime * 2.3));
    // Landed particles shimmer on the surface; the pointer scatters them.
    pos += (1.0 - flight) * 0.01 * vec3(sin(uTime * 3.1 + aSeed * 100.0), cos(uTime * 2.6 + aSeed * 70.0), sin(uTime * 2.2 + aSeed * 50.0));
    vec4 world = modelMatrix * vec4(pos, 1.0);
    vec3 away = world.xyz - uPointer;
    float pd = length(away);
    world.xyz += normalize(away + 1e-4) * uTouch * 0.35 * exp(-pd * pd * 2.5);
    vec4 mv = viewMatrix * world;
    gl_Position = projectionMatrix * mv;
    gl_PointSize = uSize * (0.7 + aSeed * 0.9 + flight * 1.6) * uPixelRatio * (8.0 / -mv.z);
    float twinkle = 0.6 + 0.4 * sin(uTime * (2.0 + aSeed * 5.0) + aSeed * 30.0);
    vAlpha = mix(uRest * twinkle, 1.0, flight);
    vSeed = aSeed;
    vFlight = flight;
  }
`;

const FRAG = /* glsl */ `
  varying float vAlpha;
  varying float vSeed;
  varying float vFlight;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float core = smoothstep(0.5, 0.0, d);
    vec3 cyan = vec3(0.39, 0.96, 1.0);
    vec3 violet = vec3(0.68, 0.58, 1.0);
    vec3 white = vec3(0.9, 1.0, 1.0);
    vec3 col = mix(cyan, violet, step(0.72, vSeed));
    col = mix(col, white, step(0.95, vSeed) + vFlight * 0.35);
    gl_FragColor = vec4(col * (1.3 + vFlight * 1.4), core * vAlpha);
    #include <colorspace_fragment>
  }
`;

/**
 * The particle swarm that builds each hologram: it streams up from the projector on first load
 * and flows from one hologram's shape into the next whenever the page changes.
 */
export function Swarm({ count, root, frame, specKey, size = 1 }: { count: number; root: React.RefObject<THREE.Group | null>; frame: React.RefObject<THREE.Group | null>; specKey: string; size?: number }) {
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const from = new Float32Array(count * 3);
    const to = new Float32Array(count * 3);
    const seeds = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      // Start on the projector's disc.
      const r = Math.sqrt(Math.random()) * 1.25;
      const t = Math.random() * Math.PI * 2;
      from[i * 3] = Math.cos(t) * r;
      from[i * 3 + 1] = EMITTER_Y;
      from[i * 3 + 2] = Math.sin(t) * r;
      seeds[i] = Math.random();
    }
    to.set(from);
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    g.setAttribute("aFrom", new THREE.BufferAttribute(from, 3));
    g.setAttribute("aTo", new THREE.BufferAttribute(to, 3));
    g.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), 12);
    return g;
  }, [count]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: VERT,
        fragmentShader: FRAG,
        uniforms: {
          uTime: shared.uTime,
          uMorph: shared.uMorph,
          uRest: shared.uRest,
          uPixelRatio: shared.uPixelRatio,
          uPointer: shared.uPointer,
          uTouch: shared.uTouch,
          uSize: { value: size },
        },
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [size],
  );

  const scratch = useRef<Float32Array | null>(null);
  useEffect(() => {
    if (!root.current || !frame.current) return;
    const fromAttr = geometry.getAttribute("aFrom") as THREE.BufferAttribute;
    const toAttr = geometry.getAttribute("aTo") as THREE.BufferAttribute;
    if (!scratch.current || scratch.current.length !== count * 3) scratch.current = new Float32Array(count * 3);
    if (!sampleCloud(root.current, frame.current, scratch.current)) return;
    // The new flight starts where the previous one landed.
    (fromAttr.array as Float32Array).set(toAttr.array as Float32Array);
    (toAttr.array as Float32Array).set(scratch.current);
    fromAttr.needsUpdate = true;
    toAttr.needsUpdate = true;
  }, [specKey, count, geometry, root, frame]);

  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);

  return <points geometry={geometry} material={material} frustumCulled={false} />;
}
