"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, useTransition } from "react";

/** Error-rate and score switches for the conformal panels; the hologram's donor strip follows them. */
export function ConformalSwitch({ alphas, scores, alpha, score }: { alphas: number[]; scores: string[]; alpha: number; score: string }) {
  const router = useRouter();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  const set = (k: string, v: string | null) =>
    start(() => {
      const next = new URLSearchParams(params.toString());
      if (v === null) next.delete(k);
      else next.set(k, v);
      router.push(`/frontier${next.size ? `?${next.toString()}` : ""}#donors`, { scroll: false });
    });
  return (
    <div className="lab-controls" aria-busy={pending}>
      <div className="segmented" role="group" aria-label="Error rate">
        {alphas.map((a) => <button key={a} type="button" aria-pressed={a === alpha} onClick={() => set("alpha", a === 0.2 ? null : String(a))}>{`α = ${a}`}</button>)}
      </div>
      <div className="segmented" role="group" aria-label="Score">
        {scores.map((s) => <button key={s} type="button" aria-pressed={s === score} onClick={() => set("score", s === "lac" ? null : s)}>{s.toUpperCase()}</button>)}
      </div>
      {pending ? <span className="muted">Recomputing the view…</span> : null}
    </div>
  );
}

/** The finite-sample rule, worked for any error rate: rank ceil((n + 1)(1 - alpha)) must not exceed n. */
export function CalibrationCalculator({ donors }: { donors: number }) {
  const [pctValue, setPct] = useState(10);
  const alpha = pctValue / 100;
  const minCal = Math.max(1, Math.ceil(1 / alpha - 1e-12) - 1);
  const n = donors - 1;
  const rank = Math.ceil((n + 1) * (1 - alpha) - 1e-12);
  const ok = rank <= n;
  return (
    <div className="frontier-calc">
      <label>
        <span>Error rate α: <strong>{alpha.toFixed(2)}</strong> (sets that hold the true stage {Math.round((1 - alpha) * 100)}% of the time)</span>
        <input type="range" min={2} max={50} step={1} value={pctValue} onChange={(e) => setPct(Number(e.target.value))} aria-label="Error rate in percent" />
      </label>
      <p>
        With {donors} donors each set is calibrated on the other {n}. The threshold is the {rank}{rank === 1 ? "st" : rank === 2 ? "nd" : rank === 3 ? "rd" : "th"} smallest of {n} scores,{" "}
        {ok ? <>which exists: <strong className="tone-text-live">a finite threshold</strong>.</> : <>which does not exist: <strong className="tone-text-fault">every set holds every stage</strong>.</>}
      </p>
      <p className="caption">A finite threshold at this α needs at least {minCal} calibration scores, so {minCal + 1} donors when one is held out{ok ? "" : `: ${minCal + 1 - donors} more than this study has`}.</p>
    </div>
  );
}
