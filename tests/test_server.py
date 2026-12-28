import pytest
from fastmcp import Client

from europa_mcp import server
from europa_mcp.common import UserError


async def call(name: str, **args) -> str:
    async with Client(server.mcp) as c:
        result = await c.call_tool(name, args, raise_on_error=False)
    return "".join(getattr(b, "text", "") for b in result.content)


async def test_tools_listed_with_short_docs():
    async with Client(server.mcp) as c:
        tools = {
            t.name: t
            for t in await c.list_tools()
            if "app" not in ((t.meta or {}).get("ui") or {}).get("visibility", ["model"])
            or "model" in t.meta["ui"]["visibility"]
        }
    assert set(tools) == {
        "stats_search",
        "stats_describe",
        "stats_codes",
        "stats_data",
        "agri_endpoints",
        "agri_data",
        "ep_meps",
        "ep_votes",
        "ep_query",
        "dataeu_search",
        "dataeu_facets",
        "dataeu_dataset",
        "dataeu_preview",
        "dataeu_sparql",
        "dataeu_quality",
        "dataeu_use_cases",
        "govdata_search",
        "govdata_dataset",
        "govdata_preview",
        "cbs_releases",
        "find_data",
        "country_guide",
        "ask_user",
    }
    for t in tools.values():
        assert len(t.description.strip().splitlines()) <= 3
        assert t.output_schema is None  # text only, no duplicated structured payload
        assert t.annotations.read_only_hint


async def test_instructions_carry_disclaimer_and_citation_rule():
    assert "not affiliated" in server.INSTRUCTIONS
    assert "citation block" in server.INSTRUCTIONS


async def test_country_guides_served_as_tool_and_skill_resources():
    out = await call("country_guide", country="Germany")
    assert out.startswith("# Germany") and "name: de" not in out  # frontmatter dropped
    assert (await call("country_guide", country="EU")).startswith("# EU level")
    out = await call("country_guide", country="Netherlands")
    assert out.startswith("# Netherlands") and "stats_search" in out
    out = await call("country_guide", country="fr")
    assert (
        out.startswith("No guide for that country yet. Available: eu")
        and 'dataeu_search(query, country="<iso2>")' in out
    )
    async with Client(server.mcp) as c:
        uris = {str(r.uri) for r in await c.list_resources()}
        assert {"skill://eu/SKILL.md", "skill://de/SKILL.md", "skill://nl/SKILL.md"} <= uris
        text = (await c.read_resource("skill://de/SKILL.md"))[0].text
    assert "govdata_search" in text


def test_every_country_has_a_skill_and_hints():
    from europa_mcp.countries import COUNTRIES

    assert [c.CODE for c in COUNTRIES] == [
        "eu",
        "de",
        "nl",
        "se",
        "fi",
        "ee",
        "lv",
        "no",
        "si",
        "ch",
        "is",
        "hr",
        "cy",
        "mk",
        "md",
        "xk",
    ]
    for c in COUNTRIES:
        assert (server.SKILLS_DIR / c.CODE / "SKILL.md").is_file(), c.CODE
        assert set(c.HINTS["sources"]) <= set(server.SOURCES)


PROFILE_ROWS = (
    "Country / code",
    "Languages",
    "APIs",
    "Access",
    "Licence",
    "Data types",
    "Geographic detail",
    "Tools",
    "Use instead",
)


async def test_every_country_skill_has_the_standard_profile_and_names_real_tools():
    import re

    from europa_mcp.countries import COUNTRIES

    async with Client(server.mcp) as client:
        registered = {t.name for t in await client.list_tools()}
    for c in COUNTRIES:
        text = (server.SKILLS_DIR / c.CODE / "SKILL.md").read_text("utf-8")
        assert text.startswith(f"---\nname: {c.CODE}\n") or text.startswith(f'---\nname: "{c.CODE}"\n'), c.CODE
        profile = text.split("## Profile", 1)[1].split("\n## ", 1)[0]
        assert [m for m in PROFILE_ROWS if f"| {m} |" not in profile] == [], c.CODE
        assert f"(`{c.CODE}`)" in profile, c.CODE
        row = profile.split("| Tools |", 1)[1].split("\n", 1)[0]
        # `a/b/c` shorthand after a prefix: agri_endpoints/data → agri_endpoints, agri_data
        named = set()
        for group in re.findall(r"`([a-z_]+_[a-z_/]+)", row):
            prefix, *rest = group.split("/")
            stem = prefix.rsplit("_", 1)[0]
            named |= {prefix, *(f"{stem}_{r}" for r in rest)}
        assert named and named <= registered, (c.CODE, sorted(named - registered))


async def test_index_skill_lists_every_country_and_is_served():
    from europa_mcp.countries import COUNTRIES

    text = (server.SKILLS_DIR / "overview" / "SKILL.md").read_text("utf-8")
    assert text.startswith("---\nname: overview\n")
    for c in COUNTRIES:
        assert f"| `{c.CODE}` |" in text and f"skill://{c.CODE}/SKILL.md" in text, c.CODE
    async with Client(server.mcp) as client:
        uris = {str(r.uri) for r in await client.list_resources()}
    assert "skill://overview/SKILL.md" in uris


async def test_country_guide_serves_the_index_skill_too():
    out = await call("country_guide", country="overview")
    assert out.startswith("# Overview: how to answer a data question") and "skill://nl/SKILL.md" in out


RULE_PHRASES = (
    "Source every answer.",
    "Only fetched data.",
    "No mixing.",
    "Ask when unclear.",
    "Plot inline.",
    'say "I cannot find data for this."',
    'say "I don\'t know."',
    "How this was done",
    "show the citation block unchanged",
)
JOIN_PHRASES = (
    "same definition, unit, scale, price basis, frequency and geo level",
    "If a check fails and cannot be aligned, say so and do not combine.",
)


def test_answering_rules_are_in_the_instructions_every_skill_and_the_template():
    from pathlib import Path

    from europa_mcp.countries import COUNTRIES

    assert "never from memory, estimates or internet search" in server.INSTRUCTIONS
    assert "I cannot find data for this." in server.INSTRUCTIONS and "I don't know." in server.INSTRUCTIONS
    template = Path(__file__).parents[1] / ".claude/skills/add-country/templates/skill/SKILL.md"
    texts = {c.CODE: (server.SKILLS_DIR / c.CODE / "SKILL.md").read_text("utf-8") for c in COUNTRIES}
    texts["overview"] = (server.SKILLS_DIR / "overview" / "SKILL.md").read_text("utf-8")
    texts["template"] = template.read_text("utf-8")
    for name, text in texts.items():
        assert "## Answering rules (official use)" in text, name
        assert [p for p in RULE_PHRASES if p not in text] == [], name
    assert [p for p in JOIN_PHRASES if p not in texts["overview"]] == []
    assert not [n for n, t in texts.items() if n != "overview" and "join checklist" in t.lower()]
    for phrase in ("How this was done", "show the citation block unchanged", "ask_user", "confirmation"):
        assert phrase in server.INSTRUCTIONS, phrase
    assert "confirmation=" in server.INSTRUCTIONS and "unless the user named" not in server.INSTRUCTIONS
    for t in [*texts.values(), server.INSTRUCTIONS]:
        for old in ("show them the list", "wait for their pick", "ends with a `source:` line", "source: <url>"):
            assert old not in t, old
    assert "wait for their choice" not in server.INSTRUCTIONS and "'source:' line" not in server.INSTRUCTIONS


def test_the_language_of_a_question_points_only_at_the_country_whose_words_it_uses():
    """German words point at Destatis, not at Switzerland, which borrows the German list; Swiss words point at
    BFS; a word two languages share points at both; 'handel' (German, Dutch, Swedish) and the English acronym
    'KPI' do not point at Norway."""
    assert server.pointed_at("Arbeitslosigkeit Quote") == (set(), {"Destatis", "GovData"})
    assert server.pointed_at("Logiernächte nach Kanton") == (set(), {"BFS"})
    assert {"SiStat", "CSB"} <= server.pointed_at("inflacija")[1]
    assert "SSB" not in server.pointed_at("Handel Export")[1] and "BFS" not in server.pointed_at("Handel Export")[1]
    assert "SSB" not in server.pointed_at("KPI of energy efficiency")[1]
    assert server.pointed_at("befolkning Oslo")[0] == {"SSB"}


def test_place_names_are_dropped_from_table_searches_but_kept_in_data_europa_searches():
    from europa_mcp.common import STOPWORDS, TOPIC_STOPWORDS
    from europa_mcp.countries.eu.dataeuropa import best_matches

    assert {"basel", "bern", "amsterdam", "bergen"} <= STOPWORDS
    assert not {"basel", "bern", "amsterdam", "bergen"} & TOPIC_STOPWORDS and "norway" in TOPIC_STOPWORDS
    rows = [{"title": "Basel III capital requirements"}, {"title": "Capital expenditure"}]
    assert best_matches(rows, "Basel III capital") == rows[:1]


def test_questions_in_other_languages_name_their_country_and_drop_question_words():
    """'Suomessa' (in Finland), 'Sloveniji', 'Tallinnas' are inflected names; 'Italia', 'Frankreich' are other
    languages' names; 'heeft', 'har', 'hat' ('has') and 'kuinka monta' ('how many') are not topics."""
    from europa_mcp.common import STOPWORDS, countries_in

    assert countries_in("Työttömyysaste Suomessa") == ["FI"]
    assert countries_in("Brezposelnost v Sloveniji") == ["SI"]
    assert countries_in("Rahvaarv Tallinnas") == ["EE"]
    assert countries_in("Tasso di disoccupazione in Italia") == ["IT"]
    assert countries_in("Arbeitslosigkeit in Frankreich") == ["FR"]
    assert countries_in("Popolazione di Lugano") == ["CH"]
    assert {"heeft", "har", "hat", "kuinka", "monta", "suomessa", "italia"} <= STOPWORDS


def test_a_comparison_of_countries_leads_with_the_eu_table_and_compare_is_not_a_topic():
    """'Compare unemployment in Germany, France and the Netherlands' matched 'compared with full-timers' titles and
    led with one country's office; a comparison wants one comparable table first."""
    from europa_mcp.common import STOPWORDS

    rows = [{"source": "CBS"}, {"source": "Destatis"}, {"source": "Eurostat"}, {"source": "SSB"}]
    order = [
        r["source"] for r in server.scope_order(rows, "Compare unemployment in Germany, France and the Netherlands")
    ]
    assert order == ["Eurostat", "CBS", "Destatis", "SSB"]
    assert [r["source"] for r in server.scope_order(rows, "unemployment in the Netherlands")][0] == "CBS"
    assert {"compare", "vergleiche", "vergelijk", "compara"} <= STOPWORDS


def test_no_old_tool_name_is_left():
    """The per-office tools are gone; no doc, skill, script or test may still name them (CHANGELOG and the
    design docs quote them on purpose)."""
    import re
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    prefixes = "scb|statfin|statee|csb|ssb|sistat|bfs|hagstofa|dzs|cystat|makstat|statmd"
    old = re.compile(
        rf"\b(?:(?:{prefixes}|eurostat|cbs|ask)_(?:search|describe|codes|data)|govdata_tabl[e]|stats_cod[e])\b"
    )
    files = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    skip = ("docs/superpowers/", ".superpowers/")
    hits = []
    for name in files:
        if name == "CHANGELOG.md" or name.startswith(skip):
            continue
        path = root / name
        if not path.is_file() or name.endswith((".gz", ".lock")):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits += [f"{name}: {m.group(0)}" for m in old.finditer(text)]
    assert not hits, "\n".join(sorted(set(hits)))


# ---- country names in `country` (one resolver for find_data and country_guide) --------------------------------


@pytest.mark.parametrize(
    ("text", "geo"),
    [("se", "SE"), ("Germany", "DE"), (" netherlands ", "NL"), ("Kosovo", "XK"), ("North Macedonia", "MK"),
     ("Greece", "EL"), ("gr", "EL"), ("eu", "EU"), ("Switzerland", "CH")],
)  # fmt: skip
def test_country_geo_accepts_codes_and_names(text, geo):
    assert server.country_geo(text) == geo


@pytest.mark.parametrize("text", ["UK", "gb", "United Kingdom"])
def test_country_geo_rejects_the_uk_with_a_reason(text):
    with pytest.raises(UserError, match="United Kingdom"):
        server.country_geo(text)


async def test_find_data_and_country_guide_handle_names_and_the_uk_alike():
    assert not (await call("find_data", query="population", country="Germany", pick=False)).startswith("Error")
    for tool in ("find_data", "country_guide"):
        args = {"query": "x", "pick": False} if tool == "find_data" else {}
        out = await call(tool, country="UK", **args)
        assert out.startswith("Error") and "United Kingdom" in out


async def test_the_server_reports_europas_own_version_not_fastmcps():
    from importlib import metadata

    async with Client(server.mcp) as c:
        info = c.server_info
    assert info.name == "europa" and info.version == metadata.version("europa-mcp")
    assert info.version != metadata.version("fastmcp")


def test_unemployment_and_population_questions_lead_with_the_matching_destatis_tables(monkeypatch, tmp_path):
    """Real packaged map: 'Arbeitslosigkeit' is not the debt-counselling table; 'population' is not births per 1000."""
    from europa_mcp.sourcemap import SourceMap

    monkeypatch.setattr(
        server,
        "SOURCE_MAP",
        SourceMap(
            tmp_path / "m.db",
            synonyms=server.all_synonyms(),
            builders={n: fn for c in server.COUNTRIES for n, fn in c.map_builders().items()},
        ),
    )
    server.get_map().seed(server.SNAPSHOT)
    top = [r["id"] for r in server.ranked_matches("Arbeitslosigkeit", None, 4, 10, "de")[:3]]
    assert all(i.startswith("13211-") for i in top), top
    top = [r["id"] for r in server.ranked_matches("population", None, 4, 10, "de")[:3]]
    assert top[0] == "12411-0010" and "12612-0019" not in top, top
