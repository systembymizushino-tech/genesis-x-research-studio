"""The documents the master prompt requires exist, and the parts generated from code are up to date."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ["MASTER_ARCHITECTURE", "IMPLEMENTATION_ROADMAP", "TECHNOLOGY_STACK", "DATA_ARCHITECTURE", "API_SPECIFICATION", "SCIENTIFIC_VALIDATION",
        "SECURITY_AND_GOVERNANCE", "RESEARCH_WORKFLOWS", "DEPLOYMENT_GUIDE", "DEVELOPMENT_GUIDE", "DOMAIN_CATALOG", "KNOWN_LIMITATIONS"]
TRACKING = ["IMPLEMENTATION_STATUS", "TASK_BACKLOG", "DECISIONS", "CHANGELOG", "TEST_REPORT", "README"]


@pytest.mark.parametrize("name", DOCS)
def test_required_document(name):
    text = (ROOT / "docs" / f"{name}.md").read_text(encoding="utf-8")
    assert text.startswith("# ") and len(text) > 800, name


@pytest.mark.parametrize("name", TRACKING)
def test_tracking_file(name):
    assert (ROOT / f"{name}.md").is_file()


def test_generated_docs_are_current():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_docs.py"), "--check"], capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
