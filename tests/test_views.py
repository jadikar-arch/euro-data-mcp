"""Interactive views for stats_data: built from the same DataTable as the text."""

import json

import pytest
from fastmcp import Client
from fastmcp.apps import UI_EXTENSION_ID
from mcp.client import advertise

from europa_mcp import server, stats, views
from europa_mcp.common import fmt_value
from europa_mcp.table import DataTable


def row(value, flag="", **codes):
    return {"codes": dict(codes), "labels": {k: f"L{v}" for k, v in codes.items()}, "value": value, "flag": flag}


def table(rows, dims, **kw):
    return DataTable(
        "Fake office", "Fakeland", "ds1", "Unemployment", unit="% of labour force", dims=dims, rows=rows,
        total_rows=len(rows), page_url="https://example.org/ds1", licence="CC BY 4.0", **kw,
    )  # fmt: skip


def series_table(countries=("AT", "DE"), years=("2022", "2023", "2024"), gap=None):
    rows = []
    for g in countries:
        for i, y in enumerate(years):
            v = None if (g, y) == gap else 5.0 + i + len(g) / 10
            rows.append(row(v, ":" if v is None else "", geo=g, period=y))
    return table(rows, ["geo", "period"], flag_legend={":": "not available"})


def one_period_table(n=3, aggregate=True):
    rows = [row(float(i + 1), geo=f"C{i}", period="2024") for i in range(n)]
    if aggregate:
        rows.append({**row(9.0, geo="EU27", period="2024"), "levels": {"geo": "aggregate"}})
    return table(rows, ["geo", "period"])


def dump(app) -> str:
    return json.dumps(app.to_json() if hasattr(app, "to_json") else app, default=str, ensure_ascii=False)


def test_time_series_gives_a_line_chart():
    t = series_table()
    assert views.chart_kind(t, "auto") == "line"
    flat = dump(views.build_view(t, "source: x", "line"))
    assert "LineChart" in flat and "DataTable" in flat and "source: x" in flat
    assert "% of labour force" in flat


def test_one_period_across_countries_gives_bars_with_aggregates_apart():
    t = one_period_table()
    assert views.chart_kind(t, "auto") == "bar"
    app = views.build_view(t, "source: x", "bar")
    flat = dump(app)
    assert flat.count('"BarChart"') == 2  # countries, and the aggregate on its own
    assert "LEU27" in flat


def test_too_many_series_falls_back_to_table():
    t = series_table(countries=tuple(f"C{i}" for i in range(13)))
    assert views.chart_kind(t, "auto") == "table"
    assert views.chart_kind(t, "line") == "table"
    flat = dump(views.build_view(t, "c", "table"))
    assert "LineChart" not in flat and "BarChart" not in flat and "DataTable" in flat
    assert views.chart_kind(series_table(countries=tuple(f"C{i}" for i in range(12))), "auto") == "line"


def test_explicit_views_that_do_not_fit_say_so():
    t = one_period_table()
    assert views.chart_kind(t, "line") == "table"
    assert views.chart_kind(t, "table") == "table"
    assert views.chart_kind(series_table(), "bar") == "table"
    assert "does not fit" in dump(views.build_view(t, "c", "table", asked="line"))
    assert "does not fit" not in dump(views.build_view(t, "c", "table", asked="table"))


def test_gaps_are_null_never_zero():
    t = series_table(gap=("AT", "2023"))
    data = next(n for n in _find(views.build_view(t, "c", "line").to_json(), "LineChart"))["data"]
    at = [d for d in data if d["period"] == "2023"][0]
    assert None in at.values() and 0 not in at.values()


def _find(node, typ):
    if isinstance(node, dict):
        if node.get("type") == typ:
            yield node
        for v in node.values():
            yield from _find(v, typ)
    elif isinstance(node, list):
        for v in node:
            yield from _find(v, typ)


def test_view_numbers_equal_the_text_numbers():
    from europa_mcp.stats import DataQuery
    from europa_mcp.table import render

    t = series_table(gap=("DE", "2022"))
    text = render(t, DataQuery("xx", "ds1", {}), "dataset choice: x")
    tree = views.build_view(t, "c", "line").to_json()
    chart = next(_find(tree, "LineChart"))
    plotted = {fmt_value(v) for d in chart["data"] for k, v in d.items() if k != "period" and v is not None}
    table_vals = {fmt_value(r["value"]) for n in _find(tree, "DataTable") for r in n["rows"] if r["value"] is not None}
    text_vals = {fmt_value(r["value"]) for r in t.rows if r["value"] is not None}
    assert plotted == table_vals == text_vals
    assert all(v in text for v in plotted)
    assert sum(1 for d in chart["data"] for k, v in d.items() if k != "period" and v is not None) == 5


# --- through the server --------------------------------------------------------------------------


class Office:
    country, office, owner = "eu", "Fake office", "Fakeland"

    def __init__(self, t):
        self.t = t

    async def data(self, q):
        return self.t

    async def dimensions(self, dataset_id, agency):
        return "Unemployment", []


@pytest.fixture
def office(monkeypatch):
    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "0")
    saved = dict(stats.CONNECTORS)
    o = Office(series_table())
    stats.CONNECTORS["eu"] = o
    yield o
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


def ui_client():
    return Client(server.mcp, extensions=[advertise(UI_EXTENSION_ID, {"mimeTypes": ["text/html;profile=mcp-app"]})])


def text(r) -> str:
    return "".join(getattr(b, "text", "") for b in r.content)


ARGS = {"country": "eu", "dataset_id": "ds1", "filters": {}}


async def test_plain_client_gets_text_only(office):
    async with Client(server.mcp) as c:
        r = await c.call_tool("stats_data", ARGS)
    assert not r.structured_content
    assert text(r).startswith("ds1: Unemployment") and "source:" in text(r)


async def test_apps_client_gets_the_view_next_to_the_same_text(office):
    async with Client(server.mcp) as c:
        plain = text(await c.call_tool("stats_data", ARGS))
    async with ui_client() as c:
        r = await c.call_tool("stats_data", ARGS)
        tbl = await c.call_tool("stats_data", {**ARGS, "view": "table"})
    flat = json.dumps(r.structured_content)
    assert text(r).splitlines()[:-2] == plain.splitlines()[:-2]  # same text (the query line aside)
    assert "LineChart" in flat and "source: Fake office" in flat and "query: stats_data" in flat
    flat = json.dumps(tbl.structured_content)
    assert "DataTable" in flat and "LineChart" not in flat


async def test_refusal_has_no_view(office, monkeypatch):
    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "1")
    async with ui_client() as c:
        r = await c.call_tool("stats_data", ARGS, raise_on_error=False)
    assert not r.structured_content
    assert "DataTable" not in text(r)


async def test_errors_have_no_view(office):
    async with ui_client() as c:
        r = await c.call_tool("stats_data", {**ARGS, "country": "xx", "dataset_id": ""}, raise_on_error=False)
    assert not r.structured_content or "LineChart" not in json.dumps(r.structured_content)


# --- review round 1 ------------------------------------------------------------------------------


def test_view_shows_truncation_like_the_text():
    t = series_table()
    t.total_rows = 40
    flat = dump(views.build_view(t, "c", "line", limit=6))
    assert "rows: 6 of 40" in flat and "# cut at limit=6; raise limit or narrow filters" in flat
    assert "# cut" not in dump(views.build_view(series_table(), "c", "line", limit=6))


def test_line_aggregates_are_a_second_chart():
    rows = []
    for g, lv in (("AT", "country"), ("DE", "country"), ("EU27", "aggregate")):
        for y in ("2022", "2023"):
            rows.append({**row(1.0, geo=g, period=y), "levels": {"geo": lv}})
    t = table(rows, ["geo", "period"])
    assert views.chart_kind(t, "auto") == "line"
    tree = views.build_view(t, "c", "line").to_json()
    charts = list(_find(tree, "LineChart"))
    assert len(charts) == 2 and "Aggregates" in dump(tree)
    assert [len(c["series"]) for c in charts] == [2, 1]


def test_aggregate_falls_back_to_the_geo_code_without_levels():
    rows = [row(1.0, geo=g, period="2024") for g in ("AT", "DE", "EU27")]
    flat = dump(views.build_view(table(rows, ["geo", "period"]), "c", "bar"))
    assert flat.count('"BarChart"') == 2


def test_mixed_units_are_a_table_with_the_reason():
    rows = [
        row(float(i), unit=u, period=y)
        for i, (u, y) in enumerate((u, y) for u in ("PC", "THS") for y in ("2023", "2024"))
    ]
    t = table(rows, ["unit", "period"])
    assert views.chart_kind(t, "auto") == "table" and views.chart_kind(t, "line") == "table"
    assert "several units: shown as a table" in dump(views.build_view(t, "c", "table"))
    t2 = series_table()
    t2.rows[0]["unit"], t2.rows[1]["unit"] = "PC", "THS"
    assert views.chart_kind(t2, "auto") == "table"


def test_metadata_lines_are_the_texts():
    from europa_mcp.stats import DataQuery
    from europa_mcp.table import render

    t = series_table()
    t.definition, t.scale, t.frequency = "People out of work", "units", "annual"
    t.fixed = [("sex", "T", "Total")]
    t.notes = ["# note: provisional"]
    text = render(t, DataQuery("xx", "ds1", {}), "c")
    flat = dump(views.build_view(t, "c", "line"))
    for line in text.splitlines()[1:4] + ["# note: provisional"]:
        assert line in flat


async def test_a_failing_view_keeps_the_text(office, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(views, "build_view", boom)
    async with ui_client() as c:
        r = await c.call_tool("stats_data", ARGS)
    assert not r.structured_content and "source:" in text(r)
