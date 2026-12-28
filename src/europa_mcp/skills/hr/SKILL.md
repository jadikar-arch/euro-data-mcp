---
name: hr
description: Croatia official statistics from the Croatian Bureau of Statistics (DZS) PxWeb databases - population by county and town/municipality, births, deaths, migration, consumer prices and house prices, unemployment and employment (labour force survey), wages, GDP, tourist arrivals and nights, construction, agriculture, justice. Read before using the dzs_* tools.
---

# Croatia: Croatian Bureau of Statistics (DZS)

## Profile

| | |
|---|---|
| Country / code | Croatia (`hr`) |
| Languages | English table titles and variable labels (the English API); database and folder names, variable codes and a few labels are Croatian (`Stanovništvo`, `Godina`). Croatian questions are matched through a term list |
| APIs | DZS PxWeb API (`web.dzs.hr/PXWeb/api/v1/en`), 20 databases, ~850 tables |
| Access | Keyless, read-only; strict rate limit (HTTP 429 above ~4 requests in 10 s), so every call is slow-paced (about 4 s apart) |
| Licence | Reproduction requires naming the Croatian Bureau of Statistics (Državni zavod za statistiku) as the source; official statistics of the Republic of Croatia |
| Data types | Statistics tables: years, quarters (`2026Q2`), months (`2026M11`); some tables use index codes for years |
| Geographic detail | Croatia, NUTS 2 regions, counties (županije, as `COUNTY OF …`), about 570 towns and municipalities, City of Zagreb |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries (`geo=HR`) |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Croatian figures, especially by county or town. The first call after a restart can answer that the
catalogue is still loading (the server is rate limited): retry after a minute.

## Workflow (3-4 calls)

1. `find_data("population Croatia")` ranks tables across all sources with the exact call. Or `stats_search("hr", query)`:
   English or Croatian keywords; every word must match. Leave places and years out of the query.
2. `stats_describe("hr", dataset_id)`: variables with value counts, which are required, and the period range. The id can be the
   file alone (`SP31_2`) when only one table has it. Ids like `T01.px` repeat in many databases: then use the full path
   `Tržište rada/Zaposlenost i plaće - administrativni izvori/Od 2025/T01.px` (copy it from search).
3. `stats_codes("hr", dataset_id, dimension, query)`: look up a code by label (towns, ECOICOP groups, years).
4. `stats_data("hr", dataset_id, filters={dimension: [codes]}, last_n=N)`: `'*'` selects all values. Variable codes are Croatian.

```
stats_codes("hr", "SP31_2", "Prostorna jedinica", "Zagreb")                   -> 576 CITY OF ZAGREB (0 = REPUBLIC OF CROATIA)
stats_data("hr", "SP31_2", {"Prostorna jedinica": ["0", "576"], "Spol": ["0"], "Godina": ["24"]})   -> population 31 Dec 2025
stats_data("hr", "ME_PS09", {"ECOICOP, ver. 2": ["00"], "Indikatori": ["*"]}, last_n=2)             -> CPI, newest 2 months
stats_data("hr", "T1_NEZ", {"Dob": ["0"], "Spol": ["0"], "Godina": ["4", "5"], "Razdoblje": ["*"]}) -> unemployment rate 15-74
stats_data("hr", "T01_BDP_EUR_A", {"Pokazatelj": ["B1GQ"], "Način prikaza": ["1", "4"]}, last_n=3)  -> GDP, mln EUR and growth %
stats_data("hr", "BS_TU11", {"Mjesec": ["0"], "Turist": ["0"], "Dolasci i noćenja": ["*"]}, last_n=2) -> tourist arrivals, nights
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | `<database>/<folders>/<file>.px` | `SP31_2` population by town; `SP22_2` by county, age, sex; `SV112` births; `SV312` deaths; `ME_PS09` CPI monthly; `ME_PS10` CPI annual; `ME_PS14` house prices; `T1_NEZ` unemployment; `T01_BDP_EUR_A` GDP; `BS_TU11` tourism |
| Place (`Prostorna jedinica`) | numeric index | `0` Republic of Croatia, `576` City of Zagreb, `469` Split, `222` Rijeka, `359` Osijek, `1` County of Zagreb |
| Sex (`Spol`) | `0` all, `1` men, `2` women | |
| Year (`Godina`) | an index in many tables (`24` = 2025 in `SP31_2`, `4` = 2025 in `T1_NEZ`), the year itself in others (`BS_TU11`, `T01_BDP_EUR_A`) | look it up with `stats_codes("hr", table, "Godina")`; `last_n` works only where the year is the period itself |
| CPI group (`ECOICOP, ver. 2`) | `00` = total consumer price index | `PA1003`… = total without energy etc. |
| CPI measure (`Indikatori`) | `ME_PS09`: annual rate, monthly rate, 12-month average, index (2025 = 100) | `*` shows all four |
| GDP measure (`Način prikaza`) | `1` current prices mln EUR, `4` real growth % | `Pokazatelj` `B1GQ` = GDP |
| Month (`Mjesec`) | `0` total, `1`-`12` in tourism; `2026M11` in the price tables | |

## Pitfalls

- **Rate limit:** the server answers HTTP 429 after about 4 requests in 10 s and the tools wait between requests, so
  searching a topic then fetching data takes several seconds; do not fire many calls in a row.
- **Index codes for years** in most demographic and labour tables: always look the year up with `stats_codes` instead of
  typing `2025`. A required `Godina` you leave out is reported as an error that lists the choices.
- **Symbols** (from the office's notes): `-` no occurrence (printed, also in not-yet-complete years: annual CPI 2026
  shows `-`), `...` data not available, `p` less accurate estimation, `n` inaccurate estimation, `.` not zero but
  extremely inaccurate. `....` appears for periods not yet published. Say so when a requested period shows them.
- **Archive:** folders marked `(arhiva)` / `Arhiva` hold discontinued series (CPI by ECOICOP ver. 1, wages 2000-2013);
  they are hidden by default. Earnings from 2025 are in `Tržište rada/Zaposlenost i plaće - administrativni izvori/Od 2025/T01.px` (gross and net, per month).
- **Currency:** national accounts exist in both euro (`…EUR…`) and kuna (`…HRK…`) tables; use the euro ones unless a long kuna history is asked for.
- **No census population table** in this API: use the population estimates (`SP31_2`, `SP22_2`, 31 December).
