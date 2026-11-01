"""Synthetic single-cell datasets for software testing, clearly labelled as synthetic.

They reproduce the layout of the TMS liver data (three age stages with 4, 3 and 2 donors) with a planted
signal in genes 0-5, so tests can check that pipelines find a signal that is known to exist and do not
find one that is not. They are never registered as real data: the obs carries ``synthetic = True`` and
the default dataset name says so.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

LAYOUT = {"3 month-old stage": ["3_a", "3_b", "3_c", "3_d"], "18 month-old stage": ["18_a", "18_b", "18_c"], "24 month-old stage": ["24_a", "24_b"]}


def synthetic_counts(seed: int = 7, cells_per_donor: int = 25, n_genes: int = 60, signal: float = 25.0):
    """Counts, labels, donors, cell types and gene names. Genes 2k and 2k+1 are raised in stage k by ``signal``."""
    rng = np.random.default_rng(seed)
    rows, labels, donors, cell_types = [], [], [], []
    for k, (label, donor_list) in enumerate(LAYOUT.items()):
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


def write_h5ad(path: str | Path, **kwargs) -> Path:
    """Write a synthetic H5AD (raw counts; obs development_stage, donor_id, cell_type, synthetic; var feature_name)."""
    import anndata as ad
    import pandas as pd
    from scipy import sparse

    X, labels, donors, cell_types, genes = synthetic_counts(**kwargs)
    obs = pd.DataFrame({"development_stage": labels, "donor_id": donors, "cell_type": cell_types, "synthetic": True},
                       index=[f"cell{i}" for i in range(len(labels))])
    var = pd.DataFrame({"feature_name": genes}, index=[f"ENSMUSG{i:011d}" for i in range(len(genes))])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ad.AnnData(X=sparse.csr_matrix(X.astype(np.float32)), obs=obs, var=var).write_h5ad(path)
    return path
