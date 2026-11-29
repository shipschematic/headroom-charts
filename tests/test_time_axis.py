"""Ticket #4: the chart's time axis must be readable across an hour boundary."""

from __future__ import annotations

import datetime
import pathlib
import re

import fidelity_gate
import pytest

from headroom_charts import app

DATA = pathlib.Path(__file__).resolve().parent / "data"


def events_at(*timestamps: str) -> list[dict]:
    return [{"ts": timestamp, "saved": 100} for timestamp in timestamps]


def events_from(count: int) -> list[dict]:
    first = datetime.datetime.fromisoformat("2026-10-27T21:50:00+00:00")
    return events_at(
        *((first + datetime.timedelta(minutes=5 * i)).isoformat() for i in range(count))
    )


def render_bar_window(bars: int, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(app, "MAX_BARS", bars)
    log = tmp_path / "events.jsonl"
    log.write_text(fidelity_gate.event_lines(bars))
    return fidelity_gate.render_text(log)


def label_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if re.search(r"│\s+\d{2}:\d{2}", line)]


def test_labels_carry_the_hour_when_the_window_crosses_it() -> None:
    chart = app.make_vertical_chart(
        events_at(
            "2026-10-27T21:50:00+00:00",
            "2026-10-27T21:55:00+00:00",
            "2026-10-27T22:00:00+00:00",
            "2026-10-27T22:05:00+00:00",
        )
    )

    labels = chart.plain.splitlines()[-1]

    assert "21:50" in labels
    assert "22:00" in labels


@pytest.mark.parametrize("bars", [1, 2, 3, 15, 16, 20, 25, 40])
def test_labels_never_overlap_or_widen_the_grid_at_any_bar_count(bars: int) -> None:
    lines = app.make_vertical_chart(events_from(bars)).plain.splitlines()

    assert len(lines) == app.CHART_HEIGHT + 2
    labels = lines[-1]
    # A five-column label on the final three-column slot overhangs by two columns;
    # it never pushes the row wider than that, whatever the window size.
    assert len(labels) <= len(lines[-2]) + 2, "labels must stay within the baseline grid"
    spans = list(re.finditer(r"\d{2}:\d{2}", labels))
    assert spans
    for left, right in zip(spans, spans[1:], strict=False):
        assert right.start() > left.end(), f"labels touch in {labels!r}"


@pytest.mark.parametrize("bars", [1, 2, 15, 20, 25, 28])
def test_labels_stay_on_one_line_in_a_100_column_frame(
    bars: int, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Past 28 bars the y-axis gutter pushes the whole plot past 100 columns; issue #8."""
    text = render_bar_window(bars, tmp_path, monkeypatch)

    lines = label_lines(text)
    assert len(lines) == 1
    assert lines[0].endswith("│")


@pytest.mark.parametrize("bars", [29, 30, 39, 40, 60, 100])
def test_labels_stay_in_frame_for_wide_windows(
    bars: int, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wide windows must thin slots, not wrap the plot or drop the hour axis."""
    text = render_bar_window(bars, tmp_path, monkeypatch)

    assert max(len(line) for line in text.splitlines()) <= 100
    lines = label_lines(text)
    assert len(lines) == 1
    assert lines[0].endswith("│")
    labels = re.findall(r"\d{2}:\d{2}", lines[0])
    assert labels[0][:2] != labels[-1][:2]
    if bars > app.MAX_PLOT_EVENTS:
        assert f"last {app.MAX_PLOT_EVENTS} of {bars}" in text


def test_the_rendered_fixture_frame_places_labels_in_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """The 25-event fixture's last 20 run 20:35 to 22:48 UTC, across two hours."""
    monkeypatch.setattr(app, "MAX_BARS", 20)

    text = fidelity_gate.render_text(DATA / "events_long.jsonl")

    label_lines = [line for line in text.splitlines() if re.match(r"│\s+\d{2}:\d{2}", line)]
    assert len(label_lines) == 1
    labels = re.findall(r"\d{2}:\d{2}", label_lines[0])
    assert labels[0] == "20:35"
    assert labels[-1] == "22:41"
    assert any(label.startswith("21:") for label in labels)


def test_the_frame_change_is_authorised_by_ticket_four() -> None:
    """Later supersessions may move the gate; this decision stays in the record."""
    v5 = [
        entry
        for entry in fidelity_gate.load_manifest()["baselines"]
        if entry["file"].endswith(".v5.txt")
    ]

    assert len(v5) == 2
    assert all(entry["authorized_by"] == "#4" for entry in v5)
