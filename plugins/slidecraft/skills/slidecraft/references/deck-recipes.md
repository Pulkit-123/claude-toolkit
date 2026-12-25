# What made a deck work, and recipes to reuse

General lessons from a long real deck that came out well on the first full build.

## Why it worked, in order of weight

1. **The argument was settled before any slide was built**: flow, each slide's message, time budget
   and writing rules. Every number came from finished source files, so no slide held filler.
2. **Each slide got a visual form chosen from what its content is**, decided up front:

   | Content | Form |
   |---|---|
   | A multi-step method | Dotted-arc process with round nodes, grouped under phase bars (`process_arc`) |
   | How a number is built up | Floating bars scaled to the data (`floating_bars`, `add_waterfall`) |
   | A ranked order | Pyramid with a metric list beside it (`pyramid`) |
   | A recurring review | Four-quadrant cycle with arcs and arrowheads (`cycle_quadrants`) |
   | Many candidates cut to a few | Grid with the chosen ones highlighted, revealed click by click |
   | A split into plus and minus | Diverging bars (`add_diverging_bars`) |
   | Risk against return, or two measures | Labelled native scatter (`add_scatter_labeled`) |
   | Goals over time | Badges on a dated timeline |

3. **A real template supplied the frame** (layouts, fonts, logo, footer), so effort went to content.
4. **A very small palette where colour means a role**; phase colours repeat across the deck.
5. **A thin set of helpers placed by explicit coordinates and data-to-inches scales.** Native charts
   where the audience may edit the data or an axis matters.
6. **Starting values for writing on each slide** (change them to suit the audience and the brief; judge legibility on the rendered slide): one or two points, a conclusion headline of at most two
   lines, small source footnote, body 11-13 pt, key numbers 26-30 pt, method shown as clear steps.
7. **A short render loop**: build, render, view a contact sheet, fix.
8. **A PowerPoint safety pass last, presenter material kept apart**: speaker notes hold the talk track;
   candid answers to likely questions go in a separate file.

## Recipes

- **Data to geometry.** One scale constant (inches per unit) and one origin; every bar is a box at
  `x0 + lo * k` with width `(hi - lo) * k`.
- **Pyramid.** Half-width at height y is linear:
  `half(y) = (apex + (width - apex) * (y - top) / (bottom - top)) / 2`. Each tier is a four-point polygon.
- **Process on dotted arcs.** Alternate labels above and below a baseline; half-circle dashed arcs,
  up for even nodes and down for odd.
- **Thick-arc cycle.** Four arcs of about 84 degrees with 6 degree gaps, 9 pt wide, a rotated triangle
  at each end.
- **Animations.** One click per step, fade-in, added last so shape ids are final.
- **Reference bands behind a native chart.** Make chart and plot fills transparent
  (`clear_chart_background`) and put the rectangles behind.
- **Reading the user's edits.** Diff their edited .pptx against a fresh build of the same script.
- **Fonts.** Decide for the machine that opens the deck, not the one that builds it.
