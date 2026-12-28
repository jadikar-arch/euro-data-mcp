"""Switzerland: Swiss Federal Statistical Office (BFS), through its STAT-TAB PxWeb API (German labels)."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints
from ..de import PHRASES as GERMAN_PHRASES
from ..de import SYNONYMS as GERMAN

CODE = "ch"
NAME = "Switzerland"
HINTS = load_hints(__name__)

# English → German statistics terms: the German list of `de`, plus the words Swiss tables use. Table search matches
# whole words, so compounds are listed too ('Wohnbevölkerung' is not found by 'bevölkerung').
SWISS: dict[str, tuple[str, ...]] = {
    "population": ("wohnbevölkerung",),
    "inhabitants": ("wohnbevölkerung",),
    "residents": ("wohnbevölkerung",),
    "births": ("lebendgeburten",),
    "deaths": ("todesfälle",),
    "mortality": ("sterblichkeit", "sterbetafeln"),
    "expectancy": ("sterbetafeln",),
    "marriages": ("heiraten",),
    "divorces": ("scheidungen",),
    "migration": ("wanderung", "einwanderung", "auswanderung"),
    "immigration": ("einwanderung",),
    "emigration": ("auswanderung",),
    "naturalisations": ("bürgerrechts", "einbürgerungen"),
    "naturalizations": ("bürgerrechts", "einbürgerungen"),
    "citizenship": ("bürgerrechts", "staatsangehörigkeit"),
    "nationality": ("staatsangehörigkeit",),
    "projections": ("szenarien",),
    "scenarios": ("szenarien",),
    "wages": ("bruttolohn", "lohn"),
    "earnings": ("bruttolohn",),
    "salary": ("bruttolohn", "lohn"),
    "salaries": ("bruttolohn", "lohn"),
    "workplaces": ("arbeitsstätten",),
    "establishments": ("arbeitsstätten",),
    "enterprises": ("unternehmen",),
    "businesses": ("unternehmen",),
    "closures": ("schliessungen",),
    "dwellings": ("wohnungen",),
    "hotels": ("hotellerie",),
    "tourism": ("hotellerie", "logiernächte"),
    "overnight": ("logiernächte",),
    "nights": ("logiernächte",),
    "accidents": ("strassenverkehrsunfälle",),
    "welfare": ("sozialhilfe",),
    "assistance": ("sozialhilfe",),
    "pensions": ("renten", "ahv"),
    "referendums": ("volksabstimmungen",),
    "votes": ("volksabstimmungen",),
    "elections": ("nationalratswahlen",),
    "crime": ("straftaten",),
    "offences": ("straftaten",),
    "emissions": ("luftemissionskonten",),
    "hospitals": ("krankenhäuser", "spitäler"),
    "farms": ("landwirtschaftsbetriebe",),
    "canton": ("kanton",),
    "cantons": ("kanton", "kantone"),
    "commune": ("gemeinde",),
    "communes": ("gemeinde", "gemeinden"),
}
SIBLINGS = True  # titles are German only: a word also finds its sibling words (sourcemap.siblings)
SYNONYMS: dict[str, tuple[str, ...]] = {
    k: tuple(dict.fromkeys((*GERMAN.get(k, ()), *SWISS.get(k, ())))) for k in (*GERMAN, *SWISS)
}

# The words that tell a German question is Swiss (find_data then ranks BFS with Eurostat): Swiss terms and spellings
# ('ss' for 'ß') that German tables do not use. The rest of SYNONYMS is plain German, which points at Destatis.
LANGUAGE_WORDS: tuple[str, ...] = (
    "logiernächte",
    "spitäler",
    "ahv",
    "kanton",
    "kantone",
    "volksabstimmungen",
    "nationalratswahlen",
    "schliessungen",
    "strassenverkehrsunfälle",
)


add_synonyms(
    SYNONYMS,
    {
        "house": ("immobilienpreise", "hauspreise", "wohnungspreise", "liegenschaftspreise"),
        "expectancy": ("lebenserwartung", "sterbetafel", "sterbetafeln"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
PHRASES: dict[str, tuple[str, ...]] = {**GERMAN_PHRASES}
add_synonyms(
    PHRASES,
    {
        "house price": ("immobilienpreise", "hauspreise", "wohnungspreise", "liegenschaftspreise"),
        "life expectancy": ("lebenserwartung", "sterbetafel", "sterbetafeln"),
    },
)


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"BFS": mapping.build_bfs}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
