"""Statistics Norway (SSB): PxWeb API v1 at https://data.ssb.no/api/v0/en/table."""

from __future__ import annotations

import re
from typing import Any

from ...pxweb import PxSource
from . import SYNONYMS

NUMBER = re.compile(r"\s*(\d{5})\s*:")  # every SSB title starts with its table number: '07459: Population, …'


def table_of(item: dict[str, Any]) -> str:
    """A listing item → its table number. The listing's own id ('NY3026') is a menu id, the same table sits in
    several folders, and the API also serves every table at /<number>, which is the id people know."""
    m = NUMBER.match(str(item.get("title") or ""))
    return m.group(1) if m else f"{(item.get('path') or '').strip('/')}/{item['id']}".strip("/")


def fix_id(table_id: str) -> str:
    """'7459' → '07459': table numbers have five digits and the API refuses them without the leading zero."""
    return table_id.zfill(5) if table_id.isdigit() and len(table_id) < 5 else table_id


# The top folders of the listing's paths (GET <base>/), and the markers SSB puts in titles for the regional levels
# a table has: '07459: Population, by sex and one-year age groups (M) 1986 - 2026' has every municipality.
SUBJECTS = {
    "al": "Labour market and earnings",
    "bb": "Construction, housing and property",
    "be": "Population",
    "bf": "Banking and financial markets",
    "ei": "Energy and manufacturing",
    "he": "Health",
    "if": "Income and consumption",
    "in": "Immigration and immigrants",
    "js": "Agriculture, forestry, hunting and fishing",
    "kf": "Culture and recreation",
    "nk": "National accounts and business cycles",
    "nm": "Nature and the environment",
    "os": "Public sector",
    "pp": "Prices and price indices",
    "sk": "Social conditions, welfare and crime",
    "sv": "Svalbard",
    "ti": "Technology and innovation",
    "tr": "Transport and tourism",
    "ud": "Education",
    "ut": "External economy",
    "va": "Elections",
    "vt": "Wholesale and retail trade and service activities",
    "vf": "Establishments, enterprises and accounts",
}
LEVELS = {"M": "municipality", "C": "county", "UD": "urban district", "US": "urban settlement"}
MARKER = re.compile(r"\((M|C|UD|US)\)")


def topic(item: dict[str, Any]) -> str:
    """'Population > by region: municipality, county' from the folder code and the title's markers."""
    subject = SUBJECTS.get((item.get("path") or "").strip("/")[:2], "")
    levels = list(dict.fromkeys(LEVELS[m] for m in MARKER.findall(str(item.get("title") or ""))))
    return " > ".join(x for x in (subject, f"by region: {', '.join(levels)}" if levels else "") if x)


def closed(title: str) -> bool:
    return "(closed series)" in title.lower()


# ssb.no/en/informasjon/explanation-of-symbols ('…' and '-' appear in older tables only)
SYMBOLS = {
    ".": "category not applicable",
    "..": "not available",
    ":": "confidential",
    "...": "data not yet available",
    "…": "data not yet available",
    "-": "nil",
}


def page(table_id: str) -> str:
    return f"https://www.ssb.no/en/statbank/table/{table_id.rsplit('/', 1)[-1]}"


SRC = PxSource(
    prefix="ssb",
    code="no",
    name="SSB",
    agency="Statistics Norway",
    country="Norway",
    local="Norwegian",
    base="https://data.ssb.no/api/v0/en/table",
    licence="CC BY 4.0, Statistics Norway (SSB)",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    min_interval=0.5,
    per_minute=36,  # the server allows 40 requests per 60 s (x-ratelimit-policy: 40;w=60s)
    listing=True,
    table_of=table_of,
    topic=topic,
    closed=closed,
    fix_id=fix_id,
    symbols=SYMBOLS,
    kept=("-",),  # nil: a real zero, shown and explained, not dropped
)
