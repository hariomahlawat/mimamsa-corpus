"""Codex PR 150 P2: a page restriction stays pinned to the copy that was inspected and is never transferred to a
replacement copy held by a later generation (tools/quotation/build_dev_policy.py)."""
import json
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools/quotation/build_dev_policy.py"
OLD, NEW = "a" * 64, "b" * 64


def _tree(tmp: Path, sha: str) -> Path:
    t = tmp / "S4/tree"; (t / "data").mkdir(parents=True)
    doc = {"doc_id": "aft-x-1", "doc_type": "order", "source_copy": {"sha256": sha, "completeness": "NOT_CHECKED"},
           "status_axes": {"source_integrity": {"value": "BYTE_VERIFIED"}},
           "restriction": {"access_marking": None, "eligibility": "ELIGIBLE_ALL_USERS"}}
    (t / "data/documents.jsonl").write_text(json.dumps(doc) + "\n", encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "aft-x-1", "quoting_permitted": True}) + "\n", encoding="utf8")
    return t


def _run(tmp: Path, gen_sha: str, inspected: dict | None):
    cand = tmp / "cand.jsonl"
    cand.write_text(json.dumps({"doc_id": "aft-x-1", "page": 2, "defect": "wrong or missing numbers: 3",
                                "evidence": "page compared with image"}) + "\n", encoding="utf8")
    args = [sys.executable, str(TOOL), str(_tree(tmp, gen_sha)), str(cand), str(tmp / "out.json")]
    if inspected is not None:
        (tmp / "ins.json").write_text(json.dumps({"copies": inspected}), encoding="utf8")
        args += ["--inspected", str(tmp / "ins.json")]
    p = subprocess.run(args, capture_output=True, text=True, check=True)
    return json.loads((tmp / "out.json").read_text(encoding="utf8"))["page_restrictions"], p.stdout


def test_restriction_is_pinned_to_the_inspected_copy(tmp_path):
    pages, _ = _run(tmp_path, OLD, {"aft-x-1": {"sha256": OLD}})
    assert [(p["sha256"], p["page"]) for p in pages] == [(OLD, 2)]


def test_restriction_is_not_transferred_to_a_replacement_copy(tmp_path):
    pages, out = _run(tmp_path, NEW, {"aft-x-1": {"sha256": OLD}})
    assert pages == [] and "INSPECTED_COPY_NOT_IN_GENERATION" in out


def test_unknown_inspected_copy_is_reported_not_guessed(tmp_path):
    pages, out = _run(tmp_path, NEW, None)
    assert pages == [] and "INSPECTED_COPY_UNKNOWN" in out
