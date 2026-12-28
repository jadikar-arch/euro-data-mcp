# Ask the user back, one way to every statistics office, and no data without the user's choice: design

Status: draft for approval (2026-12-27). Branch: `feat/ask-user-shared-tools`, from `feat/pxweb-batch-2`
(batch 1 is not merged yet; this branch rebases onto `main` once it is).

## Intent

People ask europa-mcp questions in their own language, often without naming a country ("Arbeitslosenquote",
"inflacioni", "broj stanovnika"). Today the model guesses the country and the period, it can pick the wrong one
of 79 tools (13 look-alike PxWeb families plus separate Eurostat, CBS and Destatis tools), and it can fetch
numbers from a dataset the user never chose. The fix follows the flow the user described:

- **Unclear question:** round 1, a card with choices (country, topic) → the server finds the data → round 2,
  the user confirms the data (source, dataset, years, type of data: measure, unit, breakdowns) → data with a
  full citation → the model does the analysis and says how it did it.
- **Clear question:** no round 1; find the data → round 2 → data → analysis and how it was done.

Round 2 is never skipped. The analysis, including combining several datasets, is done by the model; the
server's job is that the data is read correctly and joins correctly, and the model's job is to always tell the
user how it was done, so the user knows how certain the result is.

**Who uses it:** government officials, journalists, Members of the European Parliament, members of national
parliaments, analysts at financial institutions, for official and published work. A wrong country, a wrong table, a dataset the user
did not choose, or a number without its source is not acceptable. Hence: two rounds of questions (what is
meant, then which dataset), a server-side check that the user chose the dataset, one way of working for every
statistics office (no special cases), and a full citation with every answer.

## Goals

1. **`ask_user` tool.** The model asks one to three short questions with options, written by the model in the
   user's language. The server shows them in the best way the app supports (see Approaches, B): an app card
   (MCP Apps), else a pop-up form (elicitation), else text the model asks in chat.
2. **`find_data` knows when to ask.** It takes an optional `country`; when a question is ambiguous it returns a
   short "ask first" block with the suggested `ask_user` call above the ranked list (the list stays). When the
   question is clear it never asks.
3. **One set of four tools for every statistics office**: Eurostat (`eu`), CBS (`nl`), Destatis (`de`) and the
   13 PxWeb offices, and every office added later. `stats_search`, `stats_describe`, `stats_codes`,
   `stats_data`, each with a required `country`. They replace `eurostat_*` (4), `cbs_search/describe/codes/data`
   (4), `govdata_table` (1) and the 52 PxWeb tools. **79 tools → 23.**
4. **No numbers from a dataset the user did not choose** (server-enforced; see The confirmation check).
5. **A full citation in every data answer**, including how the dataset was chosen (see Citation).
6. **Upgrade FastMCP** 4.1.0 → 4.2.11 (elicitation fixes #7369, #7310, 4.2.7 property names) and add the
   `fastmcp[apps]` extra (`prefab-ui`) for the card.
7. **One data format for every office** that is read correctly and joins correctly (see Data format).
8. **"How this was done"** at the end of every answer (see Method summary).
9. **Close the test gap** found on 2026-12-27: the live test calls all four `stats_*` tools for every country.

## Non-goals

- Translating on the server. The model writes the questions and options; it already speaks the language.
- Batch 2/3 countries. But they must plug into `stats_*` with no new tools (see Shared tools).
- Keeping old tool names as aliases. Aliases are tools again (my call; CHANGELOG lists old → new).
- Server-side analysis, joining or calculation. The model does these; the server provides clean, joinable data
  and the rules for using it (decided by the user, 2026-12-27).
- Merging the tools that are not statistics tables: data.europa.eu (7), GovData's file catalogue
  (`govdata_search`, `govdata_dataset`, `govdata_preview`), European Parliament (3), agri-food (2) and
  `cbs_releases` (a release calendar). They do different jobs. They follow the same rules: found through
  `find_data` or their own search, confirmed by the user, full citation.

## Anti-goals (a failure even if it works)

- Asking when the question is already clear ("unemployment in Bavaria 2024", "työttömyysaste Helsinki").
- More than two rounds of questions for one user question: at most one clarification round and one dataset pick.
- The model picking a dataset for the user, or numbers returned for a dataset the user did not confirm in an
  app that could have asked.
- A statistics office that works differently from the others (a missing verb, a differently named parameter).
- A data answer without its citation block, or with a citation the model rewrote.
- Guessing when the user declines to answer.
- Data that can be misread: a unit, scale (thousands), price basis or flag that is not on the data; a missing
  value shown as 0; an aggregate (EU27, Total) that looks like one more country or group; rows silently cut.
- An answer that combines or computes without saying how.
- A card that breaks or shows junk in apps without MCP Apps support.
- Any number that does not come from a tool result (the existing answering rules stay).
- `find_data` hit@3 on the dev set below 0.95, or the holdout below its current 32/45.

## Constraints

- Python FastMCP server, `fastmcp>=4.2.11,<5`. Works over stdio (`uvx europa-mcp`) and HTTP.
- Both MCP protocol eras: older connections ask mid-call (`ctx.elicit`); 2026-07-28 connections return
  `InputRequiredResult` and get the answer on the next call. `find_data` already handles both; reuse that code.
  The 2026-07-28 protocol has no server session to keep state in, so the confirmation must travel with the
  calls (a signed token), not live only in server memory.
- The user releases to PyPI. This is a breaking change: the version bump (suggested 0.7.0) and release are
  theirs. CHANGELOG lists every old → new name.
- Offline tests (respx), live tests (`-m live`), smoke script and the `find_data` eval all stay green.

## Approaches (picked: B)

- **A. FastMCP's built-in `Choice` card.** Almost no code, but one question per card (three rounds for country,
  topic, period) and a fixed English reply ("— I selected: …"). Rejected: too many rounds, wrong language.
- **B. One `ask_user` tool with our own small Prefab card, falling back to the pop-up form, then to chat.**
  One round, all questions at once, the user's language, works in every app, reuses the existing elicitation
  code. **Picked by the user.**
- **C. Pop-up forms only.** No new dependency, but no card in apps that only render MCP Apps, and the look
  depends on the app. Rejected.

For the tools, the user rejected a halfway merge (PxWeb shared, Eurostat and CBS separate) as inconsistent:
every statistics office goes through the same four tools.

## Design

### The flow

```
user: "Wie hoch ist die Arbeitslosenquote?"
model → find_data("Arbeitslosenquote")
find_data → ask first: German is spoken in DE, AT, CH, LI; no country named.
            suggested: ask_user(questions=[{q:"Für welches Land?", options:[Deutschland, Österreich, Schweiz,
            EU-Vergleich]}, {q:"Welcher Zeitraum?", options:[aktuell, letzte 5 Jahre, …]}], language="de")
model → ask_user(...)                                  round 1 (the model writes in the user's language)
user picks Österreich · letzte 5 Jahre
model → find_data("Arbeitslosenquote", country="at")
find_data → ranked list (Eurostat with geo=AT first: Austria has no national source yet)
            round 2: the user picks une_rt_a in the pop-up → result carries confirmation token
model → stats_data("eu", "une_rt_a", {"geo":["AT"], …}, last_n=5, confirmation="<token>")
      → values + citation block → analysis
```

### `ask_user`

- Signature (proposal): `ask_user(questions: list[Question], language: str = "en", title: str | None = None)`,
  `Question = {id, question, options: list[str], multiple: bool = False, allow_other: bool = True}`.
  Max 3 questions, max 8 options each. A question may instead offer datasets (`kind: "dataset"`, options as
  `{source, id, title}` from any search result, e.g. `dataeu_search`); picking one yields a confirmation token,
  exactly like `find_data`'s pick.
- Channel, chosen per call:
  1. App supports MCP Apps (`ctx.client_supports_extension(UI_EXTENSION_ID)`): a Prefab card, all questions on
     one card, one button per option (or a select when there are many), an "other" text field when
     `allow_other`, one Submit. Submit first calls an app-only server tool that records the answer (and issues
     the token for a dataset pick), then sends one message back as the user (Prefab `SendMessage`), one line
     per question, `<question>: <answer>`, plus the token line for a dataset. The tool result the model sees
     says: the card is shown; end the turn and wait for the user's reply; do not ask again in chat.
  2. Else the app supports elicitation: a pop-up form, one enum field per question (flat schema, as MCP
     requires), via `ctx.elicit` or `InputRequiredResult` depending on the protocol. The tool returns the
     answers (and the token for a dataset). `allow_other` adds "Other (I'll type it)"; when picked, the result
     tells the model to ask that question in chat.
  3. Else: the tool returns the questions as text: "ask the user these in chat, in <language>, then call
     find_data with the answers". No token can be issued (see the check).
- UI words the model does not write (Submit, Other): a small table for the languages covered
  (en, de, nl, sv, fi, et, lv, nb, sl, is, hr, el, mk, ro, sq, fr, it, es); English otherwise.
- Declined or closed: "the user did not answer. Do not guess: ask in chat, or say what is needed to go on."

### `find_data` decides when to ask

- New optional `country` (ISO2, or `eu` for EU-wide), treated exactly as if the question named that country
  (`pointed_at`, `coverage_notes`): its sources are ordered first, nothing is filtered out; a country without
  a package gets today's Eurostat `geo` hint; `eu` orders the EU sources first. A given `country` suppresses
  the "ask first" block.
- Language is detected only through the word lists that exist (`language_words()`, from the country packages).
  Each list maps to the countries that share that language: de/ch lists → DE, AT, CH, LI; se → SE, FI;
  md → RO, MD; cy → GR, CY; xk → AL, XK; nl → NL, BE. French and Italian join with batch 2's packages.
- Ask first when **no country is named or given** and either the question's language is spoken in several
  countries (the table above), or the top matches come from two or more countries' national sources and no
  single comparable EU table leads (today's `country_choice_note` condition).
- Do not ask when the language is spoken in one covered country only (Finnish, Estonian, Latvian, Icelandic,
  Croatian, Slovenian, Macedonian), or the question is a comparison ("compare", two countries named).
- Period: offered only as a second question together with a country question (default: the latest period,
  said in the answer).
- The "ask first" block: the reason, and the suggested `ask_user` arguments in the question's language where
  the server has the local country names (in `common.py`), otherwise English for the model to translate.
- Countries without a national source (AT, RO, AL, GR, BE, LU, FR, IT, LI) are valid options: they route to
  Eurostat with a `geo` filter.

### Round 2: the user confirms the data

- `find_data`'s parameter `ask_user` is renamed `pick` (not to be confused with the new tool).
- Decided by the user: round 2 confirms the data, always, whether or not round 1 happened. The model never
  picks for the user. Two rounds at most.
- The round-2 card (or pop-up) is **built by the server**, not written by the model, from the dataset's own
  description, so it can only offer what exists:
  1. dataset: the ranked matches (source, id, title, period covered); with one match, that one to confirm;
  2. years: the first and last period available, with presets (latest, last 5, last 10, all) and from/to;
  3. type of data: the measure or unit (e.g. % of labour force, thousand persons), and the breakdowns the
     question needs (geo, sex, age…), with their totals marked;
  plus a line "what you will get": e.g. "Austria, 2021–2025, annual, % of labour force, about 5 rows".
  The model may pre-select options from the question; the user changes or confirms them.
- Building it needs the dataset's dimensions: the card uses `stats_describe` internally after the dataset
  choice; for a pop-up (flat form) the dataset is asked first and the rest in the same round's second form,
  still counted as round 2. Labels come from the office's metadata (English or local, as the office offers);
  the card's own words from the UI word table.
- A dataset the user names themselves ("use une_rt_a") goes straight to this card.
- For a comparison or a combined analysis, the card lists every dataset involved, each with its years and
  type, and the user confirms all at once.

### The confirmation check (server-enforced)

- When the user confirms the data in round 2 (or picks a dataset in an `ask_user` dataset question), the server
  issues a **confirmation token**: signed (HMAC), carrying source, dataset id, the confirmed years and filters,
  channel (card or pop-up) and time; valid for 24 hours. A data call whose dataset, years or filters differ
  from what was confirmed is refused like a call without a token. (The confirmed query is fixed; to change it,
  the user confirms again.) The pick result tells the model to pass it.
- Every tool that returns data rows takes `confirmation`: `stats_data`, `agri_data`, `dataeu_preview`,
  `govdata_preview`, `ep_votes`, `ep_meps`, `ep_query`. Tools that return no numbers (search, describe, codes,
  `find_data`, `country_guide`, dataset details) stay open.
- A data call without a valid token for that dataset:
  - in an app that supports cards or pop-ups: **refused**, returns no numbers: "Dataset not confirmed by the
    user. Call find_data (or ask_user with the dataset) and let the user choose."
  - in an app that supports neither: the server cannot see the user's chat answer, so it cannot prove the
    choice. It returns the data, and the citation says **"dataset choice: not confirmed by the user in the
    app"**.
- The card path relies on the host hiding app-only tools and `structuredContent` from the model; `record_answer` also needs a single-use, 30-minute nonce bound to the card's datasets (defence in depth).
- Key: random per process by default; `EUROPA_CONFIRM_KEY` (≥ 32 bytes) for several server replicas.
- `EUROPA_REQUIRE_CONFIRMATION=0` turns the check off for developers and the test suite; the citation then
  says "dataset choice: check turned off (developer setting)". On by default.
- Server instructions lose "unless you already know the dataset id": every data request goes through
  `find_data` (or a search tool) and the user's choice.

### Citation

Every data tool ends with the same block (one shared helper, replacing `source_line`):

```
source: Eurostat (European Union) · dataset une_rt_a "Unemployment by sex and age - annual data"
        · updated 2026-12-10 · retrieved 2026-12-27
        · https://ec.europa.eu/eurostat/databrowser/view/une_rt_a/default/table?lang=en
        · licence: CC BY 4.0, © European Union (Eurostat)
dataset choice: confirmed by the user (pop-up), 2026-12-27 14:02
query: stats_data("eu", "une_rt_a", {"geo":["AT"],"age":["Y15-74"],"unit":["PC_ACT"],"sex":["T"]}, last_n=2)
```

Office, dataset id and title, last update (when the API gives it), retrieval date, link, licence, how the
dataset was chosen, and the exact call that reproduces the numbers (without the token). Instructions and every
country guide: show this block with every answer, unchanged; one block per dataset used.

### Data format (every office the same)

`stats_data` returns one observation per row, the same way for every office:

```
UNE_RT_A: Unemployment by sex and age - annual data · Eurostat · updated 2026-12-10
definition: ILO unemployment, Labour Force Survey (from the dataset's metadata, when the office gives it)
unit: % of labour force · scale: 1 · price basis: — · frequency: annual
fixed: age=Y15-74 (From 15 to 74 years); sex=T (Total)
keys: geo, period   (one row per key; join other datasets on these)
geo|geo_label|geo_level|period|value|flag
AT|Austria|country|2024|5.2|
AT|Austria|country|2025|5.7|p
EU27_2020|European Union - 27 countries|aggregate|2025|5.9|
flags: p = provisional (legend: the office's own flag codes and their meaning)
rows: 3 of 3
<citation block>
```

- Codes **and** labels for every dimension; geo uses the standard code the office gives (ISO2, NUTS, LAU or the
  national code), with `geo_level` (country, region level, municipality, aggregate).
- Aggregates and totals are marked (`aggregate`, and `(total)` in labels), never mixed in unmarked.
- `period` in one form everywhere: `2024`, `2024-Q1`, `2024-03`, `2024-W05`, `2024-03-15`.
- `value` a plain number (`.` decimal, no thousands separators); a missing or confidential value is empty with
  its flag, never 0.
- `unit`, `scale` (thousands, millions), `price basis` (current prices, chain-linked 2015…, index base year)
  and `frequency` always present, from the office's metadata; "not stated by the office" when it gives none.
- `definition` when the office's metadata has one; otherwise its link.
- `keys`: the columns that identify a row, for joining.
- `rows: n of N`; when cut by `limit`, says so and how to get the rest.
- The same applies, as far as the source allows, to `agri_data`, `dataeu_preview`, `govdata_preview` and the
  EP tools (unit, period form, empty for missing, row count).

### Interactive views (added 2026-12-27)

- In apps that show MCP Apps, `stats_data` returns, next to the text the model reads, an interactive view
  built by the server from the rows it fetched (Prefab): a sortable, searchable table (`DataTable`), a chart
  chosen by a fixed rule (time varies and ≤ 12 series → `LineChart`; one period across countries or groups →
  `BarChart`, aggregates shown apart; otherwise table only), flags marked on the points, the unit on the axis,
  and the citation block underneath. Optional `view: "auto" | "table" | "line" | "bar"` on `stats_data`.
- The view and the text come from the same rows, so the numbers are identical. Apps without MCP Apps get
  the text only.
- **Generative UI is not used for numbers**: there the model writes the chart code and passes the data itself,
  which breaks "no wrong numbers"; it also loads a Pyodide sandbox from a CDN. Charts of the model's own
  combined analysis are drawn by the model as today, from fetched numbers, labelled as its calculation.

### Method summary (model side)

- Server instructions, the answering rules in every guide, and the overview skill require: every answer that
  uses data ends with **"How this was done"**: the datasets (their citation blocks), the confirmed years and
  filters, each join (on which keys; rows that matched and did not), conversions, every calculation with its
  formula, rows left out and why, and caveats (definitions that differ, provisional values, breaks in series,
  different geo levels, frequencies or price bases).
- A **join checklist** in the overview skill, applied before combining datasets: same definition, unit, scale,
  price basis, frequency and geo level, or say how they were aligned; aggregates out of rankings and shares;
  report unmatched keys. If a check fails and cannot be aligned, say so and do not combine.
- A **comparison note** from `find_data`/`stats_describe` when the national and the Eurostat figure for the same
  topic have different definitions (e.g. registered vs ILO unemployment), so the model warns before mixing.

### Shared tools

- `stats_search(country, query, include_discontinued=False, limit=10, agency=None)`
- `stats_describe(country, dataset_id, agency=None)`
- `stats_codes(country, dataset_id, dimension, query=None, limit=50, agency=None)`
- `stats_data(country, dataset_id, filters, last_n=None, since=None, until=None, limit=…, agency=None,
  confirmation=None)`
- `country`: a `Literal` of every code with a statistics source (`eu`, `de`, `nl`, `se`, `fi`, `ee`, `lv`,
  `no`, `si`, `ch`, `is`, `hr`, `cy`, `mk`, `md`, `xk`), so the schema lists them.
- The same names mean the same thing everywhere: `dataset_id` (was `table_id` in PxWeb and Destatis),
  `dimension` (was `variable` in PxWeb), `filters = {dimension: [codes]}`, `last_n`, `since`/`until`.
  Mappings: CBS `measures` → `filters["Measures"]`; CBS `latest=true` → `last_n=1`; PxWeb and CBS get
  `since`/`until` (periods filtered by the server); `include_discontinued` has no effect where an office has no
  discontinued tables (Eurostat), and the description says so.
- `agency` is Eurostat's (eurostat, empl, grow, taxud); with another country it is refused with a clear error.
  This is the only country-specific option, and the descriptions say so.
- **Every office supports all four verbs.** Destatis today has only a data call (`govdata_table`): its search
  comes from the `find_data` map's Destatis rows, and describe/codes come from GENESIS table metadata, or, if
  that is not reachable without a key, from the dimensions and labels of the table itself.
- One output format for every office: a header line (office, id, title, updated), `fixed:` line, the table,
  the citation block.
- A small registry, `country → connector` (Eurostat, CBS, Destatis, PxWeb), dispatches the call. Batch 2's
  SDMX connector registers its countries there, so FR, IT, LU, LT add no tools.
- Every "next call" and hint in the code becomes `stats_*` (`stats_describe("se", "<id>")`); the map
  snapshot's `call` fields are rewritten.
- Updated everywhere the old names appear: country skills, overview skill, instructions, README and the 11
  translations, DEVELOPMENT, add-country and weekly-update skills, smoke script, eval cases, tests. A test
  fails if any old name (`<prefix>_<verb>`, `eurostat_*`, `cbs_search/describe/codes/data`, `govdata_table`) is
  left in `src/`, `skills/` or the docs.

### The 23 tools

`stats_search`, `stats_describe`, `stats_codes`, `stats_data`; `find_data`, `country_guide`, `ask_user`;
`dataeu_search`, `dataeu_facets`, `dataeu_dataset`, `dataeu_preview`, `dataeu_sparql`, `dataeu_quality`,
`dataeu_use_cases`; `govdata_search`, `govdata_dataset`, `govdata_preview`; `ep_meps`, `ep_votes`, `ep_query`;
`agri_endpoints`, `agri_data`; `cbs_releases`. (Plus app-only helpers the model does not see.)

### Testing

- Offline: `ask_user` on each channel (fake client capabilities: apps, elicitation old and new protocol,
  neither); declined and closed answers; `find_data` asks / does not ask (cases below); `stats_*` for every
  connector on fake offices (today's Eurostat, CBS, Destatis and PxWeb cases, moved to the new names); the tool
  list is exactly the 23 above.
- Confirmation check: no token → refused (apps/pop-up client), labelled (plain client); forged, expired and
  wrong-dataset tokens refused; a real pick's token accepted; the developer setting off → labelled.
- Ask / don't-ask cases (a second check in the eval): "Arbeitslosenquote" asks (DE/AT/CH/LI);
  "Arbeitslosenquote Bayern" doesn't; "työttömyysaste" doesn't (FI); "arbetslöshet" asks (SE/FI);
  "populația" asks (RO/MD); "inflacioni në Kosovë" doesn't; "unemployment" asks only if matches come from
  several countries; "compare unemployment Norway Sweden" doesn't.
- Data format: for each connector (offline, mocked), the output has codes and labels, `geo_level`, marked
  aggregates, the period form, plain numbers, empty-with-flag for missing values, unit/scale/price basis/
  frequency lines, `keys` and `rows: n of N`. A cut table says it was cut.
- Round-2 card: built from a fake dataset's dimensions; offers only existing years, units and breakdowns; a
  confirmed card yields a token bound to those years and filters; a data call outside them is refused.
- Citation: every data tool (offline, mocked) prints the full block, and its `query:` line, run again, returns
  the same rows.
- Live: for every country, `stats_search`, `stats_describe`, `stats_codes`, `stats_data` on its first headline
  table (the developer setting turns the check off).
- Smoke script and eval updated to the new names; eval thresholds unchanged.
- Card: a fake client declaring the MCP Apps extension gets a Prefab result and the "wait for the reply" text;
  plus a hand check with `fastmcp dev apps` and in at least one app with MCP Apps support. The user confirms in
  the apps they use.

### Rollout

One PR from `feat/ask-user-shared-tools`, after batch 1's PR. CHANGELOG "Unreleased": new tools, the rename
table, the confirmation check and its settings, the citation block, the dependency change. No version bump, no
release (the user's). Big enough to build in stages inside the branch: (1) shared tools, (2) data format and citation,
(3) `ask_user`, `find_data` and the round-2 card, (4) the confirmation check, (5) method summary rules in the
instructions and guides. Each stage green before the next.

## Left to the builder

- Prefab layout of the card; when buttons switch to a select.
- Where the language → countries table and the UI word table live.
- Token format details (within: signed, dataset-bound, 24 h, channel and time inside).
- Rewriting the snapshot's calls by script or by rebuild.
- Internal names of the registry and helpers; the exact text of the "ask first" block and refusals.
- Whether `ask_user` is a FastMCPApp `@app.ui()` tool or a plain tool with `app=` metadata, as long as apps
  without MCP Apps support get the form or chat fallback and never "[Rendered Prefab UI]" alone.
- How Destatis describe/codes get their metadata, within the rule that every office supports all four verbs.
- Where unit, scale, price basis, definition and geo level come from in each office's metadata, and the
  wording when an office does not state one.
- The exact wording of the method summary rule and the join checklist (within the points above).
