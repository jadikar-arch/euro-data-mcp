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
