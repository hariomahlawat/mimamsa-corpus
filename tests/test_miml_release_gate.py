"""V3A-05 release gate (tools/legal_audit/miml_release_gate.py). Synthetic store and synthetic canary words only."""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_release_gate as R  # noqa: E402
import miml_synthetic as M  # noqa: E402
from test_miml_store import outside_git_tempdir  # noqa: E402

S, P = R.miml_store, R.P


class ReleaseGate(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.base = Path(self.td.name)
        self.words = M.uniq_words(51, 240, prefix=M.CANARY_PREFIX)
        self.syn = M.make_store(self.base, self.words)
        self.tree = self.base / "release"
        (self.tree / "data").mkdir(parents=True)
        (self.tree / "data" / "documents.jsonl").write_text('{"text": "public synthetic words"}\n', encoding="utf-8")
        self.env = {k: os.environ.pop(k, None) for k in (S.STORE_ENV, P.PIN_ENV)}

    def tearDown(self):
        for k, v in self.env.items():
            if v is not None:
                os.environ[k] = v
        self.td.cleanup()

    def cli(self, *extra):
        return R.main(["--tree", str(self.tree), "--pin", str(self.syn["pin"]), *extra])

    def test_pass_fail_unverified(self):
        out = self.base / "rep.json"
        self.assertEqual(self.cli("--root", str(self.syn["root"]), "--out", str(out)), 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["gate"], "PASS")
        (self.tree / "data" / "log.txt").write_text(" ".join(self.words[10:24]), encoding="utf-8")   # 14 words
        self.assertEqual(self.cli("--root", str(self.syn["root"]), "--out", str(out)), 1)
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual({f["check"] for f in rep["findings"]}, {"MANUAL_SHINGLE"})
        self.assertNotIn(self.words[15], out.read_text(encoding="utf-8"))
        self.assertEqual(self.cli(), 2)                                         # no store at all

    def test_threshold_cannot_be_raised(self):
        with self.assertRaises(ValueError):
            R.run_gate(self.tree, store_root=self.syn["root"], pin=self.syn["pin"], fail_at=41)

    def test_either_artifact_unverified_refuses(self):
        (self.syn["root"] / "fingerprints.json").unlink()
        with self.assertRaises(R.GateRefused) as cm:
            R.run_gate(self.tree, store_root=self.syn["root"], pin=self.syn["pin"])
        self.assertEqual(cm.exception.code, "MIML_GATE_UNVERIFIED")
        self.assertEqual(cm.exception.report["fingerprints"]["code"], "MIML_INDEX_MISSING")
        self.assertTrue(cm.exception.report["disclosure_index"]["verified"])


class CommittedPin(unittest.TestCase):
    def test_committed_pin_file_is_well_formed_and_holds_no_paths(self):
        raw = (ROOT / P.PIN_REL).read_text(encoding="utf-8")
        d = json.loads(raw)
        self.assertEqual(d["format"], P.PINS_FORMAT)
        for art, pin in d["pins"].items():
            self.assertIn(art, P.ARTIFACTS)
            self.assertRegex(pin["manifest_sha256"], r"^[0-9a-f]{64}$")
        bad = [":\\", ":/", "Users"]
        store = os.environ.get("MIMAMSA_MIML_STORE")
        if store:
            bad.append(Path(store).name)  # the configured private store's folder name, never written literally here
        for b in bad:
            self.assertNotIn(b, raw)


if __name__ == "__main__":
    unittest.main()
