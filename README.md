# headroom-charts

Live terminal dashboard for [Headroom](https://github.com/shipblueprint/headroom)
context-compression savings.

Reads `~/.headroom/savings_events.jsonl` by default and redraws once a second: tokens
saved, cost avoided, a bar chart per compression, and the latest events.

## Run it

From GitHub, no install step:

```bash
uvx --from git+https://github.com/shipblueprint/headroom-charts headroom-charts
```

Or install it once and get a real binary on your `PATH`:

```bash
uv tool install --from git+https://github.com/shipblueprint/headroom-charts headroom-charts
headroom-charts
```

Once it is on PyPI, `uvx headroom-charts` works too — it is not published yet.
Requires Python 3.10+.

Takes over the alternate screen, like `htop`. Ctrl-C restores your terminal.

On a white or grey terminal theme, use `--theme light`:

```bash
headroom-charts --theme light
```

The default `dark` palette is unchanged and still the right choice for dark terminal
themes. `theme.py` explains why the light variant darkens the foregrounds instead of
painting dark panels.

## Options

All four settings are optional; defaults keep the original palette and window sizes,
with #8's fitted footer and axis.

```bash
headroom-charts --file /tmp/events.jsonl --bars 12 --height 8 --interval 0.5
```

| Flag | Default | Effect |
|---|---|---|
| `--file PATH` | `~/.headroom/savings_events.jsonl` | events log to read (`~` is expanded) |
| `--bars N` | `20` | events in the plotted window |
| `--height N` | `10` | chart rows |
| `--interval SECS` | `1.0` | seconds between repaints |

Each repaint reads only the last 1 MiB of the chosen log. A partial line at the
window's left edge is discarded. The root `headroom-charts.py` shim stays argument-free.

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

Three KPIs and a chart. Each KPI carries **two scopes**, because the chart plots only a
rolling window and that difference is otherwise invisible:

```
╭─ HEADROOM COMPRESSION DASHBOARD ─────────────────────────────────╮
╭─ 74,514          │ $0.2235          │ 20                         │
│  Tokens Saved    │ Cost Avoided     │ Compressions               │
│  (window)        │ (window)         │ (window)                   │
│  lifetime 112,580│ lifetime $0.3377 │ lifetime 37                │
╭─ Live Tokens Saved Per Call  last 20 of 37 · 10-27 23:02-10-28 01:27 ─╮
╭─ Latest Events ───────────────────────────────────────────────────────╮
```

The **big number is the window** — the last 20 events, which is what the bars plot. When
a large event rolls off the left edge, it can fall while the log only grew. The
`lifetime` line under it sums the bounded tail read on the last repaint (1 MiB by
default), which reconciles with `headroom`'s own summary for logs inside that window.
The chart title states which events are in the window; a
window crossing midnight names the day on each end. Chart labels show `HH:MM` every
second bar, so an hour change stays readable.

The footer adds `Client`, `After`, `Ratio` and `Schema` to `Time │ Model │ Saved`.
`Ratio` is `saved / before` per event — the share of a prompt actually cut — so no
per-model panel is needed. `After` sits beside `Saved`; a missing `saved` is never
rebuilt from the two token counts. `Schema` keeps a nonzero `saved_tool_schema`
visible, though the KPI and bars still report the stored `saved` as before. A missing
or malformed field falls back to `—` (ratio) or `unknown` (client) rather than
dropping the row.

The footer holds the **five most recent events**; older ones stay in the chart window
(up to `--bars`). Its height follows the rows it draws, so no footer row is clipped. On
a short terminal the chart gives up bar rows before the baseline and `HH:MM` labels;
both survive a 24-row terminal. Issue #8 changed the default frame, superseded as
`v7` in `tests/golden/baselines.json`.

Cost figures are **list-price ceilings**, mirroring `headroom`'s caveat: some events are
priced at flat list price, so the real saving is likely lower.

## Data

Reads `ts`, `model`, `saved`, `cost_usd`, `before`, `after`, `client` and
`saved_tool_schema` from each line of `~/.headroom/savings_events.jsonl`. Bad lines
are skipped. A bad value in `saved`, `before`, `after`, `client` or `saved_tool_schema`
falls back like a missing one.

## Development

```bash
uv run ruff check .          # app.py is deliberately exempt, see docs/ARCHITECTURE.md
uv run mypy src
uv run pytest -q
```

`src/headroom_charts/app.py` began as a verbatim copy of the original single-file
script. Issue #5 added four theme role aliases; the default `dark` render is still
guarded by a byte-level golden test. Changing the authorised frame requires a recorded
supersession — see SPEC §6.

Design and parity policy: [`docs/SPEC.md`](docs/SPEC.md),
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

Publishing needs a human; see [`docs/RELEASING.md`](docs/RELEASING.md).

## License

MIT
