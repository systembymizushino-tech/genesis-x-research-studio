"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { type ActionResult, recordObservations, runHoloAction } from "@/app/holo-actions";

import { useHolo } from "./holo/store";

/** A button that runs one platform action and reports the result in place. Hidden on the read-only snapshot. */
export function ActionButton({ kind, reference, label, busy, done }: { kind: "plan" | "conclude"; reference: string; label: string; busy: string; done?: string }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const router = useRouter();
  const readOnly = useHolo((s) => s.readOnly);
  if (readOnly) return null;
  if (result?.ok) {
    return (
      <span className="claim-done" role="status">
        {done ?? result.message}
      </span>
    );
  }
  return (
    <span className="claim-cell">
      <button
        type="button"
        className="btn btn-small"
        disabled={pending}
        onClick={() =>
          start(async () => {
            const r = await runHoloAction({ kind, id: reference });
            setResult(r);
            if (r.ok) router.refresh();
          })
        }
      >
        {pending ? busy : label}
      </button>
      {result && !result.ok ? <span className="claim-error" role="alert">{result.message}</span> : null}
    </span>
  );
}

const EXAMPLE = "group,animal,value,replicate\nyoung,Y1,5.12,1\nyoung,Y1,5.20,2\nold,O1,7.85,1";

/** Paste measurements as CSV; each row becomes an observation on the experiment. */
export function ObservationForm({ experimentId }: { experimentId: string }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [text, setText] = useState("");
  const router = useRouter();
  const readOnly = useHolo((s) => s.readOnly);
  if (readOnly) return <p className="muted">Measurements are recorded on your own running copy of GENESIS-X; this read-only snapshot cannot take them.</p>;
  return (
    <form
      className="obs-form"
      onSubmit={(e) => {
        e.preventDefault();
        start(async () => {
          const r = await recordObservations(experimentId, text);
          setResult(r);
          if (r.ok) {
            setText("");
            router.refresh();
          }
        });
      }}
    >
      <label htmlFor="obs-csv">Paste measurements as CSV: one row per measurement, with columns group, animal and value (replicate, measurement, unit and notes are optional).</label>
      <textarea id="obs-csv" value={text} onChange={(e) => setText(e.target.value)} rows={6} placeholder={EXAMPLE} spellCheck={false} />
      <div>
        <button type="submit" className="btn" disabled={pending || !text.trim()}>{pending ? "Recording…" : "Record measurements"}</button>
        {result ? <span className={result.ok ? "claim-done" : "claim-error"} role={result.ok ? "status" : "alert"}>{result.message}</span> : null}
      </div>
    </form>
  );
}
