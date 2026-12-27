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

from .common import fmt_value
from .table import DataTable as Table
from .table import geo_level, meta_lines, rows_lines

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


UNIT_DIMS = {"unit", "units", "unit_measure", "measure", "measures", "na_item", "indic", "contentscode", "statistic"}


def mixed_units(t: Table) -> bool:
    """Do the rows mix units: a unit-like dimension varies, or the rows carry different units?"""
    if any(d.lower() in UNIT_DIMS or "unit" in d.lower() for d in _varying(t)):
        return True
    return len({r["unit"] for r in t.rows if r.get("unit")}) > 1


def is_aggregate(r: dict) -> bool:
    """A row of an aggregate (EU27, a national total among regions): the connector's `levels`, else the code of a
    geo dimension judged by table.geo_level."""
    lv = r.get("levels")
    if lv:
        return "aggregate" in lv.values()
    return any(
        geo_level(str(r["codes"].get(d, "")), str(r["labels"].get(d, ""))) == "aggregate"
        for d in r["codes"]
        if d.lower() in ("geo", "country")
    )


def fits(t: Table) -> Kind:
    """The chart the rows suit: line (time varies, ≤ MAX_SERIES series), bar (one period, one varying
    dimension) or table."""
    if not t.rows or mixed_units(t):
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


def _num(v):
    """The value as the text prints it (rounded like fmt_value), still a number so the view sorts; None = gap."""
    return None if v is None else float(fmt_value(v))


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
        v = r.get("value")
        out.append({**cells, "value": _num(v), "flag": r.get("flag", "")})
    return out


def _line(t: Table, rows: list[dict], others: list[str]) -> LineChart:
    names = count()
    keys: dict[tuple, str] = {}
    labels: dict[str, str] = {}
    points: dict[str, dict] = {}
    for r in rows:
        combo = tuple(r["codes"].get(d, "") for d in others)
        if combo not in keys:
            keys[combo] = f"s{next(names)}"
            labels[keys[combo]] = _label(r, others) or t.title
        p = r["codes"].get("period", "")
        points.setdefault(p, {"period": p})[keys[combo]] = _num(r.get("value"))  # None stays None: a gap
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
    data = [{"x": _label(r, [dim]), "value": _num(r.get("value"))} for r in rows]
    return BarChart(
        data=data,
        series=[ChartSeries(data_key="value", label=t.unit or "value")],
        x_axis="x",
        y_axis_label=t.unit or None,
    )


def build_view(t: Table, text_citation: str, kind: str, asked: str = "auto", limit: int = 0) -> PrefabApp:
    """Metadata, row count, the chart `kind` over the same rows, a sortable table, the flags and the citation."""
    kind = kind if kind in ("line", "bar") else "table"
    cols, keys = _columns(t)
    others = [d for d in _varying(t) if d != "period"]
    apart = [r for r in t.rows if is_aggregate(r)]
    main = [r for r in t.rows if not is_aggregate(r)]
    if not main:  # only aggregates: nothing to set them apart from
        main, apart = apart, []
    with PrefabApp(css_class="p-4") as app:
        with Card():
            with CardHeader():
                CardTitle(f"{t.title} · {t.office}")
            with CardContent():
                with Column(gap=4):
                    Text("\n".join(meta_lines(t) + t.notes), css_class="text-sm whitespace-pre-wrap")
                    Text("\n".join(rows_lines(t, limit)), css_class="text-sm whitespace-pre-wrap")
                    if kind == "table" and mixed_units(t):
                        Text("several units: shown as a table", css_class="text-sm")
                    elif asked in ("line", "bar") and kind == "table":
                        Text(f"A {asked} chart does not fit these rows; the table is shown.", css_class="text-sm")
                    if kind in ("line", "bar"):
                        dim = others[0] if others else ""
                        for n, rows in enumerate((main, apart)):
                            if not rows:
                                continue
                            if n:
                                Text("Aggregates", css_class="font-medium text-sm")
                            _line(t, rows, others) if kind == "line" else _bars(t, rows, dim)
                    DataTable(columns=cols, rows=_table_rows(t, keys), search=True, paginated=True, page_size=20)
                    used = sorted({r.get("flag", "") for r in t.rows if r.get("flag")})
                    if used:
                        legend = "; ".join(
                            f"{f} = {t.flag_legend.get(f) or 'not explained by the office'}" for f in used
                        )
                        Text(f"flags: {legend}", css_class="text-sm")
                    Text(text_citation, css_class="text-xs whitespace-pre-wrap")
    return app
