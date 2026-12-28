"""Swiss Federal Statistical Office (BFS/FSO): STAT-TAB PxWeb API at https://www.pxweb.bfs.admin.ch/api/v1/de.

German, not English: only about a third of the cubes exist in English (8 of 25 sampled), every one in German.
"""

from __future__ import annotations

import re
from typing import Any

from ...pxweb import PxSource
from . import SYNONYMS

# The root lists one database per cube ('px-x-0304010000_101'); its digits after 'px-x-' start with the BFS theme
# number (03 = work and income). Theme names as on bfs.admin.ch.
THEMES = {
    "00": "Statistical basis and overviews",
    "01": "Population",
    "02": "Territory and environment",
    "03": "Work and income",
    "04": "National economy",
    "05": "Prices",
    "06": "Industry and services",
    "07": "Agriculture and forestry",
    "08": "Energy",
    "09": "Construction and housing",
    "10": "Tourism",
    "11": "Mobility and transport",
    "12": "Money, banks and insurance",
    "13": "Social security",
    "14": "Health",
    "15": "Education and science",
    "16": "Culture, media, information society, sport",
    "17": "Politics",
    "18": "General government and finance",
    "19": "Crime and criminal justice",
    "20": "Economic and social situation of the population",
    "21": "Sustainable development, regional and international disparities",
}
# Cell symbols as the cubes' notes define them ('Verwendete Zeichen', e.g. px-x-0304010000_201).
SYMBOLS = {
    "X": "not given for data protection reasons",
    "...": "no data available",
    "( )": "statistically uncertain value, printed in brackets: (7310)",
}
CUBE = re.compile(r"px-x-(\d\d)")


def topic(item: dict[str, Any]) -> str:
    m = CUBE.search(str(item.get("id") or ""))
    return THEMES.get(m.group(1), "") if m else ""


CUBE_ID = re.compile(r"^(?:px-x-)?(\d{10}_\d{3})(?:\.px)?$", re.I)


def fix_id(table_id: str) -> str:
    """'px-x-0102010000_101', '0102010000_101' or '….px' → 'px-x-0102010000_101/px-x-0102010000_101.px'."""
    m = CUBE_ID.match(table_id)
    return f"px-x-{m.group(1)}/px-x-{m.group(1)}.px" if m else table_id


def page(table_id: str) -> str:
    db, _, table = table_id.rpartition("/")
    db = db or table.removesuffix(".px")
    return f"https://www.pxweb.bfs.admin.ch/pxweb/de/{db}/{db}/{table}"


SRC = PxSource(
    prefix="bfs",
    code="ch",
    name="BFS",
    agency="Swiss Federal Statistical Office (BFS)",
    country="Switzerland",
    local="German",
    base="https://www.pxweb.bfs.admin.ch/api/v1/de",
    licence="Open use. Must provide the source: Swiss Federal Statistical Office (BFS), STAT-TAB",
    page=page,
    synonyms=SYNONYMS,
    aliases={"zurich": "zürich", "geneva": "genève", "lucerne": "luzern"},
    # The server answers 429 (Retry-After 15) after about 50 requests in ~20 s; one every 0.8 s ran 100 in a row.
    min_interval=0.8,
    per_minute=60,
    topic=topic,
    fix_id=fix_id,
    symbols=SYMBOLS,
    time_codes=("Jahr", "Monat", "Quartal", "Semester"),
)
