"""Release exception register (R1, delegated format decision 2026-12-15). Append-only, hash-chained JSONL.

Each line is one ENTRY EVENT: {seq, prev, event, entry_id, ...fields, entry_sha256}. entry_sha256 is the sha256 of the
line's canonical JSON without that key; `prev` is the previous line's entry_sha256 ("0"*64 for seq 1). An exception's
current state is its latest event; nothing is ever rewritten. Restricted or disputed material is referenced only by
ids and hashes, never wording. The register records and federates; enforcement stays with the existing registers
(held_copies.json, restricted_material.json, the reconcile rules, Gate 5, the signed exclusion store).

  python -I exception_register.py verify <register.jsonl>
  python -I exception_register.py seed <register.jsonl> <repo_root>     # first population; refuses a non-empty file
  python -I exception_register.py summary <register.jsonl>
"""
import hashlib, json, os, sys, datetime, collections

FIELDS = ["level", "identifiers", "reason_class", "provenance", "enforced_by", "dependency_handling",
          "readmission_criteria", "decision_owner", "status", "source_record", "note"]
LEVELS = {"document", "copy", "derivative", "repository_path", "aggregate"}
STATUSES = {"EXCLUDED", "SERVED_WITH_LIMITATION", "ON_HOLD", "IDENTITIES_PENDING", "READMITTED", "SUPERSEDED"}
EVENTS = {"OPEN", "UPDATE"}

def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def sha(b): return hashlib.sha256(b).hexdigest()

def read(path):
    if not os.path.exists(path): return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]

def verify(path):
    rows, prev, seen, errs = read(path), "0" * 64, set(), []
    for i, r in enumerate(rows, 1):
        body = {k: v for k, v in r.items() if k != "entry_sha256"}
        if r.get("seq") != i: errs.append(f"line {i}: seq {r.get('seq')}")
        if r.get("prev") != prev: errs.append(f"line {i}: chain break")
        if sha(canon(body).encode()) != r.get("entry_sha256"): errs.append(f"line {i}: entry hash mismatch")
        if r.get("event") not in EVENTS: errs.append(f"line {i}: event")
        if r.get("event") == "OPEN" and r["entry_id"] in seen: errs.append(f"line {i}: duplicate OPEN {r['entry_id']}")
        if r.get("event") == "UPDATE" and r["entry_id"] not in seen: errs.append(f"line {i}: UPDATE before OPEN")
        if r.get("level") not in LEVELS or r.get("status") not in STATUSES: errs.append(f"line {i}: level/status")
        if not r.get("source_record", {}).get("sha256"): errs.append(f"line {i}: no source record hash")
        seen.add(r["entry_id"]); prev = r.get("entry_sha256")
    return rows, errs

def append(path, events):
    rows, errs = verify(path)
    if errs: raise SystemExit("register does not verify; refusing to append: " + "; ".join(errs[:5]))
    prev, n = (rows[-1]["entry_sha256"] if rows else "0" * 64), len(rows)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for e in events:
            n += 1
            body = {"seq": n, "prev": prev, **e}
            missing = [k for k in ["event", "entry_id", "recorded_at", *FIELDS] if k not in body]
            if missing: raise SystemExit(f"{e.get('entry_id')}: missing {missing}")
            body["entry_sha256"] = sha(canon(body).encode()); prev = body["entry_sha256"]
            f.write(canon(body) + "\n")

def src(repo, rel):
    return {"path": rel.replace("\\", "/"), "sha256": sha(open(os.path.join(repo, rel), "rb").read())}

def seed(path, repo):
    if read(path): raise SystemExit("seed refuses a non-empty register")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ev = []
    hc_rel = "app/kbuild/config/held_copies.json"
    hc = json.load(open(os.path.join(repo, hc_rel), encoding="utf-8"))
    for e in hc["entries"]:
        ev.append(dict(event="OPEN", entry_id=f"EXC-HELD-{e['sha256'][:12]}", recorded_at=now, level="copy",
            identifiers={"doc_id": e["doc_id"], "sha256": e["sha256"]}, reason_class="damaged_or_truncated_source",
            provenance={"source_url": e.get("source_url"), "completeness_recorded": e.get("completeness_recorded")},
            enforced_by=["held_copies.json at kbuild S1/S2 (exact doc_id+sha256)", "exception_view reconcile at release"],
            dependency_handling="held bytes absent from originals/ and all derivatives of the held copy; a verified complete copy under other doc ids stays served where recorded",
            readmission_criteria="verified complete copy from the official source, rebuilt through S1-S9 in a later authenticated release",
            decision_owner="owner (decision 2026-12-10 'Recover, hold the rest')", status="EXCLUDED",
            source_record=src(repo, hc_rel), note=f"{e.get('reason')}; disposition {e.get('disposition')}"))
    rm_rel = "config/restricted_material.json"
    for it in json.load(open(os.path.join(repo, rm_rel), encoding="utf-8"))["items"]:
        ev.append(dict(event="OPEN", entry_id=f"EXC-{it['restriction_id']}", recorded_at=now, level="document",
            identifiers={"restriction_id": it["restriction_id"], "doc_id": it.get("doc_id"), "source_sha256": it.get("source_sha256")},
            reason_class="restricted", provenance={"marking_recorded": bool(it.get("marking"))},
            enforced_by=["restricted_material.json at every stage", "signed exclusion-store register", "Gate 5 disclosure scan"],
            dependency_handling="source, derived text, index, graph and exports all excluded (exclude_from in the register)",
            readmission_criteria="owner decision recorded as a signed readmission with restriction_id and authority_ref",
            decision_owner="owner (reserved: restricted-material decisions)", status="EXCLUDED",
            source_record=src(repo, rm_rel), note="identifiers only; no wording"))
    view_rel = "legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/EXCEPTION_VIEW_PROPOSAL_2026-12-14.md"
    for rid, n, status, note in [
        ("access_marking", 3, "EXCLUDED", "public-comparison ineligible; not served in B-20261210-mkr2e-0be2b74d"),
        ("c5_provenance_undocumented", 31, "SERVED_WITH_LIMITATION", "owner 2026-12-14 'Keep, note the limit'; not a public comparison witness"),
        ("host_not_allow_listed", 1, "SERVED_WITH_LIMITATION", "owner 2026-12-14 'Keep, note the limit'; Guwahati allow-listing confirmation pending")]:
        ev.append(dict(event="OPEN", entry_id=f"EXC-INELIG-{rid}", recorded_at=now, level="aggregate",
            identifiers={"count": n, "identities": "private exception view, sha256 dd3753af… bound in the proposal record"},
            reason_class=f"public_comparison_ineligible:{rid}", provenance={"build": "B-20261210-mkr2e-0be2b74d"},
            enforced_by=["MIML public reconcile (S2/S8)", "exception_view reconcile"], dependency_handling="no serving change; excluded from the disclosure comparison set",
            readmission_criteria="documented provenance or allow-listing, recorded by the owner", decision_owner="owner",
            status=status, source_record=src(repo, view_rel), note=note))
    pra_rel = "legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/PROGRESSIVE_RELEASE_ASSESSMENT_2026-12-14.md"
    ev.append(dict(event="OPEN", entry_id="EXC-P2-REACQUIRED-10", recorded_at=now, level="aggregate",
        identifiers={"count": 10, "identities": "not yet located in a machine-readable record; to be bound by an UPDATE event"},
        reason_class="reuse_unresolved", provenance={"note": "byte-identical official re-acquisitions"},
        enforced_by=["not enforced by a register yet: withheld by not being admitted to any release"],
        dependency_handling="no derivatives admitted", readmission_criteria="owner decision on permitted reuse (reserved)",
        decision_owner="owner", status="IDENTITIES_PENDING", source_record=src(repo, pra_rel),
        note="adverse: identities must be bound before the register can be used to enforce or audit this class"))
    append(path, ev)

def summary(path):
    rows, errs = verify(path)
    cur = {}
    for r in rows: cur[r["entry_id"]] = r
    c = collections.Counter((r["level"], r["reason_class"].split(":")[0], r["status"]) for r in cur.values())
    print(json.dumps({"verified": not errs, "errors": errs[:5], "events": len(rows), "entries": len(cur),
                      "head": rows[-1]["entry_sha256"] if rows else None,
                      "by_class": {"/".join(k): v for k, v in sorted(c.items())}}, indent=1))
    return 0 if not errs else 1

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "verify": _, e = verify(sys.argv[2]); print("OK" if not e else "\n".join(e)); sys.exit(1 if e else 0)
    if cmd == "seed": seed(sys.argv[2], sys.argv[3]); sys.exit(summary(sys.argv[2]))
    if cmd == "summary": sys.exit(summary(sys.argv[2]))
    raise SystemExit(__doc__)
