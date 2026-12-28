# Eval baseline BEFORE the 0.7.1 find_data fixes

Date 2026-12-28, commit c0dd4b7 (0.7.0 + 1), packaged index. Run: `uv run python eval/run_eval.py --set <name>`.

| Set | Result |
|---|---|
| dev (hit@3, existing) | 280/285 (98%), hit@1 229/285 (80%) |
| holdout (hit@3, existing) | 32/45 (71%), hit@1 20/45 (44%) |
| ask | 8/8 |
| report (dev split of tester failures) | 0/231: native 0/58, english 0/44, eurostat-only 0/36, kw-native 0/47, kw-native+country 0/25, en+country 0/21 |
| report-holdout (never tune on it) | 0/90: native 0/25, english 0/11, eurostat-only 0/17, kw-native 0/22, kw-native+country 0/10, en+country 0/5 |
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
