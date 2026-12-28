"""Smoke tests against the real APIs. Run with: uv run pytest -m live (CI runs them nightly)."""

import pytest
from fastmcp import Client

from europa_mcp import server, web
from europa_mcp.countries import COUNTRIES
from europa_mcp.sourcemap import SourceMap

pytestmark = pytest.mark.live


@pytest.fixture(autouse=True)
async def close_http_client():
    """Each test has its own event loop; a client left open by a failed test must not leak into the next."""
    yield
    await web.aclose()


def observed(out: str) -> list[float]:
    """The values of a stats_data answer (the shared format: the column before `flag`, rows up to `rows: n of N`)."""
    lines = out.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.endswith("|value|flag") or ln == "value|flag") + 1
    end = next(i for i, ln in enumerate(lines) if ln.startswith("rows: "))
    rows = [ln.split("|") for ln in lines[start:end] if "|" in ln]  # skips the `flags:` legend
    return [float(r[-2]) for r in rows if r[-2]]


def data_lines(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if not ln.startswith(("#", "source:"))]


async def test_eu_apis_end_to_end():
    """One real call per EU API; each must answer compactly and cite its source."""
    async with Client(server.mcp) as c:

        async def text(name, **args):
            r = await c.call_tool(name, args, raise_on_error=False)
            out = "".join(getattr(b, "text", "") for b in r.content)
            assert not out.startswith("Error"), f"{name}: {out[:300]}"
            assert len(out) < 8000, f"{name} response too large (~{len(out) // 4} tokens)"
            return out

        assert "prc_hpi_q" in await text("stats_search", country="eu", query="house price index")
        out = await text(
            "stats_data",
            country="eu",
            dataset_id="prc_hpi_q",
            last_n=1,
            filters={"geo": ["NL"], "purchase": ["TOTAL"], "unit": ["I15_Q"]},
        )
        assert 100 < observed(out)[-1] < 500
        assert any(
            ln.startswith("        · https://ec.europa.eu/eurostat/databrowser/view/") for ln in out.splitlines()
        )
        for agency in ("empl", "grow", "taxud"):
            r = await c.call_tool(
                "stats_search", {"country": "eu", "query": "", "agency": agency, "limit": 1}, raise_on_error=False
            )
            out = "".join(getattr(b, "text", "") for b in r.content)
            if "unreadable response" in out:  # upstream outage (DG EMPL serves HTML errors at times)
                continue
            assert "|" in out and not out.startswith("Error"), out[:200]
        assert "pigmeat/prices" in await text("agri_endpoints", query="pig")
        assert "|NL|" in await text("ep_meps", country="NL")
        assert "dataportaal" in await text("dataeu_search", query="cbs", country="nl", limit=3)
        assert "|" in await text("dataeu_search", query="air quality", sort="newest", limit=3)

        # Preview the first CSV that a publisher actually serves (some links are always dead).
        found = await text("dataeu_search", query="population", format="CSV", min_quality="good", limit=10)
        previews = []
        for ds in [ln.split("|")[0] for ln in data_lines(found)[1:]]:
            r = await c.call_tool("dataeu_preview", {"dataset_id": ds, "limit": 3}, raise_on_error=False)
            previews.append("".join(getattr(b, "text", "") for b in r.content))
            if not previews[-1].startswith("Error"):
                break
        assert "source: data.europa.eu" in previews[-1] and "\nquery: dataeu_preview(" in previews[-1], previews


async def test_find_data_ranks_headline_datasets_first(tmp_path, monkeypatch):
    builders = {name: fn for c in COUNTRIES for name, fn in c.map_builders().items()}
    smap = SourceMap(tmp_path / "map.db", synonyms=server.all_synonyms(), builders=builders)
    await smap.build()
    assert smap.count("Eurostat") > 5000
    assert "zqheadline" in smap.db.execute("SELECT keywords FROM entries WHERE id='une_rt_m'").fetchone()[0]
    monkeypatch.setattr(server, "SOURCE_MAP", smap)

    def top(q):  # what find_data shows first: the EU sources lead unless a country is named
        return server.ranked_matches(q, None, 4, 10)[0]["id"]

    assert top("unemployment rate") in ("une_rt_m", "une_rt_a", "une_rt_q", "tps00203", "teilm020")
    assert top("inflation") in ("prc_hicp_minr", "prc_hicp_aind")
    assert top("population by region").startswith(("demo_r_", "tgs"))  # metabase breakdowns
    await web.aclose()


async def test_cbs_end_to_end():
    """The Netherlands: find a table, look up codes, fetch values; each answer cites CBS."""
    async with Client(server.mcp) as c:

        async def text(name, **args):
            r = await c.call_tool(name, args, raise_on_error=False)
            out = "".join(getattr(b, "text", "") for b in r.content)
            assert not out.startswith("Error"), f"{name}: {out[:300]}"
            assert len(out) < 8000, f"{name} response too large (~{len(out) // 4} tokens)"
            return out

        assert "37230ned" in await text("stats_search", country="nl", query="bevolkingsontwikkeling regio per maand")
        assert "RegioS|" in await text("stats_describe", country="nl", dataset_id="37230ned")
        assert "GM0363|Amsterdam" in await text(
            "stats_codes", country="nl", dataset_id="37230ned", dimension="RegioS", query="Amsterdam"
        )
        out = await text(
            "stats_data",
            country="nl",
            dataset_id="37230ned",
            filters={"Measures": ["M000098"], "RegioS": ["GM0363"]},
            last_n=1,
        )
        assert 500_000 < observed(out)[-1] < 2_000_000
        assert "        · https://opendata.cbs.nl/#/CBS/nl/dataset/37230ned/table" in out.splitlines()
        assert "Werkloosheidspercentage: Seizoengecorrigeerd" in await text(
            "stats_data", country="nl", dataset_id="80590ned", last_n=1, limit=20
        )


@pytest.mark.parametrize("cc", ["fi", "ee", "lv", "no", "si", "se", "ch", "is", "hr", "cy", "mk", "md", "xk"])
async def test_pxweb_headline_tables_exist_and_answer(cc, monkeypatch):
    """Each office's most-asked tables are still in its real catalogue, and one of them returns values."""
    import importlib

    from europa_mcp import pxweb

    pkg = importlib.import_module(f"europa_mcp.countries.{cc}")
    src = importlib.import_module(f"europa_mcp.countries.{cc}.source").SRC
    slow = ("se", "ch", "is", "hr", "md")  # catalogues that take minutes to walk at the office's rate limit
    if cc in slow:  # the isolated test cache is empty: use the saved list of a real run, if there is one
        from platformdirs import user_cache_dir

        monkeypatch.setenv("EUROPA_CACHE_DIR", user_cache_dir("europa-mcp"))
    if cc in slow and pxweb.read_cache(src) is None:
        pytest.skip(f"{src.agency}'s table list takes minutes to build at its rate limit; run it once first")
    rows = await pxweb.catalog(src, wait=None)
    known = {r["id"] for r in rows} | {r["short"] for r in rows}
    missing = [i for i in pkg.HINTS["headline"][src.name] if i not in known]
    assert not missing, f"headline tables gone from {src.name}: {missing}"
    closed = [
        r["id"]
        for r in rows
        if r["archived"]
        and (r["id"] in pkg.HINTS["headline"][src.name] or r["short"] in pkg.HINTS["headline"][src.name])
    ]
    assert not closed, f"headline tables now discontinued in {src.name}: {closed}"
    assert not pxweb.INCOMPLETE.get(src.prefix), f"{src.name}: some folders could not be listed"
    first = next(iter(pkg.HINTS["headline"][src.name]))
    mcp = server.mcp
    async with Client(mcp) as c:
        r = await c.call_tool("stats_describe", {"country": cc, "dataset_id": first}, raise_on_error=False)
        out = "".join(getattr(b, "text", "") for b in r.content)
    assert not out.startswith("Error") and "variables (code|name|values|use):" in out, out[:200]


def dimension_of(described: str) -> str:
    """The first dimension code in a stats_describe answer (the line after the `(code|…` header)."""
    lines = described.splitlines()
    i = next(i for i, ln in enumerate(lines) if ln.startswith(("variables (", "dimensions (")))
    return lines[i + 1].split("|")[0]


# Per country: a question word for stats_search, a table and a filter that makes a small answer.
OFFICE_CASES = {
    "eu": (
        "unemployment",
        "une_rt_m",
        {"freq": ["M"], "geo": ["DE"], "sex": ["T"], "age": ["TOTAL"], "unit": ["PC_ACT"], "s_adj": ["SA"]},
    ),
    "de": ("Bevölkerung", "12411-0010", {}),
    "nl": ("bevolking", "37230ned", {"Measures": ["M000098"], "RegioS": ["GM0363"]}),
}


@pytest.mark.parametrize("cc", [c.CODE for c in COUNTRIES])
async def test_every_office_answers_through_the_four_tools(cc, monkeypatch):
    """stats_search → stats_describe → stats_codes → stats_data on each of the 16 statistics offices (check off)."""
    import importlib

    from platformdirs import user_cache_dir

    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "0")
    if cc in ("se", "ch", "is", "hr", "md"):  # slow catalogues: use the cache of a real run, if there is one
        monkeypatch.setenv("EUROPA_CACHE_DIR", user_cache_dir("europa-mcp"))
    pkg = importlib.import_module(f"europa_mcp.countries.{cc}")
    if cc in OFFICE_CASES:
        query, ds, filters = OFFICE_CASES[cc]
    else:
        src_name, ids = next(iter(pkg.HINTS["headline"].items()))
        ds, filters = next(iter(ids)), {}
        query = ds

    async def call(name, **args):
        r = await c.call_tool(name, {"country": cc, **args}, raise_on_error=False)
        return "".join(getattr(b, "text", "") for b in r.content)

    async with Client(server.mcp) as c:
        found = await call("stats_search", query=query, limit=5)
        if "still loading" in found:
            pytest.skip(found[:120])  # the office's table list is slow to build; run once to fill the cache
        assert not found.startswith("Error"), found[:200]
        described = await call("stats_describe", dataset_id=ds)
        assert not described.startswith("Error"), described[:200]
        dim = next(iter(filters), None) or dimension_of(described)
        codes = await call("stats_codes", dataset_id=ds, dimension=dim, limit=5)
        assert not codes.startswith("Error"), codes[:200]
        out = await call("stats_data", dataset_id=ds, filters=filters, last_n=3, limit=20)
        if out.startswith("Error: Choose values for:"):  # a table with required variables: take the first code of each
            names = out.split("Choose values for: ")[1].split(". ")[0].split("; ")
            for name in (n.split(" (")[0] for n in names):
                got = await call("stats_codes", dataset_id=ds, dimension=name, limit=1)
                filters[name] = [got.splitlines()[1].split("|")[0]]
            out = await call("stats_data", dataset_id=ds, filters=filters, last_n=3, limit=20)
    assert not out.startswith("Error"), out[:300]
    assert "source:" in out and observed(out), out[:400]
