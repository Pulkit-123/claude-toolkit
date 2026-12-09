"""Example pure logic."""


def build_greeting(name: str) -> str:
    """Return a greeting for name."""
    clean = name.strip() or "world"
    return f"Hello, {clean}!"
