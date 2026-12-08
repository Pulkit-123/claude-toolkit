#!/usr/bin/env python3
"""Safety and sanity checks, run on every pull request and on main. Standard library only.

  python3 scripts/check_repo.py                 check every tracked file
  python3 scripts/check_repo.py --base <commit> also review what changed since that commit

It catches obvious mistakes. Passing does NOT mean a change is safe: a person still reads it.
"""
import json
import os
import re
import subprocess
import sys

SKIP_SCAN = ("zips/", "/vendor/")
SECRETS = {
    "API key or token": r"AIza[0-9A-Za-z_-]{35}|gsk_[A-Za-z0-9]{40,}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50,}"
                        r"|sk-(?:ant|or|proj)-[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{20,}",
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "email address": r"\b[A-Za-z0-9._%+-]+@(?!example\.|users\.noreply\.github\.com|anthropic\.com)"
                     r"(?:gmail|yahoo|outlook|hotmail|icloud|proton(?:mail)?|live|[a-z0-9-]+\.edu)(?:\.[a-z]{2,})*\b",
    "phone number": r"\+(?!1[ -]?555)(?:91[ -]?[6-9]\d{4}[ -]?\d{5}|1[ -]?[2-9]\d{2}[ -]?\d{3}[ -]?\d{4}|44[ -]?7\d{3}[ -]?\d{6})",
    "home folder path": r"(?:/Users/|/home/|[A-Z]:\\Users\\)(?!you\b|name\b|me\b|user\b|username\b|runner\b|<|\$|\{|\.\.\.)[A-Za-z0-9._-]{2,}",
}
# Files that can run by themselves, or that Claude reads as instructions.
SENSITIVE = [
    ("runs automatically or installs something", r"(^|/)(hooks/|hooks\.json$|plugin\.json$|marketplace\.json$|\.mcp\.json$|requirements[^/]*\.txt$|pyproject\.toml$|package\.json$)"),
    ("code that runs on the user's computer", r"\.(py|sh|bash|bat|cmd|ps1|command|applescript|js|mjs|ts)$"),
    ("instructions Claude follows", r"(^|/)(CLAUDE\.md$|SKILL\.md$|AGENTS\.md$|agents/|commands/|skills/|rules/|SETUP\.md$)"),
    ("the checks themselves", r"^\.github/|^scripts/check_repo\.py$"),
]


def git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=True).stdout


def read(path):
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return None
    return None if b"\0" in data[:8000] else data.decode("utf-8", errors="replace")


def scan(files):
    problems = []
    for path in files:
        if any(part in "/" + path for part in SKIP_SCAN):
            continue
        text = read(path)
        if text is None:
            continue
        if path.endswith(".json"):
            try:
                json.loads(text)
            except ValueError as error:
                problems.append(f"{path}: not valid JSON ({error})")
        for number, line in enumerate(text.splitlines(), 1):
            for label, pattern in SECRETS.items():
                if re.search(pattern, line):
                    # The value itself is never printed: this log is public.
                    problems.append(f"{path}:{number}: looks like it contains: {label}")
    return problems


def catalog():
    problems = []
    try:
        market = json.loads(read(".claude-plugin/marketplace.json") or "")
    except ValueError:
        return [".claude-plugin/marketplace.json: missing or not valid JSON"]
    listed = set()
    for plugin in market.get("plugins", []):
        source = str(plugin.get("source", ""))
        name = plugin.get("name", "?")
        if not source.startswith("./plugins/") or ".." in source:
            problems.append(f"marketplace: {name} must point inside ./plugins/, not {source!r}")
        elif not os.path.isfile(os.path.join(source, ".claude-plugin", "plugin.json")):
            problems.append(f"marketplace: {name} has no plugin at {source}")
        listed.add(source.rstrip("/").split("/")[-1])
    if os.path.isdir("plugins"):
        problems += [f"plugins/{d}: not listed in marketplace.json"
                     for d in sorted(os.listdir("plugins")) if os.path.isdir(f"plugins/{d}") and d not in listed]
    return problems


def review(base):
    """What this change touches. Returns (problems, notes for the reviewer)."""
    problems, notes = [], []
    rows = [line.split("\t") for line in git("diff", "--name-status", "--no-renames", f"{base}...HEAD").splitlines()]
    binary = {line.split("\t")[2] for line in git("diff", "--numstat", "--no-renames", f"{base}...HEAD").splitlines()
              if line.startswith("-\t-\t")}
    modes = git("diff", "--raw", "--no-renames", f"{base}...HEAD")
    if re.search(r"^:\d{6} (120000|160000) ", modes, re.M):
        problems.append("adds a symbolic link or submodule: not accepted")
    for status, path in rows:
        if path.startswith("zips/"):
            problems.append(f"{path}: pull requests must not change zips/ (the maintainer rebuilds them)")
            continue
        if status != "D" and path in binary:
            notes.append((path, "binary file: it cannot be read in review"))
        for reason, pattern in SENSITIVE:
            if re.search(pattern, path):
                notes.append((path, reason + (" (deleted)" if status == "D" else "")))
                break
    return problems, notes


def main():
    base = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else ""
    files = [p for p in git("ls-files", "-z").split("\0") if p]
    problems = scan(files) + catalog()
    notes = []
    if base:
        extra, notes = review(base)
        problems += extra

    report = ["## Repository checks", ""]
    report += ["**Problems to fix**", ""] + [f"- {p}" for p in problems] if problems else ["No problems found."]
    if notes:
        report += ["", "**Read these by hand before merging or trying this change**", "", "| File | Why |", "|---|---|"]
        report += [f"| `{path}` | {reason} |" for path, reason in notes]
    report += ["", "_Passing checks does not mean a change is safe._"]
    text = "\n".join(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    if notes and os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning::{len(notes)} changed file(s) need reading by hand; see the run summary.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
