"""miml_builder_guard: refusal, --check pass-through, and fail-closed restore. Synthetic invented text only."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools" / "legal_audit"
SYNTH = ("zorbel quantik frimble dask on velloran trusk mivvet palundra skeel orvane gostrik "
         "bellumar quiddet sorne fabrit")
BUILDER = '''import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools" / "legal_audit"))
import miml_builder_guard
OUT = Path(__file__).resolve().parent / "out.csv"
miml_builder_guard.guard(__file__, [OUT])
if "--check" in sys.argv:
    print("checked"); sys.exit(0)
OUT.write_text(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "--check" else "", encoding="utf-8")
'''


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        (self.repo / "tools" / "legal_audit").mkdir(parents=True)
        # Every miml_* module (replacement r1): since V3A-05, miml_leak_guard imports miml_index_pin. With only three
        # modules copied, the guard's exit-time check raised ImportError, which Python ignores in an atexit callback,
        # so the builder exited 0 with its output in place; the clean-output test passed only because of that.
        for m in sorted(p.name for p in TOOLS.glob("miml_*.py")):
            shutil.copy(TOOLS / m, self.repo / "tools" / "legal_audit" / m)
        (self.repo / "build.py").write_text(BUILDER, encoding="utf-8")
        (self.repo / "out.csv").write_text("locator only\n", encoding="utf-8")
        g = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True)
        g("init", "-q"); g("add", "-A")
        g("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q", "-m", "base")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_builder(self, *args, env=None):
        e = {k: v for k, v in os.environ.items() if k not in ("MIML_BUILDER_OVERRIDE_DECISION", "MIMAMSA_MIML_STORE")}
        e.update(env or {})
        return subprocess.run([sys.executable, "-I", str(self.repo / "build.py"), *args], capture_output=True, text=True, env=e)

    def out(self):
        return (self.repo / "out.csv").read_text(encoding="utf-8")

    def test_refuses_without_override(self):
        r = self.run_builder("anything")
        self.assertEqual(r.returncode, 3)
        self.assertIn("REFUSED", r.stderr)
        self.assertEqual(self.out(), "locator only\n")

    def test_check_mode_allowed(self):
        r = self.run_builder("--check")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_override_without_store_fails_closed(self):
        r = self.run_builder("new content", env={"MIML_BUILDER_OVERRIDE_DECISION": "TEST-DECISION"})
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.out(), "locator only\n")

    def _store(self):
        sys.path.insert(0, str(TOOLS))
        import miml_leak_guard as G
        store = self.tmp / "store"; store.mkdir()
        key = b"k" * 32
        fps = G.build_fingerprints([SYNTH], key=key, n=12)
        (store / "fingerprints.json").write_text(json.dumps({"format": G.FP_FORMAT, "n": 12, "key_hex": key.hex(),
                                                            "fingerprints": sorted(fps)}), encoding="utf-8")
        return store

    def test_override_with_manual_hit_restores(self):
        store = self._store()
        r = self.run_builder(SYNTH, env={"MIML_BUILDER_OVERRIDE_DECISION": "TEST-DECISION", "MIMAMSA_MIML_STORE": str(store)})
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.out(), "locator only\n")
        self.assertNotIn("zorbel", r.stderr + r.stdout)

    def test_override_check_error_fails_closed(self):
        """Any error inside the exit-time check (here a dependency missing from the tools folder) must restore the
        outputs and exit 3, never leave unverified output with exit 0."""
        store = self._store()
        (self.repo / "tools" / "legal_audit" / "miml_index_pin.py").unlink()
        r = self.run_builder(SYNTH, env={"MIML_BUILDER_OVERRIDE_DECISION": "TEST-DECISION", "MIMAMSA_MIML_STORE": str(store)})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.out(), "locator only\n")
        self.assertIn("fail closed", r.stderr)
        self.assertNotIn("zorbel", r.stderr + r.stdout)

    def test_override_bad_key_fails_closed(self):
        store = self._store()
        d = json.loads((store / "fingerprints.json").read_text(encoding="utf-8"))
        d["key_hex"] = "00"
        (store / "fingerprints.json").write_text(json.dumps(d), encoding="utf-8")
        r = self.run_builder("clean locator row\n", env={"MIML_BUILDER_OVERRIDE_DECISION": "TEST-DECISION", "MIMAMSA_MIML_STORE": str(store)})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.out(), "locator only\n")

    def test_override_clean_output_kept(self):
        store = self._store()
        r = self.run_builder("clean locator row\n", env={"MIML_BUILDER_OVERRIDE_DECISION": "TEST-DECISION", "MIMAMSA_MIML_STORE": str(store)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.out(), "clean locator row\n")


if __name__ == "__main__":
    unittest.main()
