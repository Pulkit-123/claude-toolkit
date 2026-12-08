#!/usr/bin/env python3
"""Find, switch on and switch off Claude Code plugins, one task at a time.

  plug.py status                 what is on in the current folder
  plug.py find WORD [WORD...]    search installed skills (with file paths), plugins
                                 not yet installed, and every claudecowork.im listing
  plug.py profiles               show the task bundles
  plug.py on NAME [NAME...]      switch on in the CURRENT folder only
  plug.py off NAME [NAME...]     switch off in the current folder
  plug.py use PROFILE            switch on a whole bundle in the current folder
  plug.py drop PROFILE           switch that bundle off again

Add --everywhere to on/off to change all folders instead of just this one.
Plugins that have hooks or start a local program need --approved, which means
the user has said yes to that plugin.
NAME is a plugin name (data) or full id (data@knowledge-work-plugins).
Restart the Claude session in that folder after switching.
"""
import csv
import json
import os
import re
import subprocess
import sys

from index import MARKETS, run_claude, utf8_output

HERE = os.path.dirname(os.path.realpath(__file__))
# Names come from other people's catalogs; only plain ones are ever passed to a command.
PLAIN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9._-]*")

PROFILES = {
    "app": ["swift-lsp", "feature-dev", "pr-review-toolkit", "security-guidance"],
    "python": ["modern-python", "property-based-testing", "pr-review-toolkit", "security-guidance"],
    "audit": ["insecure-defaults", "differential-review", "supply-chain-risk-auditor"],
    "process": ["superpowers"],
    "design": ["ui-ux-pro-max", "design@knowledge-work-plugins", "playground"],
    "finance": ["financial-analysis", "finance@knowledge-work-plugins"],
    "markets-research": ["equity-research", "pm-market-research"],
    "deals": ["investment-banking", "private-equity"],
    "data": ["data@knowledge-work-plugins", "pm-data-analytics"],
    "strategy": ["pm-product-strategy", "pm-market-research", "pm-go-to-market"],
    "product": ["product-management", "pm-product-discovery", "pm-execution"],
    "marketing": ["marketing@knowledge-work-plugins", "marketing-skills"],
    "ops": ["operations"],
    "jobs": ["pm-toolkit", "human-resources"],
    "daily": ["productivity"],
    "learn": ["learning-output-style"],
    "build-skills": ["plugin-dev", "hookify", "example-skills"],
    "gemini": ["gemini-skills"],
    "games": ["android-skills", "godot-claude-skills", "ui-ux-pro-max", "kotlin-lsp",
              "feature-dev@claude-plugins-official", "pm-qa", "pm-tabletop"],
    "play-store": ["aso-skills", "pm-product-discovery", "pm-localization"],
    "reels": ["pm-video", "pm-creator", "marketing@knowledge-work-plugins", "typescript-lsp", "pyright-lsp"],
    "script": ["pm-video", "pm-writers", "pm-creator"],
    "study": ["pm-students", "pm-research", "pm-education"],
    "office": ["pm-documents", "pm-consulting"],
    "job-hunt": ["pm-jobsearch", "pm-cv", "pm-personal", "pm-toolkit"],
    "web-tools": ["typescript-lsp", "pyright-lsp", "feature-dev@claude-plugins-official", "mcp-server-dev"],
}


def installed():
    out = run_claude("plugin", "list", "--json", check=True).stdout
    return {p["id"]: p for p in json.loads(out)}


def catalogue():
    rows = []
    if not os.path.isdir(MARKETS):
        return rows
    for market in sorted(os.listdir(MARKETS)):
        path = os.path.join(MARKETS, market, ".claude-plugin", "marketplace.json")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        for plugin in data.get("plugins", []):
            rows.append((f"{plugin['name']}@{data.get('name', market)}",
                         " ".join((plugin.get("description") or "").split())))
    return rows


def resolve(name, have):
    """(full id, None), or (None, why not)."""
    if "@" in name:
        return name, None
    hits = [i for i in have if i.split("@")[0] == name]
    if not hits:
        hits = [i for i, _ in catalogue() if i.split("@")[0] == name]
    hits = sorted(set(hits))
    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, f"no plugin called '{name}'. Try: plug.py find {name}"
    return None, f"'{name}' is ambiguous, use one of: {', '.join(hits)}"


def claude(*args):
    done = run_claude("plugin", *args)
    text = (done.stdout + done.stderr).strip().splitlines()
    print(text[-1] if text else "done")
    return done.returncode == 0


def index():
    path = os.path.join(HERE, "skills-index.json")
    if not os.path.isfile(path):
        # Build it first: the "ask first" safety check depends on this index.
        subprocess.run([sys.executable, os.path.join(HERE, "index.py")], check=True)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def rebuild_index():
    subprocess.run([sys.executable, os.path.join(HERE, "index.py")], capture_output=True, check=True)
    return {p["id"]: p["ask_first"] for p in index()}


def held_back(plugin, flags, approved):
    if flags.get(plugin) and not approved:
        print(f"SKIPPED {plugin}: it {' and '.join(flags[plugin])}. Ask the user, then add --approved.")
        return True
    return False


def switch(action, names, everywhere, approved=False):
    """Switch each name; one that cannot be done is reported and the rest carry on."""
    have = installed()
    flags = {p["id"]: p["ask_first"] for p in index()}
    scope = "user" if everywhere else "local"
    for name in names:
        plugin, problem = resolve(name, have)
        if plugin and not PLAIN_ID.fullmatch(plugin):
            plugin, problem = None, f"'{plugin}' is not a plain plugin name"
        if not plugin:
            print(f"SKIPPED {name}: {problem}")
            continue
        if action == "enable" and plugin in have and plugin not in flags:
            flags = rebuild_index()  # installed since the last index: look at it before switching on
        if action == "enable" and held_back(plugin, flags, approved):
            continue
        if action == "enable" and plugin not in have:
            if not sys.stdin.isatty() and not approved:
                print(f"SKIPPED {plugin}: not installed. Ask the user, then add --approved.")
                continue
            print(f"Installing {plugin} (downloads from its GitHub catalog)")
            if not approved and input("Continue? [y/N] ").strip().lower() != "y":
                continue
            if not claude("install", plugin):
                continue
            claude("disable", plugin, "--scope", "user")
            flags = rebuild_index()
            if held_back(plugin, flags, approved):
                continue
        claude(action, plugin, "--scope", scope)


def find(words):
    words = [w.lower() for w in words]
    have = installed()
    print("== Installed skills (read the file to use one right away)")
    hits = []
    for plugin in index():
        for skill in plugin["skills"]:
            text = f"{skill['name']} {skill['about']} {plugin['id']}".lower()
            if all(w in text for w in words):
                hits.append((0 if all(w in skill["name"].lower() for w in words) else 1, plugin, skill))
    for _, plugin, skill in sorted(hits, key=lambda h: h[0])[:15]:
        note = f"  [ask first: {', '.join(plugin['ask_first'])}]" if plugin["ask_first"] else ""
        print(f"  {skill['name']}  <{plugin['id']}>{note}\n      {skill['about'][:130]}\n      {skill['path']}")
    if len(hits) > 15:
        print(f"  ... {len(hits) - 15} more; add another word to narrow")
    print("== Plugins not yet installed (install only after the user says yes)")
    count = 0
    for plugin, desc in catalogue():
        if plugin in have:
            continue
        if all(w in f"{plugin} {desc}".lower() for w in words):
            print(f"  {plugin}\n      {desc[:110]}")
            count += 1
            if count == 25:
                print("  ... more; add another word to narrow")
                break
    print("== claudecowork.im listings")
    path = os.path.join(HERE, "all-listings.csv")
    if not os.path.isfile(path):
        print("  (no listings file; only your installed add-ons are searched)")
        return
    count = 0
    with open(path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if all(w in f"{row['name']} {row['description']} {row['repo']}".lower() for w in words):
                print(f"  {row['name']} ({row['type']}, {row['repo']}, {row['stars'] or '?'} stars)\n"
                      f"      {row['description'][:110]}\n      {row['page']}")
                count += 1
                if count == 25:
                    print("  ... more; open all-listings.csv for the rest")
                    break


def main():
    utf8_output()
    args = [a for a in sys.argv[1:] if a not in ("--everywhere", "--approved")]
    everywhere = "--everywhere" in sys.argv
    approved = "--approved" in sys.argv
    if not args:
        sys.exit(__doc__)
    command, rest = args[0], args[1:]
    if command == "status":
        have = installed()
        on = sorted(i for i, p in have.items() if p.get("enabled"))
        print(f"{len(on)} of {len(have)} installed plugins are on in {os.getcwd()}")
        print("\n".join("  " + i for i in on))
    elif command == "profiles":
        for key, value in PROFILES.items():
            print(f"{key:17} {', '.join(value)}")
    elif command == "find" and rest:
        find(rest)
    elif command in ("on", "off") and rest:
        switch("enable" if command == "on" else "disable", rest, everywhere, approved)
    elif command in ("use", "drop") and len(rest) == 1 and rest[0] in PROFILES:
        switch("enable" if command == "use" else "disable", PROFILES[rest[0]], everywhere, approved)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
