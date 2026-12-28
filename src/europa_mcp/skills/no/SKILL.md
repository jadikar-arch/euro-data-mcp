---
name: "no"
description: Norway official statistics from Statistics Norway (SSB) Statbank - population, labour market, prices, GDP, wages, housing, births and deaths, migration, energy, crime, with regional detail down to county, municipality and city district. Read before using the ssb_* tools.
---

# Norway: Statistics Norway (SSB)

## Profile

| | |
|---|---|
| Country / code | Norway (`no`) |
| Languages | English table titles and labels (~3,800 current tables); Norwegian questions are matched through a term list. Place labels are Norwegian, some with a Sami name (`Trondheim - Tråante`) |
| APIs | Statbank Norway PxWeb API v1 (`data.ssb.no/api/v0/en/table`) |
| Access | Keyless, read-only; at most 40 requests per minute per user |
| Licence | CC BY 4.0, Statistics Norway (SSB) |
| Data types | Statistics tables (years, quarters `2026K3`, months `2026M10`, weeks `2026U45`) by region, sex, age, industry; ~4,000 closed series are hidden by default |
| Geographic detail | Norway, counties (fylke), municipalities (kommune), Oslo city districts and statistical tracts in the tables marked `(C)`, `(M)`, `(UD)` |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries (Norway is in the EEA, not the EU, so some Eurostat tables lack it) |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Norwegian figures, especially by county, municipality or city. For comparisons between
European countries use Eurostat (`country_guide("eu")`).

## Workflow (3-4 calls)

1. `find_data("unemployment rate")` ranks tables across all sources with the exact call (`stats_describe("no", "13760")`).
   Or `stats_search("no", query)`: English or Norwegian keywords; every word must match, and when no table
   does it says so and lists partial matches. Leave places and years out of the query.
2. `stats_describe("no", dataset_id)`: variables with value counts, which are required, the measures, and the
   period range. The table id is SSB's five-digit table number (`07459`; `7459` works too).
3. `stats_codes("no", dataset_id, dimension, query)`: look up a code by label, e.g. a municipality. The variable can be
   its code or its name from describe.
4. `stats_data("no", dataset_id, filters={dimension: [codes]}, last_n=N)`: the newest period by default; `'*'` selects all
   values of a variable; variables left out and marked optional are totals. The answer carries the citation block: show the citation block unchanged.

```
stats_codes("no", "07459", "Region", "Bergen")                                  -> 4601 Bergen
stats_data("no", "07459", {"Region": ["0301", "4601", "5001"]})                  -> population of Oslo, Bergen, Trondheim
stats_data("no", "13760", {"Justering": ["S"], "ContentsCode": ["ArbledProsArbstyrk"]}, last_n=3)   -> LFS unemployment rate
stats_data("no", "14700", {"ContentsCode": ["Tolvmanedersendring"]}, last_n=3)   -> CPI 12-month rate (inflation)
stats_data("no", "09189", {"Makrost": ["bnpb.nr23_9"], "ContentsCode": ["Volum"]}, last_n=3)        -> GDP volume growth
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | five-digit number | `07459` population by region, sex, age; `13760` labour force survey, monthly; `14700` CPI (2025=100); `09189` GDP, annual; `07221` existing dwelling prices; `11418` monthly earnings |
| Region (`Region`) | `0` the whole country, 2 digits county, 4 digits municipality | `03` Oslo (county), `0301` Oslo (municipality), `4601` Bergen, `5001` Trondheim, `31` Østfold |
| Sex (`Kjonn`) | `1` males, `2` females; leave out for both | |
| GDP (`Makrost`, 09189/09190) | `bnpb.nr23_9` GDP, `bnpb.nr23_9fn` GDP Mainland Norway (without oil, gas and ocean transport) | |
| Seasonal adjustment (`Justering`, 13760) | `S` seasonally adjusted, `IS` not adjusted, `T` trend | required |
| Period | `2026` year, `2026K3` quarter, `2026M10` month, `2026U45` week | table titles end with their range |

## Pitfalls

- **Same label, county and municipality:** `Oslo - Oslove` is both `03` (county) and `0301` (municipality); the labels
  are identical in the answer, so say which code you used. `stats_data` asks for the code when a label is ambiguous.
- **Old regions:** municipalities and counties merged in 2020 and split again in 2024. Old units carry their years in
  the label (`Bergen (1972-2019)`, `Viken (2020-2023)`) and have no values for recent years; use the current code.
- **Mainland Norway:** for the economy SSB's headline is often GDP *Mainland Norway* (`bnpb.nr23_9fn`), which leaves out
  petroleum and ocean transport. Ask which one the user wants, or give both, labelled.
- **Two unemployment measures:** the labour force survey (`13760` monthly, `08518` quarterly) is a survey; tables of
  people registered as unemployed (job seekers at NAV) count something else. Say which one you used.
- **Symbols:** cells without a value (`..` not available, `.` not applicable, `:` confidential) are omitted, counted
  in an `# omitted empty cells` line and explained in a `# symbols` line; zeros come back as `0`, and `-` (nil, in
  older tables) is printed as the value.
- **Optional variables are totals:** a variable you leave out (marked optional in describe) is the server default,
  normally the total; the answer lists which variables were left out.
- **Closed series** (`(closed series)` in the title) are hidden; `include_discontinued=true` shows them. The current
  CPI is `14700` (2025=100); `03013` (2015=100) is closed.
