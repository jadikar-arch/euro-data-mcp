---
name: xk
description: Kosovo official statistics from the Kosovo Agency of Statistics (ASK), ASKdata database - population estimates and census 2024 by municipality, births, deaths, consumer prices (HICP), labour force survey, wages, GDP, tourism, external trade. Read before using the ask_* tools.
---

# Kosovo: Kosovo Agency of Statistics (ASK)

## Profile

| | |
|---|---|
| Country / code | Kosovo (`xk`) |
| Languages | English table titles (a few Albanian); variable names and many labels in Albanian (`Viti` year, `Komuna` municipality, `Gjinia` sex). Albanian and Serbian questions are matched through a term list; place labels have Albanian spelling (`Prishtinë`) |
| APIs | ASKdata PxWeb API (`askdata.rks-gov.net/api/v1/en/ASKdata`) |
| Access | Keyless, read-only; slow (about 2 s per request); the first call builds the catalogue (~40 s, then cached) |
| Licence | No licence text is published; the table pages state "Copyright: No" and the source: cite the Kosovo Agency of Statistics (ASK) |
| Data types | ~1,600 statistics tables (years, quarters `2026/TM1`, months `2026M11`) by municipality, sex, age |
| Geographic detail | Kosovo, 38 municipalities (Prishtinë, Prizren, Pejë, Gjakovë, Mitrovicë, Ferizaj, Gjilan…), settlements in census tables |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries (it has Kosovo data as `XK` in some datasets) |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Kosovo figures, especially by municipality. For comparisons between countries use Eurostat (`country_guide("eu")`).

## Workflow (3-4 calls)

1. `find_data("unemployment rate Kosovo")` ranks tables across all sources with the exact call. Or `stats_search("xk", query)`:
   English, Albanian or Serbian keywords; every word must match. Leave places and years out of the query.
2. `stats_describe("xk", dataset_id)`: variables with value counts and the period range. The table id is the **full path** (file
   names such as `tab03.px` repeat in many folders); a unique file name alone works. Titles can name an old year range:
   the data often runs further, so look at the newest period.
3. `stats_codes("xk", dataset_id, dimension, query)`: look up a code by label (variable by code or name from describe).
4. `stats_data("xk", dataset_id, filters={dimension: [codes or labels]}, last_n=N)`: **every variable is required** (no totals are
   defaulted): pick values or `'*'`. `last_n` works only for monthly tables (`Viti/muaji`); elsewhere filter the year.

```
stats_data("xk", "Population/Estimate, projection and structure of population/Population estimate/tab03.px",
         {"Viti": ["2024"], "Komuna": ["Prishtinë", "Total"], "Variabla": ["4"]})   -> 227,737 / 1,585,590 (31 Dec 2024)
stats_data("xk", "Prices/Consumer Price Index/Monthly indicators/cpi01.px", {"variabla": ["2"]}, last_n=3)  -> annual HICP change
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | folder path + file `.px` | `Population/Estimate, projection and structure of population/Population estimate/tab03.px` population by municipality; `Census population/1_Demographic_Characteristics/census2024_00.px` census 2011 and 2024 by age, sex, municipality; `Prices/Consumer Price Index/Monthly indicators/cpi01.px` HICP; `Labour market/Anketa e Fuqisë Punëtore/Quarterly labour market/tab20.px` unemployment; `Labour market/Niveli i Pagave/tab01.px` wages |
| Value codes | mostly row numbers ('0', '1'…): the year `2024` is code `1` in tab03 | filter by label (`"2024"`, `"Prishtinë"`) or by code |
| Municipality (`Komuna`) | Albanian spelling; `Total` or `KOSOVA` = whole country | `Prishtinë` code 18 in tab03 |
| HICP `variabla` | `0` index (2015=100), `1` monthly change, `2` annual change | cpi01 |
| Period | `2025` year, `2026/TM1` quarter, `2026M11` month | |

## Pitfalls

- **Stale titles:** the table title and the catalogue date lag the data (cpi01 says "…2026M06" and has 2026M11). Judge by the periods `stats_describe` lists.
- **Different populations:** the yearly *estimate* (tab03, 1,585,590 on 31 Dec 2024) and the *census 2024* (`census2024_00`, 1,602,515) differ; say which one you quote.
- **Albanian labels:** keep the label and translate for the user (`Papunësia` unemployment, `Gjinia` sex, `Viti/tremujori` quarter).
- **Symbol `:`** = no data; those cells are omitted and counted in an `# omitted empty cells` line.
- **Same file name in several folders:** `tab03` alone is ambiguous; use the full path from `stats_search`.
- **Ethnic and settlement data:** census tables per settlement and ethnicity exist; check the municipality spelling with `stats_codes`.
