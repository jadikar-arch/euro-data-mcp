"""Period helpers shared by the statistics connectors (the table renderer joins them in a later task)."""

from __future__ import annotations

import re

# 2024JJ00 (year), 2024KW01 (quarter), 2024MM03 (month), 2024 / 2024Q1 / 2024M03 / 2024-03 / 2024-Q1.
_PERIOD = re.compile(r"(\d{4})(?:-?(?:(JJ)\d*|(?:KW|Q)(\d{1,2})|(?:MM|M|-)?(\d{1,2})))?")


def normalize_period(raw: str) -> str:
    """A period code in one form: '2024', '2024-Q1' or '2024-03'. Unknown forms are returned unchanged."""
    s = str(raw or "").strip().upper()
    m = _PERIOD.fullmatch(s)
    if not m:
        return str(raw)
    year, jj, quarter, month = m.groups()
    if jj:
        return year
    if quarter:
        return f"{year}-Q{int(quarter)}" if 1 <= int(quarter) <= 4 else str(raw)
    if month:
        return f"{year}-{int(month):02d}" if 1 <= int(month) <= 12 else str(raw)
    return year


def _kind(p: str) -> str:
    return "Q" if "-Q" in p else "M" if len(p) > 4 else "Y"


def in_period_range(period: str, since: str | None, until: str | None) -> bool:
    """Is the normalised `period` within since..until? A bound as short as '2020' covers the whole year;
    a bound of another kind than the period (a month against a quarter) is compared by year."""

    def ok(bound: str, upper: bool) -> bool:
        b = normalize_period(bound)
        same = _kind(b) == _kind(period) and _kind(b) != "Y"
        k, bb = (period, b) if same else (period[:4], b[:4])
        return k <= bb if upper else k >= bb

    return (not since or ok(since, False)) and (not until or ok(until, True))
