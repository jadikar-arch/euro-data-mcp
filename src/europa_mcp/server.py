"""europa-mcp: one MCP server for open data across Europe.

The core is country-agnostic: it loads every package in `countries/`, serves their usage guides
from `skills/` (as skill:// resources and via `country_guide`), and runs `find_data`, which
maps a topic to the best dataset or endpoint across all countries.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from importlib import metadata
from importlib.resources import files
from pathlib import Path
from typing import Any

import mcp.types as mcp_types
from fastmcp import Context, FastMCP
from fastmcp.skills.provider import SkillsDirectoryProvider

from . import ask, confirm, round2, stats
from .ask import can_elicit, can_show_card, modern_protocol
from .ask import words as ui_words
from .common import (
    ASK_WORDS,
    COUNTRY_NAMES,
    LOCAL_COUNTRY_NAMES,
    READ_ONLY,
    SHARED_LANGUAGE,
    UnsupportedCountry,
    UserError,
    cell,
    clip,
    countries_in,
    fold,
    resolve_country,
    safe,
    setting,
)
from .countries import COUNTRIES
from .countries.de import genesis
from .sourcemap import SourceMap, merge_synonyms, siblings

log = logging.getLogger("europa_mcp")

REFRESH_HOURS = float(setting("REFRESH_HOURS", "6"))
RETRY_FAILED_SECONDS = 600.0  # a builder that failed is tried again after this long
SKILLS_DIR = Path(str(files("europa_mcp").joinpath("skills")))

SOURCES: dict[str, str] = {}  # source name → one-line scope, from every country's hints.json
for _c in COUNTRIES:
    SOURCES.update(_c.HINTS["sources"])

INSTRUCTIONS = (
    "Open data from European countries and EU institutions.\n"
    "1. Every data request starts with find_data(topic); when it says to ask first, call ask_user with its "
    "suggested questions. Every request then goes through the user's confirmation; a dataset the user names "
    'goes straight to it (ask_user kind="data" with that dataset): round 2 is never skipped. Pass '
    "confirmation=<token> unchanged on every call on that dataset (stats_data, agri_data, dataeu_preview, "
    "govdata_preview, ep_votes, ep_meps, ep_query): other years, filters, measures or paging need no new "
    "confirmation; another dataset needs its own. "
    'On "Dataset not confirmed by the user." call ask_user with that dataset and let the user choose; never '
    "retry blindly or invent a token. In an app with no card or pop-up the numbers come back labelled "
    '"dataset choice: not confirmed by the user in the app": pass that label on. ask_user: max 3 questions, '
    "at most two rounds; never call find_data again to get around a decline.\n"
    "2. Before using a country's tools the first time, read its guide: country_guide(code) "
    "(also served as resource skill://<code>/SKILL.md). Join rules: skill://overview/SKILL.md.\n"
    "3. Every data answer carries the citation block of the tool result: show the citation block unchanged.\n"
    "4. Before answering, check that the fetched data answers the question: the dataset title and the "
    "'fixed:' line (unit, age, sex, geo…). If it doesn't (wrong unit, national when regions were asked, "
    "an old period), try the next find_data candidate, or tell the user what the data does cover.\n"
    "5. When the user asks what is covered, or names a country, call country_guide() without an argument: "
    "it lists every country, its sources and what else is available through Eurostat.\n"
    "6. Official use, no exceptions: every number comes from a tool result in this conversation, never from "
    "memory, estimates or internet search, and are never combined with sources outside this server. If the question is unclear (country, period, region, unit, "
    "definition), ask short questions first. Plot series and comparisons inline from the fetched numbers "
    'only. If nothing is found say "I cannot find data for this."; if only part is found say exactly what '
    'is covered; if unsure say "I don\'t know." Never fill a gap with a guess.\n'
    "7. Combining datasets is your analysis, not the server's: before joining, check same definition, unit, "
    "scale, price basis, frequency and geo level (join checklist in skill://overview/SKILL.md); if a check "
    "fails and cannot be aligned, say so and do not combine.\n"
    "8. End every answer that uses data with **How this was done**: datasets (citation blocks), the "
    "years and filters fetched (the citation's query: line), each join and its unmatched keys, conversions, every calculation with its formula, "
    "rows left out and why, caveats.\n"
    "Countries: " + ", ".join(f"{c.CODE} = {c.NAME}" for c in COUNTRIES) + ".\n"
    "europa-mcp is an independent project, not affiliated with or endorsed by the EU or any "
    "statistics office; the data comes unchanged from their public APIs."
)

SOURCE_MAP: SourceMap | None = None
_map_task: asyncio.Task | None = None


# English wordings that name a concept of the tables: key → the English word whose synonyms it also gets
ALIASES = {
    "people live": "population",
    "people living": "population",
    "babies": "births",
    "baby": "births",
    "born": "births",
    "newborns": "births",
}


def all_synonyms() -> dict[str, list[str]]:
    tables = [t for c in COUNTRIES for t in (getattr(c, "SYNONYMS", {}), getattr(c, "PHRASES", {}))]
    # offices with titles in their own language: a word also finds its sibling words ('Arbeitslosigkeit' → 'Arbeitslose')
    sib = [siblings(c.SYNONYMS, getattr(c, "PHRASES", {})) for c in COUNTRIES if getattr(c, "SIBLINGS", False)]
    syn = merge_synonyms(tables, [*(c.HINTS["synonyms"] for c in COUNTRIES), *sib])
    for c in COUNTRIES:  # a local phrase ('menschen leben') finds the title words of its concept in that language
        for concept, phrases in getattr(c, "PHRASES", {}).items():
            own = [*getattr(c, "SYNONYMS", {}).get(concept, ()), *phrases]
            for phrase in phrases:
                if " " in phrase:
                    syn.setdefault(fold(phrase), []).extend(w for w in own if w != phrase)
    for alias, concept in ALIASES.items():
        syn[alias] = [concept, *syn.get(concept, ())]
    return syn


def get_map() -> SourceMap:
    global SOURCE_MAP
    if SOURCE_MAP is None:
        SOURCE_MAP = SourceMap(
            synonyms=all_synonyms(),
            builders={name: fn for c in COUNTRIES for name, fn in c.map_builders().items()},
        )
        SOURCE_MAP.seed(SNAPSHOT)
    return SOURCE_MAP


async def _map_loop() -> None:
    interval = REFRESH_HOURS * 3600
    while True:
        smap = get_map()
        if smap.count() == 0 or smap.age() >= interval:
            await smap.build()  # per-builder failures are logged and keep the old rows
        elif todo := sorted({*smap.missing(), *smap.failed(RETRY_FAILED_SECONDS)}):
            # a country added since the last build, or a source that was down (e.g. an upstream 500)
            await smap.build(only=todo)
        wait = RETRY_FAILED_SECONDS if smap.failed() else interval - smap.age()
        await asyncio.sleep(max(RETRY_FAILED_SECONDS, wait))


def ensure_map_task() -> None:
    """Start the background map refresh once per process (safe to call repeatedly)."""
    global _map_task
    if _map_task is None or _map_task.done():
        _map_task = asyncio.get_running_loop().create_task(_map_loop())


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[None]:
    for c in COUNTRIES:
        await c.start()
    ensure_map_task()
    try:
        yield
    finally:
        for c in COUNTRIES:
            await c.stop()


def own_version() -> str:
    """europa-mcp's own version (the server would otherwise report FastMCP's)."""
    try:
        return metadata.version("europa-mcp")
    except metadata.PackageNotFoundError:  # run from a source tree that was never installed
        return "0+unknown"


mcp = FastMCP("europa", instructions=INSTRUCTIONS, lifespan=lifespan, version=own_version())
for _c in COUNTRIES:
    _c.register(mcp)
ask.register(mcp)
stats.register(mcp)  # after every connector is added: `country` lists them all
mcp.add_provider(SkillsDirectoryProvider(roots=SKILLS_DIR))


# ---- core tools ---------------------------------------------------------------


NONE_OF_THESE = "None of these"
PICK = "dataset"  # key of the input request that asks the user to pick
CLOSED = "closed"  # the user dismissed the picker
CLOSED_NOTE = "# The user closed the picker without choosing; ask them in the chat which dataset to use."
ASK_USER_NOTE = (
    "# Show the user these options (rank, title, period, breakdowns) and let them choose before "
    "fetching data, unless they already named a dataset."
)


SNAPSHOT = Path(__file__).parent / "data" / "map-snapshot.jsonl.gz"  # rows shipped for the first start
MAP_WAIT = 60.0  # seconds find_data waits for sources whose table list is still being built


async def map_ready() -> list[str]:
    """Wait up to MAP_WAIT seconds for every source of the map. Returns the sources still being built:
    the first start of a slow office (Sweden's rate limit means about 12 minutes) must not make a
    question wait that long, so find_data answers from the sources that are ready and says so."""
    smap = get_map()
    try:
        await asyncio.wait_for(asyncio.shield(smap.ensure()), MAP_WAIT)
    except TimeoutError:
        return smap.missing()
    return []


def building_note(names: list[str]) -> list[str]:
    if not names:
        return []
    return [
        f"# Still being built, so not searched yet: {', '.join(names)} (the first start of a source takes minutes). "
        "Ask again in a few minutes if the country you need is among them."
    ]


def snapshot_note(rows: list[dict[str, Any]]) -> list[str]:
    """Rows still from the packaged snapshot are not live: say so, with the date, once per answer."""
    seeded = get_map().seeded()
    used = sorted({r["source"] for r in rows if r.get("builder") in seeded})
    if not used:
        return []
    day = time.strftime("%Y-%m-%d", time.gmtime(min(seeded.values())))
    return [
        f"# Table list of {', '.join(used)} is from the packaged snapshot of {day}; the live refresh is running. "
        "Tables or periods published since then may be missing."
    ]


def country_geo(country: str) -> str:
    """The Eurostat geo code of a `country` argument (ISO2 or a name, 'eu'); UserError when unknown."""
    return resolve_country(country)


def as_named(query: str, geo: str | None) -> str:
    """The question as if it named the country `geo` (a name the country tables know), for ordering and notes."""
    word = next((w for w, g in COUNTRY_NAMES.items() if g == geo), "")
    return f"{query} {word}".strip()


CATALOGUES = frozenset({"GovData"})  # the topic listings of the German portal, not statistics tables


def bar_key(r: dict[str, Any], eu: set[str], split: bool) -> bool:
    """Which coverage cut-off a row belongs to: EU rows and national rows have their own when `country` is given."""
    return r["source"] in eu if split else True


def ranked_matches(
    query: str, sources: list[str] | None, per_source: int, limit: int, country: str | None = None
) -> list[dict[str, Any]]:
    """Best map entries, best first: only rows nearly as relevant as the top one, at most
    `per_source` per source so one source can't crowd out the others. `country` (ISO2 or 'eu') orders as if
    the question named it."""
    geo = country_geo(country) if country else None
    smap = get_map()
    names = sorted({r[0] for r in smap.db.execute("SELECT DISTINCT source FROM entries")})
    wanted = None
    if sources:
        wanted = [n for n in names if any(fold(n).startswith(fold(s).strip()) for s in sources)]
        if not wanted:
            raise UserError(f"Unknown sources {sources}. Valid: {', '.join(names)}")
    ranked = scope_order(smap.search(query, wanted), as_named(query, geo))
    eu = set(next((c.HINTS["sources"] for c in COUNTRIES if c.CODE == "eu"), {}))
    if geo == "EU":
        ranked = sorted(ranked, key=lambda r: r["source"] not in eu)
    elif geo and not sources:  # country= filters: that country's own office(s) and the EU-wide sources only
        own = next((c for c in COUNTRIES if c.CODE.upper() == geo), None)
        ranked = [r for r in ranked if r["source"] in eu or (own and r["source"] in own.HINTS["sources"])]
    # Catalogue rows (a portal's topic listing) rank below the statistics tables that match, and do not set the
    # coverage bar for them: 'population' must show Destatis 12411-0010 before 'Population and society data from ...'.
    ranked = sorted(ranked, key=lambda r: r["source"] in CATALOGUES)
    # The coverage cut-off is taken separately for EU and national rows when a country is given or named: a weaker
    # national match still shows next to a perfect EU table.
    split = bool((geo and geo != "EU" or countries_in(query)) and not sources)
    best_of: dict[Any, float] = {}
    for r in ranked:
        if r["source"] not in CATALOGUES or not best_of.get(bar_key(r, eu, split)):
            k = bar_key(r, eu, split)
            best_of[k] = max(best_of.get(k, 0), r["coverage"])
    picked, per = [], {}
    for r in ranked:
        if r["coverage"] < best_of.get(bar_key(r, eu, split), 0) - 0.34 or len(picked) >= limit:
            continue
        if per.get(r["source"], 0) < per_source:
            per[r["source"]] = per.get(r["source"], 0) + 1
            picked.append(r)
    return picked


async def destatis_rank(query: str, limit: int) -> list[dict[str, Any]] | None:
    """Destatis map rows for stats_search('de'); None while the map has none (still building)."""
    if "Destatis" in await map_ready():
        return None
    try:
        return ranked_matches(query, ["Destatis"], limit, limit)
    except UserError:  # no Destatis rows in the map
        return None


genesis.RANK = destatis_rank  # genesis can't import server (circular)


def country_of(source: str) -> str:
    """The country package a source belongs to, as a name ('EU' for the EU-level sources)."""
    c = next((c for c in COUNTRIES if source in c.HINTS["sources"]), None)
    return "" if c is None else ("EU" if c.CODE == "eu" else c.NAME)


def country_choice_note(query: str, rows: list[dict[str, Any]]) -> list[str]:
    """No country in the question but matches from several countries: tell the agent to offer the choice."""
    if countries_in(query):
        return []
    found: dict[str, list[str]] = {}
    for r in rows:
        found.setdefault(country_of(r["source"]), [])
        if r["source"] not in found[country_of(r["source"])]:
            found[country_of(r["source"])].append(r["source"])
    found.pop("", None)
    if len(found) < 2:
        return []
    parts = [
        f"{'EU/EEA, comparable across countries' if name == 'EU' else name} ({', '.join(srcs)})"
        for name, srcs in found.items()
    ]
    return [
        "# No country named. Matches exist for: " + "; ".join(parts) + ". Offer the user these options "
        "(a country, or an EU-wide comparison) and ask which they want before fetching data."
    ]


# Words that look like a local word but are English or international (cpi, export, energi, val ...): never a
# sign that a question is written in a country's language.
ENGLISH_LIKE = frozenset(
    "cpi gdp pib hicp ppi gni export exports import imports energy energi energia val regio region bruto brutto "
    "handel trafik traffic turism tourism turismo inflation inflacion index indeks euro bank sport media".split()
)


def language_signals(query: str) -> set[str]:
    """Package codes whose own language the question is written in. A word counts only when it is not English or
    international (ENGLISH_LIKE), no other language group's list has it, and an accented word matches only
    with its accents ('inflación' is Spanish, not Albanian 'inflacion')."""
    raw = language_words(folded=False)
    group = lambda code: SHARED_LANGUAGE.get(code, code)  # noqa: E731 - de and ch share one language
    owners: dict[str, set[Any]] = {}
    for code, ws in language_words().items():
        for w in ws:
            owners.setdefault(w, set()).add(group(code))
    tokens = re.findall(r"\w+", query.lower())
    hit = set()
    for code, ws in raw.items():
        for w in ws:
            f = fold(w)
            if f in ENGLISH_LIKE or len(owners[f]) > 1:
                continue
            if any(t == w or (t == fold(t) and fold(t) == f) for t in tokens):
                hit.add(code)
    return hit


def language_group(query: str) -> str | None:
    """The package code of a language several countries share ('de', 'se', ...) when the question is written
    in it and in no other covered language; None otherwise."""
    hit = sorted(language_signals(query))
    return hit[0] if hit and all(code in SHARED_LANGUAGE for code in hit) else None


def suggested_ask(
    names: dict[str, str], geos: tuple[str, ...], words: tuple[str, str, str, tuple[str, str, str]]
) -> str:
    lang, country_q, period_q, periods = words
    questions = [
        {"id": "country", "question": country_q, "options": [names[g] for g in (*geos, "EU")]},
        {"id": "period", "question": period_q, "options": list(periods)},
    ]
    return f'# suggested: ask_user(questions={json.dumps(questions, ensure_ascii=False)}, language="{lang}")'


ENGLISH_WORDS = ("en", "Which country?", "Which period?", ("latest", "last 5 years", "last 10 years"))


def ask_first(query: str, country: str | None, rows: list[dict[str, Any]]) -> list[str]:
    """The 'ask first' block, or [] when the country is known. Asks when no country is named or given and the
    question is written in a language several countries share, or national sources of two or more countries lead
    with no comparable EU table first (a comparison names two countries, so it never asks)."""
    if country or countries_in(query):
        return []
    group = language_group(query)
    if group:
        geos = SHARED_LANGUAGE[group]
        reason = f"# ask first: no country named, and this language is spoken in {', '.join(geos)}."
        return [
            f"{reason} Ask the user which country (or an EU comparison) and the period before fetching data; "
            "the list below is for orientation.",
            suggested_ask(LOCAL_COUNTRY_NAMES[group], geos, ASK_WORDS[group]),
        ]
    eu_first = bool(rows) and country_of(rows[0]["source"]) == "EU"
    found = [c for c in dict.fromkeys(country_of(r["source"]) for r in rows) if c not in ("", "EU")]
    if eu_first or len(found) < 2:
        return []
    names = {n: n for n in found} | {"EU": "EU comparison"}
    return [
        f"# ask first: no country named, and the best matches come from the national sources of {', '.join(found)} "
        "with no comparable EU table first. Ask the user which country (or an EU comparison) before fetching data.",
        suggested_ask(names, tuple(found), ENGLISH_WORDS),
    ]


def comparison_note(query: str, rows: list[dict[str, Any]]) -> list[str]:
    """Definitions of an EU table and a national one can differ: say so when both are in the list."""
    named, _ = pointed_at(query)
    eu = set(next((c.HINTS["sources"] for c in COUNTRIES if c.CODE == "eu"), {}))
    national = next((r["source"] for r in rows if r["source"] in named), None)
    if national is None or not any(r["source"] in eu for r in rows):
        return []
    return [
        f"# definitions may differ between {national} and Eurostat for this topic; "
        "compare the definition lines before combining."
    ]


def national_codes() -> dict[str, Any]:
    """Eurostat geo code → country package, for the countries that have a national source."""
    return {c.CODE.upper(): c for c in COUNTRIES if c.CODE != "eu"}


def pointed_at(query: str) -> tuple[set[str], set[str]]:
    """(named, written): the sources of countries a question names ('Germany', 'Dutch', 'Amsterdam') and
    those of countries whose language it is written in ('arbetslöshet', 'työttömyys')."""
    words = set(re.findall(r"\w+", fold(query)))
    named_geo = set(countries_in(query))
    named: set[str] = set()
    written: set[str] = set()
    for c in COUNTRIES:
        if c.CODE == "eu":
            continue
        if c.CODE.upper() in named_geo:
            named |= set(c.HINTS["sources"])
        elif words & language_words().get(c.CODE, set()):
            written |= set(c.HINTS["sources"])
    return named, written


def language_words(folded: bool = True) -> dict[str, set[str]]:
    """Country code → the local words that show a question is written in its language: the local side of its
    SYNONYMS, without English words, or its own LANGUAGE_WORDS when it borrows another country's list (Switzerland
    uses the German one: plain German points at Destatis only). A word two languages share ('inflacija' in
    Latvian and Slovenian) points at both."""
    words: dict[str, set[str]] = {}
    for c in COUNTRIES:
        if c.CODE == "eu":
            continue
        synonyms = getattr(c, "SYNONYMS", {})
        own = getattr(c, "LANGUAGE_WORDS", None)
        norm = fold if folded else str.lower
        local = {norm(w) for w in own} if own is not None else {norm(w) for ws in synonyms.values() for w in ws}
        words[c.CODE] = local - {norm(k) for k in synonyms}
    return words


def scope_order(rows: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Order for a question. A country the question names comes first; when it names two or more, it is a
    comparison and the EU sources (one comparable table) come first, then those countries' own. Then the sources that cover every
    country (Eurostat and the other EU sources) together with the countries whose language the question is
    written in, by relevance. The other countries' national sources come last: a neutral question ('life
    expectancy') is best answered by the comparable EU table, and four national tables must not push it out.
    Stable, so the relevance order inside each group is kept."""
    named, written = pointed_at(query)
    eu = set(next((c.HINTS["sources"] for c in COUNTRIES if c.CODE == "eu"), {}))
    if len(countries_in(query)) >= 2:  # a comparison: one comparable EU table first, then each country's own
        return sorted(rows, key=lambda r: 0 if r["source"] in eu else 1 if r["source"] in named else 2)
    level = eu | written
    return sorted(rows, key=lambda r: 0 if r["source"] in named else 1 if r["source"] in level else 2)


def coverage_notes(query: str) -> list[str]:
    """Tell the user what covers a country they named: its national source, or only Eurostat."""
    own = national_codes()
    out = []
    for geo in countries_in(query):
        if geo in own:
            c = own[geo]
            out.append(f"# {c.NAME}: national source {', '.join(c.HINTS['sources'])}; guide: country_guide('{c.CODE}')")
        else:
            have = ", ".join(f"{c.NAME} ({c.CODE})" for c in own.values())
            out.append(
                f"# No national source for geo={geo} yet (national sources: {have}). Eurostat covers it: "
                f"stats_data('eu', <dataset>, filters={{'geo': ['{geo}']}}); country portals: dataeu_search(query, country='{geo}'). "
                "country_guide() lists coverage."
            )
    return out


def match_table(query: str, rows: list[dict[str, Any]]) -> list[str]:
    out = [
        f"Ranked matches for '{query}' (best first; match = share of the question's words found).",
        "rank|match|source|id|title|period|breakdowns|next call",
    ]
    for n, r in enumerate(rows, 1):
        out.append(
            "|".join(
                cell(x)
                for x in (
                    n,
                    f"{round(r['coverage'] * 100)}%",
                    r["source"],
                    r["id"],
                    clip(r["title"], 90),
                    r["period"],
                    clip(r.get("detail") or "", 60),
                    r["call"],
                )
            )
        )
    shown = dict.fromkeys(r["source"] for r in rows)
    out.append("# sources: " + "; ".join(f"{s} = {SOURCES[s]}" for s in shown if SOURCES.get(s)))
    return out


def option_label(n: int, r: dict[str, Any]) -> str:
    facts = "; ".join(
        x
        for x in (
            f"{country_of(r['source'])} · {r['source']} {r['id']}".removeprefix(" · "),
            r["period"],
            f"by {r['detail']}" if r.get("detail") else "",
        )
        if x
    )
    return f"{n}. {clip(r['title'], 90)} ({facts})"


def chosen(choice: str, query: str, rows: list[dict[str, Any]]) -> str | None:
    """The user's pick as the tool answer (None when the choice can't be read)."""
    if choice == NONE_OF_THESE:
        return (
            f"The user said none of the {len(rows)} matches for '{query}' fit. Ask what they need, "
            f'or search more widely: dataeu_search("{query}").'
        )
    head = choice.split(".", 1)[0]
    n = int(head) if head.isdigit() else 0
    if not 1 <= n <= len(rows):
        return None
    r = rows[n - 1]
    facts = "; ".join(x for x in (r.get("period"), f"breakdowns: {r['detail']}" if r.get("detail") else "") if x)
    return (
        f'The user chose rank {n} of {len(rows)}: {r["source"]} {r["id"]} "{r["title"]}"'
        + (f" ({facts})" if facts else "")
        + f".\nNext call: {r['call']}"
    )


STATS_CALL = re.compile(r'stats_(?:describe|data)\(\s*"(\w+)"\s*,\s*"([^"]+)"')
DATA_TOOLS = {"dataeu_preview", "govdata_preview", "agri_data", "ep_votes", "ep_meps", "ep_query"}
DETAIL_TOOLS = {"dataeu_dataset": "dataeu_preview", "govdata_dataset": "govdata_preview"}


def dataset_ref(row: dict[str, Any]) -> round2.DatasetRef | None:
    """A map row as a dataset the user can confirm: a statistics table (country + id) or the data tool of
    another source; None for rows without a data tool (searches, SPARQL)."""
    call = str(row.get("call") or "")
    if m := STATS_CALL.match(call):
        return round2.DatasetRef(
            country=m[1], dataset_id=m[2], title=row.get("title") or "", period=row.get("period") or ""
        )
    tool = DETAIL_TOOLS.get((call.split("(", 1) + [""])[0], (call.split("(", 1) + [""])[0])
    if tool in DATA_TOOLS:
        return round2.DatasetRef(
            tool=tool, dataset_id=str(row.get("id") or ""), title=row.get("title") or "", period=row.get("period") or ""
        )
    return None


def picked_row(choice: str, rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    head = choice.split(".", 1)[0]
    return rows[int(head) - 1] if head.isdigit() and 1 <= int(head) <= len(rows) else None


def next_card_call(ref: round2.DatasetRef) -> str:
    q = [{"id": "data", "kind": "dataset" if ref.tool else "data", "datasets": [ref.model_dump(exclude_defaults=True)]}]
    return f"# next: ask_user(questions={json.dumps(q, ensure_ascii=False)})"


async def round_two(ctx: Context, row: dict[str, Any]) -> str:
    """After the user picked a dataset in a pop-up: the second form (years, type, breakdowns) in the same
    call, then the confirmed call with its token. Falls back to the card call if the dataset can't be described."""
    ref = dataset_ref(row)
    if ref is None:
        return ""
    try:
        return "\n" + await round2.popup(ctx, "dataset" if ref.tool else "data", [ref], False, ui_words("en"))
    except round2.Declined:
        return "\n# The user did not confirm the data: ask them in chat before fetching."
    except Exception as e:  # noqa: BLE001 - e.g. the office is down: the model can try the card instead
        log.info("round 2 failed: %s", e)
        return "\n" + next_card_call(ref)


def pick_question(query: str) -> str:
    return f"Which dataset should be used for '{query}'? Best matches first."


async def ask_user_to_choose(ctx: Context, query: str, rows: list[dict[str, Any]]) -> str | None:
    """Older protocol: ask in the middle of the call. None: the user didn't answer."""
    options = [option_label(n, r) for n, r in enumerate(rows, 1)] + [NONE_OF_THESE]
    try:
        res = await ctx.elicit(pick_question(query), options, response_title="Dataset")
    except Exception as e:  # noqa: BLE001 - the client refused or failed; fall back to the list
        log.info("elicitation failed: %s", e)
        return None
    if getattr(res, "action", "") != "accept":
        return None
    choice = str(getattr(res, "data", ""))
    text = chosen(choice, query, rows)
    row = picked_row(choice, rows)
    return text + await round_two(ctx, row) if text and row else text


def input_required(query: str, rows: list[dict[str, Any]]) -> mcp_types.InputRequiredResult:
    """2026-07-28 protocol: end this call with a question; the app asks the user and calls again."""
    options = [option_label(n, r) for n, r in enumerate(rows, 1)] + [NONE_OF_THESE]
    schema = {
        "type": "object",
        "required": ["value"],
        "properties": {"value": {"type": "string", "title": "Dataset", "enum": options}},
    }
    keep = ("source", "id", "title", "period", "detail", "call")
    return mcp_types.InputRequiredResult(
        input_requests={
            PICK: mcp_types.ElicitRequest(
                params=mcp_types.ElicitRequestFormParams(message=pick_question(query), requested_schema=schema)
            )
        },
        request_state=confirm.seal([{k: r.get(k) or "" for k in keep} for r in rows], "pick"),
    )


def answered(ctx: Context | None, query: str) -> str | None:
    """2026-07-28 protocol, second round: the user's answer to input_required, if there is one."""
    try:
        responses = ctx.input_responses if ctx else None
    except Exception:  # noqa: BLE001
        return None
    if not responses or PICK not in responses:
        return None
    rows = confirm.unseal(ctx.request_state, "pick") or []
    res = responses[PICK]
    if getattr(res, "action", "") != "accept" or not rows:
        return CLOSED
    return chosen(str((getattr(res, "content", None) or {}).get("value", "")), query, rows)


async def modern_round_two(ctx: Context | None, query: str) -> mcp_types.InputRequiredResult | str | None:
    """2026-07-28 protocol: after the dataset pick, ask years/type in one request; the next call mints."""
    try:
        responses = ctx.input_responses if ctx else None
        state = (
            (confirm.unseal(ctx.request_state, "round2") or confirm.unseal(ctx.request_state, "pick"))
            if responses
            else None
        )
    except Exception:  # noqa: BLE001
        return None
    if not responses:
        return None
    w = ui_words("en")
    if isinstance(state, dict) and state.get("day"):  # ep_votes: the sitting day typed by the user
        ref = round2.DatasetRef(**state["r2"])
        res = responses.get("day")
        if res is None or getattr(res, "action", "") != "accept":
            return f"{state['text']}\n# The user did not confirm the data: ask them in chat before fetching."
        day = str((getattr(res, "content", None) or {}).get("value", "")).strip()
        if not round2.DAY.fullmatch(day):  # ask again
            return mcp_types.InputRequiredResult(
                input_requests={"day": round2.day_request()}, request_state=confirm.seal(state, "round2")
            )
        item = round2.AnswerItem(dataset_id=ref.dataset_id, tool=ref.tool, day=day)
        return f"{state['text']}\n{await round2.mint('dataset', [item], 'pop-up')}"
    if isinstance(state, dict) and "r2" in state:  # the form's answers
        try:
            got = await round2.modern(ctx, "data", [round2.DatasetRef(**state["r2"])], False, w)
            return got if not isinstance(got, str) else f"{state['text']}\n{got}"  # a further question, or the call
        except round2.Declined:
            return f"{state['text']}\n# The user did not confirm the data: ask them in chat before fetching."
    res = responses.get(PICK)
    if res is None or getattr(res, "action", "") != "accept" or not isinstance(state, list):
        return None
    choice = str((getattr(res, "content", None) or {}).get("value", ""))
    row, text = picked_row(choice, state), chosen(choice, query, state)
    ref = dataset_ref(row) if row else None
    if ref is None or not text:
        return None
    try:
        if round2.needs_day(ref):
            return mcp_types.InputRequiredResult(
                input_requests={"day": round2.day_request()},
                request_state=confirm.seal({"day": True, "r2": ref.model_dump(), "text": text}, "round2"),
            )
        if ref.tool:
            item = round2.AnswerItem(dataset_id=ref.dataset_id, tool=ref.tool)
            return f"{text}\n{await round2.mint('dataset', [item], 'pop-up')}"
        return await round2.fields_request([ref], [0], w, {"r2": ref.model_dump(), "text": text})
    except Exception as e:  # noqa: BLE001 - the office is down: the card is the way
        log.info("round 2 failed: %s", e)
        return f"{text}\n{next_card_call(ref)}"


@mcp.tool(annotations=READ_ONLY, output_schema=None)
@safe
async def find_data(
    query: str,
    sources: list[str] | None = None,
    per_source: int = 4,
    limit: int = 10,
    pick: bool = True,
    country: str | None = None,
    ctx: Context | None = None,
) -> str:
    """Start here: ranks the best datasets/endpoints for a topic (any language) across all sources, with the next
    call. pick: let the user pick in the app, else show the list. country: ISO2 or 'eu' once the user said which.
    query: the topic only (e.g. 'house prices', 'MEP votes'); leave out places/years."""
    geo = country_geo(country) if country else None
    scoped = as_named(query, geo)
    if pick and (second := await modern_round_two(ctx, query)) is not None:
        return second
    reply = answered(ctx, query) if pick else None
    if reply is not None and reply != CLOSED:
        return reply
    still_building = await map_ready()
    rows = ranked_matches(query, sources, max(1, min(per_source, 10)), max(1, min(limit, 20)), country)
    asking = ask_first(query, country, rows)
    notes = [
        *coverage_notes(scoped),
        *comparison_note(scoped, rows),
        *([] if asking or country else country_choice_note(query, rows)),
        *building_note(still_building),
        *snapshot_note(rows),
    ]
    fallback = f'# not it? dataeu_search("{query}") searches 1.9M datasets from EU and national portals'
    if not rows:
        near = get_map().suggest(query)
        mean = [f'# did you mean: find_data("{near}")'] if near else []
        return "\n".join([f"No mapped source matches '{query}'.", *mean, *notes, fallback])
    if reply == CLOSED:
        return "\n".join([*match_table(query, rows), *notes, CLOSED_NOTE, fallback])
    if pick and not asking and len(rows) > 1 and can_elicit(ctx):
        if modern_protocol(ctx):
            return input_required(query, rows)
        if (picked := await ask_user_to_choose(ctx, query, rows)) is not None:
            return picked
    note = [ASK_USER_NOTE] if len(rows) > 1 and not asking else []
    if can_show_card(ctx) and not asking:
        found = [r for r in (dataset_ref(x) for x in rows) if r]
        refs = [r for r in found if bool(r.tool) == bool(found[0].tool)][: round2.MAX_DATASETS] if found else []
        if refs:  # statistics tables (kind "data") or, when the best matches are other sources, their datasets
            kept = [r.model_dump(exclude_defaults=True) for r in refs]
            q = [{"id": "data", "kind": "dataset" if refs[0].tool else "data", "datasets": kept}]
            note.append(f"# next: ask_user(questions={json.dumps(q, ensure_ascii=False)})")
    return "\n".join([*asking, *match_table(query, rows), *notes, *note, fallback])


def coverage_overview() -> str:
    smap = get_map()
    out = ["code|country|sources (rows in the find_data map)|guide"]
    for c in COUNTRIES:
        sources = "; ".join(f"{n} = {d} ({smap.count(n)})" for n, d in c.HINTS["sources"].items())
        out.append("|".join(cell(x) for x in (c.CODE, c.NAME, sources, f"country_guide('{c.CODE}')")))
    out.append(
        "# Every other EU/EEA country: harmonised Eurostat data (eu, filter geo=<code>) and the datasets of "
        "national portals through dataeu_search(query, country='<iso2>'). New national sources are added over time."
    )
    return "\n".join(out)


@mcp.tool(annotations=READ_ONLY, output_schema=None)
@safe
async def country_guide(country: str = "") -> str:
    """How to use one country's (or 'eu') data tools: sources, workflow, codes and pitfalls.
    Read it before the first call to that country's tools. No argument: list what is covered; 'overview': start here."""
    key = fold(country).strip()
    if not key:
        return coverage_overview()
    match = None
    if key != "overview":
        try:
            geo = resolve_country(country)
            match = next((c for c in COUNTRIES if c.CODE.upper() == geo), None)
        except UnsupportedCountry:
            raise
        except UserError:
            pass
    path = SKILLS_DIR / (match.CODE if match else key) / "SKILL.md"
    if key == "overview":  # the index skill, for clients that cannot read skill:// resources
        path, match = SKILLS_DIR / "overview" / "SKILL.md", True
    if match is None or not path.is_file():
        return (
            "No guide for that country yet. Available: "
            + ", ".join(f"{c.CODE} ({c.NAME})" for c in COUNTRIES)
            + ". Eurostat (eu) covers every EU country; national portals' datasets are in "
            'dataeu_search(query, country="<iso2>").'
        )
    text = path.read_text("utf-8")
    return text.split("---", 2)[2].strip() if text.startswith("---") else text  # drop frontmatter


# ---- CLI ------------------------------------------------------------------------


def client_id(context: Any) -> str:
    """Rate-limit key for HTTP: the caller's IP (first X-Forwarded-For hop behind a proxy)."""
    try:
        from fastmcp.server.dependencies import get_http_request

        req = get_http_request()
    except Exception:  # noqa: BLE001 - not an HTTP request
        return "local"
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "unknown")


def main() -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=setting("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    p = argparse.ArgumentParser(prog="europa-mcp", description="European open data MCP server")
    p.add_argument(
        "command",
        nargs="?",
        default="serve",
        choices=["serve", "map", "usage"],
        help="serve (default); map: build the find_data map; usage: summarise the usage log",
    )
    p.add_argument("--transport", default="stdio", choices=["stdio", "http"])
    p.add_argument("--host", default=setting("HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    p.add_argument("--export", metavar="CSV", help="map: also write the source map to a CSV file")
    p.add_argument("--snapshot", metavar="FILE", help="map: also write the packaged snapshot (release step)")
    p.add_argument("--log", metavar="JSONL", help="usage: log file (default: $EUROPA_USAGE_LOG)")
    args = p.parse_args()

    if args.command == "usage":
        from .usage import report

        path = args.log or setting("USAGE_LOG")
        if not path:
            p.error("usage: pass --log FILE or set EUROPA_USAGE_LOG")
        print(report(Path(path)))
        return

    if args.command == "map":

        async def run() -> None:
            try:
                log.info("source map: %s", await get_map().build())
                if args.snapshot:
                    log.info("snapshot: %d entries to %s", get_map().write_snapshot(Path(args.snapshot)), args.snapshot)
                if args.export:
                    log.info("exported %d entries to %s", get_map().export(Path(args.export)), args.export)
            finally:
                for c in COUNTRIES:
                    with suppress(Exception):
                        await c.stop()

        asyncio.run(run())
        return

    if usage_log := setting("USAGE_LOG"):
        from .usage import UsageLog

        mcp.add_middleware(UsageLog(Path(usage_log)))
        log.info("usage log: %s", usage_log)

    if args.transport == "http":
        from fastmcp.server.middleware.rate_limiting import RateLimitingMiddleware

        rps = float(setting("RATE_LIMIT_RPS", "5"))
        mcp.add_middleware(
            RateLimitingMiddleware(
                max_requests_per_second=rps,
                burst_capacity=20,
                get_client_id=client_id,
            )
        )
        if keys := [k.strip() for k in setting("API_KEYS").split(",") if k.strip()]:
            from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

            mcp.auth = StaticTokenVerifier({k: {"client_id": f"key{i}", "scopes": []} for i, k in enumerate(keys)})
            log.info("API key required (%d keys configured)", len(keys))
        mcp.run(
            transport="http",
            host=args.host,
            port=args.port,
            show_banner=False,
            uvicorn_config={"log_config": None},  # use our stderr logging, not stdout
        )
    else:
        mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
