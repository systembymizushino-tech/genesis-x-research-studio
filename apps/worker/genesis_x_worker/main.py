"""Worker loop. Compute-heavy work runs here, never inside HTTP requests."""
from __future__ import annotations

import logging
import signal
import time

from genesis_x_core.storage.db import make_engine, make_session_factory
from genesis_x_workflows.engine import run_pending
from workflows import load_all

log = logging.getLogger("genesis_x.worker")


def run_worker(settings, *, once: bool = False, interval: float = 2.0) -> int:
    load_all()
    factory = make_session_factory(make_engine(settings.database_url))
    stopping = {"flag": False}

    def _stop(*_):
        stopping["flag"] = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    print("GENESIS-X worker started" + (" (single pass)" if once else f"; polling every {interval}s, Ctrl+C to stop"))
    while not stopping["flag"]:
        for run_id, state in run_pending(factory):
            print(f"run {run_id}: {state}")
        if once:
            break
        time.sleep(interval)
    return 0
