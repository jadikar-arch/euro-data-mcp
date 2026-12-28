"""Round 2 periods: one frequency, exactly what the card / pop-up showed, and the pop-up's closing summary."""

import ast
import json

import pytest
from fastmcp import Client
from test_confirm import answer_by_message, text, ui_client

from europa_mcp import ask, confirm, round2, server, stats
from europa_mcp.common import UserError
from europa_mcp.round2 import AnswerItem, DatasetRef, Plan
from europa_mcp.stats import Dimension


class Office:
    office, owner = "Fake office", "Fakeland"

    def __init__(self, dims, country="nl"):
        self.country, self.dims, self.called = country, dims, []

    async def dimensions(self, dataset_id, agency):
        return f"Title of {dataset_id}", self.dims

    async def data(self, q):
        self.called.append(q)
        raise UserError("recorded")


@pytest.fixture
def install():
    saved = dict(stats.CONNECTORS)

    def put(dims, country="nl"):
        o = Office(dims, country)
        stats.CONNECTORS[country] = o
        return o

    yield put
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


def mixed_dims():
    codes = []
    for yr in (2022, 2023, 2024):
        codes.append((f"{yr}JJ00", str(yr)))
        codes += [(f"{yr}KW0{k}", f"{yr} q{k}") for k in range(1, 5)]
        codes += [(f"{yr}MM{m:02d}", f"{yr} m{m}") for m in range(1, 13)]
    return [
        Dimension("Perioden", "Perioden", codes, "time", None),
        Dimension("Measures", "Measures", [("M1", "cpi"), ("M2", "x")], "measure", None),
    ]


def monthly_dims():
    codes = [(f"{y}-{m:02d}", f"{y}-{m:02d}") for y in range(2019, 2026) for m in range(1, 13)]
    return [Dimension("time", "Time", codes, "time", None), Dimension("unit", "Unit", [("A", "a")], "measure", None)]


def eurostat_dims(freqs=(("A", "Annual"), ("M", "Monthly"))):
    return [
        Dimension("freq", "Time frequency", list(freqs), "other", None),
        Dimension("geo", "Geo", [("DE", "Germany"), ("FR", "France")], "geo", None),
        Dimension("unit", "Unit", [("U", "unit")], "measure", None),
        Dimension("TIME_PERIOD", "Time", [], "time", None),
    ]


def resolved(country, dims, item, **kw):
    return confirm.resolve_dims(round2.query_for(AnswerItem(country=country, dataset_id="x", **item), dims), dims)


def test_monthly_last_5_years_is_60_months():
    q = resolved("xx", monthly_dims(), {"years": "last_5", "filters": {"unit": ["A"]}})
    assert (q.since, q.until, q.last_n) == ("2021-01", "2025-12", None)
    q = resolved("xx", monthly_dims(), {"years": "latest", "filters": {"unit": ["A"]}})
    assert (q.since, q.until) == ("2025-12", "2025-12")


def test_mixed_cbs_table_stays_on_one_frequency():
    dims = mixed_dims()
    for years, want in (("latest", ["2024JJ00"]), ("last_5", ["2022JJ00", "2023JJ00", "2024JJ00"]), ("all", None)):
        q = resolved("nl", dims, {"years": years, "filters": {"Measures": ["M1"]}})
        got = q.filters["Perioden"]
        assert (q.since, q.until, q.last_n) == (None, None, None)
        assert all(c.endswith("JJ00") for c in got), (years, got)
        if want:
            assert got == want
    q = resolved("nl", dims, {"since": "2023JJ00", "until": "2024JJ00", "filters": {"Measures": ["M1"]}})
    assert q.filters["Perioden"] == ["2023JJ00", "2024JJ00"]  # not the quarters and months in between


def test_a_models_since_until_on_a_mixed_table_is_not_the_one_frequency_scope():
    """since/until returns every frequency in range, so it resolves to another query than the annual-only one."""
    dims = mixed_dims()
    confirmed = resolved("nl", dims, {"since": "2023JJ00", "until": "2024JJ00", "filters": {"Measures": ["M1"]}})
    model = confirm.resolve_dims(stats.DataQuery("nl", "x", {"Measures": ["M1"]}, since="2023", until="2024"), dims)
    assert confirmed != model
    # last_n (one frequency) and the equivalent exact periods agree
    a = confirm.resolve_dims(stats.DataQuery("nl", "x", {"Measures": ["M1"]}, last_n=2), dims)
    assert a == resolved("nl", dims, {"since": "2023JJ00", "until": "2024JJ00", "filters": {"Measures": ["M1"]}})


def test_eurostat_without_time_codes_maps_presets_to_last_n_with_the_frequency():
    dims = eurostat_dims()
    f = {"geo": ["DE"], "unit": ["U"]}
    q = resolved("eu", dims, {"years": "latest", "filters": {**f, "freq": ["M"]}})
    assert (q.last_n, q.since, q.until, q.filters["freq"]) == (1, None, None, ["M"])
    q = resolved("eu", dims, {"years": "last_5", "filters": {**f, "freq": ["M"]}})
    assert q.last_n == 60
    q = resolved("eu", dims, {"years": "last_5", "filters": f})  # frequency not named: annual, pinned
    assert (q.last_n, q.filters["freq"]) == (5, ["A"])
    q = resolved("eu", dims, {"years": "all", "filters": f})  # never a preset that returns something else
    assert q.last_n == 1


async def card_flat(install, dims, country, pre=None):
    install(dims, country)
    qs = [{"id": "d", "kind": "data", "datasets": [{"country": country, "dataset_id": "x", "preselect": pre or {}}]}]
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False)
    return json.dumps(r.structured_content, ensure_ascii=False)


async def test_eurostat_card_hides_all_and_from_to_and_says_the_frequency(install):
    flat = await card_flat(install, eurostat_dims(), "eu")
    assert "from (optional)" not in flat and '"all"' not in flat and "'all'" not in flat
    assert "Time frequency: Annual" in flat and "annual" in flat
    assert '"freq": ["A"]' in flat and '"last_5"' in flat


async def test_eurostat_popup_offers_no_all(install):
    p = Plan(0, DatasetRef(country="eu", dataset_id="x"), "T", eurostat_dims())
    assert round2.fields_for(p, ask.words("en"))[0].options == ["Latest", "Last 5 years", "Last 10 years"]
    assert not any("freq" in f.key for f in round2.fields_for(p, ask.words("en")))  # pinned, not asked


async def test_card_for_a_mixed_table_offers_only_the_one_frequency(install):
    flat = await card_flat(install, mixed_dims(), "nl", {"Measures": ["M1"]})
    assert "2024JJ00" in flat and "2024KW01" not in flat and "2024MM01" not in flat
    assert "y_0 == 'latest' ? 1 : y_0 == 'last_5' ? 3 :" in flat and "annual" in flat


def test_eurostat_only_latest_when_the_frequency_has_no_yearly_count():
    p = Plan(0, DatasetRef(country="eu", dataset_id="x"), "T", [d for d in eurostat_dims() if d.id != "freq"])
    assert round2.fields_for(p, ask.words("en"))[0].options == ["Latest"]
    p = Plan(0, DatasetRef(country="eu", dataset_id="x"), "T", eurostat_dims([("D", "Daily")]))
    assert round2.fields_for(p, ask.words("en"))[0].options == ["Latest"]  # 5 years = 1825 days > 500


def test_frequency_line_for_mixed_cbs_codes():
    assert round2.frequency(confirm.freq_codes(mixed_dims())) == "annual"


def call_of(out: str):
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    call, tok = line.removeprefix("confirmed: ").rsplit(" confirmation=", 1)
    e = ast.parse(call, mode="eval").body
    kw = {k.arg: ast.literal_eval(k.value) for k in e.keywords}
    return [ast.literal_eval(a) for a in e.args], kw, tok


@pytest.mark.parametrize("years", ["Latest", "Last 5", "All"])
async def test_minted_token_verifies_the_exact_call_the_model_makes_on_a_mixed_table(install, years):
    office = install(mixed_dims())
    qs = [
        {
            "id": "d",
            "kind": "data",
            "datasets": [{"country": "nl", "dataset_id": "x", "preselect": {"Measures": ["M1"]}}],
        }
    ]
    h = answer_by_message([("years", years)])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
        (cc, ds, filters), kw, tok = call_of(out)
        r = await c.call_tool(
            "stats_data",
            {"country": cc, "dataset_id": ds, "filters": filters, **kw, "confirmation": tok},
            raise_on_error=False,
        )
    assert "recorded" in text(r), text(r)  # the gate let exactly this call through
    got = office.called[0]
    assert set(got.filters["Perioden"]) <= {c for c, _ in mixed_dims()[0].codes if c.endswith("JJ00")}
    if years == "Latest":
        assert got.filters["Perioden"] == ["2024JJ00"]
    assert got.since is None and got.last_n is None


async def test_eurostat_replay_through_client(install):
    office = install(eurostat_dims(), "eu")
    qs = [{"id": "d", "kind": "data", "datasets": [{"country": "eu", "dataset_id": "x", "preselect": {"geo": ["DE"]}}]}]
    h = answer_by_message([("years", "Last 5")])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
        (cc, ds, filters), kw, tok = call_of(out)
        r = await c.call_tool(
            "stats_data",
            {"country": cc, "dataset_id": ds, "filters": filters, **kw, "confirmation": tok},
            raise_on_error=False,
        )
    assert "recorded" in text(r), text(r)
    assert office.called[0].last_n == 5 and office.called[0].filters["freq"] == ["A"]


# --- C2: the pop-up pins what the user never saw ---------------------------------------------------


def big_dims():
    return [
        Dimension("Perioden", "P", [("2024JJ00", "2024")], "time", None),
        Dimension("Measures", "Measures", [(f"M{i}", f"measure {i}") for i in range(12)], "measure", None),
        Dimension("geo", "Region", [(f"R{i}", f"region {i}") for i in range(20)], "geo", None),
    ]


def test_popup_ends_with_a_summary_of_every_pinned_dimension():
    p = Plan(0, DatasetRef(country="nl", dataset_id="x", preselect={"geo": ["R7"]}), "My table", big_dims())
    fs = round2.fields_for(p, ask.words("en"))
    last = fs[-1]
    assert last.options == ["Confirm", "Decline"] and last.values["Decline"] == ["decline"]
    for part in ("You will get", "My table", "Measures=M0", "measure 0", "geo=R7", "region 7", "about 1 rows"):
        assert part in last.title, (part, last.title)


async def test_popup_decline_at_the_summary_mints_nothing(install):
    install(big_dims())
    qs = [{"id": "d", "kind": "data", "datasets": [{"country": "nl", "dataset_id": "x", "preselect": {"geo": ["R7"]}}]}]
    for mode in ("legacy", "new"):
        h = answer_by_message([("you will get", "Decline")])
        kw = {"mode": "legacy"} if mode == "legacy" else {}
        async with Client(server.mcp, elicitation_handler=h, **kw) as c:
            out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
        assert "confirmation=" not in out, mode
        assert "you will get" in " ".join(m for m, _ in h.asked).lower()


async def test_popup_confirm_at_the_summary_mints_the_pinned_call(install):
    install(big_dims())
    qs = [{"id": "d", "kind": "data", "datasets": [{"country": "nl", "dataset_id": "x", "preselect": {"geo": ["R7"]}}]}]
    for kw in ({"mode": "legacy"}, {}):
        h = answer_by_message([])
        async with Client(server.mcp, elicitation_handler=h, **kw) as c:
            out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
        (_, _, filters), _, _ = call_of(out)
        assert filters["geo"] == ["R7"] and filters["Measures"] == ["M0"]


def monthly_cbs_dims():
    codes = [(f"{y}MM{m:02d}", f"{y} m{m}") for y in range(2015, 2025) for m in range(1, 13)]
    return [Dimension("Perioden", "Perioden", codes, "time", None), Dimension("M", "M", [("M1", "x")], "measure", None)]


def test_since_until_are_compared_as_normalised_periods():
    dims = monthly_cbs_dims()
    confirmed = resolved("nl", dims, {"since": "2018MM01", "until": "2022MM12", "filters": {"M": ["M1"]}})
    assert (confirmed.since, confirmed.until) == ("2018MM01", "2022MM12")
    model = confirm.resolve_dims(stats.DataQuery("nl", "x", {"M": ["M1"]}, since="2018-01", until="2023-06"), dims)
    assert model.until == "2023MM06" and model != confirmed
    same = confirm.resolve_dims(stats.DataQuery("nl", "x", {"M": ["M1"]}, since="2018-01", until="2022-12"), dims)
    assert same == confirmed


def test_popup_presets_follow_the_preselected_frequency():
    w = ask.words("en")
    ref = DatasetRef(country="eu", dataset_id="x", preselect={"freq": ["W"]})
    p = Plan(0, ref, "T", eurostat_dims([("A", "Annual"), ("W", "Weekly")]))
    years = round2.fields_for(p, w)[0]
    assert years.options == ["Latest", "Last 5 years"]  # 10 years = 520 weeks > 500
    for label, (key,) in years.values.items():
        item = round2.item_from(p, {"y0": [key]})
        want = {"latest": 1, "last_5": 260}[key]
        assert round2.query_for(item, p.dims).last_n == want, label


async def test_round_2_does_not_tell_the_model_to_confirm_again_for_other_years(install):
    assert "confirm again" not in round2.PASS_NOTE
    assert "every call on that dataset" in round2.PASS_NOTE
