"""Independent adverse probes of residual correction 6 (G06 parity rule version 2).
usage: python -B adv_g06.py <candidate checkout> <scratch dir>. JSON-line observations; synthetic fixture bytes only."""
import copy, dataclasses, hashlib, json, shutil, sys, tempfile, traceback
from pathlib import Path
CO, SCR = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SCR.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(CO / "app" / "importer"), str(CO / "app" / "importer" / "tests"), str(CO / "app" / "contract")]
import c16_cases as cc
from mimamsa_importer import configure_site, import_release, parity, reference_s3a
from test_v3a02_g06_binding import _bundle

sha = lambda b: hashlib.sha256(b).hexdigest()
def emit(case, **kw): print(json.dumps({"case": case, **kw}, sort_keys=True, default=str), flush=True)
def tmp(n): return Path(tempfile.mkdtemp(prefix=n + "-", dir=SCR))

def explain(a, b, ta, tb):
    """Exactly the sequence parity.checked applies."""
    try:   # ADAPTED (closure replay): the rule's own public sequence, exactly what parity.checked applies
        q, problems = parity.g06_problems(a, b, ta, tb)
    except Exception as exc:   # an unhandled error is not an acceptance; recorded as such
        CRASHES.append(type(exc).__name__)
        return set(), [f"comparator raised {type(exc).__name__}"]
    return q, problems

CRASHES = []

def pair(root, candidates=None):
    hn = cc.C16Harness(root / "work")
    if candidates is not None:
        real = cc.write_bundle
        def wb(path, m, **kw):
            kw.pop("candidates", None)   # ADAPTED (closure replay): c16_cases.bundle now passes candidates=[] itself
            return real(path, m, candidates=candidates(hn), **kw)
        cc.write_bundle = wb
    try:
        b, _ = _bundle(hn, substitute=True)
    finally:
        if candidates is not None:
            cc.write_bundle = real
    site, ref_site = root / "site", root / "ref-site"
    configure_site(site, exclusion_channel="none")
    shutil.copytree(site, ref_site)
    kw = dict(trusted_public_key=hn.pub, mode="development", register=cc.REGISTER, exclusions=None)
    ref = reference_s3a.import_release(b, ref_site, **kw)
    new = import_release(b, site, **kw)
    ta, tb = parity._tree(ref_site), parity._tree(site)
    for t in (ta, tb):
        if t.get("SITE_OPERATION.lock") == b"":
            del t["SITE_OPERATION.lock"]
    return dataclasses.asdict(ref), dataclasses.asdict(new), ta, tb, hn

def gen(t): return next(k.rsplit("/", 1)[0] + "/" for k in t if k.endswith("/generation.json"))

def g1_baseline_and_sweeps():
    a, b, ta, tb, hn = pair(tmp("g1"))
    q, problems = explain(a, b, ta, tb)
    emit("G1 genuine pair", accepted=not problems, copies=len(q), rule=parity.G06_RULE, problems=problems[:3])
    g = gen(ta)
    # tree sweep: every single-file deletion, one-byte change, reversion to the reference content, JSON re-serialisation
    acc = {"delete": [], "flip": [], "revert": [], "reserialise": [], "add_empty_dir": []}
    for k in sorted(tb):
        t = dict(tb); t.pop(k)
        if not explain(a, b, ta, t)[1]: acc["delete"].append(k[len(g):] if k.startswith(g) else k)
        if tb[k] != b"<dir>":
            t = dict(tb); t[k] = tb[k][:-1] + bytes([tb[k][-1] ^ 1]) if tb[k] else b"x"
            if not explain(a, b, ta, t)[1]: acc["flip"].append(k)
            if k in ta and ta[k] != tb[k]:
                t = dict(tb); t[k] = ta[k]
                if not explain(a, b, ta, t)[1]: acc["revert"].append(k)
            if k.endswith(".json"):
                try:
                    alt = json.dumps(json.loads(tb[k]), sort_keys=True, indent=4).encode()
                    if alt != tb[k]:
                        t = dict(tb); t[k] = alt
                        if not explain(a, b, ta, t)[1]: acc["reserialise"].append(k)
                except ValueError:
                    pass
    t = dict(tb); t[g + "syn-empty-dir"] = b"<dir>"
    if not explain(a, b, ta, t)[1]: acc["add_empty_dir"].append("syn-empty-dir")
    emit("G1 single-change sweep of the streaming site", files=len(tb), false_acceptances={k: v[:6] for k, v in acc.items()},
         false_acceptance_count=sum(len(v) for v in acc.values()))
    # ImportResult sweep: perturb each field of the streaming result
    hits = []
    def perturb(v):
        if isinstance(v, bool): return not v
        if isinstance(v, int): return v + 1
        if isinstance(v, str): return v + "x"
        if isinstance(v, list): return v + ["syn-extra"]
        if isinstance(v, dict): return dict(v, syn_extra=1)
        return "syn"
    for k in sorted(b):
        if k == "c16": continue
        b2 = copy.deepcopy(b); b2[k] = perturb(b2[k])
        if not explain(a, b2, ta, tb)[1]: hits.append(k)
    for k in sorted(b["c16"]):
        b2 = copy.deepcopy(b); b2["c16"][k] = perturb(b2["c16"][k])
        if not explain(a, b2, ta, tb)[1]: hits.append("c16." + k)
    for k in sorted(b["c16"].get("accounting_digests") or {}):
        b2 = copy.deepcopy(b); b2["c16"]["accounting_digests"][k] = "0" * 64
        if not explain(a, b2, ta, tb)[1]: hits.append("c16.accounting_digests." + k)
    b2 = copy.deepcopy(b); b2["c16"]["accounting_digests"]["syn_extra"] = "0" * 64
    if not explain(a, b2, ta, tb)[1]: hits.append("c16.accounting_digests.<added key>")
    for i, c in enumerate(b["c16"]["copies"]):
        for f in sorted(c):
            b2 = copy.deepcopy(b); b2["c16"]["copies"][i][f] = perturb(c[f])
            if not explain(a, b2, ta, tb)[1]: hits.append(f"c16.copies[{i}].{f}")
    emit("G1 single-field sweep of the streaming ImportResult", perturbed_fields_accepted=hits,
         comparator_raised_instead_of_reporting=len(CRASHES), raised_types=sorted(set(CRASHES)))
    return a, b, ta, tb

def refresh(t):
    """Recompute generation.json c16.files hashes for the files present (the fixture's own serialisation)."""
    g = gen(t); k = g + "generation.json"
    ser = parity._serializer(t[k], "json")
    j = json.loads(t[k])
    j["c16"]["files"] = {p: (sha(t[g + p]) if g + p in t else v) for p, v in j["c16"]["files"].items()}
    t[k] = ser(j)

def g2_shared_receipt(a, b, ta, tb):
    g = gen(ta); rel = g + "c16/resolved_receipts.json"
    ra, rb = json.loads(ta[rel]), json.loads(tb[rel])
    q, _ = parity._q_copies(a, b)
    gone = [r for r in ra if (r["doc_id"], r["sha256"]) in q]
    surv = next(c for c in b["c16"]["copies"] if (c["doc_id"], c["sha256"]) not in q)
    survivor = dict(gone[0], doc_id=surv["doc_id"], sha256=surv["sha256"], admission_id=surv["admission_id"]) if gone else None
    removed = sorted(k for k in ta if k.startswith(g + "registers/receipts/") and k not in tb)
    if not gone or not removed:
        emit("G2 shared receipt", outcome="NOT_EXERCISED", reason="no receipt file is removed in the fixture"); return
    target = next(r for r in gone if g + f"registers/receipts/{r['receipt_sha256']}.json" in removed)
    extra = dict(survivor, gate_id="G99_SYNTHETIC_SHARED", receipt_sha256=target["receipt_sha256"])
    sa, sb = parity._serializer(ta[rel], "json"), parity._serializer(tb[rel], "json")
    key = lambda r: (r["doc_id"], r["gate_id"])
    ta2 = dict(ta); ta2[rel] = sa(sorted(ra + [extra], key=key)); refresh(ta2)
    f = g + f"registers/receipts/{target['receipt_sha256']}.json"
    drop = dict(tb); drop[rel] = sb(sorted(rb + [extra], key=key)); refresh(drop)          # file removed although still referenced
    keep = dict(drop); keep[f] = ta[f]
    jk = json.loads(keep[g + "generation.json"]); jk["c16"]["files"][f[len(g):]] = sha(ta[f])
    keep[g + "generation.json"] = parity._serializer(tb[g + "generation.json"], "json")(jk); refresh(keep)
    p_drop, p_keep = explain(a, b, ta2, drop)[1], explain(a, b, ta2, keep)[1]
    emit("G2 receipt shared with a surviving copy", removed_while_referenced="REJECTED" if p_drop else "ACCEPTED",
         kept_while_referenced="ACCEPTED" if not p_keep else "REJECTED", detail=(p_drop[:1] + p_keep[:2]))
    # ADDED (closure replay): the same 'kept' tree with the directory entry of the kept file restored (the original
    # construction restores the file but not its now-empty parent directory, which the site tree records as <dir>)
    keep2 = dict(keep); d = f.rsplit("/", 1)[0]
    if ta.get(d) == b"<dir>":
        keep2[d] = b"<dir>"
    p_keep2 = explain(a, b, ta2, keep2)[1]
    emit("G2b receipt shared with a surviving copy, directory entry restored",
         kept_while_referenced="ACCEPTED" if not p_keep2 else "REJECTED", detail=p_keep2[:2])

def g3_candidate_of_quarantined_document():
    def cands(hn):
        return [{"contract_version": "1.0.0", "record_kind": "candidate", "candidate_id": "syn:edge:adv-001", "candidate_type": "graph_edge",
                 "source_doc_id": cc.DOC_A, "anchors": [{"source_copy_sha256": cc.h(hn.cp.a), "page": 1}],
                 "extractor": {"name": "synthetic-extract", "version": "0.0.1", "artefact_commit": "a" * 40, "author_id": "syn-author"},
                 "status": "AUTOMATED_CANDIDATE_NOT_VERIFIED", "capability_restriction": "NON_OPERATIONAL_RESEARCH_ONLY", "evaluation_ref": None,
                 "payload": {"relation": "CITES_JUDGMENT", "source_node": "JUD:synthetic", "target": {"resolved": False, "node_id": None, "raw_reference": "Synthetic v. Invented"},
                             "confidence": "extracted", "has_legal_effect": False, "evidence_text": "synthetic"}}]
    a, b, ta, tb, hn = pair(tmp("g3"), candidates=cands)
    g = gen(ta)
    q, problems = explain(a, b, ta, tb)
    ga, gb = json.loads(ta[g + "generation.json"]), json.loads(tb[g + "generation.json"])
    emit("G3 genuine import, quarantined document carries a candidate",
         reference_serves_candidate=a["verified"]["candidates"], streaming_serves_candidate=b["verified"]["candidates"],
         reference_refused=a.get("refused_reasons"), streaming_refused=b.get("refused_reasons"),
         candidate_rows=[len(parity._jsonl(t[g + "records/candidates.jsonl"])) for t in (ta, tb)],
         rule_accepts_genuine_streaming_output=not problems, problems=problems[:4])
    if not a["verified"]["candidates"]:
        return
    # adverse: the streaming site KEEPS the candidate of the quarantined document on every serving surface
    b2, tb2 = copy.deepcopy(b), dict(tb)
    b2["verified"]["candidates"] = list(a["verified"]["candidates"])
    tb2[g + "records/candidates.jsonl"] = ta[g + "records/candidates.jsonl"]
    j = json.loads(tb2[g + "generation.json"])
    j["servable"]["candidates"] = ga["servable"]["candidates"]
    j["item_document"]["candidates"] = ga["item_document"]["candidates"]
    j["candidate_evidence"] = ga["candidate_evidence"]
    tb2[g + "generation.json"] = parity._serializer(tb[g + "generation.json"], "json")(j)
    p2 = explain(a, b2, ta, tb2)[1]
    emit("G3 adverse: candidate of the quarantined document kept servable", rule="ACCEPTED" if not p2 else "REJECTED", problems=p2[:3])

for fn in (g1_baseline_and_sweeps, g3_candidate_of_quarantined_document):
    try:
        r = fn()
        if fn is g1_baseline_and_sweeps:
            try: g2_shared_receipt(*r)
            except Exception as exc: emit("g2_shared_receipt", outcome="PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-500:])
    except Exception as exc:
        emit(fn.__name__, outcome="PROBE_ERROR", error=f"{type(exc).__name__}: {exc}"[:300], tb=traceback.format_exc()[-700:])
