"use client";

import { Html } from "@react-three/drei";

import { useHolo } from "./store";
import type { Callout } from "./types";

/** Annotated-specimen labels: a leader line from a point on the projection to a reading. */
export function Callouts({ items }: { items: Callout[] }) {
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

/** Hover read-out for whatever the pointer is over. */
export function HoverTip() {
  const hover = useHolo((s) => s.hover);
  if (!hover) return null;
  return (
    <Html position={hover.position} zIndexRange={[20, 10]} style={{ pointerEvents: "none" }}>
      <div className="holo-tip" role="status">
        <strong>{hover.title}</strong>
        <span>{hover.detail}</span>
      </div>
    </Html>
  );
}

/** Small always-on label (used for scales such as E0–E5 and lifecycle stations). */
export function Tag({ position, children, tone = "live" }: { position: [number, number, number]; children: string; tone?: string }) {
  return (
    <Html position={position} center zIndexRange={[4, 0]} style={{ pointerEvents: "none" }}>
      <span className={`holo-tag tone-${tone}`} aria-hidden>
        {children}
      </span>
    </Html>
  );
}
