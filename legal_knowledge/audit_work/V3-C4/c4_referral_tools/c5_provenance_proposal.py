"""C6-01-style provenance recovery PROPOSAL for the held C5 PROVENANCE_UNDOCUMENTED_COPY items in local custody (no download).

Read-only over committed registers. For each undocumented copy whose bytes are in the local content-addressed store, it:
  - re-hashes the held bytes (sha256 must equal the register; md5 is compared with any archive.org metadata md5 recorded in git);
  - collects source-specific retrieval records (PILOT-01 / R23-VERIFY-01 sources/*.json entries carrying this sha256, and
    ACQ-02 supplement_inventory rows with URL plus archive size/md5 checks);
  - collects page-image identity checks (ACQ-02, R23-VERIFY-01, ARMY-RULES-CHAIN-01, WS-A identity registers);
  - notes the AUTH-LEDGER tranche-1 assessment where one exists (cross-reference only; AUTH-LEDGER is not modified).
It never reconstructs an acquisition history: with no source-specific record the row is NO_RECOVERABLE_PROVENANCE.
Output has the CALIBRATION-02 source_authentication_register columns plus proposal columns. Nothing here is in effect.

usage: python -I c5_provenance_proposal.py <repo root> <CAS dir (sha[:2]/sha)> <out.csv>
r1 output (C5_PROVENANCE_RECOVERY_PROPOSAL_2026-12-09.csv) came from this tool at d8a50427; r2 (..._r2_...) adds the 2026-12-09 identity checks.
"""
import csv, hashlib, json, re, sys
from pathlib import Path

ROOT, CAS, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
A = ROOT / "legal_knowledge" / "audit_work"
rd = lambda p: list(csv.DictReader(open(A / p, encoding="utf-8")))
copies = rd("SOURCE-LIBRARY-C5/registers/source_copy_register.csv")
master = {r["source_id"]: r for r in rd("SOURCE-LIBRARY-C5/registers/source_master_register.csv")}
acq02 = rd("ACQ-02/supplement_inventory.csv")
t1 = rd("AUTH-LEDGER/tranches/T1-GAZETTE/tranche1_source_register.csv")
PICS = ["ACQ-02/page_image_checks_acq02.csv", "R23-VERIFY-01/registers/page_image_checks.csv",
        "ARMY-RULES-CHAIN-01/page_image_checks_chain.csv", "WS-A-STATUTORY/identity_transcription_register.csv",
        "WS-A-STATUTORY/identity_transcription_register_cycle3.csv", "V3-C4/C5_IDENTITY_PAGE_CHECKS_2026-12-09.csv"]
pics = [(p, r) for p in PICS for r in rd(p)]
# 2026-12-09 identity checks of the 8 pending copies: a CARRIER_REASSESSED result moves the copy to the group read on the image
regroup = {r["document_sha256"]: r["evidence_group_after_check"] for r in rd("V3-C4/C5_IDENTITY_PAGE_CHECKS_2026-12-09.csv")
           if "CARRIER_REASSESSED" in r["identity_result"]}
src = []
for f in sorted(A.glob("*/sources/*.json")):
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        continue
    for i, o in enumerate(d if isinstance(d, list) else d.get("sources", [])):
        if isinstance(o, dict) and o.get("sha256"):
            src.append((f.relative_to(A).as_posix(), o))

COLS = ["sha256", "document_identity", "issuer_or_authority", "held_paths", "carrier", "official_locator_recorded",
        "provenance_references", "provenance_evidence", "authentication_state", "effective_source_class", "limitations", "rationale",
        "c5_copy_id", "c5_source_id", "evidence_group", "held_bytes_sha256_rehash", "archive_md5_corroboration",
        "retrieval_records", "identity_page_checks", "auth_ledger_t1_cross_reference", "proposal_status"]
rows = []
for c in copies:
    s = c["sha256"]
    if c["copy_evidence_class"] != "PROVENANCE_UNDOCUMENTED_COPY" or len(s) != 64 or not (CAS / s[:2] / s).is_file():
        continue
    b = (CAS / s[:2] / s).read_bytes()
    sha_ok, md5 = hashlib.sha256(b).hexdigest() == s, hashlib.md5(b).hexdigest()
    if not b.startswith(b"%PDF"):
        continue  # PDFs only (the population measured in C4)
    m = master.get(c["source_id"], {})
    ident = re.search(r"in\.gazette\.central\.[we]\.[0-9-]+\.\d+", c["held_paths"])
    ident = ident.group(0) if ident else None
    ret = [(f, o) for f, o in src if o.get("sha256") == s]
    aq = [r for r in acq02 if r["sha256"] == s]
    pc = sorted({f"{p.split('/')[0]}#{r['check_id']}" for p, r in pics
                 if s in json.dumps(r) or (ident and ident in json.dumps(r))})
    archive_md5 = {r["md5"] for r in aq} | {re.match(r"[0-9a-f]{32}", r.get("archived_md5", "") or "").group(0)
                                            for p, r in pics if s in json.dumps(r) and re.match(r"[0-9a-f]{32}", r.get("archived_md5", "") or "")}
    md5_state = ("MATCH archive.org metadata md5" if archive_md5 == {md5} else "MISMATCH" if archive_md5 else "NO_ARCHIVE_MD5_RECORDED")
    t1r = [r for r in t1 if r["sha256"] == s]
    title = m.get("title", "")
    gazette_archive = bool(ident)
    india_code = any("indiacode.gov.in" in o.get("locator", "") for _, o in ret)
    rtitles = " ".join(o.get("title", "") for _, o in ret)
    compilation = bool(re.search(r"\[As on|India Code compilation", title))
    gazette_scan = "Gazette of India" in rtitles and "text copy" not in rtitles
    if gazette_archive:
        grp, carrier, cls = "G1_ARCHIVE_GAZETTE_FACSIMILE", "THIRD_PARTY_ARCHIVAL_FACSIMILE (archive.org / Public.Resource.Org)", "PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE"
        loc = f"archive.org item {ident}"
    elif india_code and gazette_scan:
        grp, carrier, cls = "G2_INDIACODE_GAZETTE_SCAN", "GOVERNMENT_HOSTED_SCAN (India Code bitstream)", "PRIMARY_GAZETTE_GOVERNMENT_HOSTED_SCAN"
        loc = sorted({o["locator"].split(" ")[0] for _, o in ret})[0]
    elif india_code and not compilation:
        grp, carrier, cls = "G3_INDIACODE_ENACTMENT_TEXT", "GOVERNMENT_HOSTED_COPY (India Code text file of the enactment)", "OFFICIAL_HOST_ENACTMENT_TEXT_NOT_GAZETTE"
        loc = sorted({o["locator"].split(" ")[0] for _, o in ret})[0]
    elif india_code:
        grp, carrier, cls = "G4_INDIACODE_CONSOLIDATED_COMPILATION", "GOVERNMENT_HOSTED_COPY (India Code consolidated compilation)", "OFFICIAL_CONSOLIDATED_COMPILATION_NOT_PRIMARY"
        loc = sorted({o["locator"].split(" ")[0] for _, o in ret})[0]
    else:
        grp, carrier, cls, loc = "G0_UNCLASSIFIED", c["copy_carrier_provenance"], "", ""
    if regroup.get(s) == "G4_INDIACODE_CONSOLIDATED_COMPILATION":
        grp, carrier, cls = "G4_INDIACODE_CONSOLIDATED_COMPILATION", "GOVERNMENT_HOSTED_COPY (India Code updated text; repeal annotations read on the page image)", "OFFICIAL_CONSOLIDATED_COMPILATION_NOT_PRIMARY"
    has_ret = bool(ret) or any(r["archive_md5_ok"] == "True" and r["url"] for r in aq)
    if not has_ret or not sha_ok:
        status, state, cls = "NO_RECOVERABLE_PROVENANCE", "PROVENANCE_UNKNOWN", ""
    elif pc:
        status, state = "PROPOSE_PROVENANCE_DOCUMENTED", "PROPOSED_PROVENANCE_DOCUMENTED"
    else:
        status, state = "PROPOSE_PROVENANCE_DOCUMENTED_AFTER_IDENTITY_CHECK", "PROPOSED_PROVENANCE_DOCUMENTED_IDENTITY_CHECK_PENDING"
    refs = [f"{f}#{o.get('source_id', '')}" for f, o in ret] + [f"ACQ-02/supplement_inventory.csv#{r['supp_id']}" for r in aq]
    rets = [f"{f}#{o.get('source_id', '')} {o.get('retrieved_on', '')} by {o.get('retrieved_by', '')}" for f, o in ret] + \
           [f"ACQ-02#{r['supp_id']} {r['url']} size_ok={r['archive_size_ok']} md5_ok={r['archive_md5_ok']}" for r in aq]
    ev = []
    if ret:
        ev.append(f"{len(ret)} retrieval record(s) carrying this sha256")
    if aq:
        ev.append("ACQ-02 acquisition row with archive.org size and md5 checks passed")
    ev.append("held bytes re-hashed: sha256 equal" if sha_ok else "held bytes sha256 MISMATCH")
    if md5_state.startswith("MATCH"):
        ev.append("md5 equals archive.org metadata")
    ev.append(f"identity page-image checks: {len(pc)}" if pc else "no identity page-image check recorded")
    lim = {"G1_ARCHIVE_GAZETTE_FACSIMILE": "Facsimile carried by a third party; not an egazette.gov.in copy; same basis as the four archive.org rows already in CALIBRATION-02.",
           "G2_INDIACODE_GAZETTE_SCAN": "Retrieval records are agent-reported (no held network log). The page carries an IndiaCode watermark: an India Code re-hosted rendition of the Gazette, not the egazette.gov.in original bytes.",
           "G3_INDIACODE_ENACTMENT_TEXT": "Scan of the official printed Act (not a Gazette issue page) re-hosted by India Code with a watermark; retrieval records agent-reported.",
           "G4_INDIACODE_CONSOLIDATED_COMPILATION": "Consolidated compilation with editorial footnotes and NOTES; documenting provenance does not make it a primary instrument (C6-01 scope excludes compilations from primary status); NOTES rule N1 unaffected."}.get(grp, "")
    rows.append({"sha256": s, "document_identity": title, "issuer_or_authority": m.get("authority", ""), "held_paths": c["held_paths"],
                 "carrier": carrier, "official_locator_recorded": loc, "provenance_references": "; ".join(refs),
                 "provenance_evidence": "; ".join(ev), "authentication_state": state, "effective_source_class": cls,
                 "limitations": lim, "rationale": "Proposal only (C6-01 method): source-specific records found in git for these exact bytes. Needs independent review and a reviewed addendum to the CALIBRATION-02 register; no in-place edit.",
                 "c5_copy_id": c["copy_id"], "c5_source_id": c["source_id"], "evidence_group": grp,
                 "held_bytes_sha256_rehash": "EQUAL" if sha_ok else "MISMATCH", "archive_md5_corroboration": md5_state,
                 "retrieval_records": " | ".join(rets), "identity_page_checks": "; ".join(pc),
                 "auth_ledger_t1_cross_reference": "; ".join(f"{r['tranche_id']} {r['proposed_class']} rule1={r['rule1_result']}" for r in t1r),
                 "proposal_status": status})
rows.sort(key=lambda r: (r["evidence_group"], r["c5_copy_id"]))
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
import collections
print(json.dumps({"rows": len(rows), "by_group": collections.Counter(r["evidence_group"] for r in rows),
                  "by_status": collections.Counter(r["proposal_status"] for r in rows),
                  "md5": collections.Counter(r["archive_md5_corroboration"] for r in rows)}, default=dict))
