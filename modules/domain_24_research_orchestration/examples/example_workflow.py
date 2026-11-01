"""Example: the implementation registry, as the dashboard and /api/v1/system/modules see it.

    python modules/domain_24_research_orchestration/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> dict:
    from modules.registry import load_catalog, load_manifests

    catalog = load_catalog()
    manifests = {m.number: m for m in load_manifests()}
    print(f"Registry updated {catalog.updated}: {catalog.counts()}")
    for n in sorted(manifests):
        m = manifests[n]
        print(f"  {n:>2} {m.name}: {m.status}, validation {m.validation_status}")
    return catalog.counts()


if __name__ == "__main__":
    main()
