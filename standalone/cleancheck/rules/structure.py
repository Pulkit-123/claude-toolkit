"""Structural rules for Python: FUNC_COMPLEX, NEST_DEEP, ARGS_MANY."""

import ast

from models import Finding, ParsedFile, is_suppressed

from rules.ast_utils import FuncNode, iter_functions

_BRANCH_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.With,
    ast.AsyncWith,
    ast.match_case,
)

_COMPREHENSION_NODES = (
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
)

_NEST_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.Match,
)


def _node_complexity(node: ast.AST) -> int:
    """Return the cyclomatic complexity increment for a single AST node."""
    if isinstance(node, _BRANCH_NODES):
        return 1
    if isinstance(node, ast.BoolOp):
        return max(0, len(node.values) - 1)
    if isinstance(node, _COMPREHENSION_NODES):
        return sum(len(gen.ifs) for gen in node.generators)
    return 0


def _cyclomatic_complexity(func: FuncNode) -> int:
    """Compute cyclomatic complexity of a function excluding nested defs."""
    complexity = 1
    stack: list[ast.AST] = list(ast.iter_child_nodes(func))
    while stack:
        current = stack.pop()
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        complexity += _node_complexity(current)
        stack.extend(ast.iter_child_nodes(current))
    return complexity


def _max_nesting_depth(
    node: ast.AST,
    depth: int = 0,
    is_elif: bool = False,
) -> tuple[int, int]:
    """Return (max_depth, line_of_max_depth) within a function body."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return (0, 0)

    next_depth = depth
    if isinstance(node, _NEST_NODES) and not is_elif:
        next_depth = depth + 1

    best = (next_depth, getattr(node, "lineno", 0))
    for child in ast.iter_child_nodes(node):
        child_is_elif = (
            isinstance(node, ast.If)
            and isinstance(child, ast.If)
            and len(node.orelse) == 1
            and child is node.orelse[0]
        )
        cand = _max_nesting_depth(child, next_depth, child_is_elif)
        if cand[0] > best[0]:
            best = cand
    return best


def _count_parameters(func: FuncNode, is_method: bool) -> int:
    """Count parameters of a function, excluding leading self/cls on methods."""
    args = func.args
    positional = list(args.posonlyargs) + list(args.args)
    if is_method and positional and positional[0].arg in ("self", "cls"):
        positional = positional[1:]
    count = len(positional) + len(args.kwonlyargs)
    count += 1 if args.vararg is not None else 0
    count += 1 if args.kwarg is not None else 0
    return count


def _check_function(
    pf: ParsedFile, qual: str, func: FuncNode, is_method: bool
) -> list[Finding]:
    """Run complexity, nesting, and argument-count checks on one function."""
    found: list[Finding] = []
    comp_limit = pf.config.limit("func_complex")
    complexity = _cyclomatic_complexity(func)
    if complexity > comp_limit and not is_suppressed(
        pf.lines, "FUNC_COMPLEX", func.lineno
    ):
        found.append(
            Finding(
                path=pf.rel_path,
                line=func.lineno,
                rule="FUNC_COMPLEX",
                name=qual,
                message=f"Function '{qual}' has complexity {complexity} (limit {comp_limit})",
            )
        )

    nest_limit = pf.config.limit("nest_deep")
    max_depth, max_line = max(
        (_max_nesting_depth(stmt) for stmt in func.body),
        default=(0, func.lineno),
    )
    if max_depth > nest_limit and not is_suppressed(
        pf.lines, "NEST_DEEP", max_line, func.lineno
    ):
        found.append(
            Finding(
                path=pf.rel_path,
                line=max_line or func.lineno,
                rule="NEST_DEEP",
                name=qual,
                message=f"Function '{qual}' has nesting depth {max_depth} (limit {nest_limit})",
            )
        )

    args_limit = pf.config.limit("args_many")
    param_count = _count_parameters(func, is_method)
    if param_count > args_limit and not is_suppressed(
        pf.lines, "ARGS_MANY", func.lineno
    ):
        found.append(
            Finding(
                path=pf.rel_path,
                line=func.lineno,
                rule="ARGS_MANY",
                name=qual,
                message=f"Function '{qual}' has {param_count} parameters (limit {args_limit})",
            )
        )
    return found


def check_structure(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Check Python functions for FUNC_COMPLEX, NEST_DEEP, and ARGS_MANY."""
    findings: list[Finding] = []
    for pf in parsed_files:
        if pf.is_js or pf.tree is None:
            continue
        for qual, func, is_method in iter_functions(pf.tree):
            findings.extend(_check_function(pf, qual, func, is_method))
    return findings
