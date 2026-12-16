# Coding standards (short on purpose; most limits are checked by `gate.py`)

## Before you write
Read the task and the code it touches. List every place the change must reach: callers, tests, fixtures, config, exports. Check what it could break for users: data destroyed or exposed, callers that stop working.

## The smallest complete change
Take the first option that fully works:
1. Does it need to exist? Skip features, options and flexibility nobody asked for, and name them in one line. A vague request gets the smallest version that does the core job.
2. Already in this project (a helper, component, pattern)? Use it the way the surrounding code does.
3. Standard library or a platform feature? Use it, unless the project has its own.
4. An installed dependency? Use it. Never add a dependency for a few lines.
5. Can it be one line a reader gets at a glance? One line.
6. Otherwise, the minimum code that works.

Be lazy about the solution, never about the change: finish every part the task needs, including what your change breaks.

- No abstraction, wrapper, option, config or "for later" code nobody asked for. Deletion beats addition. Keep the structure the codebase has.
- Bug fix: search every caller of the function you touch, then fix the root cause once in the shared code.
- Code you move or merge keeps its error handling and validation.
- Between options of equal size, take the one that is correct on edge cases.
- Comment only the why the code cannot show.
- A shortcut with a known limit gets the comment `shortcut: <the limit>, <when to upgrade>`.
- New non-trivial logic (a branch, loop, parser, money, security, data write) and every bug fix gets a test, written first where possible. Trivial changes need none. Never edit an existing test to make it pass.

Never cut: validation at trust boundaries, error handling that prevents data loss, security, accessibility, anything the user asked for.

## Limits `gate.py` checks (fix what it reports)
- Files under 500 lines, functions under 60 lines, cognitive complexity under 15, nesting under 5, at most 7 parameters. Over a limit: extract a function with a real job and a clear name.
- No identical function bodies, import cycles, bare `except:`, `except Exception: pass`, or dead private code. Shared code never imports feature code.

## Not checked, so you must do it
- Organise by what the code does for the user, not by technical layer, unless the project is tiny.
- Keep pure logic apart from code that reads files, calls the network or prints.
- No shared mutable state between modules. Split a file only along a real boundary.

## Prove the test bites
For a guard that matters (validation, permissions, money, data writes): break it on purpose, see a test fail, then put it back.

## Finish
Hand back with proof:
- the command you ran and its real output (if you cannot run commands, say so);
- what you skipped or did not check, and any risk the user must know.
