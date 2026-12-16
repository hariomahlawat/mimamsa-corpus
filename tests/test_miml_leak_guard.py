"""Manual-wording leak guard (roadmap C4, directive M4). SYNTHETIC stand-in text only."""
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
spec = importlib.util.spec_from_file_location("miml_leak_guard", ROOT / "tools" / "legal_audit" / "miml_leak_guard.py")
G = importlib.util.module_from_spec(spec)
sys.modules["miml_leak_guard"] = G
spec.loader.exec_module(G)
S = G.miml_store

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_miml_store import synthetic_text, outside_git_tempdir  # noqa: E402
import miml_synthetic as M  # noqa: E402

KEY = b"k" * 32
PUBLIC = ("whereas the synthetic statute of placeholders provides that every placeholder officer shall "
          "record each placeholder event in the placeholder register without delay")


class Fingerprints(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        # Synthetic "manual" that reproduces the synthetic public statute (as the real manual reproduces the Act).
        self.manual = synthetic_text(11, 600) + "\n" + PUBLIC + "\n" + synthetic_text(12, 300)
        self.fps = G.build_fingerprints([self.manual], [PUBLIC], key=KEY)

    def tearDown(self):
        self.td.cleanup()

    def write(self, name, text):
        p = self.base / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_leaked_passage_found_without_printing_words(self):
        words = self.manual.split()
        leak = " ".join(words[100:118])
        p = self.write("notes.md", "# Notes\n\nSome project words here.\n" + leak + "\n")
        f = G.scan([p], base=self.base, fps=self.fps, key=KEY, manual_hashes=set())
        self.assertTrue(f)
        self.assertEqual(f[0].check, "MANUAL_SHINGLE")
        self.assertEqual(f[0].path, "notes.md")
        self.assertEqual(f[0].line, 4)
        for item in f:
            for w in ("zorvath", "quillon", "toxendral", "maffick"):
                self.assertNotIn(w, str(item))

    def test_leak_split_across_lines_found(self):
        words = self.manual.split()
        p = self.write("fixture.txt", "intro\n%s\n%s\n" % (" ".join(words[200:207]), " ".join(words[207:216])))
        self.assertTrue(G.scan([p], base=self.base, fps=self.fps, key=KEY, manual_hashes=set()))

    def test_public_statute_text_short_heading_and_clean_text_pass(self):
        heading = " ".join(self.manual.split()[300:308])[:60]
        p1 = self.write("statute.txt", "Section 9.\n" + PUBLIC + "\n")
        p2 = self.write("headings.csv", "unit,heading_60\nmml:aa:s9:n1,%s\n" % heading)
        p3 = self.write("clean.py", "def f():\n    return 'nothing manual here at all in this file today'\n")
        self.assertEqual(G.scan([p1, p2, p3], base=self.base, fps=self.fps, key=KEY, manual_hashes=set()), [])

    def test_fingerprint_file_must_stay_outside_git(self):
        with self.assertRaises(S.StoreRefused):
            G.save_fingerprints(ROOT / "state" / "fp.json", self.fps, key=KEY, n=G.DEFAULT_N)
        self.assertFalse((ROOT / "state" / "fp.json").exists())
        out = self.base / "fp.json"
        G.save_fingerprints(out, self.fps, key=KEY, n=G.DEFAULT_N)
        fps, key, n = G.load_fingerprints(out)
        self.assertEqual((fps, key, n), (self.fps, KEY, G.DEFAULT_N))
        self.assertNotIn("zorvath", out.read_text(encoding="utf-8"))

    def test_extra_directories_such_as_logs_are_scanned(self):
        logs = self.base / "logs"
        logs.mkdir()
        (logs / "app.log").write_text("INFO served\nDEBUG ctx=" + " ".join(self.manual.split()[50:70]) + "\n", encoding="utf-8")
        f = G.scan(list(G.iter_dir(logs)), base=self.base, fps=self.fps, key=KEY, manual_hashes=set())
        self.assertEqual([x.path for x in f][:1], ["logs/app.log"])


class Structural(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_derived_layouts_detected(self):
        doc = "=== DOC_TEXT (no pages; locator = LINE n) file=MML synthetic ===\n" + "".join(
            f"L{i:05d}| {w}\n" for i, w in enumerate(synthetic_text(1, 60).split()[:40], 1))
        pdf = "".join(f"=== PDF_PAGE {i} / file=MML synthetic.pdf ===\n{synthetic_text(i, 30)}\n" for i in range(1, 4))
        (self.base / "a.txt").write_text(doc, encoding="utf-8")
        (self.base / "b.txt").write_text(pdf, encoding="utf-8")
        f = G.scan([self.base / "a.txt", self.base / "b.txt"], base=self.base, manual_hashes=set())
        self.assertEqual({x.path for x in f}, {"a.txt", "b.txt"})
        self.assertTrue(all(x.check == "DERIVED_LAYOUT" for x in f))

    def test_documentation_of_the_locator_format_is_not_a_finding(self):
        (self.base / "doc.md").write_text("PDF: `=== PDF_PAGE n / file=<name> ===`\nDOC: `Lnnnnn| text`, e.g. L00110\n",
                                          encoding="utf-8")
        self.assertEqual(G.scan([self.base / "doc.md"], base=self.base, manual_hashes=set()), [])

    def test_copied_original_detected_by_hash(self):
        data = b"%PDF-1.7 synthetic stand-in bytes \x00\x01"
        (self.base / "copy.bin").write_bytes(data)
        f = G.scan([self.base / "copy.bin"], base=self.base, manual_hashes={S.sha256_bytes(data)})
        self.assertEqual([x.check for x in f], ["MANUAL_FILE_COPY"])

    def test_known_hashes_cover_eight_originals_and_derived(self):
        self.assertGreaterEqual(len(G.known_manual_hashes()), 16)


class RepositoryGuard(unittest.TestCase):
    """The real guard: every tracked file in this repository."""

    def test_no_derived_manual_layout_or_file_copy_is_tracked(self):
        findings = G.scan(G.tracked_files(ROOT), base=ROOT)
        self.assertEqual([str(f) for f in findings], [])

    @unittest.skipUnless(os.environ.get(S.STORE_ENV), f"{S.STORE_ENV} not set: fingerprint scan needs the private store")
    def test_no_manual_shingle_in_tracked_files(self):  # pragma: no cover - private environment only
        try:
            v = G.miml_index_pin.verify(os.environ[S.STORE_ENV], "fingerprints")
        except G.miml_index_pin.IndexUnverified as exc:
            self.fail(f"fingerprints not verified against the pin: {exc.code}")   # V3A-05: never a silent skip
        findings = G.scan(G.tracked_files(ROOT), base=ROOT, fps=set(v["parsed"]["fingerprints"]), key=v["key"],
                          n=int(v["parsed"]["n"]))
        self.assertEqual([str(f) for f in findings], [])


class StrictFingerprintsV3A05(unittest.TestCase):
    """V3A-05: the 12-word residue file obeys the same no-empty / no-wrong-index rule as the 9-word index."""

    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.manual_words = M.uniq_words(21, 220, prefix=M.CANARY_PREFIX)
        self.syn = M.make_store(self.base, self.manual_words)
        self.root = self.syn["root"]
        self.extra = self.base / "out"
        self.extra.mkdir()
        (self.extra / "clean.log").write_text("INFO nothing from the manual\n", encoding="utf-8")

    def tearDown(self):
        self.td.cleanup()

    def cli(self, *extra):
        env_before = {k: os.environ.pop(k, None) for k in (S.STORE_ENV, G.miml_index_pin.PIN_ENV)}
        try:
            return G.main(["--root", str(self.root), "scan", "--repo", str(self.base), "--no-tracked",
                           "--extra", str(self.extra), "--pin", str(self.syn["pin"]), *extra])
        finally:
            for k, v in env_before.items():
                if v is not None:
                    os.environ[k] = v

    def test_baseline_pass_and_canary_fail(self):
        self.assertEqual(self.cli(), 0)
        (self.extra / "app.log").write_text("DEBUG " + " ".join(self.manual_words[30:44]) + "\n", encoding="utf-8")
        self.assertEqual(self.cli(), 1)

    def test_empty_fingerprints_with_empty_key_refused(self):
        (self.root / "fingerprints.json").write_text(json.dumps({"format": G.FP_FORMAT, "n": 12, "key_hex": "",
                                                                  "fingerprints": []}), encoding="utf-8")
        self.assertEqual(self.cli(), 2)
        with self.assertRaises(G.miml_index_pin.IndexUnverified):
            G.load_fingerprints(self.root / "fingerprints.json")

    def test_empty_fingerprints_with_valid_key_refused(self):
        (self.root / "fingerprints.json").write_text(json.dumps({"format": G.FP_FORMAT, "n": 12, "key_hex": "ab" * 32,
                                                                  "fingerprints": []}), encoding="utf-8")
        self.assertEqual(self.cli(), 2)
        with self.assertRaises(G.miml_index_pin.IndexUnverified) as cm:
            G.load_fingerprints(self.root / "fingerprints.json")
        self.assertEqual(cm.exception.code, "MIML_NO_COVERAGE")

    def test_wrong_window_refused(self):
        with self.assertRaises(G.miml_index_pin.IndexUnverified):
            G.build_and_attest(self.syn["store"], [self.syn["public"]], n=40,
                               register=G.miml_index_pin.load_restricted(self.syn["register"]))

    def test_no_store_and_structural_only_are_not_a_pass(self):
        env_before = os.environ.pop(S.STORE_ENV, None)
        try:
            self.assertEqual(G.main(["scan", "--repo", str(self.base), "--no-tracked", "--extra", str(self.extra)]), 2)
            self.assertEqual(G.main(["scan", "--repo", str(self.base), "--no-tracked", "--extra", str(self.extra),
                                     "--structural-only"]), 3)
        finally:
            if env_before is not None:
                os.environ[S.STORE_ENV] = env_before


class OutputSurfacesV3A05(unittest.TestCase):
    """Safe synthetic canaries (invented words, synthetic store) planted in every public output surface: logs,
    fixtures, release archives/bundles (zip, tar.gz, nested), exports (gzip, SQLite text) must all be found."""

    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.words = M.uniq_words(31, 260, prefix=M.CANARY_PREFIX)
        self.syn = M.make_store(self.base, self.words)
        v = G.miml_index_pin.verify(self.syn["root"], "fingerprints", pin=self.syn["pin"])
        self.fps, self.key = set(v["parsed"]["fingerprints"]), v["key"]
        self.canary = " ".join(self.words[60:110])        # 50 words: over both the 12-word and 40-word limits
        self.out = self.base / "surfaces"
        self.out.mkdir()

    def tearDown(self):
        self.td.cleanup()

    def found(self, p: Path) -> list:
        return [f for f in G.scan([p], base=self.out, fps=self.fps, key=self.key, manual_hashes=set())
                if f.check == "MANUAL_SHINGLE"]

    def test_every_surface(self):
        import gzip
        import sqlite3
        import tarfile
        import zipfile
        surfaces = {}
        p = self.out / "logs" / "server.log"
        p.parent.mkdir()
        p.write_text("INFO start\nDEBUG prompt=" + self.canary + "\n", encoding="utf-8")
        surfaces["log"] = p
        p = self.out / "fixtures" / "case.json"
        p.parent.mkdir()
        p.write_text(json.dumps({"q": "x", "context": self.canary}), encoding="utf-8")
        surfaces["fixture"] = p
        p = self.out / "bundle.zip"
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("data/documents.jsonl", json.dumps({"text": self.canary}) + "\n")
        surfaces["zip"] = p
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("deep/notes.md", self.canary)
        p = self.out / "release.tar.gz"
        with tarfile.open(p, "w:gz") as tf:
            ti = tarfile.TarInfo("release/inner.zip")
            ti.size = len(inner.getvalue())
            tf.addfile(ti, io.BytesIO(inner.getvalue()))
        surfaces["nested tar.gz > zip"] = p
        p = self.out / "export.csv.gz"
        p.write_bytes(gzip.compress(("id,text\n1," + self.canary + "\n").encode("utf-8")))
        surfaces["gzip export"] = p
        p = self.out / "text.sqlite"
        con = sqlite3.connect(p)
        con.execute("CREATE TABLE passages (id INTEGER, body TEXT)")
        con.execute("INSERT INTO passages VALUES (1, ?)", (self.canary,))
        con.commit()
        con.close()
        surfaces["sqlite"] = p
        for label, path in surfaces.items():
            got = self.found(path)
            self.assertTrue(got, label)
            for f in got:
                self.assertNotIn(self.words[70], str(f))     # locations and ids only, never words
        self.assertIn("!", self.found(surfaces["nested tar.gz > zip"])[0].path)

    def test_unscanned_binary_is_counted_not_passed(self):
        p = self.out / "scan.pdf"
        p.write_bytes(b"%PDF-1.7\n\x00\x01binary")
        uns = {}
        self.assertEqual(G.scan([p], base=self.out, fps=self.fps, key=self.key, manual_hashes=set(), unscanned=uns), [])
        self.assertEqual(uns, {"binary.pdf": 1})


if __name__ == "__main__":
    unittest.main()

