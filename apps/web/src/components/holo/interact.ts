"use client";

import type { ThreeEvent } from "@react-three/fiber";

import { sound } from "./audio";
import { useHolo } from "./store";

/** Global motion multiplier: 0 when the visitor prefers reduced motion. */
export const motion = { scale: 1 };

export interface Target {
  id: string;
  title: string;
  detail: string;
  href?: string;
}

/** Pointer handlers that drive the hover read-out and optional navigation. */
export function useInteract() {
  const setHover = useHolo((s) => s.setHover);
  const navigate = useHolo((s) => s.navigate);
  return (target: Target) => ({
    onPointerOver: (e: ThreeEvent<PointerEvent>) => {
      e.stopPropagation();
      document.body.style.cursor = target.href ? "pointer" : "default";
      setHover({ id: target.id, title: target.title, detail: target.detail, position: [e.point.x, e.point.y, e.point.z] });
      sound.tick();
    },
    onPointerOut: () => {
      document.body.style.cursor = "";
      setHover(null);
    },
    onClick: (e: ThreeEvent<MouseEvent>) => {
      if (!target.href) return;
      e.stopPropagation();
      document.body.style.cursor = "";
      setHover(null);
      navigate(target.href);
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
