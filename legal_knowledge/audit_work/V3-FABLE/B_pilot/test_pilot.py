"""Acceptance tests for the pilot engine. Run: python -I -m unittest test_pilot -v"""
import copy, json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Knowledge

K = Knowledge()
T1 = "2026-12-01T12:00:00Z"   # only Shri Kant Sharma ingested; headnote mis-attributed
T2 = "2026-12-02T12:00:00Z"   # Balkrishna Ram ingested; slip proposition accepted


class LegalTime(unittest.TestCase):
    def test_before_act(self):
        self.assertEqual(K.answer("ART226_ENTERTAIN", "2005-01-01")["conclusion"], "NOT_APPLICABLE")

    def test_statute_only_before_any_decision(self):
        self.assertEqual(K.answer("ART226_ENTERTAIN", "2012-01-01")["conclusion"], "STATUTE_ONLY")

    def test_2016_restricted_with_later_treatment_disclosed(self):
        a = K.answer("ART226_ENTERTAIN", "2016-06-01")
        self.assertEqual(a["conclusion"], "RESTRICTED")
        self.assertIn("LATER_TREATMENT_KNOWN", [f["flag"] for f in a["flags"]])

    def test_2021_contested_not_silently_resolved(self):
        a = K.answer("ART226_ENTERTAIN", "2021-06-01")
        self.assertEqual(a["conclusion"], "CONTESTED")
        self.assertIn("DOUBTED_BY_COORDINATE_BENCH", [f["flag"] for f in a["flags"]])

    def test_2024_preserved_and_earlier_decision_shown_as_displaced(self):
        a = K.answer("ART226_ENTERTAIN", "2024-06-01")
        self.assertEqual(a["conclusion"], "PRESERVED")
        self.assertIn("P-SKS-1", [p["prop_id"] for p in a["displaced"]])

    def test_equal_bench_cannot_displace(self):
        a = K.answer("ART226_ENTERTAIN", "2021-06-01")
        self.assertIn("P-SKS-1", [p["prop_id"] for p in a["operative_authority"]])


class Attribution(unittest.TestCase):
    def test_submissions_and_headnotes_never_authority(self):
        for sub in ("ART226_ENTERTAIN", "ART226_SCOPE", "ART226_POWER", "ART227"):
            a = K.answer(sub, "2024-06-01")
            for p in a["operative_authority"]:
                self.assertIn(p["kind"], ("COURT", "COURT_ORDER", "STATUTE"))
                for e in p["evidence"]:
                    self.assertNotIn(e["role"], ("PARTY_SUBMISSION", "EDITORIAL_HEADNOTE", "QUOTED_AUTHORITY"))

    def test_reluctance_sentence_is_a_submission(self):
        a = K.answer("ART226_SCOPE", "2024-06-01")
        self.assertIn("P-PD-SUB-RELUCTANT", [p["prop_id"] for p in a["not_authority"]])

    def test_rejected_union_submission_not_authority(self):
        a = K.answer("ART226_SCOPE", "2024-06-01")
        self.assertIn("P-PD-SUB-U", [p["prop_id"] for p in a["not_authority"]])

    def test_validator_catches_headnote_recorded_as_court(self):
        st = K.state(T1)
        self.assertIn(("ROLE_KIND_MISMATCH", "P-SKS-HN"), [(f["code"], f["prop"]) for f in K.integrity(st)])
        self.assertEqual(K.answer("ART226_POWER", "2016-06-01", T1)["conclusion"], "PRESERVED")

    def test_without_validator_the_headnote_manufactures_a_conflict(self):
        self.assertEqual(K.answer("ART226_POWER", "2016-06-01", T1, enforce_roles=False)["conclusion"], "CONTESTED")

    def test_latest_state_has_no_integrity_findings(self):
        self.assertEqual(K.integrity(K.state(None)), [])


class Abstention(unittest.TestCase):
    def test_article_227_unsettled_not_decided_either_way(self):
        a = K.answer("ART227", "2024-06-01")
        self.assertEqual(a["conclusion"], "UNSETTLED")
        self.assertIn("P-SNM-227", [p["prop_id"] for p in a["operative_authority"]])
        self.assertIn("P-LCK-91", [p["prop_id"] for p in a["second_hand_or_open"]])
        self.assertIn("P-SKS-227", [p["prop_id"] for p in a["second_hand_or_open"]])
        self.assertIn("P-RM-215", [p["prop_id"] for p in a["second_hand_or_open"]])

    def test_article_227_answer_before_the_real_correction_is_preserved(self):
        self.assertEqual(K.answer("ART227", "2024-06-01", "2026-12-06T12:00:00Z")["conclusion"], "ABSTAIN")

    def test_article_227_in_2016_was_restricted(self):
        self.assertEqual(K.answer("ART227", "2016-06-01")["conclusion"], "RESTRICTED")

    def test_no_evidence_point(self):
        a = K.answer("REOPEN_FINAL_ORDERS", "2024-06-01")
        self.assertEqual(a["conclusion"], "ABSTAIN")
        self.assertIn("G-4", [g["gap_id"] for g in a["gaps"]])


class SystemTime(unittest.TestCase):
    def test_stale_knowledge_gives_old_answer_and_says_so(self):
        a = K.answer("ART226_ENTERTAIN", "2024-06-01", T1)
        self.assertEqual(a["conclusion"], "RESTRICTED")
        self.assertIn("BEYOND_KNOWLEDGE_FRONTIER", [f["flag"] for f in a["flags"]])

    def test_withdrawn_proposition_was_live_then_and_is_kept_in_history_now(self):
        then = K.answer("ART226_POWER", "2021-06-01", T2)
        self.assertIn("P-BR-SLIP", [p["prop_id"] for p in then["operative_authority"]])
        now = K.answer("ART226_POWER", "2021-06-01")
        self.assertNotIn("P-BR-SLIP", [p["prop_id"] for p in now["operative_authority"]])
        self.assertIn("P-BR-SLIP", now["withdrawn_history"])

    def test_historical_answer_is_reproducible(self):
        a, b = K.answer("ART226_ENTERTAIN", "2024-06-01", T1), Knowledge().answer("ART226_ENTERTAIN", "2024-06-01", T1)
        self.assertEqual(a["answer_sha256"], b["answer_sha256"])


class Evidence(unittest.TestCase):
    def test_every_span_hash_holds(self):
        import hashlib
        for s in K.spans.values():
            self.assertEqual(hashlib.sha256(s["quote"].encode("utf-8")).hexdigest(), s["quote_sha256"])

    def test_tampered_quote_is_detected(self):
        k2 = Knowledge()
        k2.spans = copy.deepcopy(k2.spans)
        k2.spans["PD-C32a"]["quote"] = k2.spans["PD-C32a"]["quote"].replace("does not lay down", "lays down")
        self.assertIn("SPAN_HASH_MISMATCH", [f["code"] for f in k2.integrity(k2.state(None))])
        self.assertNotIn("P-PD-1", [p["prop_id"] for p in k2.answer("ART226_ENTERTAIN", "2024-06-01")["operative_authority"]])

    def test_every_proposition_has_a_locator(self):
        for p in K.props_final.values():
            self.assertTrue(p["support"])
            for s in p["support"]:
                self.assertIn(s, K.spans)


if __name__ == "__main__":
    unittest.main()
