"""Moldova: National Bureau of Statistics (NBS), through its statbank PxWeb API (English titles)."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import load_hints

CODE = "md"
NAME = "Moldova"
HINTS = load_hints(__name__)

# English → Romanian statistics terms (Moldova's official language). The tables have English titles, so these let
# Romanian questions find them (find_data and stats_search apply them in both directions). Single words only.
# Note: Romania's own office (INS) is a separate source, to be added later; both use Romanian words.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("populația", "populatia", "populație", "locuitori", "locuitorilor"),
    "inhabitants": ("locuitori", "locuitorilor"),
    "residents": ("rezidenți", "rezidenta"),
    "births": ("nașteri", "nasteri", "născuți", "natalitatea"),
    "deaths": ("decese", "deces", "mortalitatea", "morți"),
    "mortality": ("mortalitatea",),
    "marriages": ("căsătorii", "casatorii"),
    "divorces": ("divorțuri", "divorturi"),
    "migration": ("migrația", "migratia", "migrație", "migrației"),
    "immigration": ("imigrare", "imigranți"),
    "emigration": ("emigrare", "emigranți"),
    "households": ("gospodării", "gospodariile"),
    "income": ("venituri", "veniturile"),
    "wages": ("salariul", "salarii", "salariu", "câștigul", "castigul"),
    "salaries": ("salarii", "salariul"),
    "earnings": ("câștigul", "castigul", "câștiguri"),
    "employment": ("ocuparea", "angajați", "ocupați"),
    "unemployment": ("șomaj", "șomajul", "șomajului", "șomeri"),
    "labour": ("forța", "muncă", "muncii"),
    "poverty": ("sărăcia", "saracia"),
    "pensions": ("pensii", "pensiile", "pensionari"),
    "housing": ("locuințe", "locuinte", "locuințelor"),
    "dwellings": ("locuințe", "locuinte"),
    "prices": ("prețuri", "preturi", "prețurile"),
    "inflation": ("inflația", "inflatia", "inflație"),
    "consumer": ("consum", "consumator", "consumului"),
    "gdp": ("pib",),
    "economy": ("economia", "economică"),
    "trade": ("comerț", "comert", "comerțul"),
    "exports": ("exporturi", "exporturile"),
    "imports": ("importuri", "importurile"),
    "tourism": ("turism", "turismul", "turiști"),
    "agriculture": ("agricultura", "agricol", "agricole"),
    "industry": ("industria", "industrie"),
    "construction": ("construcții", "constructii"),
    "energy": ("energia", "energie"),
    "electricity": ("electrică", "electrica", "electricitate"),
    "environment": ("mediu", "mediul"),
    "education": ("educația", "educatia", "învățământ", "invatamant"),
    "students": ("studenți", "studenti", "elevi"),
    "health": ("sănătate", "sanatate", "sănătății"),
    "crime": ("infracțiuni", "infractiuni", "criminalitatea"),
    "transport": ("transporturi", "transportul"),
    "cars": ("autovehicule",),
    "enterprises": ("întreprinderi", "intreprinderi"),
    "companies": ("întreprinderi", "intreprinderi"),
    "remittances": ("remitențe", "remitente", "transferuri"),
    "elections": ("alegeri",),
    "women": ("femei", "femeile"),
    "men": ("bărbați", "barbati"),
    "children": ("copii",),
    "youth": ("tineri", "tineretul"),
    "elderly": ("vârstnici", "varstnici"),
    "region": ("regiuni", "regiunea", "raioane"),
    "districts": ("raioane", "raion"),
    "rate": ("rata", "nivelul"),
    "average": ("medie", "medii"),
}


# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("oameni trăiesc", "oameni locuiesc"),
    "births": ("copii se nasc", "copii nasc"),
    "life expectancy": ("speranța de viață", "speranță de viață", "speranta de viata"),
    "house price": ("prețul locuințelor", "prețurile locuințelor", "prețuri locuințe"),
    "dwelling price": ("prețul locuințelor", "prețurile locuințelor"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"NBS Moldova": mapping.build_nbs}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
