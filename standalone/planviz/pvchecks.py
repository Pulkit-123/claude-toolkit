"""Pure rule: a test run that ran nothing must not count as a pass."""

from __future__ import annotations

import re

EMPTY_RUN = re.compile(r"(?<!\d)0 passed|no tests ran|collected 0|ran 0 tests", re.IGNORECASE)


def empty_run(output: str) -> str | None:
    """Return the telltale phrase if the output says no tests actually ran."""
    found = EMPTY_RUN.search(output)
    return found.group(0) if found else None
