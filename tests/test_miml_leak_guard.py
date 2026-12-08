"""Manual-wording leak guard (roadmap C4, directive M4). SYNTHETIC stand-in text only."""
import importlib.util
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
        fp = Path(os.environ[S.STORE_ENV]) / "fingerprints.json"
        if not fp.exists():
            self.skipTest("fingerprints not built (run miml_leak_guard.py build)")
        fps, key, n = G.load_fingerprints(fp)
        findings = G.scan(G.tracked_files(ROOT), base=ROOT, fps=fps, key=key, n=n)
        self.assertEqual([str(f) for f in findings], [])


if __name__ == "__main__":
    unittest.main()
