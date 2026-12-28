"""<SOURCE> (<API base URL>): a statistics connector behind the shared `stats_*` tools.

A new country adds NO model tools: the 23-tool list is fixed. The office is exposed through
`stats_search|describe|codes|data(country="<cc>", …)`, so this module defines a `Connector` and registers it with
`stats.add` (see `countries/nl/cbs.py`, the reference). Data answers go through `table.render`, which adds the
source line, the dataset-choice line and the citation block.

A non-statistics data tool (a parliament, a portal's records) is the exception and needs its own tool; it must
call `confirm.gate(ctx, confirmation, confirm.tool_scope("<tool>", dataset_id))` before it fetches and return the
refusal if there is one, and its answer must carry `table.citation_for(...)`.
"""

from __future__ import annotations

from fastmcp import FastMCP

from ... import stats
from ...common import UserError, cell, compact_table, fold
from ...stats import DataQuery, Dimension
from ...table import DataTable
from ...web import Memo, fetch_json

BASE = "<https://api.example/…>"
CATALOG = Memo(ttl=12 * 3600)


async def catalog() -> list[dict[str, str]]:
    """All tables as {'id', 'title', 'period', 'updated'}; cached."""

    async def load():
        data = await fetch_json(f"{BASE}/<catalogue endpoint>")
        return [{"id": r["<id>"], "title": r["<title>"], "period": "", "updated": ""} for r in data]

    return await CATALOG.get("all", load)


class SourceConnector:
    country = "<cc>"  # the ISO 3166-1 alpha-2 code; the `country` argument of the stats_* tools
    office = "<Statistics office>"
    owner = "<owner of the data, for the licence line>"

    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str:
        words = fold(query).split()
        hits = [r for r in await catalog() if all(w in fold(r["title"]) for w in words)]
        if not hits:
            return f"No tables match '{query}'."
        lines = ["id|title|period|updated"] + [
            "|".join(cell(r[k]) for k in ("id", "title", "period", "updated")) for r in hits[:limit]
        ]
        if len(hits) > limit:
            lines.append(f"# {limit} of {len(hits)} matches; refine the query")
        return "\n".join(lines)

    async def describe(self, dataset_id: str, agency: str | None) -> str:
        title, dims = await self.dimensions(dataset_id, agency)
        return "\n".join(
            [
                title,
                *compact_table(["dimension", "label", "values"], [[d.id, d.label, str(len(d.codes))] for d in dims]),
            ]
        )

    async def codes(self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str:
        _, dims = await self.dimensions(dataset_id, agency)
        d = next((x for x in dims if fold(dimension) in (fold(x.id), fold(x.label))), None)
        if d is None:
            raise UserError(f"Unknown dimension '{dimension}'. Valid: {', '.join(x.id for x in dims)}")
        hits = [(c, label) for c, label in d.codes if not query or fold(query) in fold(f"{c} {label}")]
        return "\n".join(compact_table(["code", "label"], [[c, label] for c, label in hits[:limit]]))

    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]:
        """The title and every dimension with its codes. kind: "time" (give it the period codes: round 2 offers
        only real periods), "geo", "measure" or "other"; `total` is the code of the total, if there is one."""
        meta = await fetch_json(f"{BASE}/<metadata endpoint>/{dataset_id}")
        dims = [Dimension("<dim id>", "<label>", [("<code>", "<label>")], "other", None)]
        return meta["<title>"], dims

    async def data(self, q: DataQuery) -> DataTable:
        """Values as a DataTable (one observation per row); `table.render` formats it. Resolve q.last_n /
        since / until against the real period codes, and with none given return the latest period only."""
        if not q.filters:
            raise UserError("Add filters; see stats_describe for dimensions and codes.")
        raw = await fetch_json(f"{BASE}/<data endpoint>/{q.dataset_id}", {"<param>": "<value>"})
        rows = [
            {
                "codes": {"<dim>": str(r["<dim>"]), "period": str(r["<period>"])},
                "labels": {},
                "value": r["value"],
                "flag": "",
            }
            for r in raw
        ][: q.limit]
        return DataTable(
            office=self.office,
            owner=self.owner,
            dataset_id=q.dataset_id,
            title="<title>",
            dims=["<dim>", "period"],  # varying dimensions in column order; time is "period", last
            rows=rows,
            total_rows=len(raw),
            licence="<licence line>",
            page_url="<the office's page for this table>",
        )


def register(mcp: FastMCP) -> None:
    stats.add(SourceConnector())  # no mcp.tool(...) here: the stats_* tools are shared
