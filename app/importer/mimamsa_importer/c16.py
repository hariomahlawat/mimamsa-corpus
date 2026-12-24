"""C16 signed-import stage (Tranche B, B01): contract 2.0 to 2.2 exchanges with contract 2.1 typed receipts, carried in a
signed v1 bundle under `corpus-v2/` (contract section 13).

The stage runs after the v1 steps 1-4 (signature, checksums, v1 rules, original/derivative/candidate byte checks) and
before anything is written to the site. It returns either bundle-level refusals (the whole bundle is refused and the
site is left untouched, consumer requirement I2) or per-copy verdicts that decide which v1 documents may be served.

Bundle level (refuse the whole bundle):
  - transport: every `corpus-v2/` and `registers/` file is listed in RELEASE.json as kind `other`;
  - strict exchange only (I2): `rules.exchange_issues(mode="strict")` with the site register and the bundle's
    AUTH-LEDGER version; a partial exchange (no GENERATION.json, missing population) is refused by construction;
  - contract: 2.0, 2.1 or 2.2 only; an unknown major or minor is refused (consumer section 4);
  - restricted material (site register or the exclusion state's restriction tombstones) in any C16 record;
  - label readings (D1, D2): every folder and file-name classification is recomputed with the pinned adapter
    (`adapters.classify_path`); its output is mandatory with identical semantics, anything else is refused with a
    specific code (`classification_issues`); explicit AR and AFT reading checks; taxonomy aliases;
  - malformed receipt artefacts anywhere under `registers/` (path, inventory, hash, parse, schema, payload
    semantics, canonical form, revision chain);
  - KNOWLEDGE_RELEASE.json (when present): release-manifest rules and component inventory against SHA256SUMS;
  - per-source admission accounting: the signed register `registers/source_accounting.json` is required once the
    site is C16-aware, and the importer's own counts must reconcile with it (I-5, SG-1).

Item level (the copy is kept out of service and counted, never guessed or repaired):
  - receipt resolution for every eligible effective admission (`receipts.resolve_receipts`, I-1, FG-RECEIPTS)
    with facts the site recomputes from the bundled bytes (hash, format, register scan, identity and copy-record
    validation, derivative units, DOCX and PDF image inventories); marking, relevance and duplicate receipts are recorded
    ASSERTED_BOUND, never site-verified;
  - byte checks (I4): size, format, PDF page count, DOCX images through the safe archive reader, derivative units
    and coverage, reconstructed-page mapping origin;
  - anchors (I8): `evidence.verify_anchor_bytes` against the verified derivative bytes;
  - I7: a C16 copy is served only when its effective admission is eligible, its receipts resolve, its byte checks
    pass, it has a verified v1 record for the same (doc_id, sha256), and it is not excluded;
  - I-5 legacy: a v1 document without a C16 sidecar is served only when independently established
    (`legacy.legacy_issues`) against the site's C16 decision index (every copy any generation ever governed), the
    candidate hashes declared in the accounting register, every hash in the exchange, and the exclusion state.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from mimamsa_contract.c16 import accounting, adapters, canonical, evidence, legacy, receipts
from mimamsa_contract.c16.rules import PRODUCT_KINDS, component_inventory_issues, exchange_issues, record_issues
from mimamsa_contract.issues import Issue

from . import pdf_images, safe_archive
from .streaming import BlobChanged, BlobIndex, VerifiedFile, read_verified, sha256_path

C16_PREFIX = "corpus-v2/"
REGISTERS_PREFIX = "registers/"
ACCOUNTING_PATH = accounting.FILE                                   # registers/source_accounting.json (declared, signed)
SITE_ACCOUNTING_PATH = "registers/source_accounting.site.json"     # the site's recomputation (never shipped)
CANDIDATE_SET_PREFIX = accounting.CANDIDATE_SET_PREFIX              # v7 candidate hash sets (2.1, CS1-CS5)
INTEGRITY_REGISTER_PATH = "registers/integrity.jsonl"                # B02's INTEGRITY_REGISTER file (2.0 namespace registers/)
KNOWLEDGE_MANIFEST = "KNOWLEDGE_RELEASE.json"
DECISION_INDEX = "C16_DECISION_INDEX.json"
SUPPORTED_CONTRACTS = ("mimamsa-corpus-contract/2.0", "mimamsa-corpus-contract/2.1", "mimamsa-corpus-contract/2.2")
C21 = "mimamsa-corpus-contract/2.1"
LABEL_BASES = ("FOLDER_PATH", "FILENAME_PATTERN")
MIME_FORMAT = {"application/pdf": "PDF", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
               "image/png": "PNG", "image/jpeg": "JPEG"}
RECOMPUTABLE_FORMATS = ("PDF", "DOCX", "PNG", "JPEG")


class C16SiteError(RuntimeError):
    """The site's C16 state (decision index) is missing or unreadable where it must exist: fail closed."""


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _digest(v) -> str:
    """sha256 of materialised content: bytes, or a streamed VerifiedFile (its verified hash)."""
    return v.sha256 if isinstance(v, VerifiedFile) else _sha(v)


def _e(code: str, msg: str, where: str = "") -> Issue:
    return Issue(code, msg, where)


@dataclass
class C16Result:
    active: bool = False
    refusals: list = field(default_factory=list)
    contract: str | None = None
    corpus_generation_id: str | None = None
    exchange_files: dict = field(default_factory=dict)      # name -> bytes (verbatim, verified)
    copies: list = field(default_factory=list)              # per identity verdicts
    anchors: list = field(default_factory=list)             # per anchor byte verdicts
    legacy: list = field(default_factory=list)              # v1 documents without a sidecar
    allowed_docs: set = field(default_factory=set)          # v1 doc ids that may be served
    search_docs: set = field(default_factory=set)           # allowed docs whose text may be indexed
    denied: list = field(default_factory=list)              # (doc_id, sha256) governed or checked and not served
    restricted_shas: set = field(default_factory=set)       # never written anywhere (vault, page counts, reports)
    locally_excluded: set = field(default_factory=set)      # (doc_id, sha256) withdrawn/tombstoned by the SITE: materialised, not servable
    accounting: list = field(default_factory=list)          # the site's recomputed sources (RECOMPUTED_BY_SITE)
    declared_accounting: bytes | None = None                # the signed declaration, verbatim
    site_accounting: bytes | None = None                    # register_bytes of the site's recomputation
    knowledge_manifest: bytes | None = None                 # KNOWLEDGE_RELEASE.json (validated, in SHA256SUMS)
    accelerator_files: dict = field(default_factory=dict)  # ACCELERATOR component files: path -> VerifiedFile (streamed)
    product_files: dict = field(default_factory=dict)      # 2.2 register and profile files: path -> VerifiedFile
    resolved_receipts: list = field(default_factory=list)
    receipt_files: dict = field(default_factory=dict)       # path -> bytes of artefacts resolved for served copies
    index_entries: list = field(default_factory=list)
    codes: Counter = field(default_factory=Counter)

    def report(self) -> dict:
        """Import report section (numbers, ids and hashes only; no paths, no text)."""
        return {"active": self.active, "contract": self.contract, "corpus_generation_id": self.corpus_generation_id,
                "refusal_codes": sorted({i.code for i in self.refusals}), "codes": dict(sorted(self.codes.items())),
                "copies": self.copies, "legacy": self.legacy, "accounting": self.accounting,
                "accounting_digests": {"declared_sha256": _sha(self.declared_accounting) if self.declared_accounting else None,
                                       "site_sha256": _sha(self.site_accounting) if self.site_accounting else None}}


# ----------------------------------------------------------------------------------------------- site decision index

def load_decision_index(site: Path) -> list[dict]:
    """Every C16 governance fact the site has ever accepted (append-only, rewritten atomically). Missing file means
    no fact from the index itself; an unreadable file fails closed."""
    p = Path(site) / DECISION_INDEX
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        entries = data["entries"]
        if data.get("format") != 1 or not isinstance(entries, list):
            raise ValueError("format")
        for e in entries:
            if not (isinstance(e, dict) and isinstance(e.get("doc_id"), str) and isinstance(e.get("sha256"), str)):
                raise ValueError("entry")
        return entries
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise C16SiteError("C16 decision index unreadable: integrity failure; import refused") from exc


def _generation_governance(site: Path) -> list[dict]:
    """Copies governed by C16 in any generation present on the site (belt and braces beside the index)."""
    out = []
    gens = Path(site) / "generations"
    if not gens.exists():
        return out
    for g in sorted(gens.iterdir()):
        f = g / "generation.json"
        if g.name.startswith(".") or not f.is_file():
            continue
        try:
            c16 = json.loads(f.read_text(encoding="utf-8")).get("c16") or {}
        except ValueError as exc:
            raise C16SiteError("a generation record is unreadable: integrity failure; import refused") from exc
        for c in c16.get("governed", []):
            out.append({"doc_id": c[0], "sha256": c[1]})
    return out


def merged_index(site: Path, new_entries: list[dict]) -> bytes:
    old = load_decision_index(site)
    seen, out = set(), []
    for e in old + new_entries:
        key = canonical.canonical_bytes(e)
        if key not in seen:
            seen.add(key)
            out.append(e)
    out.sort(key=lambda e: (e["doc_id"], e["sha256"], e.get("release_id") or "", e.get("admission_id") or ""))
    return json.dumps({"format": 1, "entries": out}, indent=1, sort_keys=True).encode()


# ----------------------------------------------------------------------------------------------- label readings (D1, D2)

# The classification rules the pinned adapter implements (contract section 8.3; `adapters._classification` stamps
# rule version 1.1). Producer requirement R8: a new reading is a new rule version, confirmed by the owner before
# use. Contract 2.0/2.1 records no owner-confirmed rule version beyond these, so a label-based relationship under any
# other rule id or version is refused (C16_CLASSIFICATION_UNAUTHORISED_RULE). A future one is an additive 2.1 item.
PINNED_CLASSIFICATION_RULES = frozenset({("C16-FOLDER-SUBJECT", "1.1"), ("C16-FOLDER-PROVLIST", "1.1"),
                                         ("C16-FN-PROVLIST", "1.1")})


def _counterpart(extra: dict, missing: list[dict]) -> dict | None:
    """The mandatory classification an extra one most plausibly stands in for: same category, basis, path and path
    component, and the same target or the same matched text. Pairing only chooses the error code."""
    ecp = extra.get("classification_provenance") or {}
    for w in missing:
        wcp = w["classification_provenance"]
        if (w["category"], w["evidentiary_basis"], wcp["relative_path"], wcp["path_component"]) != (
                extra.get("category"), extra.get("evidentiary_basis"), ecp.get("relative_path"), ecp.get("path_component")):
            continue
        if (canonical.canonical_bytes(w["target"]) == canonical.canonical_bytes(extra.get("target"))
                or wcp["matched_text"] == ecp.get("matched_text")):
            return w
    return None


def classification_issues(identities: list[dict], relationships: list[dict], taxonomy: list[dict]) -> list[Issue]:
    """Recompute every owner folder and file-name classification with the pinned adapter rules and refuse any
    difference; then check the owner decisions explicitly (defence in depth):
    D1 AR = Army Rules, 1954, only in the local classified collection, only as a CANDIDATE association;
    D2 AFT = the Armed Forces Tribunal (no provision); only an explicit 'AFT Act' reference reads AFT-2007.

    Per observation (doc, copy, subject node, collection, path, inventory id), the pinned adapter's output is
    MANDATORY and must be present in canonical bytes: category, target, basis, rule id and version, the whole
    classification provenance (path component, matched text, abbreviation reading), verification, flags,
    uncertainty, producer. Contract 2.0/2.1 defines no way to admit further label-based classifications or other
    content (R8 needs an owner-confirmed rule version, and none is recorded), so every relationship beyond the
    mandatory set is refused. Codes, by cause:
      C16_CLASSIFICATION_PROVENANCE          provenance is not an observation of the subject identity
      C16_CLASSIFICATION_MISSING             a mandatory classification is absent
      C16_CLASSIFICATION_ALTERED             a mandatory classification is present with changed content
      C16_CLASSIFICATION_UNAUTHORISED_RULE   rule id or version outside PINNED_CLASSIFICATION_RULES
      C16_CLASSIFICATION_FABRICATED          a pinned-rule classification the rules do not produce for this path
    Every affected observation also carries the umbrella code C16_CLASSIFICATION_MISMATCH."""
    out: list[Issue] = []
    groups: dict[tuple, list[dict]] = {}
    observed: set[tuple] = set()
    for d in identities:
        # graph_node_ref may be an unresolved object, which is unhashable: key on its canonical bytes
        node = canonical.canonical_bytes(d["work_identity"].get("graph_node_ref"))
        for o in d["provenance"].get("observations") or []:
            key = (d["doc_id"], d["source_copy"]["sha256"], node, o.get("collection"), o.get("relative_path"), o.get("inventory_id"))
            observed.add(key)
            if str(o.get("collection", "")).startswith("local:"):
                groups.setdefault(key, [])
    for r in relationships:
        if r["evidentiary_basis"] not in LABEL_BASES:
            continue
        cp = r.get("classification_provenance")
        s = r["subject"]
        if not cp:
            out.append(_e("C16_CLASSIFICATION_MISMATCH", "label-based relationship without classification provenance", s["doc_id"]))
            continue
        groups.setdefault((s["doc_id"], s["source_copy_sha256"], canonical.canonical_bytes(s.get("graph_node_ref")), cp.get("collection"),
                           cp.get("relative_path"), cp.get("inventory_id")), []).append(r)
    for key, rs in sorted(groups.items(), key=lambda kv: [str(x) for x in kv[0]]):
        doc, sha, node_bytes, coll, path, inv = key
        codes: dict[str, str] = {}
        if key not in observed:
            codes["C16_CLASSIFICATION_PROVENANCE"] = ("classification provenance (collection, path, inventory id or subject node) "
                                                      "is not an observation of the subject identity")
        want = (adapters.classify_path(path, doc_id=doc, sha=sha, subject_node=json.loads(node_bytes), collection=coll, inventory_id=inv)
                if isinstance(path, str) and isinstance(coll, str) else [])
        missing, pending = list(want), []
        for r in rs:
            sem = canonical.canonical_bytes(r)
            hit = next((w for w in missing if canonical.canonical_bytes(w) == sem), None)
            if hit is None:
                pending.append(r)
            else:
                missing.remove(hit)
        for r in pending:
            src = r.get("source") or {}
            if (src.get("rule_id"), src.get("rule_version")) not in PINNED_CLASSIFICATION_RULES:
                codes.setdefault("C16_CLASSIFICATION_UNAUTHORISED_RULE", "classification rule id or version is not a pinned adapter rule")
                continue
            w = _counterpart(r, missing)
            if w is None:
                codes.setdefault("C16_CLASSIFICATION_FABRICATED", "classification not produced by the pinned adapter rules for this path")
            else:
                missing.remove(w)
                codes.setdefault("C16_CLASSIFICATION_ALTERED", "a mandatory classification is present with altered content")
        if missing:
            codes["C16_CLASSIFICATION_MISSING"] = "a classification the pinned adapter rules produce for this path is missing"
        if codes:
            out.append(_e("C16_CLASSIFICATION_MISMATCH", "folder or file-name classifications differ from the pinned adapter rules", doc))
            out += [_e(code, msg, doc) for code, msg in codes.items()]
    ar = adapters.ABBREVIATIONS["AR"]
    for r in relationships:
        if r["evidentiary_basis"] not in LABEL_BASES or not r.get("classification_provenance"):
            continue
        cp, tgt = r["classification_provenance"], r["target"]
        node = tgt.get("node_id") or ""
        exp = cp.get("abbreviation_expansion") or {}
        abbr = exp.get("abbreviation")
        doc = r["subject"]["doc_id"]
        if abbr == "AR" or node.startswith("PROV:AR-"):
            if (abbr != "AR" or exp.get("expansion") != ar["expansion"] or (node and not node.startswith("PROV:AR-1954:r."))
                    or r["verification"] != "CANDIDATE" or r.get("is_finding") or not str(cp.get("collection", "")).startswith("local:")):
                out.append(_e("C16_READING_AR", "AR must read as Army Rules, 1954, in the local collection, as a candidate only", doc))
        if abbr == "AFT":
            out.append(_e("C16_READING_AFT", "bare AFT is the Armed Forces Tribunal (the forum): it has no provision reading", doc))
        if node.startswith(("PROV:AFT-2007", "CHAP:AFT-2007")) or abbr == "AFT ACT":
            m = cp.get("matched_text") or ""
            explicit = bool(adapters._AFT_ACT.match(m) or adapters._AFT_ACT_OF.match(m)) or abbr == "AFT ACT"
            if not explicit or abbr != "AFT ACT":
                out.append(_e("C16_READING_AFT", "only an explicit 'AFT Act' reference may point to the Armed Forces Tribunal Act, 2007", doc))
    for t in taxonomy:
        aliases = {a.strip().casefold() for a in t.get("aliases") or []}
        node, code = t["node_id"], t.get("instrument_code")
        if "aft" in aliases and (code == "AFT-2007" or ":AFT-2007" in node):
            out.append(_e("C16_READING_AFT", "taxonomy gives bare 'AFT' as an alias of the AFT Act, 2007", node))
        if "ar" in aliases and code != "AR-1954":
            out.append(_e("C16_READING_AR", "taxonomy gives 'AR' as an alias of something other than Army Rules, 1954", node))
    return out


# ----------------------------------------------------------------------------------------------- byte checks and facts

def _detect(data: bytes) -> str:
    return receipts.recompute_site_facts(original=data)["FORMAT_DETECTION"]["detected_format"]


def _pdf_pages(data: bytes) -> int | None:
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        try:
            return len(pdf)
        finally:
            pdf.close()
    except Exception:  # unopenable PDF
        return None


def _container_images(ident: dict, original: bytes) -> dict[str, bytes]:
    parts = {i["location"].get("container_part") for i in ident["embedded_images"]
             if i.get("location", {}).get("kind") == "DOCX_PART" and i["location"].get("container_part")}
    return safe_archive.read_members(original, parts)


def byte_issues(ident: dict, original: bytes | None, derivatives: dict[str, bytes], *, eligible: bool = True) -> list[str]:
    """Item-level byte checks the importer can do itself (I4). Empty list = nothing contradicted by the bytes.
    IR-2 (D-3 follow-up, 2026-12-08): a build ships derivative texts only for copies with an eligible admission, so the
    image-OCR derivative presence check applies only when `eligible`; an ineligible copy is never served either way,
    and an eligible copy with a missing derivative is still refused."""
    codes: list[str] = []
    sc = ident["source_copy"]
    imgs = ident["embedded_images"] if isinstance(ident["embedded_images"], list) else None
    if original is not None:
        if len(original) != sc["bytes"]:
            codes.append("C16_BYTES_SIZE")
        fmt = _detect(original)
        if (fmt in RECOMPUTABLE_FORMATS or sc["detected_format"] in RECOMPUTABLE_FORMATS) and fmt != sc["detected_format"]:
            codes.append("C16_FORMAT_MISMATCH")
        if fmt == "PDF" and sc.get("page_count") is not None and _pdf_pages(original) != sc["page_count"]:
            codes.append("C16_PAGE_COUNT_MISMATCH")
        if imgs and fmt == "DOCX":
            try:
                members = _container_images(ident, original)
                for i in imgs:
                    loc = i.get("location") or {}
                    if loc.get("kind") == "DOCX_PART":
                        body = members.get(loc.get("container_part"))
                        if body is None or _sha(body) != i["image_sha256"]:
                            codes.append("C16_IMAGE_NOT_IN_CONTAINER")
                            break
            except safe_archive.UnsafeArchive:
                codes.append("C16_UNSAFE_CONTAINER")
    for i in (imgs or []) if eligible else []:
        if i["ocr_state"] == "DONE" and i.get("ocr_derivative_sha256") not in derivatives:
            codes.append("C16_IMAGE_OCR_DERIVATIVE_MISSING")
            break
    for d in ident["text_derivatives"]:
        b = derivatives.get(d["derivative_text_sha256"])
        if b is None:
            continue
        try:
            pages = evidence.split_pages(b.decode("utf-8"))
        except UnicodeDecodeError:
            pages = None
        if pages is None:
            codes.append("C16_DERIVATIVE_MARKERS_MALFORMED")
        elif len(pages) != d["coverage"]["units_total"] or sum(1 for t in pages.values() if t.strip()) < d["coverage"]["units_with_text"]:
            codes.append("C16_DERIVATIVE_COVERAGE")
    return sorted(set(codes))


def image_issues(ident: dict, original: bytes | None) -> list[str]:
    """V3A-01/06/14: the site's own image account of a PDF copy, from its bytes, whatever the producer declared.
      C16_IMAGE_EMPTY_LIST_CONTRADICTED  the identity declares no images, but the PDF lists or paints at least one
                                         (resource membership, or a rendered XObject or inline image on any surface);
      C16_IMAGE_EMPTY_LIST_UNVERIFIED    the identity declares no images and the site cannot complete the account;
      C16_IMAGE_CLASS_<reason>           one per reason class `pdf_images.analyse` reports (REASON_CODES), for an
                                         empty or a non-empty declared list.
    An empty declared list is a claim like any other: G07 is NOT_APPLICABLE for it, so no receipt is ever checked,
    and before this check the empty list was trusted as given. Not for DOCX or other formats (unchanged); no image
    bytes are hashed here (`site_facts` does that for the G07 receipt), so the extraction runtime does not matter."""
    imgs = ident.get("embedded_images")
    if original is None or not isinstance(imgs, list) or _detect(original) != "PDF":
        return []
    a = pdf_images.analyse(original, hashes=False)
    codes = {f"C16_IMAGE_CLASS_{r}" for r in a["reasons"]}
    if imgs == []:
        if a["membership"] or a["census"]:
            codes.add("C16_IMAGE_EMPTY_LIST_CONTRADICTED")
        elif a["reasons"]:
            codes.add("C16_IMAGE_EMPTY_LIST_UNVERIFIED")
    return sorted(codes)


def _pdf_occurrences(ident: dict, original: bytes, derivatives) -> list[dict] | None:
    """IMAGE_ACCOUNTING occurrences of a PDF, recomputed from its bytes (WP-1, `pdf_images`): the sequence and each
    image's hash come from the PDF alone (occurrence k is IMG:<sha256 of these bytes>:k), never from the identity.
    Only the OCR state is the producer's (the site holds neither the decorative register nor the OCR run); it is
    bound by the identity's own sequence id, and DONE keeps its derivative hash only when those bytes are bundled,
    as for DOCX. None (no fact: the receipt is UNVERIFIABLE) when the PDF or any image cannot be reproduced."""
    hashes = pdf_images.image_hashes(original)
    if hashes is None:
        return None
    copy_sha = _sha(original)
    claimed: dict[str, list[dict]] = {}
    for i in ident["embedded_images"]:
        claimed.setdefault(i.get("image_sequence_id"), []).append(i)
    occ = []
    for k, h in enumerate(hashes, 1):
        sid = f"IMG:{copy_sha}:{k}"
        c = claimed.get(sid) or []
        c = c[0] if len(c) == 1 else {}          # an unclaimed or twice-claimed position has no OCR state
        st, od = c.get("ocr_state"), c.get("ocr_derivative_sha256")
        occ.append({"image_sequence_id": sid, "image_sha256": h, "ocr_state": st,
                    "ocr_derivative_sha256": (od if od in derivatives else None) if st == "DONE" else od})
    return occ


def site_facts(ident: dict, *, original: bytes | None, derivative: bytes | None, derivatives: dict[str, bytes], register,
               exclusion_register, ledger: int, anchors: list[dict], relationships: list[dict], admissions: list[dict],
               exchange_issue_count: int, image_runtime: str = "UNRECORDED") -> dict:
    """The site's own recomputation for one copy, keyed (sha256, receipt_kind) as `receipts.resolve_receipts` takes it.
    Nothing is recomputed without the copy's own bytes (fail closed: the receipt is then UNVERIFIABLE).
    `image_runtime` is `pdf_images.extraction_runtime_state` of the generation (R2): UNVERIFIED gives no PDF image
    fact, so a PDF's IMAGE_ACCOUNTING receipt is UNVERIFIABLE; an empty inventory and DOCX are unaffected."""
    if original is None:
        return {}
    sha, doc = ident["source_copy"]["sha256"], ident["doc_id"]
    matches = 0
    for reg in (register, exclusion_register):
        if reg is None:
            continue
        matches += 1 if reg.match(sha256=sha, doc_id=doc) else 0
        matches += sum(1 for o in ident["provenance"].get("observations") or [] if reg.match(path=o.get("relative_path")))
        matches += sum(1 for rec in [ident, *anchors, *relationships, *admissions] if reg.deep_match(rec))
    occ = None
    imgs = ident["embedded_images"]
    fmt = _detect(original) if isinstance(imgs, list) else None
    if imgs == [] and fmt != "PDF":
        occ = []
    elif isinstance(imgs, list) and fmt == "DOCX":
        try:
            members = _container_images(ident, original)
            occ = []
            for i in imgs:
                part = (i.get("location") or {}).get("container_part")
                body = members.get(part) if (i.get("location") or {}).get("kind") == "DOCX_PART" else None
                od = i.get("ocr_derivative_sha256")
                occ.append({"image_sequence_id": i["image_sequence_id"], "image_sha256": _sha(body) if body is not None else None,
                            "ocr_state": i["ocr_state"],
                            "ocr_derivative_sha256": (od if od in derivatives else None) if i["ocr_state"] == "DONE" else od})
        except safe_archive.UnsafeArchive:
            occ = None
    elif isinstance(imgs, list) and fmt == "PDF":
        # V3A-01: a PDF's fact always comes from its bytes, an empty declared list included (an empty account needs no
        # image bytes, so the extraction runtime does not limit it; a non-empty one does, R2)
        occ = None if image_runtime == "UNVERIFIED" and imgs else _pdf_occurrences(ident, original, derivatives)
    facts = receipts.recompute_site_facts(
        original=original, derivative=derivative, register_matches=matches,
        identity_issues=len(record_issues(ident, auth_ledger_version=ledger, register=register)),
        exchange_issues=exchange_issue_count, occurrences=occ)
    return {(sha, k): v for k, v in facts.items()}


# ----------------------------------------------------------------------------------------------- accounting

def _v1_source(doc: dict) -> str:
    prov = doc.get("provenance") or {}
    hf = prov.get("hf") or {}
    if hf.get("repo") and hf.get("revision"):
        return f"v1:hf:{hf['repo']}@{hf['revision']}"
    return f"v1:{prov.get('acquisition_channel') or 'UNKNOWN'}"


def _v1_provenance(doc: dict) -> dict:
    hf = (doc.get("provenance") or {}).get("hf") or {}
    pinned = bool(hf.get("repo") and hf.get("revision"))
    return {"generation_manifest_sha256": None, "hf_repo": hf.get("repo") if pinned else None,
            "hf_revision": hf.get("revision") if pinned else None, "candidate_set_sha256": None}


def _as_accounting(issues: list[Issue]) -> list[Issue]:
    """Schema problems in an accounting register are accounting refusals (one code for the register)."""
    return [i if i.code == "C16_SOURCE_ACCOUNTING" else _e("C16_SOURCE_ACCOUNTING", f"{i.code}: {i.message}", i.where or ACCOUNTING_PATH)
            for i in issues]


def declared_accounting_issues(decl, release_id: str | None) -> list[Issue]:
    """The signed declaration: schema and R1-R7 (`mimamsa_contract.c16.accounting.accounting_issues`), scope
    DECLARED_BY_BUILD, this release."""
    if not isinstance(decl, dict):
        return [_e("C16_SOURCE_ACCOUNTING", "accounting register is not a JSON object", ACCOUNTING_PATH)]
    out = _as_accounting(accounting.accounting_issues(decl))
    if out:
        return out
    if decl["scope"] != "DECLARED_BY_BUILD":
        out.append(_e("C16_SOURCE_ACCOUNTING", "the shipped accounting register must be the build's declaration", ACCOUNTING_PATH))
    if decl["release_id"] != release_id:
        out.append(_e("C16_SOURCE_ACCOUNTING", "accounting register belongs to another release", ACCOUNTING_PATH))
    return out


# v7 candidate sets: the 2.1 reference (PR #82, 9af665e7; CS1-CS5), no private copy
candidate_set_path = accounting.candidate_set_path
candidate_set_bytes = accounting.candidate_set_bytes


def _source_row(src: str, path: str, provenance: dict | None) -> dict:
    return {"source": src, "path": path, "provenance": provenance, "input": 0, "identities": 0, "effective_admissions": 0,
            "by_decision": {}, "held": 0, "rejected": 0, "quarantined": 0, "eligible": 0, "served": 0, "not_served_reasons": {}}


def _count_reason(row: dict, reason: str) -> None:
    row["not_served_reasons"][reason] = row["not_served_reasons"].get(reason, 0) + 1


def _c16_not_served_reason(c: dict) -> str:
    by_outcome = {"HELD": "HELD", "REJECTED": "REJECTED", "NOT_ELIGIBLE": "NOT_ELIGIBLE", "MISSING": "NO_EFFECTIVE_ADMISSION",
                  "QUARANTINED": "SITE_QUARANTINED"}
    if c["outcome"] in by_outcome:
        return by_outcome[c["outcome"]]
    if "C16_EXCLUDED" in c["codes"]:
        return "SITE_EXCLUDED"
    return "C16_ONLY_NOT_SERVABLE" if not c["has_v1_record"] else "NOT_SERVED"


# ----------------------------------------------------------------------------------------------- the stage

# PD-EXP-01 (owner, 18 Dec 2026): markers written by the build (mimamsa_kbuild.text_corrections) on an EXPERIMENT
# correction of a C16-governed copy; honoured only for a -exp- release imported in development mode.
EXPERIMENT_MARK = "-exp-"
C16_EXPERIMENT_TOOL = "c16_experiment"
C16_EXPERIMENT_G06_TOOL = "c16_experiment_g06"
C16_EXPERIMENT_VALUE = "EXPERIMENT_UNVERIFIED"


def experiment_release(release_id, mode: str) -> bool:
    """An isolated development measurement release: development import and a release_id marked -exp-."""
    return mode != "production" and isinstance(release_id, str) and EXPERIMENT_MARK in release_id


def experiment_g06(t: dict) -> str | None:
    """The G06 derivative an EXPERIMENT_UNVERIFIED corrected derived_text record replaces (None otherwise)."""
    tools = (t.get("pipeline") or {}).get("tools") or {}
    g = tools.get(C16_EXPERIMENT_G06_TOOL)
    return g if (tools.get(C16_EXPERIMENT_TOOL) == C16_EXPERIMENT_VALUE and isinstance(g, str) and len(g) == 64
                 and all(c in "0123456789abcdef" for c in g)) else None


def _served_text_unbound(adm: dict, served: set | None) -> bool:
    """IR-1 (owner decision D-3 B, 2026-12-08): G06 must bind the derivative actually served. True when the v1 layer
    serves a text for this copy whose sha256 is not the effective G06 receipt's derivative_sha256 (or G06 names none).
    A copy that serves no text has nothing to bind."""
    if not served:
        return False
    g6 = next((g for g in adm.get("gates") or [] if g.get("gate_id") == "G06_TEXT_DERIVATIVE_VERIFIED"), None)
    der = ((g6 or {}).get("receipt") or {}).get("derivative_sha256")
    return der is None or set(served) != {der}


def _effective(admissions: list[dict]) -> dict[tuple, dict]:
    superseded = {a.get("supersedes_admission_id") for a in admissions}
    return {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): a for a in admissions if a["admission_id"] not in superseded}


def _outcome(adm: dict | None) -> str:
    if adm is None:
        return "MISSING"
    if adm["decision"].startswith("HELD"):
        return "HELD"
    if adm["decision"].startswith("REJECTED"):
        return "REJECTED"
    return "ELIGIBLE_CLAIMED" if adm["application_eligible"] else "NOT_ELIGIBLE"


def _excluded(exclusions, doc_id, sha) -> bool:
    if exclusions is None:
        return False
    return bool(exclusions.register.is_restricted(sha256=sha, doc_id=doc_id)
                or doc_id in exclusions.withdrawn_doc_ids or sha in exclusions.withdrawn_shas
                or doc_id in exclusions.tombstone_doc_ids or sha in exclusions.tombstone_shas
                or doc_id in exclusions.restricted_tombstone_doc_ids or sha in exclusions.restricted_tombstone_shas)


def _restricted_exclusion(exclusions, doc_id, sha) -> bool:
    """The RESTRICTED part of the site's exclusion state (the store's register and restricted tombstones): restricted
    material stays an import-time refusal (never materialised, never in the vault)."""
    if exclusions is None:
        return False
    return bool(exclusions.register.is_restricted(sha256=sha, doc_id=doc_id)
                or doc_id in exclusions.restricted_tombstone_doc_ids or sha in exclusions.restricted_tombstone_shas)


def _locally_withdrawn(exclusions, doc_id, sha) -> bool:
    """S3-C (coordinator decision on S3C-B01-B03-REIMPORT-AFTER-EXCLUSION): site-local withdrawals and tombstones are a
    SITE-RUNTIME layer, not an import decision. The release is materialised exactly as shipped; such copies are only
    MARKED (generation `locally_excluded`) and enforced at serving time (response boundary / Eligibility; the default-mode
    loader still leaves them out, fail-closed)."""
    if exclusions is None:
        return False
    return bool(doc_id in exclusions.withdrawn_doc_ids or sha in exclusions.withdrawn_shas
                or doc_id in exclusions.tombstone_doc_ids or sha in exclusions.tombstone_shas)


def _restricted(exclusions, register, doc_id, sha) -> bool:
    if register is not None and register.is_restricted(sha256=sha, doc_id=doc_id):
        return True
    if exclusions is None:
        return False
    return bool(exclusions.register.is_restricted(sha256=sha, doc_id=doc_id)
                or doc_id in exclusions.restricted_tombstone_doc_ids or sha in exclusions.restricted_tombstone_shas)


def run(*, bundle: Path, manifest: dict, sums: dict[str, str], site: Path, docs: list[dict], verified_docs: dict[str, dict],
        originals: dict[str, bytes], copy_pages: dict[str, int], register, exclusions=None, site_facts_override=None,
        signed=None, served_texts: dict | None = None) -> C16Result:
    """The C16 stage. `site_facts_override` replaces the importer's own recomputation and exists ONLY for the
    contract fixtures, which carry no original bytes; the import path never passes it.

    `signed` (C16-IR97-02): the validated snapshot's path -> sha256 (for a DELTA, the verified rebuilt state's). The
    import path always passes it: every C16/register file and KNOWLEDGE_RELEASE.json is then read once and checked
    against it at the moment of use (`BlobChanged` otherwise). Only the unsigned stage harness of the tests and the
    frozen S3-A parity reference call without it."""
    res = C16Result()
    bundle = Path(bundle)

    def read(rel: str) -> bytes:
        data = (bundle / rel).read_bytes()
        if signed is not None and (rel not in signed or hashlib.sha256(data).hexdigest() != signed[rel]):
            raise BlobChanged(f"{rel}: bytes changed after validation")
        return data
    listed = {f.get("path"): f for f in manifest.get("files", [])}
    on_disk = {p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file()}
    ours = sorted(p for p in set(listed) | on_disk if p and p.startswith((C16_PREFIX, REGISTERS_PREFIX)))
    governed_before = load_decision_index(site) + _generation_governance(site)
    has_km = (bundle / KNOWLEDGE_MANIFEST).is_file() or (signed is not None and KNOWLEDGE_MANIFEST in signed)
    res.active = bool(ours) or has_km or bool(governed_before) or (Path(site) / DECISION_INDEX).exists()
    if not res.active:
        return res
    refuse = res.refusals.append

    for p in ours:
        if p not in listed and receipts.RECEIPT_PATH.match(p):
            refuse(_e("C16_RECEIPT_NOT_IN_INVENTORY", "receipt artefact not in the signed file inventory (RELEASE.json)", p))
        elif p not in listed or listed[p].get("kind") != "other":
            refuse(_e("C16_TRANSPORT", "C16 and register files travel as RELEASE.json files of kind 'other'", p))
    if res.refusals:
        return res
    data = {p: read(p) for p in ours}

    # knowledge release manifest (optional in a v1 transport bundle): rules and inventory against SHA256SUMS
    inventory = {p for p in listed}
    integrity_files = {INTEGRITY_REGISTER_PATH}
    if has_km:
        km_bytes = read(KNOWLEDGE_MANIFEST)   # one read: these bytes are checked, parsed and materialised
        try:
            kmanifest = json.loads(km_bytes.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            kmanifest = None
        if not isinstance(kmanifest, dict) or kmanifest.get("record_kind") != "knowledge_release_manifest":
            refuse(_e("KR_MANIFEST", "KNOWLEDGE_RELEASE.json is not a knowledge release manifest", KNOWLEDGE_MANIFEST))
            return res
        ki = record_issues(kmanifest, auth_ledger_version=manifest.get("auth_ledger_version") or 0, register=register)
        if not ki:
            ki = component_inventory_issues(kmanifest, sums)
        if ki:
            res.refusals += ki
            return res
        inventory = {f["path"] for c in kmanifest["components"] if c["kind"] == "ADMISSION_REGISTER" for f in c["files"]}
        integrity_files = {f["path"] for c in kmanifest["components"] if c["kind"] == "INTEGRITY_REGISTER" for f in c["files"]}
        # accelerator components travel with the generation (verbatim, re-hashed against the signed inventory) so the
        # site can verify and adopt them (B03 rows and graph, B04 text store) or rebuild them locally; so do the 2.2
        # quotation register and research profile, which staging verifies against the generation or refuses
        res.knowledge_manifest = km_bytes
        for c in kmanifest["components"]:
            if c["authority"] != "ACCELERATOR" and c["kind"] not in PRODUCT_KINDS:
                continue
            carried = res.accelerator_files if c["authority"] == "ACCELERATOR" else res.product_files
            for f in c["files"]:
                # streamed (C16 Stage 3): hashed in chunks and copied later by a re-hashing copy, never held in memory
                try:
                    vf = VerifiedFile.of(bundle / f["path"])
                except OSError:
                    vf = None
                if vf is None or vf.sha256 != f["sha256"]:
                    refuse(_e("KR_INVENTORY", "component file does not hash to the signed component inventory", f["path"]))
                    return res
                carried[f["path"]] = vf

    # per-source accounting register: required on a C16-aware import
    decl = None
    v7_shas: set[str] = set()
    if ACCOUNTING_PATH in data:
        res.declared_accounting = data[ACCOUNTING_PATH]
        try:
            decl = json.loads(data[ACCOUNTING_PATH].decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            decl = None
        ai = declared_accounting_issues(decl, manifest.get("release_id"))
        if not ai:
            # CS1-CS5 against the ADMISSION_REGISTER inventory (the signed RELEASE.json inventory when the bundle has
            # no knowledge release manifest); the verified union feeds the I-5 relabel check (legacy_issues)
            v7_shas, ai = accounting.candidate_set_issues(decl, data, inventory)
        if ai:
            res.refusals += ai
            return res
    else:
        refuse(_e("C16_SOURCE_ACCOUNTING_MISSING", "a C16-aware import needs the signed per-source accounting register", ACCOUNTING_PATH))
        return res

    ledger = manifest.get("auth_ledger_version") or 0
    files = {p[len(C16_PREFIX):]: b for p, b in data.items() if p.startswith(C16_PREFIX)}
    idents, anchors, rels, tax, adms = [], [], [], [], []
    gen_manifest = None
    if files:
        try:
            gen_manifest = json.loads(files.get("GENERATION.json", b"null").decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            gen_manifest = None
        contract = gen_manifest.get("contract") if isinstance(gen_manifest, dict) else None
        if gen_manifest is not None and contract not in SUPPORTED_CONTRACTS:
            refuse(_e("C16_CONTRACT_UNSUPPORTED", "unknown contract version (only 2.0, 2.1 and 2.2 are importable)", "GENERATION.json"))
            return res
        # I2: strict only. exchange_issues refuses a missing manifest, a missing population and any record problem.
        issues = [i for i in exchange_issues(files, mode="strict", auth_ledger_version=ledger, register=register) if i.severity == "error"]
        if issues:
            res.refusals += issues
            return res
        res.contract, res.corpus_generation_id = contract, gen_manifest["corpus_generation_id"]
        res.exchange_files = files

        def pop(stem):
            out = []
            for name in sorted(files):
                if name.split(".")[0] == stem:
                    out += [json.loads(x) for x in files[name].decode("utf-8").split("\n") if x]
            return out
        idents, anchors, rels, tax, adms = pop("identities"), pop("anchors"), pop("relationships"), pop("taxonomy"), pop("admissions")
        for rec in idents + adms + anchors:
            doc = rec.get("doc_id") or rec.get("subject", {}).get("doc_id")
            sha = (rec.get("source_copy") or {}).get("sha256") or rec.get("original_sha256") or rec.get("subject", {}).get("source_copy_sha256")
            if _restricted(exclusions, register, doc, sha):
                refuse(_e("C16_RESTRICTED_IN_EXCHANGE", "the exchange carries a copy the site holds as restricted"))
                return res
        ci = classification_issues(idents, rels, tax)
        if ci:
            res.refusals += ci
            return res

    # receipt artefacts: everything under registers/ except the accounting register, the candidate sets and the
    # INTEGRITY_REGISTER component's files (frozen 2.0 namespace registers/; without a knowledge release manifest the
    # one known integrity register path) is a candidate artefact, so a stray file there still fails closed
    artefacts = {p: b for p, b in data.items() if p.startswith(REGISTERS_PREFIX) and p != ACCOUNTING_PATH
                 and not p.startswith(CANDIDATE_SET_PREFIX) and p not in integrity_files}
    eff = _effective(adms)
    eligible_ids = {a["admission_id"] for a in eff.values() if a["application_eligible"]}
    # derivative texts by sha256, read on demand (streaming index; C16 Stage 3)
    # (listed sha256 values were checked against SHA256SUMS and the bytes by the v1 validation; every read re-verifies)
    texts = BlobIndex(entries=[(bundle / p, f["sha256"], f.get("bytes", 0)) for p, f in listed.items()
                               if f.get("kind") == "text" and (bundle / p).is_file() and isinstance(f.get("sha256"), str)])

    def original_of(sha):
        if sha in originals:
            return originals[sha]
        v = Path(site) / "vault" / "sha256" / sha[:2] / sha
        if v.is_file() and sha256_path(v)[0] == sha:
            return read_verified(v, sha)
        return None

    by_key = {(d["doc_id"], d["source_copy"]["sha256"]): d for d in idents}
    def _eligible(key):
        a = eff.get(key)
        return bool(a and a["application_eligible"])
    byte_codes = {key: byte_issues(d, original_of(key[1]), texts, eligible=_eligible(key)) for key, d in by_key.items()}
    verified_copies = set(copy_pages) | {k[1] for k, codes in byte_codes.items() if not codes and original_of(k[1]) is not None}
    for key, d in by_key.items():
        pm = d["representation"].get("page_mapping")
        if pm and pm.get("original_sha256") and pm["original_sha256"] not in verified_copies:
            byte_codes[key] = sorted(set(byte_codes[key]) | {"C16_PAGE_MAPPING_UNVERIFIED"})
    # V3A-01/06/14: the site's own image account of every eligible PDF copy (empty declared lists included). Kept apart
    # from byte_codes: an image-account refusal keeps the copy out of service but says nothing against its bytes, so it
    # must not unverify page mappings or anchors that rest on those bytes.
    image_codes = {key: image_issues(d, original_of(key[1])) for key, d in by_key.items() if _eligible(key)}

    facts = {}
    if site_facts_override is not None:
        facts = dict(site_facts_override)
    else:
        for key, d in by_key.items():
            a = eff.get(key)
            if not (a and a["application_eligible"]):
                continue
            g6 = next((g for g in a["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED"), {})
            der_sha = (g6.get("receipt") or {}).get("derivative_sha256")
            mine_a = [x for x in anchors if (x["doc_id"], x["original_sha256"]) == key]
            mine_r = [x for x in rels if (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]) == key]
            mine_m = [x for x in adms if (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]) == key]
            facts.update(site_facts(d, original=original_of(key[1]), derivative=texts.get(der_sha) if der_sha else None,
                                    derivatives=texts, register=register,
                                    exclusion_register=exclusions.register if exclusions is not None else None, ledger=ledger,
                                    anchors=mine_a, relationships=mine_r, admissions=mine_m,
                                    exchange_issue_count=0,  # strict re-validation above found none (else refused)
                                    image_runtime=pdf_images.extraction_runtime_state(gen_manifest)))
    site_register = getattr(register, "config_sha256", None)
    manifest_register = (gen_manifest or {}).get("pinned_inputs", {}).get("restricted_register_sha256")
    r_issues, verification = receipts.resolve_receipts(
        admissions=adms, identities=idents, anchors=anchors, relationships=rels, artefacts=artefacts,
        exchange_contract=res.contract or "", manifest_register_sha256=manifest_register, site_register_sha256=site_register,
        site_facts=facts, inventory_paths=inventory)
    item_issues: dict[str, list[str]] = {}
    for i in r_issues:
        head = i.where.split(":")[0]
        if head in eligible_ids:
            item_issues.setdefault(head, []).append(i.code)
        elif i.code != "C16_RECEIPTS_REQUIRE_2_1":
            refuse(i)               # a malformed artefact in the signed admission register refuses the bundle
    if res.refusals:
        return res

    # anchors (I8): byte-verified spans against the verified derivative bytes
    for a in sorted(anchors, key=lambda x: x["anchor_id"]):
        if a["original_sha256"] not in verified_copies:
            codes = ["C16_ANCHOR_COPY_NOT_VERIFIED"]
        elif a.get("text_span") is None:
            codes = []
        else:
            b = texts.get(a.get("derivative_text_sha256") or "")
            codes = ["C16_DERIVATIVE_NOT_BUNDLED"] if b is None else evidence.verify_anchor_bytes(a, b)
        res.anchors.append({"anchor_id": a["anchor_id"], "doc_id": a["doc_id"], "original_sha256": a["original_sha256"],
                            "span_verified": a.get("text_span") is not None and not codes, "codes": codes})
        for c in codes:
            res.codes[c] += 1

    # per-copy verdicts (I6, I7)
    # keys only (C16 S4-02: verified_docs may be the importer's on-disk index; the records are read one at a time)
    v1_by_key = {(d["doc_id"], d["source_copy"]["sha256"]) for d in verified_docs.values()}
    c16_keys = set(by_key)
    for key in sorted(by_key):
        d, a = by_key[key], eff.get(key)
        outcome, codes = _outcome(a), list(byte_codes[key])
        gates = {}
        if outcome == "ELIGIBLE_CLAIMED":
            codes += item_issues.get(a["admission_id"], [])
            codes += image_codes.get(key, [])
            gates = verification.get(a["admission_id"], {})
            outcome = "QUARANTINED" if codes else "ELIGIBLE"
            if outcome == "ELIGIBLE" and served_texts is not None and _served_text_unbound(a, served_texts.get(key)):
                codes.append("C16_SERVED_TEXT_NOT_G06_BOUND")
                outcome = "QUARANTINED"
        has_v1 = key in v1_by_key
        excluded = _restricted_exclusion(exclusions, *key)          # restricted: still an import-time refusal
        if _locally_withdrawn(exclusions, *key):                      # withdrawal/tombstone: marked, enforced at serving
            res.locally_excluded.add(key)
            codes.append("C16_LOCALLY_EXCLUDED_AT_SERVING")
        served = outcome == "ELIGIBLE" and has_v1 and not excluded
        if outcome == "ELIGIBLE" and not has_v1:
            codes.append("C16_ONLY_NOT_SERVABLE")
        if not served:
            codes.append("C16_SUBJECT_NOT_SERVABLE")
        if excluded:
            codes.append("C16_EXCLUDED")
        if served:
            res.allowed_docs.add(key[0])
            if a.get("service_scope") == "SEARCHABLE":
                res.search_docs.add(key[0])
            for g, cls in sorted(gates.items()):
                r = next(x["receipt"] for x in a["gates"] if x["gate_id"] == g)
                res.resolved_receipts.append({"admission_id": a["admission_id"], "doc_id": key[0], "sha256": key[1], "gate_id": g,
                                              "receipt_sha256": r["receipt_sha256"], "verification": cls})
                path = f"registers/receipts/{r['receipt_sha256']}.json"
                res.receipt_files[path] = artefacts[path]
        for c in sorted(set(codes)):
            res.codes[c] += 1
        res.copies.append({"doc_id": key[0], "sha256": key[1], "admission_id": a["admission_id"] if a else None,
                           "decision": a["decision"] if a else None, "service_scope": a.get("service_scope") if a else None,
                           "outcome": outcome, "served": served, "has_v1_record": has_v1, "codes": sorted(set(codes)),
                           "gates": dict(sorted(gates.items()))})

    # I-5 legacy: v1 documents without a sidecar
    governed = {(e["doc_id"], e["sha256"]) for e in governed_before} | c16_keys
    eligible_c16 = {(c["doc_id"], c["sha256"]) for c in res.copies if c["outcome"] == "ELIGIBLE"}
    candidate_shas = v7_shas | {k[1] for k in governed}
    excl = set()
    if exclusions is not None:
        # withdrawals/tombstones are a site-runtime layer (marked below, enforced at serving); only restricted
        # tombstones still decide I-5 establishment at import
        excl = set(exclusions.restricted_tombstone_doc_ids | exclusions.restricted_tombstone_shas)
    comp_restricted: dict[str, int] = {}
    for doc_id in sorted(verified_docs):
        doc = verified_docs[doc_id]
        key = (doc_id, doc["source_copy"]["sha256"])
        if key in c16_keys:
            continue
        if _restricted(exclusions, register, *key):
            # restricted copies are never served and never named in anything the import writes (ids, paths, hashes)
            res.restricted_shas.add(key[1])
            res.codes["C16_RESTRICTED_OMITTED"] += 1
            comp_restricted[_v1_source(doc)] = comp_restricted.get(_v1_source(doc), 0) + 1
            continue
        if _locally_withdrawn(exclusions, *key):
            res.locally_excluded.add(key)
        li = legacy.legacy_issues(doc, c16_governed=governed, eligible_c16=eligible_c16, candidate_shas=candidate_shas, excluded=excl)
        ok = not li
        if ok:
            res.allowed_docs.add(doc_id)
            res.search_docs.add(doc_id)
        else:
            res.codes["C16_LEGACY_NOT_ESTABLISHED"] += 1
        res.legacy.append({"doc_id": doc_id, "sha256": key[1], "source": _v1_source(doc), "established": ok,
                           "reasons": sorted({i.message for i in li})})
    served_keys = {(c["doc_id"], c["sha256"]) for c in res.copies if c["served"]}
    served_keys |= {(lg["doc_id"], lg["sha256"]) for lg in res.legacy if lg["established"]}
    res.denied = sorted((governed | {(lg["doc_id"], lg["sha256"]) for lg in res.legacy}) - served_keys)

    # per-source accounting (contract 2.1 register, scope RECOMPUTED_BY_SITE), compared with the signed declaration
    declared_by_source = {s["source"]: s for s in decl["sources"]}
    comp: dict[str, dict] = {}

    def row(src, path, provenance):
        return comp.setdefault(src, _source_row(src, path, provenance))
    if res.copies or by_key:
        src = f"c16:{res.corpus_generation_id}"
        d = declared_by_source.get(src) or {}
        # the site recomputes the generation pin from the bundled bytes; HF pins are the producer's (not recomputable)
        prov = {"generation_manifest_sha256": _sha(files["GENERATION.json"]),
                "hf_repo": (d.get("provenance") or {}).get("hf_repo"), "hf_revision": (d.get("provenance") or {}).get("hf_revision"),
                "candidate_set_sha256": None}
        if d and d["provenance"]["generation_manifest_sha256"] != prov["generation_manifest_sha256"]:
            res.refusals.append(_e("C16_SOURCE_ACCOUNTING", "declared generation_manifest_sha256 is not the bundled GENERATION.json", src))
        r = row(src, "C16", prov)
        r["effective_admissions"] = len(eff)
        r["by_decision"] = dict(sorted(Counter(a["decision"] for a in eff.values()).items()))
        for c in res.copies:
            r["input"] += 1
            r["identities"] += 1
            r[{"HELD": "held", "REJECTED": "rejected", "ELIGIBLE": "eligible"}.get(c["outcome"], "quarantined")] += 1
            if c["served"]:
                r["served"] += 1
            else:
                _count_reason(r, _c16_not_served_reason(c))
    v1_docs_by_source = {}
    for doc_id in sorted(verified_docs):
        v1_docs_by_source.setdefault(_v1_source(verified_docs[doc_id]), verified_docs[doc_id])
    for lg in res.legacy:
        r = row(lg["source"], "V1", _v1_provenance(v1_docs_by_source[lg["source"]]))
        r["input"] += 1
        r["identities"] += 1
        r["eligible" if lg["established"] else "quarantined"] += 1
        if lg["established"]:
            r["served"] += 1
        else:
            _count_reason(r, "LEGACY_NOT_ESTABLISHED")
    for src, n in comp_restricted.items():
        r = row(src, "V1", _v1_provenance(v1_docs_by_source[src]))
        r["input"] += n
        r["identities"] += n
        r["quarantined"] += n
        r["not_served_reasons"]["SITE_RESTRICTED"] = r["not_served_reasons"].get("SITE_RESTRICTED", 0) + n
    for s in decl["sources"]:
        if s["path"] == "V7_REFERENCE":   # reference only: the site checked the candidate set (count and digest) above
            comp[s["source"]] = json.loads(json.dumps(s))
    for r in comp.values():
        r["not_served_reasons"] = dict(sorted(r["not_served_reasons"].items()))
    res.accounting = [comp[k] for k in sorted(comp)]
    site_reg = {"contract": C21, "record_kind": "source_admission_accounting", "release_id": manifest.get("release_id"),
                "scope": "RECOMPUTED_BY_SITE", "sources": res.accounting}
    acc = _as_accounting(accounting.accounting_issues(site_reg))
    if not acc:
        acc = accounting.compare_declared(decl, site_reg)
    if acc or res.refusals:
        res.refusals += acc
        return res
    res.site_accounting = accounting.register_bytes(site_reg)

    release_id = manifest.get("release_id")
    for c in res.copies:
        res.index_entries.append({"doc_id": c["doc_id"], "sha256": c["sha256"], "corpus_generation_id": res.corpus_generation_id,
                                  "admission_id": c["admission_id"], "decision": c["decision"], "site_outcome": c["outcome"],
                                  "release_id": release_id})
    return res


def materialize(res: C16Result) -> dict:
    """Files written into the temporary generation (before the atomic rename) and the generation.json sections."""
    files: dict[str, bytes] = {}
    for name, b in res.exchange_files.items():
        files[C16_PREFIX + name] = b
    files["c16/verdicts.json"] = json.dumps({"copies": res.copies, "anchors": res.anchors, "legacy": res.legacy},
                                            indent=1, sort_keys=True).encode()
    files["c16/resolved_receipts.json"] = json.dumps(sorted(res.resolved_receipts, key=lambda r: (r["doc_id"], r["gate_id"])),
                                                     indent=1, sort_keys=True).encode()
    files.update(res.receipt_files)
    # the signed declaration verbatim, and the site's own recomputation beside it (never shipped, never signed)
    if res.declared_accounting is not None:
        files[ACCOUNTING_PATH] = res.declared_accounting
    if res.site_accounting is not None:
        files[SITE_ACCOUNTING_PATH] = res.site_accounting
    knowledge = None
    if res.knowledge_manifest is not None:
        files[KNOWLEDGE_MANIFEST] = res.knowledge_manifest
        files.update(res.accelerator_files)
        files.update(res.product_files)
        knowledge = {"manifest_sha256": _sha(res.knowledge_manifest),
                     "accelerators": {p: _digest(b) for p, b in sorted(res.accelerator_files.items())}}
        if res.product_files:   # 2.2 only (keeps older generations byte-identical)
            knowledge["product"] = {p: _digest(b) for p, b in sorted(res.product_files.items())}
    section = {"contract": res.contract, "corpus_generation_id": res.corpus_generation_id,
               "served_copies": sorted([c["doc_id"], c["sha256"]] for c in res.copies if c["served"]),
               "governed": sorted([c["doc_id"], c["sha256"]] for c in res.copies),
               "denied": [list(k) for k in res.denied], "codes": dict(sorted(res.codes.items())),
               "accounting": {"declared_sha256": _sha(res.declared_accounting) if res.declared_accounting is not None else None,
                              "site_sha256": _sha(res.site_accounting) if res.site_accounting is not None else None},
               "knowledge_release": knowledge,
               "files": {p: _digest(b) for p, b in sorted(files.items())}}
    if res.locally_excluded:   # S3-C: only when the site had withdrawn copies of this release (keeps other generations byte-identical)
        section["locally_excluded"] = sorted([k[0], k[1]] for k in res.locally_excluded)
    return {"files": files, "section": section,
            "materialized": {"dir": C16_PREFIX, "files": {n: _sha(b) for n, b in sorted(res.exchange_files.items())}}}
