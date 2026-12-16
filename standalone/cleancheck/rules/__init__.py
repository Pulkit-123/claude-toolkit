"""Rule registry and runner for cleancheck."""

from models import Finding, ParsedFile

from rules.duplication import check_duplication
from rules.hygiene import check_hygiene
from rules.imports import check_imports
from rules.js_ts import check_js_ts
from rules.size import check_size
from rules.structure import check_structure


def run_all_rules(parsed_files: list[ParsedFile]) -> list[Finding]:
    """Run all enabled rules across parsed files and return sorted findings."""
    findings: list[Finding] = []
    findings.extend(check_size(parsed_files))
    findings.extend(check_structure(parsed_files))
    findings.extend(check_duplication(parsed_files))
    findings.extend(check_imports(parsed_files))
    findings.extend(check_hygiene(parsed_files))
    findings.extend(check_js_ts(parsed_files))
    findings.sort(key=lambda f: (f.path, f.line, f.rule, f.name))
    return findings
