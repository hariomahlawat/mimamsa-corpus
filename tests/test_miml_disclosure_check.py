"""Manual disclosure pre-commit check (R3.5 Q18) and wide scan (R2.5 Q5). SYNTHETIC stand-in text only."""
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
spec = importlib.util.spec_from_file_location("miml_disclosure_check", ROOT / "tools" / "legal_audit" / "miml_disclosure_check.py")
D = importlib.util.module_from_spec(spec)
sys.modules["miml_disclosure_check"] = D
spec.loader.exec_module(D)
S = D.miml_store

from test_miml_store import outside_git_tempdir, synthetic_text  # noqa: E402,F401
import miml_synthetic as M  # noqa: E402

P = D.miml_index_pin

KEY = b"d" * 32
SYN = ("zorvath quillon brambeth toxendral maffick ulverine presk gondrel vashti omberly kretch lunisk parvane draffle "
       "estrom wyvelt").split()


def uniq_words(seed: int, n: int) -> list[str]:
    """Distinct synthetic tokens so every 9-gram is unique (no accidental repeats)."""
    return [f"{SYN[(seed + i) % len(SYN)]}{seed}x{i}" for i in range(n)]


class Index(unittest.TestCase):
    def setUp(self):
        self.manual_words = uniq_words(1, 300)
        self.public_words = self.manual_words[100:160]  # the manual "reprints" 60 words of a public statute
        self.grams, self.stats = D.build_index([(" ".join(self.manual_words), None)],
                                               [("ACT_FULL_TEXT", " ".join(self.public_words))], key=KEY)

    def run_of(self, start, length):
        return " ".join(self.manual_words[start:start + length])

    def test_public_wording_removed(self):
        self.assertEqual(self.stats["manual_9grams"], 292)
        self.assertEqual(self.stats["removed_by_public_class"], {"ACT_FULL_TEXT": 52})
        self.assertIsNone(D.scan_text("statute.md", " ".join(self.public_words), self.grams, KEY))

    def test_classes_and_fail_threshold(self):
        cases = {8: None, 9: "SHORT", 14: "SHORT", 15: "SENTENCE", 39: "SENTENCE", 40: "PASSAGE", 55: "PASSAGE"}
        for length, want in cases.items():
            r = D.scan_text("f.md", "intro words here\n" + self.run_of(200, length) + "\nend", self.grams, KEY)
            self.assertEqual(r and r["class"], want, length)
            if r:
                self.assertEqual(r["longest_run"], length)

    def test_runs_split_by_public_wording_do_not_join(self):
        # 40 manual words that straddle the public block: after subtraction, the surviving run is shorter.
        r = D.scan_text("f.md", self.run_of(80, 40), self.grams, KEY)
        self.assertLess(r["longest_run"], 40)

    def test_report_never_carries_words(self):
        r = D.scan([("a.md", self.run_of(10, 60).encode())], self.grams, KEY)
        blob = json.dumps(D.summary(r, 1, 40)) + json.dumps(r)
        for w in self.manual_words[10:70]:
            self.assertNotIn(w, blob)
        self.assertEqual(D.summary(r, 1, 40)["failing"], ["a.md"])

    def test_region_tags_from_typeset_pages(self):
        pages = ["p%d %s" % (i, " ".join(uniq_words(i, 12))) for i in range(1, 341)]
        g = D.manual_grams("\f".join(pages), KEY, D.TYPESET_SHA)
        self.assertEqual(set(g.values()), {"BODY", "APPENDIX_FORMS", "GENERAL_INDEX"})
        r = D.scan_text("forms.csv", pages[250 - 1], g, KEY)
        self.assertEqual(set(r["regions"]), {"APPENDIX_FORMS"})

    def test_index_roundtrip_and_location(self):
        td = outside_git_tempdir()
        try:
            p = Path(td.name) / D.INDEX_NAME
            D.save_index(p, self.grams, KEY, self.stats, ["synthetic"])
            g2, k2 = D.load_index(p)
            self.assertEqual((g2, k2), (self.grams, KEY))
            self.assertNotIn(self.manual_words[0], p.read_text(encoding="utf-8"))
        finally:
            td.cleanup()
        with self.assertRaises(S.StoreRefused):
            D.save_index(ROOT / "state" / D.INDEX_NAME, self.grams, KEY, self.stats, [])


class PreCommit(unittest.TestCase):
    """End to end in a throwaway Git repository: the staged version is what is checked. The index is built,
    attested and pinned in a SYNTHETIC store (tests/miml_synthetic.py)."""

    def setUp(self):
        self.td = outside_git_tempdir()
        base = Path(self.td.name)
        self.repo = base / "repo"
        self.repo.mkdir()
        for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                     ["config", "core.autocrlf", "false"]):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)
        self.manual_words = uniq_words(3, 200)
        self.syn = M.make_store(base, self.manual_words)
        self.store = self.syn["store"]

    def tearDown(self):
        self.td.cleanup()

    def stage(self, name, text):
        (self.repo / name).write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", name], check=True, capture_output=True)

    def check(self, *extra, root=True, pin=True):
        argv = ((["--root", str(self.store.root)] if root else []) + ["check", "--staged", "--repo", str(self.repo)]
                + (["--pin", str(self.syn["pin"])] if pin else []) + list(extra))
        env_before = {k: os.environ.pop(k, None) for k in (S.STORE_ENV, P.PIN_ENV)}
        try:
            return D.main(argv)
        finally:
            for k, v in env_before.items():
                if v is not None:
                    os.environ[k] = v

    def test_passage_fails_sentence_passes(self):
        self.stage("ok.md", "notes\n" + " ".join(self.manual_words[0:39]) + "\n")
        self.assertEqual(self.check(), 0)
        self.stage("bad.md", "notes\n" + " ".join(self.manual_words[50:90]) + "\n")
        self.assertEqual(self.check(), 1)

    def test_working_tree_fix_without_restaging_still_fails(self):
        self.stage("bad.md", " ".join(self.manual_words[50:95]))
        (self.repo / "bad.md").write_text("cleaned in the working tree only", encoding="utf-8")
        self.assertEqual(self.check(), 1)

    def test_missing_index_fails_closed_with_or_without_require_index(self):
        # V3A-05 adverse case 1: an absent index never returns 0 (it used to by default).
        self.stage("bad.md", " ".join(self.manual_words[50:95]))
        self.assertEqual(self.check(root=False), 2)
        self.assertEqual(self.check("--require-index", root=False), 2)
        self.assertEqual(self.check("--diagnostic", root=False), 2)

    def test_allow_region_is_diagnostic_only(self):
        # No blanket regional exemption (owner 2026-12-08): --allow-region never yields a pass.
        self.stage("ok.md", "nothing manual here at all\n")
        self.assertEqual(self.check(), 0)
        self.assertEqual(self.check("--allow-region", "APPENDIX_FORMS"), 3)
        self.stage("bad.md", " ".join(self.manual_words[50:95]))   # BODY region still fails
        self.assertEqual(self.check("--allow-region", "APPENDIX_FORMS"), 1)

    def test_raised_threshold_is_diagnostic_only(self):
        self.stage("bad.md", " ".join(self.manual_words[50:95]))
        self.assertEqual(self.check("--fail-at", "60"), 3)

    def test_rev_scan_with_provenance(self):
        self.stage("bad.md", " ".join(self.manual_words[0:45]))
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "synthetic"], check=True, capture_output=True)
        out = Path(self.td.name) / "report.json"
        rc = D.main(["--root", str(self.store.root), "check", "--rev", "HEAD", "--repo", str(self.repo),
                     "--pin", str(self.syn["pin"]), "--provenance", "--out", str(out)])
        self.assertEqual(rc, 1)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["summary"]["files_by_class"], {"PASSAGE": 1})
        self.assertEqual(rep["gate"], "FAIL")
        self.assertIn("synthetic", rep["files"][0]["added_by_commit"])
        self.assertNotIn(self.manual_words[5], out.read_text(encoding="utf-8"))

    def test_staged_archive_member_is_scanned(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("inner/fixture.txt", " ".join(self.manual_words[100:150]))
        (self.repo / "fixture.zip").write_bytes(buf.getvalue())
        subprocess.run(["git", "-C", str(self.repo), "add", "fixture.zip"], check=True, capture_output=True)
        self.assertEqual(self.check(), 1)


class StrictIndexV3A05(unittest.TestCase):
    """V3A-05: the index must be the pinned, attested one, with non-zero coverage, before anything is scanned."""

    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.manual_words = uniq_words(5, 200)
        self.syn = M.make_store(self.base, self.manual_words)
        self.root = self.syn["root"]
        self.clean = self.base / "clean.md"
        self.clean.write_text("nothing from the manual\n", encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def run_check(self, pin=None):
        env_before = {k: os.environ.pop(k, None) for k in (S.STORE_ENV, P.PIN_ENV)}
        try:
            return D.main(["--root", str(self.root), "check", "--paths", str(self.clean), "--pin", str(pin or self.syn["pin"])])
        finally:
            for k, v in env_before.items():
                if v is not None:
                    os.environ[k] = v

    def test_baseline_passes(self):
        self.assertEqual(self.run_check(), 0)

    def test_empty_index_with_empty_key_refused(self):
        # V3A-05 adverse case 2: an empty, syntactically valid index with an empty key used to be ACCEPTED in strict mode.
        (self.root / D.INDEX_NAME).write_text(json.dumps({"format": D.INDEX_FORMAT, "n": 9, "key_hex": "", "stats": {},
                                                          "public_sets": [], "grams_by_region": {}}), encoding="utf-8")
        self.assertEqual(self.run_check(), 2)
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_KEY_INVALID")

    def test_empty_index_with_valid_key_refused(self):
        (self.root / D.INDEX_NAME).write_text(json.dumps({"format": D.INDEX_FORMAT, "n": 9, "key_hex": "ab" * 32,
                                                          "stats": {}, "public_sets": [], "grams_by_region": {}}), encoding="utf-8")
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_INDEX_HASH_MISMATCH")
        with self.assertRaises(P.IndexUnverified):
            D.load_index(self.root / D.INDEX_NAME)   # even unpinned diagnostics refuse an empty index

    def test_wrong_index_with_its_own_manifest_refused_by_pin(self):
        # Someone rebuilds a different (e.g. empty-coverage or other-store) index and writes a matching manifest:
        # the committed pin still names the original manifest.
        other = uniq_words(77, 120)
        grams, stats = D.build_index([(" ".join(other), None)], [], key=b"z" * 32)
        D.save_index(self.root / D.INDEX_NAME, grams, b"z" * 32, stats, [])
        m = P.make_manifest("disclosure_index", artifact_bytes=(self.root / D.INDEX_NAME).read_bytes(), key=b"z" * 32, n=9,
                            inventory=P.source_inventory(self.syn["store"]), entries=len(grams), per_rendition=None,
                            attestation="BUILT_BY_TOOL", public_inventory=[])
        P.write_manifest(self.root, m)
        self.assertEqual(self.run_check(), 2)
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_PIN_MISMATCH")

    def test_swapped_key_refused(self):
        d = json.loads((self.root / D.INDEX_NAME).read_text(encoding="utf-8"))
        d["key_hex"] = "cd" * 32
        data = json.dumps(d).encode()
        (self.root / D.INDEX_NAME).write_bytes(data)
        m = json.loads((self.root / P.manifest_name("disclosure_index")).read_text(encoding="utf-8"))
        m["artifact_sha256"] = hashlib.sha256(data).hexdigest()    # hash re-recorded, key commitment kept
        _, msha = P.write_manifest(self.root, m)
        M.write_pin(self.syn["pin"], {**self.syn["pins"], "disclosure_index": {**self.syn["pins"]["disclosure_index"], "manifest_sha256": msha}})
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_KEY_MISMATCH")

    def test_missing_pin_and_missing_manifest_refused(self):
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.base / "no-such-pin.json")
        self.assertEqual(cm.exception.code, "MIML_PIN_MISSING")
        (self.root / P.manifest_name("disclosure_index")).unlink()
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_MANIFEST_MISSING")

    def test_source_inventory_change_refused(self):
        # A rendition admitted after the index was built is not covered: the index no longer proves coverage.
        derived = self.base / "derived2.txt"
        derived.write_text(" ".join(uniq_words(8, 100)), encoding="utf-8")
        rid = next(iter(self.syn["store"].renditions()))
        S.admit_derived(self.syn["store"], rid, derived, tool_versions={"t": "synthetic"}, locator_format="DOC_LINE")
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_SOURCE_INVENTORY_MISMATCH")

    def test_zero_coverage_manifest_refused(self):
        m = json.loads((self.root / P.manifest_name("disclosure_index")).read_text(encoding="utf-8"))
        m["coverage"]["per_rendition_entries"] = {k: 0 for k in m["coverage"]["per_rendition_entries"]}
        _, msha = P.write_manifest(self.root, m)
        M.write_pin(self.syn["pin"], {**self.syn["pins"], "disclosure_index": {**self.syn["pins"]["disclosure_index"], "manifest_sha256": msha}})
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(self.root, "disclosure_index", pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_NO_COVERAGE")

    def test_build_refuses_store_without_manual(self):
        td2 = outside_git_tempdir()
        try:
            empty = S.PrivateTextStore(Path(td2.name) / "store", create=True)
            with self.assertRaises(P.IndexUnverified) as cm:
                D.build_and_attest(empty, [], register=P.load_restricted(self.syn["register"]))
            self.assertEqual(cm.exception.code, "MIML_NO_COVERAGE")
        finally:
            td2.cleanup()

    def test_diagnostic_never_exits_zero(self):
        (self.root / P.manifest_name("disclosure_index")).unlink()
        env_before = os.environ.pop(S.STORE_ENV, None)
        try:
            rc = D.main(["--root", str(self.root), "check", "--paths", str(self.clean), "--pin", str(self.syn["pin"]), "--diagnostic"])
        finally:
            if env_before is not None:
                os.environ[S.STORE_ENV] = env_before
        self.assertEqual(rc, 3)


class PublicSetRulesV3A05(unittest.TestCase):
    """Restricted-register items and undocumented-provenance copies never enter the public comparison set."""

    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def register_for(self, text: str, doc_id: str = "rm-synthetic-001") -> Path:
        p = self.base / "reg.json"
        p.write_text(json.dumps({"schema_version": 1, "purpose": "synthetic", "items": [{
            "restriction_id": "RM-SYN", "doc_id": doc_id, "source_sha256": "0" * 64, "hosted_paths": [],
            "derived_sha256": [hashlib.sha256(text.encode("utf-8")).hexdigest()]}]}), encoding="utf-8")
        return p

    def test_build_excludes_restricted_item_and_counts_it(self):
        manual = uniq_words(9, 200)
        restricted_text = " ".join(manual[20:80])      # a restricted text that overlaps the manual
        reg = self.register_for(restricted_text)
        syn = M.make_store(self.base, manual, public_texts={"act-ok.txt": "plain public words only",
                                                            "restricted.txt": restricted_text}, register=reg)
        m = json.loads((syn["root"] / P.manifest_name("disclosure_index")).read_text(encoding="utf-8"))
        self.assertEqual(m["public_set"]["excluded"], {"RESTRICTED_REGISTER": 1})
        self.assertEqual([r[1] for r in m["public_inventory"]], ["public/act-ok.txt"])
        # the restricted wording was NOT subtracted: it still counts as manual wording
        self.assertEqual(m["coverage"]["surviving_9grams"], m["coverage"]["manual_9grams"])
        P.verify(syn["root"], "disclosure_index", pin=syn["pin"], restricted_register=reg)

    def test_index_built_with_restricted_item_in_public_set_refused(self):
        # Coordinator request 2026-12-09: an index whose public set holds a restricted item is refused.
        manual = uniq_words(10, 200)
        restricted_text = " ".join(manual[20:80])
        syn = M.make_store(self.base, manual, public_texts={"act-ok.txt": "plain words", "held-x.txt": restricted_text})
        reg = self.register_for(restricted_text)        # the register now lists that held text
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(syn["root"], "disclosure_index", pin=syn["pin"], restricted_register=reg)
        self.assertEqual(cm.exception.code, "MIML_RESTRICTED_IN_PUBLIC_SET")
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(syn["root"], "fingerprints", pin=syn["pin"], restricted_register=reg)
        self.assertEqual(cm.exception.code, "MIML_RESTRICTED_IN_PUBLIC_SET")
        reg_by_id = self.register_for("unrelated", doc_id="held-x")   # matched by doc_id too
        with self.assertRaises(P.IndexUnverified):
            P.verify(syn["root"], "disclosure_index", pin=syn["pin"], restricted_register=reg_by_id)

    def test_attest_refuses_restricted_or_undocumented_public_rows(self):
        manual = uniq_words(11, 200)
        syn = M.make_store(self.base, manual)
        tsv = self.base / "set.tsv"
        for cls, path, sha, code in (("C5_PROVENANCE_UNDOCUMENTED_X", "<P>/a.txt", "1" * 64, "MIML_EXCLUDED_CLASS_IN_PUBLIC_SET"),
                                     ("JUDGMENT", "<P>/b.txt", hashlib.sha256(b"r").hexdigest(), "MIML_RESTRICTED_IN_PUBLIC_SET")):
            tsv.write_text(f"class\tpath\tsha256\tbytes\tprovenance\n{cls}\t{path}\t{sha}\t1\t{{}}\n", encoding="utf-8")
            with self.assertRaises(P.IndexUnverified) as cm:
                P.attest(syn["root"], "disclosure_index", tsv, restricted_register=self.register_for("r"))
            self.assertEqual(cm.exception.code, code)

    def test_unrecorded_public_set_refused(self):
        manual = uniq_words(12, 200)
        syn = M.make_store(self.base, manual)
        m = json.loads((syn["root"] / P.manifest_name("fingerprints")).read_text(encoding="utf-8"))
        m["public_inventory"] = None
        _, msha = P.write_manifest(syn["root"], m)
        M.write_pin(syn["pin"], {**syn["pins"], "fingerprints": {**syn["pins"]["fingerprints"], "manifest_sha256": msha}})
        with self.assertRaises(P.IndexUnverified) as cm:
            P.verify(syn["root"], "fingerprints", pin=syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_PUBLIC_INVENTORY_UNRECORDED")


class HookFile(unittest.TestCase):
    def test_hook_present_not_auto_installed_and_strict(self):
        hook = (ROOT / "scripts" / "hooks" / "miml-pre-commit").read_text(encoding="utf-8")
        self.assertIn("check --staged", hook)
        self.assertIn("NOT installed automatically", hook)
        self.assertNotIn("MIML_REQUIRE_INDEX", hook)     # no opt-in strictness: strict is the only mode
        self.assertNotIn("--allow-region", hook)


if __name__ == "__main__":
    unittest.main()

