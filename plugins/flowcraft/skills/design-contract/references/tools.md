# Command-line tools, browser extensions, small utilities

SKILL.md sections 1 to 9 are for graphical screens; for a terminal tool use this file and `flow.md` (commands are its screens).

## Command line
- Exit 0 on success, non-zero on failure. Results to stdout; progress, logs and errors to stderr.
- `-h` and `--help` work. No arguments: what it does, 1 or 2 examples, the main flags.
- Commands that return data offer `--json`.
- Something is printed within 0.1 s, and before any network call; long work shows progress.
- Missing input when not in a terminal: fail and name the flag. `--no-input` disables prompts.
- Destructive: ask for y/yes, or require `--force`; complex changes offer `--dry-run`.
- `NO_COLOR` set means no colour codes. Never rely on colour alone.
- An error says what failed and the command to run next. Align columns; output fits 80 columns.

## Browser extension
- Popup 360 px wide by default (house rule), always between 25x25 and 800x600 px. Type, colour and buttons follow SKILL.md sections 5 to 7. It closes on outside click: long tasks go in a side panel or tab.
- One main action in the popup; options on their own page.

## Small desktop or menu bar utility
- Follow `apple.md` (menu bar utility). Elsewhere: current state visible on open, Settings and Quit always reachable.

Check: run `--help`, one success, one failure, and once with output piped; paste what you saw.
