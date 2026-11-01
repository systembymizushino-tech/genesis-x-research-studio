"""Randomised plate layouts for 96- and 384-well plates.

Every reaction is placed by a seeded random permutation of the usable wells, so plate position cannot
line up with a group by design. Edge wells (the outer ring, most exposed to evaporation and temperature
differences) can be left out. The layout reports how each group ended up spread over the plate.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from genesis_x_core.errors import ReadinessError
from modules.domain_22_lab_automation.protocol import ROWS

FORMATS = {"96": (8, 12), "384": (16, 24)}


def plate_wells(plate_format: str) -> list[str]:
    rows, cols = FORMATS[plate_format]
    return [f"{ROWS[r]}{c}" for r in range(rows) for c in range(1, cols + 1)]


def is_edge(well: str, plate_format: str) -> bool:
    rows, cols = FORMATS[plate_format]
    r, c = ROWS.index(well[0]), int(well[1:])
    return r in (0, rows - 1) or c in (1, cols)


def usable_wells(plate_format: str, *, avoid_edges: bool) -> list[str]:
    return [w for w in plate_wells(plate_format) if not (avoid_edges and is_edge(w, plate_format))]


def randomise(reactions: list[dict[str, Any]], plate_format: str, *, avoid_edges: bool, seed: int) -> dict[str, Any]:
    """Place each reaction in a random usable well. Refuses, with counts, when the plate is too small."""
    if plate_format not in FORMATS:
        raise ReadinessError(f"Unknown plate format '{plate_format}'; use 96 or 384.")
    usable = usable_wells(plate_format, avoid_edges=avoid_edges)
    if len(reactions) > len(usable):
        alternatives = []
        if avoid_edges and len(reactions) <= len(plate_wells(plate_format)):
            alternatives.append("allow edge wells")
        if plate_format == "96" and len(reactions) <= len(usable_wells("384", avoid_edges=avoid_edges)):
            alternatives.append("use a 384-well plate")
        raise ReadinessError(
            f"{len(reactions)} reactions do not fit: a {plate_format}-well plate has {len(usable)} usable wells"
            f"{' without its edge wells' if avoid_edges else ''}." + (f" Options: {'; '.join(alternatives)}." if alternatives else " Split the run across plates."),
            details={"reactions": len(reactions), "usable_wells": len(usable), "plate_format": plate_format, "avoid_edges": avoid_edges},
        )
    order = np.random.default_rng(int(seed)).permutation(len(usable))
    placed = [{**rx, "well": usable[int(i)]} for rx, i in zip(reactions, order, strict=False)]
    return {"plate_format": plate_format, "avoid_edges": avoid_edges, "seed": int(seed), "usable_wells": len(usable),
            "used_wells": len(placed), "wells": placed, "balance": balance(placed, plate_format)}


def balance(placed: list[dict[str, Any]], plate_format: str) -> list[dict[str, Any]]:
    """Where each group's sample wells sit: mean row and column, and how many are on the edge.

    Descriptive: randomisation removes systematic confounding in expectation, not in every draw.
    """
    rows, cols = FORMATS[plate_format]
    by_group: dict[str, list[str]] = defaultdict(list)
    for w in placed:
        if w.get("role") == "sample" and w.get("group"):
            by_group[str(w["group"])].append(w["well"])
    out = []
    for group, wells in sorted(by_group.items()):
        r = np.asarray([ROWS.index(w[0]) for w in wells], dtype=float)
        c = np.asarray([int(w[1:]) - 1 for w in wells], dtype=float)
        out.append({"group": group, "wells": len(wells), "mean_row_fraction": float(r.mean() / max(rows - 1, 1)),
                    "mean_column_fraction": float(c.mean() / max(cols - 1, 1)), "edge_wells": sum(is_edge(w, plate_format) for w in wells)})
    return out
