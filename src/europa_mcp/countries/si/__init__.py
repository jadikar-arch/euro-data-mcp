"""Slovenia: Statistical Office of the Republic of Slovenia (SURS), through its SiStat PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import load_hints

CODE = "si"
NAME = "Slovenia"
HINTS = load_hints(__name__)

# English → Slovenian statistics terms. The tables have English titles, so these let Slovenian questions find them
# (find_data and stats_search apply them in both directions). Single words only; no words that are English once
# accents are dropped ('plače' folds to 'place', 'šole' to 'sole';
# short words also match '-s' and '-es', so 'plač' would find 'places').
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": (
        "prebivalstvo",
        "prebivalstva",
        "prebivalci",
        "prebivalcev",
    ),
    "inhabitants": (
        "prebivalci",
        "prebivalcev",
    ),
    "births": (
        "rojstva",
        "rojeni",
        "živorojeni",
    ),
    "deaths": (
        "smrti",
        "umrli",
    ),
    "migration": (
        "migracije",
        "selitve",
    ),
    "immigration": (
        "priseljevanje",
        "priseljeni",
    ),
    "emigration": (
        "izseljevanje",
        "izseljeni",
    ),
    "households": (
        "gospodinjstva",
        "gospodinjstev",
    ),
    "income": (
        "dohodek",
        "dohodki",
        "dohodka",
    ),
    "earnings": (
        "plača",
        "plačah",
    ),
    "wages": (
        "plača",
        "plačah",
    ),
    "salaries": ("plača",),
    "employment": (
        "zaposlenost",
        "zaposleni",
        "zaposlenih",
    ),
    "unemployment": (
        "brezposelnost",
        "brezposelnosti",
        "brezposelni",
        "brezposelnih",
    ),
    "dwellings": (
        "stanovanja",
        "stanovanj",
        "nepremičnine",
    ),
    "housing": ("stanovanja",),
    "prices": (
        "cene",
        "cen",
    ),
    "inflation": (
        "inflacija",
        "inflacije",
        "draginja",
    ),
    "consumer": (
        "potrošniških",
        "življenjskih",
    ),
    "energy": (
        "energija",
        "energije",
    ),
    "electricity": (
        "elektrika",
        "električne",
        "elektrike",
    ),
    "emissions": (
        "emisije",
        "izpusti",
    ),
    "environment": ("okolje",),
    "education": (
        "izobraževanje",
        "izobrazba",
    ),
    "students": (
        "študenti",
        "učenci",
        "dijaki",
    ),
    "health": ("zdravje",),
    "crime": (
        "kriminaliteta",
        "kazniva",
    ),
    "traffic": ("promet",),
    "cars": (
        "avtomobili",
        "avtomobilov",
    ),
    "vehicles": ("vozila",),
    "tourism": (
        "turizem",
        "turisti",
        "turistov",
        "prenočitve",
    ),
    "trade": ("trgovina",),
    "exports": ("izvoz",),
    "imports": ("uvoz",),
    "gdp": ("bdp",),
    "economy": ("gospodarstvo",),
    "debt": ("dolg",),
    "companies": ("podjetja",),
    "agriculture": ("kmetijstvo",),
    "forest": (
        "gozd",
        "gozdovi",
    ),
    "municipality": ("občina",),
    "municipalities": (
        "občine",
        "občinah",
    ),
    "regions": (
        "regije",
        "regijah",
    ),
    "elections": ("volitve",),
    "pensions": ("pokojnine",),
    "construction": ("gradbeništvo",),
    "marriages": ("poroke",),
    "divorces": ("razveze",),
    "poverty": (
        "revščina",
        "revščine",
    ),
}


# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("ljudi živi", "ljudi prebiva"),
    "births": ("otrok se rodi", "otrok rodi"),
    "life expectancy": ("pričakovano trajanje življenja", "pričakovana življenjska doba", "življenjska doba"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"SiStat": mapping.build_sistat}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
