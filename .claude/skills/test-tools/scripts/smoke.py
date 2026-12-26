"""Live smoke test: launch the real europa-mcp server over stdio and exercise every tool.

Usage: .venv/bin/python .claude/skills/test-tools/scripts/smoke.py [--country <cc>] [tool_name ...]
Exit code 0 = all checks passed, 1 = at least one failed.
"""

from __future__ import annotations

import asyncio
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

ROOT = Path(__file__).resolve().parents[4]
SERVER = ROOT / ".venv" / "bin" / "europa-mcp"
MAX_CHARS = 8000  # ~2k tokens; tool outputs should stay well under this
EXPECTED_TOOLS = {
    "eurostat_search",
    "eurostat_describe",
    "eurostat_codes",
    "eurostat_data",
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
    "govdata_table",
    "cbs_search",
    "cbs_describe",
    "cbs_codes",
    "cbs_data",
    "cbs_releases",
    "scb_search",
    "scb_describe",
    "scb_codes",
    "scb_data",
    "statfin_search",
    "statfin_describe",
    "statfin_codes",
    "statfin_data",
    "statee_search",
    "statee_describe",
    "statee_codes",
    "statee_data",
    "csb_search",
    "csb_describe",
    "csb_codes",
    "csb_data",
    "ssb_search",
    "ssb_describe",
    "ssb_codes",
    "ssb_data",
    "sistat_search",
    "sistat_describe",
    "sistat_codes",
    "sistat_data",
    "bfs_search",
    "bfs_describe",
    "bfs_codes",
    "bfs_data",
    "hagstofa_search",
    "hagstofa_describe",
    "hagstofa_codes",
    "hagstofa_data",
    "dzs_search",
    "dzs_describe",
    "dzs_codes",
    "dzs_data",
    "cystat_search",
    "cystat_describe",
    "cystat_codes",
    "cystat_data",
    "makstat_search",
    "makstat_describe",
    "makstat_codes",
    "makstat_data",
    "statmd_search",
    "statmd_describe",
    "statmd_codes",
    "statmd_data",
    "ask_search",
    "ask_describe",
    "ask_codes",
    "ask_data",
    "find_data",
    "country_guide",
}

# Which tools belong to which country package (the cross-country find_data / country_guide cases are
# assigned by label). A new country adds one entry here and its labels to COUNTRY_LABELS.
COUNTRY_TOOLS = {
    "eu": {t for t in EXPECTED_TOOLS if t.startswith(("eurostat_", "agri_", "ep_", "dataeu_"))},
    "de": {t for t in EXPECTED_TOOLS if t.startswith("govdata_")},
    "nl": {t for t in EXPECTED_TOOLS if t.startswith("cbs_")},
    "se": {t for t in EXPECTED_TOOLS if t.startswith("scb_")},
    "fi": {t for t in EXPECTED_TOOLS if t.startswith("statfin_")},
    "ee": {t for t in EXPECTED_TOOLS if t.startswith("statee_")},
    "lv": {t for t in EXPECTED_TOOLS if t.startswith("csb_")},
    "no": {t for t in EXPECTED_TOOLS if t.startswith("ssb_")},
    "si": {t for t in EXPECTED_TOOLS if t.startswith("sistat_")},
    "ch": {t for t in EXPECTED_TOOLS if t.startswith("bfs_")},
    "is": {t for t in EXPECTED_TOOLS if t.startswith("hagstofa_")},
    "hr": {t for t in EXPECTED_TOOLS if t.startswith("dzs_")},
    "cy": {t for t in EXPECTED_TOOLS if t.startswith("cystat_")},
    "mk": {t for t in EXPECTED_TOOLS if t.startswith("makstat_")},
    "md": {t for t in EXPECTED_TOOLS if t.startswith("statmd_")},
    "xk": {t for t in EXPECTED_TOOLS if t.startswith("ask_")},
}
COUNTRY_LABELS = {
    "de": {"de guide", "German query", "GovData slice"},
    "nl": {"nl guide", "Dutch unemployment", "English house prices"},
    "se": {"se guide", "Swedish unemployment"},
    "fi": {"fi guide", "Finnish consumer prices"},
    "ee": {"ee guide", "Estonian consumer prices"},
    "lv": {"lv guide", "Latvian population"},
    "no": {"no guide", "Norwegian unemployment", "Norwegian city population"},
    "si": {"si guide", "Slovenian unemployment", "Slovenian city population"},
    "ch": {"ch guide", "Swiss hotel nights", "Swiss city population"},
    "is": {"Icelandic population", "is guide"},
    "hr": {"Croatian population", "hr guide"},
    "cy": {"Cypriot unemployment", "cy guide"},
    "mk": {"Macedonian population", "mk guide"},
    "md": {"Moldovan unemployment", "md guide"},
    "xk": {"Kosovan population", "xk guide"},
}
SHARED = {"find_data", "country_guide", "dataeu_use_cases"}  # tools that serve several countries

# An upstream outage reaches the tool as 'Error: <host> error 500 after 3 attempts' (or unreachable / timed out).
UPSTREAM_DOWN = re.compile(r"^Error: [\w.-]+ (?:error 5\d\d|unreachable|timed out)")

Check = Callable[[str], str | None]  # returns an error message, or None when OK


def contains(*needles: str) -> Check:
    return lambda out: next((f"missing {n!r}" for n in needles if n not in out), None)


def starts(prefix: str) -> Check:
    return lambda out: None if out.startswith(prefix) else f"expected to start with {prefix!r}"


def no_error(out: str) -> str | None:
    return f"tool returned {out.splitlines()[0]!r}" if out.startswith("Error") else None


def max_rows(n: int) -> Check:
    def check(out: str) -> str | None:
        rows = [line for line in out.splitlines()[1:] if not line.startswith(("#", "source:"))]
        return None if len(rows) <= n else f"{len(rows)} rows > limit {n}"

    return check


def cites_source(out: str) -> str | None:
    last = out.strip().splitlines()[-1] if out.strip() else ""
    return None if last.startswith("source: http") and " · licence: " in last else f"no source line: {last[:80]!r}"


def first_row_id(*ids: str) -> Check:
    """find_data's rank-1 row: rank|match|source|id|…"""

    def check(out: str) -> str | None:
        row = next((ln for ln in out.splitlines() if ln.startswith("1|")), "")
        got = row.split("|")[3] if row.count("|") >= 3 else ""
        return None if got in ids else f"rank 1 is {row[:70]!r}, want one of {ids}"

    return check


def ranked(out: str) -> str | None:
    lines = out.splitlines()
    ok = len(lines) > 2 and lines[1] == "rank|match|source|id|title|period|breakdowns|next call"
    return None if ok else "not a ranked list"


# (tool, label, args, checks)
CASES: list[tuple[str, str, dict, list[Check]]] = [
    # Cross-source map
    (
        "find_data",
        "house prices (EU + DE)",
        {"query": "house prices"},
        [no_error, ranked, contains("|Eurostat|prc_hpi", "let them choose")],
    ),
    (
        "find_data",
        "headline: unemployment rate",
        {"query": "unemployment rate"},
        [no_error, first_row_id("une_rt_m", "une_rt_a", "une_rt_q", "tps00203", "teilm020")],
    ),
    (
        "find_data",
        "French query",
        {"query": "chômage"},
        [no_error, first_row_id("une_rt_m", "une_rt_a", "une_rt_q", "tps00203", "teilm020")],
    ),
    (
        "country_guide",
        "coverage overview",
        {},
        [no_error, starts("code|country|sources"), contains("\nnl|Netherlands|")],
    ),
    (
        "find_data",
        "no country named",
        {"query": "house prices"},
        [no_error, contains("# No country named. Matches exist for:")],
    ),
    (
        "find_data",
        "uncovered country",
        {"query": "unemployment Slovakia"},
        [no_error, contains("# No national source for geo=SK")],
    ),
    (
        "country_guide",
        "country without a guide",
        {"country": "fr"},
        [starts("No guide for that country yet. Available: eu")],
    ),
    ("find_data", "agri-food synonym", {"query": "pork prices"}, [no_error, contains("pigmeat/prices", "agri_data(")]),
    ("find_data", "parliament", {"query": "how did MEPs vote"}, [no_error, contains("ep_votes(")]),
    # Eurostat family
    (
        "eurostat_search",
        "house prices",
        {"query": "house price index", "limit": 5},
        [no_error, starts("id|title|period|updated"), contains("prc_hpi_q"), max_rows(5)],
    ),
    ("eurostat_search", "DG TAXUD", {"query": "implicit tax", "agency": "taxud"}, [no_error, contains("TAX_ITR")]),
    (
        "eurostat_describe",
        "prc_hpi_q",
        {"dataset_id": "prc_hpi_q"},
        [no_error, starts("PRC_HPI_Q:"), contains("geo|", "unit|")],
    ),
    (
        "eurostat_describe",
        "DG EMPL id with $",
        {"dataset_id": "LMP_EXPME$HR", "agency": "empl"},
        [no_error, contains("LMP_TYPE|")],
    ),
    (
        "eurostat_codes",
        "geo Netherlands",
        {"dataset_id": "prc_hpi_q", "dimension": "geo", "query": "Netherlands"},
        [no_error, contains("NL|Netherlands")],
    ),
    (
        "eurostat_data",
        "NL house price index",
        {"dataset_id": "prc_hpi_q", "filters": {"geo": ["NL"], "purchase": ["TOTAL"], "unit": ["I15_Q"]}, "last_n": 4},
        [no_error, contains("fixed:", "Netherlands"), max_rows(6), cites_source],
    ),
    ("eurostat_data", "too broad rejected", {"dataset_id": "nama_10_gdp"}, [starts("Error: query too broad")]),
    # Agri-food
    ("agri_endpoints", "cereal", {"query": "cereal"}, [no_error, contains("cereal/prices|", "code lookups")]),
    (
        "agri_data",
        "NL pig prices",
        {"endpoint": "pigmeat/prices", "params": {"memberStateCodes": "NL", "pigClasses": "E"}, "limit": 5},
        [no_error, contains("price"), max_rows(7), cites_source],
    ),
    (
        "agri_data",
        "missing required param",
        {"endpoint": "oliveOil/production"},
        [starts("Error: oliveOil/production requires: granularity")],
    ),
    # European Parliament
    (
        "ep_meps",
        "Dutch MEPs",
        {"country": "NL"},
        [no_error, starts("id|name|country|group"), contains("|NL|"), cites_source],
    ),
    (
        "ep_votes",
        "plenary 2026-07-08",
        {"date": "2026-07-08", "roll_call_only": True, "limit": 5},
        [no_error, starts("topic|item|outcome"), max_rows(6)],
    ),
    (
        "ep_query",
        "adopted texts search",
        {"endpoint": "adopted-texts", "params": {"text": "housing"}, "limit": 2},
        [no_error, contains("title:", "files:")],
    ),
    # data.europa.eu
    (
        "dataeu_search",
        "NL datasets",
        {"query": "air quality", "country": "nl", "limit": 5},
        [no_error, starts("id|title|country"), max_rows(6)],
    ),
    (
        "dataeu_search",
        "health, good quality",
        {"query": "hospital", "category": "health", "min_quality": "good", "limit": 3},
        [no_error, starts("id|title|country|catalogue|formats|modified|about"), max_rows(4)],
    ),
    (
        "dataeu_search",
        "newest first",
        {"query": "air quality", "sort": "newest", "limit": 3},
        [no_error, starts("id|title|country"), max_rows(4)],
    ),
    ("dataeu_preview", "unknown dataset", {"dataset_id": "nope-0000"}, [starts("Error: Unknown dataset")]),
    (
        "dataeu_facets",
        "NL air quality by catalogue",
        {"query": "air quality", "country": "nl", "by": "catalogue,format", "top": 5},
        [no_error, contains("datasets match", "catalogue|datasets|name", "format|datasets|name")],
    ),
    (
        "dataeu_sparql",
        "format counts",
        {
            "query": "SELECT ?f (COUNT(*) AS ?n) WHERE { ?d <http://purl.org/dc/terms/format> ?f } GROUP BY ?f ORDER BY DESC(?n)",
            "limit": 3,
        },
        [no_error, starts("f|n")],
    ),
    ("dataeu_sparql", "write rejected", {"query": "DELETE WHERE { ?s ?p ?o }"}, [starts("Error: Only read-only")]),
    ("dataeu_quality", "Netherlands", {"scope": "country", "id": "NLD"}, [no_error, contains("score", "metric|level")]),
    ("dataeu_use_cases", "Dutch use cases", {"country": "Netherlands", "limit": 3}, [no_error, max_rows(4)]),
    # Germany: GovData catalogue + Destatis GENESIS tables
    ("country_guide", "de guide", {"country": "de"}, [no_error, starts("# Germany"), contains("govdata_table")]),
    (
        "find_data",
        "German query",
        {"query": "Bevölkerung Bundesländer"},
        [no_error, ranked, contains("|Destatis|", 'govdata_table("12411-0010")')],
    ),
    (
        "find_data",
        "GovData slice",
        {"query": "groundwater measurements", "sources": ["GovData"]},
        [no_error, contains("govdata_search(")],
    ),
    (
        "govdata_search",
        "English terms translated",
        {"query": "population berlin", "limit": 5},
        [no_error, contains("id|title"), contains("berlin"), max_rows(6)],
    ),
    (
        "govdata_search",
        "Destatis values column",
        {"query": "Bevölkerung Bundesländer", "publisher": "statistisches", "limit": 5},
        [no_error, contains('govdata_table("')],
    ),
    ("govdata_search", "bad theme", {"query": "x", "theme": "space"}, [starts("Error: Unknown theme")]),
    (
        "govdata_dataset",
        "Destatis dataset",
        {"dataset_id": "kraftfahrzeugbestand-bundeslander-stichtag-kraftfahrzeugarten"},
        [no_error, contains('values: govdata_table("46251-0010")', "files (n|format|name|url)")],
    ),
    (
        "govdata_preview",
        "Destatis file redirects",
        {"dataset_id": "kraftfahrzeugbestand-bundeslander-stichtag-kraftfahrzeugarten"},
        [contains('govdata_table("46251-0010")')],
    ),
    (
        "govdata_table",
        "population by state",
        {"table_id": "12411-0010", "query": "Bayern", "last_n": 2},
        [no_error, contains("fixed: label=Bayern", "Stichtag 31.12."), max_rows(8), cites_source],
    ),
    (
        "govdata_table",
        "CPI monthly",
        {"table_id": "61111-0002", "last_n": 1},
        [no_error, contains("Verbraucherpreisindex 2020=100|")],
    ),
    ("govdata_table", "unknown table", {"table_id": "99999-9999"}, [starts("Error: Unknown Destatis table")]),
    # Netherlands: CBS OData
    ("country_guide", "nl guide", {"country": "nl"}, [no_error, starts("# Netherlands"), contains("cbs_data")]),
    (
        "find_data",
        "Dutch unemployment",
        {"query": "werkloosheid"},
        [no_error, ranked, contains("|CBS|", 'cbs_describe("80590ned")')],
    ),
    (
        "find_data",
        "English house prices",
        {"query": "house prices Netherlands", "sources": ["CBS"]},
        [no_error, ranked, contains("cbs_describe(")],
    ),
    (
        "cbs_search",
        "English terms translated",
        {"query": "population municipality", "limit": 5},
        [no_error, contains("id|title"), max_rows(6)],
    ),
    ("cbs_search", "no match", {"query": "zzzzqq"}, [starts("No tables match")]),
    (
        "cbs_describe",
        "population by region",
        {"dataset_id": "37230ned"},
        [no_error, contains("RegioS|", "Perioden|", "M000098|")],
    ),
    (
        "cbs_codes",
        "Den Haag alias",
        {"dataset_id": "37230ned", "dimension": "RegioS", "query": "Den Haag"},
        [no_error, contains("GM0518|")],
    ),
    (
        "cbs_codes",
        "unknown dimension",
        {"dataset_id": "37230ned", "dimension": "Nope"},
        [starts("Error: Unknown dimension")],
    ),
    (
        "cbs_data",
        "Amsterdam population",
        {"dataset_id": "37230ned", "measures": ["M000098"], "filters": {"RegioS": ["GM0363"]}, "latest": True},
        [no_error, contains("fixed: Regio's=Amsterdam"), max_rows(4), cites_source],
    ),
    (
        "cbs_data",
        "measure groups kept",
        {"dataset_id": "80590ned", "latest": True, "limit": 20},
        [no_error, contains("Werkloosheidspercentage: Seizoengecorrigeerd"), cites_source],
    ),
    ("cbs_data", "too broad", {"dataset_id": "37230ned"}, [starts("Error: query too broad")]),
    ("cbs_data", "unknown table", {"dataset_id": "00000xx"}, [starts("Error: Unknown CBS table")]),
    ("cbs_releases", "next week", {"days": 7, "limit": 5}, [no_error, max_rows(6)]),
    # Sweden, Finland, Estonia, Latvia: PxWeb tables
    ("country_guide", "se guide", {"country": "se"}, [no_error, starts("# Sweden"), contains("scb_data", "CKM")]),
    ("country_guide", "fi guide", {"country": "fi"}, [no_error, starts("# Finland"), contains("statfin_data")]),
    (
        "country_guide",
        "ee guide",
        {"country": "ee"},
        [no_error, starts("# Estonia"), contains("statee_data", "CC BY-SA")],
    ),
    ("country_guide", "lv guide", {"country": "lv"}, [no_error, starts("# Latvia"), contains("csb_data")]),
    ("country_guide", "no guide", {"country": "no"}, [no_error, starts("# Norway"), contains("ssb_data", "Mainland")]),
    (
        "country_guide",
        "si guide",
        {"country": "si"},
        [no_error, starts("# Slovenia"), contains("sistat_data", "less reliable estimate")],
    ),
    (
        "find_data",
        "Swedish unemployment",
        {"query": "arbetslöshet", "sources": ["SCB"]},
        [no_error, ranked, contains("|SCB|", "scb_describe(")],
    ),
    (
        "find_data",
        "Finnish consumer prices",
        {"query": "kuluttajahinnat", "sources": ["StatFin"]},
        [no_error, ranked, contains("|StatFin|", "statfin_describe(")],
    ),
    (
        "find_data",
        "Estonian consumer prices",
        {"query": "tarbijahinnad", "sources": ["StatEE"]},
        [no_error, ranked, contains("|StatEE|", "IA002")],
    ),
    (
        "find_data",
        "Latvian population",
        {"query": "iedzīvotāji", "sources": ["CSB"]},
        [no_error, ranked, contains("|CSB|", "csb_describe(")],
    ),
    (
        "find_data",
        "Norwegian unemployment",
        {"query": "arbeidsledighet", "sources": ["SSB"]},
        [no_error, ranked, contains("|SSB|13760|", 'ssb_describe("13760")')],
    ),
    (
        "country_guide",
        "ch guide",
        {"country": "ch"},
        [no_error, starts("# Switzerland"), contains("bfs_data", "Swiss Stats Explorer")],
    ),
    (
        "find_data",
        "Swiss hotel nights",
        {"query": "Logiernächte", "sources": ["BFS"]},
        [no_error, ranked, contains("|BFS|px-x-1003020000_102/px-x-1003020000_102.px|")],
    ),
    (
        "find_data",
        "Swiss city population",
        {"query": "population Geneva", "ask_user": False},
        [no_error, ranked, contains("|BFS|px-x-0102010000_101/", "# Switzerland: national source BFS")],
    ),
    (
        "find_data",
        "Slovenian unemployment",
        {"query": "brezposelnost", "sources": ["SiStat"]},
        [no_error, ranked, contains("|SiStat|0762013S.px|", 'sistat_describe("0762013S.px")')],
    ),
    (
        "find_data",
        "Slovenian city population",
        {"query": "population Ljubljana", "ask_user": False},
        [no_error, ranked, contains("|SiStat|05C4003S.px|", "# Slovenia: national source SiStat")],
    ),
    (
        "find_data",
        "Norwegian city population",
        {"query": "population Bergen", "ask_user": False},
        [no_error, ranked, contains("|SSB|07459|", "# Norway: national source SSB")],
    ),
    (
        "scb_search",
        "table found",
        {"query": "population by region marital status age sex"},
        [no_error, contains("BefolkningNy"), max_rows(12)],
    ),
    (
        "scb_describe",
        "population table",
        {"table_id": "BefolkningNy"},
        [no_error, contains("Region|region|", "BE0101N1|Population", "optional"), max_rows(30)],
    ),
    (
        "scb_codes",
        "Gothenburg alias",
        {"table_id": "BefolkningNy", "variable": "region", "query": "Gothenburg"},
        [no_error, contains("1480|Göteborg")],
    ),
    (
        "scb_data",
        "Sweden and Stockholm",
        {"table_id": "BefolkningNy", "filters": {"region": ["00", "0180"], "ContentsCode": ["BE0101N1"]}, "last_n": 1},
        [no_error, contains("Sweden|", "Stockholm|", "licence: CC0 1.0"), cites_source, max_rows(8)],
    ),
    (
        "scb_data",
        "ckm note",
        {"table_id": "BefolkManadCKM", "filters": {"region": ["00"], "Alder": ["TotSA"]}},
        [no_error, contains("# note: this table uses SCB's Cell Key Method")],
    ),
    ("scb_data", "unknown table", {"table_id": "NoSuchTable"}, [starts("Error: Unknown SCB table")]),
    (
        "statfin_search",
        "table found",
        {"query": "key figures population region"},
        [no_error, contains("11ra.px"), max_rows(12)],
    ),
    (
        "statfin_describe",
        "key figures",
        {"table_id": "11ra"},
        [no_error, contains("Area|", "vaerak-vaesto|Population 31 Dec"), max_rows(60)],
    ),
    (
        "statfin_codes",
        "Helsinki",
        {"table_id": "11ra", "variable": "Area", "query": "Helsinki"},
        [no_error, contains("KU091|Helsinki")],
    ),
    (
        "statfin_data",
        "Helsinki population",
        {"table_id": "11ra", "filters": {"Area": ["KU091", "SSS"], "Information": ["vaerak-vaesto"]}, "last_n": 1},
        [no_error, contains("Helsinki|", "WHOLE COUNTRY|", "licence: CC BY 4.0"), cites_source, max_rows(8)],
    ),
    ("statfin_data", "many measures need a choice", {"table_id": "11ra"}, [starts("Error: Choose values for:")]),
    (
        "statee_search",
        "table found",
        {"query": "population by sex age place of residence"},
        [no_error, contains("RV0240"), max_rows(12)],
    ),
    (
        "statee_describe",
        "population table",
        {"table_id": "RV0240"},
        [no_error, contains("Place of residence", "Age"), max_rows(20)],
    ),
    (
        "statee_codes",
        "Tallinn",
        {"table_id": "RV0240", "variable": "Place of residence", "query": "Tallinn"},
        [no_error, contains("784|..Tallinn")],
    ),
    (
        "statee_data",
        "Tallinn population",
        {
            "table_id": "RV0240",
            "filters": {"Place of residence": ["784", "00"], "Age": ["Total"], "Sex": ["Males and females"]},
            "last_n": 1,
        },
        [no_error, contains("..Tallinn|", "Whole country|", "licence: CC BY-SA 4.0"), cites_source, max_rows(6)],
    ),
    (
        "statee_search",
        "archived tables are hidden",
        {"query": "population"},
        [no_error, lambda out: "discontinued tables shown by default" if "[discontinued]" in out else None],
    ),
    ("csb_search", "table found", {"query": "life expectancy"}, [no_error, contains("IRP010"), max_rows(12)]),
    (
        "csb_describe",
        "population by area",
        {"table_id": "POP/IR/IRD/IRD081"},
        [no_error, contains("AREA|Territorial unit|", "SEX|Sex|"), max_rows(20)],
    ),
    (
        "csb_codes",
        "Riga",
        {"table_id": "POP/IR/IRD/IRD081", "variable": "AREA", "query": "Riga"},
        [no_error, contains("LV0001000|Riga")],
    ),
    (
        "csb_data",
        "Riga and Daugavpils",
        {
            "table_id": "POP/IR/IRD/IRD081",
            "filters": {"AREA": ["LV0001000", "LV0002000"], "SEX": ["T"], "AgeGroup": ["TOTAL"]},
        },
        [no_error, contains("Riga|", "Daugavpils|", "Official Statistics Portal"), cites_source, max_rows(6)],
    ),
    ("csb_data", "required choice", {"table_id": "IRS010"}, [starts("Error: Choose values for: INDICATOR")]),
    ("ssb_search", "table found", {"query": "unemployment rate"}, [no_error, contains("13760|"), max_rows(12)]),
    (
        "ssb_search",
        "closed series are hidden",
        {"query": "consumer price index"},
        [no_error, contains("14700|"), lambda out: "closed series shown by default" if "03013|" in out else None],
    ),
    (
        "ssb_describe",
        "population by region",
        {"table_id": "7459"},
        [no_error, starts("07459: Population"), contains("Region|region|", "Kjonn|sex|", "municipality"), max_rows(20)],
    ),
    (
        "ssb_codes",
        "Bergen",
        {"table_id": "07459", "variable": "Region", "query": "Bergen"},
        [no_error, contains("4601|Bergen")],
    ),
    (
        "ssb_data",
        "Oslo, Bergen, Trondheim",
        {"table_id": "07459", "filters": {"Region": ["0301", "4601", "5001"]}},
        [
            no_error,
            contains("Oslo - Oslove|", "Bergen|", "Trondheim - Tråante|", "CC BY 4.0"),
            cites_source,
            max_rows(8),
        ],
    ),
    (
        "ssb_data",
        "inflation",
        {"table_id": "14700", "filters": {"ContentsCode": ["Tolvmanedersendring"]}, "last_n": 2},
        [no_error, contains("12-month rate (per cent)"), cites_source, max_rows(8)],
    ),
    ("ssb_data", "required choice", {"table_id": "13760"}, [starts("Error: Choose values for: Justering")]),
    ("bfs_search", "table found", {"query": "wages"}, [no_error, contains("px-x-0304010000_201.px|"), max_rows(12)]),
    (
        "bfs_describe",
        "population by commune",
        {"table_id": "0102010000_101"},
        [no_error, starts("px-x-0102010000_101.px: "), contains("Jahr|Jahr|2010…", "time: newest", "required")],
    ),
    (
        "bfs_codes",
        "Genève",
        {"table_id": "0102010000_101", "variable": "Kanton (-) / Bezirk (>>) / Gemeinde (......)", "query": "Genève"},
        [no_error, contains("6621|......6621 Genève")],
    ),
    (
        "bfs_data",
        "Zürich and Genève",
        {
            "table_id": "0102010000_101",
            "filters": {"Kanton (-) / Bezirk (>>) / Gemeinde (......)": ["0261", "6621"], "Bevölkerungstyp": ["1"]},
        },
        [no_error, contains("0261 Zürich|", "6621 Genève|", "BFS"), cites_source, max_rows(8)],
    ),
    (
        "bfs_data",
        "uncertain wages",
        {
            "table_id": "0304010000_201",
            "filters": {
                "Grossregion": ["4"],
                "Wirtschaftsabteilung": ["*"],
                "Berufliche Stellung": ["0"],
                "Geschlecht": ["1"],
                "Zentralwert und andere Perzentile": ["1"],
            },
            "limit": 10,
        },
        [no_error, contains("|(", "( ) = statistically uncertain value"), cites_source],
    ),
    (
        "bfs_data",
        "required choice",
        {"table_id": "0102010000_101"},
        [starts("Error: Choose values for: Bevölkerungstyp")],
    ),
    (
        "sistat_search",
        "table found",
        {"query": "house price indices"},
        [no_error, contains("0419001S.px|"), max_rows(12)],
    ),
    (
        "sistat_describe",
        "population by municipality",
        {"table_id": "05C4003S"},
        [no_error, starts("05C4003S.px: Population"), contains("OBČINE|MUNICIPALITIES|", "required"), max_rows(12)],
    ),
    (
        "sistat_codes",
        "Ljubljana",
        {"table_id": "05C4003S", "variable": "MUNICIPALITIES", "query": "Ljubljana"},
        [no_error, contains("061|Ljubljana")],
    ),
    (
        "sistat_data",
        "Ljubljana and Maribor",
        {"table_id": "05C4003S", "filters": {"MUNICIPALITIES": ["061", "070"], "AGE": ["999"]}},
        [no_error, contains("Ljubljana|", "Maribor|", "SURS"), cites_source, max_rows(8)],
    ),
    (
        "sistat_data",
        "flagged estimates",
        {
            "table_id": "0762011S",
            "filters": {"COHESION REGION": ["1"], "UNEMPLOYED PERSONS": ["*"], "SEX": ["2"], "MEASURES": ["01"]},
            "last_n": 1,
        },
        [
            no_error,
            contains("(M)", "# symbols (Statistical Office of the Republic of Slovenia): M = less reliable"),
            cites_source,
        ],
    ),
    ("sistat_data", "required choice", {"table_id": "05C4003S"}, [starts("Error: Choose values for: OBČINE")]),
    (
        "ssb_data",
        "bad code",
        {"table_id": "07459", "filters": {"Region": ["9999x"]}},
        [starts("Error: Unknown value '9999x' for Region")],
    ),
    (
        "csb_data",
        "bad code",
        {"table_id": "IRS010", "filters": {"INDICATOR": ["BAD"]}},
        [starts("Error: Unknown value 'BAD' for INDICATOR")],
    ),
    # Iceland: PxWeb (Hagstofa)
    ("country_guide", "is guide", {"country": "is"}, [no_error, starts("# Iceland"), contains("hagstofa_data")]),
    ("hagstofa_search", "table found", {"query": "unemployment rate"}, [no_error, contains("VIN00910"), max_rows(12)]),
    (
        "hagstofa_describe",
        "population by municipality",
        {"table_id": "Ibuar/mannfjoldi/2_byggdir/sveitarfelog/MAN02005.px"},
        [no_error, contains("Sveitarfélag|Municipality|", "Aldur|Age|"), max_rows(20)],
    ),
    (
        "hagstofa_codes",
        "Reykjavik",
        {"table_id": "MAN02005.px", "variable": "Sveitarfélag", "query": "Reykjav"},
        [no_error, contains("0000|Reykjavikurborg")],
    ),
    (
        "hagstofa_data",
        "Reykjavik and Kopavogur",
        {"table_id": "MAN02005.px", "filters": {"Sveitarfélag": ["0000", "1000"], "Aldur": ["-1"], "Kyn": ["0"]}},
        [no_error, contains("Reykjavikurborg|", "Kopavogsbaer|", "CC BY 4.0"), cites_source, max_rows(8)],
    ),
    (
        "hagstofa_data",
        "required choice",
        {"table_id": "MAN02005.px"},
        [starts("Error: Choose values for: Sveitarfélag")],
    ),
    (
        "find_data",
        "Icelandic population",
        {"query": "mannfjöldi", "sources": ["Hagstofa"]},
        [no_error, ranked, contains("|Hagstofa|", "hagstofa_describe(")],
    ),
    # Croatia: PxWeb (DZS)
    ("country_guide", "hr guide", {"country": "hr"}, [no_error, starts("# Croatia"), contains("dzs_data")]),
    ("dzs_search", "table found", {"query": "unemployment rate"}, [no_error, contains("T1_NEZ"), max_rows(12)]),
    (
        "dzs_describe",
        "population by town",
        {"table_id": "SP31_2"},
        [no_error, contains("Prostorna jedinica|Spatial Units|", "Godina|Year|"), max_rows(20)],
    ),
    (
        "dzs_codes",
        "Zagreb",
        {"table_id": "SP31_2", "variable": "Prostorna jedinica", "query": "Zagreb"},
        [no_error, contains("576|CITY OF ZAGREB")],
    ),
    (
        "dzs_data",
        "Zagreb population",
        {"table_id": "SP31_2", "filters": {"Prostorna jedinica": ["0", "576"], "Spol": ["0"], "Godina": ["24"]}},
        [no_error, contains("CITY OF ZAGREB|", "Croatian Bureau of Statistics"), cites_source, max_rows(8)],
    ),
    ("dzs_data", "required choice", {"table_id": "SP31_2"}, [starts("Error: Choose values for: Prostorna jedinica")]),
    (
        "dzs_data",
        "consumer prices",
        {"table_id": "ME_PS10", "filters": {"ECOICOP, ver. 2": ["00"], "Indikatori": ["1"]}, "last_n": 2},
        [no_error, contains("CONSUMER PRICE INDEX"), cites_source, max_rows(10)],
    ),
    (
        "find_data",
        "Croatian population",
        {"query": "stanovnika", "sources": ["DZS"]},
        [no_error, ranked, contains("|DZS|", "dzs_describe(")],
    ),
    # Cyprus: PxWeb (CYSTAT)
    ("country_guide", "cy guide", {"country": "cy"}, [no_error, starts("# Cyprus"), contains("cystat_data")]),
    ("cystat_search", "table found", {"query": "life expectancy"}, [no_error, contains("1830226E"), max_rows(12)]),
    (
        "cystat_describe",
        "population by district",
        {"table_id": "1820055E.px"},
        [no_error, contains("DISTRICT|DISTRICT|", "NUMBER, PERCENTAGE|"), max_rows(20)],
    ),
    (
        "cystat_codes",
        "Nicosia",
        {"table_id": "1820055E.px", "variable": "DISTRICT", "query": "Nicosia"},
        [no_error, contains("1|Lefkosia")],
    ),
    (
        "cystat_data",
        "Lefkosia municipality (census 2021)",
        {
            "table_id": "1891108E.px",
            "filters": {"DISTRICT, MUNICIPALITY/COMMUNITY": ["1000"], "SEX": ["0"], "AGE": ["0"]},
        },
        [no_error, contains("56479", "cystat.gov.cy"), cites_source, max_rows(8)],
    ),
    (
        "cystat_data",
        "required choice",
        {"table_id": "1820055E.px"},
        [starts("Error: Choose values for: URBAN/RURAL AREAS")],
    ),
    (
        "find_data",
        "Cypriot unemployment",
        {"query": "ανεργία Κύπρος", "sources": ["CYSTAT"]},
        [no_error, ranked, contains("|CYSTAT|", "cystat_describe(")],
    ),
    # North Macedonia: PxWeb (MakStat)
    ("country_guide", "mk guide", {"country": "mk"}, [no_error, starts("# North Macedonia"), contains("makstat_data")]),
    (
        "makstat_search",
        "table found",
        {"query": "unemployment rate"},
        [no_error, contains("088_PazTrud_Mk_StapNev_ml.px"), max_rows(12)],
    ),
    (
        "makstat_search",
        "Macedonian query",
        {"query": "невработеност стапка"},
        [no_error, contains("088_PazTrud_Mk_StapNev_ml.px"), max_rows(12)],
    ),
    (
        "makstat_describe",
        "population by region",
        {"table_id": "31122021_Reg_Za_PX.px"},
        [no_error, contains("Регион|Region|", "Година|Year|"), max_rows(20)],
    ),
    (
        "makstat_codes",
        "Skopje Region",
        {"table_id": "31122021_Reg_Za_PX.px", "variable": "Регион", "query": "Skopje"},
        [no_error, contains("008|Skopje Region")],
    ),
    (
        "makstat_data",
        "Skopje Region population",
        {
            "table_id": "31122021_Reg_Za_PX.px",
            "filters": {"Регион": ["008"], "Возраст": ["1000"], "Пол": ["0"]},
            "last_n": 2,
        },
        [no_error, contains("Skopje Region", "MakStat database"), cites_source, max_rows(8)],
    ),
    (
        "makstat_data",
        "required choice",
        {"table_id": "31122021_Ops_Za_PX.px"},
        [starts("Error: Choose values for: Општина")],
    ),
    (
        "find_data",
        "Macedonian population",
        {"query": "население", "sources": ["MakStat"]},
        [no_error, ranked, contains("|MakStat|", "makstat_describe(")],
    ),
    # Moldova: PxWeb (NBS Moldova)
    ("country_guide", "md guide", {"country": "md"}, [no_error, starts("# Moldova"), contains("statmd_data")]),
    ("statmd_search", "table found", {"query": "unemployment rate"}, [no_error, contains("MUN160100"), max_rows(12)]),
    ("statmd_search", "Romanian query", {"query": "rata somajului"}, [no_error, contains("MUN160100"), max_rows(12)]),
    (
        "statmd_describe",
        "population by district",
        {"table_id": "20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px"},
        [no_error, contains("Raioane|Districts|", "Sexe|Sex|"), max_rows(20)],
    ),
    (
        "statmd_codes",
        "Chisinau",
        {
            "table_id": "20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px",
            "variable": "Raioane",
            "query": "chisinau",
        },
        [no_error, contains("01|Mun.Chisinau")],
    ),
    (
        "statmd_data",
        "Chisinau population",
        {
            "table_id": "20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px",
            "filters": {"Raioane": ["01"], "Grupe de varsta": ["0"], "Ani": ["2026"], "Medii": ["0"], "Sexe": ["0"]},
        },
        [no_error, contains("714488", "statistica"), cites_source, max_rows(6)],
    ),
    (
        "statmd_data",
        "required choice",
        {"table_id": "PRE012100", "filters": {"Ani": ["2026"]}},
        [starts("Error: Choose values for: Luni")],
    ),
    (
        "find_data",
        "Moldovan unemployment",
        {"query": "rata somajului", "sources": ["NBS Moldova"]},
        [no_error, ranked, contains("|NBS Moldova|", "statmd_describe(")],
    ),
    # Kosovo: PxWeb (ASK)
    ("country_guide", "xk guide", {"country": "xk"}, [no_error, starts("# Kosovo"), contains("ask_data")]),
    ("ask_search", "table found", {"query": "unemployment rate"}, [no_error, contains("tab20.px"), max_rows(12)]),
    (
        "ask_describe",
        "population estimate",
        {"table_id": "Population/Estimate, projection and structure of population/Population estimate/tab03.px"},
        [no_error, contains("Viti|Year|", "Komuna|Municipality|"), max_rows(20)],
    ),
    (
        "ask_codes",
        "Prishtina",
        {
            "table_id": "Population/Estimate, projection and structure of population/Population estimate/tab03.px",
            "variable": "Komuna",
            "query": "Prishtina",
        },
        [no_error, contains("18|Prishtinë")],
    ),
    (
        "ask_data",
        "Prishtinë and Kosovo 2024",
        {
            "table_id": "Population/Estimate, projection and structure of population/Population estimate/tab03.px",
            "filters": {"Viti": ["2024"], "Komuna": ["Prishtinë", "Total"], "Variabla": ["4"]},
        },
        [no_error, contains("Prishtinë|", "Kosovo Agency of Statistics"), cites_source, max_rows(8)],
    ),
    (
        "ask_data",
        "required choice",
        {
            "table_id": "Population/Estimate, projection and structure of population/Population estimate/tab03.px",
            "filters": {"Viti": ["2024"]},
        },
        [starts("Error: Choose values for: Komuna")],
    ),
    (
        "find_data",
        "Kosovan population",
        {"query": "popullsia e Kosovës", "sources": ["ASK"]},
        [no_error, ranked, contains("|ASK|", "ask_describe(")],
    ),
]


def in_country(cc: str, tool: str, label: str) -> bool:
    """Does this case test country `cc`? Shared tools are matched by label; eu takes the rest."""
    if tool in SHARED and tool != "dataeu_use_cases":
        other = set().union(*(v for k, v in COUNTRY_LABELS.items() if k != cc))
        return label in COUNTRY_LABELS[cc] if cc in COUNTRY_LABELS else label not in other
    return tool in COUNTRY_TOOLS[cc]


async def main(only: set[str], country: str | None = None) -> int:
    if not SERVER.exists():
        print(f"FAIL server binary not found: {SERVER} (run `uv sync`)")
        return 1
    transport = StdioTransport(command=str(SERVER), args=[], cwd=str(ROOT))
    failures = 0
    skipped = 0
    async with Client(transport, timeout=180) as c:
        tools = {t.name for t in await c.list_tools()}
        if country:
            missing = COUNTRY_TOOLS[country] - tools
            failures += bool(missing)
            print(
                f"{'FAIL' if missing else 'PASS'}  list_tools ({country}): missing {sorted(missing)}"
                if missing
                else f"PASS  list_tools ({country}): {len(COUNTRY_TOOLS[country])} tools"
            )
        elif not only:
            ok = tools == EXPECTED_TOOLS
            failures += not ok
            print(f"{'PASS' if ok else 'FAIL'}  list_tools: {sorted(tools)}")
        for tool, label, args, checks in CASES:
            if only and tool not in only:
                continue
            if country and not in_country(country, tool, label):
                continue
            t0 = time.perf_counter()
            try:
                r = await c.call_tool(tool, args, raise_on_error=False)
                out = "".join(getattr(b, "text", "") for b in r.content)
                errs = [e for chk in checks if (e := chk(out))]
            except Exception as e:  # noqa: BLE001
                out, errs = "", [f"{type(e).__name__}: {e}"]
            if len(out) > MAX_CHARS:
                errs.append(f"response too large ({len(out)} chars)")
            dt = time.perf_counter() - t0
            if UPSTREAM_DOWN.match(out):  # the data source is down: nothing this server can fix or prove
                skipped += 1
                print(f"SKIP  {tool} / {label}  ({dt:.1f}s) upstream down: {out[:120]}")
                continue
            status = "FAIL" if errs else "PASS"
            failures += bool(errs)
            print(f"{status}  {tool} / {label}  ({dt:.1f}s, ~{len(out) // 4} tok)")
            for e in errs:
                print(f"      - {e}")
            if errs and out:
                print("      output: " + out[:400].replace("\n", "\n              "))
    total = sum(
        1 for t, label, *_ in CASES if (not only or t in only) and (not country or in_country(country, t, label))
    ) + (0 if only and not country else 1)
    print(
        f"\n{total - failures - skipped}/{total} passed" + (f", {skipped} skipped (upstream down)" if skipped else "")
    )
    return 1 if failures else 0


if __name__ == "__main__":
    argv = sys.argv[1:]
    cc = None
    if "--country" in argv:
        i = argv.index("--country")
        cc = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i : i + 2]
        if cc not in COUNTRY_TOOLS:
            sys.exit(f"unknown country {cc!r}; known: {', '.join(COUNTRY_TOOLS)}")
    sys.exit(asyncio.run(main(set(argv), cc)))
