"""Example: a SYNTHETIC two-group qPCR plate, checked and dry-run, and a small optimiser benchmark.

    python modules/domain_22_lab_automation/examples/example_workflow.py

Nothing here touches an instrument or real samples.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_workflows.sandbox import Sandbox
    from modules.domain_22_lab_automation.export import dry_run
    from modules.domain_22_lab_automation.protocol import check_protocol
    from modules.domain_22_lab_automation.qpcr import build_qpcr_protocol

    protocol, layout = build_qpcr_protocol(protocol_id="example", title="Synthetic qPCR example", target_gene="GeneX",
                                           groups={"young": 4, "old": 4}, plate_format="96", seed=7)
    checks = check_protocol(protocol)
    sim = dry_run(protocol)
    print(f"Plate: {layout['used_wells']} of {layout['usable_wells']} wells; interlocks {checks['status']} "
          f"({len(checks['checks'])} checks); dry run {'matches the plan' if sim['matches_plan'] else 'FAILED'}: "
          f"{sim['n_steps']} steps, {sim['tips_used']['p20']} tips")
    with Sandbox() as box:
        run = box.run("lab.optimizer_benchmark", {}, {"functions": "branin", "budget": 12, "initial_points": 4, "repeats": 3, "candidates": 300})
        report = box.result(run["id"], "optimizer-benchmark.json")
    for v in report["verdicts"]:
        print(f"{v['function']}: median final regret GP-EI {v['gp_ei_median_final_regret']:.3g}, random {v['random_median_final_regret']:.3g} "
              f"(GP-EI better in {v['gp_ei_better_in']})")
    return {"checks": checks["status"], "dry_run_ok": sim["ok"], "benchmark": report["verdicts"]}


if __name__ == "__main__":
    main()
