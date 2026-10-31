"use client";

import { type Quality, useHolo } from "./store";

const OPTIONS: { value: Quality; label: string; hint: string }[] = [
  { value: "cinematic", label: "Cinematic", hint: "Particle assembly, reflective floor, light rays, lens streak, film grading and 140,000 particles" },
  { value: "ultra", label: "Ultra", hint: "Particle assembly, bloom, colour fringing and film grain" },
  { value: "high", label: "High", hint: "Smaller particle assembly and bloom" },
  { value: "eco", label: "Eco", hint: "No particles or post-processing; for weak graphics" },
];

export function QualitySwitch() {
  const quality = useHolo((s) => s.quality);
  const setQuality = useHolo((s) => s.setQuality);
  const webgl = useHolo((s) => s.webgl);
  if (webgl === "failed") return <span className="quality-off">3D unavailable in this browser</span>;
  return (
    <>
      <div className="quality" role="radiogroup" aria-label="Projection quality">
        {OPTIONS.map((o) => (
          <button key={o.value} type="button" role="radio" aria-checked={quality === o.value} title={o.hint} className={quality === o.value ? "on" : undefined} onClick={() => setQuality(o.value)}>
            {o.label}
          </button>
        ))}
      </div>
      <select className="quality-select" aria-label="Projection quality" value={quality} onChange={(e) => setQuality(e.target.value as Quality)}>
        {OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </>
  );
}
