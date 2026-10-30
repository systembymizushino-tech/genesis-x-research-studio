"use server";

import { revalidatePath } from "next/cache";

import { api } from "@/lib/api";

export async function runSelfCheck() {
  await api("/workflows/runs", { method: "POST", body: { workflow_id: "system.selfcheck" } });
  revalidatePath("/workflows");
}

export async function cancelRun(formData: FormData) {
  const id = String(formData.get("run_id") ?? "");
  if (id) await api(`/workflows/runs/${encodeURIComponent(id)}/cancel`, { method: "POST" });
  revalidatePath("/workflows");
}
