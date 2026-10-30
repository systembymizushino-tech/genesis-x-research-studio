"""Read-only ingestion of AnnData (.h5ad) datasets.

Source files are never written. If an existing OMNI-GENOME-X installation is
importable (``GENESIS_OMNI_ROOT`` pointing at it), its ``AnnDataLoader`` is
preferred; otherwise ``anndata.read_h5ad`` is used.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any


def _register_optional_omni_root() -> None:
    root_value = os.getenv("GENESIS_OMNI_ROOT", "").strip()
    if not root_value:
        return
    root = Path(root_value).expanduser().resolve()
    for candidate in (root, root / "agex-web"):
        if (candidate / "omni_genome_x").is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))


def open_h5ad_readonly(path: str | Path, *, backed: bool = False) -> tuple[Any, dict[str, Any]]:
    """Open an H5AD file without modifying it and describe it.

    ``backed=True`` keeps the matrix on disk (``backed='r'``) for large files.
    """
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"AnnData dataset not found: {source.name}")
    adapter = "anndata.read_h5ad"
    adata = None
    if not backed:
        _register_optional_omni_root()
        try:
            from omni_genome_x.transcriptomics import AnnDataLoader  # type: ignore

            adata = AnnDataLoader(str(source)).load()
            adapter = "OMNI-GENOME-X AnnDataLoader"
        except (ImportError, ModuleNotFoundError, AttributeError):
            adata = None
    if adata is None:
        import anndata as ad

        adata = ad.read_h5ad(source, backed="r" if backed else None)
        adapter = "anndata.read_h5ad (backed='r')" if backed else "anndata.read_h5ad"
    return adata, describe_anndata(adata, adapter=adapter)


def describe_anndata(adata: Any, *, adapter: str) -> dict[str, Any]:
    return {
        "adapter": adapter,
        "n_observations": int(adata.n_obs),
        "n_variables": int(adata.n_vars),
        "observation_columns": [str(c) for c in adata.obs.columns],
        "variable_columns": [str(c) for c in adata.var.columns],
        "read_only": True,
    }


def feature_names(adata: Any, gene_column: str = "feature_name") -> list[str]:
    if gene_column in adata.var.columns:
        return adata.var[gene_column].astype(str).tolist()
    return adata.var_names.astype(str).tolist()
