"""Ticket #9: configurable file, window, height and repaint interval at the CLI."""

from __future__ import annotations

import json
import os
import pathlib

import fidelity_gate
import pytest

from headroom_charts import app, cli

DATA = pathlib.Path(__file__).resolve().parent / "data"


@pytest.fixture(autouse=True)
def restore_default_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each flag test starts and ends with the original frame settings."""
    monkeypatch.setattr(app, "SAVINGS_FILE", os.path.expanduser("~/.headroom/savings_events.jsonl"))
    monkeypatch.setattr(app, "MAX_BARS", 20)
    monkeypatch.setattr(app, "CHART_HEIGHT", 10)
    monkeypatch.setattr(app, "INTERVAL", 1.0)
    monkeypatch.setattr(app, "TAIL_BYTES", 1024 * 1024)


def test_cli_applies_all_flags_to_the_renderer(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(cli, "run", lambda: calls.append("run"))

    cli.main(["--file", "/tmp/other.jsonl", "--bars", "7", "--height", "4", "--interval", "0.5"])

    assert calls == ["run"]
    assert app.SAVINGS_FILE == "/tmp/other.jsonl"
    assert app.MAX_BARS == 7
    assert app.CHART_HEIGHT == 4
    assert app.INTERVAL == 0.5


def test_cli_defaults_keep_the_original_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "run", lambda: None)

    cli.main([])

    default = os.path.expanduser("~/.headroom/savings_events.jsonl")
    assert default == app.SAVINGS_FILE
    assert (app.MAX_BARS, app.CHART_HEIGHT, app.INTERVAL) == (20, 10, 1.0)


def test_cli_expands_a_home_relative_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "run", lambda: None)

    cli.main(["--file", "~/synthetic.jsonl"])

    expanded = os.path.expanduser("~/synthetic.jsonl")
    assert expanded == app.SAVINGS_FILE
    assert not app.SAVINGS_FILE.startswith("~")


@pytest.mark.parametrize(
    "flag",
    [
        ["--bars", "0"],
        ["--bars", "-1"],
        ["--height", "0"],
        ["--interval", "0"],
        ["--interval", "-0.5"],
        ["--interval", "nan"],
        ["--interval", "inf"],
    ],
)
def test_cli_rejects_nonpositive_sizes_and_intervals(flag: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(flag)

    assert error.value.code == 2


def test_bars_setting_changes_the_plotted_window() -> None:
    app.configure(bars=8)

    text = fidelity_gate.render_text(DATA / "events_long.jsonl")

    assert "last 8 of 25" in text


def test_height_setting_changes_the_chart_rows() -> None:
    app.configure(height=5)

    text = fidelity_gate.render_text(DATA / "events.jsonl")

    assert sum("┤" in line for line in text.splitlines()) == 5


def test_interval_setting_changes_the_repaint_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []

    class FakeQuitKey:
        def __enter__(self):
            return self

        def __exit__(self, *exc: object) -> bool:
            return False

        def wait(self, seconds: float) -> bool:
            waits.append(seconds)
            return len(waits) == 2

    class FakeLive:
        def __init__(self, renderable, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc: object) -> bool:
            return False

        def update(self, renderable) -> None:
            pass

    monkeypatch.setattr(app, "QuitKey", FakeQuitKey)
    monkeypatch.setattr(app, "Live", FakeLive)
    app.configure(interval=0.25)

    app.run()

    assert waits == [0.25, 0.25]


def log_of_events(path: pathlib.Path, count: int) -> list[str]:
    lines = [
        json.dumps({"ts": f"2026-10-27T09:{i:02d}:00+00:00", "saved": i})
        for i in range(count)
    ]
    path.write_text("\n".join(lines) + "\n")
    return lines


def test_get_events_reads_only_a_bounded_tail(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.jsonl"
    lines = log_of_events(path, 20)
    monkeypatch.setattr(
        app, "TAIL_BYTES", sum(len(line.encode()) + 1 for line in lines[-3:])
    )

    events = app.get_events(str(path))

    assert [event["saved"] for event in events] == [17, 18, 19]


def test_get_events_discards_a_partial_first_line(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.jsonl"
    lines = log_of_events(path, 10)
    line_bytes = [line.encode() + b"\n" for line in lines]
    start = sum(len(line) for line in line_bytes[:7]) + 5
    monkeypatch.setattr(app, "TAIL_BYTES", sum(len(line) for line in line_bytes) - start)

    events = app.get_events(str(path))

    assert [event["saved"] for event in events] == [8, 9]


def test_get_events_skips_bad_lines_and_missing_file(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(
        'not json\n42\n{"ts": "2026-10-27T09:00:00+00:00", "saved": 42}\n'
    )

    assert [event["saved"] for event in app.get_events(str(path))] == [42]
    assert app.get_events(str(tmp_path / "absent.jsonl")) == []


def test_get_events_keeps_unicode_separators_inside_a_json_string(
    tmp_path: pathlib.Path,
) -> None:
    path = tmp_path / "events.jsonl"
    model = "model\u2028name"
    path.write_text(json.dumps({"ts": "2026-10-27T09:00:00+00:00", "model": model}) + "\n")

    events = app.get_events(str(path))

    assert [event["model"] for event in events] == [model]
