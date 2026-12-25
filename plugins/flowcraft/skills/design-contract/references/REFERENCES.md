# UI reference library (checked 2026-12-17)

"Verified" means: the page or repo was opened and answered (WebFetch, or curl for HTTP status and the GitHub API for licence). "HTTP only" means the URL returned 200 but its content was not read. "No" means it could not be confirmed.

| Screen type | Reference | URL | What to copy from it | Licence / cost | Verified |
|---|---|---|---|---|---|
| App shell / navigation | shadcn/ui blocks (dashboard-01, sidebar-07, sidebar-03) | https://ui.shadcn.com/blocks | Sidebar + header + data-table dashboard layout; collapsible icon sidebar; submenus | MIT code, free ("Open Source. Free forever.") | Yes (page; MIT from repo LICENSE) |
| App shell / navigation, dashboard | Tabler admin dashboard UI kit (Bootstrap) | https://github.com/tabler/tabler | Plain-HTML/Bootstrap dashboard shell, navbar, cards, tables, 100+ example pages | MIT, free | Yes (GitHub API; repo page blocked for WebFetch, read via curl) |
| Forms, errors, confirmation, "not found", "service unavailable" pages | GOV.UK Design System patterns | https://design-system.service.gov.uk/patterns/ | Plain, accessible form and error patterns; check-answers; confirmation; step-by-step navigation | Content OGL v3.0; govuk-frontend code MIT; free | Yes (page; repo licence via GitHub API) |
| Lists, filters, detail, empty/error states | Cloudscape (AWS) patterns | https://cloudscape.design/patterns/ | Resource management: table, card and split views; resource details; filtering; empty states; error handling; side navigation | Components repo Apache-2.0; site has no stated content licence; free | Yes (page; repo licence via GitHub API) |
| Lists, filters, dashboards, navigation | Shopify Polaris patterns | https://shopify.dev/docs/api/polaris (old polaris.shopify.com/patterns redirects here) | Index tables, filtering, empty states, settings-style forms | Free; code licence not confirmed this run | Partly: page loads via redirect; licence No |
| Design system: navigation, lists, empty states | GitHub Primer | https://primer.style/ | Primer tokens and components (GitHub's UI); the homepage did not list nav or list patterns, so use the component docs | Primer CSS repo MIT, free | Partly: page loads; no nav or list patterns on the homepage |
| Lists, filters, dashboards, states (full pattern set) | Atlassian Design System | https://atlassian.design/ | Patterns for navigation, lists, empty states and forms | Free; licence not checked | HTTP only |
| Mobile / Android | Material 3 (Google) | https://m3.material.io/ | Navigation bar and rail, list and card patterns, empty and loading states, Android-appropriate components | Free docs; licence not checked | HTTP only |
| Mobile / iOS / Mac | Apple Human Interface Guidelines | https://developer.apple.com/design/human-interface-guidelines/ | Tab bars, sidebars, lists, sheets, empty states; Mac sidebar and toolbar layouts | Free; Apple developer terms | HTTP only |
| Plain HTML pages | Bootstrap 5.3 examples | https://getbootstrap.com/docs/5.3/examples/ | Plain-HTML page templates (sidebars, dashboards, forms) | Bootstrap is MIT; not checked on this page | HTTP only |
| Plain HTML pages (classless) | Pico CSS | https://picocss.com/ | Minimal styling for simple portal pages with little markup | MIT, free (GitHub API) | HTTP only (page); licence yes |
| Real app: Android, list + saved items + settings | Now in Android (Google sample) | https://github.com/android/nowinandroid | Modular feature screens: for-you feed, topic detail, bookmarks (saved items), search, settings | Apache-2.0, free; code is actively maintained | Yes (GitHub API; repo page blocked for WebFetch, read via curl) |
| Pattern gallery (app screens) | Mobbin | https://mobbin.com/ | Screen-by-screen library of real app flows (list, filter, detail, onboarding) | Freemium; free tier and sign-in not confirmed | HTTP only (homepage and pricing page return 200; content not read) |
| Real app: job tracker / job board | jobsync (ManmeetSinghJohal) | https://github.com/ManmeetSinghJohal/jobsync | Job-search listing with advanced filters and recommendations | MIT, free; last push 2024-07 (may be stale) | Yes (GitHub API) |
| Real app: job tracker (React) | grep-jobs (natelee3) | https://github.com/natelee3/grep-jobs | Saved-jobs dashboard with card and detail views and "applied" marking; needs FindWork API key | No licence file, so reuse of code is not permitted; last push 2021 | Yes (repo page 200 and API) |
| Real app: job board (Next.js) | mploy-app (monashcoding) | https://github.com/monashcoding/mploy-app (now redirects to https://github.com/monashcoding/jobs-board) | URL-driven search and filters on a Next.js App Router job board | MIT per search snippet only | No: API lookup returned nothing; not read |

## Writing down a design system

[awesome-design-md](https://github.com/VoltAgent/awesome-design-md): examples that explain design intent, specify components and name what not to do. Read for the method; do not import their palettes or token tables, and check each entry's terms: the repository root is MIT, but some entries (Pro files, community examples) have their own. Samples do not replace the state checks.

## Top 5 picks

1. **shadcn/ui blocks** for the app shell, sidebar and dashboard (MIT, copy-friendly).
2. **Cloudscape patterns** for list, table, filter, detail and empty-state rules.
3. **GOV.UK Design System patterns** for forms, errors and plain pages.
4. **Now in Android** for a real list, bookmarks (saved items) and settings structure on Android.
5. **Tabler** for a ready plain-HTML and Bootstrap dashboard shell.

## Not verified

- Content of the Atlassian, Material 3, Apple HIG and Bootstrap pages (HTTP 200 only).
- Mobbin's free tier and whether sign-in is needed.
- Shopify Polaris code licence (the repo lookup returned nothing).
- Licences for Material 3, Apple HIG, Atlassian and Bootstrap examples page.
- Carbon patterns: https://carbondesignsystem.com/patterns/ returned HTTP 404 (curl and WebFetch), so it is excluded.
- mploy-app licence and content.
- WebFetch was blocked for github.com and picocss.com, so their pages were checked with curl and the GitHub API only.
