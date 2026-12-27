"""Kosovo Agency of Statistics (ASK): ASKdata PxWeb API at https://askdata.rks-gov.net/api/v1/en/ASKdata.

The root lists two databases, `ASKdata` (the official tables) and `ssd` (answers HTTP 400). The one-request listing
(`?query=*&filter=*`) is a search index frozen in July 2022: it misses newer tables (all of PRODCOM) and gives folder
names that do not exist in the tree (`TIK`, `Geografical data`), so the catalogue is built by walking the folders.
"""

from __future__ import annotations

from urllib.parse import quote

from ...pxweb import PxSource
from . import SYNONYMS

# Cell symbol as the CPI table page footnote prints it ('There is no data'); Eurostat's convention.
SYMBOLS = {":": "no data available"}


def fix_id(table_id: str) -> str:
    """'cpi01' → 'cpi01.px' (every table id ends in .px)."""
    tid = table_id.strip()
    return tid if tid.lower().endswith(".px") else f"{tid}.px"


def page(table_id: str) -> str:
    folders, _, table = table_id.rpartition("/")
    path = quote("__".join(["ASKdata", *folders.split("/")] if folders else ["ASKdata"]), safe="_")
    return f"https://askdata.rks-gov.net/pxweb/en/ASKdata/{path}/{quote(table)}/"


SRC = PxSource(
    prefix="ask",
    code="xk",
    name="ASK",
    agency="Kosovo Agency of Statistics (ASK)",
    country="Kosovo",
    local="Albanian",
    base="https://askdata.rks-gov.net/api/v1/en/ASKdata",
    licence="no copyright is declared on the table pages ('Copyright: No'); cite the Kosovo Agency of Statistics (ASK), ASKdata",
    page=page,
    synonyms=SYNONYMS,
    aliases={
        "pristina": "prishtinë",
        "prishtina": "prishtinë",
        "pec": "pejë",
        "peja": "pejë",
        "djakovica": "gjakovë",
        "gjakova": "gjakovë",
        "mitrovica": "mitrovicë",
        "gnjilane": "gjilan",
        "urosevac": "ferizaj",
        "kosovska mitrovica": "mitrovicë",
    },
    # The server needs ~2 s per request but took 8 parallel ones without a 429.
    min_interval=0.15,
    fix_id=fix_id,
    symbols=SYMBOLS,
    time_codes=("Viti/muaji",),
)
