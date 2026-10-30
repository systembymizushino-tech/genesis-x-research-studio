"""Runtime configuration from environment variables (see configs/*/.env.example)."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from genesis_x_core.contracts import Role


class ConfigurationError(RuntimeError):
    pass


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def parse_api_keys(raw: str) -> dict[str, tuple[str, Role]]:
    """``name:role:key`` entries separated by commas -> {sha256(key): (name, role)}."""
    keys: dict[str, tuple[str, Role]] = {}
    for entry in filter(None, (e.strip() for e in raw.split(","))):
        parts = entry.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise ConfigurationError("GENESIS_API_KEYS entries must look like name:role:key")
        name, role, key = parts
        if len(key) < 24:
            raise ConfigurationError(f"API key for '{name}' is too short (minimum 24 characters).")
        keys[hash_key(key)] = (name, Role(role))
    return keys


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    database_url: str = "sqlite:///var/genesis_x.db"
    auth_mode: str = "api_key"
    api_keys: dict[str, tuple[str, Role]] = field(default_factory=dict)
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    inline_worker: bool = False
    auto_migrate: bool = True
    data_roots: tuple[Path, ...] = ()
    artifacts_root: Path = Path("var/artifacts")

    @classmethod
    def from_env(cls) -> Settings:
        environment = os.getenv("GENESIS_ENV", "development")
        auth_mode = os.getenv("GENESIS_AUTH_MODE", "api_key")
        if auth_mode not in {"api_key", "dev"}:
            raise ConfigurationError("GENESIS_AUTH_MODE must be 'api_key' or 'dev'.")
        if auth_mode == "dev" and environment != "development":
            raise ConfigurationError("GENESIS_AUTH_MODE=dev is only allowed when GENESIS_ENV=development.")
        data_roots = tuple(Path(p).expanduser().resolve() for p in filter(None, os.getenv("GENESIS_DATA_ROOT", "").split(os.pathsep)))
        return cls(
            environment=environment,
            database_url=os.getenv("GENESIS_DATABASE_URL", "sqlite:///var/genesis_x.db"),
            auth_mode=auth_mode,
            api_keys=parse_api_keys(os.getenv("GENESIS_API_KEYS", "")),
            cors_origins=tuple(filter(None, os.getenv("GENESIS_CORS_ORIGINS", "http://localhost:3000").split(","))),
            inline_worker=_bool("GENESIS_INLINE_WORKER", False),
            auto_migrate=_bool("GENESIS_AUTO_MIGRATE", environment == "development"),
            data_roots=data_roots,
            artifacts_root=Path(os.getenv("GENESIS_ARTIFACTS_ROOT", "var/artifacts")).expanduser().resolve(),
        )

    def path_allowed(self, path: Path, *, kind: str) -> bool:
        """Server-side paths may only be registered from configured roots (dev: anywhere)."""
        roots = self.data_roots if kind == "data" else (self.artifacts_root,)
        resolved = path.expanduser().resolve()
        if not roots or (kind == "data" and not self.data_roots):
            return self.environment == "development"
        return any(resolved == r or r in resolved.parents for r in roots)
