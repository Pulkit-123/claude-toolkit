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
import io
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
import zipfile
from datetime import datetime
from html.parser import HTMLParser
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
        # A title taken from the first message must not carry a full path into the PDF and its file name.
        plain, names = _hold_files(first_user)
        for i, name in enumerate(names):
            plain = plain.replace(f"\ue000{i}\ue001", name)
        plain = " ".join(plain.split())
        title = custom or title or ai or (plain[:70] + ("…" if len(plain) > 70 else ""))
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
    sessions += [chat_row(sid, conv) for sid, conv in IMPORTED.items()]
    sessions.sort(key=lambda s: s["last"], reverse=True)
    PATHS.update({x["id"]: x["path"] for x in sessions if x.get("path")})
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


# ───────────────────────── Claude Chat (claude.ai) data export ─────────────────────────
# Chats from the Claude app's Chat tab live on Anthropic's servers, not on this computer.
# The official export (Settings > Privacy > Export data) is read here and kept in memory only.

IMPORTED = {}  # id -> conversation, until this window is closed
MAX_IMPORT = 600 * 1024 * 1024  # upload
MAX_UNPACKED = 1536 * 1024 * 1024


def read_export(data):
    """Bytes of the export .zip, or of its conversations.json -> list of conversations."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as pack:
            found = [i for i in pack.infolist() if i.filename.rsplit("/", 1)[-1] == "conversations.json"]
            if not found:
                raise ValueError("That zip has no conversations.json. Choose the zip from Claude's data export.")
            if sum(i.file_size for i in found) > MAX_UNPACKED:
                raise ValueError("That export is too large to open.")
            parts = [pack.read(i) for i in found]
    else:
        parts = [data]
    out = []
    for part in parts:
        try:
            rows = json.loads(part.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError):
            raise ValueError("Could not read that file. Choose the export .zip or its conversations.json.")
        if not isinstance(rows, list):
            raise ValueError("That is not a Claude conversations.json.")
        out += [c for c in rows if isinstance(c, dict) and isinstance(c.get("chat_messages"), list)]
    return out


def add_export(data):
    """Remember the conversations that have messages; returns how many were read."""
    count = 0
    for n, conv in enumerate(read_export(data)):
        if not conv["chat_messages"]:
            continue
        key = re.sub(r"[^A-Za-z0-9-]", "", str(conv.get("uuid") or "")) or f"n{len(IMPORTED)}-{n}"
        IMPORTED["chat-" + key] = conv
        count += 1
    if not count:
        raise ValueError("No Claude chats found in that file.")
    return count


def chat_row(sid, conv):
    first = next((s["text"] for m in chat_messages(conv) if m["role"] == "user"
                  for s in m["segs"] if s["kind"] == "text"), "")
    first = re.sub(r"<[^>]+>", "", first).strip()
    title = str(conv.get("name") or "").strip() or first[:70] or "Untitled chat"
    when = _fmt_ts(str(conv.get("updated_at") or conv.get("created_at") or "")) or datetime(2000, 1, 1)
    return {"id": sid, "title": title, "folder": "Claude Chat", "last": when.timestamp() * 1000,
            "lastStr": when.strftime("%d %b %Y, %H:%M"), "archived": False, "desktop": False}


def _current_branch(rows):
    """Editing or retrying a message leaves older branches in the export; keep the newest one."""
    by_id = {r["uuid"]: r for r in rows if r.get("uuid")}
    if not rows or not all(r.get("parent_message_uuid") for r in rows):
        return rows
    node = max(rows, key=lambda r: str(r.get("created_at") or ""))
    chain, seen = [], set()
    while node is not None and id(node) not in seen:
        seen.add(id(node))
        chain.append(node)
        parent = node["parent_message_uuid"]
        node = by_id.get(parent)
        if node is None and not parent.startswith("00000000-"):
            return rows  # a link is missing: better to show everything than to drop messages
    return chain[::-1]


def chat_messages(conv):
    """Same shape as load_messages, from one exported conversation."""
    msgs = []
    for row in _current_branch([r for r in conv.get("chat_messages", []) if isinstance(r, dict)]):
        human = row.get("sender") == "human"
        blocks = [b for b in row.get("content") or [] if isinstance(b, dict)]
        if not any(b.get("type") in ("text", "thinking", "tool_use", "tool_result") for b in blocks):
            blocks = [{"type": "text", "text": row.get("text") or ""}]
        segs = []
        for b in blocks:
            kind = b.get("type")
            if kind == "text" and str(b.get("text") or "").strip():
                segs.append({"kind": "text", "text": str(b["text"]).strip()})
            elif kind == "thinking" and str(b.get("thinking") or "").strip():
                segs.append({"kind": "thinking", "text": str(b["thinking"]).strip()})
            elif kind == "tool_use":
                segs.append({"kind": "tool", "label": str(b.get("name") or "Tool"),
                             "text": _tool_input(b.get("name"), b.get("input"))})
            elif kind == "tool_result":
                segs.append({"kind": "tool", "label": "Result", "text": _result_text(b.get("content"))})
        files = [f for f in (row.get("attachments") or []) + (row.get("files") or []) if isinstance(f, dict)]
        names = list(dict.fromkeys(str(f["file_name"]) for f in files if f.get("file_name")))
        if names:
            segs.insert(0, {"kind": "files", "text": "", "names": names})
        for f in files:
            if str(f.get("extracted_content") or "").strip():
                segs.append({"kind": "system", "label": "Attached: " + str(f.get("file_name") or "pasted text"),
                             "text": _clip(str(f["extracted_content"]), 2500)})
        if not segs:
            continue
        role = "user" if human and any(s["kind"] != "tool" for s in segs) else "assistant"
        ts = _fmt_ts(str(row.get("created_at") or ""))
        if role == "assistant" and msgs and msgs[-1]["role"] == "assistant":
            msgs[-1]["segs"] += segs
        else:
            msgs.append({"role": role, "ts": ts, "segs": segs})
    return msgs


# ───────────────────────── rendering ─────────────────────────

_TAGS = {"p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "table", "thead", "tbody",
         "tr", "th", "td", "pre", "code", "em", "strong", "b", "i", "u", "s", "del", "sup", "sub",
         "blockquote", "a", "span"}
_ATTRS = {"a": {"href", "title"}, "code": {"class"}, "ol": {"start"}, "th": {"style"}, "td": {"style"}}


class _Safe(HTMLParser):
    """Keeps the formatting Markdown produces; any other tag in a chat is shown as the text it is."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []

    def handle_starttag(self, tag, attrs):
        # An unexpected attribute means it was probably not markup at all ("if a<b and c>d").
        if tag not in _TAGS or any(k not in _ATTRS.get(tag, ()) for k, _ in attrs):
            self.out.append(html.escape(self.get_starttag_text()))
            return
        kept = "".join(
            f' {k}="{html.escape(v)}"' for k, v in attrs
            if v is not None
            and (k != "href" or re.match(r"(https?:|mailto:|#)", v, re.I))
            and (k != "style" or re.fullmatch(r"text-align:\s*(left|right|center);?", v)))
        self.out.append(f"<{tag}{kept}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self.out.append(f"</{tag}>" if tag in _TAGS else html.escape(f"</{tag}>"))

    def handle_data(self, data):
        self.out.append(data.replace("<", "&lt;").replace(">", "&gt;"))

    def handle_entityref(self, name):
        self.out.append(f"&{name};")

    def handle_charref(self, name):
        self.out.append(f"&#{name};")


def safe_html(fragment):
    parser = _Safe()
    parser.feed(fragment.replace("<!", "&lt;!").replace("<?", "&lt;?"))  # comments and the like show as text
    parser.close()
    return "".join(parser.out)


_ATTACH = re.compile(r'(?<![\w.])@(?:"((?:/|~[/\\]|[A-Za-z]:\\)[^"\n]+)"|((?:/|~[/\\]|[A-Za-z]:\\)[^\s"]+))')
_LOCAL_LINK = re.compile(r'<a href="(?!https?:|mailto:|#)[^"]*"[^>]*>(.*?)</a>', re.S)


def _chip(name):
    return f'<span class="file">{html.escape(name)}</span>'


def _hold_files(text):
    """Replace attached-file paths by markers Markdown leaves alone; returns (text, names)."""
    names = []

    def hold(match):
        p = (match.group(1) or match.group(2)).rstrip("/\\")
        names.append(re.split(r"[/\\]", p)[-1])
        return f"\ue000{len(names) - 1}\ue001"  # Markdown strips \x02 and \x03

    return _ATTACH.sub(hold, text), names


def _markdown(md, text):
    md.reset()
    return safe_html(md.convert(_separate_lists(text)))


_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_LIST_START = re.compile(r"^ {0,3}(?:[-*+]|1[.)])\s+\S")


def _separate_lists(text):
    """Markdown needs a blank line before a list; chat messages often omit it."""
    out, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif (not fenced and out and _LIST_START.match(line) and out[-1].strip()
              and not _ITEM.match(out[-1]) and not out[-1].startswith((" ", "\t"))):
            out.append("")
        out.append(line)
    return "\n".join(out)


def render_messages(msgs):
    md = markdown.Markdown(extensions=["markdown.extensions." + x for x in ("tables", "fenced_code", "nl2br", "sane_lists")])
    esc = html.escape
    out = []
    for m in msgs:
        segs = []
        for s in m["segs"]:
            k = s["kind"]
            if k == "text":
                text, names = _hold_files(s["text"]) if m["role"] == "user" else (s["text"], [])
                converted = _LOCAL_LINK.sub(r"\1", _markdown(md, text))  # no local paths hidden in PDF links
                for i, name in enumerate(names):
                    converted = converted.replace(f"\ue000{i}\ue001", _chip(name))
                segs.append(f'<div class="seg seg-text">{converted}</div>')
            elif k == "files":
                segs.append('<div class="seg seg-text"><p>' + " ".join(map(_chip, s["names"])) + "</p></div>")
            elif k == "thinking":
                segs.append(f'<div class="seg seg-thinking"><div class="seg-label">Thinking</div>{_markdown(md, s["text"])}</div>')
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
.file { font-family: "Anthropic Sans", -apple-system, "Segoe UI", sans-serif; font-size: .88em; background: var(--paper); border: 1px solid var(--rule); border-radius: 6px; padding: 1px 7px; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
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
.import { display:flex; gap:12px; align-items:center; margin-bottom:14px; color:var(--mut); font-size:12px; } .import button { flex:none; color:var(--fg); font-size:13px; }
.tag { font-size:11px; border:1px solid var(--line); border-radius:99px; padding:0 7px; margin-left:6px; color:var(--mut); }
#editor { display:none; } .page { max-width:884px; margin:0 auto; padding:20px 56px 80px; position:relative; }
.hint { color:var(--mut); font-size:12px; margin:0 0 16px; }
#doc .msg { position:relative; } #doc .body { outline:none; }
#doc .body:focus { box-shadow:0 0 0 2px color-mix(in srgb, var(--acc) 40%, transparent); border-radius:6px; }
.msg .delmsg { position:absolute; top:-15px; right:0; font-size:11px; padding:1px 8px; opacity:0; background:var(--bg); color:var(--fg); z-index:3; }
.msg:hover .delmsg { opacity:1; }
#doc .body { cursor:text; } #doc .body:hover:not(:focus) { box-shadow:0 0 0 1px var(--line); border-radius:6px; }
#tools { position:absolute; display:none; gap:3px; z-index:4; }
#tools button { width:21px; height:21px; padding:0; line-height:1; border-radius:50%; color:#fff; border:none; font-size:14px; }
#addline { background:#73726c; } #blockx { background:#dc2626; }
#doc .target { outline:2px dashed #dc2626; outline-offset:2px; }
.brk { flex-basis:100%; height:0; } #count { color:var(--mut); font-size:12px; }
::highlight(hit) { background:#ffd54a; color:#141413; }
#status { color:var(--mut); font-size:12px; }
@media print { header.bar, .hint, .delmsg, #tools, #list { display:none !important; } .page { padding:0; max-width:none; } }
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
    <button id="undo" disabled>Undo</button>
    <button id="print">Print…</button>
    <button id="export" class="pri">Export PDF</button>
    <span class="brk"></span>
    <input type="text" id="find" size="16" placeholder="Find a word…">
    <input type="text" id="repl" size="16" placeholder="Replace with…">
    <label><input type="checkbox" id="case"> match case</label>
    <button id="next">Find next</button>
    <button id="rep1">Replace</button>
    <button id="repall">Replace all</button>
    <button id="paths" title="Turn long file paths into just the file or folder name">Shorten file paths</button>
    <span id="count"></span>
  </span>
  <span id="status"></span>
</header>
<div id="list"><div class="import">
  <div>Claude Code sessions are listed automatically. For chats from the Claude app's <b>Chat</b> tab or claude.ai: in Claude open <b>Settings &gt; Privacy &gt; Export data</b>, download the zip from the email, then open it here.</div>
  <button id="openexport">Open Claude Chat export…</button><input type="file" id="exportfile" accept=".zip,.json" multiple hidden>
</div><input type="text" id="q" placeholder="Search sessions…" style="width:100%;margin-bottom:14px"><div id="rows"></div></div>
<div id="editor"><div class="page">
  <p class="hint">Click in any message and type to change words. Press Enter to add a line, Backspace to remove one. Hover a line, bullet or block for <b>+</b> (add a line below) and <b>×</b> (remove it). Undo or ⌘Z / Ctrl+Z reverses edits. Nothing here touches the original chat.</p>
  <div id="doc"></div>
</div></div>
<span id="tools"><button id="addline" title="Add a line below">+</button><button id="blockx" title="Remove this">×</button></span>
<script>
const T = new URLSearchParams(location.search).get('t');
const api = (p, o={}) => fetch(p + (p.includes('?')?'&':'?') + 't=' + T, o).then(async r => { const j = await r.json(); if(!r.ok) throw new Error(j.error||r.status); return j; });
const $ = s => document.querySelector(s);
let sessions = [], cur = null, undoStack = [], dirty = false, lastType = 0, hit = null;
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
async function init() { sessions = (await api('/api/sessions')).sessions; showRows(); if (!sessions.length) status('No Claude Code sessions on this computer. You can still open a Claude Chat export.'); }
$('#q').oninput = showRows;
$('#openexport').onclick = () => $('#exportfile').click();
$('#exportfile').onchange = async e => {
  const files = [...e.target.files]; if (!files.length) return;
  let added = 0;
  try {
    for (const f of files) { status('Reading ' + f.name + '…'); added += (await api('/api/import', { method:'POST', body:f })).added; }
    sessions = (await api('/api/sessions')).sessions; $('#q').value = 'Claude Chat'; showRows();
    status(added + (added === 1 ? ' Claude chat' : ' Claude chats') + ' opened. Kept only until you close the tool.');
  } catch (err) { status(err.message, true); }
  e.target.value = '';
};
$('#rows').onclick = async e => {
  const b = e.target.closest('.row'); if (!b) return;
  status('Loading…');
  try {
    const j = await api('/api/session?id=' + b.dataset.id);
    cur = j; $('#doc').innerHTML = j.html; $('#title').value = (sessions.find(x => x.id === b.dataset.id) || {}).title || 'Claude chat'; undoStack = []; $('#undo').disabled = true; dirty = false; lastType = 0; clearHit(); $('#find').value = $('#repl').value = $('#count').textContent = '';
    $('#list').style.display = 'none'; $('#editor').style.display = 'block'; $('#editbar').style.display = 'inline-flex';
    $('#doc').classList.add('no-ts'); KINDS.forEach(k => $('#k-' + k).checked = false); applyKinds(); scrollTo(0,0);
  } catch (err) { status(err.message, true); }
};
$('#back').onclick = () => { if (dirty && !confirm('Leave this chat? Your edits will be lost.')) return; dirty = false; hideTools(); clearHit(); $('#editor').style.display='none'; $('#editbar').style.display='none'; $('#list').style.display='block'; status(''); };

function snapshot() {
  untarget(); undoStack.push($('#doc').innerHTML); if (undoStack.length > 60) undoStack.shift();
  $('#undo').disabled = false; dirty = true; lastType = 0;
}
function undo() {
  if (!undoStack.length) return;
  $('#doc').innerHTML = undoStack.pop(); $('#undo').disabled = !undoStack.length; lastType = 0;
  hideTools(); clearHit(); applyKinds();
}
$('#undo').onclick = undo;
addEventListener('beforeunload', e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
$('#ts').onchange = () => $('#doc').classList.toggle('no-ts', !$('#ts').checked);
const KINDS = ['thinking', 'tool', 'system'];
const kindOn = k => $('#k-' + k).checked;
function applyKinds() {
  KINDS.forEach(k => $('#doc').classList.toggle('hide-' + k, !kindOn(k)));
  let shown = 0;
  const segOn = sg => !KINDS.some(k => sg.classList.contains('seg-' + k) && !kindOn(k));
  document.querySelectorAll('#doc .msg').forEach(m => {   // hide turns that have nothing visible left
    const vis = [...m.querySelector('.body').childNodes].some(n => n.nodeType === 1 && n.classList.contains('seg') ? segOn(n) : n.textContent.trim());
    m.style.display = vis ? '' : 'none'; if (vis) shown++;
  });
  hideTools(); status(shown + ' messages shown');
}
KINDS.forEach(k => $('#k-' + k).onchange = applyKinds);

// ── typing: one undo step per burst of edits; pasted text arrives plain ──
$('#doc').addEventListener('beforeinput', e => {
  if (e.inputType.startsWith('history')) { e.preventDefault(); if (e.inputType === 'historyUndo') undo(); return; }
  const now = Date.now(); if (now - lastType > 1000) snapshot(); lastType = now;
});
$('#doc').addEventListener('paste', e => { e.preventDefault(); document.execCommand('insertText', false, e.clipboardData.getData('text/plain')); });
$('#doc').addEventListener('focusin', () => { document.execCommand('defaultParagraphSeparator', false, 'p'); lastType = 0; });
addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.key.toLowerCase() === 'z' && $('#editor').style.display === 'block' && document.activeElement.tagName !== 'INPUT') { e.preventDefault(); undo(); }
});

// ── hover tools in the left margin (added on the fly so they never get exported) ──
const tools = $('#tools');
function untarget() { document.querySelectorAll('#doc .target').forEach(n => { n.classList.remove('target'); if (!n.className) n.removeAttribute('class'); }); }
function hideTools() { untarget(); tools.style.display = 'none'; tools._blk = null; }
$('#doc').addEventListener('mouseover', e => {
  const msg = e.target.closest('.msg'); if (msg && !msg.querySelector('.delmsg')) msg.insertAdjacentHTML('afterbegin', '<button class="delmsg" contenteditable="false">Delete message</button>');
  const blk = e.target.closest('.seg-text li, .seg-text tr, .seg-text > *, .body > .seg:not(.seg-text)');
  if (!blk) return;
  if (tools._blk && blk !== tools._blk && blk.contains(tools._blk)) return;   // crossing a list's indent on the way to the buttons
  const r = blk.getBoundingClientRect();
  tools.style.display = 'flex'; tools._blk = blk;
  tools.style.top = (scrollY + r.top + 1) + 'px'; tools.style.left = (scrollX + $('.page').getBoundingClientRect().left + 6) + 'px';
});
$('#blockx').onmouseenter = () => tools._blk && tools._blk.classList.add('target');
$('#blockx').onmouseleave = untarget;
$('#doc').addEventListener('click', e => { const d = e.target.closest('.delmsg'); if (d) { snapshot(); d.closest('.msg').remove(); hideTools(); } });
$('#blockx').onclick = () => {
  const b = tools._blk; if (!b || !b.isConnected) return; snapshot();
  const msg = b.closest('.msg'), body = msg.querySelector('.body');
  let par = b.parentElement; b.remove(); hideTools();
  while (par !== body && !par.textContent.trim()) { const up = par.parentElement; par.remove(); par = up; }   // drop emptied lists/tables
  if (!body.textContent.trim()) msg.remove();
};
$('#addline').onclick = () => {
  const b = tools._blk; if (!b || !b.isConnected) return; snapshot();
  let el;
  if (b.tagName === 'LI') el = document.createElement('li');
  else if (b.tagName === 'TR') { el = b.cloneNode(true); [...el.children].forEach(c => c.innerHTML = '<br>'); }
  else { el = document.createElement('p'); el.className = 'added'; }
  if (b.tagName !== 'TR') el.innerHTML = '<br>';
  if (b.classList.contains('seg')) { const sg = document.createElement('div'); sg.className = 'seg seg-text'; sg.append(el); b.after(sg); }
  else if (b.tagName === 'TR' && b.parentElement.tagName === 'THEAD') { const tb = b.closest('table').tBodies[0]; if (!tb) return; el.querySelectorAll('th').forEach(c => { const td = document.createElement('td'); td.innerHTML = '<br>'; c.replaceWith(td); }); tb.prepend(el); }
  else b.after(el);
  const target = el.tagName === 'TR' ? el.firstElementChild : el;
  target.closest('.body').focus({ preventScroll: true });
  const range = document.createRange(); range.setStart(target, 0); range.collapse(true);
  getSelection().removeAllRanges(); getSelection().addRange(range); hideTools();
};
document.addEventListener('scroll', hideTools, { passive: true });

// ── find / replace ──
const textNodes = () => [...document.querySelectorAll('#doc .body')].flatMap(b => { const w = document.createTreeWalker(b, NodeFilter.SHOW_TEXT), out = []; while (w.nextNode()) out.push(w.currentNode); return out; });
const findRe = () => new RegExp($('#find').value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), $('#case').checked ? 'g' : 'gi');
const matches = () => $('#find').value ? textNodes().flatMap(node => [...node.nodeValue.matchAll(findRe())].map(m => ({ node, start: m.index, end: m.index + m[0].length }))) : [];
const isShown = m => m.node.parentElement.getClientRects().length > 0;
function clearHit() { hit = null; if (window.CSS && CSS.highlights) CSS.highlights.delete('hit'); }
function showCount() {
  const all = matches(), vis = all.filter(isShown).length;
  $('#count').textContent = $('#find').value ? vis + ' found' + (all.length > vis ? ` (+${all.length - vis} in switched-off parts)` : '') : '';
}
function findNext() {
  const vis = matches().filter(isShown);
  if (!vis.length) { clearHit(); showCount(); return; }
  let i = 0;
  if (hit && hit.node.isConnected) i = Math.max(0, vis.findIndex(m => m.node === hit.node ? m.start >= hit.end : hit.node.compareDocumentPosition(m.node) & Node.DOCUMENT_POSITION_FOLLOWING));
  hit = vis[i];
  const r = document.createRange(); r.setStart(hit.node, hit.start); r.setEnd(hit.node, hit.end);
  if (window.Highlight && CSS.highlights) CSS.highlights.set('hit', new Highlight(r));   // marks it without moving the cursor
  hit.node.parentElement.scrollIntoView({ block: 'center' });
  $('#count').textContent = `${i + 1} of ${vis.length}`;
}
$('#find').oninput = $('#case').onchange = () => { clearHit(); showCount(); };
$('#find').onkeydown = $('#repl').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); findNext(); } };
$('#next').onclick = findNext;
$('#rep1').onclick = () => {
  const still = hit && hit.node.isConnected && matches().some(m => m.node === hit.node && m.start === hit.start);
  if (!still) return findNext();
  snapshot();
  const v = hit.node.nodeValue, w = $('#repl').value;
  hit.node.nodeValue = v.slice(0, hit.start) + w + v.slice(hit.end);
  hit.end = hit.start + w.length; findNext();
};
function rewriteText(fn) {   // apply fn to every text node; one undo step
  const changes = textNodes().map(n => [n, fn(n.nodeValue)]).filter(([n, v]) => v !== n.nodeValue);
  if (changes.length) { snapshot(); changes.forEach(([n, v]) => n.nodeValue = v); clearHit(); }
}
$('#repall').onclick = () => {
  const n = matches().length; if (!n) return showCount();
  const w = $('#repl').value; rewriteText(v => v.replace(findRe(), () => w));
  $('#count').textContent = ''; status(`Replaced ${n} (Undo reverses it)`);
};

// ── long file paths → just the file or folder name ──
const QUOTED_PATH = /(["'`])((?:~(?=[\/\\])|\/(?:Users|home|private|tmp|var|Volumes|Applications|opt)(?=\/)|[A-Za-z]:(?:\\{1,2}|\/)Users(?=[\/\\]))[\/\\][^"'`\n]*)\1/g;
const BARE_PATH = /(?<![\w.:\/\\-])(?:~(?=[\/\\])|\/(?:Users|home|private|tmp|var|Volumes|Applications|opt)(?=\/)|[A-Za-z]:(?:\\{1,2}|\/)Users(?=[\/\\]))(?:(?:\/|\\{1,2})(?![^\/\\\n]*\s~)[^\/\\\n"'`<>| ](?:[^\/\\\n"'`<>|]{0,80}?[^\/\\\n"'`<>| ])?(?=[\/\\]))*(?:\/|\\{1,2})[^\s\/\\"'`<>|),;\]]*/g;
function shortPath(p) {
  const tail = (p.match(/[.:]+$/) || [''])[0]; p = p.slice(0, p.length - tail.length);
  if (/^(\/(Users|home)\/[^\/]+|[A-Za-z]:(?:\\{1,2}|\/)Users(?:\\{1,2}|\/)[^\\\/]+)[\/\\]*$/.test(p)) return '~' + tail;   // a bare home folder would show the user name
  const parts = p.split(/[\/\\]/).filter(Boolean);
  return parts[parts.length - 1] + (/[\/\\]$/.test(p) ? '/' : '') + tail;
}
$('#paths').onclick = () => {
  let n = 0;
  rewriteText(v => v.replace(QUOTED_PATH, (all, q, p) => (n++, q + shortPath(p) + q)).replace(BARE_PATH, p => (n++, shortPath(p))));
  status(n ? `Shortened ${n} file path${n > 1 ? 's' : ''} (Undo reverses it)` : 'No long file paths found');
};

function cleanDoc() {
  const c = $('#doc').cloneNode(true);
  c.querySelectorAll('.delmsg').forEach(n => n.remove());
  c.querySelectorAll('.target').forEach(n => n.classList.remove('target'));
  c.querySelectorAll('p.added').forEach(n => { if (!n.textContent.trim()) n.remove(); });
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
    status('Saved: ' + j.path); dirty = false;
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
                if sid not in PATHS and sid not in IMPORTED:
                    discover_sessions()
                if sid not in PATHS and sid not in IMPORTED:
                    return self._send(404, json.dumps({"error": "session not found"}))
                msgs = chat_messages(IMPORTED[sid]) if sid in IMPORTED else load_messages(PATHS[sid])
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
            if u.path == "/api/import":
                if n > MAX_IMPORT:
                    self.close_connection = True
                    return self._send(413, json.dumps({"error": "That file is too large to open."}))
                try:
                    return self._send(200, json.dumps({"added": add_export(self.rfile.read(n))}))
                except (ValueError, zipfile.BadZipFile) as e:
                    return self._send(400, json.dumps({"error": str(e)}))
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
