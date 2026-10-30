"""Reproducibility passport (Domain S additional module)."""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import Field

from genesis_x_core.contracts import GenesisContract
from genesis_x_core.provenance import ArtifactRef, artifact_ref, code_version, environment_snapshot, utcnow


class ReproducibilityPassport(GenesisContract):
    created_at: str
    workflow_id: str | None = None
    workflow_run_id: str | None = None
    inputs: list[ArtifactRef]
    outputs: list[ArtifactRef]
    code: dict[str, Any]
    environment: dict[str, Any]
    configuration: dict[str, Any]
    random_seeds: dict[str, int] = Field(default_factory=dict)
    evaluation_splits: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    establishes: list[str] = Field(default_factory=list, description="What the results do establish.")
    does_not_establish: list[str] = Field(default_factory=list, description="What the results do not establish.")


def build_passport(
    *,
    inputs: Sequence[str | Path],
    outputs: Sequence[str | Path],
    configuration: dict[str, Any],
    random_seeds: dict[str, int] | None = None,
    evaluation_splits: list[dict[str, Any]] | None = None,
    limitations: list[str] | None = None,
    establishes: list[str] | None = None,
    does_not_establish: list[str] | None = None,
    workflow_id: str | None = None,
    workflow_run_id: str | None = None,
) -> ReproducibilityPassport:
    return ReproducibilityPassport(
        created_at=utcnow().isoformat(),
        workflow_id=workflow_id,
        workflow_run_id=workflow_run_id,
        inputs=[artifact_ref(p) for p in inputs],
        outputs=[artifact_ref(p) for p in outputs],
        code=code_version(),
        environment=environment_snapshot(),
        configuration=configuration,
        random_seeds=random_seeds or {},
        evaluation_splits=evaluation_splits or [],
        limitations=limitations or [],
        establishes=establishes or [],
        does_not_establish=does_not_establish or [],
    )


def verify_outputs(passport: ReproducibilityPassport) -> list[dict[str, Any]]:
    """Re-hash every recorded output; a mismatch means the file changed."""
    from genesis_x_core.provenance import resolve_uri, sha256_file

    report = []
    for ref in passport.outputs:
        try:
            path = resolve_uri(ref.uri)
            actual = sha256_file(path) if path.is_file() else None
        except ValueError:
            actual = None
        report.append({"uri": ref.uri, "expected": ref.sha256, "actual": actual, "match": actual is not None and actual == ref.sha256})
    return report
