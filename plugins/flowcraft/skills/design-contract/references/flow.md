# Screen flow (all platforms)

Read before building anything with two or more screens, and before adding a feature.

## 1. Write the screen map first
Keep `ROUTES.md` in the project (screens for apps, routes for web, commands for CLI). Show it before code.

| Screen | Its one job | Reached from | Goes to | Way back |
|---|---|---|---|---|

Checks:
- Every feature in the request sits on exactly one named row.
- No screen without a "reached from"; no screen without a way back.
- The main task takes 3 steps or fewer from the first screen (house rule).
- Write the main task as a numbered path (open, find, act, confirm) and walk it in the built app before saying done. Do the same for one failure path.

## 2. Navigation
- 5 top-level destinations at most; more means regroup, not add. Labels 1 to 3 words.
- The current destination is marked. Navigation is the same on every screen.
- 2 to 4 views of the same thing: segmented control or tabs, not new destinations.
- A list item opens its detail; returning keeps the list's filters, sort and scroll position (house rule).

## 3. Web addresses and saving (house rules)
- Every screen and item has its own URL; filters and search live in the query string; refresh and the back button keep the state.
- Typed input survives an error, a back step and a failed save. Leaving with unsaved changes asks first.

## 4. Forms and steps
- One form, one job. More than one screen of fields: split into steps with "Step 2 of 4".
- 5 or fewer options: radio buttons; 6 or more: select or search box.
- Errors sit next to the field, say what to do, and keep what was typed.
- Long or risky submissions end with a review step, then a confirmation that says what happens next.

## 5. Actions and feedback
- Every action gives visible feedback. Under 0.1 s none needed; up to 1 s a subtle indicator; 1 to 10 s a loading state; over 10 s progress, plus a way to carry on or cancel.
- Reversible delete: do it and offer Undo. Irreversible: confirm, naming the thing; Cancel is never styled as the main action.
- Success message disappears after 3 to 5 s; errors stay until dealt with.

## 6. First run
- The empty first screen says what goes here and offers the one action that starts it.
- No tour longer than 3 steps (house rule); ask only for what is needed now.

## 7. Websites (content or landing pages, house rules)
- Each page answers one question and ends with one next action, styled as the only filled button.
- Order: what this is, proof or detail, the action. Header navigation and a footer on every page.
- Every page is reachable from the header or footer; URLs are short and readable.

Sources: see `SOURCES.md`.
