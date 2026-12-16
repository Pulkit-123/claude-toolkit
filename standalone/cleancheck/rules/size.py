"""Size rules for Python files: FILE_LONG and FUNC_LONG."""

from models import Finding, ParsedFile, is_suppressed

from rules.ast_utils import iter_functions


def check_size(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Check Python files for FILE_LONG and FUNC_LONG."""
    findings: list[Finding] = []
    for pf in parsed_files:
        if pf.is_js or pf.tree is None:
            continue
        _check_file_length(pf, findings)
        _check_func_lengths(pf, findings)
    return findings


def _check_file_length(pf: ParsedFile, findings: list[Finding]) -> None:
    """Report FILE_LONG if line count exceeds configured limit."""
    limit = pf.config.limit("file_long")
    count = len(pf.lines)
    if count > limit and not is_suppressed(pf.lines, "FILE_LONG", 1):
        findings.append(
            Finding(
                path=pf.rel_path,
                line=1,
                rule="FILE_LONG",
                name="<file>",
                message=f"File has {count} lines (limit {limit})",
            )
        )


def _check_func_lengths(pf: ParsedFile, findings: list[Finding]) -> None:
    """Report FUNC_LONG for functions exceeding configured line limit."""
    assert pf.tree is not None
    limit = pf.config.limit("func_long")
    for qual, node, _ in iter_functions(pf.tree):
        end = node.end_lineno or node.lineno
        length = end - node.lineno + 1
        if length > limit and not is_suppressed(pf.lines, "FUNC_LONG", node.lineno):
            findings.append(
                Finding(
                    path=pf.rel_path,
                    line=node.lineno,
                    rule="FUNC_LONG",
                    name=qual,
                    message=f"Function '{qual}' has {length} lines (limit {limit})",
                )
            )
