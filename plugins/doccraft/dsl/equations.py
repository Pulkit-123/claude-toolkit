"""Native Word OMML equations from a small LaTeX subset.

Supports fractions (\\frac), subscripts/superscripts (_ and ^), square roots
(\\sqrt), n-ary operators with limits (\\sum, \\prod, \\int), Greek letters,
common operators/relations, \\text{...}, and \\left...\\right brackets.
Unsupported commands or malformed syntax raise EquationError rather than
rendering silently wrong.
"""

from __future__ import annotations

from dataclasses import dataclass

from lxml import etree

MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

_GREEK = {
    "alpha": "\u03b1", "beta": "\u03b2", "gamma": "\u03b3", "delta": "\u03b4",
    "epsilon": "\u03b5", "varepsilon": "\u03b5", "zeta": "\u03b6", "eta": "\u03b7",
    "theta": "\u03b8", "vartheta": "\u03d1", "iota": "\u03b9", "kappa": "\u03ba",
    "lambda": "\u03bb", "mu": "\u03bc", "nu": "\u03bd", "xi": "\u03be",
    "pi": "\u03c0", "rho": "\u03c1", "sigma": "\u03c3", "tau": "\u03c4",
    "upsilon": "\u03c5", "phi": "\u03c6", "varphi": "\u03d5", "chi": "\u03c7",
    "psi": "\u03c8", "omega": "\u03c9",
    "Gamma": "\u0393", "Delta": "\u0394", "Theta": "\u0398", "Lambda": "\u039b",
    "Xi": "\u039e", "Pi": "\u03a0", "Sigma": "\u03a3", "Upsilon": "\u03a5",
    "Phi": "\u03a6", "Psi": "\u03a8", "Omega": "\u03a9",
}

_SYMBOLS = {
    **_GREEK,
    "times": "\u00d7", "div": "\u00f7", "cdot": "\u00b7", "pm": "\u00b1",
    "mp": "\u2213", "ast": "\u2217", "circ": "\u2218", "infty": "\u221e",
    "partial": "\u2202", "nabla": "\u2207", "ldots": "\u2026", "cdots": "\u22ef",
    "leq": "\u2264", "le": "\u2264", "geq": "\u2265", "ge": "\u2265",
    "neq": "\u2260", "ne": "\u2260", "approx": "\u2248", "equiv": "\u2261",
    "sim": "\u223c", "propto": "\u221d", "in": "\u2208", "notin": "\u2209",
    "subset": "\u2282", "subseteq": "\u2286", "supset": "\u2283", "supseteq": "\u2287",
    "to": "\u2192", "rightarrow": "\u2192", "leftarrow": "\u2190",
    "leftrightarrow": "\u2194", "Rightarrow": "\u21d2", "Leftarrow": "\u21d0",
    "Leftrightarrow": "\u21d4", "iff": "\u21d4", "implies": "\u21d2",
    "forall": "\u2200", "exists": "\u2203",
    "{": "{", "}": "}", ",": "\u2009", ";": "\u2005", ":": "\u2005",
    " ": " ", "quad": "\u2001", "qquad": "\u2001\u2001",
}

_FUNCTIONS = frozenset({
    "sin", "cos", "tan", "cot", "sec", "csc",
    "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "log", "ln", "exp", "lim", "max", "min", "sup", "inf", "det", "arg",
})

_NARY = {"sum": "\u2211", "prod": "\u220f", "int": "\u222b"}
_BINARY_BREAKS = frozenset({"=", "+", "-", "<", ">"})
_BINARY_CMDS = frozenset({
    "times", "div", "cdot", "pm", "mp", "leq", "le", "geq", "ge",
    "neq", "ne", "approx", "equiv", "sim", "propto", "in", "notin",
    "subset", "subseteq", "supset", "supseteq", "to", "rightarrow",
    "leftarrow", "leftrightarrow", "Rightarrow", "Leftarrow",
    "Leftrightarrow", "iff", "implies",
})


class EquationError(ValueError):
    """Raised when a LaTeX equation uses unsupported commands or invalid syntax."""


@dataclass(frozen=True)
class _Tok:
    kind: str  # "cmd" | "lbrace" | "rbrace" | "lbrack" | "rbrack" | "sub" | "sup" | "text"
    value: str


def _m(tag: str, **attribs) -> etree._Element:
    el = etree.Element(f"{{{MATH_NS}}}{tag}", nsmap={"m": MATH_NS})
    for k, v in attribs.items():
        el.set(f"{{{MATH_NS}}}{k}", v)
    return el


def _math_run(text: str, *, upright: bool = False) -> etree._Element:
    r = _m("r")
    if upright:
        rpr = _m("rPr")
        rpr.append(_m("sty", val="p"))
        r.append(rpr)
    t = _m("t")
    if text != text.strip():
        t.set(XML_SPACE, "preserve")
    t.text = text
    r.append(t)
    return r


def _read_command(latex: str, pos: int) -> tuple[_Tok, int]:
    n = len(latex)
    if pos >= n:
        raise EquationError("trailing backslash in equation")
    if latex[pos].isalpha():
        start = pos
        while pos < n and latex[pos].isalpha():
            pos += 1
        return _Tok("cmd", latex[start:pos]), pos
    return _Tok("cmd", latex[pos]), pos + 1


def _starts_number(latex: str, pos: int, tokens: list[_Tok]) -> bool:
    if latex[pos].isdigit():
        return True
    if latex[pos] != "." or pos + 1 >= len(latex) or not latex[pos + 1].isdigit():
        return False
    return not tokens or tokens[-1] not in (_Tok("cmd", "left"), _Tok("cmd", "right"))


def _read_number(latex: str, pos: int) -> tuple[_Tok, int]:
    start = pos
    n = len(latex)
    while pos < n and latex[pos].isdigit():
        pos += 1
    if pos < n and latex[pos] == "." and pos + 1 < n and latex[pos + 1].isdigit():
        pos += 1
        while pos < n and latex[pos].isdigit():
            pos += 1
    return _Tok("text", latex[start:pos]), pos


def _tokenize(latex: str) -> list[_Tok]:
    tokens: list[_Tok] = []
    i, n = 0, len(latex)
    punct = {"{": "lbrace", "}": "rbrace", "[": "lbrack", "]": "rbrack", "_": "sub", "^": "sup"}
    while i < n:
        ch = latex[i]
        if ch.isspace():
            while i < n and latex[i].isspace():
                i += 1
            tokens.append(_Tok("space", " "))
        elif ch == "\\":
            tok, i = _read_command(latex, i + 1)
            tokens.append(tok)
        elif ch in punct:
            tokens.append(_Tok(punct[ch], ch))
            i += 1
        elif _starts_number(latex, i, tokens):
            tok, i = _read_number(latex, i)
            tokens.append(tok)
        else:
            tokens.append(_Tok("text", ch))
            i += 1
    return tokens


def _is_degree_run(el: etree._Element) -> bool:
    if el.tag != f"{{{MATH_NS}}}r":
        return False
    t = el.find(f"{{{MATH_NS}}}t")
    return t is not None and t.text == _SYMBOLS["circ"]


class _Parser:
    def __init__(self, tokens: list[_Tok]):
        self.tokens = tokens
        self.pos = 0

    def _skip_space(self) -> None:
        while self.pos < len(self.tokens) and self.tokens[self.pos].kind == "space":
            self.pos += 1

    def peek(self) -> _Tok | None:
        self._skip_space()
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def advance(self) -> _Tok:
        self._skip_space()
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, kind: str, msg: str) -> _Tok:
        tok = self.peek()
        if tok is None or tok.kind != kind:
            raise EquationError(msg)
        return self.advance()

    def parse_all(self) -> list[etree._Element]:
        items = self._parse_seq(stop_kinds=frozenset())
        if self.peek() is not None:
            raise EquationError(f"unexpected '{self.peek().value}' in equation")
        return items

    def _parse_seq(self, *, stop_kinds: frozenset[str], stop_right: bool = False) -> list[etree._Element]:
        items: list[etree._Element] = []
        while (tok := self.peek()) is not None:
            if tok.kind in stop_kinds:
                break
            if stop_right and tok.kind == "cmd" and tok.value == "right":
                break
            items.append(self._parse_scripted_atom())
        return items

    def _parse_group(self) -> list[etree._Element]:
        tok = self.peek()
        if tok is None:
            raise EquationError("unexpected end of equation; expected argument")
        if tok.kind == "lbrace":
            self.advance()
            inner = self._parse_seq(stop_kinds=frozenset({"rbrace"}))
            self._expect("rbrace", "unclosed '{' in equation")
            return inner
        if tok.kind == "text" and len(tok.value) > 1:
            # Unbraced script takes one character (LaTeX: x_10 is x_1 then 0).
            self.pos += 1
            self.tokens[self.pos - 1 : self.pos] = [_Tok("text", tok.value[0]), _Tok("text", tok.value[1:])]
            self.pos -= 1
        return [self._parse_atom()]

    def _parse_sub_sup(self) -> tuple[list[etree._Element] | None, list[etree._Element] | None]:
        scripts: dict[str, list[etree._Element] | None] = {"sub": None, "sup": None}
        labels = {"sub": "subscript", "sup": "superscript"}
        while (tok := self.peek()) is not None and tok.kind in scripts:
            self.advance()
            if scripts[tok.kind] is not None:
                raise EquationError(f"duplicate {labels[tok.kind]} without braces")
            scripts[tok.kind] = self._parse_group()
        return scripts["sub"], scripts["sup"]

    def _parse_scripted_atom(self) -> etree._Element:
        tok = self.peek()
        base = None if (tok is not None and tok.kind in ("sub", "sup")) else self._parse_atom()
        sub, sup = self._parse_sub_sup()
        if sub is None and sup is None:
            return base
        return self._build_script(base, sub, sup)

    @staticmethod
    def _build_script(base: etree._Element | None, sub: list[etree._Element] | None, sup: list[etree._Element] | None) -> etree._Element:
        if base is None and sub is None and sup is not None and len(sup) == 1 and _is_degree_run(sup[0]):
            return _math_run("\u00b0")
        tag = "sSubSup" if (sub is not None and sup is not None) else ("sSub" if sub is not None else "sSup")
        el = _m(tag)
        e = _m("e")
        if base is not None:
            e.append(base)
        el.append(e)
        if sub is not None:
            sub_el = _m("sub")
            sub_el.extend(sub)
            el.append(sub_el)
        if sup is not None:
            sup_el = _m("sup")
            sup_el.extend(sup)
            el.append(sup_el)
        return el

    def _parse_atom(self) -> etree._Element:
        tok = self.peek()
        if tok is None:
            raise EquationError("unexpected end of equation")
        if tok.kind == "lbrace":
            self.advance()
            inner = self._parse_seq(stop_kinds=frozenset({"rbrace"}))
            self._expect("rbrace", "unclosed '{' in equation")
            return self._wrap_box(inner)
        if tok.kind in ("sub", "sup"):
            raise EquationError(f"'{tok.value}' has no base expression")
        if tok.kind == "rbrace":
            raise EquationError("unexpected '}' in equation")
        if tok.kind == "cmd":
            return self._parse_command()
        self.advance()
        return _math_run(tok.value)

    @staticmethod
    def _wrap_box(items: list[etree._Element]) -> etree._Element:
        if len(items) == 1:
            return items[0]
        box = _m("box")
        e = _m("e")
        e.extend(items)
        box.append(e)
        return box

    def _parse_command(self) -> etree._Element:
        cmd = self.advance().value
        if cmd == "frac":
            return self._parse_frac()
        if cmd == "sqrt":
            return self._parse_sqrt()
        if cmd in _NARY:
            return self._parse_nary(_NARY[cmd])
        if cmd == "left":
            return self._parse_delimited()
        if cmd == "right":
            raise EquationError("unexpected '\\right' without matching '\\left'")
        if cmd == "text":
            return self._parse_text()
        if cmd in _FUNCTIONS:
            return _math_run(cmd, upright=True)
        if cmd in _SYMBOLS:
            return _math_run(_SYMBOLS[cmd])
        raise EquationError(f"unsupported LaTeX command: \\{cmd}")

    def _parse_frac(self) -> etree._Element:
        num = _m("num")
        num.extend(self._parse_group())
        den = _m("den")
        den.extend(self._parse_group())
        f = _m("f")
        f.append(num)
        f.append(den)
        return f

    def _parse_sqrt(self) -> etree._Element:
        deg_items: list[etree._Element] | None = None
        if self.peek() is not None and self.peek().kind == "lbrack":
            self.advance()
            deg_items = self._parse_seq(stop_kinds=frozenset({"rbrack"}))
            self._expect("rbrack", "unclosed '[' in \\sqrt")
        rad = _m("rad")
        if deg_items is None:
            pr = _m("radPr")
            pr.append(_m("degHide", val="1"))
            rad.append(pr)
        deg = _m("deg")
        if deg_items is not None:
            deg.extend(deg_items)
        e = _m("e")
        e.extend(self._parse_group())
        rad.extend([deg, e])
        return rad

    def _parse_nary(self, chr_val: str) -> etree._Element:
        sub, sup = self._parse_sub_sup()
        nary = _m("nary")
        pr = _m("naryPr")
        pr.append(_m("chr", val=chr_val))
        if sub is None:
            pr.append(_m("subHide", val="1"))
        if sup is None:
            pr.append(_m("supHide", val="1"))
        nary.append(pr)
        sub_el, sup_el, e_el = _m("sub"), _m("sup"), _m("e")
        if sub is not None:
            sub_el.extend(sub)
        if sup is not None:
            sup_el.extend(sup)
        nxt = self.peek()
        if nxt is not None and not self._is_nary_stop(nxt):
            e_el.append(self._parse_scripted_atom())
        nary.extend([sub_el, sup_el, e_el])
        return nary

    @staticmethod
    def _is_nary_stop(tok: _Tok) -> bool:
        if tok.kind in ("rbrace", "rbrack"):
            return True
        if tok.kind == "text" and tok.value in _BINARY_BREAKS:
            return True
        return tok.kind == "cmd" and (tok.value in _BINARY_CMDS or tok.value == "right")

    def _read_delim_char(self) -> str:
        tok = self.peek()
        if tok is None:
            raise EquationError("expected delimiter after \\left or \\right")
        self.advance()
        if tok.kind == "cmd" and tok.value in ("{", "}"):
            return tok.value
        if tok.kind in ("lbrack", "rbrack") or (tok.kind == "text" and tok.value in "()|."):
            return "" if tok.value == "." else tok.value
        raise EquationError(f"unsupported delimiter: {tok.value!r}")

    def _parse_delimited(self) -> etree._Element:
        beg = self._read_delim_char()
        inner = self._parse_seq(stop_kinds=frozenset(), stop_right=True)
        tok = self.peek()
        if tok is None or tok.kind != "cmd" or tok.value != "right":
            raise EquationError("unclosed '\\left' without matching '\\right'")
        self.advance()
        end = self._read_delim_char()
        d = _m("d")
        dpr = _m("dPr")
        dpr.append(_m("begChr", val=beg))
        dpr.append(_m("endChr", val=end))
        e = _m("e")
        e.extend(inner)
        d.extend([dpr, e])
        return d

    def _parse_text(self) -> etree._Element:
        self._expect("lbrace", "\\text requires '{...}'")
        chars: list[str] = []
        depth = 1
        while self.pos < len(self.tokens):
            tok = self.tokens[self.pos]
            self.pos += 1
            if tok.kind == "lbrace":
                depth += 1
                chars.append("{")
            elif tok.kind == "rbrace":
                depth -= 1
                if depth == 0:
                    return _math_run("".join(chars), upright=True)
                chars.append("}")
            elif tok.kind == "cmd" and tok.value in _SYMBOLS:
                chars.append(_SYMBOLS[tok.value])
            else:
                chars.append(tok.value)
        raise EquationError("unclosed '{' in \\text")


def latex_to_omml(latex: str, *, display: bool = False) -> etree._Element:
    """Convert a LaTeX math string into an OMML <m:oMath> or <m:oMathPara> element."""
    stripped = latex.strip()
    if not stripped:
        raise EquationError("equation cannot be empty")
    tokens = _tokenize(stripped)
    elements = _Parser(tokens).parse_all()
    if not elements:
        raise EquationError("equation cannot be empty")
    omath = _m("oMath")
    omath.extend(elements)
    if not display:
        return omath
    para = _m("oMathPara")
    para.append(omath)
    return para


def add_equation(paragraph, latex: str, *, display: bool = False) -> etree._Element:
    """Append an OMML equation (inline or display) to `paragraph`."""
    omml = latex_to_omml(latex, display=display)
    paragraph._p.append(omml)
    return omml
