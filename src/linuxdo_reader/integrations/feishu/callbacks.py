from __future__ import annotations


def parse_callback(payload: dict) -> dict | None:
    action = payload.get("action") or {}
    event = payload.get("event") or {}
    return action.get("value") or event.get("action", {}).get("value")
