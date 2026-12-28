# Changelog

## Unreleased

- **The data confirmation is once per dataset, not per query.** A token now covers the dataset (`stats:<country>:<table>`; ep_votes: the sitting day; ep_query: the path), so other years, filters, measures or paging on a confirmed dataset need no new card or pop-up; another dataset, or another country's table with the same id, still does. Round 2 still shows years/filters as a starting suggestion and the citation's `query:` line shows what was fetched. Tokens carry a version; older per-query tokens are refused.

**find_data ranking and fixes (from the 0.7.0 tester report; scores in `eval/questions/BASELINE.md`):**

- `country=` keeps only that country's own office(s) plus the EU-wide sources; the coverage cut-off is taken separately
  for national and EU rows (also when a country is named in the question). It accepts country names (`Germany`,
  `Kosovo`) like `country_guide`; `UK`/`GB` is rejected with a reason in both tools.
- Missing local words and multi-word phrases added with inflected forms (average wages, life expectancy, overnight
  stays, house prices, GDP, live births, seaport cargo); English terms for German and Dutch table titles; German sibling
  words (*Arbeitslosigkeit* finds *Arbeitslose*). GovData catalogue rows rank below matching statistics tables.
- One multilingual layer for countries without an office (fr, it, es, pt, pl, cs, sk, hu, lt, bg, da, el).
- Full-sentence questions: question and stop words per language are not topic words; "how many people live" (and its
  translations) is population; babies/born are births. "Did you mean" when a query finds nothing.
- The server reports europa-mcp's own version in `serverInfo`.
- Eval sets `report`, `report-holdout`, `readme` and `fresh` (written without the tool's vocabulary); all run on the
  packaged snapshot only (no live refresh).
- PxWeb: when the time codes are an office index (CYSTAT), the period column, stats_codes, stats_describe and round 2 (latest, last_5,
  the minted call) use the year label, not the index; "(000's)" is read as thousands.
- Confirmation: the default agency (ESTAT/Eurostat) counts as no agency in the dataset scope.

This release has 23 model-visible tools (plus `record_answer`, which only the question card calls).

- **Round 2 returns exactly what was shown.** Year presets count ONE frequency (annual, else the newest period's; "last 5 years" of a monthly table = 60 months); on tables that mix years, quarters and months the confirmed call names the exact period codes; Eurostat (no period list) offers only "latest" and last N years it can count. The pop-up ends with a "You will get: …" summary of every pinned dimension (Confirm / Decline).
- **One set of statistics tools for every office (breaking rename).** `stats_search`, `stats_describe`, `stats_codes`
  and `stats_data` take the country as their first argument (ISO2 or `eu`) and replace the per-office tools:

  | Old | New |
  |---|---|
  | `eurostat_search\|describe\|codes\|data` | `stats_*("eu", …)`; `agency=` only with `"eu"` |
  | `cbs_search\|describe\|codes\|data` | `stats_*("nl", …)` |
  | `govdata_table(id, query=…)` | `stats_data("de", id, filters={…})`; `stats_describe("de", id)` lists the values |
  | `scb_search\|describe\|codes\|data` | `stats_*("se", …)` (Sweden) |
  | `statfin_search\|describe\|codes\|data` | `stats_*("fi", …)` (Finland) |
  | `statee_search\|describe\|codes\|data` | `stats_*("ee", …)` (Estonia) |
  | `csb_search\|describe\|codes\|data` | `stats_*("lv", …)` (Latvia) |
  | `ssb_search\|describe\|codes\|data` | `stats_*("no", …)` (Norway) |
  | `sistat_search\|describe\|codes\|data` | `stats_*("si", …)` (Slovenia) |
  | `bfs_search\|describe\|codes\|data` | `stats_*("ch", …)` (Switzerland) |
  | `hagstofa_search\|describe\|codes\|data` | `stats_*("is", …)` (Iceland) |
  | `dzs_search\|describe\|codes\|data` | `stats_*("hr", …)` (Croatia) |
  | `cystat_search\|describe\|codes\|data` | `stats_*("cy", …)` (Cyprus) |
  | `makstat_search\|describe\|codes\|data` | `stats_*("mk", …)` (North Macedonia) |
  | `statmd_search\|describe\|codes\|data` | `stats_*("md", …)` (Moldova) |
  | `ask_search\|describe\|codes\|data` | `stats_*("xk", …)` (Kosovo) |
  | `ask_user_to_choose` (find_data's picker) | the `pick` argument of `find_data` |

  Parameters follow the new names: `table_id` → `dataset_id`, `variable` → `dimension`. CBS `measures=[…]` →
  `filters={"Measures": […]}` and `latest=true` → `last_n=1`. `find_data` rows name `stats_describe("<cc>", id)` as the
  next call. `agri_*`, `ep_*`, `dataeu_*`, `govdata_search|dataset|preview`, `cbs_releases` and `country_guide` keep their names.

- **`ask_user`: ask the user back, in their language.** One to three questions with options, shown as a card in apps
  with MCP Apps, as a pop-up where the app supports elicitation, else as a numbered list in the chat. The model writes
  the question; the server writes only the button words (English and German; other languages are machine-written).
- **`find_data` asks which country first.** New `country` argument; `pick=False` turns the picker off. A question in a
  language several countries share (German, Swedish, Romanian, Greek, Albanian, Dutch) that names no country gets an
  "ask first" block with a suggested `ask_user` call; a note warns when EU and national definitions may differ.
- **Round 2: the user confirms the data, and the server checks it.** `ask_user` with `kind="data"` shows the exact
  query (dataset, filters, period) for the user to confirm and returns a signed confirmation token. Seven data tools
  (`stats_data`, `agri_data`, `ep_meps`, `ep_votes`, `ep_query`, `dataeu_preview`, `govdata_preview`) take it as
  `confirmation`. In an app that can ask the user (card or pop-up), a call without a valid token for exactly that query
  is refused with a pointer to `ask_user`; a plain client that cannot ask gets the data with the line
  `dataset choice: not confirmed by the user in the app`. Settings: `EUROPA_REQUIRE_CONFIRMATION=0` turns the check off (no refusal; the
  citation says `dataset choice: check turned off (developer setting)`); `EUROPA_CONFIRM_KEY` (at least 32 bytes) signs tokens so
  they survive restarts and work across several server instances, otherwise a random key per process is used. Tokens
  are valid for 24 hours and bind to the confirmed query.
- **One data format and a citation block.** Every office prints the same compact table (`fixed:` values, one row per
  observation, flags kept apart, stated scales) so tables from different offices can be joined, and every data answer ends
  with a citation block (dataset, official page, licence, retrieval date).
- **Views on `stats_data`.** In apps with MCP Apps the result also opens an interactive table and chart built by the
  server from the fetched rows (no generated code).
- **How this was done.** The server rules ask every data answer to end with a short method summary: datasets (citation
  blocks), whether the user confirmed them, filters, and any join of tables.
- **Iceland, Croatia, Cyprus, North Macedonia, Moldova and Kosovo** (`is`, `hr`, `cy`, `mk`, `md`, `xk`): their statistics
  offices' PxWeb APIs through the shared connector, with find_data rows and headline tables, a term list for questions in
  Icelandic, Croatian, Greek, Macedonian, Romanian and Albanian, a country skill each, and source lines with each
  office's reuse terms. Country and city names in those languages (*Íslandi*, *Hrvatskoj*, *Κύπρου*, *Македонија*,
  *Chișinău*, *Prishtina*) point find_data at the country's own source.
- An unreadable XML answer from an upstream office (DG EMPL, for example) now reads "`<host>` returned an unreadable
  response; try again later." instead of "internal failure (ParseError)".
- Dependency: `fastmcp` 4.2.11 with the `apps` extra; skills load from `fastmcp.skills.provider`.

## 0.6.1 (2026-12-05)

- **Questions in other languages.** City and country names are recognised in their local and inflected forms
  (*Suomessa*, *Tallinnas*, *Sloveniji*, *Ginevra*) and in French, Italian, Spanish, German and Dutch (*Italia*,
  *Frankreich*, *Noorwegen*). Question words (*heeft*, *har*, *hat*, *kuinka monta*) no longer count as topics.
  French and Italian questions find the German-titled Swiss tables (*Nuitées hôtelières*, *Pernottamenti*), and
  more French, Italian and Spanish terms find Eurostat tables. Finnish *asukasta*, Estonian *määr*, Latvian
  *līmenis* and Swedish *invånare* are in the term lists.
- **Comparisons.** A question that names two or more countries leads with the comparable EU table, then each
  country's own. *Compare* is no longer a topic word: "Compare unemployment in Germany, France and the
  Netherlands" returned 2004 part-time tables ("compared with full-timers").
- find_data eval: 21 questions in 11 languages and 3 comparisons added; dev hit@3 259/262 (99%), holdout 32/45.
- README: charts made only with data fetched through Europa's tools (`docs/charts.py`, Plotly), a table of tested
  questions per language, and short READMEs in 11 languages (`docs/README.<lang>.md`).

## 0.6.0 (2026-12-05)

- **Norway, Slovenia and Switzerland** (`no`, `si`, `ch`): Statistics Norway (`ssb_*`), the Statistical Office of the
  Republic of Slovenia (`sistat_*`) and the Swiss Federal Statistical Office's STAT-TAB (`bfs_*`) through the shared
  PxWeb connector, each with find_data rows, headline tables, a term list for local-language questions, a country skill
  and source lines with the office's licence (SSB CC BY 4.0, SURS free reuse with attribution, BFS open use with source).
- PxWeb connector: table ids taken from the title (Norway's listing has menu ids and lists a table in several folders),
  `7459` accepted for `07459`, `(closed series)` hidden like archives, topics from the table code where the listing has
  none, a server whose root lists databases (Switzerland), and a time variable recognised by its code when the server
  flags none (`Jahr`). Periods sort by number (`2025M9` before `2025M10`). A folder walk names tables like the listing
  and keeps a table in several folders once. Tables that are not statistics (Slovenia's test matrices) are left out.
- Cell symbols: each office's symbols are omitted, counted and explained in a `# symbols` line; quality flags after a
  number are kept apart (`22 (M)` = 22, a less reliable estimate, not 22 million). Norway's and Slovenia's `-` (nil, no
  occurrence) is printed as a value, not dropped as a gap.
- Table search: when no table has every word, partial matches are ranked by how rare the matched words are, so
  `unemployment rate` no longer lists interest-rate tables first. A table code already in the title is not repeated.
- Place names of the three countries count as countries for find_data (`population Bergen` leads with SSB). City names
  are dropped from table searches only: `dataeu_search` keeps them (`Basel III`, `Amsterdam parking`).
- find_data language detection: Switzerland borrows the German term list for search, but only Swiss words
  (`Logiernächte`, `Kanton`) mark a question as Swiss; plain German points at Destatis.

## 0.5.1 (2026-11-26)

- The package ships a snapshot of the `find_data` map (about 1 MB, 20,000 tables). A new install seeds its map from it, so `find_data` works at once, and the live build replaces the rows in the background. Answers that use snapshot rows say so, with the date.
- The background refresh now also builds sources that have no record yet (for example a country added by an update), not only failed ones.
- Sweden, Finland, Estonia and Latvia table lists: when the saved copy is older than a day, tools answer from it at once and refresh it in the background, instead of waiting minutes for a new walk.
- Release step: `uv run europa-mcp map --snapshot src/europa_mcp/data/map-snapshot.jsonl.gz`, then build and publish.

- **Sweden, Finland, Estonia and Latvia** (`se`, `fi`, `ee`, `lv`): their statistics offices' PxWeb APIs through one
  shared connector (`europa_mcp/pxweb.py`). Each gets `scb_*`, `statfin_*`, `statee_*` and `csb_*` tools
  (`_search`, `_describe`, `_codes`, `_data`), find_data rows (3,386 / 1,537 / 2,141 / 1,411 tables), a country skill with
  the standard Profile, a term list for local-language questions and source lines with each office's licence
  (SCB CC0, StatFin CC BY 4.0, Statistics Estonia CC BY-SA 4.0, CSB reuse with attribution).
- Care taken for official use: queries match whole words (searching `house prices` no longer returns gas prices "for
  household consumers"); when no table matches all words the answer says so; tables with more than 6 measures ask which
  ones; variables left out are listed as "server default (normally the total)"; over-broad requests are refused before
  the call; missing-value symbols are omitted and counted; Sweden's `…CKM` tables carry SCB's note that counts are randomly
  adjusted by up to ±3.
- The offices' rate limits are kept (SCB 10 calls per 10 seconds, Statistics Finland about 30 a minute and a 61 s pause
  after a 429); the table lists load in one request where the server offers it (Finland, Estonia, Latvia) and are saved
  for 24 hours. Sweden's list takes about 12 minutes the first time; tools then say it is still loading.
- find_data order: a country the question names (or one of its big cities) comes first; the EU sources and the countries
  whose language the question is written in follow; other countries' sources come last. find_data waits at most 60 seconds
  for sources that are still being built and says which. Archives of discontinued tables (Estonia, Latvia) are hidden.
- Agri-food: the service's OpenAPI document is saved on disk after each download and used while the service is down
  (it has answered HTTP 500 for hours), so parameter checks and the find_data map no longer fail with it. Without a saved
  copy the outage still reaches the user. The live smoke test reports an upstream 5xx as "skipped (upstream down)", and its
  two stale GovData cases now use `bevolkerung-bundeslander-stichtag` (table `12411-0010`).
- `web.fetch` can POST a query body. OData and PxWeb error messages are shortened.
- Eval: dev hit@3 99% (200/202, same two misses as before), holdout unchanged at 73%; the eval now scores what find_data
  shows first.

## 0.5.0 (2026-11-20)

- **Netherlands is back** as a country package (`nl`): CBS OData v4 with `cbs_search`, `cbs_describe`,
  `cbs_codes`, `cbs_data` and `cbs_releases`. It follows the same rules as `de`: the shared web client,
  a `source:` line on every data answer, a find_data map (one row per regular table, ~1,290, with
  dimension and measure titles as keywords, 34 headline tables) and a `country_guide("nl")` skill.
  No local index or background sync any more: the catalogue is cached for 12 hours and searched in memory.
- `cbs_data`: a measure title that repeats inside a table is prefixed with its group
  (`Werkloze beroepsbevolking: Seizoengecorrigeerd`). Before, four rows were all called
  `Seizoengecorrigeerd` with different values.
- OData errors are shortened to their message (`Could not find a property named 'Regio'`).
- `country_guide()` without an argument lists every country, its sources and what else is available.
  `find_data` puts the named country's own source first and says when only Eurostat covers a country
  (`# No national source for geo=SK yet ...`).
- `find_data` without a country in the question and matches from several countries adds
  `# No country named. Matches exist for: …` so the agent offers the countries (or an EU-wide
  comparison) before fetching. Option labels start with the country (`Netherlands · CBS 37230ned`).
- Every country skill starts with the same `## Profile` table (country, languages, APIs, access, licence,
  data types, geographic detail, tools); a test checks it and that the tools it names exist. New index skill
  `skill://overview/SKILL.md` (also `country_guide("overview")`): covered countries, how to pick one, the workflow.
- find_data map: a source whose build failed (for example an upstream `error 500 after 3 attempts`)
  is retried every 10 minutes instead of waiting for the next full refresh; its previous rows stay in use.
- Answering rules for official use in the server instructions, the `overview` skill, every country skill
  and the new-country template: always give the source, only fetched data (never memory or internet search,
  never mixed), ask when a question is unclear, plot inline, and say "I cannot find data for this" or
  "I don't know" instead of guessing.
- Dutch city and province names are ignored as query words, like country names.

## 0.4.2 (2026-11-05)

Fixes from a live test of all tools (2026-11-05). Data values were already correct; these are about
validation, search relevance and output shape.

**Could give confidently wrong answers**
- `eurostat_data`: checks time and size arguments before calling the API. An inverted range
  (`since` after `until`), `last_n` together with `since`/`until`, malformed periods (`2025-13`),
  and `limit`/`last_n` below 1 return a clear error. Before, an inverted range came back as a
  series with a silent gap. An empty result now says which period the dataset covers.
- `dataeu_search(sort="newest")`: takes the 100 most relevant matches and sorts those by date.
  Upstream's date sort matched any word and ignored relevance (EV charging stations → sewage plants).
- `find_data` ranking:
  - `capita` no longer matches `capital`.
  - Titles with a query word only in negated form (`non-household`) rank lower.
  - Price and "latest" questions prefer live sources (Agrifood weekly prices) over tables that
    ended more than a year ago.
  - Phrase synonyms (`air quality` → particulate matter, NO2…; `per capita` → per inhabitant),
    `GDP` → gross domestic product, and youth / rate words in French, Spanish, Italian, Dutch and
    German.
  - find_data eval: dev hit@3 99% (hit@1 81% → 82%), holdout hit@3 69% → 73% (hit@1 42% → 47%).

**Failures and extra parsing**
- `ep_query`: output budget (~12k characters) with an `offset` hint; `meetings` is one line per
  sitting day (56k → 3k characters for a year); `parliamentary-questions` shows date, author,
  answered and title.
- `agri_data`: checks parameter formats (`beginDate must be dd/mm/yyyy (got 2026-09-01)`) before
  the API turns them into a bare 500; prices get a numeric `value` and a `currency` column.
- `ep_votes`: rows in voting order, labels keep the amendment number (rapporteur names go first),
  same-label budget lines get their amendment number, and a `vote_id` column.
- `govdata_preview` / `dataeu_preview`: large CSVs also show their last rows, via a range request
  or, when the server ignores ranges, by reading through files up to 25 MB.

**Polish**
- `eurostat_data`: newest first for the DG agencies (TAXUD came oldest-first).
- `eurostat_describe`: labels that clipping would make identical are shown in full.
- `dataeu_dataset`: descriptions without HTML tags or entities.
- `dataeu_sparql`: syntax errors as one short line.
- `dataeu_use_cases`: a footer with the years the listed cases were published.
- `country_guide`: for countries without a guide, points to `dataeu_search(country=…)`.

## 0.4.1 (2026-11-04)

- Published on PyPI: install with `uvx europa-mcp` (e.g. `claude mcp add europa -- uvx europa-mcp`).
- Short README focused on connecting Claude, ChatGPT, VS Code, Cursor and other MCP apps; technical
  details moved to `DEVELOPMENT.md`. Plainer wording ("open data", not "official data").
- Packaging: `mcp` declared as a dependency, `fastmcp` capped below 5, slimmer source distribution,
  Python 3.13/3.14 classifiers, absolute links so the PyPI page works.

## 0.4.0 (2026-10-31)

**The user chooses the dataset**
- `find_data` returns one ranked list across all sources: rank, match %, source, id, title,
  period, breakdowns (e.g. "age, sex, NUTS 2 regions") and the next call, plus a legend of the sources.
- In apps that support MCP elicitation, the ranked options open as a picker (plus "None of these")
  and the tool continues with the user's pick. Both protocol styles are handled: the 2026-07-28
  input-required round trip and the older in-call request. Elsewhere the list comes back with an
  instruction to show it to the user and wait for their choice. `ask_user=False` turns this off.
- Server instructions: no fetching before the user has chosen, unless they already named a dataset.
- Map: new `detail` column with each dataset's breakdowns (from the Eurostat metabase); older
  caches get the column and an immediate rebuild.

## 0.3.0 (2026-10-31)

**Search: map first, then the API, measured**
- `eurostat_search` now uses the same ranking as `find_data` (one search quality to measure).
- Eurostat entries carry their breakdowns from the metabase (age, sex, NUTS level, cities,
  industry, education…), so "… by region" questions reach regional datasets.
- Ranking: plural stemming, `R&D`, country names ignored, ENP and discontinued datasets last,
  Eurostat main tables preferred among equal matches; headline datasets win only when their own
  words answer the query. Broader everyday vocabulary (doctors → physicians, online shopping →
  internet purchases…) and more headline datasets.
- Evaluation: 178-question dev set (hit@3 77% → 99%) and a 45-question holdout never tuned on
  (56% → 69%); CI fails below 95% / 60%.
- Server instructions: start with `find_data`, pick by title/period/breakdowns, and check the title
  and `fixed:` line against the question before answering.

**Fixed**
- Map rows of removed sources (e.g. CBS after 0.2.0) are pruned on startup instead of lingering
  in existing caches and pointing to tools that no longer exist.

## 0.2.0 (2026-10-31)

**Breaking**
- Removed the Netherlands (CBS) package and its `cbs_*` tools, the `europa-mcp sync` command and
  the `CBS_*` environment variable fallbacks. Netherlands figures remain available through Eurostat.

**Added**
- `source:` line (official page + licence) at the end of every data answer: Eurostat and DG data
  browsers, agri-food API, European Parliament API, Destatis tables, previewed files.
- `dataeu_preview`: first rows of a CSV/JSON file of a data.europa.eu dataset; `dataeu_dataset`
  numbers its files.
- `dataeu_search`: `sort="newest"` and `language` for titles and descriptions.
- `find_data`: ~50 most-asked Eurostat datasets rank first ("unemployment rate" → `une_rt_m`, not
  the "unemployment trap" table); topic words in French, Spanish, Italian, Dutch and Polish.
- `eval/`: 53-question evaluation of `find_data` (hit@3 26% → 100%), run nightly in CI.
- Hosted mode: optional API keys (`EUROPA_API_KEYS`), per-client rate limiting, opt-in anonymous
  usage log (`EUROPA_USAGE_LOG`) and `europa-mcp usage` report of unanswered questions.
- EUPL-1.2 licence, "not affiliated with the EU" disclaimer in README and server instructions,
  GitHub Actions CI (unit tests on push, live tests + eval nightly, Docker build), non-root Docker user.

**Fixed**
- File previews: hostnames resolving to private addresses and redirects to them are refused
  (previously only literal private IPs were).
- `govdata_dataset`/`govdata_search` recognise Destatis tables listed under other publishers.

## 0.1.0

First version: CBS, Eurostat and DG APIs, agri-food, European Parliament, data.europa.eu, GovData
and Destatis.
