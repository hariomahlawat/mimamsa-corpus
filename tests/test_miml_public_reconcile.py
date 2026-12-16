"""miml_public_reconcile / miml_public_eligibility (R2 gate integration, owner instruction 2026-12-10).
SYNTHETIC store, corpus revisions and registers only, in temporary folders outside every Git tree.

Change triggers: a corpus addition (today's case: a document admitted at a newer corpus revision than the pinned
inventory), a source correction, a withdrawal, a provenance-class change, an access marking and a restricted-register
entry each make the reconcile FAIL until the indexes are rebuilt and re-pinned; a rebuild from ``eligible_texts`` PASSes.
"""
import csv
import hashlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "legal_audit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_disclosure_check as D  # noqa: E402
import miml_leak_guard as G  # noqa: E402
import miml_index_pin as P  # noqa: E402
import miml_public_eligibility as E  # noqa: E402
import miml_public_reconcile as R  # noqa: E402
import miml_synthetic as M  # noqa: E402
from test_miml_store import outside_git_tempdir  # noqa: E402

REPO_ID = "synthetic/corpus"
REV1, REV2 = "1" * 40, "2" * 40
HOST = "official.example.gov.in"


def words(seed, n=60):
    return " ".join(M.uniq_words(seed, n, prefix="pub"))


_ABSENT = object()   # sentinel: remove a tree entry (a genuine absence)

class Fixture:
    def __init__(self, base: Path):
        self.base = base
        self.repo = base / "repo"
        (self.repo / "config").mkdir(parents=True)
        (self.repo / E.BASIS_FILES["c5_source_copy_register"]).parent.mkdir(parents=True)
        (self.repo / "config/sources.yaml").write_text(f"sources:\n  s:\n    allowed_hosts: [{HOST}]\n", encoding="utf-8")
        self.set_register([])
        self.set_c5([])
        self.cache = base / "cache"
        self.pubroot = base / "pub"
        self.docs = {}       # doc_id -> {"text": str, "raw": bytes, "host": str, "marking": str|None}
        manual = M.uniq_words(7, 120, prefix="man")
        self.st = M.make_store(base / "s", manual)

    def set_register(self, items):
        (self.repo / "config/restricted_material.json").write_text(
            json.dumps({"schema_version": 1, "purpose": "synthetic", "items": items}), encoding="utf-8")

    def set_c5(self, undocumented_shas):
        s = io.StringIO()
        w = csv.writer(s, lineterminator="\n")
        w.writerow(["copy_id", "sha256", "copy_evidence_class"])
        w.writerow(["C5-DOC~C1", "0" * 64, "PROVENANCE_DOCUMENTED_PRIMARY"])
        for i, sha in enumerate(undocumented_shas):
            w.writerow([f"C5-UND~C{i}", sha, "PROVENANCE_UNDOCUMENTED_COPY"])
        (self.repo / E.BASIS_FILES["c5_source_copy_register"]).write_text(s.getvalue(), encoding="utf-8")

    def add(self, doc, seed, host=HOST, marking=None):
        self.docs[doc] = {"text": words(seed), "raw": f"RAW {doc} {seed}".encode(), "host": host, "marking": marking}

    def raw_sha(self, doc):
        return hashlib.sha256(self.docs[doc]["raw"]).hexdigest()

    def publish(self, rev, *, skip_meta=(), skip_manifest=()):
        """Write a corpus revision (tree, index, cas) holding the current documents."""
        files = {}
        man = io.StringIO()
        w = csv.writer(man, lineterminator="\n")
        w.writerow(["doc_id", "type", "status", "source_url", "sha256", "retrieved_at"])
        for doc, d in sorted(self.docs.items()):
            url = f"https://{d['host']}/{doc}.pdf"
            files[f"data/text/{doc}.txt"] = d["text"].encode()
            if doc not in skip_meta:
                files[f"data/meta/{doc}.json"] = json.dumps({"doc_id": doc, "source_url": url, "sha256": self.raw_sha(doc),
                                                             "access_marking": d["marking"]}).encode()
            if doc not in skip_manifest:
                w.writerow([doc, "act", "in_force", url, self.raw_sha(doc), "2026-12-01T00:00:00Z"])
        files["data/manifest.csv"] = man.getvalue().encode()
        key = REPO_ID.replace("/", "--")
        tree, index = {}, {}
        for p, b in files.items():
            sha = hashlib.sha256(b).hexdigest()
            tree[p] = {"blob_id": R.git_blob_id(b), "lfs_sha256": None, "size": len(b)}
            index[p] = {"bytes": len(b), "sha256": sha}
            c = self.cache / "cas" / sha[:2] / sha
            c.parent.mkdir(parents=True, exist_ok=True)
            c.write_bytes(b)
        for sub, obj in (("trees", tree), ("index", index)):
            (self.cache / sub / key).mkdir(parents=True, exist_ok=True)
            (self.cache / sub / key / f"{rev}.json").write_text(json.dumps(obj), encoding="utf-8")

    def build_index(self, rev):
        """Rebuild both indexes from the public set the reconcile rule selects at ``rev``, and re-pin."""
        if self.pubroot.exists():
            shutil.rmtree(self.pubroot)
        (self.pubroot / "text").mkdir(parents=True)
        tsv = self.base / "public.tsv"
        with tsv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            w.writerow(["class", "path", "sha256", "bytes", "provenance"])
            for doc, tp, ts, tb, _meta in R.eligible_texts(revision=rev, repo=self.repo, cache=self.cache, extra=[],
                                                           repo_id=REPO_ID):
                (self.pubroot / "text" / f"{doc}.txt").write_bytes(tb)
                w.writerow(["HELD_CORPUS_TEXT", f"<PUB>/text/{doc}.txt", ts, len(tb), "{}"])
            w.writerow(["OTHER_PUBLIC_BODY", "<PUB>/other.txt", self._other(), 1, "{}"])
        reg = P.load_restricted(self.repo / "config/restricted_material.json")
        roots = {"PUB": self.pubroot}
        _, _, pin9 = D.build_and_attest(self.st["store"], [], manifest_tsv=tsv, roots=roots, register=reg)
        _, _, pin12 = G.build_and_attest(self.st["store"], [], manifest_tsv=tsv, roots=roots, register=reg)
        M.write_pin(self.st["pin"], {"disclosure_index": pin9, "fingerprints": pin12})

    def _other(self):
        b = words(999).encode()
        (self.pubroot / "other.txt").write_bytes(b)
        return hashlib.sha256(b).hexdigest()

    def drop_blob(self, rev, path):
        """Remove one cached blob of a revision (as if the build never fetched it)."""
        key = REPO_ID.replace("/", "--")
        sha = json.loads((self.cache / "index" / key / f"{rev}.json").read_text())[path]["sha256"]
        (self.cache / "cas" / sha[:2] / sha).unlink()

    def reconcile(self, rev, **kw):
        return R.reconcile(revision=rev, repo=self.repo, cache=self.cache, extra=kw.get("extra", []),
                           store_root=kw.get("store", self.st["root"]), pin=self.st["pin"], repo_id=REPO_ID)


class Reconcile(unittest.TestCase):
    def setUp(self):
        self.td = outside_git_tempdir()
        self.f = Fixture(Path(self.td.name))
        self.f.add("act-a", 1)
        self.f.add("act-b", 2)
        self.f.publish(REV1)
        self.f.build_index(REV1)

    def tearDown(self):
        self.td.cleanup()

    def test_baseline_pass(self):
        r = self.f.reconcile(REV1)
        self.assertEqual(r["result"], "PASS", r)
        self.assertEqual(r["counts"]["eligible"], 2)
        self.assertEqual(r["counts"]["not_in_scope"], 1)
        self.assertEqual(set(r["provenance_register_revisions"]), set(E.BASIS_FILES))
        self.assertEqual(set(r["index_pins"]), {"disclosure_index", "fingerprints", "pin_file_sha256"})
        self.assertTrue(r["public_inventory_sha256"])

    # ---- V3 successor corrective 4.2: corpus_inputs_sha256 beside the unchanged corpus_tree_sha256 ----
    def _tree(self, rev):
        return self.f.cache / "trees" / REPO_ID.replace("/", "--") / f"{rev}.json"

    def _merge_listing(self, rev, extra: dict):
        """What a build cache does when it lists another prefix of the same revision: the listing file grows."""
        tp = self._tree(rev)
        t = json.loads(tp.read_text(encoding="utf-8"))
        t.update(extra)
        tp.write_text(json.dumps(t), encoding="utf-8")

    def test_inputs_digest_ignores_listing_entries_the_reconcile_does_not_depend_on(self):
        r0 = self.f.reconcile(REV1)
        self._merge_listing(REV1, {"legal_knowledge/preservation/x.bin": {"blob_id": "a" * 40, "lfs_sha256": None, "size": 1},
                                   "data/raw/x/y.pdf": {"blob_id": None, "lfs_sha256": "b" * 64, "size": 9},
                                   "data/meta_ocr/z.json": {"blob_id": "c" * 40, "lfs_sha256": None, "size": 3},
                                   "data/text/sub/nested.txt": {"blob_id": "d" * 40, "lfs_sha256": None, "size": 4},
                                   "prefix:legal_knowledge/": {"files": ["legal_knowledge/preservation/x.bin"]}})
        r1 = self.f.reconcile(REV1)
        self.assertEqual((r0["result"], r1["result"]), ("PASS", "PASS"))
        self.assertNotEqual(r0["corpus_tree_sha256"], r1["corpus_tree_sha256"])   # the original digest is unchanged in kind
        self.assertEqual(r0["corpus_inputs_sha256"], r1["corpus_inputs_sha256"])
        self.assertEqual(r0["corpus_inputs_count"], 2 * 2 + 1)                    # 2 texts + 2 metas + 1 manifest

    def test_inputs_digest_changes_with_every_entry_the_result_depends_on(self):
        base = self.f.reconcile(REV1)["corpus_inputs_sha256"]
        t = json.loads(self._tree(REV1).read_text(encoding="utf-8"))
        text_p = next(p for p in t if p.startswith("data/text/"))
        meta_p = next(p for p in t if p.startswith("data/meta/"))
        for path, field, val in ((text_p, "blob_id", "e" * 40), (meta_p, "size", 1), ("data/manifest.csv", "lfs_sha256", "f" * 64)):
            with self.subTest(path=path, field=field):
                orig = json.loads(self._tree(REV1).read_text(encoding="utf-8"))
                mod = json.loads(json.dumps(orig))
                mod[path][field] = val
                self._tree(REV1).write_text(json.dumps(mod), encoding="utf-8")
                d, _n = R.corpus_inputs_sha256(R.Revision(self.f.cache, REV1, REPO_ID, []))
                self._tree(REV1).write_text(json.dumps(orig), encoding="utf-8")
                self.assertNotEqual(d, base)
        # a metadata record dropped from the listing, an added corpus text and an added manifest each change it
        for extra in ({"data/text/zz-new.txt": {"blob_id": "1" * 40, "lfs_sha256": None, "size": 2}},
                      {"data/manifest_additions/x_manifest.csv": {"blob_id": "2" * 40, "lfs_sha256": None, "size": 2}}):
            with self.subTest(extra=sorted(extra)):
                orig = self._tree(REV1).read_text(encoding="utf-8")
                self._merge_listing(REV1, extra)
                d, _n = R.corpus_inputs_sha256(R.Revision(self.f.cache, REV1, REPO_ID, []))
                self._tree(REV1).write_text(orig, encoding="utf-8")
                self.assertNotEqual(d, base)
        orig = json.loads(self._tree(REV1).read_text(encoding="utf-8"))
        self._tree(REV1).write_text(json.dumps({k: v for k, v in orig.items() if k != meta_p}), encoding="utf-8")
        d, _n = R.corpus_inputs_sha256(R.Revision(self.f.cache, REV1, REPO_ID, []))
        self._tree(REV1).write_text(json.dumps(orig), encoding="utf-8")
        self.assertNotEqual(d, base)

    def test_inputs_digest_is_absent_when_the_tree_listing_is_missing(self):
        self._tree(REV1).unlink()
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_TREE_MISSING"))
        self.assertNotIn("corpus_inputs_sha256", r)

    # ---- residual corrective (independent review 2026-12-14, b83b8973): malformed identities are not absences ----
    def _restricted_doc_meta(self):
        """Codex's replay: a restricted document (decided by doc_id, metadata never read) whose metadata entry is
        absent in one listing and present but malformed in another."""
        self.f.add("regs-restricted", 20)
        self.f.set_register([{"doc_id": "regs-restricted"}])
        self.f.publish(REV2)
        self.f.build_index(REV2)
        return "data/meta/regs-restricted.json"

    def _with_entry(self, rev, path, value):
        orig = self._tree(rev).read_text(encoding="utf-8")
        t = json.loads(orig)
        if value is _ABSENT:
            t.pop(path, None)
        else:
            t[path] = value
        self._tree(rev).write_text(json.dumps(t), encoding="utf-8")
        try:
            return self.f.reconcile(rev)
        finally:
            self._tree(rev).write_text(orig, encoding="utf-8")

    def test_codex_adverse_absent_and_malformed_metadata_no_longer_share_an_inputs_digest(self):
        meta = self._restricted_doc_meta()
        absent = self._with_entry(REV2, meta, _ABSENT)
        self.assertEqual(absent["result"], "PASS", absent)                 # positive control: genuine absence
        self.assertIn("corpus_inputs_sha256", absent)
        for bad in ("not-an-object", ["a" * 40], 7, None, {}, {"size": 3}, {"size": "3", "blob_id": "a" * 40},
                    {"size": 3, "blob_id": "A" * 40}, {"size": -1, "blob_id": "a" * 40}, {"size": True, "blob_id": "a" * 40},
                    {"size": 3, "blob_id": None, "lfs_sha256": "z" * 64}):
            with self.subTest(bad=bad):
                r = self._with_entry(REV2, meta, bad)
                self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_TREE_MALFORMED"))
                self.assertNotIn("corpus_inputs_sha256", r)              # no digest exists to collide with absence

    def test_invariant_every_listed_input_must_be_well_formed(self):
        """Independently of the case above: for EVERY entry the reconciliation depends on (manifests, texts, metas),
        replacing its identity by a non-object refuses, and removing it never yields the original digest."""
        base = self.f.reconcile(REV1)
        t = json.loads(self._tree(REV1).read_text(encoding="utf-8"))
        deps = [e[0] for e in R.corpus_inputs(R.Revision(self.f.cache, REV1, REPO_ID, []))]
        self.assertGreaterEqual(len(deps), 5)
        for p in deps:
            with self.subTest(path=p):
                r = self._with_entry(REV1, p, "x")
                self.assertEqual(r.get("code"), "CORPUS_TREE_MALFORMED")
                gone = self._with_entry(REV1, p, _ABSENT)
                self.assertNotEqual(gone.get("corpus_inputs_sha256"), base["corpus_inputs_sha256"])
        self.assertTrue(all(R.well_formed_entry(t[p]) for p in deps))     # the genuine listing is well-formed

    def test_well_formed_rule_matches_the_build_cache_rule(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "kbuild"))
        from mimamsa_kbuild.hf_fetch import _well_formed_tree_entry
        cases = [{"size": 3, "blob_id": "a" * 40, "lfs_sha256": None}, {"size": 3, "blob_id": None, "lfs_sha256": "b" * 64},
                 {"size": 0, "blob_id": "a" * 40}, "x", [], None, {}, {"size": 3}, {"size": -1, "blob_id": "a" * 40},
                 {"size": 3.0, "blob_id": "a" * 40}, {"size": False, "blob_id": "a" * 40}, {"size": 3, "blob_id": "g" * 40},
                 {"size": 3, "lfs_sha256": "b" * 63}]
        for c in cases:
            self.assertEqual(R.well_formed_entry(c), _well_formed_tree_entry(c), c)

    def test_addition_at_newer_revision_is_missing_until_rebuilt(self):
        """Today's case: admitted at a newer corpus revision than the pinned inventory -> missing -> FAIL."""
        self.f.add("aft-new-1", 3)
        self.f.publish(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["missing"]), ("FAIL", ["aft-new-1"]))
        self.f.build_index(REV2)
        self.assertEqual(self.f.reconcile(REV2)["result"], "PASS")

    def test_source_correction_is_stale_and_superseded(self):
        self.f.docs["act-a"]["text"] = words(41)
        self.f.publish(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual(r["result"], "FAIL")
        self.assertEqual(r["stale"], ["act-a"])
        self.assertEqual(r["obsolete"]["superseded_version"], ["act-a"])
        self.f.build_index(REV2)
        self.assertEqual(self.f.reconcile(REV2)["result"], "PASS")

    def test_withdrawal_is_obsolete(self):
        del self.f.docs["act-b"]
        self.f.publish(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["obsolete"]["withdrawn"]), ("FAIL", ["act-b"]))
        self.f.build_index(REV2)
        self.assertEqual(self.f.reconcile(REV2)["result"], "PASS")

    def test_provenance_class_change_is_obsolete(self):
        self.f.set_c5([self.f.raw_sha("act-a")])
        r = self.f.reconcile(REV1)
        self.assertEqual(r["result"], "FAIL")
        self.assertEqual(r["obsolete"]["now_ineligible"], ["act-a"])
        self.assertEqual(r["ineligible"], {"c5_provenance_undocumented": ["act-a"]})
        self.f.build_index(REV1)
        r = self.f.reconcile(REV1)
        self.assertEqual(r["result"], "PASS")
        self.assertEqual(r["ineligible"], {"c5_provenance_undocumented": ["act-a"]})

    def test_access_marking_and_host_are_ineligible(self):
        self.f.add("hc-marked", 5, marking="For Official Use Only")
        self.f.add("aft-offlist", 6, host="unlisted.example.nic.in")
        self.f.publish(REV2)
        self.f.build_index(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual(r["result"], "PASS")
        self.assertEqual(r["ineligible"], {"access_marking": ["hc-marked"], "host_not_allow_listed": ["aft-offlist"]})
        self.f.docs["hc-marked"]["marking"] = None   # a marking withdrawn in a later revision -> missing
        self.f.publish(REV1)
        self.assertEqual(self.f.reconcile(REV1)["missing"], ["hc-marked"])

    def test_restricted_by_raw_sha_in_inventory_fails(self):
        """A restricted entry naming only the raw file (not the text the inventory records) is still caught."""
        self.f.set_register([{"source_sha256": self.f.raw_sha("act-b")}])
        r = self.f.reconcile(REV1)
        self.assertEqual(r["result"], "FAIL")
        self.assertEqual(r["restricted_in_inventory"], ["act-b"])
        self.f.build_index(REV1)
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["restricted"], r["restricted_in_inventory"]), ("PASS", ["act-b"], []))

    def test_restricted_text_in_inventory_fails_via_verify(self):
        text_sha = hashlib.sha256(self.f.docs["act-a"]["text"].encode()).hexdigest()
        self.f.set_register([{"derived_sha256": [text_sha]}])
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["fail_codes"]), ("FAIL", ["MIML_RESTRICTED_IN_PUBLIC_SET"] * 2))

    def test_unresolved_fails(self):
        self.f.add("act-nometa", 8)
        self.f.add("act-noadmission", 9)
        self.f.publish(REV2, skip_meta={"act-nometa"}, skip_manifest={"act-noadmission"})
        r = self.f.reconcile(REV2)
        self.assertEqual(r["result"], "FAIL")
        self.assertEqual(r["unresolved"], {"no_metadata_record": ["act-nometa"],
                                           "no_matching_admission_record": ["act-noadmission"]})

    def test_uncached_or_tampered_revision_is_unverified(self):
        self.f.add("act-c", 10)
        self.f.publish(REV2)
        key = REPO_ID.replace("/", "--")
        sha = json.loads((self.f.cache / "index" / key / f"{REV2}.json").read_text())["data/text/act-c.txt"]["sha256"]
        blob = self.f.cache / "cas" / sha[:2] / sha
        good = blob.read_bytes()
        blob.unlink()
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_BLOB_NOT_CACHED"))
        extra = self.f.base / "extra"
        (extra / "data/text").mkdir(parents=True)
        (extra / "data/text/act-c.txt").write_bytes(good)
        self.assertEqual(self.f.reconcile(REV2, extra=[extra])["missing"], ["act-c"])
        (extra / "data/text/act-c.txt").write_bytes(good + b" tampered")
        self.assertEqual(self.f.reconcile(REV2, extra=[extra])["code"], "CORPUS_BLOB_MISMATCH")
        self.assertEqual(self.f.reconcile("3" * 40)["code"], "CORPUS_TREE_MISSING")

    # ---- G4 (2026-12-10): read only the blobs a decision needs; anything else needed and not held is UNVERIFIED
    def test_g4_restricted_by_doc_id_needs_no_blob(self):
        self.f.add("regs-restricted", 20)
        self.f.set_register([{"doc_id": "regs-restricted"}])
        self.f.publish(REV2)
        self.f.drop_blob(REV2, "data/text/regs-restricted.txt")
        self.f.drop_blob(REV2, "data/meta/regs-restricted.json")
        self.f.build_index(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["restricted"]), ("PASS", ["regs-restricted"]))
        self.assertEqual(r["decided_without_text"], {"restricted_register": ["regs-restricted"]})

    def test_g4_marked_doc_decided_from_metadata(self):
        self.f.add("hc-marked", 21, marking="For Official Use Only")
        self.f.publish(REV2)
        self.f.drop_blob(REV2, "data/text/hc-marked.txt")
        self.f.build_index(REV2)
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["ineligible"]), ("PASS", {"access_marking": ["hc-marked"]}))
        self.assertEqual(r["decided_without_text"], {"access_marking": ["hc-marked"]})

    def test_g4_eligible_doc_with_row_text_uncached_is_unverified(self):
        """An eligible document's currency cannot be checked without its text: never skipped."""
        self.f.drop_blob(REV1, "data/text/act-a.txt")
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_BLOB_NOT_CACHED"))

    def test_g4_row_for_ineligible_doc_text_uncached_is_unverified(self):
        self.f.set_c5([self.f.raw_sha("act-a")])
        self.f.drop_blob(REV1, "data/text/act-a.txt")
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_BLOB_NOT_CACHED"))

    def test_g4_metadata_uncached_is_unverified_unless_restricted_by_id(self):
        self.f.add("act-meta-gone", 22)
        self.f.publish(REV2)
        self.f.drop_blob(REV2, "data/meta/act-meta-gone.json")
        r = self.f.reconcile(REV2)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "CORPUS_BLOB_NOT_CACHED"))

    def test_g4_restricted_only_by_raw_sha_still_needs_metadata(self):
        self.f.add("act-rawsha", 23)
        self.f.set_register([{"source_sha256": self.f.raw_sha("act-rawsha")}])
        self.f.publish(REV2)
        self.f.drop_blob(REV2, "data/meta/act-rawsha.json")
        self.assertEqual(self.f.reconcile(REV2)["code"], "CORPUS_BLOB_NOT_CACHED")

    def test_no_store_or_bad_pin_is_unverified(self):
        self.assertEqual(self.f.reconcile(REV1, store=None)["code"], "MIML_NO_STORE")
        pins = json.loads(self.f.st["pin"].read_text())
        pins["pins"]["fingerprints"]["manifest_sha256"] = "0" * 64
        self.f.st["pin"].write_text(json.dumps(pins), encoding="utf-8")
        r = self.f.reconcile(REV1)
        self.assertEqual((r["result"], r["code"]), ("UNVERIFIED", "MIML_PIN_MISMATCH"))

    def test_candidate_tsv_dry_run(self):
        """A proposed set is reconciled before any rebuild; the pinned set still decides the release."""
        self.f.add("aft-new-2", 12)
        self.f.publish(REV2)
        tsv = self.f.base / "public.tsv"
        r = R.reconcile(revision=REV2, repo=self.f.repo, cache=self.f.cache, extra=[], store_root=None, repo_id=REPO_ID,
                        candidate_tsv=tsv, roots={"PUB": self.f.pubroot})
        self.assertEqual((r["inventory_source"], r["index_pins"], r["missing"]), ("CANDIDATE_TSV", None, ["aft-new-2"]))
        with tsv.open("a", encoding="utf-8", newline="") as fh:
            b = self.f.docs["aft-new-2"]["text"].encode()
            (self.f.pubroot / "text" / "aft-new-2.txt").write_bytes(b)
            fh.write(f"HELD_CORPUS_TEXT\t<PUB>/text/aft-new-2.txt\t{hashlib.sha256(b).hexdigest()}\t{len(b)}\t{{}}\n")
        r = R.reconcile(revision=REV2, repo=self.f.repo, cache=self.f.cache, extra=[], store_root=None, repo_id=REPO_ID,
                        candidate_tsv=tsv, roots={"PUB": self.f.pubroot})
        self.assertEqual(r["result"], "PASS")
        self.assertEqual(self.f.reconcile(REV2)["result"], "FAIL")   # pinned indexes not yet rebuilt

    def test_cli_exit_codes_and_no_text(self):
        out = self.f.base / "r.json"
        argv = ["--corpus-revision", REV1, "--repo", str(self.f.repo), "--cache", str(self.f.cache), "--pin",
                str(self.f.st["pin"]), "--repo-id", REPO_ID, "--out", str(out)]
        import os
        os.environ[R.miml_store.STORE_ENV] = str(self.f.st["root"])
        try:
            self.assertEqual(R.main(argv), 0)
            body = out.read_text(encoding="utf-8")
            for d in self.f.docs.values():
                self.assertNotIn(d["text"].split()[0], body)
            self.f.add("act-z", 11)
            self.f.publish(REV2)
            argv[1] = REV2
            self.assertEqual(R.main(argv), 1)
            del os.environ[R.miml_store.STORE_ENV]
            self.assertEqual(R.main(argv), 2)
        finally:
            os.environ.pop(R.miml_store.STORE_ENV, None)


if __name__ == "__main__":
    unittest.main()
