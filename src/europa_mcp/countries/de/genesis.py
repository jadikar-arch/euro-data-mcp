"""Destatis GENESIS tables via their keyless CSV downloads (linked from GovData's Destatis datasets).

The CSVs are laid out for print: title and meta lines, 1-3 header rows (first cell empty), data rows
(row labels, then values), then a `__________`/© footer with quoted footnotes. We turn that into
long rows (labels, column, value) so the model can filter and read them compactly.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from fastmcp import FastMCP

from ... import stats
from ...common import NotFound, UserError, cell, clip, compact_table, fold, source_line
from ...stats import DataQuery, Dimension
from ...table import in_period_range, normalize_period
from ...web import Memo, fetch

TABLE_PAGE = "https://www-genesis.destatis.de/genesis/online?operation=table&code={}"
DESTATIS_LICENCE = "Datenlizenz Deutschland – Namensnennung – 2.0 (dl-de/by-2-0), © Statistisches Bundesamt (Destatis)"
DOWNLOAD = "https://genesis.destatis.de/genesisWS/downloads/00/tables/{}_00.csv"
TABLES = Memo(ttl=6 * 3600)
ID_RE = re.compile(r"^\d{5}-\d{4}[A-Za-z]?$")
BASE_YEAR = re.compile(r"\b\d{4}\s*=\s*100\b")  # index base ('2020=100') is not a period
MONTHS = "januar februar marz april mai juni juli august september oktober november dezember".split()
TIME_RE = re.compile(r"\b(1[89]|20)\d\d\b|quartal|halbjahr|^(" + "|".join(MONTHS) + ")$")
YEAR_RE = re.compile(r"\b(?:1[89]|20)\d\d\b")
LAENDER = {
    fold(n)
    for n in (
        "Baden-Württemberg Bayern Berlin Brandenburg Bremen Hamburg Hessen Mecklenburg-Vorpommern Niedersachsen "
        "Nordrhein-Westfalen Rheinland-Pfalz Saarland Sachsen Sachsen-Anhalt Schleswig-Holstein Thüringen"
    ).split()
}
TOTALS = {"deutschland", "insgesamt"}
# Set by server.py (a circular import otherwise): (query, limit) -> Destatis rows of the find_data map, or None.
RANK: Callable[[str, int], Awaitable[list[dict[str, Any]] | None]] | None = None
NOT_YET = "..."
SYMBOLS = {"-": "- = nothing (0)", ".": ". = secret", "x": "x = not applicable", "/": "/ = too uncertain"}


@dataclass
class Table:
    id: str
    title: str
    meta: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)  # one name per value column
    rows: list[tuple[tuple[str, ...], list[str]]] = field(default_factory=list)  # (labels, values)
    notes: str = ""
    stand: str = ""


def parse(table_id: str, text: str) -> Table:
    lines = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=";")]
    lines = [r[: max((i + 1 for i, c in enumerate(r) if c), default=0)] for r in lines]  # trim trailing ;;;
    t = Table(table_id, lines[1][0] if len(lines) > 1 and lines[1] else table_id)
    headers: list[list[str]] = []
    notes: list[str] = []
    prev: tuple[str, ...] = ()
    done = False
    for r in lines[2:]:
        if not r:
            continue
        first = r[0]
        if first.startswith("__") or first.startswith("©"):
            done = True
        elif first.startswith("Stand:"):
            t.stand = first.removeprefix("Stand:").split("/")[0].strip()
        elif done or (len(r) == 1 and t.rows):
            notes.append(first)
        elif len(r) == 1 and not t.meta and (t.title[-1:] in ":,-/" or first[:1].islower() or first[:1] == "("):
            t.title += first if t.title.endswith("/") else f" {first}"  # long titles wrap onto the next lines
        elif len(r) == 1:
            t.meta.append(first)
        elif not first and not t.rows:
            headers.append(r)
        else:
            k = label_count(headers)
            labels = tuple(c or (prev[i] if i < len(prev) else "") for i, c in enumerate(r[:k]))  # fill down
            prev = labels
            t.rows.append((labels, r[k:]))
    k = label_count(headers)
    width = max((len(v) for _, v in t.rows), default=0)
    for j in range(width):
        parts = [h[k + j] for h in headers if len(h) > k + j and h[k + j]]
        t.columns.append(" ".join(dict.fromkeys(parts)) or f"col{j + 1}")
    t.notes = " ".join(" ".join(notes).split())
    return t


def label_count(headers: list[list[str]]) -> int:
    """Row-label columns = the empty cells that lead every header row (at least one)."""
    lead = [next((i for i, c in enumerate(h) if c), len(h)) for h in headers]
    return max(1, min(lead, default=1))


async def load(table_id: str) -> Table:
    async def get():
        try:
            resp = await fetch(DOWNLOAD.format(table_id))
        except NotFound:
            raise UserError(
                f"Unknown Destatis table '{table_id}'. Find tables with stats_search('de', query) or find_data."
            ) from None
        body = resp.content
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            text = body.decode("latin-1")
        if not text.startswith("Tabelle"):
            raise UserError(f"Destatis returned no table for '{table_id}'.")
        return parse(table_id, text)

    return await TABLES.get(table_id, get)


def is_time(values: list[str]) -> bool:
    vals = [BASE_YEAR.sub("", fold(v)) for v in values if v]
    return bool(vals) and sum(bool(TIME_RE.search(v)) for v in vals) >= 0.8 * len(vals)


def number(v: str) -> str:
    """German decimals: '120,3' → '120.3', '+2,3' → '+2.3'; symbols and integers unchanged."""
    return v.replace(".", "").replace(",", ".") if re.fullmatch(r"[+-]?[\d.]*\d,\d+", v) else v


def table_id_of(raw: str) -> str:
    tid = (raw or "").strip().removesuffix("_00")
    if not ID_RE.match(tid):
        raise UserError(f"'{raw}' is not a GENESIS table id like '12411-0001'.")
    return tid


@dataclass
class Layout:
    """A table seen as dimensions: one per row-label column, plus the column headers (period or column)."""

    t: Table
    time_cols: bool
    time_labels: list[int]
    live: list[int]  # value columns with data, in file order

    @property
    def k(self) -> int:
        return len(self.t.rows[0][0])

    @property
    def col_id(self) -> str:
        return "period" if self.time_cols else "column"

    def label_id(self, i: int) -> str:
        return f"label{i + 1}"

    def ids(self) -> list[str]:
        return [self.label_id(i) for i in range(self.k)] + [self.col_id]

    def values(self, dim: str) -> list[str]:
        """Distinct values of a dimension in file order (columns without data left out)."""
        if dim == self.col_id:
            return list(dict.fromkeys(self.t.columns[j] for j in self.live))
        i = int(dim.removeprefix("label")) - 1
        return list(dict.fromkeys(lab[i] for lab, vals in self.t.rows if any(v not in ("", NOT_YET) for v in vals)))

    def pick(self, name: str) -> str:
        key = fold(name).strip()
        if key in self.ids():
            return key
        raise UserError(f"Unknown dimension '{name}'. Valid: {', '.join(self.ids())}")

    def kind(self, dim: str) -> Literal["time", "geo", "measure", "other"]:
        if dim == self.col_id:
            return "time" if self.time_cols else "other"
        if int(dim.removeprefix("label")) - 1 in self.time_labels:
            return "time"
        return "geo" if any(fold(v) in LAENDER for v in self.values(dim)) else "other"

    def total(self, dim: str) -> str | None:
        return next((v for v in self.values(dim) if fold(v) in TOTALS), None)


async def layout(table_id: str) -> Layout:
    tid = table_id_of(table_id)
    t = await load(tid)
    if not t.rows:
        return Layout(t, False, [], [])
    k = len(t.rows[0][0])
    time_cols = is_time(t.columns)
    time_labels = [] if time_cols else [i for i in range(k) if is_time([lab[i] for lab, _ in t.rows])]
    live = [j for j in range(len(t.columns)) if any(j < len(v) and v[j] not in ("", NOT_YET) for _, v in t.rows)]
    return Layout(t, time_cols, time_labels, live)


def year_of(text: str) -> str:
    m = YEAR_RE.search(BASE_YEAR.sub("", text))
    return m.group(0) if m else ""


async def destatis_search(query: str, limit: int) -> str:
    """Destatis tables by topic, ranked like find_data over the Destatis rows of its map."""
    if RANK is None:
        raise UserError("Destatis search is not available yet; try find_data.")
    limit = max(1, min(limit, 50))
    rows = await RANK(query, 50)
    if rows is None:
        return f"The Destatis table list is still being built; try again in a few minutes, or use find_data('{query}')."
    if not rows:
        return f"No tables match '{query}'. Try other words (German terms work best), or find_data."
    lines = ["id|title|period|updated"]
    lines += ["|".join(cell(r.get(k) or "") for k in ("id", "title", "period", "updated")) for r in rows[:limit]]
    if len(rows) > limit:
        lines.append(f"# {limit} of {len(rows)} matches; refine the query for others")
    return "\n".join(lines)


def head_lines(t: Table, tid: str) -> list[str]:
    out = [f"{tid}: {t.title}"]
    if t.meta:
        out.append("about: " + "; ".join(t.meta))
    if t.stand:
        out.append(f"as of: {t.stand}")
    return out


async def destatis_describe(dataset_id: str) -> str:
    lay = await layout(dataset_id)
    t = lay.t
    out = head_lines(t, t.id)
    if not t.rows:
        return "\n".join([*out, "No values in this table."])
    out.append("dimensions (id|kind|values):")
    for d in lay.ids():
        vals = lay.values(d)
        shown = vals[::-1] if d == lay.col_id and lay.time_cols else vals
        out.append(f"{d}|{lay.kind(d)}|{len(vals)} (e.g. {clip(', '.join(shown[:4]), 120)})")
    out.append(
        f"# label1…label{lay.k} = the table's row-label columns in file order; period/column = the column headers"
    )
    out.append(
        f"# stats_codes('de', '{t.id}', <id>) lists values; stats_data filters take them as given (case-insensitive)"
    )
    out.append(source_line(TABLE_PAGE.format(t.id), DESTATIS_LICENCE))
    return "\n".join(out)


async def destatis_codes(dataset_id: str, dimension: str, query: str | None, limit: int) -> str:
    lay = await layout(dataset_id)
    if not lay.t.rows:
        return "No values in this table."
    dim = lay.pick(dimension)
    vals = lay.values(dim)
    if dim == lay.col_id and lay.time_cols:
        vals = vals[::-1]  # newest first
    words = fold(query or "").split()
    vals = [v for v in vals if all(w in fold(v) for w in words)]
    if not vals:
        return f"No codes match '{query}' in {dim}."
    limit = max(1, min(limit, 500))
    lines = ["code (= label)", *(cell(v) for v in vals[:limit])]
    if len(vals) > limit:
        lines.append(f"# {limit} of {len(vals)}; add/narrow query")
    return "\n".join(lines)


async def destatis_dimensions(dataset_id: str) -> tuple[str, list[Dimension]]:
    lay = await layout(dataset_id)
    if not lay.t.rows:
        return lay.t.title, []
    return lay.t.title, [Dimension(d, d, [(v, v) for v in lay.values(d)], lay.kind(d), lay.total(d)) for d in lay.ids()]


async def destatis_data(q: DataQuery) -> str:
    lay = await layout(q.dataset_id)
    t, tid = lay.t, lay.t.id
    if not t.rows:
        return f"{tid}: {t.title}\nNo values in this table."
    if q.last_n is not None and (q.since or q.until):
        raise UserError("Use either last_n or since/until, not both.")
    # filters: dimension → set of folded labels (None = all)
    want: dict[str, set[str]] = {}
    for name, vals in q.filters.items():
        dim = lay.pick(name)
        if "*" in vals:
            continue
        known = {fold(v): v for v in lay.values(dim)}
        chosen: set[str] = set()
        for v in vals:
            key = fold(str(v)).strip()
            if key not in known and dim == lay.col_id and lay.time_cols:  # a normalised period: '2024'
                hits = [k for k, orig in known.items() if normalize_period(year_of(orig)) == normalize_period(str(v))]
                key = hits[0] if len(hits) == 1 else key
            if key not in known:
                raise UserError(f'Unknown value \'{v}\' for {dim}. Use stats_codes("de", "{tid}", "{dim}").')
            chosen.add(key)
        want[dim] = chosen

    def keep_label(labels: tuple[str, ...]) -> bool:
        return all(fold(labels[i]) in want[d] for d in want if d != lay.col_id for i in [int(d[5:]) - 1])

    rows = [
        r for r in t.rows if any(v not in ("", NOT_YET) for v in r[1]) and keep_label(r[0])
    ]  # e.g. future months are left out
    cols = lay.live[::-1] if lay.time_cols else lay.live  # newest first
    if lay.col_id in want:
        cols = [j for j in cols if fold(t.columns[j]) in want[lay.col_id]]
    ranged = bool(q.since or q.until)
    if ranged and not (lay.time_cols or lay.time_labels):
        raise UserError("This table has no time dimension; since/until do not apply.")
    span = f"between {q.since or 'the start'} and {q.until or 'the end'}"
    if lay.time_cols:
        if ranged:
            cols = [
                j
                for j in cols
                if year_of(t.columns[j]) and in_period_range(normalize_period(year_of(t.columns[j])), q.since, q.until)
            ]
            if not cols:
                raise UserError(f"No periods {span}.")
        if q.last_n:
            cols = cols[: max(1, q.last_n)]
    elif lay.time_labels:

        def key(r):
            return tuple(r[0][i] for i in lay.time_labels)

        keys = list(dict.fromkeys(map(key, rows)))
        if ranged:
            keys = [k for k in keys if year_of(" ".join(k)) and in_period_range(year_of(" ".join(k)), q.since, q.until)]
            if not keys:
                raise UserError(f"No periods {span}.")
        if q.last_n:
            keys = keys[-max(1, q.last_n) :]
        if q.last_n or ranged:
            keep = set(keys)
            rows = [r for r in rows if key(r) in keep]
        rank = {k: i for i, k in enumerate(dict.fromkeys(map(key, rows)))}
        rows = sorted(rows, key=lambda r: -rank[key(r)])  # newest first, stable

    out_rows, pending, used = [], 0, set()
    for labels, values in rows:
        for j in cols:
            v = values[j] if j < len(values) else ""
            if v in ("", NOT_YET):
                continue
            if len(out_rows) >= max(1, min(q.limit, 500)):
                pending += 1
                continue
            used.update(c for c in SYMBOLS if v == c)
            out_rows.append([*labels, t.columns[j], number(v)])

    out = head_lines(t, tid)
    if not out_rows:
        out.append("No values match the filters." if want or q.last_n or ranged else "No values yet.")
        out.append("# rows: " + clip(", ".join(dict.fromkeys(lab[0] for lab, _ in t.rows)), 300))
        return "\n".join(out)
    out += compact_table([*lay.ids(), "value"], out_rows)
    if pending:
        first = list(dict.fromkeys(lab[0] for lab, _ in t.rows))
        out.append(f"# truncated: {len(out_rows)} of {len(out_rows) + pending} values; add filters or last_n=")
        if not want and len(first) > 1:
            out.append("# first-column labels: " + clip(", ".join(first), 300))
    if used:
        out.append("# symbols: " + "; ".join(SYMBOLS[s] for s in sorted(used)))
    if t.notes:
        out.append("notes: " + clip(t.notes, 300))
    out.append(source_line(TABLE_PAGE.format(tid), DESTATIS_LICENCE))
    return "\n".join(out)


class DestatisConnector:
    """Destatis GENESIS tables behind the shared `stats_*` tools (country "de")."""

    country = "de"
    office = "Destatis (Federal Statistical Office)"
    owner = "Statistisches Bundesamt (Destatis)"

    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str:
        return await destatis_search(query, limit)

    async def describe(self, dataset_id: str, agency: str | None) -> str:
        return await destatis_describe(dataset_id)

    async def codes(self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str:
        return await destatis_codes(dataset_id, dimension, query, limit)

    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]:
        return await destatis_dimensions(dataset_id)

    async def data(self, q: DataQuery) -> str:  # a DataTable from Task 7 on
        return await destatis_data(q)


def register(mcp: FastMCP) -> None:
    stats.add(DestatisConnector())
