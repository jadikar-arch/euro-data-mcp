# Moldova: NBS (statbank.statistica.md) probe notes

- API: PxWeb v1 `https://statbank.statistica.md/PxWeb/api/v1/en/`. Root lists 6 databases with `dbid` (Romanian names without diacritics: `10 Mediul inconjurator`, `20 Populatia si procesele demografice`, `30 Statistica sociala`, `40 Statistica economica`, `50 Statistica gender`, `60 Statistica regionala`) plus an empty `ssd`. Same list under `/ro/`.
- No one-request listing (`?query=*&filter=*` returns the root again), so `listing=False`: the folder walk handles the `dbid` root. Full walk: 1,743 tables (~450 folder requests, 7.4 min at 0.3 s with 429 retries, none lost); 696 are discontinued, 870 current after hiding db 60.
- Titles under `/en/` are English (folder names too); a few are Romanian (`Institutii de educatie timpurie…`). Variable codes are Romanian (`Ani`, `Sexe`, `Medii`, `Luni`).
- Table id: `<db>/<folder>/…/<table>.px` (3-8 segments, spaces in db and folders). Page: `https://statbank.statistica.md/PxWeb/pxweb/en/<db>/<db>__<folder>__<sub>/<table>.px` (200; an unknown table gives 500). The lower-case `/pxweb/` path 404s.
- Database 60 repeats 296 of its 298 tables from 20/30/40 under the same file name: hidden (except 2). 30 and 50 also overlap partly; short ids are then ambiguous and the full path is needed.
- Discontinued: folders `Serii intrerupte`/`serii intrerupte`, `*intr` (`CULintr`, `SANintr`), `POPst`, plus `60…/17 ICF/ICF020`, `60…/08 SAN/SAN`.
- Rate limit: 429 with `Retry-After: 10` after 6-10 requests in a burst; still occasional 429s at one request per 2.5 s. Set `min_interval=1.0`, `per_minute=30`.
- Licence (https://statistica.gov.md/en/terms-of-use-of-data-national-bureau-of-statistics-139_4417.html): "…will be made under the license Creative Commons Attribution 4.0 International License… you must clearly indicate the source of information and the link to the material".
- Symbols: only `..` seen in live data (empty cell, e.g. annual average of the running year); no office definition found.
- Verified: usually resident population 1 Jan 2026 = 2,365,645 (`POP010100rcl`); Mun. Chisinau 714,488 (`POP010400rclreg`); live births 2025 = 22,108; average gross monthly earnings 2025 = 15,594.5 lei; unemployment 2026 Q1/Q2/Q3 = 10.6/7.4/7.5 %.
- Romania will be added with its own (non-PxWeb) source; both use Romanian synonyms (overlapping words are harmless but show in both).
