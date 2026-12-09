"""V3A-11 tests for the H-G1 inventory tooling: refusals (duplicates, path pins, CRLF), the hash basis, and the
line-ending pins. Synthetic data only, except LineEndingPins, which reads this checkout's git attributes.

    python -I test_p1_inventory.py -v        (from this folder)
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import build_p1_inventory as b  # noqa: E402
import p1_hash_basis as hb  # noqa: E402

H = lambda c: c * 64  # noqa: E731  synthetic digests "aaaa..."
PRE = "legal_knowledge/preservation/c14/v1/"


def blob(x: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(x) + x).hexdigest()


def pre_fix_tree_index(tree):
    """The pinned (pre-V3A-11) tree_index, kept here only to show the adverse case."""
    import collections
    paths, size = collections.defaultdict(list), {}
    for p, e in tree.items():
        shas = set()
        if e.get("lfs_sha256"):
            shas.add(e["lfs_sha256"])
        if p.startswith("legal_knowledge/preservation/") or p.startswith("data/raw/"):
            shas.update(b.HEX64.findall(p))
        for s in shas:
            paths[s].append(p)
            if e.get("lfs_sha256") == s or s not in size:
                size[s] = e.get("size")
    return paths, size


class Refusals(unittest.TestCase):
    def code(self, fn, *a):
        with self.assertRaises(b.Refused) as cm:
            fn(*a)
        return cm.exception.code

    def test_duplicate_jsonl_key(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.jsonl"
            p.write_text('{"sha256":"a","v":1}\n{"sha256":"a","v":2}\n', encoding="utf-8")
            self.assertEqual(self.code(b.jl, p, "sha256"), "REFUSED_DUPLICATE_KEY")

    def test_handover_same_bytes_two_identities(self):
        recs = [{"original_sha256": H("a"), "document_ids": ["d1"]}, {"original_sha256": H("a"), "document_ids": ["d2"]}]
        self.assertEqual(self.code(b.check_handover, recs), "REFUSED_SAME_BYTES_TWO_IDENTITIES")

    def test_handover_identity_on_two_byte_sets(self):
        recs = [{"original_sha256": H("a"), "document_ids": ["d1"]}, {"original_sha256": H("b"), "document_ids": ["d1"]}]
        self.assertEqual(self.code(b.check_handover, recs), "REFUSED_IDENTITY_ON_TWO_BYTE_SETS")

    def test_handover_not_a_digest(self):
        self.assertEqual(self.code(b.check_handover, [{"original_sha256": "abc", "document_ids": []}]), "REFUSED_NOT_A_SHA256")

    def test_unique_by(self):
        self.assertEqual(self.code(b.unique_by, [{"k": 1}, {"k": 1}], lambda r: r["k"], "t"), "REFUSED_DUPLICATE_KEY")

    def test_crlf_pinned_input_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.json"
            p.write_bytes(b'{\r\n "a": 1\r\n}\r\n')
            self.assertEqual(self.code(b.read_pinned, p, "x.json"), "REFUSED_CRLF_CHECKOUT")
            p.write_bytes(b'{\n "a": 1\n}\n')
            self.assertEqual(b.read_pinned(p, "x.json"), b'{\n "a": 1\n}\n')


class TreeIndex(unittest.TestCase):
    def test_text_path_never_supplies_the_original_size(self):
        # Adverse case: iteration order put the text file first, so the pre-fix index sized the binary as its text.
        tree = {PRE + H("a") + "/text.txt": {"blob_id": "1", "lfs_sha256": None, "size": 5},
                PRE + H("a") + "/original.pdf": {"blob_id": "2", "lfs_sha256": None, "size": 900}}
        self.assertEqual(pre_fix_tree_index(tree)[1][H("a")], 5)
        paths, size = b.tree_index(tree)
        self.assertEqual(size[H("a")], 900)
        self.assertEqual(len(paths[H("a")]), 2)          # the text path stays a locator

    def test_two_digests_in_one_path(self):
        tree = {PRE + H("a") + "/" + H("b") + ".pdf": {"blob_id": "1", "lfs_sha256": None, "size": 1}}
        with self.assertRaises(b.Refused) as cm:
            b.tree_index(tree)
        self.assertEqual(cm.exception.code, "REFUSED_AMBIGUOUS_PATH_PIN")

    def test_lfs_contradicts_path_digest(self):
        tree = {PRE + H("a") + "/original.pdf": {"blob_id": "1", "lfs_sha256": H("c"), "size": 1}}
        with self.assertRaises(b.Refused) as cm:
            b.tree_index(tree)
        self.assertEqual(cm.exception.code, "REFUSED_PATH_DIGEST_CONTRADICTS_LFS")

    def test_original_sizes_disagree(self):
        tree = {PRE + H("a") + "/original.pdf": {"blob_id": "1", "lfs_sha256": None, "size": 1},
                "data/raw/hc/2001/" + H("a") + ".pdf": {"blob_id": "2", "lfs_sha256": None, "size": 2}}
        with self.assertRaises(b.Refused) as cm:
            b.tree_index(tree)
        self.assertEqual(cm.exception.code, "REFUSED_ORIGINAL_SIZE_DISAGREES")


class Compare(unittest.TestCase):
    def test_reasons(self):
        files = {"a": b"x\ny\n", "b": b"x\n", "c": b"x\n", "d": b"x\n"}
        got = b.compare(files, {"a": b"x\r\ny\r\n", "b": b"x\n", "c": b"z\n", "d": None})
        self.assertEqual(got, {"a": "CRLF_CHECKOUT", "b": "OK", "c": "DIFFERS", "d": "MISSING"})


class HashBasis(unittest.TestCase):
    """A synthetic repo + pinned tree: every basis class and every refusal."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = Path(self.t.name)
        self.repo = self.root / "repo"
        (self.repo / hb.P1).mkdir(parents=True)
        (self.repo / Path(hb.LEGACY).parent).mkdir(parents=True)
        self.cas = self.root / "cas"
        self.bytes = {k: (k * 40).encode() for k in "abcdef"}
        self.sha = {k: hashlib.sha256(v).hexdigest() for k, v in self.bytes.items()}
        s = self.sha
        self.tree = {
            "data/raw/hc/2001/" + s["a"] + ".pdf": {"blob_id": "x", "lfs_sha256": s["a"], "size": 40},          # LFS
            "data/raw/hc/2002/" + s["b"] + ".pdf": {"blob_id": blob(self.bytes["b"]), "lfs_sha256": None, "size": 40},
            PRE + s["c"] + "/original.pdf": {"blob_id": blob(self.bytes["c"]), "lfs_sha256": None, "size": 40},
            PRE + s["c"] + "/text.txt": {"blob_id": "t", "lfs_sha256": None, "size": 3},
            PRE + s["d"] + "/original.pdf": {"blob_id": blob(self.bytes["d"]), "lfs_sha256": None, "size": 40},
        }
        self.ledger = [{"path": "data/raw/hc/2002/" + s["b"] + ".pdf", "blob_id": blob(self.bytes["b"]),
                        "sha256": s["b"], "bytes": 40, "verdict": "BYTE_VERIFIED"}]
        (self.cas / s["c"][:2]).mkdir(parents=True)
        (self.cas / s["c"][:2] / s["c"]).write_bytes(self.bytes["c"])
        reg = [{"sha256": s[k], "custody": "HF_CANONICAL_PRIVATE", "bytes": 40, "p1_outcome": "X"} for k in "abcd"]
        reg.append({"sha256": s["e"], "custody": "HF_CANONICAL_PRIVATE", "bytes": 40, "p1_outcome": "X"})
        reg.append({"sha256": s["f"], "custody": "LOCAL_OFFLINE_ONLY", "bytes": 40, "p1_outcome": "LOCAL_X"})
        self.reg = reg
        self.obs = [{"sha256": s["c"], "observation_source": "C14", "locator": {"hf_paths": [PRE + s["c"] + "/original.pdf"]}}]
        self.write()

    def write(self):
        jl = lambda rows: "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()  # noqa: E731
        (self.repo / hb.P1 / "BINARY_REGISTER.jsonl").write_bytes(jl(sorted(self.reg, key=lambda r: r["sha256"])))
        (self.repo / hb.P1 / "OBSERVATION_REGISTER.jsonl").write_bytes(jl(self.obs))
        (self.repo / hb.LEGACY).write_bytes(jl(self.ledger))

    def run_build(self, **kw):
        return hb.build(self.repo, self.tree, [self.cas], [], None, None, **kw)

    def tearDown(self):
        self.t.cleanup()

    def test_every_basis(self):
        res = self.run_build()
        got = {r["sha256"]: r["basis"] for r in res["rows"]}
        s = self.sha
        self.assertEqual(got[s["a"]], "EXACT_LFS_SHA256_AT_PIN")
        self.assertEqual(got[s["b"]], "PIN_BLOB_LEDGER_VERIFIED")
        self.assertEqual(got[s["c"]], "PIN_BLOB_BYTES_VERIFIED_HERE")
        self.assertEqual(got[s["d"]], "UNVERIFIED_PATH_CLAIM")          # a path segment alone is not a hash
        self.assertEqual(got[s["e"]], "NO_PINNED_ORIGINAL")
        self.assertEqual(got[s["f"]], "LOCAL_NOT_CHECKED")
        self.assertEqual(res["summary"]["not_verified"], 3)
        self.assertEqual([r["path"] for r in res["verified_here"]], [PRE + s["c"] + "/original.pdf"])

    def test_cache_bytes_contradicting_the_pin_refused(self):
        s = self.sha
        (self.cas / s["c"][:2] / s["c"]).write_bytes(b"tampered")
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_CACHE_BYTES_CONTRADICT_PIN")

    def test_ledger_contradicting_the_tree_refused(self):
        self.ledger[0]["blob_id"] = "0" * 40
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_LEDGER_CONTRADICTS_TREE")

    def test_ledger_mismatch_row_refused(self):
        self.ledger[0]["verdict"] = "MISMATCH"
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_LEDGER_ROW_NOT_BYTE_VERIFIED")

    def test_ledger_sha_contradicting_its_path_refused(self):
        self.ledger[0]["sha256"] = self.sha["c"]
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_LEDGER_CONTRADICTS_PATH_DIGEST")

    def test_duplicate_register_rows_refused(self):
        self.reg.append(dict(self.reg[0]))
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_DUPLICATE_KEY")

    def test_register_size_not_pinned_size_refused(self):
        self.reg[0]["bytes"] = 41
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_REGISTER_SIZE_NOT_PINNED_SIZE")

    def test_observation_locator_not_at_pin_refused(self):
        self.obs[0]["locator"]["hf_paths"] = [PRE + self.sha["c"] + "/elsewhere.pdf"]
        self.write()
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_OBSERVATION_LOCATOR_NOT_AT_PIN")

    def test_crlf_register_refused(self):
        p = self.repo / hb.P1 / "BINARY_REGISTER.jsonl"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        with self.assertRaises(b.Refused) as cm:
            self.run_build()
        self.assertEqual(cm.exception.code, "REFUSED_CRLF_CHECKOUT")

    def test_require_complete_fails_closed(self):
        tree = self.root / "tree.json"
        tree.write_text(json.dumps(self.tree), encoding="utf-8")
        out = self.root / "out"
        rc = hb.main(["--repo", str(self.repo), "--tree", str(tree), "--cas", str(self.cas), "--out", str(out),
                      "--require-complete"])
        self.assertEqual(rc, 1)


PINNED = [
    "legal_knowledge/audit_work/V3-STREAM-A/P1/BINARY_REGISTER.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/OBSERVATION_REGISTER.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/LOCAL_DISPOSITION_RECONCILIATION.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/P1_INVENTORY_SUMMARY.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/P1_PINNED_READ.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/P1_HASH_BASIS.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/P1_HASH_BASIS_SUMMARY.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P1/P1_PATH_BYTE_LEDGER.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/RELEVANCE_DECISIONS.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/DECORATIVE_IMAGES.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_REGISTER.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_SUMMARY.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/PAGE_OCR_REGISTER.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/PAGE_OCR_SUMMARY.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/LEGACY_PATH_RECONCILIATION.jsonl",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/LEGACY_PATH_RECONCILIATION.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/nomenclature/NOMENCLATURE_COMPLETENESS.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/nomenclature/NOMENCLATURE_VALIDATION_e4732b81.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/nomenclature/FOLDER_REVIEW_QUEUE.json",
    "legal_knowledge/audit_work/V3-STREAM-A/P2/nomenclature/WORK_IDENTITY_RECALL.json",
] + list(b.REPO_INPUTS.values())


class LineEndingPins(unittest.TestCase):
    def test_every_pinned_register_class_is_binary_safe(self):
        out = subprocess.run(["git", "-C", str(REPO), "check-attr", "text", "--"] + PINNED, capture_output=True,
                             text=True, check=True).stdout.splitlines()
        state = {line.split(": ")[0]: line.rsplit(": ", 1)[1] for line in out}
        self.assertEqual({p: state.get(p) for p in PINNED}, {p: "unset" for p in PINNED})

    def test_pinned_files_on_disk_are_lf(self):
        crlf = [p for p in PINNED if (REPO / p).is_file() and b"\r\n" in (REPO / p).read_bytes()]
        self.assertEqual(crlf, [])

    def test_summary_inputs_and_outputs_are_covered(self):
        s = json.loads((REPO / PINNED[3]).read_bytes())
        for name in s["outputs"]:
            self.assertIn(f"legal_knowledge/audit_work/V3-STREAM-A/P1/{name}", PINNED)


if __name__ == "__main__":
    unittest.main()
