---
name: design-contract
description: Use whenever anything a person uses is being built, changed, restyled or reported as done - website, HTML page, web app, Mac, iPhone or Android app, command-line tool, browser extension, desktop utility - or it looks bare, crowded or confusing. Screen flow and navigation, where a new feature goes, spacing, type, colour, components, states, platform rules, checklist and references.
---

# Design contract

**Load `user-flow` first** if it is installed and not yet loaded: it settles the journey, states and names that these rules then draw.

These are the UI rules for every project. A screen that works but has no structure cannot be fixed by feedback: there is nothing to point at.

**A rule needs a number, a binary check or a named token.** If you cannot fail it, it is not a rule. Apply that test to everything here, and to anything added later.

**Precedence.** These beat your default taste. An explicit instruction from the user beats them: do what was asked, and say in one line which rule you broke. Never silently.

**Two passes before code.** First name the tokens and the layout in a few lines: which screen and route, what goes in the content column and what in the side panel, which components. Then read that back against the brief and cut whatever reads like the generic default for that kind of page. Only then build.

**Before saying it is done**, run the checklist in section 12 and paste the result.

## 0. Read these for what you are building

| Building | Also read (in `references/`) | Sections here that apply |
|---|---|---|
| Website or HTML page | `flow.md`; copy `ui.css` | all except 11 |
| Web app or portal | `flow.md` | all except 11 |
| Mac or iPhone app | `flow.md`, `apple.md` | 3, 4, 8, 12, 15, 16, 17; `apple.md` wins |
| Android app | `flow.md`, `android.md` | 3, 4, 8, 11, 12, 15, 16, 17 |
| Command-line tool | `flow.md`, `tools.md` | 3, 12, 16, 17 |
| Extension or small utility | `flow.md`, `tools.md` (and `apple.md` on Mac) | 3, 4, 6, 8, 12 |

The platform's own conventions beat the web numbers below.

## 0a. Start from a finished template

A new project, or a new app inside one, never starts from a blank page. Before any UI code:

1. **You choose it; do not ask the user to pick.** Match the app type (dashboard, portal, landing page, mobile app) and the stack. A new web app with no stack yet: React, Tailwind, shadcn/ui and its blocks. An existing project keeps its stack and look.
2. It is finished (real screens, not a bare scaffold), from the official or a widely used source, under a licence that allows this use. Open it and look at it before choosing.
3. Say its name, link and licence in one line. Get a yes before downloading, then pin the version and keep a local copy.
4. **The template's look wins.** Its spacing, type, colour, radius and effects are the system; sections 2 and 4 to 7 fill only what it does not cover, and checklist lines 3, 4, 5 and 12 are n/a for what it ships. States, accessibility and small screens (lines 7 to 11) still apply.

If nothing suitable exists, say so in one line and build from section 14 or the stack's component library.

## 0b. How a screen gets built or redesigned

Each of these was missing from a first pass on a real app and had to be asked for. Do them unasked.

1. **Existing app: work on a copy**, screenshot it first, and apply to the real one only on a yes. Before applying, check the real files have not changed since the copy.
2. **Every route gets the look**, not only the main one. A route left out is named in the report.
3. **Light and dark**, following the system, with an Auto / Light / Dark control.
4. **Short top:** at most a header and one search or action row before the first item. Counts, run times and warnings sit behind one control that says when there is a warning.
5. **What the person scans by leads the item** (a company, a sender, a name), in bold ink, never one grey fact among others. Titles wrap; they are not cut.
6. **Stress test before done:** very long and empty values, offline, server error, missing data, 320px, and the largest real list. Time drawing and first load before and after; a slowdown is a fail.
7. **Visual review:** every route at phone and desktop width in both themes, plus its panels and dialogs. Report what was not looked at.

## 1. The tells you are rejecting

Generated pages converge on the same few looks. These read as machine-made:

- Cream background, a high-contrast serif headline and a terracotta accent.
- Near-black background with one acid accent.
- Purple or indigo as the safe default colour.
- The same radius on every card with a `rgba(0,0,0,.1)` shadow.
- Tracked all-caps eyebrows, `A · B · C` meta strings, monospace micro-labels.
- An arrow on every link, emoji as icons, a tagline under every heading.

Any of these is right for some brief. When the brief asks for one, do it and say that is why. The default never is.

## 2. The shell

Build the shell once, then put screens inside it.

- **Nav:** 64px top bar, or a 240px left rail from 1024px. Five destinations and one account control.
- **Content column:** 720px for reading, 1040px for lists and tables, centred in the space left over, with 24px page padding, 32px from 768px, 48px from 1280px.
- **Side panel:** 280px on the right from 1280px. Below that it becomes one Filters button that opens a sheet. Never a stack of controls above the content.

One page, one job: one h1, one primary action, one reason to exist.

## 3. Where a new feature goes

Never append a feature to the bottom of the page the cursor happens to be on. Decide first, and say which one you chose:

- **Same job, more detail:** a new section on that page with its own heading. Three sections per page, maximum.
- **Different job:** a new route, linked from the nav or the page that owns it.
- **Detail of one item:** its own route, or the side panel. Never a card that expands into a page inside a list.
- **A preference:** the settings route, grouped.

From two screens up, keep the screen map in `ROUTES.md` (`references/flow.md`). A route that is not in it does not exist.

A row's action sits at its right end, as a labelled button. When navigation would pass five, move account and settings into one account menu, then merge the two closest destinations.

Charts: at most five series, the accent plus greys (or one palette picked with `ui-ux-pro-max`), each labelled directly.

## 4. Spacing

Base unit 4px. These values and no others:

**4, 8, 12, 16, 24, 32, 48, 64, 96**

| Gap | Value |
| --- | --- |
| Label to its value | 4 or 8 |
| Between list items | 8 or 12 |
| Between cards | 16 or 24 |
| Between sections | 48 or 64 |

Related things sit 8 or 12 apart, unrelated things 24 or more: the gap between groups is at least twice the gap inside one. That ratio is the only thing telling the eye what belongs together, so 18px is a third rhythm nobody chose. Use `gap` on the parent or `margin-bottom` on the child, never both.

## 5. Type

Four sizes, two weights. Nothing else.

| Size / line | Used for |
| --- | --- |
| 14 / 20 | Labels, metadata, captions, badges |
| 16 / 24 | Body, list items, buttons, inputs |
| 20 / 28 | Section headings, card titles |
| 28 / 36 | The page title |

- Weights **400 and 600 only**. 600 for the page title, section headings, item names and numbers that carry meaning.
- One h1 per page, headings step down a level at a time, paragraphs max 65 characters. No text under 14px, no all-caps, no letter-spacing. Sizes come from a token, never an inline `fontSize`.

## 6. Colour

One accent, neutrals for everything else, semantic colour only for state.

```css
--ink:#1a1a1a; --ink-2:#5c5c5c; --ink-3:#6b6b6b; --line:#e5e5e5; --line-ui:#8a8a8a;
--surface:#fff; --ground:#f7f7f5;
--accent:#1f6f5c; --on-accent:#fff; --danger:#b42318; --ok:#067647;
```

- **One filled accent element per screen**, and it is the primary button. Links and the selected state use the accent as text, not as a fill. Two filled accent buttons means one is wrong, and the accent never decorates, borders or heads anything.
- A card gets a hairline border **or** a tint, not both, and no shadow. The only shadow is one soft shadow on an overlay.
- Body text at least 4.5:1 against its background, large text at least 3:1. The edge of a control (input, secondary button) is `--line-ui` at 3:1; `--line` is only for decorative hairlines. Check it, do not eyeball it.

Light only unless asked or the platform expects dark; if both exist, check contrast in both. Anything that moves respects `prefers-reduced-motion`.

## 7. Components

Do not hand-roll a control that a library already has. React with Tailwind: add shadcn/ui once. Plain HTML: one `ui.css` (section 14) and no page-specific control styles.

- Three button variants: primary, secondary, ghost. One primary per screen.
- Controls 36px tall with a mouse, 32px compact, at least 44px on touch screens (`ui.css` does this), 8px radius, 12px horizontal padding, a 2px accent focus ring at 2px offset, never `outline: none` without a replacement.
- A label above every input; a placeholder is never the only label.
- 44px minimum target on touch screens (48dp on Android). One icon set, no icon-only button without a label.

## 8. States

A view is not built until all four exist.

- **Empty:** what will appear here, and the one action that creates it. Never a blank panel.
- **Loading:** skeleton blocks at the size of the real content. Not a spinner in an empty page.
- **Error:** what failed in plain words, and Retry.
- **Filled:** real content, never lorem ipsum or a round fake number, including the longest realistic string. A 90-character title wraps and does not push the row's action off screen.

## 9. Small screens

- Mobile-first. Layout breakpoints at **768** and **1280**; the one extra, 1024, is where a top bar may become a left rail (`ui.css` ships the top bar).
- Under 768: the panel becomes a sheet behind a Filters button, tables become stacked rows with labels, the nav becomes a top bar. Content is never hidden at a small size, only reflowed.
- Nothing scrolls sideways except an intentional table or gallery. Look at 390px and 1280px before calling a screen done.

## 10. Plain HTML: the bugs to check

"Make it responsive" produces nothing. These produce diffs.

| Symptom | Fix |
| --- | --- |
| Long text overflows a flex or grid child | `min-width: 0` on the child, `minmax(0, 1fr)` on the track |
| Full-height section jumps when the mobile browser chrome hides | `100dvh`, not `100vh` |
| A text box clips or grows oddly | `min-height`, not a fixed `height` |
| Anchor links land under the sticky header | `scroll-padding-block-start` equal to the header height |
| Content under a notch or home bar | `viewport-fit=cover` in the viewport meta, then `env(safe-area-inset-*)` |
| Doubled padding between sections | one grouping device, and check selector specificity between a class-based section and an element-based button |

## 11. Android

Same discipline, Material 3, dp.

- `Scaffold` with a small `TopAppBar` and a `NavigationBar` of five destinations at most, or a `NavigationRail` from 600dp. Content inside the scaffold's padding, never behind the bars.
- One screen, one destination in the `NavHost`; a new feature is a new destination or section, never another `Column` at the bottom of the home screen.
- Material 3 components only: `Button`, `FilledTonalButton`, `TextButton`, one `Card` style, `ListItem`, one `TextField` style, `FilterChip`, `ModalBottomSheet`.
- 4, 8, 12, 16, 24, 32, 48, 64dp and nothing else: 16dp screen and card padding, 48dp touch targets, text in `sp` never `dp`.
- Five theme type styles and `MaterialTheme.colorScheme` only, no hard-coded colours, dynamic colour off, and empty, loading and error states on every screen.

## 12. The checklist

In a review with no code change, lines 1 to 3 are n/a. Lines 6 to 11 are the floor and cannot be waived. The rest can be, with the reason written next to the result.

A line passes only on rendered evidence taken after the last change: a screenshot, computed style or real output. Source code is not evidence, and "fixed" without a new screenshot is a fail. Force each state to see it (empty the data, slow or stop the network).

For non-web work, mark lines that cannot apply as "n/a" with the reason, and also check the platform file and the main-task walk in `flow.md`.

Screenshot the rendered page at 390px and 1280px first (built-in browser; simulator or emulator for apps) and look at both. No screenshot, no pass: say what could not be checked. Then run every line, and paste the result as `Checklist: 13/13` or `Checklist: 11/13, failing 4 and 8`.

1. Every new feature had a named route or section before any code was written.
2. Nothing was appended to a page without its own heading or route.
3. Every padding, margin and gap is on the scale: I searched those properties in the diff for 10, 15, 18, 20, 30 and 40px and found none.
4. No font size outside the four, no weight outside 400 and 600.
5. Exactly one filled accent element, and it is the primary action.
6. Every control is a library component or a wrapper around one.
7. Every view has empty, loading, error and filled states, with real content in them.
8. A visible focus ring, a label on every input, alt text on every image.
9. At 390px and 1280px nothing clips, nothing scrolls sideways, the panel collapses.
10. Body text contrast is at least 4.5:1.
11. The longest realistic string in every row, title and button wraps instead of overflowing.
12. No tell from section 1, unless the brief asked for it.
13. **The squint test:** blurred or at 20% zoom, I can still name the primary element, the secondary element and the major groups, in order.

## 13. The same screen, twice

A job list. Same data, same features.

**Bad:** search, filters, an eight-column table, one job's description inline, the saved list and an add-job form, all on one page, everything 14px at weight 400, gaps of 10, 15 and 18px, no states, and the primary action a form at the bottom.

**Good:** `/jobs` lists, `/jobs/:id` reads one job, adding one is a dialog from the single accent button. Nav 64px, a 1040px column, filters in a 280px panel that becomes a sheet under 1280px. Rows 64px: name 16/600, company 14/400 in secondary ink, 8px inside a row, 12px between, one hairline, an empty state, skeleton rows, an error with Retry.

Not decoration: the good version decided what each region was for before it drew anything.

## 14. `ui.css` for plain HTML

Copy `references/ui.css` from this skill into the project root, link it in every page, and write no page-specific control styles. It carries the tokens above plus `.nav`, `.shell` (add an `<aside>` child to get the side panel), `.card`, `.btn` with its three variants, `.field`, `.row`, `table`, `dialog`, `.empty`, `.error`, `.skeleton` and the focus ring.

## 15. References and other skills

- Before laying out a screen type you have not built in this project, find a reference: search for a live product or pattern close to this one, and use `references/REFERENCES.md` for general ones. Name it, say what you are copying (structure and behaviour, not brand or text), and use only pages you actually opened.
- Entries marked "HTTP only" or "No" there were not read.
- `ui-ux-pro-max` is a lookup for palettes, fonts and UX checks. Where it or `frontend-design` suggests something these rules forbid, these rules win unless the user asked for it.
- `impeccable`, if you have it, downloads and runs its own program: use it only when the user asks.
- Run `user-flow` before this skill: it owns journey breakdown, seams, failure states and naming consistency (`FLOW.md`).
- Decks and Word documents belong to slidecraft and doccraft, not this skill.

## 16. Gotchas

One line per failure actually seen, added with section 17.

- A visual fix reported as done while the screen was unchanged.
- Input borders drawn with the decorative hairline colour, invisible at 1.3:1.

## 17. Learning from feedback

When the user corrects a design choice and it applies beyond this project, propose one line for this file (with a number or a yes/no check) and add it after they agree.
