"use client";

import { useMemo, useState } from "react";

/* Scatter and strip charts for the ageing atlas and the age-associated genes pages. Series colours are the
   validated dark-surface categorical steps (lib/chartColors.ts). Points are hoverable and keyboard-focusable
   in small sets; large sets (over 300 points) show a tooltip for the nearest point under the pointer. */

const W = 560;
const H = 300;
const M = { l: 52, r: 16, t: 14, b: 42 };

export interface Pt { x: number; y: number; color: string; lines: string[]; ring?: boolean; label?: string }

interface Tip { x: number; y: number; lines: string[] }

function Tooltip({ tip }: { tip: Tip | null }) {
  if (!tip) return null;
  return (
    <div className="chart-tip" style={{ left: `${(tip.x / W) * 100}%`, top: `${(tip.y / H) * 100}%` }} role="status">
      {tip.lines.map((l) => <div key={l}>{l}</div>)}
    </div>
  );
}

function ticks(lo: number, hi: number, n = 5) {
  const step = Math.pow(10, Math.floor(Math.log10((hi - lo) / n)));
  const nice = [1, 2, 2.5, 5, 10].map((m) => m * step).find((s) => (hi - lo) / s <= n) ?? step * 10;
  const out: number[] = [];
  for (let v = Math.ceil(lo / nice) * nice; v <= hi + 1e-9; v += nice) out.push(Number(v.toFixed(6)));
  return out;
}

export function Scatter({ points, xLabel, yLabel, caption, identity = false, vlines = [], hline, legend = [], domain }: {
  points: Pt[]; xLabel: string; yLabel: string; caption: string; identity?: boolean; vlines?: number[]; hline?: number;
  legend?: { label: string; color: string }[]; domain?: { x?: [number, number]; y?: [number, number] };
}) {
  const [tip, setTip] = useState<Tip | null>(null);
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const pad = (lo: number, hi: number) => [lo - (hi - lo) * 0.04, hi + (hi - lo) * 0.04] as [number, number];
  const [x0, x1] = domain?.x ?? pad(Math.min(...xs, identity ? Math.min(...ys) : Infinity), Math.max(...xs, identity ? Math.max(...ys) : -Infinity));
  const [y0, y1] = domain?.y ?? (identity ? [x0, x1] : pad(Math.min(...ys, hline ?? Infinity), Math.max(...ys, hline ?? -Infinity)));
  const px = (v: number) => M.l + ((v - x0) / (x1 - x0 || 1)) * (W - M.l - M.r);
  const py = (v: number) => H - M.b - ((v - y0) / (y1 - y0 || 1)) * (H - M.t - M.b);
  const dense = points.length > 300;
  const projected = useMemo(() => points.map((p) => ({ ...p, cx: px(p.x), cy: py(p.y) })), [points, x0, x1, y0, y1]); // eslint-disable-line react-hooks/exhaustive-deps
  const nearest = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const mx = ((e.clientX - box.left) / box.width) * W;
    const my = ((e.clientY - box.top) / box.height) * H;
    let best = -1;
    let bd = 14 * 14;
    projected.forEach((p, i) => {
      const d = (p.cx - mx) ** 2 + (p.cy - my) ** 2;
      if (d < bd) {
        bd = d;
        best = i;
      }
    });
    setTip(best >= 0 ? { x: projected[best].cx, y: projected[best].cy, lines: projected[best].lines } : null);
  };
  return (
    <figure className="chart">
      {legend.length ? <div className="chart-legend">{legend.map((l) => <span key={l.label}><i style={{ background: l.color }} />{l.label}</span>)}</div> : null}
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onPointerMove={dense ? nearest : undefined} onPointerLeave={() => setTip(null)}>
          {ticks(y0, y1).map((v) => (
            <g key={`y${v}`}>
              <line className="chart-grid" x1={M.l} x2={W - M.r} y1={py(v)} y2={py(v)} />
              <text className="chart-tick" x={M.l - 8} y={py(v) + 3} textAnchor="end">{v}</text>
            </g>
          ))}
          {ticks(x0, x1).map((v) => <text key={`x${v}`} className="chart-tick" x={px(v)} y={H - M.b + 16} textAnchor="middle">{v}</text>)}
          {identity ? <line className="chart-cross" x1={px(Math.max(x0, y0))} y1={py(Math.max(x0, y0))} x2={px(Math.min(x1, y1))} y2={py(Math.min(x1, y1))} /> : null}
          {vlines.map((v) => <line key={`v${v}`} className="chart-cross" x1={px(v)} x2={px(v)} y1={M.t} y2={H - M.b} />)}
          {hline !== undefined ? <line className="chart-cross" x1={M.l} x2={W - M.r} y1={py(hline)} y2={py(hline)} /> : null}
          {projected.map((p, i) => (
            <circle key={i} cx={p.cx} cy={p.cy} r={dense ? 2.2 : 3.6} fill={p.ring ? "none" : p.color} stroke={p.color} strokeWidth={p.ring ? 1.4 : 0} opacity={dense ? 0.75 : 0.9}
              {...(dense ? {} : { tabIndex: 0, "aria-label": p.lines.join(". "), onPointerEnter: () => setTip({ x: p.cx, y: p.cy, lines: p.lines }), onFocus: () => setTip({ x: p.cx, y: p.cy, lines: p.lines }) })} />
          ))}
          {projected.filter((p) => p.label).map((p) => <text key={`l${p.label}`} className="chart-point-label" x={p.cx + 5} y={p.cy - 5}>{p.label}</text>)}
          <text className="chart-axis" x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle">{xLabel}</text>
          <text className="chart-axis" transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle">{yLabel}</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}

/** Values per group as jittered strips with the group mean; for acceleration by sex or site. */
export function Strips({ groups, yLabel, caption, zero = true }: { groups: { label: string; values: number[]; color: string }[]; yLabel: string; caption: string; zero?: boolean }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const all = groups.flatMap((g) => g.values);
  const lo = Math.min(...all, zero ? 0 : Infinity);
  const hi = Math.max(...all, zero ? 0 : -Infinity);
  const y0 = lo - (hi - lo) * 0.05;
  const y1 = hi + (hi - lo) * 0.05;
  const py = (v: number) => H - M.b - ((v - y0) / (y1 - y0 || 1)) * (H - M.t - M.b);
  const band = (W - M.l - M.r) / Math.max(groups.length, 1);
  return (
    <figure className="chart">
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onPointerLeave={() => setTip(null)}>
          {ticks(y0, y1).map((v) => (
            <g key={v}>
              <line className="chart-grid" x1={M.l} x2={W - M.r} y1={py(v)} y2={py(v)} />
              <text className="chart-tick" x={M.l - 8} y={py(v) + 3} textAnchor="end">{v}</text>
            </g>
          ))}
          {zero ? <line className="chart-cross" x1={M.l} x2={W - M.r} y1={py(0)} y2={py(0)} /> : null}
          {groups.map((g, gi) => {
            const cx = M.l + band * (gi + 0.5);
            const mean = g.values.reduce((a, b) => a + b, 0) / Math.max(g.values.length, 1);
            const lines = [`${g.label}: n = ${g.values.length}`, `mean ${mean.toFixed(2)}`];
            return (
              <g key={g.label}>
                {g.values.map((v, i) => {
                  const jitter = (((i * 2654435761) % 1000) / 1000 - 0.5) * band * 0.5;
                  return <circle key={i} cx={cx + jitter} cy={py(v)} r={1.8} fill={g.color} opacity={0.55} />;
                })}
                <line x1={cx - band * 0.3} x2={cx + band * 0.3} y1={py(mean)} y2={py(mean)} stroke="#f3f7ff" strokeWidth={2.5} />
                <rect x={cx - band * 0.35} y={M.t} width={band * 0.7} height={H - M.t - M.b} fill="transparent" tabIndex={0} aria-label={lines.join(". ")}
                  onPointerEnter={() => setTip({ x: cx, y: py(mean), lines })} onFocus={() => setTip({ x: cx, y: py(mean), lines })} />
                <text className="chart-tick" x={cx} y={H - M.b + 16} textAnchor="middle">{g.label}</text>
              </g>
            );
          })}
          <text className="chart-axis" transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle">{yLabel}</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}
