#!/usr/bin/env python
"""Populate a local development database with a clearly labelled SYNTHETIC demo.

Creates a synthetic H5AD (9 donors, planted signal), registers it, runs QC and
the AGE-X training workflow, and records one claim. Everything is named
'synthetic-demo' so it is never confused with real data.

    python scripts/demo_synthetic.py            # uses GENESIS_DATABASE_URL / var/
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api", ROOT / "apps" / "worker"):
    sys.path.insert(0, str(extra))
os.environ.setdefault("GENESIS_DATA_ROOT", str(ROOT / "var" / "data"))
os.environ.setdefault("GENESIS_ARTIFACTS_ROOT", str(ROOT / "var" / "artifacts"))
os.environ.setdefault("GENESIS_RESULTS_ROOT", str(ROOT / "var" / "results"))


def make_h5ad(path: Path) -> None:
    import anndata as ad
    import numpy as np
    import pandas as pd
    from scipy import sparse

    rng = np.random.default_rng(7)
    layout = {"3 month-old stage": 4, "18 month-old stage": 3, "24 month-old stage": 2}
    rows, labels, donors, types = [], [], [], []
    for k, (label, n_donors) in enumerate(layout.items()):
        for d in range(n_donors):
            effect = rng.normal(0, 0.15, 200)
            for c in range(40):
                x = rng.poisson(6, 200).astype(float) * np.exp(effect)
                x[3 * k : 3 * k + 3] += 20
                rows.append(np.round(x))
                labels.append(label)
                donors.append(f"synthetic_{label.split()[0]}_{d}")
                types.append("hepatocyte" if c % 3 else "endothelial cell")
    obs = pd.DataFrame({"development_stage": labels, "donor_id": donors, "cell_type": types}, index=[f"cell{i}" for i in range(len(rows))])
    var = pd.DataFrame({"feature_name": [f"SynGene{i}" for i in range(200)]}, index=[f"SYN{i:06d}" for i in range(200)])
    path.parent.mkdir(parents=True, exist_ok=True)
    ad.AnnData(sparse.csr_matrix(np.asarray(rows, dtype=np.float32)), obs=obs, var=var).write_h5ad(path)


def main() -> int:
    from app.cli import alembic_upgrade
    from app.core.config import Settings
    from genesis_x_core.contracts import Role
    from genesis_x_core.storage.db import make_engine, make_session_factory, session_scope
    from genesis_x_data.registry import add_version, register_dataset
    from genesis_x_evidence.service import add_source, create_claim, link_evidence
    from genesis_x_governance.permissions import Principal
    from genesis_x_workflows.engine import run_pending, submit
    from modules.registry import sync_to_db
    from workflows import load_all

    settings = Settings.from_env()
    alembic_upgrade(settings.database_url)
    load_all()
    factory = make_session_factory(make_engine(settings.database_url))
    me = Principal("demo-researcher", Role.RESEARCHER)
    path = Path(os.environ["GENESIS_DATA_ROOT"]) / "synthetic-demo-liver.h5ad"
    if not path.exists():
        make_h5ad(path)
    with session_scope(factory) as s:
        sync_to_db(s)
        ds = register_dataset(s, me, {"name": f"synthetic-demo-{os.urandom(2).hex()}", "source": "scripts/demo_synthetic.py (SYNTHETIC, not biological data)",
                                      "organism": "synthetic", "tissue": "synthetic liver", "assay": "simulated counts", "license": "CC0-1.0"})
        version = add_version(s, me, ds.id, {"version": "1", "path": str(path)})
        version_id = version.id
        submit(s, me, "system.selfcheck", inputs={})
        submit(s, me, "data.dataset_qc", inputs={"dataset_version_id": version_id})
        submit(s, me, "aging.train_stage_classifier", inputs={"dataset_version_id": version_id}, parameters={"max_features": 20, "model_version": f"synthetic-{os.urandom(2).hex()}"})
    for run_id, state in run_pending(factory):
        print(f"{run_id}: {state}")
    with session_scope(factory) as s:
        claim = create_claim(s, me, {"statement": "In the synthetic demo, SynGene6-8 separate the oldest stage (planted signal).", "claim_type": "association",
                                     "context": {"organism": "synthetic"}})
        src = add_source(s, me, {"source_type": "model_output", "citation": "synthetic demo training run", "independence_group": "synthetic-demo", "dataset_version_id": version_id})
        link_evidence(s, me, claim.id, {"source_id": src.id, "relation": "supports"})
    print("Synthetic demo loaded. Start the API (genesis-x serve) and the dashboard (apps/web: npm run dev).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
