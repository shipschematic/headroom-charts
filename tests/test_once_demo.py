"""Ticket #2: a built wheel can be smoke-tested without a TTY or an events log."""

from __future__ import annotations

import json
import os
import pathlib

import pytest

from headroom_charts import app, cli, theme


@pytest.fixture(autouse=True)
def restore_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each case starts with the original palette, settings and no demo data."""
    for role in theme.ROLES:
        monkeypatch.setattr(app, role, theme.DARK[role])
    monkeypatch.setattr(app, "SAVINGS_FILE", os.path.expanduser("~/.headroom/savings_events.jsonl"))
    monkeypatch.setattr(app, "MAX_BARS", 20)
    monkeypatch.setattr(app, "CHART_HEIGHT", 10)
    monkeypatch.setattr(app, "INTERVAL", 1.0)
    monkeypatch.setattr(app, "_DEMO_EVENTS", None)


def test_once_demo_renders_one_frame_without_entering_live_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "run", lambda: pytest.fail("live run started for --once"))

    cli.main(["--once", "--demo"])

    output = capsys.readouterr().out
    assert "HEADROOM COMPRESSION DASHBOARD" in output
    assert "10:05" in output


def test_demo_events_cross_an_hour_and_do_not_touch_the_log(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    absent = tmp_path / "savings_events.jsonl"
    monkeypatch.setattr(app, "SAVINGS_FILE", str(absent))

    app.use_demo_events()
    events = app.get_events()

    assert len(events) == 6
    assert events[0]["ts"][11:13] == "09"
    assert events[-1]["ts"][11:13] == "10"
    assert not absent.exists()


def test_once_without_demo_reads_the_configured_file(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "run", lambda: pytest.fail("live run started for --once"))
    path = tmp_path / "events.jsonl"
    path.write_text(
        json.dumps(
            {
                "ts": "2026-10-27T09:00:00+00:00",
                "before": 2_000_000,
                "after": 765_433,
                "saved": 1_234_567,
                "cost_usd": 0.1,
                "model": "beam",
                "client": "opencode",
            }
        )
        + "\n"
    )

    cli.main(["--once", "--file", str(path)])

    assert "1,234,567" in capsys.readouterr().out
