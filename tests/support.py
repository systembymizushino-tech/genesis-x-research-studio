"""Shared test fixtures and helpers, loaded for every test location (``tests/`` and ``modules/*/tests``) by the root conftest.

All data here is synthetic and tests software behaviour, not biology.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from genesis_x_core.contracts import Role
from genesis_x_core.storage.db import create_all, make_engine, make_session_factory
from genesis_x_governance.permissions import Principal
from modules.domain_01_biological_data.synthetic import synthetic_counts, write_h5ad  # noqa: F401  (re-exported for tests)

KEYS = {
    "alice": ("researcher", "alice-researcher-key-000000000000"),
    "bob": ("reviewer", "bob-reviewer-key-0000000000000000"),
    "carol": ("admin", "carol-admin-key-00000000000000000"),
    "dave": ("agent", "dave-agent-key-00000000000000000"),
    "erin": ("researcher", "erin-researcher-key-0000000000000"),
}
ALICE = Principal("alice", Role.RESEARCHER)
BOB = Principal("bob", Role.REVIEWER)
CAROL = Principal("carol", Role.ADMIN)
DAVE = Principal("dave", Role.AGENT)


def auth(name: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {KEYS[name][1]}"}


def run_workflow(client, workflow_id: str, inputs: dict, parameters: dict | None = None, user: str = "alice") -> dict:
    """Submit a workflow through the API (the inline worker runs it) and return the finished run; fails the test if it did not succeed."""
    r = client.post("/api/v1/workflows/runs", json={"workflow_id": workflow_id, "inputs": inputs, "parameters": parameters or {}}, headers=auth(user))
    assert r.status_code == 202, r.text
    run = client.get(f"/api/v1/workflows/runs/{r.json()['id']}", headers=auth(user)).json()
    assert run["state"] == "succeeded", run.get("error")
    assert_result_schemas(client, run["id"], user)
    return run


def assert_result_schemas(client, run_id: str, user: str = "alice") -> int:
    """Validate every JSON result of a run against its module's declared schema; returns how many were checked."""
    import json

    from genesis_x_provenance import resolve_uri
    from modules.registry import result_schemas

    schemas = result_schemas()
    report = client.get(f"/api/v1/reports/runs/{run_id}", headers=auth(user)).json()
    checked = 0
    for result in report["results"]:
        schema = schemas.get(result["result_type"])
        uri = result.get("payload_uri") or ""
        if schema is None or not uri.endswith(".json"):
            continue
        schema.model_validate(json.loads(resolve_uri(uri).read_text(encoding="utf-8")))
        checked += 1
    return checked


def register_synthetic(client, path: Path, user: str = "alice") -> str:
    """Register a synthetic H5AD through the API; returns the dataset version id."""
    d = client.post("/api/v1/datasets", json={"name": "synthetic_liver", "source": "synthetic", "license": "CC0", "permitted_uses": ["research"]}, headers=auth(user)).json()
    v = client.post(f"/api/v1/datasets/{d['id']}/versions", json={"version": "1", "path": str(path)}, headers=auth(user)).json()
    return v["id"]


@pytest.fixture
def roots(tmp_path, monkeypatch) -> dict[str, Path]:
    paths = {name: tmp_path / name for name in ("data", "artifacts", "results")}
    for name, path in paths.items():
        path.mkdir()
        monkeypatch.setenv(f"GENESIS_{name.upper()}_ROOT", str(path))
    return paths


@pytest.fixture
def factory(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'unit.db'}")
    create_all(engine)
    return make_session_factory(engine)


@pytest.fixture
def h5ad_path(roots) -> Path:
    return write_h5ad(roots["data"] / "synthetic-liver.h5ad")


@pytest.fixture
def app_settings(tmp_path, roots):
    from app.core.config import Settings, parse_api_keys

    return Settings(
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        auth_mode="api_key",
        api_keys=parse_api_keys(",".join(f"{n}:{r}:{k}" for n, (r, k) in KEYS.items())),
        inline_worker=True,
        auto_migrate=False,
        data_roots=(roots["data"],),
        artifacts_root=roots["artifacts"],
    )


@pytest.fixture
def client(app_settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(app_settings, create_schema=True), raise_server_exceptions=False) as c:
        yield c
