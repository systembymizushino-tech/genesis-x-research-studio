// Server-only API client. Runs in Next.js server components and server actions,
// so GENESIS_API_KEY never reaches the browser.
import "server-only";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number; code: string; message: string };

const BASE = process.env.GENESIS_API_URL ?? "http://127.0.0.1:8000";

function headers(extra?: Record<string, string>): HeadersInit {
  const key = process.env.GENESIS_API_KEY;
  return {
    "Content-Type": "application/json",
    ...(key ? { Authorization: `Bearer ${key}` } : {}),
    ...extra,
  };
}

export async function api<T>(path: string, init?: { method?: "GET" | "POST"; body?: unknown; headers?: Record<string, string> }): Promise<ApiResult<T>> {
  try {
    const response = await fetch(`${BASE}/api/v1${path}`, {
      method: init?.method ?? "GET",
      headers: headers(init?.headers),
      body: init?.body === undefined ? undefined : JSON.stringify(init.body),
      cache: "no-store",
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      return {
        ok: false,
        status: response.status,
        code: payload?.error?.code ?? "http_error",
        message: payload?.error?.message ?? response.statusText,
      };
    }
    return { ok: true, data: payload as T };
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
