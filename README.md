# headroom-charts

Live terminal dashboard for Headroom context-compression savings.

![Headroom Charts dashboard](docs/assets/screenshot.png)

Captured in GNOME Terminal with DejaVu Sans Mono. Use a monospaced font so the
box-drawing bars stay aligned.

Reads `~/.headroom/savings_events.jsonl` by default and repaints once a second: tokens
saved, cost avoided, one bar per compression, and the latest events.

## Run it

Install a tagged GitHub Release wheel. No Python package index is involved:

```bash
uvx --from https://github.com/shipschematic/headroom-charts/releases/download/v1.0.0/headroom_charts-1.0.0-py3-none-any.whl headroom-charts
```

Or install once and get a command on your `PATH`:

```bash
uv tool install --from https://github.com/shipschematic/headroom-charts/releases/download/v1.0.0/headroom_charts-1.0.0-py3-none-any.whl headroom-charts
headroom-charts
```

To follow the latest code on `main` instead of a release:

```bash
uvx --from git+https://github.com/shipschematic/headroom-charts headroom-charts
```

Without Python, download the matching `headroom-charts-*` binary from the GitHub
Release page and run it directly. Python installs require 3.10+.

Takes over the alternate screen, like `htop`. Ctrl-C restores your terminal.

On a white or grey terminal theme, use `--theme light`:

```bash
headroom-charts --theme light
```

The default `dark` palette is unchanged and still the right choice for dark terminal
themes. `theme.py` explains why the light variant darkens the foregrounds instead of
painting dark panels.

## Options

All settings are optional; defaults keep the original palette and window sizes,
with the fitted footer and axis.

```bash
headroom-charts --file /tmp/events.jsonl --bars 12 --height 8 --interval 0.5
headroom-charts --once --demo
```

| Flag | Default | Effect |
|---|---|---|
| `--file PATH` | `~/.headroom/savings_events.jsonl` | events log to read (`~` is expanded) |
| `--bars N` | `20` | events in the plotted window |
| `--height N` | `10` | chart rows |
| `--interval SECS` | `1.0` | seconds between repaints |
| `--once` | off | draw one frame to stdout and exit |
| `--demo` | off | draw bundled sample events instead of the log |

`--once --demo` prints a frame without taking over the terminal or reading the log.
It is what the release smoke test runs. `--demo` takes precedence over `--file`.
Each live repaint reads only the last 1 MiB of the chosen log for the window and footer.
A partial line at the window's left edge is discarded. The lifetime KPI streams the full
log, keeps events from the last 30 days, and matches `headroom savings --json`. The root
`headroom-charts.py` shim stays argument-free.

## Running from a local checkout

`uvx --from <path>` does **not** run your working tree. It builds a wheel from that
directory and runs the copy in uv's cache, so edits to the source stay invisible:

```bash
# wrong for development — serves the last cached build
uvx --from /path/to/headroom-charts headroom-charts

# right: runs the source directly
uv run --directory /path/to/headroom-charts headroom-charts

# or keep using uvx but force a rebuild
uvx --refresh --from /path/to/headroom-charts headroom-charts
```

## What you see

Three KPIs, a bar chart, and the latest events:

```
╭─ HEADROOM COMPRESSION DASHBOARD ─────────────────────────────────╮
╭─ 74,514          │ $0.2235          │ 20                         │
│  Tokens Saved    │ Cost Avoided     │ Compressions               │
│  (window)        │ (window)         │ (window)                   │
│  lifetime 112,580│ lifetime $0.3377 │ lifetime 37                │
╭─ Live Tokens Saved Per Call  last 20 of 37 · 10-27 23:02-10-28 01:27 ─╮
╭─ Latest Events ───────────────────────────────────────────────────────╮
```

Big numbers cover the last 20 events. The `lifetime` line sums the whole log with
`headroom`'s rules: events older than 30 days are excluded, and events with no saving
but a new-input count are not compressions. The frozen `--demo` sample uses its own
event date as the clock, so its lifetime line shows all six sample events. The chart
title states which events are in the window; a window crossing midnight names the day
on each end. Chart labels show `HH:MM` every second bar, so an hour change stays
readable.

The footer holds the five most recent events and adds `Client`, `After`, `Ratio` and
`Schema` to `Time │ Model │ Saved`. `Ratio` is `saved / before` per event. A missing or
malformed field falls back to `—` (ratio) or `unknown` (client) rather than dropping the
row. Cost figures are list-price ceilings, so the real saving is likely lower.

## Data

Reads `ts`, `model`, `saved`, `cost_usd`, `before`, `after`, `client` and
`saved_tool_schema` from each line of `~/.headroom/savings_events.jsonl`. Bad lines
are skipped. A bad value in `saved`, `before`, `after`, `client` or `saved_tool_schema`
falls back like a missing one. The lifetime KPI is stricter: it discards the ledger on
a UTF-8 decode error so its totals match `headroom savings`.

## Development

```bash
uv run ruff check .
uv run mypy src
uv run pytest -q
```

## Docs

- [Behaviour specification](docs/SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)

Publishing needs a human; see [`docs/RELEASING.md`](docs/RELEASING.md).

## License

MIT
