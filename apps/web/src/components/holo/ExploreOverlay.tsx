"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, useTransition } from "react";

import { type ActionResult, runHoloAction } from "@/app/holo-actions";

import { captureFrame, cameraCommand } from "./Controls";
import { listTargets, selectTarget } from "./interact";
import { useHolo } from "./store";
import type { Target, TargetAction } from "./types";

const SPEEDS = [
  { value: 0, label: "Paused" },
  { value: 0.25, label: "0.25×" },
  { value: 0.5, label: "0.5×" },
  { value: 1, label: "1×" },
  { value: 2, label: "2×" },
];

const SCENE_TITLES: Record<string, string> = {
  core: "Registry helix",
  pipeline: "Run spiral",
  ladder: "Evidence tower",
  lifecycle: "Model lifecycle and AGE-X gauge",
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

function Icon({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 20 20" aria-hidden>
      <path d={d} />
    </svg>
  );
}

/** Opens explore mode from a page; also available with the E key. */
export function ExploreButton({ className = "btn" }: { className?: string }) {
  const setExplore = useHolo((s) => s.setExplore);
  const webgl = useHolo((s) => s.webgl);
  if (webgl === "failed") return null;
  return (
    <button type="button" className={className} onClick={() => setExplore(true)}>
      Explore in 3D
    </button>
  );
}

function ActionButton({ action }: { action: TargetAction }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const router = useRouter();
  return (
    <div className="xp-action">
      <button
        type="button"
        className="btn"
        disabled={pending}
        onClick={() =>
          start(async () => {
            const r = await runHoloAction({ kind: action.kind, id: action.id });
            setResult(r);
            if (r.ok && (action.kind === "rerun" || action.kind === "cancel" || action.kind === "qc" || action.kind === "claim")) router.refresh();
          })
        }
      >
        {pending ? "Working…" : action.label}
      </button>
      {result ? (
        <div className={`xp-result ${result.ok ? "ok" : "bad"}`} role="status">
          <p>{result.message}</p>
          {result.rows?.length ? (
            <dl>
              {result.rows.map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function InfoPanel({ target, onClose, onList }: { target: Target; onClose: () => void; onList: (href: string) => void }) {
  const readOnly = useHolo((s) => s.readOnly);
  return (
    <aside className="xp-panel" aria-label={`About ${target.title}`}>
      <div className="xp-panel-head">
        <div>
          {target.kind ? <p className="xp-kind">{target.kind}</p> : null}
          <h2>{target.title}</h2>
        </div>
        <button type="button" className="xp-icon" onClick={onClose} aria-label="Close panel">
          <Icon d="M5 5l10 10M15 5L5 15" />
        </button>
      </div>
      <p className="xp-detail">{target.detail}</p>
      {target.rows?.length ? (
        <dl className="xp-rows">
          {target.rows.map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      {target.body ? <p className="xp-body">{target.body}</p> : null}
      <div className="xp-panel-actions">
        <button type="button" className="btn" onClick={() => selectTarget(target.id)}>
          Fly to it
        </button>
        {target.href ? (
          <button type="button" className="btn" onClick={() => onList(target.href!)}>
            {target.hrefLabel ?? "Show in the list"}
          </button>
        ) : null}
      </div>
      {readOnly ? null : target.actions?.map((a) => <ActionButton key={`${a.kind}-${a.id}`} action={a} />)}
    </aside>
  );
}

/** Everything around the hologram while exploring: toolbar, search, information panel, shortcuts. */
export function ExploreOverlay() {
  const router = useRouter();
  const explore = useHolo((s) => s.explore);
  const setExplore = useHolo((s) => s.setExplore);
  const selected = useHolo((s) => s.selected);
  const setSelected = useHolo((s) => s.setSelected);
  const labels = useHolo((s) => s.labels);
  const setLabels = useHolo((s) => s.setLabels);
  const autoRotate = useHolo((s) => s.autoRotate);
  const setAutoRotate = useHolo((s) => s.setAutoRotate);
  const speed = useHolo((s) => s.speed);
  const setSpeed = useHolo((s) => s.setSpeed);
  const scene = useHolo((s) => s.spec?.scene);
  const version = useHolo((s) => s.targetsVersion);
  const [query, setQuery] = useState("");
  const [full, setFull] = useState(false);
  const [shot, setShot] = useState(false);
  const search = useRef<HTMLInputElement>(null);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const targets = useMemo(() => listTargets(), [version, explore]);
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return targets.filter((t) => `${t.target.title} ${t.target.kind ?? ""} ${t.target.detail}`.toLowerCase().includes(q)).slice(0, 8);
  }, [query, targets]);

  useEffect(() => {
    document.body.classList.toggle("exploring", explore);
    return () => document.body.classList.remove("exploring");
  }, [explore]);

  useEffect(() => {
    const onFull = () => setFull(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onFull);
    return () => document.removeEventListener("fullscreenchange", onFull);
  }, []);

  const step = (dir: 1 | -1) => {
    const list = listTargets();
    if (!list.length) return;
    const i = selected ? list.findIndex((e) => e.target.id === selected.id) : -1;
    const next = list[(i + dir + list.length) % list.length];
    selectTarget(next.target.id);
  };

  const toggleFull = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen?.();
  };

  const screenshot = async () => {
    setShot(true);
    const url = await captureFrame();
    const a = document.createElement("a");
    a.href = url;
    a.download = `genesis-x-${scene ?? "hologram"}-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.png`;
    a.click();
    window.setTimeout(() => setShot(false), 600);
  };

  const exit = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    setExplore(false);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement | null)?.closest("input, textarea, select");
      if (!explore) {
        if (!typing && (e.key === "e" || e.key === "E") && !e.metaKey && !e.ctrlKey && !e.altKey) setExplore(true);
        return;
      }
      if (e.key === "Escape") {
        if (typing) (e.target as HTMLElement).blur();
        else if (selected) setSelected(null);
        else exit();
        return;
      }
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toLowerCase();
      const map: Record<string, () => void> = {
        "+": () => cameraCommand("in"),
        "=": () => cameraCommand("in"),
        "-": () => cameraCommand("out"),
        _: () => cameraCommand("out"),
        r: () => cameraCommand("reset"),
        "0": () => cameraCommand("reset"),
        a: () => cameraCommand("left"),
        d: () => cameraCommand("right"),
        w: () => cameraCommand("up"),
        s: () => cameraCommand("down"),
        arrowleft: () => step(-1),
        arrowright: () => step(1),
        l: () => setLabels(!labels),
        " ": () => setAutoRotate(!autoRotate),
        f: toggleFull,
        p: () => void screenshot(),
        "/": () => search.current?.focus(),
      };
      const fn = map[k];
      if (fn) {
        e.preventDefault();
        fn();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!explore) return null;
  return (
    <div className="xp" role="region" aria-label="Hologram explorer">
      <div className="xp-top">
        <div className="xp-title">
          <p className="xp-kind">Exploring</p>
          <h2>{scene ? SCENE_TITLES[scene] : "Hologram"}</h2>
          <p className="xp-hint">
            <span>Drag to rotate</span>
            <span>Scroll or pinch to zoom</span>
            <span>Right-drag to pan</span>
            <span>Click an object for details</span>
          </p>
        </div>
        <div className="xp-search">
          <label htmlFor="xp-search" className="sr-only">Find an object in the hologram</label>
          <input
            id="xp-search"
            ref={search}
            type="search"
            placeholder={`Find among ${targets.length} objects (press /)`}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && matches[0]) {
                selectTarget(matches[0].target.id);
                setQuery("");
              }
            }}
            autoComplete="off"
          />
          {matches.length ? (
            <ul className="xp-matches">
              {matches.map((m) => (
                <li key={m.target.id}>
                  <button
                    type="button"
                    onClick={() => {
                      selectTarget(m.target.id);
                      setQuery("");
                    }}
                  >
                    <strong>{m.target.title}</strong>
                    <span>{m.target.kind ?? m.target.detail}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <button type="button" className="btn xp-exit" onClick={exit}>
          Exit (Esc)
        </button>
      </div>

      {selected ? (
        <InfoPanel
          target={selected}
          onClose={() => setSelected(null)}
          onList={(href) => {
            setExplore(false);
            router.push(href);
          }}
        />
      ) : null}

      <div className="xp-bar" role="toolbar" aria-label="Camera and projection controls">
        <button type="button" className="xp-icon" onClick={() => step(-1)} title="Previous object (←)" aria-label="Previous object">
          <Icon d="M12 4l-6 6 6 6" />
        </button>
        <button type="button" className="xp-icon" onClick={() => step(1)} title="Next object (→)" aria-label="Next object">
          <Icon d="M8 4l6 6-6 6" />
        </button>
        <span className="xp-sep" />
        <button type="button" className="xp-icon" onClick={() => cameraCommand("in")} title="Zoom in (+)" aria-label="Zoom in">
          <Icon d="M10 4v12M4 10h12" />
        </button>
        <button type="button" className="xp-icon" onClick={() => cameraCommand("out")} title="Zoom out (−)" aria-label="Zoom out">
          <Icon d="M4 10h12" />
        </button>
        <button type="button" className="xp-icon" onClick={() => cameraCommand("reset")} title="Reset view (R)" aria-label="Reset view">
          <Icon d="M4 10a6 6 0 1 0 2-4.5M4 3v3h3" />
        </button>
        <button type="button" className={`xp-icon${autoRotate ? " on" : ""}`} onClick={() => setAutoRotate(!autoRotate)} title="Auto-rotate (Space)" aria-pressed={autoRotate} aria-label="Auto-rotate">
          <Icon d="M16 10a6 6 0 0 1-11 3.3M4 10a6 6 0 0 1 11-3.3M15 3v4h-4M5 17v-4h4" />
        </button>
        <span className="xp-sep" />
        <label className="xp-speed">
          <span className="sr-only">Hologram speed</span>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} title="Animation speed: slow motion or pause">
            {SPEEDS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className={`xp-icon${labels ? " on" : ""}`} onClick={() => setLabels(!labels)} title="Labels (L)" aria-pressed={labels} aria-label="Labels">
          <Icon d="M3 6h9l4 4-4 4H3z" />
        </button>
        <button type="button" className={`xp-icon${full ? " on" : ""}`} onClick={toggleFull} title="Full screen (F)" aria-pressed={full} aria-label="Full screen">
          <Icon d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4" />
        </button>
        <button type="button" className="xp-icon" onClick={() => void screenshot()} title="Save a screenshot (P)" aria-label="Save a screenshot" disabled={shot}>
          <Icon d="M3 6h3l1.5-2h5L14 6h3v10H3zM10 13.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6z" />
        </button>
      </div>
      {shot ? <div className="xp-flash" aria-hidden /> : null}
    </div>
  );
}

