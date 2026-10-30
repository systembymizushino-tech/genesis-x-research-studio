"""Relational storage for metadata, jobs, evidence and audit records.

Large payloads (matrices, model weights, structures, result files) never go in
database rows: rows hold a portable URI plus a SHA-256 checksum.
"""
from genesis_x_core.storage.db import Base, create_all, make_engine, make_session_factory, session_scope

__all__ = ["Base", "create_all", "make_engine", "make_session_factory", "session_scope"]
