"""Domain 01: verified loading, dataset QC as a workflow, and the synthetic test data."""
import pytest

from genesis_x_core.errors import ReadinessError
from modules.domain_01_biological_data.loading import load_anndata
from modules.domain_01_biological_data.synthetic import LAYOUT, synthetic_counts
from tests.support import register_synthetic, run_workflow


def test_synthetic_data_has_the_planted_layout():
    X, labels, donors, _, genes = synthetic_counts(cells_per_donor=4)
    assert len(set(donors)) == sum(len(v) for v in LAYOUT.values()) == 9 and len(genes) == 60
    stage0 = [i for i, label in enumerate(labels) if label == "3 month-old stage"]
    stage2 = [i for i, label in enumerate(labels) if label == "24 month-old stage"]
    assert X[stage0, 0].mean() > X[stage2, 0].mean() + 10  # genes 0-1 planted in the first stage


def test_quality_control_workflow_writes_a_passport(client, roots, h5ad_path):
    version = register_synthetic(client, h5ad_path)
    run = run_workflow(client, "data.dataset_qc", {"dataset_version_id": version})  # also validates qc-report.json against the schema
    assert run["outputs"]["final"]["qc_status"] in {"passed", "passed_with_warnings"}
    assert (roots["results"] / run["id"] / "reproducibility-passport.json").is_file()


def test_a_changed_file_is_refused(client, roots, h5ad_path, app_settings):
    from app.main import create_app  # noqa: F401  (the client fixture created the schema)
    from genesis_x_core.storage.db import make_engine, make_session_factory

    version = register_synthetic(client, h5ad_path)
    factory = make_session_factory(make_engine(app_settings.database_url))
    adata, ref, _ = load_anndata(factory, version, ("development_stage", "donor_id"))
    assert ref["sha256"] and adata.n_obs == 225
    with pytest.raises(ReadinessError, match="Column 'missing'"):
        load_anndata(factory, version, ("missing",))
    with h5ad_path.open("ab") as handle:
        handle.write(b"\0")
    with pytest.raises(ReadinessError, match="checksum"):
        load_anndata(factory, version, ("development_stage",))
