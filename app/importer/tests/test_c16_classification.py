"""B01 label-reading validation (`c16.classification_issues`): adversarial regressions.

The pinned adapter's classifications for every observed local path are MANDATORY and byte-identical; contract
2.0/2.1 defines no way to admit any further label-based classification, so every extra or changed one is refused
with a specific code (see the function's docstring). Each adversarial case is also run through
`presence_only_da0775b6`, a faithful copy of the weakened check of commit da0775b6 (the observation must merely have
some classification; the AR/AFT reading checks unchanged), to show that check would have admitted the bad data.

`r6_shaped` reproduces, on synthetic paths and names, the relationship shape of the C16 producer's R6 package
(`legal_knowledge/audit_work/C16-LOCAL-CORPUS/c16_exchange_v21.py` `project_relationships`, producer commit
61256c56 on `codex/c16-local-corpus-reconciliation`). The real R6 package is not in git; its aggregate comparison is in
`app/b1/evidence/c16_b01_classification/B01_CLASSIFICATION_REPORT.md`.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import c16_cases as cc  # noqa: E402
from mimamsa_contract.c16 import adapters, canonical  # noqa: E402
from mimamsa_importer import c16  # noqa: E402

CP = cc.Corpus()
MISMATCH = "C16_CLASSIFICATION_MISMATCH"
NESTED = "Court Martial/Rules Chapter V/AR 22, 23 - Lt Col B01 Example v Union of India.docx"
TRIBUNAL = "Tribunal/AFT 14 - Sub B01 Example v Union of India.docx"
AFT_ACT = "Tribunal/AFT Act 14 - Sub B01 Example v Union of India.docx"


def _jl(b: bytes):
    return [json.loads(x) for x in b.decode("utf-8").split("\n") if x]


def case(path=None):
    """(identities, relationships, E identity) of the synthetic exchange, the owner file 'E' at `path`."""
    files, _, ids, _ = cc.exchange(CP, e_path=path)
    return list(ids.values()), _jl(files["relationships.jsonl"]), ids["E"]


def label(rels, category=None, node=None):
    for r in rels:
        if r["evidentiary_basis"] in c16.LABEL_BASES and (category is None or r["category"] == category) \
                and (node is None or r["target"].get("node_id") == node):
            return r
    raise AssertionError("no such classification")


def rehash(r):
    """An honest-looking producer recomputes the id, so C16_ID_MISMATCH never fires and only this check can refuse."""
    r["relationship_id"] = canonical.relationship_id(r)
    return r


def codes(idents, rels):
    return {i.code for i in c16.classification_issues(idents, rels, [])}


def presence_only_da0775b6(idents, rels):
    """da0775b6's check: refuse an observed local path only when it has no label-based relationship at all; the
    expected relationships are computed and then never compared. The AR/AFT reading checks are unchanged there."""
    out, groups = set(), {}
    for r in rels:
        if r["evidentiary_basis"] not in c16.LABEL_BASES:
            continue
        cp, s = r.get("classification_provenance"), r["subject"]
        if not cp:
            out.add(MISMATCH)
            continue
        groups.setdefault((s["doc_id"], s["source_copy_sha256"], canonical.canonical_bytes(s.get("graph_node_ref")),
                           cp["collection"], cp["relative_path"], cp.get("inventory_id")), []).append(r)
    for d in idents:
        for o in d["provenance"].get("observations") or []:
            if str(o.get("collection", "")).startswith("local:"):
                groups.setdefault((d["doc_id"], d["source_copy"]["sha256"], canonical.canonical_bytes(d["work_identity"].get("graph_node_ref")),
                                   o["collection"], o["relative_path"], o.get("inventory_id")), [])
    if any(not rs for rs in groups.values()):
        out.add(MISMATCH)
    return out | {c for c in codes(idents, rels) if c.startswith("C16_READING_")}


def refused(idents, rels, *expected):
    got = codes(idents, rels)
    assert {MISMATCH, *expected} <= got, got
    return got


# ------------------------------------------------------------------------------------------------ honest producers

@pytest.mark.parametrize("path", [None, NESTED, TRIBUNAL, AFT_ACT])
def test_pinned_adapter_output_is_accepted(path):
    idents, rels, _ = case(path)
    assert codes(idents, rels) == set()


def test_pinned_rule_set_is_what_the_adapter_emits():
    """PINNED_CLASSIFICATION_RULES is exactly the adapter's rule ids and version (no silent drift either way)."""
    rules = set()
    for p in ("A/AR 22 - x.docx", "AR 22/x.docx", "AA 69, 70 - x.pdf", "AFT Act 14 - x.pdf", "AR 22-25 - x.pdf"):
        rules |= {(r["source"]["rule_id"], r["source"]["rule_version"])
                  for r in adapters.classify_path(p, doc_id="d", sha="0" * 64, subject_node="JUD:d", collection="local:x")}
    assert rules == set(c16.PINNED_CLASSIFICATION_RULES)


# ------------------------------------------------------------------------------- unresolved graph node references

def test_unresolved_graph_node_with_pinned_output_is_accepted():
    idents, rels, e = case(NESTED)
    unresolved = {"unresolved": "NOT_DETERMINED"}
    e["work_identity"]["graph_node_ref"] = unresolved
    for r in rels:
        if r["subject"]["doc_id"] == e["doc_id"]:
            r["subject"]["graph_node_ref"] = copy.deepcopy(unresolved)
            rehash(r)
    assert codes(idents, rels) == set()


def test_unresolved_graph_node_does_not_shield_an_altered_classification():
    idents, rels, e = case(NESTED)
    e["work_identity"]["graph_node_ref"] = {"unresolved": "NOT_DETERMINED"}
    for r in rels:
        if r["subject"]["doc_id"] == e["doc_id"]:
            r["subject"]["graph_node_ref"] = {"unresolved": "NOT_DETERMINED"}
    rehash(label(rels, node="PROV:AR-1954:r.23"))["target"]["node_id"] = "PROV:AR-1954:r.32"
    rehash(label(rels, node="PROV:AR-1954:r.32"))
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


def test_relationships_on_another_node_than_the_unresolved_identity_are_refused():
    idents, rels, e = case(NESTED)
    e["work_identity"]["graph_node_ref"] = {"unresolved": "NOT_DETERMINED"}
    for r in rels:
        if r["subject"]["doc_id"] == e["doc_id"]:
            r["subject"]["graph_node_ref"] = {"unresolved": "AMBIGUOUS_REFERENCE"}
    refused(idents, rels, "C16_CLASSIFICATION_PROVENANCE", "C16_CLASSIFICATION_MISSING")


# ------------------------------------------------------------------------------------ incorrect provision readings

@pytest.mark.parametrize("edit", [
    lambda r: r["target"].update(node_id="PROV:AR-1954:r.23"),                               # AR 22 read as r.23
    lambda r: r["target"].update(node_id="PROV:AA-1950:s.22"),                               # AR 22 as the Army Act
    lambda r: r.update(target={"resolved": False, "node_id": None, "raw_reference": "AR 22",
                               "unresolved": {"unresolved": "AMBIGUOUS_REFERENCE", "note": "x"}}),  # read, then dropped
], ids=["wrong-rule-number", "wrong-instrument", "resolved-made-unresolved"])
def test_incorrect_provision_association_is_refused(edit):
    idents, rels, _ = case()
    r = label(rels, node="PROV:AR-1954:r.22")
    edit(r)
    rehash(r)
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


def test_provision_moved_to_a_path_that_does_not_name_it_is_refused():
    """The r.23 association of the nested file is re-filed under the folder component (FOLDER_PATH, component 1)."""
    idents, rels, _ = case(NESTED)
    r = label(rels, node="PROV:AR-1954:r.23")
    r["evidentiary_basis"] = "FOLDER_PATH"
    r["source"]["rule_id"] = "C16-FOLDER-PROVLIST"
    r["classification_provenance"].update(path_component=1)
    rehash(r)
    refused(idents, rels, "C16_CLASSIFICATION_FABRICATED", "C16_CLASSIFICATION_MISSING")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


# ------------------------------------------------------------------------------- missing mandatory classifications

@pytest.mark.parametrize("drop", ["classified_under_subject", "PROV:AR-1954:r.23"])
def test_missing_mandatory_classification_is_refused(drop):
    idents, rels, _ = case(NESTED)
    gone = label(rels, category=drop) if drop.startswith("classified") else label(rels, node=drop)
    rels = [r for r in rels if r is not gone]
    refused(idents, rels, "C16_CLASSIFICATION_MISSING")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


def test_every_classification_of_an_observed_path_missing_is_refused():
    idents, rels, _ = case()
    rels = [r for r in rels if r["evidentiary_basis"] not in c16.LABEL_BASES]
    refused(idents, rels, "C16_CLASSIFICATION_MISSING")


# ---------------------------------------------------------------------------- fabricated additional classifications

def _extra_from(r, **changes):
    x = copy.deepcopy(r)
    for k, v in changes.items():
        if k == "cp":
            x["classification_provenance"].update(v)
        elif k == "rule":
            x["source"].update(v)
        else:
            x[k] = v
    return rehash(x)


def test_fabricated_pinned_rule_provision_is_refused():
    """A plausible extra 'AR 99' candidate under the pinned file-name rule: D1 holds, so only this check refuses it."""
    idents, rels, _ = case()
    base = label(rels, node="PROV:AR-1954:r.22")
    rels.append(_extra_from(base, target={"resolved": True, "node_id": "PROV:AR-1954:r.99"}, cp={"matched_text": "AR 99"}))
    got = refused(idents, rels, "C16_CLASSIFICATION_FABRICATED")
    assert "C16_READING_AR" not in got
    assert presence_only_da0775b6(idents, rels) == set()


def test_duplicate_of_a_mandatory_classification_is_refused():
    idents, rels, _ = case()
    rels.append(copy.deepcopy(label(rels, node="PROV:AR-1954:r.22")))
    refused(idents, rels, "C16_CLASSIFICATION_FABRICATED")
    assert presence_only_da0775b6(idents, rels) == set()


def test_extra_ancestor_subject_classification_is_refused():
    idents, rels, _ = case(NESTED)
    sub = label(rels, category="classified_under_subject")
    rels.append(_extra_from(sub, target={"resolved": True, "node_id": adapters.local_subject_id(["Court Martial"])},
                            cp={"path_component": 0, "matched_text": "Court Martial"}))
    refused(idents, rels, "C16_CLASSIFICATION_FABRICATED")
    assert presence_only_da0775b6(idents, rels) == set()


def test_extension_under_an_unpinned_rule_is_refused():
    """No contract 2.0/2.1 register admits a producer rule (R8): an unconfirmed rule id or version is unauthorised."""
    idents, rels, _ = case()
    base = label(rels, node="PROV:AR-1954:r.22")
    for rule in ({"rule_id": "C16-PROVISION-NAVIGATION"}, {"rule_version": "1.2"}):
        extra = _extra_from(base, target={"resolved": True, "node_id": "PROV:AR-1954:r.99"}, cp={"matched_text": "AR 99"}, rule=rule)
        refused(idents, rels + [extra], "C16_CLASSIFICATION_UNAUTHORISED_RULE")
        assert presence_only_da0775b6(idents, rels + [extra]) == set()


def test_self_consistent_classifications_for_an_unobserved_path_are_refused():
    """Pinned-adapter output for a path the identity was never observed at. The pre-da0775b6 byte comparison admitted
    this too (each group was compared with itself); provenance must bind to an observation."""
    idents, rels, e = case()
    o = e["provenance"]["observations"][0]
    rels += adapters.classify_path("Army Rules/AR 30 - Planted Example v Union of India.docx", doc_id=e["doc_id"],
                                   sha=e["source_copy"]["sha256"], subject_node=e["work_identity"]["graph_node_ref"],
                                   collection=o["collection"], inventory_id=o["inventory_id"])
    got = refused(idents, rels, "C16_CLASSIFICATION_PROVENANCE")
    assert "C16_CLASSIFICATION_MISSING" not in got        # the real observation is intact
    assert presence_only_da0775b6(idents, rels) == set()


# --------------------------------------------------------------------------- altered classification provenance

@pytest.mark.parametrize("cp_edit,code", [
    ({"path_component": 0}, "C16_CLASSIFICATION_FABRICATED"),
    ({"matched_text": "AR 22, 23"}, "C16_CLASSIFICATION_ALTERED"),
    ({"abbreviation_expansion": {"abbreviation": "AR", "alternatives": [], "lexicon_ref": "C16-ABBREVIATION-LEXICON/2.0",
                                 "expansion": adapters.ABBREVIATIONS["AR"]["expansion"]}}, "C16_CLASSIFICATION_ALTERED"),
    ({"inventory_id": "L-00000000000000000000"}, "C16_CLASSIFICATION_PROVENANCE"),
    ({"relative_path": "Army Rules/AR 22 - Another Example v Union of India.docx"}, "C16_CLASSIFICATION_PROVENANCE"),
    ({"collection": "local:another-collection"}, "C16_CLASSIFICATION_PROVENANCE"),
], ids=["path-component", "matched-text", "lexicon-ref", "inventory-id", "relative-path", "collection"])
def test_altered_classification_provenance_is_refused(cp_edit, code):
    idents, rels, _ = case()
    r = label(rels, node="PROV:AR-1954:r.22")
    r["classification_provenance"].update(cp_edit)
    rehash(r)
    refused(idents, rels, code)
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


@pytest.mark.parametrize("edit", [
    lambda r: r.update(uncertainty="Producer reading."),
    lambda r: r["source"].update(producer={"name": "another-producer", "version": "9", "commit": None, "config_sha256": None}),
    lambda r: r.update(verification="CANDIDATE"),
], ids=["uncertainty", "producer", "verification"])
def test_altered_subject_classification_content_is_refused(edit):
    """No field of a mandatory classification is producer-variable under 2.0/2.1: any change is refused."""
    idents, rels, _ = case(NESTED)
    r = label(rels, category="classified_under_subject")
    edit(r)
    rehash(r)
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


# ------------------------------------------------------------------------- AR and AFT abbreviation interpretations

def test_ar_read_as_army_regulations_is_refused_twice():
    idents, rels, _ = case()
    r = label(rels, node="PROV:AR-1954:r.22")
    r["classification_provenance"]["abbreviation_expansion"]["expansion"] = "Army Regulations (producer reading)"
    rehash(r)
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED", "C16_READING_AR")
    assert MISMATCH not in presence_only_da0775b6(idents, rels)


def test_ar_pointed_at_another_instrument_is_refused():
    idents, rels, _ = case()
    r = label(rels, node="PROV:AR-1954:r.22")
    r["target"]["node_id"] = "PROV:RA-1987:para.22"
    rehash(r)
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED", "C16_READING_AR")


def test_bare_aft_disguised_as_an_explicit_aft_act_reference_is_refused():
    """'AFT 14 - ...' names the forum (D2). A forged association that also forges matched text 'AFT Act 14' and
    abbreviation 'AFT ACT' passes every D2 reading check: only the recomputation from the observed path refuses it."""
    idents, rels, _ = case(TRIBUNAL)
    assert [r for r in rels if r["category"] == "associated_with_provision" and r["evidentiary_basis"] in c16.LABEL_BASES] == []
    sub = label(rels, category="classified_under_subject")
    forged = _extra_from(sub, category="associated_with_provision", evidentiary_basis="FILENAME_PATTERN", verification="CANDIDATE",
                         target={"resolved": True, "node_id": "PROV:AFT-2007:s.14"}, rule={"rule_id": "C16-FN-PROVLIST"},
                         cp={"path_component": -1, "matched_text": "AFT Act 14", "abbreviation_expansion": {
                             "abbreviation": "AFT ACT", "expansion": adapters.ABBREVIATIONS["AFT ACT"]["expansion"],
                             "lexicon_ref": adapters.ABBREV_LEXICON_REF, "alternatives": []}})
    got = refused(idents, rels + [forged], "C16_CLASSIFICATION_FABRICATED")
    assert "C16_READING_AFT" not in got
    assert presence_only_da0775b6(idents, rels + [forged]) == set()


def test_bare_aft_read_as_the_act_is_refused_twice():
    idents, rels, _ = case(TRIBUNAL)
    sub = label(rels, category="classified_under_subject")
    forged = _extra_from(sub, category="associated_with_provision", evidentiary_basis="FILENAME_PATTERN", verification="CANDIDATE",
                         target={"resolved": True, "node_id": "PROV:AFT-2007:s.14"}, rule={"rule_id": "C16-FN-PROVLIST"},
                         cp={"path_component": -1, "matched_text": "AFT 14", "abbreviation_expansion": {
                             "abbreviation": "AFT", "expansion": "Armed Forces Tribunal Act, 2007",
                             "lexicon_ref": adapters.ABBREV_LEXICON_REF, "alternatives": []}})
    refused(idents, rels + [forged], "C16_CLASSIFICATION_FABRICATED", "C16_READING_AFT")
    assert MISMATCH not in presence_only_da0775b6(idents, rels + [forged])


def test_explicit_aft_act_reference_read_as_the_forum_is_refused():
    """The converse misreading: the producer drops the AFT Act s.14 candidate the explicit reference yields."""
    idents, rels, _ = case(AFT_ACT)
    gone = label(rels, node="PROV:AFT-2007:s.14")
    rels = [r for r in rels if r is not gone]
    refused(idents, rels, "C16_CLASSIFICATION_MISSING")
    assert presence_only_da0775b6(idents, rels) == set()


# -------------------------------------------------------- the R6 producer shape (synthetic paths and names)

def r6_shaped(e) -> list[dict]:
    """The relationships `project_relationships` (c16_exchange_v21.py at 61256c56) emits for one observation: one
    subject classification per folder level with hyphen-joined slugs, every provision under rule
    C16-PROVISION-NAVIGATION with the whole label as matched text, the producer's own lexicon reference and AA reading,
    and its own uncertainty texts. Built with `adapters._classification`, as the producer does."""
    o = e["provenance"]["observations"][0]
    path = o["relative_path"]
    folders, stem = path.split("/")[:-1], path.split("/")[-1].rsplit(".", 1)[0]
    ctx = dict(doc_id=e["doc_id"], sha=e["source_copy"]["sha256"], subject_node=e["work_identity"]["graph_node_ref"],
               collection=o["collection"], rel_path=path, inventory_id=o["inventory_id"])
    out = [adapters._classification("classified_under_subject",
                                     target={"resolved": True, "node_id": "SUBJ:local:" + "-".join(adapters.slug(f) for f in folders[:i + 1])},
                                     basis="FOLDER_PATH", component=i, matched=folders[i], expansion=None,
                                     verification="CURATED_NAVIGATION", rule="C16-FOLDER-SUBJECT",
                                     uncertainty="Owner folder classification is a navigation aid, not an established legal finding.", **ctx)
           for i in range(len(folders))]
    p = adapters.parse_provision_label(stem)
    reading = {"AR": "Army Rules, 1954 (owner decision for the local classified collection)", "AA": "Army Act, 1950"}[p["abbr"]]
    code = adapters.ABBREVIATIONS[p["abbr"]]
    for n in p["numbers"]:
        out.append(adapters._classification(
            "associated_with_provision", target={"resolved": True, "node_id": f"PROV:{code['code']}:{code['prefix']}.{n}"},
            basis="FILENAME_PATTERN", component=-1, matched=stem, verification="CANDIDATE", rule="C16-PROVISION-NAVIGATION",
            expansion={"abbreviation": p["abbr"], "expansion": reading, "lexicon_ref": "C16-ABBREVIATION-LEXICON/2.0", "alternatives": []},
            uncertainty="Provision association is an automated filename or folder candidate, not a legal finding.", **ctx))
    return out


@pytest.mark.parametrize("path", [NESTED, "Army Act/Chapter 7 Punishments/AA 71, 73 - Ex Nk B01 Example v Union of India.pdf"])
def test_r6_producer_shape_is_refused_not_admitted(path):
    """The original incompatibility, reproduced: every difference class seen in the R6 package (see the report)."""
    idents, rels, e = case(path)
    rels = [r for r in rels if r["evidentiary_basis"] not in c16.LABEL_BASES] + r6_shaped(e)
    refused(idents, rels, "C16_CLASSIFICATION_ALTERED", "C16_CLASSIFICATION_FABRICATED",
            "C16_CLASSIFICATION_UNAUTHORISED_RULE", "C16_CLASSIFICATION_MISSING")
    assert presence_only_da0775b6(idents, rels) == set()


def test_r6_producer_shape_reprojected_with_the_pinned_adapter_is_accepted():
    """The contract-conformant remedy on the producer side: emit `adapters.classify_path` for each observation."""
    idents, rels, e = case(NESTED)
    o = e["provenance"]["observations"][0]
    rels = [r for r in rels if r["evidentiary_basis"] not in c16.LABEL_BASES] + adapters.classify_path(
        o["relative_path"], doc_id=e["doc_id"], sha=e["source_copy"]["sha256"], subject_node=e["work_identity"]["graph_node_ref"],
        collection=o["collection"], inventory_id=o["inventory_id"])
    assert codes(idents, rels) == set()
