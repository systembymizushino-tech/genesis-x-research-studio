"use client";

import { useState } from "react";

import { SERIES_COLORS } from "@/lib/chartColors";

/* Charts for the datasets page. Series colours are the validated dark-surface categorical steps. */

const W = 560;
const H = 230;
const M = { l: 48, r: 14, t: 12, b: 40 };

interface Tip { x: number; y: number; lines: string[] }

function Tooltip({ tip, w = W, h = H }: { tip: Tip | null; w?: number; h?: number }) {
  if (!tip) return null;
  return (
    <div className="chart-tip" style={{ left: `${(tip.x / w) * 100}%`, top: `${(tip.y / h) * 100}%` }} role="status">
      {tip.lines.map((l) => <div key={l}>{l}</div>)}
    </div>
  );
}

function fmt(v: number) {
  if (v === 0) return "0";
  const a = Math.abs(v);
  return a >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : a >= 1e4 ? `${(v / 1e3).toFixed(0)}k` : a >= 100 ? v.toFixed(0) : a >= 1 ? v.toFixed(1) : v.toFixed(2);
}

export interface HistSeries { name: string; counts: number[]; color?: string }

/** Bars over shared bin edges; several series are drawn side by side within each bin. Counts can be shown as shares. */
export function Histogram({ edges, series, xLabel, caption, log10 = false, share = false, markers = [] }: {
  edges: number[]; series: HistSeries[]; xLabel: string; caption: string; log10?: boolean; share?: boolean; markers?: { at: number; label: string }[];
}) {
  const [tip, setTip] = useState<Tip | null>(null);
  if (edges.length < 2) return null;
  const values = series.map((s) => {
    const total = s.counts.reduce((a, b) => a + b, 0) || 1;
    return s.counts.map((c) => (share ? c / total : c));
  });
  const top = Math.max(...values.flat(), 1e-9);
  const x0 = edges[0];
  const x1 = edges[edges.length - 1];
  const px = (x: number) => M.l + ((x - x0) / (x1 - x0 || 1)) * (W - M.l - M.r);
  const py = (v: number) => H - M.b - (v / top) * (H - M.t - M.b);
  const bins = edges.length - 1;
  const bw = (W - M.l - M.r) / bins;
  const sw = Math.max(1, (bw - 1) / series.length);
  const label = (x: number) => (log10 ? fmt(10 ** x) : fmt(x));
  const ticks = Array.from({ length: 5 }, (_, i) => x0 + ((x1 - x0) * i) / 4);
  return (
    <figure className="chart">
      {series.length > 1 ? (
        <div className="chart-legend">{series.map((s, i) => <span key={s.name}><i style={{ background: s.color ?? SERIES_COLORS[i] }} />{s.name}</span>)}</div>
      ) : null}
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption} onPointerLeave={() => setTip(null)}>
          {[0, 0.5, 1].map((f) => (
            <g key={f}>
              <line className="chart-grid" x1={M.l} x2={W - M.r} y1={py(top * f)} y2={py(top * f)} />
              <text className="chart-tick" x={M.l - 6} y={py(top * f) + 3} textAnchor="end">{share ? `${Math.round(top * f * 100)}%` : fmt(top * f)}</text>
            </g>
          ))}
          {ticks.map((t) => <text key={t} className="chart-tick" x={px(t)} y={H - M.b + 14} textAnchor="middle">{label(t)}</text>)}
          {values.map((vals, si) => vals.map((v, b) => {
            const x = M.l + b * bw + si * sw;
            const lines = [`${series[si].name}: ${label(edges[b])} to ${label(edges[b + 1])}`, share ? `${(v * 100).toFixed(1)}% (${series[si].counts[b]})` : `${series[si].counts[b]}`];
            return v > 0 ? (
              <rect key={`${si}-${b}`} x={x} y={py(v)} width={sw} height={Math.max(py(0) - py(v), 0.5)} fill={series[si].color ?? SERIES_COLORS[si]} opacity={0.88}
                onPointerEnter={() => setTip({ x: x + sw / 2, y: py(v), lines })} />
            ) : null;
          }))}
          {markers.map((m) => (
            <g key={m.label}>
              <line className="chart-cross" x1={px(m.at)} x2={px(m.at)} y1={M.t} y2={H - M.b} />
              <text className="chart-direct" x={px(m.at) + 4} y={M.t + 10}>{m.label}</text>
            </g>
          ))}
          <text className="chart-axis" x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle">{xLabel}</text>
        </svg>
        <Tooltip tip={tip} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}

export interface BarGroup { label: string; values: { name: string; value: number; note?: string }[] }

/** Horizontal grouped bars (one group per row, one bar per series), values between 0 and ``max``. */
export function GroupedBars({ groups, max = 1, percent = true, caption }: { groups: BarGroup[]; max?: number; percent?: boolean; caption: string }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const names = [...new Set(groups.flatMap((g) => g.values.map((v) => v.name)))];
  const rowH = 10 * names.length + 14;
  const width = 560;
  const left = 170;
  const height = groups.length * rowH + 30;
  const px = (v: number) => left + (Math.min(v, max) / max) * (width - left - 50);
  return (
    <figure className="chart">
      <div className="chart-legend">{names.map((n, i) => <span key={n}><i style={{ background: SERIES_COLORS[i % SERIES_COLORS.length] }} />{n}</span>)}</div>
      <div className="chart-box">
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={caption} onPointerLeave={() => setTip(null)}>
          {[0, 0.25, 0.5, 0.75, 1].map((f) => (
            <g key={f}>
              <line className="chart-grid" x1={px(max * f)} x2={px(max * f)} y1={4} y2={height - 22} />
              <text className="chart-tick" x={px(max * f)} y={height - 8} textAnchor="middle">{percent ? `${Math.round(max * f * 100)}%` : fmt(max * f)}</text>
            </g>
          ))}
          {groups.map((g, gi) => {
            const y0 = 6 + gi * rowH;
            return (
              <g key={g.label}>
                <text className="chart-direct" x={left - 8} y={y0 + (rowH - 14) / 2 + 4} textAnchor="end">{g.label.length > 26 ? `${g.label.slice(0, 25)}…` : g.label}</text>
                {g.values.map((v) => {
                  const i = names.indexOf(v.name);
                  const y = y0 + i * 10;
                  const lines = [`${g.label}`, `${v.name}: ${percent ? `${(v.value * 100).toFixed(1)}%` : fmt(v.value)}`, ...(v.note ? [v.note] : [])];
                  return (
                    <g key={v.name} onPointerEnter={() => setTip({ x: px(v.value), y: y + 4, lines })}>
                      <rect x={left} y={y} width={Math.max(px(v.value) - left, 1)} height={8} rx={2} fill={SERIES_COLORS[i % SERIES_COLORS.length]} opacity={0.9} />
                      <text className="chart-point-label" x={px(v.value) + 4} y={y + 7}>{percent ? `${Math.round(v.value * 100)}%` : fmt(v.value)}</text>
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
        <Tooltip tip={tip} w={width} h={height} />
      </div>
      <figcaption className="caption">{caption}</figcaption>
    </figure>
  );
}
