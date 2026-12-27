"""CBS (Statistics Netherlands) OData v4 (https://datasets.cbs.nl/odata/v1): the `nl` connector of the shared `stats_*` tools, plus releases.

The API has no ranked search (`$search` is ignored), so the whole catalogue (~4,900 tables, Dutch)
is downloaded once, cached, and searched in memory; the find_data map is built from the same rows.
"""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastmcp import FastMCP

from ... import stats, table
from ...common import (
    READ_ONLY,
    NotFound,
    UserError,
    as_list,
    cell,
    clip,
    fold,
    safe,
)
from ...stats import DataQuery, Dimension
from ...table import DataTable, in_period_range, normalize_period, one_frequency
from ...web import Memo, fetch_json

BASE = "https://datasets.cbs.nl/odata/v1"
PAGE = "https://opendata.cbs.nl/#/CBS/nl/dataset/{}/table"
LICENCE = "CC BY 4.0, © Centraal Bureau voor de Statistiek (CBS)"
CATALOG_FIELDS = "Identifier,Title,Description,Status,Modified,ObservationCount"
CATALOG = Memo(ttl=12 * 3600)
META = Memo(ttl=6 * 3600)
MAX_EST_ROWS = 100_000  # reject observation queries estimated above this
MAX_FILTER_VALUES = 200
FULL_CODELIST_MAX = 5_000  # above this, resolve code titles by filtered lookups
MAX_MEASURES_SHOWN = 60
MEASURE_NAMES = ("measures", "measure", "measurecodes", "onderwerpen")

# Common names whose CBS title differs (folded query → search text).
PLACE_ALIASES = {
    "den haag": "gravenhage",
    "the hague": "gravenhage",
    "hague": "gravenhage",
    "den bosch": "hertogenbosch",
    "s-hertogenbosch": "hertogenbosch",
    "friesland": "fryslan",
    "frisia": "fryslan",
    "netherlands": "nederland",
    "the netherlands": "nederland",
}

PERIOD_RE = re.compile(r"Gegevens beschikbaar\s*(?:vanaf|van|over|tot|per)?\s*:?\s*([^\n\r]+)", re.IGNORECASE)


# ---- OData helpers ----------------------------------------------------------------------


def quote(value: str) -> str:
    """OData string literal: single quotes doubled."""
    return "'" + str(value).replace("'", "''") + "'"


def eq_any(field: str, values: list[str]) -> str:
    """`(F eq 'a' or F eq 'b')`."""
    return "(" + " or ".join(f"{field} eq {quote(v)}" for v in values) + ")"


async def get_rows(
    path: str, params: dict[str, Any] | None = None, limit: int | None = None
) -> tuple[list[dict[str, Any]], int | None]:
    """`value` rows of an entity set, following @odata.nextLink up to `limit` rows.
    Returns (rows, total) where total is @odata.count when `$count=true` was requested."""
    params = dict(params or {})
    if limit is not None:
        params["$top"] = limit
    data = await fetch_json(BASE + path, params) or {}
    rows: list[dict[str, Any]] = list(data.get("value", []))
    total = data.get("@odata.count")
    while (nxt := data.get("@odata.nextLink")) and (limit is None or len(rows) < limit):
        data = await fetch_json(nxt) or {}
        rows.extend(data.get("value", []))
    return (rows[:limit] if limit is not None else rows), total


# ---- catalogue --------------------------------------------------------------------------


def parse_description(text: str | None) -> tuple[str, str]:
    """Split a CBS description into (body without the availability boilerplate, period)."""
    text = text or ""
    m = PERIOD_RE.search(text)
    period = re.split(r"\.\s", m.group(1).strip())[0].rstrip(".")[:40] if m else ""  # first sentence only
    body = re.sub(r"\s+", " ", text[: m.start()] if m else text).strip()
    return body[:1500], period


async def catalog() -> list[dict[str, Any]]:
    """Every table as {id, title, body, period, status, modified, obs}; cached."""

    async def load():
        rows, _ = await get_rows("/Datasets", {"$select": CATALOG_FIELDS})
        if not rows:
            raise UserError("CBS catalogue returned no tables; try again later.")
        out = []
        for r in rows:
            body, period = parse_description(r.get("Description"))
            out.append(
                {
                    "id": r["Identifier"],
                    "title": (r.get("Title") or "").strip(),
                    "body": body,
                    "period": period,
                    "status": r.get("Status") or "",
                    "modified": (r.get("Modified") or "")[:10],
                    "obs": r.get("ObservationCount") or 0,
                }
            )
        return out

    return await CATALOG.get("all", load)


async def resolve(dataset_id: str) -> dict[str, Any]:
    """The catalogue row of a (case-insensitive) table id."""
    key = (dataset_id or "").strip().lower()
    if not key:
        raise UserError("dataset_id is required. Use stats_search('nl', query) or find_data to find one.")
    row = next((r for r in await catalog() if r["id"].lower() == key), None)
    if row is None:
        raise UserError(f"Unknown CBS table '{dataset_id}'. Use stats_search('nl', query) or find_data to find one.")
    return row


async def ds_rows(ds: dict[str, Any], entity: str, params: dict[str, Any], limit: int | None = None):
    try:
        return await get_rows(f"/CBS/{ds['id']}/{entity}", params, limit)
    except NotFound:
        CATALOG.clear()
        META.clear()
        raise UserError(f"Table {ds['id']} (or {entity}) no longer exists at CBS.") from None


# ---- table metadata ---------------------------------------------------------------------


async def dimensions(ds: dict[str, Any]) -> list[dict[str, Any]]:
    async def load():
        rows, _ = await ds_rows(ds, "Dimensions", {"$select": "Identifier,Title,Kind,CodesUrl,GroupsUrl"})
        return [
            {
                "id": r["Identifier"],
                "title": r.get("Title") or r["Identifier"],
                "kind": (r.get("Kind") or "Dimension").replace("Dimension", "") or "Topic",
                "codes": (r.get("CodesUrl") or "").rsplit("/", 1)[-1],
                "groups": (r.get("GroupsUrl") or "").rsplit("/", 1)[-1],
            }
            for r in rows
        ]

    return await META.get((ds["id"], "dims"), load)


async def measure_codes(ds: dict[str, Any]) -> list[dict[str, str]]:
    """Measures as {code, title, unit}. Leaf titles repeat across groups ('Seizoengecorrigeerd' under
    'Beroepsbevolking' and under 'Werkloze beroepsbevolking'), so a repeated title is prefixed with
    its group: 'Werkloze beroepsbevolking: Seizoengecorrigeerd'."""

    async def load():
        rows, _ = await ds_rows(ds, "MeasureCodes", {"$select": "Identifier,Title,Unit,MeasureGroupId"})
        try:
            groups, _ = await get_rows(f"/CBS/{ds['id']}/MeasureGroups", {"$select": "Id,Title,ParentId"})
        except NotFound:
            groups = []
        by_id = {g["Id"]: g for g in groups}

        def group(gid: str | None) -> str:
            names, hops = [], 0
            while gid in by_id and hops < 10:
                names.append((by_id[gid].get("Title") or "").strip())
                gid, hops = by_id[gid].get("ParentId"), hops + 1
            return " > ".join(n for n in reversed(names) if n)

        out = [
            {
                "code": r["Identifier"],
                "title": (r.get("Title") or "").strip(),
                "unit": r.get("Unit") or "",
                "group": group(r.get("MeasureGroupId")),
            }
            for r in rows
        ]
        seen = [m["title"] for m in out]
        for m in out:
            if m["group"] and seen.count(m["title"]) > 1:
                m["title"] = f"{m['group']}: {m['title']}"
        return out

    return await META.get((ds["id"], "measures"), load)


async def code_count(ds: dict[str, Any], dim: dict[str, Any]) -> int:
    async def load():
        if not dim["codes"]:
            return 0
        _, total = await ds_rows(ds, dim["codes"], {"$count": "true", "$top": 0})
        return total or 0

    return await META.get((ds["id"], "count", dim["id"]), load)


async def group_roots(ds: dict[str, Any], dim: dict[str, Any]) -> dict[str, str]:
    """Group id → title of its top-level ancestor (e.g. GMPV27 → 'Gemeenten per provincie')."""

    async def load():
        out: dict[str, str] = {}
        if dim["groups"]:
            rows, _ = await ds_rows(ds, dim["groups"], {"$select": "Id,Title,ParentId"})
            by_id = {r["Id"]: r for r in rows}
            for gid in by_id:
                node, hops = by_id[gid], 0
                while node.get("ParentId") in by_id and hops < 10:
                    node, hops = by_id[node["ParentId"]], hops + 1
                out[gid] = node.get("Title") or ""
        return out

    return await META.get((ds["id"], "groups", dim["id"]), load)


async def all_codes(ds: dict[str, Any], dim: dict[str, Any]) -> list[dict[str, str]]:
    async def load():
        fields = "Identifier,Title,DimensionGroupId" + (",Status" if dim["kind"] == "Time" else "")
        rows, _ = await ds_rows(ds, dim["codes"], {"$select": fields})
        roots = await group_roots(ds, dim)
        out = [
            {
                "code": r["Identifier"],
                "title": (r.get("Title") or "").strip(),
                "group": roots.get(r.get("DimensionGroupId") or "", ""),
                "status": r.get("Status") or "",
            }
            for r in rows
        ]
        if dim["kind"] == "Time":
            out.sort(key=lambda c: c["code"], reverse=True)
        return out

    return await META.get((ds["id"], "codes", dim["id"]), load)


async def code_titles(ds: dict[str, Any], dim: dict[str, Any], codes: set[str]) -> dict[str, str]:
    if not codes:
        return {}
    if await code_count(ds, dim) <= FULL_CODELIST_MAX:
        return {c["code"]: c["title"] for c in await all_codes(ds, dim) if c["code"] in codes}
    out: dict[str, str] = {}
    todo = sorted(codes)
    for i in range(0, len(todo), 100):
        rows, _ = await ds_rows(
            ds, dim["codes"], {"$select": "Identifier,Title", "$filter": eq_any("Identifier", todo[i : i + 100])}
        )
        out.update({r["Identifier"]: (r.get("Title") or "").strip() for r in rows})
    return out


def pick_dim(dims: list[dict[str, Any]], name: str) -> dict[str, Any]:
    for d in dims:
        if d["id"].lower() == name.lower() or fold(d["title"]) == fold(name):
            return d
    raise UserError(f"Unknown dimension '{name}'. Valid: {', '.join(d['id'] for d in dims)}, Measures")


# ---- search -----------------------------------------------------------------------------


def query_groups(query: str) -> list[list[str]]:
    """Free-text query → OR-groups of folded terms (the word plus its Dutch synonyms)."""
    from ...common import STOPWORDS
    from . import SYNONYMS

    groups = []
    for tok in re.findall(r"\w+", fold(query)):
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        syn = SYNONYMS.get(tok) or (SYNONYMS.get(tok[:-1], ()) if tok.endswith("s") else ())
        if not syn and tok + "s" in SYNONYMS:
            syn = SYNONYMS[tok + "s"]
        groups.append(list(dict.fromkeys([tok, *(fold(s) for s in syn)])))
    return groups


def rank(rows: list[dict[str, Any]], groups: list[list[str]]) -> list[dict[str, Any]]:
    """Tables matching at least one term group, best first: more groups in the title, then anywhere,
    then regular before discontinued tables, then newest."""

    def hits(text: str) -> int:
        return sum(any(a in text for a in alts) for alts in groups)

    scored = []
    for r in sorted(rows, key=lambda r: r["modified"], reverse=True):  # newest first; the sort below is stable
        title = fold(r["title"])
        anywhere = hits(f"{title} {fold(r['body'])}")
        if anywhere:
            scored.append((-hits(title), -anywhere, r["status"] != "Regulier", r))
    scored.sort(key=lambda t: t[:3])
    return [t[-1] for t in scored]


async def run_search(query: str, include_discontinued: bool, limit: int) -> str:
    """CBS tables by topic; query: Dutch topic keywords (e.g. 'bevolking regio'), without places and years."""
    limit = max(1, min(limit, 50))
    groups = query_groups(query)
    if not groups:
        raise UserError("Give topic keywords, e.g. 'bevolking regio'.")
    rows = [r for r in await catalog() if include_discontinued or r["status"] == "Regulier"]
    hits = rank(rows, groups)
    if not hits:
        hint = "" if include_discontinued else " or include_discontinued=true"
        return f"No tables match '{query}'. Try other Dutch keywords{hint}."
    lines = ["id|title|period|status|modified"]
    lines += ["|".join(cell(r[k]) for k in ("id", "title", "period", "status", "modified")) for r in hits[:limit]]
    if len(hits) > limit:
        lines.append(f"# {limit} of {len(hits)} matches; refine the query for others")
    return "\n".join(lines)


# ---- describe / codes / data / releases ---------------------------------------------------


async def run_describe(dataset_id: str) -> str:
    """A table's measures and dimensions (with code counts); use them with stats_codes / stats_data."""
    ds = await resolve(dataset_id)
    dims, meas = await asyncio.gather(dimensions(ds), measure_codes(ds))
    counts = await asyncio.gather(*(code_count(ds, d) for d in dims))
    out = [
        f"{ds['id']}: {ds['title']}",
        f"status: {ds['status']}; period: {ds['period'] or '?'}; modified: {ds['modified']}; observations: {ds['obs']}",
        f"summary: {clip(ds['body'], 300)}",
        "dimensions (id|title|kind|codes):",
    ]
    for d, n in zip(dims, counts, strict=True):
        line = f"{d['id']}|{cell(d['title'])}|{d['kind']}|{n}"
        if d["kind"] == "Time" and n:
            newest, _ = await ds_rows(
                ds, d["codes"], {"$select": "Identifier,Title", "$orderby": "Identifier desc"}, limit=1
            )
            if newest:
                line += f" (latest {newest[0]['Identifier']} = {newest[0]['Title']})"
        out.append(line)
    out.append(f"measures (code|title|unit), {len(meas)} total:")
    out += [f"{m['code']}|{cell(m['title'])}|{m['unit']}" for m in meas[:MAX_MEASURES_SHOWN]]
    if len(meas) > MAX_MEASURES_SHOWN:
        out.append(f"# {len(meas) - MAX_MEASURES_SHOWN} more: stats_codes('nl', id, 'Measures', query)")
    return "\n".join(out)


async def run_codes(dataset_id: str, dimension: str, query: str | None, limit: int) -> str:
    """Look up codes of a dimension (or 'Measures') by title, e.g. 'Amsterdam' → GM0363.
    Time dimensions are listed newest first; query 'JJ' = years, 'KW' = quarters, 'MM' = months."""
    limit = max(1, min(limit, 500))
    ds = await resolve(dataset_id)
    if dimension.lower() in MEASURE_NAMES:
        items = [{**m, "extra": m["unit"]} for m in await measure_codes(ds)]
        header = "code|title|unit"
    else:
        dim = pick_dim(await dimensions(ds), dimension)
        if not dim["codes"]:
            raise UserError(f"Dimension '{dim['id']}' has no code list.")
        time = dim["kind"] == "Time"
        items = [
            {**c, "extra": ("" if c["status"] in ("", "Definitief") else c["status"]) if time else c["group"]}
            for c in await all_codes(ds, dim)
        ]
        header = "code|title|" + ("status" if time else "group")
    if query:
        query = PLACE_ALIASES.get(fold(query).strip(), query)
        words = fold(query).split()
        items = [i for i in items if all(w in fold(i["title"]) or w in fold(i["code"]) for w in words)]
        q = fold(query)
        items.sort(key=lambda i: (fold(i["title"]) != q, not fold(i["title"]).startswith(q)))  # exact, prefix, rest
    if not items:
        return f"No codes match '{query}' in {dimension}."
    lines = [header] + [
        "|".join(cell(x) for x in (i["code"], i["title"], i["extra"])).rstrip("|") for i in items[:limit]
    ]
    if len(items) > limit:
        lines.append(f"# {limit} of {len(items)}; add/narrow query")
    return "\n".join(lines)


async def run_data(
    dataset_id: str,
    filters: dict[str, list[str]] | None,
    last_n: int | None,
    since: str | None,
    until: str | None,
    limit: int,
) -> DataTable:
    """Values with titles; filters = {dimension_id: [codes]} and 'Measures': [measure codes]."""
    limit = max(1, min(limit, 5000))
    if last_n is not None and int(last_n) < 1:
        raise UserError(f"last_n must be at least 1 (got {last_n}).")
    ds = await resolve(dataset_id)
    dims = await dimensions(ds)
    all_meas = await measure_codes(ds)
    time_dim = next((d for d in dims if d["kind"] == "Time"), None)

    flt: dict[str, list[str]] = {}
    measures: list[str] = []
    for name, vals in (filters or {}).items():
        vals = list(dict.fromkeys(as_list(vals)))
        if name.lower() in MEASURE_NAMES:
            measures = vals
            continue
        dim = pick_dim(dims, name)
        if len(vals) > MAX_FILTER_VALUES:
            raise UserError(f"Too many codes for {dim['id']} ({len(vals)}); max {MAX_FILTER_VALUES}.")
        if vals:
            flt[dim["id"]] = vals

    meas_by_lc = {m["code"].lower(): m for m in all_meas}
    sel_meas: list[str] = []
    for m in measures:
        hit = meas_by_lc.get(m.lower())
        if hit is None:
            sample = ", ".join(x["code"] for x in all_meas[:8])
            raise UserError(
                f"Unknown measure '{m}'. Examples: {sample}. Use stats_codes('nl', dataset_id, 'Measures', query)."
            )
        sel_meas.append(hit["code"])

    tid = time_dim["id"] if time_dim else ""
    if last_n is not None and tid in flt:
        raise UserError(f"Use either last_n or a filter on {tid}, not both.")
    time_codes = await all_codes(ds, time_dim) if time_dim else []
    # A table may mix years (JJ), quarters (KW) and months (MM): last_n and the default count ONE frequency.
    by_period = {normalize_period(c["code"]): c["code"] for c in time_codes}
    same_freq, freq_name = one_frequency(list(by_period))
    same_codes = [by_period[p] for p in same_freq]  # newest first
    if since or until:
        if last_n is not None:
            raise UserError("Use either last_n or since/until, not both.")
        if tid in flt:
            raise UserError(f"Use either since/until or a filter on {tid}, not both.")
        if time_dim is None:
            raise UserError("This table has no time dimension; since/until do not apply.")
        in_range = [c["code"] for c in time_codes if in_period_range(normalize_period(c["code"]), since, until)]
        if not in_range:
            raise UserError(f"No periods of {tid} between {since or 'the start'} and {until or 'the end'}.")
        if len(in_range) > MAX_FILTER_VALUES:
            raise UserError(
                f"{len(in_range)} periods of {tid} match since/until; max {MAX_FILTER_VALUES}. "
                "Narrow since/until or use last_n."
            )
        flt[tid] = in_range
    default_period = time_dim is not None and last_n is None and not (since or until) and tid not in flt
    want_latest = time_dim is not None and (last_n is not None or default_period)
    n_latest = int(last_n) if last_n is not None else 1

    # Estimate the result size from code counts and reject over-broad queries before downloading.
    est = float(ds["obs"] or 0)
    if sel_meas and all_meas:
        est *= len(sel_meas) / len(all_meas)
    counts = dict(zip([d["id"] for d in dims], await asyncio.gather(*(code_count(ds, d) for d in dims)), strict=True))
    for dim_id, vals in flt.items():
        est *= min(1.0, len(vals) / max(1, counts.get(dim_id, 1)))
    if want_latest and time_dim:
        est *= min(1.0, n_latest / max(1, counts.get(time_dim["id"], 1)))
    if est > MAX_EST_ROWS:
        open_dims = [d["id"] for d in dims if d["id"] not in flt and not (want_latest and d is time_dim)]
        raise UserError(
            f"query too broad (~{int(est):,} rows). Add filters on: "
            f"{', '.join(open_dims + ([] if sel_meas else ['measures']))}. "
            "Find codes with stats_codes('nl', …); use last_n=1 for the newest period."
        )

    clauses = [eq_any(dim_id, vals) for dim_id, vals in flt.items()]
    if sel_meas:
        clauses.append(eq_any("Measure", sel_meas))

    if want_latest and time_dim:
        probe_clauses = [*clauses, "ValueAttribute eq 'None'"]
        if same_codes and len(same_codes) <= MAX_FILTER_VALUES * 5:
            probe_clauses.append(eq_any(time_dim["id"], same_codes[:MAX_FILTER_VALUES]))  # one frequency only
        probe, _ = await ds_rows(
            ds,
            "Observations",
            {"$filter": " and ".join(probe_clauses), "$orderby": f"{time_dim['id']} desc", "$select": time_dim["id"]},
            limit=1,
        )
        if not probe:
            raise UserError("No data for these filters.")
        newest = probe[0][time_dim["id"]]
        # the n newest periods of that frequency, counting down from the newest one that has data
        periods = [c for c in same_codes if c <= newest] if newest in same_codes or not same_codes else same_codes
        flt[time_dim["id"]] = periods[:n_latest] or [newest]
        clauses.append(eq_any(time_dim["id"], flt[time_dim["id"]]))

    params: dict[str, Any] = {
        "$select": ",".join(["Measure", "Value", "StringValue", "ValueAttribute"] + [d["id"] for d in dims]),
        "$count": "true",
    }
    if clauses:
        params["$filter"] = " and ".join(clauses)
    if time_dim:
        params["$orderby"] = f"{time_dim['id']} desc"  # truncation keeps the newest periods
    rows, total = await ds_rows(ds, "Observations", params, limit=limit)
    if not rows:
        raise UserError("No values for these filters.")

    others = [d for d in dims if d is not time_dim]
    used = {d["id"]: {r[d["id"]] for r in rows if r.get(d["id"])} for d in others}
    titles = dict(zip(used, await asyncio.gather(*(code_titles(ds, d, used[d["id"]]) for d in others)), strict=True))
    meas_info = {m["code"]: m for m in all_meas}
    status = {c["code"]: c["status"] for c in time_codes}
    geo_ids = [d["id"] for d in others if KINDS.get(d["kind"]) == "geo"]
    levels = {g: table.geo_levels([(c.strip(), titles[g].get(c, c)) for c in used[g]]) for g in geo_ids}
    units = {meas_info.get(r["Measure"], {}).get("unit", "") for r in rows}
    mixed_units = len(units) > 1
    legend = {"p": "provisional (CBS status of the period: Voorlopig)"}
    out_rows = []
    for r in rows:
        v = r.get("Value")
        if v is None and r.get("StringValue") not in (None, ""):
            v, text = table.plain_number(r["StringValue"])
        else:
            text = ""
        flag = text
        if v is None and not flag:
            attr = (r.get("ValueAttribute") or "empty").lower()
            flag = attr
            legend[attr] = f"no value, CBS value attribute '{r.get('ValueAttribute') or 'empty'}'"
        if v is not None and status.get(r.get(tid, ""), "") not in ("", "Definitief"):
            flag = "p"
        m = meas_info.get(r["Measure"], {"title": r["Measure"], "unit": ""})
        codes = {d["id"]: (r.get(d["id"]) or "").strip() for d in others}
        labels = {
            d["id"]: titles[d["id"]].get(r.get(d["id"]), r.get(d["id"]) or "")
            if d["id"] in geo_ids
            else table.total_label(codes[d["id"]], titles[d["id"]].get(r.get(d["id"]), r.get(d["id"]) or ""))
            for d in others
        }
        codes["Measures"] = r["Measure"]
        labels["Measures"] = f"{m['title']} ({m['unit']})" if mixed_units and m["unit"] else m["title"]
        if time_dim:
            codes["period"] = normalize_period(r.get(tid, ""))
        row = {"codes": codes, "labels": labels, "value": v, "flag": flag}
        if geo_ids:
            row["levels"] = {g: levels[g].get(codes[g], "other") for g in geo_ids}
        out_rows.append(row)
    all_dims = [d["id"] for d in others] + ["Measures"] + (["period"] if time_dim else [])
    fixed, varying = [], []
    for d in all_dims:
        distinct = {x["codes"].get(d) for x in out_rows}
        if d != "period" and len(distinct) == 1:
            first = out_rows[0]
            fixed.append((d, first["codes"][d], first["labels"][d]))
        else:
            varying.append(d)
    out_rows, _ = table.order_rows(out_rows, varying, limit)
    periods_seen = sorted({x["codes"]["period"] for x in out_rows if "period" in x["codes"]})
    kinds = {table.frequency_of(p) for p in periods_seen}
    frequency = freq_name if want_latest else (kinds.pop() if len(kinds) == 1 else "mixed: " + ", ".join(sorted(kinds)))
    if not time_dim:
        frequency = ""
    used_units = sorted(u for u in units if u)
    unit = (
        used_units[0] if len(used_units) == 1 else "varies by measure; see column Measures_label" if used_units else ""
    )
    scale = ""
    if len(used_units) == 1:
        scale = (
            "millions"
            if re.search(r"x\s*1\s?(000\s?000|mln|mil)", unit)
            else "thousands"
            if re.search(r"x\s*1\s?000\b", unit)
            else ""
        )
    return DataTable(
        office="CBS (Statistics Netherlands)",
        owner="Centraal Bureau voor de Statistiek (CBS)",
        dataset_id=ds["id"],
        title=ds["title"],
        updated=(ds.get("modified") or "")[:10],
        definition=clip(ds.get("body") or "", 300),
        unit=unit,
        scale=scale,
        frequency=frequency,
        fixed=fixed,
        dims=varying,
        rows=out_rows,
        total_rows=total if total is not None else len(rows),
        flag_legend=legend,
        page_url=PAGE.format(ds["id"]),
        licence=LICENCE,
        notes=[table.LATEST_NOTE] if default_period else [],
    )


class CbsConnector:
    """CBS OData v4 behind the shared `stats_*` tools (country "nl")."""

    country = "nl"
    office = "CBS (Statistics Netherlands)"
    owner = "Centraal Bureau voor de Statistiek (CBS)"

    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str:
        return await run_search(query, include_discontinued, limit)

    async def describe(self, dataset_id: str, agency: str | None) -> str:
        return await run_describe(dataset_id)

    async def codes(self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str:
        return await run_codes(dataset_id, dimension, query, limit)

    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]:
        ds = await resolve(dataset_id)
        out = []
        for d in await dimensions(ds):
            codes = [(c["code"], c["title"]) for c in await all_codes(ds, d)] if d["codes"] else []
            out.append(Dimension(d["id"], d["title"], codes, KINDS.get(d["kind"], "other"), None))
        meas = [(m["code"], m["title"]) for m in await measure_codes(ds)]
        out.append(Dimension("Measures", "Measures", meas, "measure", None))
        return ds["title"], out

    async def data(self, q: DataQuery) -> DataTable:
        return await run_data(q.dataset_id, q.filters, q.last_n, q.since, q.until, q.limit)


KINDS = {"Time": "time", "Geo": "geo"}


@safe
async def cbs_releases(days: int = 14, limit: int = 30) -> str:
    """List CBS tables scheduled to get new data in the next `days` days."""
    days, limit = max(1, min(days, 90)), max(1, min(limit, 200))
    now = datetime.now(UTC).replace(microsecond=0)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    rows, total = await get_rows(
        "/ReleaseCalendar",
        {
            "$filter": f"ReleaseDate ge {now.strftime(fmt)} and ReleaseDate le {(now + timedelta(days=days)).strftime(fmt)}",
            "$orderby": "ReleaseDate",
            "$count": "true",
        },
        limit=limit,
    )
    if not rows:
        return f"No releases scheduled in the next {days} days."
    titles = {r["id"].lower(): r["title"] for r in await catalog()}
    lines = ["date|id|title"] + [
        f"{r['ReleaseDate'][:16].replace('T', ' ')}|{r['DatasetIdentifier']}|"
        f"{cell(titles.get(r['DatasetIdentifier'].lower(), ''))}"
        for r in rows
    ]
    if total and total > len(rows):
        lines.append(f"# {len(rows)} of {total}; raise limit or lower days")
    return "\n".join(lines)


def register(mcp: FastMCP) -> None:
    stats.add(CbsConnector())
    mcp.tool(annotations=READ_ONLY, output_schema=None)(cbs_releases)
