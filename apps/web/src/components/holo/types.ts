// Plain-JSON payloads that server components hand to the 3D projection.

export type Tone = "live" | "valid" | "ghost" | "warn" | "fault" | "quiet";
export type Vec3 = [number, number, number];

export interface Callout {
  id: string;
  value: string;
  label: string;
  anchor: Vec3;
  side?: "left" | "right";
  tone?: Tone;
}

/** Something a viewer can act on from the information panel. */
export interface TargetAction {
  kind: "rerun" | "cancel" | "verify" | "qc" | "evaluations";
  id: string;
  label: string;
}

/** Everything the information panel shows about a clickable object. */
export interface Target {
  id: string;
  title: string;
  detail: string;
  kind?: string;
  rows?: [string, string][];
  body?: string;
  href?: string;
  actions?: TargetAction[];
}

export interface CoreNode {
  id: string;
  name: string;
  kind: "service" | "domain";
  status: string;
  href?: string;
  location?: string | null;
  api?: string | null;
  layer?: string;
  related?: string | null;
  implemented?: string[];
  gaps?: string[];
}

export interface PipelineRun {
  id: string;
  workflow: string;
  state: string;
  created: string;
  version?: string;
  finished?: string | null;
  requestedBy?: string;
  error?: string | null;
}

export interface LadderClaim {
  id: string;
  statement: string;
  maturity: string;
  status: string;
  claimType?: string;
  createdBy?: string;
  created?: string;
}

export interface LifecycleVersion {
  id: string;
  label: string;
  lifecycle: string;
  validation?: string;
  artifact?: string;
  created?: string;
  limitations?: string[];
}

export interface GaugeMetric {
  id: string;
  label: string;
  value: number; // 0..1
  tone: Tone;
  explain?: string;
}

export interface VaultDataset {
  id: string;
  name: string;
  license: string;
  bytes: number;
  versions: number;
  commercial: boolean;
  description?: string | null;
  uses?: string[];
  versionId?: string;
  versionLabel?: string;
  sha?: string | null;
  qc?: string;
  uri?: string;
}

export interface AuditEntry {
  seq: number;
  operation: string;
  actor: string;
  outcome: string;
  object: string;
  created: string;
}

export type SceneSpec =
  | { scene: "core"; callouts: Callout[]; nodes: CoreNode[]; labels: boolean }
  | { scene: "pipeline"; callouts: Callout[]; runs: PipelineRun[]; definitions: number }
  | { scene: "ladder"; callouts: Callout[]; claims: LadderClaim[] }
  | { scene: "lifecycle"; callouts: Callout[]; versions: LifecycleVersion[]; gauge: GaugeMetric[]; donors: { id: string; heldout: boolean }[] }
  | { scene: "vault"; callouts: Callout[]; datasets: VaultDataset[] }
  | { scene: "chain"; callouts: Callout[]; events: number; firstInvalid: number | null; pending: number; recent?: AuditEntry[] }
  | { scene: "dogma"; callouts: Callout[]; chapter: number }
  | { scene: "nosignal"; callouts: Callout[] };

export type SceneName = SceneSpec["scene"];

export interface HoverInfo {
  id: string;
  title: string;
  detail: string;
  position: Vec3;
}

export interface FocusRequest {
  position: Vec3;
  radius: number;
  nonce: number;
}
