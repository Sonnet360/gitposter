#!/usr/bin/env python3
"""Regenerate every image in docs/ from scratch.

Pipeline: build the demo repo -> render the poster in every theme -> rasterise
with headless Chrome/Edge -> assemble the looping GIF and the social card.

Dev-only tool. The poster generator itself never touches a browser.
Requires: Pillow (only for the GIF) and Chrome or Edge for rasterisation.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
POSTERS = DOCS / "posters"

THEMES = [
    ("midnight", "Midnight", "#0b0d12", "#e9eef5", "#7ee787"),
    ("ink", "Ink on paper", "#f3efe6", "#16130e", "#b3122e"),
    ("acid", "Acid", "#080808", "#f4f4ee", "#d9ff3d"),
    ("sunset", "Sunset", "#140a0e", "#ffe8da", "#ff6a45"),
    ("mono", "Mono", "#ffffff", "#0c0c0c", "#0c0c0c"),
]

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_browser():
    env = __import__("os").environ.get("GITPOSTER_CHROME")
    if env and Path(env).exists():
        return env
    for cand in CHROME_CANDIDATES:
        if Path(cand).exists():
            return cand
    found = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")
    if found:
        return found
    raise SystemExit("no Chrome/Edge found; set GITPOSTER_CHROME=/path/to/chrome")


def rasterise(browser, svg_path, png_path, width, height):
    url = "file:///" + svg_path.as_posix()
    subprocess.run(
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={width},{height}",
            f"--screenshot={png_path}",
            url,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def build_posters(browser):
    POSTERS.mkdir(parents=True, exist_ok=True)
    demo = ROOT / "demo" / "aurora-demo"
    if not (demo / ".git").exists():
        subprocess.run([sys.executable, str(ROOT / "demo" / "make_demo_repo.py")], check=True)
    tmp = Path(tempfile.mkdtemp(prefix="gitposter-"))
    frames = []
    for name, _label, _bg, _fg, _accent in THEMES:
        svg = POSTERS / f"{name}.svg"
        subprocess.run(
            [sys.executable, str(ROOT / "gitposter.py"), str(demo),
             "-o", str(svg), "--theme", name],
            check=True,
        )
        png = tmp / f"{name}.png"
        rasterise(browser, svg, png, 1200, 1697)
        frames.append(png)
        print(f"  rendered {svg.relative_to(ROOT)}")
    return frames, tmp


def build_gif(frames, out):
    from PIL import Image

    size = (600, 849)
    images = []
    for frame in frames:
        img = Image.open(frame).convert("RGB").resize(size, Image.LANCZOS)
        images.append(img.convert("P", palette=Image.ADAPTIVE, colors=96))
    images[0].save(
        out, save_all=True, append_images=images[1:], duration=[1300] * len(images),
        loop=0, optimize=True, disposal=2,
    )
    print(f"  wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.0f} KB)")


def build_social_card(png_of_poster, out):
    """1280x630 GitHub social preview: wordmark, tagline, poster inset."""
    W, H = 1280, 630
    thumb_w = 330
    thumb_h = 467
    tx = W - 96 - thumb_w
    ty = 84
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  <defs>
    <linearGradient id="glow" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#12202b"/>
      <stop offset="1" stop-color="#0b0d12"/>
    </linearGradient>
    <clipPath id="thumb"><rect x="{tx}" y="{ty}" width="{thumb_w}" height="{thumb_h}" rx="10"/></clipPath>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#glow)"/>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" fill="none" stroke="#1d2530"/>
  <text x="96" y="196" font-family="Georgia, 'Times New Roman', serif" font-size="96"
        fill="#e9eef5" letter-spacing="-2">gitposter</text>
  <text x="96" y="256" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="23"
        fill="#7ee787" letter-spacing="0.5">your git history, as a poster</text>
  <text x="96" y="330" font-family="Georgia, 'Times New Roman', serif" font-size="30"
        fill="#b9c4d3">One file. No dependencies.</text>
  <text x="96" y="370" font-family="Georgia, 'Times New Roman', serif" font-size="30"
        fill="#b9c4d3">Print-ready A2. Five themes.</text>
  <g font-family="ui-monospace, Menlo, Consolas, monospace" font-size="17">
    <text x="96" y="470" fill="#6f7d8f">$ python3 gitposter.py . -o poster.svg</text>
    <text x="96" y="500" fill="#6f7d8f">github.com/Aeroflot2021/gitposter</text>
  </g>
  <g clip-path="url(#thumb)">
    <image href="{png_of_poster.name}" x="{tx}" y="{ty}" width="{thumb_w}" height="{thumb_h}"/>
  </g>
  <rect x="{tx}" y="{ty}" width="{thumb_w}" height="{thumb_h}" rx="10"
        fill="none" stroke="#2a3442"/>
</svg>
"""
    svg_path = out.with_suffix(".svg")
    svg_path.write_text(svg, encoding="utf-8")
    shutil.copy(png_of_poster, svg_path.parent / png_of_poster.name)
    try:
        rasterise(find_browser(), svg_path, out, W, H)
    finally:
        svg_path.unlink()
        (svg_path.parent / png_of_poster.name).unlink(missing_ok=True)
    print(f"  wrote {out.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-gif", action="store_true")
    args = ap.parse_args()
    browser = find_browser()
    print(f"browser: {browser}")
    frames, tmp = build_posters(browser)
    if not args.skip_gif:
        build_gif(frames, DOCS / "preview.gif")
    build_social_card(frames[0], DOCS / "social-preview.png")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
