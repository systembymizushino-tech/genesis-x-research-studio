#!/usr/bin/env python
"""Regenerate the parts of docs/ that come from the code, so they cannot drift from it.

Writes docs/DOMAIN_CATALOG.md, docs/KNOWN_LIMITATIONS.md and IMPLEMENTATION_STATUS.md, and fills the <!-- generated:... --> blocks
in API_SPECIFICATION.md (namespaces, routes), SECURITY_AND_GOVERNANCE.md (permission matrix),
SCIENTIFIC_VALIDATION.md (validation by domain) and RESEARCH_WORKFLOWS.md (registered workflows).

    python scripts/generate_docs.py           # write
    python scripts/generate_docs.py --check   # exit 1 if any generated part is out of date (used by the tests)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT / "packages", ROOT, ROOT / "apps" / "api", ROOT / "apps" / "worker"):
    sys.path.insert(0, str(extra))

import yaml  # noqa: E402

DOCS = ROOT / "docs"
STATUS = {"partially_implemented": "partially implemented", "planned": "planned"}
VALID = {"not_started": "not started", "software_tested": "software tested", "evaluated_exploratory": "evaluated on real data, exploratory",
         "validated_for_scope": "validated for its stated scope"}


def _manifests():
    from modules.registry import load_manifests

    return load_manifests()


def _folder(number: int) -> str:
    return next(p.name for p in (ROOT / "modules").glob(f"domain_{number:02d}_*"))


def domain_catalog() -> str:
    lines = ["# Domain catalog", "", "The 25 domains of the master build prompt, generated from each module's `module.yaml` by `scripts/generate_docs.py`.",
             "Per-domain detail is in `modules/<domain>/README.md`; the live registry is `GET /api/v1/system/modules`.", "",
             "| # | Domain | Additional module | Status | Validation | API | Dashboard |", "|---|---|---|---|---|---|---|"]
    ms = _manifests()
    for m in ms:
        lines.append(f"| {m.number:02d} | [{m.name}](../modules/{_folder(m.number)}/README.md) | {m.additional_module or '—'} | {STATUS[m.status.value]} | {VALID[m.validation_status]} | "
                     f"{('`' + m.api_namespace + '`') if m.api_namespace else '—'} | {('`' + m.dashboard + '`') if m.dashboard else '—'} |")
    lines += ["", "## What each implemented domain does today", ""]
    for m in ms:
        if m.status.value == "planned":
            continue
        lines += [f"### {m.number:02d} {m.name}", ""] + [f"- {i}" for i in m.implemented] + ["", "Gaps: " + "; ".join(m.gaps) + ".", ""]
    planned = [m for m in ms if m.status.value == "planned"]
    lines += ["## Planned domains and what they wait for", "", "| # | Domain | Waiting for |", "|---|---|---|"]
    for m in planned:
        waits = "; ".join(f"{d.name} ({d.status.replace('_', ' ')})" for d in m.dependencies) or "nothing external"
        lines.append(f"| {m.number:02d} | {m.name} | {waits} |")
    lines += ["", "## Starting a planned domain", "",
              "1. Read its capability list in the master build prompt and meet `docs/architecture/DEFINITION_OF_DONE.md`, building on the shared packages.",
              "2. Add its code, `schemas.py`, `config.yaml`, `tests/` and `examples/example_workflow.py` in its folder; register its workflows in `workflows/__init__.py` and give each a spec under `workflows/<category>/`.",
              "3. Add its router in `apps/api/app/main.py` and its namespace to `IMPLEMENTED` in `apps/api/app/api/v1/planned.py`.",
              "4. Update `module.yaml` and `modules/catalog.yaml` together (the tests require them to agree), then run `python scripts/generate_docs.py`.", ""]
    return "\n".join(lines)


def implementation_status() -> str:
    from app.api.v1.planned import IMPLEMENTED

    ms = _manifests()
    done = [m for m in ms if m.status.value != "planned"]
    lines = ["# Implementation status", "",
             "Generated from each module's `module.yaml` by `scripts/generate_docs.py` (master prompt, Part 15). "
             "Test results are in `TEST_REPORT.md`, the queue in `TASK_BACKLOG.md`, decisions in `DECISIONS.md`.", "",
             f"**{len(done)} of 25 domains are partially implemented; {25 - len(done)} are planned. None is complete.** "
             "A domain is never marked complete because its folder exists: its manifest lists what is implemented, what is missing and how it was validated.", "",
             "Key: ✓ done for the implemented slice; partial; — not started.", "",
             "| # | Domain | Architecture | Schemas | Backend | Models / integrations | API | Frontend | Tests | Scientific validation | Documentation |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in ms:
        planned = m.status.value == "planned"
        ns = (m.api_namespace or "").removeprefix("/api/v1/")
        cells = [
            "✓",
            "✓" if m.schemas else ("partial" if not planned else "—"),
            "—" if planned else "partial",
            "—" if planned else ("partial" if m.gaps else "✓"),
            "✓" if ns in IMPLEMENTED else "— (501)",
            f"✓ `{m.dashboard}`" if m.dashboard else "—",
            "✓" if m.tests else "—",
            VALID[m.validation_status],
            "✓" if not planned else "stub",
        ]
        lines.append(f"| {m.number:02d} | {m.name} | " + " | ".join(cells) + " |")
    lines += ["", "## Remaining dependencies", "", "| # | Domain | Waiting for |", "|---|---|---|"]
    for m in ms:
        waits = [f"{d.name} ({d.status.replace('_', ' ')})" for d in [*m.datasets, *m.dependencies] if d.status in {"missing", "not_configured", "unavailable"}]
        if waits:
            lines.append(f"| {m.number:02d} | {m.name} | {'; '.join(waits)} |")
    lines += ["", "## Known limitations", "", "Per domain in `docs/KNOWN_LIMITATIONS.md` and each module's README.", "",
              "## Shared packages", "", "All 15 packages of the master prompt (Part 4) exist under `packages/`: " + ", ".join(
                  f"`{p.name}`" for p in sorted((ROOT / "packages").glob("genesis_x_*"))) + ". `genesis_x_agents` states that it is planned and fails clearly when called.", ""]
    return "\n".join(lines)


def known_limitations() -> str:
    lines = ["# Known limitations", "", "Generated from each module's `module.yaml` by `scripts/generate_docs.py`, after the platform-wide limits.", "",
             "## Platform", "",
             "- One workstation: SQLite, a local worker, local CPUs. No GPU, cloud or quantum-hardware backend is configured.",
             "- Most scientific results rest on one cohort (TMS liver Smart-seq2, 9 donors). No independent cohort is registered, so nothing is replicated.",
             "- No laboratory is connected: experiment rankings are plans, and no experimental observation exists.",
             "- The hosted Vercel copy is a read-only snapshot; actions work only against a running API.",
             "- The dashboard has no frontend component tests; it is checked by build, type checks and screenshots.",
             "- 13 of 25 domains are not started; their API namespaces answer 501.", ""]
    for m in _manifests():
        lines += [f"## {m.number:02d} {m.name} ({STATUS[m.status.value]})", ""] + [f"- {x}" for x in m.known_limitations] + [""]
    return "\n".join(lines)


def namespaces() -> str:
    from app.api.v1.planned import IMPLEMENTED
    from modules.registry import load_catalog

    rows = ["| Namespace | Domain | State |", "|---|---|---|", "| `/system` | 24 | implemented |", "| `/datasets` | 01 | implemented |", "| `/models` | 21 | implemented |",
            "| `/evidence` | shared service | implemented |", "| `/workflows` | 21 | implemented |", "| `/governance` | 20 | implemented |", "| `/reports` | 19 | implemented |"]
    seen = {"system", "datasets", "models", "evidence", "workflows", "governance", "reports"}
    for d in sorted(load_catalog().domains, key=lambda d: d.number):
        if d.api_namespace and d.api_namespace not in seen:
            seen.add(d.api_namespace)
            rows.append(f"| `/{d.api_namespace}` | {d.number:02d} | {'implemented' if d.api_namespace in IMPLEMENTED else 'planned: answers 501 module_not_implemented'} |")
    rows.append("| `/omics` | 01 | planned: answers 501 module_not_implemented |")
    return "\n".join(rows)


def routes() -> str:
    import tempfile

    from app.core.config import Settings
    from app.main import create_app

    with tempfile.TemporaryDirectory() as tmp:  # the app needs a database to start; a throwaway one is enough to list routes
        app = create_app(Settings(environment="test", database_url=f"sqlite:///{tmp}/routes.db", auth_mode="dev", auto_migrate=False), create_schema=True)
        spec = app.openapi()  # the documented routes, independent of how the routers are nested
    rows = ["| Method | Path | Purpose |", "|---|---|---|"]
    for path, ops in sorted(spec["paths"].items()):
        for method, op in sorted(ops.items()):
            if "planned" in op.get("tags", []):
                continue
            doc = (op.get("description") or op.get("summary") or "").strip().splitlines()[0].rstrip(".")
            rows.append(f"| {method.upper()} | `{path}` | {doc} |")
    return "\n".join(rows)


def permissions() -> str:
    from genesis_x_governance.permissions import PERMISSIONS

    roles = ["researcher", "reviewer", "admin", "service", "agent"]
    rows = ["| Action | " + " | ".join(roles) + " |", "|---|" + "---|" * len(roles)]
    for action, allowed in sorted(PERMISSIONS.items()):
        names = {str(r.value) if hasattr(r, "value") else str(r) for r in allowed}
        rows.append(f"| `{action}` | " + " | ".join("yes" if r in names else "—" for r in roles) + " |")
    return "\n".join(rows)


def validation() -> str:
    rows = ["| # | Domain | Validation | Acceptance criteria passed | Not yet evaluated |", "|---|---|---|---|---|"]
    for m in _manifests():
        if m.status.value == "planned":
            continue
        passed = sum(a.result == "passed" for a in m.acceptance)
        pending = "; ".join(a.criterion for a in m.acceptance if a.result == "not_evaluated") or "—"
        rows.append(f"| {m.number:02d} | {m.name} | {VALID[m.validation_status]} | {passed} of {len(m.acceptance)} | {pending} |")
    return "\n".join(rows)


def workflows() -> str:
    specs = [(yaml.safe_load(p.read_text(encoding="utf-8")), p) for p in (ROOT / "workflows").glob("*/*.yaml") if p.parent.name != "templates"]
    rows = ["| Workflow | Module | Inputs | Spec |", "|---|---|---|---|"]
    for s, p in sorted(specs, key=lambda x: x[0]["id"]):
        rows.append(f"| `{s['id']}` | `{s['module']}` | {', '.join(s['inputs']) or 'none'} | `{p.relative_to(ROOT).as_posix()}` |")
    return "\n".join(rows)


BLOCKS = {"API_SPECIFICATION.md": {"namespaces": namespaces, "routes": routes}, "SECURITY_AND_GOVERNANCE.md": {"permissions": permissions},
          "SCIENTIFIC_VALIDATION.md": {"validation": validation}, "RESEARCH_WORKFLOWS.md": {"workflows": workflows}}
FILES = {"DOMAIN_CATALOG.md": domain_catalog, "KNOWN_LIMITATIONS.md": known_limitations, "../IMPLEMENTATION_STATUS.md": implementation_status}


def render() -> dict[Path, str]:
    out = {(DOCS / name).resolve(): fn().rstrip() + "\n" for name, fn in FILES.items()}
    for name, blocks in BLOCKS.items():
        text = (DOCS / name).read_text(encoding="utf-8")
        for key, fn in blocks.items():
            text = re.sub(rf"<!-- generated:{key} -->.*?<!-- /generated -->", lambda _m, k=key, f=fn: f"<!-- generated:{k} -->\n{f()}\n<!-- /generated -->", text, flags=re.S)
        out[DOCS / name] = text
    return out


def main(argv: list[str]) -> int:
    rendered = render()
    stale = [p for p, text in rendered.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
    if "--check" in argv:
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)} (run python scripts/generate_docs.py)")
        return 1 if stale else 0
    for p in stale:
        p.write_text(rendered[p], encoding="utf-8")
        print(f"wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
