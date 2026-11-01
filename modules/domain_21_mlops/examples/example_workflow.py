"""Example: what this machine can run, and a workflow run with its recorded environment.

    python modules/domain_21_mlops/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from genesis_x_compute import inventory
    from genesis_x_workflows.sandbox import Sandbox

    inv = inventory()
    print(f"{inv['cpus']} CPUs, {(inv['memory_bytes'] or 0) / 2**30:.1f} GiB memory, {len(inv['gpus'])} GPUs")
    for backend, state in inv["backends"].items():
        print(f"  {backend}: {state}")
    with Sandbox() as box:
        run = box.run("system.selfcheck")
    env = run["outputs"]["steps"]["environment"]["environment"]
    print(f"system.selfcheck {run['state']}: Python {env.get('python')}, {len(env.get('packages', {}))} package versions recorded; "
          f"registry counts {run['outputs']['final']['module_status_counts']}")
    return run


if __name__ == "__main__":
    main()
