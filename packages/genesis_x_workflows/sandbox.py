"""A throwaway workspace for examples and quick experiments: its own database and data, artifacts and results folders.

    with Sandbox() as box:
        version = box.register("synthetic_liver", write_h5ad(box.data / "liver.h5ad"))
        run = box.run("data.dataset_qc", {"dataset_version_id": version})

Nothing touches the real database or the project's var/ folders, and everything is deleted on exit
(pass ``keep=True`` to keep it for inspection). Runs go through the same engine, permissions,
provenance and passports as real ones.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from genesis_x_core.contracts import Role
from genesis_x_core.storage.db import create_all, make_engine, make_session_factory, session_scope
from genesis_x_governance.permissions import Principal

ROOTS = ("data", "artifacts", "results")


class Sandbox:
    def __init__(self, directory: str | Path | None = None, *, keep: bool = False) -> None:
        self.root = Path(directory) if directory else Path(tempfile.mkdtemp(prefix="genesis-x-sandbox-"))
        self.keep = keep or directory is not None
        self._saved = {}
        for name in ROOTS:
            (self.root / name).mkdir(parents=True, exist_ok=True)
            key = f"GENESIS_{name.upper()}_ROOT"
            self._saved[key] = os.environ.get(key)
            os.environ[key] = str(self.root / name)
        engine = make_engine(f"sqlite:///{self.root / 'sandbox.db'}")
        create_all(engine)
        self.factory = make_session_factory(engine)
        self.principal = Principal("sandbox-researcher", Role.RESEARCHER)
        from workflows import load_all

        load_all()

    @property
    def data(self) -> Path:
        return self.root / "data"

    def register(self, name: str, path: str | Path, *, permitted_uses: tuple[str, ...] = ("research",), source: str = "synthetic", license: str = "CC0") -> str:
        """Register a file as a dataset version (checksummed, with provenance); returns the version id."""
        from genesis_x_data.registry import add_version, register_dataset

        with session_scope(self.factory) as session:
            dataset = register_dataset(session, self.principal, {"name": name, "source": source, "license": license, "permitted_uses": list(permitted_uses)})
            return add_version(session, self.principal, dataset.id, {"version": "1", "path": str(path)}).id

    def run(self, workflow_id: str, inputs: dict[str, Any] | None = None, parameters: dict[str, Any] | None = None) -> dict[str, Any]:
        """Submit and execute a workflow; raises with the step's error if it fails."""
        from genesis_x_workflows.engine import get_run, run_pending, submit

        with session_scope(self.factory) as session:
            run_id = submit(session, self.principal, workflow_id, inputs=inputs or {}, parameters=parameters).id
        run_pending(self.factory)
        with session_scope(self.factory) as session:
            run = get_run(session, run_id)
            out = {"id": run.id, "workflow_id": run.workflow_id, "state": run.state, "outputs": run.outputs, "error": run.error}
        if out["state"] != "succeeded":
            raise RuntimeError(f"{workflow_id} {out['state']}: {out['error']}")
        return out

    def result(self, run_id: str, filename: str) -> dict[str, Any]:
        """A JSON file a run wrote to its results folder."""
        return json.loads((self.root / "results" / run_id / filename).read_text(encoding="utf-8"))

    def close(self) -> None:
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        if not self.keep:
            shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self) -> Sandbox:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
