"""Stable, typed, time-sortable identifiers.

An identifier is ``<prefix>_<25 base-36 chars>``. The high bits are the creation
time in milliseconds, so identifiers of one kind sort by creation time; the low
80 bits are random. The prefix names the entity kind, so an ID can never be
silently passed where another kind is expected.
"""
from __future__ import annotations

import os
import re
import time

PREFIXES: dict[str, str] = {
    "project": "prj",
    "dataset": "ds",
    "dataset_version": "dsv",
    "sample": "smp",
    "claim": "clm",
    "evidence_source": "src",
    "evidence_link": "evl",
    "target": "tgt",
    "target_evidence": "tev",
    "compound": "cmp",
    "compound_target": "cpt",
    "experiment": "exp",
    "observation": "obs",
    "model": "mdl",
    "model_version": "mdv",
    "model_evaluation": "mev",
    "workflow_run": "run",
    "step_run": "stp",
    "result": "res",
    "review": "rev",
    "approval": "apr",
    "audit_event": "aud",
    "edge": "edg",
    "request": "req",
    "identifier_mapping": "map",
}
KIND_BY_PREFIX = {v: k for k, v in PREFIXES.items()}

_BODY_LEN = 25
_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
_ID_RE = re.compile(r"^(?P<prefix>[a-z]{2,4})_(?P<body>[0-9a-z]{25})$")


def _base36(value: int) -> str:
    if value == 0:
        return "0"
    digits = []
    while value:
        value, rem = divmod(value, 36)
        digits.append(_ALPHABET[rem])
    return "".join(reversed(digits))


def new_id(kind: str) -> str:
    """Return a new identifier for an entity kind listed in ``PREFIXES``."""
    try:
        prefix = PREFIXES[kind]
    except KeyError as exc:
        raise ValueError(f"Unknown identifier kind: {kind!r}") from exc
    millis = int(time.time() * 1000)
    value = (millis << 80) | int.from_bytes(os.urandom(10), "big")
    return f"{prefix}_{_base36(value).rjust(_BODY_LEN, '0')}"


def kind_of(identifier: str) -> str:
    """Return the entity kind of an identifier, or raise ``ValueError``."""
    match = _ID_RE.match(identifier or "")
    if not match or match.group("prefix") not in KIND_BY_PREFIX:
        raise ValueError(f"Not a GENESIS-X identifier: {identifier!r}")
    return KIND_BY_PREFIX[match.group("prefix")]


def is_id(identifier: str, kind: str | None = None) -> bool:
    try:
        actual = kind_of(identifier)
    except ValueError:
        return False
    return kind is None or actual == kind
