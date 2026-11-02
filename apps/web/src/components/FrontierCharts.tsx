"use client";

import { useRef, useState } from "react";

/* Charts for the frontier page: observed conformal coverage against its target, and set size against the error rate. */

export const SCORE_COLOR: Record<string, string> = { lac: "#1ba6b8", aps: "#d55181" };
const SCORE_NAME: Record<string, string> = { lac: "LAC (1 − p of the true stage)", aps: "APS (cumulative probability)" };

const W = 560;
const H = 250;
const M = { l: 52, r: 16, t: 14, b: 40 };

export interface CoveragePoint {
  score: string;
  alpha: number;
  coverage: number;
  lo: number;
  hi: number;
  covered: number;
  n: number;
  meanSize: number;
  empty: number;
  finite: boolean;
}

interface Tip { x: number; y: number; lines: string[] }

function Tooltip({ tip }: { tip: Tip | null }) {
  if (!tip) return null;
  return (
    <div className="chart-tip" style={{ left: `${(tip.x / W) * 100}%`, top: `${(tip.y / H) * 100}%` }} role="status">
      {tip.lines.map((l) => <div key={l}>{l}</div>)}
    </div>
  );
}

function Legend({ scores }: { scores: string[] }) {
  return (
    <div className="chart-legend">
      {scores.map((s) => <span key={s}><i style={{ background: SCORE_COLOR[s] ?? "#9085e9" }} />{SCORE_NAME[s] ?? s}</span>)}
    </div>
  );
}

/** Observed coverage per error rate with its 95% interval; the dashed line is the target 1 − α. */
export function CoverageChart({ points, caption }: { points: CoveragePoint[]; caption: string }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const alphas = [...new Set(points.map((p) => p.alpha))].sort((a, b) => a - b);
  const scores = [...new Set(points.map((p) => p.score))];
  const ax0 = Math.max(0, alphas[0] - 0.05);
  const ax1 = Math.min(1, alphas[alphas.length - 1] + 0.05);
  const ylo = Math.max(0, Math.floor(Math.min(...points.map((p) => p.lo), 1 - ax1) * 5) / 5); // the target line's lowest point is 1 - ax1
  const px = (a: number) => M.l + ((a - ax0) / (ax1 - ax0)) * (W - M.l - M.r);
  const py = (v: number) => H - M.b - ((v - ylo) / (1.02 - ylo)) * (H - M.t - M.b);
  const yticks = Array.from({ length: Math.round((1 - ylo) / 0.1) + 1 }, (_, i) => ylo + i * 0.1);
  const offset = (s: string) => (scores.indexOf(s) - (scores.length - 1) / 2) * 12;
  return (
    <figure className="chart">
      <Legend scores={scores} />
      <div className="chart-box">
        <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onPointerLeave={() => setTip(null)}>
          {yticks.map((v) => (
            <g key={v}>
              <line className="chart-grid" x1={M.l} x2={W - M.r} y1={py(v)} y2={py(v)} />
              <text className="chart-tick" x={M.l - 8} y={py(v) + 3} textAnchor="end">{v.toFixed(1)}</text>
            </g>
          ))}
          {alphas.map((a) => <text key={a} className="chart-tick" x={px(a)} y={H - M.b + 16} textAnchor="middle">{a.toFixed(2)}</text>)}
          <line className="chart-cross" x1={px(ax0)} y1={py(1 - ax0)} x2={px(ax1)} y2={py(1 - ax1)} />
          <text className="chart-direct" x={px(ax1) - 4} y={py(1 - ax1) - 6} textAnchor="end">target 1 − α</text>
          {points.map((p) => {
            const x = px(p.alpha) + offset(p.score);
            const c = SCORE_COLOR[p.score] ?? "#9085e9";
            const lines = [`${p.score.toUpperCase()}, α = ${p.alpha}`, `covered ${p.covered} of ${p.n} (target ${(1 - p.alpha).toFixed(2)})`, `95% interval ${p.lo.toFixed(2)} to ${p.hi.toFixed(2)}`,
              `mean set size ${p.meanSize.toFixed(2)}${p.empty ? `, ${p.empty} empty` : ""}`, p.finite ? "finite thresholds" : "infinite threshold: every set is full"];
            return (
              <g key={`${p.score}-${p.alpha}`} onPointerEnter={() => setTip({ x, y: py(p.coverage), lines })} onFocus={() => setTip({ x, y: py(p.coverage), lines })} tabIndex={0} aria-label={lines.join(". ")}>
                <line x1={x} x2={x} y1={py(p.lo)} y2={py(p.hi)} stroke={c} strokeWidth={2} strokeLinecap="round" opacity={0.75} />
                <line x1={x - 4} x2={x + 4} y1={py(p.lo)} y2={py(p.lo)} stroke={c} strokeWidth={2} />
                <line x1={x - 4} x2={x + 4} y1={py(p.hi)} y2={py(p.hi)} stroke={c} strokeWidth={2} />
                <circle cx={x} cy={py(p.coverage)} r={p.finite ? 5 : 4.5} fill={p.finite ? c : "none"} stroke={c} strokeWidth={2} />
                <rect x={x - 9} y={py(p.hi) - 4} width={18} height={Math.max(py(p.lo) - py(p.hi) + 8, 16)} fill="transparent" />
              </g>
            );
          })}
          <text className="chart-axis" x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle">error rate α (lower asks for more coverage)</text>
          <text className="chart-axis" transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle">observed coverage</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}

/** Mean set size per error rate; the top line is the number of stages, a set that rules nothing out. */
export function SetSizeChart({ points, classes, caption }: { points: CoveragePoint[]; classes: number; caption: string }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const alphas = [...new Set(points.map((p) => p.alpha))].sort((a, b) => a - b);
  const scores = [...new Set(points.map((p) => p.score))];
  const group = (W - M.l - M.r) / alphas.length;
  const bar = Math.min(34, (group * 0.6) / scores.length);
  const py = (v: number) => H - M.b - (v / (classes + 0.3)) * (H - M.t - M.b);
  return (
    <figure className="chart">
      <Legend scores={scores} />
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onPointerLeave={() => setTip(null)}>
          {Array.from({ length: classes + 1 }, (_, v) => (
            <g key={v}>
              <line className="chart-grid" x1={M.l} x2={W - M.r} y1={py(v)} y2={py(v)} />
              <text className="chart-tick" x={M.l - 8} y={py(v) + 3} textAnchor="end">{v}</text>
            </g>
          ))}
          <line className="chart-cross" x1={M.l} x2={W - M.r} y1={py(classes)} y2={py(classes)} />
          <text className="chart-direct" x={W - M.r} y={py(classes) - 6} textAnchor="end">every stage: rules nothing out</text>
          {alphas.map((a, gi) => {
            const cx = M.l + group * (gi + 0.5);
            return (
              <g key={a}>
                <text className="chart-tick" x={cx} y={H - M.b + 16} textAnchor="middle">{a.toFixed(2)}</text>
                {scores.map((s, si) => {
                  const p = points.find((q) => q.score === s && q.alpha === a);
                  if (!p) return null;
                  const x = cx + (si - scores.length / 2) * (bar + 4) + 2;
                  const lines = [`${s.toUpperCase()}, α = ${a}`, `mean set size ${p.meanSize.toFixed(2)} of ${classes}`, p.empty ? `${p.empty} empty set(s), counted as misses` : "no empty sets"];
                  return (
                    <g key={s} tabIndex={0} aria-label={lines.join(". ")} onPointerEnter={() => setTip({ x: x + bar / 2, y: py(p.meanSize), lines })} onFocus={() => setTip({ x: x + bar / 2, y: py(p.meanSize), lines })}>
                      <rect x={x} y={py(p.meanSize)} width={bar} height={Math.max(py(0) - py(p.meanSize), 1)} rx={3} fill={SCORE_COLOR[s] ?? "#9085e9"} opacity={p.finite ? 0.9 : 0.35} />
                      <text className="chart-point-label" x={x + bar / 2} y={py(p.meanSize) - 5} textAnchor="middle">{p.meanSize.toFixed(2)}</text>
                    </g>
                  );
                })}
              </g>
            );
          })}
          <text className="chart-axis" x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle">error rate α</text>
          <text className="chart-axis" transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle">mean stages per set</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}
