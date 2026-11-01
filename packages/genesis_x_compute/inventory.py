"""Local compute inventory: CPUs, memory, GPUs and quantum backends, detected on this machine."""
from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import subprocess
from typing import Any


def _memory_bytes() -> int | None:
    try:
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (AttributeError, OSError, ValueError):
        return None


def _gpus() -> list[dict[str, Any]]:
    """NVIDIA GPUs via nvidia-smi, if present. Nothing is reported that was not detected."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    gpus = []
    for line in out.strip().splitlines():
        name, _, mem = line.partition(",")
        gpus.append({"name": name.strip(), "memory_mib": int(mem) if mem.strip().isdigit() else None})
    return gpus


def inventory() -> dict[str, Any]:
    gpus = _gpus()
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpus": os.cpu_count(),
        "memory_bytes": _memory_bytes(),
        "gpus": gpus,
        "backends": {
            "local_cpu": "available",
            "gpu": "available" if gpus else "unavailable: no GPU detected",
            "quantum_simulator": "available (exact statevector, Domain 09)" if importlib.util.find_spec("numpy") else "unavailable: numpy missing",
            "quantum_hardware": "unavailable: no hardware adapter or credentials configured",
            "cloud": "unavailable: no cloud backend configured",
        },
    }
