"""API keys: generation, the ``name:role:key`` configuration format, hashing and constant-time matching."""
from __future__ import annotations

import hashlib
import hmac
import secrets

from genesis_x_core.contracts import Role

MIN_KEY_LENGTH = 24


class ConfigurationError(RuntimeError):
    """Configuration that would weaken security or cannot work; raised at startup, never silently ignored."""


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_key() -> str:
    return "gx_" + secrets.token_urlsafe(32)


def parse_api_keys(raw: str) -> dict[str, tuple[str, Role]]:
    """``name:role:key`` entries separated by commas -> {sha256(key): (name, role)}. Only hashes are kept."""
    keys: dict[str, tuple[str, Role]] = {}
    for entry in filter(None, (e.strip() for e in raw.split(","))):
        parts = entry.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise ConfigurationError("GENESIS_API_KEYS entries must look like name:role:key")
        name, role, key = parts
        if len(key) < MIN_KEY_LENGTH:
            raise ConfigurationError(f"API key for '{name}' is too short (minimum {MIN_KEY_LENGTH} characters).")
        keys[hash_key(key)] = (name, Role(role))
    return keys


def match_key(presented: str, stored: dict[str, tuple[str, Role]]) -> tuple[str, Role] | None:
    """The (name, role) for a presented key, comparing every stored hash in constant time; None if no match."""
    digest = hash_key(presented)
    found = None
    for stored_hash, principal in stored.items():
        if hmac.compare_digest(stored_hash, digest):
            found = principal
    return found
