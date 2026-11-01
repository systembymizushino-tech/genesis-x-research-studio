"""Data schemas for Domain 11. The reference graph is a SQLite file (``reference-graph.sqlite``); its record summary is validated."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

# Binary results are described by their stored summary, not their content.
RESULT_SCHEMAS: dict = {}


class ReferenceGraphSummary(BaseModel):
    model_config = ConfigDict(extra="allow")
    counts: dict[str, int]


SUMMARY_SCHEMAS = {"knowledge_reference_graph": ReferenceGraphSummary}
