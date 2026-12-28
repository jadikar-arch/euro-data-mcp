"""Netherlands: CBS (Statistics Netherlands) open data."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "nl"
NAME = "Netherlands"
HINTS = load_hints(__name__)

# English → Dutch statistics terms (the CBS catalogue is Dutch only). stats_search("nl", …) ORs them into the
# query and find_data applies them in both directions, so English questions find Dutch titles.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("bevolking", "inwoners"),
    "inhabitants": ("inwoners", "bevolking"),
    "people": ("personen", "bevolking"),
    "births": ("geboorte", "geborenen"),
    "deaths": ("overledenen", "sterfte"),
    "mortality": ("sterfte",),
    "migration": ("migratie",),
    "immigration": ("immigratie",),
    "emigration": ("emigratie",),
    "age": ("leeftijd",),
    "gender": ("geslacht",),
    "sex": ("geslacht",),
    "households": ("huishoudens",),
    "household": ("huishoudens",),
    "income": ("inkomen",),
    "wages": ("lonen",),
    "salary": ("lonen",),
    "employment": ("werkgelegenheid", "werkzame"),
    "unemployment": ("werkloosheid", "werkloze"),
    "jobs": ("banen",),
    "labour": ("arbeid",),
    "labor": ("arbeid",),
    "housing": ("woningen", "woon"),
    "houses": ("woningen", "koopwoningen"),
    "homes": ("woningen",),
    "dwellings": ("woningen",),
    "rent": ("huur",),
    "prices": ("prijzen", "prijs", "verkoopprijzen"),
    "inflation": ("inflatie", "cpi"),
    "consumer": ("consumenten",),
    "energy": ("energie",),
    "gas": ("aardgas", "gas"),
    "electricity": ("elektriciteit",),
    "emissions": ("emissies",),
    "environment": ("milieu",),
    "education": ("onderwijs",),
    "students": ("studenten", "leerlingen"),
    "health": ("gezondheid",),
    "healthcare": ("zorg",),
    "crime": ("criminaliteit", "misdrijven"),
    "traffic": ("verkeer",),
    "transport": ("vervoer", "verkeer"),
    "cars": ("personenauto",),
    "tourism": ("toerisme",),
    "hotels": ("logies",),
    "trade": ("handel",),
    "exports": ("uitvoer", "export"),
    "imports": ("invoer", "import"),
    "economy": ("economie",),
    "gdp": ("bbp", "bruto"),
    "government": ("overheid",),
    "debt": ("schuld",),
    "companies": ("bedrijven",),
    "businesses": ("bedrijven",),
    "bankruptcies": ("faillissementen",),
    "agriculture": ("landbouw",),
    "municipality": ("gemeente",),
    "municipalities": ("gemeenten",),
    "region": ("regio",),
    "regional": ("regio",),
    "province": ("provincie",),
    "neighbourhood": ("wijken", "buurten"),
    "neighborhood": ("wijken", "buurten"),
    "monthly": ("maand", "maandelijks"),
    "quarterly": ("kwartaal", "driemaandelijks"),
    "yearly": ("jaar", "jaarlijks"),
    "annual": ("jaar", "jaarlijks"),
    "social": ("sociale",),
    "benefits": ("uitkeringen",),
    "pensions": ("pensioen",),
    "religion": ("religie",),
    "elections": ("verkiezingen",),
    "construction": ("bouw",),
}


add_synonyms(
    SYNONYMS,
    {
        "exports": ("exporteert", "exporteren"),
        "imports": ("importeert", "importeren"),
        "tourists": ("toeristen",),
        "overnight": ("overnachten", "overnachtingen", "overnachting"),
        "nights": ("overnachten", "overnachtingen", "overnachting"),
        "house": ("huis", "huizen"),
        "prices": ("kost",),
        "births": ("geboren", "baby"),
        "wages": ("loonkosten",),
        "earnings": ("verdiensten", "lonen"),
        "goods": ("goederen",),
        "seaport": ("zeehaven", "zeehavens", "zeevaart"),
        "seaports": ("zeehaven", "zeehavens", "zeevaart"),
        "port": ("haven", "zeehaven"),
        "cargo": ("lading", "vervoerstroom"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("mensen wonen", "mensen leven"),
    "gross domestic product": ("bruto binnenlands product", "bbp"),
}


def register(mcp: FastMCP) -> None:
    from . import cbs

    cbs.register(mcp)


def map_builders():
    from . import mapping

    return {"CBS": mapping.build_cbs}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
