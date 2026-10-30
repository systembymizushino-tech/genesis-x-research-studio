"""Checksums, environment capture and portable paths for provenance records."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from pydantic import BaseModel

DEFAULT_PACKAGES = (
    "genesis-x-research-studio",
    "numpy",
    "scipy",
    "pandas",
    "scikit-learn",
    "joblib",
    "anndata",
    "fastapi",
    "pydantic",
    "sqlalchemy",
)


def utcnow() -> datetime:
    return datetime.now(UTC)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    """Deterministic JSON used for hashing (sorted keys, no whitespace)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


class ArtifactRef(BaseModel):
    uri: str
    sha256: str | None
    bytes: int | None


def artifact_ref(path: str | Path, *, roots: dict[str, str | Path] | None = None) -> ArtifactRef:
    p = Path(path)
    exists = p.is_file()
    return ArtifactRef(
        uri=portable_uri(p, roots=roots),
        sha256=sha256_file(p) if exists else None,
        bytes=p.stat().st_size if exists else None,
    )


def data_roots() -> dict[str, Path]:
    """Named storage roots. Paths under a root are recorded as ``<root>://relative``.

    Reports written with absolute paths only make sense on one machine; named
    roots keep provenance portable between WSL, Windows and servers.
    """
    roots = {
        "data": os.getenv("GENESIS_DATA_ROOT"),
        "artifacts": os.getenv("GENESIS_ARTIFACTS_ROOT"),
        "results": os.getenv("GENESIS_RESULTS_ROOT"),
    }
    return {name: Path(value).expanduser().resolve() for name, value in roots.items() if value}


def portable_uri(path: str | Path, *, roots: dict[str, str | Path] | None = None) -> str:
    resolved = Path(path).expanduser().resolve()
    candidates = {k: Path(v).expanduser().resolve() for k, v in (roots or data_roots()).items()}
    for name, root in sorted(candidates.items(), key=lambda kv: len(str(kv[1])), reverse=True):
        try:
            relative = resolved.relative_to(root)
        except ValueError:
            continue
        return f"{name}://{relative.as_posix()}"
    return resolved.as_uri()


def resolve_uri(uri: str, *, roots: dict[str, str | Path] | None = None) -> Path:
    """Inverse of ``portable_uri``."""
    if uri.startswith("file://"):
        from urllib.parse import unquote, urlparse

        return Path(unquote(urlparse(uri).path))
    if "://" in uri:
        name, relative = uri.split("://", 1)
        available = {k: Path(v) for k, v in (roots or data_roots()).items()}
        if name not in available:
            raise ValueError(f"Storage root '{name}' is not configured (set GENESIS_{name.upper()}_ROOT).")
        return available[name] / relative
    return Path(uri)


def code_version(repo_root: str | Path | None = None) -> dict[str, Any]:
    """Return the git commit and dirty flag of the code, or ``unknown``."""
    cwd = str(repo_root or Path(__file__).resolve().parents[2])
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=5, check=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True, timeout=10, check=True
            ).stdout.strip()
        )
        return {"commit": commit, "dirty": dirty}
    except (OSError, subprocess.SubprocessError):
        return {"commit": "unknown", "dirty": None}


def environment_snapshot(packages: tuple[str, ...] = DEFAULT_PACKAGES) -> dict[str, Any]:
    versions: dict[str, str | None] = {}
    for name in packages:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "packages": versions,
    }
