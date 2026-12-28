"""One set of tools for every statistics office: `stats_search`, `stats_describe`, `stats_codes`, `stats_data`.

Each office is a connector (Eurostat, CBS, Destatis, PxWeb); `add` puts it in `CONNECTORS` under its country
code and the tools dispatch on `country`. The tools are built by `register`, after every connector is added,
so the `country` parameter lists exactly the codes that exist.
"""

import logging
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from fastmcp import Context, FastMCP
from fastmcp.apps import UI_EXTENSION_ID, PrefabAppConfig
from fastmcp.tools import ToolResult

from .common import READ_ONLY, UserError, as_list, safe
from .table import citation, render

log = logging.getLogger("europa_mcp")


@dataclass
class DataQuery:
    country: str
    dataset_id: str
    filters: dict[str, list[str]]
    last_n: int | None = None
    since: str | None = None
    until: str | None = None
    limit: int = 500
    agency: str | None = None

    def canonical(self) -> str:
        """The query as one stable line: sorted dimensions and codes, then the period spec."""
        dims = ";".join(f"{d}={','.join(sorted(map(str, c)))}" for d, c in sorted(self.filters.items()))
        period = (
            f"last_n={self.last_n}" if self.last_n is not None else f"since={self.since or ''} until={self.until or ''}"
        )
        return f"{self.country}:{self.dataset_id}|{dims}|{period}"


@dataclass
class Dimension:
    id: str
    label: str
    codes: list[tuple[str, str]]  # (code, label)
    kind: Literal["time", "geo", "measure", "other"]
    total: str | None  # code of the total, if any
    required: bool = False  # the office refuses a query that leaves it out (PxWeb: no elimination, no total)
    eliminable: bool = False  # may be left out: the office then aggregates it itself (PxWeb `elimination`)


class Connector(Protocol):
    country: str
    office: str
    owner: str

    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str: ...
    async def describe(self, dataset_id: str, agency: str | None) -> str: ...
    async def codes(
        self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None
    ) -> str: ...
    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]: ...
    async def data(self, q: DataQuery) -> Any: ...  # a DataTable; raises UserError


CONNECTORS: dict[str, Connector] = {}


def add(c: Connector) -> None:
    CONNECTORS[c.country] = c


def get(country: str) -> Connector:
    key = str(country or "").strip().lower()
    if key not in CONNECTORS:
        raise UserError(f"Unknown country '{country}'. Valid: {', '.join(sorted(CONNECTORS))}.")
    return CONNECTORS[key]


def connector_for(country: str, agency: str | None) -> Connector:
    c = get(country)
    if agency and c.country != "eu":
        raise UserError("agency only applies to country 'eu'.")
    return c


def register(mcp: FastMCP) -> None:
    """Add the four tools; `country` is a Literal of every connector added so far."""
    codes_ = tuple(sorted(CONNECTORS))
    country_t = Literal[codes_]  # type: ignore[valid-type]
    offices = " · ".join(f"{c} {CONNECTORS[c].office}" for c in codes_)
    where = f"country: {offices}. agency: Eurostat only."

    async def stats_search(
        country: country_t, query: str, include_discontinued: bool = False, limit: int = 10, agency: str | None = None
    ) -> str:
        return await connector_for(country, agency).search(query, include_discontinued, limit, agency)

    async def stats_describe(country: country_t, dataset_id: str, agency: str | None = None) -> str:
        return await connector_for(country, agency).describe(dataset_id, agency)

    async def stats_codes(
        country: country_t,
        dataset_id: str,
        dimension: str,
        query: str | None = None,
        limit: int = 50,
        agency: str | None = None,
    ) -> str:
        return await connector_for(country, agency).codes(dataset_id, dimension, query, limit, agency)

    async def stats_data(
        country: country_t,
        dataset_id: str,
        filters: dict[str, list[str]] | None = None,
        last_n: int | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 500,
        agency: str | None = None,
        confirmation: str | None = None,
        view: Literal["auto", "table", "line", "bar"] = "auto",
        ctx: Context | None = None,
    ) -> ToolResult | str:
        from . import confirm  # lazy: confirm imports this module

        c = connector_for(country, agency)
        q = DataQuery(
            c.country,
            dataset_id,
            {d: as_list(v) for d, v in (filters or {}).items()},
            last_n,
            since,
            until,
            min(limit, 5000),
            agency,
        )
        choice, refused = await confirm.gate_query(ctx, confirmation, q)
        if refused:
            return refused
        t = await c.data(q)
        text = render(t, q, choice)
        try:
            apps = bool(ctx and ctx.client_supports_extension(UI_EXTENSION_ID))
        except (AttributeError, RuntimeError):  # no session (called outside a request)
            apps = False
        if not apps:
            return text
        from . import views  # lazy: the views need prefab, plain clients never do

        try:
            app = views.build_view(t, citation(t, q, choice), views.chart_kind(t, view), view, q.limit)
        except Exception:  # noqa: BLE001 - the text answer is never lost to a view
            log.exception("stats_data view failed")
            return text
        return ToolResult(content=text, structured_content=app)

    docs = {
        stats_search: "Find statistics tables of a country's office by topic; leave places and years out (they are "
        "codes picked with stats_codes).\ninclude_discontinued has no effect where an office has none.\n" + where,
        stats_describe: "Show a table's dimensions (value counts) and measures before querying it.\n"
        "Use the dimension ids with stats_codes and stats_data.\n" + where,
        stats_codes: "Look up the codes of a dimension by name (a region, sex, measure...); periods newest first.\n"
        "dimension: its id or name from describe; query: words of the label.\n" + where,
        stats_data: "Fetch values. filters = {dimension: [codes or labels]}; '*' = all; time defaults to the latest "
        "period (last_n=N for more, or since/until); omitted optional dimensions are totals.\n"
        "view: auto | table | line | bar (apps only; the chart is built from these rows).\n" + where,
    }
    for fn, doc in docs.items():
        fn.__doc__ = doc
        app = PrefabAppConfig() if fn is stats_data else None
        mcp.tool(name=fn.__name__, annotations=READ_ONLY, output_schema=None, app=app)(safe(fn))
