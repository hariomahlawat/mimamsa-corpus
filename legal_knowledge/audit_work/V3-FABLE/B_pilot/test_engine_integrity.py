"""Boundary and negative tests for the pilot engine (added 7 December 2026). Run: python -I test_engine_integrity.py

They exercise the two findings of the owner's review: the conclusion branch that used to default to PRESERVED, and the
integrity of historical replay. Each negative test builds a damaged copy of the evidence folder in a temporary
directory and expects the engine to refuse. Passing these tests is not legal validation of any answer.
"""
import copy, json, shutil, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine
from engine import Knowledge, ReplayIntegrityError

SRC = engine.HERE / "evidence"


def damaged(edit_log=None, edit_knowledge=None, keep_seal=True):
    d = Path(tempfile.mkdtemp())
    for f in SRC.iterdir():
        shutil.copy(f, d / f.name)
    if not keep_seal:
        (d / "knowledge_log.chain.json").unlink()
    if edit_log:
        log = [json.loads(l) for l in (d / "knowledge_log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        log = edit_log(log) or log
        (d / "knowledge_log.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in log), encoding="utf-8")
    if edit_knowledge:
        k = json.loads((d / "knowledge.json").read_bytes())
        edit_knowledge(k)
        (d / "knowledge.json").write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    return d


class NoDefaultConclusion(unittest.TestCase):
    def only(self, polarity):
        """A knowledge base in which every Court proposition on one sub-issue has the given polarity."""
        def ed(k):
            for p in k["propositions"]:
                if p["sub_issue"] == "ART226_ENTERTAIN" and p["kind"] in ("COURT", "COURT_ORDER"):
                    p["polarity"] = polarity
            k["treatments"] = []
        def el(log):
            for e in log:
                e.pop("treatments", None)
                for pid, o in list(e.get("overrides", {}).items()):
                    o.pop("polarity", None)
            return [e for e in log if not (e["op"] == "CORRECT" and "polarity" in e["set"])][:0] or renumber([e for e in log if not (e["op"] == "CORRECT" and "polarity" in e["set"])])
        return Knowledge(damaged(el, ed, keep_seal=False))

    def test_only_qualifying_statements_is_not_preserved(self):
        a = self.only("QUALIFIES").answer("ART226_ENTERTAIN", "2024-06-01")
        self.assertEqual(a["conclusion"], "NO_DIRECT_DECISION")
        self.assertIn("R9B_NO_DIRECT_DECISION", [t["rule"] for t in a["trace"]])
        self.assertTrue(a["operative_authority"]); self.assertTrue(a["gaps"])

    def test_only_neutral_statements_is_not_preserved(self):
        self.assertEqual(self.only("NEUTRAL").answer("ART226_ENTERTAIN", "2024-06-01")["conclusion"], "NO_DIRECT_DECISION")

    def test_only_preserving_statements_is_preserved(self):
        self.assertEqual(self.only("PRESERVES").answer("ART226_ENTERTAIN", "2024-06-01")["conclusion"], "PRESERVED")

    def test_only_restricting_statements_is_restricted(self):
        self.assertEqual(self.only("RESTRICTS").answer("ART226_ENTERTAIN", "2024-06-01")["conclusion"], "RESTRICTED")

    def test_unknown_polarity_is_an_integrity_finding_and_never_authority(self):
        k = self.only("PERMITS_PROBABLY")
        a = k.answer("ART226_ENTERTAIN", "2024-06-01")
        self.assertIn("UNKNOWN_POLARITY", [f["code"] for f in k.integrity(k.state(None))])
        self.assertNotIn(a["conclusion"], ("PRESERVED", "RESTRICTED", "CONTESTED"))
        self.assertFalse([p for p in a["operative_authority"] if p["kind"] in ("COURT", "COURT_ORDER")])

    def test_every_conclusion_code_the_real_data_produces_is_a_known_code(self):
        K = Knowledge()
        known = {"NOT_APPLICABLE", "STATUTE_ONLY", "RESTRICTED", "PRESERVED", "CONTESTED", "UNSETTLED", "ABSTAIN", "NO_DIRECT_DECISION"}
        for sub in ("ART226_ENTERTAIN", "ART226_SCOPE", "ART226_POWER", "ART227", "REOPEN_FINAL_ORDERS"):
            for d in ("2005-01-01", "2012-01-01", "2016-06-01", "2021-06-01", "2024-06-01", "2030-01-01"):
                self.assertIn(K.answer(sub, d)["conclusion"], known)


def renumber(log):
    for i, e in enumerate(log, 1):
        e["seq"] = i
    return log


class ReplayIntegrity(unittest.TestCase):
    def refuses(self, needle, **kw):
        with self.assertRaises(ReplayIntegrityError) as cm:
            Knowledge(damaged(**kw))
        self.assertIn(needle, str(cm.exception))

    def test_untouched_copy_loads(self):
        Knowledge(damaged())

    def test_edited_entry_breaks_the_seal(self):
        def ed(log): log[1]["note"] = "edited afterwards"
        self.refuses("does not match its seal", edit_log=ed)

    def test_removed_last_entry_breaks_the_seal(self):
        self.refuses("seal", edit_log=lambda log: log[:-1])

    def test_knowledge_file_edited_behind_the_log(self):
        def ed(k): k["propositions"][3]["statement"] += " (quietly reworded)"
        self.refuses("seal", edit_knowledge=ed)

    def test_gap_in_sequence(self):
        def ed(log): del log[2]
        self.refuses("numbered consecutively", edit_log=ed, keep_seal=False)

    def test_time_going_backwards(self):
        def ed(log): log[4]["recorded_at"] = "2026-11-01T00:00:00Z"
        self.refuses("goes backwards", edit_log=ed, keep_seal=False)

    def test_unparseable_time(self):
        def ed(log): log[0]["recorded_at"] = "1 December 2026"
        self.refuses("is not YYYY-MM-DD", edit_log=ed, keep_seal=False)

    def test_unknown_operation(self):
        def ed(log): log[5]["op"] = "DELETE"
        self.refuses("unknown op", edit_log=ed, keep_seal=False)

    def test_correction_before_ingest(self):
        def ed(log):
            c = next(e for e in log if e["op"] == "CORRECT")
            log.remove(c); log.insert(0, c); renumber(log)
            for e in log: e["recorded_at"] = "2026-12-01T00:00:00Z"
        self.refuses("before it was ingested", edit_log=ed, keep_seal=False)

    def test_correction_that_cannot_be_undone(self):
        def ed(log):
            log.append({"seq": len(log) + 1, "recorded_at": "2026-12-31T00:00:00Z", "op": "CORRECT", "prop": "P-PD-1", "set": {"statement": "changed"}, "reason": "x"})
        self.refuses("not reversible", edit_log=ed, keep_seal=False)

    def test_correction_after_withdrawal(self):
        def ed(log):
            log.append({"seq": len(log) + 1, "recorded_at": "2026-12-31T00:00:00Z", "op": "CORRECT", "prop": "P-BR-SLIP", "set": {"kind": "COURT"}, "prior": {"kind": "COURT"}, "reason": "x"})
        self.refuses("already withdrawn", edit_log=ed, keep_seal=False)

    def test_double_ingest(self):
        def ed(log): log[3]["props"].append("P-SKS-1")
        self.refuses("ingested twice", edit_log=ed, keep_seal=False)

    def test_unknown_proposition(self):
        def ed(log): log[0]["props"].append("P-NOT-THERE")
        self.refuses("unknown proposition", edit_log=ed, keep_seal=False)

    def test_proposition_never_ingested(self):
        def ed(k):
            p = copy.deepcopy(k["propositions"][0]); p["prop_id"] = "P-SLIPPED-IN"; k["propositions"].append(p)
        self.refuses("never ingested", edit_knowledge=ed, keep_seal=False)


class SystemTimeBoundaries(unittest.TestCase):
    K = Knowledge()

    def test_known_as_of_is_inclusive_of_the_entry_at_that_instant(self):
        self.assertEqual(self.K.state("2026-12-02T00:00:00Z")["log_seqs"], [1, 2])
        self.assertEqual(self.K.state("2026-12-01T23:59:59Z")["log_seqs"], [1])

    def test_date_only_means_end_of_that_day(self):
        self.assertEqual(self.K.state("2026-12-02")["log_seqs"], [1, 2])

    def test_before_the_first_entry_nothing_is_known_and_the_answer_says_so(self):
        a = self.K.answer("ART226_ENTERTAIN", "2024-06-01", "2026-11-30T00:00:00Z")
        self.assertEqual(a["conclusion"], "ABSTAIN"); self.assertIn("R0B_NOTHING_KNOWN_YET", [t["rule"] for t in a["trace"]])

    def test_malformed_times_are_refused_not_string_compared(self):
        for bad in ("2026-12-1", "20261201", "2026-12-01T12:00", "yesterday", "", "2026-13-01"):
            with self.assertRaises(ValueError):
                self.K.state(bad)
        for bad in ("2024-6-1", "2024-06-01T00:00:00Z", "June 2024", None):
            with self.assertRaises(ValueError):
                self.K.answer("ART226_ENTERTAIN", bad)

    def test_earlier_state_shows_the_wording_as_first_ingested(self):
        then = self.K.state("2026-12-04T12:00:00Z")["props"]["P-PD-3"]
        now = self.K.state(None)["props"]["P-PD-3"]
        self.assertNotEqual(then["statement"], now["statement"]); self.assertNotIn("PD-C30c", then["support"]); self.assertIn("PD-C30c", now["support"])

    def test_backfilled_edit_is_replayed(self):
        then = self.K.state("2026-12-06T12:00:00Z")["props"]["P-SKS-1"]
        self.assertNotIn("SKS-C37b", then["support"]); self.assertIn("SKS-C37b", self.K.state(None)["props"]["P-SKS-1"]["support"])

    def test_answer_records_the_log_head(self):
        a = self.K.answer("ART226_ENTERTAIN", "2024-06-01")
        self.assertEqual(a["trace"][0]["log_head_sha256"], self.K.log_head()[:16]); self.assertTrue(a["trace"][0]["sealed"])

    def test_legal_time_boundary_on_the_day_of_decision(self):
        d = self.K.sources["SRC-PD"]["decided"]
        day_before = (__import__("datetime").date.fromisoformat(d) - __import__("datetime").timedelta(days=1)).isoformat()
        self.assertIn("P-PD-1", [p["prop_id"] for p in self.K.answer("ART226_ENTERTAIN", d)["operative_authority"]])
        self.assertNotIn("P-PD-1", [p["prop_id"] for p in self.K.answer("ART226_ENTERTAIN", day_before)["operative_authority"]])


if __name__ == "__main__":
    unittest.main()
