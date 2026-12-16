"""Built-in Python file scans for silenced checks and hard-coded secrets."""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from models import FAIL, PASS, CheckResult

SILENCED_FIX_HINT = (
    "add a brief reason after '# noqa' / '# type: ignore' or in the skip(..., reason=...)"
)
SECRETS_FIX_HINT = (
    "move hard-coded secrets to environment variables or a secret manager"
)

_NOQA_CODE = r"(?i:[A-Z]{1,6}\d+)\b"
_NOQA_RE = re.compile(
    rf"^#\s*(?i:noqa)\b(?:\s*:?\s*(?:{_NOQA_CODE}(?:(?:\s*,\s*|\s+){_NOQA_CODE})*)?)?(?P<tail>.*)$"
)
_TYPE_IGNORE_RE = re.compile(r"^#\s*type:\s*ignore\b(?:\s*\[[^\]]*\])?(?P<tail>.*)$")
_TICKET_CODE_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9]*-\d+|#\d+)$")
_WORD_TOKEN_RE = re.compile(r"\S*[A-Za-z0-9]\S*")
_IMPORTED_MODULES = frozenset({"unittest", "pytest", "pytest.mark"})

_BARE_SKIP_DECORATORS = frozenset({"unittest.skip", "pytest.mark.skip"})
_SKIP_ZERO_CALLS = frozenset(
    {"unittest.skip", "pytest.mark.skip", "pytest.skip", "self.skipTest"}
)
_SKIP_ONE_CALLS = frozenset(
    {"unittest.skipIf", "unittest.skipUnless", "pytest.mark.skipif"}
)

_PRIVATE_KEY_RE = re.compile(r"-----" + r"BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")
_TOKEN_PREFIX_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS access key", re.compile(r"\bAKIA" + r"[0-9A-Z]{16}\b")),
    ("AWS temporary key", re.compile(r"\bASIA" + r"[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghs|ghr)_" + r"[A-Za-z0-9]{20,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_" + r"[A-Za-z0-9_]{20,}\b")),
    ("Stripe live key", re.compile(r"\b(?:sk|rk)_live_" + r"[A-Za-z0-9]{16,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-" + r"[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza" + r"[0-9A-Za-z_-]{30,}\b")),
    ("API secret key", re.compile(r"\bsk-(?:proj-)?" + r"[A-Za-z0-9_-]{20,}\b")),
    ("SendGrid API key", re.compile(r"\bSG\." + r"[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b")),
)
_SECRET_VAR_RE = re.compile(r"(?i)(?:^|_)(?:password|passwd|secret|token|api_key|apikey)$")
_MIN_SECRET_LITERAL_LEN = 12
_PLACEHOLDER_WORDS = (
    "example",
    "placeholder",
    "changeme",
    "change_me",
    "your_",
    "your-",
    "<your",
    "dummy",
    "fake",
    "sample",
    "redacted",
    "replace_me",
    "insert_",
    "todo",
    "fixme",
    "not_a_secret",
    "test_only",
    "localhost",
)

Key = tuple[str, str, str, str, int]


@dataclass(frozen=True)
class ScanFinding:
    """One finding from a built-in Python file scan."""

    check: str
    rel_path: str
    kind: str
    line: int
    text: str


def _rel_path(path: Path, folder: Path) -> str:
    """Return a folder-relative posix path when possible."""
    resolved = path.resolve()
    for base in (folder, folder.resolve()):
        try:
            return resolved.relative_to(base).as_posix()
        except ValueError:
            continue
    return path.as_posix()


def _read_python_source(path: Path) -> tuple[bytes, str] | None:
    """Read a Python file as (raw_bytes, utf8_text), or None if unreadable/binary."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw:
        return None
    try:
        return raw, raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _has_reason_text(text: str) -> bool:
    """Return True if text has 2+ words or a ticket code like PROJ-123 / #123."""
    tokens = _WORD_TOKEN_RE.findall(text)
    if len(tokens) >= 2:
        return True
    if len(tokens) == 1:
        cleaned = tokens[0].strip(".,;:()[]{}")
        return bool(_TICKET_CODE_RE.match(cleaned))
    return False


def _match_silenced_comment(comment: str) -> str | None:
    """Return marker kind if comment silences a check without stating a reason."""
    noqa = _NOQA_RE.match(comment)
    if noqa:
        return None if _has_reason_text(noqa.group("tail")) else "noqa"
    type_ignore = _TYPE_IGNORE_RE.match(comment)
    if type_ignore:
        return None if _has_reason_text(type_ignore.group("tail")) else "type: ignore"
    return None


def _silenced_comments(raw: bytes, rel: str) -> list[ScanFinding]:
    """Find # noqa and # type: ignore comments without a reason using tokenize."""
    findings: list[ScanFinding] = []
    try:
        for tok in tokenize.tokenize(io.BytesIO(raw).readline):
            if tok.type != tokenize.COMMENT:
                continue
            kind = _match_silenced_comment(tok.string)
            if kind is not None:
                line = tok.start[0]
                msg = f"{rel}:{line}: # {kind} without a reason"
                findings.append(ScanFinding("silenced", rel, kind, line, msg))
    except (tokenize.TokenError, IndentationError, UnicodeDecodeError):
        return findings
    return findings


def _dotted_name(node: ast.AST) -> str:
    """Return dotted name for Name/Attribute AST nodes, else empty string."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _non_empty_reason(node: ast.AST) -> bool:
    """Return True unless node is an empty, whitespace, or single-word non-ticket literal."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return _has_reason_text(node.value)
    return True


def _has_call_reason(call: ast.Call, pos_index: int) -> bool:
    """Return True if a skip call supplies a non-empty positional or keyword reason."""
    if len(call.args) > pos_index:
        return _non_empty_reason(call.args[pos_index])
    for kw in call.keywords:
        if kw.arg == "reason":
            return _non_empty_reason(kw.value)
    return False


def _add_import_aliases(node: ast.Import | ast.ImportFrom, aliases: dict[str, str]) -> None:
    """Record unittest/pytest aliases from one import statement."""
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name in _IMPORTED_MODULES and alias.asname:
                aliases[alias.asname] = alias.name
        return
    if node.module not in _IMPORTED_MODULES:
        return
    for alias in node.names:
        if alias.name != "*":
            aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"


def _collect_skip_aliases(tree: ast.AST) -> dict[str, str]:
    """Map locally imported unittest/pytest names to canonical dotted names."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            _add_import_aliases(node, aliases)
    return aliases


def _resolve_dotted(name: str, aliases: dict[str, str]) -> str:
    """Resolve an imported local alias prefix to its canonical dotted name."""
    if not name or "." not in name:
        return aliases.get(name, name)
    head, rest = name.split(".", 1)
    mapped = aliases.get(head)
    return f"{mapped}.{rest}" if mapped else name


def _bare_skip_decorators(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
    rel: str,
    aliases: dict[str, str],
) -> list[ScanFinding]:
    """Flag bare @unittest.skip / @pytest.mark.skip decorators without parentheses."""
    findings: list[ScanFinding] = []
    for dec in node.decorator_list:
        if isinstance(dec, ast.Call):
            continue
        name = _resolve_dotted(_dotted_name(dec), aliases)
        if name in _BARE_SKIP_DECORATORS:
            msg = f"{rel}:{dec.lineno}: {name} without a reason"
            findings.append(ScanFinding("silenced", rel, "skip", dec.lineno, msg))
    return findings


def _skip_call_finding(
    call: ast.Call, rel: str, aliases: dict[str, str]
) -> ScanFinding | None:
    """Flag unittest/pytest skip calls that state no reason."""
    name = _resolve_dotted(_dotted_name(call.func), aliases)
    if name in _SKIP_ZERO_CALLS:
        pos_index = 0
    elif name in _SKIP_ONE_CALLS:
        pos_index = 1
    else:
        return None
    if _has_call_reason(call, pos_index):
        return None
    return ScanFinding(
        "silenced", rel, "skip", call.lineno, f"{rel}:{call.lineno}: {name} without a reason"
    )


def _silenced_skips(text: str, rel: str) -> list[ScanFinding]:
    """Find unittest/pytest skip decorators and calls that state no reason."""
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        line = exc.lineno or 1
        return [
            ScanFinding(
                "silenced",
                rel,
                "syntax error",
                line,
                f"{rel}:{line}: skipped skip scan (syntax error)",
            )
        ]
    aliases = _collect_skip_aliases(tree)
    findings: list[ScanFinding] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            findings.extend(_bare_skip_decorators(node, rel, aliases))
        elif isinstance(node, ast.Call):
            item = _skip_call_finding(node, rel, aliases)
            if item is not None:
                findings.append(item)
    return findings


def scan_silenced(files: list[Path] | tuple[Path, ...], folder: Path) -> list[ScanFinding]:
    """Scan Python files for # noqa, # type: ignore, and test skips without a reason."""
    findings: list[ScanFinding] = []
    for path in files:
        loaded = _read_python_source(path)
        if loaded is None:
            continue
        raw, text = loaded
        rel = _rel_path(path, folder)
        findings.extend(_silenced_comments(raw, rel))
        findings.extend(_silenced_skips(text, rel))
    findings.sort(key=lambda item: (item.rel_path, item.line, item.kind))
    return findings


def _is_placeholder(val: str) -> bool:
    """Return True if val looks like an obvious placeholder, template, or env reference."""
    stripped = val.strip()
    if not stripped or len(set(stripped)) <= 2:
        return True
    if stripped.startswith(("$", "{", "<", "%(")):
        return True
    low = stripped.lower()
    return any(word in low for word in _PLACEHOLDER_WORDS)


def _match_secret_line(line: str, lineno: int, rel: str) -> list[ScanFinding]:
    """Check one line for private key headers or known API key/token prefixes."""
    findings: list[ScanFinding] = []
    if _PRIVATE_KEY_RE.search(line):
        findings.append(
            ScanFinding(
                "secrets",
                rel,
                "private key block",
                lineno,
                f"{rel}:{lineno}: possible hard-coded secret (private key block)",
            )
        )
    for kind, pattern in _TOKEN_PREFIX_PATTERNS:
        for match in pattern.finditer(line):
            if not _is_placeholder(match.group(0)):
                findings.append(
                    ScanFinding(
                        "secrets",
                        rel,
                        kind,
                        lineno,
                        f"{rel}:{lineno}: possible hard-coded secret ({kind})",
                    )
                )
    return findings


def _target_var_name(target: ast.AST) -> str:
    """Extract variable or attribute name from an assignment target."""
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        return target.attr
    return ""


def _secret_assign_finding(node: ast.AST, rel: str) -> ScanFinding | None:
    """Check an Assign or AnnAssign node for a secret-named variable assigned a long literal."""
    if isinstance(node, ast.Assign):
        targets = node.targets
        value = node.value
    elif isinstance(node, ast.AnnAssign) and node.value is not None:
        targets = [node.target]
        value = node.value
    else:
        return None
    if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
        return None
    literal = value.value
    if len(literal) < _MIN_SECRET_LITERAL_LEN or _is_placeholder(literal):
        return None
    for target in targets:
        if _SECRET_VAR_RE.search(_target_var_name(target)):
            return ScanFinding(
                "secrets",
                rel,
                "secret assignment",
                node.lineno,
                f"{rel}:{node.lineno}: possible hard-coded secret (secret assignment)",
            )
    return None


def _secret_assigns(text: str, rel: str) -> list[ScanFinding]:
    """Find password/secret/token variables assigned a long non-placeholder string literal."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    findings: list[ScanFinding] = []
    for node in ast.walk(tree):
        item = _secret_assign_finding(node, rel)
        if item is not None:
            findings.append(item)
    return findings


def scan_secrets(files: list[Path] | tuple[Path, ...], folder: Path) -> list[ScanFinding]:
    """Scan Python files for likely hard-coded secrets without ever printing secret values."""
    findings: list[ScanFinding] = []
    for path in files:
        loaded = _read_python_source(path)
        if loaded is None:
            continue
        _, text = loaded
        rel = _rel_path(path, folder)
        for lineno, line in enumerate(text.splitlines(), 1):
            findings.extend(_match_secret_line(line, lineno, rel))
        findings.extend(_secret_assigns(text, rel))
    findings.sort(key=lambda item: (item.rel_path, item.line, item.kind))
    return findings


def findings_to_keys(findings: list[ScanFinding]) -> list[Key]:
    """Convert ScanFindings into stable line-number-free baseline keys."""
    seen: Counter[tuple[str, str, str, str]] = Counter()
    keys: list[Key] = []
    for item in findings:
        base = (item.check, item.rel_path, item.kind, "")
        keys.append((*base, seen[base]))
        seen[base] += 1
    return keys


def evaluate_scan(
    name: str,
    fix_hint: str,
    findings: list[ScanFinding],
    baseline: frozenset[Key] | None,
) -> CheckResult:
    """Apply baseline filtering to scan findings and build a CheckResult."""
    keys = findings_to_keys(findings)
    remaining = [
        item
        for item, key in zip(findings, keys, strict=True)
        if baseline is None or key not in baseline
    ]
    if not remaining:
        return CheckResult(name=name, status=PASS, count=0)
    return CheckResult(
        name=name,
        status=FAIL,
        count=len(remaining),
        findings=tuple(item.text for item in remaining[:10]),
        fix_hint=fix_hint,
    )
