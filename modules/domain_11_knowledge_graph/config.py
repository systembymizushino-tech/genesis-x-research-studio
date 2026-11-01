"""This module's configuration, from ``config.yaml`` next to this file."""
from genesis_x_core.module_config import load, workflow_defaults


def defaults(workflow_id: str) -> dict:
    return workflow_defaults(__file__, workflow_id)


def settings() -> dict:
    return load(__file__)
