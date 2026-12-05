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
  kind: "rerun" | "cancel" | "verify" | "qc" | "evaluations" | "claim" | "verdict" | "plan" | "conclude";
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
  hrefLabel?: string;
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

/** Domain A: a sample of one dataset's cells in PCA space, coloured by the chosen view. */
export interface CellCloud {
  title: string;
  mode: string;
  points: [number, number, number][];
  colors: string[];
  labels: string[];
  ids: string[];
  legend: { label: string; color: string }[];
}

export interface AuditEntry {
  seq: number;
  operation: string;
  actor: string;
  outcome: string;
  object: string;
  created: string;
}

/** One chromosome of the reference genome: annotated span and protein-coding genes per bin. */
export interface GenomeChrom {
  chrom: string;
  span: number;
  genes: number;
  coding: number;
  binSize: number;
  density: number[];
  agex: number; // AGE-X stable genes on it
  aging: number; // ageing-annotated genes on it
}

/** A gene placed on the genome, with what the reference index knows about it. */
export interface GenomeGene {
  id: string;
  symbol: string;
  chrom: string;
  start: number;
  end: number;
  strand: string;
  biotype: string;
  geneId: string;
  xref: string | null;
  folds?: number;
  nFolds?: number;
  rank?: number;
  orthologs: string[];
  aging: string[];
  pathways: string[];
  processes: string[];
}

/** An annotation tested for over-representation among AGE-X's stable genes. */
export interface GenomeTerm {
  id: string;
  collection: "go_bp" | "reactome" | "genage" | "cellage";
  setId: string;
  name: string;
  overlap: number;
  setSize: number;
  expected: number;
  fold: number | null;
  p: number;
  q: number;
  genes: string[]; // AGE-X gene symbols, as they appear in the gene list
}

/** Ageing-annotated gene as a compact tuple: [chromosome, start (bp), symbol, 1 GenAge | 2 CellAge | 3 both]. */
export type AgingTick = [string, number, string, number];

/** One pre-registered falsification test and its verdict (Domain D). */
export interface FalsificationTest {
  id: string;
  title: string;
  claim: string;
  nullHypothesis: string;
  prediction: string;
  criterion: string;
  statistic: string;
  verdict: "survived" | "falsified" | "not_run";
  result: string;
  pValue: number | null;
  method: string | null;
  /** Null distribution: bar positions on the statistic's scale and how many assignments or random sets fell there. */
  histogram: { x: number[]; counts: number[]; observed: number; scale: string } | null;
  /** Sex check: donors per age group and sex. */
  groups: { label: string; sexes: Record<string, number> }[] | null;
  /** Composition check: the two accuracies compared. */
  bars: { label: string; value: number }[] | null;
}

/** Domain K: a node or edge of the reference graph (Hetionet, ontologies). */
export interface GraphNode {
  id: string;
  kind: string;
  name: string;
  seed: boolean;
  mouse: string | null;
  onPath: boolean;
}

export interface GraphEdge {
  source: string;
  target: string;
  metaedge: string;
  onPath: boolean;
}

/** Domain K: an object of the Discovery Lineage Graph and how it came from another. */
export interface LineageNode {
  id: string;
  kind: string;
  label: string;
  rows: [string, string][];
}

export interface LineageEdge {
  source: string;
  target: string;
  relation: string;
}

/** Domain I: one molecule's benchmark, classical against the simulated VQE. */
export interface QuantumView {
  molecule: string;
  title: string;
  bondLength: number;
  atoms: { element: string; xyz: [number, number, number] }[];
  qubits: number;
  sectorDim: number;
  electrons: number;
  energies: { method: string; label: string; energy: number; error: number; seconds: number }[];
  state: { determinant: string; probability: number }[];
  vqe: { parameters: number; evaluations: number; cnot: number; accurate: boolean; error: number };
  shots: number;
  verdict: { summary: string; reasons: string };
}

export interface QuantumCurve {
  molecule: string;
  points: { r: number; hartree_fock: number; ccsd_t: number; fci: number; vqe: number }[];
}

/** Domain H: one candidate experiment in the decision tree. */
export interface ExperimentNode {
  id: string;
  rank: number;
  label: string;
  replication: boolean;
  bits: number;
  value: number; // bits per 100 cost units
  cost: number;
  prior: number;
  pPositive: number;
  postPositive: number;
  postNegative: number;
  rows: [string, string][];
  /** Experiment planned from this candidate, if any, and what it found. */
  experiment: { id: string; status: string; outcome: "positive" | "negative" | null } | null;
}

/** Domain V: one labware item on the simulated OT-2 deck. */
export interface LabDeckItem {
  name: string;
  label: string;
  slot: number | null; // null: on the temperature module
  kind: "plate" | "tubes" | "tips" | "reservoir";
  rows: number;
  cols: number;
}

/** Domain V: what a plate well is for. */
export interface LabWell {
  well: string;
  role: "sample" | "ntc" | "no_rt" | "positive";
  assay: string;
  sample: string | null;
  group: string | null;
  replicate: number;
}

/** Domain V: a source tube and the volume a person loads into it. */
export interface LabSource {
  labware: string;
  well: string;
  name: string;
  loadUl: number;
}

/** Domain V: one dry-run command, compactly: [command, labware, well or tip number, volume]. */
export type LabMove = ["pick" | "asp" | "disp" | "mix" | "drop", string, string, number];

export interface LabCheck {
  id: string;
  label: string;
  passed: boolean;
  problems: string[];
  detail: string;
}

/** Domain V: the optimiser sandbox drawn as a landscape with the probes it placed. */
export interface LabSurface {
  label: string;
  x: number[];
  y: number[];
  z: number[][];
  minimum: number;
  method: string;
  initial: number;
  points: [number, number, number][]; // x, y, value in evaluation order
}

/** Domain W: one candidate's readiness tower; one status per rung (0..9). */
export interface ReadinessTower {
  symbol: string;
  level: number;
  blocker: string | null;
  statuses: ("met" | "not_met" | "contradicted" | "no_source")[];
  summaries: string[];
}

/** Domain X: one item on the portfolio decision board. */
export interface PortfolioBead {
  id: string;
  title: string;
  metric: number | null;
  unit: string;
  why: string;
  action: string;
  href: string | null;
}

export interface PortfolioLane {
  id: string;
  title: string;
  items: PortfolioBead[];
}

/** Domain Y: one horizon-register entry as a star; its criteria orbit it. */
export type FrontierStatus = "met" | "not_met" | "triggered" | "not_triggered" | "no_source" | "needs_person";

export interface FrontierCriterion {
  side: "advance" | "kill";
  text: string;
  status: FrontierStatus;
  summary: string;
}

export interface FrontierStar {
  id: string;
  title: string;
  short: string;
  field: string;
  domains: number[];
  flag: "kill_criteria_triggered" | "advance_criteria_met" | null;
  criteria: FrontierCriterion[];
}

/** Domain Y: one held-out donor's conformal set at the selected error rate and score. */
export interface FrontierDonor {
  id: string;
  label: string;
  set: string[];
  covered: boolean;
  finite: boolean;
  probabilities: Record<string, number>;
}

/** Domain B: one hallmark of ageing on the atlas wheel; one bead per tissue x cell-type context. */
export interface AtlasContext {
  key: string;
  delta: number; // rho minus the median rho of matched random sets
  rho: number;
  beyond: boolean; // outside the random sets' 95% range
}

export interface AtlasHallmark {
  id: string;
  title: string;
  group: "primary" | "antagonistic" | "integrative";
  genes: number;
  noSource: string | null;
  contexts: AtlasContext[];
  up: number;
  down: number;
  interventions: number;
}

/** Domain B: one person on the epigenetic clock dial. */
export interface ClockSample {
  age: number;
  predicted: number;
  group: string;
}

/** Domain C: one gene in a context's interaction subnetwork. */
export interface NetNode {
  id: string;
  degree: number;
  component: number | null;
  log2fc: number | null;
}

export type SceneSpec =
  | { scene: "core"; callouts: Callout[]; nodes: CoreNode[]; labels: boolean }
  | { scene: "pipeline"; callouts: Callout[]; runs: PipelineRun[]; definitions: number }
  | { scene: "ladder"; callouts: Callout[]; claims: LadderClaim[] }
  | { scene: "lifecycle"; callouts: Callout[]; versions: LifecycleVersion[]; gauge: GaugeMetric[]; donors: { id: string; heldout: boolean }[] }
  | { scene: "vault"; callouts: Callout[]; datasets: VaultDataset[]; cloud?: CellCloud | null }
  | { scene: "chain"; callouts: Callout[]; events: number; firstInvalid: number | null; pending: number; recent?: AuditEntry[] }
  | { scene: "dogma"; callouts: Callout[]; chapter: number }
  | {
      scene: "genome";
      callouts: Callout[];
      chromosomes: GenomeChrom[];
      genes: GenomeGene[];
      terms: GenomeTerm[];
      aging: AgingTick[];
      found: GenomeGene | null;
      context: { runId: string | null; enrichmentRun: string | null; cellType: string | null; universe: number; nFolds: number };
    }
  | { scene: "causal"; callouts: Callout[]; tests: FalsificationTest[]; resultId: string | null; finding: string }
  | { scene: "graph"; callouts: Callout[]; nodes: GraphNode[]; edges: GraphEdge[]; lineage: { nodes: LineageNode[]; edges: LineageEdge[] }; bridge: { from: string; to: string[] } | null }
  | { scene: "quantum"; callouts: Callout[]; view: QuantumView; curve: QuantumCurve | null; benchmarks: { molecule: string; title: string; qubits: number; accurate: boolean }[] }
  | { scene: "experiments"; callouts: Callout[]; candidates: ExperimentNode[]; resultId: string | null; summary: string }
  | {
      scene: "lab";
      callouts: Callout[];
      mode: "plate" | "surface";
      title: string;
      status: string;
      format: "96" | "384";
      deck: LabDeckItem[];
      temperature: { slot: number; celsius: number } | null;
      wells: LabWell[];
      sources: LabSource[];
      path: LabMove[];
      checks: LabCheck[];
      reactionUl: number;
      surface: LabSurface | null;
    }
  | { scene: "readiness"; callouts: Callout[]; towers: ReadinessTower[]; rungs: string[]; blockerLevel: number | null; blockerLabel: string | null }
  | { scene: "portfolio"; callouts: Callout[]; lanes: PortfolioLane[]; headline: string | null }
  | { scene: "frontier"; callouts: Callout[]; stars: FrontierStar[]; donors: FrontierDonor[]; classes: string[]; needed: number | null; alphaLabel: string }
  | { scene: "atlas"; callouts: Callout[]; hallmarks: AtlasHallmark[]; selected: string | null; clock: ClockSample[]; clockLabel: string | null; groups: string[] }
  | { scene: "network"; callouts: Callout[]; title: string; nodes: NetNode[]; edges: [string, string][]; hubs: string[]; enrichment: string | null }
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
