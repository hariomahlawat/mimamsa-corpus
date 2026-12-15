"""Regression tests for the nomenclature parser. Every sample reproduces a filename or folder shape found in the
owner's local collection (reported, public judgments; no restricted item; personal identifiers replaced)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nomenclature as nm  # noqa: E402


def f(name):
    return nm.parse_filename(name)


class Filenames(unittest.TestCase):
    def test_list_with_comma_and_ampersand(self):
        r = f("AA Sec 71, 72 &73- Sep Lakhbir Singh Vs. UOI.docx")
        self.assertEqual(r["provisions"], ["71", "72", "73"])
        self.assertEqual(r["instrument"], "AA-1950")
        self.assertEqual(r["parties"], {"petitioner": "Sep Lakhbir Singh", "respondent": "UOI"})
        self.assertEqual(nm.file_status(r), "FULL")

    def test_list_rules_ampersand(self):
        r = f("AR 43, 44 & 48 Madanlal v UOI.pdf")
        self.assertEqual((r["instrument"], r["provisions"]), ("AR-1954", ["43", "44", "48"]))

    def test_space_separated_list(self):
        r = f("AA Sec 34 36 Rattan Singh vs UOI.docx")
        self.assertEqual(r["provisions"], ["34", "36"])
        self.assertIn("SPACE_READ_AS_LIST_SEPARATOR", r["flags"])

    def test_rank_is_not_a_provision_suffix(self):
        self.assertEqual(f("AA Sec 65 2nd Lt. Shatrughan Singh Chauhan v UOI.docx")["provisions"], ["65"])
        r = f("AA Sec 7 Ex Lt Col Deepak Bali v UOI.docx")
        self.assertEqual(r["provisions"], ["7"])
        self.assertEqual(r["parties"]["petitioner"], "Ex Lt Col Deepak Bali")

    def test_alphanumeric_and_subclause(self):
        self.assertEqual(f("AR 15A CAPT VIREDRA KUMAR V UOI.pdf")["provisions"], ["15A"])
        self.assertEqual(f("AA Sec 39 (a).UOI vs Dinesh prasad.docx")["provisions"], ["39(a)"])

    def test_range_small_expanded_large_kept(self):
        r = f("AR 95 to 97- Maj GS Sodhi Vs UOI.pdf")
        self.assertEqual(r["provisions"], ["95", "96", "97"])
        self.assertEqual(r["ranges"][0]["from"], "95")
        self.assertIn("RANGE_EXPANDED", r["flags"])
        nums, ranges, flags = nm.split_provisions("22-176")
        self.assertEqual(nums, [])
        self.assertIn("RANGE_NOT_EXPANDED", flags)

    def test_range_then_list(self):
        r = f("AA sec 154 to 156 , 164 GS Sodhi v uoi 1991_2_scc_382_407_.docx")
        self.assertEqual(r["provisions"], ["154", "155", "156", "164"])
        self.assertEqual(r["citations"][0]["raw"], "1991 2 scc 382")
        self.assertEqual(r["court"]["code"], "SC")

    def test_dash_before_number(self):
        self.assertEqual(f("AR -13 Sugriv Singh v Central Govt.docx")["provisions"], ["13"])

    def test_bare_aft_is_forum(self):
        r = f("AFT 2014.docx")
        self.assertEqual(r["provisions"], [])
        self.assertIn("BARE_AFT_IS_FORUM_NOT_ACT", r["flags"])

    def test_kanoon_style(self):
        r = f("Ranjit_Thakur_vs_Union_Of_India_And_Ors_on_15_October_1987.docx")
        self.assertEqual(r["judgment_date"], "1987-10-15")
        self.assertEqual(r["parties"]["respondent"], "Union Of India And Ors")

    def test_kanoon_copy_marker(self):
        r = f("Pakala_Narayana_Swami_vs_Emperor_on_19_January_1939 (1).docx")
        self.assertEqual(r["copy_marker"], "(1)")
        self.assertEqual(r["judgment_date"], "1939-01-19")

    def test_reporter_date_court(self):
        r = f("AR 70 Veer Bhan vs. The Chief of the Army Staff and Ors. (01.10.2004 - DELHC).pdf")
        self.assertEqual((r["provisions"], r["judgment_date"], r["court"]["code"]), (["70"], "2004-10-01", "DELHC"))

    def test_unknown_court_code_flagged(self):
        r = f("AA Sec 114 X vs. The Union of India and Ors. (13.03.2018 - Tripura).pdf")
        self.assertIn("UNKNOWN_COURT_CODE", r["flags"])

    def test_scc_online_aft_citation(self):
        r = f("AA Sec 59 Ex Sep. Emanual v. Union of India, 2014 SCC OnLine AFT 1112.docx")
        self.assertEqual(r["citations"][0]["kind"], "SCC_ONLINE")
        self.assertEqual(r["court"]["code"], "AFT")
        self.assertEqual(r["provisions"], ["59"])

    def test_underscore_scc(self):
        r = f("AA Sec 153 uoi v ap Bajpai 1998_4_scc_245.pdf")
        self.assertEqual((r["citations"][0]["year"], r["citations"][0]["volume"], r["citations"][0]["page"]), ("1998", "4", "245"))

    def test_embedded_section_with_instrument(self):
        r = f("Lily_Thomas_Etc_Etc_vs_UoI (2000) sec 494 ipc.docx")
        self.assertEqual(r["embedded_provisions"][0]["number"], "494")
        self.assertEqual(r["embedded_provisions"][0]["instrument"], "IPC-1860")
        self.assertEqual(r["year_only"], "2000")

    def test_scc_download_name_is_redacted(self):
        r = f("TP_2005_2_scc_92_103_someone_examplecom_20210515_145051_1_12.docx")
        self.assertEqual(r["citations"][0]["raw"], "(2005) 2 SCC 92")
        self.assertTrue(r["stem"].endswith("<redacted>"))

    def test_sci_download_names(self):
        r = f("33835_2017_11_1501_19622_Judgement_17-Jan-2020.docx")
        self.assertEqual((r["pattern"], r["judgment_date"]), ("SCI_JUDGMENT_DOWNLOAD", "2020-01-17"))
        self.assertEqual(f("15956_2021_36_10_29750_Order_02-Sep-2021.pdf")["pattern"], "SCI_ORDER_DOWNLOAD")

    def test_case_number_date(self):
        r = f("OA 2038-2018-27-07-2021.pdf")
        self.assertEqual(r["case_numbers"][0]["raw"], "OA 2038/2018")
        self.assertEqual(r["judgment_date"], "2021-07-27")

    def test_truncated_short_name(self):
        self.assertEqual(nm.file_status(f("AR69MO~1.DOC")), "UNRESOLVED")

    def test_curator_note_with_case(self):
        r = f("requisites for culpable homicide, jagriti devi v state of himachal pradesh,.docx")
        self.assertEqual(r["parties"]["petitioner"], "jagriti devi")
        self.assertEqual(r["curator_note"], "requisites for culpable homicide")

    def test_person_with_note(self):
        r = f("Smt._Harnandi case_Desertion _ AWL Difference.docx")
        self.assertIn(r["pattern"], ("PERSON_WITH_CURATOR_NOTE", "DESCRIPTIVE_OR_NON_JUDGMENT"))


class Folders(unittest.TestCase):
    def test_chapter_sections(self):
        s = nm.parse_folder_segment("Chapter 10 - (sec 108 - 127) Courts Martial")
        self.assertEqual(s["kind"], "CHAPTER")
        self.assertEqual(s["chapter"]["range"], {"from": "108", "to": "127", "unit": "section"})
        self.assertIsNone(s["instrument"])          # taken from context, never from the label alone

    def test_chapter_rules_explicit(self):
        s = nm.parse_folder_segment("Chapter 5 - (AR 22-176) Investigation of Charges and Trial by Court Martial")
        self.assertEqual((s["instrument"], s["chapter"]["range"]["unit"]), ("AR-1954", "rule"))

    def test_provision_folders(self):
        self.assertEqual(nm.parse_folder_segment("Sec 403 _ 405 ipc")["provisions"], ["403", "405"])
        self.assertEqual(nm.parse_folder_segment("Sec 403 _ 405 ipc")["instrument"], "IPC-1860")
        self.assertEqual(nm.parse_folder_segment("Sec 85-86 Intoxication")["provisions"], ["85", "86"])
        self.assertEqual(nm.parse_folder_segment("Sec 85-86 Intoxication")["subject_label"], "Intoxication")
        self.assertEqual(nm.parse_folder_segment("ARMY RULE 34")["instrument"], "AR-1954")
        self.assertEqual(nm.parse_folder_segment("sec 2(q)")["provisions"], ["2(q)"])
        self.assertEqual(nm.parse_folder_segment("Section 90, 90A")["provisions"], ["90", "90A"])
        self.assertEqual(nm.parse_folder_segment("Sec65B ELECTRONIC EVIDENCE")["provisions"], ["65B"])
        a = nm.parse_folder_segment("Art 32_226_Presidential Pwrs")
        self.assertEqual((a["instrument"], a["provisions"]), ("COI-1950", ["32", "226"]))

    def test_tool_and_container_folders(self):
        self.assertEqual(nm.parse_folder_segment("ilovepdf-pdf-to-word")["kind"], "TOOL_ARTEFACT")
        self.assertEqual(nm.parse_folder_segment("Untitled folder")["kind"], "CONTAINER")

    def test_counts_are_not_provisions(self):
        s = nm.parse_folder_segment("International Human Rights 130 Cases")
        self.assertEqual(s["kind"], "SUBJECT")
        self.assertNotIn("embedded_provision_candidate", s)

    def test_lexicon_keeps_original(self):
        s = nm.parse_folder_segment("DISABILITY PENSION DURING AL CL")
        self.assertEqual(s["original_label"], "DISABILITY PENSION DURING AL CL")
        self.assertEqual(s["lexicon"][0]["status"], "PROPOSED")


if __name__ == "__main__":
    unittest.main()
