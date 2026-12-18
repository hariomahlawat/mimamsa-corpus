"""R1.1 owner direction 2026-12-18: restrict only the demonstrably defective passage wherever technically feasible
(tools/quotation/build_dev_policy.py --passages). A finding with recorded wording becomes a mimamsa-quotation-policy/2
passage pinned to the page text; one that cannot be located exactly once stays a whole-page restriction."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools/quotation/build_dev_policy.py"
HELD = "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727"   # the Army Rules copy compared with S.R.O. 484
P2 = "4. Effect of rules.\nNothing shall render invalid any change, warrant, order, proceedings or document."
P3 = "Rule 5. Charge.\nThe charge shall be read. The charge shall be read."


def _run(tmp: Path, findings: list[dict], *flags: str):
    t = tmp / "S4/tree"; (t / "data").mkdir(parents=True); (t / "text").mkdir()
    doc = {"doc_id": "rules-army-rules-1954", "doc_type": "rules",
           "source_copy": {"sha256": HELD, "completeness": "COMPLETE"},
           "status_axes": {"source_integrity": {"value": "BYTE_VERIFIED"}},
           "restriction": {"access_marking": None, "eligibility": "ELIGIBLE_ALL_USERS"}}
    (t / "data/documents.jsonl").write_text(json.dumps(doc) + "\n", encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": doc["doc_id"], "quoting_permitted": True,
                                                           "text_path": "text/rules-army-rules-1954.txt"}) + "\n", encoding="utf8")
    (t / "text/rules-army-rules-1954.txt").write_bytes(f"[[page 2]]\n{P2}\n[[page 3]]\n{P3}\n".encode("utf8"))
    (tmp / "cand.jsonl").write_text("", encoding="utf8")
    (tmp / "arq.jsonl").write_text("".join(json.dumps(dict(doc_id=doc["doc_id"], source_copy_sha256=HELD,
                                                           severity="changes_meaning_or_reference", **f)) + "\n"
                                           for f in findings), encoding="utf8")
    subprocess.run([sys.executable, str(TOOL), str(t), str(tmp / "cand.jsonl"), str(tmp / "out.json"), str(tmp / "arq.jsonl"),
                    *flags], capture_output=True, text=True, check=True)
    return json.loads((tmp / "out.json").read_text(encoding="utf8"))


# p41 (the r.23(3) caution) is always emitted; the fixture holds no page 41, so it stays whole-page and is ignored here.
R4 = {"page": 2, "provision": "r.4", "original_context": "render invalid any change warrant order proceedings"}


def test_without_the_flag_the_register_is_unchanged_format_1(tmp_path):
    reg = _run(tmp_path, [R4])
    assert reg["format"] == "mimamsa-quotation-policy/1" and "passage_restrictions" not in reg
    assert [p["page"] for p in reg["page_restrictions"] if p["page"] != 41] == [2]


def test_located_wording_is_withheld_alone_and_pinned_to_the_page_text(tmp_path):
    reg = _run(tmp_path, [R4], "--passages")
    assert reg["format"] == "mimamsa-quotation-policy/2" and [p for p in reg["page_restrictions"] if p["page"] != 41] == []
    [q] = reg["passage_restrictions"]
    assert P2[q["start"]:q["end"]] == "render invalid any change, warrant, order, proceedings"   # punctuation-tolerant match
    assert q["page_text_sha256"] == hashlib.sha256(P2.encode("utf8")).hexdigest()
    assert (q["sha256"], q["page"], q["reason"]) == (HELD, 2, "WORDING_DIFFERS_FROM_GAZETTE")


def test_ambiguous_wording_keeps_the_whole_page_restricted(tmp_path):
    reg = _run(tmp_path, [R4, {"page": 3, "provision": "r.5", "original_context": "The charge shall be read"}], "--passages")
    assert [q["page"] for q in reg["passage_restrictions"]] == [2]
    assert [p["page"] for p in reg["page_restrictions"] if p["page"] != 41] == [3]   # found twice: not located, page restricted whole
