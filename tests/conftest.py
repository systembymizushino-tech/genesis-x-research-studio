"""Shared fixtures. All data here is synthetic and tests software behaviour, not biology."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from genesis_x_core.contracts import Role
from genesis_x_core.storage.db import create_all, make_engine, make_session_factory
from genesis_x_governance.permissions import Principal

KEYS = {
    "alice": ("researcher", "alice-researcher-key-000000000000"),
    "bob": ("reviewer", "bob-reviewer-key-0000000000000000"),
    "carol": ("admin", "carol-admin-key-00000000000000000"),
    "dave": ("agent", "dave-agent-key-00000000000000000"),
    "erin": ("researcher", "erin-researcher-key-0000000000000"),
}
ALICE = Principal("alice", Role.RESEARCHER)
BOB = Principal("bob", Role.REVIEWER)
CAROL = Principal("carol", Role.ADMIN)
DAVE = Principal("dave", Role.AGENT)


@pytest.fixture
def roots(tmp_path, monkeypatch) -> dict[str, Path]:
    paths = {name: tmp_path / name for name in ("data", "artifacts", "results")}
    for name, path in paths.items():
        path.mkdir()
        monkeypatch.setenv(f"GENESIS_{name.upper()}_ROOT", str(path))
    return paths


@pytest.fixture
def factory(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'unit.db'}")
    create_all(engine)
    return make_session_factory(engine)


def synthetic_counts(seed: int = 7, cells_per_donor: int = 25, n_genes: int = 60, signal: float = 25.0):
    """Three age stages with 4/3/2 donors (the TMS liver layout); genes 0-5 carry stage signal."""
    rng = np.random.default_rng(seed)
    layout = {"3 month-old stage": ["3_a", "3_b", "3_c", "3_d"], "18 month-old stage": ["18_a", "18_b", "18_c"], "24 month-old stage": ["24_a", "24_b"]}
    rows, labels, donors, cell_types = [], [], [], []
    for k, (label, donor_list) in enumerate(layout.items()):
        for donor in donor_list:
            donor_effect = rng.normal(0, 0.15, n_genes)
            for c in range(cells_per_donor):
                base = rng.poisson(6, n_genes).astype(float) * np.exp(donor_effect)
                base[2 * k : 2 * k + 2] += signal
                rows.append(np.round(base))
                labels.append(label)
                donors.append(donor)
                cell_types.append("hepatocyte" if c % 3 else "endothelial cell")
    genes = [f"Gene{i}" for i in range(n_genes)]
    return np.asarray(rows), labels, donors, cell_types, genes


@pytest.fixture
def h5ad_path(roots) -> Path:
    import anndata as ad
    import pandas as pd
    from scipy import sparse

    X, labels, donors, cell_types, genes = synthetic_counts()
    obs = pd.DataFrame({"development_stage": labels, "donor_id": donors, "cell_type": cell_types}, index=[f"cell{i}" for i in range(len(labels))])
    var = pd.DataFrame({"feature_name": genes}, index=[f"ENSMUSG{i:011d}" for i in range(len(genes))])
    adata = ad.AnnData(X=sparse.csr_matrix(X.astype(np.float32)), obs=obs, var=var)
    path = roots["data"] / "synthetic-liver.h5ad"
    adata.write_h5ad(path)
    return path


@pytest.fixture
def app_settings(tmp_path, roots):
    from app.core.config import Settings, parse_api_keys

    return Settings(
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        auth_mode="api_key",
        api_keys=parse_api_keys(",".join(f"{n}:{r}:{k}" for n, (r, k) in KEYS.items())),
        inline_worker=True,
        auto_migrate=False,
        data_roots=(roots["data"],),
        artifacts_root=roots["artifacts"],
    )


@pytest.fixture
def client(app_settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(app_settings, create_schema=True), raise_server_exceptions=False) as c:
        yield c


def auth(name: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {KEYS[name][1]}"}
