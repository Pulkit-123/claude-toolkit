#!/usr/bin/env python3
"""Keep one NotebookLM notebook per ISB course folder.

A course folder is any folder holding both Moodle/ and Claude/. Run from
anywhere inside it, or give the folder as an argument.

  course_nb.py plan [FOLDER]   show what would upload and what is skipped (offline)
  course_nb.py sync [FOLDER] --asked
                               create the notebook if needed and upload new files
  course_nb.py info [FOLDER]   notebook name, id and what has been uploaded

Covers Moodle/, Claude/ and loose files at the course root. The record lives in
<course>/.notebooklm-sync.json. Two optional lists in it can be edited by hand:
"extra" (more top-level folders to cover) and "skip" (paths never to upload).
"allow" (paths to upload despite a privacy skip) needs the user's say-so.

Syncing is on request only: pass --asked only when the user has asked for
NotebookLM in the current session.

The helper only ever creates a notebook and adds sources. It never deletes or
shares anything. A changed file is added again as a newer dated copy.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
import zipfile

try:
    import fcntl  # macOS and Linux
except ImportError:
    fcntl = None
    import msvcrt  # Windows

RECORD = ".notebooklm-sync.json"
CLI = shutil.which("notebooklm") or "/opt/homebrew/bin/notebooklm"
NOT_FOUND = "the `notebooklm` command was not found. Install notebooklm-py (see README), then open a new terminal."
DIRECT = {".pdf", ".docx", ".pptx", ".txt", ".md", ".csv", ".epub"}
SKIP_DIRS = {"node_modules", "venv", "__pycache__", "build", "dist"}
INTERNAL = {"claude.md", "context.md", "journal.md", "ideas.md", "priorities.md",
            "memory.md", "agents.md"}
PEOPLE_NAME = re.compile(
    r"group[\s_-]*formation|study[\s_-]*groups?|roster|class[\s_-]*list|attendance|gradebook"
    r"|peer[\s_-]*(eval|review|feedback|rating|assess)|contact[\s_-]*(list|details|sheet)"
    r"|(?<![a-z])(marks|grades)(?![a-z])|(^|/)groups[\s_-][^/]*$")
SECRET_NAME = re.compile(r"password|passwd|secret|credential|api[\s_-]*key|token")
LICENCE = re.compile(
    r"authorized for use only|for the exclusive use of|do not copy or post|copying or posting is an infringement"
    r"|no part of this (publication|document|case|material).{0,200}?(reproduced|stored|transmitted)"
    r"|may not be (reproduced|posted|distributed|uploaded)", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
MAX_BYTES = 200 * 1024 * 1024
MAX_WORDS = 450_000


def course_root(start):
    path = os.path.realpath(os.path.expanduser(start))
    while True:
        if all(os.path.isdir(os.path.join(path, d)) for d in ("Moodle", "Claude")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            sys.exit(f"No course folder (with Moodle/ and Claude/) at or above {start}")
        path = parent


def slashed(rel):
    return rel.replace("\\", "/")


def load(root):
    data = {"notebook_id": None, "title": None, "files": {}, "extra": [], "skip": [], "allow": []}
    path = os.path.join(root, RECORD)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            data.update(json.load(handle))
    data["files"] = {slashed(k): v for k, v in data["files"].items()}
    for key in ("extra", "skip", "allow"):
        data[key] = [slashed(v) for v in data[key]]
    return data


def save(root, data):
    path = os.path.join(root, RECORD)
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def title_for(root):
    name = os.path.basename(root)
    notes = os.path.join(root, "Claude", "CLAUDE.md")
    if os.path.isfile(notes):
        with open(notes, encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                if line.startswith("# "):
                    return f"ISB {name} - {line[2:].strip()}"[:120]
    return f"ISB {name} - course notebook"


def candidates(root, record):
    for name in sorted(os.listdir(root)):
        if os.path.isfile(os.path.join(root, name)):
            yield name
    for top in ["Moodle", "Claude", *record["extra"]]:
        for folder, dirs, files in os.walk(os.path.join(root, top)):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for name in sorted(files):
                yield slashed(os.path.relpath(os.path.join(folder, name), root))


def sheet_text(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = [f"# {os.path.basename(path)} (cell values only, no formulas or charts)"]
    for sheet in book.worksheets:
        out.append(f"\n## Sheet: {sheet.title}")
        for row in sheet.iter_rows(values_only=True):
            if any(v is not None for v in row):
                out.append(" | ".join("" if v is None else str(v) for v in row).rstrip(" |"))
    book.close()
    return "\n".join(out)


def text_of(path, ext):
    """Best-effort text, used only to spot lists of people and oversize files."""
    try:
        if ext in (".txt", ".md", ".csv"):
            with open(path, encoding="utf-8", errors="ignore") as handle:
                return handle.read()
        if ext in (".docx", ".pptx"):
            with zipfile.ZipFile(path) as pack:
                parts = [n for n in pack.namelist()
                         if re.match(r"(word/document|ppt/slides/slide\d+)\.xml$", n)]
                return " ".join(re.sub(r"<[^>]+>", " ", pack.read(n).decode("utf-8", "ignore"))
                                for n in parts)
        if ext == ".xlsx":
            return sheet_text(path)
        if ext == ".pdf":
            if shutil.which("pdftotext"):
                return subprocess.run(["pdftotext", "-q", "-enc", "UTF-8", path, "-"], capture_output=True,
                                      encoding="utf-8", errors="ignore", timeout=60).stdout
            from pypdf import PdfReader
            return " ".join(page.extract_text() or "" for page in PdfReader(path).pages[:60])
    except Exception:
        return None
    return None


def can_read_pdfs():
    if shutil.which("pdftotext"):
        return True
    try:
        import pypdf  # noqa: F401
    except ImportError:
        return False
    return True


def plan(root, record):
    upload, skipped, seen = [], [], {}
    names = list(candidates(root, record))
    pdf_stems = {os.path.splitext(n)[0] for n in names if n.lower().endswith(".pdf")}
    for rel in names:
        path = os.path.join(root, rel)
        base = os.path.basename(rel).lower()
        stem, ext = os.path.splitext(rel)
        ext = ext.lower()
        if base.startswith((".", "~$")) or os.path.islink(path):
            continue
        if ext not in DIRECT | {".xlsx"}:
            continue
        if base in INTERNAL:
            continue
        if rel in record["skip"] or any(rel.startswith(s.rstrip("/") + "/") for s in record["skip"]):
            skipped.append((rel, "on your skip list"))
            continue
        if ext in (".docx", ".pptx") and stem in pdf_stems:
            continue
        size = os.path.getsize(path)
        if size == 0 or size > MAX_BYTES:
            skipped.append((rel, "empty" if size == 0 else "over 200 MB"))
            continue
        allowed = rel in record["allow"]
        if not allowed and SECRET_NAME.search(rel.lower()):
            skipped.append((rel, "name suggests a password or key"))
            continue
        if not allowed and PEOPLE_NAME.search(rel.lower()):
            skipped.append((rel, "looks like a list or record of people"))
            continue
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        if digest in seen:
            continue
        seen[digest] = rel
        if record["files"].get(rel, {}).get("sha256") == digest:
            continue
        if any(f.get("sha256") == digest for f in record["files"].values()):
            continue
        if not allowed and ext == ".pdf" and not can_read_pdfs():
            skipped.append((rel, "cannot be privacy-checked: install pypdf or pdftotext"))
            continue
        text = text_of(path, ext)
        if not allowed and text and len(set(EMAIL.findall(text))) >= 8:
            skipped.append((rel, "contains many email addresses"))
            continue
        if not allowed and text and LICENCE.search(" ".join(text.split())):
            skipped.append((rel, "carries a copying or licence notice"))
            continue
        if ext == ".xlsx" and not text:
            skipped.append((rel, "spreadsheet could not be read"))
            continue
        if text and len(text.split()) > MAX_WORDS:
            skipped.append((rel, "too long for one source"))
            continue
        unchecked = ext == ".pdf" and not (text or "").strip()
        upload.append({"rel": rel, "ext": ext, "sha256": digest,
                       "changed": rel in record["files"], "unchecked": unchecked})
    return upload, skipped


def run(*args):
    try:
        done = subprocess.run([CLI, *args], capture_output=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL, timeout=600,
                              env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    except FileNotFoundError:
        raise RuntimeError(NOT_FOUND)
    if done.returncode != 0:
        lines = (done.stderr or done.stdout).strip().splitlines()
        raise RuntimeError(lines[-1] if lines else "notebooklm failed")
    return json.loads(done.stdout)


def find_id(reply, key):
    inner = reply.get(key, reply) if isinstance(reply, dict) else {}
    return inner.get("id") or inner.get(f"{key}_id")


def ensure_notebook(root, record):
    if record["notebook_id"]:
        return
    record["title"] = title_for(root)
    listing = run("list", "--json")
    books = listing.get("notebooks", []) if isinstance(listing, dict) else listing
    same = [b["id"] for b in books if b.get("title") == record["title"]]
    record["notebook_id"] = same[0] if same else find_id(run("create", record["title"], "--json"), "notebook")
    if not record["notebook_id"]:
        sys.exit("Could not read the new notebook's id")
    save(root, record)


def add(root, record, item):
    rel = item["rel"]
    today = datetime.date.today().isoformat()
    title = f"{rel} (updated {today})" if item["changed"] else rel
    path = os.path.join(root, rel)
    with tempfile.TemporaryDirectory() as scratch:
        if item["ext"] == ".xlsx":
            path = os.path.join(scratch, "sheet.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(sheet_text(os.path.join(root, rel)))
        reply = run("source", "add", path, "--type", "file", "--title", title,
                    "-n", record["notebook_id"], "--timeout", "300", "--json")
    old = record["files"].get(rel, {})
    history = old.get("older", []) + ([old["source_id"]] if old.get("source_id") else [])
    record["files"][rel] = {"sha256": item["sha256"], "source_id": find_id(reply, "source"),
                            "uploaded": today, "older": history}
    save(root, record)


def show(root, record, upload, skipped):
    print(f"Course folder: {root}")
    print(f"Notebook: {record['title'] or title_for(root)}"
          + ("" if record["notebook_id"] else "  (not created yet)"))
    print(f"To upload: {len(upload)}   already there: {len(record['files'])}")
    for item in upload:
        flags = ("  [new version]" if item["changed"] else "") + \
                ("  [no readable text to check]" if item["unchecked"] else "")
        print(f"  + {item['rel']}{flags}")
    if skipped:
        print(f"Skipped: {len(skipped)}")
        for rel, why in skipped:
            print(f"  - {rel}  ({why})")
    others = sorted(d for d in os.listdir(root)
                    if os.path.isdir(os.path.join(root, d)) and not d.startswith(".")
                    and d not in ["Moodle", "Claude", *record["extra"]])
    if others:
        print(f"Folders not covered: {', '.join(others)}")


def lock_or_stop(handle):
    """Held until the file is closed."""
    try:
        if fcntl:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        sys.exit("Another session is already syncing this course.")


def main():
    # Windows consoles may not be UTF-8; never crash on a file name.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    warnings.filterwarnings("ignore", module="openpyxl")
    asked = "--asked" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--asked"]
    if not args or args[0] not in ("plan", "sync", "info"):
        sys.exit(__doc__)
    command = args[0]
    if command == "sync" and not asked:
        print("NotebookLM syncing is on request only. Nothing uploaded.\n"
              "Add --asked only if the user has asked for NotebookLM in this session.")
        return
    root = course_root(args[1] if len(args) > 1 else os.getcwd())
    record = load(root)
    if command == "info":
        print(f"{record['title'] or '(no notebook yet)'}\nid: {record['notebook_id']}")
        for rel, entry in sorted(record["files"].items()):
            older = f"  ({len(entry['older'])} older copies in the notebook)" if entry.get("older") else ""
            print(f"  {entry['uploaded']}  {rel}{older}")
        return
    if command == "plan":
        show(root, record, *plan(root, record))
        return
    with open(os.path.join(tempfile.gettempdir(),
                           "course-nb-" + hashlib.sha1(root.encode()).hexdigest()[:12]), "w") as lock:
        lock_or_stop(lock)
        record = load(root)
        upload, skipped = plan(root, record)
        if not upload:
            print(f"Nothing new for {record['title'] or title_for(root)}; {len(skipped)} skipped.")
            return
        try:
            ensure_notebook(root, record)
        except RuntimeError as error:
            sys.exit(f"NotebookLM unavailable: {error}\nIf the sign-in expired, the user runs: notebooklm login")
        added, failed = 0, []
        for item in upload:
            try:
                add(root, record, item)
                added += 1
            except Exception as error:
                failed.append((item["rel"], str(error)[:150]))
                if len(failed) >= 3 and added == 0:
                    break
        print(f"{record['title']}: added {added} of {len(upload)}, skipped {len(skipped)}.")
        for rel, why in failed:
            print(f"  failed: {rel}: {why}")
        if failed:
            sys.exit(1)


if __name__ == "__main__":
    main()
