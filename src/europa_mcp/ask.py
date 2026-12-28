"""`ask_user`: ask the user back, in their language, through the best channel the app offers.

Channels: a Prefab card (apps with MCP Apps), a pop-up (elicitation), else a numbered list for the chat.
The model writes the question and option text; this module only lays them out. The answer leaves as
`answered_record(...)` (id → choice, channel, timestamp), the seam for the confirmation check.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any, Literal

import mcp.types as mcp_types
from fastmcp import Context, FastMCP
from fastmcp.apps import UI_EXTENSION_ID, AppConfig, PrefabAppConfig
from fastmcp.tools import ToolResult
from prefab_ui.actions.mcp import SendMessage
from prefab_ui.app import PrefabApp
from prefab_ui.components import (
    Button,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    Checkbox,
    Column,
    Input,
    Radio,
    RadioGroup,
    Text,
)
from pydantic import BaseModel, Field

from . import confirm, round2
from .common import READ_ONLY, UserError, safe, template_text
from .round2 import AnswerItem, DatasetRef, Declined

log = logging.getLogger("europa_mcp")

MAX_QUESTIONS = 3
MAX_OPTIONS = 8
MODES = ("card", "pop-up", "chat")
DECLINED = "the user did not answer. Do not guess: ask in chat, or say what is needed to go on."
NO_ANSWER = "(no answer)"
CARD_SHOWN = (
    "The question card is shown to the user. End the turn and wait for the user's reply; do not ask again in chat. "
    f"A question that comes back as '{NO_ANSWER}' is unanswered: ask it again."
)

# Words the model does not write. Other languages fall back to English, key by key.
UI_WORDS: dict[str, dict[str, str]] = {
    "en": {
        "submit": "Submit",
        "other": "Other (I'll type it)",
        "confirm": "Confirm",
        "decline": "Decline",
        "dataset": "Dataset",
        "from_opt": "from (optional)",
        "to_opt": "to (optional)",
        "about": "about",
        "rows": "rows",
        "you_will_get": "You will get",
        "years": "Years",
        "latest": "Latest",
        "last_5": "Last 5 years",
        "last_10": "Last 10 years",
        "all": "All",
    },
    "de": {
        "submit": "Absenden",
        "other": "Andere (ich tippe es)",
        "confirm": "Bestätigen",
        "decline": "Ablehnen",
        "dataset": "Datensatz",
        "from_opt": "von (optional)",
        "to_opt": "bis (optional)",
        "about": "etwa",
        "rows": "Zeilen",
        "you_will_get": "Sie erhalten",
        "years": "Jahre",
        "latest": "Aktuell",
        "last_5": "Letzte 5 Jahre",
        "last_10": "Letzte 10 Jahre",
        "all": "Alle",
    },
    "nl": {"submit": "Verzenden", "other": "Anders (ik typ het)"},
    "sv": {"submit": "Skicka", "other": "Annat (jag skriver det)"},
    "fi": {"submit": "Lähetä", "other": "Muu (kirjoitan itse)"},
    "et": {"submit": "Saada", "other": "Muu (kirjutan ise)"},
    "lv": {"submit": "Iesniegt", "other": "Cits (ierakstīšu pats)"},
    "nb": {"submit": "Send", "other": "Annet (jeg skriver det)"},
    "sl": {"submit": "Pošlji", "other": "Drugo (vpišem sam)"},
    "is": {"submit": "Senda", "other": "Annað (ég skrifa það)"},
    "hr": {"submit": "Pošalji", "other": "Drugo (upisat ću)"},
    "el": {"submit": "Υποβολή", "other": "Άλλο (θα το γράψω)"},
    "mk": {"submit": "Испрати", "other": "Друго (ќе го напишам)"},
    "ro": {"submit": "Trimite", "other": "Altceva (scriu eu)"},
    "sq": {"submit": "Dërgo", "other": "Tjetër (do ta shkruaj)"},
    "fr": {"submit": "Envoyer", "other": "Autre (je le saisis)", "confirm": "Confirmer"},
    "it": {"submit": "Invia", "other": "Altro (lo scrivo io)", "confirm": "Conferma"},
    "es": {"submit": "Enviar", "other": "Otro (lo escribo)", "confirm": "Confirmar"},
}
LANG_ALIAS = {"no": "nb", "nn": "nb"}


def words(language: str) -> dict[str, str]:
    """UI words for a language tag ('de', 'de-AT', 'DE'); English where a word is missing."""
    code = (language or "en").strip().lower().replace("_", "-").split("-")[0]
    return {**UI_WORDS["en"], **UI_WORDS.get(LANG_ALIAS.get(code, code), {})}


class Question(BaseModel):
    id: str
    question: str = ""
    options: list[str] = Field(default_factory=list)
    multiple: bool = False  # several options may be picked
    allow_other: bool = True  # "Other" free-text choice
    # kind="data": the server builds round 2 (years, type, breakdowns) for these statistics datasets;
    # kind="dataset": the user picks one of these (other sources) and the server issues a token for its tool.
    kind: Literal["choice", "dataset", "data"] = "choice"
    datasets: list[DatasetRef] = Field(default_factory=list)
    combine: bool = False  # kind="data": the datasets are analysed together; the user confirms all at once


def answered_record(answers: dict[str, str], mode: str) -> dict[str, Any]:
    """The answer as data: id → choice, the channel it came through and when (the confirmation seam)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    return {"answers": answers, "mode": mode, "at": datetime.now(UTC).isoformat(timespec="seconds")}


def answer_lines(questions: list[Question], answers: dict[str, str]) -> str:
    return "\n".join(f"{q.question}: {answers[q.id]}" for q in questions if q.id in answers)


def validate(questions: list[Question]) -> None:
    if not questions:
        raise UserError("ask_user needs at least one question.")
    if len(questions) > MAX_QUESTIONS:
        raise UserError(f"ask at most {MAX_QUESTIONS} questions at once; combine or drop some.")
    if len({q.id for q in questions}) != len(questions) or not all(q.id for q in questions):
        raise UserError("every question needs its own non-empty id.")
    if any(q.kind != "choice" for q in questions):
        if len(questions) > 1:
            raise UserError("a kind='data' or kind='dataset' question must be asked alone, in its own ask_user call.")
        validate_datasets(questions[0])
        return
    for q in questions:
        if not q.question.strip():
            raise UserError(f"question '{q.id}' has no text.")
        if not 2 <= len(q.options) <= MAX_OPTIONS:
            raise UserError(f"question '{q.id}' needs 2-{MAX_OPTIONS} options (got {len(q.options)}).")


def validate_datasets(q: Question) -> None:
    top = round2.MAX_DATASETS if q.kind == "data" else MAX_OPTIONS
    if not 1 <= len(q.datasets) <= top:
        raise UserError(f"question '{q.id}' needs 1-{top} datasets (got {len(q.datasets)}).")
    for r in q.datasets:
        if not r.dataset_id.strip():
            raise UserError(f"question '{q.id}': every dataset needs a dataset_id.")
        if q.kind == "data" and not r.country.strip():
            raise UserError(f"question '{q.id}': every dataset needs its country (the office's code).")
        if q.kind == "dataset" and not r.tool.strip():
            raise UserError(f"question '{q.id}': every dataset needs the tool that reads it (e.g. dataeu_preview).")


def modern_protocol(ctx: Context) -> bool:
    """2026-07-28 connections: no asking mid-call; the tool returns input_required instead."""
    try:
        return bool(ctx._is_modern_protocol())  # FastMCP has no public accessor yet
    except Exception:  # noqa: BLE001
        return False


def can_elicit(ctx: Context | None) -> bool:
    """Does the connected app support elicitation (asking the user from the server)?"""
    try:
        caps = ctx.session.client_params.capabilities if ctx else None
    except Exception:  # noqa: BLE001 - no session (e.g. called outside a request)
        return False
    return getattr(caps, "elicitation", None) is not None


def can_show_card(ctx: Context | None) -> bool:
    try:
        return bool(ctx and ctx.client_supports_extension(UI_EXTENSION_ID))
    except Exception:  # noqa: BLE001
        return False


# --- chat ---------------------------------------------------------------------------------------


def chat_text(questions: list[Question], language: str) -> str:
    out = [f"No pop-up or card is available: ask the user these in chat, in {language}, then go on with their answers."]
    for n, q in enumerate(questions, 1):
        opts = " | ".join(q.options)
        tail = " (several may be picked)" if q.multiple else ""
        out.append(f"{n}. {q.question} [{opts}]{tail}")
    return "\n".join(out)


# --- pop-up -------------------------------------------------------------------------------------


def pop_options(q: Question, w: dict[str, str]) -> list[str]:
    return [*q.options, *([w["other"]] if q.allow_other else [])]


def render_answers(questions: list[Question], raw: dict[str, Any], w: dict[str, str]) -> str:
    """Pop-up answers (str or list per id) as '<question>: <answer>' lines, with the 'Other' note."""
    answers: dict[str, str] = {}
    typed: list[str] = []
    for q in questions:
        val = raw.get(q.id)
        picked = [str(x) for x in val] if isinstance(val, list) else [str(val)] if val not in (None, "") else []
        if w["other"] in picked:
            typed.append(q.question)
        answers[q.id] = ", ".join(picked)
    out = answer_lines(questions, answers)
    if typed:
        out += "\n# 'Other' was picked: ask the user this one in chat: " + "; ".join(typed)
    return out


async def pop_up_old(ctx: Context, questions: list[Question], w: dict[str, str]) -> str:
    """Older protocol: one pop-up per question, asked in the middle of the call."""
    raw: dict[str, Any] = {}
    for q in questions:
        opts = pop_options(q, w)
        try:
            res = await ctx.elicit(q.question, [opts] if q.multiple else opts, response_title=q.question[:60])
        except Exception as e:  # noqa: BLE001 - the client refused or failed
            log.info("elicitation failed: %s", e)
            return DECLINED
        if getattr(res, "action", "") != "accept":
            return DECLINED
        raw[q.id] = getattr(res, "data", None)
    return render_answers(questions, raw, w)


def input_required(questions: list[Question], w: dict[str, str]) -> mcp_types.InputRequiredResult:
    """2026-07-28 protocol: end this call with the questions; the app asks the user and calls again."""
    requests = {}
    for q in questions:
        opts = pop_options(q, w)
        field: dict[str, Any] = (
            {"type": "array", "title": q.question, "items": {"type": "string", "enum": opts}}
            if q.multiple
            else {"type": "string", "title": q.question, "enum": opts}
        )
        schema = {"type": "object", "required": ["value"], "properties": {"value": field}}
        requests[q.id] = mcp_types.ElicitRequest(
            params=mcp_types.ElicitRequestFormParams(message=q.question, requested_schema=schema)
        )
    return mcp_types.InputRequiredResult(input_requests=requests)


def answered(ctx: Context | None, questions: list[Question], w: dict[str, str]) -> str | None:
    """2026-07-28 protocol, second round: the user's answers, DECLINED if closed, None if not asked yet."""
    try:
        responses = ctx.input_responses if ctx else None
    except Exception:  # noqa: BLE001
        return None
    if not responses:
        return None
    if not any(q.id in responses for q in questions):
        return DECLINED
    raw: dict[str, Any] = {}
    for q in questions:
        res = responses.get(q.id)
        if res is None or getattr(res, "action", "") != "accept":
            return DECLINED
        raw[q.id] = (getattr(res, "content", None) or {}).get("value")
    return render_answers(questions, raw, w)


# --- card ---------------------------------------------------------------------------------------


def tmpl(s: str) -> str:
    return template_text(s)


def card(questions: list[Question], w: dict[str, str], title: str | None) -> PrefabApp:
    """One card: every question (radio or checkboxes, an 'other' field), one submit that messages the answers."""
    state: dict[str, Any] = {}
    lines: list[str] = []
    conds: list[str] = []
    with PrefabApp(css_class="p-4") as app:
        with Card():
            if title:
                with CardHeader():
                    CardTitle(title)
            with CardContent():
                with Column(gap=5):
                    for i, q in enumerate(questions):
                        with Column(gap=2):
                            Text(q.question, css_class="font-medium")
                            others = [f"o_{i}"] if q.allow_other else []
                            if q.multiple:
                                keys, picks = [], []
                                for j, opt in enumerate(q.options):
                                    state[f"c_{i}_{j}"] = False
                                    Checkbox(label=opt, name=f"c_{i}_{j}")
                                    keys.append(f"c_{i}_{j}")
                                    picks.append(f"{{{{ c_{i}_{j} ? '{tmpl(opt)}; ' : '' }}}}")
                                head = "".join(picks) + (f"{{{{ o_{i} }}}}" if q.allow_other else "")
                            else:
                                keys = [f"q_{i}"]
                                state[f"q_{i}"] = ""
                                with RadioGroup(name=f"q_{i}"):
                                    for opt in q.options:
                                        Radio(option=opt, label=opt)
                                head = f"{{{{ o_{i} ? o_{i} : q_{i} }}}}" if q.allow_other else f"{{{{ q_{i} }}}}"
                            if q.allow_other:
                                state[f"o_{i}"] = ""
                                Input(name=f"o_{i}", placeholder=w["other"])
                            has = " || ".join([*keys, *others])
                            conds.append(f"({has})")
                            lines.append(f"{tmpl(q.question)}: {{{{ ({has}) ? '' : '{NO_ANSWER}' }}}}{head}")
                    Button(
                        w["submit"],
                        disabled="{{ !(" + " && ".join(conds) + ") }}",
                        on_click=SendMessage("\n".join(lines)),
                    )
    app.state = state
    return app


async def confirm_with_user(ctx: Context | None, q: Question, language: str, w: dict[str, str], title: str | None):
    """Round 2 (kind='data') or a dataset pick (kind='dataset'): card, pop-up, else the chat."""
    refs = q.datasets
    if can_show_card(ctx):
        plans: list[round2.Plan] = []
        if q.kind == "data" and (len(refs) == 1 or q.combine):  # nothing to choose between: describe them now
            plans = await round2.load(refs, list(range(len(refs))))
        app = round2.card(q.kind, refs, plans, q.combine, w, title)
        return ToolResult(content=CARD_SHOWN, structured_content=app)
    if can_elicit(ctx):
        try:
            if modern_protocol(ctx):
                return await round2.modern(ctx, q.kind, refs, q.combine, w)
            return await round2.popup(ctx, q.kind, refs, q.combine, w)
        except Declined:
            return DECLINED
    listed = "\n".join(round2.pick_options(refs))
    return (
        f"No pop-up or card is available, so the choice cannot be confirmed in the app. Ask the user in chat, in "
        f"{language}, which of these to use (and the years and type of data), then fetch it; the data will say "
        f"'dataset choice: not confirmed by the user in the app'.\n{listed}"
    )


async def record_answer_text(ctx: Context | None, kind: str, items: list[AnswerItem], pick: str, nonce: str) -> str:
    """The card's button: the confirmation(s) for what the user chose ('pick': the next card's call instead)."""
    if not can_show_card(ctx):
        raise UserError("record_answer is the card's button, not a tool.")
    if kind not in ("data", "dataset", "pick"):
        raise UserError("kind must be 'data', 'dataset' or 'pick'.")
    if str(pick).strip().isdigit():
        n = int(pick)
        if not 0 <= n < len(items):
            raise UserError("unknown dataset choice.")
        items = [items[n]]
    if not items:
        raise UserError("nothing to record: no dataset was chosen.")
    if kind == "dataset" and round2.bad_day(items):  # before the nonce: the card stays usable
        return "Enter the sitting day as YYYY-MM-DD on the card and confirm again."
    targets = [round2.target_of(i.country, i.tool, i.dataset_id) for i in items]
    if not confirm.use_nonce(nonce, kind, targets):
        raise UserError("record_answer is the card's button, not a tool.")
    if kind == "pick":
        it = items[0]
        ref = DatasetRef(country=it.country, dataset_id=it.dataset_id, title=it.title, preselect=it.filters)
        q = [{"id": "data", "kind": "data", "datasets": [ref.model_dump(exclude_defaults=True)]}]
        return (
            f"The user picked {it.title or it.dataset_id}. Show the card for it now (years, type of data, "
            f"breakdowns) with: ask_user(questions={json.dumps(q, ensure_ascii=False)}). Nothing is confirmed yet."
        )
    return await round2.mint(kind, items, "card")


# --- the tool -----------------------------------------------------------------------------------


def register(mcp: FastMCP) -> None:
    @mcp.tool(app=PrefabAppConfig(), annotations=READ_ONLY, output_schema=None)
    @safe
    async def ask_user(
        questions: list[Question],
        language: str = "en",
        title: str | None = None,
        ctx: Context | None = None,
    ) -> ToolResult | mcp_types.InputRequiredResult | str:
        """Ask the user 1-3 questions {id, question, options, multiple?} in their language; you write the text.
        To confirm data, ask ONE question alone: {id, kind: "data" | "dataset", datasets: [{country, dataset_id, title,
        preselect?}] (data, 1-5; combine) or [{tool, dataset_id, title}] (ep_votes: id = day YYYY-MM-DD)}; pass the same confirmation for every call on that dataset; another dataset needs a new confirmation."""
        validate(questions)
        w = words(language)
        if questions[0].kind != "choice":
            return await confirm_with_user(ctx, questions[0], language, w, title)
        if can_show_card(ctx):
            return ToolResult(content=CARD_SHOWN, structured_content=card(questions, w, title))
        if can_elicit(ctx):
            if modern_protocol(ctx):
                done = answered(ctx, questions, w)
                return input_required(questions, w) if done is None else done
            return await pop_up_old(ctx, questions, w)
        return chat_text(questions, language)

    @mcp.tool(app=AppConfig(visibility=["app"]), output_schema=None)
    @safe
    async def record_answer(
        kind: str, items: list[AnswerItem], pick: str = "", nonce: str = "", ctx: Context | None = None
    ) -> str:
        """The question card's confirm button (not for the model): issues the confirmation tokens."""
        return await record_answer_text(ctx, kind, items, pick, nonce)
