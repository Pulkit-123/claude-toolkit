# Content IR: the input format

YAML frontmatter, then ordinary Markdown, plus HTML-comment directives for what Markdown
cannot say. It doubles as a draft a person can review before it becomes a Word file.

## Frontmatter

Only `archetype` and `title` are required.

```yaml
---
archetype: consulting_report   # consulting_report | academic_report | whitepaper |
                               # technical_report | memo | decision_memo | executive_brief
title: "Title"
subtitle: "..."                # optional, cover page
category_label: "..."          # optional, cover page
author: "..."                  # optional
date: "January 2026"           # optional
toc: true                      # default: true for reports, false for memos and briefs
summary_mode: executive_summary   # abstract | executive_summary | none
list_of_figures: false
list_of_tables: false
page_size: letter              # letter | a4
caption_size: 11              # caption size in pt (6 to 24); default 11, same as body
page_numbers: true             # default false for memo, decision_memo, executive_brief
running_header: "..."          # optional; no header by default
memo_to: "..."                 # memo / decision_memo: To, From, Date, Subject block
memo_from: "..."
memo_subject: "..."
---
```

`memo` and `decision_memo` have no cover page; without `memo_to` the title is a heading.

## Body

Plain Markdown: `#` to `####` headings, paragraphs, **bold**, _italic_, `code`, links,
hard line breaks, tables, bulleted and numbered lists (three levels; each numbered list
restarts) and standalone images. Block quotes, code blocks and raw HTML are errors:
nothing is dropped silently.

| Directive | Meaning |
|---|---|
| `<!-- body -->` | Front matter ends, body starts. Paragraphs before it form the abstract / executive summary (write no heading; it is added). Required when `toc`, a summary or a list of figures/tables is on. |
| `<!-- appendix: A "Title" -->` | Appendix heading. |
| `<!-- caption: table id=ID track=Table -->` text `<!-- /caption -->` | Directly after a table: numbered caption. |
| `<!-- caption: figure id=ID track=Figure -->` text `<!-- /caption -->` | Directly after an image. Required, as is the image's alt text. |
| `<!-- ref: ID -->` | Inline live cross-reference ("Table 2"). Never type the number by hand. |
| `<!-- panel: VARIANT -->` ... `<!-- /panel -->` | Callout box: `rule`, `worked_example`, `watch_out` or `info`. Paragraphs and lists only. |
| `<!-- landscape -->` ... `<!-- /landscape -->` | One wide table (and optional caption) on a landscape page. |
| `<!-- footnote: text -->` | Inline Word footnote. |
| `<!-- comment: text -->` | Inline Word comment; optional `author="name"` before the text. |

Equations: `$...$` inline, `$$...$$` as its own paragraph (native Word math; unsupported commands are errors). A dollar amount such as `$10 to $20` stays plain text.

A comment that is not a directive (for example `<!-- TODO -->`) is ignored; a mistyped directive is an error.

Ids start with a letter, use letters, digits and underscore, 40 characters at most. A
duplicate id or a reference to a missing id is an error.

References: a `## References` heading followed by plain paragraphs (a static list).

Image paths are relative to the `.md` file. Quote paths containing spaces like this:
`![alt](<my charts/a.png>)`.

## Not supported

Live citations, decimal heading numbering, tables inside panels,
nested directives.

A full example: `demo/example_report.md` in the plugin folder.
