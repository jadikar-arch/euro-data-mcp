---
name: ch
description: Switzerland official statistics from the Swiss Federal Statistical Office (BFS/FSO) STAT-TAB database - population by canton and commune, births, deaths, life tables, migration, naturalisations, wages, employment and enterprises, hotel stays, housing construction, social assistance, pensions, road accidents, crime, popular votes and elections. Read before using the bfs_* tools.
---

# Switzerland: Swiss Federal Statistical Office (BFS)

## Profile

| | |
|---|---|
| Country / code | Switzerland (`ch`) |
| Languages | German table titles, variables and labels (only about a third of the cubes exist in English); English questions are matched through a term list. Place labels in their own language (`Genève`, `Lugano`) |
| APIs | STAT-TAB PxWeb API (`www.pxweb.bfs.admin.ch/api/v1/de`) |
| Access | Keyless, read-only; the server answers HTTP 429 after about 50 fast requests |
| Licence | Open use. Must provide the source: "Swiss Federal Statistical Office (BFS)" |
| Data types | ~580 statistics cubes, mostly yearly (`Jahr`), some monthly (`Monat`) |
| Geographic detail | Switzerland, 7 major regions (Grossregionen), 26 cantons, districts, ~2,100 communes (Gemeinden) |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for the consumer price index (HICP), unemployment and GDP: STAT-TAB has none of them; Eurostat has Swiss data (`geo=CH`) |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Swiss figures, especially by canton or commune. Translate the German labels for the user and keep the
codes. For inflation, unemployment and GDP use Eurostat (`stats_data("eu", "une_rt_m", {"geo": ["CH"], …})`).

## Workflow (3-4 calls)

1. `find_data("wages Switzerland")` ranks cubes across all sources with the exact call. Or `stats_search("ch", query)`:
   English or German keywords; every word must match. Leave places and years out of the query.
2. `stats_describe("ch", dataset_id)`: variables with value counts, which are required, and the period range. The id can be
   short: `0102010000_101` = `px-x-0102010000_101` = the full path `px-x-0102010000_101/px-x-0102010000_101.px`.
3. `stats_codes("ch", dataset_id, dimension, query)`: look up a code by label. Variable codes are German and may be long
   (`Kanton (-) / Bezirk (>>) / Gemeinde (......)`): copy them from describe.
4. `stats_data("ch", dataset_id, filters={dimension: [codes]}, last_n=N)`: the newest year by default; `'*'` selects all values;
   optional variables left out are totals. Totals have codes (`8100` Schweiz, `-99999` or `-1` … Total).

```
stats_codes("ch", "0102010000_101", "Kanton (-) / Bezirk (>>) / Gemeinde (......)", "Genève")   -> 6621 Genève (commune), GE (canton)
stats_data("ch", "0102010000_101", {"Kanton (-) / Bezirk (>>) / Gemeinde (......)": ["0261", "6621"],
         "Bevölkerungstyp": ["1"]})                       -> permanent resident population of Zürich, Genève (2025)
stats_data("ch", "0304010000_201", {"Grossregion": ["-1"], "Wirtschaftsabteilung": ["-1"], "Berufliche Stellung": ["-1"],
         "Geschlecht": ["-1"], "Zentralwert und andere Perzentile": ["1"]}, last_n=2)   -> median monthly gross wage (CHF)
stats_data("ch", "1003020000_102", {"Monat": ["YYYY"], "Indikator": ["2"]}, last_n=3)           -> hotel overnight stays per year
stats_data("ch", "0102020204_111", {"Demografisches Merkmal und Indikator": ["0"]}, last_n=3)   -> live births
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | `px-x-` + 10 digits + `_` + 3 digits; the first two digits are the BFS theme (01 population, 03 work and income, 10 tourism) | `0102010000_101` population by commune; `0102010000_102` by canton, age, sex; `0102020204_111` births; `0102020300_102` life tables; `0304010000_201` wages; `1003020000_102` hotel stays; `1304030000_121` social assistance |
| Commune (Gemeinde) | BFS number, four digits | `0261` Zürich, `6621` Genève, `2701` Basel, `0351` Bern, `5586` Lausanne, `0230` Winterthur, `5192` Lugano |
| Canton | letters in population cubes, numbers in others: check with `stats_codes` | `ZH`, `GE`, `8100` Schweiz (0102010000_102); `1` Zürich, `8100` Schweiz (1003020000_102) |
| Permanent population (`Bevölkerungstyp`) | `1` permanent (ständige), `2` non-permanent | the usual population figure is `1` |
| Sex (`Geschlecht`) | `1`/`2`, but the order differs by cube | `1` Mann (population), `1` Frauen (wages): read the label |
| Month (`Monat`) | `YYYY` year total, `1`-`12` | hotel cubes |
| Period (`Jahr`) | `2025`; in the life tables an index (`147` = 2023) | look the year up with `stats_codes` |

## Pitfalls

- **Not here:** STAT-TAB has no consumer price index, unemployment rate or GDP, and BFS is moving cubes to its
  new platform (Swiss Stats Explorer). If no cube fits, say "I cannot find data for this" or use Eurostat with
  `geo=CH`, checking its newest period.
- **Life tables** (`0102020300_102`) run to 2150: years after 2023 are projections. Life expectancy is
  `Beobachtungseinheit` `ex` at `Alter` `0`.
- **Wages** come from a survey in October of even years (2022, 2024); amounts are standardised monthly gross wages
  in CHF (full-time equivalent).
- **Symbols:** `(7310)` is a statistically uncertain value: say so. `X` (not given for data protection) and `...`
  (no data) cells are omitted and counted; the `# symbols` line explains them.
- **Optional variables are totals:** a variable you leave out is the server default, normally the total; the answer
  lists which ones.
