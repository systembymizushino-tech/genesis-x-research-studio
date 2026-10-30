"""Blueprint workflow templates (section 8). Planned stages are listed but not executable."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

TEMPLATE_DIR = Path(__file__).with_name("templates")


@lru_cache(maxsize=1)
def load_templates() -> list[dict[str, Any]]:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(TEMPLATE_DIR.glob("*.yaml"))]
