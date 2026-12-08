"""Demo deck for dsl/icons.py: the native-vector icon library, 2 slides.

Run:  python3 demo/icon_library_demo.py     (writes demo/out/icon_library_demo.pptx)
Render for a look:  python3 scripts/render.py demo/out/icon_library_demo.pptx 1 2 icons
Icons come from your own icon library (none is shipped; see BRING-YOUR-OWN.md).
All content is made up for demonstration.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

from dsl.icons import add_icon, add_icon_badge, icon_info, list_icons
from dsl.infographic_kit import DEFAULT_PALETTE as P, box, line, finalize_deck

OUT = ROOT / "demo" / "out" / "icon_library_demo.pptx"
X0, XW = 0.96, 11.42

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def new_slide(title, note):
    s = prs.slides.add_slide(BLANK)
    box(s, X0, 0.4, XW, 0.85, [title], size=22, bold=True, color=P.navy, anchor=MSO_ANCHOR.MIDDLE, margin=0.0, tag="title")
    line(s, X0, 1.3, X0 + XW, 1.3, color=P.blue, width=2.25)
    box(s, X0, 6.85, XW, 0.3, [note], size=9, color=P.grey, margin=0.0, tag="note")
    return s


if not any(icon_info(n)["kind"] == "vector" for n in list_icons()):
    print("No vector icon library installed, so there is nothing to demonstrate. See BRING-YOUR-OWN.md.")
    sys.exit(0)

# 1. grid of 24 icons in two colours --------------------------------------------------------
n_vec = sum(icon_info(n)["kind"] == "vector" for n in list_icons())
s = new_slide(f"One library, any colour: {min(n_vec, 24)} of the {n_vec} icons, drawn as native shapes",
              "Illustrative demo. Icons are editable freeforms: select one in PowerPoint and change Shape Fill.")
_wanted = ["rocket", "handshake", "shield-dollar", "lightbulb", "trophy-star", "megaphone",
         "bar-chart", "target-arrow", "gear-solid", "globe", "house", "camera",
         "team-solid", "calculator-coins", "mobile-payment", "database-check", "clock", "briefcase",
         "magnifier", "siren", "paper-plane", "leaf", "pie-chart", "location-pin"]
# your own library may use other names: show whatever it holds
_have = [n for n in list_icons() if icon_info(n)["kind"] == "vector"]
names = ([n for n in _wanted if n in _have] + [n for n in _have if n not in _wanted])[:24]
cols, cell_w, cell_h = 6, XW / 6, 1.32
for i, n in enumerate(names):
    r, c = divmod(i, cols)
    col = P.navy if r < 2 else P.coral
    cx = X0 + c * cell_w + cell_w / 2
    y = 1.65 + r * cell_h
    add_icon(s, n, cx - 0.4, y, 0.8, col, tag="icon")
    box(s, cx - cell_w / 2, y + 0.84, cell_w, 0.3, [n], size=10, color=P.grey, align=PP_ALIGN.CENTER, margin=0.0, tag="icon_label")

# 2. five-step process with icon badges ---------------------------------------------------------
s = new_slide("Launching a new product takes five steps, each with a clear output",
              "Illustrative content for the icon library demo; not real data.")
steps = [("Research", "Interview 30 customers and size the market", "magnifier", P.navy),
         ("Plan", "Pick the goal, the budget and the owner", "target-arrow", P.blue),
         ("Build", "Ship a pilot version to a small group", "gear-solid", P.teal),
         ("Launch", "Go live in two regions with a campaign", "rocket", P.coral),
         ("Grow", "Track weekly sales and fix the funnel", "bar-chart", P.navy)]
dx = XW / 5
cy = 3.5
line(s, X0 + dx / 2, cy, X0 + dx * 4.5, cy, color=P.mid, width=2.0, dash=True, tag="rail")
for i, (head, body, icon_name, col) in enumerate(steps):
    cx = X0 + dx / 2 + i * dx
    add_icon_badge(s, icon_name, cx, cy, 1.3, col, tag="badge")
    box(s, cx - dx / 2 + 0.1, cy + 0.95, dx - 0.2, 0.4, [f"{i + 1}. {head}"], size=16, bold=True, color=col,
        align=PP_ALIGN.CENTER, margin=0.0, tag="step_head")
    box(s, cx - dx / 2 + 0.15, cy + 1.4, dx - 0.3, 1.0, [body], size=12, color=P.dark,
        align=PP_ALIGN.CENTER, margin=0.0, tag="step_body")

finalize_deck(prs)
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(OUT)
