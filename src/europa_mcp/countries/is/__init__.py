"""Iceland: Statistics Iceland (Hagstofa Íslands), through its PxWeb API.

The package folder is named `is`, a Python keyword: `from . import is` is a syntax error, so import it with
`importlib.import_module(".is", __name__)` (see NOTES.md).
"""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "is"
NAME = "Iceland"
HINTS = load_hints(__name__)

# English → Icelandic statistics terms (nominative and common inflected forms). The tables have English titles, so
# these let Icelandic questions find them (find_data and stats_search apply them in both directions). Single words.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": (
        "mannfjöldi",
        "mannfjölda",
        "íbúar",
        "íbúafjöldi",
        "íbúa",
        "fólksfjöldi",
    ),
    "inhabitants": (
        "íbúar",
        "íbúa",
        "íbúafjöldi",
    ),
    "births": (
        "fæðingar",
        "fæðinga",
        "fæddir",
        "fædd",
    ),
    "deaths": (
        "dánir",
        "dauðsföll",
        "andlát",
        "dánarorsakir",
    ),
    "marriages": (
        "hjónabönd",
        "giftingar",
        "hjónavígslur",
    ),
    "divorces": (
        "hjónaskilnaðir",
        "skilnaðir",
    ),
    "migration": (
        "búferlaflutningar",
        "flutningar",
        "aðflutningur",
    ),
    "immigration": (
        "aðfluttir",
        "innflytjendur",
    ),
    "emigration": (
        "brottfluttir",
        "útflytjendur",
    ),
    "immigrants": (
        "innflytjendur",
        "innflytjenda",
    ),
    "households": (
        "heimili",
        "heimila",
        "heimilin",
    ),
    "families": (
        "fjölskyldur",
        "fjölskyldna",
    ),
    "income": (
        "tekjur",
        "tekna",
        "tekjum",
    ),
    "wages": (
        "laun",
        "launa",
        "launavísitala",
        "launum",
    ),
    "salaries": (
        "laun",
        "launa",
    ),
    "earnings": (
        "laun",
        "tekjur",
    ),
    "employment": (
        "atvinna",
        "atvinnu",
        "starfandi",
        "vinnumarkaður",
    ),
    "unemployment": (
        "atvinnuleysi",
        "atvinnuleysis",
        "atvinnulausir",
    ),
    "labour": (
        "vinnumarkaður",
        "vinnumarkaði",
        "vinnuafl",
    ),
    "housing": (
        "húsnæði",
        "húsnæðis",
        "íbúðir",
    ),
    "dwellings": (
        "íbúðir",
        "íbúða",
    ),
    "rent": (
        "leiga",
        "leigu",
        "húsaleiga",
    ),
    "prices": (
        "verð",
        "verðlag",
        "verðs",
        "verði",
    ),
    "inflation": (
        "verðbólga",
        "verðbólgu",
        "verðbólgan",
    ),
    "consumer": (
        "neysluverð",
        "neyslu",
        "neytenda",
    ),
    "cpi": (
        "vísitala",
        "neysluverðsvísitala",
    ),
    "energy": (
        "orka",
        "orku",
        "orkunotkun",
    ),
    "electricity": (
        "rafmagn",
        "raforka",
        "rafmagns",
    ),
    "emissions": (
        "losun",
        "losunar",
        "útblástur",
    ),
    "environment": (
        "umhverfi",
        "umhverfið",
    ),
    "education": (
        "menntun",
        "skólar",
        "skólamál",
    ),
    "students": (
        "nemendur",
        "nemenda",
        "stúdentar",
    ),
    "schools": (
        "skólar",
        "skóla",
    ),
    "health": (
        "heilbrigði",
        "heilbrigðismál",
        "heilsa",
    ),
    "crime": (
        "afbrot",
        "sakamál",
    ),
    "traffic": (
        "umferð",
        "umferðarslys",
    ),
    "transport": (
        "samgöngur",
        "flutningar",
    ),
    "cars": (
        "bílar",
        "bifreiðar",
        "bíla",
    ),
    "vehicles": (
        "ökutæki",
        "bifreiðar",
    ),
    "tourism": (
        "ferðaþjónusta",
        "ferðamenn",
        "ferðamanna",
        "gistinætur",
    ),
    "tourists": (
        "ferðamenn",
        "ferðamanna",
    ),
    "overnight": (
        "gistinætur",
        "gistinótta",
    ),
    "trade": (
        "viðskipti",
        "verslun",
    ),
    "exports": (
        "útflutningur",
        "útflutnings",
        "útflutt",
    ),
    "imports": (
        "innflutningur",
        "innflutnings",
        "innflutt",
    ),
    "gdp": (
        "landsframleiðsla",
        "landsframleiðslu",
        "verg",
    ),
    "economy": (
        "hagkerfi",
        "efnahagur",
        "efnahags",
    ),
    "debt": (
        "skuldir",
        "skulda",
    ),
    "companies": (
        "fyrirtæki",
        "fyrirtækja",
    ),
    "enterprises": (
        "fyrirtæki",
        "fyrirtækja",
    ),
    "agriculture": (
        "landbúnaður",
        "landbúnaðar",
    ),
    "fisheries": (
        "sjávarútvegur",
        "sjávarútvegs",
        "fiskveiðar",
        "afli",
    ),
    "fish": (
        "fiskur",
        "afli",
        "fisk",
    ),
    "catch": (
        "afli",
        "afla",
    ),
    "elections": (
        "kosningar",
        "kosninga",
        "kosningum",
    ),
    "pensions": (
        "lífeyrir",
        "lífeyris",
        "eftirlaun",
    ),
    "construction": (
        "byggingar",
        "byggingariðnaður",
        "framkvæmdir",
    ),
    "municipality": (
        "sveitarfélag",
        "sveitarfélög",
        "sveitarfélagið",
    ),
    "municipalities": (
        "sveitarfélög",
        "sveitarfélaga",
    ),
    "census": (
        "manntal",
        "manntalið",
    ),
    "age": (
        "aldur",
        "aldri",
        "aldurs",
    ),
    "sex": (
        "kyn",
        "kyni",
    ),
    "citizenship": (
        "ríkisfang",
        "ríkisborgararéttur",
    ),
    "life": ("lífslíkur",),
    "expectancy": ("lífslíkur",),
    "poverty": (
        "fátækt",
        "lífskjör",
    ),
    "waste": (
        "úrgangur",
        "úrgangs",
        "sorp",
    ),
    "culture": (
        "menning",
        "menningar",
    ),
    "justice": (
        "dómsmál",
        "dómar",
    ),
    "bankruptcies": (
        "gjaldþrot",
        "gjaldþrota",
    ),
}


add_synonyms(
    SYNONYMS,
    {
        "wages": ("meðallaun",),
        "salaries": ("meðallaun",),
        "expectancy": ("ævilengd", "meðalævilengd"),
        "house": ("íbúðaverð", "fasteignaverð", "húsnæðisverð"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("margir búa", "fólk býr"),
    "life expectancy": ("ævilengd", "meðalævilengd", "lífslíkur"),
    "house price": ("íbúðaverð", "fasteignaverð", "húsnæðisverð"),
    "dwelling price": ("íbúðaverð", "húsnæðisverð"),
    "property price": ("fasteignaverð", "íbúðaverð"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"Hagstofa": mapping.build_hagstofa}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
