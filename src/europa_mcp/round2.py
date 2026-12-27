"""Round 2: the server-built data confirmation (card, pop-up) and the tokens it mints.

The model only names the datasets (and may pre-select); every option offered here comes from the office's own
dimensions: real years, units and breakdowns. Details are loaded lazily: for several alternative datasets
nothing is described until the user has picked one (CBS code lists are big); a single dataset, or the datasets
of a combination (each is confirmed), are described concurrently when the card is built.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Any

import mcp.types as mcp_types
from prefab_ui.actions.mcp import CallTool, SendMessage
from prefab_ui.app import PrefabApp
from prefab_ui.components import (
    Button,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    Column,
    Input,
    Radio,
    RadioGroup,
    Select,
    SelectOption,
    Text,
)
from pydantic import BaseModel, Field

from . import confirm
from .common import UserError
from .stats import DataQuery, Dimension, get
from .table import query_call, tool_call

MAX_DATASETS = 5
MAX_POPUP_VALUES = 8  # a breakdown with more values is not asked in a pop-up
MAX_CARD_VALUES = 60
MAX_CARD_PERIODS = 200
PRESETS = {"latest": 1, "last_5": 5, "last_10": 10, "all": None}
PASS_NOTE = (
    "# Pass each confirmation unchanged on exactly that call. Other years, filters or another dataset: "
    "the user must confirm again."
)


class Declined(Exception):  # noqa: N818 - the user closed or declined a form
    pass


DAY_TITLE = "Sitting day (YYYY-MM-DD)"
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def needs_day(r: DatasetRef) -> bool:
    """ep_votes is confirmed per sitting day; a row without one (the find_data row) asks the user for it."""
    return r.tool == "ep_votes" and not DAY.fullmatch(r.dataset_id.strip())


def bad_day(items: list[AnswerItem]) -> bool:
    """An ep_votes answer without a valid sitting day (checked before the card's single-use nonce is spent)."""
    return any(i.tool == "ep_votes" and not DAY.fullmatch(i.day.strip() or i.dataset_id.strip()) for i in items)


def day_request() -> mcp_types.ElicitRequest:
    schema = {"type": "object", "required": ["value"], "properties": {"value": {"type": "string", "title": DAY_TITLE}}}
    return mcp_types.ElicitRequest(params=mcp_types.ElicitRequestFormParams(message=DAY_TITLE, requested_schema=schema))


class DatasetRef(BaseModel):
    country: str = ""  # kind="data": the statistics office (country code)
    dataset_id: str
    title: str = ""
    tool: str = ""  # kind="dataset": the tool that reads it (dataeu_preview, agri_data, ...)
    agency: str | None = None
    preselect: dict[str, list[str]] = Field(default_factory=dict)  # {dimension: [codes]} the question needs
    period: str = ""  # the years the dataset covers, if known (shown when the user picks)


class AnswerItem(BaseModel):
    """What the card sends back for one dataset."""

    country: str = ""
    dataset_id: str
    title: str = ""
    tool: str = ""
    agency: str | None = None
    filters: dict[str, list[str]] = Field(default_factory=dict)
    years: str = "latest"  # a preset, unless since/until are set
    since: str = ""
    until: str = ""
    day: str = ""  # ep_votes: the sitting day the user typed (its identity)


@dataclass
class Plan:
    idx: int
    ref: DatasetRef
    title: str = ""
    dims: list[Dimension] | None = None  # None: not described (lazy)


@dataclass
class Fld:
    key: str
    title: str
    options: list[str]
    values: dict[str, list[str]]  # option → codes (a dimension) or [preset]
    dim: str = ""  # dimension id, "" for the years


def target_of(country: str, tool: str, dataset_id: str) -> str:
    """Who a card or token is for: '<tool or country>:<dataset id>'."""
    return f"{tool or country}:{dataset_id}".casefold()


def ref_label(n: int, r: DatasetRef) -> str:
    where = f"{r.country} · {r.dataset_id}" if r.country else f"{r.tool} {r.dataset_id}"
    return f"{n}. {r.title or r.dataset_id} ({where}{f'; {r.period}' if r.period else ''})"


def frequency(codes: list[str]) -> str:
    """The frequency the latest period code shows (annual, half-yearly, quarterly, monthly, weekly, daily)."""
    c = codes[-1] if codes else ""
    for pattern, name in (
        (r"\d{4}", "annual"),
        (r"\d{4}[-_ ]?[SH]\d", "half-yearly"),
        (r"\d{4}[-_ ]?Q\d", "quarterly"),
        (r"\d{4}[-_ ]?M?\d{2}", "monthly"),
        (r"\d{4}[-_ ]?W\d{2}", "weekly"),
        (r"\d{4}-\d{2}-\d{2}|\d{8}", "daily"),
    ):
        if re.fullmatch(pattern, c):
            return name
    return "not stated by the office"


async def load(refs: list[DatasetRef], idxs: list[int]) -> list[Plan]:
    """Describe the chosen datasets concurrently (each connector caches what it loads)."""
    got = await asyncio.gather(*(get(refs[i].country).dimensions(refs[i].dataset_id, refs[i].agency) for i in idxs))
    return [Plan(i, refs[i], refs[i].title or t, dims) for i, (t, dims) in zip(idxs, got, strict=True)]


def code_of(d: Dimension, value: str) -> str | None:
    v = str(value).strip().casefold()
    return next((c for c, label in d.codes if c.casefold() == v or label.casefold() == v), None)


def preselected(d: Dimension, ref: DatasetRef) -> list[str]:
    """What the model pre-selected for this dimension (named by its id or label, any case)."""
    names = {d.id.casefold(), d.label.casefold()}
    return next((v for k, v in ref.preselect.items() if k.strip().casefold() in names), [])


def initial(d: Dimension, ref: DatasetRef) -> list[str]:
    """The model's pre-selection (codes that exist), else the total, else the first code."""
    pre = preselected(d, ref)
    codes = [c for c in (code_of(d, v) for v in pre) if c]
    return codes or ([d.total] if d.total else [d.codes[0][0]] if d.codes else [])


def has_total(d: Dimension) -> bool:
    return bool(d.total) and d.total in {c for c, _ in d.codes}


def open_default(d: Dimension, ref: DatasetRef) -> list[str]:
    """The codes a query must name for a dimension, so that it runs as confirmed on every office: the model's
    pre-selection, else the total, else - only where the office refuses to guess (`required`) - the first value.
    [] when the office aggregates it itself or leaves every value in."""
    if d.kind == "measure" or preselected(d, ref):
        return initial(d, ref)
    if has_total(d):
        return [d.total]  # type: ignore[list-item]
    if d.required and len(d.codes) > 1:
        return [d.codes[0][0]]
    return []


def value_label(d: Dimension, code: str) -> str:
    label = dict(d.codes).get(code, "")
    return f"{code} – {label}" + (" (total)" if code == d.total else "") if label and label != code else code


# --- items → tokens --------------------------------------------------------------------------------


def query_for(item: AnswerItem, dims: list[Dimension]) -> DataQuery:
    filters = {d: [v for v in vals if str(v).strip()] for d, vals in item.filters.items()}
    filters = {d: v for d, v in filters.items() if v}
    q = DataQuery(item.country, item.dataset_id, filters, agency=item.agency)
    codes = confirm.period_codes(dims)
    if item.since or item.until:  # a range: the missing end is the first / last period
        q.since, q.until = item.since or (codes[0] if codes else None), item.until or (codes[-1] if codes else None)
    elif item.years in PRESETS and PRESETS[item.years] is not None:
        q.last_n = PRESETS[item.years]
    elif item.years == "all" and codes:
        q.since, q.until = codes[0], codes[-1]
    return q


async def mint(kind: str, items: list[AnswerItem], channel: str, dims: list[list[Dimension]] | None = None) -> str:
    """The confirmed call lines with their tokens (one per dataset); `dims` when already loaded."""
    if not items:
        raise UserError("nothing to record: no dataset was chosen.")
    lines = []
    if kind == "dataset":
        for it in items:
            if not it.tool or not it.dataset_id:
                raise UserError("a dataset answer needs tool and dataset_id.")
            ident = (it.day.strip() or it.dataset_id) if it.tool == "ep_votes" else it.dataset_id
            if it.tool == "ep_votes" and not DAY.fullmatch(ident.strip()):
                raise UserError("ep_votes needs the sitting day as YYYY-MM-DD.")
            tok = confirm.issue(confirm.tool_scope(it.tool, ident), channel)
            lines.append(f"confirmed: {tool_call(it.tool, [ident], {})} confirmation={tok}")
        return "\n".join([*lines, PASS_NOTE])
    if dims is None:
        refs = [DatasetRef(country=i.country, dataset_id=i.dataset_id, agency=i.agency) for i in items]
        dims = [p.dims or [] for p in await load(refs, list(range(len(refs))))]
    for it, ds in zip(items, dims, strict=True):
        q = confirm.resolve_dims(query_for(it, ds), ds)
        lines.append(f"confirmed: {query_call(q)} confirmation={confirm.issue(confirm.scope_of(q), channel)}")
    return "\n".join([*lines, PASS_NOTE])


# --- pop-up forms ------------------------------------------------------------------------------------


def fields_for(p: Plan, w: dict[str, str]) -> list[Fld]:
    """The second form of a dataset: years preset, then every breakdown with 2-8 values (first option = the
    model's pre-selection or the total); bigger ones keep the pre-selection (or the total) unasked."""
    pre = [w["latest"], w["last_5"], w["last_10"], w["all"]]
    out = [Fld(f"y{p.idx}", f"{w['years']} ({p.title})", pre, dict(zip(pre, [[k] for k in PRESETS], strict=True)))]
    for d in p.dims or []:
        first = open_default(d, p.ref) if d.kind != "time" else []
        if not first or not 2 <= len(d.codes) <= MAX_POPUP_VALUES:
            continue
        opts: dict[str, list[str]] = {}
        if len(first) > 1:
            opts["; ".join(first)] = first
        for c in first[:1] if len(first) == 1 else [c for c, _ in d.codes]:
            opts[value_label(d, c)] = [c]
        for c, _ in d.codes:
            opts.setdefault(value_label(d, c), [c])
        out.append(Fld(f"d{p.idx}_{d.id}", f"{d.label or d.id} ({p.title})", list(opts), opts, d.id))
    return out


def item_from(p: Plan, answers: dict[str, list[str]]) -> AnswerItem:
    """The AnswerItem of the form answers (key → codes); unasked dimensions keep the model's pre-selection."""
    filters = {k: list(v) for k, v in p.ref.preselect.items() if v}
    for key, codes in answers.items():
        if key.startswith(f"d{p.idx}_"):
            filters[key.split("_", 1)[1]] = codes
    for d in p.dims or []:  # not asked (too many values): still explicit, so the query runs as confirmed
        if d.kind != "time" and d.id not in filters and not preselected(d, p.ref) and (dflt := open_default(d, p.ref)):
            filters[d.id] = dflt
    return AnswerItem(
        country=p.ref.country, dataset_id=p.ref.dataset_id, agency=p.ref.agency, filters=filters,
        years=(answers.get(f"y{p.idx}") or ["latest"])[0],
    )  # fmt: skip


def pick_options(refs: list[DatasetRef]) -> list[str]:
    return [ref_label(n, r) for n, r in enumerate(refs, 1)]


def chosen_index(answer: str, refs: list[DatasetRef]) -> int:
    head = str(answer).split(".", 1)[0]
    if not head.isdigit() or not 1 <= int(head) <= len(refs):
        raise Declined
    return int(head) - 1


async def popup(ctx: Any, kind: str, refs: list[DatasetRef], combine: bool, w: dict[str, str]) -> str:
    """Older protocol: dataset first (when several alternatives), then each field, in the same call."""

    async def ask_day() -> str:
        for _ in range(2):  # a bad date is asked once more, then it is declined
            try:
                res = await ctx.elicit(DAY_TITLE, str, response_title=DAY_TITLE)
            except Exception as e:  # noqa: BLE001
                raise Declined from e
            if getattr(res, "action", "") != "accept":
                raise Declined
            day = str(getattr(res, "data", "")).strip()
            if DAY.fullmatch(day):
                return day
        raise Declined

    async def ask(title: str, options: list[str]) -> str:
        try:
            res = await ctx.elicit(title, options, response_title=title[:60])
        except Exception as e:  # noqa: BLE001 - the client refused or failed
            raise Declined from e
        if getattr(res, "action", "") != "accept":
            raise Declined
        return str(getattr(res, "data", ""))

    idxs = list(range(len(refs)))
    if len(refs) > 1 and not combine:
        idxs = [chosen_index(await ask(f"{w['dataset']}?", pick_options(refs)), refs)]
    if kind == "dataset":
        r = refs[idxs[0]]
        day = await ask_day() if needs_day(r) else ""
        return await mint(kind, [AnswerItem(dataset_id=r.dataset_id, tool=r.tool, day=day)], "pop-up")
    items, loaded = [], await load(refs, idxs)
    for p in loaded:
        answers = {f.key: f.values[await ask(f.title, f.options)] for f in fields_for(p, w)}
        items.append(item_from(p, answers))
    return await mint(kind, items, "pop-up", [p.dims or [] for p in loaded])


def field_request(f: Fld) -> mcp_types.ElicitRequest:
    schema = {
        "type": "object",
        "required": ["value"],
        "properties": {"value": {"type": "string", "title": f.title, "enum": f.options}},
    }
    return mcp_types.ElicitRequest(params=mcp_types.ElicitRequestFormParams(message=f.title, requested_schema=schema))


def accepted(res: Any) -> str:
    if getattr(res, "action", "") != "accept":
        raise Declined
    return str((getattr(res, "content", None) or {}).get("value", ""))


async def fields_request(
    refs: list[DatasetRef], idxs: list[int], w: dict[str, str], extra: dict[str, Any] | None = None
) -> mcp_types.InputRequiredResult:
    """One request with every field of the chosen datasets; the state remembers which (and `extra`)."""
    plans = await load(refs, idxs)
    reqs = {f.key: field_request(f) for p in plans for f in fields_for(p, w)}
    return mcp_types.InputRequiredResult(
        input_requests=reqs, request_state=confirm.seal({**(extra or {}), "idxs": idxs}, "round2")
    )


def day_ask(n: int) -> mcp_types.InputRequiredResult:
    return mcp_types.InputRequiredResult(
        input_requests={"day": day_request()}, request_state=confirm.seal({"n": n}, "round2")
    )


async def modern(
    ctx: Any, kind: str, refs: list[DatasetRef], combine: bool, w: dict[str, str]
) -> mcp_types.InputRequiredResult | str:
    """2026-07-28 protocol: round 1 asks the dataset (several alternatives) or goes straight to the fields;
    the dataset's fields are asked in one request, the next call mints. State carries the dataset index."""
    responses = getattr(ctx, "input_responses", None) or {}
    state = (confirm.unseal(ctx.request_state, "round2") or {}) if responses else {}
    pick = len(refs) > 1 and not combine

    if not responses:
        if kind == "dataset" and not pick and needs_day(refs[0]):
            return day_ask(0)
        if pick or kind == "dataset":
            req = field_request(Fld("dataset", f"{w['dataset']}?", pick_options(refs), {}))
            return mcp_types.InputRequiredResult(input_requests={"dataset": req})
        return await fields_request(refs, list(range(len(refs))), w)
    try:
        if "day" in responses:
            n = int(state.get("n", 0))
            day = accepted(responses["day"]).strip()
            if not DAY.fullmatch(day):
                return day_ask(n)  # ask again
            r = refs[n]
            return await mint(kind, [AnswerItem(dataset_id=r.dataset_id, tool=r.tool, day=day)], "pop-up")
        if "dataset" in responses:
            n = chosen_index(accepted(responses["dataset"]), refs)
            if kind == "dataset":
                r = refs[n]
                if needs_day(r):
                    return day_ask(n)
                return await mint(kind, [AnswerItem(dataset_id=r.dataset_id, tool=r.tool)], "pop-up")
            return await fields_request(refs, [n], w)
        idxs = state.get("idxs") or []
        items, loaded = [], await load(refs, idxs)
        for p in loaded:
            answers = {}
            for f in fields_for(p, w):
                if f.key not in responses:
                    raise Declined
                answers[f.key] = f.values[accepted(responses[f.key])]
            items.append(item_from(p, answers))
        return await mint(kind, items, "pop-up", [p.dims or [] for p in loaded])
    except (Declined, KeyError):
        raise Declined from None


# --- the card ----------------------------------------------------------------------------------------


def tx(s: str) -> str:
    return str(s).replace("'", "’").replace("{{", "{ {")


def lookup_expr(var: str, pairs: list[tuple[str, str]]) -> str:
    """A template expression that shows the label of the selected code."""
    if len(pairs) > 12:
        return var
    expr = var
    for c, label in reversed(pairs):
        expr = f"{var} == '{tx(c)}' ? '{tx(label)}' : {expr}"
    return expr


def card(kind: str, refs: list[DatasetRef], plans: list[Plan], combine: bool, w: dict[str, str], title: str | None):
    """One card. Alternatives: only the dataset radio (the button returns the next card for the one picked).
    Otherwise per dataset years, type and breakdowns, and a confirm that mints. The button's arguments carry a
    nonce bound to these datasets (record_answer needs it); it is never in the text the model reads."""
    alternatives = kind == "data" and len(refs) > 1 and not combine
    action = "pick" if alternatives else kind
    nonce = confirm.card_nonce(action, [target_of(r.country, r.tool, r.dataset_id) for r in refs])
    state: dict[str, Any] = {"ds": "0"}
    items: list[dict[str, Any]] = []
    with PrefabApp(css_class="p-4") as app:
        with Card():
            if title:
                with CardHeader():
                    CardTitle(title)
            with CardContent():
                with Column(gap=5):
                    if alternatives or kind == "dataset":
                        Text(f"{w['dataset']}?", css_class="font-medium")
                        with RadioGroup(name="ds"):
                            for n, r in enumerate(refs):
                                Radio(option=str(n), label=ref_label(n + 1, r))
                    if kind == "dataset":
                        items = []
                        for n, r in enumerate(refs):
                            items.append({"tool": r.tool, "dataset_id": r.dataset_id})
                            if needs_day(r):
                                state[f"day_{n}"] = ""
                                Input(name=f"day_{n}", placeholder=DAY_TITLE, required=len(refs) == 1)
                                items[-1]["day"] = f"{{{{ day_{n} }}}}"
                    elif alternatives:
                        items = [
                            {"country": r.country, "dataset_id": r.dataset_id, "title": r.title, "agency": r.agency,
                             "filters": {k: v for k, v in r.preselect.items() if v}}
                            for r in refs
                        ]  # fmt: skip
                    else:
                        items = [dataset_block(p, state, w) for p in plans]
                    Button(
                        w["confirm"],
                        on_click=CallTool(
                            "record_answer",
                            arguments={
                                "kind": action,
                                "pick": "{{ ds }}" if alternatives or kind == "dataset" else "",
                                "items": items,
                                "nonce": nonce,
                            },
                            on_success=SendMessage("{{ $result }}"),
                        ),
                    )
    app.state = state
    return app


def dataset_block(p: Plan, state: dict[str, Any], w: dict[str, str]) -> dict[str, Any]:
    """Components of one dataset (inside the open card) and its record_answer item."""
    i = p.idx
    ref, dims = p.ref, p.dims
    codes = confirm.period_codes(dims or [])
    item: dict[str, Any] = {"country": ref.country, "dataset_id": ref.dataset_id, "agency": ref.agency}
    state[f"y_{i}"] = "latest"
    labels = (w["latest"], w["last_5"], w["last_10"], w["all"])
    with Column(gap=2):
        Text(p.title or ref.dataset_id, css_class="font-medium")
        Text(w["years"])
        with RadioGroup(name=f"y_{i}"):
            for key, label in zip(PRESETS, labels, strict=True):
                Radio(option=key, label=label)
        item["years"] = f"{{{{ y_{i} }}}}"
        if codes:
            shown = codes[-MAX_CARD_PERIODS:]
            for kind_, name in (("from", f"f_{i}"), ("to", f"t_{i}")):
                state[name] = ""
                with Select(placeholder=w["from_opt" if kind_ == "from" else "to_opt"], name=name):
                    for c in shown:
                        SelectOption(value=c, label=c)
            item["since"], item["until"] = f"{{{{ f_{i} }}}}", f"{{{{ t_{i} }}}}"
        filters: dict[str, list[str]] = {}
        parts: list[str] = []
        factor = 1  # values per period: the product of every pinned and open dimension's size
        for j, d in enumerate(dims or []):
            if d.kind == "time":
                continue
            label = d.label or d.id
            pre = open_default(d, ref)
            choose = d.kind == "measure" or bool(preselected(d, ref)) or (len(pre) == 1 and pre != [d.total])
            if choose and len(pre) == 1 and 2 <= len(d.codes) <= MAX_CARD_VALUES:
                name = f"s_{i}_{j}"
                state[name] = pre[0]
                Text(label)
                with Select(name=name):
                    for c, lab in d.codes:
                        SelectOption(value=c, label=value_label(d, c) if lab else c)
                filters[d.id] = [f"{{{{ {name} }}}}"]
                parts.append("{{ " + lookup_expr(name, d.codes) + " }}")
            elif pre:  # named in the query: the total, or several codes, or too many values to offer
                filters[d.id] = pre
                factor *= len(pre)
                parts.append(
                    f"{label}: total"
                    if pre == [d.total]
                    else f"{label}: {len(pre)} values"
                    if len(pre) > 1
                    else f"{label}: {pre[0]}"
                )
            elif d.eliminable or d.total:  # left out: the office aggregates it
                parts.append(f"{label}: total (eliminated by the office)")
            elif len(d.codes) > 1:  # left out: every value comes back
                factor *= len(d.codes)
                parts.append(f"{label}: all {len(d.codes)} values")
        item["filters"] = filters if dims is not None else {k: v for k, v in ref.preselect.items() if v}
        n = len(codes)
        rows_expr = (
            f"y_{i} == 'latest' ? {factor} : y_{i} == 'last_5' ? {min(5, n) * factor} : "
            f"y_{i} == 'last_10' ? {min(10, n) * factor} : {n * factor}"
        )
        span = (
            "{{ "
            + f"f_{i} ? f_{i} : "
            + lookup_expr(f"y_{i}", list(zip(PRESETS, labels, strict=True)))
            + " }}"
            + (f"{{{{ t_{i} ? '–' : '' }}}}{{{{ t_{i} }}}}" if codes else "")
        )
        rows = [f"{w['about']} {{{{ (f_{i} && t_{i}) ? '…' : ({rows_expr}) }}}} {w['rows']}"] if codes else []
        Text(
            f"{w['you_will_get']}: " + ", ".join([*parts, span, frequency(codes), *rows]),
            css_class="text-sm text-muted-foreground",
        )
    return item
