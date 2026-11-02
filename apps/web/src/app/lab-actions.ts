"use server";

import { revalidatePath } from "next/cache";

import { api } from "@/lib/api";

import type { ActionResult } from "./holo-actions";

interface ProtocolView {
  id: string;
  status: string;
  title: string;
  approval: { id: string; decision: string } | null;
}

interface DryRun {
  ok: boolean;
  n_steps: number;
  tips_used: Record<string, number>;
  error: { step: number; message: string } | null;
  mismatches: unknown[];
}

interface Suggestion {
  index: number;
  method: string;
  params: Record<string, number>;
}

function done(message: string, extra?: Partial<ActionResult> & { id?: string }): ActionResult & { id?: string } {
  revalidatePath("/lab");
  return { ok: true, message, ...extra };
}

/** Generate and store a plate protocol for a planned Domain 08 qPCR experiment. */
export async function createProtocol(experimentId: string, plateFormat: string, avoidEdges: boolean, seed: number): Promise<ActionResult & { id?: string }> {
  const r = await api<ProtocolView>("/lab/protocols", { method: "POST", body: { experiment_id: experimentId, plate_format: plateFormat, avoid_edges: avoidEdges, seed } });
  if (!r.ok) return { ok: false, message: r.message };
  return done(r.data.status === "blocked" ? `Stored ${r.data.id}, but an interlock blocks it.` : `Stored ${r.data.id} as a draft. Every interlock passed.`, { id: r.data.id });
}

/** Run and record a dry run on the simulated robot. */
export async function recordDryRun(protocolId: string): Promise<ActionResult> {
  const r = await api<DryRun>(`/lab/protocols/${encodeURIComponent(protocolId)}/dry-run?steps=0`, { method: "POST" });
  if (!r.ok) return { ok: false, message: r.message };
  if (!r.data.ok) return { ok: false, message: r.data.error ? `Step ${r.data.error.step}: ${r.data.error.message}` : `${r.data.mismatches.length} wells differ from the plan.` };
  return done(`Dry run recorded: ${r.data.n_steps} steps, ${Object.values(r.data.tips_used).reduce((a, b) => a + b, 0)} tips, the plate matches the plan.`);
}

export async function requestRelease(protocolId: string, reason: string): Promise<ActionResult> {
  const r = await api<ProtocolView>(`/lab/protocols/${encodeURIComponent(protocolId)}/request-release`, { method: "POST", body: { reason } });
  if (!r.ok) return { ok: false, message: r.message };
  return done(`Release requested. A reviewer other than you decides approval ${r.data.approval?.id ?? ""} on the Governance page.`);
}

export async function releaseProtocol(protocolId: string): Promise<ActionResult> {
  const r = await api<ProtocolView>(`/lab/protocols/${encodeURIComponent(protocolId)}/release`, { method: "POST" });
  if (!r.ok) return { ok: false, message: r.message };
  return done("Released. The script now carries the approval and release record.");
}

export interface CampaignInput {
  title: string;
  description: string;
  measurement: string;
  unit: string;
  direction: "minimize" | "maximize";
  parameters: { name: string; low: number; high: number; unit: string }[];
  budget: number;
  initialPoints: number;
  seed: number;
}

export async function createCampaign(input: CampaignInput): Promise<ActionResult & { id?: string }> {
  const body = {
    title: input.title, description: input.description,
    objective: { measurement: input.measurement, unit: input.unit || null, direction: input.direction },
    parameters: input.parameters.map((p) => ({ name: p.name, low: p.low, high: p.high, unit: p.unit || null })),
    budget: input.budget, initial_points: input.initialPoints, seed: input.seed,
  };
  const r = await api<{ id: string }>("/lab/campaigns", { method: "POST", body });
  if (!r.ok) return { ok: false, message: r.message };
  return done(`Created campaign ${r.data.id}.`, { id: r.data.id });
}

export async function suggestNext(campaignId: string, n: number): Promise<ActionResult> {
  const r = await api<{ suggestions: Suggestion[] }>(`/lab/campaigns/${encodeURIComponent(campaignId)}/suggest`, { method: "POST", body: { n } });
  if (!r.ok) return { ok: false, message: r.message };
  const s = r.data.suggestions;
  return done(`${s.length} suggestion${s.length === 1 ? "" : "s"} (${s[0]?.method === "gp_ei" ? "Gaussian process" : "Latin hypercube"}). Run ${s.length === 1 ? "it" : "them"} and record what you measure.`);
}

export async function recordMeasurement(campaignId: string, suggestionIndex: number | null, params: Record<string, number> | null, value: number | null, notes: string): Promise<ActionResult> {
  const item = { suggestion_index: suggestionIndex, params, value, notes: notes || null };
  const r = await api<{ recorded: number }>(`/lab/campaigns/${encodeURIComponent(campaignId)}/observations`, { method: "POST", body: { items: [item] } });
  if (!r.ok) return { ok: false, message: r.message };
  return done(value === null ? "Recorded as a failed measurement (no value)." : "Recorded.");
}

export async function closeCampaign(campaignId: string, reason: string): Promise<ActionResult> {
  const r = await api<{ status: string }>(`/lab/campaigns/${encodeURIComponent(campaignId)}/close`, { method: "POST", body: { reason } });
  if (!r.ok) return { ok: false, message: r.message };
  return done("Campaign closed.");
}
