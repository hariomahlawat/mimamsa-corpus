"""Tests for the V3A-09 C3 reconciler (offline, synthetic fixtures; the last tests re-check the committed snapshot)."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_reconcile as R  # noqa: E402

URL_A = "https://indiacode.gov.in/server/api/core/bitstreams/aaaa/content"
URL_B = "https://indiacode.gov.in/server/api/core/bitstreams/bbbb/content"
URL_SC = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2000/english/x.pdf"


def _pdf(tag: bytes) -> bytes:
    return b"%PDF-1.4\n" + tag + b"\n%%EOF\n"


def build(tmp: Path, *, md5=True, act_number=("12", "1999"), state="CENTRAL", log_bytes=None, tamper_blob=False,
          drop_blob=False, file_name="a1999-12.pdf", compound=False, extra_disp=None):
    """Two golden sources: GS-0001 (India Code Act) and GS-0002 (Supreme Court bucket judgment), plus GS-0003 not obtained."""
    acq = tmp / "ACQUISITION"
    acq.mkdir(parents=True)
    blobs = tmp / "raw"
    blobs.mkdir()
    a, s = _pdf(b"act"), _pdf(b"judgment")
    ha, hs = hashlib.sha256(a).hexdigest(), hashlib.sha256(s).hexdigest()
    if not drop_blob:
        (blobs / ha).write_bytes(_pdf(b"tampered") if tamper_blob else a)
    (blobs / hs).write_bytes(s)
    rec = {"uuid": "u1", "title": "The Example Forces Act, 1999", "act_number": act_number[0], "act_year": act_number[1],
           "state": state}
    ic = [{"golden_id": "GS-0001", "wanted": "Example Forces Act, 1999", "result": "OBTAINED", "record": rec, "source_url": URL_A,
           "sha256": ha, "bytes": len(a), "retrieved_at": "2026-12-07T15:00:00+00:00", "file_name_not_used_for_identity": file_name,
           "server_md5_matches": md5, "identity_status": "VERIFIED_FROM_OWN_TEXT", "identity_evidence": {}}]
    sc = [{"golden_id": "GS-0002", "result": "OBTAINED", "source_url": URL_SC, "sha256": hs, "bytes": len(s),
           "retrieved_at": "2026-12-07T15:01:00+00:00", "identity_status": "VERIFIED_FROM_OWN_TEXT",
           "identity_evidence": {"neutral_citation_in_bucket_index": "2000INSC1", "tokens_in_pdf_first_4_pages": {"doe": True}}}]
    cit1 = "Example Forces Act 1999 (Act 12 of 1999)" + (" and exemption notification" if compound else "")
    manifest = [
        {"matched_golden_id": "GS-0001", "citation": cit1, "sha256": ha, "bytes": len(a), "source_url": URL_A,
         "retrieved_at": "2026-12-07T15:00:00+00:00", "identity_status": "VERIFIED_FROM_OWN_TEXT", "identity_evidence": {},
         "record": rec, "server_md5_matches": md5},
        {"matched_golden_id": "GS-0002", "citation": "Doe v. Union of India (2000)", "sha256": hs, "bytes": len(s), "source_url": URL_SC,
         "retrieved_at": "2026-12-07T15:01:00+00:00", "identity_status": "VERIFIED_FROM_OWN_TEXT",
         "identity_evidence": sc[0]["identity_evidence"]},
    ]
    disp = [{"golden_id": "GS-0001", "tier": "P1", "citation": cit1, "disposition": "OBTAINED", "detail": "x"},
            {"golden_id": "GS-0002", "tier": "P1", "citation": "Doe v. Union of India (2000)", "disposition": "OBTAINED", "detail": "x"},
            {"golden_id": "GS-0003", "tier": "P2", "citation": "Unseen Rules 1950", "disposition": "NOT_OBTAINED", "detail": "x"}]
    disp += extra_disp or []
    cov = {"corpus": {"release_id": "R", "outcome_register_sha256": "0" * 64},
           "rows": [{"source_id": d["golden_id"], "raw": d["citation"], "status": "MISSING"} for d in disp]}
    log = ["time_utc,method,url,status,bytes,purpose,note",
           f"2026-12-07T15:00:02+00:00,GET,{URL_A},200,{log_bytes if log_bytes is not None else len(a)},GS-0001 PDF download,application/pdf;charset=UTF-8",
           f"2026-12-07T15:01:02+00:00,GET,{URL_SC},200,{len(s)},GS-0002 PDF download,application/pdf"]
    (acq / "request_log.csv").write_text("\n".join(log) + "\n", encoding="utf-8")
    for name, obj in [("MANIFEST.json", manifest), ("manifest_indiacode.json", ic), ("manifest_sc.json", sc), ("manifest_items.json", []),
                      ("HELD_BY_RESEARCH.json", []), ("ROUTE_A_RECOVERY.json", {}), ("DISPOSITION.json", disp)]:
        (acq / name).write_text(json.dumps(obj), encoding="utf-8")
    (tmp / "GOLDEN_COVERAGE.json").write_text(json.dumps(cov), encoding="utf-8")
    cfg = tmp / "sources.yaml"
    cfg.write_text("    allowed_hosts: [indiacode.gov.in]\n    allowed_hosts: [indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com]\n",
                   encoding="utf-8")
    return acq, tmp / "GOLDEN_COVERAGE.json", cfg, blobs


def run(tmp, **kw):
    acq, cov, cfg, blobs = build(tmp, **kw)
    snap = R.freeze(acq, cov, cfg, blobs, None, None)
    return snap, R.dispose(snap, snap["content_sha256"])


def row(disp, gid):
    return next(r for r in disp["rows"] if r["golden_id"] == gid)


def test_all_agree_keeps_obtained(tmp_path):
    _, d = run(tmp_path)
    assert row(d, "GS-0001")["disposition"] == "OBTAINED"
    assert row(d, "GS-0002")["disposition"] == "OBTAINED"
    assert "H5_ETAG_LAST_MODIFIED_CONTENT_LENGTH" in row(d, "GS-0001")["limitations"]  # stated, not silently agreed
    assert d["changed"] == []


def test_codex_adverse_upstream_md5_mismatch_with_verified_identity_is_held(tmp_path):
    """Codex V3A-09: the producer recorded server_md5_matches=false but still classed the file OBTAINED from its own text."""
    acq, *_ = build(tmp_path, md5=False)
    pkg = json.loads((acq / "MANIFEST.json").read_text())[0]
    assert pkg["server_md5_matches"] is False and pkg["identity_status"] == "VERIFIED_FROM_OWN_TEXT"  # producer: OBTAINED
    snap = R.freeze(acq, tmp_path / "GOLDEN_COVERAGE.json", tmp_path / "sources.yaml", tmp_path / "raw", None, None)
    d = R.dispose(snap, snap["content_sha256"])
    r = row(d, "GS-0001")
    assert r["disposition"] == "HELD_RECONCILIATION_DISAGREEMENT"
    assert any(x.startswith("U1_UPSTREAM_DIGEST") for x in r["reasons"])
    assert d["changed"] == ["GS-0001"]


def test_record_number_disagreeing_with_claimed_identity_is_held(tmp_path):
    _, d = run(tmp_path, act_number=("46", "1950"))  # the GS-0007 pattern: the record is filed under the parent Act
    reasons = row(d, "GS-0001")["reasons"]
    assert any(x.startswith("I3_RECORD_ACT_NUMBER_EQUALS_CITATION") for x in reasons)
    assert any(x.startswith("I4_RECORD_ACT_YEAR_EQUALS_CLAIMED_YEAR") for x in reasons)


def test_non_central_record_is_held(tmp_path):
    _, d = run(tmp_path, state=None)
    assert any(x.startswith("I5_RECORD_IS_CENTRAL") for x in row(d, "GS-0001")["reasons"])


def test_logged_bytes_disagreeing_with_blob_is_held(tmp_path):
    _, d = run(tmp_path, log_bytes=1)
    assert any(x.startswith("H2_LOGGED_BYTES_EQUAL_CLAIMED") for x in row(d, "GS-0001")["reasons"])


def test_tampered_blob_is_held(tmp_path):
    _, d = run(tmp_path, tamper_blob=True)
    assert any(x.startswith("B2_BLOB_SHA256_EQUALS_CLAIMED") for x in row(d, "GS-0001")["reasons"])


def test_missing_blob_is_held(tmp_path):
    _, d = run(tmp_path, drop_blob=True)
    assert any(x.startswith("B1_BLOB_PRESENT") for x in row(d, "GS-0001")["reasons"])


def test_partial_compound_source_is_held(tmp_path, monkeypatch):
    monkeypatch.setitem(R.COMPOUND_SOURCES, "GS-0001", {"components": ["Example Forces Act 1999", "exemption notification"],
                                                         "acquired_component_index": [0]})
    _, d = run(tmp_path, compound=True)
    assert any(x.startswith("P1_COMPOUND_SOURCE_COMPLETE") for x in row(d, "GS-0001")["reasons"])


def test_file_name_never_decides_identity(tmp_path):
    a, _ = run(tmp_path / "a", file_name="a1999-12.pdf")
    b, _ = run(tmp_path / "b", file_name="something-else.pdf")
    strip = lambda s: [{k: v for k, v in it.items() if k != "file_name_recorded_not_used"} for it in s["items"]]
    assert strip(a) == strip(b)


def test_snapshot_tamper_refused(tmp_path):
    snap, _ = run(tmp_path, md5=False)
    bad = copy.deepcopy(snap)
    for c in bad["items"][0]["checks"]:
        c["result"] = R.AGREE
    with pytest.raises(R.ReconcileError, match="content hash"):
        R.dispose(bad, snap["content_sha256"])


def test_rehashed_snapshot_with_dropped_check_still_held(tmp_path):
    """Even a consistently re-hashed snapshot cannot admit a row by deleting the failing check or the summary list."""
    snap, _ = run(tmp_path, md5=False)
    bad = copy.deepcopy(snap)
    it = bad["items"][0]
    it["checks"] = [c for c in it["checks"] if c["check"] != "U1_UPSTREAM_DIGEST"]
    it["disagreements"] = []
    body = {k: v for k, v in bad.items() if k != "content_sha256"}
    bad["content_sha256"] = hashlib.sha256(R.canonical(body)).hexdigest()
    d = R.dispose(bad, bad["content_sha256"])
    assert row(d, "GS-0001")["disposition"] == "HELD_RECONCILIATION_DISAGREEMENT"
    assert any("required check absent" in x for x in row(d, "GS-0001")["reasons"])


def test_summary_list_not_trusted(tmp_path):
    snap, _ = run(tmp_path, md5=False)
    bad = copy.deepcopy(snap)
    bad["items"][0]["disagreements"] = []
    body = {k: v for k, v in bad.items() if k != "content_sha256"}
    bad["content_sha256"] = hashlib.sha256(R.canonical(body)).hexdigest()
    assert row(R.dispose(bad, bad["content_sha256"]), "GS-0001")["disposition"] == "HELD_RECONCILIATION_DISAGREEMENT"


def test_pin_mismatch_refused(tmp_path):
    snap, _ = run(tmp_path)
    with pytest.raises(R.ReconcileError, match="pinned"):
        R.dispose(snap, "f" * 64)


def test_rows_must_equal_missing_set(tmp_path):
    snap, _ = run(tmp_path)
    bad = copy.deepcopy(snap)
    bad["coverage"]["missing_ids"] = ["GS-0001", "GS-0002"]
    body = {k: v for k, v in bad.items() if k != "content_sha256"}
    bad["content_sha256"] = hashlib.sha256(R.canonical(body)).hexdigest()
    with pytest.raises(R.ReconcileError, match="MISSING set"):
        R.dispose(bad, bad["content_sha256"])


def test_existing_holds_never_admitted(tmp_path):
    """Rows already held stay held even when bytes for them exist and every check agrees."""
    extra = [{"golden_id": g, "tier": "P3", "citation": c, "disposition": d, "detail": "x"} for g, c, d in [
        ("GS-0004", "Old Act 1932", "OBTAINED_IDENTITY_UNVERIFIED"), ("GS-0005", "Roe v. State (1970)", "HELD_BY_RESEARCH"),
        ("GS-0006", "Poe v. Union (1961)", "HELD_ELSEWHERE_PER_RESEARCH")]]
    acq, cov, cfg, blobs = build(tmp_path, extra_disp=extra)
    disp = json.loads((acq / "DISPOSITION.json").read_text())
    disp[1]["disposition"] = "NOT_OBTAINED"  # GS-0002 has agreeing bytes but the producer did not obtain it
    (acq / "DISPOSITION.json").write_text(json.dumps(disp))
    snap = R.freeze(acq, cov, cfg, blobs, None, None)
    d = R.dispose(snap, snap["content_sha256"])
    assert row(d, "GS-0002")["disposition"] == "NOT_OBTAINED"
    assert row(d, "GS-0004")["disposition"] == "OBTAINED_IDENTITY_UNVERIFIED"
    assert row(d, "GS-0005")["disposition"] == "HELD_BY_RESEARCH"
    assert row(d, "GS-0006")["disposition"] == "HELD_ELSEWHERE_PER_RESEARCH"
    for r in d["rows"]:
        assert R.RANK[r["disposition"]] <= R.RANK[r["producer_disposition"]]


def test_cli_refuses_without_pin(tmp_path):
    snap, _ = run(tmp_path)
    p = tmp_path / "snap.json"
    p.write_bytes(R.canonical(snap))
    assert R.main(["dispose", "--snapshot", str(p), "--out-json", str(tmp_path / "o.json"), "--out-md", str(tmp_path / "o.md")]) == 2


# ------------------------------------------------------------------ the committed snapshot and dispositions (no blobs needed)
def test_committed_snapshot_regenerates_committed_dispositions():
    snap = R.load_json(HERE / "C3_FROZEN_METADATA.json")
    pin = (HERE / "C3_FROZEN_METADATA.json.sha256").read_text(encoding="ascii").split()[0]
    d = R.dispose(snap, pin)
    assert R.canonical(d) == (HERE / "DISPOSITION_RECONCILED.json").read_bytes().replace(b"\r\n", b"\n")
    assert d["counts_before"] == {"HELD_BY_RESEARCH": 9, "HELD_ELSEWHERE_PER_RESEARCH": 6, "NOT_OBTAINED": 32, "OBTAINED": 22,
                                  "OBTAINED_IDENTITY_UNVERIFIED": 1}
    assert row(d, "GS-0071")["disposition"] == "OBTAINED_IDENTITY_UNVERIFIED"  # producer-unverified hold stays
    assert row(d, "GS-0046")["disposition"] == "HELD_RECONCILIATION_DISAGREEMENT"  # partial compound source stays held
    md5_false = [it["golden_id"] for it in snap["items"] if it["role"] == "acquired"
                 and it["upstream_digest"]["producer_recorded_match"] is False]
    assert len(md5_false) == 19  # Codex: 19 failed upstream MD5 matches
    assert all(row(d, g)["disposition"] == "HELD_RECONCILIATION_DISAGREEMENT" for g in md5_false)


def test_coverage_tool_pins_metadata_records_read(tmp_path):
    """golden_coverage.py now records a digest of the exact metadata records it read (the GS-0150/0151/0155 drift source)."""
    sys.path.insert(0, str(HERE.parent))
    import golden_coverage as G
    meta = tmp_path / "meta"
    meta.mkdir()
    (meta / "a.json").write_text(json.dumps({"doc_id": "a", "sha256": "1"}))
    (meta / "b.json").write_text(json.dumps({"doc_id": "b", "sha256": "2"}))
    out = tmp_path / "out.json"
    out.write_text(json.dumps({"documents": [{"doc_id": "a", "outcome": "SERVED"}, {"doc_id": "b", "outcome": "SERVED"}]}))
    G.load_corpus(meta, out)
    d1 = G.load_corpus.metadata_dir_digest
    (meta / "b.json").write_text(json.dumps({"doc_id": "b", "sha256": "2", "title": "changed"}))
    G.load_corpus(meta, out)
    assert len(d1) == 64 and G.load_corpus.metadata_dir_digest != d1


def test_committed_inputs_match_snapshot_pins():
    """The snapshot pins the committed C3 records it was frozen from (LF-normalised hashes)."""
    snap = R.load_json(HERE / "C3_FROZEN_METADATA.json")
    c3 = HERE.parent
    for label, v in snap["inputs"].items():
        path = (c3.parents[2] / label) if label.startswith("config/") else (c3 / label)
        assert R.lf_sha256(path) == v["sha256_lf"], label
