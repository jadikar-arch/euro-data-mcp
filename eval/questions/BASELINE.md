# Eval baseline BEFORE the 0.7.1 find_data fixes

Date 2026-12-28, commit c0dd4b7 (0.7.0 + 1), packaged index. Run: `uv run python eval/run_eval.py --set <name>`.

| Set | Result |
|---|---|
| dev (hit@3, existing) | 280/285 (98%), hit@1 229/285 (80%) |
| holdout (hit@3, existing) | 32/45 (71%), hit@1 20/45 (44%) |
| ask | 8/8 |
| report (dev split of tester failures) | 0/231: native 0/58, english 0/44, eurostat-only 0/36, kw-native 0/47, kw-native+country 0/25, en+country 0/21 |
| report-holdout (partly independent: same templates as dev; never tune on it) | 0/90: native 0/25, english 0/11, eurostat-only 0/17, kw-native 0/22, kw-native+country 0/10, en+country 0/5 |
| readme | 44/50 (88%) |

The report file holds only the questions that FAILED at 0.7.0, so 0 passes is true by construction; it measures
how many get fixed, not overall quality. Regressions on the questions the tester passed are not covered by it: watch
dev/holdout/readme for those. Failures of `eurostat_instead` in suites without `+country` (native, english,
eurostat-only, kw-native) are by design (EU comparison first); read those suites' numbers with that in mind.

README failures (6): Hversu margir búa í Reykjavík?, Kolika je stopa nezaposlenosti?, просечна плата,
Câți locuitori are Chișinăul?, Norma e papunësisë, How many people live in Amsterdam?.

## Tester's whole-run table (845 questions, 0.7.0)

| Suite | Passed | Failures |
|---|---|---|
| native | 67/150 (45%) | {'wrong': 38, 'empty': 41, 'eurostat_instead': 4} |
| english | 95/150 (63%) | {'wrong': 31, 'eurostat_instead': 24} |
| eurostat-only | 42/95 (44%) | {'wrong': 42, 'empty': 11} |
| kw-native | 81/150 (54%) | {'eurostat_instead': 35, 'empty': 25, 'wrong': 9} |
| kw-native+country | 115/150 (77%) | {'eurostat_instead': 5, 'empty': 25, 'wrong': 5} |
| en+country | 124/150 (83%) | {'wrong': 6, 'eurostat_instead': 20} |

## AFTER the 0.7.1 find_data fixes (packaged snapshot, deterministic; branch fix/0.7.1-find-data)

| Set | Before | After |
|---|---|---|
| dev (hit@3) | 280/285 | 280/285 (hit@1 228) |
| holdout (hit@3) | 32/45 | 32/45 (hit@1 20) |
| ask | 8/8 | 8/8 |
| report (dev split) | 0/231 | 123/231: native 40/58, english 27/44, eurostat-only 4/36, kw-native 15/47, kw-native+country 21/25, en+country 16/21 |
| report-holdout (partly independent: same templates as dev) | 0/90 | 31/90: native 15/25, english 5/11, eurostat-only 3/17, kw-native 3/22, kw-native+country 4/10, en+country 1/5 |
| readme | 44/50 | 50/50 |

Left as failures on purpose or for lack of data: Polish, Czech, Slovak, Hungarian, Lithuanian, Bulgarian and
Portuguese questions (no office connected; README says so); `eurostat_instead` in suites without `country=` (EU
comparison first by design); BFS has no GDP, unemployment, house-price or exports table, MakStat/ASK have no
life-expectancy or house-price table in the map; French, Italian and Spanish sentence questions for Eurostat-only
countries (no stop/question words for them yet).

Note: report-holdout shares its question templates with the dev split, and some local phrases added later (e.g. the
"how many people live" wordings) match its inflected forms. Treat it as partly independent, not as a fresh holdout.
After the review fixes (second pass included): report 155/231, report-holdout 41/90, dev 280 (hit@1 230), holdout 33, readme 50/50.

## After (fix/0.7.1-find-data)

Final numbers after the review fixes (packaged snapshot, deterministic).

| Set | Before | After |
|---|---|---|
| dev (hit@3) | 280/285 | 280/285 (hit@1 229 -> 230) |
| holdout (hit@3) | 32/45 | 33/45 |
| ask | 8/8 | 8/8 |
| readme | 44/50 | 50/50 |
| report (dev split) | 0/231 | 155/231: native 41/58, english 27/44, eurostat-only 36/36, kw-native 14/47, kw-native+country 21/25, en+country 16/21 |
| report-holdout (partly independent) | 0/90 | 41/90: native 13/25, english 5/11, eurostat-only 13/17, kw-native 4/22, kw-native+country 4/10, en+country 2/5 |
| fresh (independent, never tuned on) | 40/120 (33%) at 0.7.0 | 56/120 (47%): native 12 -> 19/35, native+country 8 -> 7/20, english 7 -> 8/18, en+country 7 -> 8/17, eurostat-only 6 -> 14/30 |

**fresh is the honest number.** The report sets share templates with what was tuned on, so their scores overstate
quality. On fresh, 47% still fails more than half. What still fails: single local keywords without a country often
rank Eurostat first, by design; some offices have no matching table; native+country is slightly down (8 -> 7).
