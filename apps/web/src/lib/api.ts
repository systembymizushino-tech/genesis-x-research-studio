// Server-only API client. Runs in Next.js server components and server actions,
// so GENESIS_API_KEY never reaches the browser.
import "server-only";

import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number; code: string; message: string };

const BASE = process.env.GENESIS_API_URL ?? "http://127.0.0.1:8000";

// ------------------------------------------------------------------ read-only snapshot
//
// A hosted copy of the dashboard (Vercel) has no platform API to call, so it serves answers
// recorded from a real API instead: snapshot/api.json, made with `npm run snapshot`. Snapshot
// mode is on when GENESIS_SNAPSHOT=1, or on Vercel unless GENESIS_LIVE=1 points it at a live API.

export const SNAPSHOT = process.env.GENESIS_SNAPSHOT === "1" || (process.env.VERCEL === "1" && process.env.GENESIS_LIVE !== "1");
const SNAPSHOT_FILE = path.join(process.cwd(), "snapshot", "api.json");
const RECORD_FILE = process.env.GENESIS_SNAPSHOT_RECORD;

interface Recorded {
  status: number;
  body: unknown;
}

interface SnapshotFile {
  captured_at: string;
  note: string;
  responses: Record<string, Recorded>;
}

let loaded: { file: SnapshotFile; lower: Map<string, string> } | null = null;

function snapshot() {
  if (!loaded) {
    const file = JSON.parse(readFileSync(SNAPSHOT_FILE, "utf8")) as SnapshotFile;
    loaded = { file, lower: new Map(Object.keys(file.responses).map((k) => [k.toLowerCase(), k])) };
  }
  return loaded;
}

/** When the snapshot was taken, or null when the dashboard talks to a live API. */
export function snapshotInfo(): { capturedAt: string } | null {
  return SNAPSHOT ? { capturedAt: snapshot().file.captured_at } : null;
}

/** Recorded GET paths that start with `prefix` (for listing what a snapshot can show). */
export function snapshotPaths(prefix: string): string[] {
  return SNAPSHOT ? Object.keys(snapshot().file.responses).filter((k) => k.startsWith(prefix)) : [];
}

function replay<T>(apiPath: string, method: string): ApiResult<T> {
  if (method !== "GET") {
    return { ok: false, status: 405, code: "read_only", message: "This is a read-only snapshot, so actions are switched off. They work when the dashboard runs against your own GENESIS-X API." };
  }
  const { file, lower } = snapshot();
  const hit = file.responses[apiPath] ?? file.responses[lower.get(apiPath.toLowerCase()) ?? ""];
  if (!hit) return { ok: false, status: 404, code: "not_in_snapshot", message: "This read-only snapshot doesn't include that view." };
  return answer<T>(hit.status, hit.body, "");
}

let recorded: Record<string, Recorded> | null = null;

function record(apiPath: string, status: number, body: unknown) {
  if (!RECORD_FILE) return;
  if (!recorded) {
    try {
      recorded = (JSON.parse(readFileSync(RECORD_FILE, "utf8")) as SnapshotFile).responses;
    } catch {
      recorded = {};
    }
  }
  recorded[apiPath] = { status, body };
  const out: SnapshotFile = { captured_at: new Date().toISOString(), note: "Recorded GENESIS-X API answers for the read-only dashboard.", responses: recorded };
  writeFileSync(RECORD_FILE, JSON.stringify(out));
}

function answer<T>(status: number, payload: unknown, statusText: string): ApiResult<T> {
  if (status < 200 || status >= 300) {
    const error = (payload as { error?: { code?: string; message?: string } } | null)?.error;
    return { ok: false, status, code: error?.code ?? "http_error", message: error?.message ?? statusText };
  }
  return { ok: true, data: payload as T };
}

function headers(extra?: Record<string, string>): HeadersInit {
  const key = process.env.GENESIS_API_KEY;
  return {
    "Content-Type": "application/json",
    ...(key ? { Authorization: `Bearer ${key}` } : {}),
    ...extra,
  };
}

export async function api<T>(apiPath: string, init?: { method?: "GET" | "POST"; body?: unknown; headers?: Record<string, string> }): Promise<ApiResult<T>> {
  const method = init?.method ?? "GET";
  if (SNAPSHOT) return replay<T>(apiPath, method);
  try {
    const response = await fetch(`${BASE}/api/v1${apiPath}`, {
      method,
      headers: headers(init?.headers),
      body: init?.body === undefined ? undefined : JSON.stringify(init.body),
      cache: "no-store",
    });
    const payload = await response.json().catch(() => null);
    if (method === "GET") record(apiPath, response.status, payload);
    return answer<T>(response.status, payload, response.statusText);
  } catch {
    return { ok: false, status: 0, code: "api_unreachable", message: `The GENESIS-X API is not reachable at ${BASE}. Start it with "genesis-x serve".` };
  }
}

export type ModuleStatus =
  | "existing_verified"
  | "existing_unverified"
  | "partially_implemented"
  | "planned"
  | "experimental"
  | "validated_for_scope"
  | "retired";

export interface DomainEntry {
  id: string;
  name: string;
  status: ModuleStatus;
  location: string | null;
  api_namespace: string | null;
  additional_module: string | null;
  layer: string;
}

export interface ServiceEntry {
  id: string;
  name: string;
  status: ModuleStatus;
  location: string | null;
  implemented: string[];
  gaps: string[];
}

export interface Registry {
  updated: string;
  counts: Record<string, number>;
  services: ServiceEntry[];
  domains: DomainEntry[];
  baseline: { id: string; name: string; status: ModuleStatus; note: string }[];
}

export interface Run {
  id: string;
  workflow_id: string;
  workflow_version: string;
  state: string;
  requested_by: string;
  created_at: string;
  finished_at: string | null;
  error: { code?: string; message?: string } | null;
}

export interface Claim {
  id: string;
  statement: string;
  claim_type: string;
  status: string;
  maturity: string;
  created_by: string;
  created_at: string;
}

export interface ModelVersion {
  id: string;
  version: string;
  lifecycle: string;
  artifact_uri: string;
  validation: { status: string; independent_validation: boolean };
  limitations: string[];
  created_at: string;
}

export interface Model {
  id: string;
  name: string;
  module: string;
  task: string;
  intended_use: string;
  versions: ModelVersion[];
}

export interface Approval {
  id: string;
  action: string;
  subject_type: string;
  subject_id: string;
  reasons: string[];
  requested_by: string;
  decision: string;
  created_at: string;
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  version: string;
  uri: string;
  checksum_sha256: string | null;
  size_bytes: number | null;
  qc_status: string;
  lineage: Record<string, unknown>;
  created_at: string;
}

export interface Dataset {
  id: string;
  name: string;
  source: string;
  organism: string | null;
  tissue: string | null;
  assay: string | null;
  license: string;
  permitted_uses: string[];
  steward: string;
  description: string | null;
  created_at: string;
  versions: DatasetVersion[];
}

export interface RunDetail extends Run {
  inputs: Record<string, unknown>;
  parameters: Record<string, unknown>;
  outputs: Record<string, unknown>;
}

export interface ResultRecord {
  id: string;
  run_id: string;
  result_type: string;
  payload_uri: string;
  payload_sha256: string;
  summary: Record<string, unknown>;
  created_at: string;
}

export interface RunReport {
  run: RunDetail;
  results: ResultRecord[];
  passport: Record<string, unknown> | null;
  output_verification: { verified: boolean } | Record<string, unknown> | null;
}

// ------------------------------------------------------------------ OMNI-GENOME-X

export interface GeneRow {
  species: string;
  gene_id: string;
  symbol: string;
  chrom: string;
  start: number;
  end: number;
  strand: string;
  biotype: string;
  xref: string | null;
}

export interface Ortholog {
  species: string;
  symbol: string;
  entrez: string | null;
  xref: string | null;
}

export interface AgingAnnotation {
  source: string;
  detail: string;
  via: string | null;
}

export interface GeneDetail extends GeneRow {
  orthologs: Ortholog[];
  go: Record<string, { id: string; name: string }[]>;
  pathways: { id: string; name: string }[];
  aging: AgingAnnotation[];
}

export interface GenomicsStatus {
  available: boolean;
  message?: string;
  index_result_id?: string;
  run_id?: string;
  uri?: string;
  sha256?: string;
  built_at?: string;
  counts?: Record<string, number>;
  skipped?: string[];
  sources?: Record<string, { dataset: string; dataset_version_id: string; version: string; uri: string; sha256: string | null }>;
  limitations?: string[];
}

export interface ChromosomeRow {
  chrom: string;
  span: number;
  genes: number;
  protein_coding: number;
  bin_size: number;
  density: number[];
}

export interface EnrichmentRow {
  collection: string;
  id: string;
  name: string;
  set_size: number;
  overlap: number;
  genes: string[];
  expected: number;
  fold_enrichment: number | null;
  p_value: number;
  q_value: number;
}

export interface EnrichmentCollection {
  collection: string;
  universe_annotated: number;
  hits_annotated: number;
  hits_not_annotated: string[];
  sets_tested: number;
  results: EnrichmentRow[];
}

export interface StableGene {
  symbol: string;
  selected_folds: number;
  mean_selection_rank: number;
  locus: GeneRow | null;
  orthologs?: Ortholog[];
  aging?: AgingAnnotation[];
  pathways?: { id: string; name: string }[];
  processes?: { id: string; name: string }[];
}

export interface AgexGenes {
  available: boolean;
  message?: string;
  run_id?: string;
  n_folds?: number;
  min_folds?: number;
  cell_type?: string | null;
  dataset_ref?: { dataset_version_id: string; dataset_id: string; version: string; uri: string };
  genes?: StableGene[];
  enrichment?: {
    source_run_id: string;
    hits: string[];
    universe_size: number;
    cell_type: string | null;
    min_folds: number;
    n_folds: number;
    collections: EnrichmentCollection[];
    index_result_id: string;
    limitations: string[];
    result_id: string;
    run_id: string;
  } | null;
}

// ------------------------------------------------------------------ Domain D: falsification

export interface FalsificationTestRecord {
  id: string;
  title: string;
  claim: string;
  null_hypothesis: string;
  prediction: string;
  statistic: string;
  criterion: string;
  verdict: "survived" | "falsified" | "not_run";
  result: string;
  observed: number | null;
  p_value: number | null;
  method?: string;
  null?: { n: number; mean: number; sd: number; quantiles: Record<string, number>; histogram: { values?: number[]; edges?: number[]; counts: number[] }; scale?: string };
  details?: Record<string, unknown>;
}

export interface FalsificationReport {
  available: boolean;
  message?: string;
  result_id?: string;
  run_id?: string;
  created_at?: string;
  preregistration_sha256?: string;
  cell_type?: string;
  dataset_ref?: { dataset_version_id: string; dataset_id: string; version: string; uri: string; sha256: string | null };
  n_donors?: number;
  observed_accuracy?: number;
  every_fold_genes?: string[];
  counts?: { survived: number; falsified: number; not_run: number };
  tests?: FalsificationTestRecord[];
  limitations?: string[];
}

// ------------------------------------------------------------------ Domain K: knowledge graph and lineage

export interface KgNode {
  id: string;
  kind: string;
  name: string;
  source?: string;
  seed?: boolean;
}

export interface KgNeighbor {
  metaedge: string;
  verb: string;
  direction: "in" | "out";
  node: KgNode;
}

export interface KgStatus {
  available: boolean;
  message?: string;
  result_id?: string;
  run_id?: string;
  built_at?: string;
  counts?: Record<string, number>;
  skipped?: string[];
  sources?: Record<string, { dataset: string; version: string; sha256: string | null; uri: string }>;
  kinds?: { kind: string; nodes: number }[];
  metaedges?: Record<string, { source: string; verb: string; target: string; bulk: boolean }>;
  limitations?: string[];
}

export interface KgAgex {
  available: boolean;
  message?: string;
  stability_run_id?: string;
  mapping?: { mouse: string; human: string[]; nodes: string[] }[];
  nodes?: KgNode[];
  edges?: { source: string; target: string; metaedge: string }[];
}

export interface KgPathStep {
  from: KgNode;
  metaedge: string;
  verb: string;
  direction: "in" | "out";
  to: KgNode;
}

export interface LineageGraph {
  nodes: { id: string; kind: string; label: string; [key: string]: unknown }[];
  edges: { source: string; target: string; relation: string }[];
  counts: Record<string, number>;
}

// ------------------------------------------------------------------ Domain I: quantum

export interface QuantumBenchmark {
  molecule: string;
  title: string;
  bond_length: number;
  atoms: { element: string; xyz: [number, number, number] }[];
  electrons: number;
  spatial_orbitals: number;
  qubits: number;
  full_qubit_dimension: number;
  sector_dimension: number;
  classical: Record<string, { energy: number; seconds: number }>;
  sector_check: { diagonalised_energy: number | null; matches_fci: boolean };
  errors_vs_fci: Record<string, number>;
  one_norm: number;
  shots_for_chemical_accuracy: number;
  shot_noise?: { shots: number; standard_error: number }[];
  vqe: {
    energy: number; parameters: number; evaluations: number; seconds: number; history: number[]; state: { determinant: string; probability: number }[];
    largest_amplitudes: { excitation: string; theta: number }[]; error_vs_fci: number; chemically_accurate: boolean; cnot_estimate: number;
  };
  verdict: { status: string; summary: string; reasons: string };
}

export interface QuantumReport {
  available: boolean;
  message?: string;
  result_id?: string;
  run_id?: string;
  created_at?: string;
  benchmarks?: QuantumBenchmark[];
  curves?: { molecule: string; points: { r: number; hartree_fock: number; mp2: number; ccsd: number; ccsd_t: number; fci: number; vqe: number; vqe_error: number }[]; summary: string }[];
  summary?: { benchmarks: number; vqe_chemically_accurate: number; advantage_found: number; verdict: string };
  limitations?: string[];
}

// ------------------------------------------------------------------ Domain H: Experiment Value Calculator

export interface ValueCandidate {
  id: string;
  kind: "qpcr_age_comparison" | "independent_cohort_scrnaseq";
  gene: string | null;
  title: string;
  claim: string;
  design: string;
  effect_size_d: number | null;
  planning_effect_d: number | null;
  effect_lower_bound_d: number | null;
  direction: string | null;
  effect_source: string;
  animals_per_group: number;
  reaches_80_percent_power: boolean;
  prior: number;
  prior_reason: string;
  probability_positive: number;
  posterior_if_positive: number;
  posterior_if_negative: number;
  expected_bits: number;
  power: number;
  alpha: number;
  cost: number;
  weeks: number;
  bits_per_100_cost: number;
  rank: number;
  tested_in?: string;
}

export interface ExperimentRecord {
  id: string;
  title: string;
  status: string;
  kind: string;
  created_at: string;
  approval_id: string | null;
  design: {
    candidate_id?: string;
    claim?: string;
    design?: string;
    test?: string;
    prior?: number;
    planned_power?: number;
    alpha?: number;
    animals_per_group?: number;
    conclusion?: ExperimentConclusion;
    [key: string]: unknown;
  };
  controls: Record<string, unknown>;
  observations?: ObservationRecord[];
}

export interface ObservationRecord {
  id: string;
  measurement: string;
  value: number | null;
  unit: string | null;
  quality_status: string;
  conditions: Record<string, string | number>;
  replicate: number | null;
  recorded_by: string | null;
  notes: string | null;
  recorded_at: string;
}

export interface ExperimentConclusion {
  analysis: {
    groups: Record<string, { n: number; mean: number }>;
    comparison?: string;
    statistic: number;
    p_value: number;
    effect_size_d: number;
    alpha: number;
    direction_observed?: string;
    direction_expected?: string | null;
    direction_matches?: boolean | null;
    outcome: "positive" | "negative";
  };
  prior: number;
  posterior: number;
  relation: "supports" | "contradicts";
  claim_id: string;
  next_step: string;
}

export interface ExperimentValueReport {
  available: boolean;
  message?: string;
  result_id?: string;
  run_id?: string;
  created_at?: string;
  cell_type?: string;
  young?: string;
  old?: string;
  dataset_ref?: { uri: string };
  costs?: { unit: string; items: Record<string, number>; designs: Record<string, Record<string, number>>; planning?: Record<string, number> };
  candidates?: ValueCandidate[];
  planned: ExperimentRecord[];
  limitations: string[];
}
