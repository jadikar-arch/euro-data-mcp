"""Finland: Statistics Finland, through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "fi"
NAME = "Finland"
HINTS = load_hints(__name__)

# English → Finnish statistics terms. The tables have English titles, so these let Finnish questions find them
# (find_data and stats_search apply them in both directions). Single words only.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": (
        "väestö",
        "väestön",
        "väkiluku",
        "asukasta",
        "asukkaat",
        "asukkaita",
        "asukasluku",
    ),
    "inhabitants": (
        "asukasta",
        "asukkaat",
        "asukasluku",
    ),
    "births": (
        "syntyneet",
        "syntyvyys",
        "syntyneiden",
        "syntyvyyden",
    ),
    "deaths": (
        "kuolleet",
        "kuolemat",
        "kuolleiden",
    ),
    "migration": (
        "muuttoliike",
        "muutto",
    ),
    "immigration": ("maahanmuutto",),
    "emigration": ("maastamuutto",),
    "households": (
        "kotitaloudet",
        "asuntokunnat",
    ),
    "income": (
        "tulot",
        "tulojen",
    ),
    "wages": (
        "palkat",
        "palkkojen",
    ),
    "salaries": ("palkat",),
    "earnings": ("ansiot",),
    "employment": (
        "työllisyys",
        "työlliset",
    ),
    "unemployment": (
        "työttömyys",
        "työttömät",
        "työttömyyden",
        "työttömyysaste",
    ),
    "labour": ("työvoima",),
    "housing": (
        "asuminen",
        "asunnot",
    ),
    "dwellings": ("asunnot",),
    "rent": ("vuokrat",),
    "prices": (
        "hinnat",
        "hintojen",
        "hintaindeksi",
    ),
    "inflation": (
        "inflaatio",
        "inflaation",
    ),
    "consumer": (
        "kuluttaja",
        "kuluttajahinnat",
        "kuluttajahintaindeksi",
    ),
    "energy": ("energia",),
    "electricity": ("sähkö",),
    "emissions": ("päästöt",),
    "environment": ("ympäristö",),
    "education": ("koulutus",),
    "students": ("opiskelijat",),
    "health": ("terveys",),
    "crime": ("rikokset",),
    "traffic": ("liikenne",),
    "transport": ("kuljetus",),
    "cars": (
        "henkilöautot",
        "autot",
    ),
    "tourism": ("matkailu",),
    "trade": ("kauppa",),
    "exports": ("vienti",),
    "imports": ("tuonti",),
    "gdp": ("bruttokansantuote",),
    "economy": ("talous",),
    "debt": ("velka",),
    "companies": ("yritykset",),
    "agriculture": ("maatalous",),
    "forest": ("metsä",),
    "municipality": ("kunta",),
    "municipalities": ("kunnat",),
    "elections": ("vaalit",),
    "pensions": ("eläkkeet",),
    "construction": ("rakentaminen",),
}


add_synonyms(
    SYNONYMS,
    {
        "gdp": ("bruttokansantuotteen", "bruttokansantuotetta", "bkt"),
        "growth": ("kasvu",),
        "wages": ("keskipalkka", "keskipalkat", "keskiansio", "keskiansiot"),
        "expectancy": ("elinajanodote", "elinajanodotteen"),
        "nights": ("yöpymiset", "yöpymisiä", "yöpyminen", "yöpymisten", "hotelliyöpymiset", "hotelliyöpymisten"),
        "overnight": ("yöpymiset", "yöpyminen"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("ihmistä asuu", "ihmisiä asuu"),
    "births": ("lasta syntyy", "lapsia syntyy", "lasta syntyi"),
    "life expectancy": ("elinajanodote", "elinajanodotteen"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"StatFin": mapping.build_statfin}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
