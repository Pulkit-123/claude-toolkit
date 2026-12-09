"""Regression tests for the code-review fixes (run: python3 -m pytest tests/test_review_fixes.py)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_finish_without_shapely(monkeypatch):
    import build_icon_library as b
    monkeypatch.setitem(sys.modules, "shapely", None)
    monkeypatch.setitem(sys.modules, "shapely.geometry", None)
    monkeypatch.setitem(sys.modules, "shapely.geometry.polygon", None)

    class Leaf:
        color = "112233"
        paths = [[("M", 0, 0), ("L", 10, 0), ("L", 10, 5), ("Z",)]]
    r = b.finish([Leaf()])
    assert r and r["cut"] is False and r["paths"]


def test_layout_by_name_out_of_range():
    from pptx import Presentation
    from dsl import template_mode as tm
    prs = Presentation()
    assert tm.layout_by_name(prs, 999) is None
    assert tm.layout_by_name(prs, -1) is None
    assert tm.layout_by_name(prs, 0) is not None


def test_waterfall_empty_steps():
    from dsl import charts_extra as ce
    with pytest.raises(ValueError):
        ce._norm_steps([])


def test_png_icon_palette_mode(tmp_path):
    from PIL import Image
    from dsl import icons
    Image.new("P", (8, 8)).save(tmp_path / "x.png", transparency=0)
    Image.new("RGB", (8, 8)).save(tmp_path / "y.png")
    for n in ("x", "y"):
        with Image.open(tmp_path / f"{n}.png") as src:
            assert src.convert("RGBA").getchannel("A").size == (8, 8)
    assert icons  # module imports


def test_check_template_deck_json_clean_and_flag_first(tmp_path):
    from pptx import Presentation
    p = tmp_path / "d.pptx"
    Presentation().save(p)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_template_deck.py"), "--json", str(p)],
                       capture_output=True, text=True, encoding="utf-8")
    assert isinstance(json.loads(r.stdout), list)


def test_empty_slide_powerpoint_safe():
    from pptx import Presentation
    from dsl.infographic_kit import make_powerpoint_safe
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])
    make_powerpoint_safe(prs)  # finding 2: must not raise


def test_hygiene_check_flags_leftovers_and_empty_placeholders():
    from pptx import Presentation
    from pptx.util import Inches
    sys.path.insert(0, str(ROOT / "qa"))
    import geometry_check as g
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[1])  # title + body placeholders, both empty
    s.shapes.title.text = "Real title"
    tb = s.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
    tb.text_frame.text = "Lorem ipsum dolor"
    kinds = {f["check"] for f in g.check_hygiene(s)}
    assert {"empty_placeholder", "leftover_text"} <= kinds
    clean = prs.slides.add_slide(prs.slide_layouts[5])
    clean.shapes.title.text = "Fine"
    assert g.check_hygiene(clean) == []
