"""Every implemented module's example workflow runs, in a sandbox, without touching real data."""
import runpy

import pytest

from modules.registry import MODULES_DIR, load_manifests

EXAMPLES = [(m.number, MODULES_DIR / next(p.name for p in MODULES_DIR.glob(f"domain_{m.number:02d}_*")) / m.example) for m in load_manifests() if m.example]


@pytest.mark.parametrize("number,path", EXAMPLES, ids=[f"domain_{n:02d}" for n, _ in EXAMPLES])
def test_example_runs(number, path, roots, capsys):
    result = runpy.run_path(str(path), run_name="example")["main"]()
    assert result is not None
    assert capsys.readouterr().out.strip(), "an example says what it found"
