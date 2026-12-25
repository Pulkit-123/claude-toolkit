#!/usr/bin/env python3
"""Hand one task to Antigravity (agy), test it, review it, print a short report.

Antigravity only edits files. This script (no AI) runs the test command in a macOS
sandbox and sends failures back. A second, fresh Antigravity run reviews the diff.

  delegate.py --dir <project> --task "goal and what done means" --test "python3 -m unittest" [--gate]
  delegate.py quota
  delegate.py plan --claude "<week % used>,<week reset ISO>,<5h % used>,<5h reset ISO>"

Exit codes: 0 done, 1 needs attention, 2 refused or could not run.
"""
import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pacing
from sync_skills import sync

AGY = os.environ.get("AGY_BIN") or shutil.which("agy") or str(Path.home() / ".local/bin/agy")
BACKUPS = Path(os.environ.get("AGY_BACKUPS") or Path.home() / ".agy-link/backups")
BUILD_MODEL = os.environ.get("AGY_BUILD_MODEL", "gemini-helium-high")  # a model name as of Dec 2026
DEFAULT_REVIEW_MODEL = "claude-sonnet-5-5-medium"
REVIEW_MODEL = os.environ.get("AGY_REVIEW_MODEL", DEFAULT_REVIEW_MODEL)  # separate quota pool inside Antigravity
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist",
             ".next", "DerivedData", ".pytest_cache"}
SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "credentials*.json",
                "oauth*.json", "*.keystore")
TEST_NAMES = ("test_*", "*_test.*", "*.test.*", "*.spec.*", "*Tests.swift", "conftest.py")
MAX_PROJECT_BYTES = 200 * 1024 * 1024
MIN_QUOTA = 5
BUILDKIT = Path(__file__).resolve().parent.parent / "buildkit"
CODING_BRIEF = BUILDKIT / "CODING-BRIEF.md"  # short standards appended to every build brief
GATE = BUILDKIT / "gate.py"
REUSE_MAP = BUILDKIT.parent / "reuse-map" / "reuse_map.py"


def refuse(message):
    print(f"REFUSED: {message}")
    sys.exit(2)


def quota():
    """{(pool, window): (percent left, reset time ISO or "")}"""
    out = subprocess.run([AGY, "usage", "--json"], capture_output=True, text=True, timeout=90,
                         check=False).stdout
    try:
        groups = json.loads(out)["command"]["data"]["groups"]
        return {(g["name"].split()[0], "week" if b["window"] == "weekly" else "5h"):
                (int(b["remaining_fraction"] * 100), b.get("reset_time") or "")
                for g in groups for b in g["buckets"]}
    except (ValueError, KeyError, TypeError):
        refuse("could not read the Antigravity quota (is agy signed in?)")


def local(iso):
    if not iso:
        return "not started"
    return datetime.fromisoformat(iso).astimezone().strftime("%a %d %b %H:%M")


def quota_line(q):
    return "; ".join(f"{pool} {window} {left}% (resets {local(reset)})"
                     for (pool, window), (left, reset) in q.items()) or "unknown"


def has_quota(q, pool):
    return all(left >= pacing.EMPTY for (p, _), (left, _reset) in q.items() if p == pool)


def plan(q, claude):
    """Print how much to delegate. `claude` is the --claude string or None."""
    def agy(window, period):
        left, reset = q[("Gemini", window)]
        return left, pacing.hours_until(reset, period)

    week = five = None
    if claude:
        parts = [p.strip() for p in claude.split(",")]
        if len(parts) != 4:
            refuse("--claude needs: week % used, week reset, 5h % used, 5h reset")
        week = (100 - float(parts[0]), pacing.hours_until(parts[1], pacing.WEEK))
        five = (100 - float(parts[2]), pacing.hours_until(parts[3], pacing.FIVE))
    mode, reason = pacing.decide(agy("week", pacing.WEEK), agy("5h", pacing.FIVE), week, five)
    print(f"MODE: {mode} - {pacing.MEANING[mode]}")
    print(f"Why: {reason}")
    if week and five:
        print(f"Claude: week {week[0]:.0f}% left ({week[1]:.0f}h to reset), 5h {five[0]:.0f}% left")
    print(f"Antigravity: {quota_line(q)}")


def project_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = Path(base) / name
            if not path.is_symlink():
                yield path


def snapshot(root):
    return {str(p.relative_to(root)): hashlib.sha1(p.read_bytes()).hexdigest()
            for p in project_files(root)}


def matches(name, patterns):
    return any(fnmatch.fnmatch(Path(name).name, p) for p in patterns)


def check_folder(root):
    home = Path.home().resolve()
    if not root.is_dir():
        refuse(f"{root} is not a folder")
    if root == home or root in home.parents or home not in root.parents:
        refuse("give one project folder inside your home folder")
    if root.parent == home:
        refuse(f"{root} is too broad; give a project inside it")
    size, secrets = 0, []
    for p in project_files(root):
        size += p.stat().st_size
        if matches(p.name, SECRET_NAMES):
            secrets.append(str(p.relative_to(root)))
        if size > MAX_PROJECT_BYTES:
            refuse("project is over 200 MB; point --dir at a smaller part of it")
    if secrets:
        refuse(f"secret-looking files would be readable by Antigravity: {', '.join(secrets[:5])}")


def run_agy(root, prompt, model, minutes, mode="accept-edits", conversation=None) -> dict:
    cmd = [AGY, "-p", prompt, "--model", model, "--mode", mode, "--sandbox",
           "--output-format", "json", "--print-timeout", f"{minutes}m"]
    if conversation:
        cmd += ["--conversation", conversation]
    try:
        done = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              env=dict(os.environ, RUFF_NO_CACHE="true"),
                              stdin=subprocess.DEVNULL, timeout=minutes * 60 + 60, check=False)
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT"}
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        return {"status": "ERROR", "error": (done.stderr or done.stdout)[-600:]}


def sandbox_profile(root):
    home = Path.home()
    quoted = lambda p: json.dumps(str(p))
    private = [home / d for d in (".ssh", ".gemini", ".claude", ".aws", ".config",
                                  "Library/Keychains")]
    return "\n".join([
        "(version 1)", "(allow default)", "(deny network*)",
        '(allow network* (remote ip "localhost:*"))',
        '(allow network-bind network-inbound (local ip "localhost:*"))',
        "(deny file-write*)",
        (f'(allow file-write* (subpath {quoted(root)}) (subpath "/private/tmp") '
         '(subpath "/private/var/folders") (literal "/dev/null"))'),
        "(deny file-read* " + " ".join(f"(subpath {quoted(p)})" for p in private)
        + f" (literal {quoted(home / '.claude.json')}))",
    ])


def run_test(root, command, minutes):
    try:
        done = subprocess.run(["sandbox-exec", "-p", sandbox_profile(root), "/bin/zsh", "-c", command],
                              cwd=root, capture_output=True, text=True,
                              env=dict(os.environ, RUFF_NO_CACHE="true"),
                              stdin=subprocess.DEVNULL, timeout=minutes * 60, check=False)
    except subprocess.TimeoutExpired:
        return False, f"test command exceeded {minutes} minutes"
    return done.returncode == 0, (done.stdout + done.stderr)[-4000:].strip()


def changes(before, after):
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    edited = sorted(f for f in set(before) & set(after) if before[f] != after[f])
    return added, edited, removed


def diff_text(root, backup, files, limit=60000):
    chunks = []
    for name in files:
        def lines(base, name=name):
            path = base / name
            if not path.exists():
                return []
            data = path.read_bytes()
            if b"\0" in data[:8000]:
                return [f"[binary file, {len(data)} bytes, contents not shown]\n"]
            return data.decode(errors="replace").splitlines(keepends=True)
        chunks.append("".join(difflib.unified_diff(lines(backup), lines(root), name, name)))
    text = "\n".join(chunks)
    return text if len(text) <= limit else text[:limit] + "\n[diff cut here]"


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=["quota", "plan"])
    parser.add_argument("--claude", help="Claude usage for plan")
    parser.add_argument("--dir")
    parser.add_argument("--task", help="goal and what done means, or @file")
    parser.add_argument("--test", help="shell command that must succeed")
    parser.add_argument("--gate", action="store_true",
                        help="also require the code quality gate (buildkit/gate.py) to pass")
    parser.add_argument("--rounds", type=int, default=3, help="fix attempts after a failed test")
    parser.add_argument("--model", default=BUILD_MODEL)
    parser.add_argument("--minutes", type=int, default=20)
    parser.add_argument("--no-review", action="store_true")
    return parser


def with_gate(test, root):
    """The test command with the quality gate appended (or the gate alone)."""
    gate_cmd = f'python3 "{GATE}" "{root}"'
    return f"{test} && {gate_cmd}" if test else gate_cmd


def file_list(names, limit=200):
    """Project files for the brief: without a shell, the builder cannot always find them."""
    names = sorted(names)
    more = f"\n(and {len(names) - limit} more)" if len(names) > limit else ""
    return "\n".join(names[:limit]) + more


def reuse_index(root):
    """What the folder's Python already has, so the builder reuses it ("" if nothing)."""
    if not REUSE_MAP.is_file():
        return ""
    done = subprocess.run([sys.executable, str(REUSE_MAP), str(root), "--max-chars", "2000"],
                          capture_output=True, text=True, timeout=30, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def build_prompt(task, test, files=(), index=""):
    prompt = (f"DELEGATED TASK\n{task}\n\nRules: work only in this folder. Do not run shell commands. "
              "Do not edit existing tests to make them pass. Never call an MCP tool (McpAgy-* included): "
              "it is blocked and ends your run; use your built-in file view and search tools. "
              "Finish with a short report of what you "
              "changed and any assumptions.")
    if files:
        prompt += f"\n\nFILES IN THIS FOLDER:\n{file_list(files)}"
    if index:
        prompt += f"\n\nEXISTING CODE (reuse before writing new):\n{index}"
    if CODING_BRIEF.is_file():
        prompt += f"\n\nCODING STANDARDS (checked automatically):\n{CODING_BRIEF.read_text()}"
    if test:
        prompt += f"\nThe caller will check your work with: {test}"
    return prompt


def review_prompt(task, checked, diff):
    return ("DELEGATED TASK\nReview only; change nothing and run no commands. Never call an MCP tool: "
            "it is blocked and ends your run. "
            f"{checked} Do not ask for it to be rerun. Report at most 5 short bullets, "
            "most serious first, each with the input or situation that gives the wrong result "
            "(no case, no concern). Look for bugs, security, data loss, callers the change "
            "breaks, risky logic with no test, then code that need not exist (dead, already in "
            "the project or standard library). A concern is BLOCKING only if it breaks the stated task, "
            "loses data, opens a security hole or weakens a test; unrequested edge cases "
            "and style are notes. End with exactly 'VERDICT: OK' (nothing blocking) or "
            f"'VERDICT: CONCERNS'.\n\nTASK:\n{task}\n\nDIFF:\n{diff}")


def denied_actions(result):
    return [d.get("action") for d in result.get("denied_actions", [])]


def check_and_fix(root, args, build, log):
    """Run the test command, sending failures back to the builder. -> (passed, output, fixes, denied)"""
    conversation = build.get("conversation_id")
    denied = []
    passed, output = run_test(root, args.test, args.minutes)
    fixes = 0
    while not passed and fixes < args.rounds and conversation:
        fixes += 1
        reply = run_agy(root, f"DELEGATED TASK\nThe test command failed. Fix the code (not the "
                              f"tests). Do not run shell commands.\n\n{output}",
                        args.model, args.minutes, conversation=conversation)
        log.append({"step": f"fix {fixes}", "test_output": output, "result": reply})
        denied += denied_actions(reply)
        if reply.get("status") != "SUCCESS":
            break
        passed, output = run_test(root, args.test, args.minutes)
    return passed, output, fixes, denied


def reviewer_model(q, build_model):
    """Choose the review model, falling back to build_model if Claude quota is exhausted."""
    override = os.environ.get("AGY_REVIEW_MODEL")
    if override:
        return override
    if REVIEW_MODEL != DEFAULT_REVIEW_MODEL:
        return REVIEW_MODEL
    return REVIEW_MODEL if has_quota(q, "Claude") else build_model


def review_changes(root, args, backup, touched, task, passed, log):
    """Fresh review run over the diff. -> (review text, reviewer model or None)"""
    reviewer = reviewer_model(quota(), args.model)
    frozen = snapshot(root)
    checked = {True: f"The caller already ran `{args.test}` and it passed.",
               False: "The tests are still failing.", None: "No tests were run."}[passed]
    reply = run_agy(root, review_prompt(task, checked, diff_text(root, backup, touched)),
                    reviewer, args.minutes, mode="plan")
    log.append({"step": "review", "result": reply})
    review = (reply.get("response") or "").strip() or f"unavailable ({reply.get('status')})"
    if snapshot(root) != frozen:
        review += "\nWARNING: the review run changed files.\nVERDICT: CONCERNS"
    return review, reviewer


def find_problems(args, run):
    """Reasons the result needs attention (empty list means DONE)."""
    added, edited, removed = run["changes"]
    touched = added + edited + removed
    old_tests = [f for f in edited + removed if matches(f, TEST_NAMES)]
    problems = []
    if run["build"].get("status") != "SUCCESS":
        problems.append(f"build run {run['build'].get('status')}: {run['build'].get('error', '')}")
    if not touched:
        problems.append("no files changed")
    if run["passed"] is False:
        problems.append("tests still failing")
    if old_tests:
        problems.append(f"existing tests changed or removed: {', '.join(old_tests)}")
    if removed:
        problems.append(f"files removed: {', '.join(removed[:10])}")
    if not args.no_review and touched and not run["review"].rstrip().endswith("VERDICT: OK"):
        problems.append("reviewer did not clear it")
    return problems


def print_report(args, run, problems):
    added, edited, removed = run["changes"]
    passed, output, build = run["passed"], run["output"], run["build"]
    print("RESULT:", "NEEDS ATTENTION" if problems else "DONE")
    for p in problems:
        print(" -", p)
    tests = "none given (unverified)" if not args.test else \
        {True: "PASS", False: "FAIL", None: "not run"}[passed]
    print(f"Tests: {tests}; fix rounds: {run['fixes']}")
    if output:
        print("Test output (tail):", output[-(1500 if passed is False else 300):], sep="\n")
    print(f"Files: {len(added)} added, {len(edited)} edited, {len(removed)} removed")
    for name in (added + edited + removed)[:20]:
        print("  ", name)
    print(f"Builder report: {(build.get('response') or '(empty)').strip()[:600]}")
    if run["denied"]:
        print("Blocked actions:", ", ".join(sorted(set(filter(None, run["denied"])))))
    print(f"Review ({run['reviewer'] or '-'}):\n{run['review'][:1500]}")
    print("Quota left:", quota_line(quota()))
    print(f"Backup: {run['backup']}\nFull log: {run['log_path']}")


def prepare_task(args, parser):
    """Validate inputs, check folder safety and Gemini quota, and return (root, task)."""
    if not args.dir or not args.task:
        parser.error("--dir and --task are required")
    root = Path(args.dir).expanduser().resolve()
    check_folder(root)
    if args.gate and not GATE.is_file():
        refuse(f"--gate needs the buildkit folder beside this one ({GATE} not found)")
    if args.test or args.gate:
        if not shutil.which("sandbox-exec"):
            refuse("running tests needs macOS (sandbox-exec); leave out --test and --gate elsewhere")
    sync()
    task = Path(args.task[1:]).read_text() if args.task.startswith("@") else args.task
    if args.gate:
        args.test = with_gate(args.test, root)
    q = quota()
    if not has_quota(q, "Gemini"):
        refuse(f"Antigravity Gemini quota is nearly used up ({quota_line(q)})")
    return root, task


def make_backup(root):
    """Copy the project folder to a timestamped backup directory."""
    backup = BACKUPS / f"{root.name}-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copytree(root, backup, symlinks=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))
    return backup


def run_build_and_tests(root, args, task, before, backup, log):
    """Run the initial build and any test/fix rounds, returning the run state dict."""
    build = run_agy(root, build_prompt(task, args.test, before, reuse_index(root)),
                    args.model, args.minutes)
    log.append({"step": "build", "result": build})
    run = {"build": build, "denied": denied_actions(build), "backup": backup,
           "passed": None, "output": "", "fixes": 0, "review": "skipped", "reviewer": None}
    if args.test and build.get("status") == "SUCCESS":
        run["passed"], run["output"], run["fixes"], more = check_and_fix(root, args, build, log)
        run["denied"] += more
    return run


def run_delegation(args, parser):
    """The full build, test, fix, review run. -> exit code"""
    root, task = prepare_task(args, parser)
    backup = make_backup(root)
    before = snapshot(root)
    log = []

    run = run_build_and_tests(root, args, task, before, backup, log)
    run["changes"] = changes(before, snapshot(root))
    touched = [f for names in run["changes"] for f in names]
    if touched and not args.no_review:
        run["review"], run["reviewer"] = review_changes(root, args, backup, touched, task,
                                                        run["passed"], log)

    run["log_path"] = backup.with_suffix(".log.json")
    run["log_path"].write_text(json.dumps(log, indent=1))
    problems = find_problems(args, run)
    print_report(args, run, problems)
    return 1 if problems else 0


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.action == "quota":
        print(quota_line(quota()))
        return 0
    if args.action == "plan":
        plan(quota(), args.claude)
        return 0
    return run_delegation(args, parser)


if __name__ == "__main__":
    sys.exit(main())
