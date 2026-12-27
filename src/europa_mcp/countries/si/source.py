"""Statistical Office of the Republic of Slovenia (SURS): SiStat PxWeb API at https://pxweb.stat.si/SiStatData/api/v1/en/Data."""

from __future__ import annotations

from typing import Any

from ...pxweb import PxSource
from . import SYNONYMS

# The API lists every table in one flat folder. The first two characters of a table id are its subject area
# (the SiStat portal's topic tree is not in the API): '05C1002S.px' is population, '0400608S.px' prices.
SUBJECTS = {
    "01": "Geography and climate",
    "02": "Territorial units",
    "03": "GDP and national accounts",
    "04": "Prices and inflation",
    "05": "Population, census and housing",
    "07": "Labour market and earnings",
    "08": "Living conditions, income and health",
    "09": "Education",
    "10": "Culture",
    "12": "Social protection",
    "13": "Justice and crime",
    "14": "Enterprises",
    "15": "Agriculture",
    "16": "Forestry",
    "17": "Industry",
    "18": "Energy",
    "19": "Construction",
    "20": "Trade and services",
    "21": "Tourism",
    "22": "Transport",
    "23": "Research, development and innovation",
    "24": "External trade",
    "26": "Selected indicators",
    "27": "Environment",
    "28": "Business tendency surveys",
    "29": "Information society",
    "30": "Enterprise groups",
    "32": "Sustainable development indicators",
    "H0": "Key indicators",
    "H1": "Key indicators",
    "H2": "Key indicators",
}


def topic(item: dict[str, Any]) -> str:
    return SUBJECTS.get(str(item.get("id") or "")[:2], "")


def hidden(table_id: str) -> bool:
    """'AA…' is a test matrix the office publishes alongside the real tables."""
    return table_id.rsplit("/", 1)[-1].upper().startswith("AA")


# SiStat help, "What is the meaning of various statistical signs?" (pxweb.stat.si/sistat/en/Home/Help)
SYMBOLS = {
    "-": "no occurrence of event, not applicable",
    "...": "not available",
    "z": "confidential",
    "M": "less reliable estimate, use with caution",
    "N": "too unreliable estimate to be published",
}


def page(table_id: str) -> str:
    return f"https://pxweb.stat.si/SiStatData/pxweb/en/Data/-/{table_id.rsplit('/', 1)[-1]}"


SRC = PxSource(
    prefix="sistat",
    code="si",
    name="SiStat",
    agency="Statistical Office of the Republic of Slovenia",
    country="Slovenia",
    local="Slovenian",
    base="https://pxweb.stat.si/SiStatData/api/v1/en/Data",
    licence="free reuse with attribution, Source: Statistical Office of the Republic of Slovenia (SURS)",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    min_interval=0.25,
    per_minute=120,
    listing=True,
    hidden=hidden,
    topic=topic,
    symbols=SYMBOLS,
    kept=("-",),  # no occurrence: a real zero (or not applicable), shown and explained, not dropped
)
