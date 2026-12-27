"""State Statistical Office of North Macedonia (MakStat): PxWeb API at https://makstat.stat.gov.mk/PXWeb/api/v1/en/MakStat."""

from __future__ import annotations

from typing import Any

from ...pxweb import PxSource
from . import SYNONYMS

# The top folders of the listing's paths (GET <base>/), with the English names the office gives them.
THEMES = {
    "Zemjodelstvo": "Agriculture",
    "DelovniTend": "Business tendencies",
    "Gradeznistvo": "Construction",
    "Kultura": "Culture",
    "EkSmetkiZem": "Economic accounts for agriculture",
    "ObrazovanieNauka": "Education and science",
    "Energija": "Energy",
    "DelovniSubj": "Enterprises",
    "ZivotnaSredina": "Environment",
    "NadvoresnaTrgovija": "Foreign trade",
    "PoloviStat": "Gender statistics",
    "ZdrastveniSmetki": "Health accounts",
    "Industrija": "Industry",
    "InfOpstestvo": "Information society",
    "VnatresnaTrgovija": "Internal trade",
    "Sudstvo": "Judicature",
    "BDP": "Gross domestic product",
    "PazarNaTrud": "Labour market",
    "Naselenie": "Population",
    "Ceni": "Prices",
    "SosijalnaStat": "Social statistics",
    "ZivotenStandard": "Standard of living",
    "StrukturniStat": "Structural business statistics",
    "OdrzlivRazvoj": "Sustainable development",
    "ProstorniEdinici": "Territorial units",
    "TirizamUgostitel": "Tourism and catering",
    "Transport": "Transport",
    "Popisi": "Censuses",
}
# Cell symbols found in the live data (json-stat `status`); the office's table pages show no legend for them.
SYMBOLS = {
    "-": "no value (the table pages do not define it; in small-count tables it stands where nothing was recorded)",
    "..": "no data",
    "...": "no data",
}


def topic(item: dict[str, Any]) -> str:
    top = (item.get("path") or "").strip("/").split("/")[0]
    return THEMES.get(top, "")


def page(table_id: str) -> str:
    """'Naselenie/Vitalna/100_Prirodno_Mk_ml.px' → …/pxweb/en/MakStat/MakStat__Naselenie__Vitalna/100_Prirodno_Mk_ml.px/"""
    folders, _, table = table_id.rpartition("/")
    return f"https://makstat.stat.gov.mk/PXWeb/pxweb/en/MakStat/MakStat__{'__'.join(folders.split('/'))}/{table}/"


SRC = PxSource(
    prefix="makstat",
    code="mk",
    name="MakStat",
    agency="State Statistical Office of North Macedonia (MakStat)",
    country="North Macedonia",
    local="Macedonian",
    base="https://makstat.stat.gov.mk/PXWeb/api/v1/en/MakStat",
    licence="free access; source must be cited: State Statistical Office of the Republic of North Macedonia (MakStat database)",
    page=page,
    synonyms=SYNONYMS,
    aliases={},
    # The server answers 429 (Retry-After 10) on the 10th request within ~2 s; one every 1.1 s stays under it.
    min_interval=1.1,
    per_minute=50,
    listing=True,
    topic=topic,
    symbols=SYMBOLS,
    # Discontinued series sit in folders named '…Arhiva' / 'Arhiva_…' (archive).
    closed=lambda title: "archived" in title.lower(),  # '… - archived data' sits in a plain folder (Ceni/…/DetPod)
    archive=lambda tid: any("arhiv" in seg.lower() for seg in tid.split("/")[:-1]),
)
