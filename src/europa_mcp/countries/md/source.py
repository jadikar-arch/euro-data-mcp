"""National Bureau of Statistics of the Republic of Moldova (NBS): PxWeb API at https://statbank.statistica.md/PxWeb/api/v1/en.

The root lists six databases ('20 Populatia si procesele demografice', …; Romanian names) and the cubes sit
below them. Titles under /en/ are English. Table ids are '<database>/<folder>/<subfolder>/<table>.px'.
"""

from __future__ import annotations

import re
from urllib.parse import quote

from ...pxweb import PxSource
from . import SYNONYMS


def page(table_id: str) -> str:
    """'20 Populatia …/POP010/POPro/POP010100rcl.px' → the table's page in the statbank."""
    parts = table_id.split("/")
    db, table = parts[0], parts[-1]
    folder = "__".join(parts[:-1])
    return f"https://statbank.statistica.md/PxWeb/pxweb/en/{quote(db)}/{quote(folder)}/{quote(table)}"


# Folders of discontinued series: 'Serii intrerupte' / 'serii intrerupte', 'CULintr', 'SANintr', 'POPst' (old resident-population
# basis), and two regional folders that hold nothing else.
DISCONTINUED = re.compile(r"(?i)intrerupte|intr$|^POPst$")
# '..' is the only symbol seen in live data (empty cell, e.g. a quarter not yet published); the office's pages do not define it.
SYMBOLS = {"..": "no data (not available or not yet published)"}


def archived(table_id: str) -> bool:
    folders = table_id.split("/")[1:-1]
    return any(DISCONTINUED.search(f) for f in folders) or table_id.startswith(
        ("60 Statistica regionala/17 ICF/ICF020/", "60 Statistica regionala/08 SAN/SAN/")
    )


# Database 60 (regional statistics) repeats 296 of its 298 tables from databases 20-40 under the same file name:
# left out so every table appears once. The two tables found only there stay.
REGIONAL_ONLY = (
    "60 Statistica regionala/12 JUS/JUS010800reg.px",
    "60 Statistica regionala/24 ANT/ANT020/ANT020400reg.px",
)


def hidden(table_id: str) -> bool:
    return table_id.startswith("60 Statistica regionala/") and table_id not in REGIONAL_ONLY


SRC = PxSource(
    prefix="statmd",
    code="md",
    name="NBS Moldova",
    agency="National Bureau of Statistics of the Republic of Moldova (NBS)",
    country="Moldova",
    local="Romanian",
    base="https://statbank.statistica.md/PxWeb/api/v1/en",
    licence="CC BY 4.0: indicate the source 'National Bureau of Statistics of the Republic of Moldova' and link (statistica.gov.md/en/terms-of-use-of-data-national-bureau-of-statistics-139_4417.html)",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    # Probed: 429 (Retry-After 10) after ~6-10 requests in a burst, and still now and then at one request per 2.5 s.
    # The catalogue walk (~450 folder requests) retries 429s, so it finishes either way (7 min at 0.3 s, no table lost).
    min_interval=1.0,
    per_minute=30,
    archive=archived,
    hidden=hidden,
    symbols=SYMBOLS,
)
