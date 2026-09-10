from __future__ import annotations


def backoff_delay(attempt: int) -> int:
    return min(60, 2 ** max(0, attempt - 1))

