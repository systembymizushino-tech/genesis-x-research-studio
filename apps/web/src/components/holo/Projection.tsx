"use client";

import { useEffect } from "react";

import { useHolo } from "./store";
import type { SceneSpec } from "./types";

/** Rendered by each page: hands that page's live data to the persistent projection. */
export function Projection({ spec }: { spec: SceneSpec }) {
  const setSpec = useHolo((s) => s.setSpec);
  const key = JSON.stringify(spec);
  useEffect(() => {
    setSpec(spec, key);
    // `key` captures every value in `spec`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, setSpec]);
  return null;
}

/** Table rows and list items that light up their counterpart in the projection on hover or focus. */
export function HighlightOnHover({ id, children, className, as = "tr" }: { id: string; children: React.ReactNode; className?: string; as?: "tr" | "li" | "div" }) {
  const setHighlight = useHolo((s) => s.setHighlight);
  const Tag = as;
  return (
    <Tag
      id={id}
      className={className}
      onMouseEnter={() => setHighlight(id)}
      onMouseLeave={() => setHighlight(null)}
      onFocus={() => setHighlight(id)}
      onBlur={() => setHighlight(null)}
    >
      {children}
    </Tag>
  );
}
