# headroom-charts — Behaviour Specification

Status: v1, describing shipped behaviour · Last updated: 2026-10-28

**Source of truth is the code, not this document.** [`src/headroom_charts/app.py`](../src/headroom_charts/app.py)
began as a verbatim copy of `headroom-charts.py`. Issue #5 authorises four colour
role aliases there; the default `dark` frame still matches the authorised baseline
byte-for-byte. This file describes what the code does so a packaging change can be
checked against it. It is not a wish list.

## 1. Purpose

Watch a context-compression proxy's token savings while it runs, in one terminal
screen, without `tail -f` and reading raw JSON. A viewer only — it never writes the
events file.

## 2. Data contract

`~/.headroom/savings_events.jsonl` — append-only JSON Lines, one event per line,
schema version `v: 2`. A real line:

```json
{"v":2,"ts":"2026-10-27T21:06:59.766090+00:00","before":65046,"after":62184,
 "saved":2862,"cost_usd":0.008586,"model":"beam","client":"opencode",
 "source":"proxy","pid":27451,"saved_tool_schema":0}
```

| Field | Type | Consumed by the dashboard | Notes |
|---|---|---|---|
| `v` | int | no | always `2` in observed data |
| `ts` | string | **yes** | ISO-8601 with offset; sliced as `[11:16]` for `HH:MM` and `[:19]` for the table |
| `before` | int | **yes** | denominator of the footer `Ratio` (#6) |
| `after` | int | **yes** | footer `After` column (#6) |
| `saved` | int | **yes** | bar height, token KPI, numerator of `Ratio` |
| `cost_usd` | float | **yes** | cost KPI |
| `model` | string | **yes** | table column |
| `client` | string | **yes** | footer column (#6) |
| `saved_tool_schema` | int | **yes** | footer `Schema` column, so a nonzero value is visible even though it still sits inside `saved` in the KPI and bars (#6) |
| `source`, `pid` | — | no | present in the log, not displayed |

Tolerated input:

- File absent → `get_events()` returns `[]` and the chart prints `Waiting for data...`.
- Malformed line → `json.JSONDecodeError` is caught and the line skipped. Lines are
  split on `\n` only, so Unicode separators inside a JSON string stay in that event.
  Valid JSON that is not an object is skipped too; every consumer expects a dict.
- Missing field → `.get()` default of `0`, `0.0` or `"unknown"`. For `saved`, `before`,
  `after`, `client` and `saved_tool_schema`, a wrong type falls back the same way (#6),
  so a bad `before` or `client` cannot break a repaint. `Ratio` shows `—` when `before` or `saved` is not usable; a missing
  `saved` is never rebuilt from `before - after`, so the footer cannot claim a saving
  the KPI and bars omit.
- Only the last `TAIL_BYTES = 1 MiB` is read per repaint for the window. When the
  window starts mid-line, that first fragment is discarded. The last `MAX_BARS = 20`
  events are plotted and summed as the window; the rest of the tail supplies window
  provenance. #9 replaced the original whole-file read with this bounded tail; both
  gated fixtures fit inside it, so their frames are unchanged.
- The `lifetime` anchor is separate. It streams the full JSONL ledger with constant
  memory and applies `headroom savings` event rules: valid timestamp, 30-day
  retention, non-negative `saved`/`before`/`cost`, no call for denominator-only rows.
  Falsy token fields such as `new_input: ""` count as present zero values, as in
  `headroom`. Unlike the repaint path, a UTF-8 decode failure discards the whole
  lifetime ledger, and universal newlines split records, both matching `headroom`.
  Totals are cached by file state and clock, and stay valid only until the oldest
  retained event leaves the 30-day window. This makes the lifetime KPI match
  `headroom savings` on logs larger than the tail.

## 3. Interface

Four zones in a `rich` `Layout`, repainted once per interval on the alternate screen
(`Live(screen=True, refresh_per_second=1 / INTERVAL)`). `INTERVAL` is one second by
default and set with `--interval`.

| Zone | Rows | Contents |
|---|---|---|
| header | 3 | `HEADROOM COMPRESSION DASHBOARD`, ivory-on-maroon, RUST border |
| kpi | 5 | window `Tokens Saved` · `Cost Avoided` · `Compressions`, each with a `lifetime` anchor, under a panel title caveating the cost |
| chart | ratio 1 | `Live Tokens Saved Per Call`, HARVEST border, bars over an axis |
| footer | `5 + rows drawn` (10 for a full table) | `Latest Events` table, last 5 as `Time │ Client │ Model │ Saved │ After │ Ratio │ Schema`, newest first; #8 sizes the zone to fit every row |

Chart, exactly as implemented:

- Up to `MAX_BARS` events, oldest on the left (20 by default).
- Up to `CHART_HEIGHT` bar rows, scaled by the largest `saved` in the window (`or 1`
  so a zero window cannot divide by zero). A short panel shrinks the bars first; #8
  keeps the two axis rows rather than cropping them.
- Bar height is `int((val / max_val) * CHART_HEIGHT)` — truncated, so a low-but-nonzero value
  can render as no bar.
- A filled cell is `██ ` at the default three-column slot. Narrower frames thin slots
  to `█ ` and `█`; an empty slot is the same width in spaces. #4 added thinning so
  labels never wrap at any `--bars` value.
- Y-axis gutter is `{value:>6} ┤ `; baseline is `       └` + one `─` per bar slot.
- X labels are `HH:MM`, on every `ceil(6 / slot_width)` bars — every second bar at
  the default three-column slot. Five columns of label fit in the six columns spanned
  by two default slots, so labels do not overlap; a label on the final bar can overhang
  the baseline by two columns. #4 replaced the original minute-only labels, which
  looked like noise once a window crossed an hour; the title still names the day at
  each end when the window crosses midnight.
- The chart title carries **window provenance** — `last 20 of 25 · 20:35-22:48` when
  the log is longer than the window, `6 events · 09:00-09:05` when it is not, and
  `no events yet` with no log. Added by #11; it is the only place a reader learns
  which events the numbers cover. When the window straddles midnight each end also
  carries its day (`10-27 23:05-10-28 00:40`): a bare `23:05-00:40` cannot be read as
  95 minutes rather than 25 hours, and the dashboard runs unattended overnight.

Each KPI is two numbers. The top line is the **window** sum — `saved`, `cost_usd` and
event count over the same ≤20 events the chart plots. Under it sits a `lifetime`
anchor summed over the whole log. The original's `(Recent)` label is gone because the
scope is now spelled out on both lines. The anchor exists for a specific failure of the
window sum: when a large event rolls off the left edge, every top-line figure *falls*
while the log has only grown, which reads as data loss unless something on screen
moves the other way.

The KPI panel title carries `cost figures are list-price ceilings · real saving likely
lower` (#13). `headroom` prints the same warning under its own cost summary — some
events predate cache-aware pricing or report no cache breakdown — and before this the
dashboard showed the derived dollar figure with none of that hedging. It is a label,
not a recalculation: §5 still keeps cost estimation out of scope, and the printed sum
is exactly the stored `cost_usd` values.

The footer's `Ratio` is `saved / before`, shown to one decimal as a percentage on
each event row the footer renders (#6) — all five since #8 unclipped the table.
It answers the question the bars cannot — what
fraction of a prompt was cut — without a per-model panel: current data has too few
models to chart that honestly. `After` is the post-compression count next to `Saved`,
so the two token counts the ratio relates are both on screen. `Schema` is
`saved_tool_schema`, so a nonzero schema saving is visible as its own number; the
KPI and bars still use the stored `saved` value as before. No aggregate ratio KPI was
added; the per-event column is the whole change. A missing or malformed `before`,
`saved` or `client` falls back like the older fields: the ratio becomes `—` and the
client becomes `unknown` rather than losing the row.

### Reconciling with `headroom`'s own summary

`headroom` prints lifetime totals; the top KPI line prints the window. On a real
37-event log the two read as:

```
headroom     saved 112,580 / 1,062,752 tokens   $0.3377   37 calls
dashboard    saved  74,514  (window)            $0.2235   20 compressions (window)
             saved 112,580  (lifetime)          $0.3377   37 (lifetime)
```

The lifetime line is now the same figure `headroom` prints, so the two screens
reconcile without a spreadsheet. The window line omits the 17 oldest events, worth
38,066 tokens and $0.1142. `headroom` divides by total prompt tokens, so its 10.6%
is a lifetime ratio; #6 puts `saved / before` on each footer row instead, which is
the same calculation at event scope. No lifetime or per-model ratio is shown: there
is no aggregate denominator KPI to reconcile against.

Palette — 24-bit hex, from the original HTML mockup:

| Name | Hex | Used for |
|---|---|---|
| `HARVEST` | `#BB9457` | bars, KPI numerals, chart border |
| `ESPRESSO` | `#432818` | panel `style` |
| `RUST` | `#99582A` | borders, axes, table columns |
| `MAROON` | `#6F1D1B` | header background, model column |
| `IVORY` | `#EFE3D2` | text and labels |

`rich` maps these onto whatever colour system the terminal reports; verified to draw
on `TERM=dumb`, `vt100` and `xterm-256color`.

On a light backdrop, `--theme light` applies a second palette from `theme.py`. The
panel `style` values above paint **foregrounds** (the spaces in panel borders), not
background fills, so the ivories have nothing behind them on a white terminal; a
rendered frame confirmed they were unreadable. The light variant therefore darkens
the foreground roles to `#432818`, uses `#7A5410` for the accent, and puts dark text
on an ivory header. The default palette and every authorised frame are unchanged;
issue #5 records the decision, with before and after renders in `docs/evidence/`.
Four role aliases (`TEXT_FG`, `HEADER_FG`, `HEADER_BG`, `MODEL_FG`) let the header
background and the model column differ; their default values repeat the original
hexes above.

## 4. Invocation

```
headroom-charts [--theme dark|light] [--file PATH] [--bars N] [--height N] [--interval SECS]
```

The installed command and `python -m headroom_charts` accept all five flags; the root
`headroom-charts.py` shim stays argument-free like the original script. Defaults are
`dark`, `~/.headroom/savings_events.jsonl`, `20`, `10` and `1.0`; `~` in `--file` is
expanded when the setting is applied. Sizes must be positive integers; the interval
must be a positive finite number. Exits
`0`, including on `Ctrl-C`, which the loop catches and passes.

## 5. Non-goals

- **Any change to rendering, layout sizes, geometry or palette without a recorded
  decision.** Packaging was a distribution change, not a redesign, and the verbatim
  frame stays attributable as the baseline. A deliberate change is now landable — see §6.
- Reading any file other than the one named by `--file`.
- Writing, rotating or backfilling the events log.
- Cost estimation — `cost_usd` is displayed as given.
- Network access, telemetry, config files, mouse input, panes, history zoom.

## 6. Fidelity acceptance

The gate for every change to what the dashboard draws:

1. `python headroom-charts.py` and the installed `headroom-charts` command emit
   **identical bytes** for the same terminal size and the same events file.
2. Both exit `0` on `Ctrl-C`.
3. A rendered frame at 100×30 against each gated events log equals the **authorised
   baseline** named in [`tests/golden/baselines.json`](../tests/golden/baselines.json).
   Two logs are gated: the 6-event one, and a 25-event one whose window is full — a
   log shorter than the window draws identically at any `MAX_BARS` at or above its
   length, so the short frame alone cannot see a window change. The `verbatim` entries
   were captured from the original script at `778c6ab`; the authorised frame advances
   by decision — `v2` from #11, `v3` from #12, `v4` from #13, `v5` from #4, `v6`
   from #6, `v7` from #8 — and every superseded frame stays in the repo.
4. Changing a constant in §3 — a hex, `MAX_BARS`, `CHART_HEIGHT`, a zone size — fails
   that golden test, because no decision authorises it.
5. A change a human has accepted lands by **supersession**: run
   `uv run python tests/capture_baseline.py "#<issue>"`, which renders the current
   frame for each gated log, writes it as `frame_<...>.vN.txt`, and records
   `authorized_by` and `date`. The superseded frame stays in the repo, so the verbatim
   behaviour remains attributable.

The light variant from #5 is additive: no authorised frame changes, so no superseding
baseline is due for it. Its decision and visual evidence live in `docs/evidence/`.
#9 likewise leaves both gated frames byte-identical: defaults, gated fixtures inside
the tail and parity constants are unchanged, so no new baseline is due.

An entry that supersedes the verbatim baseline without naming a decision is rejected
by the gate rather than trusted, and a change with no new baseline still fails rule 4.
The gate itself is [`tests/fidelity_gate.py`](../tests/fidelity_gate.py); it exists
because rules 3–4 as first written made the known defects in §5 of
docs/ARCHITECTURE.md permanently unlandable.

Known defects in the original are tracked separately; see docs/ARCHITECTURE.md §5.
