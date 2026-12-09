"""V3A-11 work-identity matcher: Codex's adverse cases (EVIDENCE.md, synthetic nomenclature probe) and refusals.

All names and numbers are synthetic. `old` is the pinned validator (validate_against_generation.py), kept unchanged,
so each adverse case shows the pre-fix miss next to the fixed behaviour.

    python -I -m unittest test_work_identity -v      (from this folder)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_against_generation as old  # noqa: E402
import work_identity as wi  # noqa: E402

REC = {"case_numbers": "rule", "parties": "rule", "petitioner": "rule", "respondent": "rule", "dates": "crawler",
       "court": "crawler"}


def rec(i, cn=None, date=None, pet=None, res=None, court=None):
    return wi.Item(i, court=court, case_numbers=cn or [], dates=[date] if date else [], petitioner=pet,
                   respondent=res, provenance=REC)


def q(cn=None, dates=None, pet=None, res=None, court=None, basis="own_text"):
    return wi.Item("Q", court=court, case_numbers=cn or [], dates=dates or [], petitioner=pet, respondent=res,
                   provenance={k: basis for k in REC})


class CodexAdverseCases(unittest.TestCase):
    def test_spelled_out_type_old_miss_new_link(self):
        a, b = old.case_keys("O.A. 7/2024"), old.case_keys("Original Application 7/2024")
        self.assertNotEqual({t for t, _, _ in a}, {t for t, _, _ in b})      # pre-fix: OA vs APPLICATION, discarded
        self.assertEqual({(t, n, y) for t, _, n, y in wi.case_keys("O.A. 7/2024")},
                         {(t, n, y) for t, _, n, y in wi.case_keys("Original Application No. 7 of 2024")})
        idx = wi.Index([rec("R1", ["O.A./7/2024"], "2024-03-05", court="Armed Forces Tribunal")])
        m = wi.match(q(["Original Application No. 7 of 2024"], ["05.03.2024"], court="AFT"), idx)
        self.assertEqual((m["decision"], m["target"]), ("LINK", "R1"))

    def test_devanagari_digits(self):
        self.assertEqual(old.case_keys("ओ.ए. ७/२०२४"), set())                  # pre-fix: no key at all
        self.assertEqual({(n, y) for _, _, n, y in wi.case_keys("O.A. ७/२०२४")}, {(7, 2024)})
        self.assertEqual(wi.norm_date("०५.०३.२०२४"), "2024-03-05")

    def test_two_letter_surname(self):
        self.assertEqual(old.tokens("Ram Om"), set())                         # pre-fix: whole party dropped
        idx = wi.Index([rec("R1", date="2020-01-02", pet="Ram Om"), rec("R2", date="2020-01-02", pet="Ram Prakash")])
        m = wi.match(q(dates=["2020-01-02"], pet="Ram Om"), idx)
        self.assertEqual((m["decision"], m["target"]), ("LINK", "R1"))

    def test_accented_initial_is_not_a_boundary(self):
        self.assertNotIn("jyotsna", old.tokens("Jyötsna Devi"))               # pre-fix: split at the accent
        self.assertIn("jyotsna", wi.party_tokens("Jyötsna Devi"))
        idx = wi.Index([rec("R1", date="2021-06-07", pet="Jyotsna Devi")])
        self.assertEqual(wi.match(q(dates=["07/06/2021"], pet="Jyötsna Devi"), idx)["target"], "R1")

    def test_party_order(self):
        idx = wi.Index([rec("R1", date="2019-09-09", pet="Kamal Kishore Rathi", res="Union of India")])
        m = wi.match(q(dates=["9th September 2019"], pet="Union of India", res="Kamal Kishore Rathi"), idx)
        self.assertEqual(m["target"], "R1")


class Refusals(unittest.TestCase):
    def test_filename_basis_refused(self):
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02")])
        with self.assertRaises(wi.BasisRefused):
            wi.match(q(["CWP 12/2020"], basis="filename"), idx)
        with self.assertRaises(wi.BasisRefused):
            wi.match(q(["CWP 12/2020"], basis="llm"), idx)

    def test_ambiguous_case_number_without_date_refused(self):
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02"), rec("R2", ["CWP/12/2020"], "2021-03-03")])
        self.assertEqual(wi.match(q(["C.W.P. 12 of 2020"]), idx)["decision"], "AMBIGUOUS_REFUSED")
        self.assertEqual(wi.match(q(["CWP 12/2020"], ["2021-03-03"]), idx)["target"], "R2")

    def test_same_case_different_date_refused(self):
        idx = wi.Index([rec("R1", ["W.P.(C)/34/2006"], "2008-05-01")])
        self.assertEqual(wi.match(q(["Writ Petition (Civil) No. 34 of 2006"], ["2009-01-01"]), idx)["decision"],
                         "DATE_CONFLICT_REFUSED")

    def test_conflicting_bases_refused(self):
        # the party-matching record prints no case number, so nothing tells the two bases apart: refuse
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02", pet="Alpha Beta"),
                        rec("R2", None, "2020-02-02", pet="Gamma Delta")])
        m = wi.match(q(["CWP 12/2020"], ["2020-02-02"], pet="Gamma Delta"), idx)
        self.assertEqual((m["decision"], m["reason"]), ("AMBIGUOUS_REFUSED", "BASES_POINT_TO_DIFFERENT_RECORDS"))
        # a record with a different printed case number is a sibling matter: the case-number link stands, noted
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02", pet="Alpha Beta"),
                        rec("R2", ["CWP/99/2020"], "2020-02-02", pet="Gamma Delta")])
        m = wi.match(q(["CWP 12/2020"], ["2020-02-02"], pet="Gamma Delta"), idx)
        self.assertEqual((m["decision"], m["target"], m["siblings_same_parties_date_other_case_number"]), ("LINK", "R1", 1))

    def test_parties_date_with_different_case_numbers_not_linked(self):
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02", pet="Alpha Beta")])
        m = wi.match(q(["CWP 13/2020"], ["2020-02-02"], pet="Alpha Beta"), idx)
        self.assertEqual((m["decision"], m["reason"]), ("NO_LINK", "PARTIES_DATE_AGREE_BUT_CASE_NUMBERS_DIFFER"))

    def test_type_conflict_not_linked(self):
        idx = wi.Index([rec("R1", ["LPA/12/2020"], "2020-02-02")])
        self.assertEqual(wi.match(q(["CWP 12/2020"]), idx)["decision"], "NO_LINK")

    def test_court_conflict_not_linked(self):
        idx = wi.Index([rec("R1", ["CWP/12/2020"], "2020-02-02", court="High Court of Punjab and Haryana")])
        self.assertEqual(wi.match(q(["CWP 12/2020"], court="High Court of Delhi"), idx)["decision"], "NO_LINK")

    def test_ambiguous_parties_refused(self):
        idx = wi.Index([rec("R1", date="2020-01-02", pet="Ram Singh Yadav"), rec("R2", date="2020-01-02", pet="Ram Singh Yadav")])
        self.assertEqual(wi.match(q(dates=["2020-01-02"], pet="Ram Singh Yadav"), idx)["decision"], "AMBIGUOUS_REFUSED")

    def test_non_distinctive_party_not_linked(self):
        idx = wi.Index([rec("R1", date="2020-01-02", pet="Union of India")])
        self.assertEqual(wi.match(q(dates=["2020-01-02"], pet="Union of India"), idx)["decision"], "NO_LINK")

    def test_duplicate_record_id_refused(self):
        with self.assertRaises(ValueError):
            wi.Index([rec("R1"), rec("R1")])


class Parsing(unittest.TestCase):
    def test_types(self):
        for raw, code in [("W.P.(C)/987/2006", "WPC"), ("WP(C) 987/2006", "WPC"), ("CWP-987-2006", "CWP"),
                          ("WRIT - A No. 987 of 2006", "WRIA"), ("Civil Appeal No. 4949 of 2013", "CA"),
                          ("SLP (C) 987/2006", "SLPC"), ("Letters Patent Appeal 987/2006", "LPA")]:
            self.assertEqual({t for t, _, _, _ in wi.case_keys(raw)}, {code}, raw)

    def test_unknown_type_suffix_compatible(self):
        a = next(iter(wi.case_keys("O.M.P. (COMM)/123/2020")))
        b = next(iter(wi.case_keys("OMP(COMM) 123/2020")))
        self.assertTrue(wi.types_compatible(a[:2], b[:2]))
        self.assertFalse(wi.types_compatible(("WPC", True), ("CWP", True)))

    def test_dates(self):
        for raw in ("2024-03-05", "05.03.2024", "5/3/2024", "5th March 2024", "March 5, 2024", "05-03-2024"):
            self.assertEqual(wi.norm_date(raw), "2024-03-05", raw)
        self.assertIsNone(wi.norm_date("2024"))
        self.assertIsNone(wi.norm_date("31.13.2024"))

    def test_leading_zeros(self):
        self.assertEqual({(n, y) for _, _, n, y in wi.case_keys("OA No. 0007 of 2024")}, {(7, 2024)})


if __name__ == "__main__":
    unittest.main()
