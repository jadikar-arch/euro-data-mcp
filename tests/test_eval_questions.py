"""The tester-report and README eval files load and every case has the fields run_eval.py needs."""

import json
from pathlib import Path

import pytest

Q = Path(__file__).resolve().parents[1] / "eval" / "questions"
REQUIRED = {"query", "expected_source", "expected_title_regex", "split"}


@pytest.mark.parametrize("name", ["report_2026-12-28.json", "readme_examples.json"])
def test_cases_complete(name):
    import re

    cases = json.loads((Q / name).read_text("utf-8"))["cases"]
    assert cases
    for c in cases:
        assert REQUIRED <= c.keys(), c
        assert c["split"] in ("dev", "holdout")
        re.compile(c["expected_title_regex"])


def test_report_split_covers_every_suite():
    cases = json.loads((Q / "report_2026-12-28.json").read_text("utf-8"))["cases"]
    assert len(cases) == 321
    for suite in {c["suite"] for c in cases}:
        assert {c["split"] for c in cases if c["suite"] == suite} == {"dev", "holdout"}
    assert all(c["country"] for c in cases if c["suite"].endswith("+country"))


def test_every_readme_example_is_in_the_readme_eval_set():
    import re

    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text("utf-8")
    table = readme.split("## Ask in your language", 1)[1].split("\n---", 1)[0]
    rows = [line for line in table.split("|---|---|---|", 1)[1].splitlines() if line.startswith("|")]
    examples = {q.strip() for q in re.findall(r"\*([^*]+)\*", "\n".join(rows))}
    cases = {c["query"] for c in json.loads((Q / "readme_examples.json").read_text("utf-8"))["cases"]}
    assert examples <= cases, sorted(examples - cases)
