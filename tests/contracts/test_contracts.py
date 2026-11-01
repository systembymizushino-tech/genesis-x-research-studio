"""Contract tests: schemas, migrations, registry completeness and API surface."""
import json
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

from genesis_x_core.entities import SCHEMA_EXPORTS
from genesis_x_core.storage import orm  # noqa: F401
from genesis_x_core.storage.db import Base
from modules.registry import load_catalog
from tests.conftest import auth

ROOT = Path(__file__).resolve().parents[2]


def test_committed_json_schemas_match_the_contract_models():
    for name, model in SCHEMA_EXPORTS.items():
        path = ROOT / "schemas" / f"{name}.schema.json"
        assert path.is_file(), f"run `genesis-x schemas export` ({name} missing)"
        committed = json.loads(path.read_text())
        committed.pop("$id", None)
        assert committed == json.loads(json.dumps(model.model_json_schema(), sort_keys=True)), f"{name} schema drifted"


def test_migrations_produce_exactly_the_orm_schema(tmp_path):
    from app.cli import alembic_upgrade

    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    alembic_upgrade(url)
    with create_engine(url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"ORM and migrations disagree; add a migration: {diff}"


def test_registry_covers_every_blueprint_domain_and_service():
    catalog = load_catalog()
    letters = {d.id for d in catalog.domains}
    assert {chr(c) for c in range(ord("A"), ord("Y") + 1)} <= letters
    assert len(catalog.services) == 10
    for entry in catalog.domains:
        if entry.location and entry.status.value != "planned":
            assert (ROOT / entry.location).exists(), entry.location


def test_every_blueprint_namespace_exists_and_planned_ones_fail_closed(client):
    namespaces = ["datasets", "omics", "aging", "genomics", "causal", "targets", "molecules", "structures", "pharmacology", "experiments", "biomarkers",
                  "digital-twins", "quantum", "evidence", "knowledge-graph", "models", "workflows", "agents", "benchmarks", "reports", "governance", "system"]
    paths = client.get("/openapi.json").json()["paths"]
    for ns in namespaces:
        assert any(p.startswith(f"/api/v1/{ns}") for p in paths), ns
    # Every namespace whose domain is still planned answers 501 with its registry entry; built ones do not.
    from app.api.v1.planned import IMPLEMENTED
    from modules.registry import load_catalog

    planned = [d for d in load_catalog().domains if d.api_namespace and d.api_namespace not in IMPLEMENTED and d.status.value == "planned"]
    for domain in planned:
        response = client.get(f"/api/v1/{domain.api_namespace}", headers=auth("alice"))
        assert response.status_code == 501, domain.api_namespace
        body = response.json()
        assert body["error"]["code"] == "module_not_implemented" and body["error"]["details"]["status"] == "planned"
        assert client.post(f"/api/v1/{domain.api_namespace}/anything", headers=auth("alice")).status_code == 501
    for namespace in IMPLEMENTED:
        assert client.get(f"/api/v1/{namespace}", headers=auth("alice")).status_code != 501, namespace
    built = {d.api_namespace for d in load_catalog().domains if d.status.value != "planned"}
    assert {"causal", "quantum", "genomics"} <= built  # the catalog follows the code


def test_error_contract_is_structured(client):
    response = client.get("/api/v1/datasets/ds_doesnotexist", headers=auth("alice"))
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"error", "request_id"} and body["error"]["code"] == "not_found"
    assert response.headers["X-Request-ID"] == body["request_id"]
    bad = client.post("/api/v1/datasets", json={"name": "x"}, headers=auth("alice"))
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_request"
