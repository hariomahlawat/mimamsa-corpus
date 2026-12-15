"""Q13, Q15, Q16: the research-layer store over the real research manifests and treatment families (read from the
pinned research commit, never copied into Git)."""
import json
import sqlite3
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from evstate import research_store as rs
from evstate.ports import fable_source as fs

HAVE_GIT = fs.read_bytes(fs.manifest_path("pilot_arrest_custody")) is not None
CLOCK = lambda: "2026-12-07T00:00:00Z"  # noqa: E731


def loaded():
    s = rs.ResearchStore(clock=CLOCK)
    r = rs.load_research_run(s, fs.read_bytes, fs.MANIFESTS, fs.FAMILIES)
    assert not r["missing"], r["missing"]
    return s


def manifest(stage="pilot_arrest_custody"):
    return json.loads(fs.read_bytes(fs.manifest_path(stage)))


@unittest.skipUnless(HAVE_GIT, "research commit not available")
class Q13CandidateStore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = loaded()
        cls.all = [c for st in fs.MANIFESTS for c in manifest(st)["candidates"]]

    def test_counts_match_the_research_run(self):
        self.assertEqual(sum(self.s.counts_by_state().values()), 1902)
        self.assertEqual(self.s.counts_by_state(), {"AI_REVIEWED_CORRECTED": 400, "AI_REVIEWED_NO_OPEN_FINDING": 1139,
                                                    "HUMAN_REVIEW_QUEUE": 145, "RETIRED_DUPLICATE": 218})
        active = sum(v for k, v in self.s.counts_by_state().items() if not k.startswith("RETIRED"))
        self.assertEqual(active, 1684)

    def test_keyed_by_id_with_state_revision_survivor(self):
        for c in self.all:
            row = self.s.candidate(c["id"])
            self.assertEqual(row["state"], c["state"] or "EXTRACTED_NOT_CONSOLIDATED")
            self.assertEqual(row["survivor_id"], c["duplicate_of"] if c["state"] == "RETIRED_DUPLICATE" else c["id"])
            self.assertIsInstance(row["revision"], int)
            self.assertEqual(row["legal_validation"], "NONE")

    def test_retired_and_queued_never_feed_an_output(self):
        feed = self.s.research_edition_feed()
        never = {c["id"] for c in self.all if (c["state"] or "EXTRACTED_NOT_CONSOLIDATED") in rs.NEVER_FEED_STATES}
        self.assertEqual(len(never), 145 + 218)
        self.assertFalse(never & {f["candidate_id"] for f in feed})
        self.assertTrue(all(f["state"] in rs.FEED_STATES for f in feed))
        self.assertTrue(all(f["label"].startswith("Research candidate, not legally validated") for f in feed))

    def test_private_statements_never_enter(self):
        private = [c for c in self.all if c["disclosure"] == "PRIVATE_MANUAL_DERIVED"]
        self.assertTrue(private)
        for c in private:
            self.assertIsNone(self.s.candidate(c["id"])["statement"])
        feed_ids = {f["candidate_id"] for f in self.s.research_edition_feed()}
        self.assertFalse(feed_ids & {c["id"] for c in private})
        self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM candidate WHERE disclosure='PRIVATE_MANUAL_DERIVED' AND statement IS NOT NULL").fetchone()[0], 0)

    def test_feed_is_exactly_the_reviewed_public_candidates(self):
        expect = {c["id"] for c in self.all if c["state"] in rs.FEED_STATES and c["disclosure"] == "PUBLIC_LAW_STATEMENT"}
        self.assertEqual({f["candidate_id"] for f in self.s.research_edition_feed()}, expect)

    def test_operational_feed_is_closed(self):
        with self.assertRaises(rs.LegalGateClosed):
            self.s.operational_feed()


@unittest.skipUnless(HAVE_GIT, "research commit not available")
class Q13Refusals(unittest.TestCase):
    def test_manifest_failing_acceptance_check_writes_nothing(self):
        s = rs.ResearchStore(clock=CLOCK)
        D = manifest()
        D["candidates"][0]["legal_validation"] = "APPROVED"
        with self.assertRaises(rs.StoreRefused):
            s.load_manifest(json.dumps(D).encode(), "x/candidates.json")
        self.assertEqual(s.db.execute("SELECT COUNT(*) FROM candidate").fetchone()[0], 0)

    def test_private_statement_refused_by_loader_and_by_the_database(self):
        s = rs.ResearchStore(clock=CLOCK)
        D = manifest()
        p = next(c for c in D["candidates"] if c["disclosure"] == "PRIVATE_MANUAL_DERIVED")
        p["statement"] = "words that must not enter"
        with self.assertRaises(rs.StoreRefused):
            s.load_manifest(json.dumps(D).encode(), "x/candidates.json")
        with self.assertRaises(rs.StoreRefused):
            s.load_manifest(fs.read_bytes(fs.manifest_path("pilot_arrest_custody")), "x/candidates.private.json")
        s.load_manifest(fs.read_bytes(fs.manifest_path("pilot_arrest_custody")), "x/candidates.json")
        with self.assertRaises(sqlite3.IntegrityError):
            s.db.execute("INSERT INTO candidate VALUES ('ZZ-01', 99, 's', 1, 'AI_REVIEWED_CORRECTED', 'ZZ-01', NULL, NULL, NULL, NULL, "
                         "'PRIVATE_MANUAL_DERIVED', 'leak', '0000000000000000', NULL, 'NONE', '{}')")
        with self.assertRaises(sqlite3.IntegrityError):
            s.db.execute("INSERT INTO candidate VALUES ('ZZ-02', 99, 's', 1, 'AI_REVIEWED_CORRECTED', 'ZZ-02', NULL, NULL, NULL, NULL, "
                         "'PUBLIC_LAW_STATEMENT', 'x', '0000000000000000', NULL, 'VALIDATED', '{}')")

    def test_append_only(self):
        s = rs.ResearchStore(clock=CLOCK)
        s.load_manifest(fs.read_bytes(fs.manifest_path("pilot_arrest_custody")), "x/candidates.json")
        for sql in ("UPDATE candidate SET state = 'AI_REVIEWED_CORRECTED' WHERE state = 'HUMAN_REVIEW_QUEUE'",
                    "DELETE FROM candidate", "UPDATE manifest_load SET revision = 9", "DELETE FROM store_meta"):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                s.db.execute(sql)

    def test_reload_same_bytes_is_a_no_op_and_changed_bytes_need_a_new_revision(self):
        s = rs.ResearchStore(clock=CLOCK)
        raw = fs.read_bytes(fs.manifest_path("pilot_arrest_custody"))
        s.load_manifest(raw, "x/candidates.json")
        self.assertTrue(s.load_manifest(raw, "x/candidates.json")["already_loaded"])
        D = json.loads(raw)
        D["note"] = D["note"] + " (edited)"
        with self.assertRaises(rs.StoreRefused):
            s.load_manifest(json.dumps(D).encode(), "x/candidates.json")
        D["revision"] += 1
        q = next(c for c in D["candidates"] if c["state"] == "HUMAN_REVIEW_QUEUE")
        q["state"] = "AI_REVIEWED_CORRECTED"
        q["queue_reason"] = None
        D["counts_by_state"] = dict(Counter(c["state"] for c in D["candidates"]))
        s.load_manifest(json.dumps(D).encode(), "x/candidates.json")
        self.assertEqual(s.candidate(q["id"])["revision"], D["revision"])
        self.assertEqual(s.db.execute("SELECT COUNT(*) FROM candidate WHERE candidate_id = ?", (q["id"],)).fetchone()[0], 2)

    def test_store_refuses_application_and_ledger_locations(self):
        with tempfile.TemporaryDirectory() as d:
            for part in ("AUTH-LEDGER", "app"):
                (Path(d) / part).mkdir()
                with self.assertRaises(rs.StoreRefused):
                    rs.ResearchStore(Path(d) / part / "store.sqlite")
            with self.assertRaises(rs.StoreRefused):
                rs.ResearchStore(Path(d) / "mimamsa_b1.sqlite")


@unittest.skipUnless(HAVE_GIT, "research commit not available")
class Q15TreatmentTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = loaded()

    def test_counts_match_the_research_run(self):
        audit = self.s.treatment_audit()
        self.assertEqual(Counter(a["status"] for a in audit), Counter({"KEPT": 54, "WITHDRAWN_AFTER_EXAMINATION": 18}))
        self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM proposition").fetchone()[0], 147)

    def test_withdrawn_kept_for_audit_never_shown(self):
        withdrawn = {a["edge_id"] for a in self.s.treatment_audit() if a["status"] != "KEPT"}
        self.assertEqual(len(withdrawn), 18)
        self.assertFalse(withdrawn & {a["edge_id"] for a in self.s.treatment_export_assessment()})
        with self.assertRaises(rs.TreatmentExportHeld):  # V3A-04: held from commissioning
            self.s.treatment_feed()

    def test_overruled_or_disapproved_never_shown_and_gate_closed(self):
        gated = {a["edge_id"] for a in self.s.treatment_audit() if a["status"] == "KEPT" and a["type"] in rs.GATED_TREATMENT_TYPES}
        self.assertTrue(gated)
        for a in self.s.treatment_export_assessment():
            self.assertFalse(a["exportable"])
            if a["edge_id"] in gated:
                self.assertIn("NEGATIVE_TREATMENT_NEEDS_LEGAL_APPROVAL", a["reasons"])
            self.assertNotRegex(a["label"].lower(), r"overrul|disapprov")
            self.assertIn("not legally validated", a["label"])
        for e in gated:
            self.assertIsNone(self.s.legal_approval_for(e))
        with self.assertRaises(sqlite3.DatabaseError):
            self.s.db.execute("UPDATE treatment_edge SET legal_approval_id = 'LR-1'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.db.execute("INSERT INTO treatment_edge VALUES ('X-T1','F03','KEPT','OVERRULES',NULL,NULL,NULL,'c','d',1,'q','SUPPORTED',NULL,NULL,0,'LR-1','{}')")

    def test_edge_fields(self):
        row = self.s.db.execute("SELECT type, doc_id, line, examiner_decision, needs_legal_review FROM treatment_edge WHERE edge_id = 'F05-T01'").fetchone()
        self.assertEqual(row, ("FOLLOWS", "sc-2010-j-s-sekhon-2010insc492", 650, "SUPPORTED", 0))


@unittest.skipUnless(HAVE_GIT, "research commit not available")
class Q16ReviewQueue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = loaded()
        cls.items = cls.s.review_worklist()

    def test_worklist_holds_every_queued_candidate_and_flagged_edge(self):
        self.assertEqual(sum(1 for i in self.items if i["subject"] == "candidate"), 145)
        flagged = {a["edge_id"] for a in self.s.treatment_audit() if a["status"] == "KEPT" and
                   (a["needs_legal_review"] or a["type_as_extracted"] or a["type"] in rs.GATED_TREATMENT_TYPES)}
        self.assertEqual({i["id"] for i in self.items if i["subject"] == "treatment_edge"}, flagged)

    def test_both_views_shown_where_they_disagree(self):
        D = {c["id"]: c for st in fs.MANIFESTS for c in manifest(st)["candidates"]}
        for i in self.items:
            if i["subject"] != "candidate":
                continue
            c = D[i["id"]]
            dis = {k for k, v in (c.get("extractor_disagreement") or {}).items() if v[0] != v[1]}
            self.assertEqual({v["aspect"] for v in i["views_disagree"] if v["aspect"] != "examiner finding"}, dis, i["id"])
            self.assertEqual(sum(v["aspect"] == "examiner finding" for v in i["views_disagree"]), len(c.get("ai_review_flags") or []))
            for v in i["views_disagree"]:
                self.assertIn("view_1", v)
                self.assertIn("view_2", v)
        retyped = [i for i in self.items if i["subject"] == "treatment_edge" and "RETYPED_BY_EXAMINER" in i["reason"]]
        self.assertTrue(retyped)
        for i in retyped:
            v = next(v for v in i["views_disagree"] if v["aspect"] == "treatment type")
            self.assertNotEqual(v["view_1"]["says"], v["view_2"]["says"])

    def test_decisions_fail_closed(self):
        for des in (None, "", "LR-1", "ADMIN"):
            with self.assertRaises(rs.LegalReviewerNotAppointed):
                self.s.record_decision(self.items[0]["item_id"], "ACCEPT", des)
        self.assertEqual(rs.LEGAL_REVIEWER_DESIGNATIONS, ())
        with self.assertRaises(sqlite3.DatabaseError):
            self.s.db.execute("INSERT INTO review_decision (item_id, designation_id, decision, recorded_at) VALUES ('x','LR-1','ACCEPT','t')")
        self.assertEqual(self.s.db.execute("SELECT COUNT(*) FROM review_decision").fetchone()[0], 0)

    def test_no_public_operation_can_open_a_gate(self):
        import re
        names = [n for n in dir(rs.ResearchStore) if not n.startswith("_")]
        bad = [n for n in names if re.search(r"approve|accept|promot|publish|validat|appoint|designat|open_gate|ledger", n, re.I)]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
