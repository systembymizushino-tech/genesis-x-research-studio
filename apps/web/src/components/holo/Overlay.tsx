"use client";

import { Html } from "@react-three/drei";

import { selectTarget, useInteract } from "./interact";
import { useHolo } from "./store";
import type { Callout, Target } from "./types";

/** Annotated-specimen labels: a leader line from a point on the projection to a reading. */
export function Callouts({ items }: { items: Callout[] }) {
  const labels = useHolo((s) => s.labels);
  const explore = useHolo((s) => s.explore);
  // Readings belong to the page layout; while exploring, the information panel takes over.
  if (!labels || explore) return null;
  return (
    <>
      {items.map((c) => (
        <Html key={c.id} position={c.anchor} zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
          <div className={`callout callout-${c.side ?? "right"} tone-${c.tone ?? "live"}`} aria-hidden>
            <span className="callout-dot" />
            <span className="callout-line" />
            <span className="callout-body">
              <span className="callout-value">{c.value}</span>
              <span className="callout-label">{c.label}</span>
            </span>
          </div>
        </Html>
      ))}
    </>
  );
}

/**
 * Small label on the projection. With `info` it becomes a button that opens the information
 * panel and flies the camera to that part.
 */
export function Tag({ position, children, tone = "live", info }: { position: [number, number, number]; children: string; tone?: string; info?: Target }) {
  const labels = useHolo((s) => s.labels);
  const interact = useInteract();
  const handlers = info ? interact(info) : null;
  if (!labels && !info) return null;
  return (
    <group position={position} ref={handlers?.ref}>
      {labels ? (
        <Html center zIndexRange={[4, 0]} style={{ pointerEvents: "none" }}>
          {info ? (
            <button type="button" className={`holo-tag holo-tag-button tone-${tone}`} onClick={() => selectTarget(info.id)} title={`About: ${info.title}`}>
              {children}
            </button>
          ) : (
            <span className={`holo-tag tone-${tone}`} aria-hidden>
              {children}
            </span>
          )}
        </Html>
      ) : null}
    </group>
  );
}
