#!/usr/bin/env python3
"""Make a slidecraft theme from a deck/template, from brand colours, or from a logo image.

Usage (on Windows use `py` or `python` in place of `python3`):
  python3 scripts/theme_from_pptx.py company.pptx --name acme            # print the YAML entry
  python3 scripts/theme_from_pptx.py company.potx --name acme --write    # also save it
  python3 scripts/theme_from_pptx.py --from-colors "#1F3A5F,#E4572E,#17BEBB" --name acme --write
  python3 scripts/theme_from_pptx.py --from-image logo.png --name acme --write
  add --preview to build a 6-slide sample deck (demo/out/preview_<name>.pptx) and run the
  geometry check on it; add --replace to overwrite an entry of the same name.

--write appends to my_themes.yaml in your slidecraft folder ($SLIDECRAFT_HOME, else ~/.slidecraft;
created if missing). That file is yours: updates
never overwrite it, it is not put in the share zip, and an entry there beats a built-in theme of
the same name. Then use it as SlideCraftDeck(theme="acme").

Colour order for --from-colors: first = titles and cover, second = accent, third = secondary,
the rest only widen the multi-colour palette. See docs/templates.md.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402 - import follows the sys.path setup

from dsl.theme import MY_THEMES_PATH, Theme, list_themes, validate_theme_spec  # noqa: E402 - import follows the sys.path setup
from dsl.theme_derive import (  # noqa: E402 - import follows the sys.path setup
    colors_from_image, contrast, spec_to_yaml, theme_from_colors, theme_from_pptx,
)

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HEADER = ("slidecraft: your own themes. Safe from kit updates; load order is documented in dsl/theme.py.\n"
          "An entry here wins over a built-in theme with the same name.")


def _block_span(text: str, name: str):
    """(start, end) character span of the top-level block `name:` in YAML text, comments directly
    above it included, or None."""
    m = re.search(rf"^{re.escape(name)}:\s*$", text, re.M)
    if not m:
        return None
    start = m.start()
    nxt = re.search(r"^[A-Za-z0-9_\-]+:\s*$", text[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    return start, end


def write_entry(name: str, entry_yaml: str, replace: bool) -> str:
    path = MY_THEMES_PATH
    existing = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not existing.strip():
        existing = "".join(f"# {ln}\n" for ln in HEADER.splitlines()) + "\n"
    span = _block_span(existing, name)
    if span and not replace:
        sys.exit(f"'{name}' already exists in {path}. Pick another --name or add --replace.")
    if span:
        existing = existing[:span[0]] + existing[span[1]:]
    if not existing.endswith("\n"):
        existing += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(existing.rstrip("\n") + "\n\n" + entry_yaml, encoding="utf-8")
    return str(path)


def preview(name: str, spec: dict) -> int:
    """Build a sample deck with the new theme and run the geometry check. Returns its exit code."""
    sys.path.insert(0, str(ROOT / "demo"))
    sys.path.insert(0, str(ROOT / "qa"))
    import build_demo  # noqa: WPS433 - deliberate here
    import subprocess
    theme = Theme(id=name, display_name=spec["display_name"], source=spec["source"],
                  colors=spec["colors"], fonts=spec["fonts"], logo=None, notes="")
    out = ROOT / "demo" / "out" / f"preview_{name}.pptx"
    build_demo.build(theme, str(out))
    res = subprocess.run([sys.executable, str(ROOT / "qa" / "geometry_check.py"), str(out)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(res.stdout.strip())
    print(f"preview deck: {out}")
    return res.returncode


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Make a slidecraft theme from a pptx/potx, colours or an image.")
    ap.add_argument("source", nargs="?", help=".pptx or .potx file to read the theme from")
    ap.add_argument("--name", required=True, help="theme id, lowercase letters, digits and hyphens")
    ap.add_argument("--display-name", help="human name (default: the id)")
    ap.add_argument("--from-colors", help='comma-separated hex colours, e.g. "#1F3A5F,#E4572E,#17BEBB"')
    ap.add_argument("--from-image", help="logo image; takes its 3 to 5 most distinct non-white, non-grey colours")
    ap.add_argument("--write", action="store_true", help="append the entry to my_themes.yaml in your slidecraft folder")
    ap.add_argument("--replace", action="store_true", help="with --write, overwrite an entry of the same name")
    ap.add_argument("--preview", action="store_true", help="build a sample deck and run the geometry check")
    args = ap.parse_args()

    if not NAME_RE.match(args.name):
        sys.exit("--name must be lowercase letters, digits and hyphens (e.g. acme-2026)")
    modes = [bool(args.source), bool(args.from_colors), bool(args.from_image)]
    if sum(modes) != 1:
        sys.exit("give exactly one of: a .pptx/.potx path, --from-colors, --from-image")

    try:
        if args.source:
            derived = theme_from_pptx(args.source, args.name, args.display_name)
        elif args.from_colors:
            derived = theme_from_colors(args.name, args.from_colors.split(","), display_name=args.display_name or args.name)
        else:
            cols = colors_from_image(args.from_image)
            print(f"colours taken from {args.from_image}: {', '.join(cols)}")
            derived = theme_from_colors(args.name, cols, display_name=args.display_name or args.name,
                                        provenance=f"Derived from the logo {Path(args.from_image).name}: {', '.join(cols)}.")
    except (ValueError, OSError) as exc:
        sys.exit(f"error: {exc}")

    spec = derived.spec
    problems = validate_theme_spec(args.name, spec)
    if problems:
        sys.exit("generated theme is invalid: " + "; ".join(problems))
    # Prove it loads through the real loader path, not just the validator
    Theme(id=args.name, display_name=spec["display_name"], source=spec["source"], colors=spec["colors"],
          fonts=spec["fonts"]).categorical  # noqa: B018 - deliberate here

    entry = spec_to_yaml(args.name, spec)
    # Round-trip: the text we print/write must parse back to the same colours
    parsed = yaml.safe_load(entry)[args.name]
    assert parsed["colors"] == spec["colors"], "YAML round-trip changed the colours"

    print(entry)
    for a in derived.adjustments:
        print(f"adjusted: {a}")
    for n in derived.notes:
        print(f"note: {n}")
    c = spec["colors"]
    print(f"contrast: accent on background {contrast(c['accent'], c['background']):.1f}:1, "
          f"title on background {contrast(c['heading_navy'], c['background']):.1f}:1, "
          f"cover subtitle (accent on heading_navy) {contrast(c['accent'], c['heading_navy']):.1f}:1")

    builtin = args.name in {k for k, v in list_themes().items() if v["_file"] != "my_themes.yaml"}
    if builtin:
        print(f"warning: '{args.name}' is also a built-in theme; your entry will win once written")
    if args.write:
        print(f"written to {write_entry(args.name, entry, args.replace)}")
    else:
        print("(not saved; add --write to append it to my_themes.yaml in your slidecraft folder)")
    if args.preview:
        code = preview(args.name, spec)
        sys.exit(code)


if __name__ == "__main__":
    main()
