"""Holds pending-concerns queues from critique_plan runs, keyed by plan_id so
starting a new review never silently discards an unfinished one -- each
review gets its own slot, and continue_plan_review must name which one it's
continuing.
"""
import uuid

BATCH_SIZE = 5
_MAX_STORED_PLANS = 5  # bounded so this can't grow forever across a long session

_plans: dict[str, dict] = {}
_insertion_order: list[str] = []

_SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


def start(plan_summary: str, concerns: list[tuple[str, str]]) -> str:
    ranked = sorted(concerns, key=lambda c: _SEVERITY_ORDER.get(c[0], 3))

    plan_id = uuid.uuid4().hex[:8]
    _plans[plan_id] = {"plan_summary": plan_summary, "concerns": ranked}
    _insertion_order.append(plan_id)
    while len(_insertion_order) > _MAX_STORED_PLANS:
        oldest = _insertion_order.pop(0)
        _plans.pop(oldest, None)

    return plan_id


def next_batch(plan_id: str, n: int = BATCH_SIZE) -> list[tuple[str, str]] | None:
    """Returns None if plan_id is unknown/expired, else the next batch (which
    may be empty if everything's already been covered)."""
    plan = _plans.get(plan_id)
    if plan is None:
        return None
    batch = plan["concerns"][:n]
    plan["concerns"] = plan["concerns"][n:]
    return batch


def pending_count(plan_id: str) -> int:
    plan = _plans.get(plan_id)
    return len(plan["concerns"]) if plan else 0


def pending_high_count(plan_id: str) -> int:
    plan = _plans.get(plan_id)
    if not plan:
        return 0
    return sum(1 for severity, _ in plan["concerns"] if severity == "HIGH")


def get_plan_summary(plan_id: str) -> str | None:
    plan = _plans.get(plan_id)
    return plan["plan_summary"] if plan else None
