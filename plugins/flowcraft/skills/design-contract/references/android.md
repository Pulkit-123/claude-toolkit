# Android apps

Use with SKILL.md section 11 (Material 3, dp, one destination per screen).

- Window width classes: compact under 600dp, medium 600 to 839dp, expanded 840dp and up.
- Navigation bar (bottom) when width or height is compact; navigation rail otherwise. `NavigationSuiteScaffold` does this.
- Compact: one pane. Expanded: list and detail side by side.
- Touch targets at least 48dp. Text in `sp`, never under 12sp.
- Contrast 4.5:1 for text, 3:1 for icons and other non-text.
- Every swipe action also has a visible control.
- Colour: generate one Material 3 scheme (light and dark) from a single seed, default `#1f6f5c`; hex values live only in the theme file.
- Type, five styles only: `headlineSmall` (screen title), `titleMedium` (section), `bodyLarge` (content), `bodyMedium` (secondary), `labelLarge` (buttons).
- Back: use `BackHandler` / `OnBackPressedCallback` / `PredictiveBackHandler`; never override `onBackPressed` or catch `KEYCODE_BACK`. Intercept back only when there is unsaved work or an open overlay.
- Check: emulator screenshots at a phone width and, if tablets matter, above 840dp.
