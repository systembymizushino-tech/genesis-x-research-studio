"use server";

import { revalidatePath } from "next/cache";

import type { TargetAction } from "@/components/holo/types";
import { type AgexGenes, api, type Claim, type RunDetail } from "@/lib/api";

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

const COLLECTION_NAMES: Record<string, string> = {
  go_bp: "GO biological process",
  reactome: "Reactome pathway",
  genage: "GenAge ageing-gene list",
  cellage: "CellAge senescence-gene list",
};

const num = (v: number) => (v >= 0.001 ? v.toFixed(3) : v.toExponential(2));

/**
 * Records an enrichment result as an E0 observation claim, with the enrichment run linked as its
 * evidence. The statement is built here from the stored result, not from anything the browser sent.
 */
async function recordEnrichmentClaim(ref: string): Promise<ActionResult> {
  const [runId, collection, setId] = ref.split("|");
  const agex = await api<AgexGenes>("/genomics/agex-genes");
  if (!agex.ok) return { ok: false, message: agex.message };
  const e = agex.data.enrichment;
  if (!e || e.run_id !== runId) return { ok: false, message: "The enrichment results changed after this page loaded. Reload the page and try again." };
  const group = e.collections.find((c) => c.collection === collection);
  const row = group?.results.find((r) => r.id === setId);
  if (!group || !row) return { ok: false, message: "That annotation is not in the latest enrichment results." };
  const significant = row.q_value < 0.05;
  const dataset = agex.data.dataset_ref;
  const cohort = dataset?.uri?.split("/").pop()?.replace(/\.h5ad$/, "") ?? null;
  const name = COLLECTION_NAMES[collection] ?? collection;
  const context = { organism: "Mus musculus", cell_type: e.cell_type, cohort };
  const statement =
    `Among the ${e.hits.length} genes AGE-X selected in all ${e.n_folds} validation folds${e.cell_type ? ` (${e.cell_type} cells${cohort ? `, ${cohort}` : ""})` : ""}, ` +
    `${row.overlap} of the ${row.set_size} genes in the ${name} "${row.name}" (${row.id}) appear: ${row.genes.join(", ")}. ` +
    `Fold enrichment ${row.fold_enrichment ? row.fold_enrichment.toFixed(1) : "n/a"}, p = ${num(row.p_value)}, Benjamini-Hochberg q = ${num(row.q_value)} across ${group.sets_tested} sets tested.`;
  const body = {
    statement,
    claim_type: "observation",
    context,
    method: `Hypergeometric over-representation with Benjamini-Hochberg FDR (workflow genomics.enrichment, run ${e.run_id}). Background: the ${e.universe_size.toLocaleString("en-IN")} genes detected in the analysed cells.`,
    alternatives: [
      `Chance overlap: ${group.sets_tested} sets were tested.`,
      "The classifier picked these genes for cell-composition or batch differences rather than ageing biology.",
      "Annotation bias: well-studied genes carry more GO and Reactome terms.",
    ],
    uncertainty: significant
      ? `q = ${num(row.q_value)}: over-represented at FDR 0.05, in one cohort only.`
      : `q = ${num(row.q_value)}: not significant at FDR 0.05, so the overlap is compatible with chance.`,
    next_step: "Test these genes against age in an independent cohort (for example the Tabula Muris Senis droplet liver data) before treating the overlap as biology.",
  };
  const created = await api<Claim>("/evidence/claims", { method: "POST", body, headers: { "Idempotency-Key": `claim-${e.result_id}-${collection}-${setId}` } });
  if (!created.ok) return { ok: false, message: created.message };
  const claim = created.data;
  const detail = await api<{ evidence: unknown[] }>(`/evidence/claims/${encodeURIComponent(claim.id)}`);
  const relation = significant ? "supports" : "contextualizes";
  if (detail.ok && detail.data.evidence.length === 0) {
    const source = await api<{ id: string }>("/evidence/sources", {
      method: "POST",
      body: {
        source_type: "analysis",
        citation: `GENESIS-X genomics.enrichment run ${e.run_id} (result ${e.result_id})`,
        independence_group: dataset ? `dataset:${dataset.dataset_id}` : `run:${e.source_run_id}`,
        uri: `results://${e.run_id}/enrichment.json`,
        dataset_version_id: dataset?.dataset_version_id ?? null,
        context,
      },
    });
    if (!source.ok) return { ok: false, message: `Claim ${claim.id} was created, but its evidence could not be linked: ${source.message}` };
    const linked = await api(`/evidence/claims/${encodeURIComponent(claim.id)}/links`, {
      method: "POST",
      body: { source_id: source.data.id, relation, strength: significant ? "moderate" : "weak", limitations: e.limitations.join(" ") },
    });
    if (!linked.ok) return { ok: false, message: `Claim ${claim.id} was created, but its evidence could not be linked: ${linked.message}` };
  }
  revalidatePath("/evidence");
  revalidatePath("/genome");
  return {
    ok: true,
    message: `Recorded as claim ${claim.id}. It starts at ${claim.maturity}, proposed; a reviewer can promote it on the Evidence page.`,
    rows: [
      ["Claim type", "observation"],
      ["Maturity", claim.maturity],
      ["Evidence", `enrichment run, linked as ${relation}`],
    ],
  };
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
    case "claim":
      return recordEnrichmentClaim(action.id);
    case "verdict": {
      const [resultId, testId] = action.id.split("|");
      const r = await api<{ claim: Claim; relation: string; linked: boolean }>(
        `/causal/falsification/${encodeURIComponent(resultId)}/tests/${encodeURIComponent(testId)}/evidence`,
        { method: "POST", body: {} },
      );
      if (!r.ok) return { ok: false, message: r.message };
      revalidatePath("/evidence");
      return {
        ok: true,
        message: r.data.linked
          ? `Linked to claim ${r.data.claim.id} as ${r.data.relation} evidence. The claim is at ${r.data.claim.maturity}; a reviewer decides whether it moves.`
          : `Already linked to claim ${r.data.claim.id}; nothing was duplicated.`,
        rows: [["Claim", r.data.claim.statement], ["Relation", r.data.relation], ["Maturity", r.data.claim.maturity]],
      };
    }
  }
}
