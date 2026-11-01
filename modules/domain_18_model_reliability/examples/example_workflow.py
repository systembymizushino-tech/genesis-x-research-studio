"""Example: list the declared benchmarks, then plan nested donor-level cross-validation on two synthetic designs.

    python modules/domain_18_model_reliability/examples/example_workflow.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api"):
    sys.path.insert(0, str(extra))


def main() -> list:
    from genesis_x_validation.splitters import leave_one_group_out
    from genesis_x_workflows.definitions import list_workflows
    from modules.domain_18_model_reliability.benchmarks import load_benchmarks
    from workflows import load_all

    load_all()
    registered = {w.id for w in list_workflows()}
    benchmarks = load_benchmarks()
    for b in benchmarks:
        missing = [p["workflow"] for p in b["protocols"] if p["workflow"] not in registered]
        print(f"{b['id']} ({b['status']}): baselines {', '.join(b['baselines'])}; unit {b['unit_of_analysis']}"
              + (f"; UNREGISTERED workflows: {missing}" if missing else ""))
    labels = ["young", "young", "young", "young", "old", "old", "old", "old"]
    donors = ["y1", "y1", "y2", "y2", "o1", "o1", "o2", "o2"]
    folds = list(leave_one_group_out(labels, donors))
    print(f"Donor-aware splitting: {len(folds)} folds for 4 donors; held out per fold: {[f.heldout_groups for f in folds]}")
    _nested_example()
    return benchmarks


def _nested_example() -> None:
    """Synthetic, clearly labelled: an AGE-X-shaped design (4, 3, 2 donors) and a design with 3 donors per class."""
    import numpy as np

    from genesis_x_core.errors import ReadinessError
    from genesis_x_validation.nested import nested_group_cv, plan_nested_group_cv

    def fit_predict(X_train, y_train, X_eval, params, seed):  # nearest centroid on the first k features
        k = int(params["k"])
        classes = sorted(set(y_train))
        means = np.vstack([X_train[y_train == c, :k].mean(axis=0) for c in classes])
        return [classes[i] for i in ((X_eval[:, None, :k] - means[None]) ** 2).sum(axis=2).argmin(axis=1)]

    for layout in ({"3m": 4, "18m": 3, "24m": 2}, {"a": 3, "b": 3, "c": 3}):
        labels = [c for c, n in layout.items() for _ in range(n)]
        donors = [f"{c}_{j}" for c, n in layout.items() for j in range(n)]
        plan = plan_nested_group_cv(labels, donors)
        print(f"SYNTHETIC {layout}: nested plan feasible={plan.feasible}; infeasible outer folds {plan.infeasible_outer_folds}")
        rng = np.random.default_rng(0)
        X = rng.normal(size=(len(labels), 6))
        X[np.arange(len(labels)), [list(layout).index(c) for c in labels]] += 3.0
        try:
            out = nested_group_cv(X, labels, donors, fit_predict=fit_predict, grid=[{"k": 1}, {"k": 3}, {"k": 6}], seed=0)
            print(f"  nested balanced accuracy {out['metrics']['balanced_accuracy']:.3f} (accuracy {out['metrics']['accuracy']:.3f}); "
                  f"settings chosen: {out['choice_stability']['times_chosen']}")
        except ReadinessError as exc:
            print(f"  refused: {exc}")


if __name__ == "__main__":
    main()
