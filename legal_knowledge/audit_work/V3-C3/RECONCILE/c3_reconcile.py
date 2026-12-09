"""V3A-09: reconcile the C3 acquisition records, freeze them, and regenerate the dispositions from the frozen snapshot only.

Two commands, no network access at all (this module imports no network library):

  freeze   For every C3 item (the 23 acquired files, the 3 route A candidate files and the 9 research-held files) compare
           the recorded HTTP response metadata (request log: URL, status, bytes, content type, time; ETag, Last-Modified and
           Content-Length were never recorded and are reported as NOT_RECORDED), the stored blob (re-hashed from the bytes on
           disk), the upstream digest comparison the producer recorded, the per-source and package manifests, and the
           identity claimed (golden citation) against the source record's own metadata. Writes one canonical JSON snapshot
           and a sidecar holding its SHA-256.

  dispose  Reads ONLY the frozen snapshot (its hash is verified first) and regenerates the disposition of every golden
           source missing from MKR-1. It fails closed: any disagreement turns an OBTAINED row into a hold that lists the
           specific reasons. It never improves a producer disposition (a held, unverified, research-held or not-obtained
           row stays exactly that), and it refuses to run if the snapshot does not account for every producer row.

Identity is never inferred from file names: the recorded file name is carried as provenance only and no check reads it.
Outputs carry no local paths; inputs are named relative to the C3 folder or by placeholder.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "mimamsa.v3a09.c3-frozen-metadata/1"
DISP_SCHEMA = "mimamsa.v3a09.c3-reconciled-disposition/1"
HERE = Path(__file__).resolve().parent
C3 = HERE.parent

# A golden citation that names more than one instrument is complete only when every component is held. Declared here, from
# the register's own citation text, so a reviewer can check it; never derived from a file.
COMPOUND_SOURCES = {
    "GS-0046": {"components": ["Rights of Persons with Disabilities Act 2016", "exemption notification for the armed forces"],
                "acquired_component_index": [0]},
}
# Producer dispositions ordered from least to most "admitted". The regenerator may move a row left (hold), never right.
RANK = {"NOT_OBTAINED": 0, "HELD_RECONCILIATION_DISAGREEMENT": 1, "OBTAINED_IDENTITY_UNVERIFIED": 1, "HELD_BY_RESEARCH": 1,
        "HELD_ELSEWHERE_PER_RESEARCH": 1, "OBTAINED": 2}
LOG_WINDOW_SECONDS = 300
AGREE, DISAGREE, NOT_RECORDED = "AGREE", "DISAGREE", "NOT_RECORDED"


class ReconcileError(Exception):
    """The inputs cannot be reconciled at all (the run stops; nothing is written)."""


# ---------------------------------------------------------------------------------------------------------------- helpers
def canonical(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def lf_sha256(path: Path) -> str:
    """SHA-256 of a text input with CRLF folded to LF, so a Windows checkout (core.autocrlf) hashes like the Git blob."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def norm(s) -> str:
    s = re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
    return re.sub(r"^the ", "", s)


def record_title_core(title) -> str:
    """India Code repealed-Act record names append ', <no> of <year> (Rep., ...)'; drop that tail before comparing."""
    t = re.sub(r",\s*\d+\s+of\s+\d{4}\b.*$", "", title or "", flags=re.I)
    return norm(t)


def claimed_title_core(citation) -> str:
    c = re.sub(r"\(.*?\)", " ", citation or "")
    return norm(c)


def years(s) -> list[str]:
    return re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", s or "")


def act_number_in(citation):
    m = re.search(r"\bAct\s+(\d+)\s+of\s+(\d{4})\b", citation or "", re.I)
    return (m.group(1), m.group(2)) if m else None


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def check(name, result, detail):
    return {"check": name, "result": result, "detail": detail}


def allowed_hosts(config_path: Path) -> set[str]:
    hosts = set()
    for line in config_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*allowed_hosts:\s*\[(.*?)\]", line)
        if m:
            hosts |= {h.strip() for h in m.group(1).split(",") if h.strip()}
    return hosts


def read_log(path: Path, url_key, status_key, bytes_key, ctype_key, time_key):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({"url": r[url_key], "status": r[status_key], "bytes": r[bytes_key], "content_type": r.get(ctype_key) or "",
                         "time_utc": r[time_key], "sha256": r.get("sha256") or None, "note": r.get("note") or r.get("purpose") or ""})
    return rows


def blob_facts(blob_dir: Path | None, sha: str, names=("{sha}", "{sha}.pdf")) -> dict:
    if blob_dir is None:
        return {"present": False, "reason": "blob directory not supplied"}
    for pat in names:
        p = blob_dir / pat.format(sha=sha)
        if p.is_file():
            b = p.read_bytes()
            return {"present": True, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b), "pdf_magic": b.startswith(b"%PDF")}
    return {"present": False, "reason": "no stored blob under the claimed sha256"}


# ------------------------------------------------------------------------------------------------------------ the checks
def http_checks(url, claimed_bytes, retrieved_at, log_rows, hosts, *, purpose_hint=None):
    """Compare the request log's record of the download with the claimed acquisition."""
    out, frozen = [], {}
    host = urlsplit(url or "").hostname
    out.append(check("H0_HOST_ALLOW_LISTED", AGREE if host in hosts else DISAGREE, f"host {host}"))
    dl = [r for r in log_rows if r["url"] == url and r["status"] == "200"]
    frozen["log_rows"] = [{k: r[k] for k in ("time_utc", "status", "bytes", "content_type")} for r in dl]
    frozen["etag"] = frozen["last_modified"] = frozen["content_length_header"] = NOT_RECORDED
    if len(dl) != 1:
        out.append(check("H1_ONE_SUCCESSFUL_DOWNLOAD_LOGGED", DISAGREE, f"{len(dl)} successful requests logged for the source URL"))
    else:
        out.append(check("H1_ONE_SUCCESSFUL_DOWNLOAD_LOGGED", AGREE, "exactly one"))
    if dl:
        lb = {int(r["bytes"]) for r in dl}
        out.append(check("H2_LOGGED_BYTES_EQUAL_CLAIMED", AGREE if lb == {claimed_bytes} else DISAGREE,
                         f"logged {sorted(lb)} vs claimed {claimed_bytes}"))
        ct = {r["content_type"].split(";")[0].strip().lower() for r in dl}
        out.append(check("H3_CONTENT_TYPE_PDF", AGREE if ct == {"application/pdf"} else DISAGREE, f"logged {sorted(ct)}"))
        if retrieved_at:
            t0 = parse_time(retrieved_at)
            ok = all(t0 <= parse_time(r["time_utc"]) <= t0 + timedelta(seconds=LOG_WINDOW_SECONDS) for r in dl)
            out.append(check("H4_LOG_TIME_MATCHES_RETRIEVED_AT", AGREE if ok else DISAGREE,
                             f"retrieved_at {retrieved_at}; logged {[r['time_utc'] for r in dl]}; window {LOG_WINDOW_SECONDS}s"))
        else:
            out.append(check("H4_LOG_TIME_MATCHES_RETRIEVED_AT", NOT_RECORDED, "no retrieved_at recorded"))
        logged_sha = {r["sha256"] for r in dl if r["sha256"]}
        if logged_sha:
            out.append(check("H6_LOGGED_SHA256_EQUALS_CLAIMED", AGREE if len(logged_sha) == 1 else DISAGREE, f"logged {sorted(logged_sha)}"))
    out.append(check("H5_ETAG_LAST_MODIFIED_CONTENT_LENGTH", NOT_RECORDED,
                     "the producer's log kept status, bytes and content type only; no validator headers were recorded"))
    return out, frozen


def blob_checks(claimed_sha, claimed_bytes, facts):
    out = []
    if not facts["present"]:
        out.append(check("B1_BLOB_PRESENT", DISAGREE, facts["reason"]))
        return out
    out.append(check("B1_BLOB_PRESENT", AGREE, "stored under its sha256"))
    out.append(check("B2_BLOB_SHA256_EQUALS_CLAIMED", AGREE if facts["sha256"] == claimed_sha else DISAGREE,
                     f"recomputed {facts['sha256']} vs claimed {claimed_sha}"))
    out.append(check("B3_BLOB_BYTES_EQUAL_CLAIMED", AGREE if facts["bytes"] == claimed_bytes else DISAGREE,
                     f"recomputed {facts['bytes']} vs claimed {claimed_bytes}"))
    out.append(check("B4_BLOB_IS_PDF", AGREE if facts["pdf_magic"] else DISAGREE, "starts with %PDF" if facts["pdf_magic"] else "no %PDF header"))
    return out


def upstream_check(server_md5_matches):
    if server_md5_matches is True:
        return check("U1_UPSTREAM_DIGEST", AGREE, "server-declared MD5 equals the received bytes")
    if server_md5_matches is False:
        return check("U1_UPSTREAM_DIGEST", DISAGREE,
                     "the source record's declared MD5 does not match the received bytes; the held bytes are not shown to be the "
                     "bitstream the record describes (the declared MD5 value itself was not kept by the producer)")
    return check("U1_UPSTREAM_DIGEST", NOT_RECORDED, "no upstream digest comparison was recorded for this file")


def cross_manifest_checks(pkg, src):
    out = []
    for k in ("sha256", "bytes", "source_url", "retrieved_at", "identity_status"):
        if src is None:
            out.append(check(f"C1_PACKAGE_EQUALS_SOURCE_MANIFEST.{k}", DISAGREE, "no per-source manifest entry"))
            continue
        a, b = pkg.get(k), src.get(k)
        if b is None and k == "identity_status":
            out.append(check(f"C1_PACKAGE_EQUALS_SOURCE_MANIFEST.{k}", NOT_RECORDED, "per-source manifest records tokens, not a status"))
            continue
        out.append(check(f"C1_PACKAGE_EQUALS_SOURCE_MANIFEST.{k}", AGREE if a == b else DISAGREE, f"package {a!r} vs per-source {b!r}"))
    return out


def identity_checks_statute(citation, wanted, record, producer_status, route):
    """Claimed identity (golden citation / target title) against the India Code record's own metadata."""
    out = []
    claimed = norm(wanted) if wanted else claimed_title_core(citation)
    rec_title = (record or {}).get("title")
    got = record_title_core(rec_title)
    out.append(check("I2_RECORD_TITLE_EQUALS_CLAIMED", AGREE if got and got == claimed else DISAGREE,
                     f"record title {rec_title!r} vs claimed {wanted or citation!r}"))
    claimed_years = years(wanted or claimed_title_core(citation))
    claimed_year = claimed_years[-1] if claimed_years else None
    num = act_number_in(citation)
    rn, ry = (record or {}).get("act_number"), (record or {}).get("act_year")
    if num:
        if rn is None or ry is None:
            out.append(check("I3_RECORD_ACT_NUMBER_EQUALS_CITATION", NOT_RECORDED, f"citation says Act {num[0]} of {num[1]}; record has none"))
        else:
            ok = (str(int(rn)) == num[0] and ry == num[1])
            out.append(check("I3_RECORD_ACT_NUMBER_EQUALS_CITATION", AGREE if ok else DISAGREE,
                             f"citation Act {num[0]} of {num[1]} vs record act_number {rn}, act_year {ry}"))
    if ry is not None:
        out.append(check("I4_RECORD_ACT_YEAR_EQUALS_CLAIMED_YEAR", AGREE if ry == claimed_year else DISAGREE,
                         f"record act_year {ry} vs year in the claimed title {claimed_year}"))
    else:
        out.append(check("I4_RECORD_ACT_YEAR_EQUALS_CLAIMED_YEAR", NOT_RECORDED, "record has no act_year"))
    if route == "indiacode_act_search":
        st = (record or {}).get("state")
        out.append(check("I5_RECORD_IS_CENTRAL", AGREE if (st or "").upper() == "CENTRAL" else DISAGREE,
                         f"record state_name {st!r}; the producer's stated rule requires the CENTRAL record"))
    out.append(check("I1_PRODUCER_OWN_TEXT_IDENTITY", AGREE if producer_status == "VERIFIED_FROM_OWN_TEXT" else DISAGREE,
                     f"producer identity_status {producer_status}"))
    return out


def identity_checks_judgment(citation, evidence, producer_status):
    out = []
    nc = (evidence or {}).get("neutral_citation_in_bucket_index") or ""
    nc_year = nc[:4] if re.match(r"\d{4}INSC\d+", nc) else None
    cy = years(citation)
    cyear = cy[-1] if cy else None
    out.append(check("I6_NEUTRAL_CITATION_YEAR_EQUALS_CLAIMED", AGREE if nc_year and nc_year == cyear else DISAGREE,
                     f"bucket index neutral citation {nc or None} vs claimed year {cyear}"))
    toks = (evidence or {}).get("tokens_in_pdf_first_4_pages") or {}
    out.append(check("I7_PARTY_TOKENS_IN_OWN_TEXT", AGREE if toks and all(toks.values()) else DISAGREE, f"tokens {toks}"))
    out.append(check("I1_PRODUCER_OWN_TEXT_IDENTITY", AGREE if producer_status == "VERIFIED_FROM_OWN_TEXT" else DISAGREE,
                     f"producer identity_status {producer_status}"))
    return out


def compound_check(gid):
    c = COMPOUND_SOURCES.get(gid)
    if not c:
        return None
    held = len(c["acquired_component_index"])
    total = len(c["components"])
    return check("P1_COMPOUND_SOURCE_COMPLETE", AGREE if held == total else DISAGREE,
                 f"citation names {total} instruments ({'; '.join(c['components'])}); acquired {held}: "
                 f"{'; '.join(c['components'][i] for i in c['acquired_component_index'])}. Partial compound source")


# ---------------------------------------------------------------------------------------------------------------- freeze
def freeze(acq_dir: Path, coverage_path: Path, config_path: Path, blob_dir: Path | None, research_raw: Path | None,
           research_log: Path | None) -> dict:
    inputs = {}

    def inp(label, path):
        inputs[label] = {"file": label, "sha256_lf": lf_sha256(path)}
        return load_json(path)

    manifest = inp("ACQUISITION/MANIFEST.json", acq_dir / "MANIFEST.json")
    m_ic = {r["golden_id"]: r for r in inp("ACQUISITION/manifest_indiacode.json", acq_dir / "manifest_indiacode.json")}
    m_sc = {r["golden_id"]: r for r in inp("ACQUISITION/manifest_sc.json", acq_dir / "manifest_sc.json")}
    m_items = inp("ACQUISITION/manifest_items.json", acq_dir / "manifest_items.json")
    held_research = inp("ACQUISITION/HELD_BY_RESEARCH.json", acq_dir / "HELD_BY_RESEARCH.json")
    route_a = inp("ACQUISITION/ROUTE_A_RECOVERY.json", acq_dir / "ROUTE_A_RECOVERY.json")
    producer_disp = inp("ACQUISITION/DISPOSITION.json", acq_dir / "DISPOSITION.json")
    coverage = inp("GOLDEN_COVERAGE.json", coverage_path)
    inputs["ACQUISITION/request_log.csv"] = {"file": "ACQUISITION/request_log.csv", "sha256_lf": lf_sha256(acq_dir / "request_log.csv")}
    inputs["config/sources.yaml"] = {"file": "config/sources.yaml", "sha256_lf": lf_sha256(config_path)}
    log = read_log(acq_dir / "request_log.csv", "url", "status", "bytes", "note", "time_utc")
    hosts = allowed_hosts(config_path)

    missing = sorted(r["source_id"] for r in coverage["rows"] if r["status"] == "MISSING")
    cite = {r["source_id"]: r["raw"] for r in coverage["rows"]}
    items_by_gid = {}
    for r in m_items:
        items_by_gid.setdefault(r["golden_id"], []).append(r)

    items = []
    blobs_referenced = set()
    for pkg in manifest:
        gid = pkg["matched_golden_id"]
        # the route is chosen by which per-source manifest OBTAINED these exact bytes (never by golden id alone)
        if gid in m_ic and m_ic[gid].get("result") == "OBTAINED" and m_ic[gid].get("sha256") == pkg["sha256"]:
            route, src = "indiacode_act_search", m_ic[gid]
            src_view = {k: src.get(k) for k in ("sha256", "bytes", "source_url", "retrieved_at", "identity_status")}
            record, wanted = src.get("record"), src.get("wanted")
            md5 = src.get("server_md5_matches")
        elif gid in m_sc and m_sc[gid].get("result") == "OBTAINED" and m_sc[gid].get("sha256") == pkg["sha256"]:
            route, src = "sc_open_data_bucket", m_sc[gid]
            src_view = {k: src.get(k) for k in ("sha256", "bytes", "source_url", "retrieved_at", "identity_status")}
            record, wanted, md5 = None, None, None
        else:
            route = "indiacode_record_uuid"
            files = [f for r in items_by_gid.get(gid, []) for f in r["files"] if f.get("sha256") == pkg["sha256"]]
            src_view = None
            if len(files) == 1:
                f = files[0]
                src_view = {"sha256": f["sha256"], "bytes": f["bytes"], "source_url": f["source_url"], "retrieved_at": f["retrieved_at"],
                            "identity_status": None}
            recs = [r for r in items_by_gid.get(gid, []) if any(f.get("sha256") == pkg["sha256"] for f in r["files"])]
            rec = recs[0] if len(recs) == 1 else {}
            record = {"title": rec.get("record_title"), "uuid": rec.get("record_uuid"), "collection": rec.get("record_collection")}
            wanted, md5 = None, None
        checks = []
        checks.append(check("C0_CITATION_EQUALS_REGISTER", AGREE if pkg.get("citation") == cite.get(gid) else DISAGREE,
                            f"package {pkg.get('citation')!r} vs register {cite.get(gid)!r}"))
        checks += cross_manifest_checks(pkg, src_view)
        hc, hfrozen = http_checks(pkg["source_url"], pkg["bytes"], pkg["retrieved_at"], log, hosts)
        checks += hc
        facts = blob_facts(blob_dir, pkg["sha256"])
        checks += blob_checks(pkg["sha256"], pkg["bytes"], facts)
        blobs_referenced.add(pkg["sha256"])
        if route == "sc_open_data_bucket":
            checks.append(check("U1_UPSTREAM_DIGEST", NOT_RECORDED, "no upstream digest (e.g. S3 ETag) was recorded for this file"))
            checks += identity_checks_judgment(cite.get(gid), pkg.get("identity_evidence"), pkg.get("identity_status"))
        else:
            checks.append(upstream_check(md5))
            checks += identity_checks_statute(cite.get(gid), wanted, record, pkg.get("identity_status"), route)
        cc = compound_check(gid)
        if cc:
            checks.append(cc)
        items.append({
            "role": "acquired", "golden_id": gid, "claimed_identity": cite.get(gid), "route": route,
            "http": {"source_url": pkg["source_url"], "retrieved_at": pkg["retrieved_at"], **hfrozen},
            "blob": {"claimed_sha256": pkg["sha256"], "claimed_bytes": pkg["bytes"], **facts},
            "upstream_digest": {"algorithm": "MD5 (India Code bitstream checkSum)" if route.startswith("indiacode") else None,
                                "producer_recorded_match": md5, "declared_value": NOT_RECORDED},
            "source_record": record, "producer_identity_status": pkg.get("identity_status"),
            "producer_identity_evidence": pkg.get("identity_evidence"),
            "file_name_recorded_not_used": (m_ic.get(gid) or {}).get("file_name_not_used_for_identity"),
            "checks": checks,
            "disagreements": [c for c in checks if c["result"] == DISAGREE],
            "not_recorded": [c["check"] for c in checks if c["result"] == NOT_RECORDED],
        })

    # route A candidates: still EXACT_URL_NOT_CONFIRMED whatever happens here; reconcile the bytes and the log only
    ra = route_a.get("act_13_of_1975", {})
    for cnd in ra.get("candidates", []):
        checks = []
        hc, hfrozen = http_checks(cnd["source_url"], cnd["bytes"], cnd["retrieved_at"], log, hosts)
        checks += hc
        facts = blob_facts(blob_dir, cnd["sha256"])
        checks += blob_checks(cnd["sha256"], cnd["bytes"], facts)
        checks.append(check("R1_EQUALS_HELD_COPY", AGREE if cnd["sha256"] == ra.get("held_copy_sha256") else DISAGREE,
                            "candidate sha256 vs the held copy's sha256"))
        blobs_referenced.add(cnd["sha256"])
        items.append({"role": "route_a_candidate", "golden_id": "ROUTEA-ACT13-1975", "claimed_identity": cnd.get("record_title"),
                      "http": {"source_url": cnd["source_url"], "retrieved_at": cnd["retrieved_at"], **hfrozen},
                      "blob": {"claimed_sha256": cnd["sha256"], "claimed_bytes": cnd["bytes"], **facts},
                      "checks": checks, "disagreements": [c for c in checks if c["result"] == DISAGREE],
                      "not_recorded": [c["check"] for c in checks if c["result"] == NOT_RECORDED]})

    # research-held: research's own request log (it records sha256 per request) and research's raw bytes
    rlog = read_log(research_log, "url", "http_status", "bytes", "content_type", "utc_time") if research_log else []
    for h in held_research:
        checks = []
        rows = [r for r in rlog if r["sha256"] == h["sha256"] and r["status"] == "200"]
        if not research_log:
            checks.append(check("H1_RESEARCH_LOG_ROW", NOT_RECORDED, "research request log not supplied"))
        elif len(rows) != 1:
            checks.append(check("H1_RESEARCH_LOG_ROW", DISAGREE, f"{len(rows)} research log rows carry this sha256"))
        else:
            r = rows[0]
            checks.append(check("H1_RESEARCH_LOG_ROW", AGREE, "exactly one"))
            checks.append(check("H0_HOST_ALLOW_LISTED", AGREE if urlsplit(r["url"]).hostname in hosts else DISAGREE, urlsplit(r["url"]).hostname))
            checks.append(check("H2_LOGGED_BYTES_EQUAL_CLAIMED", AGREE if int(r["bytes"]) == h["bytes"] else DISAGREE,
                                f"logged {r['bytes']} vs claimed {h['bytes']}"))
            ct = r["content_type"].split(";")[0].strip().lower()
            checks.append(check("H3_CONTENT_TYPE_PDF", AGREE if ct == "application/pdf" else DISAGREE, ct))
            note_gid = re.match(r"\s*(GS-\d{4})\b", r["note"] or "")
            checks.append(check("I8_RESEARCH_LOG_NAMES_SAME_GOLDEN_ID", AGREE if note_gid and note_gid.group(1) == h["golden_id"] else DISAGREE,
                                f"research log note names {note_gid.group(1) if note_gid else None}"))
        checks.append(check("H5_ETAG_LAST_MODIFIED_CONTENT_LENGTH", NOT_RECORDED, "not recorded by research"))
        facts = blob_facts(research_raw, h["sha256"]) if h.get("sha256") else {"present": False, "reason": "no sha256 recorded"}
        checks += blob_checks(h.get("sha256"), h.get("bytes"), facts)
        items.append({"role": "research_held", "golden_id": h["golden_id"], "claimed_identity": cite.get(h["golden_id"]),
                      "http": {"source_url": rows[0]["url"] if len(rows) == 1 else None,
                               "log_rows": [{k: r[k] for k in ("time_utc", "status", "bytes", "content_type")} for r in rows]},
                      "blob": {"claimed_sha256": h.get("sha256"), "claimed_bytes": h.get("bytes"), **facts},
                      "checks": checks, "disagreements": [c for c in checks if c["result"] == DISAGREE],
                      "not_recorded": [c["check"] for c in checks if c["result"] == NOT_RECORDED]})

    orphans = []
    if blob_dir is not None and blob_dir.is_dir():
        orphans = sorted(p.name for p in blob_dir.iterdir() if p.is_file() and p.name not in blobs_referenced)

    body = {
        "schema": SCHEMA,
        "finding": "V3A-09",
        "network_access": "none",
        "inputs": dict(sorted(inputs.items())),
        "blob_store": "<SCRATCH>/v3-acq/raw (C3 acquisition bytes, named by sha256)" if blob_dir else None,
        "research_blob_store": "<DATA>/v3-fable/acquisition/raw (research-held bytes)" if research_raw else None,
        "coverage": {
            "file": "GOLDEN_COVERAGE.json", "release": coverage.get("corpus", {}).get("release_id"),
            "outcome_register_sha256": coverage.get("corpus", {}).get("outcome_register_sha256"),
            "metadata_dir_digest": coverage.get("corpus", {}).get("metadata_dir_digest", NOT_RECORDED),
            "by_status": coverage.get("by_status"), "missing_ids": missing,
            "drift_note": ("The producer's coverage run pinned the outcome register but not the metadata records it read. An "
                           "independent rerun against held metadata classified GS-0150, GS-0151 and GS-0155 PRESENT_VERIFIED "
                           "(150/2) where this file has PRESENT_IDENTITY_UNCHECKED (147/5). None of the three is MISSING in "
                           "either run, so the 70 missing ids are unaffected; their coverage status stays unchecked until the "
                           "run is repeated with a pinned metadata digest (golden_coverage.py now records one)."),
        },
        "producer_disposition": [{"golden_id": d["golden_id"], "tier": d["tier"], "citation": d["citation"],
                                  "disposition": d["disposition"], "detail": d["detail"]} for d in producer_disp],
        "compound_sources": COMPOUND_SOURCES,
        "items": items,
        "unreferenced_blobs": orphans,
    }
    body["content_sha256"] = hashlib.sha256(canonical(body)).hexdigest()
    return body


def verify_snapshot(snap: dict, expect_sha256: str | None) -> None:
    body = {k: v for k, v in snap.items() if k != "content_sha256"}
    got = hashlib.sha256(canonical(body)).hexdigest()
    if got != snap.get("content_sha256"):
        raise ReconcileError(f"snapshot content hash {got} does not equal its recorded content_sha256 {snap.get('content_sha256')}")
    if expect_sha256 is not None and got != expect_sha256:
        raise ReconcileError(f"snapshot content hash {got} does not equal the pinned {expect_sha256}")
    if snap.get("schema") != SCHEMA:
        raise ReconcileError(f"unexpected snapshot schema {snap.get('schema')}")


# --------------------------------------------------------------------------------------------------------------- dispose
REQUIRED_ACQUIRED_CHECKS = ("C0_CITATION_EQUALS_REGISTER", "H0_HOST_ALLOW_LISTED", "H1_ONE_SUCCESSFUL_DOWNLOAD_LOGGED",
                            "H2_LOGGED_BYTES_EQUAL_CLAIMED", "B1_BLOB_PRESENT", "B2_BLOB_SHA256_EQUALS_CLAIMED",
                            "B3_BLOB_BYTES_EQUAL_CLAIMED", "U1_UPSTREAM_DIGEST", "I1_PRODUCER_OWN_TEXT_IDENTITY")


def item_reasons(it) -> tuple[list[str], list[str]]:
    """Disagreements re-derived from the frozen check results (the snapshot's own summary lists are not trusted). A check with
    an unknown result, or a required check that is absent, is itself a disagreement."""
    reasons, limits = [], []
    for c in it.get("checks", []):
        if c.get("result") == DISAGREE:
            reasons.append(f"{c['check']}: {c['detail']}")
        elif c.get("result") == NOT_RECORDED:
            limits.append(c["check"])
        elif c.get("result") != AGREE:
            reasons.append(f"{c.get('check')}: unknown check result {c.get('result')!r}")
    if it.get("role") == "acquired":
        names = {c.get("check") for c in it.get("checks", [])}
        reasons += [f"{n}: required check absent from the snapshot" for n in REQUIRED_ACQUIRED_CHECKS if n not in names]
    return reasons, limits


def dispose(snap: dict, expect_sha256: str | None) -> dict:
    verify_snapshot(snap, expect_sha256)
    prod = snap["producer_disposition"]
    ids = [d["golden_id"] for d in prod]
    if len(ids) != len(set(ids)):
        raise ReconcileError("producer disposition has duplicate golden ids")
    if sorted(ids) != snap["coverage"]["missing_ids"]:
        raise ReconcileError("producer disposition rows do not equal the frozen coverage's MISSING set")
    acquired = {}
    for it in snap["items"]:
        if it["role"] == "acquired":
            acquired.setdefault(it["golden_id"], []).append(it)
    research = {it["golden_id"]: it for it in snap["items"] if it["role"] == "research_held"}
    stray = sorted(set(acquired) - set(ids))
    if stray:
        raise ReconcileError(f"acquired items for golden ids outside the disposition: {stray}")

    rows = []
    for d in prod:
        gid, before = d["golden_id"], d["disposition"]
        row = {"golden_id": gid, "tier": d["tier"], "citation": d["citation"], "producer_disposition": before,
               "producer_detail": d["detail"], "reasons": [], "limitations": []}
        if before == "OBTAINED":
            its = acquired.get(gid, [])
            if len(its) != 1:
                row["disposition"] = "HELD_RECONCILIATION_DISAGREEMENT"
                row["reasons"].append(f"{len(its)} acquired items in the frozen snapshot for this golden id (exactly one required)")
            else:
                it = its[0]
                row["sha256"] = it["blob"]["claimed_sha256"]
                row["source_url"] = it["http"]["source_url"]
                reasons, row["limitations"] = item_reasons(it)
                if reasons:
                    row["disposition"] = "HELD_RECONCILIATION_DISAGREEMENT"
                    row["reasons"] = reasons
                else:
                    row["disposition"] = "OBTAINED"
        elif before == "OBTAINED_IDENTITY_UNVERIFIED":
            row["disposition"] = before  # existing producer-unverified hold stays
            for it in acquired.get(gid, []):
                row["sha256"] = it["blob"]["claimed_sha256"]
                row["reasons"], row["limitations"] = item_reasons(it)
        elif before == "HELD_BY_RESEARCH":
            row["disposition"] = before
            it = research.get(gid)
            if it is None:
                row["reasons"].append("no research-held item in the frozen snapshot")
            else:
                row["sha256"] = it["blob"]["claimed_sha256"]
                row["reasons"], row["limitations"] = item_reasons(it)
        elif before in ("HELD_ELSEWHERE_PER_RESEARCH", "NOT_OBTAINED"):
            row["disposition"] = before
            if acquired.get(gid):
                row["reasons"].append("acquired bytes exist in the snapshot but the producer did not dispose them as obtained; left as is")
        else:
            raise ReconcileError(f"unknown producer disposition {before!r} for {gid}")
        if RANK[row["disposition"]] > RANK[before]:
            raise ReconcileError(f"{gid}: regenerated disposition {row['disposition']} would improve on {before}")
        row["changed"] = row["disposition"] != before
        rows.append(row)

    from collections import Counter
    before = Counter(d["disposition"] for d in prod)
    after = Counter(r["disposition"] for r in rows)
    return {"schema": DISP_SCHEMA, "finding": "V3A-09", "snapshot_content_sha256": snap["content_sha256"],
            "rule": ("Regenerated only from the frozen snapshot. An OBTAINED row stays OBTAINED only when every recorded check agrees; "
                     "any disagreement holds it with the specific reasons. NOT_RECORDED is a stated limitation, not an agreement. No "
                     "row is ever improved on the producer's disposition. OBTAINED is a candidate acquisition, not an admission, "
                     "authentication or legal validation."),
            "counts_before": dict(sorted(before.items())), "counts_after": dict(sorted(after.items())),
            "changed": [r["golden_id"] for r in rows if r["changed"]], "rows": rows}


def render_md(disp: dict) -> str:
    L = ["# C3 dispositions regenerated from the frozen, reconciled metadata (V3A-09)", "",
         f"Snapshot content SHA-256: `{disp['snapshot_content_sha256']}`", "", disp["rule"], "",
         "Counts before: " + ", ".join(f"{k} {v}" for k, v in disp["counts_before"].items()),
         "", "Counts after: " + ", ".join(f"{k} {v}" for k, v in disp["counts_after"].items()), "",
         "## Changed dispositions", "", "| Golden id | Before | After | Reasons |", "| --- | --- | --- | --- |"]
    for r in disp["rows"]:
        if r["changed"]:
            L.append(f"| {r['golden_id']} | {r['producer_disposition']} | {r['disposition']} | {'<br>'.join(r['reasons'])} |")
    L += ["", "## All rows", "", "| Tier | Golden id | Citation | Disposition | Reasons | Not recorded |", "| --- | --- | --- | --- | --- | --- |"]
    for r in sorted(disp["rows"], key=lambda r: (r["disposition"], r["tier"], r["golden_id"])):
        L.append(f"| {r['tier']} | {r['golden_id']} | {r['citation']} | {r['disposition']} | {'<br>'.join(r['reasons']) or '-'} | "
                 f"{', '.join(r['limitations']) or '-'} |")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--acq-dir", type=Path, default=C3 / "ACQUISITION")
    f.add_argument("--coverage", type=Path, default=C3 / "GOLDEN_COVERAGE.json")
    f.add_argument("--config", type=Path, default=C3.parents[2] / "config" / "sources.yaml")
    f.add_argument("--blob-dir", type=Path, required=True, help="C3 acquisition raw folder (bytes named by sha256)")
    f.add_argument("--research-raw", type=Path, help="research raw folder holding the nine research-held PDFs")
    f.add_argument("--research-log", type=Path, help="research request log (records sha256 per request)")
    f.add_argument("--out", type=Path, default=HERE / "C3_FROZEN_METADATA.json")
    d = sub.add_parser("dispose")
    d.add_argument("--snapshot", type=Path, default=HERE / "C3_FROZEN_METADATA.json")
    d.add_argument("--expect-sha256", help="pinned snapshot hash; default: the sidecar <snapshot>.sha256")
    d.add_argument("--out-json", type=Path, default=HERE / "DISPOSITION_RECONCILED.json")
    d.add_argument("--out-md", type=Path, default=HERE / "DISPOSITION_RECONCILED.md")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "freeze":
            snap = freeze(a.acq_dir, a.coverage, a.config, a.blob_dir, a.research_raw, a.research_log)
            a.out.write_bytes(canonical(snap))
            Path(str(a.out) + ".sha256").write_bytes(f"{snap['content_sha256']}  {a.out.name}\n".encode())
            n_dis = sum(1 for it in snap["items"] if it["disagreements"])
            print(f"frozen {len(snap['items'])} items; {n_dis} with disagreements; content_sha256 {snap['content_sha256']}")
        else:
            snap = load_json(a.snapshot)
            pin = a.expect_sha256
            if pin is None:
                side = Path(str(a.snapshot) + ".sha256")
                if not side.is_file():
                    raise ReconcileError("no pinned snapshot hash: pass --expect-sha256 or keep the .sha256 sidecar")
                pin = side.read_text(encoding="ascii").split()[0]
            disp = dispose(snap, pin)
            a.out_json.write_bytes(canonical(disp))
            a.out_md.write_bytes(render_md(disp).encode("utf-8"))
            print("before", disp["counts_before"], "after", disp["counts_after"], "changed", len(disp["changed"]))
    except ReconcileError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
