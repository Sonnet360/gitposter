# gitposter

**Your git history, as a poster.**

[![CI](https://github.com/Aeroflot2021/gitposter/actions/workflows/ci.yml/badge.svg)](https://github.com/Aeroflot2021/gitposter/actions/workflows/ci.yml)
[![python](https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square)](https://www.python.org)
[![dependencies](https://img.shields.io/badge/dependencies-none-3fb950?style=flat-square)](#how-it-works)
[![license](https://img.shields.io/badge/license-MIT-111111?style=flat-square)](LICENSE)

One Python file turns any git repository into a print-ready **1200 × 1697 px (A2 portrait) SVG poster**: the commit count, the year as a heatmap, your streaks, the hours you actually work, the languages you churn, the files you keep rewriting, and the words you keep typing into commit messages.

No pip install. No API keys. No uploads. It runs `git log`, draws an SVG, and gets out of the way.

![gitposter cycling through its five themes](docs/preview.gif)

[**Live demo →**](https://aeroflot2021.github.io/gitposter/) · [Midnight poster (SVG)](docs/posters/midnight.svg)

## Why

- **It is your year, not a screenshot.** Contributions graphs count squares. This counts the shape of the work: 3 a.m. commits, the death march week, the file you rewrote six times.
- **Nothing leaves the machine.** It shells out to `git log` in the local clone. Private repos, unreleased work, a laptop on a plane: all fine.
- **It is one file.** `gitposter.py`, standard library only, ~820 lines. Read it, fork it, change the layout, drop it into a CI job.

## Quickstart

```bash
curl -fsSL https://raw.githubusercontent.com/Aeroflot2021/gitposter/main/gitposter.py -o gitposter.py
cd ~/code/your-project
python3 gitposter.py . -o me.svg
```

Open `me.svg` in a browser (or `python3 gitposter.py . --open`). To export a PNG/PDF, print it from the browser, or use Inkscape / `rsvg-convert`.

Prefer no download at all:

```bash
git clone https://github.com/Aeroflot2021/gitposter
cd gitposter
python3 gitposter.py ~/code/your-project -o poster.svg --theme ink
```

## Themes

```bash
python3 gitposter.py . --theme acid
python3 gitposter.py . --list-themes
```

| theme | background | accent | feel |
| --- | --- | --- | --- |
| `midnight` (default) | `#0b0d12` | `#7ee787` | dark room, terminal green |
| `ink` | `#f3efe6` | `#b3122e` | letterpress on warm paper |
| `acid` | `#080808` | `#d9ff3d` | photocopied zine |
| `sunset` | `#140a0e` | `#ff6a45` | dusk, high contrast |
| `mono` | `#ffffff` | `#0c0c0c` | pure black and white, archive-safe |

## What ends up on the poster

| block | what it shows |
| --- | --- |
| **Commits written** | the count for the selected window, set at 186 pt |
| **Active days** | days with at least one commit |
| **Longest streak** | consecutive calendar days with a commit, plus its dates |
| **Busiest day** | the weekday you actually ship on |
| **The year, day by day** | 53-week heatmap, same geometry as GitHub's, printed |
| **Rhythm** | commits per hour of day and per weekday |
| **Languages, by churn** | share of added + deleted lines per extension |
| **Files, by churn** | the ten files you touch most |
| **Words from commit messages** | the vocabulary of your commits, stopwords removed |

## Options

```
python3 gitposter.py [repo] [options]
```

| option | meaning |
| --- | --- |
| `-o, --output` | SVG path (default: `<repo>-poster.svg`) |
| `--theme` | `midnight`, `ink`, `acid`, `sunset`, `mono` |
| `--title` | title line on the poster (default: repository name) |
| `--year 2026` | render exactly one calendar year |
| `--since`, `--until` | explicit `YYYY-MM-DD` window (default: last 12 months of history) |
| `--author PATTERN` | only commits whose author name/email contains PATTERN, repeatable |
| `--all` | all branches instead of `HEAD` only |
| `--max-commits N` | safety limit, default 50000 |
| `--json` | print the stats as JSON instead of drawing a poster |
| `--list-themes`, `--open`, `--version` | the obvious things |

Everything is also importable: `from gitposter import read_commits, build_stats, render_poster`.

## JSON stats

`--json` gives you the numbers without the poster, handy for a CI badge or a README widget:

```json
{
  "repo": "your-project",
  "range": ["2025-12-12", "2026-12-11"],
  "commits": 469,
  "authors": ["Mira Kovacs", "Tomas Reiner"],
  "active_days": 166,
  "window_days": 365,
  "longest_streak": 8,
  "lines_added": 9742,
  "lines_deleted": 7575,
  "languages": [{"name": "Python", "churn": 7338, "pct": 42.37}],
  "files": [{"path": "ui/App.tsx", "churn": 1371}],
  "words": [{"word": "editor", "count": 31}],
  "hours": {"0": 0, "1": 0, "9": 41},
  "weekdays": {"0": 76, "1": 69},
  "busiest_day": ["2026-11-12", 9]
}
```

## Printing

The SVG is vector and sized `1200 × 1697` units, which is exactly A2 portrait at 1:1.414. Print it at A2 with a 3 mm bleed margin, or scale to A3 / A4 without losing anything. On a dark theme the ink coverage is heavy; a matte paper and 200 g/m² stock look best. For an office laser printer, `mono` is the sane choice.

## How it works

```
git log --no-merges --numstat --pretty=format:...
        │
        ├─ parse into Commit(sha, date, author, subject, files, +/-, ...)
        ├─ aggregate: days, weeks, hours, weekdays, streaks, languages, files, words
        └─ draw: plain f-strings into an SVG document (~52 KB), 1200×1697
```

No layout engine, no fonts downloaded: the SVG names `Georgia` / a system monospace stack, so it renders identically in every browser and survives being printed. 20 000 commits render in about 2.5 seconds; a normal repo takes well under a second.

## FAQ

**Does it send anything anywhere?** No. One `git log` subprocess, one file written. No network code in the file at all — grep it.

**Bare clone or worktree?** Pass the path to the repo directory; a `--bare` clone works as long as `git -C <path> log` runs there.

**Shallow clone (`--depth 1`)?** It will render, but streaks and the heatmap only see the history you actually cloned.

**Monorepos / huge histories?** Fine, `--max-commits` (50 000 by default) caps the work. Merges are skipped so a rebase-heavy history doesn't double-count.

**Only my own commits?** `--author "your name"`, or run it in a repo you own.

**Non-English commit messages?** The stopword list is English; the word cloud will still show frequent words, just with more noise.

**Why SVG and not PNG?** 52 KB instead of 8 MB, and prints at 300 dpi from one file. Export PNG when you need to post it.

**Python 3.9+ and no packages?** Correct. `argparse`, `subprocess`, `dataclasses`, `datetime` — that's it.

## Development

```bash
python3 demo/make_demo_repo.py          # deterministic demo repo, 469 commits
python3 -m unittest discover -s tests   # tests
python3 tools/build_assets.py           # regenerate docs/ images (needs Chrome or Edge)
```

The demo repo is synthetic (fixed seed, fake authors, back-dated commits) so screenshots in this README are reproducible. `tools/preview.py` is a dev-only helper that measures every text run against real system fonts to catch overflow before you look at the render.

## License

MIT. Do whatever you want with it; a link back is appreciated.

If you print yours, post it and tag [#gitposter](https://github.com/search?q=%23gitposter&type=repositories) — the gallery is the point.
