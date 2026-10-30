"""Dataset-level quality control for labelled single-cell datasets."""
from __future__ import annotations

from typing import Any

from genesis_x_core.contracts import QCStatus
from genesis_x_core.errors import ReadinessError
from genesis_x_validation.composition import composition_audit
from genesis_x_validation.quality import check_expression_matrix, check_identifiers, check_metadata_columns
from genesis_x_validation.splitters import effective_sample_size, groups_by_class, validate_labels_and_groups


def run_anndata_qc(
    adata: Any,
    *,
    label_column: str | None = None,
    group_column: str | None = None,
    cell_type_column: str | None = None,
    gene_column: str = "feature_name",
    max_rows_checked: int = 50_000,
) -> dict[str, Any]:
    required = [c for c in (label_column, group_column, cell_type_column) if c]
    report: dict[str, Any] = {"checks": {}, "issues": [], "warnings": []}
    columns = check_metadata_columns(list(adata.obs.columns), required)
    report["checks"]["metadata_columns"] = columns
    if not columns["ok"]:
        report["issues"].append(f"missing obs columns: {columns['missing']}")

    names = adata.var[gene_column].astype(str).tolist() if gene_column in adata.var.columns else adata.var_names.astype(str).tolist()
    ids = check_identifiers(names)
    report["checks"]["feature_identifiers"] = ids
    if ids["n_duplicates"]:
        report["warnings"].append(f"{ids['n_duplicates']} duplicate feature identifiers in '{gene_column}'")
    if ids["n_missing"]:
        report["issues"].append(f"{ids['n_missing']} missing feature identifiers")

    rows = min(adata.n_obs, max_rows_checked)
    matrix = adata.X[:rows]
    matrix_report = check_expression_matrix(matrix)
    matrix_report["rows_checked"] = int(rows)
    report["checks"]["expression_matrix"] = matrix_report
    report["issues"].extend(matrix_report["issues"])
    report["warnings"].extend(matrix_report["warnings"])

    if columns["ok"] and label_column and group_column:
        labels = adata.obs[label_column].astype(str).tolist()
        groups = adata.obs[group_column].astype(str).tolist()
        try:
            y, g = validate_labels_and_groups(labels, groups)
            per_class = groups_by_class(y, g)
            report["checks"]["groups"] = {"groups_by_class": per_class, **effective_sample_size(g)}
            small = {k: len(v) for k, v in per_class.items() if len(v) < 3}
            if small:
                report["warnings"].append(f"classes with fewer than 3 independent groups: {small}; estimates will be highly uncertain")
            if cell_type_column:
                cell_types = adata.obs[cell_type_column].astype(str).tolist()
                report["checks"]["composition"] = composition_audit(cell_types, g, y)
                for flag in report["checks"]["composition"]["potential_confounders"]:
                    report["warnings"].append(f"cell-type composition differs between classes for '{flag['cell_type']}' (potential confounder)")
        except ReadinessError as exc:
            report["issues"].append(exc.message)
            report["checks"]["groups"] = {"error": exc.to_dict()}

    if report["issues"]:
        report["status"] = QCStatus.FAILED.value
    elif report["warnings"]:
        report["status"] = QCStatus.PASSED_WITH_WARNINGS.value
    else:
        report["status"] = QCStatus.PASSED.value
    return report
