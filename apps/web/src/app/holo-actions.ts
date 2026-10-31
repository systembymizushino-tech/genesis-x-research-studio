"use server";

import { revalidatePath } from "next/cache";

import type { TargetAction } from "@/components/holo/types";
import { api, type RunDetail } from "@/lib/api";

export interface ActionResult {
  ok: boolean;
  message: string;
  rows?: [string, string][];
}

interface Evaluation {
  id: string;
  protocol: string;
  split_strategy: string;
  independent: boolean;
  metrics: Record<string, unknown>;
  baseline: Record<string, unknown>;
  workflow_run_id: string | null;
}

function pct(v: unknown) {
  return typeof v === "number" ? `${(v * 100).toFixed(1)}%` : "—";
}

/** Actions offered in the hologram's information panel. Each calls the platform API as the dashboard's key. */
export async function runHoloAction(action: Pick<TargetAction, "kind" | "id">): Promise<ActionResult> {
  const id = encodeURIComponent(action.id);
  switch (action.kind) {
    case "rerun": {
      const r = await api<RunDetail>(`/workflows/runs/${id}/rerun`, { method: "POST" });
      if (!r.ok) return { ok: false, message: r.message };
      revalidatePath("/workflows");
      revalidatePath("/");
      return { ok: true, message: `Started a new run, ${r.data.id}. It is ${r.data.state.replaceAll("_", " ")}; the worker picks it up.` };
    }
    case "cancel": {
      const r = await api<RunDetail>(`/workflows/runs/${id}/cancel`, { method: "POST" });
      if (!r.ok) return { ok: false, message: r.message };
      revalidatePath("/workflows");
      return { ok: true, message: `Run is now ${r.data.state.replaceAll("_", " ")}.` };
    }
    case "verify": {
      const r = await api<{ verified: boolean; reason?: string; expected?: string; actual?: string }>(`/datasets/versions/${id}/verify`, { method: "POST" });
      if (!r.ok) return { ok: false, message: r.message };
      if (r.data.verified) return { ok: true, message: "Checksum matches: the file is byte-identical to what was registered.", rows: [["SHA-256", r.data.actual ?? "—"]] };
      return {
        ok: false,
        message: r.data.reason ? `Not verified: ${r.data.reason}.` : "Checksum does NOT match: the file changed after registration.",
        rows: [
          ...(r.data.expected ? ([["Expected", r.data.expected]] as [string, string][]) : []),
          ...(r.data.actual ? ([["Found", r.data.actual]] as [string, string][]) : []),
        ],
      };
    }
    case "qc": {
      const r = await api<RunDetail>(`/datasets/versions/${id}/qc`, { method: "POST", body: {} });
      if (!r.ok) return { ok: false, message: r.message };
      revalidatePath("/workflows");
      return { ok: true, message: `Quality-check run ${r.data.id} queued. Its report appears under Workflows when the worker finishes.` };
    }
    case "evaluations": {
      const r = await api<{ items: Evaluation[] }>(`/models/versions/${id}/evaluations`);
      if (!r.ok) return { ok: false, message: r.message };
      if (!r.data.items.length) return { ok: true, message: "No evaluation records yet." };
      const rows: [string, string][] = [];
      r.data.items.forEach((e, i) => {
        const m = e.metrics as { accuracy?: number; cell_level?: { accuracy?: number; n?: number }; donor_level?: { accuracy?: number; n?: number } };
        const n = r.data.items.length > 1 ? ` #${i + 1}` : "";
        rows.push([`Split${n}`, e.split_strategy]);
        if (m.donor_level?.accuracy !== undefined) rows.push([`Donor accuracy${n}`, `${pct(m.donor_level.accuracy)} of ${m.donor_level.n ?? "?"} held-out donors`]);
        if (m.cell_level?.accuracy !== undefined) rows.push([`Cell accuracy${n}`, `${pct(m.cell_level.accuracy)} of ${m.cell_level.n ?? "?"} cells`]);
        if (m.accuracy !== undefined) rows.push([`Accuracy${n}`, pct(m.accuracy)]);
        rows.push([`Baseline${n}`, `${(e.baseline as { name?: string }).name?.replaceAll("_", " ") ?? "baseline"}: ${pct((e.baseline as { accuracy?: number }).accuracy)}`]);
        rows.push([`Independent cohort${n}`, e.independent ? "yes" : "no"]);
      });
      return { ok: true, message: `${r.data.items.length} evaluation record${r.data.items.length === 1 ? "" : "s"}.`, rows };
    }
  }
}
