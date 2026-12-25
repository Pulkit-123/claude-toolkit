#!/usr/bin/env python3
"""Where Claude Code tokens go, from the transcripts already on this computer.

Runs offline and uses no tokens. Standard library only.

  usage_report.py                    last 30 days
  usage_report.py --days 7
  usage_report.py --split 2026-12-05 compare before and after a change

"Weighted" units follow API price ratios for Sonnet 5.5 (input 1, cache read
0.05, 5-minute cache write 1.25, 1-hour write 2, output 5). Anthropic does not
publish how plan limits are counted, so read shares as a guide, not a bill.
Only Claude Code sessions are covered, not claude.ai chat or Cowork.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"),
                    "projects")
HERE = os.path.dirname(os.path.abspath(__file__))
READ, W5, W1, OUT = 0.05, 1.25, 2.0, 5.0
BANDS = ((150_000, "under 150k"), (300_000, "150k to 300k"),
         (500_000, "300k to 500k"), (10**9, "over 500k"))


def when(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def local_day(text):
    return when(text).astimezone().date().isoformat()


def project_of(path):
    folder = os.path.relpath(path, ROOT).split(os.sep)[0]
    # Claude Code names these folders by turning every other character into "-" (C:\\Users\\a -> C--Users-a).
    home = re.sub(r"[^A-Za-z0-9]", "-", os.path.expanduser("~")) + "-"
    return folder.replace(home, "") or folder


def _parse_usage(usage):
    cache = usage.get("cache_creation") or {}
    hour = cache.get("ephemeral_1h_input_tokens") or 0
    five = cache.get("ephemeral_5m_input_tokens")
    if five is None:
        five = max((usage.get("cache_creation_input_tokens") or 0) - hour, 0)
    plain = usage.get("input_tokens") or 0
    read = usage.get("cache_read_input_tokens") or 0
    return plain, read, hour, five


def _record_tools(message, stamp, tools):
    for block in message.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            tools[block.get("id")] = (stamp, block.get("name", ""))


def _update_call(calls, message, usage, tokens, info):
    path, is_side, session, stamp = info
    plain, read, hour, five = tokens
    size = plain + read + hour + five
    if not size or not message.get("id"):
        return
    output = OUT * (usage.get("output_tokens") or 0)
    old = calls.get(message["id"])
    if old and old["out"] >= output:
        return
    calls[message["id"]] = {
        "stamp": old["stamp"] if old else stamp, "path": path, "side": is_side,
        "project": project_of(path), "session": session[:8], "size": size,
        "in": plain + READ * read + W5 * five + W1 * hour, "out": output,
        "write": W5 * five + W1 * hour, "written": five + hour,
        "read": READ * read, "plain": plain,
    }


def _record_attachment(row, path, side, starts, attached):
    if not side and path not in starts:
        item = row.get("attachment") or {}
        attached.setdefault(item.get("type"), item)


def _process_row(row, ctx, state):
    path, side, session, since, attached = ctx
    calls, tools, starts = state
    kind, stamp = row.get("type"), row.get("timestamp")
    if kind == "attachment":
        _record_attachment(row, path, side, starts, attached)
    if kind != "assistant" or not stamp:
        return
    message = row.get("message") or {}
    usage = message.get("usage") or {}
    tokens = _parse_usage(usage)
    size = sum(tokens)
    is_side = side or bool(row.get("isSidechain"))
    if size and not is_side and path not in starts:
        starts[path] = (stamp, project_of(path), size, attached)
    if when(stamp) < since:
        return
    _record_tools(message, stamp, tools)
    _update_call(calls, message, usage, tokens, (path, is_side, session, stamp))


def _load_file(path, since, state):
    side = "/subagents/" in path.replace(os.sep, "/")
    session = os.path.relpath(path, ROOT).split(os.sep)[1].replace(".jsonl", "")
    ctx = (path, side, session, since, {})
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            _process_row(row, ctx, state)


def load(since):
    calls, tools, starts = {}, {}, {}
    state = (calls, tools, starts)
    for path in glob.glob(os.path.join(glob.escape(ROOT), "**", "*.jsonl"), recursive=True):
        if os.path.getmtime(path) >= since.timestamp():
            _load_file(path, since, state)
    return sorted(calls.values(), key=lambda c: c["stamp"]), list(tools.values()), starts


def weight(call):
    return call["in"] + call["out"]


def pct(part, whole):
    return f"{100 * part / whole:5.1f}%" if whole else "    -"


def is_test(path):
    """Throwaway sessions started from temporary folders, such as tests."""
    return any(mark in path for mark in ("-private-var-folders-", "-private-tmp-", "-AppData-Local-Temp-"))


AUTOMATIC = ("<task-notification", "<local-command", "<command-", "<bash-", "<agent-message",
             "<ci-monitor-event", "<side-sessions-event", "<cross-session-message",
             "<system-reminder", "<scheduled-task", "[Request interrupted", "Another Claude session")


def _extract_user_text(content):
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return ""
        return " ".join((b.get("text") or "") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def _typed_day_from_row(row, since):
    if row.get("type") != "user" or row.get("isMeta") or row.get("isCompactSummary"):
        return None
    if row.get("isSidechain") or not row.get("timestamp"):
        return None
    if since and when(row["timestamp"]) < since:
        return None
    text = _extract_user_text((row.get("message") or {}).get("content"))
    if text.strip() and not text.lstrip().startswith(AUTOMATIC):
        return local_day(row["timestamp"])
    return None


def typed_days(calls, since=None):
    """Local date of every message you typed in the main chats behind these requests."""
    days = []
    for path in {c["path"] for c in calls if not c["side"] and not is_test(c["path"])}:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                day = _typed_day_from_row(row, since)
                if day:
                    days.append(day)
    return days


def per_message(label, calls, count):
    if count:
        used = sum(weight(c) for c in calls if not is_test(c["path"]))
        print(f"{label}: {count} messages typed, {used / count / 1000:.0f}k weighted per message")


def summary(label, calls):
    if not calls:
        print(f"{label}: no calls")
        return
    days = len({local_day(c["stamp"]) for c in calls})
    total = sum(map(weight, calls))
    avg_size = sum(c["size"] for c in calls) / len(calls) / 1000
    print(f"{label}: {len(calls)} requests on {days} days, {total / 1e6:.1f}M weighted "
          f"({total / days / 1e6:.1f}M per active day), average request "
          f"{avg_size:.0f}k tokens, {total / len(calls) / 1000:.1f}k weighted per request")


def _is_rewrite(before, call):
    return bool(before and call["written"] > 100_000
                and (when(call["stamp"]) - when(before)).total_seconds() > 3600)


def rewrites(calls):
    """Large cache rewrites that follow more than an hour of silence in one file."""
    last, cost, count = {}, 0, 0
    for call in calls:
        if _is_rewrite(last.get(call["path"]), call):
            cost += call["write"]
            count += 1
        last[call["path"]] = call["stamp"]
    return cost, count


def after_compaction(calls_by_file):
    sizes = sorted(b["size"] for calls in calls_by_file.values()
                   for a, b in zip(calls, calls[1:])
                   if a["size"] > 180_000 and b["size"] < a["size"] * 0.6)
    return sizes[len(sizes) // 2] if sizes else 110_000


def _next_sim_size(size, previous, real, compacted):
    if not previous:
        return real
    if real < previous * 0.8:
        if compacted or previous <= 180_000 or real >= previous * 0.6:
            return min(size, real)
        return size
    return max(size + real - previous, 0)


def _simulate_file(rows, window, post):
    total = 0.0
    compactions = size = previous = 0
    compacted = False
    for call in rows:
        real = call["size"]
        size = _next_sim_size(size, previous, real, compacted)
        previous = real
        if size > window * 0.92 and size > post * 1.15:
            total += READ * size + OUT * 8000 + W1 * post
            compactions += 1
            size = post
            compacted = True
        total += call["in"] * size / real + call["out"]
    return total, compactions


def simulate(calls, window):
    """Rough replay with a different auto-compact window. Ignores re-reading after compaction."""
    files = collections.defaultdict(list)
    for call in calls:
        if not call["side"]:
            files[call["path"]].append(call)
    post = after_compaction(files)
    total = sum(weight(c) for c in calls if c["side"])
    compactions = 0
    for rows in files.values():
        file_total, file_compactions = _simulate_file(rows, window, post)
        total += file_total
        compactions += file_compactions
    return total, compactions


def _print_attachments(project, attached):
    if not attached:
        return
    print(f"  Largest listed items in the newest one ({project}), in characters:")
    sizes = sorted(((len(json.dumps(v)), k) for k, v in attached.items()), reverse=True)
    for chars, name in sizes[:6]:
        print(f"    {chars:7d}  {name}")


def start_breakdown(starts):
    if not starts:
        return
    recent = sorted(starts.values(), key=lambda s: s[0])
    print("\nStarting load (first request of a session, before you have done anything)")
    for stamp, project, size, _ in recent[-10:]:
        print(f"  {local_day(stamp)}  {size / 1000:6.1f}k  {project[:60]}")
    _, project, _, attached = recent[-1]
    _print_attachments(project, attached)


def _load_connector_names():
    try:
        with open(os.path.join(HERE, "connector_names.json"), encoding="utf-8") as handle:
            return json.load(handle)
    except OSError:
        return {}


def _count_loaded_tools(listed):
    loaded = collections.defaultdict(lambda: [0, 0])
    for tool in listed.get("addedNames") or []:
        match = re.match(r"mcp__(.+?)__", str(tool))
        if match:
            loaded[match.group(1)][0] += 1
            loaded[match.group(1)][1] += len(str(tool)) + 1
    return loaded


def connectors(tools, starts):
    names = _load_connector_names()
    newest = sorted(starts.values(), key=lambda s: s[0], reverse=True)
    listed = next((s[3]["deferred_tools_delta"] for s in newest
                   if "deferred_tools_delta" in s[3]), None)
    if not listed:
        return
    loaded = _count_loaded_tools(listed)
    used = collections.Counter(n.split("__")[1] for _, n in tools if n.startswith("mcp__"))
    print("\nConnectors listed in the newest session, with calls in this period")
    print("  (token figure is a rough estimate from the length of the tool names)")
    for server, (count, chars) in sorted(loaded.items(), key=lambda kv: -kv[1][1]):
        flag = "  <- not used" if not used[server] else ""
        print(f"  {names.get(server, server)[:28]:28s} {count:4d} tools  ~{chars / 2.4 / 1000:4.1f}k tokens"
              f"  {used[server]:5d} calls{flag}")


def _print_split(calls, typed, split_date):
    for label, keep in ((f"  before {split_date}", lambda d: d < split_date),
                        (f"  from   {split_date}", lambda d: d >= split_date)):
        rows = [c for c in calls if keep(local_day(c["stamp"]))]
        summary(label, rows)
        per_message(label, rows, sum(map(keep, typed)))
    if len({local_day(c["stamp"]) for c in calls if local_day(c["stamp"]) >= split_date}) < 5:
        print("  Fewer than 5 days since the split: too early to judge a change.")


def _print_daily(calls):
    print("\nBy day (weighted, requests, average request size)")
    daily = collections.defaultdict(list)
    for call in calls:
        daily[local_day(call["stamp"])].append(call)
    top = max(sum(map(weight, v)) for v in daily.values())
    for day in sorted(daily)[-14:]:
        rows = daily[day]
        used = sum(map(weight, rows))
        print(f"  {day}  {used / 1e6:6.1f}M  {len(rows):5d}  {sum(c['size'] for c in rows) / len(rows) / 1000:4.0f}k  "
              + "#" * round(30 * used / top))


def _print_cost_breakdown(calls, total):
    print("\nWhat the cost is made of")
    parts = {"re-reading the conversation (cache read)": sum(c["read"] for c in calls),
             "storing it again (cache write)": sum(c["write"] for c in calls),
             "Claude's replies and thinking (output)": sum(c["out"] for c in calls),
             "uncached input": sum(c["plain"] for c in calls)}
    for name, value in parts.items():
        print(f"  {pct(value, total)}  {name}")
    cost, count = rewrites(calls)
    print(f"  of which, rewrites after more than 1 hour idle: {pct(cost, total).strip()} ({count} times)")


def _print_sizes_and_sessions(calls, total):
    print("\nBy size of the request")
    low = 0
    for high, name in BANDS:
        rows = [c for c in calls if low <= c["size"] < high]
        print(f"  {pct(sum(map(weight, rows)), total)}  {name:14s} {len(rows)} requests")
        low = high

    print("\nBiggest sessions")
    sessions = collections.defaultdict(list)
    for call in calls:
        sessions[(call["project"], call["session"])].append(call)
    for (project, session), rows in sorted(sessions.items(), key=lambda kv: -sum(map(weight, kv[1])))[:8]:
        print(f"  {pct(sum(map(weight, rows)), total)}  {len(rows):5d} requests  largest "
              f"{max(r['size'] for r in rows) / 1000:4.0f}k  {session}  {project[:48]}")


def _print_window_sim(calls, total):
    print("\nWhat a different auto-compact window would have cost (rough replay, 400k = 100)")
    base = simulate(calls, 400_000)[0]
    for window in (1_000_000, 400_000, 300_000, 200_000):
        value, compactions = simulate(calls, window)
        print(f"  {window // 1000:5d}k window: {100 * value / base:4.0f}   {compactions} compactions")
    print(f"  what actually happened: {100 * total / base:4.0f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--split", metavar="YYYY-MM-DD", help="compare before and from this date")
    options = parser.parse_args()
    # Windows consoles and redirects may not be UTF-8; never crash on a project name.
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(encoding="utf-8", errors="replace")
    since = dt.datetime.now().astimezone() - dt.timedelta(days=options.days)
    calls, tools, starts = load(since)
    if not calls:
        raise SystemExit("No usage found in this period.")
    starts = {p: s for p, s in starts.items() if when(s[0]) >= since and not is_test(p)}
    total = sum(map(weight, calls))

    print(f"Claude Code usage, last {options.days} days\n")
    summary("All", calls)
    typed = typed_days(calls, since)
    per_message("All", calls, len(typed))
    if options.split:
        _print_split(calls, typed, options.split)
    _print_daily(calls)
    _print_cost_breakdown(calls, total)
    _print_sizes_and_sessions(calls, total)
    _print_window_sim(calls, total)
    start_breakdown(starts)
    connectors(tools, starts)


if __name__ == "__main__":
    main()
