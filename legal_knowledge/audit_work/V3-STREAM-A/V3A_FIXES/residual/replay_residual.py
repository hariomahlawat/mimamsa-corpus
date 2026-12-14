"""Deterministic replay of the six residual findings of the independent review (b83b8973) against one checkout.

usage: python -B replay_residual.py <checkout> <scratch dir>
Prints one JSON line per case: {"case", "outcome", ...}. Uses only interfaces present in BOTH the previous candidate
(fbd469a5) and the corrected one, so the same script is the differential. Synthetic, invented content only; fake
transport; no network; nothing outside <scratch dir> is written."""
import copy
import dataclasses
import json
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

CO = Path(sys.argv[1]).resolve()
SCR = Path(sys.argv[2]).resolve()
SCR.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(CO / "app" / "kbuild"), str(CO / "app" / "kbuild" / "tests"), str(CO / "app" / "contract"),
                str(CO / "app" / "importer"), str(CO / "app" / "importer" / "tests"), str(CO / "tests"),
                str(CO / "tools" / "legal_audit")]


def emit(case, outcome, **kw):
    print(json.dumps({"case": case, "outcome": outcome, **kw}, sort_keys=True), flush=True)


def tmp(name):
    p = Path(tempfile.mkdtemp(prefix=name + "-", dir=SCR))
    return p


def refused(fn):
    from mimamsa_kbuild.errors import BuildRefused
    try:
        fn()
        return None
    except BuildRefused as exc:
        return exc.code


def case(fn):
    try:
        fn()
    except Exception as exc:   # reported, never hidden
        emit(fn.__name__, "PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-600:])
    return fn


@case
def f1_retained_identity_without_index():
    import fake_hf
    from mimamsa_kbuild import hf_fetch
    from test_cas_integrity_contract import RID, REV, T, disk, sha
    for lfs in (False, True):
        root = tmp("f1")
        authentic, alternate = b"authentic synthetic text\n", b"alternate synthetic fixture bytes\n"
        path = "data/text/r.txt"
        fake = fake_hf.FakeHF({(RID, REV): {path: authentic}}, lfs_suffixes=(".txt",) if lfs else ())
        ls, op = fake.transport(RID, REV)
        hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T).fetch([path])
        tf = next((root / "trees").rglob("*.json"))
        ixf = next((root / "index").rglob("*.json"))
        t = disk(tf)
        t[path] = fake._entry(path, alternate)
        tf.write_text(json.dumps(t), encoding="utf-8")
        ix = disk(ixf)
        ix.pop(path)
        ixf.write_text(json.dumps(ix), encoding="utf-8")
        fake.tamper[path] = alternate
        hf_fetch._CACHES.clear()
        fake.listed.clear()
        r = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
        code = refused(lambda: r.fetch([path]))
        readable = None
        if code is None:
            readable = sha(r.read(path)) == sha(alternate)
        emit("F1 retained identity without index (" + ("lfs" if lfs else "git") + ")",
             "REFUSED " + code if code else "ACCEPTED",
             listed_live=path in fake.listed, alternate_indexed=disk(ixf).get(path, {}).get("sha256") == sha(alternate),
             alternate_readable_downstream=readable)


@case
def f2_quarantine_alias_durability():
    import fake_hf
    from mimamsa_kbuild import hf_fetch
    from test_cas_integrity_contract import RID, REV, T, disk, sha
    root = tmp("f2")
    content = b"synthetic content later restricted\n"
    fake = fake_hf.FakeHF({(RID, REV): {"alias.bin": content, "unrelated.bin": b"unrelated synthetic\n"}})
    ls, op = fake.transport(RID, REV)
    hf_fetch._CACHES.clear()
    stale = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
    stale.fetch(["alias.bin"])
    saved = dict(hf_fetch._CACHES)
    hf_fetch._CACHES.clear()
    other = hf_fetch.PinnedRepo(RID, REV, root, lister=ls, opener=op, transfer=T)
    other.quarantine(sha(content))
    after_quarantine = "alias.bin" in disk(other.index_file)
    hf_fetch._CACHES.clear()
    hf_fetch._CACHES.update(saved)
    stale.fetch(["unrelated.bin"])
    restored = "alias.bin" in disk(stale.index_file)
    emit("F2 quarantine alias durability across writers", "ALIAS_RESTORED" if restored else "ALIAS_STAYS_REMOVED",
         alias_after_quarantine=after_quarantine, alias_after_stale_write=restored,
         quarantined_object_preserved=(root / "quarantine" / sha(content)).is_file(),
         reusable_afterwards=stale.cached("alias.bin") is not None)


@case
def f3_archive_envelope_eligibility():
    from mimamsa_kbuild import hf_fetch, stages
    import test_receipts_transport as receipts
    from test_cas_integrity_contract import _archive_setup, register
    root = tmp("f3")
    recs, pin, _, subject = _archive_setup(root)
    name, data = sorted(recs.items())[0]
    got = stages._transported_receipts(subject, pin, receipts.BASE, register(data), hf_fetch.FetchStats())
    staged = sorted(got)
    emit("F3 archive envelope and receipt list of a denied member",
         "CONTAINERS_STAGED" if (pin["archive_path"] in got or pin["receipt_list_path"] in got) else "CONTAINERS_WITHHELD",
         archive_in_s1_output=pin["archive_path"] in got, receipt_list_in_s1_output=pin["receipt_list_path"] in got,
         denied_member_in_s1_output=receipts.BASE + name in got, s1_output_files=len(staged))


@case
def f4_staged_read_after_register_transition():
    import fake_hf
    from mimamsa_kbuild import hf_fetch, stages
    from test_cas_integrity_contract import _real_area, sha
    root = tmp("f4")
    fake, rows, ctx, _ = _real_area(root)
    c = ctx("b")
    stages.s1_fetch(c, c.stage_dir("S1"))
    inv = json.loads((c.stage_dir("S1") / "INVENTORY.json").read_text(encoding="utf-8"))
    path = f"data/text/{rows[0]['doc_id']}.txt"
    target = next(f["sha256"] for h in inv["hf"] for f in h["files"] if f["path"] == path)
    nlink = (c.stage_dir("S1") / "cache" / target).stat().st_nlink
    ls, op = fake.routed()
    hf_fetch.PinnedRepo(fake_hf.REPO, fake_hf.CANON_REV, root / "cache", lister=ls, opener=op).quarantine(target)
    src = stages.INPUT_REPO / stages.LOCAL_INPUTS[0][1]
    reg = json.loads(src.read_text(encoding="utf-8"))
    reg["items"].append({"restriction_id": "SYN-RESIDUAL-4", "source_sha256": target})
    active = root / "active-repo"
    (active / stages.LOCAL_INPUTS[0][1]).parent.mkdir(parents=True)
    (active / stages.LOCAL_INPUTS[0][1]).write_text(json.dumps(reg), encoding="utf-8")
    old_repo = stages.INPUT_REPO
    stages.INPUT_REPO = active
    try:
        got = {}

        def read():
            got["bytes"] = stages.Inputs(c, with_s3=False).blob(target)
        code = refused(read)
        fresh = stages.s1_fresh(c)
    finally:
        stages.INPUT_REPO = old_repo
    emit("F4 old staged hard link read after a register transition",
         "REFUSED " + code if code else "READABLE",
         staged_link_count=nlink, quarantined=(root / "cache" / "quarantine" / target).is_file(),
         bytes_returned=("bytes" in got and sha(got["bytes"]) == target), s1_still_fresh=fresh)


@case
def f5_absent_vs_malformed_metadata_identity():
    import miml_public_reconcile as R
    import test_miml_public_reconcile as T
    import unittest
    t = T.Reconcile("test_baseline_pass")
    t.setUp()
    try:
        f = t.f
        f.add("regs-restricted", 20)
        f.set_register([{"doc_id": "regs-restricted"}])
        f.publish(T.REV2)
        f.build_index(T.REV2)
        tp = f.cache / "trees" / T.REPO_ID.replace("/", "--") / f"{T.REV2}.json"
        orig = tp.read_text(encoding="utf-8")
        meta = "data/meta/regs-restricted.json"
        out = {}
        for label, val in (("absent", None), ("non_object", "not-an-object"), ("object_without_identity", {"size": 3})):
            tree = json.loads(orig)
            if label == "absent":
                tree.pop(meta, None)
            else:
                tree[meta] = val
            tp.write_text(json.dumps(tree), encoding="utf-8")
            r = f.reconcile(T.REV2)
            out[label] = {"result": r["result"], "code": r.get("code"), "inputs": r.get("corpus_inputs_sha256"),
                          "tree": r.get("corpus_tree_sha256")}
        tp.write_text(orig, encoding="utf-8")
    finally:
        t.tearDown()
    same = [k for k in ("non_object", "object_without_identity")
            if out[k]["inputs"] is not None and out[k]["inputs"] == out["absent"]["inputs"]]
    emit("F5 absent versus malformed metadata identity at a restricted document",
         "SAME_INPUTS_DIGEST" if same else "DISTINGUISHED",
         collides_with_absent=same, results={k: [v["result"], v["code"]] for k, v in out.items()},
         tree_digests_differ=len({v["tree"] for v in out.values()}) == 3)


@case
def f6_g06_oracle_false_acceptances():
    for m in ("test_v3a02_g06_binding", "c16_cases"):   # same module names exist under app/kbuild/tests
        sys.modules.pop(m, None)
    sys.path.insert(0, str(CO / "app" / "importer" / "tests"))
    sys.path.insert(0, str(CO / "app" / "importer"))
    from mimamsa_importer import parity
    import test_parity_g06_rule as G
    root = tmp("f6")
    a, b, ta, tb = G._pair(root)
    q, problems = parity._q_copies(a, b)
    assert problems == []
    g = next(k.rsplit("/", 1)[0] + "/" for k in ta if k.endswith("/generation.json"))
    accepted, rejected = [], []

    def judge(name, aa, bb, tta, ttb):
        p = parity._g06_result(aa, bb, q) or parity._g06_tree(tta, ttb, q)
        (rejected if p else accepted).append(name)
    judge("genuine (positive control)", a, b, ta, tb)
    for name, rel in (("restored prior decision eligibility", "C16_DECISION_INDEX.json"),
                      ("unchanged materialised verdicts", g + "c16/verdicts.json"),
                      ("stale resolved receipts", g + "c16/resolved_receipts.json"),
                      ("unchanged incorrect site accounting", g + "registers/source_accounting.site.json")):
        judge(name, a, b, ta, dict(tb, **{rel: ta[rel]}))
    bb = copy.deepcopy(b)
    bb["c16"]["accounting"] = copy.deepcopy(a["c16"]["accounting"])
    judge("unchanged incorrect result accounting", a, bb, ta, tb)
    rel = g + "records/derived_text.jsonl"
    removed = [k for k in ta if k.startswith(g + "derived/") and k not in tb][0]
    row = json.dumps({"doc_id": "zz-synthetic-surviving-doc", "text_sha256": removed.rsplit("/", 1)[1][:-4]},
                     sort_keys=True).encode() + b"\n"
    judge("shared derivative removed while still referenced", a, b, dict(ta, **{rel: ta[rel] + row}),
          dict(tb, **{rel: tb[rel] + row}))
    emit("F6 G06 parity oracle", "FALSE_ACCEPTANCES" if len(accepted) > 1 else "ONLY_GENUINE_ACCEPTED",
         accepted=accepted, rejected=rejected, rule=parity.G06_RULE)
