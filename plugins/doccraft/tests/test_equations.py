import pytest
from dsl.equations import MATH_NS, EquationError, latex_to_omml


@pytest.mark.parametrize(
    "latex",
    [
        r"\sum_{i=1}_{j=2} x_i",
        r"\sum^{n}^{m} x_i",
        r"\prod_{k=1}_{k=2} a_k",
        r"\int_{0}_{1} f(x)",
    ],
)
def test_nary_duplicate_limits_raise_equation_error(latex):
    with pytest.raises(EquationError, match="duplicate"):
        latex_to_omml(latex)


def _run_texts(el) -> list[str]:
    return [t.text for r in el.iter(f"{{{MATH_NS}}}r") if (t := r.find(f"{{{MATH_NS}}}t")) is not None]


@pytest.mark.parametrize(
    ("latex", "expected"),
    [
        ("45", ["45"]),
        ("k = 0.04", ["k", "=", "0.04"]),
        (".5", [".5"]),
    ],
)
def test_numbers_and_decimals_emit_single_math_run(latex, expected):
    omath = latex_to_omml(latex)
    assert _run_texts(omath) == expected


def test_multi_digit_base_in_superscript_is_single_run():
    omath = latex_to_omml(r"45^\circ")
    ssup = omath.find(f"{{{MATH_NS}}}sSup")
    assert ssup is not None
    assert _run_texts(ssup.find(f"{{{MATH_NS}}}e")) == ["45"]
    assert _run_texts(ssup.find(f"{{{MATH_NS}}}sup")) == ["\u2218"]


@pytest.mark.parametrize("latex", [r"^\circ", r"^{\circ}"])
def test_empty_base_degree_superscript_emits_plain_degree_sign(latex):
    omath = latex_to_omml(latex)
    assert omath.find(f"{{{MATH_NS}}}sSup") is None
    assert _run_texts(omath) == ["\u00b0"]


def test_circ_operator_with_terms_stays_ring_operator():
    omath = latex_to_omml(r"f \circ g")
    assert _run_texts(omath) == ["f", "\u2218", "g"]
