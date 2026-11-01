"""GENESIS-X core: identifiers, contracts, errors, entity schemas, storage and path anchoring.

Every other package depends on this one; it depends on nothing in the platform. Provenance
helpers live in ``genesis_x_provenance``.
"""
from genesis_x_core import aliases as _aliases

_aliases.install()

__version__ = "0.2.0"
