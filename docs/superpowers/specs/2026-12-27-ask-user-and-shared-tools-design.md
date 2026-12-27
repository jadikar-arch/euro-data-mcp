# Ask the user back, and fewer tools: design

Status: draft for approval (2026-12-27). Branch: `feat/ask-user-shared-tools`, from `feat/pxweb-batch-2`
(batch 1 is not merged yet; this branch rebases onto `main` once it is).

## Intent

People ask europa-mcp questions in their own language, often without naming a country ("Arbeitslosenquote",
"inflacioni", "broj stanovnika"). Today the model guesses the country and the period, and with 79 tools it can
also pick the wrong one of 13 look-alike tool families. Both cost accuracy. The fix follows the flow the user
described:

1. The user asks, in any language.
2. When the question is unclear, the model asks back, in the user's language, with a clickable card
   (country, topic, period) instead of guessing.
3. A router (`find_data`) sends the clarified question to the right source.
4. The mapping picks the exact table or endpoint and returns the next call.
5. The tool returns the data; the model does the analysis.

**Who uses it:** government officials, for official work. A wrong country, a wrong table or a number without
its source is not acceptable. That is why there are two rounds of questions (first what is meant, then
which dataset) and why every answer names its dataset and source in full.

Steps 3–5 exist. This work adds step 2 and cuts the tool count so step 3 picks from fewer, clearer tools.

## Goals

1. **`ask_user` tool.** The model asks one to three short questions with options, written by the model in the
   user's language. The server shows them in the best way the app supports (see Approaches, B):
   an app card (MCP Apps), else a pop-up form (elicitation), else text the model asks in chat.
2. **`find_data` knows when to ask.** It takes an optional `country` and, when a question is ambiguous, returns
   a short "ask first" block with the suggested `ask_user` call and its options above the ranked list
   (the list stays). When the question is clear it never asks.
3. **Four shared tools replace the 52 PxWeb tools.** `stats_search`, `stats_describe`, `stats_codes`,
   `stats_data`, each with a required `country` parameter (a fixed list of codes). 79 tools → 32 (31 + `ask_user`).
4. **Upgrade FastMCP** 4.1.0 → 4.2.11 (fixes to elicitation wire names, #7369, #7310, 4.2.7 property names) and
   add the `fastmcp[apps]` extra (`prefab-ui`) for the card.
5. **A full citation in every data answer.** Today the last line is `source: <link> · licence: <licence>`.
   It becomes a citation block that every data tool prints (one shared helper, replacing `source_line`):
   ```
   source: Eurostat (European Union) · dataset une_rt_a "Unemployment by sex and age - annual data"
           · updated 2026-12-10 · retrieved 2026-12-27
           · https://ec.europa.eu/eurostat/databrowser/view/une_rt_a/default/table?lang=en
           · licence: CC BY 4.0, © European Union (Eurostat)
   query: eurostat_data("une_rt_a", {"geo":["AT"],"age":["Y15-74"],"unit":["PC_ACT"],"sex":["T"]}, last_n=2)
   ```
   Office, dataset id and title, last update (when the API gives it), retrieval date, link, licence, and the
   exact call that reproduces the numbers. The server instructions and every country guide tell the model to
   show this block with every answer, unchanged, and to cite each dataset when an answer uses several.
6. **Close the test gap** found on 2026-12-27: the live test calls search, describe, codes and data for every
   PxWeb country (today only describe).

## Non-goals

- Merging CBS, GovData/Destatis or Eurostat into `stats_*`. Their parameters differ (`measures`, `latest`,
  `agency`); forcing them in makes the shared tools harder to use. Eurostat already has one set with `agency`.
- Translating on the server. The model writes the questions and options; it already speaks the language.
- Batch 2/3 countries. But the design must let them plug into `stats_*` with no new tools (see Shared tools).
- Keeping the old tool names as aliases. Aliases are tools again, which is what this removes (my call).

## Anti-goals (a failure even if it works)

- Asking when the question is already clear ("unemployment in Bavaria 2024", "työttömyysaste Helsinki").
- More than two rounds of questions for one user question: at most one clarification round (country, topic,
  period) and one dataset pick.
- A card that breaks or shows junk in apps without MCP Apps support.
- Picking a dataset for the user when more than one matches (official use: round 2 is never skipped).
- A data answer without its citation block, or with a citation the model rewrote.
- Any number that does not come from a tool result (the existing answering rules stay as they are).
- `find_data` hit@3 on the dev set dropping below 0.95, or the holdout dropping below its current 32/45.

## Constraints

- Python FastMCP server, `fastmcp>=4.2.11,<5`. Works over stdio (`uvx europa-mcp`) and HTTP.
- Both MCP protocol eras: older connections ask mid-call (`ctx.elicit`); 2026-07-28 connections return
  `InputRequiredResult` and get the answer on the next call. `find_data` already handles both; reuse that code.
- The user releases to PyPI. This is a breaking rename: the version bump (suggested 0.7.0) and release are theirs.
  CHANGELOG lists every old → new name.
- Offline tests (respx), live tests (`-m live`), smoke script and the `find_data` eval all stay green.

## Approaches (picked: B)

- **A. FastMCP's built-in `Choice` card.** Almost no code, but one question per card (three rounds for country,
  topic, period) and a fixed English reply ("— I selected: …"). Rejected: too many rounds, wrong language.
- **B. One `ask_user` tool with our own small Prefab card, falling back to the pop-up form, then to chat.**
  One round, all questions at once, the user's language, works in every app, reuses the existing elicitation
  code. A little more code than A. **Picked by the user.**
- **C. Pop-up forms only.** No new dependency, but no card in apps that only render MCP Apps (for example
  Claude, ChatGPT), and the look depends on the app. Rejected.

## Design

### The flow

```
user: "Wie hoch ist die Arbeitslosenquote?"
model → find_data("Arbeitslosenquote")
find_data → ask first: German is spoken in DE, AT, CH; no country named.
            suggested: ask_user(questions=[{q:"Für welches Land?", options:[Deutschland, Österreich, Schweiz,
            EU-Vergleich]}, {q:"Welcher Zeitraum?", options:[aktuell, letzte 5 Jahre, …]}], language="de")
model → ask_user(...)          (the model may reword; it writes in the user's language)
user picks Österreich · letzte 5 Jahre
model → find_data("Arbeitslosenquote", country="at")
find_data → ranked list (Eurostat with geo=AT first: Austria has no national source yet)
            round 2: the user picks the dataset (pop-up, or the list in chat)
model → eurostat_data(..., filters={"geo":["AT"]}, last_n=5) → analysis, with the source line
```

### `ask_user`

- Signature (proposal): `ask_user(questions: list[Question], language: str = "en", title: str | None = None)`,
  `Question = {id, question, options: list[str], multiple: bool = False, allow_other: bool = True}`.
  Max 3 questions, max 8 options each.
- Channel, chosen per call:
  1. App supports MCP Apps (`ctx.client_supports_extension(UI_EXTENSION_ID)`): a Prefab card, all questions
     on one card, one button per option (or a select when there are many), an "other" text field when
     `allow_other`, one Submit. Submit sends one message back as the user (Prefab `SendMessage`), one line per
     question: `<question>: <answer>`. The tool result the model sees says: the card is shown; end the turn
     and wait for the user's reply message; do not ask again in chat.
  2. Else the app supports elicitation: a pop-up form, one enum field per question (flat schema, as MCP
     requires), via `ctx.elicit` or `InputRequiredResult` depending on the protocol. The tool returns the answers.
     `allow_other` adds an "Other (I'll type it)" option; when picked, the result tells the model to ask that
     question in chat.
  3. Else: the tool returns the questions as text with "ask the user these in chat, in <language>, then call
     find_data with the answers".
- UI words the model does not write (Submit, Other, Skip): a small table for the languages covered
  (en, de, nl, sv, fi, et, lv, nb, sl, is, hr, el, mk, ro, sq, fr, it, es); English otherwise.
- Declined or closed: return "the user did not answer; ask in chat or use the best guess and say which".

### `find_data` decides when to ask

- New optional `country` (ISO2, or `eu` for EU-wide): restricts and orders results like a named country does
  today (`pointed_at`), and suppresses asking.
- `country` is treated exactly as if the question named that country (`pointed_at`, `coverage_notes`): its
  sources are ordered first, nothing is filtered out; a country without a package gets today's Eurostat `geo`
  hint; `eu` orders the EU sources first. (Calls settled after the builder check, 2026-12-27.)
- Language is detected only through the word lists that already exist (`language_words()`, built from the
  country packages). Each detected list maps to the countries that share that language:
  de/ch lists → DE, AT, CH, LI; se → SE, FI; md → RO, MD; cy → GR, CY; xk → AL, XK; nl → NL, BE.
  French and Italian join when batch 2 adds their packages; no extra word lists are written now.
- Ask first when **no country is named or given** and one of:
  - the question's language is spoken in several countries (the table above);
  - the top matches come from two or more countries' national sources and no single comparable EU table leads
    (today's `country_choice_note` condition).
- Do not ask when the language is spoken in one covered country only (Finnish, Estonian, Latvian, Icelandic,
  Croatian, Slovenian, Macedonian), or the question names a comparison ("compare", two countries).
- Period: offered as the second question only together with a country question; never asked on its own
  (default: the latest period, said in the answer).
- The "ask first" block is text the model reads: the reason, the suggested `ask_user` arguments in the
  question's language where the server has the country names (local names already exist in `common.py`),
  otherwise in English for the model to translate. The ranked list still follows below it, so a model that
  skips asking still has the matches.
- Countries without a national source (AT, RO, AL, GR, BE, LU, FR, IT, LI) are valid options: they route to
  Eurostat with a `geo` filter, as `coverage_notes` does today.

### `find_data`'s own pick pop-up

- `find_data`'s parameter `ask_user` is renamed `pick` (so it is not confused with the new tool); its
  behaviour, the dataset-pick pop-up, is unchanged except as decided below.
- Decided by the user (2026-12-27): after the clarification round, once `find_data` has found sources, the
  model may ask a second round so the user picks the dataset. So the dataset pick stays as today: it still
  pops up when there are several matches, also after a clarification; it is never skipped, and the model never
  picks for the user. When only one dataset matches, the model still names it (id, title, office) before
  fetching. Two rounds at most; no third.
- In the flow: user asks → (round 1) `ask_user`: country / topic / period → `find_data(..., country=…)` →
  (round 2) dataset pick from the ranked matches → data call → analysis.

### Shared tools

- `stats_search(country, query, include_discontinued=False, limit=10)`,
  `stats_describe(country, table_id)`, `stats_codes(country, table_id, variable, query=None, limit=50)`,
  `stats_data(country, table_id, filters, last_n=None, limit=…)`: same behaviour and output as today's
  `<prefix>_*`. `country` is a `Literal` of the codes that have a PxWeb source, so the schema lists them.
- One description per tool lists the offices once ("se Sweden (SCB), fi Finland (StatFin), …"); language tips
  stay in `country_guide(code)`.
- A small registry, `country → connector`, dispatches the call. PxWeb is the first connector; batch 2's SDMX
  connector registers its countries in the same registry, so FR, IT, LU, LT add no tools.
- Every "next call" and error hint in `pxweb.py` becomes `stats_describe("se", "<id>")` and so on. The map
  snapshot's `call` fields are rewritten to the new names (builder's choice: script over the snapshot or a
  rebuild).
- Updated everywhere the old names appear (423 mentions in 37 files): country skills, overview skill,
  instructions, README and the 11 translations, DEVELOPMENT, add-country and weekly-update skills, smoke script,
  eval cases, tests. A test fails if any old `<prefix>_<verb>` name is left in `src/`, `skills/` or docs.

### Testing

- Offline: `ask_user` on each channel (fake client capabilities: apps, elicitation old and new protocol,
  neither); declined and closed answers; `find_data` asks / does not ask on a table of questions (below);
  `stats_*` on fake PxWeb offices (today's `test_pxweb.py` cases, renamed); the tool list is exactly 32.
- Ask / don't-ask cases (added to the eval as a second check): "Arbeitslosenquote" asks (DE/AT/CH);
  "Arbeitslosenquote Bayern" doesn't; "työttömyysaste" doesn't (FI); "arbetslöshet" asks (SE/FI);
  "populația" asks (RO/MD); "inflacioni në Kosovë" doesn't; "unemployment" (English, no country) asks only if
  the matches come from several countries, as today; "compare unemployment Norway Sweden" doesn't.
- Citation: a test calls every data tool (offline, mocked) and checks the block has office, id, title,
  retrieval date, link, licence and a `query:` line that, run again, returns the same rows.
- Live: for each PxWeb country, `stats_search`, `stats_describe`, `stats_codes`, `stats_data` on its first
  headline table.
- Smoke script and eval updated to the new names; eval thresholds unchanged.
- Card channel offline: a fake client that declares the MCP Apps extension gets a Prefab result and the
  "wait for the reply" text; that test plus the hand check below is enough.
- Card rendering: checked by hand with `fastmcp dev apps` and in at least one app with MCP Apps support; the
  user confirms in the apps they use.

### Rollout

One PR from `feat/ask-user-shared-tools`, after batch 1's PR. CHANGELOG "Unreleased": the new tools, the
rename table, the dependency change. No version bump, no release (the user's).

## Left to the builder

- Prefab layout details of the card; how many options switch buttons to a select.
- Where the language → countries table and the UI word table live (`common.py` or a new module).
- Rewriting the snapshot's calls by script or by rebuild.
- Internal names of the registry and helpers; the exact text of the "ask first" block, within the rules above.
- Whether `ask_user` is a FastMCPApp `@app.ui()` tool or a plain tool with `app=` metadata, as long as apps
  without MCP Apps support get the form or chat fallback and never "[Rendered Prefab UI]" alone.
