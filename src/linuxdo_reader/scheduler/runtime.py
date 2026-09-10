from __future__ import annotations

import threading
import time
from collections.abc import Callable


def schedule(interval_seconds: int, job: Callable[[], None], stop_flag: threading.Event) -> None:
    while not stop_flag.is_set():
        job()
        stop_flag.wait(interval_seconds)
