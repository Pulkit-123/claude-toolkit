"""Approximate size checks for JavaScript and TypeScript files."""

import re

from models import Finding, ParsedFile, is_suppressed

_FUNC_DECL_RE = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*(?:<[^>]*>\s*)?\("
)
_ARROW_FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::\s*[^=]+)?=>\s*\{"
)
_METHOD_RE = re.compile(
    r"^\s*(?:public\s+|private\s+|protected\s+|static\s+|async\s+)*([A-Za-z_$][\w$]*)\s*\([^;]*\)\s*(?::\s*[^{]+)?\s*\{"
)
_CONTROL_KEYWORDS = frozenset(
    {"if", "for", "while", "switch", "catch", "else", "try", "function"}
)


def _match_func_start(line: str) -> str | None:
    """Return function name if line starts a JS/TS function or method with a brace."""
    if "{" not in line:
        return None
    for pattern in (_FUNC_DECL_RE, _ARROW_FUNC_RE):
        match = pattern.match(line)
        if match:
            return match.group(1)
    method_match = _METHOD_RE.match(line)
    if method_match and method_match.group(1) not in _CONTROL_KEYWORDS:
        return method_match.group(1)
    return None


_STRIP_TOKEN_RE = re.compile(
    r"/\*.*?\*/"
    r"|(/\*.*)"
    r"|//.*"
    r'|"(?:\\.|[^"\\])*"'
    r"|'(?:\\.|[^'\\])*'"
    r"|`(?:\\.|[^`\\])*`"
)


def _strip_comments_and_strings(
    line: str, in_block_comment: bool = False
) -> tuple[str, bool]:
    """Remove simple JS strings, // comments, and /* */ block comments."""
    if in_block_comment:
        if "*/" not in line:
            return ("", True)
        line = line.split("*/", 1)[1]

    opened_block = False

    def _replace(match: re.Match[str]) -> str:
        nonlocal opened_block
        if match.group(1) is not None:
            opened_block = True
        return ""

    cleaned = _STRIP_TOKEN_RE.sub(_replace, line)
    return (cleaned, opened_block)


def _measure_brace_span(lines: list[str], start_idx: int) -> int:
    """Count lines from start_idx until matching closing brace returns depth to 0."""
    depth = 0
    seen_open = False
    in_block_comment = False
    for idx in range(start_idx, len(lines)):
        text, in_block_comment = _strip_comments_and_strings(
            lines[idx], in_block_comment
        )
        for ch in text:
            if ch == "{":
                depth += 1
                seen_open = True
            elif ch == "}" and seen_open:
                depth -= 1
                if depth == 0:
                    return idx - start_idx + 1
    return len(lines) - start_idx


def check_js_ts(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Check JS/TS files for FILE_LONG and approximate FUNC_LONG."""
    findings: list[Finding] = []
    for pf in parsed_files:
        if not pf.is_js:
            continue
        _check_js_file_length(pf, findings)
        _check_js_func_lengths(pf, findings)
    return findings


def _check_js_file_length(pf: ParsedFile, findings: list[Finding]) -> None:
    """Report approximate FILE_LONG for JS/TS files."""
    limit = pf.config.limit("file_long")
    count = len(pf.lines)
    if count > limit and not is_suppressed(pf.lines, "FILE_LONG", 1):
        findings.append(
            Finding(
                path=pf.rel_path,
                line=1,
                rule="FILE_LONG",
                name="<file>",
                message=f"File has {count} lines (limit {limit}, approximate)",
            )
        )


def _check_js_func_lengths(pf: ParsedFile, findings: list[Finding]) -> None:
    """Report approximate FUNC_LONG for JS/TS functions by brace counting."""
    limit = pf.config.limit("func_long")
    for idx, line in enumerate(pf.lines):
        name = _match_func_start(line)
        if name is None:
            continue
        span = _measure_brace_span(pf.lines, idx)
        lineno = idx + 1
        if span > limit and not is_suppressed(pf.lines, "FUNC_LONG", lineno):
            findings.append(
                Finding(
                    path=pf.rel_path,
                    line=lineno,
                    rule="FUNC_LONG",
                    name=name,
                    message=f"Function '{name}' has {span} lines (limit {limit}, approximate)",
                )
            )
