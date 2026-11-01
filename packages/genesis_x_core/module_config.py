"""Per-module configuration (``modules/<domain>/config.yaml``): workflow defaults and module settings.

Defaults live in the module's config file rather than in code, so they are visible and reviewable in
one place. A run overrides any of them with ``--param key=value`` (CLI) or ``parameters`` (API); the run
records the parameters it actually used.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


@lru_cache(maxsize=64)
def _read(path: str) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a module config must be a mapping.")
    return data


def load(module_file: str) -> dict[str, Any]:
    """The config of the module that ``module_file`` (pass ``__file__``) belongs to."""
    return _read(str(Path(module_file).resolve().parent / "config.yaml"))


def workflow_defaults(module_file: str, workflow_id: str) -> dict[str, Any]:
    workflows = load(module_file).get("workflows") or {}
    if workflow_id not in workflows:
        raise KeyError(f"{workflow_id} has no defaults in {Path(module_file).resolve().parent / 'config.yaml'}")
    return dict(workflows[workflow_id] or {})
