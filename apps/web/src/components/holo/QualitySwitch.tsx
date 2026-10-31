"use client";

import { type Quality, useHolo } from "./store";

const OPTIONS: { value: Quality; label: string; hint: string }[] = [
  { value: "ultra", label: "Ultra", hint: "Bloom, colour fringing, film grain and 42,000 particles" },
  { value: "high", label: "High", hint: "Bloom and 18,000 particles" },
  { value: "eco", label: "Eco", hint: "No post-processing, 6,000 particles" },
];

export function QualitySwitch() {
  const quality = useHolo((s) => s.quality);
  const setQuality = useHolo((s) => s.setQuality);
  const webgl = useHolo((s) => s.webgl);
  if (webgl === "failed") return <span className="quality-off">3D unavailable in this browser</span>;
  return (
    <div className="quality" role="radiogroup" aria-label="Projection quality">
      {OPTIONS.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={quality === o.value} title={o.hint} className={quality === o.value ? "on" : undefined} onClick={() => setQuality(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
