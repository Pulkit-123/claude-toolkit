"""Import graph rules: IMPORT_CYCLE and LAYER_BREAK."""

import ast

from models import Finding, ParsedFile, is_suppressed

ImportEdge = tuple[ParsedFile, ParsedFile, int]


def _is_package_init(pf: ParsedFile) -> bool:
    """Return True if ParsedFile is an __init__.py package file."""
    return pf.rel_path == "__init__.py" or pf.rel_path.endswith("/__init__.py")


def _package_parts(pf: ParsedFile) -> list[str]:
    """Return the package path parts for a Python module."""
    if not pf.module_name:
        return []
    parts = pf.module_name.split(".")
    return parts if _is_package_init(pf) else parts[:-1]


def _is_type_checking_if(node: ast.If) -> bool:
    """Return True if an ast.If guard is `if TYPE_CHECKING:`."""
    test = node.test
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return True
    return bool(isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


_COMPOUND_STMT_NODES = (
    (ast.Try, ast.With, ast.AsyncWith, ast.For, ast.AsyncFor, ast.TryStar)
    if hasattr(ast, "TryStar")
    else (ast.Try, ast.With, ast.AsyncWith, ast.For, ast.AsyncFor)
)


def _iter_runtime_imports(tree: ast.Module) -> list[ast.Import | ast.ImportFrom]:
    """Collect import nodes outside `if TYPE_CHECKING:` blocks."""
    imports: list[ast.Import | ast.ImportFrom] = []

    def _visit(stmts: list[ast.stmt]) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                imports.append(stmt)
            elif isinstance(stmt, ast.If) and not _is_type_checking_if(stmt):
                _visit(stmt.body)
                _visit(stmt.orelse)
            elif isinstance(stmt, _COMPOUND_STMT_NODES):
                _visit(getattr(stmt, "body", []))
                _visit(getattr(stmt, "orelse", []))
                for handler in getattr(stmt, "handlers", []):
                    _visit(handler.body)
                _visit(getattr(stmt, "finalbody", []))

    _visit(tree.body)
    return imports


def _resolve_candidate(
    name: str, mod_map: dict[str, ParsedFile], prefix: str
) -> ParsedFile | None:
    """Resolve a dotted module name against mod_map, optionally under a root prefix."""
    candidates = [name] if not prefix else [name, f"{prefix}.{name}"]
    for cand in candidates:
        parts = cand.split(".")
        while parts:
            probe = ".".join(parts)
            if probe in mod_map:
                return mod_map[probe]
            parts.pop()
    return None


def _resolve_relative_import(
    pf: ParsedFile,
    node: ast.ImportFrom,
    mod_map: dict[str, ParsedFile],
) -> list[tuple[ParsedFile, int]]:
    """Resolve a relative ImportFrom node to local ParsedFile targets."""
    targets: list[tuple[ParsedFile, int]] = []
    pkg = _package_parts(pf)
    up = node.level - 1
    if up > len(pkg):
        return targets
    base_parts = pkg[: len(pkg) - up]
    mod_base = ".".join(base_parts + ([node.module] if node.module else []))
    for alias in node.names:
        full = f"{mod_base}.{alias.name}" if mod_base else alias.name
        hit = mod_map.get(full) or (mod_map.get(mod_base) if mod_base else None)
        if hit is not None and hit.module_name != pf.module_name:
            targets.append((hit, node.lineno))
    return targets


def _resolve_import_node(
    pf: ParsedFile,
    node: ast.Import | ast.ImportFrom,
    mod_map: dict[str, ParsedFile],
    non_pkg_roots: set[str],
) -> list[tuple[ParsedFile, int]]:
    """Resolve an Import or ImportFrom node to local ParsedFile targets."""
    top = pf.module_name.split(".")[0] if "." in pf.module_name else ""
    prefix = top if top in non_pkg_roots else ""

    if isinstance(node, ast.ImportFrom) and node.level > 0:
        return _resolve_relative_import(pf, node, mod_map)

    if isinstance(node, ast.Import):
        names = [alias.name for alias in node.names]
    else:
        mod_name = node.module or ""
        names = [
            f"{mod_name}.{alias.name}" if mod_name else alias.name
            for alias in node.names
        ]

    targets: list[tuple[ParsedFile, int]] = []
    for name in names:
        hit = _resolve_candidate(name, mod_map, prefix)
        if hit is not None and hit.module_name != pf.module_name:
            targets.append((hit, node.lineno))
    return targets


def _build_edges(
    parsed_files: list[ParsedFile],
) -> tuple[dict[str, ParsedFile], list[ImportEdge]]:
    """Build local module map and directed import edges."""
    mod_map = {
        pf.module_name: pf
        for pf in parsed_files
        if not pf.is_js and pf.tree is not None and pf.module_name
    }
    pkg_roots = {pf.module_name for pf in mod_map.values() if _is_package_init(pf)}
    non_pkg_roots = {
        pf.module_name.split(".")[0]
        for pf in mod_map.values()
        if "." in pf.module_name and pf.module_name.split(".")[0] not in pkg_roots
    }

    edges: list[ImportEdge] = []
    for pf in mod_map.values():
        assert pf.tree is not None
        seen_targets: set[str] = set()
        for imp in _iter_runtime_imports(pf.tree):
            for tgt, lineno in _resolve_import_node(pf, imp, mod_map, non_pkg_roots):
                if tgt.module_name not in seen_targets:
                    seen_targets.add(tgt.module_name)
                    edges.append((pf, tgt, lineno))
    return mod_map, edges


def _record_cycle(
    path: list[str],
    lines: list[int],
    lineno: int,
    seen: set[tuple[str, ...]],
    cycles: list[tuple[tuple[str, ...], int]],
) -> None:
    """Add a closed path as a canonical cycle (rotated to start at its smallest module)."""
    min_idx = min(range(len(path)), key=lambda i: path[i])
    canon = tuple(path[min_idx:] + path[:min_idx])
    if canon not in seen:
        seen.add(canon)
        cycles.append((canon, lines[min_idx] if min_idx < len(lines) else lineno))


def _find_cycles(
    adj: dict[str, list[tuple[str, int]]],
) -> list[tuple[tuple[str, ...], int]]:
    """Find unique elementary cycles as ((m0, m1, ...), first_edge_lineno)."""
    seen_cycles: set[tuple[str, ...]] = set()
    cycles: list[tuple[tuple[str, ...], int]] = []

    def _dfs(
        start: str, curr: str, path: list[str], lines: list[int], on_path: set[str]
    ) -> None:
        for nxt, lineno in adj.get(curr, []):
            if nxt == start:
                _record_cycle(path, lines, lineno, seen_cycles, cycles)
            elif nxt not in on_path and nxt > start:
                on_path.add(nxt)
                path.append(nxt)
                lines.append(lineno)
                _dfs(start, nxt, path, lines, on_path)
                lines.pop()
                path.pop()
                on_path.remove(nxt)

    for node in sorted(adj):
        _dfs(node, node, [node], [], {node})
    return cycles


def _match_layer(pf: ParsedFile, layers: dict[str, tuple[str, ...]]) -> str | None:
    """Return the longest matching layer key for a module."""
    best: str | None = None
    for layer in layers:
        if (
            pf.module_name == layer
            or pf.module_name.startswith(f"{layer}.")
            or pf.rel_path.startswith(f"{layer}/")
        ) and (best is None or len(layer) > len(best)):
            best = layer
    return best


def _check_layer_edge(src: ParsedFile, tgt: ParsedFile, lineno: int) -> Finding | None:
    """Return a LAYER_BREAK Finding if an import edge violates [layers] config."""
    layers = src.config.layers
    if not layers:
        return None
    src_layer = _match_layer(src, layers)
    tgt_layer = _match_layer(tgt, layers)
    if not src_layer or not tgt_layer or src_layer == tgt_layer:
        return None
    if tgt_layer in layers.get(src_layer, ()):
        return None
    if is_suppressed(src.lines, "LAYER_BREAK", lineno):
        return None
    return Finding(
        path=src.rel_path,
        line=lineno,
        rule="LAYER_BREAK",
        name=f"{src_layer}->{tgt_layer}",
        message=f"Layer '{src_layer}' may not import '{tgt_layer}' ({tgt.module_name})",
    )


def check_imports(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Check Python modules for IMPORT_CYCLE and LAYER_BREAK."""
    mod_map, edges = _build_edges(parsed_files)
    adj: dict[str, list[tuple[str, int]]] = {}
    for src, tgt, lineno in edges:
        adj.setdefault(src.module_name, []).append((tgt.module_name, lineno))

    findings: list[Finding] = []
    for cycle, lineno in _find_cycles(adj):
        head_pf = mod_map[cycle[0]]
        if not is_suppressed(head_pf.lines, "IMPORT_CYCLE", lineno):
            chain = " -> ".join([*cycle, cycle[0]])
            findings.append(
                Finding(
                    path=head_pf.rel_path,
                    line=lineno,
                    rule="IMPORT_CYCLE",
                    name="->".join(cycle),
                    message=f"Circular import: {chain}",
                )
            )

    for src, tgt, lineno in edges:
        hit = _check_layer_edge(src, tgt, lineno)
        if hit is not None:
            findings.append(hit)
    return findings
