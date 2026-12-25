"""CQ-1 completeness register: a reviewed, committed, spec-pinned register (app/kbuild/config/completeness_register.json,
tool mimamsa_kbuild.completeness_register) lets S2 set v1 `source_copy.completeness` to COMPLETE for exact source
copies, and only when this build's own measurements agree. Planted negatives:

- no pin: the conversion (records and report) is byte-identical to the conversion without the register;
- a listed (doc_id, sha256) with the listed bytes and page count whose F-2 class is COMPLETE_TAIL becomes COMPLETE and
  is listed under `completeness_established`; every other record is unchanged;
- listed with another sha256, other bytes, another page count, or F-2 UNDETERMINED / TRAILING_DATA: the record keeps
  NOT_CHECKED and the miss is listed under `completeness_register_not_applied` with its reason;
- listed and F-2 TRUNCATED: TRUNCATED_AT_SOURCE (F-2 wins), and the miss is reported;
- a malformed register, a register that does not hash to the pin, a tool named without a pin, or a pinned register
  that is missing refuses (S0/S1/S2);
- the committed register and the mkr2f spec agree; the mkr2e spec (no pin) establishes nothing.
"""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from mimamsa_contract.restricted import load_register
from mimamsa_kbuild import REPO, completeness_register as cr, pdf_completeness as pc, real_corpus, stages
from mimamsa_kbuild.cli import make_context
from mimamsa_kbuild.errors import BuildRefused
from test_f2_truncation import _canonical, _replace_original, _sha, _signed_update_cut

SPECS = REPO / "app" / "kbuild" / "specs"
REGISTER = REPO / cr.CONFIG[1]
REGISTER_SHA = "21b41146fff1c30d2a4f546668f3fb65e35230e3f8c845f021d3525307d1a697"   # v3.2: v3 less 88 + 10 isolated by owner decisions 2026-12-15
REGISTER_V1_SHA = "2fb7143b795b39484f20a244f6fa8e38e703ff534196615ff23a25557a03c214"  # v1 (68), pinned by mkr2f; built at befeddee
EVIDENCE = REPO / "app" / "kbuild" / "config" / "completeness_evidence.jsonl"
CLASS = "J_JUDGMENT_PAGE_I_OF_N"


def _entry(doc_id: str, sha: str, nbytes: int, pages: int, cls: str = CLASS) -> dict:
    return {"doc_id": doc_id, "sha256": sha, "bytes": nbytes, "page_count": pages, "qualification_class": cls,
            "f2_class_required": "COMPLETE_TAIL", "evidence_row_sha256": hashlib.sha256(doc_id.encode()).hexdigest()}


def _reg(entries: list[dict]) -> dict:
    return {"record_kind": cr.RECORD_KIND, "format": cr.FORMAT, "method": "CQ-1", "method_version": "1.0.0",
            "owner_decision": "test", "source_generation": "test-generation", "evidence_file": "test.jsonl",
            "evidence_file_sha256": "e" * 64, "effect": "test", "entries": sorted(entries, key=lambda e: e["doc_id"])}


def _est(entries: list[dict]) -> cr.CompletenessRegister:
    return cr.parse(json.dumps(_reg(entries)).encode())


def _convert(files: dict, doc_ids: list[str], established=None):
    plan = {"canonical": {"repo": "owner/fixture-corpus", "revision": "008d447011808d3d3f9095b0dbf14125002d1642",
                          "layout": "HF_CANONICAL_V1", "doc_ids": doc_ids, "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    return real_corpus.convert_canonical(plan, files.get, lambda n: str(REPO / local[n]), register=load_register(),
                                         v7_shas=set(), established=established)


def _docs(out) -> dict:
    return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/documents.jsonl"].decode().splitlines() if x)}


@pytest.fixture(scope="module")
def corpus(mirror):
    """Fixture corpus with: `ok` unchanged (F-2 COMPLETE_TAIL), `trunc` cut inside an appended revision (TRUNCATED),
    `trail` with junk after a complete file (TRAILING_DATA) and `und` padded so MuPDF must repair it (UNDETERMINED)."""
    files, rows = _canonical(mirror)
    ids = [r["doc_id"] for r in rows]
    assert len(rows) >= 4
    ok, trunc, trail, und = rows[0], rows[1], rows[2], rows[3]
    raw = lambda r: files[f"data/raw/syn/{r['source_copy']['sha256']}.pdf"]  # noqa: E731
    mutated = {"trunc": (trunc, _signed_update_cut(raw(trunc), 6000)),
               "trail": (trail, raw(trail) + b"\r\n<html>proxy notice</html>\n" * 80),
               "und": (und, raw(und) + b"\x00" * 4096)}
    for r, data in mutated.values():
        files = _replace_original(files, r["source_copy"]["sha256"], data)
    base_out, base_rep = _convert(files, ids)
    docs = _docs(base_out)
    copies = {k: (r["doc_id"], _sha(d)) for k, (r, d) in mutated.items()}
    copies["ok"] = (ok["doc_id"], ok["source_copy"]["sha256"])
    # the build's own measurements of each copy (bytes and opened page count, as recorded in source_copy)
    meas = {k: (did, sha, docs[did]["source_copy"]["bytes"], docs[did]["source_copy"]["page_count"])
            for k, (did, sha) in copies.items()}
    assert all(docs[did]["source_copy"]["sha256"] == sha for did, sha, _, _ in meas.values())
    return {"files": files, "ids": ids, "m": meas, "base": (base_out, base_rep)}


def _unchanged_except(base_out, out, changed: set[str]):
    base, now = _docs(base_out), _docs(out)
    assert set(base) == set(now)
    assert all(base[k] == now[k] for k in now if k not in changed)


# ------------------------------------------------------------------------------------------------ S2 behaviour

def test_fixture_classes_are_as_planted(corpus):
    files = corpus["files"]
    got = {k: pc.classify(files[f"data/raw/syn/{sha}.pdf"])["class"] for k, (_d, sha, _b, _p) in corpus["m"].items()}
    assert got == {"ok": pc.COMPLETE_TAIL, "trunc": pc.TRUNCATED, "trail": pc.TRAILING_DATA, "und": pc.UNDETERMINED}


def test_without_a_pin_nothing_changes(corpus):
    out, rep = _convert(corpus["files"], corpus["ids"], None)
    base_out, base_rep = corpus["base"]
    assert rep == base_rep
    assert not {"completeness_established", "completeness_register_not_applied", "completeness_register"} & set(rep)
    assert out == base_out                                         # every file, documents.jsonl included, byte-identical
    assert {d["source_copy"]["completeness"] for d in _docs(out).values()} <= {"NOT_CHECKED", "TRUNCATED_AT_SOURCE"}


def test_listed_complete_tail_copy_becomes_complete(corpus):
    did, sha, n, pages = corpus["m"]["ok"]
    e = _entry(did, sha, n, pages)
    out, rep = _convert(corpus["files"], corpus["ids"], _est([e]))
    base_out, base_rep = corpus["base"]
    d = _docs(out)[did]
    assert d["source_copy"]["completeness"] == "COMPLETE"
    # nothing else in the record changes: source_integrity keeps its basis, publication is untouched
    b = copy.deepcopy(_docs(base_out)[did])
    b["source_copy"]["completeness"] = "COMPLETE"
    assert d == b and d["status_axes"]["source_integrity"]["value"] == "BYTE_VERIFIED"
    assert rep["completeness_established"] == [{"doc_id": did, "sha256": sha, "qualification_class": CLASS,
                                                "evidence_row_sha256": e["evidence_row_sha256"]}]
    assert rep["completeness_register_not_applied"] == []
    s = rep["completeness_register"]
    assert s["tool"] == cr.TOOL and s["entries"] == 1 and s["applied"] == 1 and s["not_applied"] == 0 and s["not_selected"] == []
    _unchanged_except(base_out, out, {did})
    for k in base_out:                                             # every other output file is byte-identical
        if k != "v1/data/documents.jsonl":
            assert out[k] == base_out[k], k
    stripped = {k: v for k, v in rep.items() if not k.startswith("completeness_") or k in base_rep}
    assert stripped == base_rep


@pytest.mark.parametrize("label,make,reason", [
    ("another sha256", lambda m: _entry(m[0], hashlib.sha256(b"another copy").hexdigest(), m[2], m[3]), "SHA256_DIFFERS"),
    ("other bytes", lambda m: _entry(m[0], m[1], m[2] + 1, m[3]), "BYTES_DIFFER"),
    ("other page count", lambda m: _entry(m[0], m[1], m[2], m[3] + 1), "PAGE_COUNT_DIFFERS"),
])
def test_listed_but_not_matching_keeps_not_checked(corpus, label, make, reason):
    did, sha, _n, _p = m = corpus["m"]["ok"]
    out, rep = _convert(corpus["files"], corpus["ids"], _est([make(m)]))
    assert _docs(out)[did]["source_copy"]["completeness"] == "NOT_CHECKED", label
    assert rep["completeness_established"] == []
    assert rep["completeness_register_not_applied"] == [{"doc_id": did, "sha256": sha, "reason": reason}], label
    s = rep["completeness_register"]
    assert s["applied"] == 0 and s["not_applied"] == 1 and s["not_selected"] == []
    assert out["v1/data/documents.jsonl"] == corpus["base"][0]["v1/data/documents.jsonl"]


@pytest.mark.parametrize("key,f2", [("trail", "TRAILING_DATA"), ("und", "UNDETERMINED")])
def test_listed_but_f2_not_complete_tail_keeps_not_checked(corpus, key, f2):
    did, sha, n, pages = corpus["m"][key]
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_entry(did, sha, n, pages)]))
    assert _docs(out)[did]["source_copy"]["completeness"] == "NOT_CHECKED"
    assert rep["completeness_established"] == []
    assert rep["completeness_register_not_applied"] == [{"doc_id": did, "sha256": sha, "reason": f"F2_CLASS_{f2}"}]
    assert out["v1/data/documents.jsonl"] == corpus["base"][0]["v1/data/documents.jsonl"]


def test_listed_but_truncated_stays_truncated_at_source(corpus):
    did, sha, n, pages = corpus["m"]["trunc"]
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_entry(did, sha, n, pages)]))
    d = _docs(out)[did]
    assert d["source_copy"]["completeness"] == "TRUNCATED_AT_SOURCE"                     # F-2 wins
    assert d["status_axes"]["source_integrity"]["value"] == "TRUNCATED_AT_SOURCE"
    assert [x["doc_id"] for x in rep["completeness_flagged"]] == [did]
    assert rep["completeness_established"] == []
    assert rep["completeness_register_not_applied"] == [{"doc_id": did, "sha256": sha, "reason": "F2_CLASS_TRUNCATED"}]
    assert out["v1/data/documents.jsonl"] == corpus["base"][0]["v1/data/documents.jsonl"]


def test_mixed_register_applies_only_the_exact_complete_copy(corpus):
    m = corpus["m"]
    ents = [_entry(*m[k]) for k in ("ok", "trunc", "trail", "und")] + [_entry("zz-not-selected", "f" * 64, 10, 1)]
    out, rep = _convert(corpus["files"], corpus["ids"], _est(ents))
    docs = _docs(out)
    assert [x["doc_id"] for x in rep["completeness_established"]] == [m["ok"][0]]
    assert {x["doc_id"]: x["reason"] for x in rep["completeness_register_not_applied"]} == {
        m["trunc"][0]: "F2_CLASS_TRUNCATED", m["trail"][0]: "F2_CLASS_TRAILING_DATA", m["und"][0]: "F2_CLASS_UNDETERMINED"}
    s = rep["completeness_register"]
    assert (s["entries"], s["applied"], s["not_applied"], s["not_selected"]) == (5, 1, 3, ["zz-not-selected"])
    assert [k for k, d in docs.items() if d["source_copy"]["completeness"] == "COMPLETE"] == [m["ok"][0]]
    _unchanged_except(corpus["base"][0], out, {m["ok"][0]})


def test_unlisted_doc_id_is_never_established(corpus):
    did, sha, n, pages = corpus["m"]["ok"]
    # the same sha256 listed under another doc_id is not this copy (the pair is exact)
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_entry("zz-other-doc", sha, n, pages)]))
    assert _docs(out)[did]["source_copy"]["completeness"] == "NOT_CHECKED"
    assert rep["completeness_established"] == [] and rep["completeness_register_not_applied"] == []
    assert rep["completeness_register"]["not_selected"] == ["zz-other-doc"]


# ------------------------------------------------------------------------------------------------ register checks

@pytest.mark.parametrize("label,mutate,code", [
    ("bad sha", lambda r: r["entries"][0].update(sha256="ABC"), "sha256 must be lower-case 64-hex"),
    ("bad evidence row sha", lambda r: r["entries"][0].update(evidence_row_sha256="x"), "evidence_row_sha256 must be"),
    ("zero bytes", lambda r: r["entries"][0].update(bytes=0), "bytes must be a positive integer"),
    ("bool page count", lambda r: r["entries"][0].update(page_count=True), "page_count must be a positive integer"),
    ("bad class", lambda r: r["entries"][0].update(qualification_class="X"), "qualification_class must be one of"),
    ("unhashable class", lambda r: r["entries"][0].update(qualification_class=["X"]), "qualification_class must be one of"),
    ("f2 not complete tail", lambda r: r["entries"][0].update(f2_class_required="TRAILING_DATA"), "f2_class_required must be"),
    ("extra entry key", lambda r: r["entries"][0].update(note="x"), "keys must be exactly"),
    ("missing entry key", lambda r: r["entries"][0].pop("page_count"), "keys must be exactly"),
    ("extra top key", lambda r: r.update(note="x"), "keys must be exactly"),
    ("duplicate doc_id", lambda r: r["entries"].append(copy.deepcopy(r["entries"][0])), "each doc_id listed once"),
    ("unsorted", lambda r: r["entries"].reverse(), "sorted by doc_id"),
    ("wrong kind", lambda r: r.update(record_kind="other"), "not a mimamsa-kbuild-completeness-register/1 register"),
    ("wrong format", lambda r: r.update(format="other/1"), "not a mimamsa-kbuild-completeness-register/1 register"),
    ("no owner decision", lambda r: r.update(owner_decision=" "), "owner_decision must be a non-empty string"),
    ("bad evidence file sha", lambda r: r.update(evidence_file_sha256=None), "evidence_file_sha256 must be"),
    ("no entries", lambda r: r.update(entries=[]), "entries must be a non-empty list"),
])
def test_malformed_register_refuses(label, mutate, code):
    reg = _reg([_entry("doc-a", "a" * 64, 10, 1), _entry("doc-b", "b" * 64, 10, 1)])
    mutate(reg)
    with pytest.raises(BuildRefused) as exc:
        cr.parse(json.dumps(reg).encode())
    assert exc.value.code == "BUILD_COMPLETENESS_REGISTER" and code in json.dumps(exc.value.as_dict()), label


def test_unreadable_register_refuses():
    for data in (b"{not json", b"\xff\xfe"):
        with pytest.raises(BuildRefused) as exc:
            cr.parse(data)
        assert exc.value.code == "BUILD_COMPLETENESS_REGISTER"


def _spec_with(pin):
    spec = json.loads((SPECS / "mkr2e-0be2b74d.spec.json").read_text(encoding="utf-8"))
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": pin, "name": cr.TOOL, "version": "1"})
    return spec


def test_register_hash_mismatch_missing_pin_and_missing_file_refuse(tmp_path):
    data = REGISTER.read_bytes()
    good = hashlib.sha256(data).hexdigest()
    assert cr.load_pinned(_spec_with(good), REPO).sha256 == good
    with pytest.raises(BuildRefused) as exc:                     # the spec pins other bytes (tampered register)
        cr.load_pinned(_spec_with("0" * 64), REPO)
    assert exc.value.code == "BUILD_PIN_MISMATCH"
    for bad in (None, "", "not-a-sha", "A" * 64):                 # tool named without a usable pin
        with pytest.raises(BuildRefused) as exc:
            cr.load_pinned(_spec_with(bad), REPO)
        assert exc.value.code == "BUILD_INPUT_UNPINNED"
    (tmp_path / cr.CONFIG[1]).parent.mkdir(parents=True)          # a one-byte edit no longer matches its pin
    (tmp_path / cr.CONFIG[1]).write_bytes(data.replace(b'"page_count": 55', b'"page_count": 56', 1))
    assert (tmp_path / cr.CONFIG[1]).read_bytes() != data
    with pytest.raises(BuildRefused) as exc:
        cr.load_pinned(_spec_with(good), tmp_path)
    assert exc.value.code == "BUILD_PIN_MISMATCH"
    with pytest.raises(BuildRefused) as exc:                     # pinned but absent
        cr.load_pinned(_spec_with(good), tmp_path / "empty")
    assert exc.value.code == "BUILD_INPUT_MISSING"


def test_tampered_register_refuses_at_s0_and_s1(tmp_path, mirror, monkeypatch):
    """The fixture spec plus a completeness pin: S0 (context checks) and S1 (inventory) accept the pinned register and
    refuse one whose bytes differ from the pin. Without the pin the inventory does not name the register."""
    from conftest import load_spec
    spec = load_spec()
    ctx0 = make_context(copy.deepcopy(spec), tmp_path / "out0", mirror, None, None, apply=False)
    inv0, _ = stages.collect_inventory(ctx0, dry_run=True)
    assert cr.CONFIG[0] not in {x["name"] for x in inv0["local_inputs"]}
    good = hashlib.sha256(REGISTER.read_bytes()).hexdigest()
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": good, "name": cr.TOOL, "version": "1"})
    ctx = make_context(spec, tmp_path / "out", mirror, None, None, apply=False)
    assert stages.context_issues(ctx) == []
    inv, _ = stages.collect_inventory(ctx, dry_run=True)
    (rec,) = [x for x in inv["local_inputs"] if x["name"] == cr.CONFIG[0]]
    assert rec["path"] == cr.CONFIG[1] and rec["sha256"] == good           # bound into the S1 inventory
    # S1 code inventory: the module and the config are inside the code:kbuild group (not refused, not excluded)
    (kb,) = [g for g in inv["code_inputs"] if g["name"] == "code:kbuild"]
    names = {rel for rel, _sha in kb["entries"]}
    assert {"mimamsa_kbuild/completeness_register.py", "config/completeness_register.json"} <= names
    tampered = tmp_path / "completeness_register.json"
    tampered.write_bytes(REGISTER.read_bytes() + b" ")
    monkeypatch.setattr(cr, "CONFIG", (cr.CONFIG[0], str(tampered)))      # an absolute path wins over the repo root
    assert [i["code"] for i in stages.context_issues(ctx)] == ["BUILD_PIN_MISMATCH"]
    with pytest.raises(BuildRefused) as exc:
        stages.collect_inventory(ctx, dry_run=True)
    assert exc.value.code == "BUILD_PIN_MISMATCH" and exc.value.stage == "S1"


# ------------------------------------------------------------------------------------------------ one examined copy

def _examined(doc_id: str, sha: str, nbytes: int, pages: int) -> dict:
    return {**_entry(doc_id, sha, nbytes, pages, cr.EXAMINED),
            "examination": {"record": "docs/x.md", "record_sha256": "d" * 64, "examiner": "a reader", "finding": "all there",
                            "limits": ["not in force"], "human_review": None}}


def test_an_examined_copy_is_established_alone_and_keeps_its_examination(corpus):
    did, sha, n, pages = corpus["m"]["ok"]
    entry = _examined(did, sha, n, pages)
    out, rep = _convert(corpus["files"], corpus["ids"], _est([entry]))
    _unchanged_except(corpus["base"][0], out, {did})
    assert _docs(out)[did]["source_copy"]["completeness"] == "COMPLETE"
    assert [x["examination"] for x in rep["completeness_established"]] == [entry["examination"]]


@pytest.mark.parametrize("field,delta,reason", [(1, "f" * 64, "SHA256_DIFFERS"), (2, 1, "BYTES_DIFFER"), (3, 1, "PAGE_COUNT_DIFFERS")])
def test_an_examination_does_not_reach_another_copy(corpus, field, delta, reason):
    m = list(corpus["m"]["ok"])
    m[field] = delta if field == 1 else m[field] + delta
    out, rep = _convert(corpus["files"], corpus["ids"], _est([_examined(*m)]))
    _unchanged_except(corpus["base"][0], out, set())
    assert [x["reason"] for x in rep["completeness_register_not_applied"]] == [reason]


@pytest.mark.parametrize("mutate", [
    lambda e: e.pop("examination"),
    lambda e: e.update(qualification_class=CLASS),                 # an examination under another class
    lambda e: e.update(examination=None),
    lambda e: e["examination"].pop("limits"),
    lambda e: e["examination"].pop("human_review"),
    lambda e: e["examination"].update(limits=[]),
    lambda e: e["examination"].update(limits="none"),
    lambda e: e["examination"].update(examiner=" "),
    lambda e: e["examination"].update(finding=""),
    lambda e: e["examination"].update(record_sha256="x"),
    lambda e: e["examination"].update(human_review=False),
    lambda e: e["examination"].update(doc_type="regulations"),     # no room for a rule about a kind of document
])
def test_an_examined_entry_without_its_full_record_refuses(mutate):
    entry = _examined("doc-a", "a" * 64, 10, 1)
    assert cr.issues(_reg([entry])) == []
    mutate(entry)
    assert cr.issues(_reg([entry])) != []


def test_the_proposed_part_i_entry_is_well_formed_and_not_in_force():
    folder = REPO / "legal_knowledge" / "audit_work" / "R11-PART-I"
    entry = json.loads((folder / "register_entry.proposed.json").read_text(encoding="utf-8"))
    assert cr.issues(_reg([entry])) == []
    record = (REPO / entry["examination"]["record"]).read_bytes()
    assert hashlib.sha256(record).hexdigest() == entry["examination"]["record_sha256"]
    assert entry["examination"]["finding"] in record.decode() and entry["sha256"] in record.decode()
    assert entry["examination"]["human_review"] is None
    row = (folder / "evidence_row.jsonl").read_bytes().rstrip(b"\n")
    assert hashlib.sha256(row).hexdigest() == entry["evidence_row_sha256"]
    assert entry["doc_id"] not in {e["doc_id"] for e in cr.parse(REGISTER.read_bytes()).entries}   # until Codex accepts it and a new library pins it


# ------------------------------------------------------------------------------------------------ committed inputs

def test_committed_register():
    data = REGISTER.read_bytes()
    assert hashlib.sha256(data).hexdigest() == REGISTER_SHA
    assert b"\r\n" not in data                                    # hash-pinned bytes: LF on every checkout (-text)
    reg = cr.parse(data)
    assert "hc-delhi-2011-w-p-c-7301-2011-dlhc011461962011-1-2011-10-05" not in {e["doc_id"] for e in reg.entries}   # OCR layer (correction1)
    assert len(reg.entries) == 2149 and reg.register["method"] == "CQ-1 + FQ SC-1/SC-1b/SC-4"
    classes = [e["qualification_class"] for e in reg.entries]
    assert classes.count("S_COMPILED_ACT_WITH_ARRANGEMENT") == 8 and classes.count("J_JUDGMENT_PAGE_I_OF_N") == 1586
    assert classes.count("J_JUDGMENT_PAGE_I_OF_N_UNLABELLED_COVER") == 39 and classes.count("W_SIGNED_WHOLE_FILE") == 516
    ev = EVIDENCE.read_bytes()
    assert b"\r\n" not in ev and hashlib.sha256(ev).hexdigest() == reg.register["evidence_file_sha256"]
    rows = [l for l in ev.split(b"\n") if l]
    row_shas = [hashlib.sha256(l).hexdigest() for l in rows]
    assert sorted(row_shas) == sorted(e["evidence_row_sha256"] for e in reg.entries)   # one evidence row per entry, no extras
    by_sha = dict(zip(row_shas, rows))
    for e in reg.entries:                                        # each row names the same copy as its entry
        r = json.loads(by_sha[e["evidence_row_sha256"]])
        assert r["doc_id"] == e["doc_id"] and e["sha256"] in (r.get("original_sha256"), r.get("copy_sha256"))   # Fable rows; CQ-1 rows
    plan = json.loads((SPECS / "mkr2e-0be2b74d.fetch.json").read_text(encoding="utf-8"))
    selection = set(plan["canonical"]["doc_ids"])
    assert all(e["doc_id"] in selection for e in reg.entries)    # every entry can be reached by the mkr2e plan
    held = json.loads((REPO / "app" / "kbuild" / "config" / "held_copies.json").read_text(encoding="utf-8"))
    assert not {e["doc_id"] for e in reg.entries} & {e["doc_id"] for e in held["entries"]}


def test_mkr2f_spec_differs_from_mkr2e_only_as_listed():
    new = json.loads((SPECS / "mkr2f-0be2b74d.spec.json").read_text(encoding="utf-8"))
    old = json.loads((SPECS / "mkr2e-0be2b74d.spec.json").read_text(encoding="utf-8"))
    REGISTER_SHA = REGISTER_V1_SHA                               # mkr2f pins register v1 (buildable at befeddee, not here)
    assert cr.pin(new) == REGISTER_SHA
    with pytest.raises(BuildRefused) as ex:
        cr.load_pinned(new, REPO)
    assert ex.value.code == "BUILD_PIN_MISMATCH"
    assert cr.load_pinned(old, REPO) is None                     # the earlier spec establishes nothing
    assert new["build_id"] == "B-20261215-mkr2f-0be2b74d" and new["output_dir"] == "build/" + new["build_id"]
    assert new["pinned_build_time"] == "2026-12-15T00:00:00Z"
    assert new["release"]["release_id"] == "R16-mkr2f-0be2b74d-20261215-" + REGISTER_SHA[:8]
    assert new["release"]["release_sequence"] == old["release"]["release_sequence"] + 1 == 5
    assert new["release"]["signing_mode"] == "DEVELOPMENT" and new["release"]["base_mode"] == "FULL"
    (tool,) = [t for t in new["inputs"]["tools"] if t["name"] == cr.TOOL]
    assert tool == {"commit": None, "config_sha256": REGISTER_SHA, "name": cr.TOOL, "version": "1"}
    assert new["inputs"]["git"][:-1] == old["inputs"]["git"]       # git[0] (the release's tools_commit) is unchanged
    assert set(new["inputs"]["git"][-1]) == {"commit", "purpose"}
    a, b = copy.deepcopy(new), copy.deepcopy(old)
    for s in (a, b):
        for k in ("build_id", "output_dir", "pinned_build_time"):
            s.pop(k)
        for k in ("release_id", "release_sequence"):
            s["release"].pop(k)
        s["inputs"]["git"] = s["inputs"]["git"][:len(old["inputs"]["git"])]
    a["inputs"]["tools"] = [t for t in a["inputs"]["tools"] if t["name"] != cr.TOOL]
    assert a == b                                                # same plan pin, held pin, generations, resources


def test_mkr2g_spec_differs_from_mkr2f_only_by_the_register_and_ids():
    new = json.loads((SPECS / "mkr2g-0be2b74d.spec.json").read_text(encoding="utf-8"))
    old = json.loads((SPECS / "mkr2f-0be2b74d.spec.json").read_text(encoding="utf-8"))
    assert cr.load_pinned(new, REPO).sha256 == REGISTER_SHA
    assert new["build_id"] == "B-20261215-mkr2g-0be2b74d" and new["output_dir"] == "build/" + new["build_id"]
    assert new["release"]["release_id"] == "R16-mkr2g-0be2b74d-20261215-" + REGISTER_SHA[:8]
    assert new["release"]["release_sequence"] == old["release"]["release_sequence"] + 1 == 6
    assert new["release"]["signing_mode"] == "DEVELOPMENT"
    a, b = copy.deepcopy(new), copy.deepcopy(old)
    for s in (a, b):
        for k in ("build_id", "output_dir"):
            s.pop(k)
        for k in ("release_id", "release_sequence"):
            s["release"].pop(k)
        s["inputs"]["tools"] = [t for t in s["inputs"]["tools"] if t["name"] not in (cr.TOOL, "mimamsa_kbuild.held_copies")]
    # held register: + 106 isolated by owner decision 2026-12-15 (test_r2_held_copies asserts its content)
    assert next(t["config_sha256"] for t in old["inputs"]["tools"] if t["name"] == "mimamsa_kbuild.held_copies").startswith("fcf582af")
    assert a["inputs"]["git"][:-1] == b["inputs"]["git"] and set(a["inputs"]["git"][-1]) == {"commit", "purpose"}   # + the R11 commit
    a["inputs"]["git"] = b["inputs"]["git"]
    assert a == b
