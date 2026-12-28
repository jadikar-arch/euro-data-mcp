"""Norway: Statistics Norway (SSB), through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "no"
NAME = "Norway"
HINTS = load_hints(__name__)

# English → Norwegian (bokmål) statistics terms. The tables have English titles, so these let Norwegian questions
# find them (find_data and stats_search apply them in both directions). Single words only; no words that are also
# English ('import', 'transport'), or English questions would be read as Norwegian.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": (
        "befolkning",
        "befolkningen",
        "folkemengde",
        "folkemengden",
        "folketall",
        "innbyggere",
    ),
    "inhabitants": ("innbyggere",),
    "births": (
        "fødte",
        "fødsler",
        "levendefødte",
    ),
    "deaths": (
        "døde",
        "dødsfall",
    ),
    "migration": (
        "flytting",
        "flyttinger",
        "migrasjon",
    ),
    "immigration": ("innvandring",),
    "emigration": ("utvandring",),
    "immigrants": ("innvandrere",),
    "households": (
        "husholdninger",
        "husholdning",
    ),
    "income": (
        "inntekt",
        "inntekter",
        "inntekten",
    ),
    "wages": (
        "lønn",
        "lønninger",
        "lønna",
    ),
    "earnings": (
        "lønn",
        "månedslønn",
    ),
    "salaries": ("lønn",),
    "employment": (
        "sysselsetting",
        "sysselsatte",
    ),
    "unemployment": (
        "arbeidsledighet",
        "arbeidsledigheten",
        "arbeidsledige",
        "ledighet",
        "ledigheten",
    ),
    "labour": (
        "arbeidsstyrken",
        "arbeidskraft",
    ),
    "housing": (
        "bolig",
        "boliger",
    ),
    "dwellings": (
        "boliger",
        "boligpriser",
        "boligprisene",
    ),
    "rent": (
        "husleie",
        "husleier",
        "leie",
    ),
    "prices": (
        "priser",
        "prisene",
        "boligpriser",
        "boligprisene",
        "strømpris",
        "strømpriser",
    ),
    "inflation": (
        "inflasjon",
        "inflasjonen",
        "prisvekst",
        "prisveksten",
    ),
    "consumer": (
        "konsumprisindeks",
        "konsumprisindeksen",
    ),
    "energy": ("energi",),
    "electricity": (
        "strøm",
        "strømpris",
        "strømpriser",
        "elektrisitet",
        "kraft",
    ),
    "emissions": (
        "utslipp",
        "klimagassutslipp",
    ),
    "greenhouse": ("klimagasser",),
    "environment": ("miljø",),
    "education": (
        "utdanning",
        "utdanningsnivå",
    ),
    "students": (
        "studenter",
        "elever",
    ),
    "schools": ("skoler",),
    "health": ("helse",),
    "hospitals": ("sykehus",),
    "crime": (
        "kriminalitet",
        "lovbrudd",
    ),
    "offences": ("lovbrudd",),
    "traffic": ("trafikk",),
    "cars": (
        "biler",
        "personbiler",
    ),
    "vehicles": ("kjøretøy",),
    "tourism": (
        "turisme",
        "reiseliv",
    ),
    "trade": ("utenrikshandel",),  # not 'handel': German, Dutch and Swedish too
    "exports": ("eksport",),
    "gdp": (
        "bnp",
        "bruttonasjonalprodukt",
    ),
    "economy": ("økonomi",),
    "government": ("offentlig",),
    "debt": ("gjeld",),
    "companies": (
        "foretak",
        "bedrifter",
    ),
    "agriculture": (
        "jordbruk",
        "landbruk",
    ),
    "fisheries": (
        "fiske",
        "fiskeri",
    ),
    "aquaculture": (
        "akvakultur",
        "oppdrett",
    ),
    "forest": ("skog",),
    "municipality": ("kommune",),
    "municipalities": ("kommuner",),
    "county": ("fylke",),
    "counties": ("fylker",),
    "elections": ("valg",),
    "pensions": (
        "pensjon",
        "pensjoner",
    ),
    "construction": (
        "byggeaktivitet",
        "boligbygging",
    ),
    "expectancy": ("levealder",),
    "marriages": (
        "ekteskap",
        "vigsler",
    ),
    "divorces": ("skilsmisser",),
    "fertility": ("fruktbarhet",),
    "poverty": (
        "fattigdom",
        "lavinntekt",
    ),
}


add_synonyms(
    SYNONYMS,
    {
        "exports": ("eksporterer",),
        "imports": ("importerer",),
        "prices": ("koster",),
        "house": ("bolig", "boliger"),
        "housing": ("bolig", "boliger"),
        "births": ("født", "fødes", "fødte"),
        "wages": ("gjennomsnittslønn", "gjennomsnittslønna"),
        "expectancy": ("levealder", "levealderen"),
        "nights": ("overnattinger", "overnatting", "overnattingene", "gjestedøgn"),
        "overnight": ("overnattinger", "overnatting"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("mange bor", "folk bor", "mennesker bor"),
    "births": ("barn fødes", "barn blir født"),
    "life expectancy": ("forventet levealder", "levealder", "levealderen"),
    "average wage": ("gjennomsnittlig lønn",),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"SSB": mapping.build_ssb}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
