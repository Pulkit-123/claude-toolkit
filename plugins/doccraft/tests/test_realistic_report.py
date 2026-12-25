"""Realistic multi-section report and regression tests for features added to the content IR."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.shared import Pt
from dsl import content_ir
from dsl.equations import MATH_NS, latex_to_omml
from lxml import etree
from qa.validate import validate_docx

ASSETS_DIR = Path(__file__).parent / "fixtures"

REALISTIC_REPORT = """---
archetype: technical_report
title: "Battery Degradation and Thermal Forecasting"
subtitle: "Q4 Engineering Review"
category_label: "Technical Report"
author: "A. Author"
date: "December 2026"
summary_mode: executive_summary
toc: true
list_of_figures: true
list_of_tables: true
page_size: letter
caption_size: 11
running_header: "Battery Thermal Forecasting"
---

Pack temperatures above $45^\\circ$C accelerate capacity fade by 1.8x<!-- footnote: Internal cell-cycling dataset, Lot 2026-B. --> across the fleet.

<!-- body -->

# Thermal Model

Cell resistance scales from $10 to $20 and follows $R(T) = R_0 + \\alpha \\cdot T_i^2$.
A baseline allowance of $ 50 and $k = 0.04$ keeps margin within spec<!-- comment: author="PA" Verify k against Q3 lab logs. -->.

$$\\frac{\\sum_{i=1}^{n} \\sqrt{x_i}}{n}$$

$$f(x) = x^2 \\text{ for all } x > 0$$

- Measure pack voltage at $t = 0$<!-- footnote: Calibrated at 25 C ambient. -->
  1. Record open-circuit voltage
  2. Log cell-to-cell delta<!-- comment: Confirm sensor accuracy. -->

<!-- panel: rule -->
Keep peak cell delta below $5^\\circ$C<!-- footnote: Safety limit per Pack Spec v3. --> during fast charge.

1. Pre-cool pack before DC fast charge
2. Cap current above $42^\\circ$C
<!-- /panel -->

## Telemetry Summary

See <!-- ref: tbl_metrics --> and <!-- ref: fig_perf --> for the fleet breakdown.

| Metric | Baseline | Stress |
|---|---|---|
| Peak Temp ($^\\circ$C) | 38.4 | 46.1 |
| Capacity Fade (%)<!-- footnote: Measured after 500 cycles. --> | 4.2 | 7.6 |

<!-- caption: table id=tbl_metrics track=Table -->
Fleet thermal and degradation metrics across cycling regimes.
<!-- /caption -->

![Thermal fade curve across cycling regimes](assets/test_chart.png)

<!-- caption: figure id=fig_perf track=Figure -->
Measured capacity fade versus peak cell temperature.
<!-- /caption -->

<!-- appendix: A "Model Equations" -->

The simplified Arrhenius term is $A \\cdot \\exp(-E_a / (R \\cdot T))$.

<!-- landscape -->
| Pack ID | Chemistry | Cycles | Peak Temp | Fade (%) | Status |
|---|---|---|---|---|---|
| P-101 | NMC-811 | 500 | 38.4 | 4.2 | Pass |
| P-102 | NMC-811 | 500 | 46.1 | 7.6 | Watch |
<!-- /landscape -->
"""


def test_realistic_multi_section_report_builds_and_validates(tmp_path):
    builder = content_ir.build_document_from_ir(REALISTIC_REPORT, base_dir=ASSETS_DIR)
    out = builder.save(tmp_path / "realistic_report.docx")

    result = validate_docx(str(out))
    assert result.ok, result.errors
    assert builder.document.styles["Caption"].font.size == Pt(11)
    assert builder.document.sections[-1].orientation == WD_ORIENT.LANDSCAPE

    omaths = list(builder.document.element.body.iter(f"{{{MATH_NS}}}oMath"))
    assert len(omaths) >= 8

    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
        assert "word/footnotes.xml" in names
        assert "word/comments.xml" in names
        footnotes_xml = etree.fromstring(zf.read("word/footnotes.xml"))
        assert len(footnotes_xml.findall(qn("w:footnote"))) == 6  # 2 separators + 4 notes
        comments_xml = zf.read("word/comments.xml")
        assert b"Verify k against Q3 lab logs." in comments_xml
        assert b"Confirm sensor accuracy." in comments_xml


def test_inline_math_currency_and_spaced_dollar_before_equation():
    text = (
        '---\narchetype: memo\ntitle: "Currency"\n---\n'
        "Costs $10 to $20 and $\\alpha + x_i^2$. Also $ 50 and $x^2$.\n"
    )
    builder = content_ir.build_document_from_ir(text)
    omaths = list(builder.document.element.body.iter(f"{{{MATH_NS}}}oMath"))
    assert len(omaths) == 2
    full_text = " ".join(p.text for p in builder.document.paragraphs)
    assert "$10 to $20" in full_text
    assert "$ 50" in full_text


def test_equation_text_command_preserves_spaces():
    omath = latex_to_omml(r"\text{for all } x")
    texts = [el.text for el in omath.iter(f"{{{MATH_NS}}}t")]
    assert "for all " in texts


def test_equation_empty_braces_builds_valid_box_with_e_child():
    omath = latex_to_omml("{}")
    boxes = list(omath.iter(f"{{{MATH_NS}}}box"))
    assert len(boxes) == 1
    assert boxes[0].find(f"{{{MATH_NS}}}e") is not None


def test_multiline_footnote_and_comment_and_unknown_inline_directive():
    text = (
        '---\narchetype: memo\ntitle: "Multiline"\n---\n'
        'Claim<!-- footnote: Source A,\npage 4. --> and note<!-- comment: author="PA" Line 1\nLine 2. -->.\n'
    )
    builder = content_ir.build_document_from_ir(text)
    part_xml = next(
        rel.target_part.element
        for rel in builder.document.part.rels.values()
        if rel.reltype.endswith("/footnotes")
    )
    fn_texts = ["".join(el.itertext()) for el in part_xml.findall(qn("w:footnote"))]
    assert any("Source A," in t and "page 4." in t for t in fn_texts)

    bad = '---\narchetype: memo\ntitle: "Bad"\n---\nText<!-- unknown: x -->.\n'
    with pytest.raises(content_ir.ContentIRError, match="inline directive"):
        content_ir.build_document_from_ir(bad)


def test_sectpr_and_trpr_schema_order(tmp_path):
    text = (
        '---\narchetype: consulting_report\ntitle: "Order"\ntoc: true\nsummary_mode: none\n---\n'
        "<!-- body -->\n\n## H\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
        "<!-- caption: table id=t1 track=Table -->\nCap\n<!-- /caption -->\n"
    )
    builder = content_ir.build_document_from_ir(text)
    out = builder.save(tmp_path / "order.docx")
    assert validate_docx(str(out)).ok

    sect_pr = builder.document.sections[0]._sectPr
    sect_tags = [etree.QName(c).localname for c in sect_pr]
    assert sect_tags.index("pgNumType") < sect_tags.index("cols")
    assert sect_tags.index("pgNumType") < sect_tags.index("docGrid")

    tr_pr = builder.document.tables[0].rows[0]._tr.find(qn("w:trPr"))
    tr_tags = [etree.QName(c).localname for c in tr_pr]
    assert tr_tags.index("cantSplit") < tr_tags.index("tblHeader")


def test_comment_author_without_text_raises():
    text = '---\narchetype: memo\ntitle: "EmptyComment"\n---\nClaim<!-- comment: author="PA" -->.\n'
    with pytest.raises(ValueError, match="comment text cannot be empty"):
        content_ir.build_document_from_ir(text)
