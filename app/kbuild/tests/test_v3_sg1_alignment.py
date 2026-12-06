"""V3 Stream A P2-2b: the build-side SG-1 relabel check follows the contract reference (mimamsa_contract.c16.legacy;
B01 §5.3): a v1 record whose copy is a v7 candidate is refused UNLESS an eligible effective C16 admission exists for
exactly that (doc_id, sha256). Every other case keeps the earlier refusal."""
from __future__ import annotations

from mimamsa_contract.c16 import legacy as ref
from mimamsa_kbuild.release import eligible_c16_keys, legacy_issues

H = "a" * 64
PIN = ("hariomahlawat/mimamsa-corpus", "f" * 40)


def doc(did="aft-guw-2017-oa-1", h=H):
    return {"doc_id": did, "source_copy": {"sha256": h},
            "provenance": {"hf": {"repo": PIN[0], "revision": PIN[1]}},
            "status_axes": {"publication": {"value": "PUBLISHED"}}, "restriction": {"eligibility": "ELIGIBLE_ALL_USERS"}}


def adm(aid, did="aft-guw-2017-oa-1", h=H, eligible=True, decision="ADMITTED", supersedes=None):
    return {"admission_id": aid, "subject": {"doc_id": did, "source_copy_sha256": h}, "application_eligible": eligible,
            "decision": decision, "supersedes_admission_id": supersedes}


def ident(did="aft-guw-2017-oa-1", h=H):
    return {"doc_id": did, "source_copy": {"sha256": h}}


def codes(d, idents, adms):
    return [x["code"] for x in legacy_issues([d], idents, adms, {PIN}, {H})]


def ref_codes(d, idents, adms):
    governed = {(i["doc_id"], i["source_copy"]["sha256"]) for i in idents} | \
               {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]) for a in adms}
    return [i.code for i in ref.legacy_issues(d, c16_governed=governed, eligible_c16=eligible_c16_keys(adms),
                                               candidate_shas={H}, excluded=set())]


def test_v7_candidate_with_eligible_admission_is_established():
    d, i, a = doc(), [ident()], [adm("ADM-1")]
    assert codes(d, i, a) == [] == ref_codes(d, i, a)


def test_v7_candidate_without_any_admission_is_refused():
    assert codes(doc(), [], []) == ["C16_LEGACY_NOT_ESTABLISHED"]
    assert ref_codes(doc(), [], []) == ["C16_LEGACY_NOT_ESTABLISHED"]


def test_held_or_rejected_or_not_eligible_admission_is_refused():
    for a in (adm("ADM-1", eligible=False, decision="HELD_ACCESS_REVIEW"), adm("ADM-1", eligible=False, decision="REJECTED_NOT_RELEVANT"),
              adm("ADM-1", eligible=False)):
        assert "C16_LEGACY_NOT_ESTABLISHED" in codes(doc(), [ident()], [a])
        assert "C16_LEGACY_NOT_ESTABLISHED" in ref_codes(doc(), [ident()], [a])


def test_admission_for_another_doc_id_with_the_same_bytes_does_not_establish():
    a = [adm("ADM-1", did="aft-guw-2017-oa-2")]
    assert "C16_LEGACY_NOT_ESTABLISHED" in codes(doc(), [ident("aft-guw-2017-oa-2")], a)
    assert "C16_LEGACY_NOT_ESTABLISHED" in ref_codes(doc(), [ident("aft-guw-2017-oa-2")], a)


def test_a_later_revision_withdrawing_eligibility_is_refused():
    a = [adm("ADM-1"), adm("ADM-2", eligible=False, decision="HELD_RECHECK", supersedes="ADM-1")]
    assert "C16_LEGACY_NOT_ESTABLISHED" in codes(doc(), [ident()], a)
    assert "C16_LEGACY_NOT_ESTABLISHED" in ref_codes(doc(), [ident()], a)


def test_eligible_admission_does_not_rescue_missing_provenance():
    d = doc()
    d["provenance"] = {}
    assert "C16_LEGACY_NOT_ESTABLISHED" in codes(d, [ident()], [adm("ADM-1")])


def test_convert_canonical_keeps_v7_copies_staged_unless_admitted():
    import inspect
    from mimamsa_kbuild import real_corpus
    src = inspect.getsource(real_corpus.convert_canonical)
    assert "if h in v7_shas and (did, h) not in eligible_c16:" in src
    assert inspect.signature(real_corpus.convert_canonical).parameters["eligible_c16"].default == frozenset()
