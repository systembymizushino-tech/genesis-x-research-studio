"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useTransition } from "react";

/** A segmented switch that sets one query parameter and re-renders the page (and its hologram) without scrolling. */
export function QuerySwitch({ path, param, options, current, fallback, label, hash = "", clear = [] }: {
  path: string; param: string; options: { value: string; label: string }[]; current: string; fallback: string; label: string; hash?: string; clear?: string[];
}) {
  const router = useRouter();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  const set = (value: string) =>
    start(() => {
      const next = new URLSearchParams(params.toString());
      for (const key of clear) next.delete(key);
      if (value === fallback) next.delete(param);
      else next.set(param, value);
      router.push(`${path}${next.size ? `?${next.toString()}` : ""}${hash}`, { scroll: false });
    });
  return (
    <div className="segmented" role="group" aria-label={label} aria-busy={pending}>
      {options.map((o) => <button key={o.value} type="button" aria-pressed={o.value === current} onClick={() => set(o.value)}>{o.label}</button>)}
    </div>
  );
}

/** A drop-down that sets one query parameter, for choices too many for a segmented switch. */
export function QuerySelect({ path, param, options, current, label, hash = "" }: { path: string; param: string; options: { value: string; label: string }[]; current: string; label: string; hash?: string }) {
  const router = useRouter();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  return (
    <label className="query-select" aria-busy={pending}>
      <span className="sr-only">{label}</span>
      <select value={current} onChange={(e) => start(() => {
        const next = new URLSearchParams(params.toString());
        next.set(param, e.target.value);
        router.push(`${path}?${next.toString()}${hash}`, { scroll: false });
      })}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}
