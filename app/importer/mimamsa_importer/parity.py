"""C16 S4-02 parity check (test hook, MIMAMSA_IMPORTER_PARITY=1): every FULL import also runs the frozen S3-A reference
importer (`reference_s3a.py`, parsed records in memory) on a copy of the site, then compares

  - the ImportResult, field by field (refusal reasons, contract codes, verified items, quarantine, C16 report);
  - the resulting site trees, byte for byte (quarantine names carry a timestamp and are compared without it);
  - an exception raised by the reference must be raised by the streaming importer with the same type and message.

A crash or tamper hook a test installs is honoured by the streaming importer only (the reference's crash points are
no-ops), so when only the streaming importer raises, there is nothing to compare and the exception propagates.
A DELTA bundle has no reference behaviour (the S3-A importer cannot apply deltas) and is not compared.
"""
from __future__ import annotations

import dataclasses
import re
import shutil
import tempfile
from pathlib import Path


class ParityError(AssertionError):
    pass


# ------------------------------------------------------------------ versioned expected difference (corrective P2 4.4)
# V3A-02 (G06 binding) postdates the frozen S3-A reference: a signed C16 copy whose SERVED derivative is not the
# G06-bound selection is quarantined by the streaming importer, while the reference (which has no G06 check) serves it.
# The reference is NOT changed to match. Instead this one rule, versioned, states the exact expected difference: applying
# the G06 quarantine to the reference's own outcome (for the copies the streaming importer marked
# C16_SERVED_TEXT_NOT_G06_BOUND) must give the streaming outcome exactly, in the ImportResult and in the site tree;
# anything else still fails. Every application is recorded in APPLIED (tests assert it) with the copies it covered.
# Version 2 (residual corrective, 2026-12-14): the expected site is DERIVED file by file from the reference (decision
# index, materialised verdicts, resolved receipts, site accounting, records, derivative and receipt files, generation
# file map and digests) and compared exactly; every derived change is mandatory, and a derivative or receipt file is
# removable only when no surviving row still references it.
# Version 3 (integrity boundary closure, 2026-12-14): the quarantine's consequences are derived per DOCUMENT, not per
# copy: a document is WITHDRAWN only when the quarantine removes its last servable copy (a copy served elsewhere or an
# established legacy record keeps it). A withdrawn document's candidates are withdrawn with it on every serving surface
# (verified/servable candidates, item_document, candidate_evidence, records/candidates.jsonl, locally_excluded);
# candidates of independently eligible documents and copies are preserved. The ImportResult accounting digests must
# carry exactly the reference's keys. Malformed copy records are reported, never raised.
G06_RULE = "c16-g06-expected-difference/3"
G06_CODE = "C16_SERVED_TEXT_NOT_G06_BOUND"
_NOT_SERVABLE = "C16_SUBJECT_NOT_SERVABLE"
APPLIED: list[dict] = []


def _copy_list(r: dict):
    v = (r.get("c16") or {}).get("copies", [])
    ok = isinstance(v, list) and all(isinstance(c, dict) and isinstance(c.get("doc_id"), str) and isinstance(c.get("sha256"), str)
                                     and isinstance(c.get("codes"), list) for c in v)
    return v if ok else None


def _q_copies(a: dict, b: dict) -> tuple[set, list[str]]:
    la, lb = _copy_list(a), _copy_list(b)
    if la is None or lb is None:
        return set(), ["a c16.copies value is malformed"]
    ca = {(c["doc_id"], c["sha256"]): c for c in la}
    cb = {(c["doc_id"], c["sha256"]): c for c in lb}
    problems = [] if set(ca) == set(cb) else ["the copy sets differ"]
    q = set()
    for k in sorted(set(ca) & set(cb)):
        x, y = ca[k], cb[k]
        if x == y:
            if G06_CODE in y["codes"]:
                problems.append(f"{k[0]}: G06 code without a G06 transition")
            continue
        q.add(k)
        want = dict(x, outcome="QUARANTINED", served=False, codes=sorted({*x["codes"], G06_CODE, _NOT_SERVABLE}))
        if not (x["outcome"] == "ELIGIBLE" and x["served"] is True and y == want):
            problems.append(f"{k[0]}: the copy difference is not the G06 quarantine of a served copy")
    if not q:
        problems.append("no copy carries the G06 transition")
    return q, problems


def withdrawn_documents(a: dict, q: set) -> set:
    """Documents the quarantine of copies `q` removes from service: those with no other served copy and no established
    legacy record in the REFERENCE outcome."""
    c16 = a.get("c16") or {}
    still = {c["doc_id"] for c in _copy_list(a) or [] if c.get("served") is True and (c["doc_id"], c["sha256"]) not in q}
    legacy = {x.get("doc_id") for x in c16.get("legacy") or [] if isinstance(x, dict) and x.get("established") is True}
    return {d for d, _ in q} - still - legacy


def candidate_documents(ta: dict) -> tuple[dict, list[str]]:
    """{candidate_id: source doc_id} from the reference generation's item_document (the importer's own binding)."""
    import json
    gens = [k for k in ta if k.startswith("generations/") and k.endswith("/generation.json") and k.count("/") == 2]
    if len(gens) != 1:
        return {}, ["the G06 rule applies to a site with exactly one generation"]
    try:
        cands = json.loads(ta[gens[0]])["item_document"]["candidates"]
        return {k: v[0] for k, v in cands.items()}, []
    except (KeyError, ValueError, TypeError, IndexError):
        return {}, ["the reference generation.json has no readable item_document.candidates"]


def g06_problems(a: dict, b: dict, ta: dict, tb: dict) -> tuple[set, list[str]]:
    """The complete G06 rule, in order (what `checked` applies): copies, ImportResult, site tree, result digests."""
    q, problems = _q_copies(a, b)
    if problems:
        return q, problems
    cand_doc, problems = candidate_documents(ta)
    if problems:
        return q, problems
    problems = _g06_result(a, b, q, cand_doc)
    if problems:
        return q, problems
    return q, _g06_tree(ta, tb, q, withdrawn_documents(a, q)) + _g06_digest(b, tb)


def _g06_result(a: dict, b: dict, q: set, cand_doc: dict | None = None) -> list[str]:
    from collections import Counter
    out = []
    docs = withdrawn_documents(a, q)
    n = len(q)
    for k in sorted(set(a) | set(b)):
        if k in ("c16", "verified"):
            continue
        if k not in a or k not in b or a[k] != b[k]:
            out.append(f"ImportResult.{k} differs")
    va, vb = a["verified"], b["verified"]
    if set(va) != set(vb):
        out.append("verified sections differ")
    for k in va:
        if k == "documents":
            want = [d for d in va[k] if d not in docs]
        elif k == "derived_text":
            want = [d for d in va[k] if d.split("@", 1)[0] not in docs]
        elif k == "candidates":
            if va[k] and cand_doc is None:
                out.append("candidate ownership is unknown; the candidate withdrawal cannot be derived")
                continue
            want = [x for x in va[k] if (cand_doc or {}).get(x) not in docs]
        else:
            want = va[k]
        if vb.get(k) != want:
            out.append(f"verified.{k} is not the reference minus the quarantined copies")
    xa, xb = a["c16"], b["c16"]
    if Counter(xb["codes"]) != Counter(xa["codes"]) + Counter({G06_CODE: n, _NOT_SERVABLE: n}):
        out.append("c16.codes is not the reference plus the G06 codes")
    for k in sorted(set(xa) | set(xb)):
        if k in ("codes", "copies", "accounting", "accounting_digests"):
            continue
        if k not in xa or k not in xb or xa[k] != xb[k]:
            out.append(f"c16.{k} differs")
    da, db = xa.get("accounting_digests"), xb.get("accounting_digests")
    if not (isinstance(da, dict) and isinstance(db, dict)) or set(da) != set(db):
        out.append("c16.accounting_digests does not carry exactly the reference's keys")
    else:
        for k in sorted(da):
            if k != "site_sha256" and da[k] != db[k]:      # site_sha256 is checked against the streaming file
                out.append(f"c16.accounting_digests.{k} differs")
    out += _g06_accounting(xa.get("accounting") or [], xb.get("accounting") or [], n)
    return out


def _narrowed(x: dict, n: int):
    """The C16 accounting source `x` after n of its served copies are quarantined (None if the counts are not integers):
    n leave eligible and served and become quarantined, with n more SITE_QUARANTINED not-served reasons."""
    if not all(isinstance(x.get(k), int) and not isinstance(x.get(k), bool) for k in ("eligible", "served", "quarantined")):
        return None
    reasons = dict(x.get("not_served_reasons") or {})
    reasons["SITE_QUARANTINED"] = reasons.get("SITE_QUARANTINED", 0) + n
    return dict(x, eligible=x["eligible"] - n, served=x["served"] - n, quarantined=x["quarantined"] + n,
                not_served_reasons=reasons)


def _g06_accounting(sa: list, sb: list, n: int) -> list[str]:
    """Site accounting: exactly one C16 source, which MUST be the reference narrowed by the n quarantined copies (an
    unchanged C16 source is a failure, not a pass); every other source is unchanged."""
    if len(sa) != len(sb):
        return ["the accounting sources differ"]
    if sum(1 for x in sa if isinstance(x, dict) and x.get("path") == "C16") != 1:
        return ["the G06 rule needs exactly one C16 accounting source"]
    out = []
    for x, y in zip(sa, sb):
        if not isinstance(x, dict) or x.get("path") != "C16":
            if x != y:
                out.append(f"accounting source {x.get('path') if isinstance(x, dict) else x!r} differs")
            continue
        want = _narrowed(x, n)
        if want is None:
            out.append("the C16 accounting counts are not integers")
        elif y != want:
            out.append("the C16 accounting is not the reference narrowed by the quarantined copies")
    return out


def _jsonl(b: bytes) -> list:
    import json
    return [json.loads(x) for x in b.splitlines() if x.strip()]


def _serializer(raw: bytes, kind: str):
    """The serialisation that reproduces `raw` exactly from its parsed value (the importer's own style for that file),
    or None. Used so that every rewritten file is compared BYTE FOR BYTE with its expected value."""
    import json
    styles = ([lambda o: json.dumps(o, sort_keys=True, indent=1, ensure_ascii=False).encode("utf-8"),
               lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
               lambda o: json.dumps(o, sort_keys=True, indent=2, ensure_ascii=False).encode("utf-8")]
              if kind == "json" else
              [lambda rows: b"".join(json.dumps(r, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n" for r in rows),
               lambda rows: b"".join(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                                     + b"\n" for r in rows)])
    try:
        val = json.loads(raw) if kind == "json" else _jsonl(raw)
    except ValueError:
        return None
    for f in styles:
        for tail in (b"", b"\n"):
            if f(val) + tail == raw:
                return lambda o, f=f, tail=tail: f(o) + tail
    return None


def _g06_expected(ta: dict, q: set, withdrawn: set | None = None) -> tuple[dict, dict, str, list[str]]:
    """The reference site with the G06 quarantine of copies `q` applied, derived file by file from the reference's
    own content (independently of the streaming output). Returns (expected tree, expected generation.json, generation
    prefix, problems). Expected values are bytes (compared exactly) or ("json"|"jsonl", parsed) (compared after
    parsing). Every derived change is MANDATORY: a file the quarantine must change that the streaming site leaves
    unchanged fails the comparison exactly like an unexpected change."""
    import json
    problems: list[str] = []
    docs = {d for d, _ in q} if withdrawn is None else set(withdrawn)   # documents leaving service
    gens = {k.split("/")[1] for k in ta if k.startswith("generations/") and k.count("/") >= 2}
    if len(gens) != 1:
        return {}, {}, "", ["the G06 rule applies to a site with exactly one generation"]
    g = f"generations/{gens.pop()}/"

    def load(k, kind="json"):
        try:
            return json.loads(ta[k]) if kind == "json" else _jsonl(ta[k])
        except (KeyError, ValueError):
            problems.append(f"{k} is missing or unreadable in the reference")
            return None

    def key(e):
        return (e.get("doc_id"), e.get("sha256")) if isinstance(e, dict) else None

    exp: dict = dict(ta)
    # 1. decision index: each quarantined copy's site outcome goes ELIGIBLE -> QUARANTINED; nothing else changes
    di = load("C16_DECISION_INDEX.json")
    if di is not None:
        hit = set()
        for e in di.get("entries", []) if isinstance(di, dict) else []:
            if key(e) in q:
                hit.add(key(e))
                if e.get("site_outcome") != "ELIGIBLE":
                    problems.append(f"{e.get('doc_id')}: the reference decision is not ELIGIBLE")
                e["site_outcome"] = "QUARANTINED"
        if hit != q:
            problems.append("the decision index does not name every quarantined copy")
        exp["C16_DECISION_INDEX.json"] = ("json", di)
    # 2. materialised verdicts: the same copy transition as the ImportResult; anchors and legacy unchanged
    vd = load(g + "c16/verdicts.json")
    if vd is not None:
        hit = set()
        for c in vd.get("copies", []) if isinstance(vd, dict) else []:
            if key(c) in q:
                hit.add(key(c))
                if not (c.get("outcome") == "ELIGIBLE" and c.get("served") is True):
                    problems.append(f"{c.get('doc_id')}: the reference verdict is not a served ELIGIBLE copy")
                c.update(outcome="QUARANTINED", served=False, codes=sorted({*c.get("codes", []), G06_CODE, _NOT_SERVABLE}))
        if hit != q:
            problems.append("the materialised verdicts do not name every quarantined copy")
        exp[g + "c16/verdicts.json"] = ("json", vd)
    # 3. resolved receipts: the quarantined copies' receipts leave; a receipt file goes only when no surviving
    #    resolved receipt still names it
    rr = load(g + "c16/resolved_receipts.json")
    removed: set[str] = set()
    if rr is not None:
        lst = rr.get("receipts", []) if isinstance(rr, dict) else rr
        keep = [r for r in lst if key(r) not in q]
        gone = [r for r in lst if key(r) in q]
        live = {r.get("receipt_sha256") for r in keep if isinstance(r, dict)}
        removed |= {f"{g}registers/receipts/{r.get('receipt_sha256')}.json" for r in gone
                    if isinstance(r, dict) and r.get("receipt_sha256") not in live}
        exp[g + "c16/resolved_receipts.json"] = ("json", dict(rr, receipts=keep) if isinstance(rr, dict) else keep)
    # 4. site accounting: the single C16 source narrowed by n (mandatory); the declared accounting is unchanged
    acc = load(g + "registers/source_accounting.site.json")
    if acc is not None:
        srcs = acc.get("sources") if isinstance(acc, dict) else None
        c16 = [i for i, x in enumerate(srcs or []) if isinstance(x, dict) and x.get("path") == "C16"]
        want = _narrowed(srcs[c16[0]], len(q)) if len(c16) == 1 else None
        if want is None:
            problems.append("the site accounting has no single C16 source with integer counts")
        else:
            srcs[c16[0]] = want
        exp[g + "registers/source_accounting.site.json"] = ("json", acc)
    # 5. records: the quarantined documents' rows leave; a derivative text file goes only when no surviving
    #    derived-text row still references it (a shared derivative stays)
    docs_rows = load(g + "records/documents.jsonl", "jsonl")
    dt_rows = load(g + "records/derived_text.jsonl", "jsonl")
    if docs_rows is not None:
        exp[g + "records/documents.jsonl"] = ("jsonl", [r for r in docs_rows if r.get("doc_id") not in docs])
    if dt_rows is not None:
        exp[g + "records/derived_text.jsonl"] = ("jsonl", [r for r in dt_rows if r.get("doc_id") not in docs])
        live_text = {r.get("text_sha256") for r in dt_rows if r.get("doc_id") not in docs}
        removed |= {f"{g}derived/{r['text_sha256']}.txt" for r in dt_rows
                    if r.get("doc_id") in docs and r.get("text_sha256") and r["text_sha256"] not in live_text}
    # 5b. candidates: a withdrawn document's candidates leave records/candidates.jsonl (their source_doc_id)
    cand_rows = load(g + "records/candidates.jsonl", "jsonl") if g + "records/candidates.jsonl" in ta else None
    if cand_rows is not None:
        exp[g + "records/candidates.jsonl"] = ("jsonl", [r for r in cand_rows if r.get("source_doc_id") not in docs])
    for k in sorted(removed):
        if k not in exp:
            problems.append(f"{k} is named by a quarantined copy but absent from the reference")
        exp.pop(k, None)
    for d in (g + "registers/receipts", g + "derived"):   # a directory the removals empty goes too
        if d in exp and not any(k.startswith(d + "/") for k in exp):
            exp.pop(d)
    # 6. generation.json: served copies minus q, denied plus q, codes plus n of each G06 code, file map without the
    #    removed files (hashes checked against the streaming bytes), servable/item_document minus the documents
    ga = load(g + "generation.json")
    if ga is not None:
        try:
            c = ga["c16"]
            c["served_copies"] = [t for t in c["served_copies"] if tuple(t) not in q]
            c["denied"] = sorted([list(t) for t in {*map(tuple, c["denied"]), *q}])
            codes = dict(c["codes"])
            for code in (G06_CODE, _NOT_SERVABLE):
                codes[code] = codes.get(code, 0) + len(q)
            c["codes"] = codes
            c["files"] = {k: v for k, v in c["files"].items() if g + k not in removed}
            for sect in ("documents", "derived_text"):
                ga["servable"][sect] = [x for x in ga["servable"][sect] if x.split("@", 1)[0] not in docs]
                ga["item_document"][sect] = {k: v for k, v in ga["item_document"][sect].items()
                                             if k.split("@", 1)[0] not in docs}
            # candidates: withdrawn with their source document on every serving surface; others preserved
            owner = {k: v[0] for k, v in ga["item_document"]["candidates"].items()}
            gone = {k for k, d in owner.items() if d in docs}
            ga["servable"]["candidates"] = [x for x in ga["servable"]["candidates"] if x not in gone]
            ga["item_document"]["candidates"] = {k: v for k, v in ga["item_document"]["candidates"].items() if k not in gone}
            ga["candidate_evidence"] = {k: v for k, v in ga["candidate_evidence"].items() if k not in gone}
            rows = {r.get("candidate_id"): r.get("source_doc_id") for r in cand_rows or []}
            if cand_rows is not None and rows != owner:
                problems.append("records/candidates.jsonl and item_document disagree on the candidates or their documents")
            lx = ga.get("locally_excluded")
            if isinstance(lx, dict):
                lx["documents"] = [d for d in lx.get("documents", []) if d not in docs]
                lx["derived_text"] = [x for x in lx.get("derived_text", []) if x.split("@", 1)[0] not in docs]
                lx["candidates"] = [x for x in lx.get("candidates", []) if x not in gone]
                if not lx["documents"]:
                    ga.pop("locally_excluded")
        except (KeyError, TypeError, AttributeError):
            problems.append("the reference generation.json lacks the C16, servable or item_document sections")
    return exp, ga or {}, g, problems


def _g06_digest(b: dict, tb: dict) -> list[str]:
    """The ImportResult's site accounting digest must hash the streaming site's accounting file."""
    import hashlib
    got = ((b.get("c16") or {}).get("accounting_digests") or {}).get("site_sha256")
    files = [v for k, v in tb.items() if k.endswith("/registers/source_accounting.site.json")]
    if len(files) != 1 or got != hashlib.sha256(files[0]).hexdigest():
        return ["ImportResult c16.accounting_digests.site_sha256 does not hash the streaming site accounting"]
    return []


def _g06_tree(ta: dict, tb: dict, q: set, withdrawn: set | None = None) -> list[str]:
    """The streaming site must equal the expected site (`_g06_expected`) exactly: the same file set, and every file
    equal byte for byte or, for the rewritten JSON files, as parsed values. generation.json is compared with its file
    map and accounting digest checked against the streaming site's actual bytes."""
    import hashlib
    import json
    exp, ga, g, out = _g06_expected(ta, q, withdrawn)
    if not g:
        return out
    if set(exp) != set(tb):
        out.append(f"the streaming site's file set is not the expected one: extra {sorted(set(tb) - set(exp))[:5]}, "
                   f"missing {sorted(set(exp) - set(tb))[:5]}")
    for k in sorted(set(exp) & set(tb)):
        if k == g + "generation.json":
            continue
        want = exp[k]
        if isinstance(want, tuple):
            ser = _serializer(ta[k], want[0])
            if ser is None:
                out.append(f"{k}: the reference serialisation is not recognised; no exact comparison is possible")
            elif tb[k] != ser(want[1]):
                out.append(f"{k} is not the reference with the G06 quarantine applied")
        elif tb[k] != want:
            out.append(f"{k} differs")
    try:
        gb = json.loads(tb[g + "generation.json"])
        files = gb["c16"]["files"]
        site_acc = gb["c16"]["accounting"]["site_sha256"]
    except (KeyError, ValueError, TypeError):
        return out + ["the streaming generation.json is missing or unreadable"]
    if set(files) != set(ga.get("c16", {}).get("files", {})):
        out.append("generation.json c16.files does not name exactly the expected files")
    for k, v in files.items():
        if g + k not in tb or v != hashlib.sha256(tb[g + k]).hexdigest():
            out.append(f"generation.json c16.files[{k}] does not hash the streaming file")
    acc_file = tb.get(g + "registers/source_accounting.site.json")
    if acc_file is None or site_acc != hashlib.sha256(acc_file).hexdigest():
        out.append("generation.json c16.accounting.site_sha256 does not hash the streaming site accounting")
    ga_cmp = json.loads(json.dumps(ga))
    gb_cmp = json.loads(json.dumps(gb))
    for x in (ga_cmp, gb_cmp):
        x.get("c16", {}).pop("files", None)
        x.get("c16", {}).get("accounting", {}).pop("site_sha256", None)
        if isinstance(x.get("c16", {}).get("denied"), list):
            x["c16"]["denied"] = sorted(map(list, x["c16"]["denied"]))
    if ga_cmp != gb_cmp:
        diff = sorted(k for k in set(ga_cmp) | set(gb_cmp) if ga_cmp.get(k) != gb_cmp.get(k))
        sub = sorted(k for k in set(ga_cmp.get("c16", {})) | set(gb_cmp.get("c16", {}))
                     if ga_cmp.get("c16", {}).get(k) != gb_cmp.get("c16", {}).get(k))
        out.append(f"generation.json is not the reference with the G06 quarantine applied: {diff} c16 {sub}")
    held = json.dumps(gb.get("held_copies", gb.get("c16", {}).get("held", [])))
    if any(sha in held for _, sha in q):
        out.append("a quarantined copy appears on a held-copy surface")
    # byte-exact: the expected generation.json, its file map and accounting digest filled from the streaming bytes
    # (each of which is itself compared exactly above), serialised in the reference's own style
    ser = _serializer(ta.get(g + "generation.json", b""), "json")
    if ser is None:
        out.append("generation.json: the reference serialisation is not recognised; no exact comparison is possible")
    elif not out:
        full = json.loads(json.dumps(ga))
        full["c16"]["files"] = {k: hashlib.sha256(tb[g + k]).hexdigest() for k in full["c16"]["files"] if g + k in tb}
        full["c16"]["accounting"]["site_sha256"] = hashlib.sha256(acc_file).hexdigest()
        full["c16"]["denied"] = gb["c16"]["denied"] if sorted(map(list, gb["c16"]["denied"])) == full["c16"]["denied"] \
            else full["c16"]["denied"]
        if tb[g + "generation.json"] != ser(full):
            out.append("generation.json is not byte-identical to the expected generation.json")
    return out


_Q = re.compile(r"-\d{12,}$")


# PD-EXP-01 (owner, 18 Dec 2026), versioned expected difference: in a "-exp-" release imported in development mode, the
# streaming importer records the EXPERIMENT_UNVERIFIED corrected C16 texts it served in place of their G06 derivatives
# (generation.json "c16_experiment"); the frozen reference has no G06 check and serves the same copies without the record.
# The difference is accepted only when removing exactly that key from each differing generation.json gives the
# reference's bytes (the importer's serialisation: indent 1, sorted keys), the generation is a -exp- development one, and
# every recorded copy is served in both ImportResults. Nothing else may differ.
EXP_RULE = "c16-pd-exp-01-experiment-record/1"


def experiment_problems(a: dict, b: dict, ta: dict, tb: dict) -> tuple[list, list[str]]:
    import json
    keys = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
    served_a = {(c["doc_id"], c["sha256"]) for c in (a.get("c16") or {}).get("copies", []) if c.get("served")}
    served_b = {(c["doc_id"], c["sha256"]) for c in (b.get("c16") or {}).get("copies", []) if c.get("served")}
    problems, rebound = [], []
    if not keys:
        return rebound, ["no difference"]
    for k in keys:
        if not re.fullmatch(r"generations/[^/]+/generation\.json", k) or k not in ta or k not in tb:
            problems.append(f"{k}: not a generation record present on both sides")
            continue
        g = json.loads(tb[k])
        rec = g.pop("c16_experiment", None)
        if rec is None or g.get("import_mode") != "development" or "-exp-" not in str(g.get("release_id")):
            problems.append(f"{k}: not a -exp- development generation with an experiment record")
            continue
        if json.dumps(g, indent=1, sort_keys=True).encode() != ta[k]:
            problems.append(f"{k}: differs beyond the experiment record")
            continue
        for r in rec.get("rebound") or []:
            if (r[0], r[1]) not in served_a or (r[0], r[1]) not in served_b:
                problems.append(f"{k}: recorded copy {r[0]} is not served on both sides")
            rebound.append(r[:2])
    return rebound, problems


def _tree(root: Path) -> dict[str, bytes]:
    out = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        rel = "/".join(_Q.sub("-<t>", part) for part in rel.split("/"))
        out[rel] = p.read_bytes() if p.is_file() else b"<dir>"
    return out


def _result(r) -> dict:
    return dataclasses.asdict(r)


def checked(run_new, bundle, site, kw):
    from .importer import _declares_delta, _rmtree
    from . import reference_s3a
    site = Path(site)
    if _declares_delta(Path(bundle)):
        return run_new()
    scratch = Path(tempfile.mkdtemp(prefix="mimamsa-parity-"))
    try:
        ref_site = scratch / "site"
        if site.exists():
            shutil.copytree(site, ref_site)
        ref, ref_exc = None, None
        try:
            ref = reference_s3a.import_release(bundle, ref_site, **kw)
        except Exception as exc:   # noqa: BLE001 - compared below
            ref_exc = exc
        try:
            new = run_new()
        except Exception as exc:
            if ref_exc is not None and (type(exc).__name__, str(exc)) != (type(ref_exc).__name__, str(ref_exc)):
                raise ParityError(f"exception differs: reference {type(ref_exc).__name__}: {ref_exc}; streaming {type(exc).__name__}: {exc}") from exc
            raise
        if ref_exc is not None:
            raise ParityError(f"the reference raised {type(ref_exc).__name__}: {ref_exc}; the streaming importer did not")
        a, b = _result(ref), _result(new)
        ta, tb = _tree(ref_site), _tree(site)
        g06 = None
        if a != b and G06_CODE in ((b.get("c16") or {}).get("codes") or {}):
            for t in (ta, tb):   # the empty site-operation lock file is excluded below, as for every import
                if t.get("SITE_OPERATION.lock") == b"":
                    del t["SITE_OPERATION.lock"]
            q, problems = g06_problems(a, b, ta, tb)
            if problems:
                raise ParityError(f"{G06_RULE} does not explain the difference: {problems[:5]}")
            g06 = {"rule": G06_RULE, "copies": sorted(q)}
        if a != b and g06 is None:
            diff = sorted(k for k in a if a[k] != b.get(k))
            raise ParityError(f"ImportResult differs in {diff}: reference {[a[k] for k in diff]!r:.600} streaming {[b[k] for k in diff]!r:.600}")
        if g06 is not None:
            APPLIED.append(g06)
            return new
        # C16 round 3 (R3-05): the streaming importer creates the site root and its (empty) site-operation lock file
        # before importing into a new site; the frozen S3-A reference predates the lock protocol. That coordination
        # file alone is not compared, and only while it is empty (it never carries content).
        for t in (ta, tb):
            if t.get("SITE_OPERATION.lock") == b"":
                del t["SITE_OPERATION.lock"]
        if ta != tb:
            rebound, problems = experiment_problems(a, b, ta, tb)
            if problems:
                keys = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
                raise ParityError(f"site trees differ: {keys[:10]} ({EXP_RULE}: {problems[:3]})")
            APPLIED.append({"rule": EXP_RULE, "copies": sorted(map(tuple, rebound))})
        return new
    finally:
        _rmtree(scratch)
