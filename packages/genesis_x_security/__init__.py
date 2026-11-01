"""Security primitives shared by the API, the worker and the CLI: API-key handling and secret-safe comparison.

Role-based access, approvals and the audit chain are governance (``genesis_x_governance``). This package holds
the mechanics that keep secrets secret: keys are stored only as SHA-256 hashes and compared in constant time.
"""
from genesis_x_security.keys import ConfigurationError, generate_key, hash_key, match_key, parse_api_keys  # noqa: F401
