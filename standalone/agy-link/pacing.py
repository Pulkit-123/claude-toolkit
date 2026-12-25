"""How much to delegate, from both allowances and their reset times. Pure logic, no I/O.

A "window" is (percent_left, hours_until_reset). Pace = share of allowance left divided by
share of the window still to run: above 1 means spare, below 1 means running short.
"""
from datetime import UTC, datetime

WEEK, FIVE = 168.0, 5.0
EMPTY = 5          # percent: Antigravity unusable below this
CLAUDE_LOW = 25    # percent: protect Claude below this
AGY_LOW = 20       # percent weekly: conserve Antigravity below this, if reset is far
EXPIRING = 48      # hours: unused Antigravity weekly allowance is about to be lost
EXPIRING_LEFT = 30

MEANING = {
    "ALL": "delegate every task except planning/decisions, browser/connector work and small fixes",
    "SIZEABLE": "delegate features, scripts, many-file edits, tests and long drafts",
    "LARGE": "delegate only large tasks (about 15 or more tool calls)",
    "NONE": "do not delegate; tell the user the reset time and let them choose to wait or do it here",
}


def hours_until(iso, default, now=None):
    if not iso:
        return default
    now = now or datetime.now(UTC)
    then = datetime.fromisoformat(iso)
    return max((then - now).total_seconds() / 3600, 0.0)


def pace(left, hours, period=WEEK):
    return (left / 100) / max(min(hours, period) / period, 0.05)


def is_claude_low(claude_week, claude_five):
    """Return True when either Claude allowance window is at or below CLAUDE_LOW."""
    if claude_week is None:
        return False
    return claude_week[0] <= CLAUDE_LOW or (claude_five is not None and claude_five[0] <= CLAUDE_LOW)


def pace_decision(agy_week, claude_week):
    """Compare weekly pace when both allowances are healthy."""
    agy, claude = pace(*agy_week), pace(*claude_week)
    ratio = agy / max(claude, 0.01)
    detail = f"pace Antigravity {agy:.2f} vs Claude {claude:.2f}"
    if ratio >= 0.9:
        return "ALL", f"Antigravity has at least as much to spare ({detail})"
    if ratio >= 0.6:
        return "SIZEABLE", f"Claude has somewhat more to spare ({detail})"
    return "LARGE", f"Claude has much more to spare ({detail})"


def decide(agy_week, agy_five, claude_week=None, claude_five=None):
    """Return (mode, reason)."""
    if agy_five[0] < EMPTY:
        return "NONE", "Antigravity 5-hour limit is used up"
    if agy_week[0] < EMPTY:
        return "NONE", "Antigravity weekly limit is used up"

    claude_low = is_claude_low(claude_week, claude_five)
    expiring = agy_week[1] <= EXPIRING and agy_week[0] >= EXPIRING_LEFT
    short = agy_week[0] < AGY_LOW and agy_week[1] > EXPIRING

    if expiring:
        return "ALL", "Antigravity allowance would be wasted at its weekly reset"
    if short:
        if claude_low:
            return "SIZEABLE", "both allowances are low"
        return "LARGE", "Antigravity weekly allowance is low and its reset is far"
    if claude_low:
        return "ALL", "Claude allowance is low"
    if claude_week is None:
        return "SIZEABLE", "Claude usage not given"

    return pace_decision(agy_week, claude_week)
