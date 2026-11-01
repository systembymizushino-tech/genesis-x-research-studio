"""Base class for the schemas of workflow result files (``modules/<domain>/schemas.py``).

Required fields are the ones readers depend on; extra fields are allowed so a module can add
detail without breaking older readers. Every JSON result a workflow writes is validated against its
schema in the tests (``tests/support.run_workflow``).
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ResultSchema(BaseModel):
    model_config = ConfigDict(extra="allow")
