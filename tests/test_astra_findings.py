"""Owner point 7 (18 Dec 2026): independent verification findings become PROPOSED TC-1 corrections, annotations,
restriction candidates or review items by the agreed rules; approval is a separate, attributable step that keeps history."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/corrections/astra_findings.py"
sys.path[:0] = [str(ROOT / "app/kbuild")]
from mimamsa_kbuild.text_corrections import issues  # noqa: E402

SHA, IMG = "c" * 64, "d" * 64
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
CAND = {1: "Rule 1. The officer shall not be tried twice.", 2: "Rule 2. Pension of Rs. 3,500 per month.",
        3: "Rule 3. Notice in 30 days.", 4: "Rule 4. Text.", 5: "Rule 5. Text. Text."}


def _setup(tmp: Path):
    t = tmp / "S4/tree"; (t / "data").mkdir(parents=True); (t / "text").mkdir()
    (t / "data/documents.jsonl").write_text(json.dumps({"doc_id": "doc-a", "source_copy": {"sha256": SHA, "page_count": 5}}) + "\n", encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "doc-a", "text_path": "text/doc-a.txt"}) + "\n", encoding="utf8")
    (t / "text/doc-a.txt").write_text("".join(f"[[page {n}]]\nR{n} garbled 0CR\n" for n in CAND), encoding="utf8")
    b = tmp / "batch"; (b / "03_CLAUDE_TRANSCRIPTIONS/P").mkdir(parents=True)
    idx = []
    for n, txt in CAND.items():
        f = b / f"03_CLAUDE_TRANSCRIPTIONS/P/doc-a_p{n}.txt"; f.write_bytes(txt.encode("utf8"))
        idx.append({"document_id": "doc-a", "physical_page_number": n, "source_image_sha256": IMG, "reader": "claude-opus-5-5",
                    "candidate_transcription_file": f"03_CLAUDE_TRANSCRIPTIONS/P/doc-a_p{n}.txt",
                    "candidate_transcription_sha256": sha(txt.encode("utf8"))})
    (b / "03_CLAUDE_TRANSCRIPTIONS/candidate_index.json").write_text(json.dumps(idx), encoding="utf8")
    return t, b


def F(i, page, status, **kw):
    return dict({"batch_id": "BATCH_002", "finding_id": f"B002-F{i:05d}", "document_id": "doc-a", "source_copy_sha256": SHA,
                 "physical_page_number": page, "source_image_sha256": IMG, "candidate_transcription_sha256": None,
                 "verification_method": "blind_visual_reading", "verification_status": status, "reviewer": "Astra",
                 "review_date": "2026-12-19"}, **kw)


def _map(tmp, findings):
    t, b = _setup(tmp)
    (tmp / "f.jsonl").write_text("".join(json.dumps(f) + "\n" for f in findings), encoding="utf8")
    subprocess.run([sys.executable, str(TOOL), "map", str(t), str(b), str(tmp / "f.jsonl"), str(tmp / "out")], check=True,
                   capture_output=True, text=True)
    o = tmp / "out"
    rd = lambda n: [json.loads(l) for l in (o / n).read_text(encoding="utf8").splitlines()]  # noqa: E731
    return json.loads((o / "proposed_corrections.json").read_text(encoding="utf8")), rd("annotations.jsonl"), \
        rd("restriction_candidates.jsonl"), rd("review_queue.jsonl")


def test_the_agreed_rules(tmp_path):
    reg, ann, rc, q = _map(tmp_path, [
        F(1, 1, "VERIFIED"),
        F(2, 2, "VERIFIED_WITH_CORRECTIONS", candidate_text="Rs. 3,500", proposed_corrected_text="Rs. 3,000",
          discrepancy_type="numerical"),
        F(3, 3, "VERIFIED"), F(4, 3, "UNRESOLVED"),                                   # one queued finding queues the page
        F(5, 4, "SOURCE_DEFECT", misleading_if_quoted=True, original_ocr_text="R4 garbled"),
        F(6, 4, "VERIFIED"),                                                          # a source defect does not block it
        F(7, 5, "VERIFIED_WITH_CORRECTIONS", candidate_text="Text.", proposed_corrected_text="Test."),   # ambiguous
        F(8, 1, "SOURCE_DEFECT"),                                                     # flag absent (Batches 001-002)
        F(9, 2, "VERIFIED", source_copy_sha256="e" * 64)])                            # another copy: never mapped
    got = {e["page"]: e for e in reg["entries"]}
    assert sorted(got) == [1, 2, 4]
    assert got[1]["corrected_text"] == CAND[1] and got[1]["method"] == "CLAUDE_VISION_TRANSCRIPTION"
    assert got[2]["corrected_text"] == "Rule 2. Pension of Rs. 3,000 per month."
    assert got[2]["method"] == "CLAUDE_VISION_TRANSCRIPTION_RECONCILED"
    assert all(e["approval"]["state"] == "PROPOSED" and e["verification"] == "INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE"
               for e in reg["entries"])
    assert issues(reg) == []                                                         # the kbuild loader accepts it
    assert [a["finding_id"] for a in ann] == ["B002-F00005", "B002-F00008"]
    assert [(r["page"], r["wording"]) for r in rc] == [(4, "R4 garbled")]
    assert {(x["page"], x["reason"]) for x in q} == {(3, "UNRESOLVED"), (5, "CORRECTION_NOT_LOCATED"),
                                                     (1, "SOURCE_DEFECT_MISLEADING_FLAG_ABSENT"), (2, "COPY_NOT_IN_GENERATION")}


def _approve(tmp, reg_path, ids, by):
    return subprocess.run([sys.executable, str(TOOL), "approve", str(reg_path), str(tmp / "out/proposed_corrections.json"),
                           "--ids", *ids, "--by", by, "--date", "2026-12-19", "--basis", "test decision"],
                          capture_output=True, text=True)


def test_approval_is_attributable_and_keeps_history(tmp_path):
    reg, *_ = _map(tmp_path, [F(1, 1, "VERIFIED")])
    cid = reg["entries"][0]["correction_id"]
    exp = {"correction_id": "TC-exp-1", "doc_id": "doc-a", "source_copy_sha256": SHA, "page": 1,
           "original_page_text_sha256": reg["entries"][0]["original_page_text_sha256"], "corrected_text": "x",
           "corrected_page_text_sha256": sha(b"x"), "method": "CLAUDE_VISION_TRANSCRIPTION", "method_version": "v",
           "verification": "NOT_INDEPENDENTLY_VERIFIED", "approval": {"state": "EXPERIMENT", "by": "-", "date": "-", "basis": "-"},
           "supersedes": None, "discrepancies": []}
    rp = tmp_path / "register.json"
    rp.write_text(json.dumps({"record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
                              "owner_decision": "t", "entries": [exp]}), encoding="utf8")
    before = rp.read_bytes()
    assert _approve(tmp_path, rp, [cid], "claude-opus-5-5 session").returncode == 1 and rp.read_bytes() == before
    assert _approve(tmp_path, rp, ["TC-nope"], "Owner").returncode == 1 and rp.read_bytes() == before
    assert _approve(tmp_path, rp, [cid], "Owner").returncode == 0
    out = json.loads(rp.read_text(encoding="utf8"))["entries"]
    assert [e["correction_id"] for e in out] == [cid, "TC-exp-1"]                    # the EXPERIMENT entry is kept
    assert next(e for e in out if e["correction_id"] == "TC-exp-1")["approval"]["state"] == "EXPERIMENT"
    a = next(e for e in out if e["correction_id"] == cid)
    assert a["supersedes"] == "TC-exp-1"                                            # Codex PR 159: explicitly superseded
    assert issues(json.loads(rp.read_text(encoding="utf8"))) == []                   # the loader accepts the register
    assert a["approval"] == {"state": "APPROVED", "by": "Owner", "date": "2026-12-19", "basis": "test decision"}
    assert _approve(tmp_path, rp, [cid], "Owner").returncode == 1                    # never twice


def _entry(cid, state, text, orig_sha, sup=None):
    return {"correction_id": cid, "doc_id": "doc-a", "source_copy_sha256": SHA, "page": 1, "original_page_text_sha256": orig_sha,
            "corrected_text": text, "corrected_page_text_sha256": sha(text.encode("utf8")), "method": "CLAUDE_VISION_TRANSCRIPTION",
            "method_version": "v", "verification": "INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE",
            "approval": {"state": state, "by": "Owner" if state == "APPROVED" else "-", "date": "-", "basis": "-"},
            "supersedes": sup, "discrepancies": []}


def test_a_pending_proposal_does_not_hide_the_approved_correction(tmp_path):
    """Codex PR 159: only an APPROVED replacement retires its predecessor."""
    reg, *_ = _map(tmp_path, [F(1, 1, "VERIFIED")])
    cid, orig = reg["entries"][0]["correction_id"], reg["entries"][0]["original_page_text_sha256"]
    rp = tmp_path / "register.json"
    rp.write_text(json.dumps({"record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
                              "owner_decision": "t", "entries": [_entry("TC-A", "APPROVED", "approved text", orig),
                                                                 _entry("TC-B", "PROPOSED", "pending text", orig, "TC-A")]}),
                  encoding="utf8")
    assert _approve(tmp_path, rp, [cid], "Owner").returncode == 0
    reg2 = json.loads(rp.read_text(encoding="utf8"))
    assert next(e for e in reg2["entries"] if e["correction_id"] == cid)["supersedes"] == "TC-A" and issues(reg2) == []


def test_a_page_served_from_a_correction_is_pinned_to_its_original_extraction(tmp_path):
    """Codex PR 159: the proposal pins the predecessor's original hash and supersedes it; unresolvable -> queued."""
    t, b = _setup(tmp_path)
    served = "Rule 1. Earlier corrected text."
    (t / "text/doc-a.txt").write_text(f"[[page 1]]\n{served}\n" + "".join(f"[[page {n}]]\nR{n}\n" for n in range(2, 6)), encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "doc-a", "text_path": "text/doc-a.txt",
                                                           "pages": [{"page": 1, "ocr_engine": "tc1-corrected"}]}) + "\n", encoding="utf8")
    prev = _entry("TC-prev", "APPROVED", served, "f" * 64)
    rp = tmp_path / "register.json"
    rp.write_text(json.dumps({"record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
                              "owner_decision": "t", "entries": [prev]}), encoding="utf8")
    (tmp_path / "f.jsonl").write_text(json.dumps(F(1, 1, "VERIFIED")) + "\n", encoding="utf8")
    for reg_args, out in (([], "o1"), (["--register", str(rp)], "o2")):
        subprocess.run([sys.executable, str(TOOL), "map", str(t), str(b), str(tmp_path / "f.jsonl"), str(tmp_path / out), *reg_args],
                       check=True, capture_output=True)
    q1 = (tmp_path / "o1/review_queue.jsonl").read_text(encoding="utf8")
    assert "SERVED_TEXT_IS_A_CORRECTION_NOT_IN_REGISTER" in q1
    [e] = json.loads((tmp_path / "o2/proposed_corrections.json").read_text(encoding="utf8"))["entries"]
    assert e["original_page_text_sha256"] == "f" * 64 and e["supersedes"] == "TC-prev"


def test_the_predecessor_is_the_live_entry_not_the_last_historical_match(tmp_path):
    """Codex PR 159: an EXPERIMENT approved unchanged leaves two entries with the same corrected text; register order is
    not chronological. The proposal must supersede the live APPROVED entry, and approval must then accept it."""
    t, b = _setup(tmp_path)
    served = "Rule 1. Earlier corrected text."
    (t / "text/doc-a.txt").write_text(f"[[page 1]]\n{served}\n" + "".join(f"[[page {n}]]\nR{n}\n" for n in range(2, 6)), encoding="utf8")
    (t / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "doc-a", "text_path": "text/doc-a.txt",
                                                           "pages": [{"page": 1, "ocr_engine": "tc1-corrected"}]}) + "\n", encoding="utf8")
    rp = tmp_path / "register.json"
    rp.write_text(json.dumps({"record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
                              "owner_decision": "t", "entries": [_entry("TC-A", "APPROVED", served, "f" * 64, "TC-exp"),
                                                                 _entry("TC-exp", "EXPERIMENT", served, "f" * 64)]}),
                  encoding="utf8")
    assert issues(json.loads(rp.read_text(encoding="utf8"))) == []
    (tmp_path / "f.jsonl").write_text(json.dumps(F(1, 1, "VERIFIED")) + "\n", encoding="utf8")
    subprocess.run([sys.executable, str(TOOL), "map", str(t), str(b), str(tmp_path / "f.jsonl"), str(tmp_path / "out"),
                    "--register", str(rp)], check=True, capture_output=True)
    [e] = json.loads((tmp_path / "out/proposed_corrections.json").read_text(encoding="utf8"))["entries"]
    assert e["supersedes"] == "TC-A" and e["original_page_text_sha256"] == "f" * 64
    assert _approve(tmp_path, rp, [e["correction_id"]], "Owner").returncode == 0
    assert issues(json.loads(rp.read_text(encoding="utf8"))) == []


def test_a_finding_that_fails_its_pin_blocks_the_whole_page(tmp_path):
    """Codex PR 159: a page is not proposed from its remaining findings while one of them awaits review."""
    reg, ann, rc, q = _map(tmp_path, [
        F(1, 1, "VERIFIED"),
        F(2, 1, "VERIFIED_WITH_CORRECTIONS", candidate_text="twice", proposed_corrected_text="once",
          candidate_transcription_sha256="0" * 64),                                   # candidate pin fails
        F(3, 3, "VERIFIED"), F(4, 3, "VERIFIED", source_image_sha256="9" * 64),         # image pin fails
        F(5, 4, "VERIFIED")])
    assert [e["page"] for e in reg["entries"]] == [4]
    assert {(x["page"], x["reason"]) for x in q} == {
        (1, "CANDIDATE_NOT_THE_ONE_SENT"), (1, "PAGE_HAS_A_FINDING_THAT_FAILED_ITS_PIN"),
        (3, "PAGE_IMAGE_NOT_THE_ONE_SENT"), (3, "PAGE_HAS_A_FINDING_THAT_FAILED_ITS_PIN")}
