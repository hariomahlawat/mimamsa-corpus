"""Held source copies (owner decision 2026-12-10, "Recover, hold the rest"): a reviewed, committed register of exact
source copies (doc_id + sha256) that the build must not bundle in this release, each with its reason, evidence and
recovery pathway.

The register (app/kbuild/config/held_copies.json) is a committed input whose sha256 the build spec pins as the
`config_sha256` of the tool `mimamsa_kbuild.held_copies` (the same pattern as `mimamsa_kbuild.page_rederive`). S0
checks the pin and the register's structure, S1 records it in the inventory (local input `held_copies`) and re-checks
the pin, and S2 (`real_corpus.convert_canonical`) consumes it from the S1 cache:

- a selected document whose verified source bytes hash to the listed sha256 AND whose doc_id is the listed doc_id is
  not converted and not bundled; it is listed in the conversion report under `held` with its reason (never silently);
- a different sha256 under the same doc_id is NOT held (a recovered copy flows through normally);
- a copy that is not listed is never held, whatever its condition (it reaches every later gate unchanged);
- a register entry that matches nothing is reported (`held_register.not_matched`), not an error: a recovered copy
  leaves its old entry stale until the register is revised.

A spec without the tool pin has no held copies (earlier builds are unchanged). A register that does not hash to the pin,
or is not well formed, refuses the build (fail closed). Holding is not deletion: originals, metadata and provenance stay
in the corpus repository untouched.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .errors import BuildRefused

TOOL = "mimamsa_kbuild.held_copies"
CONFIG = ("held_copies", "app/kbuild/config/held_copies.json")
RECORD_KIND = "kbuild_held_copies_register"
FORMAT = "mimamsa-kbuild-held-copies/1"
REASONS = frozenset({"HELD_SOURCE_DAMAGED_REPAIRED_XREF",
                     "HELD_NOT_MILITARY_LAW_ITEM_REVIEWED"})   # owner 2026-12-15 "Isolate them" (Fable increment6)
DISPOSITIONS = frozenset({"COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS", "HELD_PENDING_RECOVERY", "ISOLATED_BY_OWNER_DECISION"})
_SHA = re.compile(r"[0-9a-f]{64}")
_ENTRY_KEYS = {"doc_id", "sha256", "bytes", "page_count_claimed", "source_url", "completeness_recorded", "reason",
               "disposition", "evidence", "complete_copy", "recovery"}


class HeldRegister:
    def __init__(self, reg: dict, sha256: str):
        self.sha256 = sha256
        self.register = reg
        self.entries = reg["entries"]
        self._by_key = {(e["doc_id"], e["sha256"]): e for e in self.entries}

    def match(self, doc_id: str, sha256: str) -> dict | None:
        """The entry for exactly this (doc_id, sha256), else None. A different sha256 of the same doc_id is not held."""
        return self._by_key.get((doc_id, sha256))

    def summary(self, matched: set) -> dict:
        not_matched = [{"doc_id": e["doc_id"], "sha256": e["sha256"]} for e in self.entries
                       if (e["doc_id"], e["sha256"]) not in matched]
        return {"tool": TOOL, "sha256": self.sha256, "entries": len(self.entries), "matched": len(matched),
                "not_matched": not_matched}


def record(e: dict) -> dict:
    """The conversion-report entry for a held copy (no text)."""
    cc = e.get("complete_copy")
    return {"doc_id": e["doc_id"], "sha256": e["sha256"], "bytes": e["bytes"], "reason": e["reason"],
            "disposition": e["disposition"], "complete_copy_sha256": cc["sha256"] if cc else None}


def issues(reg) -> list[str]:
    if not isinstance(reg, dict) or reg.get("record_kind") != RECORD_KIND or reg.get("format") != FORMAT:
        return [f"not a {FORMAT} register"]
    out = []
    if not (isinstance(reg.get("owner_decision"), str) and reg["owner_decision"].strip()):
        out.append("owner_decision must name the owner decision the register carries out")
    ents = reg.get("entries")
    if not isinstance(ents, list) or not ents:
        return out + ["entries must be a non-empty list"]
    ids = []
    for i, e in enumerate(ents):
        w = f"entries[{i}]"
        if not isinstance(e, dict) or set(e) != _ENTRY_KEYS:
            out.append(f"{w}: keys must be exactly {sorted(_ENTRY_KEYS)}")
            continue
        if not (isinstance(e["doc_id"], str) and e["doc_id"]):
            out.append(f"{w}: doc_id must be a non-empty string")
        if not (isinstance(e["sha256"], str) and _SHA.fullmatch(e["sha256"])):
            out.append(f"{w}: sha256 must be lower-case 64-hex")
        if not (isinstance(e["bytes"], int) and e["bytes"] > 0):
            out.append(f"{w}: bytes must be a positive integer")
        if e["reason"] not in REASONS:
            out.append(f"{w}: reason must be one of {sorted(REASONS)}")
        if e["disposition"] not in DISPOSITIONS:
            out.append(f"{w}: disposition must be one of {sorted(DISPOSITIONS)}")
        if not (isinstance(e["evidence"], list) and e["evidence"] and all(isinstance(x, str) and x.strip() for x in e["evidence"])):
            out.append(f"{w}: evidence must be a non-empty list of references")
        if not (isinstance(e["recovery"], str) and e["recovery"].strip()):
            out.append(f"{w}: recovery must state the recovery pathway")
        cc = e["complete_copy"]
        if e["disposition"] == "COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS":
            if not (isinstance(cc, dict) and isinstance(cc.get("sha256"), str) and _SHA.fullmatch(cc["sha256"])
                    and isinstance(cc.get("served_under_doc_ids"), list) and cc["served_under_doc_ids"]
                    and isinstance(cc.get("evidence"), list) and cc["evidence"]):
                out.append(f"{w}: a complete copy needs sha256, served_under_doc_ids and evidence")
            elif cc["sha256"] == e["sha256"] or e["doc_id"] in cc["served_under_doc_ids"]:
                out.append(f"{w}: the complete copy must be a different copy under other doc_ids (identities are not merged)")
        elif cc is not None:
            out.append(f"{w}: complete_copy must be null unless the disposition is COMPLETE_COPY_SERVED_UNDER_OTHER_DOC_IDS")
        ids.append(e.get("doc_id"))
    if not out:
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            out.append("entries must be sorted by doc_id with each doc_id listed once")
        held_shas = {e["sha256"] for e in ents}
        if any(e["complete_copy"] and e["complete_copy"]["sha256"] in held_shas for e in ents):
            out.append("a complete copy may not itself be held")
    return out


def parse(data: bytes, stage: str = "S0") -> HeldRegister:
    try:
        reg = json.loads(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise BuildRefused("BUILD_HELD_REGISTER", f"held-copies register unreadable: {type(exc).__name__}", stage)
    bad = issues(reg)
    if bad:
        raise BuildRefused("BUILD_HELD_REGISTER", bad[0], stage, [{"message": m} for m in bad])
    return HeldRegister(reg, hashlib.sha256(data).hexdigest())


def pin(spec: dict) -> str | None:
    """The pinned register sha256, or None when the spec does not name the tool. Naming the tool without a pin refuses
    (fail closed: a held register is never applied, or skipped, by accident)."""
    for t in spec["inputs"]["tools"]:
        if t["name"] == TOOL:
            p = t.get("config_sha256")
            if not (isinstance(p, str) and _SHA.fullmatch(p)):
                raise BuildRefused("BUILD_INPUT_UNPINNED", f"the spec names {TOOL} without a config_sha256 pin", "S0")
            return p
    return None


def load_pinned(spec: dict, repo: Path, stage: str = "S0") -> HeldRegister | None:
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
        raise BuildRefused("BUILD_PIN_MISMATCH", f"held-copies register does not hash to the spec pin (tool {TOOL})", stage)
    return parse(data, stage)
