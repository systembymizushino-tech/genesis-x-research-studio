import { BandChart, SurfaceMap } from "@/components/LabCharts";
import { CampaignActions, CampaignCreate, MakeProtocol, PlateControls, ProtocolActions, SandboxControls, ScriptViewer, ViewSwitch } from "@/components/LabControls";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { LabCheck, LabDeckItem, LabMove, LabSource, LabSurface, LabWell, SceneSpec } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel, Status, when } from "@/components/ui";
import { api } from "@/lib/api";
import { LAB_COLORS } from "@/lib/labColors";
import { leftColumn, noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

// --- API shapes --------------------------------------------------------------------------------

interface Labware { name: string; load_name: string; slot: number | null; on_module: boolean; label: string }
interface Protocol {
  id: string; title: string; plate_format: "96" | "384"; plate: string; labware: Labware[];
  pipettes: { name: string; model: string; mount: string; tip_racks: string[] }[];
  temperature: { module: string; slot: number; target_c: number } | null;
  reagents: { name: string; role: string; location: { labware: string; well: string }; load_ul: number }[];
  wells: { well: string; role: LabWell["role"]; assay: string; sample_id: string | null; group: string | null; replicate: number }[];
  blocks: { label: string; pipette: string; volume_ul: number; tip: string; transfers: unknown[]; mix_repetitions: number; mix_volume_ul: number | null }[];
  requirements: { target_assays: string[]; reference_assay: string; controls: string[]; control_replicates: number; technical_replicates: number; reaction_ul: number };
  source: Record<string, unknown>; notes: string[];
}
interface Checks { passed: boolean; status: string; checks: (LabCheck & { n_problems: number })[]; tips: Record<string, number> }
interface Layout { plate_format: string; avoid_edges: boolean; seed: number; usable_wells: number; used_wells: number; balance: { group: string; wells: number; mean_row_fraction: number; mean_column_fraction: number; edge_wells: number }[] }
interface DryRun {
  ok: boolean; matches_plan: boolean; error: { step: number; message: string } | null; mismatches: unknown[]; n_steps: number; command_counts: Record<string, number>;
  tips_used: Record<string, number>; path: { command: string; labware: string | null; well: string | null; volume: number | null; tip: number | null }[];
  first_steps?: Record<string, unknown>[]; simulator: string;
}
interface Preview { status: string; protocol: Protocol; fingerprint: string; checks: Checks; layout: Layout; dry_run: DryRun; script: string; limitations: string[] }
interface Stored {
  id: string; title: string; status: string; created_at: string; fingerprint: string; source_experiment_id: string; settings: { plate_format: string; avoid_edges: boolean; seed: number };
  release: { approval_id: string; approver: string; released_by: string; released_at: string } | null; approval: { id: string; decision: string; requested_by: string; approver: string | null; rationale: string | null } | null;
  dry_runs: { at: string; by: string; ok: boolean; n_steps: number }[]; protocol: Protocol; checks: Checks; layout: Layout; limitations: string[];
}
interface Script { status: string; released: boolean; text: string; filename: string }
interface Candidate { id: string; kind: string; gene?: string; rank: number; title: string; animals_per_group: number }
interface Ranking { available: boolean; candidates?: Candidate[]; planned: { id: string; title: string; status: string; kind: string; design: { kind?: string } }[] }
interface CampaignListItem { id: string; title: string; status: string; created_at: string; objective: { measurement: string; direction: string; unit?: string | null }; parameters: string[]; budget: number; suggestions: number }
interface Campaign {
  id: string; title: string; status: string; created_at: string; budget: number; budget_used: number; best_so_far: number[];
  design: { objective: { measurement: string; unit: string | null; direction: string }; parameters: { name: string; low: number; high: number; unit: string | null }[]; initial_points: number; budget: number; optimizer: string;
    suggestions: { index: number; method: string; params: Record<string, number>; status: string; expected_improvement?: number; predicted_mean?: number; predicted_sd?: number; suggested_by: string; suggested_at: string }[] };
  measurements: { id: string; params: Record<string, number>; suggestion_index: number | null; value: number | null; quality_status: string; recorded_by: string; recorded_at: string; notes: string | null }[];
  best: { value: number; params: Record<string, number> } | null;
  model: { kind: string; fitted_on: number; note: string; slices_through_best: { parameter: string; x: number[]; mean: number[]; sd: number[] }[] } | null;
}
interface MethodSummary { final_regret_median: number; final_regret_q25: number; final_regret_q75: number; median_curve: number[]; q25_curve: number[]; q75_curve: number[] }
interface Benchmark {
  available: boolean; message?: string; run_id?: string; created_at?: string; label?: string; budget?: number; initial_points?: number; repeats?: number;
  results?: { function: string; label: string; dimensions: number; known_minimum: number; methods: { gp_ei: MethodSummary; random: MethodSummary }; paired: { gp_ei_better: number; ties: number; random_better: number; repeats: number; wilcoxon_p: number | null } }[];
}
interface SandboxRun { label: string; known_minimum: number; x: number[][]; y: number[]; best_so_far: number[]; regret: number[]; initial_points: number; method: string; note: string }
interface Surface { label: string; x: number[]; y: number[]; z: number[][]; known_minimum: number; note: string }
interface LabStatus { robot: string; api_level: string; protocols: number; protocols_by_status: Record<string, number>; campaigns: number; limitations: string[] }

type Params = { candidate?: string; format?: string; edges?: string; seed?: string; protocol?: string; campaign?: string; view?: string; fn?: string; method?: string; sseed?: string };

const ROLE_LABEL: Record<LabWell["role"], string> = { sample: "Sample", ntc: "No-template control", no_rt: "No-RT control", positive: "Positive control" };
const SOURCE_LABEL: Record<string, string> = { "control:ntc": "No-template control (nuclease-free water)", "control:no_rt": "No-RT control (RNA without reverse transcriptase)", "control:positive": "Positive control (calibrator cDNA)" };
const ROLE_CODE: Record<LabWell["role"], string> = { sample: "", ntc: "N", no_rt: "R", positive: "P" };
const STEP: Record<string, LabMove[0]> = { pick_up_tip: "pick", aspirate: "asp", dispense: "disp", mix: "mix", drop_tip: "drop" };
const PROTOCOL_PILL: Record<string, [string, string]> = {
  preview: ["warn", "Preview: not stored"], draft: ["live", "Draft: interlocks pass"], blocked: ["fault", "Blocked by an interlock"],
  awaiting_release: ["warn", "Awaiting a reviewer"], released: ["valid", "Released"], rejected: ["fault", "Release rejected"],
};

function ProtocolPill({ status }: { status: string }) {
  const [tone, label] = PROTOCOL_PILL[status] ?? ["ghost", status.replaceAll("_", " ")];
  return <span className={`pill tone-${tone}`}>{label}</span>;
}

const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(2) : Math.abs(v) >= 0.001 ? v.toFixed(4) : v.toExponential(2));

function deckItems(p: Protocol): LabDeckItem[] {
  const geometry: Record<string, { kind: LabDeckItem["kind"]; rows: number; cols: number }> = {
    biorad_96_wellplate_200ul_pcr: { kind: "plate", rows: 8, cols: 12 },
    appliedbiosystemsmicroamp_384_wellplate_40ul: { kind: "plate", rows: 16, cols: 24 },
    nest_12_reservoir_15ml: { kind: "reservoir", rows: 1, cols: 12 },
  };
  return p.labware.map((l) => {
    const g = geometry[l.load_name] ?? (l.load_name.includes("tiprack") ? { kind: "tips" as const, rows: 8, cols: 12 } : { kind: "tubes" as const, rows: 4, cols: 6 });
    return { name: l.name, label: l.label, slot: l.on_module ? null : l.slot, ...g };
  });
}

function sceneFor(p: Protocol, checks: Checks, run: DryRun, status: string, readings: { value: string; label: string; tone?: "live" | "warn" | "fault" | "valid" }[], surface: LabSurface | null, mode: "plate" | "surface"): SceneSpec {
  const wells: LabWell[] = p.wells.map((w) => ({ well: w.well, role: w.role, assay: w.assay, sample: w.sample_id, group: w.group, replicate: w.replicate }));
  const sources: LabSource[] = p.reagents.map((r) => ({ labware: r.location.labware, well: r.location.well, name: r.name, loadUl: r.load_ul }));
  const path: LabMove[] = run.path.map((s) => [STEP[s.command], s.labware ?? "", s.command === "pick_up_tip" ? String(s.tip ?? 0) : s.well ?? "", s.volume ?? 0]);
  return {
    scene: "lab", mode, title: p.title, status, format: p.plate_format, deck: deckItems(p),
    temperature: p.temperature ? { slot: p.temperature.slot, celsius: p.temperature.target_c } : null,
    wells, sources, path, checks: checks.checks.map((c) => ({ id: c.id, label: c.label, passed: c.passed, problems: c.problems, detail: c.detail })),
    reactionUl: p.requirements.reaction_ul, surface,
    callouts: leftColumn(readings.map((r, i) => ({ id: `r${i}`, value: r.value, label: r.label, tone: r.tone ?? "live" })), -2.6, 2.0, 1.15),
  };
}

function PlateMap({ protocol, groups }: { protocol: Protocol; groups: string[] }) {
  const rows = protocol.plate_format === "96" ? 8 : 16;
  const cols = protocol.plate_format === "96" ? 12 : 24;
  const byWell = new Map(protocol.wells.map((w) => [w.well, w]));
  const color = (w: Protocol["wells"][number]) => (w.role === "sample" ? (groups.indexOf(w.group ?? "") === 1 ? LAB_COLORS.g1 : LAB_COLORS.g0) : LAB_COLORS[w.role]);
  const assayCode = (a: string) => (a === protocol.requirements.reference_assay ? "ref" : a.slice(0, 4));
  return (
    <div className={`plate-map plate-${protocol.plate_format}`} style={{ gridTemplateColumns: `24px repeat(${cols}, minmax(0, 1fr))` }} role="grid" aria-label={`${protocol.plate_format}-well plate map`}>
      <span />
      {Array.from({ length: cols }, (_, c) => <span key={c} className="plate-head">{c + 1}</span>)}
      {Array.from({ length: rows }, (_, r) => {
        const row = "ABCDEFGHIJKLMNOP"[r];
        return [
          <span key={`h${row}`} className="plate-head">{row}</span>,
          ...Array.from({ length: cols }, (_, c) => {
            const well = `${row}${c + 1}`;
            const w = byWell.get(well);
            if (!w) return <span key={well} className="plate-cell plate-empty" aria-label={`${well} empty`} />;
            const label = w.role === "sample" ? `${w.sample_id}, ${w.assay}, replicate ${w.replicate}` : `${ROLE_LABEL[w.role]}, ${w.assay}, replicate ${w.replicate}`;
            return (
              <HighlightOnHover key={well} id={`well-${well}`} as="div" className={`plate-cell plate-${w.role}`}>
                <span className="plate-dot" style={w.role === "ntc" ? { borderColor: color(w) } : { background: color(w) }} title={`${well}: ${label}`} />
                {protocol.plate_format === "96" ? <span className="plate-code">{w.role === "sample" ? `${(w.sample_id ?? "").replace(/^(.)\D*-/, "$1")}` : ROLE_CODE[w.role]}<small>{assayCode(w.assay)}</small></span> : null}
                <span className="sr-only">{`${well}: ${label}`}</span>
              </HighlightOnHover>
            );
          }),
        ];
      })}
    </div>
  );
}

export default async function LabPage({ searchParams }: { searchParams: Promise<Params> }) {
  const q = await searchParams;
  const format = q.format === "384" ? "384" : "96";
  const edges = q.edges === "1";
  const seed = Number.isFinite(Number(q.seed)) && q.seed ? Math.max(0, Math.min(9999, Math.round(Number(q.seed)))) : 42;
  const view: "plate" | "optimiser" = q.view === "optimiser" ? "optimiser" : "plate";
  const fn = q.fn === "hartmann3" ? "hartmann3" : "branin";
  const method = q.method === "random" ? "random" : "gp_ei";
  const sseed = [7, 21, 42].includes(Number(q.sseed)) ? Number(q.sseed) : 7;

  const [status, ranking, protocols, campaigns, benchmark, surface, sandbox] = await Promise.all([
    api<LabStatus>("/lab/status"),
    api<Ranking>("/experiments/value"),
    api<{ items: Stored[] }>("/lab/protocols"),
    api<{ items: CampaignListItem[] }>("/lab/campaigns"),
    api<Benchmark>("/lab/benchmark"),
    api<Surface>(`/lab/sandbox/surface?function=${fn}&resolution=41`),
    api<SandboxRun>(`/lab/sandbox/run?function=${fn}&method=${method}&seed=${sseed}&budget=20&initial_points=5`),
  ]);
  if (!status.ok) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Lab controller" lede="The lab controller comes from the platform API, which isn't answering.">
          <ApiError code={status.code} message={status.message} />
        </Hero>
      </>
    );
  }

  const qpcr = ranking.ok ? (ranking.data.candidates ?? []).filter((c) => c.kind === "qpcr_age_comparison") : [];
  const planned = ranking.ok ? ranking.data.planned.filter((e) => e.design?.kind === "qpcr_age_comparison" && e.status !== "concluded").map((e) => ({ id: e.id, title: e.title })) : [];
  const candidate = q.candidate && qpcr.some((c) => c.id === q.candidate) ? q.candidate : qpcr[0]?.id ?? null;

  // The plate shown: a stored protocol, or a preview for the chosen candidate (nothing stored).
  let stored: Stored | null = null;
  let plate: { protocol: Protocol; checks: Checks; layout: Layout; run: DryRun; script: Script; status: string; fingerprint: string } | null = null;
  let plateError: string | null = null;
  if (q.protocol) {
    const [s, sim, script] = await Promise.all([
      api<Stored>(`/lab/protocols/${encodeURIComponent(q.protocol)}`),
      api<DryRun>(`/lab/protocols/${encodeURIComponent(q.protocol)}/simulate?steps=30`),
      api<Script>(`/lab/protocols/${encodeURIComponent(q.protocol)}/script`),
    ]);
    if (s.ok && sim.ok && script.ok) {
      stored = s.data;
      plate = { protocol: s.data.protocol, checks: s.data.checks, layout: s.data.layout, run: sim.data, script: script.data, status: s.data.status, fingerprint: s.data.fingerprint };
    } else plateError = !s.ok ? s.message : !sim.ok ? sim.message : (script as { message: string }).message;
  } else if (candidate) {
    const p = await api<Preview>(`/lab/plates/preview?candidate_id=${encodeURIComponent(candidate)}&plate_format=${format}&avoid_edges=${edges}&seed=${seed}`);
    if (p.ok) {
      const slug = p.data.protocol.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 50);
      plate = { protocol: p.data.protocol, checks: p.data.checks, layout: p.data.layout, run: p.data.dry_run, status: p.data.status === "passed" ? "preview" : "blocked",
        script: { status: "preview", released: false, text: p.data.script, filename: `${slug}-PREVIEW-NOT-RELEASED.py` }, fingerprint: p.data.fingerprint };
    } else plateError = p.message;
  } else {
    plateError = ranking.ok ? "No qPCR candidate in the newest experiment-value ranking." : "No experiment-value ranking yet (Domain 08), so there is no experiment to make a plate for.";
  }

  const campaign = q.campaign ? await api<Campaign>(`/lab/campaigns/${encodeURIComponent(q.campaign)}`) : null;

  const groups = plate ? [...new Set(plate.protocol.wells.filter((w) => w.group).map((w) => w.group as string))] : [];
  const passed = plate ? plate.checks.checks.filter((c) => c.passed).length : 0;
  const tips = plate ? Object.values(plate.run.tips_used).reduce((a, b) => a + b, 0) : 0;
  const lab: LabSurface | null = surface.ok && sandbox.ok
    ? { label: surface.data.label, x: surface.data.x, y: surface.data.y, z: surface.data.z, minimum: surface.data.known_minimum, method: sandbox.data.method ?? method, initial: sandbox.data.initial_points,
        points: sandbox.data.x.map((p, i) => [p[0], p[1], sandbox.data.y[i]] as [number, number, number]) }
    : null;
  const readings = plate
    ? [
        { value: `${plate.layout.used_wells} of ${plate.layout.usable_wells}`, label: `wells used, ${plate.protocol.plate_format}-well plate` },
        { value: `${passed} of ${plate.checks.checks.length}`, label: "interlocks pass", tone: plate.checks.passed ? ("live" as const) : ("fault" as const) },
        { value: plate.run.ok ? `${plate.run.n_steps} steps` : "failed", label: plate.run.ok ? `dry run, ${tips} tips, matches the plan` : "dry run", tone: plate.run.ok ? ("live" as const) : ("fault" as const) },
        { value: plate.status.replaceAll("_", " "), label: stored ? "protocol status" : "not stored, not releasable", tone: plate.status === "released" ? ("valid" as const) : ("warn" as const) },
      ]
    : [];
  const surfaceReadings = sandbox.ok
    ? [
        { value: `${sandbox.data.y.length} evaluations`, label: method === "random" ? "random search" : `${sandbox.data.initial_points} Latin hypercube, then GP-EI` },
        { value: fmt(sandbox.data.regret[sandbox.data.regret.length - 1]), label: "best found, above the known minimum", tone: "valid" as const },
        { value: fn === "branin" ? "Branin-Hoo" : "Hartmann-3", label: "analytic test function, not lab data", tone: "warn" as const },
      ]
    : [];
  const showSurface = view === "optimiser" && lab !== null;
  const spec: SceneSpec = plate
    ? sceneFor(plate.protocol, plate.checks, plate.run, plate.status, showSurface ? surfaceReadings : readings, lab, showSurface ? "surface" : "plate")
    : lab
      ? { scene: "lab", mode: "surface", title: "", status: "none", format: "96", deck: [], temperature: null, wells: [], sources: [], path: [], checks: [], reactionUl: 20, surface: lab,
          callouts: leftColumn(surfaceReadings.map((r, i) => ({ id: `s${i}`, value: r.value, label: r.label, tone: r.tone ?? "live" })), -2.6, 1.6, 1.25) }
      : noSignal();

  const deck = plate ? [...plate.protocol.labware].sort((a, b) => (a.slot ?? plate!.protocol.temperature?.slot ?? 0) - (b.slot ?? plate!.protocol.temperature?.slot ?? 0)) : [];
  const counts = plate?.run.command_counts ?? {};
  const open = campaign?.ok ? campaign.data.design.suggestions.filter((s) => s.status === "proposed").map((s) => ({ index: s.index, params: s.params })) : [];

  return (
    <>
      <Projection spec={spec} />
      <Hero
        title="Lab controller"
        lede={view === "optimiser"
          ? "The campaign optimiser searching a test landscape. Violet probes are the Latin hypercube start; cyan ones were chosen by the Gaussian process where it expected the most improvement. The bright one is the best it found."
          : "A qPCR plate planned from the experiment worth doing next, checked by eleven interlocks and replayed on a simulated OT-2: the pipette draws from the cold reagent block and the sample tubes, and each well fills as it would on the robot. Nothing here drives an instrument."}
        readings={showSurface ? surfaceReadings : readings}
      >
        <ViewSwitch view={view} />
      </Hero>
      <div className="stack">
        {!plate ? (
          <Panel title="Plate" caption="Generated from Domain 08's experiment-value ranking">
            <Empty>{plateError}</Empty>
          </Panel>
        ) : (
          <>
            <Panel
              title={plate.protocol.title}
              id="plate"
              caption={<>Fingerprint <code>{plate.fingerprint.slice(0, 16)}</code>. Layout seed {plate.layout.seed}{plate.layout.avoid_edges ? ", edge wells left empty" : ""}. Hover a well to light it in the hologram.</>}
              action={<ProtocolPill status={plate.status} />}
            >
              <PlateControls candidates={qpcr.map((c) => ({ id: c.id, label: `#${c.rank} ${c.gene ?? c.title} (${c.animals_per_group} + ${c.animals_per_group} mice)` }))} candidate={candidate} format={format} edges={edges} seed={seed} stored={stored?.id ?? null} />
              <div className="plate-legend">
                {groups.map((g, i) => <span key={g}><i style={{ background: i === 1 ? LAB_COLORS.g1 : LAB_COLORS.g0 }} />{g} animals</span>)}
                <span><i style={{ background: LAB_COLORS.no_rt }} />No-RT control (R)</span>
                <span><i style={{ background: LAB_COLORS.positive }} />Positive control (P)</span>
                <span><i className="hollow" style={{ borderColor: LAB_COLORS.ntc }} />No-template control (N)</span>
                <span className="muted">Small text: the assay, "ref" for the reference gene {plate.protocol.requirements.reference_assay}</span>
              </div>
              <PlateMap protocol={plate.protocol} groups={groups} />
              <table style={{ marginTop: 16 }}>
                <thead><tr><th>Group</th><th>Sample wells</th><th>Mean row position</th><th>Mean column position</th><th>On the edge</th></tr></thead>
                <tbody>
                  {plate.layout.balance.map((b) => (
                    <tr key={b.group}><td>{b.group}</td><td className="num">{b.wells}</td><td className="muted">{(b.mean_row_fraction * 100).toFixed(0)}% down</td><td className="muted">{(b.mean_column_fraction * 100).toFixed(0)}% across</td><td className="num">{b.edge_wells}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="caption">Randomisation removes systematic plate-position effects on average, not in every draw; this table shows how this draw fell.</p>
            </Panel>

            <div className="grid-2">
              <Panel title="Interlocks" id="interlocks" caption="Any failed check blocks the protocol: it can be read and dry-run, never released" action={<span className={`pill tone-${plate.checks.passed ? "live" : "fault"}`}>{passed} of {plate.checks.checks.length} pass</span>}>
                <ul className="list">
                  {plate.checks.checks.map((c) => (
                    <HighlightOnHover key={c.id} id={`check-${c.id}`} as="li">
                      <span className={`pill tone-${c.passed ? "live" : "fault"}`}>{c.passed ? "Pass" : "Blocks"}</span> {c.label}
                      {c.detail ? <span className="muted"> ({c.detail})</span> : null}
                      {c.problems.length ? <ul className="notes">{c.problems.slice(0, 6).map((p) => <li key={p}>{p}</li>)}</ul> : null}
                    </HighlightOnHover>
                  ))}
                </ul>
              </Panel>
              <Panel title="Load the deck" caption="What a person places and fills before the run; volumes include overage and each tube's dead volume">
                <table>
                  <thead><tr><th>Slot</th><th>Labware</th></tr></thead>
                  <tbody>
                    {deck.map((l) => <tr key={l.name}><td className="num">{l.slot ?? `${plate!.protocol.temperature?.slot} (module)`}</td><td>{l.label}<span className="id">{l.load_name}</span></td></tr>)}
                  </tbody>
                </table>
                <table style={{ marginTop: 14 }}>
                  <thead><tr><th>Tube</th><th>Contents</th><th>Load</th></tr></thead>
                  <tbody>
                    {plate.protocol.reagents.map((r) => (
                      <tr key={r.name}><td className="muted">{r.location.labware} {r.location.well}</td><td>{SOURCE_LABEL[r.name] ?? r.name.replace("mix:", "Assay mix, ").replace("template:", "cDNA, ")}</td><td className="num">{r.load_ul} µL</td></tr>
                    ))}
                  </tbody>
                </table>
              </Panel>
            </div>

            <Panel title="Dry run on the simulated robot" id="dry-run" caption={`${plate.run.simulator}. It executes the exported script itself, step by step, and compares the plate it fills with the plan.`}
              action={<span className={`pill tone-${plate.run.ok ? "live" : "fault"}`}>{plate.run.ok ? "Matches the plan" : "Failed"}</span>}>
              {plate.run.error ? <p className="claim-error">Step {plate.run.error.step}: {plate.run.error.message}</p> : null}
              <dl className="ess">
                <div><dt>Commands</dt><dd>{plate.run.n_steps}</dd></div>
                <div><dt>Tips</dt><dd>{tips}</dd></div>
                <div><dt>Aspirations</dt><dd>{counts.aspirate ?? 0}</dd></div>
                <div><dt>Dispenses</dt><dd>{counts.dispense ?? 0}</dd></div>
                <div><dt>Mixes</dt><dd>{counts.mix ?? 0}</dd></div>
                <div><dt>Wells off plan</dt><dd>{plate.run.mismatches.length}</dd></div>
              </dl>
              <ScriptViewer text={plate.script.text} filename={plate.script.filename} released={plate.script.released} />
              <p className="caption">The script is also checked outside the platform: exported plates run cleanly in the Opentrons simulator (opentrons 8.3.0). See the test report.</p>
            </Panel>

            <Panel title="Release" id="release" caption="A protocol leaves the platform only after a reviewer who did not request it approves the exact version (its fingerprint). Agents cannot approve.">
              {stored ? (
                <>
                  <ol className="stepper">
                    {["draft", "awaiting_release", "released"].map((s) => (
                      <li key={s} className={stored!.status === s ? "on" : ["draft", "awaiting_release", "released"].indexOf(stored!.status) > ["draft", "awaiting_release", "released"].indexOf(s) ? "done" : ""}>
                        {s === "draft" ? "Interlocks pass" : s === "awaiting_release" ? "Reviewer approval" : "Released"}
                      </li>
                    ))}
                  </ol>
                  {stored.status === "blocked" ? <p className="claim-error">Blocked by an interlock; it cannot be released.</p> : null}
                  {stored.status === "rejected" ? <p className="claim-error">The reviewer rejected release{stored.approval?.rationale ? `: ${stored.approval.rationale}` : "."}</p> : null}
                  {stored.approval ? <p className="muted">Approval <code>{stored.approval.id}</code>: {stored.approval.decision}, requested by {stored.approval.requested_by}{stored.approval.approver ? `, decided by ${stored.approval.approver}` : ""}. Reviewers decide on the <a href="/governance">Governance page</a>.</p> : null}
                  {stored.release ? <p className="lab-ok">Released by {stored.release.released_by} on {when(stored.release.released_at)} under approval {stored.release.approval_id} ({stored.release.approver}).</p> : null}
                  <ProtocolActions protocolId={stored.id} status={stored.status} approvalDecision={stored.approval?.decision ?? null} />
                  {stored.dry_runs.length ? <p className="caption">Recorded dry runs: {stored.dry_runs.map((d) => `${when(d.at)} by ${d.by} (${d.ok ? "ok" : "failed"})`).join("; ")}.</p> : null}
                </>
              ) : (
                <>
                  <p>This is a preview for a ranked candidate. To release a plate, store it for a planned experiment; the stored protocol keeps this layout, its interlocks and its fingerprint.</p>
                  <MakeProtocol experiments={planned} format={format} edges={edges} seed={seed} />
                </>
              )}
            </Panel>
          </>
        )}

        <Panel title="Stored protocols" caption="Every plate stored from a planned experiment, newest first">
          {!protocols.ok || protocols.data.items.length === 0 ? (
            <Empty>No stored protocols yet.</Empty>
          ) : (
            <table>
              <thead><tr><th>Protocol</th><th>Status</th><th>Format</th><th>Created</th></tr></thead>
              <tbody>
                {protocols.data.items.map((p) => (
                  <tr key={p.id}>
                    <td><a href={`/lab?protocol=${encodeURIComponent(p.id)}#plate`}>{p.title}</a><span className="id">{p.id}</span></td>
                    <td><ProtocolPill status={p.status} /></td>
                    <td className="muted">{p.settings.plate_format}-well{p.settings.avoid_edges ? ", no edges" : ""}</td>
                    <td className="muted">{when(p.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <Panel title="Optimisation campaigns" id="campaigns" caption="The optimiser proposes conditions; people run them and record what they measured. Suggestions are proposals, never instructions.">
          {campaigns.ok && campaigns.data.items.length ? (
            <table>
              <thead><tr><th>Campaign</th><th>Objective</th><th>Parameters</th><th>Suggestions</th><th>Status</th></tr></thead>
              <tbody>
                {campaigns.data.items.map((c) => (
                  <tr key={c.id}>
                    <td><a href={`/lab?campaign=${encodeURIComponent(c.id)}#campaigns`}>{c.title}</a><span className="id">{c.id}</span></td>
                    <td className="muted">{c.objective.direction === "maximize" ? "Maximise" : "Minimise"} {c.objective.measurement}</td>
                    <td className="muted">{c.parameters.join(", ")}</td>
                    <td className="num">{c.suggestions} of {c.budget}</td>
                    <td><Status value={c.status === "concluded" ? "retired" : c.status === "running" ? "running" : "pending"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <Empty>No campaigns yet. Define one below: what you measure, which way is better, and the ranges you can set.</Empty>}
          <details className="lab-new" open={!(campaigns.ok && campaigns.data.items.length)}>
            <summary>New campaign</summary>
            <CampaignCreate />
          </details>
        </Panel>

        {campaign?.ok ? (
          <Panel title={campaign.data.title} caption={`${campaign.data.design.optimizer}. ${campaign.data.budget_used} of ${campaign.data.budget} measurements recorded.`} action={<Status value={campaign.data.status === "concluded" ? "retired" : "running"} />}>
            <CampaignActions campaignId={campaign.data.id} status={campaign.data.status} open={open} parameters={campaign.data.design.parameters.map((p) => p.name)} measured={campaign.data.budget_used} initial={campaign.data.design.initial_points} />
            {campaign.data.best ? (
              <p className="nested-verdict">Best so far: {fmt(campaign.data.best.value)} {campaign.data.design.objective.unit ?? ""} at {Object.entries(campaign.data.best.params).map(([k, v]) => `${k} ${fmt(v)}`).join(", ")}.</p>
            ) : null}
            {campaign.data.best_so_far.length > 1 ? (
              <BandChart series={[{ name: `Best ${campaign.data.design.objective.measurement}`, color: "#1ba6b8", mid: campaign.data.best_so_far }]} xLabel="Measurement" yLabel={campaign.data.design.objective.unit ?? "value"} caption="The best value recorded so far after each measurement." />
            ) : null}
            {campaign.data.model ? (
              <div className="grid-2">
                {campaign.data.model.slices_through_best.map((s) => (
                  <BandChart key={s.parameter} xs={s.x} xLabel={s.parameter} yLabel={campaign.data.design.objective.measurement}
                    series={[{ name: "Model mean ± 2 sd", color: "#9085e9", mid: s.mean, lo: s.mean.map((m, i) => m - 2 * s.sd[i]), hi: s.mean.map((m, i) => m + 2 * s.sd[i]) }]}
                    caption={`Gaussian-process prediction along ${s.parameter}, other parameters held at the best measurement. ${campaign.data.model!.note}`} />
                ))}
              </div>
            ) : null}
            <table>
              <thead><tr><th>#</th><th>Conditions</th><th>Method</th><th>Status</th><th>Measured</th></tr></thead>
              <tbody>
                {campaign.data.design.suggestions.map((s) => {
                  const m = campaign.data.measurements.find((x) => x.suggestion_index === s.index);
                  return (
                    <tr key={s.index}>
                      <td className="num">{s.index}</td>
                      <td className="muted">{Object.entries(s.params).map(([k, v]) => `${k} ${fmt(v)}`).join(", ")}</td>
                      <td className="muted">{s.method === "gp_ei" ? `GP-EI (EI ${fmt(s.expected_improvement ?? 0)})` : "Latin hypercube"}</td>
                      <td><Status value={s.status === "measured" ? "succeeded" : "pending"} /></td>
                      <td className="num">{m ? (m.value === null ? "failed" : fmt(m.value)) : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Panel>
        ) : null}

        <Panel title="Optimiser benchmark" id="benchmark" caption={benchmark.ok && benchmark.data.available ? `${benchmark.data.label} Run ${benchmark.data.run_id}, ${when(benchmark.data.created_at ?? "")}: ${benchmark.data.budget} evaluations, ${benchmark.data.repeats} paired seeds.` : "Workflow lab.optimizer_benchmark"}>
          {benchmark.ok && benchmark.data.available && benchmark.data.results ? (
            <>
              <div className="grid-2">
                {benchmark.data.results.map((r) => (
                  <BandChart key={r.function} log xLabel="Evaluation" yLabel="Regret (log)"
                    series={[
                      { name: "Gaussian process", color: "#1ba6b8", mid: r.methods.gp_ei.median_curve, lo: r.methods.gp_ei.q25_curve, hi: r.methods.gp_ei.q75_curve },
                      { name: "Random search", color: "#d55181", mid: r.methods.random.median_curve, lo: r.methods.random.q25_curve, hi: r.methods.random.q75_curve },
                    ]}
                    caption={`${r.label}: distance from the known minimum of the best value found so far; median and interquartile band over ${r.paired.repeats} seeds.`} />
                ))}
              </div>
              <table>
                <thead><tr><th>Function</th><th>GP median final regret</th><th>Random median final regret</th><th>GP better</th><th>Wilcoxon p</th></tr></thead>
                <tbody>
                  {benchmark.data.results.map((r) => (
                    <tr key={r.function}>
                      <td>{r.label}</td>
                      <td className="num">{fmt(r.methods.gp_ei.final_regret_median)}</td>
                      <td className="num">{fmt(r.methods.random.final_regret_median)}</td>
                      <td className="muted">{r.paired.gp_ei_better} of {r.paired.repeats} seeds</td>
                      <td className="muted">{r.paired.wilcoxon_p === null ? "—" : r.paired.wilcoxon_p.toExponential(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : <Empty>{benchmark.ok ? benchmark.data.message : "The benchmark could not be loaded."}</Empty>}
        </Panel>

        <Panel title="Optimiser sandbox" id="sandbox" caption="Watch the optimiser search a test function with 20 evaluations. Synthetic: the platform evaluates an analytic function, not an experiment.">
          <SandboxControls fn={fn} method={method} seed={sseed} />
          {surface.ok && sandbox.ok ? (
            <div className="grid-2">
              <SurfaceMap x={surface.data.x} y={surface.data.y} z={surface.data.z} minimum={surface.data.known_minimum} method={method} initial={sandbox.data.initial_points}
                points={sandbox.data.x.map((p, i) => [p[0], p[1], sandbox.data.y[i]] as [number, number, number])}
                caption={`${surface.data.label}. Brighter is closer to the minimum.${fn === "hartmann3" ? " A slice at the minimum's third coordinate; probes are projected onto it, their values come from the full 3-D function." : ""}`} />
              <BandChart log xLabel="Evaluation" yLabel="Regret (log)" series={[{ name: method === "random" ? "Random search" : "Gaussian process", color: method === "random" ? "#d55181" : "#1ba6b8", mid: sandbox.data.regret }]}
                caption={`Distance from the known minimum (${fmt(sandbox.data.known_minimum)}) of the best value so far; ${method === "random" ? "every point random" : `the first ${sandbox.data.initial_points} from a Latin hypercube`}.`} />
            </div>
          ) : <Empty>The sandbox could not run.</Empty>}
        </Panel>

        <Panel title="What this can and can't do" caption={`${status.data.robot}, Opentrons Python API ${status.data.api_level}. ${status.data.protocols} stored protocols, ${status.data.campaigns} campaigns.`}>
          <ul className="notes">
            {status.data.limitations.map((l) => <li key={l}>{l}</li>)}
            {plate?.protocol.notes.map((n) => <li key={n}>{n}</li>)}
          </ul>
        </Panel>
      </div>
    </>
  );
}
