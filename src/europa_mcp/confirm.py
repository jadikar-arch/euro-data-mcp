"""Confirmation tokens: proof that the user chose the data, checked by the server.

A token is `base64url(json{version, scope, channel, at}).hex-hmac-sha256[:32]`, valid 24 h. The scope is the
DATASET the user confirmed: `stats:<country>:<dataset id>` for a statistics table, `<tool>:<id>` in another
source. Years, filters, measures and paging are not part of it: one confirmation covers every call on that
dataset. Tokens of another payload version (the older per-query ones) are refused.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from .common import UserError, setting
from .stats import DataQuery, Dimension
from .table import frequency_of, in_period_range, normalize_period, one_frequency

VALID_FOR = timedelta(hours=24)
TOKEN_VERSION = 2  # 1 = per-query scopes (no longer accepted)
MIN_KEY_BYTES = 32
Channel = Literal["card", "pop-up"]
_random_key = secrets.token_bytes(32)


@dataclass
class Confirmed:
    channel: Channel
    at: datetime
    scope: str  # "stats:<country>:<dataset>" or "<tool>:<id>"


def required() -> bool:
    """The check is on unless EUROPA_REQUIRE_CONFIRMATION=0."""
    return setting("REQUIRE_CONFIRMATION") != "0"


def _key() -> bytes:
    key = setting("CONFIRM_KEY").encode()
    if not key:
        return _random_key
    if len(key) < MIN_KEY_BYTES:
        raise UserError(f"EUROPA_CONFIRM_KEY must be at least {MIN_KEY_BYTES} bytes.")
    return key


def _mac(body: str) -> str:
    return hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()[:32]


def _seal(data: object) -> str:
    body = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{body}.{_mac(body)}"


def _open(token: str | None) -> Any:
    """The data of a sealed string, or None if it is not genuine (forged, edited, not ASCII, empty)."""
    if not token or token.count(".") != 1 or not token.isascii():
        return None
    body, mac = token.split(".")
    if not hmac.compare_digest(mac.encode(), _mac(body).encode()):
        return None
    try:
        return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except ValueError:
        return None


def seal(data: object, purpose: str) -> str:
    """Signed request state, tagged with what it is for: a client cannot edit it or hand it to another step."""
    return _seal({"p": purpose, "v": data})


def unseal(state: str | None, purpose: str) -> Any:
    got = _open(state)
    return got["v"] if isinstance(got, dict) and got.get("p") == purpose else None


# Card nonces: a data card carries one in its button's arguments (never in the text the model sees);
# record_answer needs it, checks the datasets are the card's, and it works once.
NONCE_TTL = timedelta(minutes=30)
_used: dict[str, float] = {}


def card_nonce(kind: str, targets: list[str], now: datetime | None = None) -> str:
    at = int((now or datetime.now(UTC)).timestamp())
    return _seal({"k": kind, "d": sorted(set(targets)), "t": at, "r": secrets.token_hex(8)})


def use_nonce(nonce: str | None, kind: str, targets: list[str], now: datetime | None = None) -> bool:
    """True once for a genuine, fresh nonce of this kind that covers every target."""
    data = _open(nonce)
    clock = (now or datetime.now(UTC)).timestamp()
    for k in [k for k, exp in _used.items() if exp < clock]:
        del _used[k]
    try:
        ok = (
            data["k"] == kind and set(targets) <= set(data["d"]) and 0 <= clock - data["t"] <= NONCE_TTL.total_seconds()
        )
    except (TypeError, KeyError):
        return False
    if not ok or nonce in _used:
        return False
    _used[nonce] = clock + NONCE_TTL.total_seconds()
    return True


def issue(scope: str, channel: str, now: datetime | None = None) -> str:
    at = (now or datetime.now(UTC)).astimezone(UTC)
    return _seal({"v": TOKEN_VERSION, "s": scope, "c": channel, "t": int(at.timestamp())})


def check(token: str | None, scope: str, now: datetime | None = None) -> Confirmed | None:
    """The confirmation if the token is genuine, fresh and for exactly this dataset scope; else None."""
    data = _open(token)
    try:
        if data["v"] != TOKEN_VERSION:
            return None
        at = datetime.fromtimestamp(int(data["t"]), UTC)
        found, channel = str(data["s"]), str(data["c"])
    except (ValueError, KeyError, TypeError):
        return None
    age = (now or datetime.now(UTC)) - at
    if found != scope or channel not in ("card", "pop-up") or not timedelta(minutes=-5) <= age <= VALID_FOR:
        return None
    return Confirmed(channel, at, scope)  # type: ignore[arg-type]


def choice_line(c: Confirmed | None) -> str:
    """The citation's 'dataset choice:' line."""
    if c is None:
        if not required():
            return "dataset choice: check turned off (developer setting)"
        return "dataset choice: not confirmed by the user in the app"
    return f"dataset choice: confirmed by the user ({c.channel}), {c.at.astimezone(UTC):%Y-%m-%d %H:%M}"


# --- the periods and values a query selects (round 2's presets and summary) --------------------------------------------


def _fold(s: object) -> str:
    return str(s).strip().casefold()


def period_codes(dims: list[Dimension]) -> list[str]:
    """The time codes of a dataset, oldest first."""
    t = next((d for d in dims if d.kind == "time"), None)
    return sorted(c for c, _ in t.codes) if t else []


def _time_dim(dims: list[Dimension]) -> Dimension | None:
    return next((d for d in dims if d.kind == "time"), None)


def freq_codes(dims: list[Dimension]) -> list[str]:
    """The time codes of ONE frequency, oldest first: annual if the table has annual periods, else the newest
    period's frequency (the rule `last_n` and the default period follow). Every code when none is recognised."""
    codes = period_codes(dims)
    by = {normalize_period(c): c for c in codes}
    same, _ = one_frequency(list(by))
    return sorted(by[p] for p in same) or codes


def is_mixed(dims: list[Dimension]) -> bool:
    """Does the time dimension mix frequencies (years, quarters, months)? Then since/until span them all."""
    norm = {normalize_period(c) for c in period_codes(dims)}
    return len(one_frequency(list(norm))[0]) < len({p for p in norm if frequency_of(p)})


def codes_between(codes: list[str], since: str | None, until: str | None) -> list[str]:
    """The codes within since..until, compared as normalised periods (as the connectors do)."""
    return [c for c in codes if in_period_range(normalize_period(c), since, until)]


def pick_periods(dims: list[Dimension], last_n: int | None, since: str | None, until: str | None) -> list[str]:
    """The periods a data call selects: last N (of one frequency), else since..until (every frequency in the
    range when the table mixes them, as the office's connector does), else the latest."""
    one = freq_codes(dims)
    if last_n is not None:
        return one[-max(int(last_n), 1) :]
    if not since and not until:
        return one[-1:]
    if is_mixed(dims):
        return [c for c in period_codes(dims) if in_period_range(normalize_period(c), since, until)]
    return codes_between(one, since, until)


def with_periods(q: DataQuery, dims: list[Dimension], picked: list[str]) -> DataQuery:
    """`q` selecting exactly `picked`: since/until, or - where the table mixes frequencies, so that since/until
    would also return the others - the time dimension's own filter."""
    t = _time_dim(dims)
    if t is not None and is_mixed(dims):
        return replace(q, filters={**q.filters, t.id: sorted(picked)}, last_n=None, since=None, until=None)
    return replace(q, last_n=None, since=picked[0], until=picked[-1])


def resolve_dims(q: DataQuery, dims: list[Dimension]) -> DataQuery:
    """The query with dimension ids and values as codes (code in any case, else label), and the period as
    since/until real time codes. Values nothing matches stay as given (the data call reports them)."""
    by_key = {_fold(d.id): d for d in dims} | {
        _fold(d.label): d for d in dims if _fold(d.label) not in {_fold(x.id) for x in dims}
    }
    filters: dict[str, list[str]] = {}
    for key, values in q.filters.items():
        d = by_key.get(_fold(key))
        if d is None:
            if values:
                filters[_fold(key)] = sorted({str(v).strip() for v in values})
            continue
        codes = {_fold(c): c for c, _ in d.codes}
        labels = {_fold(label): c for c, label in d.codes}
        got = {str(v) if v == "*" else codes.get(_fold(v)) or labels.get(_fold(v)) or str(v).strip() for v in values}
        if got:
            filters[d.id] = sorted(got)
    q = replace(q, filters=filters)
    t = _time_dim(dims)
    if t is not None and t.id in filters:  # the periods are named as a filter already
        return replace(q, last_n=None, since=None, until=None)
    picked = pick_periods(dims, q.last_n, q.since, q.until)
    return with_periods(q, dims, picked) if picked else q


DEFAULT_AGENCY = {"estat", "eurostat"}


def scope_of(q: DataQuery) -> str:
    """The dataset a statistics query reads: country and table id (and the agency, where it picks another table)."""
    ag = _fold(q.agency or "")
    agency = f"|agency={ag}" if ag and ag not in DEFAULT_AGENCY else ""  # the default office (Eurostat) is no agency
    return f"stats:{_fold(q.country)}:{_fold(q.dataset_id)}{agency}"


# --- the check on the data tools -----------------------------------------------------------------

REFUSAL = "Dataset not confirmed by the user. Call find_data (or ask_user with the dataset) and let the user choose."
ROUND_TWO = (
    'Then run round 2: ask_user(questions=[{"id": "data", "kind": "data" (statistics tables, with country) or '
    '"dataset" (with tool), "datasets": [the chosen dataset]}]) and pass the returned confirmation unchanged.'
)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def tool_scope(tool: str, ident: str | None) -> str:
    """The scope of a non-statistics data tool, normalised here so round 2's raw id and the tool's own argument
    agree: `<tool>:<id>` with the id stripped, without slashes, `api/` (agri) or `api/v2/` (ep_query), casefolded.
    ep_votes: the id is the sitting date (YYYY-MM-DD), so one confirmed day does not unlock another.
    ep_meps: one dataset (the current MEPs; its filters only narrow it), so one tool-wide scope."""
    key = str(ident or "").strip().strip("/")
    if tool == "ep_meps":
        key = tool
    elif tool == "ep_votes":
        if not _DATE.fullmatch(key):
            raise UserError("ep_votes needs the sitting day as its id (YYYY-MM-DD).")
    elif tool == "agri_data":
        key = key[4:] if key.lower().startswith("api/") else key
    elif tool == "ep_query":
        key = key[7:] if key.lower().startswith("api/v2/") else key
    return f"{tool}:{key}".casefold()


def refusal() -> str:
    return f"{REFUSAL} {ROUND_TWO}"


def _can_ask(ctx: Any) -> bool:
    from .ask import can_elicit, can_show_card  # lazy: ask imports confirm

    return can_show_card(ctx) or can_elicit(ctx)


def _decide(ctx: Any, got: Confirmed | None) -> tuple[str, str | None]:
    if got is None and _can_ask(ctx):
        return "", refusal()
    return choice_line(got), None


def gate(ctx: Any, token: str | None, scope: str) -> tuple[str, str | None]:
    """(the 'dataset choice:' line, the refusal): the refusal is set for an app that can ask the user and has no
    valid confirmation of exactly this scope; the tool then returns it instead of data."""
    return (choice_line(None), None) if not required() else _decide(ctx, check(token, scope))


def gate_query(ctx: Any, token: str | None, q: DataQuery) -> tuple[str, str | None]:
    """The same for a statistics query (the token must be for this query's dataset)."""
    return gate(ctx, token, scope_of(q))
