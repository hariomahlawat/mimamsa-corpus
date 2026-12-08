"""Assemble the C3 acquisition package from the per-source manifests: MANIFEST.json, DISPOSITION.json/.md (all 70 missing
golden sources), HELD_BY_RESEARCH.json, ROUTE_A_RECOVERY.json. Reads Fable's raw folder only to recompute hashes (read-only)."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).parent
cov = json.loads((HERE.parent / "GOLDEN_COVERAGE.json").read_text(encoding="utf-8"))
missing = [r for r in cov["rows"] if r["status"] == "MISSING"]
ic = {r["golden_id"]: r for r in json.loads((HERE / "manifest_indiacode.json").read_text(encoding="utf-8"))}
items = json.loads((HERE / "manifest_items.json").read_text(encoding="utf-8"))
sc = {r["golden_id"]: r for r in json.loads((HERE / "manifest_sc.json").read_text(encoding="utf-8"))}
SRC = {r["source_id"]: r for r in missing}
gid = lambda n: f"GS-{n:04d}"

# --- held by research (Fable): recompute full hashes from the files themselves, read-only
import os
FABLE_RAW = Path(os.environ["MIMAMSA_FABLE_RAW"])  # research's raw folder, read-only
fable = {}
for root, _, fs in os.walk(FABLE_RAW):
    for f in fs:
        b = (Path(root) / f).read_bytes()
        fable[hashlib.sha256(b).hexdigest()] = len(b)
FABLE_MAP = {"GS-0139": "a59ab09ddeb36a28", "GS-0142": "3480f36be885c42a", "GS-0167": "d4bb609bc01c04ee", "GS-0168": "0e73e51899af0d93",
             "GS-0207": "bde0abe96a149893", "GS-0208": "28a441fcf6ffa107", "GS-0217": "2b67e86631cf53c0", "GS-0218": "c54ae9b922f1a29c",
             "GS-0219": "5177eb34ebaacc67"}
held_research = []
for g, pre in FABLE_MAP.items():
    full = [h for h in fable if h.startswith(pre)]
    held_research.append({"golden_id": g, "citation": SRC[g]["raw"] if g in SRC else None, "sha256": full[0] if full else None,
                          "bytes": fable.get(full[0]) if full else None, "hash_recomputed_from_file": bool(full),
                          "source_per_research_record": "indian-supreme-court-judgments open-data bucket (third-party reproduction)",
                          "status": "HELD_BY_RESEARCH; not re-fetched here; for governed ingestion by Stream A (ACQUISITION_RECORD_ADDENDUM_2)"})
(HERE / "HELD_BY_RESEARCH.json").write_text(json.dumps(held_research, indent=1) + "\n", encoding="utf-8")

# --- manifest of what this session obtained
manifest = []
for g, r in sorted(ic.items()):
    if r["result"] == "OBTAINED":
        manifest.append({"matched_golden_id": g, "citation": SRC[g]["raw"], "sha256": r["sha256"], "bytes": r["bytes"], "source_url": r["source_url"],
                         "retrieved_at": r["retrieved_at"], "identity_status": r["identity_status"], "identity_evidence": r["identity_evidence"],
                         "record": r["record"], "server_md5_matches": r["server_md5_matches"], "source_class": "official India Code API (indiacode.gov.in)"})
for g, r in sorted(sc.items()):
    if r["result"] == "OBTAINED":
        manifest.append({"matched_golden_id": g, "citation": SRC[g]["raw"], "sha256": r["sha256"], "bytes": r["bytes"], "source_url": r["source_url"],
                         "retrieved_at": r["retrieved_at"], "identity_status": r["identity_status"], "identity_evidence": r["identity_evidence"],
                         "source_class": "third-party open-data reproduction of the court's e-SCR record (existing class); " + r["rendition_note"]})
for r in items:
    if r["golden_id"].startswith("GS-"):
        for f in r["files"]:
            if f.get("sha256"):
                toks = f["tokens_in_own_text"]
                ok = all(toks.values()) and f["pdf_text_chars"] > 300
                manifest.append({"matched_golden_id": r["golden_id"], "citation": SRC[r["golden_id"]]["raw"], "sha256": f["sha256"], "bytes": f["bytes"],
                                 "source_url": f["source_url"], "retrieved_at": f["retrieved_at"],
                                 "identity_status": "VERIFIED_FROM_OWN_TEXT" if ok else "UNVERIFIED",
                                 "identity_evidence": {"record_title": r["record_title"], "tokens_in_pdf_first_3_pages": toks, "pdf_text_chars": f["pdf_text_chars"],
                                                       "note": None if ok else "PDF has no usable text layer (scanned); identity rests on the India Code record title only; needs OCR before it is treated as verified"},
                                 "source_class": "official India Code API (indiacode.gov.in), repealed-Acts record"})
(HERE / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

# --- route A recovery
a13 = [r for r in items if r["golden_id"] == "ROUTEA-ACT13-1975"]
route_a = {
    "act_13_of_1975": {
        "held_copy_sha256": "8358d2b3882b2a7407655fe5f0cd469879b2b9d27bf458b129020af17de9b7f4",
        "result": "EXACT_URL_NOT_CONFIRMED",
        "explanation": "India Code holds three records titled for the Air Force and Army Laws (Amendment) Act 1975. Each file's own text names the Act and 1975, but none of the three downloads has the held copy's sha256, so none can be stated as the held copy's source. They are different renditions of the same Act.",
        "candidates": [{"record_uuid": r["record_uuid"], "record_title": r["record_title"], "collection": r["record_collection"],
                        "source_url": r["files"][0]["source_url"], "sha256": r["files"][0]["sha256"], "bytes": r["files"][0]["bytes"],
                        "retrieved_at": r["files"][0]["retrieved_at"], "equals_held_copy": r["files"][0]["equals_engineering_held_copy"]} for r in a13]},
    "four_c14_only_copies": {
        "result": "NOT_ATTEMPTED",
        "doc_ids": ["mkr2-13e2b6eb66add222", "mkr2-5e60e2afe30d0fe7", "mkr2-c9da896e7a16c481", "mkr2-e68752502a3e1f64"],
        "reason": "Nothing identifying these copies (title, number, date) is in the registers I may read, and the copies themselves (Hugging Face preservation paths and the Stream A worktree) were out of reach: the worktree is off-limits and I made no Hugging Face reads. Their identity text is needed before a source can be searched. Stream A can supply the first-page text or a title and number per sha256."}}
(HERE / "ROUTE_A_RECOVERY.json").write_text(json.dumps(route_a, indent=1) + "\n", encoding="utf-8")

# --- disposition of every one of the 70
FABLE_HELD_ENG = {"GS-0165": "Barsay", "GS-0183": "Ratan Singh", "GS-0146": "Thomas Vaidyan", "GS-0205": "Col NC Isaac", "GS-0164": "Ram Sarup", "GS-0170": "Jasbir Singh"}
RATIONALE = {
    "GS-0159": "Supreme Court host needed; none on the allow-list (config/sources.yaml); bucket year index has no matching reported judgment (Fable addendum 2). Owner must add a verified court host and a direct document address, or a person supplies it",
    "GS-0160": "as GS-0159", "GS-0211": "as GS-0159", "GS-0220": "as GS-0159",
    "GS-0203": "Not located: the bucket's year index carries only paths and neutral citations (no titles) and I have no Parquet reader (pyarrow not installed; installing is a system change I did not make). The 2014 order may not be a reported judgment, so it may not be in the bucket at all",
    "GS-0003": "Not on any official site (Fable); custodian request A4-ACQ-041. Suspected restricted uploads deliberately not acquired",
    "GS-0011": "India Code record 'Air Force Rules 1969' exists but has no downloadable file (empty ORIGINAL bundle)",
    "GS-0038": "India Code record 'Constitution of India' exists but has no downloadable file (empty ORIGINAL bundle); the legislative.gov.in Constitution text was not tried",
    "GS-0070": "Not on India Code (0 search results). Archive.org is allow-listed but was not searched",
    "GS-0074": "CrPC 1898: India Code returned only section-level records referring to it, no Act record",
}
CAT = {
    "egazette": "e-Gazette: robots.txt unavailable (503 per Fable on 6-7 Dec; one retry this session with the Let's Encrypt chain bundle timed out). Stop-rule applies; retry outside working hours",
    "india_code_absent": "Searched India Code (title search, all collections): no record. No other allow-listed source tried",
    "mod_js": "Not on India Code. The MoD acts/rules page is a JavaScript-rendered shell with no document links in its HTML (Fable); listing cannot be enumerated without running site scripts, which I did not do",
}
EG = {32, 61, 62, 63, 64, 65, 59}
disp = []
for r in missing:
    g = r["source_id"]
    n = int(g[3:])
    d = {"golden_id": g, "tier": r["tier"], "citation": r["raw"]}
    if g in ic and ic[g]["result"] == "OBTAINED":
        d["disposition"] = "OBTAINED"
        d["detail"] = f"India Code; identity {ic[g]['identity_status']}"
    elif g in sc and sc[g]["result"] == "OBTAINED":
        d["disposition"] = "OBTAINED"
        d["detail"] = f"open-data bucket; identity {sc[g]['identity_status']}"
    elif g in [m["matched_golden_id"] for m in manifest]:
        m = [x for x in manifest if x["matched_golden_id"] == g][0]
        d["disposition"] = "OBTAINED_IDENTITY_UNVERIFIED" if m["identity_status"] == "UNVERIFIED" else "OBTAINED"
        d["detail"] = m["identity_evidence"].get("note") or f"India Code; identity {m['identity_status']}"
    elif g in FABLE_MAP:
        d["disposition"] = "HELD_BY_RESEARCH"
        d["detail"] = "sha256 in HELD_BY_RESEARCH.json"
    elif g in FABLE_HELD_ENG:
        d["disposition"] = "HELD_ELSEWHERE_PER_RESEARCH"
        d["detail"] = "Fable's record: already in the held corpus or the engineering working store (not in MKR-1 under the golden identity; register alias needed, roadmap Q6/Q12). Not re-fetched"
    elif g in RATIONALE:
        d["disposition"] = "NOT_OBTAINED"
        d["detail"] = RATIONALE[g]
    elif n in EG:
        d["disposition"] = "NOT_OBTAINED"
        d["detail"] = CAT["egazette"] if n != 59 else CAT["mod_js"]
    elif n in (6, 9, 21, 15, 73, 12, 52, 53, 54, 55, 56, 57, 67, 68, 69):
        d["disposition"] = "NOT_OBTAINED"
        d["detail"] = CAT["india_code_absent"] if n in (6, 9, 21, 15, 73) else CAT["mod_js"]
    else:
        d["disposition"] = "NOT_OBTAINED"
        d["detail"] = "not attempted or no source found; see request log"
    disp.append(d)
(HERE / "DISPOSITION.json").write_text(json.dumps(disp, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
from collections import Counter
cnt = Counter(d["disposition"] for d in disp)
lines = ["# Disposition of the 70 golden sources missing from MKR-1", "", "Counts: " + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())), "",
         "| Tier | Golden id | Citation | Disposition | Detail |", "| --- | --- | --- | --- | --- |"]
for d in sorted(disp, key=lambda d: (d["disposition"], d["tier"], d["golden_id"])):
    lines.append(f"| {d['tier']} | {d['golden_id']} | {d['citation']} | {d['disposition']} | {d['detail']} |")
(HERE / "DISPOSITION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(cnt, len(manifest), len(held_research))
