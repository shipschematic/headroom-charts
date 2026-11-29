"""Lifetime KPIs must match `headroom savings`, not the bounded render tail."""

from __future__ import annotations

import datetime
import json
import pathlib

import fidelity_gate
import pytest

from headroom_charts import app, lifetime

NOW = "2026-11-29T12:00:00+00:00"
REFERENCE_NOW = datetime.datetime.fromisoformat(NOW)


def write_log(path: pathlib.Path, events: list[dict]) -> None:
    path.write_text("".join(json.dumps(event) + "\n" for event in events))


def test_lifetime_totals_follow_headroom_event_rules(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "events.jsonl"
    write_log(
        path,
        [
            {"ts": NOW, "saved": 1000, "before": 2000, "cost_usd": 0.01},
            {"ts": "2026-11-29T12:01:00+00:00", "saved": -5, "before": -10, "cost_usd": -0.5},
            {"ts": "not-a-time", "saved": 7000, "before": 9000, "cost_usd": 0.07},
            {"ts": "2026-09-01T09:00:00+00:00", "saved": 8000, "before": 9000, "cost_usd": 0.08},
            {"ts": "2026-11-29T12:02:00+00:00", "saved": 0, "before": 500, "new_input": 99},
            {"ts": "2026-11-29T12:03:00+00:00", "saved": 2000, "before": 4000, "cost_usd": 0.02},
        ],
    )

    totals = lifetime.lifetime_totals(str(path), now=REFERENCE_NOW)

    assert totals == lifetime.LifetimeTotals(
        tokens_saved=3000, tokens_before=6000, cost_usd=0.03, calls=3
    )


def test_lifetime_totals_include_events_outside_the_bounded_tail(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "large.jsonl"
    big = {
        "ts": NOW,
        "saved": 1_000_000,
        "before": 2_000_000,
        "cost_usd": 3.0,
        "model": "padded" * 200_000,
    }
    small = [
        {"ts": "2026-11-29T12:01:00+00:00", "saved": 1, "before": 2, "cost_usd": 0.01},
        {"ts": "2026-11-29T12:02:00+00:00", "saved": 1, "before": 2, "cost_usd": 0.01},
        {"ts": "2026-11-29T12:03:00+00:00", "saved": 1, "before": 2, "cost_usd": 0.01},
    ]
    write_log(path, [big, *small])
    monkeypatch.setattr(app, "TAIL_BYTES", 4096)

    assert [event["saved"] for event in app.get_events(str(path))] == [1, 1, 1]
    assert lifetime.lifetime_totals(str(path), now=REFERENCE_NOW).tokens_saved == 1_000_003


def test_dashboard_lifetime_kpi_uses_the_full_ledger(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "kpi.jsonl"
    big = {
        "ts": NOW,
        "saved": 500_000,
        "before": 1_000_000,
        "cost_usd": 1.5,
        "model": "padded" * 200_000,
    }
    small = {"ts": "2026-11-29T12:01:00+00:00", "saved": 7, "before": 9, "cost_usd": 0.02}
    write_log(path, [big, small])
    monkeypatch.setattr(app, "TAIL_BYTES", 4096)
    monkeypatch.setattr(app, "SAVINGS_FILE", str(path))

    text = fidelity_gate.render_text(path)

    assert "lifetime 500,007" in text
    assert "lifetime 7" not in text


def test_missing_log_has_zero_lifetime_totals(tmp_path: pathlib.Path) -> None:
    assert lifetime.lifetime_totals(str(tmp_path / "absent.jsonl")) == lifetime.LifetimeTotals()


def test_reference_clock_drops_events_that_leave_retention(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "clock.jsonl"
    write_log(
        path,
        [
            {"ts": "2026-09-01T09:00:00+00:00", "saved": 8000, "before": 9000, "cost_usd": 0.08},
            {"ts": NOW, "saved": 1000, "before": 2000, "cost_usd": 0.01},
        ],
    )

    recent = lifetime.lifetime_totals(str(path), now=REFERENCE_NOW)
    later = lifetime.lifetime_totals(
        str(path), now=datetime.datetime(2027, 1, 15, tzinfo=datetime.timezone.utc)
    )

    assert recent.tokens_saved == 1000
    assert later.tokens_saved == 0


def test_invalid_utf8_ledger_is_ignored_like_headroom(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "bad-utf8.jsonl"
    path.write_bytes(f'{{"ts": "{NOW}", "saved": 1000}}\n'.encode() + b"\xff\n")

    assert lifetime.lifetime_totals(str(path), now=REFERENCE_NOW) == lifetime.LifetimeTotals()


def test_string_tokens_are_coerced_like_headroom(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "strings.jsonl"
    write_log(
        path,
        [{"ts": NOW, "saved": "1000", "before": "2000", "cost_usd": "0.01", "new_input": "50"}],
    )

    assert lifetime.lifetime_totals(str(path), now=REFERENCE_NOW) == lifetime.LifetimeTotals(
        tokens_saved=1000, tokens_before=2000, cost_usd=0.01, calls=1
    )


def test_empty_new_input_is_a_present_denominator(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "empty-new-input.jsonl"
    write_log(
        path,
        [
            {"ts": NOW, "saved": 0, "before": 500, "new_input": "", "cost_usd": 0.01},
            {"ts": "2026-11-29T12:01:00+00:00", "saved": 100, "before": 200, "cost_usd": 0.02},
        ],
    )

    assert lifetime.lifetime_totals(str(path), now=REFERENCE_NOW) == lifetime.LifetimeTotals(
        tokens_saved=100, tokens_before=200, cost_usd=0.02, calls=1
    )


def test_cache_respects_a_different_explicit_clock(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "cache-clock.jsonl"
    edge = REFERENCE_NOW - datetime.timedelta(days=29)
    write_log(path, [{"ts": edge.isoformat(), "saved": 100, "before": 200, "cost_usd": 0.01}])
    later = REFERENCE_NOW + datetime.timedelta(days=2)

    assert lifetime.lifetime_totals(str(path), now=REFERENCE_NOW).tokens_saved == 100
    assert lifetime.lifetime_totals(str(path), now=later).tokens_saved == 0
