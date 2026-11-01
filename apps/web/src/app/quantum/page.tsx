import { QuantumControls } from "@/components/QuantumControls";
import { HighlightOnHover, Projection } from "@/components/holo/Projection";
import type { QuantumView } from "@/components/holo/types";
import { ApiError, Empty, Hero, Panel } from "@/components/ui";
import { api, type QuantumBenchmark, type QuantumReport } from "@/lib/api";
import { when } from "@/lib/format";
import { noSignal } from "@/lib/projection";

export const dynamic = "force-dynamic";

const METHODS: [string, string][] = [["hartree_fock", "Hartree-Fock"], ["mp2", "MP2"], ["ccsd", "CCSD"], ["ccsd_t", "CCSD(T)"], ["vqe", "VQE (simulated)"], ["fci", "Full CI (exact)"]];
const mha = (ha: number) => `${(ha * 1000).toFixed(Math.abs(ha * 1000) < 0.1 ? 4 : 2)} mHa`;

function view(b: QuantumBenchmark): QuantumView {
  const fci = b.classical.fci.energy;
  return {
    molecule: b.molecule, title: b.title, bondLength: b.bond_length, atoms: b.atoms, qubits: b.qubits, sectorDim: b.sector_dimension, electrons: b.electrons,
    energies: METHODS.map(([method, label]) => {
      const e = method === "vqe" ? { energy: b.vqe.energy, seconds: b.vqe.seconds } : b.classical[method];
      return { method, label, energy: e.energy, error: e.energy - fci, seconds: e.seconds };
    }),
    state: b.vqe.state, vqe: { parameters: b.vqe.parameters, evaluations: b.vqe.evaluations, cnot: b.vqe.cnot_estimate, accurate: b.vqe.chemically_accurate, error: b.vqe.error_vs_fci },
    shots: b.shots_for_chemical_accuracy, verdict: { summary: b.verdict.summary, reasons: b.verdict.reasons },
  };
}

export default async function QuantumPage({ searchParams }: { searchParams: Promise<{ molecule?: string; r?: string }> }) {
  const params = await searchParams;
  const [report, molecules] = await Promise.all([api<QuantumReport>("/quantum/report"), api<{ items: { id: string; title: string; default_bond_length: number }[] }>("/quantum/molecules")]);
  if (!report.ok || !molecules.ok) {
    const failed = !report.ok ? report : (molecules as { ok: false; code: string; message: string });
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Quantum bench" lede="The quantum benchmarks come from the platform API, which isn't answering.">
          <ApiError code={failed.code} message={failed.message} />
        </Hero>
      </>
    );
  }
  const rep = report.data;
  const molecule = params.molecule ?? "H4";
  const r = params.r ? Number(params.r) : undefined;
  // The report already holds each molecule at its default geometry; reuse it when the slider asks for that bond length (to the slider's rounding).
  const fromReport = rep.benchmarks?.find((b) => b.molecule === molecule && (r === undefined || Math.abs(b.bond_length - r) < 0.006));
  const computed = fromReport ? null : await api<QuantumBenchmark>(`/quantum/compute?molecule=${encodeURIComponent(molecule)}${r ? `&r=${r}` : ""}`);
  const bench = fromReport ?? (computed?.ok ? computed.data : null);
  if (!bench) {
    return (
      <>
        <Projection spec={noSignal()} />
        <Hero title="Quantum bench" lede="This benchmark could not be computed.">
          <ApiError code={computed && !computed.ok ? computed.code : "unknown"} message={computed && !computed.ok ? computed.message : "No result."} />
        </Hero>
      </>
    );
  }
  const v = view(bench);
  const curve = rep.curves?.find((c) => c.molecule === molecule) ?? rep.curves?.find((c) => c.molecule === "H4") ?? null;
  const readings = [
    { value: String(bench.qubits), label: `qubits (${bench.sector_dimension} reachable determinants)` },
    { value: mha(bench.vqe.error_vs_fci), label: `simulated VQE error, ${bench.vqe.chemically_accurate ? "within" : "outside"} chemical accuracy` },
    { value: `${(bench.classical.fci.seconds * 1000).toFixed(0)} ms`, label: "for the exact classical answer" },
    { value: rep.summary ? `${rep.summary.advantage_found} of ${rep.summary.benchmarks}` : "—", label: "benchmarks showing a quantum advantage" },
  ];
  return (
    <>
      <Projection
        spec={{
          scene: "quantum", view: v, callouts: [],
          curve: curve ? { molecule: curve.molecule, points: curve.points.map((p) => ({ r: p.r, hartree_fock: p.hartree_fock, ccsd_t: p.ccsd_t, fci: p.fci, vqe: p.vqe })) } : null,
          benchmarks: (rep.benchmarks ?? []).map((b) => ({ molecule: b.molecule, title: b.title, qubits: b.qubits, accurate: b.vqe.chemically_accurate })),
        }}
      />
      <Hero
        title="Quantum bench"
        lede="A variational quantum eigensolver, simulated exactly on classical hardware, set against Hartree-Fock, coupled cluster and the exact answer. The question each benchmark answers is whether a quantum computer would beat classical methods here. So far: no."
        readings={readings}
        showReadings
      >
        <QuantumControls molecules={molecules.data.items} molecule={bench.molecule} bondLength={bench.bond_length} />
      </Hero>

      <div className="stack">
        <Panel title={`${bench.title} at ${bench.bond_length} Å`} caption={`${bench.electrons} electrons in ${bench.spatial_orbitals} orbitals (STO-3G); ${bench.qubits} qubits, of whose ${bench.full_qubit_dimension.toLocaleString("en-IN")} basis states the circuit can reach ${bench.sector_dimension}.`}>
          <table>
            <thead><tr><th>Method</th><th>Energy (Ha)</th><th>Error vs exact</th><th>Time</th></tr></thead>
            <tbody>
              {v.energies.map((e) => (
                <HighlightOnHover key={e.method} id={`method-${e.method}`}>
                  <td><strong>{e.label}</strong></td>
                  <td className="mono">{e.energy.toFixed(6)}</td>
                  <td className={Math.abs(e.error) < 1.6e-3 ? "q-yes" : "q-no"}>{e.method === "fci" ? "—" : mha(e.error)}</td>
                  <td>{(e.seconds * 1000).toFixed(1)} ms</td>
                </HighlightOnHover>
              ))}
            </tbody>
          </table>
          <p className={`verdict ${bench.verdict.status === "no_advantage" ? "verdict-no" : "verdict-yes"}`}><strong>{bench.verdict.summary}</strong> {bench.verdict.reasons}</p>
        </Panel>

        <div className="grid-2">
          <Panel title="What a real device would need" caption="Estimates for one UCCSD energy evaluation">
            <dl className="facts">
              <div><dt>Variational parameters</dt><dd>{bench.vqe.parameters}</dd></div>
              <div><dt>Optimiser evaluations</dt><dd>{bench.vqe.evaluations}</dd></div>
              <div><dt>CNOT gates (Jordan-Wigner estimate)</dt><dd>{bench.vqe.cnot_estimate.toLocaleString("en-IN")}</dd></div>
              <div><dt>Shots for chemical accuracy</dt><dd>{bench.shots_for_chemical_accuracy.toExponential(1)}</dd></div>
            </dl>
            {bench.shot_noise ? (
              <table>
                <thead><tr><th>Shots</th><th>Standard error</th></tr></thead>
                <tbody>{bench.shot_noise.map((s) => <tr key={s.shots}><td>{s.shots.toExponential(0)}</td><td className={s.standard_error < 1.6e-3 ? "q-yes" : "q-no"}>{mha(s.standard_error)}</td></tr>)}</tbody>
              </table>
            ) : null}
          </Panel>
          <Panel title="Every benchmark" caption={rep.available ? `Run ${rep.run_id}, ${when(rep.created_at)}` : "Run quantum.advantage_verification to fill this table"}>
            {rep.benchmarks?.length ? (
              <table>
                <thead><tr><th>Molecule</th><th>Qubits</th><th>VQE error</th><th>CCSD(T) error</th><th>Verdict</th></tr></thead>
                <tbody>
                  {rep.benchmarks.map((b) => (
                    <HighlightOnHover key={b.molecule} id={`bench-${b.molecule}`}>
                      <td><a href={`/quantum?molecule=${encodeURIComponent(b.molecule)}`}>{b.molecule}</a></td>
                      <td>{b.qubits}</td>
                      <td className={b.vqe.chemically_accurate ? "q-yes" : "q-no"}>{mha(b.vqe.error_vs_fci)}</td>
                      <td>{mha(b.errors_vs_fci.ccsd_t)}</td>
                      <td>No advantage</td>
                    </HighlightOnHover>
                  ))}
                </tbody>
              </table>
            ) : (
              <Empty>{rep.message}</Empty>
            )}
          </Panel>
        </div>

        {rep.curves?.length ? (
          <Panel title="Stretching the bond" caption="Where mean-field and coupled-cluster methods fail, the simulated VQE keeps tracking the exact answer. Errors against exact, in mHa.">
            {rep.curves.map((c) => (
              <section key={c.molecule} className="enrich-block">
                <h3>{c.molecule}</h3>
                <p className="muted enrich-meta">{c.summary}</p>
                <table>
                  <thead><tr><th>Bond length (Å)</th><th>Hartree-Fock</th><th>CCSD(T)</th><th>VQE</th></tr></thead>
                  <tbody>
                    {c.points.map((p) => (
                      <tr key={p.r}>
                        <td>{p.r}</td>
                        <td>{((p.hartree_fock - p.fci) * 1000).toFixed(1)}</td>
                        <td className={Math.abs(p.ccsd_t - p.fci) < 1.6e-3 ? "q-yes" : "q-no"}>{((p.ccsd_t - p.fci) * 1000).toFixed(2)}</td>
                        <td className={Math.abs(p.vqe_error) < 1.6e-3 ? "q-yes" : "q-no"}>{(p.vqe_error * 1000).toFixed(3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            ))}
            <ul className="limits">{(rep.limitations ?? []).map((l) => <li key={l}>{l}</li>)}</ul>
          </Panel>
        ) : null}
      </div>
    </>
  );
}
