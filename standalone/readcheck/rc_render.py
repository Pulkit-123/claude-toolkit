"""Render one PDF page with pdftoppm and measure how much ink each word box has. Stdlib only."""
import os
from collections import Counter

from rc_core import PAGE_DPI, CheckError, run

RENDER_TIMEOUT = 120


def render_ppm(pdf, number, workdir):
    """Return (width, height, rgb bytes) for one page rendered at PAGE_DPI."""
    base = os.path.join(workdir, f"pg{number}")
    args = ["pdftoppm", "-r", str(PAGE_DPI), "-f", str(number), "-l", str(number), "-singlefile", pdf, base]
    proc = run(args, RENDER_TIMEOUT)
    if proc.returncode != 0 or not os.path.exists(base + ".ppm"):
        raise CheckError(f"could not render page {number}; the file may be damaged")
    return read_ppm(base + ".ppm")


def save_png(pdf, number, pages_dir):
    """Write the page image the reader looks at: pages_dir/page-NNN.png."""
    base = os.path.join(pages_dir, f"page-{number:03d}")
    args = ["pdftoppm", "-r", str(PAGE_DPI), "-f", str(number), "-l", str(number), "-singlefile", "-png", pdf, base]
    proc = run(args, RENDER_TIMEOUT)
    if proc.returncode != 0 or not os.path.exists(base + ".png"):
        raise CheckError(f"could not save the image of page {number}")
    return base + ".png"


def read_ppm(path):
    """Parse a binary P6 PPM: header fields, then raw RGB bytes."""
    with open(path, "rb") as handle:
        data = handle.read()
    fields, pos = ppm_header_fields(data)
    magic, width, height, maxval = fields
    try:
        width, height = int(width), int(height)
    except ValueError:
        raise CheckError("image header is damaged") from None
    pixels = data[pos + 1:pos + 1 + 3 * width * height]
    if magic != b"P6" or maxval != b"255" or len(pixels) != 3 * width * height:
        raise CheckError("unexpected image format from pdftoppm")
    return width, height, pixels


def ppm_header_fields(data):
    """The four PPM header tokens and the offset just after the last one."""
    fields, pos = [], 0
    while len(fields) < 4:
        while pos < len(data) and data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b"#":
            end = data.find(b"\n", pos)
            if end < 0:
                raise CheckError("image header is damaged")
            pos = end + 1
            continue
        end = pos
        while end < len(data) and not data[end:end + 1].isspace():
            end += 1
        if end == pos:
            raise CheckError("image header is damaged")
        fields.append(data[pos:end])
        pos = end
    return fields, pos


def ink_contrast(img, box):
    """Largest per-channel difference between any pixel in the box and the box's most common colour."""
    width, raw = img[0], img[2]
    x0, y0, x1, y1 = box
    pixels = []
    for y in range(y0, y1):
        row = raw[(y * width + x0) * 3:(y * width + x1) * 3]
        pixels.extend(row[i:i + 3] for i in range(0, len(row), 3))
    if not pixels:
        return 0
    background = Counter(pixels).most_common(1)[0][0]
    return max(max(abs(a - b) for a, b in zip(px, background)) for px in pixels)
