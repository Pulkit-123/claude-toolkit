"""Example adapter: writes to standard output."""

import sys


def write_line(text: str) -> None:
    """Write one line to stdout."""
    sys.stdout.write(text + "\n")
