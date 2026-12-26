"""find_data map entries for Cyprus: one row per CYSTAT table."""

from __future__ import annotations

from ... import pxweb
from ...sourcemap import Entry
from . import HINTS
from .source import SRC


async def build_cystat() -> list[Entry]:
    return await pxweb.map_entries(SRC, HINTS["headline"].get(SRC.name))
