"""Sweden: Statistics Sweden (SCB), through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "se"
NAME = "Sweden"
HINTS = load_hints(__name__)

# English → Swedish statistics terms. The tables have English titles, so these let Swedish questions find them
# (find_data and stats_search apply them in both directions). Single words only.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": (
        "befolkning",
        "folkmängd",
        "befolkningen",
        "folkmängden",
        "invånare",
    ),
    "inhabitants": ("invånare",),
    "births": (
        "födda",
        "födelser",
    ),
    "deaths": (
        "döda",
        "dödsfall",
    ),
    "migration": (
        "flyttningar",
        "migration",
    ),
    "immigration": ("invandring",),
    "emigration": ("utvandring",),
    "households": ("hushåll",),
    "income": (
        "inkomst",
        "inkomster",
        "inkomsterna",
    ),
    "wages": (
        "löner",
        "lönerna",
    ),
    "salaries": ("löner",),
    "earnings": ("förvärvsinkomster",),
    "employment": (
        "sysselsättning",
        "sysselsatta",
    ),
    "unemployment": (
        "arbetslöshet",
        "arbetslösa",
        "arbetslösheten",
    ),
    "labour": ("arbetskraft",),
    "housing": (
        "bostäder",
        "boende",
    ),
    "dwellings": ("bostäder",),
    "rent": (
        "hyra",
        "hyror",
    ),
    "prices": (
        "priser",
        "priserna",
        "konsumentpriser",
    ),
    "inflation": (
        "inflation",
        "inflationen",
    ),
    "consumer": (
        "konsument",
        "konsumentprisindex",
    ),
    "energy": ("energi",),
    "electricity": (
        "el",
        "elektricitet",
    ),
    "emissions": ("utsläpp",),
    "environment": ("miljö",),
    "education": ("utbildning",),
    "students": (
        "studenter",
        "elever",
    ),
    "schools": ("skolor",),
    "health": ("hälsa",),
    "hospitals": ("sjukhus",),
    "crime": (
        "brott",
        "brottslighet",
    ),
    "traffic": ("trafik",),
    "transport": ("transporter",),
    "cars": (
        "personbilar",
        "bilar",
    ),
    "vehicles": ("fordon",),
    "tourism": ("turism",),
    "trade": ("handel",),
    "exports": ("export",),
    "imports": ("import",),
    "gdp": ("bnp",),
    "economy": ("ekonomi",),
    "government": ("offentlig",),
    "debt": ("skuld",),
    "companies": ("företag",),
    "agriculture": ("jordbruk",),
    "forest": ("skog",),
    "municipality": ("kommun",),
    "municipalities": ("kommuner",),
    "county": ("län",),
    "elections": ("val",),
    "pensions": ("pensioner",),
    "construction": ("byggande",),
}


add_synonyms(
    SYNONYMS,
    {
        "exports": ("exporterar",),
        "imports": ("importerar",),
        "prices": ("kostar",),
        "hotels": ("hotell", "hotellen"),
        "births": ("föds", "födas"),
        "wages": ("medellön", "medellönen", "genomsnittslön", "genomsnittslönen"),
        "expectancy": ("medellivslängd", "medellivslängden", "livslängd"),
        "nights": ("gästnätter", "gästnätterna", "övernattningar"),
        "overnight": ("gästnätter", "övernattningar"),
        "house": ("hus", "huset", "bostadspriser", "bostadspriserna", "huspriser", "fastighetspriser"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("människor bor", "hur många bor", "folk bor"),
    "births": ("barn föds", "barn föddes"),
    "life expectancy": ("medellivslängd", "medellivslängden", "livslängd", "förväntad livslängd"),
    "house price": ("bostadspriser", "bostadspriserna", "huspriser", "fastighetspriser"),
    "dwelling price": ("bostadspriser", "huspriser"),
    "property price": ("fastighetspriser", "bostadspriser"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"SCB": mapping.build_scb}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
