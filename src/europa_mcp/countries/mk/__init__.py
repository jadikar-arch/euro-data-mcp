"""North Macedonia: State Statistical Office (MakStat), through its PxWeb API."""

from __future__ import annotations

from fastmcp import FastMCP

from ...common import add_synonyms, load_hints

CODE = "mk"
NAME = "North Macedonia"
HINTS = load_hints(__name__)

# English → Macedonian (Cyrillic) statistics terms. The tables have English titles, so these let Macedonian questions
# find them (find_data and stats_search apply them in both directions). Single words only. fold() keeps Cyrillic and
# only maps й→и, ѓ→г, ќ→к, so the forms below match however the user types them.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "population": ("население", "населението", "жители", "жителите"),
    "inhabitants": ("жители", "жителите"),
    "births": ("раѓања", "родени", "раѓањата"),
    "deaths": ("смртност", "умрени", "смрти", "починати"),
    "mortality": ("смртност",),
    "fertility": ("плодност",),
    "marriages": ("бракови", "склучени"),
    "divorces": ("разводи",),
    "migration": ("миграција", "миграции"),
    "immigrated": ("доселени", "имигранти"),
    "emigrated": ("иселени", "емигранти"),
    "households": ("домаќинства", "домаќинствата"),
    "income": ("приходи", "доход"),
    "wage": ("плата", "плати", "платата"),
    "wages": ("плата", "плати", "платата", "плаќање"),
    "salaries": ("плати", "плата"),
    "earnings": ("заработка", "плата"),
    "employment": ("вработеност", "вработени"),
    "employed": ("вработени", "вработените"),
    "unemployment": ("невработеност", "невработени", "невработеноста"),
    "unemployed": ("невработени", "невработените"),
    "rate": ("стапка", "стапката"),
    "activity": ("активност",),
    "labour": ("работна", "труд"),
    "census": ("попис", "пописот"),
    "housing": ("домување", "станови"),
    "dwellings": ("станови", "стан"),
    "prices": ("цени", "цените"),
    "price": ("цена", "цената"),
    "inflation": ("инфлација", "инфлацијата"),
    "consumer": ("потрошувачки", "потрошувачка", "инфлација", "инфлацијата"),  # titles say "Consumer Price Index"
    "cost": ("трошоци", "живот"),
    "living": ("живот", "животот"),
    "energy": ("енергија", "енергетика"),
    "electricity": ("електрична", "струја"),
    "environment": ("животна", "околина"),
    "education": ("образование", "образованието"),
    "students": ("студенти", "ученици"),
    "health": ("здравство", "здравје"),
    "crime": ("криминал", "казнени", "сторители"),
    "traffic": ("сообраќај",),
    "transport": ("транспорт", "превоз"),
    "vehicles": ("возила", "автомобили"),
    "tourism": ("туризам", "туристи", "туристичка"),
    "tourists": ("туристи", "туристите"),
    "nights": ("ноќевања", "ноќевање"),
    "trade": ("трговија", "трговијата"),
    "exports": ("извоз", "извозот"),
    "imports": ("увоз", "увозот"),
    "gdp": ("бдп", "домашен"),
    "product": ("производ", "бдп"),  # titles say "Gross Domestic Product"
    "economy": ("економија", "стопанство"),
    "poverty": ("сиромаштија", "сиромаштијата"),
    "companies": ("претпријатија", "фирми"),
    "enterprises": ("претпријатија", "субјекти"),
    "agriculture": ("земјоделство", "земјоделството"),
    "industry": ("индустрија", "индустријата"),
    "construction": ("градежништво", "градежништвото"),
    "municipality": ("општина", "општини"),
    "municipalities": ("општини", "општините"),
    "region": ("регион", "региони"),
    "regions": ("региони", "регионите"),
    "pensions": ("пензии", "пензија"),
    "elections": ("избори",),
    "gender": ("пол", "родова"),
    "age": ("возраст", "возраста"),
    "expectancy": ("очекуван",),
    "life": ("живот", "животен"),
}


add_synonyms(
    SYNONYMS,
    {
        "average": ("просечна", "просечен", "просечно"),
        "births": ("живородени", "живородените"),
    },
)  # 0.7.1: everyday words found missing, with inflected forms
# Multi-word terms (find_data matches them as one phrase; SYNONYMS keeps single words for the table searches).
PHRASES: dict[str, tuple[str, ...]] = {
    "population": ("луѓе живеат",),
    "births": ("деца се раѓаат", "деца раѓаат"),
    "life expectancy": ("животен век", "очекуван животен век", "очекувано траење на животот"),
}


def register(mcp: FastMCP) -> None:
    from ... import pxweb, stats
    from .source import SRC

    stats.add(pxweb.PxConnector(SRC, CODE))


def map_builders():
    from . import mapping

    return {"MakStat": mapping.build_makstat}


async def start() -> None:
    pass


async def stop() -> None:
    pass  # uses the shared web client, closed by the eu package
