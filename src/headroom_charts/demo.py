"""Deterministic sample events for ``--demo``.

The smoke test must work on a machine that never cloned the repo and has no
``~/.headroom/savings_events.jsonl``. These events live in the wheel, so
``headroom-charts --once --demo`` always has data to draw. The window crosses an
hour, keeping the time-axis regression visible in the released artifact.
"""

from __future__ import annotations

_EVENTS = (
    {
        "v": 2,
        "ts": "2026-10-27T09:55:00+00:00",
        "before": 12000,
        "after": 10000,
        "saved": 2000,
        "cost_usd": 0.0060,
        "model": "beam",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 0,
    },
    {
        "v": 2,
        "ts": "2026-10-27T09:57:30+00:00",
        "before": 20000,
        "after": 15200,
        "saved": 4800,
        "cost_usd": 0.0144,
        "model": "beam",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 0,
    },
    {
        "v": 2,
        "ts": "2026-10-27T09:59:00+00:00",
        "before": 15000,
        "after": 13800,
        "saved": 1200,
        "cost_usd": 0.0036,
        "model": "stepfun-ai/step-5-preview",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 1,
    },
    {
        "v": 2,
        "ts": "2026-10-27T10:01:00+00:00",
        "before": 31000,
        "after": 23700,
        "saved": 7300,
        "cost_usd": 0.0219,
        "model": "beam",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 0,
    },
    {
        "v": 2,
        "ts": "2026-10-27T10:03:00+00:00",
        "before": 18000,
        "after": 14600,
        "saved": 3400,
        "cost_usd": 0.0102,
        "model": "beam",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 0,
    },
    {
        "v": 2,
        "ts": "2026-10-27T10:05:00+00:00",
        "before": 9000,
        "after": 8100,
        "saved": 900,
        "cost_usd": 0.0027,
        "model": "stepfun-ai/step-5-preview",
        "client": "opencode",
        "source": "proxy",
        "pid": 27451,
        "saved_tool_schema": 0,
    },
)


def demo_events() -> list[dict]:
    """Return fresh copies so a caller cannot mutate the bundled sample."""
    return [dict(event) for event in _EVENTS]
