"""Eurostat and the DG EMPL / GROW / TAXUD dissemination APIs (same SDMX 2.1 + JSON-stat API)."""

from __future__ import annotations

import csv
import io
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote as urlquote
from urllib.parse import urlsplit

from fastmcp import FastMCP

from ... import stats, table
from ...common import (
    EC_LICENCE,
    NotFound,
    UserError,
    as_list,
    cell,
    clip,
    fmt_value,
    fold,
)
from ...stats import DataQuery, Dimension
from ...table import DataTable, normalize_period
from ...web import Memo, fetch, fetch_json

AGENCIES: dict[str, tuple[str, str]] = {
    "eurostat": ("https://ec.europa.eu/eurostat/api/dissemination", "ESTAT"),
    "empl": ("https://webgate.ec.europa.eu/empl/redisstat/api/dissemination", "EMPL"),
    "grow": ("https://webgate.ec.europa.eu/grow/redisstat/api/dissemination", "GROW"),
    "taxud": ("https://webgate.ec.europa.eu/taxation_customs/redisstat/api/dissemination", "TAXUD"),
}
ALIASES = {"estat": "eurostat", "dg empl": "empl", "dg grow": "grow", "dg taxud": "taxud", "taxation_customs": "taxud"}
MAX_CELLS = 20_000  # reject data queries estimated above this
INLINE_CODES = 8  # describe shows all codes when a dimension has at most this many

S = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}"
C = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common}"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"

CATALOGS = Memo(ttl=12 * 3600)
STRUCTURES = Memo(ttl=6 * 3600)


def browser_url(key: str, dataset_id: str) -> str:
    """The agency's data browser page for a dataset (human-readable source link)."""
    base = AGENCIES[key][0].removesuffix("/api/dissemination")
    if key == "eurostat":  # Eurostat's browser uses lowercase codes; the DG browsers keep them as listed
        return f"{base}/databrowser/view/{dataset_id.lower()}/default/table?lang=en"
    return f"{base}/databrowser/view/{dataset_id}/default/table"


def resolve_agency(name: str | None) -> tuple[str, str, str]:
    key = fold((name or "eurostat").strip())
    key = ALIASES.get(key, key)
    if key not in AGENCIES:
        raise UserError(f"Unknown agency '{name}'. Valid: {', '.join(AGENCIES)}")
    return key, *AGENCIES[key]


# ---- catalogue ----------------------------------------------------------------


def _name(el: ET.Element) -> str:
    names = {n.get(LANG): (n.text or "").strip() for n in el.findall(C + "Name")}
    return names.get("en") or next(iter(names.values()), "")


def _annotations(el: ET.Element) -> dict[str, str]:
    out = {}
    for a in el.iter(C + "Annotation"):
        t = a.findtext(C + "AnnotationType") or ""
        out[t] = a.findtext(C + "AnnotationTitle") or a.findtext(C + "AnnotationText") or ""
    return out


def iso_date(s: str) -> str:
    """'01.10.2026' → '2026-10-01'."""
    parts = s.strip()[:10].split(".")
    return "-".join(reversed(parts)) if len(parts) == 3 else s.strip()[:10]


def parse_toc(text: str) -> list[dict[str, str]]:
    """Eurostat table of contents (TSV, one row per folder/dataset; datasets repeat)."""
    rows, seen = [], set()
    reader = csv.reader(io.StringIO(text), delimiter="\t")
    next(reader, None)
    for r in reader:
        if len(r) < 7 or r[2].strip() not in ("dataset", "table") or r[1] in seen:
            continue
        seen.add(r[1])
        start, end = r[5].strip(), r[6].strip()
        rows.append(
            {
                "id": r[1].strip(),
                "title": r[0].strip(),
                "period": f"{start}–{end}" if start else "",
                "updated": iso_date(r[3]),
            }
        )
    return rows


def _root(xml: bytes, host: str) -> ET.Element:
    """Parse SDMX XML; an HTML/empty error page becomes a plain upstream error."""
    try:
        return ET.fromstring(xml)
    except ET.ParseError:
        raise UserError(f"{host} returned an unreadable response; try again later.") from None


def parse_dataflows(xml: bytes, host: str = "the server") -> list[dict[str, str]]:
    root = _root(xml, host)
    rows = []
    for df in root.iter(S + "Dataflow"):
        ann = _annotations(df)
        old, new = ann.get("OBS_PERIOD_OVERALL_OLDEST", ""), ann.get("OBS_PERIOD_OVERALL_LATEST", "")
        rows.append(
            {
                "id": df.get("id") or "",
                "title": _name(df),
                "period": f"{old}–{new}" if old else "",
                "updated": ann.get("UPDATE_DATA", "")[:10],
            }
        )
    return rows


async def catalog(key: str) -> list[dict[str, str]]:
    base, ag = AGENCIES[key]

    async def load():
        if key == "eurostat":
            resp = await fetch(f"{base}/catalogue/toc/txt", {"lang": "en"})
            return parse_toc(resp.text)
        resp = await fetch(f"{base}/sdmx/2.1/dataflow/{ag}/all/latest")
        return parse_dataflows(resp.content, urlsplit(base).netloc)

    return await CATALOGS.get(key, load)


def rank(rows: list[dict[str, str]], query: str) -> list[dict[str, str]]:
    """All-words match on id+title first (shortest titles first), else most words matched."""
    words = fold(query).split()
    if not words:
        return rows
    q = fold(query).strip()
    scored = []
    for r in rows:
        hay = fold(r["id"] + " " + r["title"])
        n = sum(w in hay for w in words)
        if n:
            scored.append((fold(r["id"]) != q, -n, len(r["title"]), r))
    best = max((-s[1] for s in scored), default=0)
    if best == len(words):
        scored = [s for s in scored if -s[1] == best]
    scored.sort(key=lambda s: s[:3])
    return [s[3] for s in scored]


# ---- structure ----------------------------------------------------------------


MAP_SOURCES = {"eurostat": "Eurostat", "empl": "DG EMPL", "grow": "DG GROW", "taxud": "DG TAXUD"}


async def map_search(key: str, query: str) -> list[dict[str, str]]:
    """The same ranking as find_data (headline datasets, breakdowns, synonyms), for one agency."""
    from ... import server  # the map is owned by the server, which imports this package

    smap = server.get_map()
    await smap.ensure()
    return [
        {k: r[k] or "" for k in ("id", "title", "period", "updated")} for r in smap.search(query, [MAP_SOURCES[key]])
    ]


@dataclass
class Dim:
    id: str
    title: str
    codes: dict[str, str] = field(default_factory=dict)  # code → label, in API order


@dataclass
class Structure:
    agency: str
    id: str
    title: str
    dims: list[Dim]
    time_id: str | None
    obs_count: int | None
    oldest: str
    latest: str
    updated: str
    metadata_url: str = ""  # the dataset's ESMS page, when the structure lists one

    def dim(self, name: str) -> Dim:
        for d in self.dims:
            if d.id.lower() == name.strip().lower() or fold(d.title) == fold(name):
                return d
        valid = ", ".join(d.id for d in self.dims)
        raise UserError(f"Unknown dimension '{name}'. Valid: {valid}")


def parse_structure(xml: bytes, agency_key: str, host: str = "the server") -> Structure:
    root = _root(xml, host)
    flow = next(root.iter(S + "Dataflow"), None)
    if flow is None:
        raise UserError("No dataflow in structure response.")
    ann = _annotations(flow)
    concepts = {c.get("id"): _name(c) for c in root.iter(S + "Concept")}
    lists = {cl.get("id"): {c.get("id"): _name(c) for c in cl.findall(S + "Code")} for cl in root.iter(S + "Codelist")}
    dims = []
    for d in sorted(root.iter(S + "Dimension"), key=lambda d: int(d.get("position") or 0)):
        ref = d.find(f"{S}LocalRepresentation/{S}Enumeration/Ref")
        cid = d.find(f"{S}ConceptIdentity/Ref")
        dims.append(
            Dim(
                id=d.get("id") or "",
                title=concepts.get(cid.get("id") if cid is not None else None) or d.get("id") or "",
                codes=lists.get(ref.get("id") if ref is not None else None, {}),
            )
        )
    time = next(root.iter(S + "TimeDimension"), None)
    obs = ann.get("OBS_COUNT", "")
    esms = ""
    for a in flow.iter(C + "Annotation"):
        for text in (
            a.findtext(C + "AnnotationURL"),
            a.findtext(C + "AnnotationTitle"),
            a.findtext(C + "AnnotationText"),
        ):
            if text and text.strip().endswith("_esms.htm"):
                esms = text.strip()
    return Structure(
        agency=agency_key,
        id=flow.get("id") or "",
        title=_name(flow),
        dims=dims,
        time_id=time.get("id") if time is not None else None,
        obs_count=int(obs) if obs.isdigit() else None,
        oldest=ann.get("OBS_PERIOD_OVERALL_OLDEST", ""),
        latest=ann.get("OBS_PERIOD_OVERALL_LATEST", ""),
        updated=(ann.get("UPDATE_DATA") or "")[:10],
        metadata_url=esms,
    )


async def structure(dataset_id: str, agency_name: str | None) -> Structure:
    key, base, ag = resolve_agency(agency_name)
    ds = (dataset_id or "").strip().upper()
    if not ds:
        raise UserError('dataset_id is required. Use stats_search("eu", query) to find one.')

    async def load():
        try:
            resp = await fetch(
                f"{base}/sdmx/2.1/dataflow/{ag}/{urlquote(ds, safe='')}/latest",
                {"references": "descendants", "detail": "referencepartial"},
            )
        except NotFound:
            raise UserError(
                f"Unknown dataset '{dataset_id}' at {key}. Use stats_search('eu', query, agency)."
            ) from None
        return parse_structure(resp.content, key, urlsplit(base).netloc)

    return await STRUCTURES.get((key, ds), load)


# ---- data -----------------------------------------------------------------------


def jsonstat_rows(js: dict[str, Any]) -> tuple[list[str], list[list[str]], list[str]]:
    """Decode sparse JSON-stat 2.0 into (dim labels, rows of code labels, values+flags)."""
    ids, sizes = js.get("id") or [], js.get("size") or []
    dims = js.get("dimension") or {}
    labels_by_pos: list[list[str]] = []
    for d in ids:
        cat = dims[d]["category"]
        index = cat.get("index") or {}
        order = sorted(index, key=index.get) if isinstance(index, dict) else list(index)
        labels = cat.get("label") or {}
        labels_by_pos.append([labels.get(c, c) for c in order])
    strides = [math.prod(sizes[i + 1 :]) for i in range(len(sizes))]
    values, status = js.get("value") or {}, js.get("status") or {}
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values) if v is not None}
    rows = []
    for k in sorted(values, key=int):
        i = int(k)
        coords = [labels_by_pos[p][(i // strides[p]) % sizes[p]] for p in range(len(ids))]
        flag = status.get(k, "") if isinstance(status, dict) else ""
        rows.append(coords + [fmt_value(values[k]), flag])
    return [dims[d].get("label") or d for d in ids], rows, ids


def jsonstat_obs(
    js: dict[str, Any],
) -> tuple[list[str], dict[str, str], list[list[tuple[str, str]]], list[tuple[Any, str]]]:
    """Decode sparse JSON-stat 2.0 into (dimension ids, id → label, per row [(code, label)] in id order,
    [(value or None, flag)]). A cell with a status but no value (confidential, not available) is kept."""
    ids, sizes = js.get("id") or [], js.get("size") or []
    dims = js.get("dimension") or {}
    pos: list[list[tuple[str, str]]] = []
    for d in ids:
        cat = dims[d]["category"]
        index = cat.get("index") or {}
        order = sorted(index, key=index.get) if isinstance(index, dict) else list(index)
        labels = cat.get("label") or {}
        pos.append([(c, labels.get(c, c)) for c in order])
    strides = [math.prod(sizes[i + 1 :]) for i in range(len(sizes))]
    values, status = js.get("value") or {}, js.get("status") or {}
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values) if v is not None}
    if not isinstance(status, dict):
        status = {}
    cells, obs = [], []
    for k in sorted(set(values) | set(status), key=int):
        i = int(k)
        cells.append([pos[p][(i // strides[p]) % sizes[p]] for p in range(len(ids))])
        obs.append((values.get(k), status.get(k, "")))
    return ids, {d: dims[d].get("label") or d for d in ids}, cells, obs


# ---- time periods -------------------------------------------------------------------

PERIOD = re.compile(r"(\d{4})(?:-(?:Q([1-4])|S([12])|W(0[1-9]|[1-4]\d|5[0-3])|(0[1-9]|1[0-2])(?:-(\d{2}))?))?")
PERIOD_FORMATS = "2024, 2024-Q1, 2024-03, 2024-S1, 2024-W05 or 2024-03-15"


def period_months(p: str, name: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """(year, month) where a Eurostat period starts and ends; UserError on a malformed one."""
    m = PERIOD.fullmatch(p.strip().upper())
    if not m:
        raise UserError(f"{name}='{p}' is not a valid period. Use {PERIOD_FORMATS}.")
    year, q, s, w, month, _ = m.groups()
    if q:
        first, last = 3 * int(q) - 2, 3 * int(q)
    elif s:
        first, last = 6 * int(s) - 5, 6 * int(s)
    elif w:
        first = last = min(12, 1 + (int(w) - 1) * 12 // 52)
    elif month:
        first = last = int(month)
    else:
        first, last = 1, 12
    return (int(year), first), (int(year), last)


def check_time(last_n: int | None, since: str | None, until: str | None, limit: int) -> None:
    """Validate the time and size arguments locally, before any request upstream."""
    if limit <= 0:
        raise UserError(f"limit must be at least 1 (got {limit}).")
    if last_n is not None and int(last_n) <= 0:
        raise UserError(f"last_n must be at least 1 (got {last_n}).")
    if last_n and (since or until):
        raise UserError("Use last_n or since/until, not both.")
    start = period_months(since, "since")[0] if since else None
    end = period_months(until, "until")[1] if until else None
    if start and end and start > end:
        raise UserError(f"since ({since}) is after until ({until}).")


# ---- tools ------------------------------------------------------------------------


async def run_search(query: str, agency: str | None, limit: int) -> str:
    """Datasets by topic, ranked like find_data; agency: eurostat (default) | empl | grow | taxud."""
    key, *_ = resolve_agency(agency)
    limit = max(1, min(limit, 50))
    hits = await map_search(key, query) if query.strip() else []
    if not hits:  # empty query (list all), map not built yet, or nothing in the map matched
        hits = rank(await catalog(key), query)
    if not hits:
        return f"No {key} datasets match '{query}'. Try broader English keywords."
    lines = ["id|title|period|updated"]
    lines += ["|".join(cell(r[k]) for k in ("id", "title", "period", "updated")) for r in hits[:limit]]
    if len(hits) > limit:
        lines.append(f"# {limit} of {len(hits)} matches; refine the query for others")
    return "\n".join(lines)


async def run_describe(dataset_id: str, agency: str | None) -> str:
    """A dataset's dimensions and codes; small code lists in full, others via stats_codes."""
    st = await structure(dataset_id, agency)
    out = [f"{st.id}: {st.title} ({st.agency})"]
    meta = []
    if st.oldest:
        meta.append(f"period: {st.oldest}–{st.latest}")
    if st.updated:
        meta.append(f"updated: {st.updated}")
    if st.obs_count:
        meta.append(f"observations: {st.obs_count}")
    if meta:
        out.append("; ".join(meta))
    out.append("dimensions (id|title|codes|values):")
    for d in st.dims:
        items = list(d.codes.items())
        labels = [clip(t, 60) for _, t in items[:INLINE_CODES]]
        if len(set(labels)) < len(labels):  # clipping made two labels look the same: show them whole
            labels = [t if labels.count(s) > 1 else s for s, (_, t) in zip(labels, items, strict=False)]
        shown = ", ".join(f"{c}={t}" for (c, _), t in zip(items, labels, strict=False))
        if len(items) > INLINE_CODES:
            shown = ", ".join(c for c, _ in items[:INLINE_CODES]) + ", … (stats_codes)"
        out.append(f"{d.id}|{cell(d.title)}|{len(items)}|{cell(shown)}")
    if st.time_id:
        out.append("time: filter with since/until/last_n (e.g. last_n=5; periods like 2024, 2024-Q1, 2024-03)")
    return "\n".join(out)


async def run_codes(dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str:
    """Codes of a dataset dimension by label, e.g. geo 'Netherlands' → NL."""
    st = await structure(dataset_id, agency)
    d = st.dim(dimension)
    items = list(d.codes.items())
    if query:
        words = fold(query).split()
        q = fold(query).strip()
        items = [(c, t) for c, t in items if all(w in fold(t) or w in fold(c) for w in words)]
        items.sort(key=lambda i: (fold(i[0]) != q and fold(i[1]) != q, not fold(i[1]).startswith(q)))
    if not items:
        return f"No codes match '{query}' in {d.id}."
    limit = max(1, min(limit, 500))
    lines = ["code|label"] + [f"{cell(c)}|{cell(t)}" for c, t in items[:limit]]
    if len(items) > limit:
        lines.append(f"# {limit} of {len(items)}; add/narrow query")
    return "\n".join(lines)


FLAGS = {
    "p": "provisional",
    "e": "estimated",
    "b": "break in time series",
    "u": "low reliability",
    "c": "confidential",
    "d": "definition differs, see metadata",
    "n": "not significant",
    "s": "Eurostat estimate",
    "r": "revised",
    "f": "forecast",
    "z": "not applicable",
    ":": "not available",
}


async def run_data(
    dataset_id: str,
    filters: dict[str, list[str]] | None,
    agency: str | None,
    last_n: int | None,
    since: str | None,
    until: str | None,
    limit: int,
) -> DataTable:
    """Values as a DataTable: one observation per row, newest `limit` kept; no period given → the latest one."""
    check_time(last_n, since, until, limit)
    key, base, _ = resolve_agency(agency)
    st = await structure(dataset_id, key)
    limit = min(limit, 5000)

    params: list[tuple[str, str]] = [("lang", "en")]
    chosen: dict[str, list[str]] = {}
    for name, vals in (filters or {}).items():
        d = st.dim(name)
        by_lc = {c.lower(): c for c in d.codes}
        codes = []
        for v in as_list(vals):
            code = by_lc.get(v.lower())
            if code is None:
                sample = ", ".join(list(d.codes)[:8])
                raise UserError(
                    f"Unknown code '{v}' for {d.id}. Examples: {sample}. Use stats_codes('eu', dataset_id, dimension, query)."
                )
            codes.append(code)
        if codes:
            chosen[d.id] = codes
            params += [(d.id, c) for c in codes]
    default_period = not (last_n or since or until)
    if default_period:
        params.append(("lastTimePeriod", "1"))
    if last_n:
        params.append(("lastTimePeriod", str(max(1, min(int(last_n), 500)))))
    if since:
        params.append(("sinceTimePeriod", since.strip()))
    if until:
        params.append(("untilTimePeriod", until.strip()))

    # Estimate the response size and reject over-broad queries before downloading MBs.
    sel = math.prod(len(chosen.get(d.id) or d.codes or [1]) for d in st.dims)
    full = math.prod(len(d.codes) or 1 for d in st.dims)
    periods = 1 if default_period else int(last_n) if last_n else 40
    est = (st.obs_count * sel / full) if st.obs_count and not (last_n or default_period) else sel * periods
    if est > MAX_CELLS:
        open_dims = [f"{d.id}({len(d.codes)})" for d in st.dims if d.id not in chosen and len(d.codes) > 1]
        raise UserError(
            f"query too broad (~{int(est):,} values). Filter: {', '.join(open_dims)}"
            " and/or set last_n. Find codes with stats_codes('eu', …)."
        )

    js = await fetch_json(f"{base}/statistics/1.0/data/{urlquote(st.id, safe='')}", params)
    ids, dim_labels, cells, obs = jsonstat_obs(js or {})
    if not cells:
        covers = f"; the dataset covers {st.oldest}–{st.latest}" if st.oldest else ""
        raise UserError(f"No values for these filters and period{covers}.")
    t_id = next((i for i in ids if i.lower() in ("time", "time_period") or i == st.time_id), None)
    owner_name = "Eurostat" if key == "eurostat" else f"European Commission, DG {key.upper()}"
    seen: dict[str, dict[str, str]] = {i: {} for i in ids}
    for row in cells:
        for i, (code, label) in zip(ids, row, strict=True):
            seen[i].setdefault(code, label)
    fixed, dims = [], []
    for i in ids:
        if i == t_id:
            continue
        if len(seen[i]) == 1:
            ((code, label),) = seen[i].items()
            fixed.append((i, code, label if i.lower() == "geo" else table.total_label(code, label)))
        else:
            dims.append(i)
    geo_ids = [i for i in dims if i.lower() == "geo"]
    levels = table.geo_levels([(c, lab) for g in geo_ids for c, lab in seen[g].items()])
    rows = []
    for row, (value, flag) in zip(cells, obs, strict=True):
        codes = {i: c for i, (c, _) in zip(ids, row, strict=True) if i != t_id}
        labels = {i: lab for i, (_, lab) in zip(ids, row, strict=True) if i != t_id}
        for i in dims:
            if i not in geo_ids:
                labels[i] = table.total_label(codes[i], labels[i])
        r = {"codes": codes, "labels": labels, "value": value, "flag": flag}
        if t_id:
            r["codes"]["period"] = normalize_period(row[ids.index(t_id)][0])
        if geo_ids:
            r["levels"] = {g: levels[codes[g]] for g in geo_ids}
        rows.append(r)
    if t_id:
        dims.append("period")
    rows, total = table.order_rows(rows, dims, limit)

    def of(dim_id: str) -> str:
        """The label of a fixed dimension, or a pointer to its column when it varies; '' when there is none."""
        real = next((i for i in ids if i.lower() == dim_id), None)
        if real is None:
            return ""
        if real in dims:
            return f"varies by row; see column {real}_label"
        return next(iter(seen[real].values()), "")

    freq = of("freq") or (table.frequency_of(rows[0]["codes"].get("period", "")) if rows else "")
    notes = [table.LATEST_NOTE] if default_period and t_id else []
    return DataTable(
        office=owner_name,
        owner="European Union",
        dataset_id=st.id,
        title=clip(js.get("label") or st.title, 120),
        updated=(js.get("updated") or st.updated or "")[:10],
        definition=st.metadata_url,
        unit=of("unit"),
        frequency=freq,
        fixed=fixed,
        dims=dims,
        rows=rows,
        total_rows=total,
        flag_legend=FLAGS,
        page_url=browser_url(key, st.id),
        licence=EC_LICENCE.replace("European Union", f"European Union ({owner_name})"),
        notes=notes,
    )


MEASURE_IDS = ("unit", "na_item")


def dimension_kind(d: Dim, time_id: str | None) -> str:
    low = d.id.lower()
    if d.id == time_id or low in ("time", "time_period"):
        return "time"
    if low == "geo":
        return "geo"
    if low in MEASURE_IDS or low.startswith("indic"):
        return "measure"
    return "other"


class EurostatConnector:
    """Eurostat and the DG EMPL / GROW / TAXUD APIs behind the shared `stats_*` tools (country "eu")."""

    country = "eu"
    office = "Eurostat and DG EMPL/GROW/TAXUD"
    owner = "European Union"

    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str:
        return await run_search(query, agency, limit)

    async def describe(self, dataset_id: str, agency: str | None) -> str:
        return await run_describe(dataset_id, agency)

    async def codes(self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str:
        return await run_codes(dataset_id, dimension, query, limit, agency)

    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]:
        st = await structure(dataset_id, agency)
        dims = [Dimension(d.id, d.title, list(d.codes.items()), dimension_kind(d, st.time_id), None) for d in st.dims]
        if st.time_id and st.time_id not in {d.id for d in dims}:  # the SDMX time dimension is kept apart
            dims.append(Dimension(st.time_id, "Time", [], "time", None))
        return st.title, dims

    async def data(self, q: DataQuery) -> DataTable:
        return await run_data(q.dataset_id, q.filters, q.agency, q.last_n, q.since, q.until, q.limit)


def register(mcp: FastMCP) -> None:
    stats.add(EurostatConnector())
