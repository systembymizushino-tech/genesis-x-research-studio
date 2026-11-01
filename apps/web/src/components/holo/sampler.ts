"use client";

import * as THREE from "three";
import { MeshSurfaceSampler } from "three/examples/jsm/math/MeshSurfaceSampler.js";

/**
 * Turns whatever a scene drew into a point cloud: points on mesh surfaces (instanced meshes
 * included) and along line segments, weighted by area and length, in `frame`'s local space.
 * The particle swarm flies to these points, so every hologram assembles in its own shape.
 */

interface MeshEntry {
  kind: "mesh";
  sampler: MeshSurfaceSampler;
  matrix: THREE.Matrix4;
  weight: number;
}

interface LineEntry {
  kind: "line";
  segments: Float32Array; // already transformed into frame space: x0,y0,z0,x1,y1,z1,...
  cumulative: Float32Array;
  weight: number;
}

type Entry = MeshEntry | LineEntry;

const areaCache = new WeakMap<THREE.BufferGeometry, number>();
const samplerCache = new WeakMap<THREE.BufferGeometry, MeshSurfaceSampler>();

function geometryArea(geometry: THREE.BufferGeometry) {
  const cached = areaCache.get(geometry);
  if (cached !== undefined) return cached;
  const pos = geometry.getAttribute("position");
  const index = geometry.getIndex();
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const tri = new THREE.Triangle();
  let area = 0;
  const count = index ? index.count : pos.count;
  for (let i = 0; i + 2 < count; i += 3) {
    const ia = index ? index.getX(i) : i;
    const ib = index ? index.getX(i + 1) : i + 1;
    const ic = index ? index.getX(i + 2) : i + 2;
    a.fromBufferAttribute(pos, ia);
    b.fromBufferAttribute(pos, ib);
    c.fromBufferAttribute(pos, ic);
    tri.set(a, b, c);
    area += tri.getArea();
  }
  areaCache.set(geometry, area);
  return area;
}

function samplerFor(geometry: THREE.BufferGeometry) {
  let sampler = samplerCache.get(geometry);
  if (!sampler) {
    sampler = new MeshSurfaceSampler(new THREE.Mesh(geometry)).build();
    samplerCache.set(geometry, sampler);
  }
  return sampler;
}

function scaleSquared(m: THREE.Matrix4) {
  const s = new THREE.Vector3();
  m.decompose(new THREE.Vector3(), new THREE.Quaternion(), s);
  return Math.abs(s.x * s.y + s.y * s.z + s.z * s.x) / 3;
}

function collect(root: THREE.Object3D, frame: THREE.Object3D): Entry[] {
  root.updateWorldMatrix(true, true);
  frame.updateWorldMatrix(true, false);
  const toFrame = frame.matrixWorld.clone().invert();
  const entries: Entry[] = [];
  const instance = new THREE.Matrix4();
  root.traverse((obj) => {
    if (!obj.visible || obj.userData.noSample) return; // invisible hit areas are not part of the picture
    // Skip hidden ancestors (traverse visits children of invisible groups too).
    for (let p = obj.parent; p && p !== root; p = p.parent) if (!p.visible) return;
    const mesh = obj as THREE.Mesh;
    if ((obj as THREE.InstancedMesh).isInstancedMesh) {
      const im = obj as THREE.InstancedMesh;
      const geometry = im.geometry;
      const area = geometryArea(geometry);
      if (!area) return;
      const sampler = samplerFor(geometry);
      const base = toFrame.clone().multiply(im.matrixWorld);
      for (let i = 0; i < im.count; i++) {
        im.getMatrixAt(i, instance);
        const m = base.clone().multiply(instance);
        entries.push({ kind: "mesh", sampler, matrix: m, weight: area * scaleSquared(m) });
      }
      return;
    }
    if (mesh.isMesh && mesh.geometry) {
      const area = geometryArea(mesh.geometry);
      if (!area) return;
      const m = toFrame.clone().multiply(mesh.matrixWorld);
      entries.push({ kind: "mesh", sampler: samplerFor(mesh.geometry), matrix: m, weight: area * scaleSquared(m) });
      return;
    }
    const line = obj as THREE.LineSegments;
    if (line.isLineSegments && line.geometry) {
      const pos = line.geometry.getAttribute("position");
      if (!pos || pos.count < 2) return;
      const m = toFrame.clone().multiply(line.matrixWorld);
      const segments = new Float32Array(pos.count * 3);
      const cumulative = new Float32Array(pos.count / 2);
      const a = new THREE.Vector3();
      const b = new THREE.Vector3();
      let total = 0;
      for (let i = 0; i + 1 < pos.count; i += 2) {
        a.fromBufferAttribute(pos, i).applyMatrix4(m);
        b.fromBufferAttribute(pos, i + 1).applyMatrix4(m);
        segments.set([a.x, a.y, a.z, b.x, b.y, b.z], i * 3);
        total += a.distanceTo(b);
        cumulative[i / 2] = total;
      }
      if (total > 0) entries.push({ kind: "line", segments, cumulative, weight: total * 0.05 });
    }
  });
  return entries;
}

function search(cumulative: Float32Array, value: number) {
  let lo = 0;
  let hi = cumulative.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (cumulative[mid] < value) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** Fill `out` (length 3 * count) with points on `root`'s geometry, expressed in `frame`'s space. */
export function sampleCloud(root: THREE.Object3D, frame: THREE.Object3D, out: Float32Array) {
  const count = out.length / 3;
  const entries = collect(root, frame);
  if (!entries.length) return false;
  const cumulative = new Float32Array(entries.length);
  let total = 0;
  entries.forEach((e, i) => {
    total += e.weight;
    cumulative[i] = total;
  });
  const p = new THREE.Vector3();
  for (let i = 0; i < count; i++) {
    const e = entries[search(cumulative, Math.random() * total)];
    if (e.kind === "mesh") {
      e.sampler.sample(p);
      p.applyMatrix4(e.matrix);
    } else {
      const s = search(e.cumulative, Math.random() * e.cumulative[e.cumulative.length - 1]);
      const t = Math.random();
      const o = s * 6;
      p.set(
        e.segments[o] + (e.segments[o + 3] - e.segments[o]) * t,
        e.segments[o + 1] + (e.segments[o + 4] - e.segments[o + 1]) * t,
        e.segments[o + 2] + (e.segments[o + 5] - e.segments[o + 2]) * t,
      );
    }
    out[i * 3] = p.x;
    out[i * 3 + 1] = p.y;
    out[i * 3 + 2] = p.z;
  }
  return true;
}
