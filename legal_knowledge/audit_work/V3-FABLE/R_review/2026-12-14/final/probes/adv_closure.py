"""Independent adverse probes of the integrity boundary closure (candidate 1e6b88dd, code 9aa35167).
usage: python -B adv_closure.py <candidate checkout> <scratch dir>. Observations as JSON lines; synthetic bytes only.
Each case records what happened; none asserts a pass."""
import hashlib, json, os, sys, tempfile, time, traceback
from pathlib import Path
CO, SCR = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SCR.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(CO / "app" / "kbuild"), str(CO / "app" / "kbuild" / "tests"), str(CO / "app" / "contract"), str(CO / "tools" / "legal_audit")]
import fake_hf
from mimamsa_kbuild import hf_fetch, real_corpus, stages, miml_integration as MI
from mimamsa_kbuild.errors import BuildRefused
import miml_public_reconcile as R

RID, REV = "fixture/adverse", "a" * 40
KEY = RID.replace("/", "--")
T = hf_fetch.Transfer(max_workers=2, max_bytes_per_second=0, min_free_disk_bytes=0, retries=0)
PFX = list(real_corpus.RECONCILE_PREFIXES)
BIND = {"corpus_source": "HF_REVISION"}
sha = lambda b: hashlib.sha256(b).hexdigest()
def emit(case, **kw): print(json.dumps({"case": case, **kw}, sort_keys=True), flush=True)
def tmp(n): return Path(tempfile.mkdtemp(prefix=n + "-", dir=SCR))
def ent(b): return {"size": len(b), "blob_id": fake_hf.blob_id(b), "lfs_sha256": None}
def code(fn):
    try:
        return "OK", fn()
    except BuildRefused as exc:
        return "REFUSED " + exc.code, None
    except R.Unverified as exc:
        return "UNVERIFIED " + exc.code, None


def s1(root, live):
    """What S1 does for the reconcile inputs: live listing, live identities, then bytes. Returns (repo, fake, S1 digests)."""
    hf_fetch._CACHES.clear()
    fake = fake_hf.FakeHF({(RID, REV): live}, lfs_suffixes=())
    ls, op = fake.transport(RID, REV)
    cr = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
    listing = {p: sorted(cr.list_prefix(p)) for p in PFX}
    paths = real_corpus.reconcile_dependency_paths(listing)
    deps = real_corpus.reconcile_dependency_sha256(cr.tree(paths), paths)
    cr.fetch([p for p in paths if p in live])
    return cr, fake, real_corpus.reconcile_listing_sha256(listing), deps


def tool(root):
    """The reconcile tool's view of the same cache: (state, listing digest, dependency digest)."""
    st, rev = code(lambda: R.Revision(root, REV, RID, []))
    if rev is None:
        return {"revision": st}
    return {"revision": "OK", "bound": rev.listing_bound,
            "listing": R.listing_sha256(rev.listing) if rev.listing_bound else None,
            "deps": R.dependency_sha256(rev)[0] if rev.listing_bound else None}


def consumer(t, s1_listing, s1_deps):
    if t.get("revision") != "OK":
        return [t["revision"]]
    rep = {"corpus_listing_sha256": t["listing"], "corpus_dependency_sha256": t["deps"]}
    return [i["code"] for i in (MI.listing_issues(rep, BIND, s1_listing) or MI.dependency_issues(rep, BIND, s1_deps))]


def forge(root, path, data, in_prefix_record):
    tf, xf = root / "trees" / KEY / f"{REV}.json", root / "index" / KEY / f"{REV}.json"
    t = json.loads(tf.read_text()); t[path] = ent(data)
    if in_prefix_record:
        k = "prefix:" + next(p for p in PFX if path.startswith(p))
        t[k] = dict(t[k], files=sorted(set(t[k]["files"]) | {path}))
    tf.write_text(json.dumps(t))
    x = json.loads(xf.read_text()); x[path] = {"sha256": sha(data), "bytes": len(data)}; xf.write_text(json.dumps(x))
    obj = root / "cas" / sha(data)[:2] / sha(data)
    obj.parent.mkdir(parents=True, exist_ok=True); obj.write_bytes(data)


LIVE = {"data/manifest.csv": b"doc_id,sha256\n", "data/text/d1.txt": b"[[page 1]]\nsynthetic text of d1\n",
        "data/text/d2.txt": b"[[page 1]]\nsynthetic text of d2\n", "data/meta/d2.json": b'{"doc_id": "d2"}'}


def c1_consistent_forgery_between_s1_and_s2():
    """Offline, between S1 and S2: forged metadata for d1 (text only at the revision), made fully self-consistent."""
    out = {}
    for label, in_rec in (("tree_index_cas_only", False), ("tree_index_cas_and_prefix_record", True)):
        root = tmp("c1")
        _, fake, l1, d1 = s1(root, LIVE)
        base = tool(root)
        forge(root, "data/meta/d1.json", b'{"doc_id": "d1", "access_marking": "synthetic marking"}', in_rec)
        after = tool(root)
        hf_fetch._CACHES.clear(); fake.listed.clear()
        ls, op = fake.transport(RID, REV)
        later = code(lambda: [hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T).list_prefix(p) for p in PFX])[0]
        out[label] = {"unforged_tool_equals_s1": [base.get("listing") == l1, base.get("deps") == d1],
                      "tool_revision_after": after["revision"], "consumer_issues_after": consumer(after, l1, d1),
                      "later_live_listing": later}
    emit("C1 self-consistent forged dependency between S1 and S2", **out)


def c2_listed_identity_substituted():
    """A listed dependency's identity rewritten consistently (tree, index, object); the listing is unchanged."""
    root = tmp("c2")
    _, fake, l1, d1 = s1(root, LIVE)
    forge(root, "data/meta/d2.json", b'{"doc_id": "d2", "access_marking": "synthetic marking"}', False)
    after = tool(root)
    emit("C2 listed dependency identity substituted between S1 and S2", tool_revision=after["revision"],
         listing_unchanged=after.get("listing") == l1, dependency_digest_unchanged=after.get("deps") == d1,
         consumer_issues=consumer(after, l1, d1))


def c3_unbound_listing():
    """S1 recorded nothing (an older plan), or the report carries no digests: must refuse, never pass."""
    root = tmp("c3")
    _, _, l1, d1 = s1(root, LIVE)
    t = tool(root)
    emit("C3 unbound listing or dependencies", s1_listing_missing=consumer(t, None, d1), s1_deps_missing=consumer(t, l1, None),
         report_listing_missing=consumer(dict(t, listing=None), l1, d1), report_deps_missing=consumer(dict(t, deps=None), l1, d1),
         newline_suffixed_digest=consumer(t, l1 + "\n", d1), fixture_mirror_exempt=MI.listing_issues({}, {"corpus_source": "FIXTURE_MIRROR"}, None))


def c4_torn_ledger_recovery():
    """A tombstone append interrupted at each byte offset of the line the code itself writes: what does recovery keep?"""
    data = b"synthetic quarantined content\n"
    s = sha(data)
    rec = {"sha256": s, "object": s, "other_hard_links": 0, "reason": "RESTRICTED_SHA256",
           "action": "moved out of usable cache state; awaiting authorised cleanup"}
    line = (json.dumps(rec, sort_keys=True) + "\n").encode()
    names_sha = [n for n in range(1, len(line)) if s.encode() in line[:n]]
    kept, dropped_but_identifiable, refused_n, usable_after = 0, 0, 0, 0
    sample = None
    for n in sorted({names_sha[0], names_sha[len(names_sha) // 2], names_sha[-1], 5, len(line) - 1}):
        hf_fetch._CACHES.clear(); hf_fetch._CACHE_OWNERS.clear() if False else None
        root = tmp("c4")
        fake = fake_hf.FakeHF({(RID, REV): {"a.bin": data}}, lfs_suffixes=())
        ls, op = fake.transport(RID, REV)
        r = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
        r.fetch(["a.bin"])
        (root / "quarantine").mkdir(exist_ok=True)
        (root / "quarantine" / hf_fetch.QUARANTINE_LEDGER).write_bytes(line[:n])   # the append was torn; the object never moved
        hf_fetch._CACHES.clear()
        before = code(lambda: hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T))[0]
        st, summary = code(lambda: hf_fetch.recover_quarantine_ledger(root))
        if summary is None:
            refused_n += 1; continue
        hf_fetch._CACHES.clear()
        r2 = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
        st2, got = code(lambda: r2.fetch(["a.bin"]))
        usable = got is not None and "a.bin" in got
        ident = s.encode() in line[:n]
        if summary.get("tombstone_kept_from_fragment"):
            kept += 1
        elif ident:
            dropped_but_identifiable += 1
        usable_after += usable
        if ident and not summary.get("tombstone_kept_from_fragment") and sample is None:
            sample = {"fragment_bytes": n, "line_bytes": len(line), "before_recovery": before, "recovery": summary.get("action"),
                      "fetch_after_recovery_without_register": st2, "content_usable_again": usable,
                      "evidence_file_kept": (root / "quarantine" / summary["evidence_file"]).is_file()}
    emit("C4 torn tombstone append: recovery at sampled truncation offsets", offsets_where_fragment_names_the_sha=len(names_sha),
         line_bytes=len(line), sampled=5, tombstone_kept=kept, dropped_although_fragment_names_the_sha=dropped_but_identifiable,
         recovery_refused=refused_n, content_usable_after_recovery=usable_after, example=sample,
         key_order_in_written_line=[k for k in sorted(rec)])


def c5_register_freshness():
    """RegisterBinding against a temporary register file (the committed register is never touched)."""
    d = tmp("c5")
    p = d / "restricted_material.json"
    a = json.dumps({"items": [{"restriction_id": "SYN-A", "source_sha256": "1" * 64}]}).encode()
    b = json.dumps({"items": [{"restriction_id": "SYN-B", "source_sha256": "2" * 64}]}).encode()
    assert len(a) == len(b)
    p.write_bytes(a)
    real = stages.active_register_path
    stages.active_register_path = lambda: p
    try:
        rb = stages.RegisterBinding(sha(a), "S2")
        st = p.stat()
        # (i) an identity-preserving change: same size, modification time restored
        p.write_bytes(b); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        read_now = code(lambda: rb.check())[0]
        boundary_now = code(lambda: rb.check(force=True))[0]
        time.sleep(stages.REGISTER_RECHECK_SECONDS + 0.1)
        read_later = code(lambda: rb.check())[0]
        # (ii) an ordinary change is seen by the next read
        p.write_bytes(a); rb2 = stages.RegisterBinding(sha(a), "S2")
        time.sleep(0.02); p.write_bytes(b + b" ")
        read_changed = code(lambda: rb2.check())[0]
        # (iii) a change reverted between two boundary checks
        p.write_bytes(a); rb3 = stages.RegisterBinding(sha(a), "S2")
        p.write_bytes(b); p.write_bytes(a)
        reverted = code(lambda: rb3.check(force=True))[0]
        # (iv) register removed
        p.unlink()
        removed = code(lambda: rb3.check(force=True))[0]
    finally:
        stages.active_register_path = real
    wrapped = {sid: getattr(fn, "__wrapped_stage__", None) for sid, fn in stages.STAGES.items()}
    emit("C5 register freshness", identity_preserving_change={"staged_read_within_window": read_now, "boundary_check": boundary_now,
         "staged_read_after_window": read_later}, ordinary_change_next_read=read_changed,
         change_reverted_between_boundary_checks=reverted, register_removed=removed, stages_wrapped=wrapped)


for fn in (c1_consistent_forgery_between_s1_and_s2, c2_listed_identity_substituted, c3_unbound_listing, c4_torn_ledger_recovery, c5_register_freshness):
    try: fn()
    except Exception as exc: emit(fn.__name__, outcome="PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-900:])
