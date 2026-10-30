"""Authentication, authorization, path restrictions and no leakage of internals."""
from tests.conftest import auth


def test_authentication_is_required_except_liveness(client):
    assert client.get("/api/v1/system/health").status_code == 200
    missing = client.get("/api/v1/datasets")
    assert missing.status_code == 401 and missing.json()["error"]["code"] == "authentication_required"
    wrong = client.get("/api/v1/datasets", headers={"Authorization": "Bearer not-a-real-key-000000000000"})
    assert wrong.status_code == 401
    assert client.get("/api/v1/datasets", headers={"X-API-Key": "alice-researcher-key-000000000000"}).status_code == 200


def test_role_restrictions(client):
    assert client.get("/api/v1/governance/audit", headers=auth("alice")).status_code == 403
    assert client.get("/api/v1/governance/audit", headers=auth("bob")).status_code == 200
    created = client.post("/api/v1/datasets", headers=auth("dave"), json={"name": "agent-dataset", "source": "agent", "license": "unknown"})
    assert created.status_code == 403, "agents cannot register datasets"


def test_server_side_paths_must_be_inside_configured_roots(client, tmp_path):
    ds = client.post("/api/v1/datasets", headers=auth("alice"), json={"name": "roots-test", "source": "test", "license": "CC-BY-4.0"}).json()
    outside = tmp_path / "secret.txt"
    outside.write_text("nope")
    r = client.post(f"/api/v1/datasets/{ds['id']}/versions", headers=auth("alice"), json={"version": "1", "path": str(outside)})
    assert r.status_code == 403 and r.json()["error"]["code"] == "path_not_allowed"
    m = client.post("/api/v1/models", headers=auth("alice"), json={"name": "m-roots", "module": "aging", "task": "aging_stage", "intended_use": "testing path rules"}).json()
    r = client.post(f"/api/v1/models/{m['id']}/versions", headers=auth("alice"), json={"version": "1", "artifact_path": str(outside)})
    assert r.status_code == 403


def test_unexpected_errors_do_not_leak_internals(client, monkeypatch):
    import genesis_x_data.registry as reg

    def explode(*_a, **_k):
        raise RuntimeError("/home/secret/path password=hunter2")

    monkeypatch.setattr(reg, "list_datasets", explode)
    r = client.get("/api/v1/datasets", headers=auth("alice"))
    assert r.status_code == 500
    assert "hunter2" not in r.text and "/home/secret" not in r.text
    assert r.json()["error"]["code"] == "internal_error"


def test_dev_auth_mode_is_refused_outside_development(monkeypatch):
    import pytest

    from app.core.config import ConfigurationError, Settings

    monkeypatch.setenv("GENESIS_ENV", "production")
    monkeypatch.setenv("GENESIS_AUTH_MODE", "dev")
    with pytest.raises(ConfigurationError):
        Settings.from_env()
    monkeypatch.setenv("GENESIS_AUTH_MODE", "api_key")
    monkeypatch.setenv("GENESIS_API_KEYS", "x:admin:short")
    with pytest.raises(ConfigurationError, match="too short"):
        Settings.from_env()
