"""Where the platform keeps its files when no environment variable says otherwise.

Relative locations (``var/results``, ``sqlite:///var/genesis_x.db``) are anchored at the project
folder, not at the directory a command happens to be started from. Without this, starting the API
from another folder silently opened an empty database and could not resolve ``results://`` URIs.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ROOTS = {"data": "var/data", "artifacts": "var/artifacts", "results": "var/results"}


def anchored(value: str | Path) -> Path:
    """An absolute path; relative ones are taken from the project folder."""
    path = Path(value).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


def root(name: str) -> Path:
    """The data, artifacts or results root: GENESIS_<NAME>_ROOT if set, else the project's var/ folder."""
    return anchored(os.getenv(f"GENESIS_{name.upper()}_ROOT") or DEFAULT_ROOTS[name])


def sqlite_url(url: str) -> str:
    """Anchor a relative SQLite file at the project folder; other URLs pass through."""
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith("sqlite:///:"):
        path = url[len(prefix):]
        if path and not Path(path).is_absolute():
            return prefix + str(anchored(path))
    return url
