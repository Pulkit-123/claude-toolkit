"""Hygiene rules for Python: DEAD_PRIVATE and BROAD_EXCEPT."""

import ast

from models import Finding, ParsedFile, is_suppressed


def _is_private_name(name: str) -> bool:
    """Return True for single-underscore private names, excluding dunders."""
    return (
        name.startswith("_")
        and not (name.startswith("__") and name.endswith("__"))
        and name != "_"
    )


def _extract_target_names(target: ast.AST) -> list[tuple[str, int]]:
    """Extract (name, lineno) pairs from an assignment target."""
    if isinstance(target, ast.Name):
        return [(target.id, target.lineno)]
    if isinstance(target, ast.Starred):
        return _extract_target_names(target.value)
    if isinstance(target, (ast.Tuple, ast.List)):
        names: list[tuple[str, int]] = []
        for elt in target.elts:
            names.extend(_extract_target_names(elt))
        return names
    return []


def _collect_module_privates(tree: ast.Module) -> list[tuple[str, int]]:
    """Collect top-level private definitions (name, lineno) in a module."""
    defs: list[tuple[str, int]] = []
    assign_targets: list[ast.AST] = []
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if _is_private_name(stmt.name):
                defs.append((stmt.name, stmt.lineno))
        elif isinstance(stmt, ast.Assign):
            assign_targets.extend(stmt.targets)
        elif isinstance(stmt, ast.AnnAssign):
            assign_targets.append(stmt.target)

    for target in assign_targets:
        for name, lineno in _extract_target_names(target):
            if _is_private_name(name):
                defs.append((name, lineno))
    return defs


def _collect_file_external_refs(tree: ast.Module, refs: set[str]) -> None:
    """Add private names imported or accessed via attributes in one AST."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            refs.update(a.name for a in node.names if _is_private_name(a.name))
        elif isinstance(node, ast.Attribute) and _is_private_name(node.attr):
            refs.add(node.attr)


def _collect_external_refs(parsed_files: list[ParsedFile]) -> set[str]:
    """Collect private names imported or accessed via attributes across all files."""
    refs: set[str] = set()
    for pf in parsed_files:
        if not pf.is_js and pf.tree is not None:
            _collect_file_external_refs(pf.tree, refs)
    return refs


def _collect_local_loads(tree: ast.Module) -> set[str]:
    """Collect all loaded or deleted variable names in a module."""
    return {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Load, ast.Del))
    }


def _is_broad_except(handler: ast.ExceptHandler) -> str | None:
    """Return description if handler is bare except or `except Exception: pass`."""
    if handler.type is None:
        return "Bare 'except:' catches all exceptions including KeyboardInterrupt"
    if (
        isinstance(handler.type, ast.Name)
        and handler.type.id == "Exception"
        and len(handler.body) == 1
        and isinstance(handler.body[0], ast.Pass)
    ):
        return "'except Exception: pass' silently swallows errors"
    return None


def _broad_except_finding(
    pf: ParsedFile, handler: ast.ExceptHandler, scope: str, counts: dict[str, int]
) -> Finding | None:
    """Build a BROAD_EXCEPT finding named by scope and ordinal (not line number)."""
    reason = _is_broad_except(handler)
    if not reason or is_suppressed(pf.lines, "BROAD_EXCEPT", handler.lineno):
        return None
    counts[scope] = counts.get(scope, 0) + 1
    return Finding(
        path=pf.rel_path,
        line=handler.lineno,
        rule="BROAD_EXCEPT",
        name=f"{scope}#{counts[scope]}",
        message=reason,
    )


def _child_scope(scope: str, child: ast.AST) -> str:
    """Scope name for the children of `child` (a def or class opens a new scope)."""
    if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return scope
    return child.name if scope == "<module>" else f"{scope}.{child.name}"


def _handler_findings(
    pf: ParsedFile, node: ast.AST, scope: str, counts: dict[str, int]
) -> list[Finding]:
    """Zero or one BROAD_EXCEPT finding for `node` if it is a broad handler."""
    if not isinstance(node, ast.ExceptHandler):
        return []
    finding = _broad_except_finding(pf, node, scope, counts)
    return [finding] if finding else []


def _broad_except_findings(pf: ParsedFile) -> list[Finding]:
    """Find broad excepts, named by enclosing scope and ordinal."""
    found: list[Finding] = []
    counts: dict[str, int] = {}

    def visit(node: ast.AST, scope: str) -> None:
        for child in ast.iter_child_nodes(node):
            visit(child, _child_scope(scope, child))
            found.extend(_handler_findings(pf, child, scope, counts))

    assert pf.tree is not None
    visit(pf.tree, "<module>")
    return found


def check_hygiene(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Check Python files for DEAD_PRIVATE and BROAD_EXCEPT."""
    external_refs = _collect_external_refs(parsed_files)
    findings: list[Finding] = []

    for pf in parsed_files:
        if pf.is_js or pf.tree is None:
            continue
        local_loads = _collect_local_loads(pf.tree)
        for name, lineno in _collect_module_privates(pf.tree):
            unused = name not in local_loads and name not in external_refs
            if unused and not is_suppressed(pf.lines, "DEAD_PRIVATE", lineno):
                findings.append(
                    Finding(
                        path=pf.rel_path,
                        line=lineno,
                        rule="DEAD_PRIVATE",
                        name=name,
                        message=f"Private name '{name}' is never referenced",
                    )
                )
        findings.extend(_broad_except_findings(pf))

    return findings
