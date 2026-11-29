"""Ticket #8: the time axis must survive a short terminal and a tall footer."""

from __future__ import annotations

import pathlib
import re

import fidelity_gate

from headroom_charts import app


def test_chart_keeps_axis_when_bar_rows_are_reduced() -> None:
    events = [{"ts": "2026-10-27T22:55:00+00:00", "saved": 100}]

    lines = app.make_vertical_chart(events, bar_rows=2).plain.splitlines()

    assert len(lines) == 4
    assert "└" in lines[-2]
    assert "22:55" in lines[-1]


def test_axis_and_labels_survive_a_24_row_terminal(tmp_path: pathlib.Path) -> None:
    log = tmp_path / "events.jsonl"
    log.write_text(fidelity_gate.event_lines(5))

    lines = fidelity_gate.render_text(log, height=24).splitlines()

    axis = [i for i, line in enumerate(lines) if "└" in line]
    assert axis, "x-axis baseline is missing in a 24-row frame"
    assert re.search(r"\d{2}:\d{2}", lines[axis[0] + 1]), "minute labels are missing"
