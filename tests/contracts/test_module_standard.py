"""The module standard (master prompt, Part 6): every domain module has a manifest consistent with the registry,
a README with its status, validation and limitations, and, once implemented, configuration, schemas, tests and
an example workflow. Every registered workflow belongs to exactly one module."""
import re
from pathlib import Path

import pytest
import yaml

from genesis_x_core.module_config import load as load_config
from genesis_x_workflows.definitions import list_workflows
from modules.registry import ModuleManifest, load_catalog, load_manifests
from workflows import load_all

ROOT = Path(__file__).resolve().parents[2]
DIRS = sorted(p for p in (ROOT / "modules").glob("domain_*") if p.is_dir())
WORDS = {"partially_implemented": "partially implemented", "planned": "planned", "validated_for_scope": "validated for scope"}


def test_twenty_five_domain_folders():
    assert [int(p.name.split("_")[1]) for p in DIRS] == list(range(1, 26))


@pytest.mark.parametrize("folder", DIRS, ids=lambda p: p.name)
def test_module_follows_the_standard(folder):
    for required in ("__init__.py", "README.md", "module.yaml"):
        assert (folder / required).is_file(), f"{folder.name} lacks {required}"
    m = ModuleManifest.model_validate(yaml.safe_load((folder / "module.yaml").read_text(encoding="utf-8")))
    assert m.number == int(folder.name.split("_")[1])

    entries = [d for d in load_catalog().domains if d.number == m.number]
    assert entries and m.id in {e.id for e in entries}
    entry = next(e for e in entries if e.id == m.id)
    assert m.status == entry.status, "module.yaml and modules/catalog.yaml disagree on status"
    assert entry.location == f"modules/{folder.name}"
    assert m.api_namespace == (f"/api/v1/{entry.api_namespace}" if entry.api_namespace else None)

    readme = (folder / "README.md").read_text(encoding="utf-8")
    assert "## Status" in readme and WORDS.get(m.status.value, m.status.value) in readme.lower()
    assert "## Known limitations" in readme

    for path in m.source:
        assert (ROOT / path).exists(), path
    if m.status.value == "planned":
        assert not m.workflows and m.validation_status == "not_started"
        return
    assert m.config and isinstance(load_config(str(folder / "__init__.py")), dict)
    assert m.example and (folder / m.example).is_file()
    for heading in ("## Validation", "## Example", "## Tests"):
        assert heading in readme, f"{folder.name}/README.md lacks {heading}"
    assert m.tests, "an implemented module lists its tests"
    for path in m.tests:
        target = ROOT / path
        files = [target] if target.is_file() else list(target.rglob("test_*.py"))
        assert files and any(re.search(r"^def test_", f.read_text(encoding="utf-8"), re.M) for f in files), path
    for schema in m.schemas:
        assert (folder / schema.split(":")[0]).is_file(), schema
    for a in m.acceptance:
        if "/" in a.evidence and a.result == "passed":
            assert (ROOT / a.evidence).exists(), a.evidence


def test_every_workflow_belongs_to_exactly_one_module():
    load_all()
    owners: dict[str, list[int]] = {}
    for m in load_manifests():
        for w in m.workflows:
            owners.setdefault(w, []).append(m.number)
    registered = {w.id for w in list_workflows()}
    assert set(owners) == registered, f"unowned: {registered - set(owners)}; unknown: {set(owners) - registered}"
    assert all(len(v) == 1 for v in owners.values())
