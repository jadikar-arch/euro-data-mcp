# Ask the user back, shared statistics tools, confirmation check: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace 61 per-office statistics tools with four shared `stats_*` tools, give every data answer one
joinable format and a full citation, let the model ask the user back (card / pop-up / chat), make round 2 a
server-built confirmation of the data, and refuse numbers for data the user did not confirm.

**Architecture:** A connector registry (`stats.py`) maps a country code to a connector (Eurostat, CBS,
Destatis, PxWeb) with five async methods; the four tools dispatch on `country`. Connectors' `data` returns a
structured `DataTable`; one renderer (`table.py`) prints the uniform format and citation. `ask.py` holds
`ask_user`, the round-2 data card and the app-only `record_answer` helper; `confirm.py` signs and checks
confirmation tokens; `find_data` gains `country`, `pick` and the "ask first" block.

**Tech Stack:** Python 3.12, FastMCP 4.2.11 with `fastmcp[apps]` (prefab-ui 0.22), httpx, respx, pytest, uv, prek.

**Spec:** `docs/superpowers/specs/2026-12-27-ask-user-and-shared-tools-design.md` (approved 2026-12-27).

## Global Constraints

- `fastmcp[apps]>=4.2.11,<5` in `pyproject.toml`; `uv.lock` updated.
- Model-visible tools are exactly these 23: `stats_search`, `stats_describe`, `stats_codes`, `stats_data`,
  `find_data`, `country_guide`, `ask_user`, `dataeu_search`, `dataeu_facets`, `dataeu_dataset`, `dataeu_preview`,
  `dataeu_sparql`, `dataeu_quality`, `dataeu_use_cases`, `govdata_search`, `govdata_dataset`, `govdata_preview`,
  `ep_meps`, `ep_votes`, `ep_query`, `agri_endpoints`, `agri_data`, `cbs_releases`. App-only helpers
  (`record_answer`) are `visibility=["app"]`.
- `country` values: `eu, de, nl, se, fi, ee, lv, no, si, ch, is, hr, cy, mk, md, xk` (a `Literal`, built from the
  registry after all countries register).
- Parameter names, everywhere: `dataset_id`, `dimension`, `filters={dimension: [codes]}`, `last_n`, `since`,
  `until`, `limit`, `agency` (Eurostat only; any other country → `Error: agency only applies to country 'eu'.`),
  `confirmation`.
- Old names gone from `src/`, `skills/`, `README.md`, `docs/`, `DEVELOPMENT.md`, `.claude/skills/`, `eval/`,
  `tests/` (except the rename table in CHANGELOG): `<prefix>_(search|describe|codes|data)` for the 13 PxWeb
  prefixes, `eurostat_(search|describe|codes|data)`, `cbs_(search|describe|codes|data)`, `govdata_table`.
- Citation block (exact line order): `source:` office (owner) · dataset id "title" · updated · retrieved, link,
  licence; `dataset choice:` line; `query:` line with the reproducing `stats_data(...)` call (no token).
- Choice lines (exact text): `dataset choice: confirmed by the user (card), <YYYY-MM-DD HH:MM>` /
  `… (pop-up), …` / `dataset choice: not confirmed by the user in the app` /
  `dataset choice: check turned off (developer setting)`.
- Env: `EUROPA_REQUIRE_CONFIRMATION` (default on; `0` = off), `EUROPA_CONFIRM_KEY` (≥ 32 bytes; default random
  per process). Token valid 24 h.
- Refusal text (exact start): `Dataset not confirmed by the user.`
- Missing values: empty with flag, never `0`. Periods: `2024`, `2024-Q1`, `2024-03`, `2024-W05`, `2024-03-15`.
- At most 3 questions per `ask_user` call, 8 options each.
- Eval gates: dev hit@3 ≥ 0.95, holdout ≥ 32/45. Offline `uv run pytest -q` and `uv run prek run --all-files`
  green after every task. No version bump, no release, never commit `.gitignore` or `graphify-out/`, never
  read `.env`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A filter value given as a label or in another case ("Austria", "at") on any connector: resolved like today
   (case-insensitive code, then label) or a clear error naming `stats_codes`; never an empty table.
2. A confirmed query re-sent with filters in another order or case, or `last_n` instead of the same
   `since/until`: same normalisation on both sides, so an equal query passes and a different one is refused.
3. An office giving no unit, scale or definition: the line says `not stated by the office`, never blank or
   invented.
4. An aggregate whose code looks like a country (`EA20`, `EU27_2020`, `EEA`, PxWeb "Total"/"Hela riket"/
   "Koko maa"): `geo_level=aggregate`, so rankings can exclude it.
5. A client with elicitation but declining every pop-up: `find_data` returns the list with the closed note,
   data calls without a token are refused (not labelled), and nothing loops.

Each line has its test in the owning task (Tasks 2, 7, 7, 7, 12).

---

### Task 1: Upgrade FastMCP and add the apps extra

**Files:** Modify `pyproject.toml`, `uv.lock`.

- [ ] **Step 1:** `uv add "fastmcp[apps]>=4.2.11,<5"`; check `uv run python -c "import prefab_ui, fastmcp; print(fastmcp.__version__, prefab_ui.__version__)"` prints `4.2.11 0.22…`.
- [ ] **Step 2:** `uv run pytest -q` → all pass (187). Fix any break caused by the upgrade (e.g. 4.2.10 #7369
  wire names in `server.answered`) in place; no behaviour change.
- [ ] **Step 3:** Commit `deps: fastmcp 4.2.11 with the apps extra`.

### Task 2: Connector registry, shared tools, PxWeb connector

**Files:** Create `src/europa_mcp/stats.py`; modify `src/europa_mcp/pxweb.py` (turn the closures in
`register()` into module functions `px_search(src, …)`, `px_describe`, `px_codes`, `px_data`; drop tool
registration), every `countries/<px>/__init__.py` (`register` calls `stats.add(PxConnector(SRC, CODE))`),
`server.py` (call `stats.register(mcp)` after all countries register). Test: `tests/test_stats.py`,
`tests/test_pxweb.py` (calls renamed).

**Interfaces — Produces:**
```python
# stats.py
@dataclass
class DataQuery:
    country: str; dataset_id: str; filters: dict[str, list[str]]
    last_n: int | None = None; since: str | None = None; until: str | None = None
    limit: int = 500; agency: str | None = None
    def canonical(self) -> str   # sorted dims, codes as resolved, period spec; used by confirm.py

@dataclass
class Dimension:
    id: str; label: str; codes: list[tuple[str, str]]   # (code, label)
    kind: Literal["time", "geo", "measure", "other"]; total: str | None   # code of the total, if any

class Connector(Protocol):
    country: str; office: str; owner: str
    async def search(self, query: str, include_discontinued: bool, limit: int, agency: str | None) -> str
    async def describe(self, dataset_id: str, agency: str | None) -> str
    async def codes(self, dataset_id: str, dimension: str, query: str | None, limit: int, agency: str | None) -> str
    async def dimensions(self, dataset_id: str, agency: str | None) -> tuple[str, list[Dimension]]  # (title, dims)
    async def data(self, q: DataQuery) -> "DataTable"        # resolves codes; raises UserError
CONNECTORS: dict[str, Connector]
def add(c: Connector) -> None
def get(country: str) -> Connector          # UserError listing valid codes
def register(mcp: FastMCP) -> None          # the four tools, country Literal built from CONNECTORS
```
Until Task 7, `stats_data` returns the connector's existing text (PxConnector's `data` may return text
temporarily; Task 7 switches all to `DataTable`). Tool descriptions: one line per verb plus
"country: eu Eurostat · de Destatis · nl CBS · se SCB · …" (from `CONNECTORS`), and "agency: Eurostat only".

- [ ] **Step 1: Failing tests** in `tests/test_stats.py`:
  `test_the_four_tools_take_every_registered_country` (schema enum of `country` == the 16 codes once all
  connectors exist; in this task assert the 13 PxWeb codes ⊆ enum), `test_an_unknown_country_lists_the_valid_codes`,
  `test_agency_with_a_country_other_than_eu_is_refused`, `test_pxweb_office_through_stats_search_matches_the_old_tool`
  (fake office from `test_pxweb.py` fixture: `stats_search("tst", …)` output == old `tst_search` output),
  `test_a_filter_given_as_a_label_or_other_case_resolves` (Review Focus 1: `{"Region": ["sweden"]}` → same rows
  as `["SE"]`; unknown → `Error:` naming `stats_codes`).
- [ ] **Step 2:** `uv run pytest tests/test_stats.py -q` → FAIL (no module).
- [ ] **Step 3:** Implement. Fake offices in tests register under a test country code via `stats.add`.
  Rename every `tst_*`/`lst_*`/… call in `tests/test_pxweb.py` to `stats_*` with the fake code; params
  `table_id`→`dataset_id`, `variable`→`dimension`. All hints in `pxweb.py` (`{p}_codes`, `{p}_describe`, map row
  `call`) become `stats_codes("<cc>", …)` etc.
- [ ] **Step 4:** `uv run pytest -q` → all pass.
- [ ] **Step 5:** Commit `stats: one set of tools for the PxWeb offices`.

### Task 3: Eurostat connector

**Files:** Modify `countries/eu/eurostat.py` (tool functions become `EurostatConnector` methods, no tool
registration), `countries/eu/__init__.py`, `countries/eu/mapping.py` (calls → `stats_describe("eu", "<id>")`,
DG agencies `…, agency="empl"`), `tests/test_eu.py`.

- [ ] **Step 1: Failing tests:** `test_eurostat_through_stats_data_newest_first` (port of
  `test_eurostat_data_table_newest_first` via `stats_data("eu", …)`), `test_dg_agency_through_stats_describe`.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement; port every `eurostat_*` test to `stats_*("eu", …)`.
  `dimensions()` builds `Dimension`s from `structure()`; `kind="geo"` for `geo`, `"time"` for the time id,
  `"measure"` for `unit`/`indic*`/`na_item`.
- [ ] **Step 4:** `uv run pytest -q` → pass. **Step 5:** Commit `stats: Eurostat behind the shared tools`.

### Task 4: CBS connector

**Files:** Modify `countries/nl/cbs.py` (`CbsConnector`; `cbs_releases` stays a tool), `countries/nl/__init__.py`,
`countries/nl/mapping.py`, `tests/test_nl.py`.

Mappings: `filters["Measures"]` ↔ CBS `measures`; `last_n=N` ↔ newest N periods (N=1 = old `latest=true`);
`since`/`until` → filter on the time dimension's codes whose normalised period (Task 7 `normalize_period`,
implement it here in `table.py` if Task 7 not done: `2024JJ00→2024`, `2024KW01→2024-Q1`, `2024MM03→2024-03`)
lies in range. `include_discontinued` as today.

- [ ] **Step 1: Failing tests:** `test_cbs_measures_are_a_filter`, `test_cbs_last_n_1_is_the_old_latest`,
  `test_cbs_since_until_filter_periods`.
- [ ] **Step 2–4:** FAIL → implement, port all `cbs_*` tests → `uv run pytest -q` pass.
- [ ] **Step 5:** Commit `stats: CBS behind the shared tools`.

### Task 5: Destatis connector (all four verbs)

**Files:** Modify `countries/de/genesis.py` (`DestatisConnector`; `govdata_table` removed),
`countries/de/__init__.py`, `countries/de/mapping.py` (call → `stats_describe("de", "<tid>")`), `tests/test_de.py`.

- search: rank the find_data map's `Destatis` rows (`server.ranked_matches(query, ["Destatis"], limit, limit)`
  through an injected function to avoid a circular import), output `id|title|period|updated`.
- describe/codes/dimensions: from the parsed `Table`: each row-label column is a dimension (`id` = the header
  text slug, else `label1…`), the column header is `period` when `is_time`, else `column`; codes = distinct
  labels (code = label).
- data: `filters={dim: [labels]}` (case-insensitive exact label), `last_n`, `since/until` on period.
  The old `query=` (word match) is dropped.
- [ ] **Step 1: Failing tests:** `test_destatis_has_all_four_verbs` (fake 12411-0010 CSV from `test_de.py`:
  search finds it, describe lists `Bundesland`-like dimension and `period`, codes lists "Bayern", data with
  `{"<dim>": ["bayern"]}` returns only Bayern rows), `test_destatis_since_until`.
- [ ] **Step 2–4:** FAIL → implement, port `govdata_table` tests → pass.
- [ ] **Step 5:** Commit `stats: Destatis tables with search, describe, codes and data`.

### Task 6: Rename sweep and the old-name guard

**Files:** `server.py` (INSTRUCTIONS: drop "unless you already know the dataset id"; next calls),
`src/europa_mcp/skills/*/SKILL.md` (all 17), `README.md`, `docs/README.*.md` (11), `DEVELOPMENT.md`,
`CHANGELOG.md` (Unreleased: rename table old → new), `.claude/skills/{add-country,test-tools,test-country,weekly-update}/**`,
`.claude/skills/test-tools/scripts/smoke.py` (EXPECTED_TOOLS = the 22 non-ask tools until Task 10, COUNTRY_TOOLS
→ country codes, CASES renamed), `eval/*.json` (calls only), `src/europa_mcp/data/map-snapshot.jsonl.gz`
(rewrite `call` fields by script: `<px>_describe("X")`→`stats_describe("<cc>", "X")`,
`eurostat_describe("X"[, agency="k"])`→`stats_describe("eu", "X"[, agency="k"])`, `cbs_describe("X")`→
`stats_describe("nl", "X")`, `govdata_table("X")`→`stats_describe("de", "X")`), tests.

- [ ] **Step 1: Failing test** `tests/test_server.py::test_no_old_tool_name_is_left` (regex over the listed
  paths; CHANGELOG excluded) and update `test_tools_listed_with_short_docs` to the exact 22-tool set.
- [ ] **Step 2:** FAIL listing files. **Step 3:** sweep. **Step 4:** `uv run pytest -q`, `uv run prek run --all-files`,
  `uv run python eval/run_eval.py` (hit@3 ≥ 0.95) and `--set holdout` (≥ 32/45) → pass.
- [ ] **Step 5:** Commit `rename: every statistics office through stats_*`.

### Task 7: One data format and the citation block

**Files:** Create `src/europa_mcp/table.py`; modify the four connectors' `data` to return `DataTable`;
`stats.py` renders; `common.py` (`source_line` kept only for non-stats tools until Task 8). Test `tests/test_table.py`
plus one format test per connector in its test file.

**Interfaces — Produces:**
```python
@dataclass
class DataTable:
    office: str; owner: str; dataset_id: str; title: str; updated: str
    definition: str; unit: str; scale: str; price_basis: str; frequency: str   # "" → "not stated by the office"
    fixed: list[tuple[str, str, str]]          # (dimension, code, label)
    dims: list[str]                            # varying dimensions, in column order (time last)
    rows: list[dict]                           # {"codes": {dim: code}, "labels": {dim: label}, "value": float|None, "flag": str}
    total_rows: int                            # before limit
    flag_legend: dict[str, str]
    page_url: str; licence: str; notes: list[str]
def render(t: DataTable, q: DataQuery, choice: str) -> str
def citation(t: DataTable, q: DataQuery, choice: str, retrieved: date | None = None) -> str
def query_call(q: DataQuery) -> str           # 'stats_data("eu", "une_rt_a", {"geo": ["AT"]}, last_n=2)'
def normalize_period(raw: str) -> str
def geo_level(code: str, label: str) -> Literal["country", "region", "municipality", "aggregate", "other"]
def plain_number(text: str) -> tuple[float | None, str]   # value, flag; '1 234,5'→1234.5; ':'→(None, ':')
```
Render exactly the spec's "Data format" layout: header `<ID>: <title> · <office> · updated <d>`, `definition:`,
`unit: … · scale: … · price basis: … · frequency: …`, `fixed:` (`dim=code (label)`), `keys:`, table header
`<dim>|<dim>_label|…|geo_level|period|value|flag` (geo_level only when a geo dim varies; period column
named `period`), `flags:` legend, `rows: n of N` (+ `# cut at limit=…; raise limit or narrow filters` when cut),
notes, citation. `choice` until Task 11: `dataset choice: check turned off (developer setting)`.

Aggregates (Review Focus 4): codes `EU*`, `EA*`, `EEA*`, `EFTA`, `EU27_2020`, `EA20`, and labels folded in
`{"total", "hela riket", "koko maa", "kogu eesti", "latvija kopa", "hele landet", "slovenija", "schweiz",
"ísland alls", "republika hrvatska", "κύπρος", "република северна македонија", "republica moldova",
"kosova", "deutschland", "nederland"}` when the dataset's other geo codes are regions → `aggregate`; totals
in other dims get ` (total)` appended to the label. ISO2 → country; NUTS (2 letters + 1–3 alnum) → region;
longer/national municipal codes → municipality.

Metadata per connector (builder picks the field; empty → "not stated by the office"): Eurostat unit from the
`unit` dimension label (fixed or varying), frequency from `freq`, definition = dataset metadata link
`https://ec.europa.eu/eurostat/cache/metadata/en/<id>_esms.htm` only if the structure lists one, else "";
CBS `Unit`/`Decimals` of the measure and table `Frequency`; PxWeb `unit` from the contents variable metadata,
`frequency` from the time codes; Destatis `about:` meta lines.

- [ ] **Step 1: Failing tests** (`tests/test_table.py`): `test_render_matches_the_spec_layout` (the spec's AT
  example as a `DataTable` → exact text, with a fixed `retrieved` date), `test_missing_value_is_empty_with_its_flag_never_zero`,
  `test_periods_take_one_form` (`2024M03`, `2024Q1`, `2024K1`, `2024MM03`, `2024KW01`, `2024JJ00`, `2024W05`,
  `2024-03-15` → spec forms), `test_aggregates_are_marked` (Review Focus 4: `EA20`, `EU27_2020`, "Hela riket"
  among regions, "Total" among ages → aggregate / "(total)"), `test_unstated_unit_says_so` (Review Focus 3),
  `test_cut_table_says_it_was_cut`, `test_query_line_reproduces_the_rows` (render → parse `query:` → call
  `stats_data` with it on the fake → same rows). Per connector: `test_<office>_data_uses_the_shared_format`.
- [ ] **Step 2–4:** FAIL → implement → `uv run pytest -q`, eval gates → pass.
- [ ] **Step 5:** Commit `table: one data format and citation for every office`.

### Task 8: Citation for the other data tools

**Files:** `countries/eu/agrifood.py`, `dataeuropa.py`, `europarl.py`, `countries/de/govdata.py`, `common.py`
(`source_line` replaced by `table.citation_for(office, owner, dataset_id, title, updated, url, licence, choice, call)`),
their tests.

- [ ] **Step 1: Failing test** `tests/test_table.py::test_every_data_tool_ends_with_the_citation_block`
  (parametrized over `agri_data`, `dataeu_preview`, `govdata_preview`, `ep_meps`, `ep_votes`, `ep_query` on the
  existing fakes: last lines start `source:`, `dataset choice:`, `query:`; period form and empty-for-missing
  where the tool prints values).
- [ ] **Step 2–4:** FAIL → implement → pass. **Step 5:** Commit `citation: every data tool`.

### Task 9: `find_data`: `country`, `pick`, ask first, comparison note

**Files:** `server.py` (`find_data(query, sources, per_source, limit, pick=True, country=None, ctx)`),
`common.py` (`SHARED_LANGUAGE`, `LOCAL_COUNTRY_NAMES`), `tests/test_sourcemap.py`, `eval/ask_cases.json`,
`eval/run_eval.py` (`--set ask` prints asks/does-not-ask accuracy; must be 100%).

```python
SHARED_LANGUAGE: dict[str, tuple[str, ...]] = {"de": ("DE","AT","CH","LI"), "ch": ("DE","AT","CH","LI"),
    "se": ("SE","FI"), "md": ("RO","MD"), "cy": ("GR","CY"), "xk": ("AL","XK"), "nl": ("NL","BE")}
LOCAL_COUNTRY_NAMES: dict[str, dict[str, str]]   # language package code → geo → local name (+ "EU")
def ask_first(query: str, country: str | None, rows: list[dict]) -> list[str]   # [] when no ask
```
Rules exactly as the spec's "find_data decides when to ask". Block lines start `# ask first:`; then one line
`# suggested: ask_user(questions=[…], language="<lang>")` with local names; the ranked list follows.
Comparison note when ranked rows hold an EU source and the national source of the named/given country:
`# definitions may differ between <office> and Eurostat for this topic; compare the definition lines before combining.`
`country` = named country (orders first, no filter); ISO2 of a country without package → coverage note.

- [ ] **Step 1: Failing tests:** `test_ask_first_cases` parametrized over the spec's 8 ask/don't-ask cases,
  `test_country_parameter_orders_like_a_named_country`, `test_country_suppresses_asking`,
  `test_comparison_note_when_eu_and_national_rows_mix`, `test_pick_is_the_old_ask_user` (rename).
- [ ] **Step 2–4:** FAIL → implement → pass; eval gates and `--set ask` 100%. **Step 5:** Commit
  `find_data: country, ask first, comparison note`.

### Task 10: `ask_user` tool (card, pop-up, chat)

**Files:** Create `src/europa_mcp/ask.py`; `server.py` registers it; `tests/test_ask.py`.

```python
class Question(BaseModel):
    id: str; question: str = ""; options: list[str] = []
    multiple: bool = False; allow_other: bool = True
    kind: Literal["choice", "dataset", "data"] = "choice"
    datasets: list[DatasetRef] = []        # kind dataset/data
    combine: bool = False                  # kind data: every dataset is used (comparison / combined analysis);
                                           # each gets its own years/type section and all are confirmed at once
class DatasetRef(BaseModel): source: str; id: str; title: str = ""; country: str | None = None
UI_WORDS: dict[str, dict[str, str]]       # lang → {"submit","other","confirm","you_will_get","years","latest","last_5","last_10","all"}
@mcp.tool(app=PrefabAppConfig(), annotations=READ_ONLY, output_schema=None)
async def ask_user(questions: list[Question], language: str = "en", title: str | None = None,
                   ctx: Context | None = None) -> ToolResult | InputRequiredResult | str
```
Channel: `ctx.client_supports_extension(UI_EXTENSION_ID)` → `ToolResult(content=<text: card shown; end the turn
and wait for the user's reply; do not ask again in chat>, structured_content=PrefabApp(...))`; elif
`server.can_elicit(ctx)` → pop-up (old protocol `ctx.elicit`, new `InputRequiredResult`, reuse server helpers),
returns `"<question>: <answer>"` lines; else text with the questions for chat. Validation: >3 questions or >8
options → `Error:`. Declined/closed → `the user did not answer. Do not guess: ask in chat, or say what is needed to go on.`
"Other (I'll type it)" option on pop-ups when `allow_other`. `kind="data"` is handled by Task 11.

- [ ] **Step 1: Failing tests:** `test_card_for_apps_clients` (fake client declaring the UI extension: Prefab
  structured content present, text says to wait), `test_popup_old_protocol`, `test_popup_new_protocol`
  (`InputRequiredResult` then answers via `input_responses`), `test_chat_fallback_text`, `test_declined`,
  `test_limits` (4 questions / 9 options → Error), `test_ui_words_follow_language` (`de` → "Absenden").
- [ ] **Step 2–4:** FAIL → implement → pass; `test_tools_listed_with_short_docs` now the 23. **Step 5:** Commit
  `ask_user: ask the user back in their language`.

### Task 11: Round 2, the server-built data confirmation, and tokens

**Files:** Create `src/europa_mcp/confirm.py`; modify `ask.py` (`kind="data"` card/pop-up, app-only
`record_answer`), `server.py` (`find_data` pick: pop-up dataset → second form years/type in the same call;
apps clients: list + `# next: ask_user(questions=[{"id":"data","kind":"data","datasets":[…top 5…]}])`), tests
`tests/test_confirm.py`, `tests/test_ask.py`.

```python
# confirm.py
@dataclass
class Confirmed: channel: Literal["card", "pop-up"]; at: datetime; scope: str   # scope = DataQuery.canonical() or "<source>:<id>"
def issue(scope: str, channel: str, now: datetime | None = None) -> str     # base64url(json).hex-hmac-sha256[:32]
def check(token: str | None, scope: str, now: datetime | None = None) -> Confirmed | None
def required() -> bool                                                       # EUROPA_REQUIRE_CONFIRMATION != "0"
```
Data card (per dataset, ≤ 5, dimensions fetched concurrently via `Connector.dimensions`): dataset radio, years
(presets latest / last 5 / last 10 / all + from/to from the real time codes), type: measure/unit select and the
breakdowns the question pre-selects (model passes `preselect` in `DatasetRef`… add `preselect: dict[str, list[str]] = {}`),
totals marked, a "you will get" line (country, years, frequency, unit, approx rows = product of selections).
Submit → `CallTool("record_answer", {...})` → token(s) → `SendMessage` with one line per dataset:
`confirmed: stats_data("<cc>", "<id>", {…}, since=…, until=…) confirmation=<token>`.
Pop-up path (find_data pick and `kind="data"` without apps): form 1 dataset (existing), form 2 years preset +
measure + each open breakdown with ≤ 8 values (larger ones keep the model's preselect or total), then return
the confirmed call line(s) and token. A user-named dataset ("use une_rt_a") → `ask_user` `kind="data"` with that one.
`kind="dataset"` (non-stats sources, e.g. a `dataeu_search` result): picking one issues a token with scope
`"<tool>:<id>"` for the tool that reads it (`dataeu_preview`, `govdata_preview`, `agri_data`, `ep_*`).

- [ ] **Step 1: Failing tests:** `test_token_round_trip`, `test_forged_expired_and_wrong_scope_tokens_fail`,
  `test_canonical_query_ignores_order_and_case` (Review Focus 2: filters reordered / codes in other case →
  same scope; different years → different scope), `test_data_card_offers_only_existing_years_and_units`
  (fake dataset 2019–2025, unit PC/THS), `test_popup_round_2_returns_confirmed_call_and_token`,
  `test_find_data_pick_does_dataset_then_data_in_one_call`, `test_combine_confirms_every_dataset_at_once`,
  `test_dataset_kind_issues_a_tool_scoped_token`.
- [ ] **Step 2–4:** FAIL → implement → pass. **Step 5:** Commit `round 2: the user confirms the data`.

### Task 12: The confirmation check on every data tool

**Files:** `stats.py` (`stats_data(..., confirmation=None, ctx)`), the six other data tools, `table.py`
(`choice` lines), `tests/conftest.py` (no env change: test clients without elicitation get the labelled path),
`tests/test_confirm.py`.

Rule: `required()` and no valid `check(token, scope)` → if client can ask (`can_elicit(ctx)` or UI extension)
→ return `Dataset not confirmed by the user. Call find_data (or ask_user with the dataset) and let the user
choose.`; else return data with `dataset choice: not confirmed by the user in the app`. Valid → `confirmed by
the user (<channel>), <at>`. `required()` false → `check turned off (developer setting)`. Scope for non-stats
tools: `"<tool>:<id or endpoint>"`.

- [ ] **Step 1: Failing tests:** `test_no_token_refused_for_a_client_that_can_ask`, `test_no_token_labelled_for_a_plain_client`,
  `test_valid_token_shows_who_confirmed`, `test_changed_filters_after_confirmation_are_refused`,
  `test_developer_setting_turns_it_off`, `test_declining_every_popup_never_loops` (Review Focus 5: elicitation
  client declines → find_data list with closed note; stats_data refused; ask_user returns the did-not-answer text),
  parametrized `test_every_data_tool_is_checked` over the 7 tools.
- [ ] **Step 2–4:** FAIL → implement → pass. **Step 5:** Commit `confirm: no numbers for data the user did not confirm`.

### Task 13: Method summary rules and join checklist

**Files:** `server.py` INSTRUCTIONS (new rule 7 "How this was done"; rule on citation block shown unchanged;
every data request through find_data and the user's choice), the canonical "Answering rules (official use)"
block in all 17 skills and `.claude/skills/add-country/templates/skill/SKILL.md`, `skills/overview/SKILL.md`
(join checklist section), `tests/test_server.py` (`RULE_PHRASES` += `How this was done`, `join checklist`
phrases in overview only).

Wording (exact phrases the tests check): `How this was done`, `show the citation block unchanged`,
`same definition, unit, scale, price basis, frequency and geo level`, `If a check fails and cannot be aligned, say so and do not combine.`

- [ ] **Step 1:** add phrases to the test → FAIL. **Step 2:** write the texts → pass. **Step 3:** Commit
  `rules: how this was done, and the join checklist`.

### Task 14: Live tests, smoke, docs, final verification

**Files:** `tests/test_live.py` (`test_every_office_answers_through_the_four_tools`, parametrized over the 16
countries, `EUROPA_REQUIRE_CONFIRMATION=0`, slow-office cache rule as today), smoke (`ask_user` + `stats_*` cases,
EXPECTED_TOOLS = 23), README/DEVELOPMENT/CHANGELOG (new tools, the check and its settings, citation, data format,
dependency), weekly-update and add-country skills (new connector registration and tool names).

- [ ] **Step 1:** `uv run pytest -q` and `uv run prek run --all-files` → pass.
- [ ] **Step 2:** `uv run pytest -m live -q` → pass or skips only for upstream outages (report which).
- [ ] **Step 3:** `.venv/bin/python .claude/skills/test-tools/scripts/smoke.py` → report n/N; failures only upstream.
- [ ] **Step 4:** eval dev ≥ 0.95, holdout ≥ 32/45, ask set 100%.
- [ ] **Step 5:** Commit `docs and live tests for the shared tools`; push the branch.

### Task 15: Interactive views for `stats_data`

**Files:** Create `src/europa_mcp/views.py`; modify `stats.py` (`stats_data(..., view="auto")`, registered with
`app=PrefabAppConfig()`; returns `ToolResult(content=<rendered text>, structured_content=PrefabApp)` when
`ctx.client_supports_extension(UI_EXTENSION_ID)`, else the text); `tests/test_views.py`.

```python
def chart_kind(t: DataTable, view: str) -> Literal["line", "bar", "table"]
def build_view(t: DataTable, text_citation: str, kind: str) -> PrefabApp   # DataTable + chart + flags + citation
```
Rule: `auto` → `line` when `period` varies and series (combinations of other varying dims) ≤ 12; `bar` when
one period and one varying non-time dim (aggregates in a separate group); else `table`. Asked `line`/`bar` that
does not fit → table plus a note. Values plotted are exactly `t.rows` values (None = gap, never 0).

- [ ] **Step 1: Failing tests:** `test_time_series_gives_a_line_chart`, `test_one_period_across_countries_gives_bars_with_aggregates_apart`,
  `test_too_many_series_falls_back_to_table`, `test_view_numbers_equal_the_text_numbers` (every value in the
  Prefab JSON appears in the text table and vice versa), `test_plain_client_gets_text_only`.
- [ ] **Step 2–4:** FAIL → implement → pass. **Step 5:** Commit `views: interactive table and chart for stats_data`.
