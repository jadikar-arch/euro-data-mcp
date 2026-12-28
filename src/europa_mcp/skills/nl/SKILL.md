---
name: nl
description: Netherlands official statistics from CBS (Statistics Netherlands) - population, housing, income, labour, prices, health, regional figures down to municipality and neighbourhood. Read before using the stats_* tools with country "nl".
---

# Netherlands: CBS (Statistics Netherlands)

## Profile

| | |
|---|---|
| Country / code | Netherlands (`nl`) |
| Languages | Dutch titles, measures and region names (~4,900 tables). English query words are translated (`unemployment` → `werkloosheid`); answer in the user's language and name the table |
| APIs | CBS Open Data OData v4 (`datasets.cbs.nl/odata/v1`) |
| Access | Keyless, read-only, JSON. Pages of 100,000 rows; the tool refuses queries above ~100k rows |
| Licence | CC BY 4.0, © Centraal Bureau voor de Statistiek (CBS) |
| Data types | Statistics tables: time series (years, quarters, months) by region, age, sex, industry and more. About 1,290 regular tables; discontinued ones are hidden by default |
| Geographic detail | Country, part of country, province, COROP region, municipality, district (wijk), neighbourhood (buurt) |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` (all with `country="nl"`), `cbs_releases` |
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

**Use for** any figure about the Netherlands, especially regional detail (province, municipality,
neighbourhood) or Dutch-specific topics. For comparisons between EU countries use Eurostat
(`country_guide("eu")`); Eurostat also covers NL with harmonised definitions.

## Workflow (3-4 calls)

1. `find_data("unemployment")` ranks CBS tables with the exact call (`stats_describe("nl", "80590ned")`).
   Or `stats_search("nl", query)` with **Dutch topic keywords** ("bevolking regio", "koopwoningen prijzen",
   "werkloosheid"); common English words are translated. Leave places and years out of the query:
   they are codes you pick in step 3.
2. `stats_describe("nl", dataset_id)`: measures (`M000098`...) and dimensions (`RegioS`, `Perioden`, ...)
   with code counts and the latest period.
3. `stats_codes("nl", dataset_id, dimension, query)`: look up codes, e.g. `"Amsterdam"` -> `GM0363`.
   Use `dimension="Measures"` to search measures.
4. `stats_data("nl", dataset_id, filters, last_n=1)` (measure codes go in `filters["Measures"]`; `since`/`until` filter periods, e.g. `since="2020"`): values, with the citation block (show it unchanged).
   Filter every large dimension.
   A table that mixes frequencies (`JJ` years, `KW` quarters, `MM` months): `since`/`until` return every frequency in the range, so name the period codes of one frequency in `filters["Perioden"]` instead (`last_n` already counts one).

`cbs_releases(days)` lists tables getting new data soon.

```
stats_codes("nl", "37230ned", "RegioS", "Amsterdam")          -> GM0363
stats_data("nl", "37230ned", {"Measures": ["M000098"], "RegioS": ["GM0363"]}, last_n=1)
stats_data("nl", "37230ned", {"Measures": ["M000098"], "RegioS": ["GM0363", "GM0599"], "Perioden": ["2024JJ00", "2025JJ00"]})
```

## Codes

| Dimension | Pattern | Examples |
|---|---|---|
| Region (`RegioS`, `WijkenEnBuurten`) | `NL01` country, `LD` part of the country, `PV` province, `CR` COROP region, `GM` municipality, `WK` district, `BU` neighbourhood | `GM0363` Amsterdam, `GM0599` Rotterdam, `GM0518` 's-Gravenhage (The Hague), `PV27` Noord-Holland |
| Period (`Perioden`) | `YYYYJJ00` year, `YYYYKWnn` quarter, `YYYYMMnn` month | `2025JJ00`, `2026KW02`, `2026MM08` |
| Measures | `M` + digits (some `D`/digits + `_n`); titles are Dutch | `M000098` population at start of period |

Place names that differ in CBS titles are aliased: The Hague / Den Haag -> 's-Gravenhage,
Den Bosch -> 's-Hertogenbosch, Friesland -> Fryslan.

## Pitfalls

- **Municipal mergers:** municipality codes change over time. A table's regional classification
  is the year it was made for, so search the code in *that* table with `stats_codes`.
- **Provisional figures:** recent periods may be marked provisional (`status` in `stats_codes` for
  periods). `last_n=1` returns the newest period that has a value.
- **Measures with the same title:** a title repeated in a table is prefixed with its group
  (`Werkloze beroepsbevolking: Seizoengecorrigeerd`). Read the whole name before answering.
- **Discontinued tables:** `stats_search` hides them by default (`include_discontinued=true` shows
  them), and find_data leaves them out. Their figures are not updated; prefer the regular
  successor table.
- **Too broad:** `stats_data` refuses queries estimated above 100k rows; add filters as the error
  message suggests.
- Titles, measures and codes are Dutch. Translate them in your answer and name the table you used
  (id + title).
