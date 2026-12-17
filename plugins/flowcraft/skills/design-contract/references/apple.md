# Mac and iPhone apps

These replace SKILL.md sections 2, 5, 6, 7 and 14 (no web shell, no px type scale, no custom buttons). Spacing, states, flow and the screenshot check still apply.

## Both
- Use system SwiftUI/AppKit controls and system text styles. No custom window frames or look-alike controls.
- Default / minimum text: macOS 13 / 10 pt; iOS 17 / 11 pt. Text must still work at 200% where the platform allows enlargement.
- System colours; check light and dark. One accent (the app tint).
- At most 2 text buttons, or 3 icon buttons, side by side. Icons are SF Symbols, with a label or accessibility label.
- Alert only for destructive actions that cannot be undone. Cancel is titled "Cancel", is not the default, and Escape cancels.
- A sheet has a visible Cancel or Done.

## Mac
- Window layout: sidebar (sections) + content, or a single pane for a small tool. Toolbar holds the screen's actions.
- Default window 900x600, minimum 600x400 (house rule); use a sidebar from two sections up.
- Sidebar visible by default; if hideable, add Show/Hide Sidebar to the View menu.
- Menu bar order: app, File, Edit, Format, View, app menus, Window, Help. Unavailable items are disabled, not hidden.
- Standard shortcuts (Cmd-C, V, S, Q, W) work; Settings opens with Cmd-, and does not repeat system settings.
- A command that needs more input ends with "…". The window resizes without clipping; open a new window only when asked for.
- Menu bar utility: the menu or popover shows current state first, then actions, then Settings and Quit. Popover about 320 pt wide, system text sizes, one number with its unit in the menu bar (house rule).

## iPhone
- 2 to 5 tabs for top-level sections; same tabs on every screen; hide them only under a modal.
- Push for drill-down (with back), sheet for a short separate task.
- Hit targets at least 44 x 44 pt. Content stays inside safe areas.

Check: simulator screenshots on the smallest and a large device; for Mac, the window at its minimum and a wide size.
