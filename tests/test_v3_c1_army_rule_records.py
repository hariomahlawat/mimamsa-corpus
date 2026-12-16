"""V3 roadmap C1: rule-level records for the Army Rules 1954 (legal_knowledge/audit_work/V3-C1).

Two layers.
  * Always run: the record logic on a synthetic line stream (invented wording, no manual or source
    text), the schema extension (0.3.0 additive; 0.2.0 records still valid), and the committed
    manifest / build report (counts, omitted rules, manual-index coverage).
  * On the records committed under V3-C1/records/ (or a fresh build: set MIMAMSA_C1_RECORDS_DIR to
    the builder's --out directory; set MIMAMSA_C1_HELD_TEXT to the held text file to verify slices):
    the roadmap C1 acceptance test on the real records - every rule in the manual provision index
    has a record or a recorded reason; rules 25 and 172 to 176 are omitted with the evidence note;
    explanatory notes never appear in the rule-text field; every record validates; every slice is
    verified against the held text.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import importlib.util
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C1 = ROOT / "legal_knowledge" / "audit_work" / "V3-C1"
sys.path.insert(0, str(ROOT))

from pipeline import schemas  # noqa: E402

_spec = importlib.util.spec_from_file_location("c1_builder", C1 / "build_army_rule_records.py")
b = importlib.util.module_from_spec(_spec)
sys.modules["c1_builder"] = b
_spec.loader.exec_module(b)

OMITTED = ["25", "172", "173", "174", "175", "176"]
LOCAL_PATH = r"(?<![A-Za-z])[A-Za-z]:[\\/]|Users[\\/]|Mimamsa-Data"
RECORDS_DIR = os.environ.get("MIMAMSA_C1_RECORDS_DIR") or str(C1 / "records")
HELD_TEXT = os.environ.get("MIMAMSA_C1_HELD_TEXT")


# ------------------------------------------------------------------ synthetic stream helper

def stream(pages):
    """pages: list of pages; a page is a list of blocks; a block is a list of lines; a line is
    (x, [(span_text, bold), ...]). Builds text exactly as pipeline/extract.py lays it out."""
    out, lines, pos = [], [], 0

    def emit(s):
        nonlocal pos
        out.append(s)
        pos += len(s)

    for pno, blocks in enumerate(pages, 1):
        if pno > 1:
            emit("\n")
        emit(f"[[page {pno}]]\n")
        for k, block in enumerate(blocks):
            if k:
                emit("\n\n")
            for j, (x, spans) in enumerate(block):
                if j:
                    emit("\n")
                start = pos
                full = "".join(t for t, _ in spans).rstrip()
                objs, cur = [], 0
                for t, bold in spans:
                    a, e = cur, min(cur + len(t), len(full))
                    cur += len(t)
                    if a < len(full) and t.strip():
                        objs.append(b.Span(start + a, start + e, pno, len(lines), x, bold, full[a:e]))
                emit(full)
                lines.append(b.Line(len(lines), pno, x, start, pos, full, objs))
        emit("\n")
    return "".join(out), lines


PROV = {"source_url": "https://example.invalid/rules.pdf", "retrieved_at": "2026-11-21T14:23:11+00:00",
        "source_record": {"system": "indiacode", "record_id": "x", "handle": None, "listing_raw_path": None}}

L, I, C = 72.0, 108.0, 280.0  # margin, indent, centre

SYNTH = [
    [  # page 1
        [(C, [("CHAPTER I", False)])], [(C, [("FIRST PART", True)])],
        [(L, [("1.", True), ("Short name", True), (".  These test rules are called the Sample Rules.", False)])],
        [(L, [("2.", True), ("Meanings", True), (".  In these test rules the word widget means a test item.", False)]),
         (L, [("(Authority: SRO 9 of 1 Jan 2001)", False)])],
        [(C, [("NOTES", False)])],
        [(I, [("1.", False)]), (I, [("Explanatory remark alpha about widgets.", False)])],
        [(I, [("2.", False)]), (I, [("Explanatory remark beta; see AR 1 and notes thereto.", False)])],
    ],
    [  # page 2
        [(L, [("3.", True), ("Gadgets", True), (".  A gadget shall be kept under rule", False)]),
         (L, [("2.", True), ("  and nowhere else.", False)])],               # bold out-of-sequence number
        [(L, [("4 to 5.", True)]), (I, [("Omitted vide SRO 7 dated 1.2.99.", False)])],
        [(C, [("Group caption", True)])],
        [(L, [("5-A.", True), ("Inserted rule", True), (".  Text of an inserted rule.", False)]),
         (I, [("NOTE : This rule shall be deemed always to have been inserted.", False)]),
         (I, [("Ministry of Defence Gazette Notification No X-1 dated 2nd May 1961 refers.", False)])],
        [(C, [("NOTE", False)])],
        [(I, [("A single unnumbered remark.", False)])],
        [(L, [("6.", True), ("Orders", True), (".  The commander may issue orders.", False)])],
        [(C, [("ORDER", False)])],
        [(I, [("An order issued under rule 6, printed after the rule.", False)])],
    ],
]


def synth_records(uncaptioned=None):
    full, lines = stream(SYNTH)
    units, diag = b.segment(full, lines)
    return full, b.build_records(full, lines, units, PROV, uncaptioned), diag


class RecordLogic(unittest.TestCase):
    def setUp(self):
        self.full, self.recs, self.diag = synth_records()
        self.by = {r["number"]: r for r in self.recs}

    def test_units_and_sequence(self):
        self.assertEqual([r["number"] for r in self.recs], ["1", "2", "3", "4", "5", "5A", "6"])
        self.assertEqual(self.by["3"]["text"].count("and nowhere else"), 1)
        self.assertEqual(self.diag["out_of_sequence_bold_numbers"][0]["printed"], "2.")
        self.assertEqual(self.by["5A"]["number_as_printed"], "5-A.")
        self.assertEqual(self.by["5A"]["section_id"], "rules-army-rules-1954#r5a")

    def test_notes_kept_out_of_text(self):
        r = self.by["2"]
        self.assertEqual([n["number"] for n in r["explanatory_notes"]], ["1", "2"])
        for n in r["explanatory_notes"]:
            self.assertNotIn(n["text"], r["text"])
            self.assertEqual(n["label"], b.NOTES_LABEL)
        self.assertNotIn("NOTES", r["text"])
        self.assertNotIn("Explanatory remark", r["text"])
        self.assertEqual(b.notes_style_suspects(r["text"]), [])
        self.assertTrue(b.notes_style_suspects(r["explanatory_notes"][1]["text"]))
        self.assertEqual(self.by["5A"]["explanatory_notes"][0]["number"], None)

    def test_slices_are_exact(self):
        for r in self.recs:
            p = r["source_provenance"]
            if r["text"] is not None:
                self.assertEqual(self.full[p["text_char_start"]:p["text_char_end"]], r["text"])
            for n in r["explanatory_notes"] + r["editorial_notes"] + r["appended_material"]:
                self.assertEqual(self.full[n["source_char_start"]:n["source_char_end"]], n["text"])

    def test_range_is_omitted_with_evidence(self):
        for n in ("4", "5"):
            r = self.by[n]
            self.assertEqual(r["status"], "omitted")
            self.assertEqual(r["number_as_printed"], "4 to 5.")
            self.assertEqual(r["text"], "Omitted vide SRO 7 dated 1.2.99.")
            h = r["amendment_history"][0]
            self.assertEqual((h["action"], h["by_ref_raw"], h["effective_date"]), ("omitted", "SRO 7 dated 1.2.99", None))
            self.assertEqual(h["footnote_text"], r["text"])

    def test_bold_omission_line_is_not_a_heading(self):
        sy = copy.deepcopy(SYNTH)
        sy[1][1] = [(L, [("4 to 5.", True)]), (144.0, [("Cancelled vide SRO 7 dt 1 Feb 99.", True)])]
        full, lines = stream(sy)
        units, _ = b.segment(full, lines)
        recs = {r["number"]: r for r in b.build_records(full, lines, units, PROV)}
        self.assertEqual(recs["4"]["status"], "omitted")
        self.assertIsNone(recs["4"]["heading"])
        self.assertEqual(recs["5"]["text"], "Cancelled vide SRO 7 dt 1 Feb 99.")
        self.assertEqual(recs["5A"]["group_headings"]["heading"], "Group caption")

    def test_authority_line_is_not_a_guessed_amendment(self):
        r = self.by["2"]
        self.assertEqual(r["status"], "in_force")
        self.assertEqual([(h["action"], h["by_ref_raw"]) for h in r["amendment_history"]],
                         [("authority_cited", "SRO 9 of 1 Jan 2001")])
        self.assertIsNone(r["amendment_history"][0]["effective_date"])

    def test_editorial_note_and_appended_material(self):
        r = self.by["5A"]
        self.assertNotIn("NOTE :", r["text"])
        self.assertEqual(r["text"], "Text of an inserted rule.")
        self.assertTrue(r["editorial_notes"][0]["text"].startswith("NOTE : This rule"))
        self.assertEqual(r["amendment_history"][0]["action"], "inserted")
        self.assertIsNone(r["amendment_history"][0]["effective_date"])
        self.assertEqual(r["status"], "amended")
        self.assertEqual(r["group_headings"], {"section": None, "heading": "Group caption"})
        six = self.by["6"]
        self.assertEqual(six["text"], "The commander may issue orders.")
        self.assertTrue(six["appended_material"][0]["text"].startswith("ORDER"))

    def test_chapter_caption_does_not_leak(self):
        self.assertEqual(self.by["1"]["chapter"], {"number": "I", "title": "FIRST PART"})
        self.assertNotIn("Group caption", self.by["5"]["text"])

    def test_uncaptioned_notes_from_reviewed_list(self):
        sy = copy.deepcopy(SYNTH)
        sy[1][-1] = [(I, [("1.", False)]), (I, [("A captionless remark; see AR 6.", False)])]
        sy[1].insert(len(sy[1]) - 1, [(L, [("7.", True), ("Last", True), (".  Final rule text.", False)])])
        del sy[1][-3]  # drop the ORDER caption so rule 6 ends before rule 7
        full, lines = stream(sy)
        units, _ = b.segment(full, lines)
        plain = {r["number"]: r for r in b.build_records(full, lines, copy.deepcopy(units), PROV)}
        self.assertTrue(b.notes_style_suspects(plain["7"]["text"]))
        off = full.index("1.\nA captionless remark")
        recs = {r["number"]: r for r in b.build_records(full, lines, units, PROV, {"7": off})}
        self.assertEqual(recs["7"]["text"], "Final rule text.")
        self.assertEqual(recs["7"]["explanatory_notes"][0]["caption_printed"], False)
        with self.assertRaises(ValueError):
            b.build_records(full, lines, b.segment(full, lines)[0], PROV, {"6": off})

    def test_synthetic_records_validate(self):
        for r in self.recs:
            self.assertEqual(schemas.errors("section", r), [], r["section_id"])


class OwnerDirectionLogic(unittest.TestCase):
    """Synthetic checks of note classes, gazette-sourced records and clause addressing."""

    NCL = {"default": {"note_class": "explanatory", "note_class_basis": "default"},
           "items": [{"section_id": "rules-army-rules-1954#r2", "source_char_start": None,
                      "note_class": "statutory_origin_not_reenacted_1993", "note_class_basis": "exam X"}]}
    GAZ = {"number": "2A", "after": "2", "heading_in_instrument": "Invented heading.", "status": "omitted",
           "status_note": "invented", "candidate_relations": [],
           "history": [{"action": "inserted", "by_ref_raw": "SRO 1/2000", "effective_date": None,
                        "effective_date_raw": "not stated", "footnote_text": "invented insertion"},
                       {"action": "omitted", "by_ref_raw": "SRO 2/2001", "effective_date": "2001-01-01",
                        "effective_date_raw": "stated", "footnote_text": "invented omission"}],
           "gazette_evidence": [{"instrument": "SRO 1/2000", "file_sha256": "0" * 64, "pdf_pages": [1],
                                 "check": "synthetic"}],
           "version_interval": {"valid_from": "2001-01-01", "valid_from_basis": "synthetic"}}

    def test_note_class_by_offset_and_default(self):
        full, lines = stream(SYNTH)
        units, _ = b.segment(full, lines)
        plain = b.build_records(full, lines, copy.deepcopy(units), PROV)
        target = plain[1]["explanatory_notes"][1]["source_char_start"]
        ncl = copy.deepcopy(self.NCL)
        ncl["items"][0]["source_char_start"] = target
        recs = {r["number"]: r for r in b.build_records(full, lines, units, PROV, None, None, ncl)}
        self.assertEqual([n["note_class"] for n in recs["2"]["explanatory_notes"]],
                         ["explanatory", "statutory_origin_not_reenacted_1993"])
        for r in recs.values():
            self.assertEqual(schemas.errors("section", r), [], r["section_id"])

    def test_gazette_record_inserted_in_order(self):
        recs = b.insert_gazette_records(synth_records()[1], [self.GAZ], PROV["source_record"])
        self.assertEqual([r["number"] for r in recs], ["1", "2", "2A", "3", "4", "5", "5A", "6"])
        self.assertEqual([r["order"] for r in recs], list(range(1, 9)))
        g = recs[2]
        self.assertEqual((g["text"], g["record_source"], g["status"]), (None, "gazette", "omitted"))
        self.assertEqual(schemas.errors("section", g), [])
        with self.assertRaises(ValueError):
            b.insert_gazette_records(recs, [dict(self.GAZ, number="2")], None)

    def test_clause_addresses(self):
        text = ("(1) A thing shall be done.\nProvided that it is not done twice.\n(2) The officer\nshall\n"
                "(a) keep the regis-\nter; and\n(b) sign it.\nExplanation.-A register means a book.")
        cl = b.clause_units("r9", text, 1000)
        self.assertEqual([c["address"] for c in cl],
                         ["r9(1)", "r9(1)-proviso-1", "r9(2)", "r9(2)(a)", "r9(2)(b)", "r9(2)-explanation"])
        a = next(c for c in cl if c["address"] == "r9(2)(a)")
        self.assertEqual(a["text_normalised"], "(a) keep the regis-ter; and")
        self.assertEqual(a["hyphen_joins"], 1)
        self.assertIn("regis-\nter", text[a["rel_start"]:a["rel_end"]])     # raw text kept
        self.assertEqual((a["source_char_start"] - 1000, a["source_char_end"] - 1000), (a["rel_start"], a["rel_end"]))


class SchemaExtension(unittest.TestCase):
    def test_existing_020_fixture_still_valid(self):
        rec = json.loads((ROOT / "tests" / "fixtures" / "section_army_1950_s75.json").read_text(encoding="utf-8"))
        self.assertEqual(schemas.errors("section", rec), [])

    def test_note_label_is_enforced(self):
        rec = copy.deepcopy(synth_records()[1][1])
        rec["explanatory_notes"][0]["label"] = "rule text"
        self.assertTrue(schemas.errors("section", rec))

    def test_unknown_version_rejected(self):
        rec = copy.deepcopy(synth_records()[1][0])
        rec["schema_version"] = "0.4.0"
        self.assertTrue(schemas.errors("section", rec))


class CommittedEvidence(unittest.TestCase):
    """The manifest and build report committed beside the builder (no rule or note text in them)."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = list(csv.DictReader((C1 / "RULE_RECORDS_MANIFEST.csv").open(encoding="utf-8")))
        cls.report = json.loads((C1 / "BUILD_REPORT.json").read_text(encoding="utf-8"))
        cls.manual = json.loads((C1 / "manual_provision_rule_ids.json").read_text(encoding="utf-8"))
        cls.reasons = json.loads((C1 / "no_record_reasons.json").read_text(encoding="utf-8"))["reasons"]

    def test_q10_register(self):
        items = json.loads((C1 / "SOURCE_DEFECTS_Q10.json").read_text(encoding="utf-8"))["items"]
        allowed = {"SOURCE_CONFLICT", "EXTRACTION_DEFECT", "APPARENT_SOURCE_DEFECT_UNVERIFIED", "NOT_ASSESSED"}
        self.assertTrue(items)
        for it in items:
            self.assertIn(it["classification"], allowed, it["provision"])
        self.assertEqual(len({it["provision"] for it in items}), len(items))

    def test_q8_appendix_register(self):
        ap = json.loads((C1 / "APPENDIX_UNITS.json").read_text(encoding="utf-8"))
        self.assertTrue(ap["missing_from_held_compilation"])
        self.assertEqual([u["address"].rsplit("-", 1)[1] for u in ap["units"]], ["i", "ii", "iii", "iv", "v"])
        for u in ap["units"]:
            self.assertEqual(u["state"], "LOCATED_1954_ORIGINAL_ONLY")
            self.assertNotIn("text", u)                       # locators only, no cut text

    def test_superseded_reason_kept(self):
        d = json.loads((C1 / "no_record_reasons.json").read_text(encoding="utf-8"))
        self.assertIn("r.59A", d["superseded"])
        self.assertNotIn("r.59A", d["reasons"])
        self.assertIn("r59a", d["superseded"]["r.59A"]["by"])

    def test_c1_acceptance_on_manifest(self):
        have = {row["number"].lower() for row in self.manifest}
        for pid in self.manual["ids"]:
            n = pid.split(".", 1)[1].lower()
            self.assertTrue(n in have or pid in self.reasons, f"{pid}: no record and no recorded reason")
        st = {row["number"]: row for row in self.manifest}
        for n in OMITTED:
            self.assertEqual(st[n]["status"], "omitted", n)
            self.assertEqual(st[n]["amendment_actions"], "omitted", n)

    def test_report_matches_manifest(self):
        self.assertEqual(self.report["records"], len(self.manifest))
        self.assertTrue(self.report["rebuilt_text_identical"])
        self.assertEqual(self.report["notes_style_suspects_in_rule_text"], {})
        self.assertEqual(self.report["manual_index"]["states"].get("NO_RECORD_NO_REASON", 0), 0)
        data = (C1 / "RULE_RECORDS_MANIFEST.csv").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.report["manifest_sha256"])

    def test_no_local_paths_committed(self):
        for p in C1.iterdir():
            if p.suffix in {".json", ".csv", ".md", ".py"}:
                t = p.read_text(encoding="utf-8")
                self.assertIsNone(re.search(LOCAL_PATH, t), p.name)
        for p in (C1 / "records").rglob("*.json"):
            self.assertIsNone(re.search(LOCAL_PATH, p.read_text(encoding="utf-8")), p.name)


@unittest.skipUnless(RECORDS_DIR and Path(RECORDS_DIR).is_dir(), "built C1 records not available on this host")
class BuiltRecords(unittest.TestCase):
    """Roadmap C1 acceptance on the real records."""

    @classmethod
    def setUpClass(cls):
        d = Path(RECORDS_DIR) / b.PARENT
        cls.files = sorted(d.glob("*.json"))
        cls.recs = [json.loads(f.read_text(encoding="utf-8")) for f in cls.files]
        cls.by = {r["number"]: r for r in cls.recs}
        cls.manifest = {row["section_id"]: row for row in
                        csv.DictReader((C1 / "RULE_RECORDS_MANIFEST.csv").open(encoding="utf-8"))}

    def test_every_manual_rule_has_record_or_reason(self):
        ids = json.loads((C1 / "manual_provision_rule_ids.json").read_text(encoding="utf-8"))["ids"]
        reasons = json.loads((C1 / "no_record_reasons.json").read_text(encoding="utf-8"))["reasons"]
        have = {r["number"].lower() for r in self.recs}
        missing = [p for p in ids if p.split(".", 1)[1].lower() not in have and p not in reasons]
        self.assertEqual(missing, [])

    def test_rules_25_and_172_to_176_omitted_with_evidence(self):
        for n in OMITTED:
            r = self.by[n]
            self.assertEqual(r["status"], "omitted", n)
            h = [x for x in r["amendment_history"] if x["action"] == "omitted"]
            self.assertEqual(len(h), 1, n)
            self.assertIn("SRO 17", h[0]["by_ref_raw"])
            self.assertEqual(h[0]["footnote_text"], r["text"])
            self.assertIsNone(h[0]["effective_date"])      # a publication date is never an effective date
        self.assertEqual({self.by[n]["number_as_printed"] for n in OMITTED[1:]}, {"172 to 176."})

    def test_notes_never_in_rule_text(self):
        for r in self.recs:
            t = r["text"] or ""
            self.assertEqual(b.notes_style_suspects(t), [], r["section_id"])
            p = r["source_provenance"] or {"text_char_start": None}
            for n in r["explanatory_notes"] + r["editorial_notes"] + r["appended_material"]:
                self.assertNotIn(n["text"], t, r["section_id"])
                if p["text_char_start"] is not None:      # no overlap of character ranges
                    self.assertTrue(n["source_char_start"] >= p["text_char_end"]
                                    or n["source_char_end"] <= p["text_char_start"], r["section_id"])
            for n in r["explanatory_notes"]:
                self.assertEqual(n["label"], b.NOTES_LABEL)

    def test_every_record_validates(self):
        for r in self.recs:
            self.assertEqual(schemas.errors("section", r), [], r["section_id"])

    def test_records_match_committed_manifest(self):
        self.assertEqual(len(self.files), len(self.manifest))
        for f, r in zip(self.files, self.recs):
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),
                             self.manifest[r["section_id"]]["record_sha256"], r["section_id"])

    @unittest.skipUnless(HELD_TEXT and Path(HELD_TEXT).is_file(), "held text not available on this host")
    def test_slices_verify_against_held_text(self):
        raw = Path(HELD_TEXT).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), b.TEXT_SHA256)
        full = raw.decode("utf-8")
        for r in self.recs:
            p = r["source_provenance"]
            if r["text"] is not None:
                self.assertEqual(full[p["text_char_start"]:p["text_char_end"]], r["text"], r["section_id"])
            for n in r["explanatory_notes"] + r["editorial_notes"] + r["appended_material"]:
                self.assertEqual(full[n["source_char_start"]:n["source_char_end"]], n["text"], r["section_id"])
            for h in r["amendment_history"]:
                if h.get("origin") != "gazette":         # gazette quotes are checked against the Gazette files
                    self.assertIn(h["footnote_text"], full, r["section_id"])
            for c in r["clauses"]:
                self.assertEqual(b.normalise(full[c["source_char_start"]:c["source_char_end"]])[0],
                                 c["text_normalised"], c["address"])

    # ---- roadmap Q4 / Q7 / Q9 / Q17 and owner decision 2 on the real records

    def test_q4_subrules_addressed(self):
        addrs = {c["address"] for r in self.recs for c in r["clauses"]}
        for a in ("r109(1)", "r115(2)", "r22(1)-proviso-1", "r22(4)-explanation", "r16a(5)(c)"):
            self.assertIn(a, addrs)
        self.assertEqual(self.by["25"]["status"], "omitted")
        self.assertEqual(self.by["25"]["clauses"], [])

    def test_q9_clause_addresses_unique_and_inside_text(self):
        for r in self.recs:
            seen = [c["address"] for c in r["clauses"]]
            self.assertEqual(len(seen), len(set(seen)), r["section_id"])
            p = r["source_provenance"]
            for c in r["clauses"]:
                self.assertTrue(c["address"].startswith(r["section_id"].split("#")[1]), c["address"])
                self.assertTrue(p["text_char_start"] <= c["source_char_start"] < c["source_char_end"]
                                <= p["text_char_end"], c["address"])
                self.assertEqual(c["source_char_start"] - p["text_char_start"], c["rel_start"], c["address"])
                self.assertEqual(c["source_char_end"] - p["text_char_start"], c["rel_end"], c["address"])
            if r["text"] is not None:
                self.assertEqual(b.normalise(r["text"])[0], r["text_normalised"], r["section_id"])

    def test_q7_rules_located(self):
        for n in ("13A", "84", "170", "172", "173", "174", "175", "176", "186", "187"):
            r = self.by[n]
            self.assertEqual(r["record_source"], "compilation", n)
            self.assertIsNotNone(r["page_start"], n)
        self.assertEqual(self.by["13A"]["number_as_printed"].replace(" ", ""), "13-A.")
        etc = {r["number"] for r in self.recs if r["heading"] and "etc." in r["heading"]}
        self.assertTrue({"21", "155", "185"} <= etc, etc)

    def test_q17_version_intervals(self):
        dated = {r["number"] for r in self.recs if r["version_interval"]["valid_from"] is not None}
        self.assertEqual(dated, {"25", "59A"})       # only rows with a commencement stated in the instrument
        self.assertEqual(self.by["25"]["version_interval"]["valid_from"], "1993-12-06")
        self.assertIn("AR-029", self.by["25"]["version_interval"]["valid_from_basis"])
        self.assertEqual(self.by["59A"]["version_interval"]["valid_from"], "1993-12-06")
        for r in self.recs:
            self.assertIsNone(r["version_interval"]["valid_to"], r["section_id"])

    def test_r59a_gazette_sourced_omitted_record(self):
        r = self.by["59A"]
        self.assertEqual((r["record_source"], r["status"], r["text"]), ("gazette", "omitted", None))
        self.assertIsNone(r["source_provenance"])
        self.assertEqual([(h["action"], h["by_ref_raw"], h["effective_date"], h["origin"])
                          for h in r["amendment_history"]],
                         [("inserted", "S.R.O. 246/1982", None, "gazette"),
                          ("omitted", "S.R.O. 17(E)/1993", "1993-12-06", "gazette")])
        self.assertEqual({e["file_sha256"][:8] for e in r["gazette_evidence"]}, {"d283767e", "e9bf2114"})
        order = [x["number"] for x in sorted(self.recs, key=lambda x: x["order"])]
        i = order.index("59A")
        self.assertEqual(order[i - 1:i + 2], ["59", "59A", "60"])
        self.assertEqual(sorted(x["order"] for x in self.recs), list(range(1, len(self.recs) + 1)))

    def test_r16a_notes_classified_and_outside_text(self):
        r = self.by["16A"]
        self.assertEqual([n["note_class"] for n in r["explanatory_notes"]], ["statutory_origin_not_reenacted_1993"])
        self.assertIn("EXAMINATIONS_R16A_R59A.md", r["explanatory_notes"][0]["note_class_basis"])
        self.assertNotIn("will be retained in service that rank upto 3 years", r["text"])
        others = {n["note_class"] for x in self.recs if x["number"] != "16A" for n in x["explanatory_notes"]}
        self.assertEqual(others, {"explanatory"})


if __name__ == "__main__":
    unittest.main()
