"""Archetype registry + suggest_layout() — the "cheap deterministic query before you commit"
piece from the density/architecture design discussion (2026-09-05). The point this exists to make real: an agent building a slide should ask what fits
BEFORE calling an `add_*` primitive, not find out by rendering and looking, or by the
geometry checker flagging it after the fact.

Deliberately scoped to what's true today, not what's aspirational:
- With only 7 primitives, most content "kinds" below map to exactly one primitive — there's
  no real archetype CHOICE yet for e.g. a single stat or a 2x2 matrix, only a fit check (does
  it fit, and at which density tier). That will change as chart/timeline/agenda primitives
  get built (from layout reference catalogs) — at that point
  a "comparison" kind might resolve to comparison_cards OR a small table OR a bar chart, and
  this registry is where that branching gets added. Don't read the current 1-option-per-kind
  shape as the intended final state.
- This checks ESTIMATED fit (dsl.core.estimate_text_block_height_in, the same estimator the
  primitives themselves use to size things) — not actual rendered output. It narrows the
  render-and-look step, it doesn't replace it. See qa/geometry_check.py's docstring and
  the "tautological QA" problem: why that gap can't fully close without measuring
  real rendered text.
- `density` here is ONLY the micro-typography dimension (font/padding/gap scale, see
  core.DENSITY_TIERS) — it never changes which primitive is picked or how many fields the
  content has. Those are the other two, deliberately separate, density dimensions:
  information architecture (how much a content dict includes — a caller/content decision,
  not something this file enforces) and layout topology (which archetype — this file's job).
"""

from __future__ import annotations

from dataclasses import dataclass

from .core import DEFAULT_DENSITY, DENSITY_TIERS, SlideBuilder
from .charts_extra import (
    estimate_diverging_bars_height, estimate_doughnut_height, estimate_scatter_height,
    estimate_waterfall_height,
)
from .primitives import (
    estimate_agenda_height, estimate_callout_box_height, estimate_chart_height,
    estimate_comparison_cards_height, estimate_funnel_height, estimate_gantt_height,
    estimate_matrix_2x2_height, estimate_phase_plan_height, estimate_process_steps_height,
    estimate_quote_height, estimate_stat_callout_height, estimate_table_height,
    estimate_timeline_height,
)


@dataclass
class LayoutOption:
    archetype: str
    density: str
    estimated_height_in: float
    fits: bool
    note: str = ""


def _est_framing(sb, content, col_start, col_span, density):
    return estimate_callout_box_height(content["text"], col_start, col_span, density)


def _est_comparison(sb, content, col_start, col_span, density):
    return estimate_comparison_cards_height(sb, content["cards"], content.get("weights"), col_start, col_span, density)


def _est_sequence(sb, content, col_start, col_span, density):
    # add_process_steps always spans the full 12-column row today — col_start/col_span are
    # accepted here only for a uniform call signature across kinds, not because this
    # primitive supports partial-width placement (it doesn't; unlike comparison_cards/table).
    return estimate_process_steps_height(sb, content["steps"], content.get("weights"), density)


def _est_stat(sb, content, col_start, col_span, density):
    return estimate_stat_callout_height(content["label"], content.get("caption"), col_start, col_span,
                                         content.get("bordered", False), density)


def _est_matrix(sb, content, col_start, col_span, density):
    return estimate_matrix_2x2_height(sb, content["quadrants"], density)


def _est_tabular(sb, content, col_start, col_span, density):
    return estimate_table_height(content["rows"], density)


def _est_agenda(sb, content, col_start, col_span, density):
    return estimate_agenda_height(content["items"], density)


def _est_trend(sb, content, col_start, col_span, density):
    # Charts aren't content-sized the way text is (see estimate_chart_height's own docstring)
    # and don't have a density-tier scale today — `density` is accepted only for a uniform
    # call signature across kinds, and is otherwise a no-op here.
    return estimate_chart_height(content.get("height_in"))


def _est_sequence_time(sb, content, col_start, col_span, density):
    return estimate_timeline_height(sb, content["milestones"], density)


def _est_gantt(sb, content, col_start, col_span, density):
    # Fixed per-row height (see add_gantt's own docstring) — density still scales it, but
    # total_periods/row count don't otherwise change the estimate.
    return estimate_gantt_height(content["rows"], density)


def _est_funnel(sb, content, col_start, col_span, density):
    return estimate_funnel_height(content["stages"], density)


def _est_quote(sb, content, col_start, col_span, density):
    return estimate_quote_height(content["quote"], content.get("attribution"), col_start, col_span, density)


def _est_phases(sb, content, col_start, col_span, density):
    return estimate_phase_plan_height(sb, content["phases"], density)


def _est_bridge(sb, content, col_start, col_span, density):
    return estimate_waterfall_height(content.get("height_in"), density)


def _est_composition(sb, content, col_start, col_span, density):
    return estimate_doughnut_height(content.get("height_in"), density)


def _est_deviation(sb, content, col_start, col_span, density):
    return estimate_diverging_bars_height(len(content["items"]), density, content.get("marker_value") is not None
                                          and bool(content.get("marker_label")), content.get("height_in"))


def _est_relationship(sb, content, col_start, col_span, density):
    return estimate_scatter_height(content.get("height_in"), density)


def _item_count(kind: str, content: dict) -> int | None:
    key = {
        "comparison": "cards", "sequence": "steps", "tabular": "rows", "matrix": "quadrants",
        "agenda": "items", "sequence_time": "milestones", "schedule": "rows",
        "narrowing": "stages", "phases": "phases",
        "bridge": "steps", "composition": "slices", "deviation": "items", "relationship": "points",
    }.get(kind)
    return len(content[key]) if key and key in content else None


# kind -> list of (archetype/primitive tag, estimator, (recommended_min_items, recommended_max_items))
# The recommended range is a content-shape sanity check (e.g. comparison_cards reads badly
# below 2 or above ~6 cards, per earlier review findings) — separate from
# whether it geometrically fits.
ARCHETYPES: dict[str, list[tuple[str, callable, tuple[int, int]]]] = {
    "framing": [("callout_box", _est_framing, (1, 1))],
    "comparison": [("comparison_cards", _est_comparison, (2, 6))],
    "sequence": [("process_steps", _est_sequence, (2, 6))],
    "stat": [("stat_callout", _est_stat, (1, 1))],
    "matrix": [("matrix_2x2", _est_matrix, (4, 4))],
    "tabular": [("table", _est_tabular, (1, 20))],
    "trend": [("chart", _est_trend, (2, 12))],
    "agenda": [("agenda", _est_agenda, (2, 8))],
    "sequence_time": [("timeline", _est_sequence_time, (2, 6))],
    "schedule": [("gantt", _est_gantt, (2, 12))],
    "narrowing": [("funnel", _est_funnel, (2, 6))],
    "quote": [("quote", _est_quote, (1, 1))],
    "phases": [("phase_plan", _est_phases, (2, 4))],
    # dsl/charts_extra.py native charts. Like "trend", chart height is a layout choice, so the
    # estimators return the constant default or the caller's height_in (diverging bars are the
    # exception: one row per item).
    "bridge": [("waterfall", _est_bridge, (3, 12))],
    "composition": [("doughnut", _est_composition, (2, 6))],
    "deviation": [("diverging_bars", _est_deviation, (2, 12))],
    "relationship": [("scatter_labeled", _est_relationship, (3, 20))],
}


def suggest_layout(sb: SlideBuilder, kind: str, content: dict, available_height_in: float,
                    col_start: int = 1, col_span: int = 12,
                    densities: tuple[str, ...] = tuple(DENSITY_TIERS)) -> list[LayoutOption]:
    """Evaluate every archetype registered for `kind` (see ARCHETYPES) across the given
    `densities`, and return them ranked so the FIRST option is the best default choice.

    Ranking is deliberately NOT "whichever fills the most of the available space" — that was
    tried first and immediately reproduced the exact anti-pattern this project already spent
    a review cycle fixing ("premade objects not adapted to content"): a stat
    callout with generous headroom got ranked 'spacious' by default, i.e. stretched to fill
    space rather than sized to content. `density` is a typography/padding choice, not a
    space-filling knob. The actual ranking: options that fit come before options that don't;
    among fitting options, 'standard' density is always preferred, then 'compact', then
    'spacious' last — compact is a legitimate fit-rescue direction worth defaulting toward
    when it's needed, but spacious is a deliberate stylistic upgrade a caller should ask for
    by name, never something this function volunteers just because the room happens to be
    there; among non-fitting options, the smallest overflow comes first so the caller can see
    how close a small content trim would get.

    `content` shape depends on `kind`:
      - "framing": {"text": str}
      - "comparison": {"cards": [{"title","body",...}, ...], "weights": [...]?}
      - "sequence": {"steps": [{"title","body",...}, ...], "weights": [...]?}
      - "stat": {"label": str, "caption": str?, "bordered": bool?}
      - "matrix": {"quadrants": [4 dicts]}
      - "tabular": {"rows": [[...], ...]}
      - "trend": {"height_in": float?} — chart height is a layout choice, not content-sized
        (see estimate_chart_height); this kind exists mainly so a chart participates in the
        same fit-checking call pattern as everything else, not because it estimates much
      - "agenda": {"items": [str, ...]}
      - "sequence_time": {"milestones": [{"label","body"?}, ...]}
      - "schedule": {"rows": [{"label","start","span"}, ...], "total_periods": int} — note
        estimate_gantt_height only looks at `rows` (fixed per-row height); `total_periods`
        only matters for the actual add_gantt() call, not the fit estimate
      - "narrowing": {"stages": [{"label","value"?}, ...]}
      - "quote": {"quote": str, "attribution": str?}
      - "phases": {"phases": [{"period","body"}, ...]}
      - "bridge": {"steps": [(label, value[, kind]), ...], "height_in": float?} (add_waterfall)
      - "composition": {"slices": {name: value} or [(name, value), ...], "height_in": float?} (add_doughnut)
      - "deviation": {"items": {label: value} or [(label, value), ...], "marker_value"?, "marker_label"?,
        "height_in"?} (add_diverging_bars)
      - "relationship": {"points": [(label, x, y), ...], "height_in": float?} (add_scatter_labeled)

    Raises ValueError for an unknown `kind` — this is a deliberately closed set (see module
    docstring on why there's usually only one archetype per kind today).
    """
    if kind not in ARCHETYPES:
        raise ValueError(f"Unknown content kind '{kind}'. Available: {', '.join(ARCHETYPES)}")
    item_count = _item_count(kind, content)
    options = []
    for name, estimator, (min_n, max_n) in ARCHETYPES[kind]:
        for density in densities:
            height = estimator(sb, content, col_start, col_span, density)
            fits = height <= available_height_in
            note = ""
            if item_count is not None and not (min_n <= item_count <= max_n):
                note = f"{item_count} items is outside the recommended {min_n}-{max_n} range for {name}"
            options.append(LayoutOption(name, density, height, fits, note))
    # Preference order among FITTING options: standard, then compact, then spacious last —
    # see the "deliberately NOT whichever fills the most space" note above. Non-fitting
    # options sort by smallest overflow first (most informative near-miss).
    density_rank = {DEFAULT_DENSITY: 0, "compact": 1, "spacious": 2}
    options.sort(key=lambda o: (not o.fits, density_rank.get(o.density, 9)) if o.fits else (not o.fits, o.estimated_height_in))
    return options


def best_layout(sb: SlideBuilder, kind: str, content: dict, available_height_in: float,
                 col_start: int = 1, col_span: int = 12,
                 densities: tuple[str, ...] = (DEFAULT_DENSITY, "compact", "spacious")) -> LayoutOption | None:
    """Convenience wrapper: just the top-ranked option, or None if literally nothing fits
    (every archetype overflows even at 'compact') — that's a real signal to shorten the
    content or split it across two slides, not a case to silently pick the least-bad option."""
    options = suggest_layout(sb, kind, content, available_height_in, col_start, col_span, densities)
    return options[0] if options and options[0].fits else None
