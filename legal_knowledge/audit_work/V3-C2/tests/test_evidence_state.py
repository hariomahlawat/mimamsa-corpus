"""C2 acceptance: the 186 provisions with no held record come out NOT_VERIFIABLE_RECORD_MISSING, never 'no issue'."""
import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

from evstate import evidence_state as es

HERE = Path(__file__).resolve().parents[1]
FIX = HERE / "fixtures" / "fable_e9c5777f"
SCHEMA = json.loads((HERE / "schema" / "evidence_state.v1.schema.json").read_text(encoding="utf-8"))

try:
    import jsonschema
except ImportError:  # the repo's CI installs it from requirements.txt
    jsonschema = None


def rows():
    with open(FIX / "PROVISION_EVIDENCE_STATES.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def held_axes(**over):
    base = dict(instrument="INSTRUMENT_HELD_SPLIT", record="RECORD_HELD", temporal="VERSION_HISTORY_ON_RECORD",
                source_authenticity=es.INSTRUMENT_PROFILES["act-army-1950"], verification="RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED",
                issue="NONE_RECORDED", issue_basis="COMPARED_WITH_HELD_RECORD", review="NOT_REVIEWED", manual="NOT_PROFILED",
                part_one="NOT_CITED", judgments_state="NOT_SEARCHED", judgments_files=None, judgments_search_basis="none")
    base.update(over)
    return es.Axes(**base)


def missing_axes(**over):
    return held_axes(**{"instrument": "INSTRUMENT_HELD_UNSPLIT", "record": "RECORD_MISSING", "temporal": es.NOT_VERIFIABLE,
                        "verification": es.NOT_VERIFIABLE, "issue_basis": es.NOT_VERIFIABLE,
                        "source_authenticity": es.INSTRUMENT_PROFILES["rules-army-rules-1954"], **over})


class FixtureProvenance(unittest.TestCase):
    def test_fixture_hashes_pinned(self):
        prov = json.loads((FIX / "PROVENANCE.json").read_text(encoding="utf-8"))
        for name, meta in prov["files"].items():
            self.assertEqual(hashlib.sha256((FIX / name).read_bytes()).hexdigest(), meta["sha256"], name)


class The186(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rows()
        cls.recs = es.records_from_fable_csv(FIX / "PROVISION_EVIDENCE_STATES.csv", es.FABLE_INPUT)
        cls.by = {r["provision"]: r for r in cls.recs}

    def test_410_provisions(self):
        self.assertEqual(len(self.recs), 410)

    def test_exactly_186_record_missing_with_no_issue_recorded(self):
        ids = [r["provision"] for r in self.rows if r["record"] == "RECORD_MISSING" and r["issue"] == "NONE_RECORDED"]
        self.assertEqual(len(ids), 186)
        for p in ids:
            d = self.by[p]["display"]
            self.assertEqual(d["state"], "NOT_VERIFIABLE_RECORD_MISSING", p)
            self.assertEqual(d["label"], "Not verifiable: record missing", p)
            self.assertNotRegex(d["label"].lower(), r"\bno (recorded )?issue\b", p)
            self.assertIn("RECORD_MISSING_NOT_VERIFIABLE", d["qualifiers"], p)
            for ax in ("temporal", "issue_basis", "verification"):
                self.assertEqual(self.by[p]["axes"][ax], es.NOT_VERIFIABLE, (p, ax))

    def test_display_counts(self):
        from collections import Counter
        self.assertEqual(Counter(r["display"]["state"] for r in self.recs),
                         Counter({"NOT_VERIFIABLE_RECORD_MISSING": 186, "UNVERIFIED_NO_ISSUE_RECORDED": 174, "QUALIFIED_RECORDED_ISSUE": 28,
                                  "BLOCKED_RECORDED_CONFLICT": 15, "HISTORICAL_PROVISION_OMITTED": 7}))

    def test_matches_research_display_row_by_row(self):
        for row in self.rows:
            self.assertEqual(self.by[row["provision"]]["display"]["state"], row["display"], row["provision"])

    def test_no_record_missing_provision_ever_says_no_issue(self):
        missing = [r for r in self.recs if r["axes"]["record"] == "RECORD_MISSING"]
        self.assertEqual(len(missing), 212)
        for r in missing:
            self.assertNotEqual(r["display"]["state"], "UNVERIFIED_NO_ISSUE_RECORDED", r["provision"])
            self.assertIn("RECORD_MISSING_NOT_VERIFIABLE", r["display"]["qualifiers"], r["provision"])

    def test_no_issue_only_said_with_a_held_record(self):
        for r in self.recs:
            if r["display"]["state"] == "UNVERIFIED_NO_ISSUE_RECORDED":
                self.assertEqual(r["axes"]["record"], "RECORD_HELD")
                self.assertEqual(r["axes"]["issue_basis"], "COMPARED_WITH_HELD_RECORD")

    def test_every_record_not_legally_reviewed(self):
        for r in self.recs:
            self.assertEqual(r["axes"]["legal_review"], es.LEGAL_REVIEW)
            self.assertIn("NOT_LEGALLY_REVIEWED", r["display"]["qualifiers"])

    def test_committed_outputs_match_rebuild(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(es.main(["--check"]), 0)

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_every_record_validates(self):
        v = jsonschema.Draft202012Validator(SCHEMA)
        for r in self.recs:
            errs = list(v.iter_errors(r))
            self.assertFalse(errs, (r["provision"], [e.message for e in errs][:3]))

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_schema_rejects_no_issue_for_missing_record(self):
        v = jsonschema.Draft202012Validator(SCHEMA)
        r = json.loads(json.dumps(self.by["r.1"]))
        self.assertEqual(r["display"]["state"], "NOT_VERIFIABLE_RECORD_MISSING")
        r["display"]["state"] = "UNVERIFIED_NO_ISSUE_RECORDED"
        self.assertTrue(list(v.iter_errors(r)))
        r = json.loads(json.dumps(self.by["r.1"]))
        r["display"]["qualifiers"].remove("RECORD_MISSING_NOT_VERIFIABLE")
        self.assertTrue(list(v.iter_errors(r)))
        r = json.loads(json.dumps(self.by["r.1"]))
        r["axes"]["issue_basis"] = "COMPARED_WITH_HELD_RECORD"
        self.assertTrue(list(v.iter_errors(r)))
        r = json.loads(json.dumps(self.by["r.1"]))
        r["axes"]["legal_review"] = "LEGALLY_APPROVED"
        self.assertTrue(list(v.iter_errors(r)))
        held = json.loads(json.dumps(self.by["s.1"]))
        held["axes"]["temporal"] = es.NOT_VERIFIABLE
        self.assertTrue(list(v.iter_errors(held)))


class SchemaAgreesWithCode(unittest.TestCase):
    def test_enums(self):
        ax = SCHEMA["properties"]["axes"]["properties"]
        pairs = {"instrument": es.INSTRUMENT, "record": es.RECORD, "temporal": es.TEMPORAL, "verification": es.VERIFICATION,
                 "issue": es.ISSUE, "issue_basis": es.ISSUE_BASIS, "review": es.REVIEW, "manual": es.MANUAL, "part_one": es.PART_ONE}
        for k, vals in pairs.items():
            self.assertEqual(set(ax[k]["enum"]), set(vals), k)
        self.assertEqual(set(ax["judgments"]["properties"]["state"]["enum"]), set(es.JUDGMENTS))
        sa = ax["source_authenticity"]["properties"]
        self.assertEqual(set(sa["document_authority"]["enum"]), set(es.DOCUMENT_AUTHORITY))
        self.assertEqual(set(sa["carrier_provenance"]["enum"]), set(es.CARRIER_PROVENANCE))
        self.assertEqual(set(sa["copy_fidelity"]["enum"]), set(es.COPY_FIDELITY))
        self.assertEqual(set(sa["amendment_chain_status"]["enum"]), set(es.AMENDMENT_CHAIN))
        disp = SCHEMA["properties"]["display"]["properties"]
        self.assertEqual(set(disp["state"]["enum"]), set(es.DISPLAY_LABELS))
        self.assertEqual(set(disp["qualifiers"]["items"]["enum"]), set(es.QUALIFIERS))

    def test_only_one_label_mentions_no_issue_and_it_is_qualified(self):
        hits = [s for s, l in es.DISPLAY_LABELS.items() if re.search(r"\bno (recorded )?issue\b", l, re.I)]
        self.assertEqual(hits, ["UNVERIFIED_NO_ISSUE_RECORDED"])
        self.assertTrue(es.DISPLAY_LABELS["UNVERIFIED_NO_ISSUE_RECORDED"].startswith("Unverified"))
        self.assertIn("held record", es.DISPLAY_LABELS["UNVERIFIED_NO_ISSUE_RECORDED"])


class FailClosed(unittest.TestCase):
    def test_unknown_values_raise(self):
        with self.assertRaises(es.EvidenceStateError):
            held_axes(record="NO_ISSUE")
        with self.assertRaises(es.EvidenceStateError):
            held_axes(issue="")

    def test_missing_record_cannot_claim_dependent_states(self):
        for ax in ("temporal", "issue_basis", "verification"):
            good = {"temporal": "VERSION_UNRESOLVED", "issue_basis": "COMPARED_WITH_HELD_RECORD",
                    "verification": "RECORD_TEXT_NOT_CHECKED_AGAINST_ISSUED"}[ax]
            with self.assertRaises(es.EvidenceStateError, msg=ax):
                missing_axes(**{ax: good})

    def test_held_record_cannot_say_missing(self):
        with self.assertRaises(es.EvidenceStateError):
            held_axes(issue_basis=es.NOT_VERIFIABLE)

    def test_instrument_not_held_implies_record_missing(self):
        with self.assertRaises(es.EvidenceStateError):
            held_axes(instrument="INSTRUMENT_NOT_HELD")
        ax = missing_axes(instrument="INSTRUMENT_NOT_HELD", source_authenticity=es.UNKNOWN_SOURCE)
        d = es.derive_display(ax)
        self.assertEqual(d["state"], "NOT_VERIFIABLE_RECORD_MISSING")
        self.assertIn("INSTRUMENT_NOT_HELD", d["qualifiers"])

    def test_legal_review_not_recordable(self):
        with self.assertRaises(es.EvidenceStateError):
            held_axes(legal_review="LEGALLY_APPROVED")

    def test_judgment_counts_consistent(self):
        with self.assertRaises(es.EvidenceStateError):
            held_axes(judgments_state="SEARCHED_NONE_FOUND", judgments_files=3)
        with self.assertRaises(es.EvidenceStateError):
            held_axes(judgments_state="MENTIONS_FOUND", judgments_files=0)

    def test_precedence(self):
        self.assertEqual(es.derive_display(missing_axes(issue="P1_CONFLICT_RECORDED"))["state"], "BLOCKED_RECORDED_CONFLICT")
        self.assertIn("RECORD_MISSING_NOT_VERIFIABLE", es.derive_display(missing_axes(issue="ISSUE_RECORDED"))["qualifiers"])
        self.assertEqual(es.derive_display(held_axes(record="PROVISION_OMITTED_OR_REPEALED", issue="P1_CONFLICT_RECORDED"))["state"],
                         "HISTORICAL_PROVISION_OMITTED")
        self.assertEqual(es.derive_display(held_axes())["state"], "UNVERIFIED_NO_ISSUE_RECORDED")

    def test_bad_input_row_raises(self):
        row = dict(rows()[0])
        row["record"] = "RECORD_MISSING"  # but version / basis still claim a held record
        with self.assertRaises(es.EvidenceStateError):
            es.axes_from_fable_row(row)
        row = dict(rows()[0])
        del row["issue"]
        with self.assertRaises(es.EvidenceStateError):
            es.axes_from_fable_row(row)


if __name__ == "__main__":
    unittest.main()
