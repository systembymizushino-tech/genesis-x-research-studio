"""``genesis-x`` command line: database, registry, worker, server, keys, schemas, audit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def alembic_upgrade(database_url: str, revision: str = "head") -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    if database_url.startswith("sqlite:///") and not database_url.startswith("sqlite:///:"):
        Path(database_url.removeprefix("sqlite:///")).expanduser().parent.mkdir(parents=True, exist_ok=True)
    command.upgrade(config, revision)


def _settings():
    from app.core.config import Settings

    return Settings.from_env()


def cmd_db(args: argparse.Namespace) -> int:
    settings = _settings()
    if args.action == "upgrade":
        alembic_upgrade(settings.database_url)
        print(f"Database at {settings.database_url.split('@')[-1]} is at the latest migration.")
    return 0


def cmd_registry(args: argparse.Namespace) -> int:
    from modules.registry import load_catalog, sync_to_db

    catalog = load_catalog()
    if args.action == "show":
        for entry in [*catalog.services, *catalog.domains]:
            print(f"{entry.id:28} {entry.status.value:24} {entry.name}")
        print(json.dumps(catalog.counts()))
        return 0
    from genesis_x_core.storage.db import make_engine, make_session_factory, session_scope

    factory = make_session_factory(make_engine(_settings().database_url))
    with session_scope(factory) as session:
        print(f"Synced {sync_to_db(session, catalog)} registry entries.")
    return 0


def cmd_worker(args: argparse.Namespace) -> int:
    from genesis_x_worker.main import run_worker

    return run_worker(_settings(), once=args.once, interval=args.interval)


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("app.main:get_app", factory=True, host=args.host, port=args.port, reload=args.reload)
    return 0


def cmd_keys(args: argparse.Namespace) -> int:
    from app.core.security import generate_key
    from genesis_x_core.contracts import Role

    Role(args.role)
    key = generate_key()
    print("New API key (shown once; store it in a secret manager, never in git):")
    print(f"  {key}")
    print("Add to GENESIS_API_KEYS (comma-separated):")
    print(f"  {args.name}:{args.role}:{key}")
    return 0


def cmd_schemas(args: argparse.Namespace) -> int:
    from genesis_x_core.entities import SCHEMA_EXPORTS

    out = REPO_ROOT / "schemas"
    out.mkdir(exist_ok=True)
    for name, model in SCHEMA_EXPORTS.items():
        schema = model.model_json_schema()
        schema["$id"] = f"https://genesis-x.local/schemas/{name}.schema.json"
        (out / f"{name}.schema.json").write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {len(SCHEMA_EXPORTS)} schemas to {out}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    from genesis_x_core.storage.db import make_engine, make_session_factory, session_scope
    from genesis_x_governance.audit import verify_chain

    factory = make_session_factory(make_engine(_settings().database_url))
    with session_scope(factory) as session:
        result = verify_chain(session)
    print(json.dumps(result))
    return 0 if result["valid"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="genesis-x", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    db = sub.add_parser("db", help="database migrations")
    db.add_argument("action", choices=["upgrade"])
    db.set_defaults(func=cmd_db)
    reg = sub.add_parser("registry", help="module status registry")
    reg.add_argument("action", choices=["show", "sync"])
    reg.set_defaults(func=cmd_registry)
    worker = sub.add_parser("worker", help="run the background workflow worker")
    worker.add_argument("--once", action="store_true", help="process queued runs, then exit")
    worker.add_argument("--interval", type=float, default=2.0)
    worker.set_defaults(func=cmd_worker)
    serve = sub.add_parser("serve", help="run the API server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")
    serve.set_defaults(func=cmd_serve)
    keys = sub.add_parser("keys", help="generate an API key")
    keys.add_argument("action", choices=["new"])
    keys.add_argument("--name", required=True)
    keys.add_argument("--role", required=True, choices=["researcher", "reviewer", "admin", "service", "agent"])
    keys.set_defaults(func=cmd_keys)
    schemas = sub.add_parser("schemas", help="export JSON schemas from the contracts")
    schemas.add_argument("action", choices=["export"])
    schemas.set_defaults(func=cmd_schemas)
    audit = sub.add_parser("audit", help="verify the tamper-evident audit chain")
    audit.add_argument("action", choices=["verify"])
    audit.set_defaults(func=cmd_audit)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
