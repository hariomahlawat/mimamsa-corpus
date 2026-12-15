"""R2 held copies (owner decision 2026-12-10, "Recover, hold the rest"): the 23 release originals MuPDF must repair are
held out of the release through a reviewed, committed, spec-pinned register (app/kbuild/config/held_copies.json,
tool mimamsa_kbuild.held_copies), consumed at S2. Planted negatives:

- a held (doc_id, sha256) is not converted, not bundled and is recorded with its reason;
- a different sha256 of the same doc_id is converted and bundled (a recovered copy flows through);
- an UNLISTED repaired-xref PDF is never held: it is converted and bundled unchanged, so it still reaches the gate;
- a register that does not hash to the spec pin, a tool named without a pin, or a malformed register refuses (S0/S1);
- the committed register and the mkr2e spec agree, and the mkr2d spec (no pin) holds nothing.
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from mimamsa_contract.restricted import load_register
from mimamsa_kbuild import REPO, held_copies as hc, pdf_completeness as pc, real_corpus, stages
from mimamsa_kbuild.cli import make_context
from mimamsa_kbuild.errors import BuildRefused
from test_f2_truncation import _canonical, _complete_update, _pages, _replace_original, _sha

SPECS = REPO / "app" / "kbuild" / "specs"
REGISTER = REPO / hc.CONFIG[1]
REASON = "HELD_SOURCE_DAMAGED_REPAIRED_XREF"
HELD_V1_SHA = "fcf582af7ca52bccf49fe7001f6c4d45834843d6410a5bea2ba9441652b01573"   # the 23-entry register (mkr2e/mkr2f)


def _entry(doc_id: str, sha: str, n: int = 1000, complete=None) -> dict:
    return {"doc_id": doc_id, "sha256": sha, "bytes": n, "page_count_claimed": 1, "source_url": "https://example.invalid/x.pdf",
            "completeness_recorded": "NOT_CHECKED", "reason": REASON,
            "disposition": "COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS" if complete else "HELD_PENDING_RECOVERY",
            "evidence": ["test evidence"], "complete_copy": complete, "recovery": "test recovery pathway"}


def _reg(entries: list[dict]) -> dict:
    return {"record_kind": hc.RECORD_KIND, "format": hc.FORMAT, "owner_decision": "test", "matching": "exact", "scope": "test",
            "entries": sorted(entries, key=lambda e: e["doc_id"])}


def _held(entries: list[dict]) -> hc.HeldRegister:
    return hc.parse(json.dumps(_reg(entries)).encode())


def _repaired_xref(base: bytes) -> bytes:
    """`base` with a complete incremental update whose final startxref points past the end of the file (the shape of
    hc-delhi-2010-w-p-c-274-2009: every object and xref entry present, the last startxref wrong): PDFium opens it,
    MuPDF must repair the xref."""
    b = _complete_update(base)
    i, j = b.rfind(b"startxref"), b.rfind(b"%%EOF")
    return b[:i] + b"startxref\n%d\n%%%%EOF\n" % (int(b[i + 9:j]) + 8194)


def _convert(files: dict, doc_ids: list[str], held=None):
    plan = {"canonical": {"repo": "owner/fixture-corpus", "revision": "008d447011808d3d3f9095b0dbf14125002d1642",
                          "layout": "HF_CANONICAL_V1", "doc_ids": doc_ids, "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    return real_corpus.convert_canonical(plan, files.get, lambda n: str(REPO / local[n]), register=load_register(),
                                         v7_shas=set(), held=held)


def _docs(out) -> dict:
    return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/documents.jsonl"].decode().splitlines() if x)}


@pytest.fixture(scope="module")
def corpus(mirror):
    files, rows = _canonical(mirror)
    ids = [r["doc_id"] for r in rows]
    a, b = rows[0], rows[1]
    a_sha = a["source_copy"]["sha256"]
    b_old = b["source_copy"]["sha256"]
    b_bytes = _repaired_xref(files[f"data/raw/syn/{b_old}.pdf"])
    files = _replace_original(files, b_old, b_bytes)
    base_out, base_rep = _convert(files, ids)
    return {"files": files, "ids": ids, "a": (a["doc_id"], a_sha), "b": (b["doc_id"], _sha(b_bytes), b_bytes),
            "base": (base_out, base_rep)}


# ------------------------------------------------------------------------------------------------ S2 behaviour

def test_held_sha_is_not_bundled_and_is_recorded(corpus):
    did, sha = corpus["a"]
    out, rep = _convert(corpus["files"], corpus["ids"], _held([_entry(did, sha)]))
    assert did not in _docs(out) and f"v1/originals/{sha}.pdf" not in out and f"v1/text/{did}.txt" not in out
    assert rep["held"] == [{"doc_id": did, "sha256": sha, "bytes": 1000, "reason": REASON, "disposition": "HELD_PENDING_RECOVERY",
                            "complete_copy_sha256": None}]
    assert rep["held_by_reason"] == {REASON: 1} and rep["dropped"] == []
    assert rep["converted"] == len(corpus["ids"]) - 1 and rep["selected"] == len(corpus["ids"])
    assert rep["held_register"]["matched"] == 1 and rep["held_register"]["not_matched"] == []
    assert did.encode() not in out["v1/data/candidates.jsonl"] and did.encode() not in out["v1/data/derived_text.jsonl"]
    # every other document is byte-identical to the conversion without a register
    base = _docs(corpus["base"][0])
    held = _docs(out)
    assert set(base) - set(held) == {did}
    assert all(base[k] == held[k] for k in held)


def test_other_sha_of_the_same_doc_id_is_bundled(corpus):
    did, sha = corpus["a"]
    other = hashlib.sha256(b"a recovered copy has other bytes").hexdigest()
    assert other != sha
    out, rep = _convert(corpus["files"], corpus["ids"], _held([_entry(did, other)]))
    assert did in _docs(out) and f"v1/originals/{sha}.pdf" in out
    assert rep["held"] == [] and rep["held_by_reason"] == {} and rep["converted"] == len(corpus["ids"])
    assert rep["held_register"]["matched"] == 0 and rep["held_register"]["not_matched"] == [{"doc_id": did, "sha256": other}]
    # same sha under another doc_id is not held either (the pair is exact)
    out2, rep2 = _convert(corpus["files"], corpus["ids"], _held([_entry("some-other-doc", sha)]))
    assert did in _docs(out2) and rep2["held"] == []


def test_unlisted_repaired_pdf_is_not_silently_held(corpus):
    did_a, sha_a = corpus["a"]
    did_b, sha_b, data = corpus["b"]
    assert (_pages(data) or 0) >= 1                                 # PDFium opens it: not dropped as unopenable
    r = pc.classify(data)
    assert r["class"] == pc.UNDETERMINED and r["follows"] == "STARTXREF_BEYOND_REVISION"
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        assert doc.is_repaired                                      # what the corrected gate reads as UNVERIFIED
    finally:
        doc.close()
    out, rep = _convert(corpus["files"], corpus["ids"], _held([_entry(did_a, sha_a)]))
    assert did_b in _docs(out) and out[f"v1/originals/{sha_b}.pdf"] == sha_b    # bundled: it reaches the gate
    assert [x["doc_id"] for x in rep["held"]] == [did_a]
    assert did_b in {x["doc_id"] for x in rep["pdf_completeness_undetermined_not_flagged"]}
    assert _docs(out)[did_b] == _docs(corpus["base"][0])[did_b]                # record unchanged by the register


def test_without_a_register_nothing_changes(corpus):
    out, rep = _convert(corpus["files"], corpus["ids"], None)
    base_out, base_rep = corpus["base"]
    assert "held" not in rep and "held_register" not in rep and rep == base_rep
    assert out["v1/data/documents.jsonl"] == base_out["v1/data/documents.jsonl"]


def test_complete_copy_mapping_does_not_merge_identities(corpus):
    did, sha = corpus["a"]
    other_ids = sorted(set(corpus["ids"]) - {did})[:2]
    cc = {"sha256": hashlib.sha256(b"complete").hexdigest(), "bytes": 9, "pages": 1, "served_under_doc_ids": other_ids,
          "evidence": ["byte prefix"]}
    out, rep = _convert(corpus["files"], corpus["ids"], _held([_entry(did, sha, complete=cc)]))
    assert rep["held"][0]["disposition"] == "COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS"
    assert rep["held"][0]["complete_copy_sha256"] == cc["sha256"]
    docs = _docs(out)
    assert did not in docs and all(d in docs for d in other_ids)                 # the others stay, under their own ids
    assert all(docs[d]["doc_id"] == d for d in other_ids)


# ------------------------------------------------------------------------------------------------ register checks

@pytest.mark.parametrize("label,mutate,code", [
    ("bad reason", lambda r: r["entries"][0].update(reason="HELD_BECAUSE"), "reason must be one of"),
    ("bad sha", lambda r: r["entries"][0].update(sha256="ABC"), "sha256 must be lower-case 64-hex"),
    ("no evidence", lambda r: r["entries"][0].update(evidence=[]), "evidence must be a non-empty list"),
    ("no recovery", lambda r: r["entries"][0].update(recovery=" "), "recovery must state"),
    ("extra key", lambda r: r["entries"][0].update(note="x"), "keys must be exactly"),
    ("duplicate doc_id", lambda r: r["entries"].append(copy.deepcopy(r["entries"][0])), "each doc_id listed once"),
    ("unsorted", lambda r: r["entries"].reverse(), "sorted by doc_id"),
    ("wrong kind", lambda r: r.update(record_kind="other"), "not a mimamsa-kbuild-held-copies/1 register"),
    ("no owner decision", lambda r: r.update(owner_decision=""), "owner_decision"),
    ("complete copy under the same doc_id", lambda r: r["entries"][0].update(
        disposition="COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS",
        complete_copy={"sha256": "c" * 64, "served_under_doc_ids": [r["entries"][0]["doc_id"]], "evidence": ["x"]}),
     "identities are not merged"),
    ("complete copy held itself", lambda r: r["entries"][0].update(
        disposition="COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS",
        complete_copy={"sha256": r["entries"][1]["sha256"], "served_under_doc_ids": ["z"], "evidence": ["x"]}),
     "may not itself be held"),
    ("pending with a complete copy", lambda r: r["entries"][0].update(
        complete_copy={"sha256": "c" * 64, "served_under_doc_ids": ["z"], "evidence": ["x"]}), "complete_copy must be null"),
])
def test_malformed_register_refuses(label, mutate, code):
    reg = _reg([_entry("doc-a", "a" * 64), _entry("doc-b", "b" * 64)])
    mutate(reg)
    with pytest.raises(BuildRefused) as exc:
        hc.parse(json.dumps(reg).encode())
    assert exc.value.code == "BUILD_HELD_REGISTER" and code in json.dumps(exc.value.as_dict()), label


def _spec_with(pin):
    spec = json.loads((SPECS / "mkr2d-0be2b74d.spec.json").read_text(encoding="utf-8"))
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": pin, "name": hc.TOOL, "version": "1"})
    return spec


def test_register_hash_mismatch_and_missing_pin_refuse(tmp_path):
    data = REGISTER.read_bytes()
    good = hashlib.sha256(data).hexdigest()
    assert hc.load_pinned(_spec_with(good), REPO).sha256 == good
    with pytest.raises(BuildRefused) as exc:                     # the spec pins other bytes (tampered register)
        hc.load_pinned(_spec_with("0" * 64), REPO)
    assert exc.value.code == "BUILD_PIN_MISMATCH"
    for bad in (None, "", "not-a-sha"):                           # tool named without a usable pin
        with pytest.raises(BuildRefused) as exc:
            hc.load_pinned(_spec_with(bad), REPO)
        assert exc.value.code == "BUILD_INPUT_UNPINNED"
    # a one-byte edit of the committed register no longer matches its pin
    (tmp_path / hc.CONFIG[1]).parent.mkdir(parents=True)
    (tmp_path / hc.CONFIG[1]).write_bytes(data.replace(b'"bytes": 222609', b'"bytes": 222608'))
    with pytest.raises(BuildRefused) as exc:
        hc.load_pinned(_spec_with(good), tmp_path)
    assert exc.value.code == "BUILD_PIN_MISMATCH"
    with pytest.raises(BuildRefused) as exc:                     # pinned but absent
        hc.load_pinned(_spec_with(good), tmp_path / "empty")
    assert exc.value.code == "BUILD_INPUT_MISSING"


def test_tampered_register_refuses_at_s0_and_s1(tmp_path, mirror, monkeypatch):
    """The fixture spec plus a held pin: S0 (context checks) and S1 (inventory) accept the pinned register and refuse
    one whose bytes differ from the pin."""
    from conftest import load_spec
    spec = load_spec()
    good = hashlib.sha256(REGISTER.read_bytes()).hexdigest()
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": good, "name": hc.TOOL, "version": "1"})
    ctx = make_context(spec, tmp_path / "out", mirror, None, None, apply=False)
    assert stages.context_issues(ctx) == []
    inv, _ = stages.collect_inventory(ctx, dry_run=True)
    (rec,) = [x for x in inv["local_inputs"] if x["name"] == hc.CONFIG[0]]
    assert rec["path"] == hc.CONFIG[1] and rec["sha256"] == good           # bound into the S1 inventory
    tampered = tmp_path / "held_copies.json"
    tampered.write_bytes(REGISTER.read_bytes() + b" ")
    monkeypatch.setattr(hc, "CONFIG", (hc.CONFIG[0], str(tampered)))      # an absolute path wins over the repo root
    assert [i["code"] for i in stages.context_issues(ctx)] == ["BUILD_PIN_MISMATCH"]
    with pytest.raises(BuildRefused) as exc:
        stages.collect_inventory(ctx, dry_run=True)
    assert exc.value.code == "BUILD_PIN_MISMATCH" and exc.value.stage == "S1"


# ------------------------------------------------------------------------------------------------ committed inputs

def test_committed_register_and_specs():
    data = REGISTER.read_bytes()
    reg = hc.parse(data)
    assert b"\r\n" not in data                                    # hash-pinned bytes: LF on every checkout (-text)
    iso = [e for e in reg.entries if e["reason"] == "HELD_NOT_MILITARY_LAW_ITEM_REVIEWED"]
    # owner 2026-12-15 "Isolate them" (106, Fable increment6 3cc4c36b) and "Isolate the 94 too" (Fable increment7 5fa0874b), "Isolate the 24" (increment8 66ee734b)
    assert len(iso) == 224 and {e["disposition"] for e in iso} == {"ISOLATED_BY_OWNER_DECISION"}
    assert all(e["complete_copy"] is None and e["doc_id"].startswith(("hc-", "sc-")) for e in iso)
    reg.entries = [e for e in reg.entries if e not in iso]
    assert len(reg.entries) == 23 and {e["reason"] for e in reg.entries} == {REASON}
    disp = [e["disposition"] for e in reg.entries]
    assert disp.count("COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS") == 9 and disp.count("HELD_PENDING_RECOVERY") == 14
    assert {e["complete_copy"]["sha256"] for e in reg.entries if e["complete_copy"]} == {
        "ce55eaab30f497c4d5e55f8af4d6f074ddca2789971d438a2467c772ae541e06",
        "e1eafb46003e5324578fe7f60d20008d799b11852d7a60388ad5d2e29d8d8eba"}
    assert sum(e["completeness_recorded"] == "TRUNCATED_AT_SOURCE" for e in reg.entries) == 22
    selection = set((SPECS / "mkr2-2a9eeef4.doc-ids.txt").read_text(encoding="utf-8").split())
    assert all(e["doc_id"] in selection for e in reg.entries)
    for e in reg.entries:
        if e["complete_copy"]:
            assert set(e["complete_copy"]["served_under_doc_ids"]) <= selection
            assert not set(e["complete_copy"]["served_under_doc_ids"]) & {x["doc_id"] for x in reg.entries}
    # register v2 (2026-12-15): the 23 + 106 isolated; mkr2g pins it, earlier specs keep the 23-entry pin and refuse it
    assert hc.load_pinned(json.loads((SPECS / "mkr2g-0be2b74d.spec.json").read_text(encoding="utf-8")), REPO).sha256 == hashlib.sha256(data).hexdigest()
    new = json.loads((SPECS / "mkr2e-0be2b74d.spec.json").read_text(encoding="utf-8"))
    old = json.loads((SPECS / "mkr2d-0be2b74d.spec.json").read_text(encoding="utf-8"))
    assert next(t["config_sha256"] for t in new["inputs"]["tools"] if t["name"] == hc.TOOL) == HELD_V1_SHA
    with pytest.raises(BuildRefused) as ei:
        hc.load_pinned(new, REPO)
    assert ei.value.code == "BUILD_PIN_MISMATCH"
    assert hc.load_pinned(old, REPO) is None
    # the only differences: ids and the new tool pin (same plan, selection, generations, register, resources)
    # R2 G4 (2026-12-10, owner-approved): the fetch plan pin moved from mkr2d-0be2b74d.fetch.json to
    # mkr2e-0be2b74d.fetch.json, which differs from it only by `name` and `canonical.reconcile_inputs` (asserted here)
    a, b = copy.deepcopy(new), copy.deepcopy(old)
    pins = {}
    for s, tag in ((a, "new"), (b, "old")):
        for k in ("build_id", "output_dir"):
            s.pop(k)
        s["release"].pop("release_id")
        pins[tag] = next(t["config_sha256"] for t in s["inputs"]["tools"] if t["name"] == real_corpus.PLAN_TOOL)
        s["inputs"]["tools"] = [t for t in s["inputs"]["tools"] if t["name"] != real_corpus.PLAN_TOOL]
    a["inputs"]["tools"] = [t for t in a["inputs"]["tools"] if t["name"] != hc.TOOL]
    assert a == b
    old_plan, new_plan = (SPECS / "mkr2d-0be2b74d.fetch.json").read_bytes(), (SPECS / "mkr2e-0be2b74d.fetch.json").read_bytes()
    assert pins == {"old": hashlib.sha256(old_plan).hexdigest(), "new": hashlib.sha256(new_plan).hexdigest()}
    op, np_ = json.loads(old_plan), json.loads(new_plan)
    assert np_["canonical"].pop("reconcile_inputs")["prefixes"] == list(real_corpus.RECONCILE_PREFIXES)
    op.pop("name"), np_.pop("name")
    assert op == np_
    assert new["release"]["release_id"].endswith("-" + pins["new"][:8])
