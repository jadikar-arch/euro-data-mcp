import pytest
from fastmcp import Client
from fastmcp.apps import UI_EXTENSION_ID
from fastmcp.client.elicitation import ElicitResult
from mcp.client import advertise

from europa_mcp import ask, server

QS = [
    {"id": "country", "question": "Für welches Land?", "options": ["Deutschland", "Österreich", "EU-Vergleich"]},
    {"id": "period", "question": "Welcher Zeitraum?", "options": ["aktuell", "letzte 5 Jahre"]},
]


def text(r) -> str:
    return "".join(getattr(b, "text", "") for b in r.content)


async def ask_with(questions=QS, handler=None, mode="auto", ui=False, **extra):
    kw = {"elicitation_handler": handler} if handler else {}
    if ui:
        kw["extensions"] = [advertise(UI_EXTENSION_ID, {"mimeTypes": ["text/html;profile=mcp-app"]})]
    async with Client(server.mcp, mode=mode, **kw) as c:
        return await c.call_tool("ask_user", {"questions": questions, "language": "de", **extra}, raise_on_error=False)


async def pick_first(message, response_type, params, context):
    props = params.requested_schema["properties"]
    out = {}
    for key, spec in props.items():
        opts = spec.get("enum") or [o["const"] for o in spec.get("oneOf", [])]
        out[key] = opts[0]
    return out


async def test_card_for_apps_clients():
    r = await ask_with(ui=True)
    out = text(r)
    assert "End the turn" in out and "do not ask again in chat" in out
    app = r.structured_content
    assert app and "Absenden" in str(app) and "Österreich" in str(app) and "sendMessage" in str(app)
    flat = str(app)
    assert "{{ o_0 ? o_0 : q_0 }}" in flat and "{{ (q_0 || o_0) ? '' : '(no answer)' }}" in flat
    assert "!((q_0 || o_0) && (q_1 || o_1))" in flat and "(no answer)" in out


async def test_popup_old_protocol():
    r = await ask_with(handler=pick_first, mode="legacy")
    out = text(r)
    assert "Für welches Land?: Deutschland" in out and "Welcher Zeitraum?: aktuell" in out


async def test_popup_new_protocol():
    asked = []

    async def handler(message, response_type, params, context):
        asked.append(params.requested_schema)
        return await pick_first(message, response_type, params, context)

    out = text(await ask_with(handler=handler))
    assert "Für welches Land?: Deutschland" in out and "Welcher Zeitraum?: aktuell" in out
    assert asked


async def test_popup_other_and_multiple():
    async def handler(message, response_type, params, context):
        props = params.requested_schema["properties"]
        return {
            k: (
                [o for o in (s["items"].get("enum") or [])][:2] if s.get("type") == "array" else "Andere (ich tippe es)"
            )
            for k, s in props.items()
        }

    qs = [
        {"id": "a", "question": "Welche?", "options": ["x", "y", "z"], "multiple": True},
        {"id": "b", "question": "Wo?", "options": ["u", "v"]},
    ]
    for mode in ("legacy", "auto"):
        out = text(await ask_with(qs, handler=handler, mode=mode))
        assert "Welche?: x, y" in out, out
        assert "Wo?: Andere (ich tippe es)" in out and "ask the user this one in chat" in out


async def test_chat_fallback_text():
    out = text(await ask_with())
    assert "1. Für welches Land?" in out and "Deutschland" in out and "2. Welcher Zeitraum?" in out
    assert "ask the user these in chat, in de" in out


async def test_declined():
    async def decline(*a):
        return ElicitResult(action="decline")

    async def cancel(*a):
        return ElicitResult(action="cancel")

    out = text(await ask_with(handler=decline, mode="legacy"))
    assert out == ask.DECLINED
    out = text(await ask_with(handler=cancel))
    assert out == ask.DECLINED


async def test_limits():
    many = [{"id": str(i), "question": "q", "options": ["a", "b"]} for i in range(4)]
    assert text(await ask_with(many)).startswith("Error:")
    nine = [{"id": "a", "question": "q", "options": [str(i) for i in range(9)]}]
    assert text(await ask_with(nine)).startswith("Error:")
    one = [{"id": "a", "question": "q", "options": ["only"]}]
    assert text(await ask_with(one)).startswith("Error:")


def test_ui_words_follow_language():
    assert ask.words("de")["submit"] == "Absenden"
    assert ask.words("DE-at")["submit"] == "Absenden"
    assert ask.words("xx")["submit"] == "Submit"
    assert ask.words("no")["submit"] == ask.words("nb")["submit"]
    for w in ask.UI_WORDS.values():
        assert {"submit", "other"} <= set(w)


def test_answer_seam():
    r = ask.answered_record({"a": "x"}, "card")
    assert r["answers"] == {"a": "x"} and r["mode"] == "card" and r["at"]
    with pytest.raises(ValueError):
        ask.answered_record({}, "nope")


async def test_multiple_in_schema_and_card():
    async with Client(server.mcp) as c:
        tool = next(t for t in await c.list_tools() if t.name == "ask_user")
    assert "multiple" in str(tool.inputSchema)
    qs = [{"id": "a", "question": "Welche?", "options": ["x", "y"], "multiple": True, "allow_other": False}]
    app = str((await ask_with(qs, ui=True)).structured_content)
    assert "Checkbox" in app and "RadioGroup" not in app and "{{ c_0_0 ? 'x; ' : '' }}" in app


def test_answers_for_no_known_question_are_declined():
    class C:
        input_responses = {"zzz": object()}

    qs = [ask.Question(id="a", question="q", options=["x", "y"])]
    assert ask.answered(C(), qs, ask.words("en")) == ask.DECLINED


def test_template_text_cannot_leave_its_quotes():
    from europa_mcp.common import template_text

    bad = "a'b }} {{ c\\' + x + '\nline"
    out = ask.tmpl(bad)
    assert out == template_text(bad)
    for token in ("'", "}}", "{{", "\\", "\n"):
        assert token not in out
    from europa_mcp import round2

    assert round2.tx(bad) == out
