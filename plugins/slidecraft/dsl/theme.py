"""Theme loading. Themes are pure data — this module just turns YAML into typed, ready-to-use
values (RGBColor, font name strings).

Three files are read and merged (later wins on a name clash):
  1. themes/extra_themes.yaml  imported presets (the `tf-` set), lowest priority
  2. themes/themes.yaml        the built-in 13, owned by the kit
  3. <user folder>/my_themes.yaml  your own themes (see dsl/userdata.py; never overwritten by updates;
                               created by scripts/theme_from_pptx.py --write), highest priority
See docs/templates.md."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pptx.dml.color import RGBColor

from .userdata import USER_DIR

THEMES_DIR = Path(__file__).resolve().parent.parent / "themes"
THEMES_PATH = THEMES_DIR / "themes.yaml"
EXTRA_THEMES_PATH = THEMES_DIR / "extra_themes.yaml"
MY_THEMES_PATH = USER_DIR / "my_themes.yaml"
# Lowest priority first: a later file overrides an earlier one on the same theme id.
THEME_FILES = (EXTRA_THEMES_PATH, THEMES_PATH, MY_THEMES_PATH)

REQUIRED_COLOR_KEYS = (
    "text_primary", "heading_navy", "accent", "accent_secondary",
    "neutral_1", "neutral_2", "neutral_3", "neutral_4", "semantic_negative", "semantic_positive",
)


def _rgb(hex_str: str) -> RGBColor:
    return RGBColor.from_string(hex_str.lstrip("#"))


# Families that ship with both Windows and macOS (Office installs add more), so they are treated as
# present without looking when fontconfig is unavailable.
_STOCK_FONTS = {"arial", "georgia", "verdana", "trebuchet ms", "times new roman", "courier new"}


def _font_dirs() -> list[Path]:
    dirs = [Path.home() / "Library" / "Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental")]
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        dirs.append(Path(windir) / "Fonts")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    return [d for d in dirs if d.is_dir()]


def _font_file_present(name: str) -> bool:
    """Fallback for machines without fontconfig (Windows, stock macOS): look for a font file whose
    name contains the family name with spaces removed ("Open Sans" -> opensans). A heuristic, but
    it only runs for families not in _STOCK_FONTS, whose files are named after the family."""
    key = name.lower().replace(" ", "")
    for d in _font_dirs():
        try:
            if any(key in f.name.lower().replace(" ", "").replace("-", "").replace("_", "")
                   for f in d.iterdir()):
                return True
        except OSError:
            continue
    return False


def _font_available(name: str) -> bool:
    """Is this font family installed? Asks fontconfig (fc-match) when it exists. Without fontconfig
    (Windows, stock macOS) it assumes stock fonts are present and otherwise looks for a matching
    font file in the system font folders, so a theme's fallback font is still chosen when its
    primary font (Inter, Open Sans, EB Garamond, a licensed brand face) is not installed."""
    try:
        out = subprocess.run(
            ["fc-match", name], capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=2
        ).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return name.lower() in _STOCK_FONTS or _font_file_present(name)
    # fc-match always returns *something* (a fallback); a match means the returned
    # family name contains the requested name (case-insensitive).
    return name.lower() in out.lower()


@dataclass
class Theme:
    id: str
    display_name: str
    source: str
    colors: dict = field(default_factory=dict)
    fonts: dict = field(default_factory=dict)
    logo: str | None = None
    notes: str = ""

    # -- colors --
    @property
    def text_primary(self) -> RGBColor:
        return _rgb(self.colors["text_primary"])

    @property
    def heading_navy(self) -> RGBColor:
        return _rgb(self.colors["heading_navy"])

    @property
    def accent(self) -> RGBColor:
        return _rgb(self.colors["accent"])

    @property
    def accent_secondary(self) -> RGBColor:
        return _rgb(self.colors["accent_secondary"])

    @property
    def neutral(self) -> list[RGBColor]:
        return [
            _rgb(self.colors[k])
            for k in ("neutral_1", "neutral_2", "neutral_3", "neutral_4")
            if k in self.colors
        ]

    @property
    def semantic_negative(self) -> RGBColor:
        return _rgb(self.colors["semantic_negative"])

    @property
    def semantic_positive(self) -> RGBColor:
        return _rgb(self.colors["semantic_positive"])

    @property
    def background(self) -> RGBColor:
        return _rgb(self.colors.get("background", "#FFFFFF"))

    @property
    def categorical(self) -> list[RGBColor]:
        """A palette for CATEGORICAL fills — sorting content by KIND (this box is a risk, this
        one a partner, this one financials), the opposite instinct from every other color in
        this class, which exist to highlight the one thing that matters and gray out the rest
        (dsl/primitives.py module docstring). Real case-comp decks use several saturated colors
        on one slide as a sorting mechanism, not decoration (2026-09-05, "bias
        from training data" discussion) and dsl/dense_primitives.py, the module that actually
        uses this.

        Reads `colors.categorical` (a themes.yaml list) when a theme defines one; falls back to
        a derived set from the theme's own existing tokens otherwise, so older themes keep
        working unedited rather than raising on a missing key."""
        raw = self.colors.get("categorical")
        if raw:
            return [_rgb(c) for c in raw]
        fallback = [self.accent, self.heading_navy, self.accent_secondary,
                    self.semantic_positive, self.semantic_negative]
        if self.neutral:
            fallback.append(self.neutral[0])
        return fallback

    # -- fonts, with fallback resolution --
    def _resolved_font(self, primary_key: str, fallback_key: str) -> str:
        primary = self.fonts.get(primary_key)
        fallback = self.fonts.get(fallback_key, primary)
        if primary and _font_available(primary):
            return primary
        return fallback or "Arial"

    @property
    def font_display(self) -> str:
        return self._resolved_font("display", "fallback_display")

    @property
    def font_body(self) -> str:
        return self._resolved_font("body", "fallback_body")


def _read_theme_file(path: Path) -> dict:
    """One theme file -> dict. A missing file is fine (my_themes.yaml starts absent); an
    unreadable or malformed one is a clear error naming the file, never a bare YAML traceback."""
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Could not parse theme file {path}: {exc}") from exc
    if data is None:  # a file that holds only comments
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Theme file {path} must be a mapping of theme id -> spec")
    return data


def list_themes() -> dict:
    """Every theme id -> spec, merged from THEME_FILES (my_themes.yaml wins, extra_themes.yaml
    loses). Each spec gets a `_file` key naming the file it came from."""
    merged: dict = {}
    for path in THEME_FILES:
        for theme_id, spec in _read_theme_file(path).items():
            if not isinstance(spec, dict):
                raise ValueError(f"Theme '{theme_id}' in {path} must be a mapping")
            merged[theme_id] = {**spec, "_file": path.name}
    return merged


def validate_theme_spec(theme_id: str, spec: dict) -> list[str]:
    """Problems that would make a spec fail at use time (empty list = loads fine)."""
    problems = []
    for key in ("display_name", "source", "colors", "fonts"):
        if key not in spec:
            problems.append(f"missing '{key}'")
    colors = spec.get("colors") or {}
    for key in REQUIRED_COLOR_KEYS:
        if key not in colors:
            problems.append(f"colors.{key} missing")
    for key, val in colors.items():
        vals = val if isinstance(val, list) else [val]
        for v in vals:
            try:
                _rgb(str(v))
            except (ValueError, TypeError):
                problems.append(f"colors.{key} has a bad hex value {v!r}")
    if not (spec.get("fonts") or {}).get("display") or not (spec.get("fonts") or {}).get("body"):
        problems.append("fonts.display and fonts.body are required")
    return problems


def load_theme(theme_id: str) -> Theme:
    data = list_themes()
    if theme_id not in data:
        available = ", ".join(sorted(data.keys()))
        raise ValueError(f"Unknown theme '{theme_id}'. Available: {available}")
    spec = data[theme_id]
    problems = validate_theme_spec(theme_id, spec)
    if problems:
        raise ValueError(f"Theme '{theme_id}' (from {spec.get('_file')}) is invalid: " + "; ".join(problems))
    return Theme(
        id=theme_id,
        display_name=spec["display_name"],
        source=spec["source"],
        colors=spec["colors"],
        fonts=spec["fonts"],
        logo=spec.get("logo"),
        notes=spec.get("notes", ""),
    )
