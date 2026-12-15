"""PORT of V3-FABLE/M_manual/knowledge_lib/test_verifier.py at 9eb55bd5: the same 27 cases, run against the ported checker.

Needs the held corpus and the private manual units (read-only), named by environment only (no default location):
  MIMAMSA_HELD_CORPUS     held corpus data folder (text/, sections/)
  MIMAMSA_PRIVATE_UNITS   private manual units folder
Skipped where they are absent. Expected rule wording below is public rule text, as in the research file. The one test
that needs manual wording takes it from the private store at run time; none is written here. With both set,
ResearchOriginalAgrees also runs the research original on the same inputs and requires the same green result.
A green run shows the checker refuses what it should refuse. It is not legal validation of any candidate.
"""
import copy, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

from evstate.ports.verify_candidates import Checker, words
from evstate.ports import fable_source as fs

CORPUS = os.environ.get("MIMAMSA_HELD_CORPUS", "")
UNITS = os.environ.get("MIMAMSA_PRIVATE_UNITS", "")
HAVE = bool(CORPUS and UNITS) and os.path.exists(os.path.join(CORPUS, "text", "rules-army-rules-1954.txt")) and os.path.exists(os.path.join(UNITS, "part1_paras.private.json"))
K = Checker(CORPUS, UNITS) if HAVE else None

R27_1 = "the commanding officer shall make a report in the form specified in Appendix III"
R27_2 = "A copy of every such report made on or after the forty-eighth day of such custody"
R27_3ii = "Any such detention beyond a period of three months shall require the approval of the Central Government."
NOTE_27 = "Arrest whether open or close amounts to military custody."            # an editorial NOTE printed after rule 27
ORDER_27 = "Signed at New Delhi on this Seventeenth day of December 1987."      # the ORDER printed after rule 27
S102 = "It shall be the duty of every commanding officer to take care that"
GOOD = {"id": "T-1", "kind": "DUTY", "topic": "Eight-day delay report", "statement": "The commanding officer makes the report.", "modality": "MUST",
        "modality_basis": "RULE", "verdict": "CONFIRMED_BY_RULE_TEXT_VERSION_UNRESOLVED", "manual": [], "authority": [{"src": "AR", "unit": "r.27(1)", "quote": R27_1}]}


def cand(**kw):
    c = copy.deepcopy(GOOD); c.update(kw); return c


def codes(c):
    return [" ".join(str(x) for x in f) for f in K.check(c)["failures"]]


@unittest.skipUnless(HAVE, "held corpus or private units not present")
class RuleBoundaries(unittest.TestCase):
    def q(self, unit, quote):
        return K.R.contains(unit, quote)

    def test_exact_units(self):
        self.assertEqual(self.q("r.27(1)", R27_1), (True, "OK")); self.assertEqual(self.q("r.27(2)", R27_2), (True, "OK"))
        self.assertEqual(self.q("r.27(3)(ii)", R27_3ii), (True, "OK")); self.assertEqual(self.q("r.27(3)", R27_3ii), (True, "OK"))

    def test_neighbouring_sub_rule_does_not_satisfy(self):
        self.assertFalse(self.q("r.27(1)", R27_2)[0]); self.assertFalse(self.q("r.27(2)", R27_1)[0])
        self.assertFalse(self.q("r.27(3)(i)", R27_3ii)[0]); self.assertFalse(self.q("r.27(2)", R27_3ii)[0])

    def test_neighbouring_rule_does_not_satisfy(self):
        self.assertFalse(self.q("r.26", R27_1)[0]); self.assertFalse(self.q("r.28", R27_1)[0])

    def test_editorial_note_and_printed_order_are_not_rule_text(self):
        for unit in ("r.27", "r.27(1)", "r.27(3)", "r.27(3)(ii)", "r.28"):
            self.assertFalse(self.q(unit, NOTE_27)[0], unit); self.assertFalse(self.q(unit, ORDER_27)[0], unit)

    def test_quote_across_two_sub_rules_is_refused(self):
        self.assertFalse(self.q("r.27(1)", "as the case may be. A copy of every such report")[0])
        self.assertFalse(self.q("r.27(2)", "as the case may be. A copy of every such report")[0])

    def test_whitespace_is_normalised_but_wording_is_exact(self):
        self.assertTrue(self.q("r.27(1)", "the commanding officer   shall make\na report in the form")[0])
        self.assertFalse(self.q("r.27(1)", "the commanding officer must make a report")[0])
        self.assertFalse(self.q("r.27(1)", "The Commanding Officer shall make a report")[0])

    def test_missing_units_fail_closed(self):
        self.assertIn("UNIT_NOT_FOUND", self.q("r.27(4)", R27_1)[1]); self.assertIn("UNIT_NOT_FOUND", self.q("r.999", R27_1)[1])
        self.assertIn("UNIT_NOT_FOUND", self.q("r.84", "anything")[1])          # rule 84 is not located in the held text
        self.assertIn("UNIT_NOT_FOUND", self.q("rule 27", R27_1)[1]); self.assertEqual(self.q("r.27(1)", "   ")[1], "EMPTY_QUOTE")

    def test_omitted_rule_has_no_text_to_quote(self):
        self.assertFalse(self.q("r.25", "Omitted")[0])

    def test_sub_rule_printed_without_brackets_is_still_separated(self):
        self.assertTrue(self.q("r.33(6)", "shall have the right to address an application to the Deputy")[0])
        self.assertFalse(self.q("r.33(5)", "shall have the right to address an application to the Deputy")[0])

    def test_rule_22_has_four_sub_rules_and_its_notes_are_cut_off(self):
        self.assertEqual(K.R.sub_rules("22"), ["1", "2", "3", "4"])
        self.assertNotIn("NOTES", K.R.rules["22"]["body"]); self.assertTrue(K.R.rules["22"]["has_editorial_tail"])

    def test_scan_reports_what_it_could_not_locate(self):
        self.assertIn("84", K.R.not_located); self.assertGreaterEqual(len(K.R.rules), 195)
        self.assertFalse([k for k, r in K.R.rules.items() if r["ambiguous"]])


@unittest.skipUnless(HAVE, "held corpus or private units not present")
class CandidateChecks(unittest.TestCase):
    def test_good_candidate_passes(self):
        self.assertEqual(codes(GOOD), [])

    def test_note_quoted_as_rule_authority_fails(self):
        self.assertTrue(any("QUOTE_NOT_IN_UNIT" in x for x in codes(cand(authority=[{"src": "AR", "unit": "r.27(1)", "quote": NOTE_27}]))))

    def test_rule_level_reference_is_too_broad_when_a_sub_rule_holds_the_quote(self):
        self.assertTrue(any("UNIT_TOO_BROAD" in x for x in codes(cand(authority=[{"src": "AR", "unit": "r.27", "quote": R27_1}]))))

    def test_printed_order_is_its_own_source(self):
        c = cand(modality="DEFINES", modality_basis="ADMINISTRATIVE_ORDER_UNDER_RULE", verdict="SOURCES_DIFFER_ON_INSTRUMENT", authority=[{"src": "ORD", "unit": "r.27", "quote": ORDER_27}])
        self.assertEqual(codes(c), [])
        c["authority"][0]["quote"] = NOTE_27
        self.assertTrue(any("QUOTE_NOT_IN_PRINTED_ORDER" in x for x in codes(c)))
        c["authority"][0] = {"src": "ORD", "unit": "r.22", "quote": ORDER_27}
        self.assertTrue(any("NO_ORDER_PRINTED_WITH_RULE" in x for x in codes(c)))

    def test_must_needs_law_basis(self):
        for basis in ("MANUAL_COMMENTARY", "MANUAL_ADVICE", "CUSTOM_OR_UNAUTHENTICATED_REGULATION", "ADMINISTRATIVE_DIRECTION", "JUDGMENT", "ADMINISTRATIVE_ORDER_UNDER_RULE"):
            for mod in ("MUST", "MUST_NOT"):
                self.assertTrue(any("NOT_ALLOWED_ON" in x for x in codes(cand(modality=mod, modality_basis=basis, manual=["mml:p1:chIII:para10"]))), (basis, mod))

    def test_must_needs_words_of_obligation_in_a_quote(self):
        may = "who may sanction further detention for a specific period"
        self.assertTrue(any("NO_OBLIGATION_WORD" in x for x in codes(cand(authority=[{"src": "AR", "unit": "r.27(3)(i)", "quote": may}]))))
        self.assertEqual(codes(cand(modality="MAY", authority=[{"src": "AR", "unit": "r.27(3)(i)", "quote": may}])), [])

    def test_must_not_needs_words_of_prohibition(self):
        self.assertTrue(any("NO_PROHIBITION_WORD" in x for x in codes(cand(modality="MUST_NOT"))))

    def test_rule_basis_needs_a_rule_quote_not_only_an_act_quote(self):
        self.assertTrue(any("BASIS_EVIDENCE_MISSING" in x for x in codes(cand(authority=[{"src": "AA", "unit": "s.102", "quote": S102}]))))
        self.assertTrue(any("BASIS_EVIDENCE_MISSING" in x for x in codes(cand(authority=[]))))

    def test_one_bad_quote_among_good_ones_fails_the_candidate(self):
        c = cand(authority=[{"src": "AR", "unit": "r.27(1)", "quote": R27_1}, {"src": "AR", "unit": "r.27(1)", "quote": "this is not in the rule"}])
        self.assertFalse(K.check(c)["pass"])

    def test_regulation_basis_is_not_available(self):
        self.assertTrue(any("BASIS_NOT_AVAILABLE" in x for x in codes(cand(modality_basis="BINDING_REGULATION_AUTHENTICATED"))))

    def test_basis_and_verdict_must_agree(self):
        self.assertTrue(any("INCONSISTENT_WITH_BASIS" in x for x in codes(cand(verdict="MANUAL_ONLY"))))
        self.assertTrue(any("INCONSISTENT_WITH_BASIS" in x for x in codes(cand(verdict="REGULATION_NOT_HELD"))))

    def test_vocabulary_and_shape(self):
        self.assertTrue(any(x.startswith("V ") for x in codes(cand(verdict="PROBABLY_RIGHT"))))
        self.assertTrue(any("UNKNOWN_BASIS" in x for x in codes(cand(modality_basis="COMMON_SENSE"))))
        self.assertTrue(any("MISSING_FIELDS" in x for x in codes(cand(topic=""))))
        out = K.run({"candidates": [GOOD, GOOD]})
        self.assertEqual(out["passed"], 1); self.assertTrue(any("DUPLICATE_ID" in f for f in out["failures"]))

    def test_section_quotes(self):
        ok = cand(modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.102", "quote": S102}])
        self.assertEqual(codes(ok), [])
        self.assertTrue(any("QUOTE_NOT_IN_SECTION" in x for x in codes(cand(modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.103", "quote": S102}]))))
        self.assertTrue(any("SECTION_RECORD_MISSING" in x for x in codes(cand(modality_basis="STATUTE", verdict="CONFIRMED_BY_STATUTE", authority=[{"src": "AA", "unit": "s.999", "quote": S102}]))))

    def test_judgment_quote_must_start_at_the_stated_line(self):
        doc = next(f[:-4] for f in sorted(os.listdir(os.path.join(CORPUS, "text"))) if f.startswith("sc-") and f.endswith(".txt"))
        L = open(os.path.join(CORPUS, "text", doc + ".txt"), encoding="utf-8", errors="replace").read().split("\n")
        n = next(i for i, l in enumerate(L) if len(l.split()) >= 9 and i > 40)
        q = " ".join(L[n].split()[:9])
        j = lambda line, quote=q, d=doc: cand(modality="CONSEQUENCE", modality_basis="JUDGMENT", verdict="CONFIRMED_BY_JUDGMENT", authority=[], judicial=[{"doc_id": d, "line": line, "quote": quote}])
        self.assertEqual(codes(j(n + 1)), [])
        self.assertEqual(codes(j(n + 2)), [])                      # one line late is tolerated
        self.assertTrue(any("QUOTE_NOT_AT_LINE" in x for x in codes(j(n + 9))))
        self.assertTrue(any("QUOTE_NOT_AT_LINE" in x for x in codes(j(n + 1, q + " zzz"))))
        self.assertTrue(any("LINE_BEYOND_END" in x for x in codes(j(10 ** 7))))
        self.assertTrue(any("JUDGMENT_NOT_HELD" in x for x in codes(j(5, d="sc-0000-no-such-case"))))
        self.assertTrue(any("BAD_JUDICIAL_REFERENCE" in x for x in codes(j(0))))
        self.assertTrue(any("JUDICIAL_EVIDENCE_MISSING" in x for x in codes(cand(modality="CONSEQUENCE", modality_basis="JUDGMENT", verdict="CONFIRMED_BY_JUDGMENT", authority=[]))))

    def test_manual_anchor_must_resolve(self):
        self.assertTrue(any(x.startswith("M ") for x in codes(cand(manual=["mml:p1:chIII:para999"]))))
        self.assertTrue(any(x.startswith("M ") for x in codes(cand(manual=["mml:ar:r27:n99"]))))
        self.assertEqual(codes(cand(manual=["mml:p1:chIII:para10", "mml:ar:r27:text"])), [])
        self.assertTrue(any("MANUAL_ANCHOR_MISSING" in x for x in codes(cand(modality="INTERPRETS", modality_basis="MANUAL_COMMENTARY", verdict="MANUAL_ONLY", manual=[], authority=[]))))

    def test_manual_wording_in_a_statement_is_caught(self):
        para = next(p for p in K.P1.values() if len(words(p["text"])) > 60)
        w = words(para["text"])
        run = next(" ".join(w[i:i + 12]) for i in range(20, len(w) - 12) if all(tuple(w[j:j + 9]) in K.manual_grams for j in range(i, i + 4)))
        self.assertTrue(any("MANUAL_WORDING" in x for x in codes(cand(statement="As stated, " + run + "."))))
        self.assertEqual([x for x in codes(cand(statement=R27_1 + " to the officer empowered to convene a general or a district court-martial")) if "MANUAL_WORDING" in x], [])


@unittest.skipUnless(HAVE, "held corpus or private units not present")
class ResearchOriginalAgrees(unittest.TestCase):
    """Parity: the research test_verifier.py, run unchanged on the same corpus and units, is also green."""

    def test_research_suite_green(self):
        with tempfile.TemporaryDirectory() as d:
            rels = ["M_manual/knowledge_lib/" + f for f in ("test_verifier.py", "verify_candidates.py", "rule_text.py", "modality_rules.json")]
            if not fs.materialise(rels, Path(d)):
                self.skipTest("research originals not available")
            env = {**os.environ, "MIMAMSA_CORPUS": CORPUS, "MIMAMSA_UNITS": UNITS}
            r = subprocess.run([sys.executable, "-I", str(Path(d) / fs.ROOT / rels[0])], capture_output=True, text=True, env=env, timeout=600)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            self.assertIn("Ran 27 tests", r.stderr)
            self.assertNotIn("skipped", r.stderr)


if __name__ == "__main__":
    unittest.main()
