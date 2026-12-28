"""One data format for every statistics office: `DataTable`, its text rendering and the citation block.

A connector fills a `DataTable` (rows keep the codes and the labels of every dimension); `render` prints it the
same way for every office and `citation` builds the source block that ends every data answer. The period helpers
are used by the connectors to read and filter the time dimension.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any, Literal

from .common import cell, fmt_value, fold

if TYPE_CHECKING:
    from .stats import DataQuery

NOT_STATED = "not stated by the office"
CHECK_OFF = "dataset choice: check turned off (developer setting)"
LATEST_NOTE = "period: latest only (default); use last_n, since/until for more"
GeoLevel = Literal["country", "region", "municipality", "aggregate", "other"]


@dataclass
class DataTable:
    office: str
    owner: str
    dataset_id: str
    title: str
    updated: str = ""
    definition: str = ""
    unit: str = ""
    scale: str = ""
    price_basis: str = ""
    frequency: str = ""  # "" → "not stated by the office"
    fixed: list[tuple[str, str, str]] = field(default_factory=list)  # (dimension, code, label)
    dims: list[str] = field(default_factory=list)  # varying dimensions in column order; time is "period", last
    rows: list[dict] = field(default_factory=list)  # {"codes": {dim: code}, "labels": {dim: label}, "value", "flag"}
    total_rows: int = 0  # before limit
    flag_legend: dict[str, str] = field(default_factory=dict)
    page_url: str = ""
    licence: str = ""
    notes: list[str] = field(default_factory=list)
    # A row may also carry "levels": {dim: geo_level} for the geo-kind dimensions; render adds that column.


def today() -> date:
    return datetime.now(UTC).date()


# 2024JJ00 (year), 2024KW01 (quarter), 2024MM03 (month), 2024 / 2024Q1 / 2024K1 / 2024M03 / 2024-03 / 2024-Q1,
# 2024W05 / 2024-W05 (week), 2024S1 / 2024-S1 (half year), 2024-03-15 (day).
_PERIOD = re.compile(
    r"(\d{4})(?:-?(?:(JJ)\d*|(?:KW|Q|K)(\d{1,2})|W(\d{1,2})|[SH]([12])|(?:MM|M|-)?(\d{1,2})(?:-(\d{2}))?))?"
)


def normalize_period(raw: str) -> str:
    """A period code in one form: '2024', '2024-Q1', '2024-03', '2024-W05', '2024-S1', '2024-03-15'.
    Unknown forms are returned unchanged."""
    s = str(raw or "").strip().upper()
    m = _PERIOD.fullmatch(s)
    if not m:
        return str(raw)
    year, jj, quarter, week, half, month, day = m.groups()
    if jj:
        return year
    if quarter:
        return f"{year}-Q{int(quarter)}" if 1 <= int(quarter) <= 4 else str(raw)
    if week:
        return f"{year}-W{int(week):02d}" if 1 <= int(week) <= 53 else str(raw)
    if half:
        return f"{year}-S{half}"
    if month:
        if not 1 <= int(month) <= 12:
            return str(raw)
        return f"{year}-{int(month):02d}-{day}" if day else f"{year}-{int(month):02d}"
    return year


_KINDS = {"Y": "annual", "S": "half-yearly", "Q": "quarterly", "M": "monthly", "W": "weekly", "D": "daily"}


def _kind(p: str) -> str:
    if "-Q" in p:
        return "Q"
    if "-W" in p:
        return "W"
    if "-S" in p:
        return "S"
    return "D" if len(p) == 10 else "M" if len(p) > 4 else "Y"


def frequency_of(period: str) -> str:
    """'annual', 'quarterly', 'monthly'… from one normalised period; '' when unknown."""
    ok = re.fullmatch(r"\d{4}(?:-Q[1-4]|-S[12]|-W\d\d|-\d\d(?:-\d\d)?)?", period)
    return _KINDS[_kind(period)] if ok else ""


def one_frequency(periods: list[str]) -> tuple[list[str], str]:
    """Periods of ONE frequency, newest first, with its name: annual if there are annual periods, else the
    frequency of the newest period. Periods are normalised; a table may mix years, quarters and months."""
    ps = sorted({p for p in periods if frequency_of(p)}, reverse=True)
    if not ps:
        return [], ""
    kinds = {_kind(p) for p in ps}
    kind = "Y" if "Y" in kinds else _kind(ps[0])
    return [p for p in ps if _kind(p) == kind], _KINDS[kind]


def in_period_range(period: str, since: str | None, until: str | None) -> bool:
    """Is the normalised `period` within since..until? A bound as short as '2020' covers the whole year;
    a bound of another kind than the period (a month against a quarter) is compared by year."""

    def ok(bound: str, upper: bool) -> bool:
        b = normalize_period(bound)
        same = _kind(b) == _kind(period) and _kind(b) != "Y"
        k, bb = (period, b) if same else (period[:4], b[:4])
        return k <= bb if upper else k >= bb

    return (not since or ok(since, False)) and (not until or ok(until, True))


# ---- numbers, geo levels, totals ------------------------------------------------------------------------------


def plain_number(text: str) -> tuple[float | None, str]:
    """(value, flag) from an office's text: '1 234,5' → 1234.5; ':' or '..' → (None, ':') the text kept as flag."""
    s = str(text if text is not None else "").replace("\xa0", " ").replace("\u202f", " ").strip()
    if not s:
        return None, ""
    t = s.replace(" ", "")
    if not re.fullmatch(r"[+-]?[\d.,]+", t) or not re.search(r"\d", t):
        return None, s
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in t:
        t = t.replace(",", ".") if t.count(",") == 1 else t.replace(",", "")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return float(t), ""
    except ValueError:
        return None, s


_AGG_CODE = re.compile(r"(EU|EA|EEA)[A-Z0-9_]*|EFTA|EU27_2020|EA20", re.IGNORECASE)
_NUTS = re.compile(r"[A-Z]{2}[A-Z0-9]{1,3}")
AGGREGATE_LABELS = {
    "total",
    "hela riket",
    "koko maa",
    "kogu eesti",
    "latvija kopa",
    "hele landet",
    "slovenija",
    "schweiz",
    "ísland alls",
    "republika hrvatska",
    "κύπρος",
    "република северна македонија",
    "republica moldova",
    "kosova",
    "deutschland",
    "nederland",
}
_AGG_FOLDED = {fold(x) for x in AGGREGATE_LABELS} | AGGREGATE_LABELS
_TOTAL_WORDS = {"total", "all", "all ages", "alle", "yhteensa", "totaal", "insgesamt", "gesamt", "totalt", "kokku"}
_SAYS_TOTAL = {"total", "totaal", "totalt", "insgesamt", "gesamt", "kokku", "yhteensa"}
_TOTAL_CODES = {"T", "TOTAL", "_T", "TOT", "SUM", "ALL"}


ISO2 = set(
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO "
    "JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR "
    "MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO "
    "RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV "
    "TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW EL UK XK".split()
)


def geo_level(code: str, label: str = "", regions_present: bool = False, two_letter_regions: bool = False) -> GeoLevel:
    """country / region / municipality / aggregate for one geo code. A national total whose label is in the list
    (Hela riket, Deutschland…) is an aggregate when the dataset's other geo codes are regions."""
    c = str(code or "").strip()
    if _AGG_CODE.fullmatch(c):
        return "aggregate"
    named_total = fold(label) in _AGG_FOLDED or str(label).strip().lower() in _AGG_FOLDED
    if named_total:
        return "aggregate" if regions_present else "country"
    if re.fullmatch(r"0+", c):  # an all-zero code is the national total ('00' in Sweden, Norway)
        return "aggregate" if regions_present else "country"
    if re.fullmatch(r"(WK|BU)\d+", c):  # Dutch district and neighbourhood
        return "other"
    if re.fullmatch(r"[A-Z]{2}", c):  # ISO 3166-1 (plus EL, UK, XK) is a country, unless the dimension lists regions
        return "country" if c in ISO2 and not two_letter_regions else "region"
    if _NUTS.fullmatch(c):
        return "region"
    if re.fullmatch(r"[A-Z]{2}\d{4,}", c) or re.fullmatch(r"\d{3,}", c):
        return "municipality"
    if re.fullmatch(r"\d{1,2}", c):
        return "region"
    return "other"


def geo_levels(pairs: list[tuple[str, str]]) -> dict[str, GeoLevel]:
    """geo_level for every (code, label) of one dataset: the total labels are aggregates only when the other
    codes are regions or municipalities."""
    two = [c.strip() for c, _ in pairs if re.fullmatch(r"[A-Z]{2}", c.strip())]
    cantons = any(c not in ISO2 for c in two)  # ZH, VD…: the two-letter codes are the country's own regions
    plain = {c: geo_level(c, "", False, cantons) for c, _ in pairs}
    regions = any(v in ("region", "municipality") for v in plain.values())
    return {c: geo_level(c, label, regions, cantons) for c, label in pairs}


def total_label(code: str, label: str) -> str:
    """The label of a total in a non-geo dimension, marked '(total)'; other labels are returned unchanged."""
    if str(code).strip().upper() in _TOTAL_CODES or fold(label) in _TOTAL_WORDS:
        if set(re.findall(r"\w+", fold(label))) & _SAYS_TOTAL:
            return label
        return f"{label} (total)"
    return label


def order_rows(rows: list[dict], dims: list[str], limit: int, alpha: bool = True) -> tuple[list[dict], int]:
    """Keep the newest `limit` rows (by period), then list them by the other dimensions (by code, or in the order
    they first appear when `alpha` is False) and period ascending."""
    total = len(rows)
    newest = sorted(rows, key=lambda r: str(r["codes"].get("period", "")), reverse=True)[: max(0, limit)]
    if alpha:
        return sorted(newest, key=lambda r: tuple(str(r["codes"].get(d, "")) for d in dims)), total
    first: dict[tuple[str, str], int] = {}
    for r in rows:
        for d in dims:
            first.setdefault((d, str(r["codes"].get(d, ""))), len(first))
    key = lambda r: tuple(  # noqa: E731
        (
            first[(d, str(r["codes"].get(d, "")))] if d != "period" else 0,
            str(r["codes"].get(d, "")) if d == "period" else "",
        )
        for d in dims
    )
    return sorted(newest, key=key), total


_PER = re.compile(r"(?:\bper|\bje|\bpro|=)\s*$")


def _after_per(u: str, pos: int) -> bool:
    return bool(_PER.search(u[:pos]))


def scale_of(unit: str) -> str:
    """'thousands', 'millions' or 'billions' when a text states a real scale ('x 1 000', '1 000 Personen',
    'Tausend', 'million euro'); never a rate ('per 1000 inhabitants') or an index base ('2015=1000'); else ''."""
    u = fold(unit)
    for m in re.finditer(r"\b(billions?|mrd|milliard\w*|millions?|mio|mln|thousands?|tausend|tsd)\b", u):
        if not _after_per(u, m.start()):
            word = m.group(1)
            return (
                "billions"
                if word.startswith(("bill", "mrd", "milliard"))
                else "millions"
                if word in ("mio", "mln") or word.startswith("mill")
                else "thousands"
            )
    for m in re.finditer(r"(x\s*)?\b(1\s?000(?:\s?000)?)\b", u):
        if _after_per(u, m.start()) or u[m.end() :].lstrip().startswith("="):
            continue
        if m.group(1) or m.start() == 0:  # 'x 1 000' or a leading '1 000 Personen'
            return "millions" if len(m.group(2).replace(" ", "")) > 4 else "thousands"
    return ""


_UNIT_WORDS = re.compile(
    r"%|€|\b(eur|euro|euros|sek|nok|isk|chf|kn|mkd|mdl|usd|kr|persons?|personen|people|number|anzahl|tonnes?|t|kg|km|"
    r"hours?|stunden|hectares?|ha|index|rate|per|pro|je|units?|inhabitants|einwohner)\b"
)


def parens_unit(text: str) -> tuple[str, str]:
    """(unit, scale) from a trailing parenthesis of a label: only when it looks like a unit or a scale.
    'Employed (thousands)' → ('', 'thousands'); 'Prices (EUR)' → ('EUR', ''); '(15-64)' → ('', '')."""
    m = re.search(r"\(([^()]{1,40})\)\s*$", str(text or ""))
    if not m:
        return "", ""
    inner = m.group(1).strip()
    scale = scale_of(inner)
    low = inner.lower()
    if not scale and re.fullmatch(r"['’`]?000['’`]?s?", low):  # "(000's)", "(000s)", "('000)"
        return "", "thousands"
    if re.search(r"=\s*100\b", low):
        return f"index ({inner})", scale
    rest = re.sub(r"thousands?|tausend|tsd|millions?|mio|mln|billions?|mrd|1\s?000|x", "", low)
    return (inner, scale) if _UNIT_WORDS.search(rest) else ("", scale)


# ---- rendering ----------------------------------------------------------------------------------------------


def _effective(t: DataTable, q: DataQuery) -> DataQuery:
    """The query with the fixed dimensions' resolved codes, so the call alone reproduces the table."""
    from .stats import DataQuery as DQ

    filters = dict(q.filters)
    for dim, code, _ in t.fixed:
        filters[dim] = [code]
    return DQ(q.country, q.dataset_id, filters, q.last_n, q.since, q.until, q.limit, q.agency)


def query_call(q: DataQuery) -> str:
    """The exact tool call that returns the same rows."""
    args = [json.dumps(q.country), json.dumps(q.dataset_id), json.dumps(q.filters, ensure_ascii=False)]
    if q.last_n is not None:
        args.append(f"last_n={int(q.last_n)}")
    if q.since:
        args.append(f"since={json.dumps(q.since)}")
    if q.until:
        args.append(f"until={json.dumps(q.until)}")
    if q.limit != 500:
        args.append(f"limit={int(q.limit)}")
    if q.agency:
        args.append(f"agency={json.dumps(q.agency)}")
    return f"stats_data({', '.join(args)})"


def tool_call(name: str, args: list[Any], kwargs: dict[str, Any]) -> str:
    """A tool call as text: positional arguments, then name=value pairs (None values left out)."""
    parts = [json.dumps(a, ensure_ascii=False) for a in args]
    parts += [f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in kwargs.items() if v is not None]
    return f"{name}({', '.join(parts)})"


def citation_for(
    office: str,
    owner: str,
    dataset_id: str,
    title: str,
    updated: str,
    url: str,
    licence: str,
    choice: str,
    call: str,
    retrieved: date | None = None,
) -> str:
    """The block that ends every data answer: source, link, licence, how the dataset was chosen, the call."""
    got = (retrieved or today()).isoformat()
    upd = f"updated {updated}" if updated else f"updated: {NOT_STATED}"
    return "\n".join(
        [
            f'source: {office} ({owner}) · dataset {dataset_id} "{title}"',
            f"        · {upd} · retrieved {got}",
            f"        · {url}",
            f"        · licence: {licence or NOT_STATED}",
            choice,
            f"query: {call}",
        ]
    )


def citation(t: DataTable, q: DataQuery, choice: str, retrieved: date | None = None) -> str:
    """The citation block of a statistics table, with the query that reproduces it."""
    return citation_for(
        t.office,
        t.owner,
        t.dataset_id,
        t.title,
        t.updated,
        t.page_url,
        t.licence,
        choice,
        query_call(_effective(t, q)),
        retrieved,
    )


def meta_lines(t: DataTable) -> list[str]:
    """The definition, unit/scale/price basis/frequency and fixed lines of the text (the view shows the same)."""
    out = [
        f"definition: {t.definition or NOT_STATED}",
        f"unit: {t.unit or NOT_STATED} · scale: {t.scale or NOT_STATED} · "
        f"price basis: {t.price_basis or NOT_STATED} · frequency: {t.frequency or NOT_STATED}",
    ]
    if t.fixed:
        out.append(
            "fixed: " + "; ".join(cell(f"{d}={c} ({lab})" if lab and lab != c else f"{d}={c}") for d, c, lab in t.fixed)
        )
    return out


def rows_lines(t: DataTable, limit: int) -> list[str]:
    """'rows: n of N' and, when the table was cut, the note that says so."""
    out = [f"rows: {len(t.rows)} of {max(t.total_rows, len(t.rows))}"]
    if t.total_rows > len(t.rows):
        out.append(f"# cut at limit={limit}; raise limit or narrow filters")
    return out


def render(t: DataTable, q: DataQuery, choice: str) -> str:
    """The shared text layout: header, metadata lines, fixed, keys, the table, flags, row count, notes, citation."""
    head = f"{t.dataset_id}: {t.title} · {t.office}" + (f" · updated {t.updated}" if t.updated else "")
    out = [head, *meta_lines(t)]
    out.append(
        f"keys: {', '.join(t.dims) or 'none (a single value)'}   (one row per key; join other datasets on these)"
    )
    geo_dims = [d for d in t.dims if any(d in (r.get("levels") or {}) for r in t.rows)]
    cols = []
    for d in t.dims:
        cols.append(d)
        if d != "period":
            cols.append(f"{d}_label")
        if d in geo_dims:
            cols.append("geo_level" if len(geo_dims) == 1 else f"{d}_level")
    out.append("|".join(cell(c) for c in [*cols, "value", "flag"]))
    for r in t.rows:
        cells = []
        for d in t.dims:
            cells.append(r["codes"].get(d, ""))
            if d != "period":
                cells.append(r["labels"].get(d, ""))
            if d in geo_dims:
                cells.append((r.get("levels") or {}).get(d, ""))
        v = r.get("value")
        out.append("|".join(cell(c) for c in [*cells, "" if v is None else fmt_value(v), r.get("flag", "")]))
    used = sorted({r.get("flag", "") for r in t.rows if r.get("flag")})
    if used:
        out.append(
            "flags: " + "; ".join(f"{f} = {t.flag_legend.get(f) or 'not explained by the office'}" for f in used)
        )
    out += rows_lines(t, q.limit)
    out += t.notes
    out.append(citation(t, q, choice))
    return "\n".join(out)
