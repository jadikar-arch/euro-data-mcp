"""Statistics Iceland (Hagstofa Íslands): PxWeb API at https://px.hagstofa.is/pxen/api/v1/en.

The root lists five databases (Atvinnuvegir, Efnahagur, Ibuar, Samfelag, Umhverfi), each with a folder tree;
there is no one-request listing (`?query=*&filter=*` answers 400), so the catalogue is built by walking the folders.
"""

from __future__ import annotations

from ...pxweb import PxSource
from . import SYNONYMS

# Seen on real data: VIS01000 prints '.' where a change cannot be computed (the first month, 1988M05). Zero counts are
# printed as '0', so no nil symbol is kept.
SYMBOLS = {".": "not applicable (e.g. no earlier period to compare with)"}


def page(table_id: str) -> str:
    """'Ibuar/mannfjoldi/1_yfirlit/yfirlit_mannfjolda/MAN00101.px' → its PxWeb page on px.hagstofa.is."""
    folders, _, table = table_id.rpartition("/")
    db = folders.partition("/")[0]
    return f"https://px.hagstofa.is/pxen/pxweb/en/{db}/{folders.replace('/', '__')}/{table}/"


SRC = PxSource(
    prefix="hagstofa",
    code="is",
    name="Hagstofa",
    agency="Statistics Iceland (Hagstofa Íslands)",
    country="Iceland",
    local="Icelandic",
    base="https://px.hagstofa.is/pxen/api/v1/en",
    licence="CC BY 4.0, credit Statistics Iceland (Hagstofa Íslands)",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    # The server's own limit: 100 calls per 10 seconds (GET <base>?config). Stay well below.
    min_interval=0.25,
    per_minute=120,
    symbols=SYMBOLS,
    archive=lambda tid: any("eldra" in seg.lower() for seg in tid.split("/")[:-1]),
)
