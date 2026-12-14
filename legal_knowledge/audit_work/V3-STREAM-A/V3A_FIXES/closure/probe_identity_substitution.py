"""Confirmation probe (ChatGPT review of 71f3480c): substitute an already-listed metadata identity between S1 and S2
(tree entry, index entry and CAS object rewritten consistently). Synthetic bytes only; fake transport; no network."""
import hashlib, json, sys
from pathlib import Path
import pytest
import fake_hf, test_r2_reconcile_inputs as RI
from mimamsa_kbuild import hf_fetch, miml_integration as miml
sys.path.insert(0, str(Path(hf_fetch.__file__).resolve().parents[3] / "tools" / "legal_audit"))
import miml_public_reconcile as R


def test_probe(tmp_path, mirror, monkeypatch):
    monkeypatch.setattr(hf_fetch, "_CACHES", {})
    got, fake, rows = RI._fetch(tmp_path, mirror)
    s1_listing = got["reconcile_listing_sha256"]
    cache = tmp_path / "cache"
    before = R.Revision(cache, fake_hf.CANON_REV, fake_hf.REPO, [])
    meta = f"data/meta/{RI.EXTRA}.json"
    orig = before.read(meta)
    inputs_before = R.corpus_inputs_sha256(before)[0]
    forged = json.dumps({"doc_id": RI.EXTRA, "text_path": f"data/text/{RI.EXTRA}.txt", "access_marking": "SYNTHETIC SUBSTITUTE"}).encode()
    key = fake_hf.REPO.replace("/", "--")
    tf, xf = cache / "trees" / key / f"{fake_hf.CANON_REV}.json", cache / "index" / key / f"{fake_hf.CANON_REV}.json"
    t = json.loads(tf.read_text()); t[meta] = fake._entry(meta, forged); tf.write_text(json.dumps(t))
    x = json.loads(xf.read_text()); x[meta] = {"sha256": hashlib.sha256(forged).hexdigest(), "bytes": len(forged)}; xf.write_text(json.dumps(x))
    o = cache / "cas" / x[meta]["sha256"][:2] / x[meta]["sha256"]; o.parent.mkdir(parents=True, exist_ok=True); o.write_bytes(forged)
    after = R.Revision(cache, fake_hf.CANON_REV, fake_hf.REPO, [])
    out = {"listing_digest_unchanged": R.listing_sha256(after.listing) == s1_listing == R.listing_sha256(before.listing),
           "tool_reads_substituted_bytes": after.read(meta) == forged and orig != forged,
           "inputs_digest_changed": R.corpus_inputs_sha256(after)[0] != inputs_before,
           "s2_listing_check_issues": miml.listing_issues({"corpus_listing_sha256": R.listing_sha256(after.listing)},
                                                          {"corpus_source": "REAL_PINNED"}, s1_listing)}
    # the closure binding, where the version under test has it (absent at 71f3480c)
    deps = got.get("reconcile_dependencies")
    if hasattr(miml, "dependency_issues") and hasattr(R, "dependency_sha256") and deps:
        out["s2_dependency_check_issues"] = [i["code"] for i in miml.dependency_issues(
            {"corpus_dependency_sha256": R.dependency_sha256(after)[0]}, {"corpus_source": "REAL_PINNED"}, deps["sha256"])]
        out["dependency_digest_unsubstituted_equals_s1"] = R.dependency_sha256(before)[0] == deps["sha256"]
    else:
        out["s2_dependency_check_issues"] = "ABSENT_IN_THIS_VERSION"
    print("PROBE", json.dumps(out, sort_keys=True))
