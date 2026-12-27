"""Confirmation tokens: proof that the user chose the data, checked by the server.

A token is `base64url(json{scope, channel, at}).hex-hmac-sha256[:32]`, valid 24 h. The scope is the query the
user confirmed (`canonical`: codes resolved through the office's own dimensions, periods as real time codes,
so equal queries agree whatever the order, case, labels or `last_n` vs `since/until`) or `"<tool>:<id>"` for a
dataset picked in a non-statistics source.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Literal

from .common import UserError, setting
from .stats import DataQuery, Dimension, get

VALID_FOR = timedelta(hours=24)
MIN_KEY_BYTES = 32
Channel = Literal["card", "pop-up"]
_random_key = secrets.token_bytes(32)


@dataclass
class Confirmed:
    channel: Channel
    at: datetime
    scope: str  # DataQuery canonical form, or "<tool>:<id>"


Confirmation = Confirmed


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


def issue(scope: str, channel: str, now: datetime | None = None) -> str:
    at = (now or datetime.now(UTC)).astimezone(UTC)
    payload = json.dumps({"s": scope, "c": channel, "t": int(at.timestamp())}, separators=(",", ":"))
    body = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    return f"{body}.{_mac(body)}"


sign = issue


def check(token: str | None, scope: str, now: datetime | None = None) -> Confirmed | None:
    """The confirmation if the token is genuine, fresh and for exactly this scope; else None."""
    if not token or token.count(".") != 1:
        return None
    body, mac = token.split(".")
    if not hmac.compare_digest(mac, _mac(body)):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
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


# --- the query the user confirmed, in one normal form --------------------------------------------


def _fold(s: object) -> str:
    return str(s).strip().casefold()


def period_codes(dims: list[Dimension]) -> list[str]:
    """The time codes of a dataset, oldest first."""
    t = next((d for d in dims if d.kind == "time"), None)
    return sorted(c for c, _ in t.codes) if t else []


def pick_periods(codes: list[str], last_n: int | None, since: str | None, until: str | None) -> list[str]:
    """The periods a query selects: last N, else since..until, else the latest."""
    if last_n is not None:
        return codes[-max(int(last_n), 1) :]
    if not since and not until:
        return codes[-1:]
    lo, hi = (since or "").strip(), (until or "").strip()
    return [c for c in codes if c >= lo and (not hi or c[: len(hi)] <= hi)]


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
            filters[_fold(key)] = sorted({str(v).strip() for v in values})
            continue
        codes = {_fold(c): c for c, _ in d.codes}
        labels = {_fold(label): c for c, label in d.codes}
        got = {str(v) if v == "*" else codes.get(_fold(v)) or labels.get(_fold(v)) or str(v).strip() for v in values}
        filters[d.id] = sorted(got)
    picked = pick_periods(period_codes(dims), q.last_n, q.since, q.until)
    if picked:
        return replace(q, filters=filters, last_n=None, since=picked[0], until=picked[-1])
    return replace(q, filters=filters)


async def resolve(q: DataQuery) -> DataQuery:
    """Resolve through the office's dimensions (loaded on demand, never for a dataset nobody confirms)."""
    _, dims = await get(q.country).dimensions(q.dataset_id, q.agency)
    return resolve_dims(q, dims)


def scope_of(q: DataQuery) -> str:
    return q.canonical() + (f"|agency={_fold(q.agency)}" if q.agency else "")


async def canonical(q: DataQuery) -> str:
    return scope_of(await resolve(q))


async def verify(token: str | None, q: DataQuery) -> Confirmed | None:
    """Is `token` the user's confirmation of exactly this query?"""
    if not token:
        return None
    return check(token, await canonical(q))
