"""PD-MIML-02 r7 candidate rule (leak_index_r7.decide): a Gazette page enters the public inventory only from a single live
APPROVED, independently verified TC-1 entry of the named batch, for a Gazette copy, among the PD-MIML-02 pages.
Synthetic data only."""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "leak_index_r7", ROOT / "legal_knowledge/audit_work/R11-DEV-LIBRARY/leak_index_2026-12-18_r7/leak_index_r7.py")
r7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r7)

COPY = "c" * 64
URL = "https://archive.org/download/in.gazette.central.w.1954-11-27.103686/103686.pdf"


def _h(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _e(cid, page, text="[[page 4]]\nGazette text", state="APPROVED", verification="INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE",
       batch="MIMAMSA_VERIFICATION_BATCH_004", supersedes=None, sha=None):
    return {"correction_id": cid, "doc_id": "n1", "source_copy_sha256": COPY, "page": page, "corrected_text": text,
            "corrected_page_text_sha256": sha or _h(text), "verification": verification, "supersedes": supersedes,
            "approval": {"state": state, "by": "owner", "date": "2026-12-19", "basis": "test"},
            "discrepancies": [f"{batch} F-1: VERIFIED"]}


DOCS = {"n1": {"doc_id": "n1", "doc_type": "notification", "source_copy": {"sha256": COPY}, "provenance": {"source_url": URL}}}
B = "MIMAMSA_VERIFICATION_BATCH_004"


def test_a_verified_approved_gazette_page_is_added_with_provenance():
    add, skip = r7.decide([_e("TC-1", 4)], DOCS, {("n1", 4)}, B)
    assert not skip and len(add) == 1
    row = add[0]["row"]
    assert row["class"] == "GAZETTE_VERIFIED_PAGE_TEXT" and row["path"] == "<PUBLIC_GAZETTE_PAGES_R7>/n1/p0004.txt"
    prov = json.loads(row["provenance"])
    assert prov["source_url"] == URL and prov["source_copy_sha256"] == COPY and prov["pdf_page"] == 4
    assert prov["verification_batch"] == B and prov["correction_id"] == "TC-1"


def test_every_failed_condition_is_reported_not_added():
    cases = {
        "NO_SINGLE_LIVE_APPROVED_ENTRY": [_e("TC-1", 4, state="EXPERIMENT")],
        "NOT_INDEPENDENTLY_VERIFIED": [_e("TC-1", 4, verification="NOT_INDEPENDENTLY_VERIFIED")],
        "NOT_FROM_THE_NAMED_BATCH": [_e("TC-1", 4, batch="MIMAMSA_VERIFICATION_BATCH_001")],
        "TEXT_HASH_MISMATCH": [_e("TC-1", 4, sha="0" * 64)],
        "SEVERAL_LIVE_APPROVED_ENTRIES": [_e("TC-1", 4), _e("TC-2", 4)],
    }
    for why, entries in cases.items():
        add, skip = r7.decide(entries, DOCS, {("n1", 4)}, B)
        assert not add and skip == {why: [["n1", 4]]}, why


def test_a_superseded_entry_does_not_count_and_its_replacement_does():
    add, skip = r7.decide([_e("TC-1", 4), _e("TC-2", 4, text="[[page 4]]\nfixed", supersedes="TC-1")], DOCS, {("n1", 4)}, B)
    assert not skip and json.loads(add[0]["row"]["provenance"])["correction_id"] == "TC-2"


def test_only_gazette_copies_and_listed_pages():
    other = {"n1": dict(DOCS["n1"], provenance={"source_url": "https://www.indiacode.nic.in/x.pdf"})}
    assert r7.decide([_e("TC-1", 4)], other, {("n1", 4)}, B)[1] == {"NOT_A_GAZETTE_COPY": [["n1", 4]]}
    judgment = {"n1": dict(DOCS["n1"], doc_type="judgment")}
    assert r7.decide([_e("TC-1", 4)], judgment, {("n1", 4)}, B)[1] == {"NOT_A_GAZETTE_COPY": [["n1", 4]]}
    add, skip = r7.decide([_e("TC-1", 4)], DOCS, set(), B)            # page not in the PD-MIML-02 list
    assert not add and not skip
    add, skip = r7.decide([_e("TC-1", 4)], {}, {("n1", 4)}, B)
    assert skip == {"DOCUMENT_NOT_IN_GENERATION": [["n1", 4]]}
