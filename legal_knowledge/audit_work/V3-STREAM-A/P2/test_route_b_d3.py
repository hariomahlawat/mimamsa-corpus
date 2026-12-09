"""D-3 successor (route B 1.2.1) tests: G06 binds the served derivative, native provenance, extraction runtime in
GENERATION.json, the D-4 predecessor pointer, and pinned inputs from git blobs (D-5). Negative and positive cases.

Run: python -I -m pytest -q test_route_b_d3.py
Optional: D3_STAGE=<built successor stage> also checks the real generation.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "app/contract"), str(REPO / "app/kbuild")]
import build_route_b as rb  # noqa: E402
import d3_successor_checks as dc  # noqa: E402
from mimamsa_contract.c16 import canonical, receipts  # noqa: E402
from mimamsa_contract.c16.schemas import schema_errors  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


COPY = "c" * 64
DOC = "hc-ph-test-1"
GEN = "CG-20261209-streama-c14-0000d3d3"
NATIVE = b"[[page 1]]\n\xc2\xa4\xc2\xa4 qzx \n[[page 2]]\nzzv qqk\n"
OCR = b"[[page 1]]\nThe petitioner was a soldier\n[[page 2]]\nThe petition is dismissed\n"
PRED = {"corpus_generation_id": "CG-20261207-streama-c14-95dfc4c6", "generation_manifest_sha256": "e" * 64,
        "hf_repo": "x/y", "hf_revision": "7" * 40, "path": "p"}
ORIG = {"corpus_generation_id": "CG-20261206-streama-c14-e4732b81", "generation_manifest_sha256": "0" * 64,
        "hf_repo": "x/y", "hf_revision": "2" * 40, "path": "p"}


def units(b: bytes) -> list[str]:
    pages = dc.split_pages(b.decode("utf-8"))
    return [sha(pages[k].encode("utf-8")) for k in sorted(pages)]


def receipt(gate, kind, deriv, rule_v, rev, sup, payload, cfg_sha):
    return {"contract": "mimamsa-corpus-contract/2.1", "record_kind": "gate_receipt_artefact", "gate_id": gate,
            "receipt_kind": kind, "verification_class": "SITE_RECOMPUTABLE",
            "subject": {"doc_id": DOC, "source_copy_sha256": COPY}, "corpus_generation_id": GEN,
            "derivative_sha256": deriv, "rule": {"id": "streama-route-b-" + gate[:3].lower(), "version": rule_v},
            "config_sha256": cfg_sha, "register_sha256": None, "outcome": "PASS", "revision": rev,
            "supersedes_receipt_sha256": sup,
            "producer": {"name": "v3-streamA-route-b", "version": "1.2.0", "commit": "abcdef12", "config_sha256": cfg_sha},
            "payload": payload}


def generation() -> dict:
    """A minimal, consistent D-3 successor: one eligible copy whose served derivative is the page OCR."""
    cfg = {"g06_rule": {"id": "streama-route-b-g06", "version": "2.0", "text": rb.G06_SELECTION_RULE},
           "succession": {"predecessor_generation": PRED, "original_generation": ORIG,
                          "supersedes": [PRED["corpus_generation_id"], ORIG["corpus_generation_id"]]}}
    cfg_b = canonical.canonical_bytes(cfg)
    cs = sha(cfg_b)
    ns, os_ = sha(NATIVE), sha(OCR)
    r1 = receipt("G06_TEXT_DERIVATIVE_VERIFIED", "DERIVATIVE_VERIFICATION", ns, "1.0", 1, None,
                 {"units_total": 2, "units_with_text": 2, "unit_text_sha256": units(NATIVE)}, cs)
    r1s = receipts.artefact_sha256(r1)
    r2 = receipt("G06_TEXT_DERIVATIVE_VERIFIED", "DERIVATIVE_VERIFICATION", os_, "2.0", 2, r1s,
                 {"units_total": 2, "units_with_text": 2, "unit_text_sha256": units(OCR)}, cs)
    r2s = receipts.artefact_sha256(r2)
    g7 = receipt("G07_EMBEDDED_IMAGES_ACCOUNTED", "IMAGE_ACCOUNTING", None, "1.0", 1, None, {"occurrences": []}, cs)
    g7s = receipts.artefact_sha256(g7)
    ident = {"doc_id": DOC, "source_copy": {"sha256": COPY},
             "text_derivatives": [
                 {"derivative_text_sha256": ns, "pipeline_name": rb.DERIV_PIPE[0], "pipeline_version": rb.DERIV_PIPE[1]},
                 {"derivative_text_sha256": os_, "pipeline_name": rb.PAGE_OCR_PIPE[0], "pipeline_version": rb.PAGE_OCR_PIPE[1]}],
             "provenance": {"processing_history": [
                 {"seq": 1, "operation": "EXTRACT_TEXT", "outputs": [ns],
                  "note": rb.RETAINED_TAG + "native text layer unreadable (vocabulary overlap 0.05 with the page OCR)"},
                 {"seq": 2, "operation": "OCR", "outputs": [os_], "note": rb.SERVED_TAG + "whole-copy page OCR"}]}}
    gate = lambda r, rs: {"gate_id": "G06_TEXT_DERIVATIVE_VERIFIED", "result": "PASS",  # noqa: E731
                          "receipt": {"derivative_sha256": r["derivative_sha256"], "receipt_sha256": rs}}
    a2 = {"admission_id": "ADM-2", "revision": 2, "supersedes_admission_id": None, "application_eligible": True,
          "subject": {"doc_id": DOC, "source_copy_sha256": COPY}, "rule_set": rb.RULE_SET_V11, "reasons": ["relevance"],
          "gates": [gate(r1, r1s)]}
    a3 = {"admission_id": "ADM-3", "revision": 3, "supersedes_admission_id": "ADM-2", "application_eligible": True,
          "subject": {"doc_id": DOC, "source_copy_sha256": COPY}, "rule_set": rb.RULE_SET_V12,
          "reasons": ["D-3 admission revision: G06 rule 2.0 binds the served derivative"], "gates": [gate(r2, r2s)]}
    man = {"corpus_generation_id": GEN, "pinned_inputs": {
        "hf": [{"repo": "x/y", "revision": PRED["hf_revision"], "purpose": f"predecessor generation {PRED['corpus_generation_id']} (retained, unchanged)"},
               {"repo": "x/y", "revision": ORIG["hf_revision"], "purpose": f"original generation {ORIG['corpus_generation_id']} (retained, unchanged)"}],
        "tools": [{"name": "v3-streamA-route-b", "version": "1.2.0", "commit": "abcdef12", "config_sha256": cs},
                  {"name": "PyMuPDF", "version": "1.26.6", "commit": None, "config_sha256": None},
                  {"name": "MuPDF", "version": "1.26.11", "commit": None, "config_sha256": None}]}}
    return {"manifest": man, "identities": [ident], "admissions": [a2, a3],
            "receipts": {r1s: r1, r2s: r2, g7s: g7}, "configs": {cs: cfg_b},
            "texts": {ns: ("derivatives", NATIVE), os_: ("page_ocr", OCR)}}


def codes(g, **kw):
    return set(dc.check(g, **kw)["issue_counts"])


# ---------------------------------------------------------------------------------------------- positive

def test_consistent_successor_passes():
    res = dc.check(generation())
    assert res["ok"], res["issues"]
    assert res["counts"]["g06_binds_served"] == 1 and res["counts"]["binding_changed"] == 1
    assert res["counts"]["retained_derivatives"] == 1


def test_native_served_copy_needs_no_revision():
    g = generation()
    ident = g["identities"][0]
    ident["text_derivatives"] = ident["text_derivatives"][:1]
    ident["provenance"]["processing_history"] = [dict(ident["provenance"]["processing_history"][0],
                                                      note=rb.SERVED_TAG + "v7 page list")]
    g["admissions"] = g["admissions"][:1]
    res = dc.check(g)
    assert res["ok"], res["issues"]
    assert res["counts"].get("binding_changed", 0) == 0


def test_bundle_cross_check_agrees():
    g = generation()
    assert dc.check(g, bundle_served={(DOC, COPY): sha(OCR)})["ok"]


def test_g06_v2_receipt_is_contract_valid():
    g = generation()
    for r in g["receipts"].values():
        assert not schema_errors(r) and not receipts.artefact_issues(r), r["gate_id"]
        assert "extraction_library" not in r and "config" not in r


def test_extraction_runtime_entries_match_runtime():
    class M:
        VersionBind, VersionFitz = "1.26.6", "1.26.11"
    assert rb.extraction_runtime(M) == [{"name": "PyMuPDF", "version": "1.26.6", "commit": None, "config_sha256": None},
                                        {"name": "MuPDF", "version": "1.26.11", "commit": None, "config_sha256": None}]


def test_successor_id_differs_from_both_predecessors():
    p = json.dumps({"corpus_generation_id": PRED["corpus_generation_id"]}).encode()
    o = json.dumps({"corpus_generation_id": ORIG["corpus_generation_id"]}).encode()
    gid = rb.successor_generation_id(b"x", p, rb.D3_TOOL_VERSION, date=rb.D3_DATE, earlier=(o,))
    assert gid.startswith("CG-20261209-streama-c14-") and gid not in (PRED["corpus_generation_id"], ORIG["corpus_generation_id"])
    # the relabelled 1.2.1 generation never reuses the id the unpublished 1.2.0 preparation would get from the same inputs
    assert rb.D3_TOOL_VERSION == "1.2.1"
    assert gid != rb.successor_generation_id(b"x", p, "1.2.0", date="20261208", earlier=(o,))
    # 1.1.0 ids are unchanged by the new optional arguments
    assert rb.successor_generation_id(b"x", p, "1.1.0") == f"CG-20261207-streama-c14-{sha(b'x' + p + b'1.1.0')[:8]}"


def test_served_selection_rule():
    g = generation()
    assert rb.served_derivative(g["identities"][0])["pipeline_name"] == rb.PAGE_OCR_PIPE[0]
    assert dc.served_derivative(g["identities"][0]) == rb.served_derivative(g["identities"][0])


# ---------------------------------------------------------------------------------------------- negative

def test_g06_naming_non_served_derivative_is_caught():
    g = generation()
    g["admissions"] = g["admissions"][:1]                 # effective G06 still the native (rule 1.0) receipt
    assert "D3_G06_NOT_SERVED" in codes(g)


def test_served_bytes_not_hashing_to_receipt_are_caught():
    g = generation()
    os_ = sha(OCR)
    g["texts"][os_] = ("page_ocr", OCR.replace(b"dismissed", b"allowed"))
    assert "D3_SERVED_BYTES_MISMATCH" in codes(g)


def test_served_bytes_missing_are_caught():
    g = generation()
    del g["texts"][sha(OCR)]
    assert "D3_SERVED_BYTES_MISSING" in codes(g)


def test_receipt_units_not_of_served_bytes_are_caught():
    g = generation()
    r2s = g["admissions"][1]["gates"][0]["receipt"]["receipt_sha256"]
    g["receipts"][r2s]["payload"]["unit_text_sha256"] = units(NATIVE)
    assert "D3_SERVED_UNITS_MISMATCH" in codes(g)


def test_missing_native_provenance_is_caught():
    g = generation()
    hist = g["identities"][0]["provenance"]["processing_history"]
    g["identities"][0]["provenance"]["processing_history"] = [h for h in hist if h["operation"] != "EXTRACT_TEXT"]
    assert "D3_NATIVE_PROVENANCE_MISSING" in codes(g)
    g = generation()
    g["identities"][0]["provenance"]["processing_history"][0]["note"] = "v7 page list"     # no retained-why record
    assert "D3_NATIVE_PROVENANCE_MISSING" in codes(g)


def test_missing_native_bytes_are_caught():
    g = generation()
    del g["texts"][sha(NATIVE)]
    assert "D3_NATIVE_BYTES_MISSING" in codes(g)


def test_changed_binding_without_revision_record_is_caught():
    g = generation()
    g["admissions"][1]["rule_set"] = rb.RULE_SET_V11
    assert "D3_REVISION_RECORD_MISSING" in codes(g)


def test_revision_under_the_contract_wide_label_is_refused():
    """Owner decision Q2 (2026-12-09, option B): the revision must carry the producer-scoped rule set; the 1.2.0 label
    c16-admission 1.2 is no longer accepted by the checks."""
    g = generation()
    g["admissions"][1]["rule_set"] = {"id": "c16-admission", "version": "1.2"}
    assert "D3_REVISION_RECORD_MISSING" in codes(g)
    g = generation()
    g["admissions"][1]["rule_set"] = {"id": "streama-route-b-admission", "version": "1.1"}
    assert "D3_REVISION_RECORD_MISSING" in codes(g)


def test_producer_scoped_rule_set_is_used_everywhere():
    """Q2: producer, checks and comparison use the same producer-scoped id; it is schema-valid and not a C16 name."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("d3cmp", HERE.parent / "D3" / "d3_compare_generations.py")
    cmp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cmp)
    want = {"id": "streama-route-b-admission", "version": "1.2"}
    assert rb.RULE_SET_V12 == dc.RULE_SET_D3 == cmp.RULE_SET_D3 == want
    assert rb.RULE_SET_V11 == {"id": "c16-admission", "version": "1.1"}     # the predecessor's revisions, unchanged
    assert re.fullmatch(r"^[a-z0-9][a-z0-9._-]{2,63}$", want["id"])         # CORPUS_ADMISSION_SCHEMA rule_set.id


def test_g07_receipt_without_recorded_extraction_runtime_is_caught():
    g = generation()
    g["manifest"]["pinned_inputs"]["tools"] = g["manifest"]["pinned_inputs"]["tools"][:1]
    assert {"D3_EXTRACTION_RUNTIME_MISSING", "D3_G07_RUNTIME_UNRECORDED"} <= codes(g)
    g = generation()
    g["manifest"]["pinned_inputs"]["tools"] = g["manifest"]["pinned_inputs"]["tools"][:2]   # PyMuPDF without MuPDF
    assert "D3_G07_RUNTIME_UNRECORDED" in codes(g)


def test_unpinned_extraction_runtime_is_caught():
    g = generation()
    g["manifest"]["pinned_inputs"]["tools"][1]["version"] = "2.1"
    assert "D3_EXTRACTION_RUNTIME_UNPINNED" in codes(g)


def test_generation_without_predecessor_pointer_is_caught():
    g = generation()
    cs = g["manifest"]["pinned_inputs"]["tools"][0]["config_sha256"]
    cfg = json.loads(g["configs"][cs])
    del cfg["succession"]
    b = canonical.canonical_bytes(cfg)
    g["configs"] = {sha(b): b}
    g["manifest"]["pinned_inputs"]["tools"][0]["config_sha256"] = sha(b)
    for r in g["receipts"].values():
        r["config_sha256"] = sha(b)
    assert "D3_PREDECESSOR_POINTER_MISSING" in codes(g)
    g = generation()
    g["manifest"]["pinned_inputs"]["hf"] = g["manifest"]["pinned_inputs"]["hf"][1:]      # predecessor not pinned
    assert "D3_PREDECESSOR_POINTER_MISSING" in codes(g)


def test_unresolved_receipt_config_is_caught():
    g = generation()
    g["configs"] = {}
    assert "D3_RECEIPT_CONFIG_UNRESOLVED" in codes(g)


def test_bundle_disagreement_is_caught():
    assert "D3_RULE_DISAGREES_WITH_BUNDLE" in codes(generation(), bundle_served={(DOC, COPY): sha(NATIVE)})


# ---------------------------------------------------------------------------------------------- D-5 pinned inputs

def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def lf_repo(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "user.email", "test@invalid")
    _git(repo, "config", "user.name", "test")
    (repo / "reg.jsonl").write_bytes(b'{"a": 1}\n{"b": 2}\n')
    _git(repo, "add", "reg.jsonl")
    _git(repo, "commit", "-q", "-m", "x")
    return repo, _git(repo, "rev-parse", "HEAD")


def test_pinned_input_reads_the_blob_not_the_working_tree(lf_repo):
    repo, commit = lf_repo
    (repo / "reg.jsonl").write_bytes(b'{"a": 1}\r\n{"b": 2}\r\n')      # a CRLF working-tree rendering
    assert rb.pinned_input(repo, commit, "reg.jsonl") == b'{"a": 1}\n{"b": 2}\n'


def test_pinned_input_from_crlf_working_tree_is_refused(lf_repo):
    repo, commit = lf_repo
    (repo / "reg.jsonl").write_bytes(b'{"a": 1}\r\n{"b": 2}\r\n')
    with pytest.raises(SystemExit, match="differs from its git blob"):
        rb.pinned_input(repo, commit, "reg.jsonl", given=str(repo / "reg.jsonl"))


def test_pinned_input_equal_file_is_accepted(lf_repo):
    repo, commit = lf_repo
    assert rb.pinned_input(repo, commit, "reg.jsonl", given=str(repo / "reg.jsonl")) == b'{"a": 1}\n{"b": 2}\n'


def test_image_ocr_summary_crlf_binding_only_in_d3_mode(tmp_path):
    reg = b'{"copy_sha256": "x", "image_sequence": 1, "image_sha256": "y", "ocr_derivative_sha256": null}\n'
    summ = json.dumps({"register_sha256": sha(rb.crlf(reg)), "configuration": {}}).encode()
    with pytest.raises(SystemExit):
        rb.load_image_ocr("git:r", "git:s", str(tmp_path), register_bytes=reg, summary_bytes=summ)
    rows, _cfg, rbytes, _t = rb.load_image_ocr("git:r", "git:s", str(tmp_path), register_bytes=reg, summary_bytes=summ,
                                               accept_crlf_binding=True)
    assert rbytes == reg and len(rows) == 1


def test_pinned_registers_are_byte_exact_in_this_checkout():
    """D-5 -text: the working tree holds the committed blob bytes of every pinned register."""
    head = _git(REPO, "rev-parse", "HEAD")
    for path in rb.PINNED_REPO_INPUTS.values():
        assert (REPO / path).read_bytes() == rb.git_blob(REPO, head, path), path


def test_producer_requirements_pin_pymupdf():
    req = (HERE / "requirements-producer.txt").read_text(encoding="utf-8")
    assert "pymupdf==1.26.6" in req.lower()


# ---------------------------------------------------------------------------------------------- the real generation

@pytest.mark.skipif(not os.environ.get("D3_STAGE"), reason="set D3_STAGE to a built D-3 successor stage")
def test_real_successor_stage():
    res = dc.check(dc.load_stage(Path(os.environ["D3_STAGE"])))
    assert res["ok"], res["issue_counts"]
    assert res["counts"]["eligible"] == 1069 and res["counts"]["binding_changed"] == 113
