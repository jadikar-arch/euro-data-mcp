---
name: md
description: Moldova official statistics from the National Bureau of Statistics (NBS) statbank - population by district and city, births and deaths, migration, labour market, wages, consumer prices, GDP, foreign trade, tourism, with regional detail. Read before using the statmd_* tools.
---

# Moldova: National Bureau of Statistics (NBS)

## Profile

| | |
|---|---|
| Country / code | Moldova (`md`) |
| Languages | English table titles and labels (a few titles are Romanian, e.g. `Institutii de educatie timpurie…`); Romanian questions are matched through a term list |
| APIs | NBS statbank PxWeb API (`statbank.statistica.md/PxWeb/api/v1/en`), 6 databases (`10` environment, `20` population, `30` social, `40` economic, `50` gender, `60` regional) |
| Access | Keyless, read-only; strict rate limit (HTTP 429), so calls can be slow |
| Licence | CC BY 4.0: name "National Bureau of Statistics of the Republic of Moldova" and link the source |
| Data types | Statistics tables (years, quarters, months) by sex, age, urban/rural, district (raion); about 870 current tables, ~700 discontinued ones hidden by default |
| Geographic detail | Whole country, urban/rural, statistical regions, districts (raioane), Chisinau and Balti municipalities, some communes |
| Tools | `stats_search`, `stats_describe`, `stats_codes`, `stats_data` |
| Use instead | Eurostat for comparisons with other countries (Moldova is not in most EU tables). Romania's own office is a separate source |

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

1. `find_data("unemployment rate Moldova")`, or `stats_search("md", query)`: English or Romanian words; every word must match.
   Leave places and years out of the query.
2. `stats_describe("md", dataset_id)`: variables, which are required, period range. Many table codes exist in two folders: then use
   the full path (`20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px`); the error names the choices.
3. `stats_codes("md", dataset_id, dimension, query)`: look up a code by label, e.g. a district.
4. `stats_data("md", dataset_id, filters={dimension: [codes or labels]}, last_n=N)`; `'*'` selects all values of a variable.

```
stats_codes("md", "20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px", "Raioane", "chisinau")  -> 01 Mun.Chisinau
stats_data("md", "20 Populatia si procesele demografice/POP010/POPro/POP010400rclreg.px",
            {"Raioane": ["01"], "Grupe de varsta": ["0"], "Ani": ["2026"], "Medii": ["0"], "Sexe": ["0"]})   -> 714488
stats_data("md", "SAL010100", {"Indicatori": ["0"]}, last_n=1)     -> average gross monthly earnings 2025: 15594.5 (lei)
stats_data("md", "PRE012100", {"Luni": ["*"], "Ani": ["2026"], "Grupe majore": ["Total"]})   -> CPI Dec previous year = 100, by month
```

## Codes

| | Pattern | Examples (verified) |
|---|---|---|
| Table id | `<db>/<folder>/…/<table>.px`; the last part alone works when unique | `POP010100rcl` population by sex, area; `POP030100` births; `POP040100` deaths; `MUN160100` unemployment rate; `SAL010100` earnings; `PRE012100` CPI monthly; `CNT210066` GDP; `EXT014000` trade |
| Variable codes | Romanian: `Ani` years, `Sexe` sex, `Medii` area, `Luni` months, `Trimestre` quarters, `Raioane` districts, `Indicatori` indicator | |
| Area (`Medii`) | `0` whole country, `1` urban, `2` rural | |
| Sex (`Sexe`) | `0` total/both, `1` male (in earnings tables `1` = women!), `2` female | check with `stats_codes` |
| District (`Raioane`) | `0` whole country, `01` Mun.Chisinau, `MD011` Nord… | |
| Period | `2026` year, quarters `Quarter I`…, months `January`… | table titles end with their range |

## Pitfalls

- **Rate limit:** the server answers HTTP 429 after a few quick requests; the tool waits and retries, so a first call can take a minute.
  The first catalogue load walks ~450 folders and can take several minutes.
- **Codes differ between tables:** sex `1` is men in population tables but women in `SAL010100`. Always look codes up.
- **Current-year tables are split:** `MUN160100` holds only the running year (2026), `MUN160100_2025` 2019-2025. A `..` cell
  (e.g. the annual average before the year ends) is omitted and counted; pick quarters (`Trimestre: ["*"]`).
- **Required choices:** many tables need an indicator, month or quarter chosen (`Choose values for: Luni…`); use `'*'` or a code.
- **Population:** `Usually resident population` (2014 onwards, 1 January) is the current series; the older `Resident population`
  1970-2019 is a discontinued series.
- **Duplicates:** the `60 regional` database repeats tables of the other databases and is hidden; some tables sit in both
  `30` and `50` (gender) folders.
- **Discontinued series** (folders `Serii intrerupte`, `POPst`…) are hidden; `include_discontinued=true` shows them.
- **Remittances, house prices and HICP** were not found as tables: say you cannot find them.
