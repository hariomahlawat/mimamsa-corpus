"""V3A-04: the judicial-treatment export is held from commissioning and fails closed.

Synthetic families and synthetic source bytes only (no held text, no manual wording). Codex's adverse case: a KEPT
treatment with an unresolved source proposition id and an invented quote, under each adverse examiner disposition
(NOT_EXAMINED, NOT_SUPPORTED, WRONG_TYPE, PASSAGE_NOT_COURTS_OWN), must not reach the feed and must not be labelled as
examined support, even when a gate with a verified release and a binding claiming every field is supplied.
"""
import hashlib
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from evstate import research_store as rs
from evstate.ports import fable_source as fs

CLOCK = lambda: "2026-12-09T00:00:00Z"  # noqa: E731
REL = "syn-release-1"
SRC_A = ("SYNTHETIC JUDGMENT A\n"
         "The appellant was tried by a court constituted under the example statute.\n"
         "We respectfully agree with the earlier view and follow it in deciding this appeal.\n"
         "Appeal dismissed.\n").encode("utf-8")
SRC_B = ("SYNTHETIC JUDGMENT B\n"
         "A trial begun after the fixed period has expired is without jurisdiction.\n").encode("utf-8")
QUOTE_A = "We respectfully agree with the earlier view and follow it"
QUOTE_P1 = "The appellant was tried by a court constituted under the example statute."
QUOTE_P2 = "A trial begun after the fixed period has expired is without jurisdiction."
INVENTED = "words that appear in no held judgment at all, invented for this test"
HAS_GIT = fs.read_bytes(fs.family_path("F05")) is not None


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def family(treatments, withdrawn=(), fam="F99"):
    return {"family": fam, "title": "synthetic", "legal_validation": "NONE",
            "propositions": [{"pid": f"{fam}-P01", "doc_id": "syn-a", "line": 2, "quote": QUOTE_P1, "passage_is": "HOLDING"},
                             {"pid": f"{fam}-P02", "doc_id": "syn-b", "line": 2, "quote": QUOTE_P2, "passage_is": "HOLDING"}],
            "treatments": list(treatments), "withdrawn_after_examination": list(withdrawn)}


def edge(tid="F99-T01", typ="FOLLOWS", frm="F99-P01", to="F99-P02", quote=QUOTE_A, line=3, decision="SUPPORTED", **kw):
    t = {"tid": tid, "type": typ, "from_pid": frm, "to_pid": to, "doc_id": "syn-a", "line": line, "quote": quote}
    if decision is not None:
        t["ai_examination"] = {"decision": decision, "explanation": "synthetic examiner note", "lines_read": "syn-a: 1-4"}
    t.update(kw)
    return t


def store(*fams):
    s = rs.ResearchStore(clock=CLOCK)
    for D in fams:
        s.load_family(json.dumps(D).encode("utf-8"), f"judicial_families/{D['family']}.json")
    return s


def release(docs=None):
    return rs.VerifiedRelease(REL, docs or {"syn-a": sha(SRC_A), "syn-b": sha(SRC_B)})


def gate(bindings, rel=None, pins=None, src=None):
    rel = rel or release()
    data = src if src is not None else {"syn-a": SRC_A, "syn-b": SRC_B}
    return rs.TreatmentExportGate(releases={rel.release_id: rel},
                                  verified_release_sha256=frozenset([rel.manifest_sha256()] if pins is None else pins),
                                  read_source=lambda r, d: data.get(d) if r == REL else None, bindings=bindings)


def honest_binding(s: rs.ResearchStore, edge_id: str, **over) -> dict:
    """What a binder would claim for an edge, taken from the stored edge itself (offsets found where possible)."""
    e = dict(zip(("family", "doc_id", "line", "quote", "from_pid", "to_pid", "examiner_decision", "record_json"),
                 s.db.execute("SELECT family, doc_id, line, quote, from_pid, to_pid, examiner_decision, record_json "
                              "FROM treatment_edge WHERE edge_id = ?", (edge_id,)).fetchone()))
    props = dict(s.db.execute("SELECT pid, doc_id FROM proposition").fetchall())
    line_text = {"syn-a": SRC_A, "syn-b": SRC_B}[e["doc_id"]].decode("utf-8").split("\n")[e["line"] - 1]
    start = line_text.find(e["quote"])
    b = {"release_id": REL, "family_sha256": s.db.execute("SELECT family_sha256 FROM family_load WHERE family = ?",
                                                           (e["family"],)).fetchone()[0],
         "source_doc_id": e["doc_id"], "source_sha256": sha({"syn-a": SRC_A, "syn-b": SRC_B}[e["doc_id"]]), "line": e["line"],
         "char_start": max(start, 0), "char_end": (start if start >= 0 else 0) + len(e["quote"]),
         "quote_sha256": sha(e["quote"].encode("utf-8")), "from_pid": e["from_pid"],
         "from_doc_id": props.get(e["from_pid"], "syn-a"), "to_pid": e["to_pid"], "to_doc_id": props.get(e["to_pid"], "syn-b"),
         "to_doc_sha256": sha({"syn-a": SRC_A, "syn-b": SRC_B}[props.get(e["to_pid"], "syn-b")]),
         "examiner_decision": e["examiner_decision"], "examiner_record_sha256": rs.examiner_record_sha256(e["record_json"])}
    b.update(over)
    return b


def assess(s, g=None):
    return {a["edge_id"]: a for a in s.treatment_export_assessment(g)}


class HeldFromCommissioning(unittest.TestCase):
    def test_feed_without_gate_raises_even_for_a_perfect_edge(self):
        s = store(family([edge()]))
        with self.assertRaises(rs.TreatmentExportHeld):
            s.treatment_feed()
        a = assess(s)["F99-T01"]
        self.assertFalse(a["exportable"])
        self.assertIn("NO_EXPORT_GATE_HELD_FROM_COMMISSIONING", a["reasons"])
        self.assertIsNone(a["binding"])
        self.assertFalse(rs.TREATMENT_EXPORT_COMMISSIONED)

    def test_no_sql_view_is_named_as_a_feed(self):
        s = store(family([edge()]))
        views = {r[0] for r in s.db.execute("SELECT name FROM sqlite_master WHERE type = 'view'")}
        self.assertNotIn("treatment_feed", views)
        self.assertIn("treatment_kept_unverified", views)


class CodexAdverseCase(unittest.TestCase):
    """Unresolved source id + invented quote, under each adverse disposition, with a gate that claims every field."""

    def _case(self, decision):
        dec = None if decision == "NOT_EXAMINED" else decision
        s = store(family([edge(tid="F99-T09", frm="F99-P404", quote=INVENTED, decision=dec)]))
        b = honest_binding(s, "F99-T09", char_start=0, char_end=len(INVENTED))
        g = gate({"F99-T09": b})
        return s, g

    def test_each_adverse_disposition_fails_closed(self):
        for decision in ("NOT_EXAMINED", "NOT_SUPPORTED", "WRONG_TYPE", "PASSAGE_NOT_COURTS_OWN"):
            with self.subTest(decision=decision):
                s, g = self._case(decision)
                self.assertEqual(s.treatment_feed(g), [])
                a = assess(s, g)["F99-T09"]
                self.assertFalse(a["exportable"])
                self.assertIn(f"EXAMINER_DECISION_{decision}", a["reasons"])
                self.assertIn("SOURCE_PROPOSITION_UNRESOLVED", a["reasons"])
                self.assertIn("QUOTE_NOT_VERBATIM_AT_LOCATOR", a["reasons"])
                self.assertIsNone(a["binding"])
                self.assertNotRegex(a["label"], r"AI-examined|decision: supported|quote verified")
                self.assertIn("quote not verified", a["label"])
                if decision == "NOT_EXAMINED":
                    self.assertIn("not examined", a["label"])

    def test_every_adverse_decision_alone_fails_closed_on_an_otherwise_perfect_edge(self):
        for decision in rs.ADVERSE_DECISIONS:
            with self.subTest(decision=decision):
                s = store(family([edge(decision=None if decision == "NOT_EXAMINED" else decision)]))
                g = gate({"F99-T01": honest_binding(s, "F99-T01")})
                self.assertEqual(s.treatment_feed(g), [])
                self.assertEqual(assess(s, g)["F99-T01"]["reasons"], [f"EXAMINER_DECISION_{decision}"])

    def test_supported_decision_with_unresolved_source_or_invented_quote_still_fails(self):
        s = store(family([edge(tid="F99-T07", frm="F99-P404"), edge(tid="F99-T08", quote=INVENTED)]))
        g = gate({t: honest_binding(s, t) for t in ("F99-T07", "F99-T08")})
        self.assertEqual(s.treatment_feed(g), [])
        A = assess(s, g)
        self.assertIn("SOURCE_PROPOSITION_UNRESOLVED", A["F99-T07"]["reasons"])
        self.assertIn("QUOTE_NOT_VERBATIM_AT_LOCATOR", A["F99-T08"]["reasons"])


class FullyVerifiedEdge(unittest.TestCase):
    def test_exports_with_bindings_label_and_qualifications(self):
        s = store(family([edge()]))
        g = gate({"F99-T01": honest_binding(s, "F99-T01")})
        feed = s.treatment_feed(g)
        self.assertEqual([f["edge_id"] for f in feed], ["F99-T01"])
        f = feed[0]
        self.assertFalse(f["commissioned"])
        self.assertEqual(f["legal_validation"], "NONE")
        self.assertEqual(f["binding"]["release_id"], REL)
        self.assertEqual(f["binding"]["source_sha256"], sha(SRC_A))
        self.assertEqual(f["binding"]["release_manifest_sha256"], release().manifest_sha256())
        self.assertEqual(SRC_A.decode().split("\n")[2][f["binding"]["char_start"]:f["binding"]["char_end"]], f["quote"])
        self.assertEqual(f["examiner_explanation"], "synthetic examiner note")
        self.assertIn("AI examiner decision: supported; quote verified verbatim", f["label"])
        self.assertIn("not commissioned; not legally validated", f["label"])

    def test_crlf_source_line_is_verbatim(self):
        src = SRC_A.replace(b"\n", b"\r\n")
        s = store(family([edge()]))
        rel = release({"syn-a": sha(src), "syn-b": sha(SRC_B)})
        g = gate({"F99-T01": honest_binding(s, "F99-T01", source_sha256=sha(src))}, rel=rel, src={"syn-a": src, "syn-b": SRC_B})
        self.assertEqual(len(s.treatment_feed(g)), 1)


class BindingNegatives(unittest.TestCase):
    """Each binding must hold on its own; one failure holds the edge."""

    def setUp(self):
        self.s = store(family([edge()]))
        self.good = honest_binding(self.s, "F99-T01")

    def held(self, g, reason):
        self.assertEqual(self.s.treatment_feed(g), [])
        a = assess(self.s, g)["F99-T01"]
        self.assertFalse(a["exportable"])
        self.assertTrue(any(r.startswith(reason) for r in a["reasons"]), a["reasons"])
        self.assertIsNone(a["binding"])

    def test_no_binding(self):
        self.held(gate({}), "NO_BINDING")

    def test_incomplete_binding(self):
        for f in rs.BINDING_FIELDS:
            with self.subTest(field=f):
                b = dict(self.good)
                del b[f]
                self.held(gate({"F99-T01": b}), "BINDING_INCOMPLETE")

    def test_release_not_pinned_as_verified(self):
        self.held(gate({"F99-T01": self.good}, pins=frozenset()), "RELEASE_NOT_VERIFIED")
        self.held(gate({"F99-T01": self.good}, pins=frozenset(["0" * 64])), "RELEASE_NOT_VERIFIED")

    def test_unknown_release(self):
        self.held(gate({"F99-T01": {**self.good, "release_id": "other"}}), "RELEASE_NOT_VERIFIED")

    def test_release_names_other_bytes(self):
        rel = release({"syn-a": "f" * 64, "syn-b": sha(SRC_B)})
        self.held(gate({"F99-T01": self.good}, rel=rel), "SOURCE_NOT_IN_RELEASE_AS_BOUND")

    def test_source_bytes_unavailable_or_altered(self):
        self.held(gate({"F99-T01": self.good}, src={}), "SOURCE_BYTES_UNAVAILABLE")
        self.held(gate({"F99-T01": self.good}, src={"syn-a": SRC_A + b" ", "syn-b": SRC_B}), "SOURCE_BYTES_HASH_MISMATCH")

    def test_source_not_utf8(self):
        bad = b"\xff\xfe" + SRC_A
        rel = release({"syn-a": sha(bad), "syn-b": sha(SRC_B)})
        self.held(gate({"F99-T01": {**self.good, "source_sha256": sha(bad)}}, rel=rel, src={"syn-a": bad, "syn-b": SRC_B}),
                  "SOURCE_NOT_UTF8")

    def test_locator(self):
        for over in ({"line": 2}, {"char_start": 1, "char_end": 1 + len(QUOTE_A)}, {"char_end": 10_000},
                     {"line": 99}, {"char_start": True}):
            with self.subTest(over=over):
                b = {**self.good, **over}
                g = gate({"F99-T01": b})
                a = assess(self.s, g)["F99-T01"]
                self.assertFalse(a["exportable"], over)
                self.assertTrue({"BINDING_MISMATCH:line", "LOCATOR_OUT_OF_RANGE", "QUOTE_NOT_VERBATIM_AT_LOCATOR"} & set(a["reasons"]),
                                a["reasons"])

    def test_identity_and_decision_fields(self):
        for k, v in (("from_pid", "F99-P02"), ("from_doc_id", "syn-b"), ("to_pid", "F99-P01"), ("to_doc_id", "syn-a"),
                     ("source_doc_id", "syn-b"), ("quote_sha256", "0" * 64), ("family_sha256", "0" * 64),
                     ("examiner_decision", "NOT_SUPPORTED"), ("examiner_record_sha256", "0" * 64)):
            with self.subTest(field=k):
                self.held(gate({"F99-T01": {**self.good, k: v}}), f"BINDING_MISMATCH:{k}")

    def test_whitespace_or_case_variant_quote_is_not_verbatim(self):
        for q in (QUOTE_A.replace(" ", "  ", 1), QUOTE_A.upper()):
            with self.subTest(q=q):
                s = store(family([edge(quote=q)]))
                g = gate({"F99-T01": honest_binding(s, "F99-T01", char_start=0, char_end=len(q))})
                self.assertEqual(s.treatment_feed(g), [])
                self.assertIn("QUOTE_NOT_VERBATIM_AT_LOCATOR", assess(s, g)["F99-T01"]["reasons"])


class TargetProvenance(unittest.TestCase):
    """Codex differential control on 15e0dc42: supported FOLLOWS, source fully bound, target document absent from the
    pinned release manifest. Must be held; there is no external-target exception."""

    def setUp(self):
        self.s = store(family([edge()]))
        self.b = honest_binding(self.s, "F99-T01")

    def held(self, g, reason):
        self.assertEqual(self.s.treatment_feed(g), [])
        a = assess(self.s, g)["F99-T01"]
        self.assertFalse(a["exportable"])
        self.assertIn(reason, a["reasons"])
        self.assertIsNone(a["binding"])
        self.assertNotIn("quote verified", a["label"])

    def test_codex_control_target_absent_from_release_is_held(self):
        rel = release({"syn-a": sha(SRC_A)})  # source fully bound; target doc syn-b not named
        self.held(gate({"F99-T01": self.b}, rel=rel), "TARGET_NOT_IN_RELEASE")

    def test_target_absent_even_when_bytes_are_readable(self):
        rel = release({"syn-a": sha(SRC_A)})
        self.held(gate({"F99-T01": self.b}, rel=rel, src={"syn-a": SRC_A, "syn-b": SRC_B}), "TARGET_NOT_IN_RELEASE")

    def test_target_named_with_other_bytes(self):
        rel = release({"syn-a": sha(SRC_A), "syn-b": "e" * 64})
        self.held(gate({"F99-T01": self.b}, rel=rel), "TARGET_NOT_IN_RELEASE_AS_BOUND")

    def test_target_bytes_unavailable_or_altered(self):
        self.held(gate({"F99-T01": self.b}, src={"syn-a": SRC_A}), "TARGET_BYTES_UNAVAILABLE")
        self.held(gate({"F99-T01": self.b}, src={"syn-a": SRC_A, "syn-b": SRC_B + b"x"}), "TARGET_BYTES_HASH_MISMATCH")

    def test_binding_claims_other_target_hash(self):
        self.held(gate({"F99-T01": {**self.b, "to_doc_sha256": "0" * 64}}), "TARGET_NOT_IN_RELEASE_AS_BOUND")

    def test_target_in_the_same_release_exports(self):
        feed = self.s.treatment_feed(gate({"F99-T01": self.b}))
        self.assertEqual([f["edge_id"] for f in feed], ["F99-T01"])
        self.assertEqual(feed[0]["binding"]["to_doc_sha256"], sha(SRC_B))

    def test_target_in_another_verified_release_does_not_count(self):
        other = rs.VerifiedRelease("syn-release-2", {"syn-b": sha(SRC_B)})
        rel = release({"syn-a": sha(SRC_A)})
        g = rs.TreatmentExportGate(releases={REL: rel, other.release_id: other},
                                   verified_release_sha256=frozenset([rel.manifest_sha256(), other.manifest_sha256()]),
                                   read_source=lambda r, d: {"syn-a": SRC_A, "syn-b": SRC_B}.get(d), bindings={"F99-T01": self.b})
        self.held(g, "TARGET_NOT_IN_RELEASE")


class UnresolvedAndQualified(unittest.TestCase):
    def test_target_case_not_held_is_unresolved(self):
        s = store(family([edge(to=None, to_case="Example v. Example (synthetic)")]))
        g = gate({"F99-T01": honest_binding(s, "F99-T01")})
        self.assertEqual(s.treatment_feed(g), [])
        self.assertIn("TARGET_UNRESOLVED", assess(s, g)["F99-T01"]["reasons"])

    def test_flagged_retyped_and_doubtful_are_held(self):
        s = store(family([edge(tid="F99-T01", needs_legal_review=True),
                          edge(tid="F99-T02", typ="QUALIFIES", type_as_extracted="EXPLAINS"),
                          edge(tid="F99-T03", decision="HOLDING_LABEL_DOUBTFUL")]))
        g = gate({t: honest_binding(s, t) for t in ("F99-T01", "F99-T02", "F99-T03")})
        self.assertEqual(s.treatment_feed(g), [])
        A = assess(s, g)
        self.assertIn("FLAGGED_FOR_LEGAL_REVIEW", A["F99-T01"]["reasons"])
        self.assertIn("RETYPED_BY_EXAMINER_PENDING_REVIEW", A["F99-T02"]["reasons"])
        self.assertIn("EXAMINER_DECISION_HOLDING_LABEL_DOUBTFUL", A["F99-T03"]["reasons"])

    def test_pending_negative_on_a_linked_proposition_holds_the_positive_edge(self):
        s = store(family([edge(tid="F99-T01"), edge(tid="F99-T02", typ="OVERRULES")]))
        g = gate({t: honest_binding(s, t) for t in ("F99-T01", "F99-T02")})
        self.assertEqual(s.treatment_feed(g), [])
        A = assess(s, g)
        self.assertIn("NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION:F99-T02", A["F99-T01"]["reasons"])
        self.assertIn("NEGATIVE_TREATMENT_NEEDS_LEGAL_APPROVAL", A["F99-T02"]["reasons"])
        q = next(q for q in A["F99-T01"]["qualifications"] if q["edge_id"] == "F99-T02")
        self.assertEqual(q["relation"], "NEGATIVE_TREATMENT_PENDING_LEGAL_APPROVAL")
        self.assertEqual(q["status"], "HELD")

    def test_contrary_and_withdrawn_edges_ride_along_with_an_exported_edge(self):
        wd = {"tid": "F99-T05", "type_as_extracted": "APPLIES", "from_pid": "F99-P01", "to_pid": "F99-P02", "doc_id": "syn-a",
              "line": 3, "decision": "NOT_SUPPORTED", "explanation": "synthetic"}
        s = store(family([edge(tid="F99-T01"),
                          edge(tid="F99-T03", typ="DISTINGUISHES", decision="HOLDING_LABEL_DOUBTFUL", needs_legal_review=True)],
                         withdrawn=[wd]))
        g = gate({t: honest_binding(s, t) for t in ("F99-T01", "F99-T03")})
        feed = s.treatment_feed(g)
        self.assertEqual([f["edge_id"] for f in feed], ["F99-T01"])
        quals = {q["edge_id"]: q for q in feed[0]["qualifications"]}
        self.assertEqual(quals["F99-T03"]["status"], "HELD")
        self.assertEqual(quals["F99-T03"]["relation"], "DISTINGUISHES")
        self.assertIn("EXAMINER_DECISION_HOLDING_LABEL_DOUBTFUL", quals["F99-T03"]["held_reasons"])
        self.assertEqual(quals["F99-T05"]["status"], "WITHDRAWN_AFTER_EXAMINATION")
        self.assertEqual(quals["F99-T05"]["examiner_decision"], "NOT_SUPPORTED")

    def test_worklist_labels_state_the_actual_decision(self):
        s = store(family([edge(tid="F99-T01", decision=None, needs_legal_review=True),
                          edge(tid="F99-T02", decision="WRONG_TYPE", needs_legal_review=True)]))
        labels = {i["id"]: i["label"] for i in s.review_worklist() if i["subject"] == "treatment_edge"}
        self.assertIn("not examined", labels["F99-T01"])
        self.assertIn("wrong type", labels["F99-T02"])
        for v in labels.values():
            self.assertNotRegex(v, r"AI-examined|decision: supported|quote verified")


@unittest.skipUnless(HAS_GIT, "research commit not available")
class PinnedEdges(unittest.TestCase):
    """The pinned 54 kept edges (49 previously in the feed). No disposition is changed; only export eligibility."""

    @classmethod
    def setUpClass(cls):
        cls.s = rs.ResearchStore(clock=CLOCK)
        rs.load_research_run(cls.s, fs.read_bytes, fs.MANIFESTS, fs.FAMILIES)
        cls.A = cls.s.treatment_export_assessment()

    def test_nothing_exports_and_dispositions_are_unchanged(self):
        self.assertEqual(len(self.A), 54)
        self.assertFalse(any(a["exportable"] for a in self.A))
        self.assertEqual(Counter(a["examiner_decision"] for a in self.A),
                         Counter({"SUPPORTED": 50, "WRONG_TYPE": 2, "HOLDING_LABEL_DOUBTFUL": 2}))
        previously = [a for a in self.A if a["type"] not in rs.GATED_TREATMENT_TYPES]
        self.assertEqual(len(previously), 49)
        own = Counter(tuple(sorted({r.split(":")[0] for r in a["reasons"]} - {"NO_EXPORT_GATE_HELD_FROM_COMMISSIONING"}))
                      for a in previously)
        self.assertEqual(own, Counter({(): 24, ("TARGET_UNRESOLVED",): 14, ("NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION",): 6,
                                       ("EXAMINER_DECISION_WRONG_TYPE", "FLAGGED_FOR_LEGAL_REVIEW", "RETYPED_BY_EXAMINER_PENDING_REVIEW"): 2,
                                       ("EXAMINER_DECISION_HOLDING_LABEL_DOUBTFUL", "FLAGGED_FOR_LEGAL_REVIEW"): 2,
                                       ("NEGATIVE_TREATMENT_PENDING_ON_LINKED_PROPOSITION", "TARGET_UNRESOLVED"): 1}))

    def test_feed_is_held_and_no_label_claims_examined_support(self):
        with self.assertRaises(rs.TreatmentExportHeld):
            self.s.treatment_feed()
        for a in self.A:
            self.assertNotRegex(a["label"], r"AI-examined|quote verified")
        empty = rs.TreatmentExportGate(releases={}, verified_release_sha256=frozenset(), read_source=lambda r, d: None)
        self.assertEqual(self.s.treatment_feed(empty), [])


class NoApplicationPort(unittest.TestCase):
    """The .NET application has no port of this feed at this pin; if one appears, it must carry the same gate."""

    def test_app_does_not_consume_the_research_treatment_feed(self):
        app = Path(__file__).resolve().parents[4] / "app"
        if not app.is_dir():
            self.skipTest("app tree not present")
        pat = re.compile(r"research_store|treatment_feed|treatment_kept_unverified|TreatmentExportGate|examiner_decision")
        hits = [str(p.relative_to(app)) for p in app.rglob("*") if p.suffix in (".cs", ".py", ".ts", ".js", ".sql")
                and p.is_file() and "bin" not in p.parts and "obj" not in p.parts
                and pat.search(p.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(hits, [], "an application port of the C2 treatment feed must enforce the V3A-04 export gate")


if __name__ == "__main__":
    unittest.main()
