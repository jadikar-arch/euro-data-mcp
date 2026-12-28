"""Croatian Bureau of Statistics (DZS): PxWeb API at https://web.dzs.hr/PXWeb/api/v1/en.

The root lists one database per subject with Croatian names ('Stanovništvo'); folder names inside are Croatian too,
but the table titles and variable labels are English. Table ids repeat across databases ('T01.px'), so the id is
'<database>/<folders>/<file>.px' and the folder trail is read from the walk (the server has no one-request listing at
the root: `?query=*&filter=*` there answers the list of databases, not tables).
"""

from __future__ import annotations

import re
from urllib.parse import quote

from ...pxweb import PxSource
from . import SYNONYMS

# Folders of discontinued series: 'Indeksi potrošačkih cijena – ECOICOP, ver. 1 (arhiva)', 'Arhiva od 2000-2013'.
ARCHIVE = re.compile(r"\(arhiva\)|\barhiva\b|\barchive\b", re.I)


def archive(table_id: str) -> bool:
    return any(ARCHIVE.search(seg) for seg in table_id.split("/")[:-1])


def page(table_id: str) -> str:
    """'Stanovništvo/Procjene stanovništva/SP31_2.px' → …/pxweb/en/Stanovništvo/Stanovništvo__Procjene stanovništva/SP31_2.px/"""
    parts = table_id.strip("/").split("/")
    db, folders, table = parts[0], parts[1:-1], parts[-1]
    trail = quote("__".join([db, *folders]), safe="_")
    return f"https://web.dzs.hr/PXWeb/pxweb/en/{quote(db)}/{trail}/{quote(table, safe='._')}/"


# Cell symbols as the office's table notes define them ('Symbols' note of T1_NEZ, T01_BDP_EURq…).
SYMBOLS = {
    "-": "no occurrence",
    ".": "not zero, but extremely inaccurate estimation",
    "...": "data not available",
    "…": "data not available",
    "....": "data not available (shown for periods not yet published)",
    "n": "inaccurate estimation",
    "p": "less accurate estimation",
}

SRC = PxSource(
    prefix="dzs",
    code="hr",
    name="DZS",
    agency="Croatian Bureau of Statistics (DZS)",
    country="Croatia",
    local="Croatian",
    base="https://web.dzs.hr/PXWeb/api/v1/en",
    licence="Reproduction requires naming the Croatian Bureau of Statistics (Državni zavod za statistiku) as the source; official statistics of the Republic of Croatia",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    # 429 (Retry-After 10) above ~4 requests in 10 s; 20 in a row at one every 3.8 s ran clean. Every 429 counts.
    min_interval=4.2,
    per_minute=13,
    db_listing=True,  # ~20 requests instead of a folder walk of ~10 minutes at this rate limit
    archive=archive,
    symbols=SYMBOLS,
    kept=("-",),
    time_codes=("Godina", "GODINA", "Mjesec", "Tromjesečje"),
)
