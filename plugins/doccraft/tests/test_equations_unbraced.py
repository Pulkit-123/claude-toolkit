"""Unbraced scripts take a single character, as in LaTeX."""

from dsl.equations import MATH_NS, latex_to_omml


def _texts(el):
    return [t.text for t in el.iter(f"{{{MATH_NS}}}t")]


def test_unbraced_subscript_takes_one_digit():
    omml = latex_to_omml("x_10")
    sub = omml.find(f".//{{{MATH_NS}}}sSub/{{{MATH_NS}}}sub")
    assert _texts(sub) == ["1"]
    assert _texts(omml) == ["x", "1", "0"]


def test_braced_subscript_keeps_all_digits():
    omml = latex_to_omml("x_{10}")
    sub = omml.find(f".//{{{MATH_NS}}}sSub/{{{MATH_NS}}}sub")
    assert _texts(sub) == ["10"]
