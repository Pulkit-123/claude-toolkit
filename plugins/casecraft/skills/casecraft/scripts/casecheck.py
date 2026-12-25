#!/usr/bin/env python3
"""Read a case PDF into pages, and check case notes against it.

  casecheck.py extract CASE.pdf [--out DIR]
  casecheck.py check NOTES.md DIR
"""
import argparse
import ast
import json
import operator
import re
import subprocess
import sys
from pathlib import Path

TARGET, CEILING = 1 / 3, 1 / 2
SHORT_CASE = 2000  # below this many words the length ceiling only warns
EXHIBIT = re.compile(r"^\s*(Exhibit|Table|Figure|Appendix)\s+(\d+[A-Za-z]?|[A-Z])\b", re.MULTILINE | re.IGNORECASE)
PAGE_REF = re.compile(r"\bpp?\.\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*")
NUMBER = re.compile(r"(?<![A-Za-z\d])\d(?:[\d,]*\d)?(?:\.\d+)?")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", re.IGNORECASE)


def exhibit_name(kind, label):
    return f"{kind.title()} {label.upper()}"


def extract(pdf, out):
    out.mkdir(parents=True, exist_ok=True)
    run = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=False)
    if run.returncode:
        sys.exit(f"Could not read {pdf}: {run.stderr.strip()}")
    pages = run.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    exhibits, thin, images = {}, [], []
    for n, text in enumerate(pages, 1):
        found = [exhibit_name(*m) for m in EXHIBIT.findall(text)]
        for name in found:
            exhibits.setdefault(name, []).append(n)
        if len(text.split()) < 80:
            thin.append(n)
        if found or n in thin:
            images.append(n)
    for n in images:
        subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", str(n), "-l", str(n),
                        str(pdf), str(out / "page")], check=True)
    body = "".join(f"=== PAGE {n} ===\n{t}\n" for n, t in enumerate(pages, 1))
    (out / "pages.txt").write_text(body, encoding="utf-8")
    info = {"pages": len(pages), "words": sum(len(t.split()) for t in pages),
            "exhibits": exhibits, "thin_pages": thin, "image_pages": images}
    (out / "case.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1))
    if pages and len(thin) > len(pages) / 2:
        print("WARNING: most pages have little text (scan?). Read the page images.")


def load(folder):
    info = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    parts = re.split(r"^=== PAGE (\d+) ===$", (folder / "pages.txt").read_text(encoding="utf-8"), flags=re.MULTILINE)
    return info, {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def cited_pages(line):
    pages = set()
    for ref in PAGE_REF.findall(line):
        for lo, hi in re.findall(r"(\d+)(?:\s*[-–]\s*(\d+))?", ref):
            pages.update(range(int(lo), int(hi or lo) + 1))
    return pages


SCALES = {"k": 1e3, "thousand": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9,
          "lakh": 1e5, "crore": 1e7}
# "800k" and "1.2M" must be attached, so "600 m" (metres) is left alone
SCALED = re.compile(r"(?<![A-Za-z\d])(\d(?:[\d,]*\d)?(?:\.\d+)?)(?:(k|M|mn|bn)\b|\s*(thousand|million|billion|lakh|crore)\b)")


def expand(text):
    """Write 800k or 1.2 million as the full number."""
    return SCALED.sub(lambda m: f"{float(m[1].replace(',', '')) * SCALES[(m[2] or m[3]).lower()]:.0f}", text)


def numbers(text):
    return {float(n.replace(",", "")) for n in NUMBER.findall(expand(text))}


def evaluate(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.left), evaluate(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.operand))
    raise ValueError("only + - * / ** and numbers are allowed")


def split_calcs(line):
    """The line without its (calc: ...) parts, and the expressions in them."""
    rest, expressions = "", []
    line = re.sub(r"<!--\s*calc:(.*?)-->", r"(calc:\1)", line)
    while (start := line.find("(calc:")) >= 0:
        depth, end = 0, start
        for end in range(start, len(line)):
            depth += {"(": 1, ")": -1}.get(line[end], 0)
            if not depth:
                break
        expressions.append(line[start + 6:end if not depth else None].strip())
        rest += line[:start] + " "
        line = line[end + 1:]
    return rest + line, expressions


def figures(line):
    """Numbers in a line that claim something about the case."""
    line = PAGE_REF.sub(" ", split_calcs(line)[0])
    line = EXHIBIT_MENTION.sub(" ", line)
    line = re.sub(r"^\s*(\d+[.)]|#+\s*[\d.]*)\s", " ", line)
    return numbers(line)


EXHIBIT_MENTION = re.compile(r"\b(?:Exhibits?|Tables?|Figures?|Appendix|Question|Q|Section|Part)\s*\d+[A-Za-z]?\b", re.IGNORECASE)


# unit conversions: per cent, months, thousand, lakh, million, crore
CONSTANTS = {1.0, 10.0, 12.0, 100.0, 1000.0, 1e5, 1e6, 1e7}


def calc_result(expr, known, derived=()):
    """Value of a (calc: ...) expression whose inputs come from the case."""
    expr = expr.replace(",", "")
    value = evaluate(ast.parse(expr, mode="eval").body)
    unknown = {x for x in numbers(expr) - known - CONSTANTS if not any(matches(x, v) for v in derived)}
    if unknown:
        raise ValueError(f"inputs not in the case: {sorted(unknown)}")
    return value


def matches(figure, value):
    places = len(f"{figure:.10f}".rstrip("0").partition(".")[2])
    if any(abs(round(v, places) - figure) < 1e-9 for v in (value, value * 100)):
        return True
    # a big number may be quoted rounded: 1,234,567 as 1.23 million
    return abs(figure) >= 1000 and abs(figure - value) <= 0.005 * abs(value)


def check_line(where, line, pages, known, derived):
    cited = cited_pages(line)
    fails = [f"{where}: page {p} does not exist" for p in sorted(cited - set(pages))]
    pool = set().union(*(numbers(pages[p]) for p in cited if p in pages)) if cited else known
    computed = []
    for expr in split_calcs(line)[1]:
        try:
            computed.append(calc_result(expr, known, derived + computed))
        except (ValueError, SyntaxError, ZeroDivisionError) as err:
            return fails + [f"{where}: bad calculation ({err})"]
    for figure in sorted(figures(line) - pool):
        # a result worked out elsewhere in the notes may be quoted again
        if any(matches(figure, value) for value in computed + derived):
            continue
        source = f"on p. {sorted(cited)}" if cited else "in the case (add a (calc: ...) if you derived it)"
        fails.append(f"{where}: {figure:g} is not {source}")
    return fails


def derived_values(notes, known):
    values = []
    for line in notes.splitlines():
        for expr in split_calcs(line)[1]:
            try:
                values.append(calc_result(expr, known, values))
            except (ValueError, SyntaxError, ZeroDivisionError):
                pass  # reported by check_line
    return values


def sections(notes):
    result, title = {}, ""
    for n, line in enumerate(notes.splitlines(), 1):
        if line.startswith("## "):
            title = line[3:].strip().lower()
        result.setdefault(title, []).append((n, line))
    return result


def is_item(line):
    text = line.strip()
    if text.startswith("|"):
        return not re.fullmatch(r"[|\s:-]+", text)
    return bool(re.match(r"(?:[-*]|\d+[.)])\s", text))


def core_without_page(lines):
    items = [(n, t) for n, t in lines if is_item(t)]
    table = [n for n, t in items if t.strip().startswith("|")]
    return [f"line {n}: core fact has no page reference" for n, t in items
            if n != (table[0] if table else None) and not cited_pages(t)]


def check_coverage(lines, info):
    text = "\n".join(t for _, t in lines)
    if not text:
        return ["no '## Coverage' section"]
    missing = sorted(set(range(1, info["pages"] + 1)) - cited_pages(text))
    fails = [f"coverage: page {p} is not listed" for p in missing]
    named = {exhibit_name(*m) for m in EXHIBIT.findall(re.sub(r"^[\s|*-]+", "", text, flags=re.MULTILINE))}
    named |= {exhibit_name(*m) for m in re.findall(r"(Exhibit|Table|Figure|Appendix)\s+(\d+[A-Za-z]?|[A-Z])\b", text, re.IGNORECASE)}
    return fails + [f"coverage: {e} is not listed" for e in info["exhibits"] if e not in named]


def prose_words(lines):
    """Words to read: not diagram source, hidden workings, table pipes or #."""
    count, fenced = 0, False
    for _, text in lines:
        if text.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            count += sum(any(c.isalnum() for c in w) for w in re.sub(r"<!--.*?-->", " ", text).split())
    return count


def check(notes, info, pages):
    """Return (failures, warnings) for the notes text."""
    known = set().union(*map(numbers, pages.values()))
    # a case that says 60% may be calculated with as 0.6
    shares = {float(n) / 100 for text in pages.values() for n in PERCENT.findall(text)}
    parts, derived = sections(notes), derived_values(notes, known | shares)
    fails, words = [], 0
    for title, lines in parts.items():
        if title.startswith("coverage"):
            continue
        for n, line in lines:
            fails += check_line(f"line {n}", line, pages, known, derived + sorted(shares))
        if not title.startswith("class sheet"):
            words += prose_words(lines)
    core = next((v for k, v in parts.items() if k.startswith("core facts")), None)
    fails += core_without_page(core) if core else ["no '## Core facts' section"]
    fails += check_coverage(next((v for k, v in parts.items() if k.startswith("coverage")), []), info)
    share = words / max(info["words"], 1)
    message = f"length: {words} words, {share:.0%} of the case's {info['words']}"
    warns = []
    if share > CEILING and info["words"] >= SHORT_CASE:
        warns.append(f"{message} (over the {CEILING:.0%} default ceiling: cut repetition, or say why it is needed)")
    elif share > TARGET:  # includes a short case above the ceiling
        warns.append(f"{message} (target {TARGET:.0%})")
    else:
        warns.append(f"{message}, within target")
    return fails, warns


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("extract")
    one.add_argument("pdf", type=Path)
    one.add_argument("--out", type=Path)
    two = sub.add_parser("check")
    two.add_argument("notes", type=Path)
    two.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "extract":
        if not args.pdf.is_file():
            sys.exit(f"No file at {args.pdf}")
        extract(args.pdf, args.out or args.pdf.with_name(args.pdf.stem + "_casecraft"))
        return 0
    info, pages = load(args.folder)
    fails, warns = check(args.notes.read_text(encoding="utf-8"), info, pages)
    for line in warns:
        print("note ", line)
    for line in fails:
        print("FAIL ", line)
    print("All checks passed" if not fails else f"{len(fails)} problem(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
