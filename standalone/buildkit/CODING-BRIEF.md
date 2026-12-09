# Coding standards (short on purpose; most are checked by `gate.py`)

Checked automatically (tests, ruff, vulture, complexipy, import-linter, cleancheck). Fix what it reports instead of arguing with it.

- Files under 500 lines, functions under 60 lines, cognitive complexity under 15, nesting under 5, at most 7 parameters. When over: extract a function that has a real job and a clear name.
- No copy-paste. Before writing a helper, search the project for one that already does it and reuse or extend it. Identical function bodies in two places fail the check.
- No import cycles. Shared code never imports feature code; dependencies point one way only.
- No bare `except:` and no `except Exception: pass`. Catch the specific error and handle or re-raise it.
- No unused private names or dead code left behind.

Not checked, so you must do it:
- Organise by what the code does for the user (feature folders), not by technical layer, unless the project is tiny.
- Deep modules: a file that only forwards a call to another file adds indirection, not isolation. Merge it.
- Add an interface only at a real external boundary (network, disk, database, third-party API), never for internal calls "in case".
- Keep pure logic (no I/O) apart from the code that reads files, calls the network or prints, so the logic can be tested alone.
- No shared mutable state between modules. Pass small explicit data.
- Do not split a file until it hurts to navigate. Split along a real boundary when you do.
- Write the failing test first for new behaviour and bug fixes; never edit an existing test to make it pass.
- Make small changes. One task, one concern, tests passing before you stop.
