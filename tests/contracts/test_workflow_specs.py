"""Every registered workflow is documented (master prompt, Part 11): a spec under workflows/<category>/ whose inputs,
parameters, steps and owning module match the code, and whose JSON outputs name a schema that exists."""
from pathlib import Path

import yaml

from genesis_x_workflows.definitions import list_workflows
from modules.registry import load_manifests, result_schemas
from workflows import load_all

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ("inputs", "parameters", "outputs", "dependencies", "validation_requirements", "failure_handling", "provenance")


def _specs() -> dict[str, dict]:
    files = [p for p in (ROOT / "workflows").glob("*/*.yaml") if p.parent.name != "templates"]  # templates/ holds the blueprint templates
    return {s["id"]: s | {"_file": p} for p in files for s in [yaml.safe_load(p.read_text(encoding="utf-8"))]}


def test_every_workflow_has_a_matching_spec():
    load_all()
    specs = _specs()
    owners = {w: f"modules/{next(p.name for p in (ROOT / 'modules').glob(f'domain_{m.number:02d}_*'))}" for m in load_manifests() for w in m.workflows}
    schemas = result_schemas()
    for w in list_workflows():
        assert w.id in specs, f"{w.id} has no spec under workflows/"
        s = specs[w.id]
        assert all(s.get(k) is not None for k in REQUIRED), f"{s['_file']} lacks a required section"
        assert set(s["inputs"]) == set(w.required_inputs), w.id
        assert sorted(s["parameters"]["names"]) == sorted(w.default_parameters), w.id
        assert s["steps"] == [st.id for st in w.steps], w.id
        assert s["module"] == owners[w.id], w.id
        for out in s["outputs"]:
            if "schema" in out:
                assert out["result_type"] in schemas, out
    assert set(specs) == {w.id for w in list_workflows()}, "a spec describes a workflow that is not registered"


def test_every_category_folder_has_a_readme():
    for folder in (ROOT / "workflows").iterdir():
        if folder.is_dir() and folder.name not in {"templates", "__pycache__"}:
            assert (folder / "README.md").is_file(), folder.name
