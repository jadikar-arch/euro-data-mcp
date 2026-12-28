---
name: overview
description: Start here for official European open data - which countries and sources the europa server covers, how to pick one, and the workflow every data question follows (find_data, country guide, tools, citation block). Read first, then the guide of the country you use.
---

# Overview: how to answer a data question

## Covered

| Code | Country | Sources | Languages | Guide |
|---|---|---|---|---|
| `eu` | European Union | Eurostat (all EU/EEA countries), Commission DGs, agri-food prices, European Parliament, data.europa.eu | English | `skill://eu/SKILL.md` |
| `de` | Germany | Destatis tables, GovData catalogue | German | `skill://de/SKILL.md` |
| `nl` | Netherlands | CBS tables | Dutch | `skill://nl/SKILL.md` |
| `se` | Sweden | SCB (Statistics Sweden) tables | English titles, Swedish place names | `skill://se/SKILL.md` |
| `fi` | Finland | StatFin (Statistics Finland) tables | English titles | `skill://fi/SKILL.md` |
| `ee` | Estonia | Statistics Estonia tables | English titles | `skill://ee/SKILL.md` |
| `lv` | Latvia | CSB (Central Statistical Bureau) tables | English titles | `skill://lv/SKILL.md` |
| `no` | Norway | SSB (Statistics Norway) tables | English titles, Norwegian place names | `skill://no/SKILL.md` |
| `si` | Slovenia | SiStat (Statistical Office of the Republic of Slovenia) tables | English titles, Slovenian variable codes | `skill://si/SKILL.md` |
| `ch` | Switzerland | BFS (Swiss Federal Statistical Office) STAT-TAB cubes | German titles and labels | `skill://ch/SKILL.md` |
| `is` | Iceland | Hagstofa (Statistics Iceland) tables | English titles, Icelandic variable codes | `skill://is/SKILL.md` |
| `hr` | Croatia | DZS (Croatian Bureau of Statistics) tables | English titles, Croatian variable codes | `skill://hr/SKILL.md` |
| `cy` | Cyprus | CYSTAT (Statistical Service of Cyprus) tables | English titles | `skill://cy/SKILL.md` |
| `mk` | North Macedonia | MakStat (State Statistical Office) tables | English titles | `skill://mk/SKILL.md` |
| `md` | Moldova | NBS (National Bureau of Statistics) tables | English titles, Romanian variable codes | `skill://md/SKILL.md` |
| `xk` | Kosovo | ASK (Kosovo Agency of Statistics) tables | English titles, Albanian variable codes | `skill://xk/SKILL.md` |

`country_guide()` (no argument) returns this list live. Every other EU/EEA country has harmonised
Eurostat data (filter `geo=<code>`) and its national portals' datasets through
`dataeu_search(query, country="<iso2>")`.

The same guides are available two ways: as resources `skill://<code>/SKILL.md`, and through the
tool `country_guide("<code>")` for clients that cannot read resources.

## Workflow

1. **Pick the country.** Named in the question: use its guide. Not named and several countries
   match: offer the user the countries (or an EU-wide comparison) and ask. Comparing countries:
   Eurostat. One country with regional detail or national definitions: its national source.
2. `find_data(topic)`: ranked datasets across all sources with the exact next call. Put only the
   topic in the query (any language); places and years are filters applied later. The user confirms the
   dataset (card, pop-up or chat via `ask_user`); pass `confirmation=<token>` to the data call.
3. Read the country guide once before its first tool call: languages, codes, pitfalls.
4. Describe and look up codes if needed, then run the confirmed call (`stats_data` with `country`, filters and periods as confirmed, plus its `confirmation`). Pass the same `confirmation` on every later call on that dataset (other years, filters, measures, paging); another dataset needs a new confirmation.
5. **Check before answering.** Dataset title and the `fixed:` line (unit, period, region, sex,
   age) must match the question; if not, try the next candidate or say what the data covers.
6. **Cite.** Pass on the citation block unchanged, with the dataset id.
7. **How this was done.** Close with the method summary (see the rules below).

## Answering rules (official use)

These answers are used by government staff. A wrong or invented number is worse than no number.

- **Source every answer.** End with the citation block the tool returned (link, licence, how the dataset was chosen) and show the citation block unchanged, with the table id. No citation block, no figure.
- **Only fetched data.** Every number comes from a tool result in this conversation. Never estimate, round up, extrapolate, fill a gap or recall a figure from memory.
- **No mixing.** Do not combine these results with internet search results or other knowledge. If the user wants other sources, say they are outside this tool.
- **Ask when unclear.** If the country, period, region, unit, definition or breakdown is ambiguous, ask short questions before fetching. If several tables fit, let the user choose (find_data, ask_user, the confirmation card); never pick for them.
- **Plot inline.** For a series over time or a comparison of three or more values, draw a chart in the reply (use your client's chart tool if it has one, otherwise a table), from the fetched numbers only, labelled with unit, period and source.
- **How this was done.** End every answer that uses data with a short "How this was done" section: the datasets (their citation blocks), the years and filters fetched (the citation's query: line), each join (on which keys; rows that matched and did not), conversions, every calculation with its formula, rows left out and why, and caveats (differing definitions, provisional values, breaks in series, different geo levels, frequencies or price bases).
- **Say what you could not do.** Nothing found: say "I cannot find data for this." Only part found (another period, region or definition): say exactly what the data covers. Not sure of the answer: say "I don't know." Never fill a gap with a guess.

## Join checklist (before combining datasets)

Every `stats_data` table has a `keys:` line: one row per key, join on those. Before combining two datasets check:

1. They have the same definition, unit, scale, price basis, frequency and geo level, or you say how you aligned them (e.g. annual average of monthly, EUR per capita).
2. Aggregates (EU27, totals, "all ages") are out of rankings and shares.
3. Report the keys that did not match, and the rows left out.

If a check fails and cannot be aligned, say so and do not combine.
