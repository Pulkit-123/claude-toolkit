"""In-memory trigger tracking for a single MCP server session.

Two independent mechanisms:
- repeat counters: same error/edit signature seen N times -> circuit-breaker trigger
- decision batch: small planning decisions accumulate and flush together
"""

REPEAT_THRESHOLDS = {"error": 3, "edit": 3}
DECISION_BATCH_SIZE = 5

_repeat_counts: dict[tuple[str, str], dict] = {}
_decision_batch: list[str] = []


def record_event(event_type: str, signature: str, context: str) -> dict:
    if event_type not in REPEAT_THRESHOLDS:
        raise ValueError(f"unknown event_type: {event_type}")

    key = (event_type, signature)
    entry = _repeat_counts.setdefault(key, {"count": 0, "contexts": []})
    entry["count"] += 1
    entry["contexts"].append(context)

    threshold = REPEAT_THRESHOLDS[event_type]
    triggered = entry["count"] >= threshold
    return {
        "count": entry["count"],
        "threshold": threshold,
        "triggered": triggered,
        "contexts": list(entry["contexts"]),
    }


def reset_event(event_type: str | None = None, signature: str | None = None) -> None:
    if event_type is None and signature is None:
        _repeat_counts.clear()
        return
    for key in [k for k in _repeat_counts if (event_type is None or k[0] == event_type)
                and (signature is None or k[1] == signature)]:
        del _repeat_counts[key]


def record_decision(context: str) -> dict:
    _decision_batch.append(context)
    return {
        "batch_size": len(_decision_batch),
        "threshold": DECISION_BATCH_SIZE,
        "ready_to_flush": len(_decision_batch) >= DECISION_BATCH_SIZE,
    }


def flush_decisions() -> list[str]:
    items = list(_decision_batch)
    _decision_batch.clear()
    return items


def pending_decision_count() -> int:
    return len(_decision_batch)
