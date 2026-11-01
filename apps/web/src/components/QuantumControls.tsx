"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

/** Pick a molecule and stretch its bond; the server recomputes every method at the new geometry. */
export function QuantumControls({ molecules, molecule, bondLength }: { molecules: { id: string; title: string; default_bond_length: number }[]; molecule: string; bondLength: number }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [current, setCurrent] = useState(molecule);
  const [r, setR] = useState(bondLength);
  const go = (m: string, value: number) => start(() => router.push(`/quantum?molecule=${encodeURIComponent(m)}&r=${value.toFixed(2)}`, { scroll: false }));
  return (
    <form className="quantum-controls" onSubmit={(e) => { e.preventDefault(); go(current, r); }}>
      <label>
        <span>Molecule</span>
        <select value={current} onChange={(e) => {
          const m = molecules.find((x) => x.id === e.target.value)!;
          setCurrent(m.id);
          setR(m.default_bond_length);
          go(m.id, m.default_bond_length);
        }}>
          {molecules.map((m) => <option key={m.id} value={m.id}>{m.title} ({m.id})</option>)}
        </select>
      </label>
      <label>
        <span>Bond length {r.toFixed(2)} Å</span>
        <input type="range" min={0.4} max={3} step={0.05} value={r} onChange={(e) => setR(Number(e.target.value))} onPointerUp={() => go(current, r)} onKeyUp={() => go(current, r)} />
      </label>
      <button type="submit" className="btn" disabled={pending}>{pending ? "Computing…" : "Recompute"}</button>
    </form>
  );
}
