"""Regression tests for cover_metadata.aft_cover. The samples reproduce the cover layouts of the AFT Regional Bench
Guwahati files (orders and judgments); names, numbers and addresses are replaced."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cover_metadata as cm  # noqa: E402

JUDGMENT = """[[page 1]]
 1
IN THE ARMED FORCES TRIBUNAL REGIONAL BENCH,
 GUWAHATI.
 OA 18/2016
 P R E S E N T
 HON�BLE MR. JUSTICE A.B. MEMBERONE, MEMBER (J)
 HON�BLE VICE ADMIRAL C.D. MEMBERTWO, MEMBER (A)
 No.700000-H Sergeant X.Y. Applicantname
 99 ASP,
 ….. Applicant
 Legal practitioner for the applicant
 Dr. Counsel One
 - Versus �
 1. Union of India
 Through its Secretary
 ….. Respondents
[[page 2]]
 Date of Hearing : 28.04.2016
 Date of Judgment & Order : 16.05.2016
 JUDGMENT & ORDER
1. This is second round of litigation.
 6. In the result, the OA is partly allowed.
"""

DAILY = """[[page 1]]
Notes of the Orders of the Tribunal
Registry
 IN THE ARMED FORCES TRIBUNAL
 REGIONAL BENCH, GUWAHATI
 MA-25/2019
 (OA-36/2019)
 Ex-Hav A Personname
 … Applicant
 By legal practitioners for
 Applicant.
 Mr Counsel Two
 -Versus-
 UOI & Others.
 …. Respondents
 PRESENT
 HON`BLE DR. (MRS) JUSTICE E.F. MEMBERTHREE, MEMBER (J)
 HON`BLE LT GEN G.H. MEMBERFOUR, MEMBER (A)
 ORDER
 08.08.2019
 1. This application has been filed for condonation of delay.
 6. Accordingly, the MA application is allowed and disposed of.
"""

PARTIES_AFTER_CORAM = """[[page 1]]
 IN THE ARMED FORCES TRIBUNAL
 REGIONAL BENCH, GUWAHATI
 OA- 44/2016.
 PRESENT
 HON`BLE MR. JUSTICE A.B. MEMBERONE,
 OFFICIATING CHAIRPERSON
 HON`BLE LT GEN I.J. MEMBERFIVE, MEMBER (A)
No.4000000L Ex-NK(TS)
Somename Person
Village Someplace
 ��. Applicant.
 -VERSUS-
 1. Union of India,
 Represented by the Secretary,
 2. Records The Some Regiment
 …. Respondents
 19.07.2016. ORDER
 Heard learned counsel.
"""


class AftCover(unittest.TestCase):
    def test_judgment_with_date_label(self):
        c = cm.aft_cover(JUDGMENT)
        self.assertEqual((c["court"], c["bench"]), ("Armed Forces Tribunal", "AFT Regional Bench Guwahati"))
        self.assertEqual(c["case_numbers"], ["OA 18/2016"])
        self.assertEqual(c["judges"], ["MR. JUSTICE A.B. MEMBERONE", "VICE ADMIRAL C.D. MEMBERTWO"])
        self.assertEqual(c["parties"]["respondent"], ["Union of India"])
        self.assertEqual((c["issue_date"], c["issue_date_basis"]), ("2016-05-16", "DATE_LABEL"))
        self.assertEqual((c["outcome"], c["printed_heading"]), ("partly_allowed", "judgment"))

    def test_daily_order_and_parenthesised_parent_case(self):
        c = cm.aft_cover(DAILY)
        self.assertEqual(c["case_numbers"], ["MA 25/2019", "OA 36/2019"])
        self.assertEqual(c["parties"], {"petitioner": ["Ex-Hav A Personname"], "respondent": ["UOI & Others"]})
        self.assertEqual((c["issue_date"], c["issue_date_basis"]), ("2019-08-08", "SINGLE_ORDER_DATE_LINE"))
        self.assertEqual((c["outcome"], c["printed_heading"]), ("allowed", "order"))

    def test_respondent_numbered_list_is_not_the_first_paragraph(self):
        c = cm.aft_cover(PARTIES_AFTER_CORAM)
        self.assertEqual(c["parties"]["respondent"], ["Union of India"])
        self.assertEqual(c["parties"]["petitioner"], ["No.4000000L Ex-NK(TS) Somename Person"])
        self.assertEqual(c["judges"][0], "MR. JUSTICE A.B. MEMBERONE")
        self.assertEqual(c["issue_date"], "2016-07-19")

    def test_number_variants(self):
        for printed, want in (("O.A .� 09 of 2016", "OA 9/2016"), ("OA- 22/16", "OA 22/2016"),
                              ("OA 56(A) /2016", "OA 56(A)/2016"), ("Review Application No. 1 of 2015", "RA 1/2015"),
                              ("C.A. 02/2016", "CA 2/2016"), ("T.A. 21/2011", "TA 21/2011")):
            c = cm.aft_cover(f"[[page 1]]\nIN THE ARMED FORCES TRIBUNAL\nREGIONAL BENCH, GUWAHATI\n{printed}\n")
            self.assertEqual(c["case_numbers"], [want], printed)

    def test_several_order_dates_leave_the_date_null(self):
        t = DAILY.replace(" ORDER\n 08.08.2019", " ORDER\n 08.08.2019").replace("disposed of.", "disposed of.\n 09.09.2019\n")
        c = cm.aft_cover(t)
        self.assertIsNone(c["issue_date"])
        self.assertIn("MULTIPLE_ORDER_DATES:2", c["flags"])

    def test_nothing_from_a_listing_line(self):
        c = cm.aft_cover("[[page 1]]\nIn view of the order passed in MA-25-2017 today, list the OA.\n")
        self.assertIsNone(c["court"])
        self.assertIn("NO_PRINTED_TRIBUNAL_HEADING", c["flags"])
        self.assertIsNone(c["issue_date"])

    def test_neutral_citation_printed_on_first_page_only(self):
        self.assertEqual(cm.neutral_citation("[[page 1]]\n2022 INSC 315\n[[page 2]]\n"), "2022 INSC 315")
        self.assertIsNone(cm.neutral_citation("[[page 1]]\nREPORTABLE\n[[page 2]]\n2022 INSC 315\n"))


class EcourtsIndex(unittest.TestCase):
    HC = "https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2026/court=3_22/bench=phhc/PHHC000000002026_1_2026-08-14.pdf"
    SC = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=1991/english/1991_3_350_374_EN.pdf"

    def test_hc_title_with_hyphenated_case_type(self):
        x = cm.ecourts_index_fields("RA-CW/353/2026 of UNION OF INDIA Vs EX SEP A PERSON", self.HC, False)
        self.assertEqual(x["case_numbers"], ["RA-CW/353/2026"])
        self.assertEqual(x["parties"], {"petitioner": ["UNION OF INDIA"], "respondent": ["EX SEP A PERSON"]})
        self.assertEqual((x["key_date"], x["source_record"]["record_id"], x["source_record"]["collection"]),
                         ("2026-08-14", "PHHC000000002026", "phhc"))

    def test_sc_title(self):
        x = cm.ecourts_index_fields("UNION OF INDIA AND ANR. versus MAJ. GEN. A PERSON", self.SC, True)
        self.assertEqual(x["case_numbers"], [])
        self.assertEqual(x["parties"]["respondent"], ["MAJ. GEN. A PERSON"])
        self.assertEqual(x["source_record"]["record_id"], "1991_3_350_374_EN")

    def test_index_description(self):
        m = cm.INDEX_DESCRIPTION.match("High Court of Jammu and Kashmir 2021-06-04 LPA/68/2021 of A Vs B")
        self.assertEqual((m.group(1), m.group(2), m.group(3)), ("High Court of Jammu and Kashmir", "2021-06-04", "LPA/68/2021 of A Vs B"))
        self.assertEqual(cm.INDEX_DESCRIPTION.match("Allahabad High Court 2024-07-16 SPLAD/423/2021 of A Vs B").group(1), "Allahabad High Court")
        self.assertIsNone(cm.INDEX_DESCRIPTION.match("Gazette notification S.O. 123(E)"))


if __name__ == "__main__":
    unittest.main()
