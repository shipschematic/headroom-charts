import json
import os
from collections import deque
from headroom_charts.demo import demo_events
from headroom_charts.keyboard import QuitKey
from headroom_charts.lifetime import lifetime_totals, totals_from_events
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich.align import Align
from rich import box

# --- Brand Colors from your HTML ---
HARVEST = "#BB9457"
ESPRESSO = "#432818"
RUST = "#99582A"
MAROON = "#6F1D1B"
IVORY = "#EFE3D2"

# Roles that a theme may colour independently. The defaults repeat the palette
# above, so the original frame is byte-for-byte unchanged.
TEXT_FG = IVORY
HEADER_FG = IVORY
HEADER_BG = MAROON
MODEL_FG = MAROON

SAVINGS_FILE = os.path.expanduser("~/.headroom/savings_events.jsonl")
MAX_BARS = 20 # How many recent events to show in the chart
# A 100-column frame gives each panel 96 columns. Nine are the y-axis gutter, so
# one-column slots show at most 87 events. Cap the window there too, or the title
# and KPI count events the chart cannot draw (#4).
MAX_PLOT_EVENTS = 87
CHART_HEIGHT = 10 # Height of the vertical bars
AXIS_ROWS = 2 # Baseline plus HH:MM labels
FOOTER_ROWS = 5 # Most recent events in the table
FOOTER_CHROME_ROWS = 5 # Panel edge, blank edge row, header, separator, panel edge
INTERVAL = 1.0 # Seconds between repaints
TAIL_BYTES = 1024 * 1024 # Bounded tail: one MiB of the log, not the whole file

# --demo swaps the file for bundled events. None keeps the viewer reading the log.
_DEMO_EVENTS = None
# Tests freeze this clock so old gated fixtures keep their lifetime anchor.
LIFETIME_NOW = None

def use_demo_events():
    """Draw the bundled sample instead of the log, with no file access."""
    global _DEMO_EVENTS
    _DEMO_EVENTS = demo_events()

def configure(path=None, bars=None, height=None, interval=None):
    # Settings land on the renderer module, like the theme roles do, so every entry
    # point keeps sharing one drawing path and the default frame stays byte-identical.
    global SAVINGS_FILE, MAX_BARS, CHART_HEIGHT, INTERVAL
    if path is not None:
        SAVINGS_FILE = os.path.expanduser(path)
    if bars is not None:
        MAX_BARS = bars
    if height is not None:
        CHART_HEIGHT = height
    if interval is not None:
        INTERVAL = interval

def get_events(path=None):
    # Read the last TAIL_BYTES only: the log grows without bound, but a repaint needs
    # neither its head nor a whole-file read. The caller takes the last MAX_BARS for the
    # window and keeps the rest of the tail for the lifetime anchor.
    if _DEMO_EVENTS is not None:
        return [dict(event) for event in _DEMO_EVENTS]
    source = SAVINGS_FILE if path is None else path
    events = []
    if not os.path.exists(source):
        return events
    with open(source, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        start = max(0, size - TAIL_BYTES)
        f.seek(start)
        raw = f.read()
        first_line_complete = True
        if start:
            f.seek(start - 1)
            first_line_complete = f.read(1) == b"\n"
    # Split on the newline byte only. str.splitlines() also splits on U+0085 and
    # U+2028, which can occur inside a JSON string and would drop a valid event.
    lines = raw.split(b"\n")
    # A window starting mid-line holds a fragment, not an event. Only drop the first
    # line when the byte before the window proves it is a fragment.
    if start and not first_line_complete:
        lines = lines[1:]
    for line in lines:
        try:
            event = json.loads(line.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events

def optional_number(event, key):
    # A missing field or one of the wrong type is no value at all. One bad value
    # must not break a repaint, and must not be mistaken for a real saving.
    value = event.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value

def number_field(event, key, default=0):
    value = optional_number(event, key)
    return default if value is None else value

def text_field(event, key, default="unknown"):
    value = event.get(key, default)
    return value if isinstance(value, str) and value else default

def compression_ratio(event):
    before = optional_number(event, "before")
    saved = optional_number(event, "saved")
    if before is None or before <= 0 or saved is None:
        return None
    return saved / before

def window_note(events, total):
    if not events:
        return "no events yet"
    first_ts = events[0].get("ts", "")
    last_ts = events[-1].get("ts", "")
    first, last = first_ts[11:16], last_ts[11:16]
    # A window that runs past midnight reads "23:05-00:40": 95 minutes or 24h95m, and
    # the bare clock cannot tell you which. Naming each end's day settles it.
    if first_ts[:10] != last_ts[:10]:
        first, last = f"{first_ts[5:10]} {first}", f"{last_ts[5:10]} {last}"
    span = f" · {first}-{last}" if first and last else ""
    if total > len(events):
        return f"last {len(events)} of {total}{span}"
    return f"{total} events{span}"

def make_vertical_chart(events, bar_rows=None, max_width=None):
    if not events:
        return Text("Waiting for data...", style=TEXT_FG)

    bar_rows = CHART_HEIGHT if bar_rows is None else bar_rows
    max_val = max(number_field(e, "saved") for e in events) or 1
    chart = Text()

    # The y-axis label takes nine columns, one more than the baseline gutter. At a
    # narrow frame, thin the bar slots before dropping events: the axis stays visible.
    # A window wider than even one-column slots keeps its most recent events.
    bar_width = 3
    if max_width is not None:
        plot_width = max(1, max_width - 9)
        if len(events) * bar_width > plot_width:
            for candidate in (2, 1):
                if len(events) * candidate <= plot_width:
                    bar_width = candidate
                    break
            else:
                bar_width = 1
                events = events[-(plot_width // bar_width):]

    # Draw top-down
    for r in range(bar_rows, 0, -1):
        # Y-Axis label
        y_val = int((r / bar_rows) * max_val)
        chart.append(f"{y_val:>6} ┤ ", style=RUST)
        
        for e in events:
            val = number_field(e, "saved")
            bar_h = int((val / max_val) * bar_rows)
            
            if bar_h >= r:
                # Filled part of the bar. The original three-column slot draws
                # two blocks and a gap; thinned slots keep the same trailing gap.
                filled = "█" * max(1, bar_width - 1) + (" " if bar_width > 1 else "")
                chart.append(filled, style=HARVEST)
            else:
                # Empty space
                chart.append(" " * bar_width, style=ESPRESSO)
        chart.append("\n")

    # X-Axis baseline
    chart.append("       └" + "─" * (len(events) * bar_width) + "\n", style=RUST)

    # X-Axis labels (Time). HH:MM needs five columns; the gap between labels is
    # always at least one column. Thinning never shortens the string to minutes.
    chart.append("        ", style=RUST)
    label_width = 5
    label_every = max(1, (label_width + 1 + bar_width - 1) // bar_width)
    label_indices = []
    for i in range(0, len(events), label_every):
        # A final label that would overhang the baseline by more than two columns
        # is dropped rather than widening the frame.
        if i * bar_width + label_width > len(events) * bar_width + 2:
            break
        label_indices.append(i)
    cursor = 0
    for i in label_indices:
        start = i * bar_width
        ts = events[i].get("ts", "")[11:16] # Extract HH:MM
        chart.append(" " * (start - cursor))
        chart.append(f"{ts:<{label_width}}", style=TEXT_FG)
        cursor = start + label_width
    chart.append(" " * max(0, len(events) * bar_width - cursor))

    return chart

class AdaptiveChart:
    """Chart that gives up bar rows before it gives up the time axis."""

    def __init__(self, events):
        self.events = events

    def __rich_console__(self, console, options):
        # Align clears height, so this renderable goes straight into the panel.
        # The axis rows are always kept; bar rows give way to a short panel.
        if options.height is None:
            bar_rows = CHART_HEIGHT
        else:
            bar_rows = max(0, min(CHART_HEIGHT, options.height - AXIS_ROWS))
        yield Align.center(
            make_vertical_chart(self.events, bar_rows, max_width=options.max_width),
            vertical="top",
        )

def generate_dashboard():
    all_events = get_events()
    events = all_events[-min(MAX_BARS, MAX_PLOT_EVENTS):]
    footer_events = events[-FOOTER_ROWS:]

    # The footer is as tall as the rows it draws. A fixed size clipped the table
    # whenever the window held five events; the chart takes the remaining space.
    footer_size = len(footer_events) + FOOTER_CHROME_ROWS

    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="kpi", size=5),
        Layout(name="chart", ratio=1),
        Layout(name="footer", size=footer_size)
    )

    total_saved = sum(number_field(e, "saved") for e in events)
    total_cost = sum(e.get("cost_usd", 0.0) for e in events)
    # The window can shrink when a large event rolls off the left edge. Lifetime
    # figures come from the whole ledger, read with headroom's event rules, so
    # they match `headroom savings` instead of the bounded tail used for repaint.
    if _DEMO_EVENTS is not None:
        totals = totals_from_events(_DEMO_EVENTS)
    else:
        totals = lifetime_totals(SAVINGS_FILE, now=LIFETIME_NOW)
    life_saved = totals.tokens_saved
    life_cost = totals.cost_usd
    life_count = totals.calls
    
    # --- 1. Header ---
    header_text = Text(" HEADROOM COMPRESSION DASHBOARD", style=f"bold {HEADER_FG} on {HEADER_BG}")
    layout["header"].update(Panel(Align.center(header_text, vertical="middle"), box=box.ROUNDED, border_style=RUST, style=ESPRESSO))

    # --- 2. KPI Row ---
    kpi_table = Table.grid(expand=True)
    kpi_table.add_column(justify="center")
    kpi_table.add_column(justify="center")
    kpi_table.add_column(justify="center")
    
    kpi_table.add_row(
        f"[bold {HARVEST}]{total_saved:,}[/]\n[dim {TEXT_FG}]Tokens Saved (window)[/]\n[dim {TEXT_FG}]lifetime {life_saved:,}[/]",
        f"[bold {HARVEST}]${total_cost:.4f}[/]\n[dim {TEXT_FG}]Cost Avoided (window)[/]\n[dim {TEXT_FG}]lifetime ${life_cost:.4f}[/]",
        f"[bold {HARVEST}]{len(events)}[/]\n[dim {TEXT_FG}]Compressions (window)[/]\n[dim {TEXT_FG}]lifetime {life_count:,}[/]"
    )
    layout["kpi"].update(Panel(kpi_table, title=f"[dim {TEXT_FG}]cost figures are list-price ceilings · real saving likely lower[/]", box=box.ROUNDED, border_style=RUST, style=ESPRESSO))

    # --- 3. Vertical Chart ---
    chart_panel = Panel(
        AdaptiveChart(events),
        title=f"[bold {TEXT_FG}]Live Tokens Saved Per Call[/] [dim {TEXT_FG}]{window_note(events, life_count)}[/]",
        box=box.ROUNDED,
        border_style=HARVEST,
        style=ESPRESSO
    )
    layout["chart"].update(chart_panel)

    # --- 4. Footer Table ---
    table = Table(expand=True, box=box.SIMPLE, style=ESPRESSO)
    table.add_column("Time", style=RUST)
    table.add_column("Client", style=TEXT_FG)
    table.add_column("Model", style=MODEL_FG)
    table.add_column("Saved", justify="right", style=HARVEST)
    table.add_column("After", justify="right", style=TEXT_FG)
    table.add_column("Ratio", justify="right", style=HARVEST)
    table.add_column("Schema", justify="right", style=TEXT_FG)
    
    # Show last 5 events in table
    for e in reversed(footer_events):
        ts = e.get("ts", "")[:19].replace("T", " ")
        client = text_field(e, "client")
        model = e.get("model", "unknown")
        saved = number_field(e, "saved")
        after = number_field(e, "after")
        ratio = compression_ratio(e)
        schema = number_field(e, "saved_tool_schema")
        ratio_text = "—" if ratio is None else f"{ratio:.1%}"
        table.add_row(ts, client, model, f"{saved:,}", f"{after:,}", ratio_text, f"{schema:,}")

    layout["footer"].update(Panel(
        table, 
        title=f"[bold {TEXT_FG}]Latest Events[/]", 
        box=box.ROUNDED, 
        border_style=RUST, 
        style=ESPRESSO
    ))

    return layout

def render_once(console=None):
    """Draw one frame to stdout without entering the alternate screen.

    Used by ``--once`` so a wheel can be smoke-tested on a machine with no TTY
    and no events log. The rendered layout is the same one `run()` repaints.
    """
    if console is None:
        console = Console()
    console.print(generate_dashboard())

def run():
    # screen=True makes it take over the terminal like htop/Sleev
    # `q` closes it like htop does too; the wait is the one-second tick, so a quit
    # lands immediately instead of on the next repaint. Ctrl-C still works.
    with QuitKey() as keys, Live(
        generate_dashboard(), refresh_per_second=1.0 / INTERVAL, screen=True
    ) as live:
        try:
            while True:
                if keys.wait(INTERVAL):
                    break
                live.update(generate_dashboard())
        except KeyboardInterrupt:
            pass
