"""V3A-05 release gate (tools/legal_audit/miml_release_gate.py). Synthetic store and synthetic canary words only."""
import json
import os
import re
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


def pin_file_leaks(raw: str, store: str | None) -> list[str]:
    """Return the reasons a committed pin file would reveal a local or private location (empty list = clean).

    Always refused anywhere in the file: drive or absolute-path markers and "Users". When a private store is
    configured: its full path (both separator styles, and JSON-escaped) anywhere in the file; every ancestor
    folder name as a standalone word anywhere in the file; and the store's own folder name as a whole token
    next to a path separator in any JSON key or string value.
    B10 (owner decision 2026-12-10): the store's own folder name inside ordinary words, such as the format id
    "miml-index-pins-1" or a tool name like "miml_index_pin.py", is not a path and is no longer refused.
    """
    reasons = [f"literal {b!r}" for b in (":\\", ":/", "Users") if b in raw]
    if not store:
        return reasons
    sp = Path(store)
    for b in {str(sp), sp.as_posix(), str(sp).replace("\\", "\\\\")}:
        if b in raw:
            reasons.append("full store path")
    for anc in {a.name for a in sp.parents} - {""}:
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(anc)}(?![A-Za-z0-9])", raw):
            reasons.append("store ancestor folder name")
    tok, sep, nm = r"[A-Za-z0-9_.-]", r"[\\/]", re.escape(sp.name)
    as_component = re.compile("(?<!" + tok + ")" + nm + "(?=" + sep + ")|(?<=" + sep + ")" + nm + "(?!" + tok + ")")
    stack = [json.loads(raw)]
    while stack:
        o = stack.pop()
        if isinstance(o, str):
            if as_component.search(o):
                reasons.append(f"store folder used as a path component in {o!r}")
        elif isinstance(o, dict):
            stack.extend(o.keys())
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
    return reasons


class CommittedPin(unittest.TestCase):
    def test_committed_pin_file_is_well_formed_and_holds_no_paths(self):
        raw = (ROOT / P.PIN_REL).read_text(encoding="utf-8")
        d = json.loads(raw)
        self.assertEqual(d["format"], P.PINS_FORMAT)
        for art, pin in d["pins"].items():
            self.assertIn(art, P.ARTIFACTS)
            self.assertRegex(pin["manifest_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(pin_file_leaks(raw, os.environ.get("MIMAMSA_MIML_STORE")), [])

    def test_leak_check_refuses_locations_but_not_ordinary_words(self):
        store = "Q:/SyntheticPrivateRoot/miml"
        clean = json.dumps({"format": P.PINS_FORMAT, "note": "run miml_index_pin.py attest", "pins": {}})
        self.assertEqual(pin_file_leaks(clean, store), [])
        self.assertEqual(pin_file_leaks(clean, None), [])
        for leaked in ({"note": "Q:/SyntheticPrivateRoot/miml"}, {"note": "Q:\\SyntheticPrivateRoot\\miml"},
                       {"note": "SyntheticPrivateRoot/miml"}, {"note": "store at ../miml/index"},
                       {"note": "miml\\fingerprints.json"}, {"note": "x/SyntheticPrivateRoot"},
                       {"note": "C:/elsewhere"}, {"note": "under Users"}, {"note": "store miml/fingerprints"},
                       {"note": "under SyntheticPrivateRoot only"}, {"miml/x": 1}):
            self.assertNotEqual(pin_file_leaks(json.dumps(leaked), store), [], leaked)


if __name__ == "__main__":
    unittest.main()
