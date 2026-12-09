"""CLI entry point for cleancheck: a no-AI code quality checker."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from config import load_baseline, load_root_config, write_baseline
from models import Finding
from rules import run_all_rules
from scanner import scan_folder


def _build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="cleancheck.py",
        description="Zero-dependency static code quality checker.",
    )
    parser.add_argument("folder", help="Folder (or file) to scan.")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    parser.add_argument("--baseline", type=Path, help="Baseline JSON file to filter.")
    parser.add_argument(
        "--write-baseline",
        type=Path,
        help="Write current findings to a baseline JSON file.",
    )
    parser.add_argument("--config", type=Path, help="Path to cleancheck.toml.")
    return parser


def _summarize(findings: list[Finding]) -> dict[str, int]:
    """Return sorted rule -> count mapping."""
    counts = Counter(f.rule for f in findings)
    return dict(sorted(counts.items()))


def _format_text(findings: list[Finding]) -> str:
    """Format findings and per-rule summary as plain text."""
    lines = [f.format_line() for f in findings]
    summary = _summarize(findings)
    if lines:
        lines.append("")
    lines.append("Summary:")
    for rule, count in summary.items():
        lines.append(f"  {rule}: {count}")
    lines.append(f"Total: {len(findings)}")
    return "\n".join(lines)


def _format_json(findings: list[Finding]) -> str:
    """Format findings and summary as JSON."""
    payload = {
        "findings": [
            {
                "path": f.path,
                "line": f.line,
                "rule": f.rule,
                "name": f.name,
                "message": f.message,
            }
            for f in findings
        ],
        "summary": _summarize(findings),
        "total": len(findings),
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    """Run cleancheck CLI and return exit code (0 if no new findings, 1 otherwise)."""
    args = _build_parser().parse_args(argv)
    target = Path(args.folder).resolve()
    if not target.exists():
        print(f"Error: path does not exist: {args.folder}", file=sys.stderr)
        return 1

    root = target if target.is_dir() else target.parent
    root_config = load_root_config(root, args.config)
    parsed_files = scan_folder(target, root_config)
    all_findings = run_all_rules(parsed_files)

    if args.write_baseline is not None:
        write_baseline(args.write_baseline, all_findings)

    reported = all_findings
    if args.baseline is not None:
        baseline_keys = load_baseline(args.baseline)
        reported = [f for f in all_findings if f.baseline_key() not in baseline_keys]

    output = _format_json(reported) if args.json else _format_text(reported)
    print(output)

    if args.write_baseline is not None and args.baseline is None:
        return 0
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
