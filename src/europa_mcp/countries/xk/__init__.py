"""Kosovo: Kosovo Agency of Statistics (ASK), through its ASKdata PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "xk"
NAME = "Kosovo"
HINTS = load_hints(__name__)

# English → Albanian (and Serbian, Latin script) statistics terms. Table titles are mostly English, a few Albanian;
# these let Albanian and Serbian questions find them (find_data and stats_search apply them in both directions).
# Single words only.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("popullsia", "popullsi", "popullsinë", "stanovništvo"),
    "inhabitants": ("banorët", "banorë", "stanovnici"),
    "births": ("lindjet", "lindje", "lindur", "rođeni", "rođenja"),
    "deaths": ("vdekjet", "vdekje", "vdekur", "umrli", "smrti"),
    "migration": ("migrimi", "migrim", "migracija", "migracije"),
    "immigration": ("imigrimi", "imigracija"),
    "emigration": ("emigrimi", "emigracija"),
    "households": ("ekonomitë", "familjet", "domaćinstva"),
    "marriages": ("martesat", "martesa", "brakovi"),
    "divorces": ("shkurorëzimet", "razvodi"),
    "income": ("ardhurat", "ardhura", "prihodi"),
    "wages": ("pagat", "paga", "pagës", "plata"),
    "salaries": ("rrogat", "rroga", "pagat"),
    "earnings": ("pagat", "zarade"),
    "employment": ("punësimi", "punësim", "zaposlenost"),
    "employed": ("punësuar", "zaposleni"),
    "unemployment": ("papunësia", "papunësi", "papunësisë", "nezaposlenost", "nezaposlenosti"),
    "unemployed": ("papunë", "nezaposleni"),
    "labour": ("punës", "punëtore", "radna"),
    "poverty": ("varfëria", "varfëri", "siromaštvo"),
    "housing": ("banimi", "banesat", "stanovanje"),
    "dwellings": ("banesat", "banesa", "stanovi"),
    "prices": ("çmimet", "çmimi", "çmime", "cene", "cena"),
    "inflation": ("inflacioni", "inflacion", "inflacija", "inflacije"),
    "consumer": ("konsumatorit", "konsumit", "potrošačke"),
    "energy": ("energjia", "energji", "energija"),
    "electricity": ("energjia", "elektrike", "struja", "električna"),
    "environment": ("mjedisi", "mjedis", "životna", "sredina"),
    "education": ("arsimi", "arsim", "arsimit", "obrazovanje"),
    "students": ("studentët", "nxënësit", "studenti", "učenici"),
    "schools": ("shkollat", "shkolla", "škole"),
    "health": ("shëndetësia", "shëndeti", "shëndetësi", "zdravlje", "zdravstvo"),
    "crime": ("krimi", "krime", "kriminal"),
    "justice": ("drejtësia", "drejtësi", "pravda"),
    "traffic": ("trafiku", "trafik", "saobraćaj"),
    "transport": ("transporti", "transport", "prevoz"),
    "vehicles": ("automjetet", "automjete", "vozila"),
    "tourism": ("turizmi", "turizëm", "turizmit", "turizam"),
    "visitors": ("vizitorët", "vizitorë", "posetioci"),
    "hotels": ("hotelet", "hotele"),
    "trade": ("tregtia", "tregti", "trgovina"),
    "exports": ("eksporti", "eksport", "izvoz"),
    "imports": ("importi", "uvoz"),
    "gdp": ("brendshëm", "bdp", "bpv"),
    "economy": ("ekonomia", "ekonomi", "ekonomija"),
    "debt": ("borxhi", "borxh", "dug"),
    "enterprises": ("ndërmarrjet", "ndërmarrje", "preduzeća"),
    "companies": ("bizneset", "biznese", "kompanije"),
    "agriculture": ("bujqësia", "bujqësi", "poljoprivreda"),
    "livestock": ("blegtoria", "blegtori", "stoka"),
    "municipality": ("komuna", "komunë", "komunat", "komunave", "komunës", "opština", "opštine"),
    "elections": ("zgjedhjet", "zgjedhje", "izbori"),
    "pensions": ("pensionet", "pensione", "penzije"),
    "construction": ("ndërtimi", "ndërtim", "građevinarstvo"),
    "census": ("regjistrimi", "regjistrim", "popis"),
    "gender": ("gjinia", "gjinisë"),
    "women": ("femrat", "femra", "žene"),
    "children": ("fëmijët", "fëmijë", "deca"),
    "youth": ("rinia", "rinisë", "mladi"),
    "culture": ("kultura", "kulturë", "kulturni"),
    "sport": ("sporti", "sport"),
    "water": ("uji", "ujë", "voda"),
    "waste": ("mbetjet", "mbetje", "otpad"),
    "internet": ("internet", "interneti"),
    "remittances": ("remitencat", "dërgesat", "doznake"),
}


add_synonyms(
    SYNONYMS,
    {
        "rate": ("norma", "shkalla"),
        "exports": ("eksportet",),
        "imports": ("importet",),
        "expectancy": ("jetëgjatësia", "jetëgjatësi"),
        "tourists": ("turistë", "turistët"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("njerëz jetojnë", "njerëz banojnë"),
    "births": ("fëmijë lindin",),
    "life expectancy": ("jetëgjatësia", "jetëgjatësia e pritshme", "jetëgjatësi"),
    "house price": ("çmimet e banesave", "çmimi i banesave", "çmimet e shtëpive"),
    "dwelling price": ("çmimet e banesave", "çmimi i banesave"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"ASK": mapping.build_ask}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
