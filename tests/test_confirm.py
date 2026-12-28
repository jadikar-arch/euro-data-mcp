"""Round 2: confirmation tokens, the server-built data card and pop-up, record_answer."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastmcp import Client
from fastmcp.apps import UI_EXTENSION_ID
from mcp.client import advertise
from test_sourcemap import smap  # noqa: F401  (a fake find_data map)

from europa_mcp import ask, confirm, server, stats
from europa_mcp.stats import DataQuery, Dimension

YEARS = [str(y) for y in range(2019, 2026)]
DIMS = [
    Dimension("geo", "Country", [("AT", "Austria"), ("DE", "Germany")], "geo", None),
    Dimension("unit", "Unit", [("PC", "% of labour force"), ("THS", "thousand persons")], "measure", None),
    Dimension("sex", "Sex", [("T", "Total"), ("M", "Men"), ("F", "Women")], "other", "T"),
    Dimension("time", "Time", [(y, y) for y in YEARS], "time", None),
]


class FakeOffice:
    office, owner = "Fake office", "Fakeland"

    def __init__(self, country="xx", dims=None):
        self.country = country
        self.dims = dims or DIMS
        self.loaded: list[str] = []

    async def dimensions(self, dataset_id, agency):
        self.loaded.append(dataset_id)
        return f"Title of {dataset_id}", self.dims


@pytest.fixture
def office():
    saved = dict(stats.CONNECTORS)
    o = FakeOffice()
    stats.CONNECTORS["xx"] = o
    stats.CONNECTORS["eu"] = FakeOffice("eu")
    yield o
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


def q(filters=None, **kw):
    return DataQuery("xx", "ds1", filters if filters is not None else {"geo": ["AT"]}, **kw)


def text(r) -> str:
    return "".join(getattr(b, "text", "") for b in r.content)


# --- tokens ---------------------------------------------------------------------------------------


def test_token_round_trip():
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    tok = confirm.issue("xx:ds1|geo=AT|since=2020 until=2024", "card", now)
    got = confirm.check(tok, "xx:ds1|geo=AT|since=2020 until=2024", now + timedelta(hours=23))
    assert got and got.channel == "card" and got.at == now and got.scope.startswith("xx:ds1")
    assert confirm.check(confirm.issue("a:b", "pop-up", now), "a:b", now).channel == "pop-up"


def test_forged_expired_and_wrong_scope_tokens_fail():
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    tok = confirm.issue("a:b", "card", now)
    assert confirm.check(tok, "a:c", now) is None  # another dataset
    assert confirm.check(tok, "a:b", now + timedelta(hours=25)) is None  # expired
    body, mac = tok.rsplit(".", 1)
    assert confirm.check(body + "." + "0" * len(mac), "a:b", now) is None  # forged signature
    assert confirm.check(body[:-2] + "AA." + mac, "a:b", now) is None  # edited payload
    for bad in (None, "", "garbage", "a.b", body):
        assert confirm.check(bad, "a:b", now) is None


def test_key_from_environment_and_length(monkeypatch):
    monkeypatch.setenv("EUROPA_CONFIRM_KEY", "k" * 40)
    tok = confirm.issue("a:b", "card")
    monkeypatch.setenv("EUROPA_CONFIRM_KEY", "j" * 40)
    assert confirm.check(tok, "a:b") is None  # another replica's key
    monkeypatch.setenv("EUROPA_CONFIRM_KEY", "short")
    with pytest.raises(Exception, match="32"):
        confirm.issue("a:b", "card")


def test_required_and_choice_lines(monkeypatch):
    assert confirm.required()
    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "0")
    assert not confirm.required()
    assert confirm.choice_line(None) == "dataset choice: check turned off (developer setting)"
    monkeypatch.delenv("EUROPA_REQUIRE_CONFIRMATION")
    assert confirm.choice_line(None) == "dataset choice: not confirmed by the user in the app"
    c = confirm.Confirmed("pop-up", datetime(2026, 12, 27, 9, 5, tzinfo=UTC), "a:b")
    assert confirm.choice_line(c) == "dataset choice: confirmed by the user (pop-up), 2026-12-27 09:05"


def test_scope_is_the_dataset_not_the_query():
    a = confirm.scope_of(q({"sex": ["m"]}, since="2023", until="2025"))
    assert a == confirm.scope_of(q({"geo": ["DE"]}, last_n=9, limit=5)) == confirm.scope_of(q())
    assert a == confirm.scope_of(DataQuery("XX", " DS1 ", {}))  # case and spaces fold
    assert a != confirm.scope_of(DataQuery("xx", "ds2", {}))
    assert a != confirm.scope_of(DataQuery("yy", "ds1", {}))  # another country's table with the same id


def test_agency_cannot_be_confused_with_the_id():
    a = confirm.scope_of(DataQuery("eu", "X:empl", {}))
    b = confirm.scope_of(DataQuery("eu", "X", {}, agency="empl"))
    assert a != b


def test_default_agency_is_no_agency():
    base = confirm.scope_of(DataQuery("eu", "t1", {}))
    for ag in (None, "", "ESTAT", "estat", "Eurostat"):
        assert confirm.scope_of(DataQuery("eu", "t1", {}, agency=ag)) == base
    assert confirm.scope_of(DataQuery("eu", "t1", {}, agency="EMPL")) != base
    assert confirm.scope_of(DataQuery("eu", "t1", {}, agency="empl")) == confirm.scope_of(
        DataQuery("eu", "t1", {}, agency="EMPL")
    )


async def test_token_covers_other_years_filters_and_limit(office):
    tok = confirm.issue(confirm.scope_of(q({"geo": ["Austria"]}, last_n=2)), "card")
    for other in (q({"GEO": ["at"]}, since="2024", until="2025"), q({"geo": ["DE"]}, last_n=9), q(limit=7)):
        assert confirm.check(tok, confirm.scope_of(other)).channel == "card"
    assert confirm.check(tok, confirm.scope_of(DataQuery("xx", "ds2", {}))) is None
    assert confirm.check(tok, confirm.scope_of(DataQuery("yy", "ds1", {}))) is None
    assert confirm.check(None, confirm.scope_of(q())) is None


def test_old_per_query_token_is_refused():
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    old = confirm._seal({"s": "stats:xx:ds1", "c": "card", "t": int(now.timestamp())})  # version 1: no "v"
    assert confirm.check(old, "stats:xx:ds1", now) is None
    assert (
        confirm.check(
            confirm._seal({"v": 1, "s": "stats:xx:ds1", "c": "card", "t": int(now.timestamp())}), "stats:xx:ds1", now
        )
        is None
    )


# --- the data card --------------------------------------------------------------------------------


def ui_client(**kw):
    ext = advertise(UI_EXTENSION_ID, {"mimeTypes": ["text/html;profile=mcp-app"]})
    return Client(server.mcp, extensions=[ext], **kw)


DATA_Q = [
    {
        "id": "data",
        "kind": "data",
        "datasets": [{"country": "xx", "dataset_id": "ds1", "title": "Unemployment", "preselect": {"geo": ["AT"]}}],
    }
]


async def test_data_card_offers_only_existing_years_and_units(office):
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": DATA_Q}, raise_on_error=False)
    flat = json.dumps(r.structured_content)
    for y in YEARS:
        assert f'"{y}"' in flat
    assert '"2026"' not in flat and '"2018"' not in flat
    assert "PC" in flat and "THS" in flat and "thousand persons" in flat
    assert "toolCall" in flat and "record_answer" in flat and "sendMessage" in flat
    assert "You will get" in flat and "Austria" in flat
    assert text(r) == ask.CARD_SHOWN
    assert "nonce" in flat and "nonce" not in text(r)  # only in the button's arguments


async def test_card_loads_details_lazily_for_alternatives(office):
    qs = [
        {
            "id": "data",
            "kind": "data",
            "datasets": [{"country": "xx", "dataset_id": f"ds{i}", "title": f"T{i}"} for i in range(1, 6)],
        }
    ]
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False)
    assert office.loaded == []  # nothing described until the user picks
    flat = json.dumps(r.structured_content)
    assert "T1" in flat and "T5" in flat and "latest" not in flat.lower()  # a pick-only step
    assert '"kind": "pick"' in flat


def nonce_of(r) -> str:
    return re.search(r'"nonce": "([^"]+)"', json.dumps(r.structured_content))[1]


COMBINE_Q = [
    {
        "id": "data",
        "kind": "data",
        "combine": True,
        "datasets": [
            {"country": "xx", "dataset_id": "ds1", "title": "A", "preselect": {"geo": ["AT"]}},
            {"country": "xx", "dataset_id": "ds2", "title": "B", "preselect": {"geo": ["AT"]}},
        ],
    }
]
ANSWERS = [
    {"country": "xx", "dataset_id": "ds1", "filters": {"geo": ["Austria"]}, "years": "last_5"},
    {"country": "xx", "dataset_id": "ds2", "filters": {"geo": ["AT"]}, "years": "latest"},
]


async def test_combine_confirms_every_dataset_at_once(office):
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": COMBINE_Q}, raise_on_error=False)
        flat = json.dumps(r.structured_content)
        assert sorted(office.loaded) == ["ds1", "ds2"] and "RadioGroup" in flat  # years radios; no dataset choice
        assert flat.count("record_answer") == 1 and "ds1" in flat and "ds2" in flat
        out = text(await c.call_tool("record_answer", {"kind": "data", "items": ANSWERS, "nonce": nonce_of(r)}))
    lines = [x for x in out.splitlines() if x.startswith("confirmed: stats_data(")]
    assert len(lines) == 2
    assert 'since="2021", until="2025"' in lines[0] and '{"geo": ["AT"]}' in lines[0]
    for line, ds in zip(lines, ("ds1", "ds2"), strict=True):
        tok = line.rsplit(" confirmation=", 1)[1]
        got = confirm.check(tok, confirm.scope_of(DataQuery("xx", ds, {"geo": ["AT"]}, last_n=5)))
        assert got and got.channel == "card"


async def test_record_answer_needs_the_cards_nonce(office):
    call = {"kind": "data", "items": ANSWERS}
    async with Client(server.mcp) as c:  # a client without cards: it is not the card's button
        out = text(await c.call_tool("record_answer", {**call, "nonce": "x"}, raise_on_error=False))
        assert out == "Error: record_answer is the card's button, not a tool."
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": COMBINE_Q}, raise_on_error=False)
        nonce = nonce_of(r)
        for bad in (None, "", "forged.abc", nonce[:-1] + ("0" if nonce[-1] != "0" else "1")):
            args = {**call, **({} if bad is None else {"nonce": bad})}
            out = text(await c.call_tool("record_answer", args, raise_on_error=False))
            assert out.startswith("Error:") and "confirmation=" not in out
        other = {"kind": "data", "items": [{**ANSWERS[0], "dataset_id": "ds9"}], "nonce": nonce}  # not on this card
        out = text(await c.call_tool("record_answer", other, raise_on_error=False))
        assert out.startswith("Error:") and "confirmation=" not in out
        wrong_kind = {"kind": "dataset", "items": [{"tool": "x", "dataset_id": "ds1"}], "nonce": nonce}
        assert text(await c.call_tool("record_answer", wrong_kind, raise_on_error=False)).startswith("Error:")
        ok = text(await c.call_tool("record_answer", {**call, "nonce": nonce}, raise_on_error=False))
        assert "confirmation=" in ok
        again = text(await c.call_tool("record_answer", {**call, "nonce": nonce}, raise_on_error=False))
        assert again.startswith("Error:") and "confirmation=" not in again  # single use


def test_expired_and_reused_nonce_is_refused():
    from datetime import UTC, datetime, timedelta

    old = datetime.now(UTC) - timedelta(minutes=31)
    assert not confirm.use_nonce(confirm.card_nonce("data", ["xx:a"], old), "data", ["xx:a"])
    fresh = confirm.card_nonce("data", ["xx:a", "xx:b"])
    assert confirm.use_nonce(fresh, "data", ["xx:a"]) and not confirm.use_nonce(fresh, "data", ["xx:a"])


async def test_alternatives_submit_mints_nothing_and_yields_the_single_dataset_card(office):
    datasets = [{"country": "xx", "dataset_id": f"ds{i}", "title": f"T{i}", "period": "2019–2025"} for i in (1, 2)]
    qs = [{"id": "data", "kind": "data", "datasets": datasets}]
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False)
        assert "2019–2025" in json.dumps(r.structured_content, ensure_ascii=False)
        items = [{"country": "xx", "dataset_id": f"ds{i}", "title": f"T{i}", "filters": {}} for i in (1, 2)]
        args = {"kind": "pick", "pick": "1", "items": items, "nonce": nonce_of(r)}
        out = text(await c.call_tool("record_answer", args))
        assert "confirmation=" not in out and 'ask_user(questions=[{"id": "data", "kind": "data"' in out
        assert '"dataset_id": "ds2"' in out and "ds1" not in out and office.loaded == []
        nxt = json.loads(out.split("ask_user(questions=", 1)[1].rsplit(")", 1)[0])
        r2 = await c.call_tool("ask_user", {"questions": nxt}, raise_on_error=False)
    flat = json.dumps(r2.structured_content)
    assert office.loaded == ["ds2"] and '"kind": "data"' in flat and "thousand persons" in flat and '"2025"' in flat


def time_dim():
    return Dimension("time", "Time", [(y, y) for y in YEARS], "time", None)


async def card_for(office, dims):
    office.dims = dims
    qs = [{"id": "d", "kind": "data", "datasets": [{"country": "xx", "dataset_id": "ds1", "title": "U"}]}]
    async with ui_client() as c:
        r = await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False)
    return json.dumps(r.structured_content, ensure_ascii=False), nonce_of(r)


async def test_you_will_get_names_a_total_the_query_pins(office):
    """Destatis-shaped: omitting a dimension returns every label, so the card pins the total code."""
    land = Dimension(
        "land", "Region", [("DG", "Deutschland"), ("01", "Schleswig-Holstein"), ("02", "Hamburg")], "geo", "DG"
    )
    flat, nonce = await card_for(office, [land, DIMS[1], time_dim()])
    assert "Region: total" in flat and '"land": ["DG"]' in flat
    assert "y_0 == 'latest' ? 1 : y_0 == 'last_5' ? 5 :" in flat  # one row per period, not 3
    async with ui_client() as c:  # the confirmed call carries the total
        r = await c.call_tool(
            "ask_user",
            {"questions": [{"id": "d", "kind": "data", "datasets": [{"country": "xx", "dataset_id": "ds1"}]}]},
            raise_on_error=False,
        )
        item = {"country": "xx", "dataset_id": "ds1", "filters": {"land": ["DG"], "unit": ["PC"]}, "years": "latest"}
        out = text(await c.call_tool("record_answer", {"kind": "data", "items": [item], "nonce": nonce_of(r)}))
    assert '"land": ["DG"]' in out


async def test_you_will_get_px_variable_the_office_eliminates(office):
    sex = Dimension("sex", "Sex", [("1", "Men"), ("2", "Women")], "other", None, eliminable=True)
    flat, _ = await card_for(office, [sex, DIMS[1], time_dim()])
    assert "Sex: total (eliminated by the office)" in flat and '"sex"' not in flat.split('"filters"')[1].split("}")[0]


async def test_you_will_get_px_variable_that_must_be_chosen(office):
    area = Dimension("area", "Area", [("N", "North"), ("S", "South"), ("E", "East")], "other", None, required=True)
    flat, _ = await card_for(office, [area, DIMS[1], time_dim()])
    assert '"area": ["{{ s_0_0 }}"]' in flat and '"s_0_0": "N"' in flat  # a required choice, first value preselected
    assert "Area: all" not in flat


def test_non_ascii_and_edited_tokens_are_refused():
    assert confirm.check("abc.é", "a:b") is None
    assert confirm.check("é.é", "a:b") is None
    assert confirm.unseal("x.é", "round2") is None
    state = confirm.seal({"idxs": [0]}, "round2")
    assert confirm.unseal(state, "round2") == {"idxs": [0]}
    assert confirm.unseal("A" + state, "round2") is None
    assert confirm.unseal(state, "pick") is None  # another step's state


def test_frequency_names_every_period_form():
    from europa_mcp import round2

    cases = (("2024", "annual"), ("2024-Q1", "quarterly"), ("2024-03", "monthly"), ("2024M03", "monthly"))
    cases += (
        ("2024-W05", "weekly"),
        ("2024-03-15", "daily"),
        ("2024-S1", "half-yearly"),
        ("", "not stated by the office"),
    )
    for code, name in cases:
        assert round2.frequency(["2000", code] if code else []) == name, code


async def test_record_answer_is_app_only_and_rejects_nonsense(office):
    async with Client(server.mcp) as c:
        tool = next(t for t in await c.list_tools() if t.name == "record_answer")
        assert tool.meta["ui"]["visibility"] == ["app"]


# --- pop-up ---------------------------------------------------------------------------------------


def answer_by_message(rules):
    """An elicitation handler: the first rule whose word is in the question picks the option starting with its value."""
    asked = []

    async def handler(message, response_type, params, context):
        spec = params.requested_schema["properties"]["value"]
        opts = spec.get("enum") or [o["const"] for o in spec.get("oneOf", [])]
        asked.append((message, opts))
        closing = message.lower().startswith("you will get")  # the summary names dimensions; only its own rule applies
        for word, pick in rules:
            if word.lower() in message.lower() and closing == (word.lower() == "you will get"):
                return {"value": next(o for o in opts if o.startswith(pick))}
        return {"value": opts[0]}

    handler.asked = asked
    return handler


async def test_popup_round_2_returns_confirmed_call_and_token(office):
    h = answer_by_message([("years", "Last 5"), ("unit", "THS"), ("sex", "M")])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": DATA_Q}, raise_on_error=False))
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    assert line.startswith('confirmed: stats_data("xx", "ds1", {')
    assert '"unit": ["THS"]' in line and '"sex": ["M"]' in line and '"geo": ["AT"]' in line
    assert 'since="2021", until="2025"' in line
    tok = line.rsplit(" confirmation=", 1)[1]
    assert confirm.check(tok, confirm.scope_of(q({"geo": ["DE"]}, last_n=1))).channel == "pop-up"  # the dataset
    asked = " ".join(m for m, _ in h.asked).lower()
    assert "years" in asked and "unit" in asked and "sex" in asked


async def test_popup_round_2_in_the_new_protocol(office):
    h = answer_by_message([("years", "Latest"), ("unit", "PC")])
    async with Client(server.mcp, elicitation_handler=h) as c:
        out = text(await c.call_tool("ask_user", {"questions": DATA_Q}, raise_on_error=False))
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    tok = line.rsplit(" confirmation=", 1)[1]
    assert confirm.check(tok, confirm.scope_of(q()))


async def test_popup_declined_mints_nothing(office):
    from fastmcp.client.elicitation import ElicitResult

    async def no(message, response_type, params, context):
        return ElicitResult(action="decline")

    async with Client(server.mcp, elicitation_handler=no, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": DATA_Q}, raise_on_error=False))
    assert "did not answer" in out and "confirmation=" not in out


async def test_popup_dataset_then_data_for_alternatives(office):
    qs = [
        {
            "id": "data",
            "kind": "data",
            "datasets": [{"country": "xx", "dataset_id": f"ds{i}", "title": f"T{i}"} for i in (1, 2)],
        }
    ]
    h = answer_by_message([("dataset", "2.")])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
    assert office.loaded == ["ds2"] and 'stats_data("xx", "ds2"' in out and "ds1" not in out


async def test_dataset_kind_issues_a_tool_scoped_token(office):
    qs = [
        {
            "id": "d",
            "kind": "dataset",
            "datasets": [
                {"tool": "dataeu_preview", "dataset_id": "abc", "title": "Air quality"},
                {"tool": "govdata_preview", "dataset_id": "xyz", "title": "Noise"},
            ],
        }
    ]
    h = answer_by_message([("", "2.")])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
    line = next(x for x in out.splitlines() if x.startswith("confirmed: govdata_preview("))
    tok = line.rsplit(" confirmation=", 1)[1]
    assert confirm.check(tok, "govdata_preview:xyz").channel == "pop-up"
    assert confirm.check(tok, "dataeu_preview:abc") is None


async def test_data_questions_stand_alone(office):
    qs = [*DATA_Q, {"id": "x", "question": "q?", "options": ["a", "b"]}]
    async with Client(server.mcp) as c:
        out = text(await c.call_tool("ask_user", {"questions": qs}, raise_on_error=False))
    assert out.startswith("Error:") and "alone" in out


# --- find_data --------------------------------------------------------------------------------------


async def test_find_data_pick_does_dataset_then_data_in_one_call(smap, office):  # noqa: F811
    stats.CONNECTORS["eu"].dimensions = office.dimensions  # the fake serves Eurostat's prc_hpi_q
    h = answer_by_message([("years", "Last 5"), ("dataset", "1.")])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        r = await c.call_tool("find_data", {"query": "prices"}, raise_on_error=False)
    out = text(r)
    assert out.startswith("The user chose rank 1 of ")
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    assert 'stats_data("eu", "' in line and "since=" in line and " confirmation=" in line
    msgs = [m.lower() for m, _ in h.asked]
    assert "dataset" in msgs[0] and any("years" in m for m in msgs[1:])


async def test_find_data_for_apps_clients_suggests_the_data_card(smap, office):  # noqa: F811
    async with ui_client() as c:
        r = await c.call_tool("find_data", {"query": "prices"}, raise_on_error=False)
    out = text(r)
    assert '# next: ask_user(questions=[{"id": "data", "kind": "data", "datasets": [' in out
    assert '"country": "eu"' in out


async def test_find_data_pick_round_2_in_the_new_protocol(smap, office):  # noqa: F811
    stats.CONNECTORS["eu"].dimensions = office.dimensions
    h = answer_by_message([("years", "Latest"), ("dataset", "1.")])
    async with Client(server.mcp, elicitation_handler=h) as c:
        r = await c.call_tool("find_data", {"query": "prices"}, raise_on_error=False)
    out = text(r)
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    tok = line.rsplit(" confirmation=", 1)[1]
    ds = line.split('"')[3]
    assert confirm.check(tok, confirm.scope_of(DataQuery("eu", ds, {"geo": ["AT"]}, last_n=1))).channel == "pop-up"
    assert confirm.check(tok, confirm.scope_of(DataQuery("eu", "other", {}))) is None  # not the confirmed dataset
    assert out.startswith("The user chose rank 1 of ") and "Next call: " in out


async def test_popup_pins_totals_and_big_required_dimensions(office):
    big = Dimension("big", "Big", [(f"c{i}", f"C{i}") for i in range(12)], "other", None, required=True)
    land = Dimension("land", "Region", [("DG", "Deutschland")] + [(f"{i:02}", "x") for i in range(12)], "geo", "DG")
    office.dims = [big, land, time_dim()]
    h = answer_by_message([])
    async with Client(server.mcp, elicitation_handler=h, mode="legacy") as c:
        out = text(await c.call_tool("ask_user", {"questions": DATA_Q}, raise_on_error=False))
    line = next(x for x in out.splitlines() if x.startswith("confirmed: stats_data("))
    assert '"big": ["c0"]' in line and '"land": ["DG"]' in line


async def test_dimensions_without_a_total_stay_open_unless_the_office_requires_them(office):
    geo = Dimension("geo", "Country", [(f"G{i:02}", f"Country {i}") for i in range(30)], "geo", None)
    flat, _ = await card_for(office, [geo, DIMS[1], time_dim()])  # Eurostat-shaped
    assert "Country: all 30 values" in flat and '"geo"' not in flat.split('"filters"')[1].split("}")[0]
    assert "y_0 == 'latest' ? 30 : y_0 == 'last_5' ? 150 :" in flat
    land = Dimension("land", "Region", [("01", "A"), ("02", "B")], "geo", None)  # Destatis dimension without a total
    flat, _ = await card_for(office, [land, DIMS[1], time_dim()])
    assert "Region: all 2 values" in flat and '"land"' not in flat.split('"filters"')[1].split("}")[0]


async def test_a_total_that_is_not_among_the_codes_counts_as_eliminated(office):
    sex = Dimension("sex", "Sex", [("M", "Men"), ("F", "Women")], "other", "T")
    flat, _ = await card_for(office, [sex, DIMS[1], time_dim()])
    assert "Sex: total (eliminated by the office)" in flat and '"T"' not in flat


async def test_find_data_for_apps_clients_suggests_the_dataset_card_for_other_sources(smap, office):  # noqa: F811
    async with ui_client() as c:
        r = await c.call_tool("find_data", {"query": "pigmeat prices"}, raise_on_error=False)
    out = text(r)
    note = next(x for x in out.splitlines() if x.startswith("# next: ask_user("))
    assert '"kind": "dataset"' in note and '"tool": "agri_data"' in note and '"dataset_id": "' in note
    assert '"country"' not in note  # not a statistics table: no stats_data card for it
