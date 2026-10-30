"""Helpers steps use to write outputs, results rows and reproducibility passports."""
from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from genesis_x_core.identifiers import new_id
from genesis_x_core.provenance import portable_uri, sha256_file
from genesis_x_core.storage.db import session_scope
from genesis_x_core.storage.orm import Result
from genesis_x_workflows.definitions import StepContext


def write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path


def write_csv(path: Path, rows: Sequence[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def record_result(
    ctx: StepContext,
    *,
    result_type: str,
    path: Path | None,
    summary: dict[str, Any],
    lineage: dict[str, Any],
    model_version_id: str | None = None,
) -> str:
    with session_scope(ctx.factory) as session:
        result = Result(
            id=new_id("result"),
            run_id=ctx.run_id,
            model_version_id=model_version_id,
            result_type=result_type,
            payload_uri=portable_uri(path) if path else None,
            payload_sha256=sha256_file(path) if path and path.is_file() else None,
            summary=json.loads(json.dumps(summary, default=str)),
            lineage=lineage,
        )
        session.add(result)
        return result.id
