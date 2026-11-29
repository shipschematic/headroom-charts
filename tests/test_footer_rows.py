"""Ticket #8: the footer must show every event row it draws."""

from __future__ import annotations

import pathlib
import re

import fidelity_gate


def test_all_five_footer_rows_survive_the_default_frame(tmp_path: pathlib.Path) -> None:
    log = tmp_path / "events.jsonl"
    log.write_text(fidelity_gate.event_lines(5))

    text = fidelity_gate.render_text(log)

    footer = text.split("Latest Events", 1)[1]
    stamps = re.findall(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", footer)
    assert len(stamps) == 5
