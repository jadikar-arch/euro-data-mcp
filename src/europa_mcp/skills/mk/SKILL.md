---
name: mk
description: North Macedonia official statistics from the State Statistical Office (MakStat database) - population by region and municipality, Census 2021, births, deaths, migration, unemployment, wages, consumer prices (inflation), GDP, tourism, foreign trade, poverty, construction. Ask in English or Macedonian. Read before using the makstat_* tools.
---

# North Macedonia: State Statistical Office (MakStat)

## Profile

| | |
|---|---|
| Country / code | North Macedonia (`mk`) |
| Languages | English table titles and labels; variable codes are Cyrillic (`Општина`, `Година`). Macedonian (Cyrillic) questions are matched through a term list |
| APIs | MakStat PxWeb API (`makstat.stat.gov.mk/PXWeb/api/v1/en/MakStat`) |
| Access | Keyless, read-only; HTTP 429 (Retry-After 10) after about 9 fast requests, the tools pace themselves |
| Licence | No licence stated by the office; free access, cite "State Statistical Office of the Republic of North Macedonia (MakStat database)" |
| Data types | ~1,500 current tables (+ ~240 archived), annual, quarterly and monthly |
| Geographic detail | Country, 8 statistical regions, ~80 municipalities (not in every table), Census 2021 |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for cross-country comparison (`geo=MK`) |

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

1. `find_data("unemployment North Macedonia")` or `stats_search("mk", query)`: English or Macedonian keywords (`невработеност`, `плати`, `инфлација`); every word must match. Leave places and years out.
2. `stats_describe("mk", dataset_id)`: variables, which are required, the period range. Ids are file names (`088_PazTrud_Mk_StapNev_ml.px`) or the full path (`PazarNaTrud/PazarTrudRevizija/StapkiDrugiIndikatori/088_PazTrud_Mk_StapNev_ml.px`).
3. `stats_codes("mk", dataset_id, dimension, query)`: look a code up by label. Variable names are Cyrillic: copy them from describe.
4. `stats_data("mk", dataset_id, filters={dimension: [codes]}, last_n=N)`: `'*'` selects all values; variables left out are rejected when required.

```
stats_data("mk", "31122021_MKD_Za_PX.px", {"Возраст": ["1000"], "Пол": ["0"]}, last_n=3)   -> population 31 Dec: 2025 1,819,074
stats_data("mk", "31122021_Reg_Za_PX.px", {"Регион": ["008"], "Возраст": ["1000"], "Пол": ["0"]}, last_n=2)  -> Skopje Region 609,573 (2025)
stats_data("mk", "088_PazTrud_Mk_StapNev_ml.px", {"Возрасна група": ["01"], "Пол": ["1"]}, last_n=3)  -> unemployment rate 11.5 % (2025)
stats_data("mk", "125_PazTrud_Mk_bruto_ml.px", {"Сектор": ["100"]}, last_n=2)               -> average gross wage, denars (2026M10: 74,800)
stats_data("mk", "121_CeniTr_Mk_IndTroZi_ecoicop_ml.px", {"Месец": ["2026M10"], "Базен период": ["03"], "Главни COICOP групи": ["001"]})  -> 103.33
stats_data("mk", "100_Prirodno_Mk_ml.px", {"Региони": ["0"], "Вид": ["0"], "Година": ["*"], "Мерки": ["0", "1"]})  -> births 15,850, deaths 20,287 (2025)
stats_data("mk", "375_Turizam_RM_TurNokMes_ml.px", {"Варијабли": ["04"]}, last_n=12)         -> tourist nights per month
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | `<nnn>_<Name>_ml.px`; folder = topic (`Naselenie`, `PazarNaTrud`, `Ceni`, `BDP`, `TirizamUgostitel`) | `31122021_MKD_Za_PX.px` population; `100_Prirodno_Mk_ml.px` births/deaths; `088_PazTrud_Mk_StapNev_ml.px` unemployment rate; `125_PazTrud_Mk_bruto_ml.px` / `175_…neto…` wages; `121_CeniTr_Mk_IndTroZi_ecoicop_ml.px` CPI; `124_NacSmA_Mk_03ProGod_ml.px` GDP |
| Region (`Регион`) | `001`-`008` | `001` Vardar, `002` East, `003` Southwest, `004` Southeast, `005` Pelagonia, `006` Polog, `007` Northeast, `008` Skopje Region |
| Municipality (`Општина`) | 4 digits | `0060` Centar (`31122021_Ops_Za_PX.px`); in the vital-statistics tables `0000` = country, `0019` = Skopje city |
| Age / sex | `1000` = total age; `0` = total sex, `1` male, `2` female (population); `1` total, `2` men, `3` women (labour) | check per table |
| Month | `2026M10` | wages, CPI, tourism |
| CPI base period | `03` = same month of previous year (=100), `02` previous month | `103.33` = +3.3 % y/y |
| GDP | `Сектор` `BDP`, `Мерки` `TC` current prices (million denars) | 2025: 1,105,239 |

## Pitfalls

- **Skopje:** the municipality population table has the Skopje municipalities (Centar, Karposh…), not a city row; use the region table (`008`) or sum, and say which.
- **Current vs archive:** older series sit in archive folders and are hidden; `include_discontinued=true` shows them. Population estimates after Census 2021 start at 2021; earlier years are in revised (`Proceni2003_2020Revidirani`) tables.
- **Symbols:** `-`, `..`, `...` cells are omitted and counted; the office gives no legend, so do not say `-` means zero.
- **Years as indexes:** some tables code years `0`, `1`, `2`… (births/deaths) or `19` = 2018 (GDP): look them up with `stats_codes`.
- **Not here:** no house price index, no quarterly unemployment-rate table; use Eurostat (`geo=MK`) and check its newest period.
- **Pace:** the server allows about 9 requests per 10 s; calls queue, so a first search may take a few seconds.
