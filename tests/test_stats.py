"""The shared stats_* tools: registry, country enum, agency rule, and a PxWeb office behind them."""

from __future__ import annotations

import pytest
from fastmcp import Client, FastMCP
from test_pxweb import SRC, call, fake, register_px  # noqa: F401  (fake: the mocked PxWeb server)

from europa_mcp import pxweb, server, stats
from europa_mcp.common import UserError

PX_CODES = {"se", "fi", "ee", "lv", "no", "si", "ch", "is", "hr", "cy", "mk", "md", "xk"}


@pytest.fixture(autouse=True)
def clean_connectors():
    saved = dict(stats.CONNECTORS)
    yield
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


async def test_the_four_tools_take_every_registered_country():
    async with Client(server.mcp) as c:
        tools = {t.name: t for t in await c.list_tools()}
    for name in ("stats_search", "stats_describe", "stats_codes", "stats_data"):
        enum = set(tools[name].inputSchema["properties"]["country"]["enum"])
        assert PX_CODES <= enum
    assert "SCB" in tools["stats_search"].description and "Eurostat only" in tools["stats_search"].description


def test_an_unknown_country_lists_the_valid_codes():
    stats.add(pxweb.PxConnector(SRC, "tst"))
    with pytest.raises(UserError, match=r"Unknown country 'zz'. Valid: .*tst"):
        stats.get("zz")


async def test_agency_with_a_country_other_than_eu_is_refused(fake):  # noqa: F811
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    out = await call(mcp, "stats_search", country="tst", query="population", agency="eurostat")
    assert out == "Error: agency only applies to country 'eu'."


async def test_pxweb_office_through_stats_search_matches_the_old_tool(fake):  # noqa: F811
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    out = await call(mcp, "stats_search", country="tst", query="unemployment")
    assert out == await pxweb.px_search(SRC, "unemployment") and out.startswith("id|title|updated\nUN01|")


async def test_a_filter_given_as_a_label_or_other_case_resolves(fake):  # noqa: F811
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    by_code = await call(mcp, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["00"]})
    by_label = await call(
        mcp, "stats_data", country="tst", dataset_id="POP001.px", filters={"region": ["whole COUNTRY"]}
    )
    assert by_code.splitlines()[:-1] == by_label.splitlines()[:-1] and "Error" not in by_code  # only query: differs
    bad = await call(mcp, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["atlantis"]})
    assert bad.startswith("Error: Unknown value 'atlantis'") and "stats_codes" in bad


async def test_since_and_until_select_the_periods_in_range(fake):  # noqa: F811
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    out = await call(
        mcp, "stats_data", country="tst", dataset_id="POP001.px", filters={"Region": ["00"]}, since="2024", until="2025"
    )
    assert "|2024|" in out and "|2025|" in out and "|2023|" not in out
    one = await call(mcp, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"]}, since="2026M09")
    assert "\n2026-09|" in one and "2026-08|" not in one
    whole_year = await call(mcp, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"]}, until="2026")
    assert "\n2026-08|" in whole_year and "\n2026-09|" in whole_year


async def test_since_with_last_n_is_refused(fake):  # noqa: F811
    mcp = FastMCP("t")
    register_px(mcp, SRC)
    out = await call(
        mcp, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"]}, since="2026M08", last_n=1
    )
    assert out == "Error: Use either last_n or since/until, not both."
    none = await call(mcp, "stats_data", country="tst", dataset_id="UN01", filters={"Group": ["A"]}, since="2030")
    assert none.startswith("Error: No periods of Month")


async def test_the_px_connector_describes_its_dimensions(fake):  # noqa: F811
    title, dims = await pxweb.PxConnector(SRC, "tst").dimensions("POP001.px", None)
    kinds = {d.id: d.kind for d in dims}
    assert title == "Population by region and sex" and kinds == {
        "Region": "geo",
        "Sex": "other",
        "ContentsCode": "measure",
        "Year": "time",
    }


def test_the_canonical_query_is_stable_under_order():
    a = stats.DataQuery("se", "T1", {"B": ["2", "1"], "A": ["x"]}, last_n=3)
    b = stats.DataQuery("se", "T1", {"A": ["x"], "B": ["1", "2"]}, last_n=3)
    assert a.canonical() == b.canonical() == "se:T1|A=x;B=1,2|last_n=3"


def test_every_real_pxweb_source_carries_its_country_code():
    import importlib

    for cc in sorted(PX_CODES):
        src = importlib.import_module(f"europa_mcp.countries.{cc}.source").SRC
        pkg = importlib.import_module(f"europa_mcp.countries.{cc}")
        assert src.code and src.code == pkg.CODE == cc
