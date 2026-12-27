"""Statistical Service of Cyprus (CYSTAT): PxWeb API at https://cystatdb.cystat.gov.cy/api/v1/en/8.CYSTAT-DB."""

from __future__ import annotations

import re

from ...pxweb import PxSource
from . import SYNONYMS

# Seen on real data: '...' (Labour Force Survey cells without a value). A trailing 'p' ('2548p') marks a provisional
# figure; it has no space before it, so the shared flag logic leaves it in the printed value.
SYMBOLS = {"...": "not available", "..": "not available"}
TABLE_ID = re.compile(r"^(\d{7}E?)(?:\.px)?$", re.I)


def fix_id(table_id: str) -> str:
    """'1820010', '1820010E' or '1820010E.px' → '1820010E.px' (the catalogue form)."""
    m = TABLE_ID.match(table_id.strip())
    return m.group(1).upper().rstrip("E") + "E.px" if m else table_id


def topic(item: dict) -> str:
    """The listing gives folder names: '/Population/Population' → 'Population'; '/Labour Market/Labour Force Survey/Employment' keeps all levels."""
    parts: list[str] = []
    for seg in (item.get("path") or "").strip("/").split("/"):
        if seg and (not parts or seg != parts[-1]):
            parts.append(seg)
    return " > ".join(parts)


def page(table_id: str) -> str:
    """'Population/Population/1820010E.px' → …/pxweb/en/8.CYSTAT-DB/8.CYSTAT-DB__Population__Population/1820010E.px/"""
    folders, _, table = table_id.rpartition("/")
    node = "__".join(["8.CYSTAT-DB", *[f for f in folders.split("/") if f]])
    return f"https://cystatdb.cystat.gov.cy/pxweb/en/8.CYSTAT-DB/{node.replace(' ', '%20')}/{table}/"


SRC = PxSource(
    prefix="cystat",
    code="cy",
    name="CYSTAT",
    agency="Statistical Service of Cyprus (CYSTAT)",
    country="Cyprus",
    local="Greek",
    base="https://cystatdb.cystat.gov.cy/api/v1/en/8.CYSTAT-DB",
    licence=(
        "free reuse, commercial or not, provided CYSTAT is acknowledged as the source "
        "(https://www.cystat.gov.cy/en/StaticPage?id=1491); © Statistical Service of Cyprus"
    ),
    page=page,
    synonyms=SYNONYMS,
    aliases={"nicosia": "lefkosia", "limassol": "lemesos", "famagusta": "ammochostos", "paphos": "pafos"},
    # ?config says maxCalls 10 per timeWindow 10 s; a burst of ~12 fast requests got HTTP 429.
    min_interval=1.1,
    per_minute=50,
    listing=True,
    archive=lambda tid: "archive" in {seg.lower() for seg in tid.split("/")[:-1]},
    topic=topic,
    fix_id=fix_id,
    symbols=SYMBOLS,
)
