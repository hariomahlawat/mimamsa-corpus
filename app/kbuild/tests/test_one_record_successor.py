"""The successor script on a small generation made from the contract's own fixtures (made-up documents)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "legal_knowledge/audit_work/R11-PART-I"))
import build_successor as bs                                       # noqa: E402

FIX = bs.REPO / "app/contract/fixtures/c16/v2_1"
DOC = "sc-2019-example-v-union-of-india-ca0001"
COMMIT = "a" * 40


def write(stage: Path, files: dict[str, bytes]):
    for p, b in files.items():
        (stage / p).parent.mkdir(parents=True, exist_ok=True)
        (stage / p).write_bytes(b)
    (stage / "SHA256SUMS").write_bytes("".join(f"{bs.sha(b)}  {p}\n" for p, b in sorted(files.items())).encode())


def text(pages: int, missing: int | None = None) -> bytes:
    return "".join(f"[[page {n}]]\n{'' if n == missing else 'words of the page'}\n" for n in range(1, pages + 1)).encode()


@pytest.fixture()
def small(tmp_path, monkeypatch):
    """The fixture exchange, with one complete document put back to "not checked", as a staged predecessor."""
    monkeypatch.setattr(bs, "register_from_bytes", lambda b: None)
    monkeypatch.setattr(bs.rules, "record_issues", lambda *a, **k: [])       # the contract has its own tests; here the
    monkeypatch.setattr(bs.rules, "exchange_issues", lambda *a, **k: [])     # carrying over and the proof are tested
    files = {p.relative_to(FIX).as_posix(): p.read_bytes() for d in ("exchange", "registers/receipts") for p in (FIX / d).iterdir()}
    idents = [json.loads(x) for x in files["exchange/identities.jsonl"].decode().split("\n") if x]
    ident = next(x for x in idents if x["doc_id"] == DOC)
    ident["representation"].pop("completeness_basis")
    for path, (old, _) in bs.ALLOWED.items():
        bs._set(ident, path, old)
    body = text(ident["source_copy"]["page_count"])
    ident["text_derivatives"][0]["derivative_text_sha256"] = bs.sha(body)
    files[f"derivatives/{bs.sha(body)[:2]}/{bs.sha(body)}.txt"] = body
    files["exchange/identities.jsonl"] = bs.canonical.dumps_jsonl(idents)
    man = json.loads(files["exchange/GENERATION.json"])
    man["pinned_inputs"]["restricted_register_sha256"] = bs.sha((bs.REPO / "config/restricted_material.json").read_bytes())
    man["pinned_inputs"].setdefault("tools", [])
    man["pinned_inputs"]["hf"] = [{"repo": "owner/corpus", "revision": "c" * 40, "purpose": "originals"}]
    files["exchange/GENERATION.json"] = json.dumps(man).encode()
    stage = tmp_path / "pred"
    write(stage, files)
    c = ident["source_copy"]
    entry = {"doc_id": DOC, "sha256": c["sha256"], "bytes": c["bytes"], "page_count": c["page_count"], "qualification_class": "B_BOOK_EXAMINED",
             "f2_class_required": "COMPLETE_TAIL", "evidence_row_sha256": "e" * 64,
             "examination": {"record": "x.md", "record_sha256": "d" * 64, "examiner": "a reader", "finding": "all there", "limits": ["x"], "human_review": None}}
    return stage, entry, tmp_path


def successor(small, entry=None):
    stage, e, tmp = small
    files = bs.build(stage, entry or e, "b" * 40, COMMIT)
    files.pop("SHA256SUMS")
    write(tmp / "succ", files)
    return tmp / "succ"


def test_one_record_changes_and_the_proof_says_so(small):
    succ = successor(small)
    r = bs.prove(small[0], succ, small[1])
    assert r["problems"] == [] and r["changed_records"] == [DOC]
    assert r["quotable_by_identity"][1] == r["quotable_by_identity"][0] + 1
    x = next(x for x in bs.rows(succ, "identities.jsonl") if x["doc_id"] == DOC)
    assert x["representation"]["completeness_basis"] == "all there" and "Human review: none" in x["provenance"]["processing_history"][-1]["note"]


def test_the_same_inputs_give_the_same_bytes(small):
    assert bs.build(small[0], small[1], "b" * 40, COMMIT) == bs.build(small[0], small[1], "b" * 40, COMMIT)


def test_receipts_and_admissions_hold_together(small):
    succ = successor(small)
    idents = {x["doc_id"]: x for x in bs.rows(succ, "identities.jsonl")}
    gid = json.loads((succ / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"]
    seen = 0
    for a in bs.rows(succ, "admissions.jsonl"):
        assert a["corpus_generation_id"] == gid and a["admission_id"] == bs.canonical.admission_id(a)
        for g in a["gates"]:
            if r := g.get("receipt"):
                b = (succ / f"registers/receipts/{r['receipt_sha256']}.json").read_bytes()
                art = json.loads(b)
                assert hashlib.sha256(b).hexdigest() == r["receipt_sha256"] and art["corpus_generation_id"] == gid
                assert art["config_sha256"] == r["config_sha256"]
                if g["gate_id"] == bs.RESEALED[0]:
                    assert art["payload"]["identity_record_sha256"] == bs.canonical.record_sha256(idents[a["subject"]["doc_id"]])
                seen += 1
    assert seen


def test_the_schema_receipt_seals_the_anchors_and_relationships_too(small):
    succ = successor(small)
    a, r = (bs.rows(succ, f"{n}.jsonl") for n in ("anchors", "relationships"))
    idents = {(x["doc_id"], x["source_copy"]["sha256"]): x for x in bs.rows(succ, "identities.jsonl")}
    arts = [x for x in (json.loads(p.read_bytes()) for p in (succ / "registers/receipts").iterdir()) if x["gate_id"] == bs.RESEALED[1]]
    more = 0
    for x in arts:
        i = idents[(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"])]
        want = bs.receipts.copy_records_digest(i, a, r)
        assert x["payload"]["copy_records_sha256"] == want
        more += want != bs.receipts.copy_records_digest(i, [], [])
    assert more                                                    # the fixture has a copy for which it matters


@pytest.mark.parametrize("gate,field", [(0, "identity_record_sha256"), (1, "copy_records_sha256")])
def test_the_proof_finds_a_receipt_that_seals_other_records(small, gate, field):
    succ = successor(small)
    p = next(p for p in (succ / "registers/receipts").iterdir() if json.loads(p.read_bytes())["gate_id"] == bs.RESEALED[gate])
    a = json.loads(p.read_bytes())
    a["payload"][field] = "0" * 64
    p.write_bytes(json.dumps(a).encode())
    assert any("seals other records" in x for x in bs.prove(small[0], succ, small[1])["problems"])


def test_the_report_counts_the_text_files(small):
    succ = successor(small)
    assert bs.prove(small[0], succ, small[1])["text_files"] == sum(p.is_file() for f in bs.FOLDERS for p in (succ / f).rglob("*"))


def rewrite(stage, name, change):
    p = stage / "exchange" / name
    r = [json.loads(x) for x in p.read_bytes().decode().split("\n") if x]
    change(r)
    p.write_bytes(bs.canonical.dumps_jsonl(r))


def other(r):
    return next(x for x in r if x["doc_id"] != DOC)


@pytest.mark.parametrize("name,change", [
    ("identities.jsonl", lambda r: other(r)["research_eligibility"].update(basis=["TEXT_RELIABLE_NATIVE"])),
    ("identities.jsonl", lambda r: other(r)["research_eligibility"].update(quoting_permitted=not other(r)["research_eligibility"]["quoting_permitted"])),
    ("identities.jsonl", lambda r: next(x for x in r if x["doc_id"] == DOC)["research_eligibility"].update(whole_work_claims_permitted="changed")),
    ("identities.jsonl", lambda r: next(x for x in r if x["doc_id"] == DOC)["representation"].update(completeness_basis="something else")),
    ("identities.jsonl", lambda r: r.remove(other(r))),
    ("admissions.jsonl", lambda r: r[0].update(decision="CHANGED")),
    ("admissions.jsonl", lambda r: r[0].update(application_eligible=not r[0]["application_eligible"])),
    ("admissions.jsonl", lambda r: r.pop()),
    *((n, lambda r: r.pop()) for n in ("taxonomy.jsonl", "anchors.jsonl", "relationships.jsonl", "reviewed_records.jsonl")),
])
def test_the_proof_finds_any_other_change(small, name, change):
    succ = successor(small)
    rewrite(succ, name, change)
    assert bs.prove(small[0], succ, small[1])["problems"]


@pytest.mark.parametrize("change", [
    lambda m: m["files"][0].update(records=99), lambda m: m["files"][0].update(sha256="0" * 64), lambda m: m.update(added=1),
    lambda m: m["pinned_inputs"].update(restricted_register_sha256="0" * 64), lambda m: m["pinned_inputs"]["git"].pop(0)])
def test_the_proof_finds_a_changed_manifest(small, change):
    succ = successor(small)
    p = succ / "exchange/GENERATION.json"
    m = json.loads(p.read_bytes())
    change(m)
    p.write_bytes(json.dumps(m).encode())
    assert bs.prove(small[0], succ, small[1])["problems"]


def test_the_proof_finds_a_missing_or_added_exchange_file_and_a_lost_configuration(small):
    succ = successor(small)
    extra = succ / "exchange/more.jsonl"
    extra.write_bytes(b"")
    assert "the exchange files are not the same" in bs.prove(small[0], succ, small[1])["problems"]
    extra.unlink()
    next((succ / "producer_config").iterdir()).unlink()
    assert any("producer configurations" in x for x in bs.prove(small[0], succ, small[1])["problems"])


def test_the_proof_finds_a_changed_receipt_or_text(small):
    succ = successor(small)
    t = next((succ / "derivatives").rglob("*.txt"))
    was = t.read_bytes()
    t.write_bytes(was + b"x")
    assert "text files differ" in bs.prove(small[0], succ, small[1])["problems"]
    t.write_bytes(was)
    p = next(p for p in (succ / "registers/receipts").iterdir() if json.loads(p.read_bytes())["gate_id"].startswith("G01"))
    a = json.loads(p.read_bytes())
    a["payload"]["measured_bytes"] = 1
    p.write_bytes(json.dumps(a).encode())
    assert any(x.startswith("receipts") for x in bs.prove(small[0], succ, small[1])["problems"])


@pytest.mark.parametrize("change", [{"sha256": "0" * 64}, {"page_count": 99}, {"bytes": 1}, {"doc_id": "another"},
                                    {"qualification_class": "J_JUDGMENT_PAGE_I_OF_N"}, {"examination": None}])
def test_an_entry_that_does_not_fit_is_refused(small, change):
    with pytest.raises(SystemExit):
        bs.build(small[0], {**small[1], **change}, "b" * 40, COMMIT)


def test_a_second_reason_or_a_changed_predecessor_is_refused(small):
    stage, entry, _ = small
    with pytest.raises(SystemExit):                                # a file that SHA256SUMS does not describe
        rewrite(stage, "identities.jsonl", lambda r: other(r).update(doc_id="x"))
        bs.build(stage, entry, "b" * 40, COMMIT)
    ident = next(x for x in bs.rows(stage, "identities.jsonl") if x["doc_id"] == DOC)
    ident["research_eligibility"]["basis"].append("EMBEDDED_IMAGES_NOT_EXTRACTED")
    with pytest.raises(SystemExit, match="only reason"):
        bs.changed_identity(ident, entry)


@pytest.mark.parametrize("body,fault", [(text(3), None), (text(3, missing=2), "page 2"), (text(2), "order"),
                                        (text(3) + "\ufffd".encode(), "1 unreadable")])
def test_text_faults(body, fault):
    r = bs.text_faults(body.decode(), 3)
    assert (r == []) if fault is None else any(fault in x for x in r)
