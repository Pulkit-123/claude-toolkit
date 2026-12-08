---
archetype: consulting_report
title: "Reducing Missed Collections in a City Recycling Service"
subtitle: "An example report with made-up data"
category_label: "Example Report"
author: "Operations Team"
date: "January 2026"
running_header: "Missed collections: example report"
---

Missed collections cluster at two sites and mostly come from late route changes. Fixing the
route-change handover first would address the largest share at the lowest cost.

All figures in this document are **made up** to demonstrate the layout.

<!-- body -->

# Methodology

The example assumes four collection sites observed over six months. Each missed collection is
tagged with one cause in the `incident_log` and counted once.

# Findings

Three causes account for most of the volume, summarised in <!-- ref: tbl_causes -->.

| Cause | Share of misses | Effort to fix |
|---|---|---|
| Late route changes | 46% | Low |
| Vehicle breakdown | 27% | High |
| Blocked access | 18% | Medium |

<!-- caption: table id=tbl_causes track=Table -->
Causes of missed collections (illustrative).
<!-- /caption -->

The sites differ sharply, as <!-- ref: fig_sites --> shows:

- Site A and Site B together carry most of the problem.
    - Both changed routes more than once a month.
- Site D is the control case:
    - stable routes
    - *one* assigned crew

![Bar chart of missed collections per month at four sites, falling from Site A to Site D](assets/chart.png)

<!-- caption: figure id=fig_sites track=Figure -->
Missed collections per month by site (illustrative).
<!-- /caption -->

<!-- panel: watch_out -->
The data is **invented**. Treat every number as a placeholder, not as evidence about any real service.
<!-- /panel -->

# Recommendation

Take these steps in order:

1. Freeze routes 24 hours before collection.
2. Send changes to crews in one daily message.
3. Review misses weekly with both site leads.

See the [service handbook](https://example.com/handbook) for the current process.

<!-- appendix: A "Site Detail" -->

The wide table below gives the per-site view.

<!-- landscape -->
| Site | Routes | Changes per month | Crews | Missed per month | Main cause | Owner |
|---|---|---|---|---|---|---|
| Site A | 12 | 9 | 3 | 62 | Route changes | Lead 1 |
| Site B | 10 | 7 | 3 | 48 | Route changes | Lead 2 |
| Site C | 9 | 3 | 2 | 35 | Breakdown | Lead 3 |
| Site D | 8 | 1 | 2 | 21 | Access | Lead 4 |

<!-- caption: table id=tbl_sites track=Table -->
Per-site detail (illustrative).
<!-- /caption -->
<!-- /landscape -->

# References

Example Standards Body. (2025). A made-up reference used to show the layout.
