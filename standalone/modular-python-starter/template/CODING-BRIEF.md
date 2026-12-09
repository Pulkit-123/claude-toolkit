# Coding standards (short on purpose; the checkable rules come first)

Checked by the gate (tests, ruff, vulture, import-linter). Fix what it reports instead of arguing with it.

- Layers point one way: `cli` > `adapters` > `services` > `domain`. Lower layers never import higher ones; `domain` imports nothing from the project's other layers.
- Files under 500 lines, functions under 60 lines, complexity under 10, at most 7 parameters. When over, extract a function with a real job and a clear name.
- No copy-paste. Search the project for an existing helper before writing one.
- No import cycles. No bare `except:` and no `except Exception: pass`; catch the specific error.
- No unused names or dead code left behind.

Not checked, so you must do it:
- `domain` is pure logic: no file, network or print calls. I/O lives in `adapters`; `services` holds use cases that take adapters as arguments; `cli` parses arguments and wires adapters into services.
- Add an interface only at a real external boundary (network, disk, database, third-party API), never for internal calls "in case".
- A file that only forwards a call adds indirection, not isolation. Merge it.
- No shared mutable state between modules. Pass small explicit data.
- Write the failing test first for new behaviour and bug fixes; never edit an existing test to make it pass.
- Small changes: one task, one concern, tests passing before you stop.
