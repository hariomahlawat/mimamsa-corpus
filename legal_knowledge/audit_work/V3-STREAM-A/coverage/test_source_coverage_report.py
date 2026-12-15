"""Tests for the corpus source-coverage interface (synthetic demo set only; no golden or holdout content)."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import source_coverage_report as scr  # noqa: E402

DEMO = HERE / "SYNTHETIC_INTERFACE_DEMO.citations.json"


@pytest.fixture(scope="module")
def corpus():
    return scr.Corpus(REPO, None)


def test_demo_statuses(corpus):
    r = scr.report(DEMO, corpus)
    st = {x["question_id"]: x["status"] for x in r["rows"]}
    assert st == {"DEMO-01": "PRESENT_SERVED", "DEMO-02": "PRESENT_SERVED", "DEMO-03": "NOT_FOUND",
                  "DEMO-04": "INSUFFICIENT_IDENTIFIER", "DEMO-05": "PRESENT_NOT_SEARCHABLE"}
    assert next(x for x in r["rows"] if x["question_id"] == "DEMO-01")["section_level"] == "INSTRUMENT_ONLY"
    assert r["purpose"] == "CORPUS_COVERAGE" and "reasoning" in r["note"]


@pytest.mark.parametrize("name", ["golden_holdout.json", "blind-set.json", "sealed.json", "protected_items.json"])
def test_protected_paths_are_refused_before_reading(corpus, tmp_path, name):
    p = tmp_path / name
    shutil.copy(DEMO, p)
    with pytest.raises(scr.Refused):
        scr.report(p, corpus)


@pytest.mark.parametrize("change", [{"protected": True}, {"purpose": "REASONING_EVALUATION"}, {"schema": "other/1"}])
def test_non_coverage_or_protected_sets_are_refused(corpus, tmp_path, change):
    s = json.loads(DEMO.read_text(encoding="utf-8"))
    s.update(change)
    p = tmp_path / "set.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    with pytest.raises(scr.Refused):
        scr.report(p, corpus)


def test_ambiguity_is_reported_not_guessed(corpus, tmp_path):
    s = json.loads(DEMO.read_text(encoding="utf-8"))
    s["items"] = [{"question_id": "AMB", "citations": [{"citation_type": "act", "raw": "an Act of 1950", "instrument": "1950"}]}]
    p = tmp_path / "set.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    r = scr.report(p, corpus)
    assert r["rows"][0]["status"] == "AMBIGUOUS" and r["rows"][0]["matched_by"] == "instrument_tokens"
    assert r["per_question"]["AMB"] == "NEEDS_REVIEW"
