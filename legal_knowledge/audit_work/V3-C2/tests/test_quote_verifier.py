"""K2: quote verifier. Synthetic held text (written for these tests; it is not the text of any instrument or manual)."""
import io
import json
import os
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evstate import quote_verifier as qv

ACT = "act-example-2000"
RULES = "rules-example-2001"
JUDG = "sc-2001-example-v-example"

S5 = "5. Duty to report.\n(1) Every officer in charge shall report the matter\nwithin seven days to the next superior authority."
S6 = "6. Powers.\nThe authority may extend the period for reasons recorded in writing."
RULES_DOC = ("ARRANGEMENT OF RULES\n1. Short title.\n2. Delay reports.\n[[page 1]]\n"
             "1. Short title. These rules may be called the Example Rules.\n"
             "2. Delay reports. (1) A report shall be sent every\n[[page 2]]\neight days until the trial begins.\n"
             + ("Filler line of the held document.\n" * 40)
             + "3. Other matters. A quite separate rule about other matters.\n")
JUDG_LINES = [f"Line {i} of the judgment." for i in range(1, 41)]
JUDG_LINES[19] = "The detention beyond the period was held to be illegal by this Court."  # line 20
JUDG_DOC = "\n".join(JUDG_LINES)


def store():
    return qv.InMemoryStore(provisions={(ACT, "s.5"): S5, (ACT, "s.6"): S6},
                            documents={ACT: S5 + "\n" + S6, RULES: RULES_DOC, JUDG: JUDG_DOC})


ANCHORS = {RULES: {"r.2": qv.UnsplitAnchor("2. Delay reports. (1)", 1, 300)}}


def V(**kw):
    return qv.QuoteVerifier(store(), ANCHORS, **kw)


def req(quote, kind="STATUTE", doc=ACT, provision="s.5", line=None, rid="t"):
    return qv.QuoteRequest(rid, kind, doc, quote, provision=None if line else provision, line=line)


class Matching(unittest.TestCase):
    def test_exact_with_location(self):
        r = V().verify(req("shall report the matter"))
        self.assertEqual(r.status, "VERIFIED_EXACT")
        self.assertEqual(S5[r.char_start:r.char_end], "shall report the matter")
        self.assertEqual((r.line_start, r.line_end), (2, 2))
        self.assertEqual(r.location_basis, "PROVISION_RECORD")
        self.assertEqual(r.held_text_sha256, qv.sha256(S5))
        self.assertEqual(r.quote_sha256, qv.sha256("shall report the matter"))

    def test_normalised_across_line_break(self):
        q = "report the matter within seven days"
        r = V().verify(req(q))
        self.assertEqual(r.status, "VERIFIED_NORMALISED")
        self.assertEqual(qv.normalise(S5[r.char_start:r.char_end]), q)
        self.assertEqual((r.line_start, r.line_end), (2, 3))

    def test_normalised_across_page_marker(self):
        r = V().verify(req("shall be sent every eight days", kind="RULE", doc=RULES, provision="r.2"))
        self.assertEqual(r.status, "VERIFIED_NORMALISED")
        self.assertTrue(r.location_basis.startswith("UNSPLIT_ANCHOR_WINDOW"))
        self.assertEqual(qv.normalise(RULES_DOC[r.char_start:r.char_end]), "shall be sent every eight days")

    def test_judgment_line_window(self):
        q = "held to be illegal by this Court"
        for stated in (17, 20, 23):
            r = V().verify(req(q, kind="JUDGMENT", doc=JUDG, line=stated))
            self.assertEqual(r.status, "VERIFIED_EXACT", stated)
            self.assertEqual(r.line_start, 20)

    def test_occurrence_count(self):
        r = V().verify(req("Line 3 of the judgment.", kind="JUDGMENT", doc=JUDG, line=3))
        self.assertEqual(r.occurrences_in_location, 1)


class Negative(unittest.TestCase):
    def test_one_character_differs(self):
        r = V().verify(req("shall report the matters"))
        self.assertEqual(r.status, "NOT_FOUND_AT_LOCATION")
        self.assertFalse(r.ok)

    def test_case_and_typography_not_forgiven(self):
        for q in ("Shall report the matter", "shall report the matter—within", "report the matter, within seven days"):
            self.assertFalse(V().verify(req(q)).ok, q)

    def test_wrong_provision_found_elsewhere(self):
        r = V().verify(req("for reasons recorded in writing", provision="s.5"))
        self.assertEqual(r.status, "FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION")
        self.assertEqual(r.found_elsewhere_lines, [5])

    def test_judgment_line_outside_window(self):
        r = V().verify(req("held to be illegal by this Court", kind="JUDGMENT", doc=JUDG, line=24))
        self.assertEqual(r.status, "FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION")
        self.assertEqual(r.found_elsewhere_lines, [20])
        r = V().verify(req("held to be illegal by this Court", kind="JUDGMENT", doc=JUDG, line=16))
        self.assertFalse(r.ok)

    def test_line_out_of_range(self):
        self.assertEqual(V().verify(req("Line 1 of the", kind="JUDGMENT", doc=JUDG, line=999)).status, "LOCATION_UNRESOLVED")

    def test_unsplit_window_is_bounded(self):
        r = V().verify(req("A quite separate rule about other matters", kind="RULE", doc=RULES, provision="r.2"))
        self.assertEqual(r.status, "FOUND_ELSEWHERE_NOT_AT_STATED_LOCATION")

    def test_unsplit_without_anchor_never_searches_whole_document(self):
        r = V().verify(req("These rules may be called the Example Rules", kind="RULE", doc=RULES, provision="r.1"))
        self.assertEqual(r.status, "PROVISION_RECORD_MISSING")
        self.assertIsNone(r.char_start)

    def test_anchor_marker_absent(self):
        v = qv.QuoteVerifier(store(), {RULES: {"r.2": qv.UnsplitAnchor("2. No such heading", 1, 300)}})
        self.assertEqual(v.verify(req("shall be sent every", kind="RULE", doc=RULES, provision="r.2")).status, "LOCATION_UNRESOLVED")

    def test_source_not_held(self):
        self.assertEqual(V().verify(req("any words at all", doc="act-not-held-1999")).status, "SOURCE_NOT_HELD")
        self.assertEqual(V().verify(req("any words at all", kind="REGULATION", doc=None, provision="r.1")).status, "SOURCE_NOT_HELD")

    def test_too_short_and_empty(self):
        self.assertEqual(V().verify(req("shall report")).status, "QUOTE_TOO_SHORT")
        self.assertEqual(V().verify(req("   ")).status, "QUOTE_TOO_SHORT")

    def test_invalid_requests(self):
        self.assertEqual(V().verify(req("shall report the matter", kind="BLOG")).status, "INVALID_REQUEST")
        both = qv.QuoteRequest("t", "STATUTE", ACT, "shall report the matter", provision="s.5", line=2)
        self.assertEqual(V().verify(both).status, "INVALID_REQUEST")


class FailsLoudly(unittest.TestCase):
    def test_raise_lists_every_failure(self):
        rep = V().verify_all([req("shall report the matter", rid="ok"), req("shall report the matters", rid="bad1"),
                              req("not in any held text anywhere", rid="bad2")])
        self.assertFalse(rep.passed)
        with self.assertRaises(qv.QuoteVerificationFailed) as cm:
            rep.raise_if_failed()
        self.assertEqual([f.request_id for f in cm.exception.failures], ["bad1", "bad2"])
        self.assertIn("2 quote(s) failed", str(cm.exception))

    def test_empty_report_is_not_a_pass(self):
        rep = V().verify_all([])
        self.assertFalse(rep.passed)
        with self.assertRaises(qv.QuoteVerificationFailed):
            rep.raise_if_failed()

    def test_all_verified_does_not_raise(self):
        V().verify_all([req("shall report the matter")]).raise_if_failed()

    def test_manual_wording_never_echoed(self):
        secret = "words from a private manual unit"
        v = qv.QuoteVerifier(qv.InMemoryStore(documents={"mml-private": "nothing like it\n" * 5}), {})
        r = v.verify(qv.QuoteRequest("m", "MANUAL", "mml-private", secret, line=2))
        self.assertFalse(r.ok)
        self.assertIsNone(r.quote)
        with self.assertRaises(qv.QuoteVerificationFailed) as cm:
            qv.Report([r]).raise_if_failed()
        self.assertNotIn(secret, str(cm.exception))
        self.assertNotIn(secret, json.dumps(qv.Report([r]).as_dict()))

    def test_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "sections" / ACT).mkdir(parents=True)
            (root / "text").mkdir()
            (root / "sections" / ACT / "s5.json").write_text(json.dumps({"text": S5}), encoding="utf-8")
            (root / "text" / f"{JUDG}.txt").write_text(JUDG_DOC, encoding="utf-8")
            anchors = root / "anchors.json"
            anchors.write_text(json.dumps({"anchors": {}}), encoding="utf-8")
            cands = {"sources": {"A": {"doc_id": ACT, "kind": "STATUTE"}, "J": {"doc_id": JUDG, "kind": "JUDGMENT"}},
                     "candidates": [{"id": "C1", "authority": [{"src": "A", "provision": "s.5", "quote": "shall report the matter"}],
                                     "judicial": [{"src": "J", "line": 20, "quote": "held to be illegal by this Court"}]}]}
            cf = root / "c.json"
            cf.write_text(json.dumps(cands), encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(qv.main(["--corpus", str(root), "--candidates", str(cf), "--anchors", str(anchors)]), 0)
            cands["candidates"][0]["judicial"][0]["line"] = 30
            cf.write_text(json.dumps(cands), encoding="utf-8")
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                self.assertEqual(qv.main(["--corpus", str(root), "--candidates", str(cf), "--anchors", str(anchors)]), 2)
            self.assertIn("C1/J0", err.getvalue())


class NormalisationMap(unittest.TestCase):
    def test_map_points_back_to_raw(self):
        rnd = random.Random(7)
        alphabet = "ab c\n\t[[page 3]]x  "
        for _ in range(300):
            raw = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 60)))
            norm, idx = qv.normalise_with_map(raw)
            self.assertEqual(norm, qv.normalise(raw), repr(raw))
            self.assertEqual(len(norm), len(idx))
            for c, i in zip(norm, idx):
                if c != " ":
                    self.assertEqual(raw[i], c)


@unittest.skipUnless(os.environ.get("MIMAMSA_HELD_CORPUS"), "set MIMAMSA_HELD_CORPUS to the held corpus data folder to run")
class ReproducePilotVerification(unittest.TestCase):
    """K2 acceptance against real held text: reproduces V3-FABLE VERIFICATION.json (Q, J, D and held-text hashes)."""

    def test_reproduces(self):
        from evstate.reproduce_pilot import reproduce
        r = reproduce(Path(os.environ["MIMAMSA_HELD_CORPUS"]))
        self.assertEqual(r["differences_from_research_verification"], [])
        self.assertEqual(r["failures"], [])
        self.assertEqual(r["loaded_into_queue"], 55)
        self.assertTrue(r["reproduced"])


if __name__ == "__main__":
    unittest.main()
