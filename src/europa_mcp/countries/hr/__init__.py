"""Croatia: Croatian Bureau of Statistics (DZS), through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "hr"
NAME = "Croatia"
HINTS = load_hints(__name__)

# English → Croatian statistics terms. The tables have English titles, so these let Croatian questions find them
# (find_data and stats_search apply them in both directions). Single words only, with the inflected forms used in
# questions ('stanovnika' = of inhabitants, 'nezaposlenosti' = of unemployment).
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("stanovništvo", "stanovništva", "stanovnika", "stanovnici", "populacija"),
    "inhabitants": ("stanovnika", "stanovnici", "stanovništvo"),
    "births": ("rođeni", "rođenih", "rođenja", "porodi"),
    "deaths": ("umrli", "umrlih", "smrti", "smrtnost"),
    "mortality": ("smrtnost", "mortalitet"),
    "marriages": ("brakovi", "brakova", "vjenčanja"),
    "fertility": ("fertilitet", "plodnost"),
    "migration": ("migracije", "migracija", "doseljeni", "iseljeni"),
    "immigrants": ("doseljeni", "imigranti"),
    "emigrants": ("iseljeni", "emigranti"),
    "unemployment": ("nezaposlenost", "nezaposlenosti", "nezaposleni", "nezaposlenih"),
    "employment": ("zaposlenost", "zaposlenosti", "zaposleni", "zaposlenih"),
    "labour": ("radna", "rada"),
    "wages": ("plaća",),
    "earnings": ("plaća", "zarada"),
    "salaries": ("plaća",),
    "income": ("dohodak", "prihodi", "dohotka"),
    "poverty": ("siromaštvo", "siromaštva"),
    "inflation": ("inflacija", "inflacije", "inflaciju"),
    "prices": ("cijene", "cijena", "cijenama"),
    "consumer": ("potrošačke", "potrošačkih", "potrošnja"),
    "gdp": ("bdp",),
    "product": ("proizvod",),
    "economy": ("gospodarstvo", "gospodarstva"),
    "house": ("stambenih", "kuća", "kuće", "stanova"),
    "dwellings": ("stambene", "stambenih"),
    "housing": ("stambeni", "stambenih", "stanovanje"),
    "construction": ("građevinarstvo", "građevinski", "gradnja"),
    "tourism": ("turizam", "turizma", "turisti", "turista"),
    "tourists": ("turisti", "turista"),
    "arrivals": ("dolasci", "dolazaka"),
    "nights": ("noćenja", "noćenje"),
    "energy": ("energija", "energije", "energiju"),
    "electricity": ("električna", "struja"),
    "environment": ("okoliš", "okoliša"),
    "agriculture": ("poljoprivreda", "poljoprivrede"),
    "farms": ("gospodarstva", "farme"),
    "forestry": ("šumarstvo",),
    "fishing": ("ribarstvo",),
    "industry": ("industrija", "industrije"),
    "trade": ("trgovina", "trgovine"),
    "exports": ("izvoz",),
    "imports": ("uvoz",),
    "transport": ("promet", "prijevoz"),
    "vehicles": ("vozila",),
    "education": ("obrazovanje", "obrazovanja"),
    "students": ("studenti",),
    "crime": ("kriminal", "kaznena", "kriminaliteta"),
    "courts": ("sudovi", "pravosuđe"),
    "counties": ("županije", "županija", "županijama"),
    "municipalities": ("općine", "općina", "općinama"),
    "towns": ("gradovi", "gradova", "gradovima"),
    "households": ("kućanstva", "kućanstava"),
    "companies": ("poduzeća", "tvrtke"),
    "science": ("znanost", "znanosti"),
    "debt": ("dug", "duga"),
    "deficit": ("deficit", "manjak"),
}


# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("ljudi živi",),
    "births": ("djece rodi", "djeca rodi"),
    "life expectancy": ("očekivano trajanje života", "očekivani životni vijek", "životni vijek"),
}


add_synonyms(
    SYNONYMS,
    {
        "rate": ("stopa", "stope"),
    },
)


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"DZS": mapping.build_dzs}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
