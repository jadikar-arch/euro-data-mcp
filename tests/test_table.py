"""The shared data format: layout, missing values, periods, aggregates, cut tables, the reproducible query."""

from __future__ import annotations

import ast
from datetime import date

import pytest
from fastmcp import Client

from europa_mcp import server, stats, table
from europa_mcp.stats import DataQuery
from europa_mcp.table import DataTable, citation, geo_level, normalize_period, plain_number, query_call, render

RETRIEVED = date(2026, 12, 27)
CHOICE = table.DEFAULT_CHOICE


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(table, "today", lambda: RETRIEVED)


def at_table(**kw) -> DataTable:
    rows = [
        {
            "codes": {"geo": "AT", "period": "2024"},
            "labels": {"geo": "Austria"},
            "levels": {"geo": "country"},
            "value": 5.2,
            "flag": "",
        },
        {
            "codes": {"geo": "AT", "period": "2025"},
            "labels": {"geo": "Austria"},
            "levels": {"geo": "country"},
            "value": 5.7,
            "flag": "p",
        },
        {
            "codes": {"geo": "EU27_2020", "period": "2025"},
            "labels": {"geo": "European Union - 27 countries"},
            "levels": {"geo": "aggregate"},
            "value": 5.9,
            "flag": "",
        },
    ]
    base = {
        "office": "Eurostat",
        "owner": "European Union",
        "dataset_id": "UNE_RT_A",
        "title": "Unemployment by sex and age - annual data",
        "updated": "2026-12-10",
        "definition": "ILO unemployment, Labour Force Survey",
        "unit": "% of labour force",
        "scale": "1",
        "price_basis": "—",
        "frequency": "annual",
        "fixed": [("age", "Y15-74", "From 15 to 74 years"), ("sex", "T", "Total")],
        "dims": ["geo", "period"],
        "rows": rows,
        "total_rows": 3,
        "flag_legend": {"p": "provisional", "e": "estimated"},
        "page_url": "https://ec.europa.eu/eurostat/databrowser/view/une_rt_a/default/table?lang=en",
        "licence": "CC BY 4.0, © European Union (Eurostat)",
    }
    return DataTable(**{**base, **kw})


def at_query(**kw) -> DataQuery:
    return DataQuery("eu", "une_rt_a", {"geo": ["AT", "EU27_2020"]}, **kw)


def test_render_matches_the_spec_layout():
    out = render(at_table(), at_query(last_n=2), CHOICE)
    assert out == "\n".join(
        [
            "UNE_RT_A: Unemployment by sex and age - annual data · Eurostat · updated 2026-12-10",
            "definition: ILO unemployment, Labour Force Survey",
            "unit: % of labour force · scale: 1 · price basis: — · frequency: annual",
            "fixed: age=Y15-74 (From 15 to 74 years); sex=T (Total)",
            "keys: geo, period   (one row per key; join other datasets on these)",
            "geo|geo_label|geo_level|period|value|flag",
            "AT|Austria|country|2024|5.2|",
            "AT|Austria|country|2025|5.7|p",
            "EU27_2020|European Union - 27 countries|aggregate|2025|5.9|",
            "flags: p = provisional",
            "rows: 3 of 3",
            'source: Eurostat (European Union) · dataset UNE_RT_A "Unemployment by sex and age - annual data"',
            "        · updated 2026-12-10 · retrieved 2026-12-27",
            "        · https://ec.europa.eu/eurostat/databrowser/view/une_rt_a/default/table?lang=en",
            "        · licence: CC BY 4.0, © European Union (Eurostat)",
            "dataset choice: check turned off (developer setting)",
            'query: stats_data("eu", "une_rt_a", {"geo": ["AT", "EU27_2020"], "age": ["Y15-74"], "sex": ["T"]}, '
            "last_n=2)",
        ]
    )


def test_missing_value_is_empty_with_its_flag_never_zero():
    t = at_table()
    t.rows[0].update(value=None, flag=":")
    t.flag_legend = {}
    lines = render(t, at_query(), CHOICE).splitlines()
    assert "AT|Austria|country|2024||:" in lines
    assert not any(line.startswith("AT|Austria|country|2024|0") for line in lines)
    assert plain_number(":") == (None, ":") and plain_number("..") == (None, "..")
    assert plain_number("1 234,5") == (1234.5, "")
    assert plain_number("1.234,5") == (1234.5, "")
    assert plain_number("1,234.5") == (1234.5, "")
    assert plain_number("12.5") == (12.5, "")
    assert plain_number("1.234.567") == (1234567.0, "")
    assert plain_number("-3") == (-3.0, "") and plain_number("") == (None, "")


@pytest.mark.parametrize(
    ("raw", "form"),
    [
        ("2024M03", "2024-03"),
        ("2024Q1", "2024-Q1"),
        ("2024K1", "2024-Q1"),
        ("2024MM03", "2024-03"),
        ("2024KW01", "2024-Q1"),
        ("2024JJ00", "2024"),
        ("2024W05", "2024-W05"),
        ("2024-03-15", "2024-03-15"),
        ("2024", "2024"),
        ("2024-S1", "2024-S1"),
    ],
)
def test_periods_take_one_form(raw, form):
    assert normalize_period(raw) == form


def test_aggregates_are_marked():
    assert geo_level("EA20", "Euro area") == "aggregate"
    assert geo_level("EU27_2020", "European Union - 27 countries") == "aggregate"
    assert geo_level("EFTA", "EFTA") == "aggregate"
    assert geo_level("AT", "Austria") == "country"
    assert geo_level("DE21", "Oberbayern") == "region"
    assert geo_level("GM0363", "Amsterdam") == "municipality"
    assert geo_level("00", "Hela riket", regions_present=True) == "aggregate"
    assert geo_level("00", "Hela riket") == "country"
    assert geo_level("NL01", "Nederland", regions_present=True) == "aggregate"
    assert table.total_label("T", "Total") == "Total"  # it already says so
    assert table.total_label("T", "All persons") == "All persons (total)"
    assert table.total_label("Y15-24", "From 15 to 24 years") == "From 15 to 24 years"
    assert table.total_label("_T", "All ages") == "All ages (total)"
    levels = table.geo_levels([("DE", "Germany"), ("DE21", "Oberbayern"), ("EU27_2020", "EU")])
    assert levels == {"DE": "country", "DE21": "region", "EU27_2020": "aggregate"}
    se = table.geo_levels([("00", "Hela riket"), ("01", "Stockholms län"), ("0114", "Upplands Väsby")])
    assert se["00"] == "aggregate" and se["01"] == "region" and se["0114"] == "municipality"


def test_unstated_unit_says_so():
    t = at_table(unit="", scale="", price_basis="", frequency="", definition="")
    lines = render(t, at_query(), CHOICE).splitlines()
    assert lines[1] == "definition: not stated by the office"
    assert lines[2] == (
        "unit: not stated by the office · scale: not stated by the office · "
        "price basis: not stated by the office · frequency: not stated by the office"
    )


def test_cut_table_says_it_was_cut():
    t = at_table(total_rows=900)
    out = render(t, at_query(limit=3), CHOICE)
    assert "rows: 3 of 900" in out
    assert "# cut at limit=3; raise limit or narrow filters" in out
    assert "rows: 3 of 3\n#" not in render(at_table(), at_query(), CHOICE)


def test_notes_come_before_the_citation_and_the_citation_is_complete():
    t = at_table(notes=[table.LATEST_NOTE])
    out = render(t, at_query(), CHOICE)
    assert out.index(table.LATEST_NOTE) < out.index("source: ")
    block = citation(t, at_query(), CHOICE, retrieved=date(2026, 1, 2))
    assert "retrieved 2026-01-02" in block and block.startswith("source: Eurostat (European Union)")


def test_one_geo_dimension_not_named_geo_and_no_levels_adds_no_level_column():
    t = at_table(dims=["region", "period"])
    for r in t.rows:
        r["codes"] = {"region": r["codes"]["geo"], "period": r["codes"]["period"]}
        r["labels"] = {"region": r["labels"]["geo"]}
        r.pop("levels")
    assert "region|region_label|period|value|flag" in render(t, at_query(), CHOICE)


def test_query_call_formats_the_arguments():
    q = DataQuery("eu", "une_rt_a", {"geo": ["AT"]}, last_n=2)
    assert query_call(q) == 'stats_data("eu", "une_rt_a", {"geo": ["AT"]}, last_n=2)'
    q = DataQuery("eu", "x", {}, since="2020", until="2022", limit=10, agency="empl")
    assert query_call(q) == 'stats_data("eu", "x", {}, since="2020", until="2022", limit=10, agency="empl")'


class FakeOffice:
    country = "eu"
    office = "Fake"
    owner = "Nobody"

    async def data(self, q: DataQuery) -> DataTable:
        years = ["2023", "2024", "2025"][-(q.last_n or 1) :]
        pairs = [(g, y) for g in q.filters.get("geo", ["AT"]) for y in years]
        rows = [
            {"codes": {"geo": g, "period": y}, "labels": {"geo": g}, "value": float(i), "flag": ""}
            for i, (g, y) in enumerate(pairs)
        ]
        return DataTable("Fake", "Nobody", "T1", "Table one", dims=["geo", "period"], rows=rows, total_rows=len(rows))


async def test_query_line_reproduces_the_rows(monkeypatch):
    monkeypatch.setitem(stats.CONNECTORS, "eu", FakeOffice())
    q = DataQuery("eu", "T1", {"geo": ["AT", "DE"]}, last_n=2)
    first = render(await FakeOffice().data(q), q, CHOICE)
    line = next(ln for ln in first.splitlines() if ln.startswith("query: "))
    call = ast.parse(line.removeprefix("query: "), mode="eval").body
    assert call.func.id == "stats_data"
    args = [ast.literal_eval(a) for a in call.args]
    kwargs = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
    async with Client(server.mcp) as c:
        result = await c.call_tool(
            "stats_data", dict(zip(("country", "dataset_id", "filters"), args, strict=True), **kwargs)
        )
    again = "".join(getattr(b, "text", "") for b in result.content)

    def rows(text):
        return [ln for ln in text.splitlines() if ln.startswith(("AT|", "DE|"))]

    assert rows(first) and rows(first) == rows(again)


@pytest.mark.parametrize(
    ("text", "scale"),
    [
        ("per 1000 inhabitants", ""),
        ("per 1 000 live births", ""),
        ("Index 2015=1000", ""),
        ("kg per 1000 EUR", ""),
        ("1 000 Personen", "thousands"),
        ("x 1 000", "thousands"),
        ("Tausend", "thousands"),
        ("million euro", "millions"),
        ("per million inhabitants", ""),
    ],
)
def test_a_scale_is_only_a_stated_scale_never_a_rate(text, scale):
    assert table.scale_of(text) == scale


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Employment rate (15-64)", ("", "")),
        ("Population (Zensus 2022)", ("", "")),
        ("Prices (2015=100)", ("index (2015=100)", "")),
        ("Unemployed (thousands)", ("", "thousands")),
        ("Wages (EUR)", ("EUR", "")),
        ("Share (%)", ("%", "")),
        ("Population (Anzahl)", ("Anzahl", "")),
        ("No parenthesis", ("", "")),
    ],
)
def test_a_parenthesis_is_a_unit_only_when_it_looks_like_one(label, expected):
    assert table.parens_unit(label) == expected


def test_two_letter_swiss_canton_codes_are_regions_not_countries():
    levels = table.geo_levels([("CH", "Schweiz"), ("ZH", "Zürich"), ("BE", "Bern"), ("GE", "Genève")])
    assert levels["ZH"] == "region" and levels["BE"] == "region" and levels["GE"] == "region"
    assert levels["CH"] == "aggregate"
    assert table.geo_levels([("AT", "Austria"), ("DE", "Germany")]) == {"AT": "country", "DE": "country"}


# ---- the citation block of the other data tools ------------------------------------------------------------

from test_de import fake as fake_gov  # noqa: E402, F401
from test_de import fresh as fresh_de  # noqa: E402, F401
from test_eu import fake_agri, fake_ep, fake_portal, fresh  # noqa: E402, F401

DATA_TOOLS = [
    ("agri_data", {"endpoint": "pigmeat/prices", "params": {"memberStateCodes": ["NL", "DE"]}}, "fake_agri"),
    ("dataeu_preview", {"dataset_id": "4420-food-prices", "file": 1}, "fake_portal"),
    ("govdata_preview", {"dataset_id": "einwohner-berlin", "file": 1}, "fake_gov"),
    ("ep_meps", {"country": "nl", "group": "renew"}, "fake_ep"),
    ("ep_votes", {"date": "2026-07-08"}, "fake_ep"),
    ("ep_query", {"endpoint": "adopted-texts", "params": {"text": "housing"}, "limit": 1}, "fake_ep"),
]


@pytest.mark.parametrize(("tool", "args", "fake"), DATA_TOOLS, ids=[t[0] for t in DATA_TOOLS])
async def test_every_data_tool_ends_with_the_citation_block(tool, args, fake, request):
    request.getfixturevalue(fake)
    async with Client(server.mcp) as c:
        result = await c.call_tool(tool, args, raise_on_error=False)
    lines = "".join(getattr(b, "text", "") for b in result.content).splitlines()
    block = lines[-6:]
    assert block[0].startswith("source: ") and " · dataset " in block[0]
    assert "retrieved 2026-12-27" in block[1]
    assert block[2].strip().startswith("· http")
    assert block[3].strip().startswith("· licence: ")
    assert block[4] == "dataset choice: not confirmed by the user in the app"  # a plain client
    assert block[5].startswith("query: " + tool + "(")
    assert block[5] == "query: " + CALLS[tool]


CALLS = {
    "agri_data": 'agri_data("pigmeat/prices", params={"memberStateCodes": "NL,DE"})',
    "dataeu_preview": 'dataeu_preview("4420-food-prices", file=1)',
    "govdata_preview": 'govdata_preview("einwohner-berlin", file=1)',
    "ep_meps": 'ep_meps(country="nl", group="renew")',
    "ep_votes": 'ep_votes(date="2026-07-08")',
    "ep_query": 'ep_query("adopted-texts", params={"text": "housing"}, limit=1)',
}


def test_agri_dates_are_iso():
    from europa_mcp.countries.eu import agrifood

    assert agrifood.iso_date("beginDate", "01/09/2026") == "2026-09-01"
    assert agrifood.iso_date("price", "01/09/2026") == "01/09/2026"
    assert agrifood.iso_date("endDate", "") == ""
