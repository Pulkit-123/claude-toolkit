#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
chat-export — turn Claude Code sessions into PDFs, with a chance to edit first.

Start it with the "Start - Windows" or "Start - Mac" file one folder up, or from
your own terminal -- never from inside a Claude session. It only READS the transcript files and never writes to
them, and because it isn't invoked through Claude's Bash tool, nothing about the
export is recorded in any chat.

Flow: pick a session -> edit in the browser (delete messages / blocks, tweak
text) -> Export PDF.
"""
import glob
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is needed: https://www.python.org/downloads/")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))  # bundled copy, nothing to pip install
import markdown

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
HOME = os.path.expanduser("~")
CLAUDE_DIR = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")
PROJECTS = os.path.join(CLAUDE_DIR, "projects")
OUT_DIR = os.environ.get("CHAT_EXPORT_DIR") or os.path.join(os.path.dirname(HERE), "PDFs")


def _env_dir(name, *fallback):
    return os.environ.get(name) or os.path.join(HOME, *fallback)


def desktop_meta_files():
    """Session titles/folders saved by the Claude desktop app (optional: without
    them, titles come from the transcripts themselves)."""
    if WINDOWS:
        local = _env_dir("LOCALAPPDATA", "AppData", "Local")
        roots = [glob.escape(os.path.join(_env_dir("APPDATA", "AppData", "Roaming"), "Claude")),
                 os.path.join(glob.escape(local), "Packages", "*Claude*", "LocalCache", "Roaming", "Claude")]  # Store-style install
    elif MAC:
        roots = [glob.escape(os.path.join(HOME, "Library", "Application Support", "Claude"))]
    else:
        roots = [glob.escape(os.path.join(HOME, ".config", "Claude"))]
    out = []
    for r in roots:
        out += glob.glob(os.path.join(r, "claude-code-sessions", "*", "*", "local_*.json"))
    return out


def browser_candidates():
    """Chromium-family browsers that can print to PDF, best first."""
    found = [os.environ.get("CHAT_EXPORT_BROWSER")]
    if WINDOWS:
        bases = [os.environ.get(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        for tail in (("Google", "Chrome", "Application", "chrome.exe"),
                     ("Microsoft", "Edge", "Application", "msedge.exe"),
                     ("BraveSoftware", "Brave-Browser", "Application", "brave.exe")):
            found += [os.path.join(base, *tail) for base in bases if base]
    elif MAC:
        for app in ("Google Chrome", "Brave Browser", "Microsoft Edge", "Chromium"):
            for root in ("/Applications", os.path.join(HOME, "Applications")):
                found.append(f"{root}/{app}.app/Contents/MacOS/{app}")
    else:
        found += [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser")]
    return [p for p in found if p and os.path.isfile(p)]


TOKEN = secrets.token_urlsafe(16)  # blocks other local web pages from calling the API


# ───────────────────────── session discovery ─────────────────────────

def _fmt_ts(ms_or_iso):
    try:
        if isinstance(ms_or_iso, (int, float)):
            return datetime.fromtimestamp(ms_or_iso / 1000)
        return datetime.fromisoformat(ms_or_iso.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except Exception:
        return None


PATHS = {}  # session id -> transcript path, refreshed on every listing


def discover_sessions():
    """Merge desktop-app metadata (titles, folders) with raw transcripts."""
    by_cli = {}
    for mp in desktop_meta_files():
        try:
            with open(mp, encoding="utf-8") as f:
                m = json.load(f)
        except Exception:
            continue
        if m.get("cliSessionId"):
            by_cli[m["cliSessionId"]] = m

    sessions = []
    for path in glob.glob(os.path.join(glob.escape(PROJECTS), "*", "*.jsonl")):
        proj = os.path.basename(os.path.dirname(path))
        if proj.startswith("-private-tmp") or "AppData-Local-Temp" in proj:
            continue  # scratch/test sessions
        sid = os.path.basename(path)[:-6]
        meta = by_cli.get(sid, {})
        title, first_user, cwd = meta.get("title"), None, meta.get("cwd")
        custom = ai = None
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    t = o.get("type")
                    if t == "custom-title":
                        custom = o.get("customTitle")
                    elif t == "ai-title":
                        ai = o.get("aiTitle")
                    elif t == "user" and not first_user and not o.get("isMeta"):
                        txt = "\n".join(user_text_parts(o))
                        if txt.strip():
                            first_user = txt.strip()
                    if not cwd and o.get("cwd"):
                        cwd = o["cwd"]
        except Exception:
            continue
        if not first_user:
            continue  # empty session
        title = custom or title or ai or (first_user[:70] + ("…" if len(first_user) > 70 else ""))
        last = meta.get("lastActivityAt") or os.path.getmtime(path) * 1000
        sessions.append({
            "id": sid,
            "path": path,
            "title": title,
            "folder": os.path.basename(cwd or "") or proj,
            "last": last,
            "lastStr": (_fmt_ts(last) or datetime.now()).strftime("%d %b %Y, %H:%M"),
            "archived": bool(meta.get("isArchived")),
            "desktop": bool(meta),
        })
    sessions.sort(key=lambda s: s["last"], reverse=True)
    PATHS.update({x["id"]: x["path"] for x in sessions})
    return sessions


# ───────────────────────── transcript parsing ─────────────────────────

_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
_PASTE_OPEN = re.compile(r"<pasted_content\b[^>]*>")
_PASTE_CLOSE = re.compile(r"</pasted_content[^>]*>")
_SKIP_PREFIX = ("<task-notification", "<local-command-caveat", "<command-name", "<command-message",
                "<local-command-stdout", "<bash-input", "<bash-stdout")
KINDS = ("thinking", "tool", "system")  # the toggleable segment kinds; "text" is always shown


def clean_user_text(t):
    t = _REMINDER.sub("", t)
    t = _PASTE_OPEN.sub("", t)
    t = _PASTE_CLOSE.sub("", t)
    return t.strip()


def _split_user(o):
    """A user record -> [(kind, text)] with kind 'text' (what you typed) or 'system'
    (injected reminders, slash-command echoes, task notifications, meta records)."""
    c = o.get("message", {}).get("content", "")
    parts = [c] if isinstance(c, str) else [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
    texts, system = [], []
    for p in parts:
        for r in _REMINDER.findall(p):
            inner = re.sub(r"</?system-reminder>", "", r).strip()
            if inner:
                system.append(("system", inner))
        rest = _REMINDER.sub("", p).strip()
        if not rest:
            continue
        if o.get("isMeta") or rest.startswith(_SKIP_PREFIX):
            system.append(("system", rest))
        else:
            rest = clean_user_text(rest)
            if rest:
                texts.append(("text", rest))
    return texts + system


def user_text_parts(o):
    return [t for k, t in _split_user(o) if k == "text"]


def _clip(t, n):
    t = t.strip()
    return t if len(t) <= n else t[:n].rstrip() + f"\n… [{len(t) - n:,} more characters not shown]"


def _tool_input(name, inp):
    if name == "Bash" and isinstance(inp, dict):
        d = inp.get("description")
        return _clip((d + "\n" if d else "") + "$ " + str(inp.get("command", "")), 2000)
    try:
        return _clip(json.dumps(inp, indent=2, ensure_ascii=False), 1500)
    except Exception:
        return _clip(str(inp), 1500)


def _result_text(content):
    if isinstance(content, str):
        return _clip(content, 2500)
    out = []
    for b in content or []:
        if isinstance(b, dict):
            out.append(b.get("text", "") if b.get("type") == "text" else f"[{b.get('type', 'content')}]")
    return _clip("\n".join(out), 2500)


def load_messages(path):
    """-> [{role, ts, segs:[{kind, text, label?}]}]. Consecutive assistant output
    (text, thinking, tool calls and their results) is merged into one Claude turn.
    Everything that isn't plain text carries a kind so the UI can toggle it."""
    msgs = []

    def assistant_msg(ts):
        if msgs and msgs[-1]["role"] == "assistant":
            return msgs[-1]
        m = {"role": "assistant", "ts": ts, "segs": []}
        msgs.append(m)
        return m

    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("type")
            if t not in ("user", "assistant") or o.get("isSidechain"):
                continue
            ts = _fmt_ts(o.get("timestamp", ""))
            c = o.get("message", {}).get("content", "")
            if t == "user":
                if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    m = assistant_msg(ts)
                    for b in c:
                        if isinstance(b, dict) and b.get("type") == "tool_result":
                            m["segs"].append({"kind": "tool", "label": "Result", "text": _result_text(b.get("content"))})
                    continue
                parts = _split_user(o)
                if not parts:
                    continue
                role = "user" if any(k == "text" for k, _ in parts) else "system"
                msgs.append({"role": role, "ts": ts, "segs": [{"kind": k, "text": x} for k, x in parts]})
            else:
                blocks = [{"type": "text", "text": c}] if isinstance(c, str) else [b for b in c if isinstance(b, dict)]
                segs = []
                for b in blocks:
                    bt = b.get("type")
                    if bt == "text" and b.get("text", "").strip():
                        segs.append({"kind": "text", "text": b["text"].strip()})
                    elif bt == "thinking" and b.get("thinking", "").strip():
                        segs.append({"kind": "thinking", "text": b["thinking"].strip()})
                    elif bt == "tool_use":
                        segs.append({"kind": "tool", "label": b.get("name", "Tool"), "text": _tool_input(b.get("name"), b.get("input"))})
                if segs:
                    assistant_msg(ts)["segs"].extend(segs)
    return msgs


def render_messages(msgs):
    md = markdown.Markdown(extensions=["markdown.extensions." + x for x in ("tables", "fenced_code", "nl2br", "sane_lists")])
    esc = html.escape
    out = []
    for m in msgs:
        segs = []
        for s in m["segs"]:
            k = s["kind"]
            if k == "text":
                md.reset()
                segs.append(f'<div class="seg seg-text">{md.convert(s["text"])}</div>')
            elif k == "thinking":
                md.reset()
                segs.append(f'<div class="seg seg-thinking"><div class="seg-label">Thinking</div>{md.convert(s["text"])}</div>')
            else:
                label = s.get("label") or ("System" if k == "system" else "Tool")
                segs.append(f'<div class="seg seg-{k}"><div class="seg-label">{esc(label)}</div><pre>{esc(s["text"])}</pre></div>')
        ts = m["ts"].strftime("%d %b %Y, %H:%M") if m["ts"] else ""
        out.append(
            f'<section class="msg {m["role"]}"><div class="ts">{esc(ts)}</div>'
            f'<div class="body" contenteditable="true">{"".join(segs)}</div></section>'
        )
    return "\n".join(out)


# ───────────────────────── PDF ─────────────────────────

FONTS = [  # (family, style, file) -- the same fonts the Claude app itself ships
    ("Anthropic Sans", "normal", "AnthropicSans-Romans-Variable-25x258.ttf"),
    ("Anthropic Sans", "italic", "AnthropicSans-Italics-Variable-25x258.ttf"),
    ("Anthropic Serif", "normal", "AnthropicSerif-Romans-Variable-25x258.ttf"),
    ("Anthropic Serif", "italic", "AnthropicSerif-Italics-Variable-25x258.ttf"),
]


def find_font_dir():
    """Folder of fonts inside the locally installed Claude app, or None."""
    if MAC:
        patterns = ["/Applications/Claude.app/Contents/Resources/fonts",
                    os.path.join(glob.escape(HOME), "Applications", "Claude.app", "Contents", "Resources", "fonts")]
    elif WINDOWS:
        local = glob.escape(_env_dir("LOCALAPPDATA", "AppData", "Local"))
        programs = glob.escape(os.environ.get("PROGRAMFILES") or r"C:\Program Files")
        patterns = [os.path.join(local, "AnthropicClaude", "app-*", "resources", "fonts"),
                    os.path.join(local, "Programs", "Claude*", "resources", "fonts"),
                    os.path.join(programs, "WindowsApps", "Claude_*", "app", "resources", "fonts")]
    else:
        patterns = []
    dirs = [d for p in patterns for d in sorted(glob.glob(p), reverse=True)]
    if WINDOWS and not dirs:  # Store-style installs can't be listed; ask Windows where it is
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "(Get-AppxPackage -Name '*Claude*' | Select-Object -First 1).InstallLocation"],
                               capture_output=True, timeout=20)
            loc = r.stdout.decode(errors="replace").strip()
            if loc:
                dirs = [os.path.join(loc, "app", "resources", "fonts")]
        except Exception:
            pass
    return next((d for d in dirs if os.path.isfile(os.path.join(d, FONTS[0][2]))), None)


FONT_DIR = find_font_dir()


def font_css(embed):
    """@font-face rules. embed=True inlines base64 (for the PDF); else served via /font/."""
    import base64
    out = []
    for fam, style, fn in (FONTS if FONT_DIR else []):
        p = os.path.join(FONT_DIR, fn)
        if not os.path.exists(p):
            continue  # falls back to Georgia / system sans below
        if embed:
            with open(p, "rb") as f:
                src = "data:font/ttf;base64," + base64.b64encode(f.read()).decode()
        else:
            src = f"/font/{fn}?t={TOKEN}"
        out.append(f'@font-face {{ font-family:"{fam}"; font-style:{style}; font-weight:100 900; src:url("{src}") format("truetype"); }}')
    return "\n".join(out)


# Palette lifted from the Claude app's own light theme (bg-100 / bg-200 / text-100).
DOC_CSS = """
:root { --paper:#faf9f5; --bubble:#f0eee6; --ink:#141413; --mute:#73726c; --rule:#e3e0d5; --codebg:#f5f4ed; }
html { background: var(--paper); -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 15px/1.6 "Anthropic Sans", -apple-system, "Segoe UI", "Helvetica Neue", sans-serif; }
.doc-title { font: 500 26px/1.25 "Anthropic Serif", Georgia, serif; margin: 0 0 4px; }
.doc-sub { color: var(--mute); font-size: 12.5px; margin: 0 0 28px; }
.msg { margin: 0 0 22px; }
.ts { font-size: 11px; color: var(--mute); margin: 0 0 5px 2px; }
.no-ts .ts { display: none; }
.user .body { background: var(--bubble); border-radius: 14px; padding: 11px 18px; }
.assistant .body { font-family: "Anthropic Serif", Georgia, "Times New Roman", serif; font-size: 16.5px; line-height: 1.62; padding: 0 2px; }
h1,h2,h3,h4 { font-family: "Anthropic Serif", Georgia, serif; font-weight: 600; margin: 18px 0 6px; line-height: 1.3; break-after: avoid; }
.user h1,.user h2,.user h3,.user h4 { font-family: inherit; }
h1 { font-size: 1.4em; } h2 { font-size: 1.22em; } h3 { font-size: 1.08em; }
p { margin: 0 0 12px; }
.seg { margin: 0 0 12px; } .seg:last-child { margin-bottom: 0; } .seg-text > :last-child { margin-bottom: 0; }
.seg-label { break-after: avoid; font: 600 10.5px "Anthropic Sans", -apple-system, "Segoe UI", sans-serif; text-transform: uppercase; letter-spacing: .05em; color: var(--mute); margin-bottom: 4px; }
.seg-thinking { color: var(--mute); font-style: italic; font-size: .94em; border-left: 2px solid var(--rule); padding-left: 12px; }
.seg-tool pre, .seg-system pre { margin: 0; font-size: 11.5px; font-style: normal; }
.seg-system pre { background: transparent; border-style: dashed; color: #55544f; }
.msg.system .body { font-family: "Anthropic Sans", -apple-system, "Segoe UI", sans-serif; }
.hide-thinking .seg-thinking, .hide-tool .seg-tool, .hide-system .seg-system { display: none; }
ul, ol { margin: 0 0 12px 22px; padding: 0; } li { margin-bottom: 4px; } li > p { margin-bottom: 6px; }
strong { font-weight: 650; }
a { color: inherit; text-decoration: underline; text-decoration-color: #b9b6a8; }
hr { border: 0; border-top: 1px solid var(--rule); margin: 18px 0; }
table { border-collapse: collapse; width: 100%; margin: 14px 0; font-family: "Anthropic Sans", -apple-system, "Segoe UI", sans-serif; font-size: 13.5px; line-height: 1.5; }
th, td { border: 1px solid var(--rule); padding: 7px 11px; text-align: left; vertical-align: top; }
th { background: var(--bubble); font-weight: 600; } tr { break-inside: avoid; }
pre { background: var(--codebg); border: 1px solid var(--rule); padding: 12px 15px; border-radius: 10px; white-space: pre-wrap; word-break: break-word; font-size: 12.5px; line-height: 1.55; margin: 12px 0; }
code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: .86em; background: var(--bubble); padding: 1.5px 5px; border-radius: 5px; }
pre code { background: none; padding: 0; font-size: inherit; }
blockquote { border-left: 3px solid #d6d2c4; margin: 12px 0; padding-left: 14px; color: #55544f; }
@page { margin: 16mm; background: #faf9f5; }
.user .body, pre, table { break-inside: avoid; }
"""


def build_pdf_html(title, subtitle, body, timestamps):
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title><style>{font_css(True)}{DOC_CSS}</style></head>"
        f'<body class="{"" if timestamps else "no-ts"}">'
        f'<h1 class="doc-title">{html.escape(title)}</h1><p class="doc-sub">{html.escape(subtitle)}</p>'
        f"{body}</body></html>"
    )


_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}


def safe_name(s):
    s = re.sub(r"[^\w\- .()]+", "", s).strip(" .")[:80].rstrip(" .") or "claude-chat"
    return "chat-" + s if s.split(".")[0].strip().upper() in _RESERVED else s


def _print_with(browser, src_uri, out, profile):
    # throwaway profile so this works even while your normal browser is open
    cmd = [browser, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
           "--no-pdf-header-footer", "--no-first-run", f"--print-to-pdf={out}", src_uri]
    r = subprocess.run(cmd, capture_output=True, timeout=180)
    last = -1
    for _ in range(40):  # some Windows builds return slightly before the file is complete
        size = os.path.getsize(out) if os.path.exists(out) else 0
        if size and size == last:
            return None
        last = size
        time.sleep(0.25)
    return r.stderr.decode(errors="replace")[-300:] or "no file produced"


def export_pdf(page_html, name):
    browsers = browser_candidates()
    if not browsers:
        raise RuntimeError("No Chrome/Edge/Brave found. Use the Print button and choose 'Save as PDF'.")
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, safe_name(name) + ".pdf")
    n = 2
    while os.path.exists(out):  # never overwrite an earlier export
        out = os.path.join(OUT_DIR, f"{safe_name(name)} ({n}).pdf")
        n += 1
    error = ""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src = os.path.join(tmp, "chat.html")
        with open(src, "w", encoding="utf-8", errors="replace") as f:
            f.write(page_html)
        for i, browser in enumerate(browsers):
            try:
                error = _print_with(browser, Path(src).as_uri(), out, os.path.join(tmp, f"profile{i}"))
            except Exception as e:
                error = str(e)
            if error is None:
                return out
    raise RuntimeError("PDF generation failed (try the Print button): " + error)


def reveal(path):
    if WINDOWS:
        subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
    elif MAC:
        subprocess.run(["open", "-R", path])
    else:
        subprocess.run(["xdg-open", os.path.dirname(path)])


# ───────────────────────── web UI ─────────────────────────

APP = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Chat → PDF</title>
<style>
:root { --bg:#faf9f5; --fg:#141413; --mut:#73726c; --line:#e3e0d5; --acc:#c96442; }
* { box-sizing: border-box; }
header.bar { position:sticky; top:0; z-index:5; background:var(--bg); border-bottom:1px solid var(--line); padding:10px 20px; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
button { font:inherit; padding:6px 12px; border:1px solid var(--line); background:transparent; color:var(--fg); border-radius:7px; cursor:pointer; }
button:hover { border-color:var(--mut); } button.pri { background:var(--acc); border-color:var(--acc); color:#fff; } button:disabled { opacity:.5; cursor:default; }
input[type=text] { font:inherit; padding:6px 10px; border:1px solid var(--line); background:transparent; color:var(--fg); border-radius:7px; }
#list { max-width:820px; margin:0 auto; padding:20px; }
.row { display:block; width:100%; text-align:left; padding:12px 14px; margin-bottom:8px; border:1px solid var(--line); border-radius:10px; }
.row .t { font-weight:600; } .row .m { color:var(--mut); font-size:12px; margin-top:3px; }
.tag { font-size:11px; border:1px solid var(--line); border-radius:99px; padding:0 7px; margin-left:6px; color:var(--mut); }
#editor { display:none; } .page { max-width:820px; margin:0 auto; padding:20px 24px 80px; position:relative; }
.hint { color:var(--mut); font-size:12px; margin:0 0 16px; }
#doc .msg { position:relative; } #doc .body { outline:none; }
#doc .body:focus { box-shadow:0 0 0 2px color-mix(in srgb, var(--acc) 40%, transparent); border-radius:6px; }
.msg .delmsg { position:absolute; top:8px; right:10px; font-size:12px; padding:2px 8px; opacity:0; background:var(--bg); color:var(--fg); }
.msg:hover .delmsg { opacity:1; }
#blockx { position:absolute; display:none; width:22px; height:22px; padding:0; line-height:1; border-radius:50%; background:#dc2626; color:#fff; border:none; z-index:4; font-size:14px; }
#status { color:var(--mut); font-size:12px; }
@media print { header.bar, .hint, .delmsg, #blockx, #list { display:none !important; } .page { padding:0; max-width:none; } }
__DOCCSS__
</style></head><body>
<header class="bar">
  <strong>Chat → PDF</strong>
  <span id="editbar" style="display:none;gap:10px;align-items:center;flex-wrap:wrap;display:none">
    <button id="back">← Sessions</button>
    <input type="text" id="title" size="34" placeholder="Title">
    <label><input type="checkbox" id="ts"> timestamps</label>
    <label><input type="checkbox" id="k-thinking"> thinking</label>
    <label><input type="checkbox" id="k-tool"> tool calls</label>
    <label><input type="checkbox" id="k-system"> system / other</label>
    <button id="undo" disabled>Undo delete</button>
    <button id="print">Print…</button>
    <button id="export" class="pri">Export PDF</button>
  </span>
  <span id="status"></span>
</header>
<div id="list"><input type="text" id="q" placeholder="Search sessions…" style="width:100%;margin-bottom:14px"><div id="rows"></div></div>
<div id="editor"><div class="page">
  <p class="hint">Edit freely: click into any message to change or delete text. Hover a paragraph/table/code block and click the red × to remove it, or use “Delete message”. Nothing here touches the original chat.</p>
  <div id="doc"></div>
</div></div>
<button id="blockx" title="Remove this block">×</button>
<script>
const T = new URLSearchParams(location.search).get('t');
const api = (p, o={}) => fetch(p + (p.includes('?')?'&':'?') + 't=' + T, o).then(async r => { const j = await r.json(); if(!r.ok) throw new Error(j.error||r.status); return j; });
const $ = s => document.querySelector(s);
let sessions = [], cur = null, undoStack = [];
const status = (m, bad) => { $('#status').textContent = m; $('#status').style.color = bad ? '#dc2626' : ''; };

function showRows() {
  const q = $('#q').value.toLowerCase();
  $('#rows').innerHTML = sessions.filter(s => (s.title+' '+s.folder).toLowerCase().includes(q)).map(s =>
    `<button class="row" data-id="${s.id}"><div class="t"></div><div class="m"></div></button>`).join('');
  [...$('#rows').children].forEach(el => {
    const s = sessions.find(x => x.id === el.dataset.id);
    el.querySelector('.t').textContent = s.title;
    el.querySelector('.m').textContent = s.folder + ' · ' + s.lastStr;
    if (s.archived) el.querySelector('.m').insertAdjacentHTML('beforeend', '<span class="tag">archived</span>');
  });
}
async function init() { sessions = (await api('/api/sessions')).sessions; showRows(); if (!sessions.length) status('No Claude Code sessions found on this computer. See README.', true); }
$('#q').oninput = showRows;
$('#rows').onclick = async e => {
  const b = e.target.closest('.row'); if (!b) return;
  status('Loading…');
  try {
    const j = await api('/api/session?id=' + b.dataset.id);
    cur = j; $('#doc').innerHTML = j.html; $('#title').value = (sessions.find(x => x.id === b.dataset.id) || {}).title || 'Claude chat'; undoStack = []; $('#undo').disabled = true;
    $('#list').style.display = 'none'; $('#editor').style.display = 'block'; $('#editbar').style.display = 'inline-flex';
    $('#doc').classList.add('no-ts'); KINDS.forEach(k => $('#k-' + k).checked = false); applyKinds(); scrollTo(0,0);
  } catch (err) { status(err.message, true); }
};
$('#back').onclick = () => { $('#editor').style.display='none'; $('#editbar').style.display='none'; $('#list').style.display='block'; status(''); };

function snapshot() { undoStack.push($('#doc').innerHTML); if (undoStack.length > 40) undoStack.shift(); $('#undo').disabled = false; }
$('#undo').onclick = () => { if (undoStack.length) $('#doc').innerHTML = undoStack.pop(); $('#undo').disabled = !undoStack.length; $('#blockx').style.display='none'; };
$('#ts').onchange = () => $('#doc').classList.toggle('no-ts', !$('#ts').checked);
const KINDS = ['thinking', 'tool', 'system'];
const kindOn = k => $('#k-' + k).checked;
function applyKinds() {
  KINDS.forEach(k => $('#doc').classList.toggle('hide-' + k, !kindOn(k)));
  let shown = 0;
  document.querySelectorAll('#doc .msg').forEach(m => {   // hide turns that have nothing visible left
    const vis = [...m.querySelectorAll('.seg')].some(sg => !KINDS.some(k => sg.classList.contains('seg-' + k) && !kindOn(k)));
    m.style.display = vis ? '' : 'none'; if (vis) shown++;
  });
  $('#blockx').style.display = 'none'; status(shown + ' messages shown');
}
KINDS.forEach(k => $('#k-' + k).onchange = applyKinds);

// delete-message buttons (added on the fly so they never get exported)
$('#doc').addEventListener('mouseover', e => {
  const msg = e.target.closest('.msg'); if (msg && !msg.querySelector('.delmsg')) msg.insertAdjacentHTML('afterbegin', '<button class="delmsg" contenteditable="false">Delete message</button>');
  const blk = e.target.closest('.seg-text > *, .body > .seg:not(.seg-text)'); const x = $('#blockx');
  if (blk) { const r = blk.getBoundingClientRect(); x.style.display = 'block'; x.style.top = (scrollY + r.top + 2) + 'px'; x.style.left = (scrollX + r.right - 26) + 'px'; x._blk = blk; }
});
$('#doc').addEventListener('click', e => { const d = e.target.closest('.delmsg'); if (d) { snapshot(); d.closest('.msg').remove(); $('#blockx').style.display='none'; } });
$('#blockx').onclick = () => {
  const b = $('#blockx')._blk; if (!b || !b.isConnected) return; snapshot();
  const par = b.parentElement, body = par.closest('.body'), msg = par.closest('.msg');
  b.remove(); $('#blockx').style.display = 'none';
  if (par.classList.contains('seg-text') && !par.textContent.trim()) par.remove();
  if (!body.querySelector('.seg')) msg.remove();
};
document.addEventListener('scroll', () => { $('#blockx').style.display = 'none'; }, {passive:true});

function cleanDoc() {
  const c = $('#doc').cloneNode(true);
  c.querySelectorAll('.delmsg').forEach(n => n.remove());
  c.querySelectorAll('[contenteditable]').forEach(n => n.removeAttribute('contenteditable'));
  KINDS.forEach(k => { if (!kindOn(k)) c.querySelectorAll('.seg-' + k).forEach(n => n.remove()); });
  c.querySelectorAll('.msg').forEach(m => { m.removeAttribute('style'); if (!m.querySelector('.body').textContent.trim()) m.remove(); });
  return c.innerHTML;
}
$('#export').onclick = async () => {
  $('#export').disabled = true; status('Rendering PDF…');
  try {
    const j = await api('/api/export', { method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ title: $('#title').value, subtitle: cur.subtitle, body: cleanDoc(), timestamps: $('#ts').checked }) });
    status('Saved: ' + j.path);
    await api('/api/reveal', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ path: j.path }) });
  } catch (err) { status(err.message, true); }
  $('#export').disabled = false;
};
$('#print').onclick = () => print();
init();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _auth(self):
        q = parse_qs(urlparse(self.path).query)
        if q.get("t", [""])[0] != TOKEN:
            self._send(403, json.dumps({"error": "forbidden"}))
            return None
        return q

    def do_GET(self):
        u = urlparse(self.path)
        q = self._auth()
        if q is None:
            return
        try:
            if u.path == "/":
                self._send(200, APP.replace("__DOCCSS__", font_css(False) + DOC_CSS), "text/html")
            elif u.path.startswith("/font/"):
                fn = os.path.basename(u.path)
                if not FONT_DIR or fn not in [f[2] for f in FONTS] or not os.path.exists(os.path.join(FONT_DIR, fn)):
                    return self._send(404, json.dumps({"error": "no font"}))
                with open(os.path.join(FONT_DIR, fn), "rb") as f:
                    self._send(200, f.read(), "font/ttf")
            elif u.path == "/api/sessions":
                self._send(200, json.dumps({"sessions": [{k: v for k, v in s.items() if k != "path"} for s in discover_sessions()]}))
            elif u.path == "/api/session":
                sid = q.get("id", [""])[0]
                if sid not in PATHS:
                    discover_sessions()
                if sid not in PATHS:
                    return self._send(404, json.dumps({"error": "session not found"}))
                msgs = load_messages(PATHS[sid])
                dates = [m["ts"] for m in msgs if m["ts"]]
                sub = ""
                if dates:
                    a, b = min(dates), max(dates)
                    sub = a.strftime("%d %b %Y") + ("" if a.date() == b.date() else " – " + b.strftime("%d %b %Y"))
                self._send(200, json.dumps({"subtitle": sub, "count": len(msgs), "html": render_messages(msgs)}))
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as e:
            self._send(500, json.dumps({"error": str(e)}))

    def do_POST(self):
        u = urlparse(self.path)
        if self._auth() is None:
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/api/export":
                page = build_pdf_html(data.get("title") or "Claude chat", data.get("subtitle", ""), data.get("body", ""), data.get("timestamps", False))
                self._send(200, json.dumps({"path": export_pdf(page, data.get("title") or "claude-chat")}))
            elif u.path == "/api/reveal":
                p = data.get("path", "")
                if os.path.dirname(p) == OUT_DIR and p.endswith(".pdf") and os.path.isfile(p):
                    reveal(p)
                self._send(200, "{}")
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as e:
            self._send(500, json.dumps({"error": str(e)}))


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}/?t={TOKEN}"
    print("Chat to PDF is running. Opening", url, flush=True)
    print("Keep this window open while you work; close it (or press Ctrl+C) when done.", flush=True)
    if not os.path.isdir(PROJECTS):
        print("Note: no Claude Code sessions found at", ascii(PROJECTS), flush=True)
    if "--no-open" not in sys.argv:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
