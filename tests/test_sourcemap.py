"""The cross-source map behind find_data: building, ranking and the tool output."""

from __future__ import annotations

import asyncio

import pytest
from fastmcp import Client

from europa_mcp import server, sourcemap
from europa_mcp.common import UserError
from europa_mcp.countries import eu
from europa_mcp.countries.eu.mapping import toc_entries
from europa_mcp.sourcemap import SourceMap, expand

TOC = (
    '"title"\t"code"\t"type"\t"last update of data"\t"last table structure change"\t"data start"\t"data end"\t"values"\n'
    '"Database by themes"\t"data"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"    Economy and finance"\t"economy"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"        Prices"\t"prc"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"            House price index - quarterly data"\t"prc_hpi_q"\t"dataset"\t"01.10.2026"\t" "\t"2005-Q1"\t"2026-Q2"\t1\n'
    '"    Population and social conditions"\t"popul"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"        Gas prices for household consumers"\t"nrg_pc_202"\t"dataset"\t"01.10.2026"\t" "\t"2007"\t"2025"\t1\n'
    '"Tables by themes"\t"t"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"    Housing"\t"th"\t"folder"\t" "\t" "\t" "\t" "\t\n'
    '"        House price index - quarterly data"\t"prc_hpi_q"\t"dataset"\t"01.10.2026"\t" "\t"2005-Q1"\t"2026-Q2"\t1\n'
)

ENTRIES = {
    "Eurostat": toc_entries(TOC),
    "Destatis": [
        {
            "source": "Destatis",
            "id": "12411-0010",
            "title": "Bevölkerung: Bundesländer, Stichtag",
            "path": "",
            "keywords": "Bevölkerungsstand",
            "period": "",
            "updated": "",
            "call": 'stats_describe("de", "12411-0010")',
        },
        {
            "source": "Destatis",
            "id": "61262-0001",
            "title": "Häuserpreisindex, Preisindex für Bauland",
            "path": "",
            "keywords": "Wohnimmobilien",
            "period": "",
            "updated": "",
            "call": 'stats_describe("de", "61262-0001")',
        },
    ],
    "Agrifood": [
        {
            "source": "Agrifood",
            "id": "pigmeat/prices",
            "title": "Pigmeat (carcasses and piglets) prices",
            "path": "EU agri-food > Pigmeat",
            "keywords": "pigmeat prices pork pig carcass",
            "period": "",
            "updated": "",
            "call": 'agri_data("pigmeat/prices", params={memberStateCodes})',
        },
    ],
}


@pytest.fixture
def smap(tmp_path, monkeypatch):
    m = SourceMap(tmp_path / "map.db", synonyms=server.all_synonyms())
    for builder, rows in ENTRIES.items():
        m.replace(builder, rows)
    m.replace("eu-curated", [{**e, "path": "", "period": "", "updated": ""} for e in eu.HINTS["entries"]])
    monkeypatch.setattr(server, "SOURCE_MAP", m)
    return m


@pytest.fixture(autouse=True)
def no_round_two_requests(monkeypatch):
    """The pick tests end at the user's choice: round 2 would describe the dataset on the live office."""

    async def offline(refs, idxs):
        raise UserError("offline")

    monkeypatch.setattr(server.round2, "load", offline)


def test_toc_entries_keep_theme_path_and_dedupe():
    rows = {r["id"]: r for r in toc_entries(TOC)}
    assert set(rows) == {"prc_hpi_q", "nrg_pc_202"}
    hpi = rows["prc_hpi_q"]
    assert hpi["path"] == "Economy and finance > Prices"
    assert "Housing" in hpi["keywords"]  # second location in the theme tree
    assert (hpi["period"], hpi["updated"], hpi["call"]) == (
        "2005-Q1–2026-Q2",
        "2026-10-01",
        'stats_describe("eu", "prc_hpi_q")',
    )


def test_words_of_splits_paths_and_camel_case():
    assert sourcemap.words_of("rawMilk/prices") == "raw milk prices rawmilk prices"
    assert sourcemap.words_of("adopted-texts") == "adopted texts"


def test_expand_uses_both_directions_and_hints(smap):
    groups = expand("bevölkerung pork chômage", smap.synonyms)
    assert "population" in groups[0]  # German → English (reversed de.SYNONYMS)
    assert "pigmeat" in groups[1]  # hints.json synonym
    assert "unemployment" in groups[2]  # multilingual hint, accents folded


def test_short_terms_do_not_prefix_match(smap):
    ids = [r["id"] for r in smap.search("house prices", ["Eurostat"])]
    assert ids[0] == "prc_hpi_q"  # 'house' must not match 'household'
    assert smap.search("house prices", ["Eurostat"])[0]["coverage"] == 1.0
    assert all(r["coverage"] < 1.0 for r in smap.search("house prices") if r["id"] == "nrg_pc_202")


def test_own_words_beat_synonyms(smap):
    assert smap.search("bevölkerung")[0]["id"] == "12411-0010"
    assert smap.search("pork prices")[0]["id"] == "pigmeat/prices"


def test_replace_only_touches_its_builder(smap):
    smap.replace("Agrifood", [])
    assert smap.count("Agrifood") == 0
    assert smap.count("European Parliament") == 2  # curated EP entries survive
    assert smap.count("Destatis") == 2


def test_headline_dataset_beats_title_match_at_equal_coverage(tmp_path):
    toc = (
        '"title"\t"code"\t"type"\t"last update of data"\t"last table structure change"\t"data start"\t"data end"\t"values"\n'
        '"    Labour market"\t"lm"\t"folder"\t" "\t" "\t" "\t" "\t\n'
        '"        Headline indicators"\t"hi"\t"folder"\t" "\t" "\t" "\t" "\t\n'
        '"            Tax rate on low wage earners - unemployment trap"\t"earn_nt_unemtrp"\t"dataset"\t"01.10.2026"\t" "\t"2001"\t"2025"\t1\n'
        '"            Unemployment by sex and age - monthly data"\t"une_rt_m"\t"dataset"\t"30.10.2026"\t" "\t"1983-01"\t"2026-09"\t1\n'
    )
    m = SourceMap(tmp_path / "m.db", synonyms={})
    m.replace("Eurostat", toc_entries(toc, {"une_rt_m": "unemployment rate jobless"}))
    ranked = m.search("unemployment rate")
    assert [r["id"] for r in ranked] == ["une_rt_m", "earn_nt_unemtrp"]
    # A real "Headline indicators" folder in the path must not count as the headline mark.
    assert m.search("unemployment trap")[0]["id"] == "earn_nt_unemtrp"


async def call(**args) -> str:
    async with Client(server.mcp) as c:
        result = await c.call_tool("find_data", args, raise_on_error=False)
    return "".join(getattr(b, "text", "") for b in result.content)


async def test_find_data_returns_a_ranked_list_for_the_user_to_choose_from(smap):
    out = await call(query="house prices")
    lines = out.splitlines()
    assert lines[0].startswith("Ranked matches for 'house prices' (best first")
    assert lines[1] == "rank|match|source|id|title|period|breakdowns|next call"
    assert lines[2] == (
        '1|100%|Eurostat|prc_hpi_q|House price index - quarterly data|2005-Q1–2026-Q2||stats_describe("eu", "prc_hpi_q")'
    )
    assert any(ln.split("|")[2:4] == ["Destatis", "61262-0001"] for ln in lines[3:])
    assert lines[-4].startswith("# sources: Eurostat = EU/EEA country comparisons")
    assert lines[-3] == (
        "# No country named. Matches exist for: EU/EEA, comparable across countries (Eurostat); Germany (Destatis). "
        "Offer the user these options (a country, or an EU-wide comparison) and ask which they want before fetching data."
    )
    assert lines[-2] == server.ASK_USER_NOTE
    assert lines[-1].startswith('# not it? dataeu_search("house prices")')


def test_breakdowns_are_shown_to_people_choosing(tmp_path, monkeypatch):
    m = SourceMap(tmp_path / "m.db", synonyms={})
    m.replace("Eurostat", toc_entries(TOC, breakdowns={"prc_hpi_q": ("regional regions nuts2", "NUTS 2 regions")}))
    rows = m.search("house prices")
    assert rows[0]["detail"] == "NUTS 2 regions"
    assert server.option_label(1, rows[0]) == (
        "1. House price index - quarterly data (EU · Eurostat prc_hpi_q; 2005-Q1–2026-Q2; by NUTS 2 regions)"
    )


async def choose(smap, answer, mode="auto"):
    """Run find_data in a client that supports elicitation and answers with `answer`.
    mode='auto' negotiates the 2026-07-28 protocol (input_required round trip); 'legacy' an older
    one where the server asks in the middle of the call."""
    asked = []

    async def handler(message, response_type, params, context):
        asked.append((message, params.requested_schema))
        return answer(params.requested_schema) if callable(answer) else answer

    async with Client(server.mcp, elicitation_handler=handler, mode=mode) as c:
        r = await c.call_tool("find_data", {"query": "prices"}, raise_on_error=False)
    return "".join(getattr(b, "text", "") for b in r.content), asked


def options(schema) -> list[str]:
    value = schema["properties"]["value"]
    return value.get("enum") or [o["const"] for o in value.get("oneOf", [])]


async def test_user_picks_a_dataset_in_older_apps_too(smap):
    out, asked = await choose(smap, lambda schema: {"value": options(schema)[0]}, mode="legacy")
    assert asked and out.startswith("The user chose rank 1 of ") and "\nNext call: " in out


async def test_user_picks_a_dataset_in_the_app(smap):
    from fastmcp.client.elicitation import ElicitResult

    out, asked = await choose(smap, lambda schema: {"value": options(schema)[1]})
    assert asked and asked[0][0] == "Which dataset should be used for 'prices'? Best matches first."
    opts = options(asked[0][1])
    assert opts[0].startswith("1. ") and opts[-1] == "None of these"
    assert out.startswith("The user chose rank 2 of ") and "\nNext call: " in out

    out, _ = await choose(smap, lambda schema: {"value": "None of these"})
    assert out.startswith("The user said none of the") and 'dataeu_search("prices")' in out

    out, _ = await choose(smap, ElicitResult(action="decline"))
    assert out.startswith("Ranked matches for 'prices'") and server.CLOSED_NOTE in out
    assert "|0%|" not in out  # a fresh ranking, not the saved state


async def test_no_picker_when_the_app_cannot_show_one_or_pick_is_off(smap):
    out = await call(query="prices")  # plain client: no elicitation capability
    assert out.startswith("Ranked matches") and server.ASK_USER_NOTE in out
    out, asked = await choose(smap, lambda schema: {"value": options(schema)[0]})
    assert asked  # sanity: this client can show a picker
    async with Client(server.mcp, elicitation_handler=lambda *a: None) as c:
        r = await c.call_tool("find_data", {"query": "prices", "pick": False}, raise_on_error=False)
    assert "".join(getattr(b, "text", "") for b in r.content).startswith("Ranked matches")


async def test_find_data_source_filter_and_errors(smap):
    out = await call(query="votes", sources=["european"])
    assert "ep_votes(date=" in out and "## Eurostat" not in out
    assert (await call(query="x", sources=["nope"])).startswith("Error: Unknown sources")
    assert (await call(query="zzqx")).startswith("No mapped source matches 'zzqx'.")


async def test_ensure_runs_missing_builders_once(tmp_path):
    calls = []

    async def ok():
        calls.append("ok")
        return [{"source": "X", "id": "1", "title": "t"}]

    async def broken():
        calls.append("broken")
        raise RuntimeError("down")

    m = SourceMap(tmp_path / "m.db", builders={"ok": ok, "broken": broken})
    await m.ensure()
    await m.ensure()  # the failure is recorded, so nothing is retried on every call
    assert sorted(calls) == ["broken", "ok"]
    assert m.count("X") == 1 and m.missing() == []


def test_rows_of_retired_builders_are_pruned(tmp_path):
    async def ok():
        return []

    path = tmp_path / "m.db"
    old = SourceMap(path, builders={"ok": ok, "CBS": ok})
    old.replace("CBS", [{"source": "CBS", "id": "37230ned", "title": "Bevolking", "call": 'stats_describe("nl", "x")'}])
    old.db.close()
    new = SourceMap(path, builders={"ok": ok})  # the CBS package is gone
    assert new.count("CBS") == 0
    assert new.search("bevolking") == [] and "CBS" not in new.missing()


def test_parse_metabase_turns_dimensions_into_breakdown_words():
    from europa_mcp.countries.eu.mapping import parse_metabase

    text = "\n".join(
        [
            "demo_r_d2jan\tgeo\tEU27_2020",
            "demo_r_d2jan\tgeo\tNL",
            "demo_r_d2jan\tgeo\tNL3",
            "demo_r_d2jan\tgeo\tNL32",
            "demo_r_d2jan\tsex\tF",
            "demo_r_d2jan\tage\tY_LT5",
            "demo_r_d2jan\ttime\t2025",
            "une_rt_m\tgeo\tEA20",
            "une_rt_m\tgeo\tDE",
            "une_rt_m\tsex\tT",
            "urb_cpop1\tcities\tNL002C",
            "bad line",
        ]
    )
    out = parse_metabase(text)
    assert out["demo_r_d2jan"] == ("age sex gender men women regional regions nuts2", "age, sex, NUTS 2 regions")
    assert out["une_rt_m"] == ("sex gender men women", "sex")  # EA20 is an aggregate, not a NUTS region
    assert out["urb_cpop1"] == ("cities city urban", "cities")


def test_breakdowns_route_by_region_questions(tmp_path):
    toc = (
        '"title"\t"code"\t"type"\t"last update of data"\t"last table structure change"\t"data start"\t"data end"\t"values"\n'
        '"    Population"\t"pop"\t"folder"\t" "\t" "\t" "\t" "\t\n'
        '"        Population on 1 January by age and sex"\t"demo_pjan"\t"dataset"\t"01.10.2026"\t" "\t"1960"\t"2025"\t1\n'
        '"        Population on 1 January by broad age group, sex and NUTS 3 region"\t"demo_r_pjanaggr3"\t"dataset"\t"01.10.2026"\t" "\t"1990"\t"2025"\t1\n'
    )
    m = SourceMap(tmp_path / "m.db", synonyms={})
    m.replace(
        "Eurostat", toc_entries(toc, breakdowns={"demo_r_pjanaggr3": ("regional regions nuts3", "NUTS 3 regions")})
    )
    assert m.search("population by region")[0]["id"] == "demo_r_pjanaggr3"


async def test_stats_search_eu_uses_the_map_ranking(smap):
    async with Client(server.mcp) as c:
        r = await c.call_tool("stats_search", {"country": "eu", "query": "house prices"}, raise_on_error=False)
    out = "".join(getattr(b, "text", "") for b in r.content)
    assert out.splitlines()[1].startswith("prc_hpi_q|House price index - quarterly data|2005-Q1–2026-Q2|")


def test_stem_plurals_and_rnd():
    assert sourcemap.stem("bankruptcies") == "bankruptc" and sourcemap.stem("homicides") == "homicide"
    assert sourcemap.stem("cities") == "cities"  # stem would be too short to be useful
    assert sourcemap.stem("business") == "business" and sourcemap.stem("census") == "census"
    assert expand("R&D expenditure", {}) == [["research"], ["development"], ["expenditure"]]
    assert expand("inflation France", {}) == [["inflation"]]  # countries are filters, not topics


def test_demoted_neighbourhood_and_discontinued():
    assert sourcemap.demoted({"id": "enpe_demo_r_d3dens", "period": "2010–2025"}, 2026)
    assert sourcemap.demoted({"id": "prc_hicp_manr", "period": "1997–2021"}, 2026)
    assert not sourcemap.demoted({"id": "sdg_15_11", "period": "2015–2024"}, 2026)  # slow updates are fine
    assert not sourcemap.demoted({"id": "ep_votes", "period": ""}, 2026)


def test_headline_needs_its_own_words_not_just_the_title(tmp_path):
    toc = (
        '"title"\t"code"\t"type"\t"last update of data"\t"last table structure change"\t"data start"\t"data end"\t"values"\n'
        '"    Labour market"\t"lm"\t"folder"\t" "\t" "\t" "\t" "\t\n'
        '"        Part-time employment rate"\t"tesem100"\t"table"\t"01.10.2026"\t" "\t"2015"\t"2025"\t1\n'
        '"        Employment and labour force by sex and age - annual data"\t"lfsi_emp_a"\t"dataset"\t"01.10.2026"\t" "\t"2003"\t"2025"\t1\n'
        '"        Bankruptcy index - quarterly data"\t"sts_rb_q"\t"dataset"\t"01.10.2026"\t" "\t"2000-Q1"\t"2026-Q2"\t1\n'
    )
    m = SourceMap(tmp_path / "m.db", synonyms={})
    m.replace("Eurostat", toc_entries(toc, {"tesem100": "part-time", "lfsi_emp_a": "employment rate jobs"}))
    assert m.search("employment rate")[0]["id"] == "lfsi_emp_a"
    assert m.search("part-time employment")[0]["id"] == "tesem100"
    assert m.search("bankruptcies")[0]["id"] == "sts_rb_q"  # plural finds the singular


def test_old_cache_gets_the_breakdown_column_and_a_rebuild(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE entries(source TEXT NOT NULL, id TEXT NOT NULL, title TEXT, path TEXT, keywords TEXT,
            period TEXT, updated TEXT, call TEXT, builder TEXT NOT NULL, PRIMARY KEY(source, id));
        CREATE TABLE map_meta(source TEXT PRIMARY KEY, built REAL, count INTEGER);
        INSERT INTO entries VALUES('Eurostat','x','t','','','','','c','Eurostat');
        INSERT INTO map_meta VALUES('Eurostat', 1.0, 1);""")
    db.commit()
    db.close()

    async def build():
        return []

    m = SourceMap(path, builders={"Eurostat": build})
    assert "detail" in {r[1] for r in m.db.execute("PRAGMA table_info(entries)")}
    assert m.missing() == ["Eurostat"]  # rebuilt on the next ensure()


# ---- ranking regressions from the 2026-11-05 live test --------------------------------------


def entry(source: str, ident: str, title: str, period: str = "2014–2025", keywords: str = "") -> dict[str, str]:
    return {"source": source, "id": ident, "title": title, "path": "", "keywords": keywords, "period": period}


@pytest.fixture
def ranking(tmp_path):
    m = SourceMap(tmp_path / "rank.db", synonyms=server.all_synonyms())
    m.replace(
        "Eurostat",
        [
            entry("Eurostat", "tec00011", "Gross fixed capital formation (investments)"),
            entry("Eurostat", "tec00114", "GDP per capita in PPS"),
            entry(
                "Eurostat",
                "tgs00006",
                "Regional gross domestic product (PPS per inhabitant in % of the EU27 (from 2020) average) by NUTS 2 region",
                "2013–2024",
                "regional regions nuts2",
            ),
            entry("Eurostat", "ttr00012", "Air transport of passengers by country (yearly data)"),
            entry("Eurostat", "sdg_11_52", "Premature deaths due to exposure to fine particulate matter (PM2.5)"),
            entry(
                "Eurostat", "nrg_pc_203", "Gas prices for non-household consumers - bi-annual data", "1985-S1–2026-S1"
            ),
            entry("Eurostat", "nrg_pc_202", "Gas prices for household consumers - bi-annual data", "1985-S1–2026-S1"),
            entry("Eurostat", "tag00059", "Selling prices of soft wheat", "2013–2024"),
            entry("Eurostat", "tps00203", "Unemployment rate"),
            entry("Eurostat", "tipslm80", "Youth unemployment rate - % of active population aged 15-24"),
        ],
    )
    m.replace("Agrifood", [entry("Agrifood", "cereal/prices", "Cereal prices", "current", "cereal prices grain wheat")])
    return m


def top(m: SourceMap, query: str, n: int = 3) -> list[str]:
    return [r["id"] for r in m.search(query)[:n]]


def test_capita_does_not_match_capital(ranking):
    ids = top(ranking, "GDP per capita by region")
    assert ids[0] == "tgs00006" and "tec00011" not in ids  # regional GDP per inhabitant


def test_air_quality_is_pollution_not_air_transport(ranking):
    ids = top(ranking, "air quality measurements")
    assert ids[0] == "sdg_11_52" and "ttr00012" not in ids


def test_non_household_ranks_below_household(ranking):
    ids = top(ranking, "gas prices for households")
    assert ids.index("nrg_pc_202") < ids.index("nrg_pc_203")
    assert top(ranking, "diesel and natural gas prices for households", 1) == ["nrg_pc_202"]


def test_price_questions_prefer_live_sources_over_ended_tables(ranking):
    assert top(ranking, "wheat prices", 1) == ["cereal/prices"]


def test_french_youth_unemployment(ranking):
    assert top(ranking, "taux de chômage des jeunes", 1) == ["tipslm80"]


def test_phrase_synonyms_expand_as_one_group(smap):
    groups = expand("air quality per capita", smap.synonyms)
    assert groups[0][0] == "air quality" and "particulate matter" in groups[0]
    assert groups[1][0] == "per capita" and "per inhabitant" in groups[1]


async def test_find_data_puts_the_named_country_first_and_says_what_covers_it(smap):
    out = await call(query="house prices Germany")
    lines = out.splitlines()
    assert lines[2].split("|")[2] == "Destatis"  # the named country's own source leads
    assert "# Germany: national source Destatis, GovData; guide: country_guide('de')" in lines


async def test_find_data_says_when_only_eurostat_covers_a_country(smap):
    out = await call(query="house prices Slovakia")
    assert out.splitlines()[2].split("|")[2] == "Eurostat"
    note = next(ln for ln in out.splitlines() if ln.startswith("# No national source for geo=SK"))
    assert "filters={'geo': ['SK']}" in note and "country_guide() lists coverage" in note


async def test_country_guide_without_argument_lists_every_country_and_its_sources():
    async with Client(server.mcp) as c:
        out = (await c.call_tool("country_guide", {})).content[0].text
    lines = out.splitlines()
    assert lines[0] == "code|country|sources (rows in the find_data map)|guide"
    assert [ln.split("|")[0] for ln in lines[1:4]] == ["eu", "de", "nl"]
    assert "CBS = Netherlands only" in lines[3] and "country_guide('nl')" in lines[3]
    assert lines[-1].startswith("# Every other EU/EEA country")


async def test_find_data_offers_countries_only_when_none_is_named(smap):
    assert "# No country named." in await call(query="house prices")
    assert "# No country named." not in await call(query="house prices Germany")
    assert "# No country named." not in await call(query="house prices", sources=["Eurostat"])


async def test_a_builder_that_failed_is_retried_and_then_fills_the_map():
    calls = {"n": 0}

    async def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("api.example error 500 after 3 attempts")
        return [{"source": "Agrifood", "id": "pigmeat/prices", "title": "Pig prices", "call": "agri_data(...)"}]

    m = SourceMap(":memory:", synonyms={}, builders={"Agrifood": flaky})
    assert (await m.build())["Agrifood"] == "failed (RuntimeError)"
    assert m.count() == 0 and m.failed() == ["Agrifood"]
    assert m.failed(older_than=600) == []  # not yet: tried a moment ago
    await m.build(only=m.failed())
    assert m.failed() == [] and m.count("Agrifood") == 1


ENTRY = {"period": "", "updated": "", "keywords": "", "path": ""}


def px_map() -> SourceMap:
    """One table about 'unemployment' in Eurostat, Destatis (Germany) and SCB (Sweden)."""
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    for builder, source, ident, call in (
        ("Eurostat", "Eurostat", "une_rt_m", 'stats_describe("eu", "une_rt_m")'),
        ("Destatis", "Destatis", "13211-0002", 'stats_describe("de", "13211-0002")'),
        ("SCB", "SCB", "AKURLBefM", 'stats_describe("se", "AKURLBefM")'),
    ):
        m.replace(builder, [{**ENTRY, "source": source, "id": ident, "title": "Unemployment rate", "call": call}])
    return m


def order(monkeypatch, query: str) -> list[str]:
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    return [r["source"] for r in server.ranked_matches(query, None, 4, 10)]


def test_a_neutral_question_puts_eu_sources_before_national_ones(monkeypatch):
    got = order(monkeypatch, "unemployment rate")
    assert got[0] == "Eurostat" and set(got[1:]) == {"Destatis", "SCB"}


def test_a_named_country_leads_even_when_another_source_is_as_relevant(monkeypatch):
    assert order(monkeypatch, "unemployment rate Germany")[0] == "Destatis"
    assert order(monkeypatch, "unemployment rate Swedish")[0] == "SCB"
    assert order(monkeypatch, "unemployment rate Stockholm")[0] == "SCB"  # a big city names its country


def test_a_question_in_a_countrys_language_keeps_its_sources_level_with_eu_and_the_others_last(monkeypatch):
    got = order(monkeypatch, "arbetslöshet")  # Swedish: SCB is level with Eurostat, Destatis comes last
    assert got.index("Destatis") == 2 and set(got[:2]) == {"Eurostat", "SCB"}
    assert order(monkeypatch, "Arbeitslosigkeit")[-1] == "SCB"


async def test_find_data_does_not_wait_for_a_source_that_is_still_being_built(monkeypatch):
    import asyncio

    m = px_map()
    monkeypatch.setattr(server, "SOURCE_MAP", m)
    monkeypatch.setattr(server, "MAP_WAIT", 0.05)

    async def slow():
        await asyncio.sleep(5)
        return []

    m.builders["Slow"] = slow  # a builder that has not finished: its table list is still loading
    out = await call(query="unemployment rate", pick=False)
    assert "Eurostat|une_rt_m" in out.replace("|100%|", "|")  # answered from the sources that are ready
    assert "# Still being built, so not searched yet: Slow" in out


async def test_snapshot_seeds_a_new_install_and_live_build_replaces_it(tmp_path):
    async def live():
        return [{"source": "X", "id": "live", "title": "Population live", "call": "x"}]

    maker = SourceMap(tmp_path / "a.db", builders={"X": live})
    maker.replace("X", [{"source": "X", "id": "old", "title": "Population old", "call": "x"}])
    snap = tmp_path / "snap.jsonl.gz"
    assert maker.write_snapshot(snap) == 1

    fresh = SourceMap(tmp_path / "b.db", builders={"X": live})
    assert fresh.seed(snap) == ["X"]
    assert fresh.missing() == [] and set(fresh.seeded()) == {"X"}  # searchable at once, marked as a snapshot
    assert [r["id"] for r in fresh.search("population")] == ["old"]
    assert fresh.seed(snap) == []  # nothing missing any more

    await fresh.build()
    assert [r["id"] for r in fresh.search("population")] == ["live"] and fresh.seeded() == {}


def test_snapshot_skips_builders_that_already_ran_and_survives_a_bad_file(tmp_path):
    async def ok():
        return []

    m = SourceMap(tmp_path / "m.db", builders={"X": ok})
    m.replace("X", [{"source": "X", "id": "1", "title": "kept", "call": "x"}])
    snap = tmp_path / "snap.jsonl.gz"
    m.write_snapshot(snap)
    assert m.seed(snap) == []
    bad = tmp_path / "bad.jsonl.gz"
    bad.write_bytes(b"not gzip")
    other = SourceMap(tmp_path / "o.db", builders={"X": ok})
    assert other.seed(bad) == [] and other.missing() == ["X"]


async def test_map_loop_builds_sources_that_have_no_record_yet(tmp_path, monkeypatch):
    built = []

    async def a():
        built.append("a")
        return [{"source": "A", "id": "1", "title": "t", "call": "x"}]

    async def b():
        built.append("b")
        return []

    m = SourceMap(tmp_path / "m.db", builders={"a": a})
    await m.build()
    m.builders["b"] = b  # a country added after the last build
    monkeypatch.setattr(server, "SOURCE_MAP", m)

    async def stop(_):
        raise asyncio.CancelledError

    monkeypatch.setattr(server.asyncio, "sleep", stop)
    with pytest.raises(asyncio.CancelledError):
        await server._map_loop()
    assert built == ["a", "b"]


def test_a_cache_from_before_the_stats_tools_is_dropped_and_a_current_one_kept(tmp_path):
    path = tmp_path / "sourcemap.db"
    old = SourceMap(path)
    old.db.execute(
        "INSERT INTO entries (source, id, title, path, keywords, period, updated, call, builder, detail) "
        "VALUES ('Destatis', 'x', 'X', '', '', '', '', 'old_tool(\"x\")', 'Destatis', '')"
    )
    old.db.commit()
    old.db.execute("PRAGMA user_version = 0")
    old.db.close()
    fresh = SourceMap(path)
    assert fresh.count() == 0
    assert fresh.db.execute("PRAGMA user_version").fetchone()[0] == sourcemap.CALLS_VERSION == 2
    fresh.db.execute(
        "INSERT INTO entries (source, id, title, path, keywords, period, updated, call, builder, detail) "
        "VALUES ('Destatis', 'x', 'X', '', '', '', '', 'stats_describe(\"de\", \"x\")', 'Destatis', '')"
    )
    fresh.db.commit()
    fresh.db.close()
    assert SourceMap(path).count() == 1


# ---- ask first, country, comparison note ------------------------------------------------------------------------


def ask_rows(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    return server.ranked_matches("unemployment rate", None, 4, 10)


@pytest.mark.parametrize(
    ("query", "asks", "countries"),
    [
        ("Arbeitslosenquote", True, ["DE", "AT", "CH", "LI"]),
        ("Arbeitslosenquote Bayern", False, []),
        ("työttömyysaste", False, []),
        ("arbetslöshet", True, ["SE", "FI"]),
        ("populația", True, ["RO", "MD"]),
        ("inflacioni në Kosovë", False, []),
        ("compare unemployment Norway Sweden", False, []),
    ],
)
def test_ask_first_cases(monkeypatch, query, asks, countries):
    out = server.ask_first(query, None, ask_rows(monkeypatch))
    assert bool(out) is asks
    if asks:
        assert out[0].startswith("# ask first:") and out[1].startswith("# suggested: ask_user(questions=[")
        assert all(server.LOCAL_COUNTRY_NAMES[server.language_group(query)][g] in out[1] for g in countries)


def test_ask_first_neutral_question_asks_only_when_national_sources_of_several_countries_lead(monkeypatch):
    rows = ask_rows(monkeypatch)
    assert server.ask_first("unemployment rate", None, rows) == []  # the EU table leads
    national = [r for r in rows if r["source"] != "Eurostat"]
    assert server.ask_first("unemployment rate", None, national)[0].startswith("# ask first:")
    assert server.ask_first("unemployment rate", None, national[:1]) == []


def test_ask_first_german_suggestion_is_written_in_german(monkeypatch):
    out = server.ask_first("Arbeitslosenquote", None, ask_rows(monkeypatch))
    assert "Für welches Land?" in out[1] and "Österreich" in out[1] and "EU-Vergleich" in out[1]
    assert "Welcher Zeitraum?" in out[1] and out[1].endswith('language="de")')


def test_country_parameter_orders_like_a_named_country(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    got = server.ranked_matches("unemployment rate", None, 4, 10, country="de")
    assert got[0]["source"] == "Destatis"
    assert server.ranked_matches("unemployment rate", None, 4, 10, country="SE")[0]["source"] == "SCB"
    assert {r["source"] for r in got} == {"Destatis", "Eurostat"}  # country= filters: no Swedish row for Germany


def tourism_map() -> SourceMap:
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    rows = {
        "Eurostat": [("tour_occ_nim", "Nights spent at tourist accommodation establishments")],
        "SCB": [("TU0001", "Guest nights at accommodation, Sweden")],
        "SiStat": [("2164", "Tourist overnight stays by month, Slovenia")],
        "DZS": [("T1", "Tourist overnight stays by county, Croatia")],
        "BFS": [("px-x-1", "BIP pro Kopf, Schweiz")],
        "Destatis": [("45412-0001", "BIP, Deutschland")],
    }
    for source, items in rows.items():
        m.replace(
            source,
            [{**ENTRY, "source": source, "id": i, "title": t, "call": f'stats_describe("x", "{i}")'} for i, t in items],
        )
    return m


def test_country_filter_drops_other_countries_national_tables(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", tourism_map())
    got = {r["source"] for r in server.ranked_matches("tourist overnight stays", None, 4, 10, country="se")}
    assert got <= {"SCB", "Eurostat"} and "SiStat" not in got and "DZS" not in got


def test_country_filter_ch_bip_gives_bfs_plus_eu_and_no_german_table(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", tourism_map())
    got = [r["source"] for r in server.ranked_matches("BIP", None, 4, 10, country="ch")]
    assert "BFS" in got and "Destatis" not in got


def test_country_filter_keeps_a_weaker_national_match_next_to_a_perfect_eu_one(monkeypatch):
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    m.replace("Eurostat", [{**ENTRY, "source": "Eurostat", "id": "e", "title": "Tourist overnight stays", "call": "c"}])
    m.replace("SCB", [{**ENTRY, "source": "SCB", "id": "s", "title": "Tourist accommodation", "call": "c"}])
    monkeypatch.setattr(server, "SOURCE_MAP", m)
    assert {r["source"] for r in server.ranked_matches("tourist overnight stays", None, 4, 10, country="se")} == {
        "Eurostat",
        "SCB",
    }


def test_explicit_sources_are_not_filtered_by_country(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", tourism_map())
    got = server.ranked_matches("tourist overnight stays", ["SiStat"], 4, 10, country="se")
    assert [r["source"] for r in got] == ["SiStat"]


async def test_country_parameter_validates_and_adds_coverage_note(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    assert (await call(query="unemployment rate", country="zz")).startswith("Error: Unknown country")
    out = await call(query="unemployment rate", country="AT")
    assert "# No national source for geo=AT" in out
    out = await call(query="unemployment rate", country="eu", pick=False)
    assert out.splitlines()[2].split("|")[2] == "Eurostat"


async def test_country_suppresses_asking(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    assert "# ask first:" in await call(query="Arbeitslosenquote")
    out = await call(query="Arbeitslosenquote", country="at")
    assert "# ask first:" not in out and "# No country named" not in out


def test_comparison_note_when_eu_and_national_rows_mix(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    rows = server.ranked_matches("unemployment rate Germany", None, 4, 10)
    note = server.comparison_note("unemployment rate Germany", rows)
    assert note == [
        "# definitions may differ between Destatis and Eurostat for this topic; "
        "compare the definition lines before combining."
    ]
    assert server.comparison_note("unemployment rate", rows) == []
    assert server.comparison_note("unemployment rate Germany", [r for r in rows if r["source"] != "Eurostat"]) == []


async def test_pick_is_the_old_ask_user(smap):
    async with Client(server.mcp, elicitation_handler=lambda *a: None) as c:
        r = await c.call_tool("find_data", {"query": "prices", "pick": False}, raise_on_error=False)
        props = next(t for t in await c.list_tools() if t.name == "find_data").input_schema["properties"]
    assert "".join(getattr(b, "text", "") for b in r.content).startswith("Ranked matches")
    assert "pick" in props and "country" in props and "ask_user" not in props


@pytest.mark.parametrize(
    "query",
    ["CPI", "export", "imports exports", "election results val", "energy", "inflación", "PIB", "taux de chômage"],
)
def test_english_and_foreign_words_do_not_start_a_language_ask(monkeypatch, query):
    assert server.language_group(query) is None
    assert server.ask_first(query, None, ask_rows(monkeypatch)) == []


@pytest.mark.parametrize(
    ("query", "lang"),
    [("Arbeitslosenquote", "de"), ("arbetslöshet", "sv"), ("populația", "ro"), ("populatia", "ro")],
)
def test_real_local_words_still_ask(monkeypatch, query, lang):
    out = server.ask_first(query, None, ask_rows(monkeypatch))
    assert out and out[1].endswith(f'language="{lang}")')


# ---- catalogue rows rank below actual statistics tables ----------------------------------------------------------


def catalogue_map() -> SourceMap:
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    rows = {
        "GovData": [("soci/x", "Population and society data from Open Data X: 209 datasets")],
        "Destatis": [("12411-0010", "Bevölkerung: Bundesländer, Stichtag")],
        "Eurostat": [("demo_pjan", "Population on 1 January by age and sex")],
    }
    for source, items in rows.items():
        m.replace(source, [{**ENTRY, "source": source, "id": i, "title": t, "call": "c"} for i, t in items])
    return m


def test_a_govdata_catalogue_row_ranks_below_statistics_tables_that_match(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", catalogue_map())
    got = [r["source"] for r in server.ranked_matches("population", None, 4, 10, country="de")]
    assert got == ["Destatis", "Eurostat", "GovData"]
    assert [r["source"] for r in server.ranked_matches("population Germany", None, 4, 10)][-1] == "GovData"


def test_a_catalogue_row_alone_still_answers(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", catalogue_map())
    got = server.ranked_matches("open data society", ["GovData"], 4, 10)
    assert [r["source"] for r in got] == ["GovData"]


def test_catalogue_rows_do_not_set_the_coverage_bar_for_the_tables(monkeypatch):
    m = catalogue_map()
    m.replace(
        "Destatis", [{**ENTRY, "source": "Destatis", "id": "13211-0005", "title": "Arbeitslosenquote", "call": "c"}]
    )
    monkeypatch.setattr(server, "SOURCE_MAP", m)
    m.replace(
        "GovData",
        [{**ENTRY, "source": "GovData", "id": "g", "title": "Unemployment rate data: 3 datasets", "call": "c"}],
    )
    got = [r["source"] for r in server.ranked_matches("unemployment rate", None, 4, 10, country="de")]
    assert got[0] == "Destatis"


# ---- 'did you mean' when nothing matches -------------------------------------------------------------------------


def test_suggest_corrects_a_misspelt_word_to_the_closest_word_of_the_map():
    m = px_map()
    assert m.suggest("unemploymnt germany") == "unemployment germany"
    assert m.suggest("Unemployment rate") is None  # nothing to correct
    assert m.suggest("qqqqqqqq") is None  # nothing close


async def test_find_data_offers_a_did_you_mean_when_nothing_matches(monkeypatch):
    monkeypatch.setattr(server, "SOURCE_MAP", px_map())
    out = await call(query="unemploymnt germany", pick=False)
    assert out.startswith("No mapped source matches 'unemploymnt germany'.")
    assert '# did you mean: find_data("unemployment germany")' in out


def test_seaport_cargo_exports_finds_the_cbs_seaport_table(monkeypatch):
    m = SourceMap(":memory:", synonyms=server.all_synonyms())
    titles = {
        "85598NED": "Zeevaart; overgeslagen gewicht, zeehaven, vervoerstroom, soort lading",
        "84747NED": "Samenstelling ontwikkeling goederenexport: kenmerk exporteur",
        "85942NED": "Multinationals en niet-multinationals; kerncijfers, bedrijfstak",
    }
    m.replace("CBS", [{**ENTRY, "source": "CBS", "id": i, "title": t, "call": "c"} for i, t in titles.items()])
    monkeypatch.setattr(server, "SOURCE_MAP", m)
    got = server.ranked_matches("seaport cargo exports", None, 4, 10, country="nl")
    assert got[0]["id"] == "85598NED"


def test_suggest_changes_only_one_word():
    assert px_map().suggest("unemploymnt ratee germany") is None


def test_a_reflexive_particle_does_not_break_a_phrase():
    syn = server.all_synonyms()
    assert any("births" in g for g in expand("Koliko se djece rodi u Hrvatskoj?", syn))
    assert any("births" in g for g in expand("djece se rodi", syn))
