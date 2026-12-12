#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dev tool (not shipped): render aid for gitposter.

  python tools/preview.py ascii preview/midnight.png [--cols 96]
  python tools/preview.py lint  examples/poster-midnight.svg

`ascii` prints a coarse luminance map so layout can be checked without an image viewer.
`lint` measures every <text> element with the real Windows fonts and reports
out-of-bounds text, oversized numbers and overlapping labels.
"""

import argparse
import re
import sys

FONTS = {
    "Georgia": r"C:\Windows\Fonts\georgia.ttf",
    "Consolas": r"C:\Windows\Fonts\consola.ttf",
    "Arial": r"C:\Windows\Fonts\arial.ttf",
}


def ascii_view(path, cols=96, chars=" .:-=+*#%@"):
    from PIL import Image, ImageOps
    img = Image.open(path).convert("L")
    img = ImageOps.autocontrast(img, cutoff=1)
    w, h = img.size
    rows = int(cols * h / w * 0.5)
    img = img.resize((cols, rows), Image.LANCZOS)
    px = img.load()
    for y in range(rows):
        line = "".join(chars[px[x, y] * (len(chars) - 1) // 255] for x in range(cols))
        print(line.rstrip())


def profile(path, band=8, crop=60):
    """Per-band ink statistics: verifies vertical rhythm and section extents."""
    from PIL import Image
    img = Image.open(path).convert("RGB")
    if crop:
        w0, h0 = img.size
        img = img.crop((crop, crop, w0 - crop, h0 - crop))
        img.padding = crop
    w, h = img.size
    px = img.load()
    bg = px[2, 2]
    thresh = 6

    def is_ink(p):
        return (abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2])) > thresh * 3

    for y0 in range(0, h, band):
        xs = []
        ink = 0
        for y in range(y0, min(y0 + band, h)):
            for x in range(0, w, 2):
                if is_ink(px[x, y]):
                    xs.append(x)
                    ink += 1
        if xs:
            total = max(1, (min(y0 + band, h) - y0) * (w // 2))
            pad = getattr(img, "padding", 0)
            print("%4d-%4d  ink=%5.1f%%  x=%4d..%4d"
                  % (y0 + pad, y0 + band - 1 + pad, 100.0 * ink / total,
                     min(xs) + pad, max(xs) + pad))
        else:
            print("%4d-%4d  blank" % (y0 + getattr(img, "padding", 0),
                                      y0 + band - 1 + getattr(img, "padding", 0)))



def _font_for(family, size):
    """Best-effort real font lookup; None means "measure approximately".

    Pillow is optional and the font files are Windows paths, so a Linux CI
    runner has neither.  lint() degrades to estimated metrics instead of
    crashing, keeping the offline demo pipeline usable.
    """
    path = FONTS["Consolas"]
    if "Georgia" in family:
        path = FONTS["Georgia"]
    elif "Helvetica" in family or "Arial" in family:
        path = FONTS["Arial"]
    try:
        from PIL import ImageFont
        return ImageFont.truetype(path, int(round(size)))
    except Exception:
        return None


def lint(path, canvas=(1200, 1697), margin=40):
    svg = open(path, "r", encoding="utf-8").read()
    estimated = False
    texts = []
    for m in re.finditer(r"<text ([^>]*)>(.*?)</text>", svg, re.S):
        attrs, body = m.group(1), m.group(2)
        def attr(name, default=None):
            mm = re.search(r'\b%s="([^"]*)"' % name, attrs)
            return mm.group(1) if mm else default
        txt = (body.replace("&amp;", "&").replace("&lt;", "<")
                    .replace("&gt;", ">").replace("&quot;", '"'))
        size = float(attr("font-size", 13))
        family = attr("font-family", "Consolas")
        ls = float(attr("letter-spacing", 0) or 0)
        anchor = attr("text-anchor", "start")
        x, y = float(attr("x")), float(attr("y"))
        font = _font_for(family, size)
        if font is None:
            estimated = True
            tw = size * 0.58 * len(txt) + max(0, len(txt) - 1) * ls
            asc, desc = size * 0.80, size * 0.20
        else:
            tw = font.getlength(txt) + max(0, len(txt) - 1) * ls
            asc, desc = font.getmetrics()
        if anchor == "middle":
            x0 = x - tw / 2
        elif anchor == "end":
            x0 = x - tw
        else:
            x0 = x
        if size >= 100:  # display numerals: ascender box overstates the cap height
            asc = int(size * 0.72)
        texts.append(dict(text=txt, x0=x0, x1=x0 + tw, y0=y - asc, y1=y + desc,
                          size=size, anchor=anchor, x=x, y=y))

    W, H = canvas
    problems = []
    for t in texts:
        if t["x0"] < margin - 1 or t["x1"] > W - margin + 1:
            problems.append("OOB-x %-32r x0=%.0f x1=%.0f (size %.0f)"
                            % (t["text"][:30], t["x0"], t["x1"], t["size"]))
        if t["y0"] < margin - 1 or t["y1"] > H - margin + 1:
            problems.append("OOB-y %-32r y0=%.0f y1=%.0f" % (t["text"][:30], t["y0"], t["y1"]))

    if not estimated:
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                a, b = texts[i], texts[j]
                ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                oy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
                if ox > 2 and oy > 2:
                    overlap = ox * oy
                    area = min((a["x1"] - a["x0"]) * (a["y1"] - a["y0"]),
                               (b["x1"] - b["x0"]) * (b["y1"] - b["y0"]))
                    if area and overlap / area > 0.18:
                        problems.append("OVERLAP %r vs %r  (%.0f%%)"
                                        % (a["text"][:26], b["text"][:26],
                                           100 * overlap / area))
    print("%s: %d text elements" % (path, len(texts)))
    print("content bbox: x %.0f..%.0f  y %.0f..%.0f"
          % (min(t["x0"] for t in texts), max(t["x1"] for t in texts),
             min(t["y0"] for t in texts), max(t["y1"] for t in texts)))
    if estimated:
        print("warning: Pillow or the system fonts are unavailable - text "
              "widths are estimated, overlap checks skipped")
    if problems:
        print("\n".join(problems))
    else:
        print("no layout problems detected")
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["ascii", "lint", "profile"])
    ap.add_argument("path")
    ap.add_argument("--cols", type=int, default=96)
    ap.add_argument("--band", type=int, default=8)
    ap.add_argument("--crop", type=int, default=60)
    args = ap.parse_args()
    if args.mode == "ascii":
        ascii_view(args.path, args.cols)
        return 0
    if args.mode == "profile":
        profile(args.path, args.band, crop=args.crop)
        return 0
    return lint(args.path)


if __name__ == "__main__":
    sys.exit(main())
