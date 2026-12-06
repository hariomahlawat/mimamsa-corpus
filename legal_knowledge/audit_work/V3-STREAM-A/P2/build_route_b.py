"""V3 Stream A P2-2: route B producer generation for the Cycle 14 copies that are Cycle 15 v7 candidates.

Builds a strict contract 2.1 exchange (identities, anchors, relationships, taxonomy, admissions, reviewed_records,
GENERATION.json) plus typed gate-receipt artefacts (registers/receipts/<sha256>.json) for every eligible admission,
validated with the in-repo reference (mimamsa_contract.c16: rules.exchange_issues strict, receipts.resolve_receipts
with the reference site recomputation). Nothing is uploaded, admitted to a release or promoted: the output is staged
on scratch for review (H-G2) and for the P2-6 HF branch write.

Evidence reuse (nothing re-done): bytes from the P1 pinned read at f8a46dfa (C: cache, content-addressed); page text
from the v7 package pages.jsonl.gz, re-serialised by the build's own page_format.rederive and checked page by page
against the v7 page_text_sha256; restricted register config/restricted_material.json.

Gate rules (contract section 10), fail closed: an item is ADMITTED only when every mandatory gate PASSes with a typed
receipt. G07: any embedded image keeps the copy held (images are inventoried, none is read or called decorative).
G08: AFT judgments are relevant by definition (owner brief, pipeline step 3); HC/SC relevance is NOT_RUN (a keyword
signal alone is never PASS) until a recorded decision exists (P2-3). Non-official carriers are held.

Run (paths are local and passed as arguments; none is committed):
  python -I build_route_b.py --repo <REPO> --index <pinned index json> --cas <cas dir> --v7-records <file>
         --v7-pages <file> --out <stage dir> --register-out <REPO>/.../P2/ROUTE_B_REGISTER.jsonl [--check]
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

HF_REPO = "hariomahlawat/mimamsa-corpus"
HF_REVISION = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
C21 = "mimamsa-corpus-contract/2.1"
TOOL = {"name": "v3-streamA-route-b", "version": "1.0.0"}
DERIV_PIPE = ("c15-candidate-v7-pagelist", "page-rederive-1")   # v7 page text, re-serialised to [[page N]]
OFFICIAL_HOSTS = {"aftrbghy.nic.in": "ISSUING_AUTHORITY"}
RECEIPT_KINDS = {"G01_HASH_VERIFIED": "HASH_REDOWNLOAD", "G02_FORMAT_DETECTED": "FORMAT_DETECTION",
                 "G03_RESTRICTED_REGISTER": "REGISTER_CHECK", "G04_ACCESS_MARKING_REVIEWED": "MARKING_SCREEN",
                 "G05_IDENTITY_RECORD_VALID": "IDENTITY_VALIDATION", "G06_TEXT_DERIVATIVE_VERIFIED": "DERIVATIVE_VERIFICATION",
                 "G07_EMBEDDED_IMAGES_ACCOUNTED": "IMAGE_ACCOUNTING", "G08_RELEVANCE_ASSESSED": "RELEVANCE_DECISION",
                 "G09_DUPLICATE_RESOLVED": "DUPLICATE_RESOLUTION", "G10_SCHEMA_VALID": "SCHEMA_VALIDATION"}
ASSERTED = {"MARKING_SCREEN", "RELEVANCE_DECISION", "DUPLICATE_RESOLUTION"}
GATES = list(RECEIPT_KINDS)
MARKING_ANY_PAGE = re.compile(r"^[ \t]*(for official use only|restricted|confidential|secret)[ \t]*$", re.I | re.M)
REVIEWER = "claude-streamA-relevance-review"
REVIEW_CODES = {"RELEVANT": {"R1", "R2"}, "NOT_RELEVANT": {"N1", "N2", "N3"}, "BORDERLINE": {"B1", "B2", "B3", "B4"}}
AFT_BASIS = ("Owner brief (CLAUDE.md, Processing pipeline step 3): AFT judgments are relevant by definition; "
             "copy acquired from the AFT Regional Bench Guwahati judgment listing (aftrbghy.nic.in/judgements.asp)")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_decorative(path: str | None) -> tuple[dict[str, str], bytes]:
    """The reviewed decorative-image register: image sha256 -> decorative_basis (P2/DECORATIVE_IMAGES.json)."""
    if not path:
        return {}, b""
    b = Path(path).read_bytes()
    d = json.loads(b)
    out = {e["image_sha256"]: e["decorative_basis"] for e in d["images"]}
    if len(out) != len(d["images"]) or any(len(v) < 3 or len(v) > 300 for v in out.values()):
        raise SystemExit("decorative register: duplicate image or basis length outside 3..300")
    return out, b


def site_occurrences(original: bytes, decorative: dict[str, str]) -> list[dict]:
    """Reference site recomputation for G07: re-read every embedded image of the original in page order (the same
    enumeration as the producer) and apply the pinned decorative register; nothing is OCR-read here."""
    import pymupdf
    h = sha(original)
    occ = []
    with pymupdf.open(stream=original, filetype="pdf") as pdf:
        for pg in pdf:
            for x in pg.get_images(full=True):
                try:
                    ib = pdf.extract_image(x[0])["image"]
                except Exception:   # noqa: BLE001
                    ib = b""
                s = sha(ib)
                occ.append({"image_sequence_id": f"IMG:{h}:{len(occ) + 1}", "image_sha256": s,
                            "ocr_state": "NOT_REQUIRED_DECORATIVE" if s in decorative else "NOT_RUN", "ocr_derivative_sha256": None})
    return occ


def git_head(repo: Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "index", "cas", "v7-records", "v7-pages", "out", "register-out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--relevance-decisions", help="P2-3 item-level relevance decisions (JSONL); applied as revision 2")
    ap.add_argument("--decorative-images", help="reviewed decorative-image register (P2/DECORATIVE_IMAGES.json)")
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the staged output")
    a = ap.parse_args(argv)
    decorative, deco_bytes = load_decorative(a.decorative_images)
    repo = Path(a.repo)
    sys.path[:0] = [str(repo / "app" / "contract"), str(repo / "app" / "kbuild"), str(repo)]
    import pymupdf
    from mimamsa_contract.c16 import adapters, canonical, receipts, rules
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_kbuild import page_format

    UNRES = adapters.UNRESOLVED
    reg_bytes = (repo / "config/restricted_material.json").read_bytes()
    register = register_from_bytes(reg_bytes)
    reg_sha = sha(reg_bytes)
    page_cfg_bytes = (repo / "app/kbuild/config/page_rederive.json").read_bytes()
    page_cfg = page_format.load_config(page_cfg_bytes)
    cfg = {"tool": TOOL, "hf": [HF_REPO, HF_REVISION], "page_rederive_config_sha256": sha(page_cfg_bytes),
           "marking_pattern": MARKING_ANY_PAGE.pattern,
           "image_rule": ("any embedded image holds the copy (G07 not run)" if not decorative else
                          "an embedded image holds the copy unless the reviewed decorative register names it (sha256 "
                          f"{sha(deco_bytes)[:16]}, {len(decorative)} images); G07 PASS only when every image is decorative"),
           "relevance_rule": "AFT relevant by definition; HC/SC NOT_RUN pending recorded decision",
           "relevance_review_rule": "P2-3 item-level review (RELEVANCE_REVIEW_CRITERIA.md) applied as admission revision 2"}
    config_sha = sha(canonical.canonical_bytes(cfg))

    # ---- inputs
    index = json.loads(Path(a.index).read_text(encoding="utf-8"))
    cas = Path(a.cas)
    v7_bytes = Path(a.v7_records).read_bytes()
    pages_bytes = Path(a.v7_pages).read_bytes()
    v7 = [json.loads(x) for x in v7_bytes.decode("utf-8").split("\n") if x.strip()]
    pages: dict[str, dict[int, str]] = {}
    with gzip.open(io.BytesIO(pages_bytes), "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                did, pg, text = json.loads(line)
                pages.setdefault(did, {})[int(pg)] = text
    population = set()
    for line in open(repo / "legal_knowledge/audit_work/V3-STREAM-A/P1/BINARY_REGISTER.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["p1_outcome"] == "MKR2_ADMISSION_CANDIDATE" and "C15_V7_CANDIDATE" in r["memberships"]:
            population.add(r["sha256"])
    orig_path = {}
    for p, e in index.items():
        m = re.search(r"/([0-9a-f]{64})/([^/]+)$", p)
        if m and p.startswith("legal_knowledge/preservation/") and m.group(2) != "text.txt" and not m.group(2).endswith(".meta.json"):
            orig_path[m.group(1)] = p
    recs = [r for r in v7 if r["original_sha256"] in population]
    if len(recs) != len(population) or len(population) != 2383:
        raise SystemExit(f"population mismatch: v7 {len(recs)} / P1 {len(population)}")
    reviews, rev_bytes = {}, b""
    if a.relevance_decisions:
        rev_bytes = Path(a.relevance_decisions).read_bytes()
        for line in rev_bytes.decode("utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if d["decision"] not in REVIEW_CODES or d["criterion"] not in REVIEW_CODES[d["decision"]]:
                    raise SystemExit(f"bad review decision: {d}")
                if (d["doc_id"], d["sha256"]) in reviews:
                    raise SystemExit(f"duplicate review: {d['doc_id']}")
                reviews[(d["doc_id"], d["sha256"])] = d
    commit = git_head(repo)
    gen_id = f"CG-20261206-streama-c14-{sha(v7_bytes + pages_bytes + reg_bytes + page_cfg_bytes + rev_bytes + deco_bytes)[:8]}"
    used_reviews = set()

    identities, admissions, artefacts, register_rows, texts = [], [], {}, [], {}
    reasons_count = collections.Counter()
    for r in sorted(recs, key=lambda x: x["original_sha256"]):
        h, v7_id = r["original_sha256"], r["doc_id"]
        doc_id = v7_id.lower()
        data = (cas / h[:2] / h).read_bytes()
        holds, notes = [], []
        host = urllib.parse.urlsplit(r.get("source_url") or "").netloc.lower()
        is_aft = v7_id.startswith("AFT-GUW-") and host == "aftrbghy.nic.in"
        review = None if is_aft else reviews.get((doc_id, h))
        if review:
            used_reviews.add((doc_id, h))
        # G01 / G02
        g01 = sha(data) == h and orig_path.get(h) is not None
        magic = data[:5]
        g02 = magic.startswith(b"%PDF-")
        # derivative from v7 page list (G06)
        plist = pages.get(v7_id) or {}
        deriv = pmap = None
        g06_ok = False
        try:
            if plist:
                deriv, pmap, _ = page_format.rederive(page_list=plist, config=page_cfg)
        except ValueError as exc:
            notes.append(f"page re-derivation refused: {exc}")
        want = r.get("page_text_sha256") or []
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            n = len(pdf)
            imgs, textless_with_drawings = [], []
            for i, pg in enumerate(pdf, 1):
                for x in pg.get_images(full=True):
                    try:
                        ib = pdf.extract_image(x[0])
                        ibytes, ext = ib["image"], ib.get("ext")
                    except Exception:   # noqa: BLE001 - an unreadable image is still an occurrence
                        ibytes, ext = b"", None
                    imgs.append({"page": i, "sha256": sha(ibytes), "ext": ext, "w": x[2], "h": x[3], "size": len(ibytes)})
                if pmap is not None and not (pmap.get(i) or "").strip() and pg.get_drawings():
                    textless_with_drawings.append(i)
        if pmap is not None and n == r["page_count"] and set(pmap) == set(range(1, n + 1)) and len(want) == n \
                and all(sha(pmap[k].encode("utf-8")) == want[k - 1] for k in range(1, n + 1)):
            g06_ok = True
        units_with_text = sum(1 for k in (pmap or {}) if pmap[k].strip())
        if g06_ok and units_with_text == 0:
            g06_ok = False
            notes.append("derivative has no text on any page")
        # G04 (only meaningful when every page's content is in the screened text: no images, no textless drawings)
        hits = sorted({m.group(1).strip() for k in (pmap or {}) for m in MARKING_ANY_PAGE.finditer(pmap[k])})
        content_imgs = [im for im in imgs if im["sha256"] not in decorative]
        deco_n = len(imgs) - len(content_imgs)
        g04 = g06_ok and not content_imgs and not textless_with_drawings and not hits
        # G03
        reg_hit = register.match(sha256=h, doc_id=doc_id, path=orig_path.get(h)) or register.match_text(r.get("source_url") or "")
        # carriers
        # eCourts open-data S3 buckets are a third-party mirror of court-issued copies, not a government host
        carrier = OFFICIAL_HOSTS.get(host) or ("GOVERNMENT_HOSTED_COPY" if host.endswith((".gov.in", ".nic.in")) else
                                               "THIRD_PARTY_ARCHIVAL_FACSIMILE" if host.startswith(("indian-high-court-judgments.",
                                                                                                    "indian-supreme-court-judgments."))
                                               else "UNKNOWN")
        # decision
        if reg_hit:
            reasons_count["EXCLUDED_RESTRICTED"] += 1
            register_rows.append({"sha256": h, "v7_doc_id": v7_id, "decision": "EXCLUDED_RESTRICTED_LOCAL_ONLY"})
            continue                                        # never exported
        if not g01:
            holds.append("HELD_INTEGRITY_UNVERIFIED")
        if not g06_ok:
            holds.append("HELD_EXTRACTION_INCOMPLETE")
        if content_imgs:
            holds.append("HELD_OCR_REQUIRED")
        if textless_with_drawings:
            holds.append("HELD_EXTRACTION_INCOMPLETE")
        if hits:
            holds.append("HELD_ACCESS_MARKING_REVIEW")
        if carrier == "UNKNOWN":
            holds.append("HELD_IDENTITY_UNRESOLVED")
        if not is_aft:
            holds.append("HELD_RELEVANCE_UNRESOLVED")
        order = ["HELD_INTEGRITY_UNVERIFIED", "HELD_ACCESS_MARKING_REVIEW", "HELD_IDENTITY_UNRESOLVED", "HELD_OCR_REQUIRED",
                 "HELD_EXTRACTION_INCOMPLETE", "HELD_RELEVANCE_UNRESOLVED"]
        decision = next((d for d in order if d in holds), "ADMITTED_AS_PRIMARY")
        eligible = decision == "ADMITTED_AS_PRIMARY"
        reasons_count[decision] += 1
        # eligibility after the P2-3 relevance review (revision 2); the identity describes the copy as finally admitted
        final_eligible = eligible or bool(review and review["decision"] == "RELEVANT"
                                          and not set(holds) - {"HELD_RELEVANCE_UNRESOLVED"})

        # ---- identity
        dsha = sha(deriv) if deriv is not None else None
        image_list = [{"image_sequence_id": f"IMG:{h}:{i}", "sequence": i, "image_sha256": im["sha256"],
                       "location": {"kind": "PDF_PAGE_XOBJECT", "container_part": None, "pdf_page": im["page"],
                                    "body_order": i, "occurrence_ref": None, "relationship_id": None},
                       "mime_type": {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg", "tiff": "image/tiff",
                                     "tif": "image/tiff", "bmp": "image/bmp", "gif": "image/gif"}.get((im["ext"] or "").lower(),
                                                                                                     "application/octet-stream"),
                       "pixel_width": im["w"] or None, "pixel_height": im["h"] or None, "size_bytes": im["size"],
                       "ocr_state": "NOT_RUN", "ocr_derivative_sha256": None,
                       **({"ocr_state": "NOT_REQUIRED_DECORATIVE", "decorative_basis": decorative[im["sha256"]]}
                          if im["sha256"] in decorative else {})} for i, im in enumerate(imgs, 1)]
        ders = []
        if deriv is not None:
            ders.append({"derivative_id": f"{doc_id}@{DERIV_PIPE[0]}/{DERIV_PIPE[1]}", "pipeline_name": DERIV_PIPE[0],
                         "pipeline_version": DERIV_PIPE[1], "derivative_text_sha256": dsha,
                         "pagination_basis": "SOURCE_PHYSICAL", "methods": ["NATIVE_TEXT_LAYER"], "ocr_config": None,
                         "text_reliability": "not_assessed", "quoting_permitted": False,
                         "coverage": {"units_total": len(pmap), "units_with_text": units_with_text,
                                      "images_total": len(image_list), "images_text_extracted": 0}})
        hf_path = orig_path.get(h)
        ident = {
            "contract": adapters.CONTRACT_ID, "record_kind": "document_identity", "doc_id": doc_id,
            "source_copy": {"sha256": h, "bytes": len(data), "mime_type": "application/pdf" if g02 else "application/octet-stream",
                            "detected_format": "PDF" if g02 else "UNKNOWN",
                            "page_count": n if g02 else UNRES("NOT_DETERMINED"),
                            "physical_pagination": "PHYSICAL_PAGES" if g02 else "UNKNOWN",
                            "vault_path": f"vault/sha256/{h[:2]}/{h}"},
            "representation": {"representation_kind": ("NATIVE_DIGITAL_PDF" if not image_list else "MIXED_PDF") if g02 else "UNRECOGNISED_FORMAT",
                               "origin_status": "CARRIER_ISSUED_COPY_CLAIMED" if carrier in ("ISSUING_AUTHORITY", "GOVERNMENT_HOSTED_COPY") and r.get("source_url")
                               else "ACQUIRED_COPY_ORIGIN_UNDETERMINED",
                               "content_scope": "UNDETERMINED", "completeness": "NOT_CHECKED"},
            "work_identity": {"work_kind": "JUDGMENT" if is_aft else "UNKNOWN",
                              "graph_node_ref": f"JUD:{doc_id}" if is_aft else UNRES("NOT_DETERMINED"),
                              "identity_basis": "METADATA_CANDIDATE", "identity_verification": "CANDIDATE",
                              "proceeding_numbers_as_printed": [],
                              **({"judgment_id": UNRES("NOT_DETERMINED")} if is_aft else {})},
            "embedded_images": image_list,
            "text_derivatives": ders,
            "provenance": {"acquisition": {"acquisition_channel": "CRAWLER", "source_url": r.get("source_url"), "retrieved_at": None,
                                           "source_system": "c14-collection", "source_record_id": v7_id,
                                           "original_filename": None,
                                           "hf": {"repo": HF_REPO, "revision": HF_REVISION, "path": hf_path} if hf_path else None},
                           "carrier_provenance": carrier, "observations": [], "processing_history": []},
            "restriction": ({"access_marking": None, "eligibility": "ELIGIBLE_ALL_USERS", "restriction_id": None,
                             "decided_by": "v3-streamA-route-b G03+G04", "basis": "not in the restricted-material register; no access marking on any page"}
                            if g04 else {"access_marking": hits[0] if hits else None, "eligibility": "NOT_ASSESSED", "restriction_id": None}),
            "integrity": {"source_integrity": "BYTE_VERIFIED" if g01 else "NOT_CHECKED",
                          "basis": f"re-downloaded at the pinned revision {HF_REVISION[:8]} (P1 pinned read) and re-hashed by this producer"
                          if g01 else "no pinned preservation path"},
            "research_eligibility": ({"state": "SEARCH_ONLY", "quoting_permitted": False, "source_page_citation_permitted": True,
                                      "whole_work_claims_permitted": False, "graph_evidence_permitted": False,
                                      "basis": ["COMPLETENESS_NOT_CHECKED"]} if final_eligible else
                                     {"state": "NOT_ASSESSED", "quoting_permitted": False, "source_page_citation_permitted": False,
                                      "whole_work_claims_permitted": False, "graph_evidence_permitted": False,
                                      "basis": ["ELIGIBILITY_NOT_ASSESSED"] + (["EMBEDDED_IMAGES_NOT_EXTRACTED"] if content_imgs else [])}),
            "corpus_generation_id": gen_id,
        }
        id_issues = rules.record_issues(ident, register=register)
        if id_issues:
            raise SystemExit(f"{doc_id}: identity invalid: {[str(i) for i in id_issues][:3]}")
        identities.append(ident)
        if deriv is not None:
            texts[h] = deriv

        # ---- gates
        res = {
            "G01_HASH_VERIFIED": "PASS" if g01 else "NOT_RUN",
            "G02_FORMAT_DETECTED": "PASS" if g02 else "FAIL",
            "G03_RESTRICTED_REGISTER": "PASS",
            "G04_ACCESS_MARKING_REVIEWED": "PASS" if g04 else "NOT_RUN",
            "G05_IDENTITY_RECORD_VALID": "PASS",
            "G06_TEXT_DERIVATIVE_VERIFIED": "PASS" if g06_ok else ("FAIL" if deriv is not None else "NOT_RUN"),
            "G07_EMBEDDED_IMAGES_ACCOUNTED": "NOT_APPLICABLE" if not image_list else ("PASS" if not content_imgs else "NOT_RUN"),
            "G08_RELEVANCE_ASSESSED": "PASS" if is_aft else "NOT_RUN",
            "G09_DUPLICATE_RESOLVED": "PASS",
            "G10_SCHEMA_VALID": "PASS",
        }
        units = [sha(pmap[k].encode("utf-8")) for k in sorted(pmap)] if pmap else []
        payload = {
            "G01_HASH_VERIFIED": {"source": {"hf_repo": HF_REPO, "hf_revision": HF_REVISION, "path": hf_path or "unknown"},
                                  "measured_sha256": sha(data), "measured_bytes": len(data)},
            "G02_FORMAT_DETECTED": {"magic_hex": magic.hex(), "detected_format": "PDF", "mime_type": "application/pdf"},
            "G03_RESTRICTED_REGISTER": {"fields_checked": ["doc_id", "paths", "record_strings", "sha256"], "matches": 0},
            "G04_ACCESS_MARKING_REVIEWED": {"pages_screened": n, "images_screened": deco_n, "markings_found": [],
                                            "method": ("standalone-line marking pattern on the text of every page; no embedded images and no textless drawn pages"
                                                       if not deco_n else "marking pattern on every page's text; the only images are register-reviewed court emblems; no textless drawn pages"),
                                            "ocr_config_sha256": None},
            "G07_EMBEDDED_IMAGES_ACCOUNTED": {"occurrences": [{"image_sequence_id": i["image_sequence_id"], "image_sha256": i["image_sha256"],
                                                               "ocr_state": i["ocr_state"], "ocr_derivative_sha256": None} for i in image_list]},
            "G05_IDENTITY_RECORD_VALID": {"identity_record_sha256": canonical.record_sha256(ident), "issues": 0},
            "G06_TEXT_DERIVATIVE_VERIFIED": {"units_total": len(units), "units_with_text": units_with_text, "unit_text_sha256": units},
            "G08_RELEVANCE_ASSESSED": {"decided_by_kind": "OWNER", "decided_by": "owner brief (CLAUDE.md)", "basis": AFT_BASIS},
            "G09_DUPLICATE_RESOLVED": {"compared_scope": "MKR-1 served originals, C13, route A, the local collection and C14 (P1 binary register, 8,476 binaries)",
                                       "method": "BYTE_HASH", "result": "UNIQUE"},
            "G10_SCHEMA_VALID": {"copy_records_sha256": receipts.copy_records_digest(ident, [], []), "issues": 0},
        }
        def make_gates(results, pl, with_receipts):
            out_g = []
            for g in GATES:
                entry = {"gate_id": g, "result": results[g], "evidence_ref": None}
                if results[g] in ("PASS", "FAIL") and g == "G08_RELEVANCE_ASSESSED" and review:
                    entry["evidence_ref"] = f"P2-3 item review {review['criterion']}"
                if results[g] == "PASS":
                    entry["evidence_ref"] = entry["evidence_ref"] or f"route B {g[:3]} receipt"
                    if with_receipts:
                        art = {"contract": C21, "record_kind": "gate_receipt_artefact", "gate_id": g, "receipt_kind": RECEIPT_KINDS[g],
                               "verification_class": "ASSERTED_BOUND" if RECEIPT_KINDS[g] in ASSERTED else "SITE_RECOMPUTABLE",
                               "subject": {"doc_id": doc_id, "source_copy_sha256": h}, "corpus_generation_id": gen_id,
                               "derivative_sha256": dsha if g == "G06_TEXT_DERIVATIVE_VERIFIED" else None,
                               "rule": {"id": "streama-route-b-" + g[:3].lower(), "version": "1.0"}, "config_sha256": config_sha,
                               "register_sha256": reg_sha if g == "G03_RESTRICTED_REGISTER" else None, "outcome": "PASS",
                               "revision": 1, "supersedes_receipt_sha256": None,
                               "producer": {**TOOL, "commit": commit[:8], "config_sha256": config_sha}, "payload": pl[g]}
                        rs = receipts.artefact_sha256(art)
                        artefacts[receipts.artefact_path(art)] = receipts.artefact_bytes(art)
                        entry["receipt"] = {"receipt_kind": art["receipt_kind"], "subject_sha256": h, "derivative_sha256": art["derivative_sha256"],
                                            "rule_id": art["rule"]["id"], "rule_version": "1.0", "config_sha256": config_sha,
                                            "register_sha256": art["register_sha256"], "outcome": "PASS", "receipt_sha256": rs}
                out_g.append(entry)
            return out_g

        def make_adm(rev, dec, elig, gts, by, why, supersedes=None):
            x = {"contract": adapters.CONTRACT_ID, "record_kind": "corpus_admission", "admission_id": "", "revision": rev,
                 "supersedes_admission_id": supersedes, "subject": {"doc_id": doc_id, "source_copy_sha256": h},
                 "corpus_generation_id": gen_id, "decision": dec, "source_disposition": None, "duplicate_of": None,
                 "restriction_id": None, "gates": gts, "application_eligible": elig,
                 "service_scope": "SEARCHABLE" if elig else "NONE", "publication_effect": "NONE", "legal_effect": "NONE",
                 "decided_by": by, "decided_at": None, "rule_set": {"id": "c16-admission", "version": "1.1"}, "reasons": why}
            x["admission_id"] = canonical.admission_id(x)
            return x

        # revision 1: the automated gate decision (unchanged by later reviews)
        rev1_elig = eligible
        adm1 = make_adm(1, decision, rev1_elig, make_gates(res, payload, rev1_elig),
                        {"kind": "AUTOMATED_RULE", "id": "v3-streamA-route-b"},
                        (["all mandatory gates passed with typed receipts (route B)"] if rev1_elig else sorted(set(holds))) + notes)
        admissions.append(adm1)
        final = decision
        # revision 2: the P2-3 item-level relevance review (RELEVANT / NOT_RELEVANT); BORDERLINE adds no revision
        if review and review["decision"] in ("RELEVANT", "NOT_RELEVANT"):
            res2 = dict(res, G08_RELEVANCE_ASSESSED="PASS" if review["decision"] == "RELEVANT" else "FAIL")
            pl2 = dict(payload, G08_RELEVANCE_ASSESSED={"decided_by_kind": "PRODUCER_OPERATOR", "decided_by": REVIEWER,
                                                        "basis": f"{review['criterion']} (P2-3 criteria): {review['rationale']} [p.{review['page']}]"[:500]})
            if review["decision"] == "NOT_RELEVANT":
                final, elig2 = "REJECTED_NON_RELEVANT", False
            else:
                final = next((d for d in order if d in holds and d != "HELD_RELEVANCE_UNRESOLVED"), "ADMITTED_AS_PRIMARY")
                elig2 = final == "ADMITTED_AS_PRIMARY"
            admissions.append(make_adm(2, final, elig2, make_gates(res2, pl2, elig2),
                                       {"kind": "PRODUCER_OPERATOR", "id": REVIEWER},
                                       [f"P2-3 item-level relevance review: {review['decision']} ({review['criterion']})"] +
                                       ([] if elig2 or final == "REJECTED_NON_RELEVANT" else sorted(set(holds) - {"HELD_RELEVANCE_UNRESOLVED"})),
                                       supersedes=adm1["admission_id"]))
        reasons_count["final:" + final] += 1
        register_rows.append({"sha256": h, "doc_id": doc_id, "v7_doc_id": v7_id, "decision": decision, "final_decision": final,
                              "relevance_review": ({k: review[k] for k in ("decision", "criterion")} if review else None),
                              "holds": sorted(set(holds)), "pages": n, "images": len(image_list), "marking_hits": hits,
                              "carrier": carrier, "derivative_sha256": dsha, "notes": notes})

    unused = set(reviews) - used_reviews
    if unused:
        raise SystemExit(f"{len(unused)} relevance decisions match no non-AFT copy, e.g. {sorted(unused)[:3]}")

    # ---- exchange
    pops = {"identities.jsonl": identities, "anchors.jsonl": [], "relationships.jsonl": [], "taxonomy.jsonl": [],
            "admissions.jsonl": admissions, "reviewed_records.jsonl": []}
    kinds = {"identities.jsonl": "document_identity", "anchors.jsonl": "evidence_anchor", "relationships.jsonl": "corpus_relationship",
             "taxonomy.jsonl": "taxonomy_node", "admissions.jsonl": "corpus_admission", "reviewed_records.jsonl": "reviewed_record"}
    files = {name: canonical.dumps_jsonl(rows) for name, rows in pops.items()}
    manifest = {"contract": C21, "record_kind": "corpus_generation_manifest", "corpus_generation_id": gen_id, "built_at": None,
                "files": sorted(({"path": k, "record_kind": kinds[k], "records": len(pops[k]), "sha256": sha(v)} for k, v in files.items()),
                                key=lambda f: f["path"]),
                "pinned_inputs": {"git": [{"commit": commit, "purpose": "contract, producer and P1 register"}] +
                                         ([{"commit": commit, "purpose": f"P2-3 relevance decisions ({len(reviews)} items, sha256 {sha(rev_bytes)[:16]})"}]
                                          if rev_bytes else []) +
                                         ([{"commit": commit, "purpose": f"P2 decorative-image register ({len(decorative)} images, sha256 {sha(deco_bytes)[:16]})"}]
                                          if deco_bytes else []),
                                  "hf": [{"repo": HF_REPO, "revision": HF_REVISION, "purpose": "C14 originals (P1 pinned read)"},
                                         {"repo": HF_REPO, "revision": "217020dbd969e14c2373697f4094fa00557962a6",
                                          "purpose": "Cycle 15 v7 package (records.jsonl, pages.jsonl.gz)"}],
                                  "restricted_register_sha256": reg_sha,
                                  "tools": [{**TOOL, "commit": commit[:8], "config_sha256": config_sha}]},
                "registries": {"instrument_codes": sorted(adapters.ABBREVIATIONS[k]["code"] for k in adapters.ABBREVIATIONS if adapters.ABBREVIATIONS[k]["code"]),
                               "external_judgments": []}}
    files["GENERATION.json"] = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    issues = rules.exchange_issues(files, mode="strict", register=register)
    # reference site recomputation for every eligible admission's site-recomputable receipts
    facts = {}
    for ident in identities:
        h = ident["source_copy"]["sha256"]
        f = receipts.recompute_site_facts(original=(cas / h[:2] / h).read_bytes(), derivative=texts.get(h), register_matches=0,
                                          identity_issues=len(rules.record_issues(ident, register=register)),
                                          exchange_issues=len(issues),
                                          occurrences=site_occurrences((cas / h[:2] / h).read_bytes(), decorative))
        for k, v in f.items():
            facts[(h, k)] = v
    r_issues, verification = receipts.resolve_receipts(
        admissions=admissions, identities=identities, anchors=[], relationships=[], artefacts=artefacts,
        exchange_contract=C21, manifest_register_sha256=reg_sha, site_register_sha256=reg_sha, site_facts=facts,
        inventory_paths=set(artefacts))
    elig = [x for x in admissions if x["application_eligible"]]
    report = {"record_kind": "v3_streamA_route_b_report", "corpus_generation_id": gen_id, "producer_commit": commit,
              "population": len(recs), "identities": len(identities), "admissions": len(admissions),
              "eligible": len(elig), "by_decision": dict(sorted(reasons_count.items())),
              "receipt_artefacts": len(artefacts), "exchange_issues": [str(i) for i in issues][:50],
              "receipt_issues": [str(i) for i in r_issues][:50],
              "receipt_verification": dict(collections.Counter(v for d in verification.values() for v in d.values())),
              "generation_manifest_sha256": sha(files["GENERATION.json"]), "config_sha256": config_sha,
              "inputs": {"v7_records_sha256": sha(v7_bytes), "v7_pages_sha256": sha(pages_bytes), "restricted_register_sha256": reg_sha,
                         "page_rederive_config_sha256": sha(page_cfg_bytes), "pinned_index_sha256": sha(Path(a.index).read_bytes()),
                         "relevance_decisions_sha256": sha(rev_bytes) if rev_bytes else None, "relevance_decisions": len(reviews),
                         "decorative_images_sha256": sha(deco_bytes) if deco_bytes else None, "decorative_images": len(decorative)},
              "strict_valid": not issues and not r_issues}
    out = Path(a.out)
    staged = {f"exchange/{k}": v for k, v in files.items()}
    staged.update({k: v for k, v in artefacts.items()})
    staged.update({f"derivatives/{h[:2]}/{h}.txt": d for h, d in texts.items()})
    reg_out = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in register_rows).encode("utf-8")
    if a.check:
        bad = [p for p, d in staged.items() if not (out / p).is_file() or (out / p).read_bytes() != d]
        bad += [] if Path(a.register_out).read_bytes() == reg_out else ["register"]
        print(json.dumps({"check": "OK" if not bad else "DIFFERS", "differs": bad[:20]}, indent=1))
        return 0 if not bad else 1
    for p, d in staged.items():
        (out / p).parent.mkdir(parents=True, exist_ok=True)
        (out / p).write_bytes(d)
    sums = "".join(f"{sha(d)}  {p}\n" for p, d in sorted(staged.items()))
    (out / "SHA256SUMS").write_text(sums, encoding="utf-8")
    Path(a.register_out).write_bytes(reg_out)
    rep_path = Path(a.register_out).with_name("ROUTE_B_REPORT.json")
    rep_path.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("corpus_generation_id", "population", "identities", "eligible", "by_decision",
                                             "receipt_artefacts", "receipt_verification", "strict_valid")}, indent=1))
    print("exchange issues:", report["exchange_issues"][:5], "receipt issues:", report["receipt_issues"][:5])
    return 0 if report["strict_valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
