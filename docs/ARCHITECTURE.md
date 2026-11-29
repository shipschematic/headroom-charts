# headroom-charts — Packaging Architecture

Status: v1 · Last updated: 2026-11-29

## 1. The packaging decision

**Python package, not npm.** The tool is a short Python app on one dependency, `rich`.
Shipping it through npm would mean rewriting every panel, table and bar in `ink` or
`blessed` — discarding working code, and still leaving the npm user without a Python
runtime. The dependency graph is one library deep. Users install from the GitHub Release.

| Route | Install UX | Cost | Verdict |
|---|---|---|---|
| **GitHub Release wheel** + `uvx`/`uv tool` | install from the tagged wheel URL | near zero | **Taken.** Isolated env, global command, no package index needed |
| Standalone binary per OS/arch (PyInstaller) | one file from a GitHub Release | CI matrix, ~30MB artifacts, no auto-update | Shipped by #7; four targets, attached to the Release |
| npm wrapping a wheel | `npm i -g` | a shim that solves nothing | Rejected |
| Homebrew tap / AUR | `brew install` | a formula to maintain per release | Optional later |

A binary is a second artifact over the same source, not an alternative to the
package — so the package comes first either way.

The tag `v1.0.0` names the release. Its wheel, sdist and standalone binaries are the
install sources; no package index is involved.

## 2. Layout

```
headroom-charts/
├── headroom-charts.py            # thin shim: from headroom_charts.app import run
├── pyproject.toml
├── src/headroom_charts/
│   ├── __init__.py               # __version__
│   ├── app.py                    # original rendering, theme role aliases, settings and bounded window read
│   ├── cli.py                    # main(argv) -> theme.set_theme() -> app.configure() -> app.run()
│   ├── demo.py                   # bundled events for --demo
│   ├── lifetime.py               # full-ledger lifetime totals with headroom rules
│   ├── theme.py                  # dark and light palettes
│   └── __main__.py               # python -m headroom_charts
└── tests/
    ├── data/events.jsonl         # 6-event fixture: below the window
    ├── data/events_long.jsonl    # 25-event fixture: window full, so its size is visible
    ├── golden/baselines.json     # which frame is authorised, and by which issue
    ├── golden/frame_*.txt        # captured from the original script at 778c6ab
    ├── golden/frame_*.v2.txt     # superseded forward by #11
    ├── golden/frame_*.v3.txt     # superseded forward by #12
    ├── golden/frame_*.v4.txt     # superseded forward by #13
    ├── golden/frame_*.v5.txt     # superseded forward by #4
    ├── golden/frame_*.v6.txt     # superseded forward by #6
    ├── golden/frame_*.v7.txt     # superseded forward by #8
    ├── fidelity_gate.py          # resolves the authorised baseline, compares frames
    ├── capture_baseline.py       # records a superseding baseline against an issue
    ├── test_cost_caveat.py       # the cost figure is caveated, not recalculated
    ├── test_fidelity_gate.py     # the gate itself, including that it bites
    ├── test_kpi_scoping.py       # window sums and lifetime anchors, separately labelled
    ├── test_lifetime_totals.py   # lifetime totals match headroom savings
    ├── test_once_demo.py         # --once --demo renders without a log or TTY
    ├── test_parity.py            # palette, constants, entry points, live loop
    ├── test_readme_screenshot.py # screenshot asset is shown at the top of README
    ├── test_release_workflow.py  # GitHub-only release attaches wheel and sdist
    ├── test_theme.py             # --theme flag and rendered contrast
    ├── test_time_axis.py         # HH:MM labels stay readable across an hour
    └── test_window_provenance.py # the screen says which events it sums
```

Six files of substance in `src/`. `app.py` holds the only renderer; `lifetime.py` holds
the separate totals path.

## 3. Parity policy

The job was distribution, not redesign. Three rules keep that true:

**One renderer.** `app.py` holds the original renderer, the four theme role
aliases authorised by #5 and the settings and bounded window read from #9, and every entry point — the root script, the
`headroom-charts` console command, and `python -m headroom_charts` — routes to the
same `app.run`. There is no second copy of the renderer to drift. `lifetime.py` is a
totals helper, not a second renderer.
`test_console_script_and_root_script_share_one_implementation` asserts the three
resolve to the identical function object.

**Role aliases, not a new default frame.** Issue #5 added four colour roles so the
header background and the model column can be coloured apart on light terminals.
Their default values repeat the original hexes, so `dark` still draws the authorised
frame byte-for-byte. The theme is applied to the renderer module before `run()`, so
`app.py` holds one rendering path for both palettes.

**Byte-level golden.** [`tests/golden/frame_100x30.txt`](../tests/golden/frame_100x30.txt)
was captured by running the *original* [`headroom-charts.py` at `778c6ab`](https://github.com/shipblueprint/headroom-charts/blob/778c6ab/headroom-charts.py)
against the fixture log at 100×30 truecolour. `app.py`'s render must equal it exactly.
Verified to bite: setting `CHART_HEIGHT = 8`, or changing one palette hex, fails it.

**More fields, still one renderer.** #6 reads `before`, `after`, `client` and
`saved_tool_schema` off the same dicts `get_events()` already returns; there is no
`Event` dataclass. `optional_number`, `number_field` and `text_field` give each new
field the same fallback a missing key already got, so one malformed value cannot break
a repaint. `after` is displayed, not used to rebuild a missing `saved`: the footer,
KPI and bars must never disagree. The new footer columns are recorded as `v6` below.
`lifetime.py` parses the same JSONL a second time only for lifetime totals. It follows
`headroom savings`: skip lines with invalid timestamps, coerce wrong types to the same
fallback, drop events older than 30 days, and skip events with no saving but a
`new_input` count. A UTF-8 decode failure discards the whole ledger, as in `headroom`,
while the window and footer use the bounded tail and keep #6's lenient fallbacks.

**No autoformatting the renderer.** `app.py` is excluded from ruff lint and format,
and from mypy, in `pyproject.toml`. The original has long lines and an unused
`deque` import; rewriting those would churn the file whose default output is pinned
by the golden frames, and formatting is how behaviour changes sneak in. The #5 role
aliases follow the surrounding style rather than triggering a rewrite. Style debt is
quarantined to one commented exemption rather than spread through edits.

**Supersession, once a decision exists.** Those three rules made the frame frozen,
which was right while packaging was the only job and wrong afterwards: it left the
acknowledged defects in §5 with no way to land, because any fix fails the golden test
by construction. [`tests/fidelity_gate.py`](../tests/fidelity_gate.py) now resolves the
baseline from [`tests/golden/baselines.json`](../tests/golden/baselines.json), and a
change to the drawing is accepted by recording a superseding frame with
`authorized_by` and `date`. Absent that record, the verbatim frame is still the gate
and an unauthorised hex or size change still fails. The promise moves from "this never
changes" to "this only changes by decision".

`authorized_by` is a free-text string, so the gate cannot prove a decision happened — it
only proves one is *claimed*. The control is the diff: `capture_baseline.py` adds a
manifest entry and a new file under `tests/golden/`, and both are visible to a human
reviewer. A frame change whose manifest line cites nothing real is the thing review is
for, not the thing the resolver catches. `rendered_from` is `HEAD` at capture time —
the base commit the edit was made against, not a commit that already contains the new
frame. The pixels come from the working tree; the hash records which baseline the
change supersedes.

Confirmed again in a pty after #11–#13: the root script and the `headroom-charts`
console command, run against the same events file at 100×30 truecolour, emitted
**18,473 bytes each, byte-for-byte equal**, and both exited `0`. The absolute length
depends on how many repaints land before the interrupt, so the assertion worth keeping
is that the two streams are identical to each other, not that either has a fixed size.

## 4. pyproject.toml

`uv_build` backend — no setuptools, no `setup.py`, no duplicated version.

```toml
[project]
name = "headroom-charts"
version = "0.1.0"
requires-python = ">=3.10"
license = "MIT"
dependencies = ["rich>=13.0"]

[project.scripts]
headroom-charts = "headroom_charts.cli:main"
```

`[project.scripts]` is the line that turns the wheel into a command, and the reason
`pipx install` gives you a working `headroom-charts` binary.

## 5. Defects in the original

Found while packaging and left unfixed at the time, because the requirement was that
the packaged command match the script. That reason expired with #10: rendering now has
a decision path, so these stay open as ordinary issues rather than as frozen
behaviour. Defects 3 and 5 were closed by #9; their entries are rewritten below.
Defect 4 stays open. Three further gaps — the
window never said which events it summed, a window sum could fall while the log grew,
and the cost figure carried none of `headroom`'s pricing caveat — were found while
reconciling the screen against `headroom` on 2026-10-28 and are closed by #11, #12
and #13. Defect 6 is closed by #4, which puts `HH:MM` on the axis; its new frame is
recorded as `v5`. A seventh gap — the log carried `before`, `after`, `client` and
`saved_tool_schema` that the screen dropped — is closed by #6 as `v6`. Defects 1 and 2
are closed by #8: the golden change was accepted over a flag, and `v7` records it.

1. **The events table always clipped — fixed by #8.** The footer was allocated 8 rows
   but 5 data rows plus header and separator need 10, so **3 of 5 events were shown** —
   measured at both 24 and 30 rows tall. Footer size is now `rows + 5`; all five are
   reachable.
2. **The x-axis could be pushed off-screen — fixed by #8.** At 24 rows the chart's
   baseline and minute labels were clipped away (`axis drawn = False`), leaving bars
   with no time reference. The chart renderable reads panel height and gives up bar
   rows before its two axis rows. `v7` frames authorise the new default.
3. **Whole-file read and parse every second — fixed by #9.** The original log was read
   top to bottom and every line became a dict once per repaint. Correct, but cost grew
   with file size. #9 reads only the last `TAIL_BYTES = 1 MiB` in binary for the window
   and footer, discards a first-line fragment when the window cuts a line, and skips
   bad JSON. Both gated fixtures fit inside the tail, so their frames are byte-identical
   and no new baseline is due. Lifetime totals now stream the full ledger with constant
   memory and cache the result until the file state or 30-day cutoff changes, so the
   cost of a repaint stays bounded by the new events plus the cached total.
4. **Low savings render as no bar at all.** `int((val / max_val) * 10)` truncates, so
   any event under 5% of the window peak disappears. Issue #9.
5. **Nothing is configurable — fixed by #9.** Path, `MAX_BARS`, `CHART_HEIGHT` and the
   1s interval were module constants and the command took no arguments. #9 adds
   `--file`, `--bars`, `--height` and `--interval` to the installed command and the
   `python -m` entry point; the root shim stays argument-free. Defaults reproduce the
   original frame.
6. **Minute-only labels across an hour — fixed by #4.** A real window crossing
   21:06 to 01:02 rendered as `23 02 08 14 21 55 44` — correct, and unreadable.
   The axis now prints `HH:MM` every second bar; thinning keeps labels from
   overlapping instead of shortening the string. The v5 frames authorise it.
7. **Four log fields were dropped — fixed by #6.** `before`, `after`, `client` and
   `saved_tool_schema` were parsed away by `get_events()`' callers. The footer now
   shows `Client`, `After`, `Ratio` (`saved / before`) and `Schema`. A missing
   `saved` stays missing on every part of the screen. A per-model panel was rejected:
   two models in a real 37-event log is too thin to chart. The v6 frames authorise it.

## 6. Release flow

```
push main → CI: ruff, mypy, pytest (parity), uv build, twine check
tag v*    → CI: smoke-test --once --demo + attach wheel/sdist to the GitHub Release
          → CI: build four PyInstaller binaries and attach them to the same Release
```

GitHub Releases are the only distribution channel. `release.yml` attaches only
`dist/*.whl` and `dist/*.tar.gz`: a generic `dist/*` glob also uploads the one-byte
`dist/.gitignore` that `uv build` creates. Tag `v1.0.0` is the version truth. Homebrew,
AUR and any package index remain out of scope.
