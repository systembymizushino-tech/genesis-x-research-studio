// Records a read-only snapshot of the GENESIS-X API for a hosted copy of the dashboard (Vercel).
//
// Needs the API running (GENESIS_API_URL, default http://127.0.0.1:8000) and a finished
// `npm run build`. Starts the built dashboard in record mode on a spare port, opens every page
// and the gene records worth keeping, then writes snapshot/api.json with local file paths removed.
//
//   npm run build && npm run snapshot          (add -- --force to accept a much smaller snapshot)
import { spawn } from "node:child_process";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const API = process.env.GENESIS_API_URL ?? "http://127.0.0.1:8000";
const PORT = Number(process.env.SNAPSHOT_PORT ?? 3107);
const recording = path.join(root, "snapshot", "api.recording.json");
const output = path.join(root, "snapshot", "api.json");

const PAGES = ["/", "/modules", "/workflows", "/evidence", "/models", "/datasets", "/biology", "/genome", "/causal", "/knowledge", "/quantum", "/experiments", "/lab", "/readiness", "/portfolio", "/frontier", "/ageing", "/expression", "/governance"];
// Example connections offered on the knowledge page (keep in step with PATH_EXAMPLES in src/app/knowledge/page.tsx).
const PATH_EXAMPLES = [["CDKN2A", "breast cancer"], ["MAPT", "Alzheimer's disease"], ["ADAMTS5", "osteoarthritis"], ["PPARGC1B", "obesity"], ["ABCC1", "Docetaxel"], ["CDKN2A", "MAPT"]];
// Bond lengths the quantum slider can reach (0.40 to 3.00 Å in its 0.05 Å steps), so it works in the snapshot.
const BOND_LENGTHS = Array.from({ length: 53 }, (_, i) => (0.4 + 0.05 * i).toFixed(2));
// Well-known ageing genes, looked up in addition to every gene AGE-X selected in all folds.
// Lab page: layout seeds the "Shuffle the layout" button steps through from 42 (keep in step with PlateControls).
const LAB_SEEDS = [42, 2611, 6522, 7731];
// Optimiser sandbox choices offered on the lab page (keep in step with SandboxControls).
const SANDBOX = ["branin", "hartmann3"].flatMap((fn) => ["gp_ei", "random"].flatMap((method) => [7, 21, 42].map((seed) => `fn=${fn}&method=${method}&sseed=${seed}`)));
const EXTRA_GENES = ["Cdkn2a", "Cdkn1a", "Trp53", "Sirt1", "Sirt6", "Mtor", "Igf1r", "Foxo3", "Lmna", "Tert", "Apoe", "Kl", "Ghr", "Pappa"];

const LOCAL_PATH = /([A-Za-z]:\\[^\s"'<>]+|\/(?:mnt|home|Users|sessions|tmp|root|private)\/[^\s"'<>]+)/g;

function apiHeaders() {
  return process.env.GENESIS_API_KEY ? { Authorization: `Bearer ${process.env.GENESIS_API_KEY}` } : {};
}

async function waitFor(url, seconds) {
  for (let i = 0; i < seconds * 2; i++) {
    try {
      const r = await fetch(url);
      if (r.status < 500) return true;
    } catch {
      // not up yet
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  return false;
}

/** Replace absolute paths on this machine anywhere in the recorded answers. */
function scrub(value, counter) {
  if (typeof value === "string") {
    return value.replace(LOCAL_PATH, () => {
      counter.paths++;
      return "[local path]";
    });
  }
  if (Array.isArray(value)) return value.map((v) => scrub(v, counter));
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, scrub(v, counter)]));
  return value;
}

async function main() {
  const probe = await fetch(`${API}/api/v1/system/modules`, { headers: apiHeaders() }).catch(() => null);
  if (!probe?.ok) {
    console.error(`The GENESIS-X API isn't answering at ${API}. Start it with "genesis-x serve" first.`);
    process.exit(1);
  }
  if (!existsSync(path.join(root, ".next", "BUILD_ID"))) {
    console.error('No production build yet. Run "npm run build" first.');
    process.exit(1);
  }
  rmSync(recording, { force: true });
  const env = { ...process.env, GENESIS_SNAPSHOT_RECORD: recording, GENESIS_SNAPSHOT: "0", GENESIS_API_URL: API };
  delete env.VERCEL;
  const next = spawn(process.execPath, [path.join(root, "node_modules", "next", "dist", "bin", "next"), "start", "-p", String(PORT)], { cwd: root, env, stdio: "ignore" });
  try {
    if (!(await waitFor(`http://127.0.0.1:${PORT}/`, 60))) throw new Error("The dashboard did not start.");
    const agex = await fetch(`${API}/api/v1/genomics/agex-genes`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const genes = [...new Set([...(agex.genes ?? []).map((g) => g.symbol), ...EXTRA_GENES])];
    const kg = await fetch(`${API}/api/v1/knowledge-graph/agex`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const lineage = await fetch(`${API}/api/v1/knowledge-graph/lineage`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const molecules = await fetch(`${API}/api/v1/quantum/molecules`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const value = await fetch(`${API}/api/v1/experiments/value`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const protocols = await fetch(`${API}/api/v1/lab/protocols`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const campaigns = await fetch(`${API}/api/v1/lab/campaigns`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const qpcr = (value.candidates ?? []).filter((c) => c.kind === "qpcr_age_comparison").map((c) => c.id);
    const readiness = await fetch(`${API}/api/v1/manufacturing/readiness/live`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const deList = await fetch(`${API}/api/v1/genomics/de`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const atlasNow = await fetch(`${API}/api/v1/aging/atlas`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const audits = await fetch(`${API}/api/v1/datasets/audits`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const horizon = await fetch(`${API}/api/v1/frontier/horizon`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const conformal = await fetch(`${API}/api/v1/frontier/conformal`, { headers: apiHeaders() }).then((r) => r.json()).catch(() => ({}));
    const pages = [
      ...PAGES,
      ...genes.map((g) => `/genome?gene=${encodeURIComponent(g)}`),
      ...(kg.nodes ?? []).map((n) => `/knowledge?node=${encodeURIComponent(n.id)}`),
      ...(lineage.nodes ?? []).map((n) => `/knowledge?trace=${encodeURIComponent(n.id)}`),
      ...PATH_EXAMPLES.map(([from, to]) => `/knowledge?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`),
      ...(molecules.items ?? []).flatMap((m) => [`/quantum?molecule=${encodeURIComponent(m.id)}`, ...BOND_LENGTHS.map((r) => `/quantum?molecule=${encodeURIComponent(m.id)}&r=${r}`)]),
      ...qpcr.slice(1).map((id) => `/lab?candidate=${encodeURIComponent(id)}`),
      ...LAB_SEEDS.flatMap((seed) => [`/lab?seed=${seed}`, `/lab?format=384&seed=${seed}`, `/lab?format=384&edges=1&seed=${seed}`]).filter((p) => p !== "/lab?seed=42"),
      "/lab?edges=1", "/lab?view=optimiser",
      ...SANDBOX.map((q) => `/lab?${q}`), ...SANDBOX.map((q) => `/lab?view=optimiser&${q}`),
      ...(protocols.items ?? []).map((p) => `/lab?protocol=${encodeURIComponent(p.id)}`),
      ...(campaigns.items ?? []).map((c) => `/lab?campaign=${encodeURIComponent(c.id)}`),
      ...(readiness.candidates ?? []).slice(1).map((c) => `/readiness?gene=${encodeURIComponent(c.symbol)}`),
      ...(horizon.entries ?? []).map((e) => `/frontier?entry=${encodeURIComponent(e.id)}`),
      ...(deList.contexts ?? []).map((c) => `/expression?context=${encodeURIComponent(c.key)}`),
      ...(atlasNow.hallmarks ?? []).map((h) => `/ageing?hallmark=${encodeURIComponent(h.id)}`),
      ...(audits.items ?? []).map((a) => `/datasets?audit=${encodeURIComponent(a.dataset_version_id)}`),
      ...(conformal.alphas ?? []).flatMap((a) => (conformal.scores ?? []).map((s) => `/frontier?alpha=${a}&score=${s}`)),
    ];
    let done = 0;
    for (const page of pages) {
      const r = await fetch(`http://127.0.0.1:${PORT}${page}`);
      const html = await r.text();
      const apiError = html.includes('class="api-error"');
      done++;
      if (apiError || r.status !== 200 || PAGES.includes(page) || done % 50 === 0) console.log(`${r.status === 200 && !apiError ? "ok  " : "FAIL"} ${page} (${done}/${pages.length})`);
      if (r.status !== 200) throw new Error(`${page} answered ${r.status}`);
      if (apiError) throw new Error(`${page} shows an API error, so the snapshot would publish it. Check that the API runs from the project folder with your data roots set.`);
    }
  } finally {
    next.kill();
  }
  const raw = JSON.parse(readFileSync(recording, "utf8"));
  // Refuse a snapshot that lost most of what the published one shows (an API on the wrong database, missing results).
  const before = existsSync(output) ? Object.keys(JSON.parse(readFileSync(output, "utf8")).responses ?? {}) : [];
  const after = new Set(Object.keys(raw.responses));
  const lost = before.filter((k) => !after.has(k));
  if (before.length && after.size < before.length * 0.8 && !process.argv.includes("--force")) {
    rmSync(recording, { force: true });
    throw new Error(`The new snapshot has ${after.size} API answers against ${before.length} in the current one; nothing was written. Missing, for example: ${lost.slice(0, 6).join(", ")}. If that is intended, run: npm run snapshot -- --force`);
  }
  const unavailable = Object.entries(raw.responses)
    .filter(([k, v]) => ["/genomics/status", "/causal/falsification", "/quantum/report", "/knowledge-graph/reference/status", "/experiments/value"].includes(k) && v.body && v.body.available === false)
    .map(([k]) => k);
  if (unavailable.length) console.warn(`Warning: ${unavailable.join(" and ")} reported nothing available; those pages will show their setup instructions.`);
  const counter = { paths: 0 };
  const clean = { captured_at: new Date().toISOString(), note: raw.note, responses: scrub(raw.responses, counter) };
  writeFileSync(output, JSON.stringify(clean));
  rmSync(recording, { force: true });
  const kb = Math.round(readFileSync(output).length / 1024);
  console.log(`\nWrote snapshot/api.json: ${Object.keys(clean.responses).length} API answers, ${kb} KB, ${counter.paths} local paths removed.`);
}

main().catch((error) => {
  console.error(error.message ?? error);
  process.exit(1);
});
