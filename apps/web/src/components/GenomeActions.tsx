"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { type ActionResult, runHoloAction } from "@/app/holo-actions";

import { selectTarget } from "./holo/interact";
import { useHolo } from "./holo/store";

/** Flies the hologram camera to an object on the genome and opens its panel. */
export function ShowOnGenome({ id, children = "Show on the genome" }: { id: string; children?: string }) {
  const webgl = useHolo((s) => s.webgl);
  if (webgl === "failed") return null;
  return (
    <button
      type="button"
      className="btn btn-explore"
      onClick={() => {
        window.scrollTo({ top: 0, behavior: "smooth" });
        selectTarget(id);
      }}
    >
      {children}
    </button>
  );
}

/** Records a result as evidence on a claim (the same action as in the hologram's panel). */
export function RecordClaim({ reference, kind = "claim", label = "Record claim" }: { reference: string; kind?: "claim" | "verdict"; label?: string }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const router = useRouter();
  const readOnly = useHolo((s) => s.readOnly);
  if (readOnly) return null;
  if (result?.ok) {
    return (
      <span className="claim-done" role="status">
        Recorded. <a href="/evidence">Open Evidence</a>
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
        {pending ? "Recording…" : label}
      </button>
      {result && !result.ok ? <span className="claim-error" role="alert">{result.message}</span> : null}
    </span>
  );
}
