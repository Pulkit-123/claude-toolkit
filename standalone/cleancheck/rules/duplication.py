"""Duplicate function body detection (DUP_BODY) across all scanned files."""

import ast
import hashlib
from collections import defaultdict

from models import Finding, ParsedFile, is_suppressed

from rules.ast_utils import FuncNode, iter_functions


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    """Return function body without a leading string docstring."""
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _body_line_span(body: list[ast.stmt]) -> int:
    """Return line span of the given statement list."""
    if not body:
        return 0
    start = body[0].lineno
    end = max(getattr(stmt, "end_lineno", stmt.lineno) or stmt.lineno for stmt in body)
    return end - start + 1


def _collect_local_names(func: FuncNode, body: list[ast.stmt]) -> dict[str, str]:
    """Map parameter and assigned local variable names to canonical placeholders."""
    mapping: dict[str, str] = {}

    def _add(name: str) -> None:
        if name not in mapping:
            mapping[name] = f"_v{len(mapping)}"

    for arg in (
        list(func.args.posonlyargs) + list(func.args.args) + list(func.args.kwonlyargs)
    ):
        _add(arg.arg)
    if func.args.vararg:
        _add(func.args.vararg.arg)
    if func.args.kwarg:
        _add(func.args.kwarg.arg)

    for stmt in body:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                _add(node.id)
    return mapping


def _serialize_node(node: ast.AST, var_map: dict[str, str]) -> str:
    """Serialize an AST node into a normalized string without line numbers."""
    if isinstance(node, ast.Name):
        ident = var_map.get(node.id, node.id)
        return f"Name({ident})"
    parts = [type(node).__name__]
    for field_name, value in ast.iter_fields(node):
        if field_name == "ctx":
            continue
        if isinstance(value, ast.AST):
            parts.append(f"{field_name}={_serialize_node(value, var_map)}")
        elif isinstance(value, list):
            items = ",".join(
                _serialize_node(v, var_map) if isinstance(v, ast.AST) else repr(v)
                for v in value
            )
            parts.append(f"{field_name}=[{items}]")
        else:
            parts.append(f"{field_name}={value!r}")
    return f"{parts[0]}({','.join(parts[1:])})"


def _hash_function_body(func: FuncNode, min_lines: int) -> tuple[str, int] | None:
    """Return (sha256_hash, span_lines) or None if body is shorter than min_lines."""
    body = _strip_docstring(func.body)
    span = _body_line_span(body)
    if span < min_lines:
        return None
    var_map = _collect_local_names(func, body)
    serialized = ";".join(_serialize_node(stmt, var_map) for stmt in body)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return (digest, span)


def _emit_bucket_findings(
    locations: list[tuple[ParsedFile, str, int, int]],
) -> list[Finding]:
    """Emit DUP_BODY findings for a hash bucket with 2+ locations."""
    found: list[Finding] = []
    for pf, qual, lineno, span in locations:
        if is_suppressed(pf.lines, "DUP_BODY", lineno):
            continue
        others = [
            f"{o_pf.rel_path}:{o_line}"
            for o_pf, _, o_line, _ in locations
            if not (o_pf.rel_path == pf.rel_path and o_line == lineno)
        ]
        preview = ", ".join(others[:2])
        if len(others) > 2:
            preview += f" (+{len(others) - 2} more)"
        found.append(
            Finding(
                path=pf.rel_path,
                line=lineno,
                rule="DUP_BODY",
                name=qual,
                message=f"Function '{qual}' ({span} lines) duplicates body at {preview}",
            )
        )
    return found


def check_duplication(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Detect identical normalised function bodies across all scanned Python files."""
    buckets: dict[str, list[tuple[ParsedFile, str, int, int]]] = defaultdict(list)

    for pf in parsed_files:
        if pf.is_js or pf.tree is None:
            continue
        min_lines = pf.config.limit("dup_min_lines")
        for qual, func, _ in iter_functions(pf.tree):
            hashed = _hash_function_body(func, min_lines)
            if hashed is not None:
                digest, span = hashed
                buckets[digest].append((pf, qual, func.lineno, span))

    findings: list[Finding] = []
    for locations in buckets.values():
        if len(locations) >= 2:
            findings.extend(_emit_bucket_findings(locations))
    return findings
