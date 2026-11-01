"use client";

import { useEffect, useState } from "react";

import { ExploreButton } from "./ExploreOverlay";
import { useHolo } from "./store";

const SCENE_NAMES: Record<string, string> = {
  core: "Registry helix",
  pipeline: "Run spiral",
  ladder: "Evidence tower",
  lifecycle: "Lifecycle and validation gauge",
  vault: "Dataset vault",
  chain: "Audit chain",
  dogma: "From gene to protein",
  genome: "Genome map",
  causal: "Falsification chamber",
  experiments: "Experiment decision tree",
  graph: "Knowledge graph and lineage",
  quantum: "Quantum bench",
  nosignal: "No signal",
};

const PARTICLES: Record<string, string> = { cinematic: "140k", ultra: "70k", high: "24k", eco: "none" };

/** Small projector read-out in the corner: what is projected and how fast it is rendering. */
export function Hud() {
  const fps = useHolo((s) => s.fps);
  const quality = useHolo((s) => s.quality);
  const scene = useHolo((s) => s.spec?.scene);
  const webgl = useHolo((s) => s.webgl);
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    const onScroll = () => setHidden(window.scrollY > 160);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  if (webgl !== "ok") return null;
  return (
    <aside className={`hud${hidden ? " hud-hidden" : ""}`} aria-label="Projection status">
      <span><b>{scene ? SCENE_NAMES[scene] : "Warming up"}</b></span>
      <span><b>{fps || "—"}</b> fps</span>
      <span><b>{PARTICLES[quality]}</b> particles</span>
      <ExploreButton className="hud-explore" />
    </aside>
  );
}
