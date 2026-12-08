"""Theme loading: each theme is a hand-authored .docx/.dotx whose styles.xml and
numbering.xml already define every style the engine will ever apply by name -- never
synthesized at runtime.

A theme on disk is `themes/<name>/xml/` (an unpacked, normalized OPC package -- see
scripts/normalize_theme.py) plus a generated `themes/<name>/manifest.json` listing the
style/table-style/numbering names actually available, so callers can validate a
requested style name before doccraft ever touches python-docx.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path

THEMES_ROOT = Path(__file__).resolve().parent.parent / "themes"


@dataclass
class Theme:
    name: str
    xml_dir: Path
    manifest: dict

    @property
    def paragraph_styles(self) -> list[str]:
        return self.manifest.get("paragraph_styles", [])

    @property
    def character_styles(self) -> list[str]:
        return self.manifest.get("character_styles", [])

    @property
    def table_styles(self) -> list[str]:
        return self.manifest.get("table_styles", [])

    def require_style(self, name: str, kind: str = "paragraph") -> None:
        available = {
            "paragraph": self.paragraph_styles,
            "character": self.character_styles,
            "table": self.table_styles,
        }[kind]
        if name not in available:
            raise ValueError(
                f"theme '{self.name}' has no {kind} style named '{name}'. "
                f"Available: {', '.join(sorted(available))}"
            )

    def build_package(self, out_path: str | Path) -> Path:
        """Zip the normalized XML directory back into a real .docx/.dotx at out_path.

        [Content_Types].xml and _rels/.rels are written first, explicitly -- some OPC
        consumers expect the content-types part first by convention, and plain
        alphabetical sort only happens to produce that order by ASCII coincidence
        ('[' < '_' < letters). Don't rely on that continuing to hold if the theme
        structure ever changes; the requirement is explicit instead.
        """
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        priority = ["[Content_Types].xml", "_rels/.rels"]
        all_files = [f for f in sorted(self.xml_dir.rglob("*")) if f.is_file()]
        by_arcname = {f.relative_to(self.xml_dir).as_posix(): f for f in all_files}

        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for arcname in priority:
                if arcname in by_arcname:
                    zf.write(by_arcname.pop(arcname), arcname)
            for arcname, file_path in by_arcname.items():
                zf.write(file_path, arcname)
        return out_path


def load_theme(name: str) -> Theme:
    theme_dir = THEMES_ROOT / name
    xml_dir = theme_dir / "xml"
    manifest_path = theme_dir / "manifest.json"
    if not xml_dir.is_dir():
        raise FileNotFoundError(f"no theme XML directory at {xml_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    return Theme(name=name, xml_dir=xml_dir, manifest=manifest)


def list_themes() -> list[str]:
    if not THEMES_ROOT.is_dir():
        return []
    return sorted(p.name for p in THEMES_ROOT.iterdir() if (p / "xml").is_dir())
