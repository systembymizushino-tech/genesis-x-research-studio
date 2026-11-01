"""Integration: migrated database, API submission and a separate worker pass."""
from dataclasses import replace

from fastapi.testclient import TestClient

from tests.conftest import auth


def test_api_queues_and_worker_executes(app_settings):
    from app.main import create_app
    from genesis_x_worker.main import run_worker

    settings = replace(app_settings, inline_worker=False, auto_migrate=True)
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        queued = client.post("/api/v1/workflows/runs", headers=auth("alice"), json={"workflow_id": "system.selfcheck"})
        assert queued.status_code == 202 and queued.json()["state"] == "queued"
        assert run_worker(settings, once=True) == 0
        done = client.get(f"/api/v1/workflows/runs/{queued.json()['id']}", headers=auth("alice")).json()
        assert done["state"] == "succeeded"
        from collections import Counter

        from modules.registry import load_catalog

        catalog = load_catalog()
        expected = Counter(e.status.value for e in [*catalog.services, *catalog.domains])
        assert done["outputs"]["final"]["module_status_counts"]["planned"] == expected["planned"]  # the worker reads the live registry
        ready = client.get("/api/v1/system/readiness", headers=auth("alice")).json()
        assert ready["ready"] is True and ready["checks"]["science_extra"] == "installed"


def test_cli_registry_and_schema_commands(capsys):
    from app.cli import main

    assert main(["registry", "show"]) == 0
    assert "partially_implemented" in capsys.readouterr().out
