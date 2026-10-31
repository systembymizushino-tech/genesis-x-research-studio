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

export interface CoreNode {
  id: string;
  name: string;
  kind: "service" | "domain";
  status: string;
  href?: string;
}

export interface PipelineRun {
  id: string;
  workflow: string;
  state: string;
  created: string;
}

export interface LadderClaim {
  id: string;
  statement: string;
  maturity: string;
  status: string;
}

export interface LifecycleVersion {
  id: string;
  label: string;
  lifecycle: string;
}

export interface GaugeMetric {
  id: string;
  label: string;
  value: number; // 0..1
  tone: Tone;
}

export interface VaultDataset {
  id: string;
  name: string;
  license: string;
  bytes: number;
  versions: number;
  commercial: boolean;
}

export type SceneSpec =
  | { scene: "core"; callouts: Callout[]; nodes: CoreNode[]; labels: boolean }
  | { scene: "pipeline"; callouts: Callout[]; runs: PipelineRun[]; definitions: number }
  | { scene: "ladder"; callouts: Callout[]; claims: LadderClaim[] }
  | { scene: "lifecycle"; callouts: Callout[]; versions: LifecycleVersion[]; gauge: GaugeMetric[]; donors: { id: string; heldout: boolean }[] }
  | { scene: "vault"; callouts: Callout[]; datasets: VaultDataset[] }
  | { scene: "chain"; callouts: Callout[]; events: number; firstInvalid: number | null; pending: number }
  | { scene: "dogma"; callouts: Callout[]; chapter: number }
  | { scene: "nosignal"; callouts: Callout[] };

export type SceneName = SceneSpec["scene"];

export interface HoverInfo {
  id: string;
  title: string;
  detail: string;
  position: Vec3;
}
