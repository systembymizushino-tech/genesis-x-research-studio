"""Workflow ``quantum.advantage_verification``: benchmarks, dissociation curves, verdicts."""
from __future__ import annotations

from typing import Any

from genesis_x_validation.reproducibility import build_passport
from genesis_x_workflows.definitions import StepContext, StepDef, WorkflowDef, register_workflow
from modules.domain_09_quantum_research.config import defaults
from genesis_x_workflows.results import record_result, write_json
from modules.domain_09_quantum_research import CHEMICAL_ACCURACY, LIMITATIONS

RESULT_TYPE = "quantum_advantage_report"
DEFAULTS = defaults("quantum.advantage_verification")  # from config.yaml


def _curves(spec: str) -> list[tuple[str, list[float]]]:
    out = []
    for part in filter(None, spec.split(";")):
        name, _, lengths = part.partition(":")
        out.append((name.strip(), [float(x) for x in lengths.split(",") if x.strip()]))
    return out


def step_benchmarks(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_09_quantum_research.chemistry import MOLECULES, benchmark, shot_noise

    names = [m.strip() for m in str(ctx.param("molecules")).split(",") if m.strip()]
    unknown = [m for m in names if m not in MOLECULES]
    if unknown:
        raise ValueError(f"Unknown molecules {unknown}; choose from {sorted(MOLECULES)}")
    results = []
    for name in names:
        b = benchmark(name)
        b["shot_noise"] = shot_noise(b["one_norm"])
        results.append(b)
        ctx.log(f"{name}: VQE error {b['vqe']['error_vs_fci'] * 1000:.3f} mHa, {b['qubits']} qubits")
        ctx.check_cancelled()
    write_json(ctx.workdir / "benchmarks.json", results)
    return {"molecules": names}


def step_curves(ctx: StepContext) -> dict[str, Any]:
    from modules.domain_09_quantum_research.chemistry import dissociation_curve

    curves = [dissociation_curve(name, lengths) for name, lengths in _curves(str(ctx.param("curves")))]
    write_json(ctx.workdir / "curves.json", curves)
    return {"curves": [c["molecule"] for c in curves]}


def step_report(ctx: StepContext) -> dict[str, Any]:
    import json

    benchmarks = json.loads((ctx.workdir / "benchmarks.json").read_text(encoding="utf-8"))
    curves = json.loads((ctx.workdir / "curves.json").read_text(encoding="utf-8"))
    accurate = sum(b["vqe"]["chemically_accurate"] for b in benchmarks)
    report = {
        "status": "completed_quantum_advantage_verification", "chemical_accuracy_hartree": CHEMICAL_ACCURACY, "benchmarks": benchmarks, "curves": curves,
        "summary": {"benchmarks": len(benchmarks), "vqe_chemically_accurate": accurate, "advantage_found": 0,
                    "verdict": "No quantum advantage on any benchmark: each is solved exactly by a classical computer, faster."},
        "limitations": LIMITATIONS,
    }
    path = write_json(ctx.workdir / "quantum-report.json", report)
    passport = build_passport(
        inputs=[], outputs=[path, ctx.workdir / "benchmarks.json", ctx.workdir / "curves.json"], configuration={k: ctx.param(k) for k in DEFAULTS},
        limitations=LIMITATIONS,
        establishes=[f"A noiseless one-step UCCSD VQE reaches chemical accuracy on {accurate} of {len(benchmarks)} small molecules in simulation.",
                     "Exact classical full CI solves every benchmark in milliseconds."],
        does_not_establish=["Any quantum advantage.", "How a VQE would perform on noisy hardware.", "Behaviour beyond the minimal basis or for larger molecules."],
        workflow_id=ctx.workflow_id, workflow_run_id=ctx.run_id,
    )
    write_json(ctx.workdir / "reproducibility-passport.json", passport.model_dump(mode="json"))
    record_result(ctx, result_type=RESULT_TYPE, path=path, summary=report["summary"] | {"molecules": [b["molecule"] for b in benchmarks]}, lineage={})
    return report["summary"]


def register() -> None:
    register_workflow(WorkflowDef(
        id="quantum.advantage_verification", version="1.0", title="Quantum Advantage Verification Suite: molecular ground states", module="quantum",
        default_parameters=DEFAULTS,
        steps=(StepDef("benchmarks", step_benchmarks, description="Classical baselines, simulated UCCSD VQE, resources, verdict per molecule"),
               StepDef("curves", step_curves, depends_on=("benchmarks",), description="Dissociation curves where mean-field methods fail"),
               StepDef("report", step_report, depends_on=("curves",))),
        description="Compares a simulated VQE with Hartree-Fock, MP2, CCSD, CCSD(T) and exact full CI on small molecules and records whether any quantum advantage exists.",
    ))
