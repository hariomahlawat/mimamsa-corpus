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
G06_RULE = "c16-g06-expected-difference/1"
G06_CODE = "C16_SERVED_TEXT_NOT_G06_BOUND"
_NOT_SERVABLE = "C16_SUBJECT_NOT_SERVABLE"
APPLIED: list[dict] = []


def _q_copies(a: dict, b: dict) -> tuple[set, list[str]]:
    ca = {(c["doc_id"], c["sha256"]): c for c in (a.get("c16") or {}).get("copies", [])}
    cb = {(c["doc_id"], c["sha256"]): c for c in (b.get("c16") or {}).get("copies", [])}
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


def _g06_result(a: dict, b: dict, q: set) -> list[str]:
    from collections import Counter
    out = []
    docs = {d for d, _ in q}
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
    if xa.get("accounting_digests", {}).get("declared_sha256") != xb.get("accounting_digests", {}).get("declared_sha256"):
        out.append("the declared accounting digest differs")
    out += _g06_accounting(xa.get("accounting") or [], xb.get("accounting") or [], n)
    return out


def _g06_accounting(sa: list, sb: list, n: int) -> list[str]:
    """Site accounting: only the C16 source narrows: n copies leave eligible and served and become quarantined
    (not_served_reasons SITE_QUARANTINED); every other field and source is unchanged."""
    if len(sa) != len(sb):
        return ["the accounting sources differ"]
    out = []
    for x, y in zip(sa, sb):
        if x == y:
            continue
        if x.get("path") != "C16":
            out.append(f"accounting source {x.get('path')} differs")
            continue
        if not all(isinstance(x.get(k), int) for k in ("eligible", "served", "quarantined")):
            out.append("the C16 accounting counts are not integers")
            continue
        want = dict(x, eligible=x["eligible"] - n, served=x["served"] - n, quarantined=x["quarantined"] + n)
        reasons = dict(x.get("not_served_reasons") or {})
        reasons["SITE_QUARANTINED"] = reasons.get("SITE_QUARANTINED", 0) + n
        want["not_served_reasons"] = reasons
        if y != want:
            out.append("the C16 accounting is not the reference narrowed by the quarantined copies")
    return out


def _jsonl(b: bytes) -> list:
    import json
    return [json.loads(x) for x in b.splitlines() if x.strip()]


def _g06_tree(ta: dict, tb: dict, q: set) -> list[str]:
    import json
    out = []
    docs = {d for d, _ in q}
    if set(tb) - set(ta):
        out.append(f"the streaming site has files the reference does not: {sorted(set(tb) - set(ta))[:5]}")
    gens = {k.split("/")[1] for k in ta if k.startswith("generations/") and k.count("/") >= 2}
    if len(gens) != 1:
        return out + ["the G06 rule applies to a site with exactly one generation"]
    g = f"generations/{gens.pop()}/"
    ref_res = json.loads(ta.get(g + "c16/resolved_receipts.json", b"[]"))
    ref_res = ref_res.get("receipts", ref_res) if isinstance(ref_res, dict) else ref_res
    q_receipts = {f"{g}registers/receipts/{r['receipt_sha256']}.json" for r in ref_res
                  if isinstance(r, dict) and r.get("doc_id") in docs}
    other_receipts = {f"{g}registers/receipts/{r['receipt_sha256']}.json" for r in ref_res
                      if isinstance(r, dict) and r.get("doc_id") not in docs}
    q_text = {f"{g}derived/{r['text_sha256']}.txt" for r in _jsonl(ta.get(g + "records/derived_text.jsonl", b""))
              if r.get("doc_id") in docs and r.get("text_sha256")}
    allowed = {"C16_DECISION_INDEX.json", g + "generation.json", g + "c16/resolved_receipts.json", g + "c16/verdicts.json",
               g + "records/documents.jsonl", g + "records/derived_text.jsonl", g + "registers/source_accounting.site.json"}
    removable = (q_receipts - other_receipts) | q_text
    if removable and all(k in removable for k in ta if k.startswith(g + "registers/receipts/")):
        removable.add(g + "registers/receipts")
    for k in sorted(set(ta) | set(tb)):
        if ta.get(k) == tb.get(k):
            continue
        if k in tb and k not in allowed:
            out.append(f"{k} differs")
        elif k not in tb and k not in removable:
            out.append(f"{k} is missing from the streaming site")
    for name in ("documents", "derived_text"):
        rel = g + f"records/{name}.jsonl"
        if _jsonl(tb.get(rel, b"")) != [r for r in _jsonl(ta.get(rel, b"")) if r.get("doc_id") not in docs]:
            out.append(f"{rel} is not the reference minus the quarantined copies")
    try:
        ga, gb = json.loads(ta[g + "generation.json"]), json.loads(tb[g + "generation.json"])
    except (KeyError, ValueError):
        return out + ["generation.json is missing or unreadable"]
    qs = [list(k) for k in sorted(q)]
    if sorted(map(tuple, gb["c16"]["served_copies"])) != sorted(t for t in map(tuple, ga["c16"]["served_copies"]) if t not in q):
        out.append("served_copies is not the reference minus the quarantined copies")
    if sorted(map(tuple, gb["c16"]["denied"])) != sorted({*map(tuple, ga["c16"]["denied"]), *map(tuple, qs)}):
        out.append("denied is not the reference plus the quarantined copies")
    for sect in ("documents", "derived_text"):
        if gb["servable"][sect] != [x for x in ga["servable"][sect] if x.split("@", 1)[0] not in docs]:
            out.append(f"servable.{sect} is not the reference minus the quarantined copies")
        if gb["item_document"][sect] != {k: v for k, v in ga["item_document"][sect].items() if k.split("@", 1)[0] not in docs}:
            out.append(f"item_document.{sect} is not the reference minus the quarantined copies")
    held = json.dumps(gb.get("held_copies", gb.get("c16", {}).get("held", [])))
    if any(sha in held for _, sha in q):
        out.append("a quarantined copy appears on a held-copy surface")
    rest_a = {k: v for k, v in ga.items() if k not in ("c16", "servable", "item_document")}
    rest_b = {k: v for k, v in gb.items() if k not in ("c16", "servable", "item_document")}
    if rest_a != rest_b:
        out.append("generation.json differs outside the C16, servable and item_document sections")
    return out


_Q = re.compile(r"-\d{12,}$")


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
            q, problems = _q_copies(a, b)
            problems += _g06_result(a, b, q) if not problems else []
            if not problems:
                for t in (ta, tb):   # the empty site-operation lock file is excluded below, as for every import
                    if t.get("SITE_OPERATION.lock") == b"":
                        del t["SITE_OPERATION.lock"]
                problems = _g06_tree(ta, tb, q)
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
            keys = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
            raise ParityError(f"site trees differ: {keys[:10]}")
        return new
    finally:
        _rmtree(scratch)
