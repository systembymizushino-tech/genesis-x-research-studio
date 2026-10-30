"""Versioned workflow definitions.

A workflow is a DAG of steps. Each step is a function ``(StepContext) -> dict``
whose JSON-serializable output is checkpointed, so an interrupted run resumes
from the last completed step instead of starting over.
"""
from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from genesis_x_core.errors import NotFoundError


class CancelledError(Exception):
    """Raised inside a step when cancellation was requested."""


@dataclass
class StepContext:
    run_id: str
    workflow_id: str
    inputs: dict[str, Any]
    parameters: dict[str, Any]
    upstream: dict[str, dict[str, Any]]
    workdir: Path
    requested_by: str
    requested_by_role: str = "service"
    factory: Any = None  # sessionmaker for steps that read or write registries
    _log: list[str] = field(default_factory=list)
    _cancel_check: Callable[[], bool] | None = None

    def log(self, message: str) -> None:
        self._log.append(message)

    def check_cancelled(self) -> None:
        if self._cancel_check and self._cancel_check():
            raise CancelledError("Cancellation requested.")

    def param(self, name: str, default: Any = None) -> Any:
        return self.parameters.get(name, default)


@dataclass(frozen=True)
class StepDef:
    id: str
    func: Callable[[StepContext], dict[str, Any]]
    depends_on: tuple[str, ...] = ()
    max_retries: int = 0
    requires_approval: bool = False
    description: str = ""


@dataclass(frozen=True)
class WorkflowDef:
    id: str
    version: str
    title: str
    module: str
    steps: tuple[StepDef, ...]
    required_inputs: dict[str, str] = field(default_factory=dict)
    default_parameters: dict[str, Any] = field(default_factory=dict)
    purpose: str = "research"
    consequential: bool = False
    estimated_cost_units: float = 0.0
    description: str = ""

    def order(self) -> list[StepDef]:
        """Topological order; raises on unknown dependencies or cycles."""
        by_id = {s.id: s for s in self.steps}
        if len(by_id) != len(self.steps):
            raise ValueError(f"Workflow {self.id} has duplicate step ids.")
        for step in self.steps:
            unknown = set(step.depends_on) - set(by_id)
            if unknown:
                raise ValueError(f"Step {step.id} depends on unknown steps {sorted(unknown)}.")
        ordered: list[StepDef] = []
        state: dict[str, int] = {}

        def visit(step_id: str, chain: tuple[str, ...]) -> None:
            if state.get(step_id) == 2:
                return
            if state.get(step_id) == 1:
                raise ValueError(f"Workflow {self.id} has a dependency cycle: {' -> '.join((*chain, step_id))}")
            state[step_id] = 1
            for dep in by_id[step_id].depends_on:
                visit(dep, (*chain, step_id))
            state[step_id] = 2
            ordered.append(by_id[step_id])

        for step in self.steps:
            visit(step.id, ())
        return ordered

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "version": self.version,
            "title": self.title,
            "module": self.module,
            "purpose": self.purpose,
            "consequential": self.consequential,
            "estimated_cost_units": self.estimated_cost_units,
            "required_inputs": self.required_inputs,
            "default_parameters": self.default_parameters,
            "description": self.description,
            "steps": [
                {"id": s.id, "depends_on": list(s.depends_on), "max_retries": s.max_retries, "requires_approval": s.requires_approval, "description": s.description}
                for s in self.order()
            ],
        }


_REGISTRY: dict[str, WorkflowDef] = {}


def register_workflow(definition: WorkflowDef) -> WorkflowDef:
    definition.order()  # validate the DAG at registration time
    _REGISTRY[definition.id] = definition
    return definition


def get_workflow(workflow_id: str) -> WorkflowDef:
    try:
        return _REGISTRY[workflow_id]
    except KeyError as exc:
        raise NotFoundError(f"Workflow '{workflow_id}' is not registered.", details={"registered": sorted(_REGISTRY)}) from exc


def list_workflows() -> list[WorkflowDef]:
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]


def results_root() -> Path:
    return Path(os.getenv("GENESIS_RESULTS_ROOT", "var/results")).expanduser().resolve()
