"""R11 metadata overlays (owner decision 2026-12-17): a committed, spec-pinned register of field corrections, applied in
S2 only to the exact source copy and only while the record still holds the row's original value; status, applicability
and authority are never overlaid; refusals are reported, never silent."""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from mimamsa_contract.restricted import load_register
from mimamsa_kbuild import REPO, metadata_overlays as mo, real_corpus, stages
from mimamsa_kbuild.cli import make_context
from mimamsa_kbuild.errors import BuildRefused
from test_f2_truncation import _canonical

SPECS = REPO / "app" / "kbuild" / "specs"
REGISTER = REPO / mo.CONFIG[1]
V = "AI_READ_FROM_HELD_COPY_NOT_LEGAL_VALIDATION"


def _row(doc_id, sha, field="title", orig=None, new="A corrected title", page=1):
    return {"doc_id": doc_id, "source_copy_sha256": sha, "field": field, "original_value": orig, "overlay_value": new,
            "evidence": {"page": page, "printed": "printed words"}, "verification": V, "value_basis": "PRINTED"}


def _reg(rows):
    return {"record_kind": mo.RECORD_KIND, "format": mo.FORMAT, "owner_decision": "test",
            "rows": sorted(rows, key=lambda r: (r["doc_id"], r["field"]))}


def _ovl(rows):
    return mo.parse(json.dumps(_reg(rows)).encode())


def _convert(files, doc_ids, overlays=None):
    plan = {"canonical": {"repo": "owner/fixture-corpus", "revision": "008d447011808d3d3f9095b0dbf14125002d1642",
                          "layout": "HF_CANONICAL_V1", "doc_ids": doc_ids, "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    return real_corpus.convert_canonical(plan, files.get, lambda n: str(REPO / local[n]), register=load_register(),
                                         v7_shas=set(), overlays=overlays)


def _docs(out):
    return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/documents.jsonl"].decode().splitlines() if x)}


@pytest.fixture(scope="module")
def corpus(mirror):
    files, rows = _canonical(mirror)
    ids = [r["doc_id"] for r in rows]
    a = rows[0]
    meta = json.loads(files[f"data/meta/{a['doc_id']}.json"])
    return {"files": files, "ids": ids, "did": a["doc_id"], "sha": a["source_copy"]["sha256"], "meta": meta,
            "base": _convert(files, ids)}


def test_row_applies_to_the_exact_copy_while_the_original_value_holds(corpus):
    did, sha, meta = corpus["did"], corpus["sha"], corpus["meta"]
    out, rep = _convert(corpus["files"], corpus["ids"], _ovl([_row(did, sha, "title", meta.get("title"))]))
    assert _docs(out)[did]["title"] == "A corrected title"
    assert [(x["doc_id"], x["field"], x["to"]) for x in rep["metadata_overlays_applied"]] == [(did, "title", "A corrected title")]
    assert rep["metadata_overlays_not_applied"] == [] and rep["metadata_overlays"]["applied"] == 1
    base = _docs(corpus["base"][0])
    changed = {k for k in base if base[k] != _docs(out)[k]}
    assert changed == {did}                                          # every other record unchanged
    new = _docs(out)[did]
    assert {k for k in base[did] if base[did][k] != new[k]} <= {"title", "field_origin"}   # only the overlaid field
    assert new["field_origin"]["title"] == "llm"                     # AI-read correction: never shown as human or crawler


def test_other_copy_or_changed_value_is_not_applied_and_is_reported(corpus):
    did, sha, meta = corpus["did"], corpus["sha"], corpus["meta"]
    other = hashlib.sha256(b"another copy").hexdigest()
    out, rep = _convert(corpus["files"], corpus["ids"], _ovl([_row(did, other, "title", meta.get("title"))]))
    assert _docs(out)[did] == _docs(corpus["base"][0])[did]
    assert rep["metadata_overlays_not_applied"] == [{"doc_id": did, "field": "title", "reason": "SOURCE_COPY_DIFFERS"}]
    out, rep = _convert(corpus["files"], corpus["ids"], _ovl([_row(did, sha, "title", "a value the record does not hold")]))
    assert _docs(out)[did] == _docs(corpus["base"][0])[did]
    assert rep["metadata_overlays_not_applied"] == [{"doc_id": did, "field": "title", "reason": "ORIGINAL_VALUE_DIFFERS"}]
    out, rep = _convert(corpus["files"], corpus["ids"], _ovl([_row("not-selected-doc", sha)]))
    assert rep["metadata_overlays"]["not_reached"] == [{"doc_id": "not-selected-doc", "field": "title"}]


def test_without_a_register_nothing_changes(corpus):
    out, rep = _convert(corpus["files"], corpus["ids"], None)
    assert not any(k.startswith("metadata_overlays") for k in rep) and rep == corpus["base"][1]
    assert out["v1/data/documents.jsonl"] == corpus["base"][0]["v1/data/documents.jsonl"]


def test_apply_does_not_mutate_the_input_and_records_provenance():
    reg = _ovl([_row("d", "a" * 64, "number", None, "S.R.O. 1(E)")])
    meta = {"doc_id": "d", "number": None, "field_provenance": {"title": "human"}}
    before = copy.deepcopy(meta)
    new, applied, refused = reg.apply(meta, "d", "a" * 64)
    assert meta == before and new["number"] == "S.R.O. 1(E)" and new["field_provenance"] == {"title": "human", "number": "llm"}
    assert refused == [] and applied[0]["evidence"]["page"] == 1


@pytest.mark.parametrize("label,mutate", [
    ("status is never overlaid", lambda r: r["rows"][0].update(field="status")),
    ("applicability is never overlaid", lambda r: r["rows"][0].update(field="status_note")),
    ("bad date", lambda r: r["rows"][0].update(field="issue_date", overlay_value="12 June 2023")),
    ("bad doc_type", lambda r: r["rows"][0].update(field="doc_type", overlay_value="letter")),
    ("no evidence page", lambda r: r["rows"][0]["evidence"].pop("page")),
    ("no change", lambda r: r["rows"][0].update(original_value="same", overlay_value="same")),
    ("unknown verification", lambda r: r["rows"][0].update(verification="LEGALLY_VALIDATED")),
    ("duplicate pair", lambda r: r["rows"].append(copy.deepcopy(r["rows"][0]))),
    ("extra key", lambda r: r["rows"][0].update(status="in_force")),
    ("no owner decision", lambda r: r.update(owner_decision="")),
    ("unknown value basis", lambda r: r["rows"][0].update(value_basis="GUESSED")),
    ("description outside title", lambda r: r["rows"][0].update(field="number", value_basis="DESCRIPTIVE_FROM_PRINTED_TEXT")),
])
def test_malformed_register_refuses(label, mutate):
    reg = _reg([_row("doc-a", "a" * 64), _row("doc-b", "b" * 64, page=[1, 3])])
    assert mo.issues(reg) == []
    mutate(reg)
    with pytest.raises(BuildRefused) as exc:
        mo.parse(json.dumps(reg).encode())
    assert exc.value.code == "BUILD_OVERLAY_REGISTER", label


def _spec_with(pin):
    spec = json.loads((SPECS / "mkr3d-0b5b2384.spec.json").read_text(encoding="utf-8"))
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": pin, "name": mo.TOOL, "version": "1"})
    return spec


def test_register_hash_mismatch_and_missing_pin_refuse(tmp_path):
    data = REGISTER.read_bytes()
    good = hashlib.sha256(data).hexdigest()
    assert mo.load_pinned(_spec_with(good), REPO).sha256 == good
    with pytest.raises(BuildRefused) as exc:
        mo.load_pinned(_spec_with("0" * 64), REPO)
    assert exc.value.code == "BUILD_PIN_MISMATCH"
    for bad in (None, "", "not-a-sha"):
        with pytest.raises(BuildRefused) as exc:
            mo.load_pinned(_spec_with(bad), REPO)
        assert exc.value.code == "BUILD_INPUT_UNPINNED"
    with pytest.raises(BuildRefused) as exc:
        mo.load_pinned(_spec_with(good), tmp_path / "empty")
    assert exc.value.code == "BUILD_INPUT_MISSING"
    assert mo.load_pinned(json.loads((SPECS / "mkr3d-0b5b2384.spec.json").read_text(encoding="utf-8")), REPO) is None


def test_tampered_register_refuses_at_s0_and_s1(tmp_path, mirror, monkeypatch):
    from conftest import load_spec
    spec = load_spec()
    good = hashlib.sha256(REGISTER.read_bytes()).hexdigest()
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": good, "name": mo.TOOL, "version": "1"})
    ctx = make_context(spec, tmp_path / "out", mirror, None, None, apply=False)
    assert stages.context_issues(ctx) == []
    inv, _ = stages.collect_inventory(ctx, dry_run=True)
    (rec,) = [x for x in inv["local_inputs"] if x["name"] == mo.CONFIG[0]]
    assert rec["path"] == mo.CONFIG[1] and rec["sha256"] == good
    tampered = tmp_path / "metadata_overlays.json"
    tampered.write_bytes(REGISTER.read_bytes() + b" ")
    monkeypatch.setattr(mo, "CONFIG", (mo.CONFIG[0], str(tampered)))
    assert [i["code"] for i in stages.context_issues(ctx)] == ["BUILD_PIN_MISMATCH"]
    with pytest.raises(BuildRefused) as exc:
        stages.collect_inventory(ctx, dry_run=True)
    assert exc.value.code == "BUILD_PIN_MISMATCH" and exc.value.stage == "S1"


def test_committed_register():
    data = REGISTER.read_bytes()
    assert b"\r\n" not in data
    reg = mo.parse(data)
    assert len(reg.rows) == 28 and len({r["doc_id"] for r in reg.rows}) == 7
    assert {r["field"] for r in reg.rows} <= mo.FIELDS and not {r["field"] for r in reg.rows} & {"status", "status_note"}
    assert all(r["verification"] == V for r in reg.rows)
    desc = {r["doc_id"] for r in reg.rows if r["value_basis"] == "DESCRIPTIVE_FROM_PRINTED_TEXT"}
    assert len(desc) == 5 and all(r["field"] == "title" for r in reg.rows if r["value_basis"] == "DESCRIPTIVE_FROM_PRINTED_TEXT")
    for r in reg.rows:   # authority evidence quotes the printed ministry heading
        if r["field"] == "issuing_authority":
            assert "MINISTRY" in r["evidence"]["printed"]
    sel = set((SPECS / "mkr3d-0b5b2384.doc-ids.txt").read_text(encoding="utf-8").split())
    assert {r["doc_id"] for r in reg.rows} <= sel


def test_a_row_for_a_copy_dropped_before_conversion_is_not_reached(corpus):
    # Codex review (PR 146): the original is missing, so the copy is dropped; its row must not be reported as applied
    did, sha, meta = corpus["did"], corpus["sha"], corpus["meta"]
    files = {k: v for k, v in corpus["files"].items() if not (k == meta.get("raw_path"))}
    assert len(files) == len(corpus["files"]) - 1
    out, rep = _convert(files, corpus["ids"], _ovl([_row(did, sha, "title", meta.get("title"))]))
    assert did not in _docs(out) and {"doc_id": did, "reason": "ORIGINAL_NOT_FETCHED_OR_HASH"} in rep["dropped"]
    assert rep["metadata_overlays_applied"] == [] and rep["metadata_overlays"]["applied"] == 0
    assert rep["metadata_overlays"]["not_reached"] == [{"doc_id": did, "field": "title"}]


def test_an_overlaid_doc_type_keeps_its_ai_origin_on_the_record(corpus):
    # Codex review (PR 146): document_record's allowlist omits doc_type; an overlaid doc_type still records "llm"
    did, sha, meta = corpus["did"], corpus["sha"], corpus["meta"]
    new_type = "regulations" if meta.get("doc_type") != "regulations" else "rules"
    row = dict(_row(did, sha, "doc_type", meta.get("doc_type"), new_type), value_basis="CLASSIFIED_FROM_PRINTED_TITLE")
    out, rep = _convert(corpus["files"], corpus["ids"], _ovl([row]))
    d = _docs(out)[did]
    assert d["doc_type"] == new_type and d["field_origin"]["doc_type"] == "llm"
    # records without an overlaid doc_type carry no doc_type origin (unchanged)
    assert all("doc_type" not in x["field_origin"] for k, x in _docs(out).items() if k != did)
