"""Offline tests for the shared PxWeb connector and the countries built on it (se, fi, ee, lv, no, si, ch)."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
import respx
from fastmcp import FastMCP

from europa_mcp import pxweb, stats
from europa_mcp.pxweb import PxSource

BASE = "https://px.example/api/v1/en/db"
SYNONYMS = {"population": ("befolkning",), "unemployment": ("arbetslöshet",)}


def page(table_id: str) -> str:
    return f"https://px.example/pxweb/{table_id}"


SRC = PxSource(
    prefix="tst",
    name="TST",
    agency="Statistics Testland",
    country="Testland",
    local="Testish",
    base=BASE,
    licence="CC0 1.0, Statistics Testland",
    page=page,
    synonyms=SYNONYMS,
    aliases={"gothenburg": "goteborg"},
    min_interval=0.0,
)

LST = PxSource(
    prefix="lst",
    name="LST",
    agency="Statistics Listland",
    country="Listland",
    local="Listish",
    base=BASE,
    licence="CC BY 4.0, Statistics Listland",
    page=page,
    min_interval=0.0,
    listing=True,
    archive=lambda tid: "/OLD/" in f"/{tid}",
)
LISTING = [
    {
        "id": f"T{i:02d}.px",
        "path": "/NEW/pop",
        "title": f"T{i:02d} -- Population by area {i}, 2000-2025",
        "published": "2026-02-03T00:00:00",
    }
    for i in range(25)
] + [
    {
        "id": "OLD1.px",
        "path": "/OLD/pop",
        "title": "OLD1 -- Population by area, 1990-2000",
        "published": "2020-01-01T00:00:00",
    }
]

ROOT = [
    {"id": "POP", "type": "l", "text": "Population"},
    {"id": "EMP", "type": "l", "text": "Labour market"},
    {"id": "BAD", "type": "l", "text": "Broken folder"},
]
POP = [
    {
        "id": "POP001.px",
        "type": "t",
        "text": "POP001: Population by region and sex, 1990-2025",
        "updated": "2026-01-02T08:00:00",
    },
    {
        "id": "HH01.px",
        "type": "t",
        "text": "HH01: Gas prices for household consumers",
        "updated": "2026-03-04T00:00:00",
    },
    {"id": "HP01.px", "type": "t", "text": "HP01: House price index 2010Q1 - 2026Q2", "updated": "2026-02-01T00:00:00"},
]
EMP = [
    {
        "id": "UN01",
        "type": "t",
        "text": "Unemployment rate by group 2000M01 - 2026M09",
        "updated": "2026-05-06T00:00:00",
    }
]

TABLES = {
    "POP/POP001.px": {
        "title": "Population by region and sex",
        "variables": [
            {
                "code": "Region",
                "text": "region",
                "values": ["00", "01", "02", "03"],
                "valueTexts": ["..Whole country", "..Capital", "..Capital city", "Pirkanmaa"],
                "elimination": True,
            },
            {
                "code": "Sex",
                "text": "sex",
                "values": ["1", "2"],
                "valueTexts": ["Males", "Females"],
                "elimination": True,
            },
            {
                "code": "ContentsCode",
                "text": "observations",
                "values": ["P1", "P2"],
                "valueTexts": ["Population", "Population change"],
            },
            {
                "code": "Year",
                "text": "year",
                "values": ["2023", "2024", "2025"],
                "valueTexts": ["2023", "2024", "2025"],
                "time": True,
            },
        ],
    },
    "EMP/UN01": {
        "title": "Unemployment rate by group",
        "variables": [
            {"code": "Group", "text": "group", "values": ["A", "B", "C"], "valueTexts": ["Total", "Men", "Women"]},
            {
                "code": "Month",
                "text": "month",
                "values": ["2026M08", "2026M09"],
                "valueTexts": ["2026M08", "2026M09"],
                "time": True,
            },
        ],
    },
}


class Fake:
    """A tiny PxWeb server: lists folders, serves table metadata, answers POST queries."""

    def __init__(self) -> None:
        self.gets: list[str] = []
        self.posts: list[dict] = []
        self.bad = 400  # status of the folder that cannot be listed
        self.rate_limited = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1/en/db").strip("/")
        if request.method == "GET":
            self.gets.append(path)
            if self.rate_limited:
                return httpx.Response(429, headers={"Retry-After": "0"}, text="Too Many Requests")
            if request.url.params.get("query") == "*":
                return httpx.Response(200, json=LISTING)
            if path == "":
                return httpx.Response(200, json=ROOT)
            if path == "POP":
                return httpx.Response(200, json=POP)
            if path == "EMP":
                return httpx.Response(200, json=EMP)
            if path == "BAD":
                return httpx.Response(self.bad, text="Bad Request")
            if path in TABLES:
                return httpx.Response(200, json=TABLES[path])
            return httpx.Response(404, json={"error": "not found"})
        body = json.loads(request.content)
        self.posts.append(body)
        return self.answer(path, body)

    def answer(self, path: str, body: dict) -> httpx.Response:
        meta = TABLES[path]
        sel = {q["code"]: q["selection"] for q in body["query"]}
        required = [v["code"] for v in meta["variables"] if not v.get("elimination") and v["code"] not in sel]
        if required:
            return httpx.Response(400, text="Bad Request")
        if path == "POP/CODED.px":
            ps = ["50", "51"] if sel["PERIOD"]["filter"] != "top" else ["51"]
            ps = list(sel["PERIOD"]["values"]) if sel["PERIOD"]["filter"] == "item" else ps
            cols = [{"code": "PERIOD", "text": "Period", "type": "t"}] + [
                {"code": "x", "text": "x", "type": "c"}
            ] * len(sel["ContentsCode"]["values"])
            rows = [{"key": [p], "values": ["9"] * len(sel["ContentsCode"]["values"])} for p in ps]
            return httpx.Response(200, json={"columns": cols, "comments": [], "data": rows})
        if path == "EMP/UN01":
            months = ["2026M08", "2026M09"]
            top = int(sel["Month"]["values"][0]) if sel["Month"]["filter"] == "top" else None
            months = months[-top:] if top else sel["Month"]["values"]
            groups = sel["Group"]["values"]
            rows = [{"key": [g, m], "values": ["5.4" if g == "A" else ".."]} for g in groups for m in months]
            cols = [
                {"code": "Group", "text": "group", "type": "d"},
                {"code": "Month", "text": "month", "type": "t"},
                {"code": "Unemployment rate by group", "text": "Unemployment rate by group", "type": "c"},
            ]
            return httpx.Response(200, json={"columns": cols, "comments": [], "data": rows})
        years = ["2023", "2024", "2025"]
        sel_y = sel["Year"]
        years = years[-int(sel_y["values"][0]) :] if sel_y["filter"] == "top" else sel_y["values"]
        regions = sel["Region"]["values"] if "Region" in sel else None
        cols = [{"code": "Year", "text": "year", "type": "t"}]
        if regions:
            cols.insert(0, {"code": "Region", "text": "region", "type": "d"})
        # servers name the measure columns after the table, not the contents code: the code maps by position
        cols += [{"code": "Population by region and sex", "text": "Population by region and sex", "type": "c"}] * len(
            sel["ContentsCode"]["values"]
        )
        rows = []
        for r in regions or [None]:
            for y in years:
                values = [str(1000 + int(y) - 2000 + (int(r) if r else 0)), "-" if y == "2023" else "7"]
                rows.append({"key": ([r] if r else []) + [y], "values": values[: len(sel["ContentsCode"]["values"])]})
        return httpx.Response(200, json={"columns": cols, "comments": [], "data": rows})


@pytest.fixture
def fake():
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    pxweb._loading.clear()
    f = Fake()
    with respx.mock(assert_all_called=False) as mock:
        mock.route(url__startswith=BASE).mock(side_effect=f)
        yield f
    pxweb.CATALOG.clear()
    pxweb.META.clear()


@pytest.fixture(autouse=True)
def clean_connectors():
    saved = dict(stats.CONNECTORS)
    yield
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


def register_px(mcp: FastMCP, src: PxSource) -> None:
    """The fake office behind the shared tools, under its prefix as country code."""
    stats.add(pxweb.PxConnector(src, src.prefix))
    stats.register(mcp)


@pytest.fixture
def tools(fake):
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    return mcp


async def call(mcp: FastMCP, name: str, **args) -> str:
    from fastmcp import Client

    async with Client(mcp) as c:
        r = await c.call_tool(name, args, raise_on_error=False)
    return "".join(getattr(b, "text", "") for b in r.content)


# ---- catalogue --------------------------------------------------------------------------


async def test_catalogue_walk_skips_a_refused_folder_keeps_the_rest_and_is_cached_on_disk(fake):
    rows = await pxweb.catalog(SRC)
    assert [r["id"] for r in rows] == ["EMP/UN01", "POP/HH01.px", "POP/HP01.px", "POP/POP001.px"]
    assert rows[3]["path"] == "Population" and rows[3]["updated"] == "2026-01-02"
    assert rows[0]["short"] == "UN01" and rows[3]["short"] == "POP001.px"
    walked = len(fake.gets)
    pxweb.CATALOG.clear()  # a restart: the saved catalogue is used, the folder tree is not walked again
    again = await pxweb.catalog(SRC)
    assert [r["id"] for r in again] == [r["id"] for r in rows] and len(fake.gets) == walked


async def test_an_expired_saved_catalogue_answers_at_once_while_the_refresh_runs(fake, monkeypatch):
    import os

    from europa_mcp.common import cache_dir

    first = await pxweb.catalog(SRC)
    saved = cache_dir() / f"pxweb-{SRC.prefix}.json"
    old = saved.stat().st_mtime - 3 * 24 * 3600
    os.utime(saved, (old, old))  # three days old: past the 24 h limit
    pxweb.CATALOG.clear()
    walked = len(fake.gets)
    stale = await pxweb.catalog(SRC, wait=0.0)  # a tool call: no waiting for the refresh
    assert [r["id"] for r in stale] == [r["id"] for r in first]
    await asyncio.gather(*pxweb._loading.values())  # the background refresh finishes and saves a fresh copy
    assert len(fake.gets) > walked and saved.stat().st_mtime > old + 24 * 3600
    assert [r["id"] for r in await pxweb.catalog(SRC)] == [r["id"] for r in first]


@pytest.fixture
def instant(monkeypatch):
    """No real waiting: retries, throttles and the 429 pause finish at once."""
    real = asyncio.sleep

    async def quick(_delay, *a, **k):
        await real(0)

    monkeypatch.setattr(asyncio, "sleep", quick)
    monkeypatch.setattr(pxweb, "RATE_LIMIT_PAUSE", 0.0)


async def test_folders_that_failed_for_transient_reasons_are_retried_and_the_catalogue_is_not_saved(fake, instant):
    from europa_mcp.common import cache_dir

    fake.bad = 503
    rows = await pxweb.catalog(SRC)
    assert len(rows) == 4  # the other folders are still usable now
    assert pxweb.INCOMPLETE["tst"] == 1 and not (cache_dir() / "pxweb-tst.json").exists()
    assert fake.gets.count("BAD") >= 6  # three attempts, then one more try of the whole folder
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    assert "# 1 folders of the table list could not be read; the list may be incomplete" in await call(
        mcp, "stats_search", country="tst", query="unemployment"
    )


async def test_a_folder_the_server_refuses_for_good_is_skipped_without_marking_the_list_incomplete(fake):
    from europa_mcp.common import cache_dir

    await pxweb.catalog(SRC)  # BAD answers 400 every time
    assert not pxweb.INCOMPLETE["tst"] and (cache_dir() / "pxweb-tst.json").exists()


async def test_a_one_request_listing_replaces_the_walk_and_archived_tables_are_hidden_by_default(fake):
    mcp = FastMCP("t")
    register_px(mcp, LST)
    rows = await pxweb.catalog(LST)
    assert len(rows) == 26 and fake.gets == [""]  # one request, no folder walk
    old = next(r for r in rows if r["id"] == "OLD/pop/OLD1.px")
    assert old["archived"] == "1" and old["short"] == "OLD1.px" and old["updated"] == "2020-01-01"
    assert "OLD1" not in await call(mcp, "stats_search", country="lst", query="population")
    assert "OLD1.px|OLD1 -- Population by area, 1990-2000 [discontinued]|2020-01-01" in await call(
        mcp, "stats_search", country="lst", query="population", include_discontinued=True, limit=50
    )
    entries = await pxweb.map_entries(LST)
    assert len(entries) == 25 and all("OLD" not in e["id"] for e in entries)  # archives stay out of find_data


async def test_describe_marks_an_archived_table(fake):
    mcp = FastMCP("t")
    register_px(mcp, LST)
    TABLES["OLD/pop/OLD1.px"] = {"title": "Old", "variables": TABLES["EMP/UN01"]["variables"]}
    try:
        out = await call(mcp, "stats_describe", country="lst", dataset_id="OLD1")
    finally:
        del TABLES["OLD/pop/OLD1.px"]
    assert "status: discontinued (archive folder); prefer a current table" in out


async def test_a_rate_limited_interactive_call_says_so_and_pauses_the_source(fake, instant):
    fake.rate_limited = True
    t = pxweb.Throttle(0.0)
    with pytest.raises(pxweb.UserError, match="is limiting requests"):
        await pxweb.call(SRC, "POP/POP001.px")
    assert len(fake.gets) == 3  # web.fetch tried three times, our call once: no hammering
    t.block(0.0)


async def test_the_throttle_never_sends_more_than_the_per_minute_cap():
    t = pxweb.Throttle(0.0, per_minute=2)
    await t.wait()
    await t.wait()
    t._sent[0] -= 59.95  # the oldest request is 0.05 s from leaving the 60-second window
    start = asyncio.get_running_loop().time()
    await t.wait()
    assert asyncio.get_running_loop().time() - start >= 0.04


async def test_short_id_is_the_full_path_when_two_folders_hold_the_same_table():
    rows = pxweb.finish(
        [
            {"id": "A/X1", "title": "t", "path": "", "updated": ""},
            {"id": "B/X1", "title": "t", "path": "", "updated": ""},
            {"id": "B/Y2.px", "title": "t", "path": "", "updated": ""},
        ]
    )
    assert [r["short"] for r in rows] == ["A/X1", "B/X1", "Y2.px"]


async def test_a_slow_first_walk_answers_still_loading_and_keeps_walking(fake, monkeypatch):
    monkeypatch.setattr(pxweb, "CATALOG_WAIT", 0.01)
    real = pxweb.call

    async def slow(*a, **k):
        await asyncio.sleep(0.2)
        return await real(*a, **k)

    monkeypatch.setattr(pxweb, "call", slow)
    with pytest.raises(pxweb.UserError, match="still loading"):
        await pxweb.catalog(SRC, wait=0.01)
    rows = await pxweb.catalog(SRC, wait=None)  # the same walk finishes; nothing starts twice
    assert len(rows) == 4


async def test_throttle_spaces_requests():
    t = pxweb.Throttle(0.05)
    start = asyncio.get_running_loop().time()
    for _ in range(3):
        await t.wait()
    assert asyncio.get_running_loop().time() - start >= 0.09


# ---- search -----------------------------------------------------------------------------


async def test_search_matches_whole_words_so_house_prices_never_return_household_tables(tools):
    out = await call(tools, "stats_search", country="tst", query="house prices")
    assert out.splitlines()[:2] == ["id|title|updated", "HP01.px|HP01: House price index 2010Q1 - 2026Q2|2026-02-01"]
    assert "HH01" not in out  # 'household' is not 'house'


async def test_search_translates_local_words_and_says_when_only_some_words_match(tools):
    assert "POP001.px" in await call(tools, "stats_search", country="tst", query="befolkning")
    out = await call(tools, "stats_search", country="tst", query="population zebras")
    assert "# no table matches all the words; these match only some of them" in out
    assert (await call(tools, "stats_search", country="tst", query="zzzz")).startswith("No tables match 'zzzz'")
    assert (await call(tools, "stats_search", country="tst", query="the of")).startswith("Error: Give topic keywords")


async def test_search_uses_abbreviations_and_the_topic_folder(tools):
    assert "UN01" in await call(tools, "stats_search", country="tst", query="jobless")  # jobless → unemployment
    out = await call(tools, "stats_search", country="tst", query="gdp")
    assert out.startswith("No tables match")


# ---- describe / codes -------------------------------------------------------------------


async def test_describe_says_which_variables_are_required_optional_time_and_measures(tools):
    out = await call(tools, "stats_describe", country="tst", dataset_id="UN01")
    lines = out.splitlines()
    assert lines[0] == "UN01: Unemployment rate by group" and "updated: 2026-05-06" in lines
    assert "topic: Labour market" in lines
    assert "Group|group|3 (A=Total, B=Men, C=Women)|required: choose values (or '*' for all)" in lines
    assert "Month|month|2026M08, 2026M09|time: newest period by default, last_n=N for more" in lines
    pop = await call(
        tools, "stats_describe", country="tst", dataset_id="pop001"
    )  # case and the .px suffix do not matter
    assert "Region|region|4 (00=..Whole country, 01=..Capital, 02=..Capital city…)|optional: omitted" in pop
    assert "measures (code|text):" in pop and "P2|Population change" in pop


async def test_codes_ignores_hierarchy_dots_orders_exact_first_and_lists_time_newest_first(tools):
    out = await call(tools, "stats_codes", country="tst", dataset_id="POP001.px", dimension="region", query="capital")
    assert out.splitlines() == ["code|text", "01|..Capital", "02|..Capital city"]
    assert (await call(tools, "stats_codes", country="tst", dataset_id="POP001.px", dimension="Year")).splitlines()[
        1
    ] == "2025|2025"
    assert (
        await call(tools, "stats_codes", country="tst", dataset_id="POP001.px", dimension="Region", query="atlantis")
    ).startswith("No codes match")
    assert (await call(tools, "stats_codes", country="tst", dataset_id="POP001.px", dimension="nope")).startswith(
        "Error: Unknown variable 'nope'"
    )


# ---- data -------------------------------------------------------------------------------


async def test_pxweb_data_uses_the_shared_format(tools, fake):
    out = await call(tools, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["Capital"]})
    lines = out.splitlines()
    assert lines[0] == "POP001.px: Population by region and sex · TST · updated 2026-01-02"
    assert "fixed: Region=01 (..Capital)" in lines  # hierarchy dots kept in the label
    assert "ContentsCode|ContentsCode_label|period|value|flag" in lines
    assert "P1|Population|2025|1026|" in lines and "P2|Population change|2025|7|" in lines  # the latest period
    assert "period: latest only (default); use last_n, since/until for more" in lines
    assert "        · https://px.example/pxweb/POP/POP001.px" in lines
    assert "        · licence: CC0 1.0, Statistics Testland" in lines
    assert lines[-1] == 'query: stats_data("tst", "POP001.px", {"Region": ["01"]})'
    assert "omitted variables use the server default (normally the total): sex" in lines
    sent = {q["code"]: q["selection"] for q in fake.posts[-1]["query"]}
    assert sent["Year"] == {"filter": "top", "values": ["1"]} and sent["ContentsCode"]["values"] == ["P1", "P2"]
    assert "Sex" not in sent and fake.posts[-1]["response"] == {"format": "json"}


async def test_data_labels_measures_by_position_when_the_server_names_columns_after_the_table(tools):
    out = await call(tools, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["00"]}, last_n=2)
    assert "P1|Population|2025|1025|" in out and "P2|Population change|2025|7|" in out


async def test_data_omits_missing_symbols_and_counts_them(tools):
    out = await call(
        tools, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["00"], "Year": ["2023"]}
    )
    assert "P1|Population|2023|1023|" in out and "P2|Population change|2023||-" in out  # empty, never 0
    assert "flags: - = " in out


async def test_data_requires_a_choice_for_variables_that_cannot_be_omitted(tools):
    out = await call(tools, "stats_data", country="tst", dataset_id="UN01")
    assert out == (
        "Error: Choose values for: Group (group, 3 values). "
        'Look codes up with stats_codes("tst", dataset_id, "dimension"); \'*\' means all values.'
    )
    ok = await call(tools, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["Total"]}, last_n=1)
    assert "2026-09|5.4|" in ok and "omitted variables" not in ok


async def test_data_wildcard_star_selects_all_values_and_non_numeric_gaps_are_not_shown_as_numbers(tools):
    out = await call(tools, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["*"]}, last_n=1)
    assert "A|Total|2026-09|5.4|" in out  # the total is marked
    assert "B|Men|2026-09||.." in out and "C|Women|2026-09||.." in out  # '..' = not available: empty, not 0


async def test_data_refuses_unknown_ambiguous_and_over_broad_requests_before_asking_the_server(tools, fake):
    assert (await call(tools, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["Zzz"]})).startswith(
        "Error: Unknown value 'Zzz' for Group"
    )
    assert (await call(tools, "stats_data", country="tst", dataset_id="UN01", filters={"Nope": ["A"]})).startswith(
        "Error: Unknown variable"
    )
    assert (
        await call(tools, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"]}, last_n=1, limit=0)
    ).count("5.4") == 1
    both = await call(
        tools, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"], "Month": ["2026M08"]}, last_n=2
    )
    assert both == "Error: Use either last_n or a filter on Month, not both."
    posts = len(fake.posts)
    monkeypatched = pxweb.MAX_CELLS
    pxweb.MAX_CELLS = 3
    try:
        out = await call(
            tools, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["*"], "Year": ["*"]}
        )
    finally:
        pxweb.MAX_CELLS = monkeypatched
    assert out.startswith("Error: query too broad (~24 values, max 3)") and len(fake.posts) == posts


async def test_a_label_shared_by_two_codes_asks_for_the_code(fake):
    meta = {
        "title": "t",
        "variables": [
            {"code": "A", "text": "area", "values": ["1", "2"], "valueTexts": ["Riga", "Rīga"], "elimination": True}
        ],
    }
    var = {"code": "A", "text": "area", "values": ["1", "2"], "texts": ["Riga", "Rīga"], "elim": True, "time": False}
    with pytest.raises(pxweb.UserError, match="label of several codes in A \\(1, 2\\)"):
        pxweb.pick_values(SRC, var, ["riga"])
    assert meta  # the metadata shape the server sends


async def test_unknown_table_and_a_table_in_a_folder_the_walk_skipped(tools, fake):
    assert (await call(tools, "stats_describe", country="tst", dataset_id="nosuch")).startswith(
        "Error: Unknown TST table 'nosuch'"
    )
    TABLES["BAD/LOST.px"] = {"title": "Lost table", "variables": TABLES["EMP/UN01"]["variables"]}
    try:
        out = await call(tools, "stats_describe", country="tst", dataset_id="BAD/LOST.px")
    finally:
        del TABLES["BAD/LOST.px"]
    assert out.startswith("BAD/LOST.px: Lost table")


# ---- find_data map ----------------------------------------------------------------------


async def test_map_entries_have_period_updated_call_and_headline_marker(fake):
    rows = await pxweb.map_entries(SRC, {"UN01": "unemployment rate jobless"})
    by_id = {r["id"]: r for r in rows}
    un = by_id["EMP/UN01"]
    assert un["source"] == "TST" and un["period"] == "2000M01–2026M09" and un["updated"] == "2026-05-06"
    assert un["call"] == 'stats_describe("tst", "EMP/UN01")' and un["path"] == "TST > Labour market"
    assert un["keywords"] == "zqheadline unemployment rate jobless zqend"  # a headline key may be the short code
    rows = await pxweb.map_entries(SRC, {"EMP/UN01": "unemployment rate jobless"})  # or the full path
    assert next(r for r in rows if r["id"] == "EMP/UN01")["keywords"] == "zqheadline unemployment rate jobless zqend"
    assert next(r for r in rows if r["id"] == "POP/POP001.px")["keywords"] == ""
    assert pxweb.period_of("Population 1990-2025") == "1990–2025" and pxweb.period_of("No range here") == ""


def test_partial_matches_put_the_rare_word_first_so_unemployment_rate_is_not_interest_rates():
    rows = pxweb.finish(
        [
            {
                "id": f"IR{i}",
                "title": f"Interest rates on loans {i}",
                "path": "",
                "updated": "2026-11-27",
                "archived": "",
            }
            for i in range(6)
        ]
        + [
            {"id": "LFS", "title": "Labour force, unemployment", "path": "", "updated": "2026-11-25", "archived": ""},
            {"id": "BIRTH", "title": "Births", "path": "", "updated": "2026-01-01", "archived": ""},
        ]
    )
    hits, partial = pxweb.rank(rows, pxweb.query_groups(SRC, "unemployment rate"))
    assert partial and hits[0]["id"] == "LFS" and len(hits) == 7
    hits, partial = pxweb.rank(rows, pxweb.query_groups(SRC, "interest rates"))  # full matches keep their order
    assert not partial and [r["id"] for r in hits][:2] == ["IR0", "IR1"]


# ---- the countries ----------------------------------------------------------------------

PAGES = {
    "se": (
        "BE/BE0101/BE0101A/BefolkningNy",
        "https://www.statistikdatabasen.scb.se/pxweb/en/ssd/START__BE__BE0101__BE0101A/BefolkningNy/",
    ),
    "fi": ("vaerak/11rb.px", "https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/StatFin__vaerak/11rb.px/"),
    "ee": (
        "rahvastik/rahvastikunaitajad-ja-koosseis/rahvaarv-ja-rahvastiku-koosseis/RV0240.PX",
        "https://andmed.stat.ee/en/stat/rahvastik__rahvastikunaitajad-ja-koosseis__rahvaarv-ja-rahvastiku-koosseis/RV0240.PX",
    ),
    "lv": ("POP/IR/IRS/IRS010", "https://data.stat.gov.lv/pxweb/en/OSP_PUB/START__POP__IR__IRS/IRS010/"),
    "no": ("07459", "https://www.ssb.no/en/statbank/table/07459"),
    "si": ("05C4003S.px", "https://pxweb.stat.si/SiStatData/pxweb/en/Data/-/05C4003S.px"),
    "ch": (
        "px-x-0102010000_101/px-x-0102010000_101.px",
        "https://www.pxweb.bfs.admin.ch/pxweb/de/px-x-0102010000_101/px-x-0102010000_101/px-x-0102010000_101.px",
    ),
    "is": (
        "Ibuar/mannfjoldi/1_yfirlit/yfirlit_mannfjolda/MAN00101.px",
        "https://px.hagstofa.is/pxen/pxweb/en/Ibuar/Ibuar__mannfjoldi__1_yfirlit__yfirlit_mannfjolda/MAN00101.px/",
    ),
    "hr": (
        "Stanovništvo/Procjene stanovništva/SP31_2.px",
        "https://web.dzs.hr/PXWeb/pxweb/en/Stanovni%C5%A1tvo/Stanovni%C5%A1tvo__Procjene%20stanovni%C5%A1tva/SP31_2.px/",
    ),
    "cy": (
        "Population/Population/1820010E.px",
        "https://cystatdb.cystat.gov.cy/pxweb/en/8.CYSTAT-DB/8.CYSTAT-DB__Population__Population/1820010E.px/",
    ),
    "mk": (
        "Naselenie/Vitalna/100_Prirodno_Mk_ml.px",
        "https://makstat.stat.gov.mk/PXWeb/pxweb/en/MakStat/MakStat__Naselenie__Vitalna/100_Prirodno_Mk_ml.px/",
    ),
    "md": (
        "20 Populatia si procesele demografice/POP010/POPro/POP010100rcl.px",
        "https://statbank.statistica.md/PxWeb/pxweb/en/20%20Populatia%20si%20procesele%20demografice/20%20Populatia%20si%20procesele%20demografice__POP010__POPro/POP010100rcl.px",
    ),
    "xk": (
        "Population/Estimate, projection and structure of population/Population estimate/tab03.px",
        "https://askdata.rks-gov.net/pxweb/en/ASKdata/ASKdata__Population__Estimate%2C%20projection%20and%20structure%20of%20population__Population%20estimate/tab03.px/",
    ),
}
LICENCES = {
    "se": "CC0 1.0",
    "fi": "CC BY 4.0",
    "ee": "CC BY-SA 4.0",
    "lv": "CC BY 4.0",
    "no": "CC BY 4.0",
    "si": "Statistical Office of the Republic of Slovenia (SURS)",
    "ch": "Must provide the source: Swiss Federal Statistical Office (BFS)",
    "is": "CC BY 4.0",
    "hr": "Croatian Bureau of Statistics",
    "cy": "CYSTAT is acknowledged as the source",
    "mk": "State Statistical Office of the Republic of North Macedonia (MakStat database)",
    "md": "CC BY 4.0",
    "xk": "no copyright is declared",
}


@pytest.mark.parametrize("cc", ["se", "fi", "ee", "lv", "no", "si", "ch", "is", "hr", "cy", "mk", "md", "xk"])
def test_each_country_is_wired_to_its_office(cc):
    import importlib

    pkg = importlib.import_module(f"europa_mcp.countries.{cc}")
    src = importlib.import_module(f"europa_mcp.countries.{cc}.source").SRC
    table, url = PAGES[cc]
    assert src.page(table) == url
    assert LICENCES[cc] in src.licence
    # English titles, except Switzerland: most of its cubes exist in German only
    assert src.base.startswith("https://") and (
        "/en/" in src.base + "/" or (cc == "ch" and src.base.endswith("/v1/de"))
    )
    assert pkg.CODE == cc and src.name in pkg.HINTS["sources"] and src.name in pkg.map_builders()
    assert pkg.HINTS["headline"][src.name], "the most-asked tables must be marked headline"
    assert all(len(v) >= 1 for v in pkg.SYNONYMS.values())
    assert all(w == w.strip() and " " not in w for v in pkg.SYNONYMS.values() for w in v), "single words only"
    # a local word and its English term reach the same group both ways
    assert pxweb.query_groups(src, "population") and pxweb.query_groups(src, next(iter(pkg.SYNONYMS["population"])))


def test_sweden_and_finland_are_throttled_to_their_published_limits():
    from europa_mcp.countries.fi.source import SRC as FI
    from europa_mcp.countries.se.source import SRC as SE

    assert SE.min_interval >= 1.0 and SE.per_minute <= 58  # 10 calls per 10 seconds
    assert FI.per_minute <= 30 and FI.listing  # Statistics Finland answers 429 above ~30 a minute


def test_archives_are_recognised_where_the_offices_keep_discontinued_tables():
    from europa_mcp.countries.ee.source import SRC as EE
    from europa_mcp.countries.lv.source import SRC as LV

    assert EE.archive("Lepetatud_tabelid/Majandus. Arhiiv/TS40.PX") and not EE.archive("majandus/turism/TU17.PX")
    assert LV.archive("POP/ID/A_ID/IMS040") and not LV.archive("POP/ID/IDS/IDS010m")


async def test_a_table_with_many_measures_asks_which_ones_instead_of_dumping_them_all(fake):
    many = {
        "title": "Key figures",
        "variables": [
            {
                "code": "ContentsCode",
                "text": "information",
                "values": [f"M{i}" for i in range(8)],
                "valueTexts": [f"Measure {i}" for i in range(8)],
            },
            {"code": "Year", "text": "year", "values": ["2025"], "valueTexts": ["2025"], "time": True},
        ],
    }
    TABLES["POP/KEY.px"] = many
    pxweb.META.clear()
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    try:
        out = await call(mcp, "stats_data", country="tst", dataset_id="POP/KEY.px")
        assert (
            out == "Error: Choose values for: ContentsCode (information, 8 measures). "
            'Look codes up with stats_codes("tst", dataset_id, "dimension"); \'*\' means all values.'
        )
        desc = await call(mcp, "stats_describe", country="tst", dataset_id="POP/KEY.px")
        assert "ContentsCode|information|8|measures: required, choose some (more than 6; '*' = all)" in desc
    finally:
        del TABLES["POP/KEY.px"]


async def test_a_table_caveat_is_printed_with_describe_and_data(fake):
    noted = PxSource(**{**SRC.__dict__, "note": lambda tid: "values are rounded" if tid.endswith("POP001.px") else ""})
    mcp = FastMCP("t")
    register_px(mcp, noted)
    assert "note: values are rounded" in await call(mcp, "stats_describe", country="tst", dataset_id="POP001.px")
    out = await call(mcp, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["00"]})
    assert "note: values are rounded" in out.splitlines() and out.index("note: values are rounded") < out.index(
        "source: "
    )
    assert "note:" not in await call(mcp, "stats_describe", country="tst", dataset_id="UN01")


SSB_LISTING = [  # Norway: menu ids, one table in several folders, closed series marked in the title
    {
        "id": "NY3026",
        "path": "/be/be01/folkemengde/SBMENU6924",
        "title": "07459: Population, by sex and one-year age groups  (M) 1986 - 2026",
        "published": "2026-02-25T08:00:00",
    },
    {
        "id": "NY3026",
        "path": "/in/in03/folkemengde/SBMENU6924",
        "title": "07459: Population, by sex and one-year age groups  (M) 1986 - 2026",
        "published": "2026-02-25T08:00:00",
    },
    {
        "id": "KPI1",
        "path": "/pp/pp01/kpi/SBMENU1",
        "title": "03013: Consumer Price Index, by consumption group (2015=100) (closed series) 1979M01 - 2025M12",
        "published": "2026-01-09T08:00:00",
    },
    {
        "id": "OV1",
        "path": "/tr04/x/SBMENU2",
        "title": "14162: Guest nights, by type of accommodation and country of residence (C) 2016M01 - 2026M10",
        "published": "2026-12-03T08:00:00",
    },
] + [
    {"id": f"F{i}", "path": "/al/al03", "title": f"{20000 + i}: Filler table {i} 2000 - 2025", "published": ""}
    for i in range(20)
]


async def test_norway_lists_tables_by_number_once_with_topic_regions_and_closed_series():
    from europa_mcp.countries.no.source import SRC as NO

    src = PxSource(**{**NO.__dict__, "base": BASE, "min_interval": 0.0, "per_minute": 0})
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    pxweb._loading.clear()
    meta = {
        "title": "07459: Population, by region, sex, age, contents and year",
        "variables": TABLES["EMP/UN01"]["variables"],
    }
    with respx.mock(assert_all_called=False) as mock:
        mock.get(url__startswith=BASE + "?").mock(return_value=httpx.Response(200, json=SSB_LISTING))
        mock.get(BASE + "/07459").mock(return_value=httpx.Response(200, json=meta))
        rows = {r["id"]: r for r in await pxweb.catalog(src)}
        assert len(rows) == 23 and "07459" in rows  # the table number, once, though it sits in two folders
        assert rows["07459"]["path"] == "Population > by region: municipality" and not rows["07459"]["archived"]
        assert rows["14162"]["path"] == "Transport and tourism > by region: county"
        assert rows["03013"]["archived"] == "1"  # '(closed series)' in the title
        mcp = FastMCP("t")
        register_px(mcp, src)
        out = await call(mcp, "stats_describe", country="ssb", dataset_id="7459")  # the leading zero may be left out
        assert out.startswith("07459: Population, by region")  # the number is not printed twice
        assert [e["id"] for e in await pxweb.map_entries(src)].count("03013") == 0
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    assert NO.per_minute <= 40 and NO.listing  # SSB: x-ratelimit-policy 40;w=60s


def test_slovenia_topics_come_from_the_table_code_and_the_test_matrix_is_hidden():
    from europa_mcp.countries.si.source import SRC as SI

    assert SI.topic({"id": "05C4003S.px", "path": ""}) == "Population, census and housing"
    assert (
        SI.topic({"id": "0400608S.px"}) == "Prices and inflation" and SI.topic({"id": "H281S.px"}) == "Key indicators"
    )
    assert SI.topic({"id": "99X.px"}) == ""
    assert SI.listing and SI.kept == ("-",)
    # a test matrix is not a discontinued table: it is left out of the catalogue, not marked archived
    assert SI.hidden("AA00001S.px") and not SI.hidden("05C4003S.px") and not SI.archive("AA00001S.px")


async def test_hidden_tables_are_left_out_of_the_listing_and_the_saved_catalogue():
    src = PxSource(**{**SRC.__dict__, "prefix": "hid", "listing": True, "hidden": lambda t: t.startswith("AA")})
    listing = [{"id": f"T{i:02}.px", "path": "", "title": f"Table {i}", "published": "2026-01-01"} for i in range(25)]
    listing.append({"id": "AA00001S.px", "path": "", "title": "Test matrix", "published": "2026-01-01"})
    pxweb.CATALOG.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(url__startswith=BASE + "?").mock(return_value=httpx.Response(200, json=listing))
        rows = await pxweb.catalog(src)
    assert len(rows) == 25 and not any(r["id"].startswith("AA") for r in rows)
    from europa_mcp.common import cache_dir

    saved = [{**r, "id": "AA9.px"} for r in rows[:1]] + rows[1:]  # a catalogue saved before the rule
    (cache_dir() / "pxweb-hid.json").write_text(json.dumps(saved), "utf-8")
    assert [r["id"] for r in pxweb.read_cache(src)] == [r["id"] for r in rows[1:]]
    pxweb.CATALOG.clear()


async def test_a_listing_per_database_keys_tables_by_database_and_walks_a_database_without_one():
    """Croatia: the root lists databases and each one lists its own tables; one database refuses the listing
    (400), so its folders are walked and its tables are not lost."""
    src = PxSource(**{**SRC.__dict__, "prefix": "dbl", "listing": False, "db_listing": True, "min_interval": 0.0})
    prices = [
        {"id": f"P{i:02}.px", "path": "/Indices/Monthly", "title": f"Prices {i}", "published": "2026-11-01"}
        for i in range(15)
    ]
    people = [
        {"id": f"S{i:02}.px", "path": "/Estimates", "title": f"People {i}", "published": "2026-10-01"}
        for i in range(10)
    ]
    pxweb.CATALOG.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(BASE).mock(
            return_value=httpx.Response(200, json=[{"dbid": d, "text": d} for d in ("Prices", "Old census", "People")])
        )
        mock.get(url__startswith=BASE + "/Prices?").mock(return_value=httpx.Response(200, json=prices))
        mock.get(url__startswith=BASE + "/Old%20census?").mock(return_value=httpx.Response(400))
        mock.get(BASE + "/Old%20census").mock(
            return_value=httpx.Response(200, json=[{"id": "C01.px", "type": "t", "text": "Farms 2003"}])
        )
        mock.get(url__startswith=BASE + "/People?").mock(return_value=httpx.Response(200, json=people))
        rows = await pxweb.catalog(src)
    assert len(rows) == 26 and any(r["id"] == "Old census/C01.px" for r in rows)
    first = next(r for r in rows if r["id"] == "Prices/Indices/Monthly/P00.px")
    assert first["path"] == "Indices > Monthly" and first["updated"] == "2026-11-01"
    pxweb.CATALOG.clear()


async def test_a_folder_walk_keys_tables_like_the_listing_and_keeps_a_table_in_two_folders_once():
    """Norway's listing can fail: the walk then names tables by number too, so stats_describe("no", "07459") and the
    headline hints still match, and a table that sits in two folders is one row."""
    from europa_mcp.countries.no.source import SRC as NO

    src = PxSource(**{**NO.__dict__, "prefix": "ssbw", "base": BASE, "listing": False, "min_interval": 0.0})
    title = "07459: Population, by sex and one-year age groups (M) 1986 - 2026"
    pxweb.CATALOG.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(BASE).mock(
            return_value=httpx.Response(
                200,
                json=[
                    {"id": "be", "type": "l", "text": "Population"},
                    {"id": "in", "type": "l", "text": "Immigration"},
                ],
            )
        )
        for folder in ("be", "in"):
            mock.get(f"{BASE}/{folder}").mock(
                return_value=httpx.Response(200, json=[{"id": "07459", "type": "t", "text": title}])
            )
        rows = await pxweb.walk_folders(src)
    assert [r["id"] for r in rows] == ["07459"]
    assert rows[0]["path"] == "Population > by region: municipality"


def test_periods_sort_by_number_so_month_ten_comes_after_month_nine():
    months = [f"2025M{m}" for m in range(1, 13)]
    assert sorted(months, key=pxweb.period_key)[-2:] == ["2025M11", "2025M12"]
    assert sorted(["2027Q1", "2026Q4", "2026Q3"], key=pxweb.period_key) == ["2026Q3", "2026Q4", "2027Q1"]
    assert sorted(["2025", "2024", "2026"], key=pxweb.period_key) == ["2024", "2025", "2026"]


async def test_an_inferred_month_variable_asks_for_the_newest_months_and_nil_is_a_value():
    """One-digit months: the newest two of 2025M1…2025M12 are M11 and M12 (not M8, M9), and the answer lists the
    newest first. '-' (nil) is kept in the table as a value and explained, not dropped as a gap."""
    src = PxSource(
        **{
            **SRC.__dict__,
            "prefix": "mon",
            "time_codes": ("Monat",),
            "symbols": {"-": "nil", "..": "not available"},
            "kept": ("-",),
        }
    )
    months = [f"2025M{m}" for m in range(1, 13)]
    meta = {
        "title": "Guest nights",
        "variables": [
            {"code": "R", "text": "region", "values": ["1", "2"], "valueTexts": ["East", "West"]},
            {"code": "Monat", "text": "Monat", "values": months, "valueTexts": months},
        ],
    }
    answer = {
        "columns": [
            {"code": "R", "text": "region", "type": "d"},
            {"code": "Monat", "text": "Monat", "type": "d"},
            {"code": "N", "text": "Guest nights", "type": "c"},
        ],
        "data": [
            {"key": ["1", "2025M11"], "values": ["5"]},
            {"key": ["1", "2025M12"], "values": ["7"]},
            {"key": ["2", "2025M12"], "values": ["-"]},
            {"key": ["2", "2025M11"], "values": [".."]},
        ],
    }
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(BASE).mock(return_value=httpx.Response(200, json=[{"id": "G1", "type": "t", "text": "Guest nights"}]))
        mock.get(BASE + "/G1").mock(return_value=httpx.Response(200, json=meta))
        post = mock.post(BASE + "/G1").mock(return_value=httpx.Response(200, json=answer))
        mcp = FastMCP("t")
        register_px(mcp, src)
        out = await call(mcp, "stats_data", country="mon", dataset_id="G1", filters={"R": ["*"]}, last_n=2)
        sent = json.loads(post.calls.last.request.content)
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    month = next(q for q in sent["query"] if q["code"] == "Monat")
    assert month["selection"] == {"filter": "item", "values": ["2025M11", "2025M12"]}
    assert "1|East|region|2025-11|5|" in out and "2|West|region|2025-12|0|-" in out  # nil is a value, with its symbol
    assert "2|West|region|2025-11||.." in out  # a gap is empty with its symbol, never 0
    assert "- = nil" in out and ".. = not available" in out


async def test_quality_flags_are_printed_apart_and_every_symbol_is_explained():
    """Slovenia: '22 M' is 22, a less reliable estimate (not 22 million); 'N' and 'z' cells are not values."""
    src = PxSource(
        **{
            **SRC.__dict__,
            "prefix": "sym",
            "symbols": {"M": "less reliable estimate, use with caution", "N": "too unreliable", "z": "confidential"},
        }
    )
    meta = {
        "title": "Unemployed",
        "variables": [
            {
                "code": "R",
                "text": "region",
                "values": ["1", "2", "3", "4"],
                "valueTexts": ["East", "West", "North", "South"],
            },
            {"code": "Q", "text": "quarter", "values": ["2026Q2"], "valueTexts": ["2026Q2"], "time": True},
        ],
    }
    answer = {
        "columns": [
            {"code": "R", "text": "region", "type": "d"},
            {"code": "Q", "text": "quarter", "type": "t"},
            {"code": "Unemployed", "text": "Unemployed", "type": "c"},
        ],
        "data": [
            {"key": ["1", "2026Q2"], "values": ["22 M"]},
            {"key": ["2", "2026Q2"], "values": ["4.6 M"]},
            {"key": ["3", "2026Q2"], "values": ["N"]},
            {"key": ["4", "2026Q2"], "values": ["z"]},
        ],
    }
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(BASE + "/U1").mock(return_value=httpx.Response(200, json=meta))
        root = [{"id": "U1", "type": "t", "text": "Unemployed", "updated": "2026-09-09T00:00:00"}]
        mock.get(BASE).mock(return_value=httpx.Response(200, json=root))
        mock.post(BASE + "/U1").mock(return_value=httpx.Response(200, json=answer))
        mcp = FastMCP("t")
        register_px(mcp, src)
        out = await call(mcp, "stats_data", country="sym", dataset_id="U1", filters={"R": ["*"]})
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    assert "1|East|region|2026-Q2|22|M" in out and "2|West|region|2026-Q2|4.6|M" in out and "22 M" not in out
    assert "3|North|region|2026-Q2||N" in out and "4|South|region|2026-Q2||z" in out
    assert "flags: M = less reliable estimate, use with caution; N = too unreliable; z = confidential" in out
    assert pxweb.FLAGGED.match("12.2 M") and not pxweb.FLAGGED.match("2026M10") and not pxweb.FLAGGED.match("M 12")


def test_sweden_warns_about_the_cell_key_method_only_on_ckm_tables():
    from europa_mcp.countries.se.source import SRC as SE

    assert "randomly adjusted by up to ±3" in SE.note("BE/BE0101/BE0101A/BefolkManadCKM")
    assert "totals may not equal" in SE.note("BE/BE0101/BE0101H/FoddaKCKM")
    assert SE.note("BE/BE0101/BE0101A/BefolkningNy") == ""


async def test_switzerland_walks_one_database_per_cube_and_finds_the_unflagged_year():
    """The Swiss root lists databases ({'dbid'}), each holding one cube, and its cubes flag no time variable:
    'Jahr' is recognised by code and values, and the newest years are asked for by name. '1620020( )' is an
    uncertain value, printed '(1620020)'; 'X' is withheld."""
    from europa_mcp.countries.ch.source import SRC as CH
    from europa_mcp.countries.ch.source import page as ch_page

    src = PxSource(**{**CH.__dict__, "prefix": "chx", "base": BASE, "min_interval": 0.0, "per_minute": 0})
    db, cube = "px-x-0103010000_101", "px-x-0103010000_101.px"
    meta = {
        "title": "Ständige Wohnbevölkerung nach Kanton und Jahr",
        "variables": [
            {"code": "Kanton", "text": "Kanton", "values": ["0", "1"], "valueTexts": ["Schweiz", "Zürich"]},
            {
                "code": "Jahr",
                "text": "Jahr",
                "values": ["2023", "2024", "2025"],
                "valueTexts": ["2023", "2024", "2025"],
            },
        ],
    }
    answer = {
        "columns": [
            {"code": "Kanton", "text": "Kanton", "type": "d"},
            {"code": "Jahr", "text": "Jahr", "type": "d"},
            {"code": "Wohnbev", "text": "Ständige Wohnbevölkerung", "type": "c"},
        ],
        "data": [
            {"key": ["1", "2024"], "values": ["1620020( )"]},
            {"key": ["1", "2025"], "values": ["1641113"]},
            {"key": ["0", "2025"], "values": ["X"]},
        ],
    }
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    pxweb._loading.clear()
    with respx.mock(assert_all_called=False) as mock:
        mock.get(BASE).mock(return_value=httpx.Response(200, json=[{"dbid": db, "text": db}]))
        mock.get(f"{BASE}/{db}").mock(
            return_value=httpx.Response(
                200, json=[{"id": cube, "type": "t", "text": meta["title"], "updated": "2026-08-27T09:00:00"}]
            )
        )
        mock.get(f"{BASE}/{db}/{cube}").mock(return_value=httpx.Response(200, json=meta))
        post = mock.post(f"{BASE}/{db}/{cube}").mock(return_value=httpx.Response(200, json=answer))
        rows = await pxweb.walk_folders(src)
        mcp = FastMCP("t")
        register_px(mcp, src)
        described = await call(mcp, "stats_describe", country="chx", dataset_id="0103010000_101")
        out = await call(mcp, "stats_data", country="chx", dataset_id=cube, filters={"Kanton": ["1"]}, last_n=2)
        sent = json.loads(post.calls.last.request.content)
    pxweb.CATALOG.clear()
    pxweb.META.clear()
    assert [(r["id"], r["path"]) for r in rows] == [(f"{db}/{cube}", "Population")]
    assert "Jahr" in described and "2023" in described and "2025" in described
    year = next(q for q in sent["query"] if q["code"] == "Jahr")
    assert year["selection"] == {"filter": "item", "values": ["2024", "2025"]}
    assert "1|Zürich|region|2025|1641113|" in out and "1|Zürich|region|2024|1620020|( )" in out
    assert "0|Schweiz|aggregate|2025||X" in out
    assert "( ) = statistically uncertain value" in out and "X = not given for data protection reasons" in out
    assert ch_page(f"{db}/{cube}") == f"https://www.pxweb.bfs.admin.ch/pxweb/de/{db}/{db}/{cube}"


def test_a_dimension_is_a_geography_by_its_name_as_a_whole_word_not_a_substring():
    var = {"time": False, "contents": False}
    assert pxweb.dimension_kind({**var, "code": "Reg", "text": "Region of residence"}) == "geo"
    assert pxweb.dimension_kind({**var, "code": "F", "text": "Area of study"}) == "other"
    assert pxweb.dimension_kind({**var, "code": "G", "text": "Geographical origin of sales"}) == "other"


def coded_table(
    texts: list[str], codes: tuple[str, ...] = ("50", "51"), years: tuple[str, ...] = ("2024", "2025")
) -> dict:
    return {
        "title": "Coded periods",
        "variables": [
            {
                "code": "ContentsCode",
                "text": "measure",
                "values": ["A", "B"],
                "valueTexts": texts,
            },
            {"code": "PERIOD", "text": "Period", "values": list(codes), "valueTexts": list(years), "time": True},
        ],
    }


async def test_a_time_variable_with_index_codes_shows_its_labels_as_the_period(fake):
    TABLES["POP/CODED.px"] = coded_table(["Total (000's)", "Males (000's)"])
    pxweb.META.clear()
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    try:
        out = await call(mcp, "stats_data", country="tst", dataset_id="POP/CODED.px", filters={"ContentsCode": ["*"]})
        assert "2025" in out and "51" not in out
        out = await call(
            mcp, "stats_data", country="tst", dataset_id="POP/CODED.px", filters={"ContentsCode": ["*"]}, last_n=2
        )
        assert "2024" in out and "2025" in out and "50" not in out
        assert fake.posts[-1]["query"][1]["selection"]["values"] == ["50", "51"]
        out = await call(
            mcp, "stats_data", country="tst", dataset_id="POP/CODED.px", filters={"ContentsCode": ["*"]}, since="2025"
        )
        assert "2025" in out and "2024" not in out
        assert fake.posts[-1]["query"][1]["selection"]["values"] == ["51"]
        assert "thousands" in out
    finally:
        del TABLES["POP/CODED.px"]


async def test_round_2_on_index_coded_periods_confirms_the_newest_year(fake):
    from europa_mcp import confirm, round2

    TABLES["POP/CODED.px"] = coded_table(
        ["Total (000's)", "Males"], ("8", "9", "10", "51"), ("2022", "2023", "2024", "2025")
    )
    pxweb.META.clear()
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    try:
        _, dims = await stats.CONNECTORS["tst"].dimensions("POP/CODED.px", None)
        assert confirm.period_codes(dims) == ["2022", "2023", "2024", "2025"]
        for years, want in (("latest", ["2025"]), ("last_5", ["2022", "2023", "2024", "2025"])):
            item = round2.AnswerItem(
                country="tst", dataset_id="POP/CODED.px", years=years, filters={"ContentsCode": ["*"]}
            )
            q = confirm.resolve_dims(round2.query_for(item, dims), dims)
            out = await call(
                mcp,
                "stats_data",
                country="tst",
                dataset_id="POP/CODED.px",
                filters=q.filters,
                since=q.since,
                until=q.until,
                last_n=q.last_n,
            )
            assert out and "Bad Request" not in out and want[-1] in out, (years, out)
            assert want[0] in out
        desc = await call(mcp, "stats_describe", country="tst", dataset_id="POP/CODED.px")
        assert "2022…2025" in desc
        codes = await call(mcp, "stats_codes", country="tst", dataset_id="POP/CODED.px", dimension="PERIOD")
        assert codes.splitlines()[1].startswith("51|2025")
    finally:
        del TABLES["POP/CODED.px"]


async def test_scale_only_when_every_measure_label_states_it(fake):
    TABLES["POP/CODED.px"] = coded_table(["Total (000's)", "Males"])
    pxweb.META.clear()
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    try:
        out = await call(mcp, "stats_data", country="tst", dataset_id="POP/CODED.px", filters={"ContentsCode": ["*"]})
        assert "thousands" not in out
    finally:
        del TABLES["POP/CODED.px"]


def test_parens_unit_reads_thousand_markers():
    from europa_mcp.table import parens_unit

    for t in ("Total (000's)", "Total (000s)", "Total ('000)", "Total ('000s)"):
        assert parens_unit(t)[1] == "thousands", t
    assert parens_unit("Rate (15-64)") == ("", "")
