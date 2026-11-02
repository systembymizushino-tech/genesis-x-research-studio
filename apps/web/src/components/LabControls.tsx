"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, useTransition } from "react";

import type { ActionResult } from "@/app/holo-actions";
import { closeCampaign, createCampaign, createProtocol, recordDryRun, recordMeasurement, releaseProtocol, requestRelease, suggestNext } from "@/app/lab-actions";

import { useHolo } from "./holo/store";

/** Update the page's query string without scrolling, so the projection and panels re-render together. */
function useQuery() {
  const router = useRouter();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  const set = (changes: Record<string, string | null>, hash = "") =>
    start(() => {
      const next = new URLSearchParams(params.toString());
      for (const [k, v] of Object.entries(changes)) {
        if (v === null || v === "") next.delete(k);
        else next.set(k, v);
      }
      router.push(`/lab${next.size ? `?${next.toString()}` : ""}${hash}`, { scroll: false });
    });
  return { params, set, pending };
}

function Result({ result }: { result: ActionResult | null }) {
  if (!result) return null;
  return <p className={result.ok ? "lab-ok" : "claim-error"} role={result.ok ? "status" : "alert"}>{result.message}</p>;
}

export function ViewSwitch({ view }: { view: "plate" | "optimiser" }) {
  const { set, pending } = useQuery();
  return (
    <div className="segmented" role="group" aria-label="What the hologram shows" aria-busy={pending}>
      <button type="button" aria-pressed={view === "plate"} onClick={() => set({ view: null })}>Plate and pipette</button>
      <button type="button" aria-pressed={view === "optimiser"} onClick={() => set({ view: "optimiser" })}>Optimiser landscape</button>
    </div>
  );
}

export function PlateControls({ candidates, candidate, format, edges, seed, stored }: {
  candidates: { id: string; label: string }[]; candidate: string | null; format: string; edges: boolean; seed: number; stored: string | null;
}) {
  const { set, pending } = useQuery();
  if (stored) {
    return (
      <div className="lab-controls" aria-busy={pending}>
        <span className="muted">Showing stored protocol <code>{stored}</code>.</span>
        <button type="button" className="btn btn-small" onClick={() => set({ protocol: null })}>Back to the preview</button>
      </div>
    );
  }
  return (
    <div className="lab-controls" aria-busy={pending}>
      <label>
        <span>Experiment</span>
        <select value={candidate ?? ""} onChange={(e) => set({ candidate: e.target.value || null })}>
          {candidates.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select>
      </label>
      <div className="segmented" role="group" aria-label="Plate format">
        {["96", "384"].map((f) => <button key={f} type="button" aria-pressed={format === f} onClick={() => set({ format: f === "96" ? null : f })}>{f} wells</button>)}
      </div>
      <label className="check">
        <input type="checkbox" checked={edges} onChange={(e) => set({ edges: e.target.checked ? "1" : null })} />
        <span>Leave edge wells empty</span>
      </label>
      <label>
        <span>Layout seed</span>
        <input type="number" min={0} max={9999} value={seed} onChange={(e) => set({ seed: e.target.value })} style={{ width: 84 }} />
      </label>
      <button type="button" className="btn btn-small" onClick={() => set({ seed: String((seed * 7919 + 13) % 10000) })}>Shuffle the layout</button>
      {pending ? <span className="muted">Re-planning…</span> : null}
    </div>
  );
}

export function ScriptViewer({ text, filename, released }: { text: string; filename: string; released: boolean }) {
  const [copied, setCopied] = useState(false);
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/x-python" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div>
      <div className="lab-controls">
        <button type="button" className="btn btn-small" onClick={download}>{released ? "Download the released script" : "Download the draft script"}</button>
        <button type="button" className="btn btn-small" onClick={() => navigator.clipboard?.writeText(text).then(() => setCopied(true))}>{copied ? "Copied" : "Copy"}</button>
        <span className="muted">{text.split("\n").length} lines, Opentrons Python API v2</span>
      </div>
      <details className="script">
        <summary>Read the script</summary>
        <pre><code>{text}</code></pre>
      </details>
    </div>
  );
}

export function MakeProtocol({ experiments, format, edges, seed }: { experiments: { id: string; title: string }[]; format: string; edges: boolean; seed: number }) {
  const readOnly = useHolo((s) => s.readOnly);
  const { set } = useQuery();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [choice, setChoice] = useState(experiments[0]?.id ?? "");
  if (readOnly) return <p className="muted">Storing a protocol is turned off on this read-only copy.</p>;
  if (!experiments.length) return <p className="muted">No planned qPCR experiment yet. Plan one on the Experiment value page; this preview becomes a stored, releasable protocol from there.</p>;
  return (
    <div className="lab-form">
      <label>
        <span>Planned experiment</span>
        <select value={choice} onChange={(e) => setChoice(e.target.value)}>
          {experiments.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
        </select>
      </label>
      <button type="button" className="btn" disabled={pending || !choice} onClick={() => start(async () => {
        const r = await createProtocol(choice, format, edges, seed);
        setResult(r);
        if (r.ok && "id" in r && r.id) set({ protocol: r.id }, "#release");
      })}>
        {pending ? "Storing…" : `Store a ${format}-well protocol for it`}
      </button>
      <Result result={result} />
    </div>
  );
}

export function ProtocolActions({ protocolId, status, approvalDecision }: { protocolId: string; status: string; approvalDecision: string | null }) {
  const readOnly = useHolo((s) => s.readOnly);
  const router = useRouter();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [reason, setReason] = useState("");
  if (readOnly) return null;
  const run = (fn: () => Promise<ActionResult>) => start(async () => {
    const r = await fn();
    setResult(r);
    if (r.ok) router.refresh();
  });
  return (
    <div className="lab-form">
      <button type="button" className="btn btn-small" disabled={pending} onClick={() => run(() => recordDryRun(protocolId))}>Record a dry run</button>
      {status === "draft" ? (
        <>
          <label className="wide">
            <span>Why should this protocol be released?</span>
            <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} placeholder="For example: pilot plate for the planned Pla2g4a comparison" />
          </label>
          <button type="button" className="btn" disabled={pending || reason.trim().length < 10} onClick={() => run(() => requestRelease(protocolId, reason))}>Ask a reviewer to approve release</button>
        </>
      ) : null}
      {status === "awaiting_release" ? (
        <button type="button" className="btn" disabled={pending || approvalDecision !== "approved"} onClick={() => run(() => releaseProtocol(protocolId))}>
          {approvalDecision === "approved" ? "Release the approved protocol" : "Waiting for a reviewer's approval"}
        </button>
      ) : null}
      <Result result={result} />
    </div>
  );
}

const BLANK = { name: "", low: "", high: "", unit: "" };

export function CampaignCreate() {
  const readOnly = useHolo((s) => s.readOnly);
  const { set } = useQuery();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [title, setTitle] = useState("");
  const [measurement, setMeasurement] = useState("");
  const [unit, setUnit] = useState("");
  const [direction, setDirection] = useState<"maximize" | "minimize">("maximize");
  const [budget, setBudget] = useState(20);
  const [initial, setInitial] = useState(6);
  const [params, setParams] = useState([{ ...BLANK }, { ...BLANK }]);
  if (readOnly) return <p className="muted">Creating campaigns is turned off on this read-only copy.</p>;
  const update = (i: number, key: keyof typeof BLANK, value: string) => setParams(params.map((p, j) => (j === i ? { ...p, [key]: value } : p)));
  const valid = title.trim().length >= 3 && measurement.trim() && params.every((p) => p.name.trim() && p.low !== "" && p.high !== "" && Number(p.low) < Number(p.high));
  return (
    <form className="lab-form" onSubmit={(e) => {
      e.preventDefault();
      start(async () => {
        const r = await createCampaign({
          title, description: "", measurement, unit, direction, budget, initialPoints: initial, seed: 42,
          parameters: params.map((p) => ({ name: p.name.trim(), low: Number(p.low), high: Number(p.high), unit: p.unit })),
        });
        setResult(r);
        if (r.ok && "id" in r && r.id) set({ campaign: r.id }, "#campaigns");
      });
    }}>
      <label className="wide"><span>Campaign</span><input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Optimise qPCR annealing for Pla2g4a" /></label>
      <label><span>Measurement</span><input value={measurement} onChange={(e) => setMeasurement(e.target.value)} placeholder="amplification efficiency" /></label>
      <label><span>Unit</span><input value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="%" style={{ width: 70 }} /></label>
      <div className="segmented" role="group" aria-label="Direction">
        {(["maximize", "minimize"] as const).map((d) => <button key={d} type="button" aria-pressed={direction === d} onClick={() => setDirection(d)}>{d === "maximize" ? "Maximise" : "Minimise"}</button>)}
      </div>
      <fieldset className="wide">
        <legend>Parameters (up to 6)</legend>
        {params.map((p, i) => (
          <div key={i} className="lab-param">
            <input aria-label={`Parameter ${i + 1} name`} value={p.name} onChange={(e) => update(i, "name", e.target.value)} placeholder={i ? "primer nM" : "annealing C"} />
            <input aria-label={`Parameter ${i + 1} low`} type="number" value={p.low} onChange={(e) => update(i, "low", e.target.value)} placeholder="low" />
            <input aria-label={`Parameter ${i + 1} high`} type="number" value={p.high} onChange={(e) => update(i, "high", e.target.value)} placeholder="high" />
            <input aria-label={`Parameter ${i + 1} unit`} value={p.unit} onChange={(e) => update(i, "unit", e.target.value)} placeholder="unit" />
            {params.length > 1 ? <button type="button" className="btn btn-small" onClick={() => setParams(params.filter((_, j) => j !== i))}>Remove</button> : null}
          </div>
        ))}
        {params.length < 6 ? <button type="button" className="btn btn-small" onClick={() => setParams([...params, { ...BLANK }])}>Add a parameter</button> : null}
      </fieldset>
      <label><span>Budget (measurements)</span><input type="number" min={2} max={200} value={budget} onChange={(e) => setBudget(Number(e.target.value))} style={{ width: 80 }} /></label>
      <label><span>Latin hypercube start</span><input type="number" min={2} max={budget} value={initial} onChange={(e) => setInitial(Number(e.target.value))} style={{ width: 80 }} /></label>
      <button type="submit" className="btn" disabled={pending || !valid}>{pending ? "Creating…" : "Create the campaign"}</button>
      <Result result={result} />
    </form>
  );
}

export function CampaignActions({ campaignId, status, open, parameters, measured, initial }: {
  campaignId: string; status: string; open: { index: number; params: Record<string, number> }[]; parameters: string[]; measured: number; initial: number;
}) {
  const readOnly = useHolo((s) => s.readOnly);
  const router = useRouter();
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ActionResult | null>(null);
  const [which, setWhich] = useState<string>(open[0] ? String(open[0].index) : "manual");
  const [value, setValue] = useState("");
  const [manual, setManual] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState("");
  if (readOnly || status === "concluded") return null;
  const run = (fn: () => Promise<ActionResult>) => start(async () => {
    const r = await fn();
    setResult(r);
    if (r.ok) router.refresh();
  });
  const stillStart = measured < initial;
  return (
    <div className="lab-form">
      <button type="button" className="btn" disabled={pending} onClick={() => run(() => suggestNext(campaignId, stillStart ? Math.max(1, initial - measured - open.length) : 1))}>
        {stillStart ? "Suggest the starting conditions" : "Suggest the next condition"}
      </button>
      <fieldset className="wide">
        <legend>Record a measurement</legend>
        <label>
          <span>Conditions</span>
          <select value={which} onChange={(e) => setWhich(e.target.value)}>
            {open.map((s) => <option key={s.index} value={s.index}>{`Suggestion ${s.index}: ${parameters.map((p) => `${p} ${s.params[p].toFixed(3)}`).join(", ")}`}</option>)}
            <option value="manual">Other conditions</option>
          </select>
        </label>
        {which === "manual" ? parameters.map((p) => (
          <label key={p}><span>{p}</span><input type="number" value={manual[p] ?? ""} onChange={(e) => setManual({ ...manual, [p]: e.target.value })} style={{ width: 96 }} /></label>
        )) : null}
        <label><span>Measured value (blank if it failed)</span><input type="number" value={value} onChange={(e) => setValue(e.target.value)} style={{ width: 120 }} /></label>
        <label className="wide"><span>Notes</span><input value={notes} onChange={(e) => setNotes(e.target.value)} /></label>
        <button type="button" className="btn btn-small" disabled={pending || (which === "manual" && parameters.some((p) => manual[p] === undefined || manual[p] === ""))}
          onClick={() => run(() => recordMeasurement(campaignId, which === "manual" ? null : Number(which),
            which === "manual" ? Object.fromEntries(parameters.map((p) => [p, Number(manual[p])])) : null, value === "" ? null : Number(value), notes))}>
          Record it
        </button>
      </fieldset>
      <button type="button" className="btn btn-small btn-danger" disabled={pending} onClick={() => run(() => closeCampaign(campaignId, "Closed from the lab page"))}>Close the campaign</button>
      <Result result={result} />
    </div>
  );
}

export function SandboxControls({ fn, method, seed }: { fn: string; method: string; seed: number }) {
  const { set, pending } = useQuery();
  return (
    <div className="lab-controls" aria-busy={pending}>
      <div className="segmented" role="group" aria-label="Test function">
        {[["branin", "Branin (2-D)"], ["hartmann3", "Hartmann-3 (slice)"]].map(([f, l]) => (
          <button key={f} type="button" aria-pressed={fn === f} onClick={() => set({ fn: f === "branin" ? null : f }, "#sandbox")}>{l}</button>
        ))}
      </div>
      <div className="segmented" role="group" aria-label="Method">
        {[["gp_ei", "Gaussian process"], ["random", "Random search"]].map(([m, l]) => (
          <button key={m} type="button" aria-pressed={method === m} onClick={() => set({ method: m === "gp_ei" ? null : m }, "#sandbox")}>{l}</button>
        ))}
      </div>
      <div className="segmented" role="group" aria-label="Seed">
        {[7, 21, 42].map((s) => <button key={s} type="button" aria-pressed={seed === s} onClick={() => set({ sseed: s === 7 ? null : String(s) }, "#sandbox")}>Seed {s}</button>)}
      </div>
      {pending ? <span className="muted">Running…</span> : null}
    </div>
  );
}
