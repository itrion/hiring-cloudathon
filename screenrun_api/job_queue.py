from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, Optional


class JobQueue:
    def __init__(self, max_workers: int = 2):
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = threading.Lock()
        self._jobs: Dict[str, str] = {}  # run_id -> status string

    def submit(self, run_id: str, fn: Callable[[], None]) -> None:
        with self._lock:
            self._jobs[run_id] = "QUEUED"
        future = self._executor.submit(self._wrap, run_id, fn)
        future.add_done_callback(lambda f: f.exception())  # trigger exception printing if uncaught

    def _wrap(self, run_id: str, fn: Callable[[], None]):
        with self._lock:
            self._jobs[run_id] = "RUNNING"
        try:
            fn()
            with self._lock:
                self._jobs[run_id] = "FINISHED"
        except Exception:
            with self._lock:
                self._jobs[run_id] = "ERROR"
            raise

    def status(self, run_id: str) -> Optional[str]:
        with self._lock:
            return self._jobs.get(run_id)


queue = JobQueue()
