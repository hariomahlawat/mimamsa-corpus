"""Completeness register (method CQ-1): a reviewed, committed register of exact source copies (doc_id + sha256) whose
v1 `source_copy.completeness` the build may set to COMPLETE, each tied to its evidence row.

It follows `held_copies.py` in how it is pinned and consumed:

The register (app/kbuild/config/completeness_register.json) is a committed input whose sha256 the build spec pins as
the `config_sha256` of the tool `mimamsa_kbuild.completeness_register`. S0 checks the pin and the structure, S1 records
it in the inventory (local input `completeness_register`) and re-checks the pin, and S2
(`real_corpus.convert_canonical`) consumes it from the S1 cache:

- a converted document is set COMPLETE only when ALL hold: its (doc_id, sha256 of the verified bytes) is listed; the
  listed bytes and page_count equal what the build measured; and the build's own F-2 classification of those bytes is
  COMPLETE_TAIL. It is then listed in the conversion report under `completeness_established`;
- a listed copy that fails any of these keeps NOT_CHECKED and is listed under `completeness_register_not_applied` with
  the reason (never silently, never an error: the register cannot make a copy worse);
- a copy F-2 classifies TRUNCATED is marked TRUNCATED_AT_SOURCE whatever the register says (F-2 runs first);
- a different sha256 under the same doc_id is NOT established (a replaced copy must be qualified again); it is
  reported under `completeness_register_not_applied` with reason SHA256_DIFFERS;
- a copy that is not listed keeps NOT_CHECKED.
- B_BOOK_EXAMINED is for one named copy that was examined page by page. Its entry also carries the examination: the committed
  record and its sha256, who examined it, the finding in words, its limits, and whether a person has checked it. It is no
  rule for a kind of document: nothing is established by being like an examined copy.

A spec without the tool pin establishes nothing (earlier builds are unchanged, byte for byte). A register that does
not hash to the pin, or is not well formed, refuses the build (fail closed). Withdrawing a qualification is removing
its entry and re-pinning: the next generation carries NOT_CHECKED again.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .errors import BuildRefused

TOOL = "mimamsa_kbuild.completeness_register"
CONFIG = ("completeness_register", "app/kbuild/config/completeness_register.json")
RECORD_KIND = "kbuild_completeness_register"
FORMAT = "mimamsa-kbuild-completeness-register/1"
CLASSES = frozenset({"S_COMPILED_ACT_WITH_ARRANGEMENT", "J_JUDGMENT_PAGE_I_OF_N",
                     "J_JUDGMENT_PAGE_I_OF_N_UNLABELLED_COVER",     # Fable SC-1b: every page but an unlabelled cover
                     "W_SIGNED_WHOLE_FILE",                         # Fable SC-4: issuing-body signature over the whole file
                     "B_BOOK_EXAMINED"})                            # one named copy, examined page by page (see _examination_issues)
EXAMINED = "B_BOOK_EXAMINED"
_SHA = re.compile(r"[0-9a-f]{64}")
_ENTRY_KEYS = {"doc_id", "sha256", "bytes", "page_count", "qualification_class", "f2_class_required", "evidence_row_sha256"}
_EXAMINATION_KEYS = {"record", "record_sha256", "examiner", "finding", "limits", "human_review"}
_TOP_KEYS = {"record_kind", "format", "method", "method_version", "owner_decision", "source_generation", "evidence_file",
             "evidence_file_sha256", "effect", "entries"}


class CompletenessRegister:
    def __init__(self, reg: dict, sha256: str):
        self.sha256 = sha256
        self.register = reg
        self.entries = reg["entries"]
        self._by_key = {(e["doc_id"], e["sha256"]): e for e in self.entries}
        self._by_doc = {e["doc_id"]: e for e in self.entries}   # issues() guarantees one entry per doc_id

    def decide(self, doc_id: str, sha256: str, nbytes: int, pages: int, f2_class: str) -> tuple[dict | None, str | None]:
        """(entry, None) when the copy is established; (entry, reason) when it is listed but not applied; (None, None)
        when the doc_id is not listed at all. A listed doc_id whose bytes hash to another sha256 is not established."""
        e = self._by_key.get((doc_id, sha256))
        if e is None:
            e = self._by_doc.get(doc_id)
            return (e, "SHA256_DIFFERS") if e is not None else (None, None)
        if e["bytes"] != nbytes:
            return e, "BYTES_DIFFER"
        if e["page_count"] != pages:
            return e, "PAGE_COUNT_DIFFERS"
        if f2_class != e["f2_class_required"]:
            return e, f"F2_CLASS_{f2_class}"
        return e, None

    def summary(self, applied: set, refused: list) -> dict:
        return {"tool": TOOL, "sha256": self.sha256, "method": self.register["method"],
                "method_version": self.register["method_version"], "entries": len(self.entries), "applied": len(applied),
                "not_applied": len(refused),
                "not_selected": sorted(e["doc_id"] for e in self.entries
                                       if (e["doc_id"], e["sha256"]) not in applied
                                       and e["doc_id"] not in {r["doc_id"] for r in refused})}


def record(e: dict) -> dict:
    """The conversion-report entry for an established copy."""
    return {"doc_id": e["doc_id"], "sha256": e["sha256"], "qualification_class": e["qualification_class"],
            "evidence_row_sha256": e["evidence_row_sha256"], **({"examination": e["examination"]} if "examination" in e else {})}


def _examination_issues(x) -> list[str]:
    if not isinstance(x, dict) or set(x) != _EXAMINATION_KEYS:
        return [f"examination keys must be exactly {sorted(_EXAMINATION_KEYS)}"]
    out = [f"examination.{k} must be a non-empty string" for k in ("record", "examiner", "finding")
           if not (isinstance(x[k], str) and x[k].strip())]
    if not (isinstance(x["record_sha256"], str) and _SHA.fullmatch(x["record_sha256"])):
        out.append("examination.record_sha256 must be lower-case 64-hex")
    if not (isinstance(x["limits"], list) and x["limits"] and all(isinstance(v, str) and v.strip() for v in x["limits"])):
        out.append("examination.limits must be a non-empty list of strings")
    if not (x["human_review"] is None or (isinstance(x["human_review"], str) and x["human_review"].strip())):
        out.append("examination.human_review must be null or name the person's review")
    return out


def issues(reg) -> list[str]:
    if not isinstance(reg, dict) or reg.get("record_kind") != RECORD_KIND or reg.get("format") != FORMAT:
        return [f"not a {FORMAT} register"]
    out = []
    if set(reg) != _TOP_KEYS:
        out.append(f"keys must be exactly {sorted(_TOP_KEYS)}")
    for k in ("method", "method_version", "owner_decision", "source_generation", "evidence_file", "effect"):
        if not (isinstance(reg.get(k), str) and reg[k].strip()):
            out.append(f"{k} must be a non-empty string")
    if not (isinstance(reg.get("evidence_file_sha256"), str) and _SHA.fullmatch(reg["evidence_file_sha256"])):
        out.append("evidence_file_sha256 must be lower-case 64-hex")
    ents = reg.get("entries")
    if not isinstance(ents, list) or not ents:
        return out + ["entries must be a non-empty list"]
    ids = []
    for i, e in enumerate(ents):
        w = f"entries[{i}]"
        examined = isinstance(e, dict) and e.get("qualification_class") == EXAMINED
        keys = _ENTRY_KEYS | {"examination"} if examined else _ENTRY_KEYS
        if not isinstance(e, dict) or set(e) != keys:
            out.append(f"{w}: keys must be exactly {sorted(keys)}")
            continue
        if examined:
            out += [f"{w}: {m}" for m in _examination_issues(e["examination"])]
        if not (isinstance(e["doc_id"], str) and e["doc_id"]):
            out.append(f"{w}: doc_id must be a non-empty string")
        for k in ("sha256", "evidence_row_sha256"):
            if not (isinstance(e[k], str) and _SHA.fullmatch(e[k])):
                out.append(f"{w}: {k} must be lower-case 64-hex")
        for k in ("bytes", "page_count"):
            if not (isinstance(e[k], int) and not isinstance(e[k], bool) and e[k] > 0):
                out.append(f"{w}: {k} must be a positive integer")
        if not (isinstance(e["qualification_class"], str) and e["qualification_class"] in CLASSES):
            out.append(f"{w}: qualification_class must be one of {sorted(CLASSES)}")
        if e["f2_class_required"] != "COMPLETE_TAIL":
            out.append(f"{w}: f2_class_required must be COMPLETE_TAIL")
        ids.append(e.get("doc_id"))
    if not out and (ids != sorted(ids) or len(set(ids)) != len(ids)):
        out.append("entries must be sorted by doc_id with each doc_id listed once")
    return out


def parse(data: bytes, stage: str = "S0") -> CompletenessRegister:
    try:
        reg = json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise BuildRefused("BUILD_COMPLETENESS_REGISTER", f"completeness register unreadable: {type(exc).__name__}", stage)
    bad = issues(reg)
    if bad:
        raise BuildRefused("BUILD_COMPLETENESS_REGISTER", bad[0], stage, [{"message": m} for m in bad])
    return CompletenessRegister(reg, hashlib.sha256(data).hexdigest())


def pin(spec: dict) -> str | None:
    """The pinned register sha256, or None when the spec does not name the tool. Naming the tool without a pin refuses."""
    for t in spec["inputs"]["tools"]:
        if t["name"] == TOOL:
            p = t.get("config_sha256")
            if not (isinstance(p, str) and _SHA.fullmatch(p)):
                raise BuildRefused("BUILD_INPUT_UNPINNED", f"the spec names {TOOL} without a config_sha256 pin", "S0")
            return p
    return None


def load_pinned(spec: dict, repo: Path, stage: str = "S0") -> CompletenessRegister | None:
    p = pin(spec)
    if p is None:
        return None
    f = Path(repo) / CONFIG[1]
    if not f.is_file():
        raise BuildRefused("BUILD_INPUT_MISSING", f"the spec pins {TOOL}; committed input {CONFIG[1]} missing", stage)
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != p:
        raise BuildRefused("BUILD_PIN_MISMATCH", f"completeness register does not hash to the spec pin (tool {TOOL})", stage)
    return parse(data, stage)
