"""Text corrections (method TC-1): approved, source-pinned page-text corrections that every later build consumes instead
of regenerating inferior extracted text (owner standing decision 2026-12-17, precompute-first architecture).

The register (app/kbuild/config/text_corrections.json) is a committed input pinned like `metadata_overlays.py`: the
build spec names the tool `mimamsa_kbuild.text_corrections` with its `config_sha256`; S0 checks the pin and structure,
S1 records and re-checks it, and S2 (`real_corpus.convert_canonical`) applies it to the page text of the converted copy
BEFORE the derived record is built, so search indexes, provision records, passages, embeddings and graph inputs of later
stages are all derived from the corrected text.

Each entry corrects ONE page of ONE exact source copy and records its whole provenance:
  correction_id, doc_id, source_copy_sha256, page,
  original_page_text_sha256   sha256 of the page text the extraction produces (the text it replaces),
  corrected_text, corrected_page_text_sha256,
  method, method_version       how the corrected text was produced (e.g. CLAUDE_VISION_TRANSCRIPTION_RECONCILED),
  verification                 who or what checked it against the page image; an agent's own recheck is not independent,
  approval                     {state: APPROVED | PROPOSED | EXPERIMENT, by, date, basis}; only APPROVED entries are
                               applied, except EXPERIMENT entries in an isolated development measurement build (below),
  supersedes                   the correction_id this one replaces, or null (correction history),
  discrepancies                discrepancies in the ORIGINAL source recorded separately (never silently corrected).

Rules (fail closed, never silently):
  - applied only to the exact copy: (doc_id, source_copy_sha256) of the verified bytes, AND the page text this build
    extracted hashes to original_page_text_sha256. Another copy, edition or a changed extraction is not touched and is
    reported (SOURCE_COPY_DIFFERS, ORIGINAL_TEXT_DIFFERS, NO_SUCH_PAGE). A page the extraction left out counts as the
    empty text: an entry pinning sha256("") adds it, within the copy's physical pages (coverage of missing pages);
  - a PROPOSED entry is reported, never applied; an entry superseded by an APPROVED entry is never applied (a PROPOSED
    replacement leaves its predecessor live until it is approved);
  - corrected_text must hash to corrected_page_text_sha256 and must not contain a page marker;
  - text that may not be published in the public repository is refused at parse time (Regulations, Manual wording).
  - EXPERIMENT entries (provisional candidates, e.g. unverified vision transcriptions measured before any approval) are
    applied ONLY by an isolated development build: spec release signing_mode DEVELOPMENT and a release_id containing
    "-exp-". Any other spec that pins a register containing an EXPERIMENT entry is refused (fail closed), so provisional
    text can never reach a release or signed production build. EXPERIMENT is not approval and records no verification.
The raw original and its extracted text are never modified (they stay in the canonical dataset; this register pins the
original page text by hash). Withdrawing a correction is removing (or superseding) its entry and re-pinning.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .errors import BuildRefused

TOOL = "mimamsa_kbuild.text_corrections"
CONFIG = ("text_corrections", "app/kbuild/config/text_corrections.json")
RECORD_KIND = "kbuild_text_corrections"
FORMAT = "mimamsa-kbuild-text-corrections/1"
METHODS = frozenset({"HUMAN_TRANSCRIPTION", "CLAUDE_VISION_TRANSCRIPTION", "CLAUDE_VISION_TRANSCRIPTION_RECONCILED",
                     "CLAUDE_ASSISTED_OCR_CORRECTION", "TESSERACT_TUNED", "NATIVE_TEXT_LAYER_REEXTRACTION"})
VERIFICATIONS = frozenset({"HUMAN_VERIFIED_AGAINST_PAGE_IMAGE", "INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE",
                           "AUTOMATED_RECONCILIATION_TWO_INDEPENDENT_READINGS", "NOT_INDEPENDENTLY_VERIFIED"})
UNVERIFIED = "NOT_INDEPENDENTLY_VERIFIED"   # may be recorded (PROPOSED) but never approved
STATES = frozenset({"APPROVED", "PROPOSED", "EXPERIMENT"})
EXPERIMENT = "EXPERIMENT"
EXPERIMENT_MARK = "-exp-"   # release ids are lower case (BUILD_SPEC_SCHEMA)
# never committed to the public repository (owner disclosure rules): such corrections need the private store (not v1)
_NO_PUBLIC_TEXT = re.compile(r"^(regulations-|miml|mml-|manual-)")
_SHA = re.compile(r"[0-9a-f]{64}")
_MARK = re.compile(r"\[\[page \d+\]\]")
_KEYS = {"correction_id", "doc_id", "source_copy_sha256", "page", "original_page_text_sha256", "corrected_text",
         "corrected_page_text_sha256", "method", "method_version", "verification", "approval", "supersedes", "discrepancies"}
_TOP = {"record_kind", "format", "owner_decision", "entries"}
PAGE_ENGINE = "tc1-corrected"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class CorrectionRegister:
    def __init__(self, reg: dict, sha256: str, experiment: bool = False):
        self.sha256 = sha256
        self.experiment = experiment
        self.entries = reg["entries"]
        # Codex PR 151: only an APPROVED replacement retires its predecessor, so the page keeps its approved correction
        # while the replacement is under review.
        superseded = {e["supersedes"] for e in self.entries if e["supersedes"] and e["approval"]["state"] == "APPROVED"}
        self._live = {}
        self.not_live = []
        for e in self.entries:
            if e["correction_id"] in superseded:
                self.not_live.append({"correction_id": e["correction_id"], "reason": "SUPERSEDED"})
            elif e["approval"]["state"] == EXPERIMENT and not experiment:
                self.not_live.append({"correction_id": e["correction_id"], "reason": "EXPERIMENT_ONLY"})
            elif e["approval"]["state"] not in ("APPROVED", EXPERIMENT):
                self.not_live.append({"correction_id": e["correction_id"], "reason": "NOT_APPROVED"})
            else:
                self._live.setdefault((e["doc_id"], e["page"]), []).append(e)
        self.docs = {d for d, _ in self._live}

    def apply(self, doc_id: str, sha256: str, pages: dict[int, str], physical_pages: int | None = None) -> tuple[dict[int, str], list[dict], list[dict]]:
        """(new pages, applied, refused) for one converted copy. Does not mutate `pages`. A page absent from the extracted
        text counts as empty: an entry whose original is the empty text adds it (coverage), within the copy's pages."""
        if doc_id not in self.docs:
            return pages, [], []
        out, applied, refused = dict(pages), [], []
        for (d, page), es in sorted(self._live.items()):
            if d != doc_id:
                continue
            for e in es:
                r = {"correction_id": e["correction_id"], "doc_id": doc_id, "page": page}
                if e["source_copy_sha256"] != sha256:
                    refused.append({**r, "reason": "SOURCE_COPY_DIFFERS"})
                elif page not in pages and (physical_pages is None or page > physical_pages):
                    refused.append({**r, "reason": "NO_SUCH_PAGE"})
                elif _sha(pages.get(page, "")) != e["original_page_text_sha256"]:
                    refused.append({**r, "reason": "ORIGINAL_TEXT_DIFFERS"})
                else:
                    out[page] = e["corrected_text"]
                    applied.append({**r, "source_copy_sha256": sha256, "original_page_text_sha256": e["original_page_text_sha256"],
                                    "corrected_page_text_sha256": e["corrected_page_text_sha256"], "method": e["method"],
                                    "verification": e["verification"], "state": e["approval"]["state"]})
        return out, applied, refused

    def summary(self, applied: list[dict], refused: list[dict]) -> dict:
        return {"tool": TOOL, "sha256": self.sha256, "experiment": self.experiment, "entries": len(self.entries), "applied": len(applied),
                "not_applied": len(refused), "not_live": self.not_live}


# the register names a copy, page or text this build does not have: the page would silently keep its old reading
MISPINNED = ("SOURCE_COPY_DIFFERS", "NO_SUCH_PAGE", "ORIGINAL_TEXT_DIFFERS")


def require_applied(report: dict, stage: str) -> None:
    """Refuse a build in which a registered correction does not fit the page it names (66 pages of the held letters kept
    their scanner text unnoticed). A copy that needs a new admission first is a different matter and stays reported only."""
    bad = [x for x in report.get("text_corrections_not_applied", []) if x["reason"] in MISPINNED]
    if bad:
        docs = sorted({x["doc_id"] for x in bad})
        raise BuildRefused("BUILD_CORRECTION_NOT_APPLIED", f"{len(bad)} registered page corrections of {len(docs)} documents do not fit the text "
                f"of this build (first: {bad[0]['doc_id']} page {bad[0]['page']}, {bad[0]['reason']})", stage)


def issues(reg) -> list[str]:
    if not isinstance(reg, dict) or reg.get("record_kind") != RECORD_KIND or reg.get("format") != FORMAT:
        return [f"not a {FORMAT} register"]
    out = []
    if set(reg) != _TOP:
        out.append(f"keys must be exactly {sorted(_TOP)}")
    if not (isinstance(reg.get("owner_decision"), str) and reg["owner_decision"].strip()):
        out.append("owner_decision must be a non-empty string")
    ents = reg.get("entries")
    if not isinstance(ents, list):
        return out + ["entries must be a list"]
    ids, live_pages = set(), set()
    for i, e in enumerate(ents):
        w = f"entries[{i}]"
        if not isinstance(e, dict) or set(e) != _KEYS:
            out.append(f"{w}: keys must be exactly {sorted(_KEYS)}")
            continue
        for k in ("correction_id", "doc_id", "method_version"):
            if not (isinstance(e[k], str) and e[k].strip()):
                out.append(f"{w}: {k} must be a non-empty string")
        if e["correction_id"] in ids:
            out.append(f"{w}: duplicate correction_id")
        ids.add(e["correction_id"])
        if isinstance(e["doc_id"], str) and _NO_PUBLIC_TEXT.match(e["doc_id"]):
            out.append(f"{w}: {e['doc_id']}: corrected text of this source may not be committed to the public repository")
        for k in ("source_copy_sha256", "original_page_text_sha256", "corrected_page_text_sha256"):
            if not (isinstance(e[k], str) and _SHA.fullmatch(e[k])):
                out.append(f"{w}: {k} must be lower-case 64-hex")
        if not (isinstance(e["page"], int) and not isinstance(e["page"], bool) and e["page"] >= 1):
            out.append(f"{w}: page must be a positive integer")
        if not isinstance(e["corrected_text"], str):
            out.append(f"{w}: corrected_text must be a string")
        else:
            if _sha(e["corrected_text"]) != e["corrected_page_text_sha256"]:
                out.append(f"{w}: corrected_text does not hash to corrected_page_text_sha256")
            if _MARK.search(e["corrected_text"]):
                out.append(f"{w}: corrected_text must not contain a page marker")
            if e["corrected_page_text_sha256"] == e["original_page_text_sha256"]:
                out.append(f"{w}: corrected text equals the original")
        if e["method"] not in METHODS:
            out.append(f"{w}: method must be one of {sorted(METHODS)}")
        if e["verification"] not in VERIFICATIONS:
            out.append(f"{w}: verification must be one of {sorted(VERIFICATIONS)}")
        a = e["approval"]
        if not (isinstance(a, dict) and set(a) == {"state", "by", "date", "basis"} and a.get("state") in STATES
                and all(isinstance(a.get(k), str) and a[k].strip() for k in ("by", "date", "basis"))):
            out.append(f"{w}: approval must be {{state (APPROVED|PROPOSED|EXPERIMENT), by, date, basis}}")
        if isinstance(a, dict) and a.get("state") == "APPROVED" and e["verification"] == UNVERIFIED:
            out.append(f"{w}: an approved correction needs independent verification against the page image")
        if not (e["supersedes"] is None or isinstance(e["supersedes"], str)):
            out.append(f"{w}: supersedes must be a correction_id or null")
        if not isinstance(e["discrepancies"], list):
            out.append(f"{w}: discrepancies must be a list")
    for i, e in enumerate(ents):
        if isinstance(e, dict) and isinstance(e.get("supersedes"), str) and e["supersedes"] not in ids:
            out.append(f"entries[{i}]: supersedes an unknown correction_id")
    if not out:
        superseded = {e["supersedes"] for e in ents if e["supersedes"] and e["approval"]["state"] == "APPROVED"}
        for e in ents:
            if e["correction_id"] in superseded or e["approval"]["state"] == "PROPOSED":
                continue
            k = (e["doc_id"], e["source_copy_sha256"], e["page"])
            if k in live_pages:
                out.append(f"{e['correction_id']}: a second live correction for {e['doc_id']} p{e['page']} (supersede the first)")
            live_pages.add(k)
    return out


def experimental(spec: dict) -> bool:
    """An isolated development measurement build: development signing and a release_id marked -exp-."""
    rel = spec.get("release") or {}
    return rel.get("signing_mode") == "DEVELOPMENT" and EXPERIMENT_MARK in str(rel.get("release_id") or "")


def parse(data: bytes, stage: str = "S0", experiment: bool = False) -> CorrectionRegister:
    try:
        reg = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BuildRefused("BUILD_TEXT_CORRECTIONS", f"text-correction register unreadable: {type(exc).__name__}", stage)
    bad = issues(reg)
    if bad:
        raise BuildRefused("BUILD_TEXT_CORRECTIONS", bad[0], stage, [{"message": m} for m in bad])
    if not experiment and any(e["approval"]["state"] == EXPERIMENT for e in reg["entries"]):
        raise BuildRefused("BUILD_TEXT_CORRECTIONS", "the register holds EXPERIMENT entries: accepted only by an isolated "
                           f"development build (signing_mode DEVELOPMENT, release_id containing {EXPERIMENT_MARK})", stage)
    return CorrectionRegister(reg, hashlib.sha256(data).hexdigest(), experiment)


def pin(spec: dict) -> str | None:
    """The pinned register sha256, or None when the spec does not name the tool. Naming the tool without a pin refuses."""
    for t in spec["inputs"]["tools"]:
        if t["name"] == TOOL:
            p = t.get("config_sha256")
            if not (isinstance(p, str) and _SHA.fullmatch(p)):
                raise BuildRefused("BUILD_INPUT_UNPINNED", f"the spec names {TOOL} without a config_sha256 pin", "S0")
            return p
    return None


def load_pinned(spec: dict, repo: Path, stage: str = "S0") -> CorrectionRegister | None:
    p = pin(spec)
    if p is None:
        return None
    f = Path(repo) / CONFIG[1]
    if not f.is_file():
        raise BuildRefused("BUILD_INPUT_MISSING", f"the spec pins {TOOL}; committed input {CONFIG[1]} missing", stage)
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != p:
        raise BuildRefused("BUILD_PIN_MISMATCH", f"text-correction register does not hash to the spec pin (tool {TOOL})", stage)
    return parse(data, stage, experimental(spec))


# PD-EXP-01 (owner, 18 Dec 2026): in an isolated -exp- development build only, EXPERIMENT corrections may be applied to a
# C16-governed copy whose served text is exactly its G06-verified derivative. The corrected derived record names that
# derivative (C16_EXPERIMENT_G06) and is marked EXPERIMENT_UNVERIFIED; every G06 gate (S4, S5, site importer, application
# load) accepts the corrected text in place of the derivative only for a -exp- release imported in development mode, and
# the application never offers it as a quotation. The admission, its G06 receipt and the identity are not changed.
C16_EXPERIMENT_TOOL = "c16_experiment"
C16_EXPERIMENT_G06_TOOL = "c16_experiment_g06"
C16_EXPERIMENT_VALUE = "EXPERIMENT_UNVERIFIED"


def c16_experiment_g06(derived: dict) -> str | None:
    """The G06 derivative an EXPERIMENT_UNVERIFIED corrected record replaces (None for any other record)."""
    tools = (derived.get("pipeline") or {}).get("tools") or {}
    g = tools.get(C16_EXPERIMENT_G06_TOOL)
    return g if tools.get(C16_EXPERIMENT_TOOL) == C16_EXPERIMENT_VALUE and isinstance(g, str) and _SHA.fullmatch(g) else None


def mark_c16_experiment(derived: dict, g06_derivative: str) -> None:
    """PD-EXP-01: marks a corrected C16-governed record (discovery only: never quoted, never verified evidence)."""
    derived["quoting_permitted"] = False
    derived["evidence_fidelity"] = "AUTOMATED_CANDIDATE_NOT_VERIFIED"
    tools = derived["pipeline"].setdefault("tools", {})
    tools[C16_EXPERIMENT_TOOL] = C16_EXPERIMENT_VALUE
    tools[C16_EXPERIMENT_G06_TOOL] = g06_derivative


def mark_pages(derived: dict, applied: list[dict], register_sha: str) -> None:
    """Records the applied corrections on the derived record within the v1 contract: the page's ocr_engine names TC-1
    (the method field keeps the extraction method), and pipeline.tools names the register."""
    pages = {a["page"] for a in applied}
    for p in derived["pages"]:
        if p["page"] in pages:
            p["ocr_engine"] = PAGE_ENGINE
    derived["pipeline"].setdefault("tools", {})["text_corrections"] = f"TC-1 {register_sha[:12]} {len(pages)} pages"
