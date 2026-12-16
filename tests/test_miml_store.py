"""MIML private text store (roadmap C4/M1). Uses SYNTHETIC stand-in text only; never real manual wording."""
import contextlib
import copy
import csv
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
spec = importlib.util.spec_from_file_location("miml_store", ROOT / "tools" / "legal_audit" / "miml_store.py")
S = importlib.util.module_from_spec(spec)
sys.modules["miml_store"] = S
spec.loader.exec_module(S)

SCHEMA = json.loads((ROOT / S.SCHEMA_REL).read_text(encoding="utf-8"))
try:
    import jsonschema  # optional: pinned in requirements.txt, absent on some workstations
except ImportError:  # pragma: no cover
    jsonschema = None

# Synthetic stand-in vocabulary: invented words that occur in no legal text.
SENTINEL = "zorvath quillon brambeth"


def synthetic_text(seed: int, words: int = 400) -> str:
    vocab = ["zorvath", "quillon", "brambeth", "toxendral", "maffick", "ulverine", "presk", "gondrel",
             "vashti", "omberly", "kretch", "lunisk", "parvane", "draffle", "estrom", "wyvelt"]
    out, x = [], seed * 2654435761 % 2**32
    for i in range(words):
        x = (1103515245 * x + 12345) % 2**31
        out.append(vocab[x % len(vocab)])
        if i % 14 == 13:
            out.append("\n")
    return SENTINEL + " " + " ".join(out)


def outside_git_tempdir():
    td = tempfile.TemporaryDirectory(prefix="miml-test-")
    if S.git_root_of(Path(td.name)) is not None:  # pragma: no cover - unusual workstation layout
        td.cleanup()
        raise unittest.SkipTest("system temp directory is inside a Git working tree")
    return td


class Fixture(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.store = S.PrivateTextStore(self.base / "store", create=True)
        self.orig_dir = self.base / "originals"
        self.orig_dir.mkdir()
        self.files = {}
        for i, name in enumerate(["MML 1.doc", "MML 2.pdf"]):
            data = ("SYNTHETIC ORIGINAL %d\n" % i + synthetic_text(i)).encode("utf-8")
            (self.orig_dir / name).write_bytes(data)
            self.files[name] = data
        self.manifest = self.base / "manifest.csv"
        with self.manifest.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["filename", "bytes", "sha256", "source_type", "review_status", "access_marking",
                        "original_file_unchanged", "repository_path"])
            for name, data in self.files.items():
                w.writerow([name, len(data), hashlib.sha256(data).hexdigest(), "manual_user_upload", "UNVERIFIED",
                            "NOT_YET_ASSESSED", "YES", "x"])

    def tearDown(self):
        self.td.cleanup()

    def admit(self):
        recs = S.admit_originals(self.store, self.orig_dir, manifest_path=self.manifest, admitted_from="SYNTHETIC_TEST")
        derived = self.base / "derived.txt"
        derived.write_text("=== DOC_TEXT synthetic ===\n" + synthetic_text(7), encoding="utf-8")
        S.admit_derived(self.store, recs[0]["rendition_id"], derived, tool_versions={"soffice": "test"},
                        locator_format="DOC_LINE")
        return recs


class StoreLocation(Fixture):
    def test_root_inside_repository_refused(self):
        with self.assertRaises(S.StoreRefused):
            S.PrivateTextStore(ROOT / "state" / "miml-store", create=True)
        self.assertFalse((ROOT / "state" / "miml-store").exists())

    def test_root_inside_any_git_tree_refused(self):
        other = self.base / "otherrepo"
        (other / ".git").mkdir(parents=True)
        with self.assertRaises(S.StoreRefused):
            S.PrivateTextStore(other / "deep" / "store", create=True)

    def test_no_store_without_explicit_create(self):
        with self.assertRaises(S.StoreRefused):
            S.PrivateTextStore(self.base / "nothing-here")


class ContentAddressing(Fixture):
    def test_put_and_read_by_hash(self):
        data = synthetic_text(3).encode("utf-8")
        obj = self.store.put_bytes(data)
        self.assertEqual(obj.sha256, hashlib.sha256(data).hexdigest())
        self.assertTrue(self.store.has(obj.sha256))
        self.assertEqual(self.store._read_verified(obj.sha256), data)
        p = self.store._obj_path(obj.sha256)
        self.assertEqual(p.parent.name, obj.sha256[:2])

    def test_duplicate_put_never_overwrites(self):
        data = synthetic_text(4).encode("utf-8")
        a = self.store.put_bytes(data)
        mtime = self.store._obj_path(a.sha256).stat().st_mtime_ns
        b = self.store.put_bytes(data)
        self.assertEqual(a, b)
        self.assertEqual(self.store._obj_path(a.sha256).stat().st_mtime_ns, mtime)

    def test_tampered_object_withheld_without_content_in_message(self):
        data = synthetic_text(5).encode("utf-8")
        obj = self.store.put_bytes(data)
        p = self.store._obj_path(obj.sha256)
        os.chmod(p, 0o600)
        p.write_bytes(data + b" altered")
        with self.assertRaises(S.IntegrityError) as cm:
            self.store._read_verified(obj.sha256)
        self.assertNotIn("zorvath", str(cm.exception))
        self.assertEqual(self.store.verify_all()["objects_bad"], [obj.sha256])

    def test_bad_address_refused(self):
        with self.assertRaises(S.StoreRefused):
            self.store._obj_path("../../etc/passwd")


class Admission(Fixture):
    def test_all_hashes_checked_before_anything_is_stored(self):
        (self.orig_dir / "MML 2.pdf").write_bytes(b"different bytes")
        with self.assertRaises(S.ManifestMismatch) as cm:
            S.admit_originals(self.store, self.orig_dir, manifest_path=self.manifest, admitted_from="SYNTHETIC_TEST")
        self.assertNotIn("zorvath", str(cm.exception))
        self.assertEqual(list(self.store.events()), [])
        self.assertEqual(self.store.verify_all()["objects_ok"], 0)

    def test_missing_original_stops(self):
        (self.orig_dir / "MML 1.doc").unlink()
        with self.assertRaises(S.ManifestMismatch):
            S.admit_originals(self.store, self.orig_dir, manifest_path=self.manifest, admitted_from="SYNTHETIC_TEST")

    def test_admission_records_have_conservative_defaults(self):
        recs = self.admit()
        self.assertEqual(len(recs), 2)
        for r in recs:
            self.assertEqual(S.check_rendition_invariants(r), [])
            self.assertEqual(r["authority"]["document_authority"], "UNVERIFIED_MANUAL")
            self.assertEqual(r["edition"]["edition_authentication"], "NONE")
            self.assertEqual(r["verification"]["authenticity_state"], "UNVERIFIED")
            self.assertEqual(r["access"]["access_marking"], "NOT_YET_ASSESSED")
            self.assertEqual(r["publication"]["mode"], "LOCATOR_ONLY")
            self.assertEqual(r["acquisition"]["integrity_check"], "MANIFEST_MATCH")
            self.assertIs(r["authority"]["may_support_statement_of_law"], False)
            self.assertTrue(self.store.has(r["source"]["sha256"]))

    def test_ledger_and_records_carry_no_wording(self):
        recs = self.admit()
        ledger = (self.store.root / "ledger" / "events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("zorvath", ledger)
        self.assertNotIn("zorvath", json.dumps(recs))
        with self.assertRaises(S.StoreRefused):
            self.store.append_event({"kind": "NOTE", "text": synthetic_text(9)})

    def test_cli_output_has_counts_and_hashes_only(self):
        buf = io.StringIO()
        real = S.load_manifest
        S.load_manifest = lambda path=None: real(self.manifest)
        try:
            with contextlib.redirect_stdout(buf):
                S.admit_originals(self.store, self.orig_dir, manifest_path=self.manifest, admitted_from="SYNTHETIC_TEST")
                rc = S.main(["--root", str(self.store.root), "verify"])
        finally:
            S.load_manifest = real
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn('"manifest_originals_admitted": "2 of 2"', out)
        self.assertNotIn("zorvath", out)


class AccessGate(Fixture):
    def test_matrix(self):
        A, U = S.Role.ADMIN, S.Role.USER
        B, D, M = S.Purpose.LOCAL_BUILD, S.Purpose.DISPLAY, S.Purpose.LOCAL_MODEL_CONTEXT
        P = S.Publication
        expect = {
            (P.LOCATOR_ONLY, A, D): False, (P.LOCATOR_ONLY, U, D): False,
            (P.LOCATOR_ONLY, A, M): False, (P.LOCATOR_ONLY, U, M): False,
            (P.LOCATOR_ONLY, A, B): True, (P.LOCATOR_ONLY, U, B): False,
            (P.TEXT_ADMIN, A, D): True, (P.TEXT_ADMIN, U, D): False, (P.TEXT_ADMIN, U, M): False,
            (P.TEXT_ALL_USERS, A, D): True, (P.TEXT_ALL_USERS, U, D): True, (P.TEXT_ALL_USERS, U, M): True,
            (P.WITHDRAWN, A, B): False, (P.WITHDRAWN, A, D): False, (P.WITHDRAWN, U, D): False,
        }
        for (pub, role, purpose), want in expect.items():
            self.assertEqual(S.may_read_text(role, purpose, pub)[0], want, (pub, role, purpose))

    def test_default_is_locator_only_and_text_needs_decision(self):
        rid = self.admit()[0]["rendition_id"]
        with self.assertRaises(S.AccessDenied) as cm:
            self.store.read_text(rid, role="ADMIN", purpose="DISPLAY")
        self.assertNotIn("zorvath", str(cm.exception))
        self.assertIn("zorvath", self.store.read_text(rid, role="ADMIN", purpose="LOCAL_BUILD"))
        with self.assertRaises(S.AccessDenied):
            self.store.read_text(rid, role="USER", purpose="LOCAL_BUILD")
        with self.assertRaises(S.StateRefused):
            self.store.set_state(rid, "publication", "TEXT_ADMIN", role="ADMIN")
        with self.assertRaises(S.StateRefused):
            self.store.set_state(rid, "publication", "TEXT_ALL_USERS", role="USER", decision_ref="OWNER-DEC-TEST-1")
        self.store.set_state(rid, "publication", "TEXT_ADMIN", role="ADMIN", decision_ref="OWNER-DEC-TEST-1")
        self.assertIn("zorvath", self.store.read_text(rid, role="ADMIN", purpose="DISPLAY"))
        with self.assertRaises(S.AccessDenied):
            self.store.read_text(rid, role="USER", purpose="DISPLAY")

    def test_layer_withdrawal_leaves_no_text_reachable(self):
        rid = self.admit()[0]["rendition_id"]
        self.store.set_state(rid, "publication", "TEXT_ALL_USERS", role="ADMIN", decision_ref="OWNER-DEC-TEST-2")
        self.store.withdraw_layer()
        for role in ("ADMIN", "USER"):
            for purpose in ("DISPLAY", "LOCAL_MODEL_CONTEXT", "LOCAL_BUILD"):
                with self.assertRaises(S.AccessDenied):
                    self.store.read_text(rid, role=role, purpose=purpose)
        # nothing deleted: originals and ledger remain (corrections append)
        self.assertEqual(self.store.verify_all()["objects_bad"], [])
        self.assertGreaterEqual(len(list(self.store.events())), 5)

    def test_tool_cannot_raise_authentication_or_add_current(self):
        rid = self.admit()[0]["rendition_id"]
        for axis, value in (("edition_authentication", "CUSTODIAN_CONFIRMED"),
                            ("authenticity_state", "AUTHENTICATED_BY_RECORDED_DECISION"),
                            ("legal_review", "APPROVED"), ("fidelity", "CURRENT")):
            with self.assertRaises(S.StateRefused):
                self.store.set_state(rid, axis, value, role="ADMIN", decision_ref="OWNER-DEC-TEST-3")


class CommittedRecords(unittest.TestCase):
    def test_eight_records_from_committed_registers(self):
        recs = S.committed_records()
        manifest = S.load_manifest()
        self.assertEqual(len(recs), 8)
        self.assertEqual({r["source"]["sha256"] for r in recs}, {m["sha256"] for m in manifest.values()})
        self.assertEqual(len({r["rendition_id"] for r in recs}), 8)
        self.assertEqual({r["work_id"] for r in recs}, {"mml-work-part1", "mml-work-annotated-typeset",
                                                        "mml-work-annotated-transcription", "mml-work-vol3"})
        for r in recs:
            self.assertEqual(S.check_rendition_invariants(r), [], r["filename_as_supplied"])
            self.assertEqual(r["acquisition"]["admitted_from"], "NOT_YET_ADMITTED")
            self.assertIsNotNone(r["derived"])

    def test_committed_record_file_is_reproducible(self):
        p = ROOT / "legal_knowledge" / "audit_work" / "V3-C4" / "MIML_RENDITION_RECORDS.json"
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")), S.committed_records())


class Schema(unittest.TestCase):
    def test_schema_shape(self):
        self.assertEqual(SCHEMA["x-schema-version"], S.SCHEMA_VERSION)
        self.assertEqual(SCHEMA["properties"]["schema_version"]["const"], S.SCHEMA_VERSION)
        ev = SCHEMA["$defs"]["manual_state_event"]["properties"]["axis"]["enum"]
        self.assertFalse([a for a in ev if "current" in a.lower()])
        rend = SCHEMA["$defs"]["manual_rendition"]["properties"]
        self.assertEqual(rend["authority"]["properties"]["document_authority"]["const"], "UNVERIFIED_MANUAL")
        self.assertIs(rend["authority"]["properties"]["may_support_statement_of_law"]["const"], False)

    @unittest.skipIf(jsonschema is None, "jsonschema not installed (pinned in requirements.txt)")
    def test_records_validate_and_unsafe_variants_fail(self):  # pragma: no cover - depends on environment
        v = jsonschema.Draft202012Validator(SCHEMA)
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        for r in S.committed_records():
            v.validate(r)
        admitted = S.build_rendition_record(filename="MML 2.pdf", sha="a" * 64, size=10, manifest_sha="b" * 64,
                                            admitted_from="SYNTHETIC_TEST", admitted_at="2026-12-07T00:00:00Z", pages=3)
        v.validate(admitted)
        admitted["acquisition"]["integrity_check"] = "NOT_CHECKED"
        self.assertFalse(v.is_valid(admitted))
        good = S.committed_records()[0]
        bad = copy.deepcopy(good)
        bad["acquisition"]["admitted_at"] = "2026-12-07T00:00:00Z"
        self.assertFalse(v.is_valid(bad))
        bad_cases = [
            ("edition", {"edition_authentication": "CUSTODIAN_CONFIRMED", "decision_ref": None}),
            ("publication", {"mode": "TEXT_ALL_USERS", "decision_ref": None}),
            ("verification", {"authenticity_state": "AUTHENTICATED_BY_RECORDED_DECISION", "decision_ref": None}),
        ]
        for key, val in bad_cases:
            bad = copy.deepcopy(good)
            bad[key].update(val)
            self.assertFalse(v.is_valid(bad), key)
        bad = copy.deepcopy(good)
        bad["authority"]["may_support_statement_of_law"] = True
        self.assertFalse(v.is_valid(bad))
        bad = copy.deepcopy(good)
        bad["source"]["manifest_path"] = "C:/Users/someone/manifest.csv"
        self.assertFalse(v.is_valid(bad))
        ev = {"schema_version": "miml-1.0.0", "record_kind": "manual_state_event", "event_id": "mml-ev-0123456789abcdef",
              "subject_id": good["rendition_id"], "axis": "edition_authentication", "value": "CUSTODIAN_CONFIRMED",
              "decision_ref": None, "evidence_ref": None, "set_at": "2026-12-07T00:00:00Z", "set_by_role": "ADMIN",
              "supersedes_event_id": None}
        self.assertFalse(v.is_valid(ev))
        ev.update(value="NONE")
        self.assertTrue(v.is_valid(ev))
        ev.update(axis="fidelity", value="CURRENT")
        self.assertFalse(v.is_valid(ev))


if __name__ == "__main__":
    unittest.main()
