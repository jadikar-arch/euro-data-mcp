---
name: is
description: Iceland official statistics from Statistics Iceland (Hagstofa Íslands) - population by municipality, births, deaths, migration, labour force survey and unemployment, consumer prices and inflation, house prices, wage index, GDP, tourism overnight stays, trade, fisheries, emissions, elections. Read before using the hagstofa_* tools.
---

# Iceland: Statistics Iceland (Hagstofa)

## Profile

| | |
|---|---|
| Country / code | Iceland (`is`) |
| Languages | English table titles and most labels (~1,540 current tables); Icelandic questions are matched through a term list. Variable codes and some labels are Icelandic or ASCII (`Sveitarfélag`, `Reykjavikurborg`) |
| APIs | Statistical Database PxWeb API (`px.hagstofa.is/pxen/api/v1/en`), 5 databases: Atvinnuvegir (industries), Efnahagur (economy), Ibuar (population), Samfelag (society), Umhverfi (environment) |
| Access | Keyless, read-only; limit 100 calls per 10 s |
| Licence | CC BY 4.0: credit Statistics Iceland (Hagstofa Íslands); altered data must not be credited to it |
| Data types | Statistics tables: years (`2026`), quarters (`2026Q3`), months (`2026M11`) |
| Geographic detail | Iceland, regions (capital region / outside), 63 municipalities (sveitarfélög), some districts of Reykjavík |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

## Workflow (3-4 calls)

1. `find_data("unemployment rate")` ranks tables across all sources with the exact next call. Or `stats_search("is", query)`:
   English or Icelandic keywords, every word must match. Leave places and years out of the query.
2. `stats_describe("is", dataset_id)`: variables, which are required, measures, period range. The id is
   `<db>/<folders>/<TABLE>.px`; the last part alone (`MAN02005.px`) works when unique.
3. `stats_codes("is", dataset_id, dimension, query)`: look up a code by label, e.g. a municipality.
4. `stats_data("is", dataset_id, filters={dimension: [codes]}, last_n=N)`: newest period by default; `'*'` selects all
   values; optional variables left out are totals. The answer carries the citation block: show the citation block unchanged.

```
stats_codes("is", "MAN02005.px", "Sveitarfélag", "Reykjav")        -> 0000 Reykjavikurborg
stats_data("is", "MAN02005.px", {"Sveitarfélag": ["0000"], "Aldur": ["-1"], "Kyn": ["0"]})   -> 139804 (1 Jan 2026)
stats_data("is", "VIS01000.px", {"Index": ["CPI"], "Item": ["change_A"]}, last_n=3)          -> annual inflation, %
```

## Codes (verified)

| | Table / codes |
|---|---|
| Population, country | `MAN00000.px` key figures (`Eining=0` population 1 Jan: 394,324 in 2026) |
| Population by municipality, age, sex | `MAN02005.px`: `Sveitarfélag` `0000` Reykjavikurborg, `1000` Kopavogsbaer, `9999` total; `Aldur` `-1` total; `Kyn` `0` total, `1` males, `2` females |
| Births, deaths, life expectancy | `MAN05100.px`, `MAN05210.px`, `MAN05401.px` |
| External migration | `MAN01400.px` (by sex, citizenship) |
| Unemployment | `VIN00001.px` monthly (`Eining` has *Unemployment rate*); `VIN00910.px` quarterly (`Landsvæði` 0 total, `Kyn` 0 both, `Aldur` 0 = 16-74, `Hlutfall, %` 3 = unemployment rate) |
| CPI / inflation | `VIS01000.px`: `Index` `CPI`; `Item` `index`, `change_M` monthly %, `change_A` annual % |
| House prices | `VIS01106.px`: `Index` e.g. `RI_cap_single`, `RI_outside_cap` |
| Wage index | `LAU04000.px`: `Eining` `index`, `change_M`, `change_A` |
| GDP | `THJ01102.px` (`Skipting` = expenditure items), `THJ01103.px` constant prices |
| Tourism | `SAM01601.px` overnight stays (`Eining` 0) and arrivals (1) by citizenship, region, month (`Mánuður` 0 = total) |
| Period | `2026` year, `2026Q3` quarter, `2026M12` month |

## Pitfalls

- **Labels are ASCII Icelandic:** `Reykjavikurborg`, `Kopavogsbaer`, not "Reykjavík". Use `stats_codes` with a prefix.
- **Population tables are 1 January:** MAN02005 `Year 2026` = 1 Jan 2026; the quarterly `MAN10001.px` gives later dates.
- **Symbol `.`** = not applicable (e.g. the first CPI month has no change); omitted and counted.
- **Same table in two folders** (e.g. `SAM02001.px`, `VIN01206.px`): give the full path if the short id is ambiguous.
- **Older material** folders (`…eldraefni`, `…Eldra`, ~340 tables) are hidden; `include_discontinued=true` shows them.
