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


def _run(tmp: Path, findings: list[dict], *flags: str, p2: str | None = None):
    t = tmp / "S4/tree"; (t / "data").mkdir(parents=True); (t / "text").mkdir()
    doc = {"doc_id": "rules-army-rules-1954", "doc_type": "rules",
           "source_copy": {"sha256": HELD, "completeness": "COMPLETE"},
           "status_axes": {"source_integrity": {"value": "BYTE_VERIFIED"}},
           "restriction": {"access_marking": None, "eligibility": "ELIGIBLE_ALL_USERS"}}
    (t / "data/documents.jsonl").write_text(json.dumps(doc) + "\n", encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": doc["doc_id"], "quoting_permitted": True,
                                                           "text_path": "text/rules-army-rules-1954.txt"}) + "\n", encoding="utf8")
    (t / "text/rules-army-rules-1954.txt").write_bytes(f"[[page 2]]\n{p2 or P2}\n[[page 3]]\n{P3}\n".encode("utf8"))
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



def _recon(tmp: Path, rows: list[dict]) -> str:
    p = tmp / "recon.jsonl"
    p.write_text("".join(json.dumps(dict(doc_id="rules-army-rules-1954", typed_source_copy_sha256=HELD,
                                         gazette_doc_id="g", gazette_pdf_page=9, **r)) + "\n" for r in rows), encoding="utf8")
    return str(p)


def test_reconciliation_withholds_only_the_overlay_rows_and_lifts_the_rest(tmp_path):
    rows = [{"typed_pdf_page": 3, "provision": "r.5", "recommended_treatment": "SOURCE_ATTRIBUTED_CORRECTION_DISPLAY",
             "astra_typed_reading": "Charge.", "astra_gazette_reading": "Charges."},
            {"typed_pdf_page": 2, "provision": "r.4", "recommended_treatment": "ANNOTATION_SHOW_GAZETTE_READING",
             "astra_typed_reading": "change"},
            {"typed_pdf_page": 2, "provision": "r.4", "recommended_treatment": "NONE", "astra_typed_reading": "order"}]
    (tmp_path / "x").mkdir()
    reg = _run(tmp_path, [R4], "--passages", "--reconciliation", _recon(tmp_path / "x", rows))
    assert [(q["page"], P3[q["start"]:q["end"]]) for q in reg["passage_restrictions"]] == [(3, "Charge.")]
    assert reg["page_restrictions"] == []   # the comparison's r.4 passage and the built-in p41 entry are lifted


def test_reconciliation_overlay_row_not_located_restricts_the_page(tmp_path):
    rows = [{"typed_pdf_page": 3, "provision": "r.5", "recommended_treatment": "SOURCE_ATTRIBUTED_CORRECTION_DISPLAY",
             "astra_typed_reading": "The charge shall be read"}]          # twice on the page
    (tmp_path / "x").mkdir()
    reg = _run(tmp_path, [], "--passages", "--reconciliation", _recon(tmp_path / "x", rows))
    assert [p["page"] for p in reg["page_restrictions"]] == [3] and reg["passage_restrictions"] == []


def test_reconciliation_row_without_a_treatment_refuses_the_build(tmp_path):
    rows = [{"typed_pdf_page": 2, "provision": "r.4", "category": "CORROBORATED", "misleading_if_quoted": True,
             "astra_typed_reading": "change"}]                                  # no recommended_treatment (older file)
    (tmp_path / "x").mkdir()
    import pytest
    with pytest.raises(subprocess.CalledProcessError) as e:
        _run(tmp_path, [], "--passages", "--reconciliation", _recon(tmp_path / "x", rows))
    assert "REFUSED" in e.value.stderr and not (tmp_path / "out.json").exists()


def test_reconciliation_overlay_row_with_several_readings_withholds_each(tmp_path):
    rows = [{"typed_pdf_page": 2, "provision": "r.4", "recommended_treatment": "SOURCE_ATTRIBUTED_CORRECTION_DISPLAY",
             "astra_typed_reading": "Effect of / proceedings or document", "astra_gazette_reading": "x / y"}]
    (tmp_path / "x").mkdir()
    reg = _run(tmp_path, [], "--passages", "--reconciliation", _recon(tmp_path / "x", rows))
    assert [P2[q["start"]:q["end"]] for q in reg["passage_restrictions"]] == ["Effect of", "proceedings or document"]
    assert reg["page_restrictions"] == []


def test_a_merged_union_longer_than_the_loader_limit_is_split_into_bounded_chunks(tmp_path):
    """Codex PR 157: [0,1500) and [1000,2500) must not become one [0,2500) entry that QuotationPolicy.Parse refuses."""
    long = "".join(f"w{i:04d} " for i in range(500))                 # 3,000 characters of unique words
    a, b = long[0:1500].strip(), long[1000:2500].strip()
    reg = _run(tmp_path, [{"page": 2, "provision": "r.4", "original_context": a},
                          {"page": 2, "provision": "r.4", "original_context": b}], "--passages", p2=long)
    qs = [(q["start"], q["end"]) for q in reg["passage_restrictions"]]
    assert qs == [(0, 2000), (2000, len(b) + 1000)]
    assert all(e - s <= 2000 for s, e in qs)
