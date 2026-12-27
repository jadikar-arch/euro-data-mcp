"""Interactive views of a statistics table: built by the server from the DataTable the text came from.

The model never supplies data or chart code: every number in the view is a row value of the table, a missing
value (None) is a gap and never 0. `chart_kind` picks the chart by a fixed rule; `build_view` draws it.
"""

from __future__ import annotations

from itertools import count
from typing import Literal

from prefab_ui.app import PrefabApp
from prefab_ui.components import Card, CardContent, CardHeader, CardTitle, Column, DataTable, Text
from prefab_ui.components.charts import BarChart, ChartSeries, LineChart
from prefab_ui.components.data_table import DataTableColumn

from .table import NOT_STATED
from .table import DataTable as Table

MAX_SERIES = 12
VIEWS = ("auto", "table", "line", "bar")
Kind = Literal["line", "bar", "table"]


def _varying(t: Table) -> list[str]:
    """The dimensions of `t.dims` that take more than one value in the rows."""
    return [d for d in t.dims if len({r["codes"].get(d, "") for r in t.rows}) > 1]


def _combos(t: Table, dims: list[str]) -> list[tuple]:
    seen: dict[tuple, None] = {}
    for r in t.rows:
        seen[tuple(r["codes"].get(d, "") for d in dims)] = None
    return list(seen)


def fits(t: Table) -> Kind:
    """The chart the rows suit: line (time varies, ≤ MAX_SERIES series), bar (one period, one varying
    dimension) or table."""
    if not t.rows:
        return "table"
    varying = _varying(t)
    others = [d for d in varying if d != "period"]
    if "period" in varying:
        return "line" if len(_combos(t, others)) <= MAX_SERIES else "table"
    if len(others) == 1 and len(t.rows) >= 2:
        return "bar"
    return "table"


def chart_kind(t: Table, view: str) -> Kind:
    """auto → what fits; line/bar only when they fit, else table; table → table."""
    if view == "table":
        return "table"
    best = fits(t)
    return best if view in ("auto", "") or view == best else "table"


def _label(r: dict, dims: list[str]) -> str:
    return " · ".join(str(r["labels"].get(d) or r["codes"].get(d, "")) for d in dims)


def _columns(t: Table) -> tuple[list[DataTableColumn], dict[str, str]]:
    cols: list[DataTableColumn] = []
    keys: dict[str, str] = {}
    for i, d in enumerate(t.dims):
        keys[d] = f"c{i}"
        cols.append(DataTableColumn(key=f"c{i}", header=d, sortable=True))
        if d != "period":
            keys[f"{d}_label"] = f"l{i}"
            cols.append(DataTableColumn(key=f"l{i}", header=f"{d}_label", sortable=True))
    cols.append(DataTableColumn(key="value", header=f"value ({t.unit})" if t.unit else "value", sortable=True))
    cols.append(DataTableColumn(key="flag", header="flag", sortable=True))
    return cols, keys


def _table_rows(t: Table, keys: dict[str, str]) -> list[dict]:
    out = []
    for r in t.rows:
        cells: dict = {}
        for d in t.dims:
            cells[keys[d]] = r["codes"].get(d, "")
            if d != "period":
                cells[keys[f"{d}_label"]] = r["labels"].get(d, "")
        out.append({**cells, "value": r.get("value"), "flag": r.get("flag", "")})
    return out


def _line(t: Table) -> LineChart:
    others = [d for d in _varying(t) if d != "period"]
    names = count()
    keys: dict[tuple, str] = {}
    labels: dict[str, str] = {}
    points: dict[str, dict] = {}
    for r in t.rows:
        combo = tuple(r["codes"].get(d, "") for d in others)
        if combo not in keys:
            keys[combo] = f"s{next(names)}"
            labels[keys[combo]] = _label(r, others) or t.title
        p = r["codes"].get("period", "")
        points.setdefault(p, {"period": p})[keys[combo]] = r.get("value")  # None stays None: a gap
    for p in points.values():
        for k in keys.values():
            p.setdefault(k, None)
    data = [points[p] for p in sorted(points)]
    return LineChart(
        data=data,
        series=[ChartSeries(data_key=k, label=labels[k]) for k in keys.values()],
        x_axis="period",
        y_axis_label=t.unit or None,
        show_dots=True,
    )


def _bars(t: Table, rows: list[dict], dim: str) -> BarChart:
    data = [{"x": _label(r, [dim]), "value": r.get("value")} for r in rows]
    return BarChart(
        data=data,
        series=[ChartSeries(data_key="value", label=t.unit or "value")],
        x_axis="x",
        y_axis_label=t.unit or None,
    )


def _is_aggregate(r: dict, dim: str) -> bool:
    return (r.get("levels") or {}).get(dim) == "aggregate"


def build_view(t: Table, text_citation: str, kind: str, asked: str = "auto") -> PrefabApp:
    """Table (sortable, searchable) and the chart `kind` over the same rows, the flags and the citation."""
    kind = kind if kind in ("line", "bar") else "table"
    cols, keys = _columns(t)
    with PrefabApp(css_class="p-4") as app:
        with Card():
            with CardHeader():
                CardTitle(f"{t.title} · {t.office}")
            with CardContent():
                with Column(gap=4):
                    if asked in ("line", "bar") and kind == "table":
                        Text(f"A {asked} chart does not fit these rows; the table is shown.", css_class="text-sm")
                    if kind == "line":
                        _line(t)
                    elif kind == "bar":
                        dim = next(d for d in _varying(t) if d != "period")
                        apart = [r for r in t.rows if _is_aggregate(r, dim)]
                        main = [r for r in t.rows if not _is_aggregate(r, dim)]
                        if main:
                            _bars(t, main, dim)
                        if apart:
                            Text("Aggregates", css_class="font-medium text-sm")
                            _bars(t, apart, dim)
                    DataTable(columns=cols, rows=_table_rows(t, keys), search=True, paginated=True, page_size=20)
                    used = sorted({r.get("flag", "") for r in t.rows if r.get("flag")})
                    if used:
                        legend = "; ".join(
                            f"{f} = {t.flag_legend.get(f) or 'not explained by the office'}" for f in used
                        )
                        Text(f"flags: {legend}", css_class="text-sm")
                    Text(f"unit: {t.unit or NOT_STATED}", css_class="text-sm")
                    Text(text_citation, css_class="text-xs whitespace-pre-wrap")
    return app
