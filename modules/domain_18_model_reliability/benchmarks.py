"""Benchmark registry: each benchmark declares its dataset, unit of analysis, protocol workflows, baselines and metrics before results exist."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from genesis_x_core.paths import PROJECT_ROOT

BENCHMARK_DIR = PROJECT_ROOT / "benchmarks"


class Protocol(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow: str = Field(min_length=3, description="A registered workflow id.")
    description: str


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str = Field(pattern=r"^bench\.[a-z0-9_.]+$")
    title: str
    status: str = Field(pattern=r"^(defined|running|reported|retired)$")
    domain: str
    unit_of_analysis: str
    protocols: list[Protocol] = Field(min_length=1)
    baselines: list[str] = Field(min_length=1, description="Every benchmark compares against at least one baseline.")
    metrics: list[str] = Field(min_length=1)
    limitations: list[str] = Field(min_length=1)


def load_benchmarks(directory: Path | None = None) -> list[dict[str, Any]]:
    """Every benchmark YAML under ``benchmarks/``, validated; a malformed file raises rather than being skipped."""
    root = directory or BENCHMARK_DIR
    items = []
    for path in sorted(root.rglob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        items.append(Benchmark.model_validate(raw).model_dump(mode="json") | {"file": path.relative_to(root).as_posix()})
    return items
