"""Shared AST traversal helpers for Python rule modules."""

import ast
from collections.abc import Iterator

FuncNode = ast.FunctionDef | ast.AsyncFunctionDef


def iter_functions(
    node: ast.AST,
    prefix: str = "",
    in_class: bool = False,
) -> Iterator[tuple[str, FuncNode, bool]]:
    """Yield (qualname, func_node, is_method) for all functions in an AST."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qual = f"{prefix}.{child.name}" if prefix else child.name
            yield (qual, child, in_class)
            yield from iter_functions(child, qual, in_class=False)
        elif isinstance(child, ast.ClassDef):
            qual = f"{prefix}.{child.name}" if prefix else child.name
            yield from iter_functions(child, qual, in_class=True)
        else:
            yield from iter_functions(child, prefix, in_class)
