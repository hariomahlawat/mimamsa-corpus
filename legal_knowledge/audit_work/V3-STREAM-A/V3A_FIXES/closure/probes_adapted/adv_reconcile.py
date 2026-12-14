"""Independent adverse probes of residual correction 5 (reconcile identities) and its cache boundary.
usage: python -B adv_reconcile.py <candidate checkout> <scratch dir>. Observations as JSON lines; synthetic bytes only."""
import hashlib, json, sys, tempfile, traceback
from pathlib import Path
CO, SCR = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SCR.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(CO / "app" / "kbuild"), str(CO / "app" / "kbuild" / "tests"), str(CO / "app" / "contract"), str(CO / "tools" / "legal_audit")]
import fake_hf
from mimamsa_kbuild import hf_fetch
from mimamsa_kbuild.errors import BuildRefused
import miml_public_reconcile as R
import miml_public_eligibility as E

RID, REV = "fixture/adverse", "a" * 40
KEY = RID.replace("/", "--")
T = hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)
sha = lambda b: hashlib.sha256(b).hexdigest()
def emit(case, **kw): print(json.dumps({"case": case, **kw}, sort_keys=True), flush=True)
def tmp(n): return Path(tempfile.mkdtemp(prefix=n + "-", dir=SCR))
def ent(b, lfs=False): return {"size": len(b), "blob_id": fake_hf.blob_id(b), "lfs_sha256": sha(b) if lfs else None}

def digest(tree):
    root = tmp("r1")
    tf = root / "trees" / KEY / f"{REV}.json"
    tf.parent.mkdir(parents=True)
    tf.write_text(json.dumps(tree), encoding="utf-8")
    try:
        return "DIGEST " + R.corpus_inputs_sha256(R.Revision(root, REV, RID, []))[0][:12]
    except R.Unverified as exc:
        return "UNVERIFIED " + exc.code

def r1():
    man, txt, meta = b"doc_id,sha256\n", b"[[page 1]]\nsynthetic\n", b"{}"
    base = {"data/manifest.csv": ent(man), "data/text/d1.txt": ent(txt), "data/meta/d1.json": ent(meta)}
    h40, h64 = "a" * 40, "b" * 64
    bad = {"null": None, "list": [], "string": "x", "number": 7, "empty_object": {}, "no_size": {"blob_id": h40},
           "bool_size": {"size": True, "blob_id": h40}, "negative_size": {"size": -1, "blob_id": h40},
           "float_size": {"size": 1.5, "blob_id": h40}, "no_ids": {"size": 1}, "upper_blob": {"size": 1, "blob_id": "A" * 40},
           "blob_newline": {"size": 1, "blob_id": h40 + "\n"}, "bad_lfs": {"size": 1, "blob_id": h40, "lfs_sha256": "zz"}}
    res = {"all_present": digest(base)}
    for dep in ("data/manifest.csv", "data/text/d1.txt", "data/meta/d1.json"):
        t = dict(base); t.pop(dep)
        res[f"absent:{dep}"] = digest(t)
        for name, v in bad.items():
            res[f"{name}:{dep}"] = digest(dict(base, **{dep: v}))
    digests = {k: v for k, v in res.items() if v.startswith("DIGEST")}
    by = {}
    for k, v in digests.items():
        by.setdefault(v, []).append(k)
    emit("R1 absent versus malformed identity per dependency", states=len(res),
         states_producing_a_digest=sorted(digests), shared_digests={v: ks for v, ks in by.items() if len(ks) > 1},
         malformed_states_unverified=sum(1 for k, v in res.items() if v == "UNVERIFIED CORPUS_TREE_MALFORMED"),
         malformed_states_total=3 * len(bad))
    # a malformed identity on a path the reconciliation does NOT depend on
    emit("R1b malformed identity outside the dependency set", unrelated_malformed=digest(dict(base, **{"docs/other.bin": None})),
         prefix_record_key=digest(dict(base, **{"prefix:data/text/": {"files": ["data/text/d1.txt"]}})),
         same_as_all_present=digest(dict(base, **{"docs/other.bin": None})) == res["all_present"])

def r2():
    """A forged retained entry for a path the pinned revision does NOT list, under a prefix that is re-listed live."""
    hf_fetch._CACHES.clear()
    root = tmp("r2")
    url = "https://example.invalid/d1.pdf"
    raw = "c" * 64
    man = ("doc_id,type,status,source_url,sha256,retrieved_at\n" + f"d1,act,unknown,{url},{raw},2026-11-01T00:00:00Z\n").encode()
    txt = b"[[page 1]]\nsynthetic text of d1\n"
    live = {"data/manifest.csv": man, "data/text/d1.txt": txt}       # the revision lists NO metadata record for d1
    fake = fake_hf.FakeHF({(RID, REV): live}, lfs_suffixes=())
    ls, op = fake.transport(RID, REV)
    first = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
    first.fetch(sorted(set(first.list_prefix("data/meta")) | set(first.list_prefix("data/text")) | {"data/manifest.csv"}))
    def state(label):
        try:   # ADAPTED (closure replay): the tool may refuse the revision itself now; recorded, not raised
            rev = R.Revision(root, REV, RID, [])
        except R.Unverified as exc:
            return {"revision": "UNVERIFIED " + exc.code}
        out = {"inputs_digest": R.corpus_inputs_sha256(rev)[0][:12], "meta_entry": rev.entry("data/meta/d1.json") is not None}
        try:
            basis = E.load_basis(CO)
            adm = E.admission_records({"data/manifest.csv": rev.read("data/manifest.csv")})
            out["verdict"] = list(R.decide(rev, "d1", "data/text/d1.txt", basis, adm, need_text=False)[1])
        except Exception as exc:
            out["verdict"] = f"NOT_EXERCISED {type(exc).__name__}: {str(exc)[:80]}"
        return out
    before = state("before")
    forged = json.dumps({"doc_id": "d1", "sha256": raw, "source_url": url, "access_marking": "synthetic marking"}).encode()
    tf, xf = root / "trees" / KEY / f"{REV}.json", root / "index" / KEY / f"{REV}.json"
    t = json.loads(tf.read_text()); t["data/meta/d1.json"] = ent(forged); tf.write_text(json.dumps(t))
    x = json.loads(xf.read_text()); x["data/meta/d1.json"] = {"sha256": sha(forged), "bytes": len(forged)}; xf.write_text(json.dumps(x))
    obj = root / "cas" / sha(forged)[:2] / sha(forged)
    obj.parent.mkdir(parents=True, exist_ok=True); obj.write_bytes(forged)
    hf_fetch._CACHES.clear()
    fake.listed.clear()
    second = None
    try:   # ADAPTED (closure replay): construction is inside the try so a refusal at load is recorded
        second = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)       # a later connected (live) run
        listed = sorted(set(second.list_prefix("data/meta")) | set(second.list_prefix("data/text")) | {"data/manifest.csv"})
        second.fetch(listed)
        live_run = "COMPLETED"
    except BuildRefused as exc:
        live_run, listed = "REFUSED " + exc.code, []
    after = state("after")
    emit("R2 forged retained entry for an unlisted path under a live-relisted prefix", live_run=live_run,
         live_listing_names_forged_path="data/meta/d1.json" in listed,
         forged_entry_still_in_tree_file="data/meta/d1.json" in json.loads(tf.read_text()),
         forged_path_marked_authenticated=second is not None and "data/meta/d1.json" in second._rs.authenticated,
         reconcile_before=before, reconcile_after=after)
    # control: the same forged entry when the path is REQUESTED is refused
    try:
        if second is None:
            second = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
        second.fetch(["data/meta/d1.json"]); ctl = "ACCEPTED"
    except BuildRefused as exc:
        ctl = "REFUSED " + exc.code
    emit("R2 control: the forged path requested directly", outcome=ctl)

for fn in (r1, r2):
    try: fn()
    except Exception as exc: emit(fn.__name__, outcome="PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-600:])
