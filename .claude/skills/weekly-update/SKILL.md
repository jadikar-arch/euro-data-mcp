---
name: weekly-update
description: Use when running the weekly (or scheduled) maintenance of the europa-mcp server - testing every tool and country against the live APIs, refreshing dependencies and the find_data map snapshot, fixing breakage from upstream API changes, and opening a pull request with a report for the maintainer to release. Also use when asked for a "weekly update", "weekly test", "maintenance run" or "is europa-mcp still working".
---

# Weekly test and update

One run ends with **one pull request** that is ready to release: everything tested, safe updates
made, breakage fixed or explained, and a report. The maintainer reviews, merges and publishes.
You never bump the version, tag, build, publish to PyPI or deploy to Cloudflare.

Assume a fresh clone (cloud): no `.venv`, no `.env`, no tokens. Budget about 60 minutes; the
snapshot build alone takes ~12. Everything that calls the APIs runs one step at a time, never
two at once (GovData answers 429 to concurrent load).

**Time box:** at 75 minutes, stop fixing. Commit what is green, put everything open under
"Needs the maintainer", and go to step 5. A late PR with a report beats no PR.

## 0. Start

```bash
git fetch origin && git switch -c weekly/$(date +%F) origin/main
uv sync --locked          # creates .venv; smoke.py needs .venv/bin/europa-mcp
```

- If an open PR from an earlier `weekly/*` branch exists
  (`gh pr list --state open --json headRefName,url --jq '.[]|select(.headRefName|startswith("weekly/"))'`),
  read its report first. Repeat failures go in the new report as **"still failing since <date>"**.
  Never close or merge it.
- If `uv sync --locked` fails, the lock is stale: note it, run `uv sync`, and continue.

## 1. Baseline on unchanged main (before touching anything)

```bash
uv run prek run --all-files --show-diff-on-failure     # ruff, file hooks, offline tests
uv run pytest -q                                       # offline, mocked: must be green
```

An offline failure on unchanged main is a real bug: fix it first (step 4).

## 2. Live tests: every tool, every country

Run these one after another, nothing in the background. Logs go to `/tmp/weekly/` (`mkdir -p /tmp/weekly` first); shell variables do not survive between calls.

```bash
.venv/bin/python .claude/skills/test-tools/scripts/smoke.py 2>&1 | tee /tmp/weekly/smoke.log   # every tool
uv run pytest -q -m live -rs 2>&1 | tee /tmp/weekly/live.log                                    # list skips (-rs)
uv run python eval/run_eval.py --min-hit3 0.95                 # find_data, tuning set
uv run python eval/run_eval.py --set holdout --min-hit3 0.60   # holdout, never tuned on
```

Countries come from `src/europa_mcp/countries/` (today: eu, de, nl, se, fi, ee, lv, no, si, ch, is, hr, cy, mk, md, xk).
Report each one separately. For a country that fails, also run the `test-country` skill steps
for it (`smoke.py --country <cc>`).

**A SKIP is not a PASS.** smoke.py marks a timeout or 5xx as `SKIP ... upstream down`; list each one.

## 3. Updates

**Dependencies** (always try them):

```bash
uv lock --upgrade 2>&1 | tee /tmp/weekly/lock.log      # stays inside pyproject pins (fastmcp<5 is deliberate)
uv sync && uv run pytest -q && .venv/bin/python .claude/skills/test-tools/scripts/smoke.py
```

- All green: commit `uv.lock` on its own (`chore(deps): weekly lock refresh`) and list the
  notable bumps (fastmcp, mcp, httpx) in the report.
- Something breaks: find the culprit by upgrading only the notable packages one at a time
  from main's lock (`git checkout uv.lock && uv lock --upgrade-package <name>`, then test).
  Then upgrade every package except the culprit (`uv lock --upgrade --upgrade-package 'x==old'`
  does **not** hold it back; this does):

  ```bash
  git checkout uv.lock
  uv lock $(grep -A1 '^\[\[package\]\]' uv.lock | grep '^name' | cut -d'"' -f2 \
            | grep -vx -e <culprit> -e europa-mcp | sed 's/^/-P /')
  ```

  Test again, commit, and report
  the held-back package with the failing test names and a proposed fix (`file:line`).
- Never widen or narrow a pin in `pyproject.toml`. Report it as a proposal instead.

**Map snapshot** (~12 min; the source map is the `find_data` index):

```bash
uv run europa-mcp map --snapshot src/europa_mcp/data/map-snapshot.jsonl.gz 2>&1 | tee /tmp/weekly/map.log
```

Then check `/tmp/weekly/map.log`:

- A line with `failed` means that builder kept its **old** rows. Commit only if the failures are
  upstream outages already in your report, and name them.
- Compare entries per source with the committed snapshot (each line has a `source` field):

  ```bash
  count() { python3 -c "import sys,json,collections;print(sorted(collections.Counter(json.loads(l).get('source') for l in sys.stdin).items(), key=str))"; }
  git show origin/main:src/europa_mcp/data/map-snapshot.jsonl.gz | gunzip | count
  gunzip -c src/europa_mcp/data/map-snapshot.jsonl.gz | count
  ```

  If the total or any one source dropped more than 10%, don't commit:
  `git checkout src/europa_mcp/data/map-snapshot.jsonl.gz`. Report which source lost rows, so
  the maintainer can tell an upstream catalogue cut from a builder bug.
- Otherwise commit it: `chore(map): refresh find_data snapshot (<n> entries)`.

**Consistency checks** (report and fix):

- `version` in `pyproject.toml` == both versions in `server.json`. Fix `server.json` to match
  pyproject. That repairs a missed sync; it is not a bump. Never change pyproject's version.
- Every country folder appears in README, DEVELOPMENT.md and `src/europa_mcp/skills/overview/SKILL.md`.

## 4. Triage each failure

Re-run only the failing case once, then check the host with a plain `curl -s -o /dev/null -w "%{http_code}" -m 20 <base url>`.

| Class | Signs | Action |
|---|---|---|
| **Upstream** | 5xx, 429, timeout, DNS, still failing on retry; curl also fails, or every tool of one source fails | No code change. Report the host, error and time. |
| **Stale expectation** | API healthy, but the data moved: dataset id deleted or renamed, new period, value out of range, ranking shift | Prove it against the live API, e.g. `package_show` returning "not found". Point the test at a current equivalent and check that it passes through the real server. Commit as `test(<cc>): ...` with the evidence in the message. |
| **Code bug** | API healthy and the data valid, but we parse, filter, cite or rank it wrong (payload schema change, exception in `countries/<cc>/`, `pxweb.py`, `sourcemap.py`) | Small fix at the root cause plus an offline respx regression test. Re-run steps 1 and 2 for that tool. Commit as `fix(<cc>): ...`. |
| **Eval drop** | Below the gate (tuning 0.95, holdout 0.60) = **blocker**. Above the gate but below the last CHANGELOG numbers = **regression** | Fix the synonyms or `hints.json` only if an upstream catalogue change caused it. Otherwise report it with the newly missed questions. |

Report instead of fixing when a fix takes more than 15 minutes, changes a tool's behaviour for
users, or needs a judgement call. A short "proposed fix" with the file and line is enough.

**Never, to get green:** delete a test, `skip`/`xfail` it, loosen an assertion beyond what the
live data proves, lower `--min-hit3`, or edit `eval/find_data_holdout.json`. Never touch `.env`
or print a secret.

## 5. Finish

1. Run the full gate again: `uv run prek run --all-files && uv run pytest -q`. It must pass.
2. Add your changes to CHANGELOG.md under `## Unreleased` at the top (create it if missing;
   append if it exists). Write them as user-facing changes, not test-only noise.
3. Commit one topic per commit (deps, map, each fix, each test update). End each message with the
   Co-Authored-By line from the session's attribution instructions.
4. `git push -u origin weekly/<date>`, then
   `gh pr create --base main --title "Weekly update <date>: <n> fixes, <m> upstream issues"` with
   the report as the body.
   - If `gh` is missing or not logged in (`gh auth status` fails), push and put the report in the last commit message plus `WEEKLY_REPORT.md` on the branch only.
   - If pushing fails, stop and print the report. Never force-push and never push to main.
   - Always open the PR, even when all is green. The refreshed lock or snapshot is the change.

## Report (the PR body, in this order)

```markdown
**Verdict:** ready to release | release after review (regressions or held-back packages) | not ready (any blocker: red offline tests, eval below the gate, a tool broken for users) — <one line why>

| Country / source | Tools tested | Pass | Fail | Skip (upstream) | Notes |
|---|---|---|---|---|---|
| eu – Eurostat, agri, EP, data.europa.eu | ... |
| de – GovData, Destatis | ... |
(one row per country in src/europa_mcp/countries/)

find_data eval: tuning hit@3 x/y (last release: ...), holdout x/y (...)

### Fixed in this PR
- <class>: <symptom> → <fix> (`file:line`), evidence: <trimmed response>

### Updated
- Dependencies: <notable bumps> | held back: <pkg> (<why>)
- Map snapshot: <old> → <new> entries; builders that failed: <none|list>

### Needs the maintainer
- Upstream down: <host> <error> <UTC time> (still failing since <date>, if repeated)
- Proposed fixes not applied: <what, where, why not applied>
- Live tests skipped: <list>

Release: no version bump made. To release: bump pyproject + server.json, move "Unreleased" in CHANGELOG under the new version, `uv build && uv publish`.
```

End the PR body with the PR attribution line from the session's attribution instructions.

## Common mistakes

| Mistake | Instead |
|---|---|
| Counting a SKIP or a 429 as a pass | List it under upstream with the time |
| "Fixing" an outage with longer timeouts or retries | Upstream class: report it, no code |
| Upgrading everything and committing despite red tests | Hold back the breaking package |
| Committing a snapshot built while a source was down | Check `failed` lines and the entry count |
| Bumping the version "to be helpful" | Never: the maintainer releases |
| One giant commit | One topic per commit so the maintainer can revert one |
