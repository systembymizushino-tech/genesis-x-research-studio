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
    from genesis_x_security.keys import generate_key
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


def _size_text(f: dict) -> str:
    if "bytes" not in f:
        return ""
    size = f["bytes"]
    if size is None:
        return " (size not reported by the server)"
    return f" ({size / 1e6:,.1f} MB)" if size >= 1e6 else f" ({size / 1e3:,.1f} KB)"


def cmd_data(args: argparse.Namespace) -> int:
    import os

    from genesis_x_data.acquisition import fetch_dataset, load_manifest, register_downloads

    manifest = load_manifest()
    selected = manifest.select(tier=args.tier, only=args.only.split(",") if args.only else None)
    if args.action == "list":
        for d in selected:
            print(f"{d.id:28} tier {d.tier}  {d.access:12} {d.method:8} {d.license[:28]:28} {d.title}")
        return 0
    from genesis_x_core.paths import anchored, root

    dest = anchored(args.dest) if args.dest else root("data")
    dest.mkdir(parents=True, exist_ok=True)
    print(f"Manifest {manifest.manifest_version}; destination {dest}; {len(selected)} sources" + (" (dry run)" if args.dry_run else ""))
    results = []
    for spec in selected:
        print(f"- {spec.id} [{spec.access}, {spec.method}, {spec.license}]")
        result = fetch_dataset(spec, dest, dry_run=args.dry_run, force=args.force)
        results.append(result)
        if result.message:
            print(f"  {result.status}: {result.message}")
        for f in result.files:
            label = "keep" if f.get("exists") or f.get("found_on_disk") else result.status
            print(f"  {label}: {f['path']}{_size_text(f)}" + (f" sha256 {f['sha256'][:12]}..." if f.get("sha256") else "")
                  + (f" ({f['note']})" if f.get("note") else ""))
            census = f.get("census")
            if census:
                print(f"  census: {census['observed']}; {census['collection_filter']}")
                if census["expectation_mismatches"]:
                    print(f"  WARNING expectation mismatch: {census['expectation_mismatches']}")
    counts = {}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
    print("Summary:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if args.dry_run:
        to_get = [f for r in results if r.status == "planned" for f in r.files if not f.get("exists")]
        sized = [f["bytes"] for f in to_get if f.get("bytes")]
        unsized = len(to_get) - len(sized)
        print(f"To download: {sum(sized) / 1e9:,.2f} GB in {len(sized)} files" + (f", plus {unsized} of unreported size (Census queries included)" if unsized else ""))
    if args.register and not args.dry_run:
        done = register_downloads(dest, [r.dataset_id for r in results if r.status in ("downloaded", "present")], database_url=_settings().database_url)
        print(f"Registered {len(done)} datasets in the platform registry.")
    return 1 if counts.get("failed") else 0


def cmd_run(args: argparse.Namespace) -> int:
    """Submit a workflow on a registered dataset and execute it in this process."""
    import getpass

    from sqlalchemy import select

    from genesis_x_core.contracts import Role
    from genesis_x_core.storage.db import make_engine, make_session_factory, session_scope
    from genesis_x_core.storage.orm import Dataset, DatasetVersion
    from genesis_x_governance.permissions import Principal
    from genesis_x_workflows.engine import get_run, run_pending, submit
    from workflows import load_all

    load_all()
    settings = _settings()
    alembic_upgrade(settings.database_url)
    factory = make_session_factory(make_engine(settings.database_url))
    principal = Principal(args.as_user or getpass.getuser(), Role.RESEARCHER)
    params = {}
    for item in args.param or []:
        key, _, value = item.partition("=")
        params[key] = int(value) if value.lstrip("-").isdigit() else value
    with session_scope(factory) as session:
        inputs = {}
        if args.dataset:
            dataset = session.execute(select(Dataset).where(Dataset.name == args.dataset)).scalar_one_or_none()
            if dataset is None:
                print(f"No registered dataset named '{args.dataset}'. Run: genesis-x data fetch --only {args.dataset} --register")
                return 2
            versions = session.execute(select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id).order_by(DatasetVersion.created_at.desc())).scalars().all()
            if args.version:
                chosen = [v for v in versions if v.version == args.version or v.id == args.version] or [v for v in versions if args.version in str(v.uri)]
                if len(chosen) != 1:
                    print(f"'{args.version}' matches {len(chosen)} versions of {args.dataset}; versions: " + ", ".join(f"{v.version} ({v.uri})" for v in versions))
                    return 2
                version = chosen[0]
            else:
                version = versions[0]
            inputs["dataset_version_id"] = version.id
        run = submit(session, principal, args.workflow_id, inputs=inputs, parameters=params, dataset_permitted_uses=[dataset.permitted_uses] if args.dataset else [])
        run_id = run.id
    print(f"Submitted {args.workflow_id} as {run_id}; executing locally...")
    run_pending(factory)
    with session_scope(factory) as session:
        run = get_run(session, run_id)
        print(json.dumps({"run_id": run.id, "state": run.state, "error": run.error, "final": run.outputs.get("final")}, indent=2, default=str))
        return 0 if run.state == "succeeded" else 1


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
    run = sub.add_parser("run", help="submit a workflow and execute it locally")
    run.add_argument("workflow_id")
    run.add_argument("--dataset", help="registered dataset name; its newest version is the input")
    run.add_argument("--version", help="with --dataset: a version label, id or part of its file path (for example bone_marrow); default the newest")
    run.add_argument("--param", action="append", help="workflow parameter key=value (repeatable)")
    run.add_argument("--as-user", help="principal name recorded in provenance (default: OS user)")
    run.set_defaults(func=cmd_run)
    data = sub.add_parser("data", help="list or download datasets from datasets/manifest.yaml")
    data.add_argument("action", choices=["list", "fetch"])
    data.add_argument("--tier", type=int, default=None, help="include tiers up to this number (default: all for list, required for fetch unless --only)")
    data.add_argument("--only", help="comma-separated dataset ids")
    data.add_argument("--dest", help="data root (default: GENESIS_DATA_ROOT or var/data)")
    data.add_argument("--dry-run", action="store_true", help="resolve sources and report sizes without downloading")
    data.add_argument("--force", action="store_true", help="download again even if present")
    data.add_argument("--register", action="store_true", help="register downloaded files as dataset versions")
    data.set_defaults(func=cmd_data)
    args = parser.parse_args(argv)
    if args.command == "data" and args.action == "fetch" and args.tier is None and not args.only:
        parser.error("data fetch needs --tier N or --only id[,id]")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
