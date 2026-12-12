#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_demo_repo.py - build a throwaway repository with a realistic year of history.

The generated repository is only used to render the example posters in the README,
so that screenshots are reproducible and contain no third-party data.

    python demo/make_demo_repo.py            # -> demo/aurora-demo/.git
    python gitposter.py demo/aurora-demo -o docs/posters/midnight.svg
"""

import os
import random
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "aurora-demo")

AUTHORS = [
    ("Mira Kovacs", "mira@example.com"),
    ("Mira Kovacs", "mira@example.com"),
    ("Mira Kovacs", "mira@example.com"),
    ("Tomas Reiner", "tomas@example.com"),
]

FILES = {
    "aurora/core.py": ".py",
    "aurora/sync.py": ".py",
    "aurora/storage.py": ".py",
    "aurora/cli.py": ".py",
    "aurora/parsers/markdown.py": ".py",
    "tests/test_core.py": ".py",
    "tests/test_sync.py": ".py",
    "ui/App.tsx": ".tsx",
    "ui/NoteList.tsx": ".tsx",
    "ui/theme.ts": ".ts",
    "ui/styles.css": ".css",
    "docs/architecture.md": ".md",
    "docs/sync.md": ".md",
    "README.md": ".md",
    "package.json": ".json",
    "pyproject.toml": ".toml",
    ".github/workflows/ci.yml": ".yml",
}

VERBS = ["Add", "Fix", "Refactor", "Improve", "Handle", "Tune", "Rewrite", "Speed up",
         "Clean up", "Document", "Harden", "Simplify", "Drop", "Introduce", "Wire up"]
THINGS = [
    "conflict resolution for offline edits", "cursor drift in the editor", "sync queue",
    "retry logic for flaky uploads", "markdown table parsing", "cache invalidation",
    "empty state in the note list", "dark theme contrast", "window restore on launch",
    "keyboard shortcuts", "debounced search", "chunked uploads", "token refresh",
    "error toast copy", "note ordering after rename", "heatmap legend", "CI on Windows",
    "bundle size", "startup time", "autosave debounce", "file watcher", "diff view",
    "plugin loader", "sqlite migration", "backup rotation", "i18n strings",
    "focus ring", "scroll position", "draft recovery", "crash reporter",
    "theming tokens", "rate limiter", "connection pool", "log noise",
]
SUFFIX = ["", "", "", " (#%d)", " - fixes #%d", " (thanks @%s)"]

BUG_NOUNS = ["race condition", "null deref", "stale cache", "broken link",
             "dead lock", "leak", "bottleneck", "off-by-one", "wrong sort order"]


def sh(cwd, *args, env=None):
    proc = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True,
                          env=env)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode("utf-8", "replace"))
        raise SystemExit("git %s failed" % " ".join(args))


def commit_message(rnd, sha_like):
    roll = rnd.random()
    thing = rnd.choice(THINGS)
    if roll < 0.45:
        msg = "%s %s" % (rnd.choice(VERBS), thing)
    elif roll < 0.62:
        msg = "Fix %s in %s" % (rnd.choice(BUG_NOUNS), rnd.choice(
            ["sync", "storage", "editor", "cli", "tests"]))
    elif roll < 0.72:
        msg = "Bump %s to %s" % (rnd.choice(["typescript", "vite", "pytest", "ruff",
                                             "sqlite", "react"]), "%d.%d" % (rnd.randint(1, 6), rnd.randint(0, 20)))
    elif roll < 0.82:
        msg = "%s: %s" % (rnd.choice(["docs", "tests", "ci", "perf"]), thing)
    elif roll < 0.90:
        msg = "Release v0.%d.%d" % (rnd.randint(3, 9), rnd.randint(0, 12))
    else:
        msg = "%s %s and %s" % (rnd.choice(VERBS), thing, rnd.choice(THINGS))
    if rnd.random() < 0.35:
        suffix = rnd.choice(SUFFIX)
        if "%d" in suffix:
            msg += suffix % rnd.randint(100, 2400)
        elif "%s" in suffix:
            msg += suffix % rnd.choice(["mira", "tomas", "nils"])
        else:
            msg += suffix
    return msg


def build_history(rnd):
    """Return a list of (datetime, author_index, [paths]) for one year of work."""
    today = datetime.now().date()
    start = today - timedelta(days=364)
    events = []
    day = start
    while day <= today:
        # release bursts and quiet weeks make the heatmap look real
        weekday = day.weekday()
        busy_week = (day.isocalendar()[1] % 7) in (0, 4)
        p_active = 0.30 + (0.22 if weekday < 5 else 0.0) + (0.18 if busy_week else 0.0)
        if rnd.random() < p_active:
            n = rnd.choices([1, 2, 3, 4, 6, 9], weights=[28, 26, 20, 14, 8, 4])[0]
            if rnd.random() < 0.06:
                n += rnd.randint(4, 9)
            for _ in range(n):
                if weekday < 5:
                    hour = rnd.choices([9, 10, 11, 12, 14, 15, 16, 17, 18, 21, 23],
                                       weights=[7, 12, 14, 8, 11, 13, 12, 8, 7, 5, 3])[0]
                else:
                    hour = rnd.choice([11, 13, 15, 16, 18, 22])
                when = datetime(day.year, day.month, day.day, hour,
                                rnd.randint(0, 59), rnd.randint(0, 59))
                author = rnd.choices([0, 1, 2, 3], weights=[62, 16, 12, 10])[0]
                paths = rnd.sample(list(FILES), rnd.choices([1, 1, 2, 2, 3, 4],
                                                            weights=[34, 24, 20, 12, 7, 3])[0])
                events.append((when, author, paths))
        day += timedelta(days=1)
    events.sort(key=lambda e: e[0])
    return events


def write_churn(path, ext, rnd):
    """Append or rewrite a few lines so numstat reports plausible numbers."""
    full = os.path.join(TARGET, path)
    os.makedirs(os.path.dirname(full), exist_ok=True) if os.path.dirname(full) else None
    existing = []
    if os.path.exists(full):
        with open(full, "r", encoding="utf-8") as fh:
            existing = fh.read().splitlines()
    if existing and rnd.random() < 0.18 and len(existing) > 12:
        keep = rnd.randint(6, len(existing) - 4)
        existing = existing[:keep]
    added = []
    for _ in range(rnd.randint(2, 26)):
        if ext in (".py", ".tsx", ".ts"):
            added.append(rnd.choice([
                "def %s_%d(value):" % (rnd.choice(["parse", "merge", "flush", "normalize", "walk"]), rnd.randint(1, 99)),
                "    if not value:",
                "    return %s" % rnd.choice(["None", "value", "[]", "{}", "True"]),
                "class %s%s:" % (rnd.choice(["Note", "Sync", "Store", "Draft"]), rnd.choice(["Queue", "Index", "Worker", "Cache"])),
                "    self._%s = %d" % (rnd.choice(["retries", "timeout", "limit", "version"]), rnd.randint(1, 30)),
                "  const %s = use%s();" % (rnd.choice(["notes", "draft", "cursor"]), rnd.choice(["Store", "Effect", "Memo"])),
            ]))
        elif ext == ".md":
            added.append(rnd.choice([
                "- %s now happens on the %s thread." % (rnd.choice(THINGS), rnd.choice(["worker", "main", "ui"])),
                "## %s" % rnd.choice(["Design notes", "Open questions", "Edge cases", "Rollout"]),
                "The %s is retried with jitter so that a flaky %s cannot stall the %s."
                % (rnd.choice(["queue", "upload", "handshake"]), rnd.choice(["network", "server", "disk"]), rnd.choice(["sync", "save", "startup"])),
            ]))
        else:
            added.append(rnd.choice([
                '  "%s": %d,' % (rnd.choice(["retries", "timeoutMs", "maxDraft"]), rnd.randint(1, 60)),
                "  - %s" % rnd.choice(["ubuntu-latest", "windows-latest", "macos-latest"]),
                "version = \"0.%d.%d\"" % (rnd.randint(3, 9), rnd.randint(0, 12)),
            ]))
    with open(full, "w", encoding="utf-8") as fh:
        fh.write("\n".join(existing + added) + "\n")


def main():
    rnd = random.Random(20261212)
    if os.path.isdir(TARGET):
        shutil.rmtree(TARGET)
    os.makedirs(TARGET)

    sh(TARGET, "init", "-q", "-b", "main")
    sh(TARGET, "config", "user.name", AUTHORS[0][0])
    sh(TARGET, "config", "user.email", AUTHORS[0][1])

    events = build_history(rnd)
    for i, (when, author, paths) in enumerate(events):
        for path in paths:
            write_churn(path, FILES[path], rnd)
        name, email = AUTHORS[author]
        stamp = when.strftime("%Y-%m-%dT%H:%M:%S")
        env = dict(os.environ)
        env.update({
            "GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email,
            "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email,
            "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp,
        })
        sh(TARGET, "add", "-A", env=env)
        sh(TARGET, "commit", "-q", "-m", commit_message(rnd, i), env=env)
        if i % 40 == 0:
            sys.stderr.write("  %d/%d commits\r" % (i, len(events)))

    n = int(subprocess.run(["git", "-C", TARGET, "rev-list", "--count", "HEAD"],
                           capture_output=True, text=True).stdout.strip())
    sys.stderr.write("\ndemo repository ready: %s (%d commits)\n" % (TARGET, n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
