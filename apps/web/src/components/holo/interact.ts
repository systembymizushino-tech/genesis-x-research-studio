"use client";

import type { ThreeEvent } from "@react-three/fiber";
import * as THREE from "three";

import { sound } from "./audio";
import { useHolo } from "./store";
import type { Target } from "./types";

export type { Target } from "./types";

/** Global motion multiplier: 0 when the visitor prefers reduced motion, otherwise the chosen speed. */
export const motion = { scale: 1 };

// ------------------------------------------------------------------ registry of clickable objects

interface Entry {
  target: Target;
  object: THREE.Object3D;
}

const registry = new Map<string, Entry>();
let bumpQueued = false;

function bump() {
  if (bumpQueued) return;
  bumpQueued = true;
  queueMicrotask(() => {
    bumpQueued = false;
    useHolo.getState().bumpTargets();
  });
}

/** Every clickable object currently projected, in a stable order (for search and next/previous). */
export function listTargets(): Entry[] {
  return [...registry.values()].filter((e) => e.object.parent);
}

export function focusOn(object: THREE.Object3D) {
  const box = new THREE.Box3().setFromObject(object);
  const sphere = box.isEmpty() ? new THREE.Sphere(object.getWorldPosition(new THREE.Vector3()), 0.4) : box.getBoundingSphere(new THREE.Sphere());
  const c = sphere.center;
  useHolo.getState().requestFocus([c.x, c.y, c.z], Math.max(0.9, Math.min(sphere.radius, 3)));
}

/** Select an object: open its information panel, enter explore mode and fly the camera to it. */
export function selectTarget(id: string) {
  const entry = registry.get(id);
  if (!entry) return;
  const state = useHolo.getState();
  state.setSelected(entry.target);
  if (!state.explore) state.setExplore(true);
  focusOn(entry.object);
  sound.tick();
}

/**
 * Select something that has no object of its own, such as one instance of an instanced mesh:
 * `object` stands in for it (for focus and "Fly to it"). The previous stand-in with the same
 * `group` is forgotten so search lists stay short.
 */
const standIns = new Map<string, string>();
export function selectStandIn(target: Target, object: THREE.Object3D, group: string) {
  const previous = standIns.get(group);
  if (previous && previous !== target.id) {
    const old = registry.get(previous);
    old?.object.removeFromParent();
    registry.delete(previous);
  }
  standIns.set(group, target.id);
  registry.set(target.id, { target, object });
  bump();
  selectTarget(target.id);
}

/** Pointer handlers plus a ref that registers the object for search, keyboard stepping and focus. */
export function useInteract() {
  const setHover = useHolo((s) => s.setHover);
  return (target: Target) => ({
    ref: (object: THREE.Object3D | null) => {
      if (object) {
        const existing = registry.get(target.id);
        if (!existing || existing.object !== object || existing.target !== target) {
          registry.set(target.id, { target, object });
          bump();
        }
      } else if (registry.get(target.id)) {
        registry.delete(target.id);
        bump();
      }
    },
    onPointerOver: (e: ThreeEvent<PointerEvent>) => {
      e.stopPropagation();
      document.body.style.cursor = "pointer";
      setHover({ id: target.id, title: target.title, detail: target.detail, position: [e.point.x, e.point.y, e.point.z] });
      sound.tick();
    },
    onPointerOut: () => {
      document.body.style.cursor = "";
      setHover(null);
    },
    onClick: (e: ThreeEvent<MouseEvent>) => {
      e.stopPropagation();
      document.body.style.cursor = "";
      setHover(null);
      if (!registry.has(target.id)) registry.set(target.id, { target, object: e.object });
      selectTarget(target.id);
    },
  });
}

export const STATUS_WORDS: Record<string, string> = {
  existing_verified: "verified",
  existing_unverified: "unverified",
  partially_implemented: "partially implemented",
  planned: "planned, not built yet",
  experimental: "experimental",
  validated_for_scope: "validated for its scope",
  retired: "retired",
  succeeded: "succeeded",
  failed: "failed",
  running: "running",
  queued: "queued",
  cancelled: "cancelled",
  requires_approval: "waiting for approval",
};

export function words(status: string) {
  return STATUS_WORDS[status] ?? status.replaceAll("_", " ");
}

export function when(value: string | null | undefined) {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}
