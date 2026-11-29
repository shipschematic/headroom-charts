"""Lifetime savings totals derived the same way as `headroom savings`.

The dashboard window reads a bounded tail so repainting stays cheap. The
lifetime KPI is different: it describes the whole retained ledger, so it reads
every line with constant memory and ignores events the headroom CLI ignores.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

RETENTION_DAYS = 30
_FOREVER = datetime.max.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class LifetimeTotals:
    tokens_saved: int = 0
    tokens_before: int = 0
    cost_usd: float = 0.0
    calls: int = 0


@dataclass(frozen=True)
class _FileState:
    path: str
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class _CacheEntry:
    state: _FileState
    totals: LifetimeTotals
    valid_until: datetime


_CACHE: dict[tuple[str, datetime], _CacheEntry] = {}


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _int_or_none(value: Any) -> int | None:
    # headroom uses `int(value or 0)`: empty strings and other falsy values are
    # present, zero-valued fields, not missing ones. That matters for the
    # denominator-only skip, which keys on `new_input is not None`.
    if value is None:
        return None
    if not value:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _cost(value: Any) -> float:
    try:
        return max(float(value or 0.0), 0.0)
    except (TypeError, ValueError):
        return 0.0


def _iter_events(path: str) -> Iterator[dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as handle:
            for raw in handle:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    event = json.loads(raw)
                except (TypeError, ValueError):
                    continue
                if isinstance(event, dict):
                    yield event
    except (OSError, UnicodeError):
        return


def newest_timestamp(path: str) -> datetime | None:
    """Newest parseable event time, used by the gate to freeze its clock."""
    newest: datetime | None = None
    for event in _iter_events(path):
        parsed = _parse_timestamp(event.get("ts"))
        if parsed is not None and (newest is None or parsed > newest):
            newest = parsed
    return newest


def _totals_and_newest(
    events: Iterable[dict[str, Any]], *, now: datetime
) -> tuple[LifetimeTotals, datetime | None]:
    """Aggregate retained events in one pass, also returning the newest stamp."""
    cutoff = now - timedelta(days=RETENTION_DAYS)
    saved = 0
    before = 0
    cost = 0.0
    calls = 0
    newest: datetime | None = None
    for event in events:
        parsed = _parse_timestamp(event.get("ts"))
        if parsed is None:
            continue
        if newest is None or parsed > newest:
            newest = parsed
        if parsed < cutoff:
            continue
        event_saved = _int_or_none(event.get("saved"))
        event_before = _int_or_none(event.get("before"))
        new_input = _int_or_none(event.get("new_input"))
        if event_saved is None:
            event_saved = 0
        if event_before is None:
            event_before = 0
        if event_saved <= 0 and new_input is not None:
            continue
        saved += max(event_saved, 0)
        before += max(event_before, 0)
        cost += _cost(event.get("cost_usd"))
        calls += 1

    return LifetimeTotals(saved, before, round(cost, 6), calls), newest


def totals_from_events(
    events: Iterable[dict[str, Any]], *, now: datetime | None = None
) -> LifetimeTotals:
    """Aggregate retained events. With no clock, use the newest timestamp."""
    rows = list(events)
    if now is None:
        stamps = [_parse_timestamp(event.get("ts")) for event in rows]
        present = [stamp for stamp in stamps if stamp is not None]
        now = max(present) if present else datetime.now(timezone.utc)

    return _totals_and_newest(rows, now=now)[0]


def lifetime_totals(path: str, *, now: datetime | None = None) -> LifetimeTotals:
    """Totals for one JSONL log, matching `headroom savings` at this instant."""
    try:
        stat = os.stat(path)
    except OSError:
        return LifetimeTotals()

    state = _FileState(path, stat.st_size, stat.st_mtime_ns)
    reference = now if now is not None else datetime.now(timezone.utc)
    key = (path, reference)
    cached = _CACHE.get(key)
    if cached is not None and cached.state == state and reference <= cached.valid_until:
        return cached.totals

    totals, newest = _totals_and_newest(_iter_events(path), now=reference)
    valid_until = (
        newest + timedelta(days=RETENTION_DAYS)
        if newest is not None and newest >= reference - timedelta(days=RETENTION_DAYS)
        else _FOREVER
    )
    if len(_CACHE) >= 8:
        _CACHE.clear()
    _CACHE[key] = _CacheEntry(state, totals, valid_until)
    return totals
