#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gitposter - turn any git repository into a print-ready poster.

Zero dependencies. Offline. One file.

    python gitposter.py . -o poster.svg --theme midnight

Reads local history only: no API keys, no accounts, nothing uploaded.
Works on private repositories and on a plane.

MIT licensed. https://github.com/Aeroflot2021/gitposter
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import webbrowser
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from html import escape

VERSION = "1.0.0"
HOMEPAGE = "github.com/Aeroflot2021/gitposter"

CANVAS_W = 1200
CANVAS_H = 1697
MARGIN = 88

F_SERIF = "Georgia, 'Times New Roman', serif"
F_MONO = "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"
F_SANS = "'Helvetica Neue', Helvetica, Arial, sans-serif"

SEP = "\x1f"  # field separator inside a git log record
REC = "\x1e"  # record separator between commits

THEMES = {
    "midnight": {
        "bg": "#0b0d12", "fg": "#e9eef5", "muted": "#7f8a9c",
        "accent": "#7ee787", "frame": "#252c39", "paper": "#0b0d12",
    },
    "ink": {
        "bg": "#f3efe6", "fg": "#16130e", "muted": "#6f6a5f",
        "accent": "#b3122e", "frame": "#d6d0c0", "paper": "#f3efe6",
    },
    "acid": {
        "bg": "#080808", "fg": "#f4f4ee", "muted": "#6f6f66",
        "accent": "#d9ff3d", "frame": "#232320", "paper": "#080808",
    },
    "sunset": {
        "bg": "#140a0e", "fg": "#ffe8da", "muted": "#a3838a",
        "accent": "#ff6a45", "frame": "#3a2129", "paper": "#140a0e",
    },
    "mono": {
        "bg": "#ffffff", "fg": "#0c0c0c", "muted": "#767676",
        "accent": "#0c0c0c", "frame": "#d9d9d9", "paper": "#ffffff",
    },
}

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTHS_TITLE = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]

LANG_BY_EXT = {
    "py": "Python", "pyi": "Python", "ipynb": "Python",
    "js": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript", "jsx": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript", "mts": "TypeScript",
    "go": "Go", "rs": "Rust", "java": "Java", "kt": "Kotlin", "kts": "Kotlin",
    "c": "C", "h": "C", "cc": "C++", "cpp": "C++", "cxx": "C++", "hpp": "C++",
    "cs": "C#", "swift": "Swift", "m": "Objective-C", "mm": "Objective-C",
    "rb": "Ruby", "php": "PHP", "pl": "Perl", "lua": "Lua", "r": "R",
    "scala": "Scala", "ex": "Elixir", "exs": "Elixir", "erl": "Erlang",
    "hs": "Haskell", "ml": "OCaml", "clj": "Clojure", "dart": "Dart",
    "sh": "Shell", "bash": "Shell", "zsh": "Shell", "fish": "Shell",
    "ps1": "PowerShell", "bat": "Batch", "cmd": "Batch",
    "sql": "SQL", "html": "HTML", "htm": "HTML", "css": "CSS", "scss": "SCSS",
    "sass": "Sass", "less": "Less", "vue": "Vue", "svelte": "Svelte",
    "astro": "Astro", "md": "Markdown", "mdx": "Markdown", "rst": "reST",
    "txt": "Text", "json": "JSON", "yaml": "YAML", "yml": "YAML",
    "toml": "TOML", "ini": "INI", "xml": "XML", "csv": "CSV",
    "tf": "Terraform", "hcl": "HCL", "proto": "Protobuf", "graphql": "GraphQL",
    "gql": "GraphQL", "sol": "Solidity", "zig": "Zig", "nim": "Nim",
    "jl": "Julia", "asm": "Assembly", "s": "Assembly", "dockerfile": "Docker",
    "gradle": "Gradle", "cmake": "CMake",
}

STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "into", "when", "than",
    "then", "them", "they", "there", "these", "those", "have", "has", "had",
    "not", "but", "are", "was", "were", "will", "would", "can", "could", "should",
    "now", "more", "most", "some", "any", "all", "also", "just", "only", "very",
    "add", "added", "adds", "adding", "update", "updated", "updates", "updating",
    "fix", "fixed", "fixes", "fixing", "remove", "removed", "removes", "removing",
    "change", "changed", "changes", "changing", "use", "used", "uses", "using",
    "new", "old", "make", "made", "makes", "making", "get", "got", "gets",
    "set", "sets", "setting", "run", "runs", "running", "test", "tests", "tested",
    "testing", "code", "file", "files", "work", "works", "working", "one", "two",
    "out", "off", "over", "per", "via", "its", "it's", "it", "in", "on", "at",
    "to", "of", "a", "an", "is", "be", "by", "or", "as", "if", "do", "does",
    "done", "did", "so", "no", "up", "us", "we", "our", "you", "your", "my",
    "me", "i", "he", "she", "his", "her", "their", "what", "which", "who",
    "how", "why", "where", "about", "after", "before", "under", "again", "still",
    "same", "other", "each", "both", "few", "many", "much", "such", "own",
    "may", "might", "must", "shall", "let", "lets", "need", "needs", "needed",
    "apply", "applied", "applies", "replace", "replaced", "move", "moved",
    "rename", "renamed", "clean", "cleanup", "minor", "docs", "doc", "wip",
    "version", "release", "bump", "support", "supports", "supported", "ensure",
    "ensures", "improve", "improved", "improves", "handle", "handles", "handled",
    "allow", "allows", "allowed", "prevent", "prevents", "avoid", "avoids",
    "correctly", "properly", "simplify", "simplified", "refactor", "refactored",
    "initial", "init", "commit", "merge", "merged", "branch", "master", "main",
}


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #

def die(msg: str):
    sys.stderr.write("gitposter: error: %s\n" % msg)
    raise SystemExit(1)


def hex2rgb(color: str):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def blend(a: str, b: str, t: float) -> str:
    """Mix colour b into a by t (0..1)."""
    t = max(0.0, min(1.0, t))
    ca, cb = hex2rgb(a), hex2rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def run_git(repo: str, args, check: bool = True):
    cmd = ["git", "-C", repo] + list(args)
    try:
        proc = subprocess.run(cmd, capture_output=True)
    except FileNotFoundError:
        die("git is not installed or not on PATH")
    if proc.returncode != 0:
        if not check:
            return None
        err = proc.stderr.decode("utf-8", "replace").strip()
        die("git failed: %s" % (err or " ".join(args)))
    return proc.stdout.decode("utf-8", "replace")


def repo_slug(repo: str) -> str:
    """owner/name from the origin remote, or the folder name."""
    url = (run_git(repo, ["remote", "get-url", "origin"], check=False) or "").strip()
    if url:
        url = url.rstrip("/")
        if url.endswith(".git"):
            url = url[:-4]
        m = re.search(r"[:/]([^/:]+/[^/:]+)$", url)
        if m:
            return m.group(1)
    return os.path.basename(os.path.abspath(repo)) or "repository"


def folder_name(repo: str) -> str:
    return os.path.basename(os.path.abspath(repo)) or "repository"


def parse_date(value: str, flag: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    if re.fullmatch(r"\d{4}", value):
        return date(int(value), 1, 1)
    if re.fullmatch(r"\d{4}-\d{2}", value):
        y, mo = value.split("-")
        return date(int(y), int(mo), 1)
    die("could not parse %s value %r (try YYYY-MM-DD)" % (flag, value))


def fmt_int(n: int) -> str:
    return "{:,}".format(n)


def pretty_range(start: date, end: date) -> str:
    if start.year == end.year:
        return "%s %d - %s %d, %d" % (
            MONTHS_TITLE[start.month - 1], start.day,
            MONTHS_TITLE[end.month - 1], end.day, end.year)
    return "%s %d, %d - %s %d, %d" % (
        MONTHS_TITLE[start.month - 1], start.day, start.year,
        MONTHS_TITLE[end.month - 1], end.day, end.year)


# --------------------------------------------------------------------------- #
# data model
# --------------------------------------------------------------------------- #

@dataclass
class Commit:
    sha: str
    when: datetime
    author: str
    email: str
    subject: str
    added: int = 0
    deleted: int = 0
    files: list = field(default_factory=list)


@dataclass
class Stats:
    slug: str
    title: str
    range_start: date
    range_end: date
    commits: int = 0
    authors: list = field(default_factory=list)
    active_days: int = 0
    window_days: int = 0
    longest_streak: int = 0
    current_streak: int = 0
    added: int = 0
    deleted: int = 0
    days: dict = field(default_factory=dict)       # date -> commits
    hours: dict = field(default_factory=dict)      # 0..23 -> commits
    weekdays: dict = field(default_factory=dict)   # 0..6 -> commits
    languages: list = field(default_factory=list)  # [(name, churn, pct)]
    files: list = field(default_factory=list)      # [(path, churn)]
    words: list = field(default_factory=list)      # [(word, count)]
    busiest_day: tuple = (None, 0)
    grid_start: date = None
    weeks: int = 53


def read_commits(repo: str, use_all: bool, limit: int) -> "list[Commit]":
    fmt = "%H" + SEP + "%ai" + SEP + "%an" + SEP + "%ae" + SEP + "%s"
    args = ["log", "--no-merges", "--max-count=%d" % limit,
            "--date=iso", "--pretty=format:" + REC + fmt, "--numstat"]
    if use_all:
        args.insert(1, "--all")

    raw = run_git(repo, args) or ""
    if not raw.strip():
        return []

    commits = []
    for block in raw.split(REC)[1:]:
        lines = block.split("\n")
        parts = lines[0].split(SEP)
        if len(parts) < 5:
            continue
        sha, when_s, author, email = parts[0], parts[1], parts[2], parts[3]
        subject = SEP.join(parts[4:])
        try:
            when = datetime.strptime(when_s.strip()[:26], "%Y-%m-%d %H:%M:%S %z")
        except ValueError:
            try:
                when = datetime.strptime(when_s.strip()[:19], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
        commit = Commit(sha=sha, when=when, author=author, email=email,
                        subject=subject.strip())
        for line in lines[1:]:
            if not line.strip():
                continue
            fields = line.split("\t")
            if len(fields) < 3:
                continue
            a, d, path = fields[0], fields[1], fields[2]
            try:
                add_n = int(a) if a != "-" else 0
            except ValueError:
                add_n = 0
            try:
                del_n = int(d) if d != "-" else 0
            except ValueError:
                del_n = 0
            commit.added += add_n
            commit.deleted += del_n
            commit.files.append((add_n, del_n, path))
        commits.append(commit)
    return commits


def matches_author(commit: Commit, needles) -> bool:
    if not needles:
        return True
    hay = (commit.author + " " + commit.email).lower()
    return any(n.lower() in hay for n in needles)


def language_of(path: str):
    base = path.rsplit("/", 1)[-1]
    low = base.lower()
    special = {"dockerfile": "Docker", "makefile": "Makefile",
               "cmakelists.txt": "CMake", "rakefile": "Ruby", "gemfile": "Ruby",
               "procfile": "Procfile", "justfile": "Just"}
    if low in special:
        return special[low]
    if "." not in low:
        return None
    return LANG_BY_EXT.get(low.rsplit(".", 1)[-1])


def build_stats(commits, slug, title, start: date, end: date) -> Stats:
    st = Stats(slug=slug, title=title, range_start=start, range_end=end)
    st.commits = len(commits)
    st.window_days = (end - start).days + 1

    day_counts = Counter()
    hours = Counter()
    weekdays = Counter()
    lang_churn = Counter()
    file_churn = Counter()
    words = Counter()
    authors = Counter()

    for c in commits:
        day_counts[c.when.date()] += 1
        hours[c.when.hour] += 1
        weekdays[c.when.weekday()] += 1
        authors[c.author] += 1
        st.added += c.added
        st.deleted += c.deleted
        for add_n, del_n, path in c.files:
            churn = add_n + del_n
            lang = language_of(path)
            if lang:
                lang_churn[lang] += churn
            file_churn[path] += churn
        for word in re.findall(r"[A-Za-z][A-Za-z'\-]{2,}", c.subject.lower()):
            word = word.strip("'-")
            if len(word) >= 3 and word not in STOPWORDS:
                words[word] += 1

    st.days = dict(day_counts)
    st.hours = {h: hours.get(h, 0) for h in range(24)}
    st.weekdays = {w: weekdays.get(w, 0) for w in range(7)}
    st.active_days = len(day_counts)
    st.authors = [name for name, _ in authors.most_common(3)]
    if day_counts:
        st.busiest_day = max(day_counts.items(), key=lambda kv: (kv[1], kv[0]))

    ordered = sorted(day_counts)
    longest = run = 0
    prev = None
    for d in ordered:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        longest = max(longest, run)
        prev = d
    st.longest_streak = longest

    current = 0
    if ordered:
        last = ordered[-1]
        if (end - last).days <= 1:
            present = set(ordered)
            walk = last
            current = 1
            while (walk - timedelta(days=1)) in present:
                current += 1
                walk -= timedelta(days=1)
    st.current_streak = current

    grid_start = start - timedelta(days=start.weekday())
    grid_end = end + timedelta(days=(6 - end.weekday()))
    st.grid_start = grid_start
    st.weeks = max(1, ((grid_end - grid_start).days + 1) // 7)

    total_churn = sum(lang_churn.values())
    langs = [(name, churn, (churn / total_churn * 100.0) if total_churn else 0.0)
             for name, churn in lang_churn.most_common(7)]
    if len(langs) > 6:
        head = langs[:5]
        rest_churn = sum(x[1] for x in langs[5:])
        rest_pct = rest_churn / total_churn * 100.0 if total_churn else 0.0
        head.append(("Other", rest_churn, rest_pct))
        langs = head
    st.languages = langs

    st.files = [(p, n) for p, n in file_churn.most_common(40) if n > 0]
    st.words = words.most_common(24)
    return st


def select_commits(commits, start: date, end: date, authors):
    return [c for c in commits
            if start <= c.when.date() <= end and matches_author(c, authors)]


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #

class Canvas:
    def __init__(self, theme: dict):
        self.th = theme
        self.parts = []
        self.gaps = []

    def add(self, s: str):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill=None, stroke=None, sw=1, rx=0, opacity=None):
        attrs = ['x="%.2f"' % x, 'y="%.2f"' % y,
                 'width="%.2f"' % w, 'height="%.2f"' % h,
                 'fill="%s"' % (fill if fill else "none")]
        if stroke:
            attrs.append('stroke="%s" stroke-width="%s"' % (stroke, sw))
        if rx:
            attrs.append('rx="%s"' % rx)
        if opacity is not None:
            attrs.append('opacity="%s"' % opacity)
        self.add("<rect %s/>" % " ".join(attrs))

    def line(self, x1, y1, x2, y2, stroke, sw=1, opacity=None):
        extra = ' opacity="%s"' % opacity if opacity is not None else ""
        self.add('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
                 'stroke-width="%s"%s/>' % (x1, y1, x2, y2, stroke, sw, extra))

    def text(self, x, y, s, size=13, fill=None, font=None, weight="400",
             ls=None, anchor="start", opacity=None):
        attrs = ['x="%.2f"' % x, 'y="%.2f"' % y, 'font-size="%s"' % size,
                 'fill="%s"' % (fill or self.th["fg"]),
                 'font-family="%s"' % (font or F_MONO),
                 'font-weight="%s"' % weight]
        if ls is not None:
            attrs.append('letter-spacing="%s"' % ls)
        if anchor != "start":
            attrs.append('text-anchor="%s"' % anchor)
        if opacity is not None:
            attrs.append('opacity="%s"' % opacity)
        self.add('<text %s>%s</text>' % (" ".join(attrs), escape(str(s))))

    def bbox(self, x, y, w, h):
        self.gaps.append((x, y, x + w, y + h))


def render_poster(st: Stats, theme_name: str) -> str:
    th = THEMES[theme_name]
    c = Canvas(th)
    W, H, M = CANVAS_W, CANVAS_H, MARGIN
    right = W - M
    bg, fg, muted, accent, frame = (th["bg"], th["fg"], th["muted"],
                                    th["accent"], th["frame"])

    c.add('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
          'viewBox="0 0 %d %d" role="img">' % (W, H, W, H))
    c.add("<title>%s</title>" % escape("%s - a year of commits" % st.title))
    c.add("<desc>%s commits, %s active days, generated with gitposter.</desc>"
          % (fmt_int(st.commits), fmt_int(st.active_days)))
    c.add('<rect width="%d" height="%d" fill="%s"/>' % (W, H, bg))
    c.add('<rect x="40" y="40" width="%d" height="%d" fill="none" stroke="%s" '
          'stroke-width="1" opacity="0.55"/>' % (W - 80, H - 80, frame))

    def label(x, y, s, size=10.5, ls=3.0, fill=None, anchor="start"):
        c.text(x, y, s, size=size, fill=fill or muted, font=F_MONO,
               weight="500", ls=ls, anchor=anchor)

    def section(x, y, num, title, width=None):
        c.text(x, y, num, size=10, fill=accent, font=F_MONO, weight="500", ls=2)
        c.text(x + 26, y, title, size=10.5, fill=muted, font=F_MONO,
               weight="500", ls=3.0)

    # ---------------- top rail ----------------
    label(M, 100, "GITPOSTER", ls=3.6)
    label(right, 100, "OFFLINE  /  ZERO DEPENDENCIES  /  v" + VERSION,
          ls=1.4, anchor="end")
    c.line(M, 118, right, 118, frame, 1)

    # ---------------- header ----------------
    title = st.title
    title_size = 44 if len(title) <= 26 else (34 if len(title) <= 40 else 25)
    c.text(M, 190, title, size=title_size, fill=fg, font=F_SERIF, ls=-0.5)
    meta = [pretty_range(st.range_start, st.range_end)]
    if st.authors:
        who = ", ".join(st.authors[:2]) if len(st.authors) <= 2 \
            else st.authors[0] + " +%d" % (len(st.authors) - 1)
        meta.insert(0, who)
    c.text(M, 222, "   ".join(meta), size=12.5, fill=muted, font=F_MONO, ls=0.5)

    # ---------------- hero ----------------
    label(M, 296, "COMMITS WRITTEN", ls=3.4)
    big = fmt_int(st.commits)
    big_size = 186 if len(big) <= 4 else (158 if len(big) == 5 else
                                         (132 if len(big) == 6 else 108))
    c.text(M - 4, 462, big, size=big_size, fill=fg, font=F_SERIF,
           ls=-6 if len(big) <= 4 else -4)

    busiest = st.busiest_day
    busiest_txt = ("%s %d  /  %d" % (MONTHS_TITLE[busiest[0].month - 1],
                                     busiest[0].day, busiest[1])) if busiest[0] else "-"
    rows = [
        ("ACTIVE DAYS", "%s of %s" % (fmt_int(st.active_days), fmt_int(st.window_days))),
        ("LONGEST STREAK", "%s days" % fmt_int(st.longest_streak)),
        ("BUSIEST DAY", busiest_txt),
        ("LINES + / -", "+%s / -%s" % (fmt_int(st.added), fmt_int(st.deleted))),
    ]
    strip_x, sy = 660, 330
    for name, value in rows:
        label(strip_x, sy, name, size=9.5, ls=2.4)
        c.text(right, sy, value, size=14, fill=fg, font=F_MONO,
               anchor="end", weight="500")
        c.line(strip_x, sy + 12, right, sy + 12, frame, 1, opacity=0.75)
        sy += 36

    # ---------------- heatmap ----------------
    c.line(M, 500, right, 500, frame, 1, opacity=0.9)
    section(M, 544, "01", "THE YEAR, DAY BY DAY")

    weeks = st.weeks
    gx = M + 26
    avail = right - gx
    pitch = min(19.4, avail / weeks)
    cell = max(6.0, pitch - 4.2)
    grid_top = 592
    grid_bottom = grid_top + 7 * pitch - (pitch - cell)

    last_label_x = -1000
    for wk in range(weeks):
        monday = st.grid_start + timedelta(days=7 * wk)
        first_of_month = monday.day <= 7 and (monday - timedelta(days=7)).month != monday.month
        if first_of_month:
            x = gx + wk * pitch
            if x - last_label_x > 36:
                c.text(x, grid_top - 12, MONTHS[monday.month - 1], size=8.5,
                       fill=muted, font=F_MONO, ls=1.1)
                last_label_x = x

    for idx, name in ((0, "Mo"), (2, "We"), (4, "Fr")):
        c.text(M, grid_top + idx * pitch + cell * 0.80, name, size=8.5,
               fill=muted, font=F_MONO, ls=0.5)

    peak = max(st.days.values()) if st.days else 0
    for wk in range(weeks):
        for wd in range(7):
            day = st.grid_start + timedelta(days=7 * wk + wd)
            if day < st.range_start or day > st.range_end:
                continue
            n = st.days.get(day, 0)
            x = gx + wk * pitch
            y = grid_top + wd * pitch
            if n == 0:
                fill = blend(bg, muted, 0.20)
            else:
                fill = blend(bg, accent, 0.34 + 0.66 * (n / peak) ** 0.65)
            c.rect(x, y, cell, cell, fill=fill, rx=1.6)

    lx = right
    c.text(lx, grid_bottom + 24, "MORE", size=8.5, fill=muted, font=F_MONO,
           ls=1.2, anchor="end")
    lx -= 34
    for i in range(5):
        c.rect(lx - 10, grid_bottom + 15, 10, 10,
               fill=blend(bg, accent, 0.34 + 0.66 * ((i + 1) / 5) ** 0.65), rx=1.6)
        lx -= 13
    c.text(lx + 2, grid_bottom + 24, "LESS", size=8.5, fill=muted, font=F_MONO,
           ls=1.2, anchor="end")

    # ---------------- rhythm ----------------
    c.line(M, 796, right, 796, frame, 1, opacity=0.9)
    section(M, 840, "02", "RHYTHM")

    hours = st.hours
    hmax = max(hours.values()) if hours else 0
    base = 964
    hw, hx = 640, M
    slot = hw / 24.0
    for hh in range(24):
        v = hours[hh]
        bh = 4 + (94 * (v / hmax) if hmax else 0)
        x = hx + hh * slot + slot * 0.5 - 7.5
        c.rect(x, base - bh, 15, bh,
               fill=blend(bg, accent, 0.34 + 0.66 * (v / hmax) if hmax else 0.34), rx=1.5)
    c.line(hx, base + 0.5, hx + hw, base + 0.5, frame, 1)
    for hh in (0, 6, 12, 18, 23):
        x = hx + hh * slot + slot * 0.5
        c.text(x, base + 20, "%02d" % hh, size=9, fill=muted, font=F_MONO,
               anchor="middle", ls=0.8)
    c.text(hx, base + 44, "BY HOUR, AUTHOR LOCAL TIME", size=8.5, fill=muted,
           font=F_MONO, ls=1.6)

    wd = st.weekdays
    wmax = max(wd.values()) if wd else 0
    wx0 = right - 262
    wslot = 262 / 7.0
    for i in range(7):
        v = wd[i]
        bh = 4 + (94 * (v / wmax) if wmax else 0)
        x = wx0 + i * wslot + wslot * 0.5 - 11
        c.rect(x, base - bh, 22, bh,
               fill=blend(bg, accent, 0.34 + 0.66 * (v / wmax) if wmax else 0.34), rx=1.5)
        c.text(x + 11, base + 20, WEEKDAYS[i], size=8, fill=muted, font=F_MONO,
               anchor="middle", ls=0.6)
    c.line(wx0, base + 0.5, right, base + 0.5, frame, 1)
    c.text(wx0, base + 44, "BY WEEKDAY", size=8.5, fill=muted, font=F_MONO, ls=1.6)

    # ---------------- two-column band ----------------
    c.line(M, 1040, right, 1040, frame, 1, opacity=0.9)
    left_w = 470
    rx0 = M + left_w + 54
    right_w = right - rx0

    section(M, 1088, "03", "LANGUAGES, BY CHURN")
    bar_y, bar_h = 1108, 16
    if st.languages:
        total_pct = sum(p for _, _, p in st.languages) or 1.0
        x = M
        for i, (name, churn, pct) in enumerate(st.languages):
            wseg = left_w * (pct / total_pct)
            c.rect(x, bar_y, max(wseg - 2.5, 1.5), bar_h,
                   fill=blend(bg, accent, 0.94 - 0.09 * i), rx=2)
            x += wseg
        for i, (name, churn, pct) in enumerate(st.languages):
            row, col = divmod(i, 2)
            lx = M + col * 236
            ly = bar_y + 40 + row * 26
            c.rect(lx, ly - 9, 9, 9, fill=blend(bg, accent, 0.94 - 0.09 * i), rx=1.4)
            c.text(lx + 17, ly, name, size=12.5, fill=fg, font=F_MONO, weight="500")
            c.text(lx + 17 + max(len(name) * 7.6, 40) + 12, ly, "%.0f%%" % pct,
                   size=11, fill=muted, font=F_MONO)
    else:
        c.text(M, bar_y + 18, "no language data", size=11, fill=muted, font=F_MONO)

    section(rx0, 1088, "04", "FILES, BY CHURN")
    fmax = max((n for _, n in st.files[:5]), default=0)
    fy = 1112
    for i, (path, churn) in enumerate(st.files[:5]):
        if fmax:
            c.rect(rx0 - 8, fy - 13, max(3.0, (right_w + 8) * (churn / fmax)), 21,
                   fill=blend(bg, accent, 0.12), rx=2)
        c.text(rx0, fy, "%02d" % (i + 1), size=9.5, fill=muted, font=F_MONO, ls=1)
        shown = path if len(path) <= 42 else path[:18] + " ... " + path[-20:]
        c.text(rx0 + 28, fy, shown, size=12, fill=fg, font=F_MONO)
        c.text(right, fy, fmt_int(churn), size=10.5, fill=muted, font=F_MONO,
               anchor="end", ls=0.3)
        fy += 32

    # ---------------- words ----------------
    c.line(M, 1280, right, 1280, frame, 1, opacity=0.9)
    section(M, 1324, "05", "WORDS FROM COMMIT MESSAGES")
    if st.words:
        layout_words(c, st.words[:16], M, 1352, right - M, 1530 - 1352, fg, muted)

    # ---------------- footer ----------------
    c.line(M, H - 104, right, H - 104, frame, 1, opacity=0.9)
    c.text(M, H - 70, "MADE WITH GITPOSTER   /   OFFLINE   /   ZERO DEPENDENCIES",
           size=9, fill=muted, font=F_MONO, ls=1.9)
    c.text(right, H - 70, HOMEPAGE.upper(), size=9, fill=muted, font=F_MONO,
           ls=1.2, anchor="end")
    c.add("</svg>")
    return "\n".join(c.parts) + "\n"


def layout_words(c: Canvas, words, x0, y_top, width, height, fg, muted):
    """Greedy typographic cloud: rows of words, larger words first."""
    top_count = words[0][1]
    items = []
    for word, count in words:
        weight = (count / top_count) ** 0.62
        size = 14 + 34 * weight
        est = len(word) * size * 0.55
        items.append([word, size, est, count])

    rows, row, row_w = [], [], 0.0
    for item in items:
        word, size, est, count = item
        if row and row_w + est + 18 > width:
            rows.append((row, row_w))
            row, row_w = [], 0.0
        row.append(item)
        row_w += est + 18
    if row:
        rows.append((row, row_w))

    heights = [max(i[1] for i in r) * 1.3 for r, _ in rows]
    total = sum(heights)
    if total > height:
        scale = height / total
        for r, _ in rows:
            for item in r:
                item[1] *= scale
                item[2] *= scale
        heights = [max(i[1] for i in r) * 1.3 for r, _ in rows]

    # Vertical justification: spread the rows over the whole band instead of
    # leaving a dead gap above the footer when the cloud is short.
    step = height / max(1, len(rows))
    for i, ((row_items, row_w), h) in enumerate(zip(rows, heights)):
        baseline = y_top + step * (i + 0.5) + h * 0.24
        x = x0 + max(0.0, (width - row_w) / 2.0)
        for word, size, est, count in row_items:
            fill = fg if size > 26 else (blend(fg, muted, 0.30) if size > 17 else muted)
            c.text(x, baseline, word, size=round(size, 1), fill=fill,
                   font=F_SERIF if size > 23 else F_MONO, ls=-0.2)
            x += est + 18


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="gitposter",
        description="Turn a git repository into a print-ready SVG poster.",
        epilog="Example: python gitposter.py . -o poster.svg --theme midnight",
    )
    p.add_argument("repo", nargs="?", default=".", help="path to a git repository (default: .)")
    p.add_argument("-o", "--output", help="output SVG path (default: <repo>-poster.svg)")
    p.add_argument("--theme", default="midnight", help="poster theme (default: midnight)")
    p.add_argument("--title", help="title on the poster (default: repository name)")
    p.add_argument("--year", type=int, help="render a single calendar year, e.g. 2026")
    p.add_argument("--since", help="start date, YYYY-MM-DD (default: 12 months back)")
    p.add_argument("--until", help="end date, YYYY-MM-DD (default: last commit)")
    p.add_argument("--author", action="append", default=[], metavar="PATTERN",
                   help="only commits whose author name/email contains PATTERN (repeatable)")
    p.add_argument("--all", action="store_true", help="include all branches, not just HEAD")
    p.add_argument("--max-commits", type=int, default=50000, help="safety limit (default: 50000)")
    p.add_argument("--json", action="store_true", help="print stats as JSON instead of a poster")
    p.add_argument("--list-themes", action="store_true", help="list themes and exit")
    p.add_argument("--open", action="store_true", help="open the poster after writing it")
    p.add_argument("--version", action="version", version="gitposter " + VERSION)
    return p


def main(argv=None) -> int:
    args = build_arg_parser().parse_args(argv)

    if args.list_themes:
        for name, th in THEMES.items():
            print("%-9s bg=%s accent=%s" % (name, th["bg"], th["accent"]))
        return 0

    if args.theme not in THEMES:
        die("unknown theme %r (try --list-themes)" % args.theme)

    repo = args.repo
    if not os.path.isdir(repo):
        die("no such directory: %s" % repo)
    if run_git(repo, ["rev-parse", "--git-dir"], check=False) is None:
        die("%s is not a git repository" % os.path.abspath(repo))

    commits = read_commits(repo, args.all, args.max_commits)
    if not commits:
        die("no commits found")

    last = max(c.when.date() for c in commits)

    if args.year:
        start, end = date(args.year, 1, 1), date(args.year, 12, 31)
    else:
        end = parse_date(args.until, "--until") if args.until else last
        start = parse_date(args.since, "--since") if args.since else end - timedelta(days=364)
    if start > end:
        die("--since is after --until")

    chosen = select_commits(commits, start, end, args.author)
    if args.author and not chosen:
        die("no commits matched --author %s" % ", ".join(args.author))
    if not chosen:
        die("no commits between %s and %s" % (start.isoformat(), end.isoformat()))

    stats = build_stats(chosen, repo_slug(repo), args.title or folder_name(repo),
                        start, end)

    if args.json:
        print(json.dumps({
            "repo": stats.slug,
            "title": stats.title,
            "range": [start.isoformat(), end.isoformat()],
            "commits": stats.commits,
            "authors": stats.authors,
            "active_days": stats.active_days,
            "window_days": stats.window_days,
            "longest_streak": stats.longest_streak,
            "current_streak": stats.current_streak,
            "lines_added": stats.added,
            "lines_deleted": stats.deleted,
            "languages": [{"name": n, "churn": ch, "pct": round(p, 2)}
                          for n, ch, p in stats.languages],
            "files": [{"path": p, "churn": ch} for p, ch in stats.files[:10]],
            "words": [{"word": w, "count": n} for w, n in stats.words[:20]],
            "hours": stats.hours,
            "weekdays": stats.weekdays,
            "busiest_day": [stats.busiest_day[0].isoformat() if stats.busiest_day[0] else None,
                            stats.busiest_day[1]],
        }, indent=2, ensure_ascii=False))
        return 0

    svg = render_poster(stats, args.theme)
    out = args.output or ("%s-poster.svg" % folder_name(repo))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(svg)

    sys.stderr.write(
        "gitposter: %s commits, %s active days, %s longest streak (%s..%s)\n"
        % (fmt_int(stats.commits), fmt_int(stats.active_days),
           fmt_int(stats.longest_streak), start.isoformat(), end.isoformat()))
    sys.stderr.write("gitposter: wrote %s (%s KB, theme %s)\n"
                     % (out, max(1, len(svg) // 1024), args.theme))
    if args.open:
        webbrowser.open("file://" + os.path.abspath(out))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        sys.stderr.write("\ninterrupted\n")
        raise SystemExit(130)
