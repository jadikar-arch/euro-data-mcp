"""Offline tests for the Netherlands: CBS OData tools and the find_data map builder."""

from __future__ import annotations

import sys

import httpx
import pytest
import respx

from europa_mcp import server, stats, table
from europa_mcp.common import safe
from europa_mcp.countries.nl import cbs, mapping
from europa_mcp.sourcemap import SourceMap
from europa_mcp.table import render

BASE = cbs.BASE
C = cbs.CbsConnector()


async def tool(name, *args, **kw):
    """A stats_* call as the model sees it: UserError becomes an 'Error: ...' string."""

    @safe
    async def run():
        return await getattr(C, name)(*args, **kw)

    return await run()


async def data(dataset_id, measures=None, filters=None, **kw):
    f = dict(filters or {})
    if measures:
        f["Measures"] = measures
    q = stats.DataQuery("nl", dataset_id, f, **kw)

    @safe
    async def run():
        return render(await C.data(q), q, table.DEFAULT_CHOICE)

    return await run()


DESC = "Aantal inwoners per regio. Gegevens beschikbaar vanaf: 1995 tot en met 2026."
CATALOG = [
    {
        "Identifier": "37230ned",
        "Title": "Bevolkingsontwikkeling; regio per maand",
        "Description": DESC,
        "Status": "Regulier",
        "Modified": "2026-11-13T00:00:00+01:00",
        "ObservationCount": 1000,
    },
    {
        "Identifier": "83625NED",
        "Title": "Werkloosheid; leeftijd",
        "Description": "Werklozen naar leeftijd. Gegevens beschikbaar vanaf: 2003.",
        "Status": "Regulier",
        "Modified": "2026-10-01T00:00:00+02:00",
        "ObservationCount": 500,
    },
    {
        "Identifier": "70072NED",
        "Title": "Bevolking; oude tabel",
        "Description": "Oude bevolkingscijfers.",
        "Status": "Gediscontinueerd",
        "Modified": "2015-01-01T00:00:00+01:00",
        "ObservationCount": 10,
    },
]
DIMS = [
    {
        "Identifier": "RegioS",
        "Title": "Regio's",
        "Kind": "GeoDimension",
        "CodesUrl": f"{BASE}/CBS/37230ned/RegioSCodes",
        "GroupsUrl": f"{BASE}/CBS/37230ned/RegioSGroups",
    },
    {
        "Identifier": "Perioden",
        "Title": "Perioden",
        "Kind": "TimeDimension",
        "CodesUrl": f"{BASE}/CBS/37230ned/PeriodenCodes",
        "GroupsUrl": "",
    },
]
MEASURES = [
    {"Identifier": "M000098", "Title": "Bevolking aan het begin van de periode", "Unit": "aantal"},
    {"Identifier": "M000099", "Title": "Levend geborenen", "Unit": "aantal"},
    {"Identifier": "M1", "Title": "Seizoengecorrigeerd", "Unit": "x 1000", "MeasureGroupId": "mg1"},
    {"Identifier": "M2", "Title": "Seizoengecorrigeerd", "Unit": "%", "MeasureGroupId": "mg2"},
]
REGIONS = [
    {"Identifier": "GM0363", "Title": "Amsterdam", "DimensionGroupId": "g1"},
    {"Identifier": "GM0518", "Title": "'s-Gravenhage (gemeente)", "DimensionGroupId": "g1"},
    {"Identifier": "PV27", "Title": "Noord-Holland", "DimensionGroupId": "g2"},
]
PERIODS = [
    {"Identifier": "2026MM08", "Title": "2026 augustus", "Status": "Voorlopig"},
    {"Identifier": "2025JJ00", "Title": "2025", "Status": "Definitief"},
]
OBS = [
    {
        "Measure": "M000098",
        "Value": 933680.0,
        "StringValue": "933680",
        "ValueAttribute": "None",
        "RegioS": "GM0363",
        "Perioden": "2026MM08",
    },
    {
        "Measure": "M000099",
        "Value": None,
        "StringValue": "",
        "ValueAttribute": "Impossible",
        "RegioS": "GM0363",
        "Perioden": "2026MM08",
    },
]


def odata(rows: list[dict], count: int | None = None) -> httpx.Response:
    body: dict = {"value": rows}
    if count is not None:
        body["@odata.count"] = count
    return httpx.Response(200, json=body)


class Fake:
    """Routes CBS requests by path; remembers the last Observations query."""

    def __init__(self) -> None:
        self.obs_params: dict[str, str] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/odata/v1")
        q = dict(request.url.params)
        if path == "/Datasets":
            return odata(CATALOG)
        if path == "/ReleaseCalendar":
            return odata([{"DatasetIdentifier": "37230NED", "ReleaseDate": "2026-11-20T00:00:00+01:00"}], 1)
        if path.startswith("/CBS/99999"):
            return httpx.Response(404, json={"error": {"message": "not found"}})
        if path == "/CBS/37230ned/Dimensions":
            return odata(DIMS)
        if path == "/CBS/37230ned/MeasureCodes":
            return odata(MEASURES)
        if path == "/CBS/37230ned/MeasureGroups":
            return odata(
                [
                    {"Id": "mg1", "Title": "Groei", "ParentId": None},
                    {"Id": "mg2", "Title": "Natuurlijk", "ParentId": "mg1"},
                ]
            )
        if path == "/CBS/37230ned/RegioSCodes":
            return odata(REGIONS, 3) if q.get("$top") != "0" else odata([], 3)
        if path == "/CBS/37230ned/PeriodenCodes":
            if q.get("$top") == "0":
                return odata([], 2)
            return odata(PERIODS[:1] if q.get("$orderby") else PERIODS, 2)
        if path == "/CBS/37230ned/RegioSGroups":
            return odata(
                [
                    {"Id": "g1", "Title": "Gemeenten", "ParentId": None},
                    {"Id": "g2", "Title": "Provincies", "ParentId": None},
                ]
            )
        if path == "/CBS/37230ned/Observations":
            self.obs_params = q
            if "ValueAttribute" in q.get("$filter", ""):  # the latest-period probe
                return odata([{"Perioden": "2026MM08"}])
            return odata(OBS, 2)
        return httpx.Response(400, json={"error": {"message": f"unexpected {path}"}})


@pytest.fixture
def fake():
    cbs.CATALOG.clear()
    cbs.META.clear()
    f = Fake()
    with respx.mock(assert_all_called=False) as mock:
        mock.route(url__startswith=BASE).mock(side_effect=f)
        yield f
    cbs.CATALOG.clear()
    cbs.META.clear()


async def test_search_ranks_title_hits_and_hides_discontinued(fake):
    out = await tool("search", "bevolking", False, 10, None)
    lines = out.splitlines()
    assert lines[0] == "id|title|period|status|modified"
    assert lines[1].startswith(
        "37230ned|Bevolkingsontwikkeling; regio per maand|1995 tot en met 2026|Regulier|2026-11-13"
    )
    assert "70072NED" not in out
    assert "70072NED" in await tool("search", "bevolking", True, 10, None)


async def test_search_translates_english_and_reports_no_match(fake):
    assert "37230ned" in await tool("search", "population", False, 10, None)  # → bevolking, inwoners
    assert "83625NED" in await tool("search", "unemployment", False, 10, None)
    assert (await tool("search", "zzzz", False, 10, None)).startswith("No tables match 'zzzz'")
    assert (await tool("search", "the of", False, 10, None)).startswith("Error: Give topic keywords")


async def test_describe_lists_dimensions_measures_and_latest_period(fake):
    out = await tool("describe", "37230NED", None)  # ids are case-insensitive
    assert out.startswith("37230ned: Bevolkingsontwikkeling; regio per maand")
    assert "period: 1995 tot en met 2026" in out
    assert "RegioS|Regio's|Geo|3" in out
    assert "Perioden|Perioden|Time|2 (latest 2026MM08 = 2026 augustus)" in out
    assert "M000098|Bevolking aan het begin van de periode|aantal" in out
    # a measure title that repeats across groups is prefixed with its group path
    assert "M1|Groei: Seizoengecorrigeerd|x 1000" in out
    assert "M2|Groei > Natuurlijk: Seizoengecorrigeerd|%" in out


async def test_codes_by_title_alias_and_time_status(fake):
    assert "GM0363|Amsterdam|Gemeenten" in await tool("codes", "37230ned", "RegioS", "amsterdam", 50, None)
    assert "GM0518|'s-Gravenhage (gemeente)" in await tool("codes", "37230ned", "RegioS", "Den Haag", 50, None)
    out = await tool("codes", "37230ned", "Perioden", None, 50, None)
    assert out.splitlines()[:2] == ["code|title|status", "2026MM08|2026 augustus|Voorlopig"]
    assert "M000099|Levend geborenen|aantal" in await tool("codes", "37230ned", "Measures", "geboren", 50, None)
    assert (await tool("codes", "37230ned", "RegioS", "Atlantis", 50, None)).startswith("No codes match")
    assert (await tool("codes", "37230ned", "Nope", None, 50, None)).startswith("Error: Unknown dimension 'Nope'")


async def test_cbs_data_uses_the_shared_format(fake):
    out = await data("37230ned", ["M000098", "M000099"], {"RegioS": ["GM0363"]}, last_n=1)
    lines = out.splitlines()
    assert (
        lines[0]
        == "37230ned: Bevolkingsontwikkeling; regio per maand · CBS (Statistics Netherlands) · updated 2026-11-13"
    )
    assert lines[1].startswith("definition: Aantal inwoners per regio.")
    assert lines[2] == (
        "unit: aantal · scale: not stated by the office · price basis: not stated by the office · frequency: annual"
    )
    assert lines[3] == "fixed: RegioS=GM0363 (Amsterdam)"
    assert lines[4] == "keys: Measures, period   (one row per key; join other datasets on these)"
    assert lines[5] == "Measures|Measures_label|period|value|flag"
    assert "M000098|Bevolking aan het begin van de periode|2026-08|933680|p" in lines  # a provisional period
    assert "M000099|Levend geborenen|2026-08||impossible" in lines  # empty cell: no value, with its reason
    assert any(ln.startswith("flags: ") and "impossible = no value, CBS" in ln for ln in lines)
    assert "rows: 2 of 2" in lines
    assert "        · https://opendata.cbs.nl/#/CBS/nl/dataset/37230ned/table" in lines
    assert lines[-1] == (
        'query: stats_data("nl", "37230ned", {"RegioS": ["GM0363"], "Measures": ["M000098", "M000099"]}, last_n=1)'
    )
    f = fake.obs_params["$filter"]
    assert "(RegioS eq 'GM0363')" in f and "Perioden eq '2025JJ00'" in f and "Measure eq 'M000098'" in f
    assert fake.obs_params["$orderby"] == "Perioden desc"


async def test_cbs_data_without_a_period_is_the_latest_one_of_one_frequency(fake):
    out = await data("37230ned", ["M000098"], {"RegioS": ["GM0363"]})
    assert "period: latest only (default); use last_n, since/until for more" in out.splitlines()
    assert "frequency: annual" in out  # the table has years and months: the years are counted
    assert "Perioden eq '2025JJ00'" in fake.obs_params["$filter"] and "2026MM08" not in fake.obs_params["$filter"]


async def test_cbs_flags_a_provisional_period(fake):
    out = await data("37230ned", ["M000098"], {"RegioS": ["GM0363"]}, since="2026")
    assert "|2026-08|933680|p" in out and "p = provisional (CBS status" in out
    assert "frequency: monthly" in out


async def test_data_rejects_unknown_measure_filter_and_overbroad_queries(fake):
    assert (await data("37230ned", ["M999"])).startswith("Error: Unknown measure 'M999'")
    assert (await data("37230ned", filters={"Nope": ["x"]})).startswith("Error: Unknown dimension")
    CATALOG[0]["ObservationCount"] = 5_000_000
    try:
        cbs.CATALOG.clear()
        out = await data("37230ned")
        assert out.startswith("Error: query too broad (~2,500,000 rows). Add filters on: RegioS, measures")
    finally:
        CATALOG[0]["ObservationCount"] = 1000


async def test_cbs_measures_are_a_filter(fake):
    out = await data("37230ned", filters={"Measures": ["m000098"], "RegioS": ["GM0363"]}, last_n=1)
    assert not out.startswith("Error")
    f = fake.obs_params["$filter"]
    assert "Measure eq 'M000098'" in f and "(RegioS eq 'GM0363')" in f


async def test_cbs_last_n_1_is_the_old_latest(fake):
    await data("37230ned", ["M000098"], {"RegioS": ["GM0363"]}, last_n=1)
    f = fake.obs_params["$filter"]
    assert "Perioden eq '2025JJ00'" in f and "2026MM08" not in f  # years: the table has annual periods
    assert fake.obs_params["$orderby"] == "Perioden desc"


async def test_cbs_last_n_takes_the_newest_periods_up_to_the_latest_with_data(fake):
    await data("37230ned", ["M000098"], {"RegioS": ["GM0363"]}, last_n=2)
    f = fake.obs_params["$filter"]
    assert "Perioden eq '2025JJ00'" in f and "2026MM08" not in f  # one frequency: only one year exists here


async def test_cbs_since_until_filter_periods(fake):
    flt = {"RegioS": ["GM0363"]}
    await data("37230ned", ["M000098"], flt, since="2026")  # a year bound covers the whole year
    f = fake.obs_params["$filter"]
    assert "Perioden eq '2026MM08'" in f and "2025JJ00" not in f
    await data("37230ned", ["M000098"], flt, since="2025", until="2025")
    f = fake.obs_params["$filter"]
    assert "Perioden eq '2025JJ00'" in f and "2026MM08" not in f
    await data("37230ned", ["M000098"], flt, since="2025-06", until="2026-12")
    f = fake.obs_params["$filter"]
    assert "Perioden eq '2026MM08'" in f and "2025JJ00" in f  # a month bound against a year: the year decides
    out = await data("37230ned", ["M000098"], flt, since="2030")
    assert out.startswith("Error: No periods of Perioden between 2030 and the end")


async def test_cbs_since_until_matching_too_many_periods_is_refused(fake, monkeypatch):
    many = [
        {"Identifier": f"{1900 + i // 12}MM{i % 12 + 1:02d}", "Title": "x", "Status": "Definitief"} for i in range(250)
    ]
    monkeypatch.setattr(sys.modules[__name__], "PERIODS", many)
    out = await data("37230ned", ["M000098"], {"RegioS": ["GM0363"]}, since="1900")
    assert out.startswith("Error: 250 periods of Perioden match since/until; max 200.")


async def test_cbs_time_arguments_conflict(fake):
    out = await data("37230ned", filters={"Perioden": ["2026MM08"]}, last_n=1)
    assert out == "Error: Use either last_n or a filter on Perioden, not both."
    out = await data("37230ned", last_n=1, since="2020")
    assert out == "Error: Use either last_n or since/until, not both."
    out = await data("37230ned", filters={"Perioden": ["2026MM08"]}, since="2020")
    assert out == "Error: Use either since/until or a filter on Perioden, not both."


def test_normalize_period():
    from europa_mcp.table import normalize_period as n

    assert [n(x) for x in ("2024JJ00", "2024KW01", "2024MM03")] == ["2024", "2024-Q1", "2024-03"]
    assert [n(x) for x in ("2024", "2024Q1", "2024M03", "2024-03", "2024-Q1")] == [
        "2024",
        "2024-Q1",
        "2024-03",
        "2024-03",
        "2024-Q1",
    ]
    assert n("2024MM13") == "2024MM13" and n("1995X00") == "1995X00"


async def test_unknown_table_and_vanished_table(fake):
    assert (await tool("describe", "00000xx", None)).startswith("Error: Unknown CBS table '00000xx'")
    ds = {"id": "99999NED"}
    with pytest.raises(cbs.UserError, match="no longer exists"):
        await cbs.ds_rows(ds, "Dimensions", {})


async def test_releases_join_catalogue_titles(fake):
    out = await cbs.cbs_releases(days=30)
    assert out.splitlines() == ["date|id|title", "2026-11-20 00:00|37230NED|Bevolkingsontwikkeling; regio per maand"]


async def test_odata_error_message_is_short():
    from europa_mcp.web import fetch_json

    msg = "The query specified in the URI is not valid. Could not find a property named 'Regio'."
    with respx.mock() as mock:
        mock.route(url__startswith=BASE).respond(400, json={"error": {"message": msg}})
        with pytest.raises(cbs.UserError, match=r"error 400: Could not find a property named 'Regio'\.$"):
            await fetch_json(BASE + "/x")


async def test_map_has_one_row_per_regular_table_with_titles_as_keywords(fake):
    rows = await mapping.build_cbs()
    assert [r["id"] for r in rows] == ["37230ned", "83625NED"]  # discontinued tables are left out
    first = rows[0]
    assert first["source"] == "CBS" and first["period"] == "1995 tot en met 2026" and first["updated"] == "2026-11-13"
    assert first["call"] == 'stats_describe("nl", "37230ned")'
    assert first["source"] in server.SOURCES
    assert "Levend geborenen" in first["keywords"] and "Regio's" in first["keywords"]


async def test_find_data_finds_dutch_tables_from_english_and_dutch_questions(fake):
    smap = SourceMap(":memory:", synonyms=server.all_synonyms())
    smap.replace("CBS", await mapping.build_cbs())
    for q in ("population", "births per municipality", "bevolking"):
        top = smap.search(q)[0]
        assert top["id"] == "37230ned", q
    assert smap.search("unemployment")[0]["id"] == "83625NED"
