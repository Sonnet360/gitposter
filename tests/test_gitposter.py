#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for gitposter.py.

Standard library only: run with

    python -m unittest discover -s tests -v

or, if pytest is available,

    python -m pytest tests

The suite is deliberately dependency-free so CI can run it without installing
anything.  Git is required for the history-parsing and CLI tests; those tests
skip cleanly when git is not on PATH.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
GITPOSTER_PY = os.path.join(REPO_ROOT, "gitposter.py")

# Make the single-file module importable no matter where the suite is started
# from (repo root works for `python -m unittest`, this covers the rest).
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import gitposter  # noqa: E402  (import after sys.path tweak)

GIT = shutil.which("git")

SVG_NS = "{http://www.w3.org/2000/svg}"
EXPECTED_THEMES = {"midnight", "ink", "acid", "sunset", "mono"}

# 2025-01-05 is a Sunday and 2025-01-05 + 364 days = 2026-01-04 is a Sunday,
# so the calendar grid is exactly 53 whole weeks (Sunday-start padding = 6).
WINDOW_START = date(2025, 1, 5)
WINDOW_END = date(2026, 1, 4)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def make_commit(sha, when, subject, files=(), author="Ann Dev",
                email="ann@example.com"):
    """Build a Commit with added/deleted derived from its numstat tuples."""
    added = sum(a for a, d, p in files)
    deleted = sum(d for a, d, p in files)
    return gitposter.Commit(sha=sha, when=when, author=author, email=email,
                            subject=subject, added=added, deleted=deleted,
                            files=list(files))


def sample_commits():
    """Four synthetic commits spanning three days, two authors, five files."""
    return [
        make_commit("a1", datetime(2025, 1, 6, 9, 15), "Parser Widget parser widgets",
                    [(2, 0, "src/app.py"), (3, 0, "src/ui.js")]),
        make_commit("a2", datetime(2025, 1, 6, 14, 5),
                    "parser fix for the widget with add update",
                    [(1, 1, "src/app.py")]),
        make_commit("a3", datetime(2025, 1, 7, 10, 0), "Widget parser",
                    [(2, 0, "docs/readme.md")], author="Bob Stone",
                    email="bob@example.com"),
        make_commit("a4", datetime(2025, 1, 9, 23, 30), "Add parser tests",
                    [(1, 0, "scripts/build.sh"),
                     (5, 0, "assets/logo.xyz")]),
    ]


def build_sample_stats(commits=None, start=WINDOW_START, end=WINDOW_END):
    return gitposter.build_stats(commits if commits is not None else sample_commits(),
                                 "acme/demo", "Demo Project", start, end)


def _git(repo, *args, env=None):
    cmd = ["git", "-C", repo] + list(args)
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    if proc.returncode != 0:
        raise RuntimeError("git %s failed (%d): %s"
                           % (" ".join(args), proc.returncode, proc.stderr))
    return proc.stdout


def _write(path, text):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


AUTHOR_NAME = "Test User"
AUTHOR_EMAIL = "test@example.com"


def _commit(repo, message, stamp):
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": AUTHOR_NAME,
        "GIT_AUTHOR_EMAIL": AUTHOR_EMAIL,
        "GIT_COMMITTER_NAME": AUTHOR_NAME,
        "GIT_COMMITTER_EMAIL": AUTHOR_EMAIL,
        "GIT_AUTHOR_DATE": stamp,
        "GIT_COMMITTER_DATE": stamp,
    })
    _git(repo, "add", "-A", env=env)
    _git(repo, "-c", "user.name=" + AUTHOR_NAME,
         "-c", "user.email=" + AUTHOR_EMAIL,
         "-c", "commit.gpgsign=false",
         "commit", "-q", "-m", message, env=env)


def create_sample_repo():
    """Create a merge-free temp repo: 2 commits, 3 files, 2 days.

    Commit 1 (2025-03-03): a.py 3 lines, b.js 2 lines, docs/notes.md 1 line.
    Commit 2 (2025-03-04): a.py one line appended, b.js one line rewritten.

    Returns (tempdir, repo_path); the caller owns tempdir cleanup.
    """
    tmp = tempfile.mkdtemp(prefix="gitposter-tests-")
    repo = os.path.join(tmp, "sample-repo")
    os.makedirs(repo)
    _git(repo, "init", "-q", "-b", "main")
    _write(os.path.join(repo, "a.py"), "line 1\nline 2\nline 3\n")
    _write(os.path.join(repo, "b.js"), "value = 1\nother = 2\n")
    _write(os.path.join(repo, "docs", "notes.md"), "# notes\n")
    _commit(repo, "first commit: three files", "2025-03-03T09:00:00+00:00")
    _write(os.path.join(repo, "a.py"), "line 1\nline 2\nline 3\nline 4\n")
    _write(os.path.join(repo, "b.js"), "value = 2\nother = 2\n")
    _commit(repo, "second commit: tweak values", "2025-03-04T18:30:00+00:00")
    return tmp, repo


# --------------------------------------------------------------------------- #
# language_of
# --------------------------------------------------------------------------- #

class LanguageTests(unittest.TestCase):
    def test_known_extensions(self):
        cases = {
            "main.py": "Python",
            "types.pyi": "Python",
            "app.js": "JavaScript",
            "ui.ts": "TypeScript",
            "cmd.go": "Go",
            "lib.rs": "Rust",
            "Main.java": "Java",
            "spec.rb": "Ruby",
            "README.md": "Markdown",
            "style.css": "CSS",
            "index.html": "HTML",
            "run.sh": "Shell",
            "a.c": "C",
            "a.cpp": "C++",
            "package.json": "JSON",
            "ci.yml": "YAML",
            "src/deep/nested/main.py": "Python",
            "UPPER.PY": "Python",
        }
        for path, expected in cases.items():
            self.assertEqual(gitposter.language_of(path), expected, path)

    def test_extensionless_specials(self):
        self.assertEqual(gitposter.language_of("Dockerfile"), "Docker")
        self.assertEqual(gitposter.language_of("Makefile"), "Makefile")
        self.assertEqual(gitposter.language_of("src/Dockerfile"), "Docker")
        self.assertEqual(gitposter.language_of("path/to/Makefile"), "Makefile")
        self.assertEqual(gitposter.language_of("CMakeLists.txt"), "CMake")

    def test_unknown_files_have_no_language(self):
        # Unknown files are deliberately excluded from the language breakdown
        # (build_stats skips a falsy language); "Other" is only synthesised
        # when the top-N language list is rolled up.
        for path in ("logo.xyz", "LICENSE", "CHANGELOG", "no_extension_here"):
            self.assertIsNone(gitposter.language_of(path), path)


# --------------------------------------------------------------------------- #
# build_stats
# --------------------------------------------------------------------------- #

class BuildStatsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commits = sample_commits()
        cls.stats = build_sample_stats(cls.commits)

    def test_totals_and_window(self):
        st = self.stats
        self.assertEqual(st.commits, 4)
        self.assertEqual(st.active_days, 3)
        self.assertEqual(st.window_days, 365)
        self.assertEqual(st.range_start, WINDOW_START)
        self.assertEqual(st.range_end, WINDOW_END)
        self.assertEqual(sum(st.days.values()), 4)

    def test_streaks(self):
        st = self.stats
        self.assertEqual(st.longest_streak, 2)   # Jan 6 + Jan 7 are contiguous
        self.assertEqual(st.current_streak, 0)   # window ends a year later
        # A tighter window ending the day after the last commit: only Jan 9.
        tight = build_sample_stats(self.commits, date(2025, 1, 5), date(2025, 1, 10))
        self.assertEqual(tight.longest_streak, 2)
        self.assertEqual(tight.current_streak, 1)

    def test_busiest_day_and_weekday(self):
        st = self.stats
        self.assertEqual(st.busiest_day, (date(2025, 1, 6), 2))
        self.assertEqual(st.weekdays[0], 2)      # Monday
        self.assertEqual(st.weekdays[1], 1)      # Tuesday
        self.assertEqual(st.weekdays[3], 1)      # Thursday
        self.assertEqual(st.weekdays[2], 0)
        self.assertEqual(st.weekdays[5], 0)
        self.assertEqual(sum(st.weekdays.values()), 4)
        self.assertEqual(max(st.weekdays, key=st.weekdays.get), 0)

    def test_hour_histogram(self):
        st = self.stats
        self.assertEqual(len(st.hours), 24)
        self.assertEqual(st.hours[9], 1)
        self.assertEqual(st.hours[14], 1)
        self.assertEqual(st.hours[10], 1)
        self.assertEqual(st.hours[23], 1)
        self.assertEqual(st.hours[0], 0)
        self.assertEqual(sum(st.hours.values()), 4)

    def test_line_totals(self):
        st = self.stats
        self.assertEqual(st.added, 14)
        self.assertEqual(st.deleted, 1)

    def test_top_files(self):
        st = self.stats
        self.assertEqual(st.files, [
            ("assets/logo.xyz", 5),
            ("src/app.py", 4),
            ("src/ui.js", 3),
            ("docs/readme.md", 2),
            ("scripts/build.sh", 1),
        ])

    def test_language_churn(self):
        st = self.stats
        self.assertEqual([(name, churn) for name, churn, _ in st.languages], [
            ("Python", 4),
            ("JavaScript", 3),
            ("Markdown", 2),
            ("Shell", 1),
        ])
        pcts = [round(pct, 1) for _, _, pct in st.languages]
        self.assertEqual(pcts, [40.0, 30.0, 20.0, 10.0])
        self.assertAlmostEqual(sum(pct for _, _, pct in st.languages), 100.0)

    def test_languages_roll_up_into_other(self):
        files = [
            (70, 0, "a.py"), (60, 0, "b.js"), (50, 0, "c.go"),
            (40, 0, "d.rs"), (30, 0, "e.rb"), (20, 0, "f.md"),
            (10, 0, "g.css"),
        ]
        commit = make_commit("z1", datetime(2025, 2, 3, 12, 0), "seven languages", files)
        st = build_sample_stats([commit])
        self.assertEqual(len(st.languages), 6)
        self.assertEqual(st.languages[-1][0], "Other")
        self.assertEqual(st.languages[-1][1], 30)   # Markdown + CSS
        self.assertAlmostEqual(sum(pct for _, _, pct in st.languages), 100.0)

    def test_words(self):
        st = self.stats
        words = dict(st.words)
        self.assertEqual(words["parser"], 5)
        self.assertEqual(words["widget"], 3)
        self.assertEqual(words["widgets"], 1)
        self.assertEqual(st.words[0], ("parser", 5))
        # stopwords are gone, everything is lowercased
        for word, _ in st.words:
            self.assertEqual(word, word.lower())
            self.assertNotIn(word, gitposter.STOPWORDS)
        for stopword in ("the", "with", "for", "add", "fix", "update", "tests"):
            self.assertNotIn(stopword, words)

    def test_authors(self):
        self.assertEqual(self.stats.authors, ["Ann Dev", "Bob Stone"])

    def test_weeks_and_grid(self):
        st = self.stats
        self.assertEqual(st.weeks, 53)
        self.assertEqual(st.grid_start, date(2024, 12, 30))
        self.assertEqual(st.grid_start.weekday(), 0)   # Monday-aligned grid
        grid_end = st.grid_start + timedelta(days=7 * st.weeks - 1)
        self.assertGreaterEqual(grid_end, st.range_end)
        self.assertLess(grid_end - st.range_end, timedelta(days=7))

    def test_empty_commit_list(self):
        st = build_sample_stats([])
        self.assertEqual(st.commits, 0)
        self.assertEqual(st.active_days, 0)
        self.assertEqual(st.busiest_day, (None, 0))
        self.assertEqual(st.languages, [])
        self.assertEqual(st.files, [])
        self.assertEqual(st.words, [])
        self.assertEqual(st.weeks, 53)


# --------------------------------------------------------------------------- #
# read_commits (real git repository)
# --------------------------------------------------------------------------- #

@unittest.skipUnless(GIT, "git executable not found on PATH")
class ReadCommitsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir, cls.repo = create_sample_repo()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def test_parses_commits(self):
        commits = gitposter.read_commits(self.repo, False, 100)
        self.assertEqual(len(commits), 2)
        self.assertEqual(len(commits[0].sha), 40)
        self.assertEqual(commits[0].subject, "second commit: tweak values")
        self.assertEqual(commits[1].subject, "first commit: three files")
        self.assertEqual(commits[0].author, AUTHOR_NAME)
        self.assertEqual(commits[0].email, AUTHOR_EMAIL)
        self.assertEqual(commits[0].when.date(), date(2025, 3, 4))
        self.assertEqual(commits[0].when.hour, 18)
        self.assertEqual(commits[1].when.date(), date(2025, 3, 3))
        self.assertEqual(commits[1].when.hour, 9)

    def test_numstat_churn(self):
        commits = gitposter.read_commits(self.repo, False, 100)
        second, first = commits
        self.assertEqual((first.added, first.deleted), (6, 0))
        self.assertEqual(len(first.files), 3)
        self.assertEqual((second.added, second.deleted), (2, 1))
        self.assertEqual(len(second.files), 2)
        second_churn = {path: (a, d) for a, d, path in second.files}
        self.assertEqual(second_churn["a.py"], (1, 0))
        self.assertEqual(second_churn["b.js"], (1, 1))
        first_churn = {path: (a, d) for a, d, path in first.files}
        self.assertEqual(first_churn["a.py"], (3, 0))
        self.assertEqual(first_churn["b.js"], (2, 0))
        self.assertEqual(first_churn["docs/notes.md"], (1, 0))

    def test_max_commits_limit(self):
        limited = gitposter.read_commits(self.repo, False, 1)
        self.assertEqual(len(limited), 1)
        full = gitposter.read_commits(self.repo, False, 100)
        self.assertEqual(limited[0].sha, full[0].sha)
        self.assertEqual(limited[0].subject, full[0].subject)

    def test_all_branches_equivalent_for_linear_history(self):
        head_only = gitposter.read_commits(self.repo, False, 100)
        all_branches = gitposter.read_commits(self.repo, True, 100)
        self.assertEqual(len(all_branches), len(head_only))
        self.assertEqual([c.sha for c in all_branches], [c.sha for c in head_only])


# --------------------------------------------------------------------------- #
# SVG rendering
# --------------------------------------------------------------------------- #

class RenderPosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = build_sample_stats()

    def test_midnight_svg_contract(self):
        svg = gitposter.render_poster(self.stats, "midnight")
        self.assertIsInstance(svg, str)
        self.assertTrue(svg.startswith("<svg"), svg[:40])
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertIn('width="1200"', svg)
        self.assertIn('height="1697"', svg)
        root = ET.fromstring(svg)   # raises if the SVG is not well-formed XML
        self.assertEqual(root.tag, SVG_NS + "svg")
        texts = root.findall(".//" + SVG_NS + "text")
        self.assertGreaterEqual(len(texts), 50)
        title = root.find(SVG_NS + "title")
        self.assertIsNotNone(title)
        self.assertIn("a year of commits", title.text)

    def test_all_five_themes_render(self):
        self.assertEqual(set(gitposter.THEMES), EXPECTED_THEMES)
        for theme in sorted(EXPECTED_THEMES):
            with self.subTest(theme=theme):
                svg = gitposter.render_poster(self.stats, theme)
                self.assertTrue(svg.startswith("<svg"))
                self.assertTrue(svg.rstrip().endswith("</svg>"))
                ET.fromstring(svg)
                self.assertIn('fill="%s"' % gitposter.THEMES[theme]["bg"], svg)

    def test_words_band_has_text(self):
        svg = gitposter.render_poster(self.stats, "ink")
        self.assertIn("parser", svg)
        self.assertIn("widget", svg)


# --------------------------------------------------------------------------- #
# CLI (subprocess)
# --------------------------------------------------------------------------- #

@unittest.skipUnless(GIT, "git executable not found on PATH")
class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir, cls.repo = create_sample_repo()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def run_cli(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, GITPOSTER_PY] + [str(a) for a in args],
            cwd=cwd or REPO_ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace")

    def test_output_svg(self):
        out = os.path.join(self.tmpdir, "poster-acid.svg")
        proc = self.run_cli(self.repo, "-o", out, "--theme", "acid")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(os.path.isfile(out))
        with open(out, "r", encoding="utf-8") as fh:
            svg = fh.read()
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertIn('width="1200"', svg)
        self.assertIn('height="1697"', svg)
        ET.fromstring(svg)
        self.assertIn("2 commits", proc.stderr)

    def test_json_stats_dump(self):
        out = os.path.join(self.tmpdir, "poster-json.svg")
        proc = self.run_cli(self.repo, "-o", out, "--theme", "acid", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        for key in ("repo", "title", "range", "commits", "authors",
                    "active_days", "window_days", "longest_streak",
                    "current_streak", "lines_added", "lines_deleted",
                    "languages", "files", "words", "hours", "weekdays",
                    "busiest_day"):
            self.assertIn(key, data)
        self.assertEqual(data["repo"], "sample-repo")
        self.assertEqual(data["commits"], 2)
        self.assertEqual(data["window_days"], 365)
        self.assertEqual(data["range"][1], "2025-03-04")
        self.assertEqual(data["range"][0],
                         (date(2025, 3, 4) - timedelta(days=364)).isoformat())
        self.assertEqual(data["lines_added"], 8)
        self.assertEqual(data["lines_deleted"], 1)
        self.assertEqual(len(data["hours"]), 24)
        self.assertEqual(len(data["weekdays"]), 7)
        # --json is documented as "print the stats as JSON *instead of*
        # drawing a poster" (gitposter.py --help, README), so no SVG is
        # written for this invocation.  See the test report: the task
        # description expected both outputs from one command.
        self.assertFalse(os.path.exists(out))

    def test_list_themes(self):
        proc = self.run_cli("--list-themes")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for theme in EXPECTED_THEMES:
            self.assertIn(theme, proc.stdout)
        self.assertEqual(len([line for line in proc.stdout.splitlines() if line.strip()]),
                         len(EXPECTED_THEMES))

    def test_unknown_theme_exits_non_zero(self):
        proc = self.run_cli(self.repo, "--theme", "definitely-not-a-theme")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("unknown theme", proc.stderr)

    def test_non_repo_exits_non_zero(self):
        bare = os.path.join(self.tmpdir, "not-a-repo")
        os.makedirs(bare, exist_ok=True)
        proc = self.run_cli(bare)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("not a git repository", proc.stderr)

    def test_version_flag(self):
        proc = self.run_cli("--version")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(gitposter.VERSION, proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
