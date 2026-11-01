"""Scientific Falsification Engine: pre-registered tests that could refute a finding.

Every test states, before it runs, the finding it challenges, the null hypothesis, what must
happen if the finding is real, and the decision rule. The specification and configuration are
hashed into a pre-registration record before any statistic is computed, so the rule cannot be
tuned to the result. A test that survives has failed to refute the finding; it does not prove it.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

SURVIVED = "survived"
FALSIFIED = "falsified"
NOT_RUN = "not_run"


@dataclass(frozen=True)
class TestSpec:
    id: str
    title: str
    claim: str
    null_hypothesis: str
    prediction: str
    statistic: str
    criterion: str
    alpha: float | None = 0.05


CATALOGUE: dict[str, TestSpec] = {
    spec.id: spec
    for spec in (
        TestSpec(
            id="label_permutation_accuracy",
            title="Shuffled age labels: classifier accuracy",
            claim="The hepatocyte pseudobulk classifier detects age-stage signal across donors.",
            null_hypothesis="Donor expression profiles carry no information about age stage, so any assignment of the observed age labels to donors is as predictable as the true one.",
            prediction="Leave-one-donor-out accuracy with the true labels is higher than with at least 95% of the possible label assignments.",
            statistic="donor-level leave-one-donor-out accuracy",
            criterion="p = share of label assignments (the true one included) whose accuracy is at least the observed accuracy; the finding survives if p < 0.05.",
        ),
        TestSpec(
            id="label_permutation_stability",
            title="Shuffled age labels: gene stability",
            claim="The genes selected in every validation fold form a stable age signature.",
            null_hypothesis="With age labels shuffled across donors, as many genes are selected in every fold, because the folds share most of their training donors.",
            prediction="The true labels give more every-fold genes than at least 95% of the possible label assignments.",
            statistic="number of genes selected in all leave-one-donor-out folds",
            criterion="p = share of label assignments (the true one included) giving at least as many every-fold genes; the finding survives if p < 0.05.",
        ),
        TestSpec(
            id="matched_random_gene_sets",
            title="Expression-matched random gene sets",
            claim="AGE-X's every-fold genes share GO biological processes more than chance would give.",
            null_hypothesis="Random gene sets of the same size, matched for expression level, reach equally small enrichment p-values.",
            prediction="The smallest GO enrichment p-value of the real genes is smaller than for at least 95% of matched random sets.",
            statistic="smallest hypergeometric p-value across GO biological processes",
            criterion="p = (1 + random sets with a smallest p-value at or below the observed one) / (sets + 1); the finding survives if p < 0.05.",
        ),
        TestSpec(
            id="sex_confounding",
            title="Sex balance across age groups",
            claim="Age-stage differences are not driven by donor sex.",
            null_hypothesis="Not a significance test: a design check.",
            prediction="Every age group includes donors of both sexes, and Cramér's V between donor sex and age group is below 0.5.",
            statistic="Cramér's V between donor sex and age group, and single-sex groups",
            criterion="The finding survives if no age group is single-sex and V < 0.5.",
            alpha=None,
        ),
        TestSpec(
            id="composition_baseline",
            title="Cell-type composition alone",
            claim="The age signal is in gene expression, not only in which cell types were captured.",
            null_hypothesis="Each donor's cell-type proportions predict age stage as well as the expression classifier does.",
            prediction="The expression classifier's leave-one-donor-out accuracy exceeds that of a classifier given only cell-type proportions.",
            statistic="accuracy of the expression classifier minus accuracy of the composition-only classifier",
            criterion="The finding survives if the difference is above zero.",
            alpha=None,
        ),
        TestSpec(
            id="independent_replication",
            title="Independent cohort",
            claim="The classifier generalises beyond the donors it was built on.",
            null_hypothesis="On donors from a separately collected cohort the classifier does no better than always predicting the most common training label.",
            prediction="Accuracy on the independent cohort's donors exceeds the majority-class baseline.",
            statistic="donor-level accuracy on the independent cohort",
            criterion="The finding survives if accuracy is above the majority-class baseline. Not run without a registered independent cohort.",
            alpha=None,
        ),
    )
}


def preregister(test_ids: Sequence[str], configuration: dict[str, Any]) -> dict[str, Any]:
    """Freeze the tests and settings before any statistic is computed."""
    unknown = [t for t in test_ids if t not in CATALOGUE]
    if unknown:
        raise ValueError(f"Unknown falsification tests: {unknown}")
    payload = {"tests": [asdict(CATALOGUE[t]) for t in test_ids], "configuration": configuration}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return payload | {"sha256": hashlib.sha256(canonical.encode()).hexdigest()}


# ------------------------------------------------------------------ label assignments


def _multiset_permutations(items: Sequence[str]) -> Iterator[list[str]]:
    counts = Counter(items)
    keys = sorted(counts)
    n = len(items)
    out: list[str] = []

    def rec() -> Iterator[list[str]]:
        if len(out) == n:
            yield list(out)
            return
        for key in keys:
            if counts[key]:
                counts[key] -= 1
                out.append(key)
                yield from rec()
                out.pop()
                counts[key] += 1

    yield from rec()


def count_labelings(labels: Sequence[str]) -> int:
    counts = Counter(labels)
    total = math.factorial(len(labels))
    for c in counts.values():
        total //= math.factorial(c)
    return total


def label_assignments(labels: Sequence[str], *, max_exact: int, n_random: int, seed: int) -> tuple[list[list[str]], bool]:
    """Every distinct assignment of the observed labels to donors when there are few, else a random sample plus the observed one."""
    labels = [str(x) for x in labels]
    if count_labelings(labels) <= max_exact:
        return list(_multiset_permutations(labels)), True
    rng = np.random.default_rng(seed)
    return [labels] + [list(rng.permutation(labels)) for _ in range(n_random)], False


# ------------------------------------------------------------------ the AGE-X pipeline under the null


def lodo_statistics(Xn: Any, labels: Sequence[str], donors: Sequence[str], names: Sequence[str], *, max_features: int, seed: int) -> tuple[float, list[str]]:
    """Donor-level leave-one-donor-out accuracy and the genes selected in every fold, exactly as AGE-X runs them."""
    from genesis_x_validation.splitters import leave_one_group_out
    from modules.domain_02_age_x.model import fit_pipeline, pipeline_transform

    y = np.asarray(labels, dtype=object)
    correct = []
    selected: list[set[str]] = []
    for split in leave_one_group_out(y, donors):
        pipe = fit_pipeline(Xn[split.train_idx], y[split.train_idx], names, max_features=max_features, seed=seed, center=True)
        predicted = str(pipe["classifier"].predict(pipeline_transform(pipe, Xn[split.test_idx]))[0])
        correct.append(predicted == str(y[split.test_idx][0]))
        selected.append(set(pipe["feature_names"]))
    every = set.intersection(*selected) if selected else set()
    return float(np.mean(correct)), sorted(every)


def _null_point(Xn: Any, labels: list[str], donors: Sequence[str], names: Sequence[str], max_features: int, seed: int) -> tuple[float, int]:
    accuracy, every = lodo_statistics(Xn, labels, donors, names, max_features=max_features, seed=seed)
    return accuracy, len(every)


def summarize_null(values: Sequence[float], observed: float, *, bins: int = 20, discrete: bool = False) -> dict[str, Any]:
    arr = np.asarray(values, dtype=float)
    if discrete:
        uniq = np.unique(np.round(arr, 9))
        hist = {"values": uniq.tolist(), "counts": [int((np.abs(arr - u) < 1e-9).sum()) for u in uniq]}
    else:
        lo, hi = float(min(arr.min(), observed)), float(max(arr.max(), observed))
        edges = np.linspace(lo, hi if hi > lo else lo + 1, bins + 1)
        counts, edges = np.histogram(arr, bins=edges)
        hist = {"edges": edges.tolist(), "counts": counts.tolist()}
    return {
        "n": int(arr.size), "mean": float(arr.mean()), "sd": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
        "quantiles": {q: float(np.quantile(arr, float(q))) for q in ("0.05", "0.5", "0.95")}, "histogram": hist,
    }


def permutation_tests(profiles: np.ndarray, labels: Sequence[str], donors: Sequence[str], feature_names: Sequence[object], *, max_features: int = 500,
                      seed: int = 42, max_exact: int = 2000, n_random: int = 999, n_jobs: int = 1) -> dict[str, Any]:
    """Exact (or Monte Carlo) label-permutation null for the classifier accuracy and for gene stability."""
    from joblib import Parallel, delayed

    from genesis_x_data.harmonization import normalize_gene_names
    from modules.domain_02_age_x.model import log1p_cpm

    names = normalize_gene_names(feature_names)
    Xn = log1p_cpm(profiles)
    labels = [str(x) for x in labels]
    donors = [str(d) for d in donors]
    observed_accuracy, observed_every = lodo_statistics(Xn, labels, donors, names, max_features=max_features, seed=seed)
    assignments, exact = label_assignments(labels, max_exact=max_exact, n_random=n_random, seed=seed)
    points = Parallel(n_jobs=n_jobs)(delayed(_null_point)(Xn, a, donors, names, max_features, seed) for a in assignments)
    null_accuracy = [p[0] for p in points]
    null_every = [float(p[1]) for p in points]
    n = len(points)
    # The true assignment is in the list (enumerated, or added first), so p is never zero.
    p_accuracy = sum(a >= observed_accuracy - 1e-12 for a in null_accuracy) / n
    p_every = sum(e >= len(observed_every) for e in null_every) / n
    method = f"exact: all {n} distinct label assignments" if exact else f"Monte Carlo: {n - 1} random assignments plus the true one"
    tests = [
        _verdict_p("label_permutation_accuracy", observed_accuracy, p_accuracy, summarize_null(null_accuracy, observed_accuracy, discrete=True), method,
                   f"Accuracy {observed_accuracy:.0%} with the true labels; {round(p_accuracy * n)} of {n} label assignments reach at least that."),
        _verdict_p("label_permutation_stability", float(len(observed_every)), p_every, summarize_null(null_every, float(len(observed_every)), discrete=True), method,
                   f"{len(observed_every)} genes are selected in every fold with the true labels; {round(p_every * n)} of {n} label assignments give at least as many."),
    ]
    return {"tests": tests, "observed_every_fold_genes": observed_every, "observed_accuracy": observed_accuracy, "exact": exact, "n_assignments": n,
            "null": {"accuracy": null_accuracy, "every_fold_genes": null_every}}


def _verdict_p(test_id: str, observed: float, p: float, null: dict[str, Any], method: str, finding: str) -> dict[str, Any]:
    spec = CATALOGUE[test_id]
    survived = p < (spec.alpha or 0.05)
    return {"id": test_id, "observed": observed, "p_value": p, "null": null, "method": method, "verdict": SURVIVED if survived else FALSIFIED,
            "result": f"{finding} p = {p:.3g}: " + ("the finding survives this test." if survived else "the finding is not distinguishable from shuffled labels.")}


# ------------------------------------------------------------------ enrichment null


def matched_random_sets(hits: Sequence[str], expression: dict[str, float], *, n_sets: int, seed: int, n_bins: int = 10) -> list[list[str]]:
    """Random gene sets with the same size and expression-decile make-up as ``hits``."""
    genes = sorted(expression)
    values = np.asarray([expression[g] for g in genes])
    edges = np.quantile(values, np.linspace(0, 1, n_bins + 1))
    bins = np.clip(np.searchsorted(edges, values, side="right") - 1, 0, n_bins - 1)
    by_bin = {b: [genes[i] for i in np.flatnonzero(bins == b)] for b in range(n_bins)}
    index = {g: int(b) for g, b in zip(genes, bins, strict=True)}
    need = Counter(index[h] for h in hits if h in index)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_sets):
        sample: list[str] = []
        for b, k in need.items():
            pool = by_bin[b]
            sample.extend(rng.choice(pool, size=min(k, len(pool)), replace=False).tolist())
        out.append(sample)
    return out


def _min_p(genes: Sequence[str], universe: Sequence[str], sets: dict[str, tuple[str, set[str]]]) -> float:
    from modules.domain_03_omni_genome_x.enrichment import enrich

    results = enrich(genes, universe, sets, collection="go_bp")["results"]
    return min((r["p_value"] for r in results), default=1.0)


def enrichment_null_test(hits: Sequence[str], expression: dict[str, float], sets: dict[str, tuple[str, set[str]]], *, n_sets: int = 200, seed: int = 42, n_jobs: int = 1) -> dict[str, Any]:
    from joblib import Parallel, delayed

    universe = sorted(expression)
    observed = _min_p(hits, universe, sets)
    random_sets = matched_random_sets(hits, expression, n_sets=n_sets, seed=seed)
    null = Parallel(n_jobs=n_jobs)(delayed(_min_p)(s, universe, sets) for s in random_sets)
    at_or_below = sum(v <= observed for v in null)
    p = (1 + at_or_below) / (n_sets + 1)
    survived = p < 0.05
    log_null = [-math.log10(max(v, 1e-300)) for v in null]
    return {
        "id": "matched_random_gene_sets", "observed": observed, "p_value": p, "method": f"{n_sets} random sets matched on expression decile",
        "null": summarize_null(log_null, -math.log10(max(observed, 1e-300))) | {"scale": "-log10 smallest p-value"},
        "verdict": SURVIVED if survived else FALSIFIED,
        "result": (f"The real genes' smallest GO p-value is {observed:.2g}; {at_or_below} of {n_sets} matched random sets reach that or smaller. p = {p:.3g}: "
                   + ("the enrichment is unlikely to be chance." if survived else "random genes of the same expression level do as well, so the enrichment is not evidence of shared biology.")),
    }


# ------------------------------------------------------------------ design checks


def cramers_v(table: dict[str, Counter]) -> float | None:
    rows = sorted(table)
    cols = sorted({c for counter in table.values() for c in counter})
    if len(rows) < 2 or len(cols) < 2:
        return None
    observed = np.asarray([[table[r].get(c, 0) for c in cols] for r in rows], dtype=float)
    n = observed.sum()
    expected = observed.sum(axis=1, keepdims=True) * observed.sum(axis=0, keepdims=True) / n
    chi2 = float((((observed - expected) ** 2) / expected).sum())
    return math.sqrt(chi2 / (n * (min(len(rows), len(cols)) - 1)))


def sex_confounding(donor_sex: dict[str, str], donor_label: dict[str, str]) -> dict[str, Any]:
    table: dict[str, Counter] = {}
    for donor, label in donor_label.items():
        table.setdefault(label, Counter())[donor_sex.get(donor, "unknown")] += 1
    sexes = {s for c in table.values() for s in c}
    v = cramers_v(table)
    single = sorted(label for label, c in table.items() if len(c) < 2)
    if len(sexes) < 2:
        verdict, result = SURVIVED, f"All donors are {next(iter(sexes))}: sex cannot confound age here, but the findings apply to that sex only."
    else:
        survived = not single and v is not None and v < 0.5
        verdict = SURVIVED if survived else FALSIFIED
        parts = [f"Cramér's V = {v:.2f}"] if v is not None else []
        if single:
            parts.append("single-sex age groups: " + ", ".join(f"{g} ({next(iter(table[g]))} only)" for g in single))
        result = "; ".join(parts) + (". Sex is balanced enough across age groups." if survived else ". Age and sex are partly confounded, so some of the age signal could be a sex difference.")
    return {"id": "sex_confounding", "observed": v, "p_value": None, "verdict": verdict, "result": result,
            "details": {"table": {label: dict(c) for label, c in sorted(table.items())}, "single_sex_groups": single}}


def composition_baseline(cell_types: Sequence[str], donors: Sequence[str], labels: Sequence[str], *, expression_accuracy: float, seed: int = 42) -> dict[str, Any]:
    """Leave-one-donor-out accuracy of a classifier given only each donor's cell-type proportions."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    from genesis_x_validation.composition import composition_audit
    from genesis_x_validation.splitters import leave_one_group_out

    audit = composition_audit(cell_types, donors, labels)
    order = sorted(audit["per_group"])
    types = sorted({t for g in audit["per_group"].values() for t in g["proportions"]})
    X = np.asarray([[audit["per_group"][d]["proportions"][t] for t in types] for d in order])
    y = np.asarray([audit["per_group"][d]["label"] for d in order], dtype=object)
    correct = []
    for split in leave_one_group_out(y, order):
        scaler = StandardScaler().fit(X[split.train_idx])
        model = LogisticRegression(max_iter=3000, class_weight="balanced", random_state=seed).fit(scaler.transform(X[split.train_idx]), y[split.train_idx])
        correct.append(str(model.predict(scaler.transform(X[split.test_idx]))[0]) == str(y[split.test_idx][0]))
    comp = float(np.mean(correct))
    diff = expression_accuracy - comp
    survived = diff > 0
    return {"id": "composition_baseline", "observed": diff, "p_value": None, "verdict": SURVIVED if survived else FALSIFIED,
            "result": f"Expression classifier {expression_accuracy:.0%}, composition-only classifier {comp:.0%}. "
                      + ("Expression carries age information beyond cell-type make-up." if survived else "Cell-type proportions alone do as well, so the signal may reflect which cells were captured."),
            "details": {"expression_accuracy": expression_accuracy, "composition_accuracy": comp, "cell_types": types, "potential_confounders": audit["potential_confounders"]}}


def replication_test(train_profiles: np.ndarray, train_labels: Sequence[str], train_names: Sequence[object], test_profiles: np.ndarray, test_labels: Sequence[str],
                     test_names: Sequence[object], *, max_features: int = 500, seed: int = 42) -> dict[str, Any]:
    """Train on every primary donor, predict each donor of an independent cohort on the shared genes."""
    from genesis_x_data.harmonization import normalize_gene_names
    from modules.domain_02_age_x.model import fit_pipeline, log1p_cpm, pipeline_transform

    a = normalize_gene_names(train_names)
    b = normalize_gene_names(test_names)
    shared = sorted(set(a) & set(b))
    if len(shared) < 100:
        return not_run("independent_replication", f"Only {len(shared)} genes are shared between the cohorts.")
    ia = {g: i for i, g in enumerate(a)}
    ib = {g: i for i, g in enumerate(b)}
    Xa = log1p_cpm(train_profiles[:, [ia[g] for g in shared]])
    Xb = log1p_cpm(test_profiles[:, [ib[g] for g in shared]])
    ya = np.asarray(train_labels, dtype=object)
    yb = [str(x) for x in test_labels]
    pipe = fit_pipeline(Xa, ya, shared, max_features=max_features, seed=seed, center=True)
    predicted = [str(p) for p in pipe["classifier"].predict(pipeline_transform(pipe, Xb))]
    accuracy = float(np.mean([p == t for p, t in zip(predicted, yb, strict=True)]))
    majority = Counter(str(x) for x in ya).most_common(1)[0][0]
    baseline = float(np.mean([t == majority for t in yb]))
    survived = accuracy > baseline
    return {"id": "independent_replication", "observed": accuracy, "p_value": None, "verdict": SURVIVED if survived else FALSIFIED,
            "result": f"Accuracy {accuracy:.0%} on {len(yb)} independent donors against a majority-class baseline of {baseline:.0%}.",
            "details": {"shared_genes": len(shared), "baseline": baseline, "predictions": [{"observed": t, "predicted": p} for t, p in zip(yb, predicted, strict=True)]}}


def not_run(test_id: str, reason: str) -> dict[str, Any]:
    return {"id": test_id, "observed": None, "p_value": None, "verdict": NOT_RUN, "result": f"Not run: {reason}"}


def with_spec(result: dict[str, Any]) -> dict[str, Any]:
    """Attach the pre-registered wording to a result."""
    return asdict(CATALOGUE[result["id"]]) | result
