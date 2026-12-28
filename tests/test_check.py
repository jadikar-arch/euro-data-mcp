"""The confirmation check on the seven data tools: no numbers for data the user did not confirm."""

from __future__ import annotations

import json
import re

import pytest
from fastmcp import Client
from fastmcp.apps import UI_EXTENSION_ID
from fastmcp.client.elicitation import ElicitResult
from mcp.client import advertise
from test_confirm import FakeOffice
from test_table import DATA_TOOLS, fake_agri, fake_ep, fake_gov, fake_portal, fixed_today, fresh, fresh_de  # noqa: F401

from europa_mcp import confirm, server, stats
from europa_mcp.ask import words as ui_words
from europa_mcp.common import UserError
from europa_mcp.stats import DataQuery
from europa_mcp.table import DataTable

REFUSED = "Dataset not confirmed by the user."
PLAIN = "dataset choice: not confirmed by the user in the app"
OFF = "dataset choice: check turned off (developer setting)"
CONFIRMED = re.compile(r"dataset choice: confirmed by the user \((card|pop-up)\), \d{4}-\d{2}-\d{2} \d{2}:\d{2}")


def q(filters=None):
    return DataQuery("eu", "ds1", filters or {"geo": ["AT"]})


class DataOffice(FakeOffice):
    async def data(self, query):
        row = {"codes": {"geo": "AT", "period": "2024"}, "labels": {"geo": "Austria"}, "value": 5.2, "flag": ""}
        return DataTable("Fake office", "Fakeland", query.dataset_id, "T", dims=["geo", "period"], rows=[row])


@pytest.fixture
def office():
    saved = dict(stats.CONNECTORS)
    stats.CONNECTORS["eu"] = DataOffice("eu")
    yield stats.CONNECTORS["eu"]
    stats.CONNECTORS.clear()
    stats.CONNECTORS.update(saved)


def apps_client():
    return Client(server.mcp, extensions=[advertise(UI_EXTENSION_ID, {"mimeTypes": ["text/html;profile=mcp-app"]})])


def popup_client():
    async def decline(message, response_type, params, context):
        return ElicitResult(action="decline")

    return Client(server.mcp, elicitation_handler=decline, mode="legacy")


def text(r) -> str:
    return "".join(getattr(b, "text", "") for b in r.content)


# (tool, arguments, scope the tool checks, scope of another dataset)
SCOPES = {
    "agri_data": ("agri_data", "pigmeat/prices", "agri_data", "oliveOil/production"),
    "dataeu_preview": ("dataeu_preview", "4420-food-prices", "dataeu_preview", "other"),
    "govdata_preview": ("govdata_preview", "einwohner-berlin", "govdata_preview", "other"),
    "ep_meps": ("ep_meps", None, "ep_query", "meetings"),
    "ep_votes": ("ep_votes", "2026-07-08", "ep_votes", "2026-07-09"),
    "ep_query": ("ep_query", "adopted-texts", "ep_query", "meetings"),
}


async def run(client, tool, args):
    async with client as c:
        return text(await c.call_tool(tool, args, raise_on_error=False))


@pytest.mark.parametrize(("tool", "args", "fake"), DATA_TOOLS, ids=[t[0] for t in DATA_TOOLS])
async def test_every_data_tool_is_checked(tool, args, fake, request):
    request.getfixturevalue(fake)
    t, ident, other_t, other_id = SCOPES[tool]
    good = confirm.issue(confirm.tool_scope(t, ident), "card")
    other = confirm.issue(confirm.tool_scope(other_t, other_id), "card")
    # an app that can ask: no token, a token for another dataset, a forged one → refused, no data
    for tok in (None, other, "x.y", "é"):
        out = await run(apps_client(), tool, {**args, **({"confirmation": tok} if tok else {})})
        assert out.startswith(REFUSED), out
        assert "ask_user" in out and "source:" not in out
    # a valid token → data and who confirmed; the token is never printed
    out = await run(apps_client(), tool, {**args, "confirmation": good})
    assert CONFIRMED.search(out) and "(card)" in out and good not in out
    # a pop-up client says pop-up only for a pop-up token
    popup = confirm.issue(confirm.tool_scope(t, ident), "pop-up")
    assert "(pop-up)" in await run(popup_client(), tool, {**args, "confirmation": popup})
    # a plain client gets data, labelled
    out = await run(Client(server.mcp), tool, args)
    assert PLAIN in out and "source:" in out


@pytest.mark.parametrize(("tool", "args", "fake"), DATA_TOOLS, ids=[t[0] for t in DATA_TOOLS])
async def test_developer_setting_turns_every_tool_off(tool, args, fake, request, monkeypatch):
    request.getfixturevalue(fake)
    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "0")
    out = await run(apps_client(), tool, args)
    assert OFF in out and not out.startswith(REFUSED)


STATS = {"country": "eu", "dataset_id": "ds1", "filters": {"geo": ["AT"]}}


async def test_no_token_refused_for_a_client_that_can_ask(office):
    out = await run(apps_client(), "stats_data", STATS)
    assert out.startswith(REFUSED) and "ask_user" in out and "kind" in out
    assert office.loaded == []  # nothing loaded for a dataset nobody confirmed


async def test_no_token_labelled_for_a_plain_client(office):
    out = await run(Client(server.mcp), "stats_data", STATS)
    assert PLAIN in out and "5.2" in out


async def test_valid_token_shows_who_confirmed(office):
    tok = confirm.issue(confirm.scope_of(q()), "card")
    out = await run(apps_client(), "stats_data", {**STATS, "confirmation": tok})
    assert CONFIRMED.search(out) and "(card)" in out
    assert tok not in out  # the proof is never printed
    assert "query: stats_data(" in out and "confirmation" not in out.split("query:")[1]


async def test_same_dataset_with_other_filters_years_and_paging_passes(office):
    tok = confirm.issue(confirm.scope_of(q()), "card")
    for change in ({"filters": {"GEO": ["de"]}}, {"last_n": 3}, {"since": "2020", "until": "2024"}, {"limit": 10}):
        out = await run(apps_client(), "stats_data", {**STATS, **change, "confirmation": tok})
        assert CONFIRMED.search(out), change


async def test_another_dataset_or_country_after_confirmation_is_refused(office):
    tok = confirm.issue(confirm.scope_of(q()), "card")
    for change in ({"dataset_id": "ds2"}, {"country": "de"}):
        out = await run(apps_client(), "stats_data", {**STATS, **change, "confirmation": tok})
        assert out.startswith(REFUSED), change


async def test_developer_setting_turns_it_off(office, monkeypatch):
    monkeypatch.setenv("EUROPA_REQUIRE_CONFIRMATION", "0")
    out = await run(apps_client(), "stats_data", STATS)
    assert OFF in out and "5.2" in out


async def test_declining_every_popup_never_loops(office):
    out = await run(popup_client(), "stats_data", STATS)
    assert out.startswith(REFUSED)
    out = await run(popup_client(), "ep_meps", {})
    assert out.startswith(REFUSED)
    async with popup_client() as c:
        asked = text(
            await c.call_tool(
                "ask_user",
                {"questions": [{"id": "data", "kind": "data", "datasets": [{"country": "eu", "dataset_id": "ds1"}]}]},
                raise_on_error=False,
            )
        )
    assert "confirmation=" not in asked


def test_round_two_mints_the_scope_the_tools_check():
    assert confirm.tool_scope("ep_query", "/Adopted-Texts/") == confirm.tool_scope("ep_query", "adopted-texts")
    assert confirm.tool_scope("ep_query", "api/v2/meetings") == confirm.tool_scope("ep_query", "meetings")
    assert confirm.tool_scope("agri_data", "/api/pigmeat/prices") == confirm.tool_scope("agri_data", "pigmeat/prices")
    assert confirm.tool_scope("ep_meps", "x") == confirm.tool_scope("ep_meps", None)
    with pytest.raises(UserError):
        confirm.tool_scope("ep_votes", "8 July")


async def test_ep_votes_token_is_for_one_sitting_day(fake_ep):  # noqa: F811
    tok = confirm.issue(confirm.tool_scope("ep_votes", " 2026-07-08 "), "card")
    other = await run(apps_client(), "ep_votes", {"date": "2026-07-09", "confirmation": tok})
    assert other.startswith(REFUSED)
    ok = await run(apps_client(), "ep_votes", {"date": "2026-07-08", "query": "x", "limit": 3, "confirmation": tok})
    assert not ok.startswith(REFUSED)


async def test_round_two_mints_ep_votes_with_the_date(office):
    from europa_mcp import round2

    item = round2.AnswerItem(tool="ep_votes", dataset_id="2026-07-08")
    out = await round2.mint("dataset", [item], "card")
    tok = re.search(r"confirmation=(\S+)", out)[1]
    assert confirm.check(tok, "ep_votes:2026-07-08")


# --- ep_votes through find_data: the row has no date, so round 2 asks the sitting day ------------------------

VOTES_ROWS = [
    {
        "source": "European Parliament",
        "id": "ep_votes",
        "title": "Plenary votes of the European Parliament",
        "path": "",
        "keywords": "plenary votes parliament",
        "period": "",
        "updated": "",
        "call": "ep_votes(date)",
    },
    {
        "source": "European Parliament",
        "id": "meetings",
        "title": "Plenary votes calendar of meetings",
        "path": "",
        "keywords": "plenary votes parliament",
        "period": "",
        "updated": "",
        "call": 'ep_query("meetings")',
    },
]


def day_handler(answers, asked):
    async def handler(message, response_type, params, context):
        spec = params.requested_schema["properties"]["value"]
        asked.append(message)
        if "enum" in spec or "oneOf" in spec:
            opts = spec.get("enum") or [o["const"] for o in spec["oneOf"]]
            return {"value": next(o for o in opts if "Plenary votes of" in o)}
        return {"value": answers.pop(0)}

    return handler


@pytest.fixture
def votes_map(monkeypatch, tmp_path):
    from europa_mcp.sourcemap import SourceMap

    m = SourceMap(tmp_path / "m.db", synonyms=server.all_synonyms())
    m.replace("europarl", VOTES_ROWS)
    monkeypatch.setattr(server, "SOURCE_MAP", m)


@pytest.mark.parametrize("mode", ["legacy", None])
async def test_find_data_pick_of_ep_votes_asks_the_sitting_day(votes_map, mode):
    asked: list[str] = []
    kw = {"mode": mode} if mode else {}
    c = Client(server.mcp, elicitation_handler=day_handler(["2026-07-08"], asked), **kw)
    out = await run(c, "find_data", {"query": "plenary votes parliament"})
    assert any("Sitting day" in m for m in asked), asked
    tok = re.search(r"confirmation=(\S+)", out)[1]
    assert confirm.check(tok, confirm.tool_scope("ep_votes", "2026-07-08")).channel == "pop-up"
    assert confirm.check(tok, confirm.tool_scope("ep_votes", "2026-07-09")) is None


async def test_a_bad_sitting_day_mints_nothing(votes_map):
    asked: list[str] = []
    c = Client(server.mcp, elicitation_handler=day_handler(["8 July", "tomorrow"], asked), mode="legacy")
    out = await run(c, "find_data", {"query": "plenary votes parliament"})
    assert sum("Sitting day" in m for m in asked) == 2  # asked again, then declined
    assert "confirmation=" not in out


async def test_card_for_ep_votes_has_a_day_input_and_mints_with_it():
    from europa_mcp import round2

    app = round2.card(
        "dataset", [round2.DatasetRef(tool="ep_votes", dataset_id="ep_votes")], [], False, ui_words("en"), None
    )
    assert "day_0" in str(app.model_dump()) or "day_0" in str(app.state)
    out = await round2.mint(
        "dataset", [round2.AnswerItem(tool="ep_votes", dataset_id="ep_votes", day="2026-07-08")], "card"
    )
    tok = re.search(r"confirmation=(\S+)", out)[1]
    assert confirm.check(tok, "ep_votes:2026-07-08").channel == "card"
    with pytest.raises(UserError):
        await round2.mint("dataset", [round2.AnswerItem(tool="ep_votes", dataset_id="ep_votes", day="x")], "card")


async def test_card_with_an_empty_day_keeps_its_nonce():
    from europa_mcp import round2

    assert confirm.tool_scope("agri_data", "API/Pigmeat/Prices") == confirm.tool_scope("agri_data", "pigmeat/prices")
    ref = round2.DatasetRef(tool="ep_votes", dataset_id="ep_votes")
    async with apps_client() as c:
        r = await c.call_tool(
            "ask_user",
            {"questions": [{"id": "d", "kind": "dataset", "datasets": [ref.model_dump(exclude_defaults=True)]}]},
            raise_on_error=False,
        )
        nonce = re.search(r'"nonce":\s*"([^"]+)"', json.dumps(r.structured_content))[1]
        item = {"tool": "ep_votes", "dataset_id": "ep_votes"}
        for bad in ("", "8 July"):
            call = {"kind": "dataset", "items": [{**item, "day": bad}], "nonce": nonce}
            out = text(await c.call_tool("record_answer", call, raise_on_error=False))
            assert out == "Enter the sitting day as YYYY-MM-DD on the card and confirm again."
        call = {"kind": "dataset", "items": [{**item, "day": "2026-07-08"}], "nonce": nonce}
        out = text(await c.call_tool("record_answer", call, raise_on_error=False))
        tok = re.search(r"confirmation=(\S+)", out)[1]
        assert confirm.check(tok, "ep_votes:2026-07-08").channel == "card"


async def test_agency_goes_through_the_gate(office):
    tok = confirm.issue(confirm.scope_of(DataQuery("eu", "empl_x", {}, agency="DG")), "card")
    args = {"country": "eu", "dataset_id": "empl_x", "filters": {"geo": ["AT"]}}
    ok = await run(apps_client(), "stats_data", {**args, "agency": "DG", "confirmation": tok})
    assert CONFIRMED.search(ok)
    no = await run(apps_client(), "stats_data", {**args, "confirmation": tok})
    assert no.startswith(REFUSED)
