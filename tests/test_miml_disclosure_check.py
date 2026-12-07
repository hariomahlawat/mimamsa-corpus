"""Manual disclosure pre-commit check (R3.5 Q18) and wide scan (R2.5 Q5). SYNTHETIC stand-in text only."""
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
spec = importlib.util.spec_from_file_location("miml_disclosure_check", ROOT / "tools" / "legal_audit" / "miml_disclosure_check.py")
D = importlib.util.module_from_spec(spec)
sys.modules["miml_disclosure_check"] = D
spec.loader.exec_module(D)
S = D.miml_store

from test_miml_store import outside_git_tempdir, synthetic_text  # noqa: E402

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
    """End to end in a throwaway Git repository: the staged version is what is checked."""

    def setUp(self):
        self.td = outside_git_tempdir()
        base = Path(self.td.name)
        self.repo = base / "repo"
        self.repo.mkdir()
        for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                     ["config", "core.autocrlf", "false"]):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)
        self.store = S.PrivateTextStore(base / "store", create=True)
        self.manual_words = uniq_words(3, 200)
        grams, stats = D.build_index([(" ".join(self.manual_words), None)], [], key=KEY)
        D.save_index(self.store.root / D.INDEX_NAME, grams, KEY, stats, [])

    def tearDown(self):
        self.td.cleanup()

    def stage(self, name, text):
        (self.repo / name).write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", name], check=True, capture_output=True)

    def check(self, *extra, root=True):
        argv = (["--root", str(self.store.root)] if root else []) + ["check", "--staged", "--repo", str(self.repo), *extra]
        env_before = os.environ.pop(S.STORE_ENV, None)
        try:
            return D.main(argv)
        finally:
            if env_before is not None:
                os.environ[S.STORE_ENV] = env_before

    def test_passage_fails_sentence_passes(self):
        self.stage("ok.md", "notes\n" + " ".join(self.manual_words[0:39]) + "\n")
        self.assertEqual(self.check(), 0)
        self.stage("bad.md", "notes\n" + " ".join(self.manual_words[50:90]) + "\n")
        self.assertEqual(self.check(), 1)

    def test_working_tree_fix_without_restaging_still_fails(self):
        self.stage("bad.md", " ".join(self.manual_words[50:95]))
        (self.repo / "bad.md").write_text("cleaned in the working tree only", encoding="utf-8")
        self.assertEqual(self.check(), 1)

    def test_missing_index_skips_or_fails_closed(self):
        self.stage("bad.md", " ".join(self.manual_words[50:95]))
        self.assertEqual(self.check(root=False), 0)
        self.assertEqual(self.check("--require-index", root=False), 2)

    def test_allow_region_is_opt_in(self):
        pages = ["\n".join(uniq_words(i, 60)) for i in range(1, 300)]
        grams = D.manual_grams("\f".join(pages), KEY, D.TYPESET_SHA)
        D.save_index(self.store.root / D.INDEX_NAME, grams, KEY, {}, [])
        self.stage("form.csv", " ".join(pages[250 - 1].split()[:45]))  # appendix-forms page
        self.assertEqual(self.check(), 1)
        self.assertEqual(self.check("--allow-region", "APPENDIX_FORMS"), 0)
        self.stage("body.csv", " ".join(pages[10].split()[:45]))       # body page still fails
        self.assertEqual(self.check("--allow-region", "APPENDIX_FORMS"), 1)

    def test_rev_scan_with_provenance(self):
        self.stage("bad.md", " ".join(self.manual_words[0:45]))
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "synthetic"], check=True, capture_output=True)
        out = Path(self.td.name) / "report.json"
        rc = D.main(["--root", str(self.store.root), "check", "--rev", "HEAD", "--repo", str(self.repo),
                     "--provenance", "--out", str(out)])
        self.assertEqual(rc, 1)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["files_by_class"], {"PASSAGE": 1})
        self.assertIn("synthetic", rep["files"][0]["added_by_commit"])
        self.assertNotIn(self.manual_words[5], out.read_text(encoding="utf-8"))


class HookFile(unittest.TestCase):
    def test_hook_present_and_not_auto_installed(self):
        hook = (ROOT / "scripts" / "hooks" / "miml-pre-commit").read_text(encoding="utf-8")
        self.assertIn("check --staged", hook)
        self.assertIn("NOT installed automatically", hook)


if __name__ == "__main__":
    unittest.main()
