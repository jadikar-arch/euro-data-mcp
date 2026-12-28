---
name: cy
description: Cyprus official statistics from the Statistical Service of Cyprus (CYSTAT) CYSTAT-DB database - population by district and municipality, births and deaths, migration, labour force survey and unemployment, earnings, inflation and consumer prices, house prices, GDP and national accounts, tourist arrivals, poverty, crime. Read before using the cystat_* tools.
---

# Cyprus: Statistical Service of Cyprus (CYSTAT)

## Profile

| | |
|---|---|
| Country / code | Cyprus (`cy`) |
| Languages | English table titles and labels; Greek questions are matched through a term list. Place labels are transliterated Greek (`Lefkosia` = Nicosia, `Lemesos` = Limassol, `Larnaka`, `Pafos`, `Ammochostos`) |
| APIs | CYSTAT-DB PxWeb API (`cystatdb.cystat.gov.cy/api/v1/en/8.CYSTAT-DB`) |
| Access | Keyless, read-only; at most 10 requests per 10 s (the tools wait between calls, so answers take a second or two) |
| Licence | Free reuse, commercial or not, provided CYSTAT is acknowledged as the source (Dissemination Policy) |
| Data types | ~780 statistics tables (~100 archived tables hidden by default): yearly, quarterly (`2026Q3`), monthly (`2026M11`) |
| Geographic detail | Cyprus, 5 districts (`Lefkosia`, `Ammochostos`, `Larnaka`, `Lemesos`, `Pafos`), urban/rural; municipalities and communities (~400) in the 2021 census tables |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries (`geo=CY`) |

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

**Use for** Cypriot figures, especially by district or municipality. For comparisons between EU countries use Eurostat
(`country_guide("eu")`).

## Workflow (3-4 calls)

1. `find_data("unemployment rate Cyprus")` ranks tables across all sources with the exact call. Or `stats_search("cy", query)`:
   English or Greek keywords; every word must match. Leave places and years out of the query.
2. `stats_describe("cy", dataset_id)`: variables with value counts, which are required, and the period range. The id can be
   short (`1820010E.px`, or `1820010`) or the full path (`Population/Population/1820010E.px`).
3. `stats_codes("cy", dataset_id, dimension, query)`: look up a code by label. Variable names are copied from describe and may
   contain commas or slashes (`DISTRICT, MUNICIPALITY/COMMUNITY`).
4. `stats_data("cy", dataset_id, filters={dimension: [codes]}, last_n=N)`: the newest period by default; `'*'` selects all
   values; variables left out and marked optional are totals. The answer carries the citation block: show the citation block unchanged.

```
stats_data("cy", "1820010E.px", {"PERIOD": ["1"], "POPULATION/PERCENTAGE CHANGE": ["0"]}, last_n=3)   -> population, end of year (000's): 2025 996.6
stats_data("cy", "1820055E.px", {"URBAN/RURAL AREAS": ["0"], "DISTRICT": ["1", "4"], "NUMBER, PERCENTAGE": ["0"]}, last_n=1)   -> Lefkosia, Lemesos
stats_codes("cy", "1891108E.px", "DISTRICT, MUNICIPALITY/COMMUNITY", "Lefkosia")   -> 1000 Lefkosia (municipality), 1 LEFKOSIA DISTRICT
stats_data("cy", "0110010E.px", {"INDICATOR": ["53"], "MEASURE": ["1"], "SEX": ["0"]}, last_n=4)   -> unemployment rate 15+, % (2026Q3 3.8)
stats_data("cy", "1810010E.px", {"DEMOGRAPHIC INDICATORS": ["0", "1"]}, last_n=3)   -> births, deaths per year
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | 7 digits + `E.px`; the first digits give the theme | `1820010E.px` population; `1820055E.px` by district; `1891108E.px` census 2021 by municipality; `1810010E.px` births and deaths; `0110010E.px` labour force survey; `1110010E.px` earnings; `0410050E.px` inflation; `0610010E.px` GDP; `0430008E.px` house price index; `2021012E.px` tourist arrivals |
| Periods | codes are indices, not years: `YEAR` `0…51` = 1974…2025, `QUARTER` `94` = 2026Q3 | use `last_n`, or look the label up with `stats_codes("cy", table, "YEAR", "2020")` (`46`) |
| District (`DISTRICT`, `1820055E`) | `0` Total, `1` Lefkosia, `2` Ammochostos, `3` Larnaka, `4` Lemesos, `5` Pafos | `Nicosia`, `Limassol` also find them |
| Municipality (census tables) | 4 digits | `1000` Lefkosia, `5000` Lemesos; `1` / `5` = the districts |
| Sex | `0` Total, `1` Males, `2` Females | |
| Labour force `INDICATOR` (`0110010E`) | `53` Unemployment 15+, `51` 15-24, `52` 25-64; `MEASURE` `0` Number, `1` Percentage | rate = `MEASURE` `1` |
| Births/deaths (`DEMOGRAPHIC INDICATORS`) | `0` Births, `1` Deaths, `2` Natural increase | 2025: 9,230 births, 6,804 deaths |
| Earnings (`1110010E`) | `INDICATOR` `0` average monthly earnings unadjusted (EUR), `SEX` `0` | 2026Q2 `2548p` |

## Pitfalls

- **Rate limit:** 10 calls per 10 s; the tools space their calls, so do not run many in parallel.
- **Provisional values:** a trailing `p` (`2548p`) marks a provisional figure; say so. A period label like `2024 r` (annual labour force survey) is a revised year; say so. A `...` cell has no value and is omitted.
- **Census tables** (`1891…`, `1.10.2021`) are one date; population by municipality is not yearly. Yearly population is
  in `1820010E` (national) and `1820055E` (district).
- **No unemployment-rate table by name:** the rate is an `INDICATOR` row in the labour force survey (`0110010E`, quarterly;
  `0110011E` annual), and `MEASURE` must be `1` (Percentage).
- **Monthly CPI** `0410055E` needs `BASE YEAR` (`4` = 2025=100); annual inflation is `0410050E`.
- **Optional variables are totals:** a variable you leave out is the server default, normally the total; the answer
  lists which ones.
