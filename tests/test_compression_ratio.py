"""Ticket #6: the footer says how much of each prompt was cut.

Expected ratios are hand-picked from the event values in each fixture, not
recomputed from the app's own arithmetic.
"""

from __future__ import annotations

import json
import pathlib

import fidelity_gate


def event(
    minute: int,
    before: int,
    saved: int,
    after: int | None = None,
    client: str = "opencode",
    schema: int = 0,
) -> str:
    return json.dumps(
        {
            "v": 2,
            "ts": f"2026-10-28T09:{minute:02d}:00+00:00",
            "before": before,
            "after": before - saved if after is None else after,
            "saved": saved,
            "cost_usd": 0.001,
            "model": "beam",
            "client": client,
            "source": "proxy",
            "pid": 100,
            "saved_tool_schema": schema,
        }
    )


def write_log(tmp_path: pathlib.Path, *lines: str) -> pathlib.Path:
    log = tmp_path / "events.jsonl"
    log.write_text("\n".join(lines) + "\n")
    return log


def test_footer_shows_saved_over_before_for_each_event(tmp_path: pathlib.Path) -> None:
    # `after` is deliberately inconsistent in the second event: the ratio must use
    # `before`, not the post-compression count or the saved/after remainder.
    log = write_log(
        tmp_path,
        event(0, 10000, 2500),
        event(1, 8000, 200, after=9000),
    )

    frame = fidelity_gate.render_text(log)

    assert "25.0%" in frame
    assert "2.5%" in frame
    assert "7,500" in frame, "the first event's `after` is shown"
    assert "9,000" in frame, "the second event's `after` is shown even when inconsistent"


def test_client_and_schema_saving_are_visible_per_event(tmp_path: pathlib.Path) -> None:
    log = write_log(tmp_path, event(0, 10000, 2500, client="claude-code", schema=1200))

    frame = fidelity_gate.render_text(log)

    assert "claude-code" in frame
    assert "1,200" in frame


def test_missing_or_malformed_fields_do_not_break_the_frame(tmp_path: pathlib.Path) -> None:
    log = write_log(
        tmp_path,
        '{"ts":"2026-10-28T09:00:00+00:00","saved":1000}',
        '{"ts":"2026-10-28T09:01:00+00:00","before":"oops","saved":1000,'
        '"client":17,"saved_tool_schema":"n/a"}',
        '{"ts":"2026-10-28T09:02:00+00:00","before":10000,"after":8000}',
        '{"ts":"2026-10-28T09:03:00+00:00","before":10000,"after":8000,'
        '"saved":"oops"}',
    )

    frame = fidelity_gate.render_text(log)

    # The footer shows only the last three events; #8 already clips older rows.
    assert frame.count("—") == 3, "no ratio without a usable `before` and `saved`"
    assert "unknown" in frame, "a malformed client falls back like a missing one"
    assert "20.0%" not in frame, "`before - after` must not invent a saved figure"
    footer = frame.split("Latest Events", 1)[1]
    assert "2,000" not in footer, "the footer must agree with the KPI and bars"


def test_the_frame_change_is_authorised_by_ticket_six() -> None:
    """Later supersessions may move the gate; this decision stays in the record."""
    v6 = [
        entry
        for entry in fidelity_gate.load_manifest()["baselines"]
        if entry["file"].endswith(".v6.txt")
    ]

    assert len(v6) == 2
    assert all(entry["authorized_by"] == "#6" for entry in v6)
