"""Writes visible.txt and hidden.txt. Hidden text goes to files only, never to stdout."""
import os

from rc_core import HEADER

LINE_GAP_PT = 2.0


def visible_lines(words):
    """Group words into lines by their vertical position."""
    lines, current, last_y = [], [], None
    for word in words:
        if last_y is not None and abs(word.y0 - last_y) > LINE_GAP_PT:
            lines.append(" ".join(current))
            current = []
        current.append(word.text)
        last_y = word.y0
    if current:
        lines.append(" ".join(current))
    return lines


def one_line(text):
    return " ".join((text or "").split()) or "(no text)"


def write_outputs(out_dir, pages, findings, scanned):
    with open(os.path.join(out_dir, "visible.txt"), "w", encoding="utf-8") as handle:
        if scanned:
            handle.write("no text layer; read the page images in pages/\n")
        for number, words in enumerate(pages, 1):
            handle.write(f"=== page {number} ===\n")
            handle.writelines(line + "\n" for line in visible_lines(words))
    with open(os.path.join(out_dir, "hidden.txt"), "w", encoding="utf-8") as handle:
        handle.write(HEADER + "\n")
        handle.writelines(
            f"[{f.kind}] {f.where} | {f.reason} | {one_line(f.text)}\n" for f in findings
        )
