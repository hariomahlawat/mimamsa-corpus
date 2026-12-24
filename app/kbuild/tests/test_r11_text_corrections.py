"""R11 TC-1 text corrections (owner standing decision 2026-12-17, precompute-first): approved, source-pinned page-text
corrections applied in S2 before anything is derived; only to the exact copy whose extracted page text still hashes to
the pinned original; proposed, superseded, other-copy and C16-governed entries are reported, never applied; the build
without a pin is unchanged byte for byte."""
from __future__ import annotations

import hashlib
import json

import pytest

from mimamsa_contract.restricted import load_register
from mimamsa_importer.importer import _split_pages
from mimamsa_kbuild import REPO, real_corpus, text_corrections as tc
from mimamsa_kbuild.errors import BuildRefused
from test_f2_truncation import _canonical

SPECS = REPO / "app" / "kbuild" / "specs"


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _entry(cid, did, sha, page, original, corrected, state="APPROVED", supersedes=None):
    return {"correction_id": cid, "doc_id": did, "source_copy_sha256": sha, "page": page,
            "original_page_text_sha256": _h(original), "corrected_text": corrected, "corrected_page_text_sha256": _h(corrected),
            "method": "CLAUDE_VISION_TRANSCRIPTION_RECONCILED", "method_version": "test-1",
            "verification": "INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE",
            "approval": {"state": state, "by": "test", "date": "2026-12-17", "basis": "test"},
            "supersedes": supersedes, "discrepancies": []}


def _reg(entries):
    return {"record_kind": tc.RECORD_KIND, "format": tc.FORMAT, "owner_decision": "test", "entries": entries}


def _tc(entries):
    return tc.parse(json.dumps(_reg(entries)).encode())


def _convert(files, doc_ids, corrections=None, v7_shas=frozenset()):
    plan = {"canonical": {"repo": "owner/fixture-corpus", "revision": "008d447011808d3d3f9095b0dbf14125002d1642",
                          "layout": "HF_CANONICAL_V1", "doc_ids": doc_ids, "research": []}}
    local = dict(real_corpus.CONVERSION_LOCAL_INPUTS)
    return real_corpus.convert_canonical(plan, files.get, lambda n: str(REPO / local[n]), register=load_register(),
                                         v7_shas=set(v7_shas), corrections=corrections)


def _derived(out):
    return {d["doc_id"]: d for d in (json.loads(x) for x in out["v1/data/derived_text.jsonl"].decode().splitlines() if x)}


@pytest.fixture(scope="module")
def corpus(mirror):
    files, rows = _canonical(mirror)
    ids = [r["doc_id"] for r in rows]
    a = rows[0]
    did, sha = a["doc_id"], a["source_copy"]["sha256"]
    meta = json.loads(files[f"data/meta/{did}.json"])
    pages = _split_pages(files[meta.get("text_path") or f"data/text/{did}.txt"].decode("utf-8"))
    page = min(pages)
    return {"files": files, "ids": ids, "did": did, "sha": sha, "pages": pages, "page": page, "base": _convert(files, ids)}


def test_an_approved_correction_replaces_the_exact_page_before_derivation(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    fixed = orig + "\nCORRECTED LINE"
    files, rep = _convert(corpus["files"], corpus["ids"], _tc([_entry("TC-1", did, sha, page, orig, fixed)]))
    d = _derived(files)[did]
    p = next(x for x in d["pages"] if x["page"] == page)
    assert p["text_sha256"] == _h(fixed) and p["ocr_engine"] == tc.PAGE_ENGINE
    assert d["pipeline"]["tools"]["text_corrections"].startswith("TC-1 ")
    text = files[f"v1/text/{did}.txt"]
    assert isinstance(text, bytes) and _split_pages(text.decode("utf-8"))[page] == fixed
    assert d["text_sha256"] == hashlib.sha256(text).hexdigest()
    assert [x["correction_id"] for x in rep["text_corrections_applied"]] == ["TC-1"]
    assert rep["text_corrections"]["applied"] == 1
    # every other document and page is unchanged
    base = _derived(corpus["base"][0])
    for k, v in _derived(files).items():
        if k != did:
            assert v == base[k]
    assert [x for x in d["pages"] if x["page"] != page] == [x for x in base[did]["pages"] if x["page"] != page]


def test_no_pin_leaves_the_conversion_unchanged(corpus):
    again, rep = _convert(corpus["files"], corpus["ids"], None)
    assert again == corpus["base"][0] and "text_corrections" not in rep


@pytest.mark.parametrize("case,reason", [("sha", "SOURCE_COPY_DIFFERS"), ("orig", "ORIGINAL_TEXT_DIFFERS"), ("page", "NO_SUCH_PAGE")])
def test_entries_for_another_copy_text_or_page_are_reported_not_applied(corpus, case, reason):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    e = _entry("TC-9", did, "f" * 64 if case == "sha" else sha, 9999 if case == "page" else page,
               orig + " (another extraction)" if case == "orig" else orig, orig + " fixed")
    files, rep = _convert(corpus["files"], corpus["ids"], _tc([e]))
    assert rep["text_corrections_not_applied"] == [{"correction_id": "TC-9", "doc_id": did, "page": e["page"], "reason": reason}]
    assert _derived(files) == _derived(corpus["base"][0])


def test_proposed_and_superseded_entries_are_never_applied(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    reg = _tc([_entry("TC-1", did, sha, page, orig, orig + " first"),
               _entry("TC-2", did, sha, page, orig, orig + " second", supersedes="TC-1"),
               _entry("TC-3", did, sha, page + 1000, orig, orig + " proposed", state="PROPOSED")])
    assert sorted(x["correction_id"] for x in reg.not_live) == ["TC-1", "TC-3"]
    files, rep = _convert(corpus["files"], corpus["ids"], reg)
    assert [x["correction_id"] for x in rep["text_corrections_applied"]] == ["TC-2"]
    assert _split_pages(files[f"v1/text/{did}.txt"].decode("utf-8"))[page] == orig + " second"


def test_a_c16_governed_copy_is_not_corrected(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    files, rep = _convert(corpus["files"], corpus["ids"], _tc([_entry("TC-1", did, sha, page, orig, orig + " x")]), v7_shas={sha})
    assert rep["text_corrections_not_applied"][0]["reason"] == "C16_GOVERNED_NEEDS_NEW_ADMISSION"
    assert not rep["text_corrections_applied"]


@pytest.mark.parametrize("mutate,needle", [
    (lambda e: e.update(corrected_page_text_sha256="0" * 64), "does not hash"),
    (lambda e: e.update(corrected_text="[[page 2]]\nx", corrected_page_text_sha256=_h("[[page 2]]\nx")), "page marker"),
    (lambda e: e.update(doc_id="regulations-army-1987"), "public repository"),
    (lambda e: e.update(method="GUESSED"), "method"),
    (lambda e: e.update(supersedes="TC-404"), "unknown correction_id"),
    (lambda e: e.update(approval={"state": "APPROVED"}), "approval"),
    (lambda e: e.update(verification="NOT_INDEPENDENTLY_VERIFIED"), "needs independent verification"),
])
def test_malformed_registers_are_refused(mutate, needle):
    e = _entry("TC-1", "act-x", "a" * 64, 1, "old", "new")
    mutate(e)
    with pytest.raises(BuildRefused) as exc:
        _tc([e])
    assert exc.value.code == "BUILD_TEXT_CORRECTIONS" and needle in exc.value.message


def test_two_live_corrections_of_one_page_are_refused():
    with pytest.raises(BuildRefused) as exc:
        _tc([_entry("TC-1", "act-x", "a" * 64, 1, "old", "new"), _entry("TC-2", "act-x", "a" * 64, 1, "old", "newer")])
    assert "second live correction" in exc.value.message


def test_pin_is_enforced(tmp_path):
    spec = json.loads((SPECS / "mkr3d-0b5b2384.spec.json").read_text(encoding="utf-8"))
    assert tc.pin(spec) is None and tc.load_pinned(spec, REPO) is None
    spec["inputs"]["tools"].append({"commit": None, "config_sha256": None, "name": tc.TOOL, "version": "1"})
    with pytest.raises(BuildRefused) as exc:
        tc.pin(spec)
    assert exc.value.code == "BUILD_INPUT_UNPINNED"
    spec["inputs"]["tools"][-1]["config_sha256"] = "0" * 64
    with pytest.raises(BuildRefused) as exc:
        tc.load_pinned(spec, tmp_path)
    assert exc.value.code == "BUILD_INPUT_MISSING"


def test_a_page_the_extraction_left_out_is_added_within_the_copy(corpus):
    # a fixture copy with at least two extracted pages: remove its last page from the extracted text in a private copy
    # of the fixture, then add it back through TC-1 (original = the empty text)
    files = dict(corpus["files"])
    for d in (json.loads(x) for x in corpus["base"][0]["v1/data/derived_text.jsonl"].decode().splitlines() if x):
        if len([p for p in d["pages"] if p["char_count"]]) >= 2:
            did, sha = d["doc_id"], d["source_copy_sha256"]
            break
    else:
        pytest.fail("no multi-page fixture copy")
    meta = json.loads(files[f"data/meta/{did}.json"])
    tpath = meta.get("text_path") or f"data/text/{did}.txt"
    pages = _split_pages(files[tpath].decode("utf-8"))
    gone = max(pages)
    kept = {k: v for k, v in pages.items() if k != gone}
    from mimamsa_kbuild import page_format
    files[tpath] = page_format.render(kept).encode("utf-8")
    files_out, rep = _convert(files, corpus["ids"], _tc([_entry("TC-ADD", did, sha, gone, "", "Recovered page text")]))
    assert [x["correction_id"] for x in rep["text_corrections_applied"]] == ["TC-ADD"]
    assert _split_pages(files_out[f"v1/text/{did}.txt"].decode("utf-8"))[gone] == "Recovered page text"


def test_propose_pins_the_extraction_hash_when_superseding_a_served_correction(tmp_path):
    """Codex PR 151: a replacement drafted from a generation that already serves a correction pins the extraction hash
    that correction pinned (S2 compares with the canonical extraction), and an unnamed overwrite is refused."""
    import subprocess, sys
    from mimamsa_importer.importer import _MARKER  # noqa: F401  (the format below must be what _split_pages reads)
    orig, first = "Rule 4. change warrant", "Rule 4. charge warrant"
    tree = tmp_path / "tree"; (tree / "data").mkdir(parents=True)
    text = f"[[page 1]]\n{first}\n"
    assert _split_pages(text) == {1: first}, "fixture page marker format"
    (tree / "t.txt").write_text(text, encoding="utf8")
    sha = "a" * 64
    (tree / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "rules-x", "text_path": "t.txt", "source_copy_sha256": sha}) + "\n", encoding="utf8")
    reg = tmp_path / "reg.json"
    reg.write_text(json.dumps(_reg([_entry("TC-1", "rules-x", sha, 1, orig, first)])), encoding="utf8")
    fixed = tmp_path / "fixed.txt"; fixed.write_text("Rule 4. charge, warrant", encoding="utf8")
    tool = REPO / "tools" / "corrections" / "propose.py"
    base = [sys.executable, "-I", str(tool), str(tree), "rules-x", "1", str(fixed), "HUMAN_TRANSCRIPTION",
            "HUMAN_VERIFIED_AGAINST_PAGE_IMAGE", "TC-2", "--register", str(reg)]
    r = subprocess.run(base, capture_output=True, text=True)
    assert r.returncode != 0 and "--supersedes" in r.stderr
    r = subprocess.run(base + ["--supersedes", "TC-1"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    new = next(e for e in json.loads(reg.read_text(encoding="utf8"))["entries"] if e["correction_id"] == "TC-2")
    assert new["original_page_text_sha256"] == _h(orig) and new["supersedes"] == "TC-1"
    r = subprocess.run(base[:-3] + ["TC-3", "--register", str(reg), "--supersedes", "TC-9"], capture_output=True, text=True)
    assert r.returncode != 0 and "TC-9" in r.stderr


def test_a_proposed_replacement_leaves_the_approved_correction_live():
    """Codex PR 151: only an approved replacement retires its predecessor."""
    did, sha = "rules-x", "a" * 64
    orig, first, second = "Rule 4. change", "Rule 4. charge", "Rule 4. charge."
    reg = _tc([_entry("TC-1", did, sha, 1, orig, first),
               _entry("TC-2", did, sha, 1, orig, second, state="PROPOSED", supersedes="TC-1")])
    out, applied, _ = reg.apply(did, sha, {1: orig})
    assert out[1] == first and [a["correction_id"] for a in applied] == ["TC-1"]
    reg2 = _tc([_entry("TC-1", did, sha, 1, orig, first), _entry("TC-2", did, sha, 1, orig, second, supersedes="TC-1")])
    out2, applied2, _ = reg2.apply(did, sha, {1: orig})
    assert out2[1] == second and [a["correction_id"] for a in applied2] == ["TC-2"]


def test_propose_drafts_a_page_the_extraction_omitted(tmp_path):
    """Codex PR 151: a page within the source copy but absent from the extracted text is drafted against empty text."""
    import subprocess, sys
    tree = tmp_path / "tree"; (tree / "data").mkdir(parents=True)
    (tree / "t.txt").write_text("[[page 1]]\nRule 1.\n", encoding="utf8")
    sha = "a" * 64
    (tree / "data/derived_text.jsonl").write_text(json.dumps({"doc_id": "rules-x", "text_path": "t.txt", "source_copy_sha256": sha}) + "\n", encoding="utf8")
    (tree / "data/documents.jsonl").write_text(json.dumps({"doc_id": "rules-x", "source_copy": {"page_count": 2}}) + "\n", encoding="utf8")
    fixed = tmp_path / "f.txt"; fixed.write_text("Rule 2.", encoding="utf8")
    reg = tmp_path / "reg.json"
    tool = REPO / "tools" / "corrections" / "propose.py"
    run = lambda pg, cid: subprocess.run([sys.executable, "-I", str(tool), str(tree), "rules-x", str(pg), str(fixed), "HUMAN_TRANSCRIPTION",
                                         "HUMAN_VERIFIED_AGAINST_PAGE_IMAGE", cid, "--register", str(reg)], capture_output=True, text=True)
    r = run(2, "TC-1"); assert r.returncode == 0, r.stderr
    e = json.loads(reg.read_text(encoding="utf8"))["entries"][0]
    assert e["page"] == 2 and e["original_page_text_sha256"] == _h("")
    r = run(3, "TC-2"); assert r.returncode != 0 and "not a page" in r.stderr


# Section 14 (owner directive 18 Dec, via Fable): provisional candidates are measured in an isolated development build only
def _exp(e):
    e["verification"] = tc.UNVERIFIED
    e["approval"]["state"] = tc.EXPERIMENT
    return e


def _spec(release_id, signing="DEVELOPMENT"):
    spec = json.loads((SPECS / "mkr3d-0b5b2384.spec.json").read_text(encoding="utf-8"))
    spec["release"].update(release_id=release_id, signing_mode=signing)
    return spec


def test_only_an_isolated_development_build_is_experimental():
    assert tc.experimental(_spec("R16-mkr3d-exp-18-20261218-0123abcd"))
    assert not tc.experimental(_spec("R16-mkr3d-0b5b2384-20261217-b9663081"))
    assert not tc.experimental(_spec("R16-mkr3d-exp-18-20261218-0123abcd", signing="PRODUCTION"))


def test_experiment_entries_refuse_any_other_build():
    data = json.dumps(_reg([_exp(_entry("TC-X1", "d", "a" * 64, 1, "old", "new"))])).encode()
    with pytest.raises(BuildRefused) as exc:
        tc.parse(data, "S2")
    assert exc.value.code == "BUILD_TEXT_CORRECTIONS" and "EXPERIMENT" in exc.value.message
    reg = tc.parse(data, "S2", experiment=True)
    assert reg.experiment and not reg.not_live


def test_experiment_entries_apply_in_the_isolated_build_and_are_marked(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    data = json.dumps(_reg([_exp(_entry("TC-X1", did, sha, page, orig, orig + " vision"))])).encode()
    files, rep = _convert(corpus["files"], corpus["ids"], tc.parse(data, "S2", experiment=True))
    assert _split_pages(files[f"v1/text/{did}.txt"].decode("utf-8"))[page] == orig + " vision"
    assert rep["text_corrections_applied"][0]["state"] == tc.EXPERIMENT and rep["text_corrections"]["experiment"] is True


def test_proposed_entries_stay_unapplied_in_the_isolated_build_too(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    e = _entry("TC-P1", did, sha, page, orig, orig + " proposed", state="PROPOSED")
    e["verification"] = tc.UNVERIFIED
    reg = tc.parse(json.dumps(_reg([e])).encode(), "S2", experiment=True)
    assert reg.not_live == [{"correction_id": "TC-P1", "reason": "NOT_APPROVED"}]


def test_an_unverified_entry_still_cannot_be_approved():
    e = _entry("TC-U1", "d", "a" * 64, 1, "old", "new")
    e["verification"] = tc.UNVERIFIED
    assert any("independent verification" in m for m in tc.issues(_reg([e])))


# ---- PD-SEG-01 (owner-approved 19 Dec 2026): shorter passages on corrected pages only ----------------------------------
def _bs():
    return real_corpus._build_sample()


def test_the_original_passage_rule_is_unchanged_for_uncorrected_pages():
    bs = _bs()
    long_para = ("word " * 700).strip()                  # 3,499 chars, no line end: the original hard cut at 2,400
    lines = "\n".join(f"line {i} " + "x" * 90 for i in range(60))
    for body in (long_para, lines, "short page", "a\n\nb\n\n" + lines):
        default = bs.passages_for(3, body)
        assert default == bs.passages_for(3, body, 1, split=2400, min_cut=600, sentence=False)
    assert [p["char_end"] - p["char_start"] for p in bs.passages_for(3, long_para)][0] == 2400


def test_a_corrected_page_is_cut_at_most_530_chars_at_line_or_sentence_ends():
    bs = _bs()
    sentences = " ".join(f"Sentence {i} of a long transcribed paragraph that joins the printed lines." for i in range(60))
    ps = bs.passages_for(5, sentences, **bs.CORRECTED_PAGE_SPLIT)
    assert len(ps) > 1 and all(p["char_end"] - p["char_start"] <= 530 for p in ps)
    assert all(sentences[p["char_end"] - 1] == "." for p in ps[:-1])          # cut after a full stop, not mid-word
    assert all(sentences[p["char_start"]:p["char_end"]].strip() for p in ps)


def test_only_the_corrected_page_gets_the_shorter_passages(corpus):
    did, sha, page, orig = corpus["did"], corpus["sha"], corpus["page"], corpus["pages"][corpus["page"]]
    fixed = " ".join(f"Clause {i} of the corrected page, transcribed as one paragraph." for i in range(80))
    files, _ = _convert(corpus["files"], corpus["ids"], _tc([_entry("TC-S", did, sha, page, orig, fixed)]))
    d, base = _derived(files)[did], _derived(corpus["base"][0])
    mine = [p for p in d["passages"] if p["page"] == page]
    assert len(mine) > 2 and all(p["char_end"] - p["char_start"] <= 530 for p in mine)
    assert [p for p in d["passages"] if p["page"] != page] == [p for p in base[did]["passages"] if p["page"] != page]
    assert d["pipeline"]["tools"]["corrected_page_passages"] == real_corpus.CORRECTED_PAGE_PASSAGES_TOOL
    assert len(real_corpus.CORRECTED_PAGE_PASSAGES_TOOL) <= 64
    assert "corrected_page_passages" not in base[did]["pipeline"]["tools"]
    for k, v in _derived(files).items():
        if k != did:
            assert v == base[k]


@pytest.mark.parametrize("reason, refused", [("ORIGINAL_TEXT_DIFFERS", True), ("SOURCE_COPY_DIFFERS", True), ("NO_SUCH_PAGE", True),
                                             ("C16_GOVERNED_NEEDS_NEW_ADMISSION", False)])
def test_a_build_stops_on_a_correction_that_does_not_fit(reason, refused):
    """66 pages kept their scanner text because a refused correction was only listed in a report nobody read."""
    rep = {"text_corrections_not_applied": [{"correction_id": "TC-9", "doc_id": "x", "page": 4, "reason": reason}]}
    if not refused:
        return tc.require_applied(rep, "S2")
    with pytest.raises(BuildRefused) as exc:
        tc.require_applied(rep, "S2")
    assert exc.value.code == "BUILD_CORRECTION_NOT_APPLIED" and "x page 4" in str(exc.value.as_dict())


def test_a_build_without_corrections_goes_on():
    tc.require_applied({}, "S2")
    tc.require_applied({"text_corrections_not_applied": []}, "S2")
