"""Compute: what this machine can run, measured rather than assumed.

The Compute Broker (Domain 21) will schedule work across backends; today the platform runs workflows on
local CPUs through the workflow engine and worker, and ``inventory`` reports the resources that exist.
GPU and quantum-hardware backends are reported as unavailable unless they are actually detected.
"""
from genesis_x_compute.inventory import inventory  # noqa: F401
