---
name: si
description: Slovenia official statistics from the Statistical Office of the Republic of Slovenia (SURS) SiStat database - population, labour market, prices and inflation, GDP, earnings, housing, births and deaths, migration, tourism, energy, with regional detail down to statistical region and municipality. Read before using the sistat_* tools.
---

# Slovenia: Statistical Office of the Republic of Slovenia (SURS)

## Profile

| | |
|---|---|
| Country / code | Slovenia (`si`) |
| Languages | English table titles and labels (~4,900 tables); Slovenian questions are matched through a term list. Variable codes are Slovenian (`OBČINE`, `MERITVE`); their English names work too |
| APIs | SiStat PxWeb API (`pxweb.stat.si/SiStatData/api/v1/en/Data`) |
| Access | Keyless, read-only |
| Licence | Free reuse for any purpose, provided SURS is acknowledged: "Source: Statistical Office of the Republic of Slovenia (SURS)" |
| Data types | Statistics tables (years, half-years `2026H2`, quarters `2026Q3`, months `2026M10`, daily experimental tables) by region, sex, age, activity; censuses 1991 and 2002 |
| Geographic detail | Slovenia, 2 cohesion regions, 12 statistical regions, 212 municipalities (občine), settlements in census tables |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other EU countries |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Slovenian figures, especially by statistical region or municipality. For comparisons between
EU countries use Eurostat (`country_guide("eu")`).

## Workflow (3-4 calls)

1. `find_data("unemployment rate")` ranks tables across all sources with the exact call (`stats_describe("si", "0762013S.px")`).
   Or `stats_search("si", query)`: English or Slovenian keywords; every word must match, and when no table
   does it says so and lists partial matches. Leave places and years out of the query.
2. `stats_describe("si", dataset_id)`: variables with value counts, which are required, and the period range.
   The table id is the code such as `05C4003S` (the `.px` ending is optional).
3. `stats_codes("si", dataset_id, dimension, query)`: look up a code by label, e.g. a municipality. The variable can be
   its code (`OBČINE`) or its English name (`MUNICIPALITIES`).
4. `stats_data("si", dataset_id, filters={dimension: [codes]}, last_n=N)`: the newest period by default; `'*'` selects all
   values of a variable. Most SiStat variables are **required**, including region, age and sex: pick their
   TOTAL code (`0`, `999`, `TOT`) when the user wants the total. The answer carries the citation block: show the citation block unchanged.

```
stats_codes("si", "05C4003S", "MUNICIPALITIES", "Ljubljana")                         -> 061 Ljubljana
stats_data("si", "05C4003S", {"MUNICIPALITIES": ["061", "070"], "AGE": ["999"]})     -> population of Ljubljana, Maribor
stats_data("si", "0762013S", {"MEASURES": ["1"], "TYPE OF DATA": ["1"], "AGE GROUP": ["0"], "SEX": ["0"]}, last_n=3)
                                                                                -> monthly unemployment rate, seasonally adjusted
stats_data("si", "0400608S", {"CONSUMER PRODUCT": ["TOT"], "MEASURES": ["2"]}, last_n=3)   -> CPI, month / same month a year earlier
stats_data("si", "0301910S", {"MEASURES": ["GY"]}, last_n=3)                          -> GDP annual volume change (%)
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | 8 characters + `S` (+ `.px`) | `05C4003S` population by municipality (half-yearly); `0762013S` monthly unemployment rate; `0762003S` labour force survey (quarterly); `0400608S` CPI; `H281S` inflation; `0301910S` GDP, annual; `0419001S` house price indices; `0701015S` average earnings |
| Municipality (`OBČINE`) | `0` Slovenia, three digits | `061` Ljubljana, `070` Maribor |
| Statistical region | `0` Slovenia, `01`-`12` | `08` Osrednjeslovenska (Ljubljana), `02` Podravska (Maribor), `12` Obalno-kraška |
| Cohesion region | `0` Slovenia, `1`/`01` Vzhodna (east), `2`/`02` Zahodna (west) | check with `stats_codes`: the code differs by table |
| Sex (`SPOL`) | `0` total, `1` men, `2` women | |
| Measures (`MERITVE`) | per table, a required variable | `0762003S`: `4000` unemployment rate, `3000` employment rate |
| Period | `2026` year, `2026H2` half-year, `2026Q3` quarter, `2026M10` month | |

## Pitfalls

- **Indices, not rates:** prices are published as indices. `Index (month / same month of the previous year)` = 103.3
  means prices rose 3.3 % in a year; say "+3.3 %" and name the index. `H281S` (inflation) is in the same form.
- **Required variables:** `stats_data` answers `Choose values for: …` when a required variable is missing. Choose the
  TOTAL code for a total, never `'*'` for a whole region or age list unless the user wants the breakdown.
- **Registered unemployment** tables by region and municipality end in 2016 (discontinued); the current rates are the
  labour force survey (`0762003S`, quarterly) and the monthly experimental rate (`0762013S`). Say which one you used.
- **Experimental statistics** (in the title) are new methods; say so when you quote them.
- **Census tables** (`census 1991`, `census 2002` in the title) are one-off; for current figures use the
  half-yearly population tables.
- **Quality flags:** survey estimates can carry `(M)`, e.g. `10 (M)` = 10, a less reliable estimate: use with caution
  and say so. `-` (no occurrence of the event, or not applicable) is printed as the value: report it as none, not as
  missing. `N` (too unreliable to publish), `z` (confidential) and `...` (not available) cells are omitted and counted;
  the `# symbols` line under the table explains every symbol in the answer.
- **NACE Rev. 2.1:** many activity tables switched to the new classification (SKD 2025) from 2025; the NACE Rev. 2 table
  ending `… 2025M12` or `… - 2025` is then the archive and a Rev. 2.1 table continues. Prefer the newer table.
