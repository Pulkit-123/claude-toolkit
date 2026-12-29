#!/usr/bin/env python3
"""Rebuild skills-index.json: every installed plugin, its skills and what switching it on would run."""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
MARKETS = os.path.join(CONFIG, "plugins", "marketplaces")


def utf8_output():
    """Windows consoles may not be UTF-8; never crash while printing a description."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")


def run_claude(*args, **options):
    """Run the claude command. On Windows it can be claude.cmd, which only a full path finds."""
    found = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not found:
        sys.exit("The `claude` command was not found. Install the Claude Code command line "
                 "(https://code.claude.com/docs/en/setup), open a new terminal, or set CLAUDE_BIN to its full path.")
    options.setdefault("check", False)
    return subprocess.run(  # noqa: PLW1510 - check is in options
        [found, *args], capture_output=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, **options,
    )


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def load(path):
    try:
        return json.loads(read(path))
    except ValueError:
        return {}


def front(path):
    text = read(path)
    match = re.match(r"---\s*\n(.*?)\n---", text, re.DOTALL)
    block = match.group(1) if match else ""
    desc = re.search(r"^description:\s*(.*(?:\n[ \t]+.*)*)", block, re.MULTILINE)
    value = " ".join(desc.group(1).split()) if desc else ""
    return value.lstrip(">|- ").strip("\"'")[:240]


def servers(root, manifest):
    found = {}
    declared = manifest.get("mcpServers")
    sources = [load(os.path.join(root, ".mcp.json"))]
    if isinstance(declared, dict):
        sources.append(declared)
    elif isinstance(declared, str):
        sources.append(load(os.path.join(root, declared)))
    for source in sources:
        if not isinstance(source, dict):
            continue
        block = source.get("mcpServers", source)
        if not isinstance(block, dict):
            continue
        for name, spec in block.items():
            if isinstance(spec, dict):
                found[name] = "local program" if spec.get("command") else "online service"
    return found


def main():
    # Asked from the top folder, so no one project's switches are mixed in.
    out = run_claude("plugin", "list", "--json", check=True, cwd=os.path.abspath(os.sep)).stdout
    index = []
    seen = set()
    for item in json.loads(out):
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        root = item.get("installPath")
        if not root:
            continue
        manifest = load(os.path.join(root, ".claude-plugin", "plugin.json"))
        hooks = load(os.path.join(root, "hooks", "hooks.json")).get("hooks") or manifest.get("hooks")
        mcp = servers(root, manifest)
        skills = []
        entry = {}
        market = item["id"].split("@")[1]
        catalogue = load(os.path.join(MARKETS, market, ".claude-plugin", "marketplace.json"))
        for plugin in catalogue.get("plugins", []):
            if plugin.get("name") == item["id"].split("@")[0]:
                entry = plugin
        declared = entry.get("skills") or manifest.get("skills")
        if isinstance(declared, str):
            declared = [declared]
        for base in declared or ["skills"]:
            top = os.path.normpath(os.path.join(root, base))
            for folder, dirs, files in os.walk(top):
                dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
                if "SKILL.md" in files:
                    path = os.path.join(folder, "SKILL.md")
                    skills.append({"name": os.path.basename(folder), "path": path, "about": front(path)})
        for kind in ("commands", "agents"):
            folder = os.path.join(root, kind)
            if os.path.isdir(folder):
                for name in sorted(os.listdir(folder)):
                    if name.endswith(".md"):
                        path = os.path.join(folder, name)
                        skills.append({"name": name[:-3], "path": path, "about": front(path)})
        ask = []
        if hooks:
            ask.append("has hooks")
        if "local program" in mcp.values():
            ask.append("starts a local program")
        index.append({"id": item["id"], "about": " ".join((entry.get("description")
                      or manifest.get("description") or "").split())[:240],
                      "ask_first": ask, "connectors": mcp, "skills": skills})
    with open(os.path.join(HERE, "skills-index.json"), "w", encoding="utf-8") as handle:
        json.dump(index, handle, indent=1)
    write_listing(index, json.loads(out))
    return index


def write_listing(index, listed):
    """PLUGINS.md: what is installed, then what each catalog still offers."""
    have = {p["id"] for p in index}
    always = {p["id"] for p in listed if p.get("enabled") and p.get("scope") == "user"}

    def cell(text, size):
        text = " ".join((text or "").split()).replace("|", "/")
        return text if len(text) <= size else text[: size - 1] + "…"

    lines = ["# Plugins: installed and not yet installed", "",
             "Generated by `index.py`. Per-folder switches are not shown here; run `plug.py status` in a folder.",
             "", f"## Installed ({len(index)})", "",
             "| Plugin | Everywhere | Ask first | Skills, commands, agents |", "|---|---|---|---|"]
    for p in sorted(index, key=lambda p: (p["id"].split("@")[1], p["id"])):
        names = cell(", ".join(sorted({s["name"] for s in p["skills"]})), 220)
        lines.append(f"| `{p['id']}` | {'on' if p['id'] in always else ''} | {', '.join(p['ask_first'])} | {names} |")
    lines += ["", "## Not yet installed (install only after a yes)"]
    for market in sorted(os.listdir(MARKETS)) if os.path.isdir(MARKETS) else []:
        data = load(os.path.join(MARKETS, market, ".claude-plugin", "marketplace.json"))
        rest = [x for x in data.get("plugins", []) if f"{x['name']}@{data.get('name', market)}" not in have]
        if rest:
            lines += ["", f"### `{data.get('name', market)}` ({len(rest)})", "", "| Plugin | What it does |", "|---|---|"]
            lines += [f"| `{x['name']}` | {cell(x.get('description'), 120)} |" for x in sorted(rest, key=lambda x: x["name"])]
    with open(os.path.join(HERE, "PLUGINS.md"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    utf8_output()
    data = main()
    print(len(data), "plugins,", sum(len(p["skills"]) for p in data), "skills indexed")
    print("ask first:", sum(bool(p["ask_first"]) for p in data))
    for plugin in data:
        if plugin["ask_first"]:
            print("  ", plugin["id"], "-", ", ".join(plugin["ask_first"]))
    print("no skills found:", [p["id"] for p in data if not p["skills"]])
