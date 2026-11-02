"use client";

import { useMemo, useRef, useState } from "react";

/* Charts for the lab page. Series colours are the validated dark-surface steps used by the plate map. */

export const SERIES = { a: "#1ba6b8", b: "#d55181", start: "#9085e9", best: "#f3f7ff" };

const W = 560;
const H = 250;
const M = { l: 52, r: 16, t: 14, b: 36 };

interface Tip {
  x: number;
  y: number;
  lines: string[];
}

function Tooltip({ tip }: { tip: Tip | null }) {
  if (!tip) return null;
  return (
    <div className="chart-tip" style={{ left: `${(tip.x / W) * 100}%`, top: `${(tip.y / H) * 100}%` }} role="status">
      {tip.lines.map((l) => <div key={l}>{l}</div>)}
    </div>
  );
}

function fmt(v: number) {
  if (v === 0) return "0";
  const a = Math.abs(v);
  return a >= 100 ? v.toFixed(0) : a >= 1 ? v.toFixed(2) : a >= 0.01 ? v.toFixed(3) : v.toExponential(1);
}

export interface Band {
  name: string;
  color: string;
  mid: number[];
  lo?: number[];
  hi?: number[];
}

/** Lines over an index axis with optional bands; log or linear y. A crosshair reads every series at one x. */
export function BandChart({ series, xLabel, yLabel, log = false, xs, caption }: { series: Band[]; xLabel: string; yLabel: string; log?: boolean; xs?: number[]; caption: string }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const n = Math.max(...series.map((s) => s.mid.length));
  const X = xs ?? Array.from({ length: n }, (_, i) => i + 1);
  const all = series.flatMap((s) => [...s.mid, ...(s.lo ?? []), ...(s.hi ?? [])]).filter((v) => Number.isFinite(v));
  const floor = log ? Math.max(Math.min(...all.filter((v) => v > 0)), 1e-6) : Math.min(...all);
  const tf = (v: number) => (log ? Math.log10(Math.max(v, floor)) : v);
  const lo = log ? Math.floor(tf(floor)) : Math.min(0, ...all);
  const hi = log ? Math.ceil(tf(Math.max(...all))) : Math.max(...all) * 1.05;
  const x0 = X[0];
  const x1 = X[X.length - 1];
  const px = (x: number) => M.l + ((x - x0) / Math.max(x1 - x0, 1e-9)) * (W - M.l - M.r);
  const py = (v: number) => H - M.b - ((tf(v) - lo) / Math.max(hi - lo, 1e-9)) * (H - M.t - M.b);
  const ticks = log ? Array.from({ length: hi - lo + 1 }, (_, i) => 10 ** (lo + i)) : Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) * i) / 4);
  const xticks = useMemo(() => {
    const step = Math.max(1, Math.round((x1 - x0) / 6));
    const out: number[] = [];
    for (let v = x0; v <= x1 + 1e-9; v += step) out.push(v);
    return out;
  }, [x0, x1]);
  const path = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${px(X[i]).toFixed(1)},${py(v).toFixed(1)}`).join("");
  const area = (a: number[], b: number[]) => `${path(a)}${b.map((v, i) => [i, v] as const).reverse().map(([i, v]) => `L${px(X[i]).toFixed(1)},${py(v).toFixed(1)}`).join("")}Z`;
  const move = (e: React.MouseEvent<SVGSVGElement>) => {
    const box = svg.current?.getBoundingClientRect();
    if (!box) return;
    const x = ((e.clientX - box.left) / box.width) * W;
    let i = 0;
    for (let k = 0; k < X.length; k++) if (Math.abs(px(X[k]) - x) < Math.abs(px(X[i]) - x)) i = k;
    setTip({ x: px(X[i]), y: M.t + 6, lines: [`${xLabel} ${Number.isInteger(X[i]) ? X[i] : fmt(X[i])}`, ...series.map((s) => `${s.name}: ${fmt(s.mid[i])}${s.lo && s.hi ? ` (${fmt(s.lo[i])}–${fmt(s.hi[i])})` : ""}`)] });
  };
  return (
    <figure className="chart">
      <div className="chart-legend">
        {series.map((s) => <span key={s.name}><i style={{ background: s.color }} />{s.name}</span>)}
      </div>
      <div className="chart-box">
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onMouseMove={move} onMouseLeave={() => setTip(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={M.l} x2={W - M.r} y1={py(t)} y2={py(t)} className="chart-grid" />
              <text x={M.l - 8} y={py(t) + 4} className="chart-tick" textAnchor="end">{fmt(t)}</text>
            </g>
          ))}
          {xticks.map((t) => <text key={t} x={px(t)} y={H - M.b + 16} className="chart-tick" textAnchor="middle">{X.every(Number.isInteger) ? String(Math.round(t)) : fmt(t)}</text>)}
          <text x={(M.l + W - M.r) / 2} y={H - 4} className="chart-axis" textAnchor="middle">{xLabel}</text>
          <text x={12} y={(M.t + H - M.b) / 2} className="chart-axis" textAnchor="middle" transform={`rotate(-90 12 ${(M.t + H - M.b) / 2})`}>{yLabel}</text>
          {series.map((s) => (s.lo && s.hi ? <path key={`${s.name}-band`} d={area(s.lo, s.hi)} fill={s.color} opacity={0.16} /> : null))}
          {series.map((s) => <path key={s.name} d={path(s.mid)} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" />)}
          {series.map((s) => (
            <text key={`${s.name}-label`} x={px(X[s.mid.length - 1]) - 4} y={py(s.mid[s.mid.length - 1]) - 7} className="chart-direct" textAnchor="end">{s.name}</text>
          ))}
          {tip ? <line x1={tip.x} x2={tip.x} y1={M.t} y2={H - M.b} className="chart-cross" /> : null}
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}

/** A test function as a heatmap (brighter = closer to the minimum) with the optimiser's evaluations numbered in order. */
export function SurfaceMap({ x, y, z, minimum, points, initial, method, caption }: {
  x: number[]; y: number[]; z: number[][]; minimum: number; points: [number, number, number][]; initial: number; method: string; caption: string;
}) {
  const [tip, setTip] = useState<Tip | null>(null);
  const S = 250;
  const pad = 30;
  const nx = x.length;
  const ny = y.length;
  const lv = (v: number) => Math.log10(Math.max(v - minimum, 0) + 0.01);
  const flat = z.flat().map(lv);
  const lo = Math.min(...flat);
  const hi = Math.max(...flat);
  const cw = S / nx;
  const ch = S / ny;
  const toX = (v: number) => pad + ((v - x[0]) / (x[nx - 1] - x[0])) * S;
  const toY = (v: number) => pad + S - ((v - y[0]) / (y[ny - 1] - y[0])) * S;
  const best = points.reduce((b, p, i) => (p[2] < points[b][2] ? i : b), 0);
  const shade = (v: number) => {
    const t = 1 - (lv(v) - lo) / Math.max(hi - lo, 1e-9); // 1 at the minimum
    const l = 12 + 62 * t;
    return `hsl(250 60% ${l.toFixed(0)}%)`;
  };
  return (
    <figure className="chart">
      <div className="chart-legend">
        <span><i style={{ background: SERIES.start }} />Latin hypercube start</span>
        <span><i style={{ background: method === "random" ? SERIES.b : SERIES.a }} />{method === "random" ? "Random search" : "Chosen by expected improvement"}</span>
        <span><i className="ring" />Best found</span>
      </div>
      <div className="chart-box" style={{ maxWidth: 420 }}>
        <svg viewBox={`0 0 ${S + pad * 2} ${S + pad * 2}`} role="img" aria-label={caption} onMouseLeave={() => setTip(null)}>
          {z.map((row, j) => row.map((v, i) => (
            <rect key={`${i}-${j}`} x={pad + i * cw} y={pad + S - (j + 1) * ch} width={cw + 0.4} height={ch + 0.4} fill={shade(v)}
              onMouseEnter={() => setTip({ x: ((pad + i * cw) / (S + 2 * pad)) * W, y: ((pad + S - j * ch) / (S + 2 * pad)) * H, lines: [`x ${fmt(x[i])}, y ${fmt(y[j])}`, `value ${fmt(v)}`] })} />
          )))}
          {points.map(([px, py, v], i) => {
            const isStart = method !== "random" && i < initial;
            return (
              <g key={i} onMouseEnter={() => setTip({ x: (toX(px) / (S + 2 * pad)) * W, y: (toY(py) / (S + 2 * pad)) * H, lines: [`Evaluation ${i + 1}${isStart ? " (start)" : ""}`, `value ${fmt(v)}, ${fmt(v - minimum)} above the minimum`] })}>
                <circle cx={toX(px)} cy={toY(py)} r={i === best ? 7 : 4.5} fill={isStart ? SERIES.start : method === "random" ? SERIES.b : SERIES.a} stroke="#0a1426" strokeWidth={1.5} />
                {i === best ? <circle cx={toX(px)} cy={toY(py)} r={10} fill="none" stroke={SERIES.best} strokeWidth={1.5} /> : null}
                <text x={toX(px) + 7} y={toY(py) - 6} className="chart-point-label">{i + 1}</text>
              </g>
            );
          })}
          <rect x={pad} y={pad} width={S} height={S} fill="none" className="chart-frame" />
          <text x={pad} y={S + pad + 18} className="chart-tick">{fmt(x[0])}</text>
          <text x={pad + S} y={S + pad + 18} className="chart-tick" textAnchor="end">{fmt(x[nx - 1])}</text>
          <text x={pad - 6} y={pad + S} className="chart-tick" textAnchor="end">{fmt(y[0])}</text>
          <text x={pad - 6} y={pad + 8} className="chart-tick" textAnchor="end">{fmt(y[ny - 1])}</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}
