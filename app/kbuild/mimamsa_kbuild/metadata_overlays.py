"""Metadata overlays (owner decision 2026-12-17: "Proceed with the 28 metadata corrections where supported by the original
sources. Do not infer legal applicability or authority status without evidence."): a reviewed, committed register of
field corrections to corpus metadata records, each read from the held source copy with its page and printed words.

The register (app/kbuild/config/metadata_overlays.json) is a committed input whose sha256 the build spec pins as the
`config_sha256` of the tool `mimamsa_kbuild.metadata_overlays` (the pattern of `mimamsa_kbuild.held_copies`). S0 checks
the pin and the register's structure, S1 records it in the inventory and re-checks the pin, and S2
(`real_corpus.convert_canonical`) applies it to the metadata record before the document record is made:

- a row applies only to its exact source copy (doc_id AND the verified sha256 of the original) and only while the record
  still carries the row's original_value for that field; otherwise it is not applied and is reported with the reason
  (never silently, never forced);
- only identification fields can be overlaid (FIELDS): never status, status note, applicability, authority or quotation
  state. An overlay corrects what the record says the document is; it authenticates nothing;
- an applied row is listed in the conversion report with its evidence; the original metadata in the corpus repository
  is untouched (ADR-0004: originals are never rewritten).

A spec without the tool pin applies no overlay (earlier builds are unchanged). A register that does not hash to the pin,
or is not well formed, refuses the build (fail closed).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .errors import BuildRefused

TOOL = "mimamsa_kbuild.metadata_overlays"
CONFIG = ("metadata_overlays", "app/kbuild/config/metadata_overlays.json")
RECORD_KIND = "kbuild_metadata_overlays_register"
FORMAT = "mimamsa-kbuild-metadata-overlays/1"
FIELDS = frozenset({"title", "number", "issue_date", "effective_date", "issuing_authority", "doc_type"})
DOC_TYPES = frozenset({"act", "rules", "regulations", "schedule", "manual", "notification", "executive_order", "judgment",
                       "order", "book_historical", "reference"})
VERIFICATION = frozenset({"AI_READ_FROM_HELD_COPY_NOT_LEGAL_VALIDATION", "HUMAN_READ_FROM_HELD_COPY_NOT_LEGAL_VALIDATION"})
_SHA = re.compile(r"[0-9a-f]{64}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ROW_KEYS = {"doc_id", "source_copy_sha256", "field", "original_value", "overlay_value", "evidence", "verification", "value_basis"}
# what the overlay value is: the printed words, the printed words with case or spacing normalised, a description
# composed from printed text (a notification prints no title), or a document type classified from the printed title
VALUE_BASIS = frozenset({"PRINTED", "PRINTED_NORMALISED", "PRINTED_NORMALISED_CASE", "DESCRIPTIVE_FROM_PRINTED_TEXT",
                         "CLASSIFIED_FROM_PRINTED_TITLE"})


class OverlayRegister:
    def __init__(self, reg: dict, sha256: str):
        self.sha256 = sha256
        self.register = reg
        self.rows = reg["rows"]
        self._by_doc: dict[str, list[dict]] = {}
        for r in self.rows:
            self._by_doc.setdefault(r["doc_id"], []).append(r)

    def apply(self, meta: dict, doc_id: str, sha256: str) -> tuple[dict, list[dict], list[dict]]:
        """(meta with the applicable rows applied, applied report entries, not-applied report entries). `meta` itself is
        not changed. A row applies only to this exact copy and only while the field still holds its original_value."""
        rows = self._by_doc.get(doc_id) or []
        if not rows:
            return meta, [], []
        out = json.loads(json.dumps(meta))
        applied, refused = [], []
        for r in rows:
            key = {"doc_id": doc_id, "field": r["field"]}
            if r["source_copy_sha256"] != sha256:
                refused.append({**key, "reason": "SOURCE_COPY_DIFFERS"})
            elif meta.get(r["field"]) != r["original_value"]:
                refused.append({**key, "reason": "ORIGINAL_VALUE_DIFFERS"})
            else:
                out[r["field"]] = r["overlay_value"]
                fp = out.get("field_provenance") if isinstance(out.get("field_provenance"), dict) else {}
                fp[r["field"]] = "human" if r["verification"].startswith("HUMAN") else "llm"
                out["field_provenance"] = fp
                applied.append({**key, "from": r["original_value"], "to": r["overlay_value"], "evidence": r["evidence"],
                                "value_basis": r["value_basis"], "verification": r["verification"]})
        return out, applied, refused

    def summary(self, applied: list[dict], refused: list[dict]) -> dict:
        done = {(a["doc_id"], a["field"]) for a in applied}
        seen = done | {(x["doc_id"], x["field"]) for x in refused}
        return {"tool": TOOL, "sha256": self.sha256, "rows": len(self.rows), "applied": len(done), "not_applied": len(refused),
                "not_reached": [{"doc_id": r["doc_id"], "field": r["field"]} for r in self.rows if (r["doc_id"], r["field"]) not in seen]}


def issues(reg) -> list[str]:
    if not isinstance(reg, dict) or reg.get("record_kind") != RECORD_KIND or reg.get("format") != FORMAT:
        return [f"not a {FORMAT} register"]
    out = []
    if not (isinstance(reg.get("owner_decision"), str) and reg["owner_decision"].strip()):
        out.append("owner_decision must name the owner decision the register carries out")
    rows = reg.get("rows")
    if not isinstance(rows, list) or not rows:
        return out + ["rows must be a non-empty list"]
    keys = []
    for i, r in enumerate(rows):
        w = f"rows[{i}]"
        if not isinstance(r, dict) or set(r) != _ROW_KEYS:
            out.append(f"{w}: keys must be exactly {sorted(_ROW_KEYS)}")
            continue
        if not (isinstance(r["doc_id"], str) and r["doc_id"]):
            out.append(f"{w}: doc_id must be a non-empty string")
        if not (isinstance(r["source_copy_sha256"], str) and _SHA.fullmatch(r["source_copy_sha256"])):
            out.append(f"{w}: source_copy_sha256 must be lower-case 64-hex")
        if r["field"] not in FIELDS:
            out.append(f"{w}: field must be one of {sorted(FIELDS)} (status, applicability and authority are never overlaid)")
        v = r["overlay_value"]
        if not (isinstance(v, str) and v.strip()):
            out.append(f"{w}: overlay_value must be a non-empty string")
        elif r["field"] in ("issue_date", "effective_date") and not _DATE.fullmatch(v):
            out.append(f"{w}: a date must be YYYY-MM-DD")
        elif r["field"] == "doc_type" and v not in DOC_TYPES:
            out.append(f"{w}: doc_type must be one of {sorted(DOC_TYPES)}")
        if v == r["original_value"]:
            out.append(f"{w}: overlay_value equals original_value")
        if r["original_value"] is not None and not isinstance(r["original_value"], str):
            out.append(f"{w}: original_value must be a string or null")
        ev = r["evidence"]
        pg = ev.get("page") if isinstance(ev, dict) else None
        pages = pg if isinstance(pg, list) else [pg]
        if not (isinstance(ev, dict) and pages and all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in pages)
                and isinstance(ev.get("printed"), str) and ev["printed"].strip()):
            out.append(f"{w}: evidence must give the page and the printed words")
        if r["value_basis"] not in VALUE_BASIS:
            out.append(f"{w}: value_basis must be one of {sorted(VALUE_BASIS)}")
        elif r["value_basis"] == "DESCRIPTIVE_FROM_PRINTED_TEXT" and r["field"] != "title":
            out.append(f"{w}: only a title may be a description composed from printed text")
        if r["verification"] not in VERIFICATION:
            out.append(f"{w}: verification must be one of {sorted(VERIFICATION)}")
        keys.append((r.get("doc_id"), r.get("field")))
    if not out and (keys != sorted(keys) or len(set(keys)) != len(keys)):
        out.append("rows must be sorted by (doc_id, field) with each pair listed once")
    return out


def parse(data: bytes, stage: str = "S0") -> OverlayRegister:
    try:
        reg = json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise BuildRefused("BUILD_OVERLAY_REGISTER", f"metadata-overlay register unreadable: {type(exc).__name__}", stage)
    bad = issues(reg)
    if bad:
        raise BuildRefused("BUILD_OVERLAY_REGISTER", bad[0], stage, [{"message": m} for m in bad])
    return OverlayRegister(reg, hashlib.sha256(data).hexdigest())


def pin(spec: dict) -> str | None:
    """The pinned register sha256, or None when the spec does not name the tool. Naming the tool without a pin refuses."""
    for t in spec["inputs"]["tools"]:
        if t["name"] == TOOL:
            p = t.get("config_sha256")
            if not (isinstance(p, str) and _SHA.fullmatch(p)):
                raise BuildRefused("BUILD_INPUT_UNPINNED", f"the spec names {TOOL} without a config_sha256 pin", "S0")
            return p
    return None


def load_pinned(spec: dict, repo: Path, stage: str = "S0") -> OverlayRegister | None:
    """The register the spec pins, read from the repository; None when the spec pins none. Refuses a missing file, a
    hash that is not the pin, or a malformed register."""
    p = pin(spec)
    if p is None:
        return None
    f = Path(repo) / CONFIG[1]
    if not f.is_file():
        raise BuildRefused("BUILD_INPUT_MISSING", f"the spec pins {TOOL}; committed input {CONFIG[1]} missing", stage)
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != p:
        raise BuildRefused("BUILD_PIN_MISMATCH", f"metadata-overlay register does not hash to the spec pin (tool {TOOL})", stage)
    return parse(data, stage)
