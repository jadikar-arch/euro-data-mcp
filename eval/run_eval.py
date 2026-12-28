"""Score find_data against eval/find_data_cases.json using the packaged map snapshot.

    uv run python eval/run_eval.py          # packaged snapshot only (no network), print misses and hit@1/hit@3
    uv run python eval/run_eval.py --fresh  # live rebuild of the map first (not reproducible)
    uv run python eval/run_eval.py --set holdout  # questions never used for tuning (the honest score)

    uv run python eval/run_eval.py --set ask      # asks / does not ask: must be 100%

    uv run python eval/run_eval.py --set report [--show-fails]          # tester's 0.7.0 failures, dev split
    uv run python eval/run_eval.py --set report-holdout                 # same file, holdout split: partly independent (same templates as dev); never tune on it
    uv run python eval/run_eval.py --set readme                         # every README example
    uv run python eval/run_eval.py --set fresh                          # written without seeing the tool's vocabulary: the honest score; never tune on it
    (these call find_data(query, pick=False[, country=cc]) through fastmcp and score the top 3 rows)

Quote the hit@3 line when you describe search quality, and rerun it after every ranking change.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from europa_mcp import server

SETS = {"dev": "find_data_cases.json", "holdout": "find_data_holdout.json", "ask": "ask_cases.json"}
# sets scored through the find_data tool: name -> (file, split)
TOOL_SETS = {
    "report": ("questions/report_2026-12-28.json", "dev"),
    "report-holdout": ("questions/report_2026-12-28.json", "holdout"),
    "readme": ("questions/readme_examples.json", None),
    "fresh": ("questions/fresh_holdout.json", None),
}


def ask_accuracy(cases: list[dict]) -> int:
    """find_data asks exactly when it should, and offers exactly the countries listed."""
    right = 0
    for c in cases:
        rows = server.ranked_matches(c["query"], None, 4, 10)
        block = server.ask_first(c["query"], None, rows)
        offered = [g for g in c.get("countries", []) if block and g in block[0]]
        ok = bool(block) == c["ask"] and (not c["ask"] or offered == c["countries"])
        right += ok
        if not ok:
            print(f"WRONG {c['query']!r}: asked={bool(block)}, want ask={c['ask']} {c.get('countries', '')}")
    print(f"\nask accuracy {right}/{len(cases)}")
    return 0 if right == len(cases) else 1


def parse_rows(text: str) -> list[tuple[str, str]]:
    """(source, title) of the ranked rows in find_data's output: rank|match|source|id|title|..."""
    rows = []
    for line in text.splitlines():
        f = line.split("|")
        if len(f) >= 5 and f[0].isdigit():
            rows.append((f[2], f[4]))
    return rows


def case_passes(rows: list[tuple[str, str]], c: dict) -> bool:
    rx = re.compile(c["expected_title_regex"], re.I)
    return any(src == c["expected_source"] and rx.search(title) for src, title in rows[:3])


async def tool_eval(which: str, show_fails: bool) -> int:
    from fastmcp import Client

    name, split = TOOL_SETS[which]
    cases = json.loads(Path(__file__).with_name("questions").joinpath(Path(name).name).read_text("utf-8"))["cases"]
    cases = [c for c in cases if split is None or c.get("split") == split]
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    fails = []
    async with Client(server.mcp) as client:
        for c in cases:
            args = {"query": c["query"], "pick": False}
            if c.get("country") and c.get("suite", "").endswith("+country"):
                args["country"] = c["country"]
            res = await client.call_tool("find_data", args)
            rows = parse_rows(res.content[0].text)
            ok = case_passes(rows, c)
            suite = c.get("suite", "readme")
            per[suite][0] += ok
            per[suite][1] += 1
            if not ok:
                fails.append((c, rows[:3]))
    for suite, (k, n) in per.items():
        print(f"{suite:20} {k}/{n}")
    tk, tn = sum(v[0] for v in per.values()), sum(v[1] for v in per.values())
    print(f"TOTAL {which}: {tk}/{tn} ({tk / tn:.0%})")
    if show_fails:
        for c, rows in fails:
            top = " | ".join(f"{s}: {t[:60]}" for s, t in rows) or "(empty)"
            print(f"FAIL [{c.get('suite', 'readme')}] {c['query']!r} want {c['expected_source']} -> {top}")
    return 0


async def main(fresh: bool, min_hit3: float, which: str, show_fails: bool = False) -> int:
    if not fresh:
        server.ensure_map_task = lambda: None  # the server's background refresh would hit the live APIs
    smap = server.get_map()  # fresh temp cache: seeded from the packaged snapshot only, no network
    if fresh:
        await smap.build()
    if which in TOOL_SETS:
        return await tool_eval(which, show_fails)
    cases = json.loads(Path(__file__).with_name(SETS[which]).read_text("utf-8"))["cases"]
    if which == "ask":
        return ask_accuracy(cases)
    hit1 = hit3 = 0
    for c in cases:
        ids = [r["id"] for r in server.ranked_matches(c["q"], None, 4, 10)[:3]]  # what find_data shows first
        ok = {i.lower() for i in c["ok"]}
        rank = next((n for n, i in enumerate(ids, 1) if i.lower() in ok), None)
        hit1 += rank == 1
        hit3 += rank is not None
        if rank is None:
            print(f"MISS  {c['q']!r}: got {ids}, want one of {c['ok']}")
    n = len(cases)
    print(f"\nhit@1 {hit1}/{n} ({hit1 / n:.0%})   hit@3 {hit3}/{n} ({hit3 / n:.0%})")
    if hit3 / n < min_hit3:
        print(f"FAIL: hit@3 below the required {min_hit3:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    # Deterministic: a throw-away cache dir, so the map is exactly the packaged snapshot (never a local
    # cache, never a live refresh). --fresh opts into a live rebuild.
    if "--fresh" not in sys.argv:
        os.environ["EUROPA_CACHE_DIR"] = tempfile.mkdtemp(prefix="europa-eval-")
    p = argparse.ArgumentParser()
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--set", choices=[*SETS, *TOOL_SETS], default="dev", help="dev: tuned on; holdout: never tuned on")
    p.add_argument("--min-hit3", type=float, default=0.0, help="exit 1 if hit@3 is below this share (0-1)")
    p.add_argument("--show-fails", action="store_true", help="list failing questions (report/readme sets)")
    a = p.parse_args()
    sys.exit(asyncio.run(main(a.fresh, a.min_hit3, a.set, a.show_fails)))
