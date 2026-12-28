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

from ... import stats, table
from ...common import NotFound, UserError, cell, clip, fold, source_line
from ...stats import DataQuery, Dimension
from ...table import DataTable, in_period_range, normalize_period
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
    out.append(
        "# since/until compare by year when a period is of another kind than the bound (a month against a quarter)"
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


def period_code(text: str) -> str:
    """A column or row label as one period: 'Stichtag 31.12.2024' → '2024-12-31', 'Januar 2024' → '2024-01',
    '1. Quartal 2024' → '2024-Q1', '2024' → '2024'; '' when the text names no year."""
    s = BASE_YEAR.sub("", text)
    if m := re.search(r"\b(\d{2})\.(\d{2})\.((?:1[89]|20)\d\d)\b", s):
        return f"{m[3]}-{m[2]}-{m[1]}"
    if not (y := YEAR_RE.search(s)):
        return ""
    year, f = y.group(0), fold(s)
    for i, month in enumerate(MONTHS):
        if re.search(rf"\b{month}\b", f):
            return f"{year}-{i + 1:02d}"
    if m := re.search(r"([1-4])\.?\s*quartal", f):
        return f"{year}-Q{m[1]}"
    if m := re.search(r"([12])\.?\s*halbjahr", f):
        return f"{year}-S{m[1]}"
    return year


def unit_of(t: Table) -> tuple[str, str]:
    """(unit, scale) from the last `about:` line that ends in a parenthesis that looks like one:
    'Bevölkerungsstand (Anzahl)' → 'Anzahl'; '(Zensus 2022)' is not a unit."""
    for line in reversed(t.meta):
        unit, scale = table.parens_unit(line)
        if unit or scale:
            return unit, scale
    return "", ""


def frequency_from(periods: list[str]) -> str:
    """The frequency of a set of periods; day-dated ones (Stichtag 31.12.) are yearly when they share a month-day."""
    kinds = {table.frequency_of(p) for p in periods}
    if kinds != {"daily"}:
        return kinds.pop() if len(kinds) == 1 else ""
    if len({p[5:] for p in periods}) == 1:
        return "annual"
    return "monthly" if len({p[8:] for p in periods}) == 1 else ""


def geo_level_of(label: str, regions_present: bool) -> str:
    """Destatis geographies carry names, not codes: a Land is a region, Deutschland the national total."""
    key = fold(label)
    if key in LAENDER:
        return "region"
    if key in TOTALS:
        return "aggregate" if regions_present else "country"
    return "other"


async def destatis_data(q: DataQuery) -> DataTable:
    lay = await layout(q.dataset_id)
    t, tid = lay.t, lay.t.id
    if not t.rows:
        raise UserError(f"No values in table {tid}.")
    if q.last_n is not None and (q.since or q.until):
        raise UserError("Use either last_n or since/until, not both.")
    # filters: dimension → set of folded labels (None = all)
    want: dict[str, set[str]] = {}
    given: set[str] = set()  # dimensions the caller filtered, including '*' (all values)
    for name, vals in q.filters.items():
        dim = lay.pick(name)
        given.add(dim)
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
    time_dims = [lay.col_id] if lay.time_cols else [lay.label_id(i) for i in lay.time_labels]
    default_period = bool(time_dims) and q.last_n is None and not ranged and not any(d in given for d in time_dims)
    n_latest = max(1, q.last_n) if q.last_n else 1
    span = f"between {q.since or 'the start'} and {q.until or 'the end'}"
    if lay.time_cols:
        if ranged:
            cols = [
                j
                for j in cols
                if period_code(t.columns[j])
                and in_period_range(normalize_period(period_code(t.columns[j])), q.since, q.until)
            ]
            if not cols:
                raise UserError(f"No periods {span}.")
        if q.last_n or default_period:
            cols = cols[:n_latest]
    elif lay.time_labels:

        def key(r):
            return tuple(r[0][i] for i in lay.time_labels)

        keys = list(dict.fromkeys(map(key, rows)))
        if ranged:
            keys = [
                k
                for k in keys
                if period_code(" ".join(k))
                and in_period_range(normalize_period(period_code(" ".join(k))), q.since, q.until)
            ]
            if not keys:
                raise UserError(f"No periods {span}.")
        if q.last_n or default_period:
            keys = keys[-n_latest:]
        if q.last_n or ranged or default_period:
            keep = set(keys)
            rows = [r for r in rows if key(r) in keep]

    time_idx = set(lay.time_labels)
    label_dims = [lay.label_id(i) for i in range(lay.k) if i not in time_idx]
    geo_dims = [d for d in label_dims if lay.kind(d) == "geo"]
    geo_seen = {d: {r[0][int(d[5:]) - 1] for r in rows} for d in geo_dims}
    regions = {d: any(fold(v) in LAENDER for v in vs) for d, vs in geo_seen.items()}
    used: set[str] = set()
    out_rows = []
    for labels, values in rows:
        for j in cols:
            v = values[j] if j < len(values) else ""
            if v in ("", NOT_YET):
                continue
            codes, names = {}, {}
            for d in label_dims:
                lab = labels[int(d[5:]) - 1]
                codes[d] = lab
                names[d] = lab if d in geo_dims else table.total_label(lab, lab)
            if lay.time_cols:
                codes["period"] = period_code(t.columns[j]) or t.columns[j]
            else:
                codes["column"], names["column"] = t.columns[j], t.columns[j]
                if time_idx:
                    joined = " ".join(labels[i] for i in sorted(time_idx))
                    codes["period"] = period_code(joined) or joined
            if v in SYMBOLS:
                used.add(v)
                value, flag = (0.0, v) if v == "-" else (None, v)
            else:
                value, flag = table.plain_number(number(v))
            row = {"codes": codes, "labels": names, "value": value, "flag": flag}
            if geo_dims:
                row["levels"] = {d: geo_level_of(labels[int(d[5:]) - 1], regions[d]) for d in geo_dims}
            out_rows.append(row)
    if not out_rows:
        hint = clip(", ".join(dict.fromkeys(lab[0] for lab, _ in t.rows)), 300)
        raise UserError(
            ("No values match the filters." if want or q.last_n or ranged else "No values yet.") + f" Rows: {hint}"
        )
    all_dims = [
        *label_dims,
        *([] if lay.time_cols else ["column"]),
        *(["period"] if (lay.time_cols or time_idx) else []),
    ]
    fixed, varying = [], []
    for d in all_dims:
        if d != "period" and len({r["codes"][d] for r in out_rows}) == 1:
            fixed.append((d, out_rows[0]["codes"][d], out_rows[0]["labels"][d]))
        else:
            varying.append(d)
    limit = max(1, min(q.limit, 5000))
    out_rows, total = table.order_rows(out_rows, varying, limit, alpha=False)
    notes = [table.LATEST_NOTE] if default_period else []
    if total > len(out_rows) and not want:
        first = list(dict.fromkeys(lab[0] for lab, _ in t.rows))
        if len(first) > 1:
            notes.append("first-column labels: " + clip(", ".join(first), 300))
    if t.notes:
        notes.append("notes: " + clip(t.notes, 300))
    if ranged:
        notes.append("since/until compare by year when a period is of another kind than the bound")
    periods = [r["codes"]["period"] for r in out_rows if "period" in r["codes"]]
    unit, scale = unit_of(t)
    base = BASE_YEAR.search(" ".join([*t.meta, *t.columns]))
    if not unit and "column" in varying:
        unit = "varies by row; see the column dimension"
    stand = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", t.stand or "")
    return DataTable(
        office="Destatis",
        owner="Statistisches Bundesamt, Federal Statistical Office",
        dataset_id=tid,
        title=t.title,
        updated=f"{stand[3]}-{stand[2]}-{stand[1]}" if stand else t.stand,
        definition="; ".join(t.meta),
        unit=unit,
        scale=scale,
        price_basis=f"index base {base.group(0).replace(' ', '')}" if base else "",
        frequency=frequency_from(periods) if periods else "",
        fixed=fixed,
        dims=varying,
        rows=out_rows,
        total_rows=total,
        flag_legend={s: m.split("= ", 1)[-1] for s, m in SYMBOLS.items() if s in used},
        page_url=TABLE_PAGE.format(tid),
        licence=DESTATIS_LICENCE,
        notes=notes,
    )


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

    async def data(self, q: DataQuery) -> DataTable:
        return await destatis_data(q)


def register(mcp: FastMCP) -> None:
    stats.add(DestatisConnector())
