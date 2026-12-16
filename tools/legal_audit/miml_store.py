#!/usr/bin/env python3
"""MIML private text store (roadmap C4 / M1; PROPOSED design, see
docs/architecture/decisions/ADR-PROPOSED-MIML-PRIVATE-TEXT-STORE.md).

A content-addressed store for the eight Manual of Military Law files and their derived text renditions.

* The store root must be OUTSIDE every Git working tree. It is taken from --root or the
  MIMAMSA_MIML_STORE environment variable; there is no default, so nothing is ever written by accident.
* Objects are addressed by the SHA-256 of their exact bytes: ``objects/<aa>/<sha256>``. Objects are
  written once (temp file, fsync, rename) and never overwritten; every read re-hashes the bytes.
* All metadata (admissions, state changes) goes to an append-only ledger ``ledger/events.jsonl``. The
  ledger holds hashes, ids, named states and references only; long strings are refused so that wording
  cannot drift into it.
* Text is returned only through ``read_text`` with a role and a purpose; the default publication mode
  is LOCATOR_ONLY, under which no display or model-context read succeeds for any role. Text modes need a
  recorded owner decision reference. Nothing in this module can raise edition authentication,
  authenticity or legal review above their defaults.
* Nothing here prints, logs or puts in an exception message any stored content. Command-line output is
  counts, hashes and named states only.

Standard library only (no new dependency).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Iterable, Iterator

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_REL = "legal_knowledge/manual_sources/MML_Originals_Manifest.csv"
RECEIPT_REL = "legal_knowledge/manual_sources/UPLOAD_RECEIPT_2026-11-22.md"
DERIVED_MANIFEST_REL = "legal_knowledge/audit_work/PILOT-01/mml_derived_manifest.json"
EDITION_STATUS_REL = "legal_knowledge/audit_work/WS-C-MML/mml_edition_status.csv"
ACCESS_EVIDENCE_REL = "legal_knowledge/audit_work/V3-FABLE/M_manual/ACCESS_MARKING_EVIDENCE.md"
EXTRACT_TOOL_REL = "tools/legal_audit/mml_extract.py"
SCHEMA_REL = "schema/miml/manual_metadata.schema.json"
SCHEMA_VERSION = "miml-1.0.0"
STORE_FORMAT = "miml-private-store-1"
STORE_ENV = "MIMAMSA_MIML_STORE"
HF_DATASET_PATH = "legal_knowledge/manual_sources/originals/"
MAX_LEDGER_STRING = 200
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

# Four works in eight files (MANUAL_INCORPORATION_STRATEGY.md, section 1).
WORK_BY_FILE = {
    "MML 1.doc": "mml-work-part1",
    "MML 2.pdf": "mml-work-annotated-typeset",
    "MML vol 2(AA).doc.doc": "mml-work-annotated-transcription",
    "MML vol 2(AA).pdf": "mml-work-annotated-transcription",
    "MML vol 2(AR).doc-1.doc": "mml-work-annotated-transcription",
    "MML vol 2(AR).doc.doc": "mml-work-annotated-transcription",
    "MML vol 3.doc.doc": "mml-work-vol3",
    "MML vol 3.pdf.pdf": "mml-work-vol3",
}
EDITION_ROW_BY_FILE = {name: f"ES-0{i}" for i, name in enumerate(WORK_BY_FILE, 1)}


# ---------------------------------------------------------------- errors (messages never carry content)
class StoreRefused(Exception):
    """The requested store location or operation is not allowed."""


class IntegrityError(Exception):
    """Stored bytes do not hash to their address."""


class ManifestMismatch(Exception):
    """An original is missing from, or differs from, the committed manifest. Admission stops."""


class AccessDenied(Exception):
    """Text read refused by the publication/role/purpose gate."""


class StateRefused(Exception):
    """A state change that this module may not make (e.g. raising authentication without a decision)."""


# ---------------------------------------------------------------- access model
class Role(str, Enum):
    ADMIN = "ADMIN"
    USER = "USER"


class Purpose(str, Enum):
    LOCAL_BUILD = "LOCAL_BUILD"            # private index build / extraction on the build or offline machine
    DISPLAY = "DISPLAY"                    # show wording to a person in the app
    LOCAL_MODEL_CONTEXT = "LOCAL_MODEL_CONTEXT"  # put wording in a LOCAL model's per-session context


class Publication(str, Enum):
    LOCATOR_ONLY = "LOCATOR_ONLY"
    TEXT_ADMIN = "TEXT_ADMIN"
    TEXT_ALL_USERS = "TEXT_ALL_USERS"
    WITHDRAWN = "WITHDRAWN"


def may_read_text(role: Role, purpose: Purpose, publication: Publication) -> tuple[bool, str]:
    """Pure decision function. Returns (allowed, reason-code). Reason codes contain no content."""
    role, purpose, publication = Role(role), Purpose(purpose), Publication(publication)
    if publication is Publication.WITHDRAWN:
        return False, "WITHDRAWN"
    if purpose is Purpose.LOCAL_BUILD:
        # Building the private manual index is an Admin-run job; its output stays in private storage.
        return (role is Role.ADMIN), ("OK_LOCAL_BUILD" if role is Role.ADMIN else "BUILD_REQUIRES_ADMIN")
    if publication is Publication.LOCATOR_ONLY:
        return False, "LOCATOR_ONLY"
    if publication is Publication.TEXT_ADMIN:
        return (role is Role.ADMIN), ("OK_TEXT_ADMIN" if role is Role.ADMIN else "TEXT_ADMIN_ONLY")
    return True, "OK_TEXT_ALL_USERS"


# ---------------------------------------------------------------- helpers
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text_lf(p: Path) -> str:
    """SHA-256 of a committed text file with CRLF normalised to LF, so the value matches the Git blob on every
    platform (core.autocrlf rewrites LF to CRLF on Windows checkouts)."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def git_root_of(p: Path) -> Path | None:
    """Nearest ancestor (or self) that contains a .git entry, else None."""
    p = p.resolve()
    for cand in (p, *p.parents):
        if (cand / ".git").exists():
            return cand
    return None


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_manifest(path: Path | None = None) -> dict[str, dict]:
    path = path or (ROOT / MANIFEST_REL)
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["filename"]: r for r in csv.DictReader(fh)}


def _check_ledger_values(obj, where="event"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            _check_ledger_values(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_ledger_values(v, f"{where}[{i}]")
    elif isinstance(obj, str) and len(obj) > MAX_LEDGER_STRING:
        raise StoreRefused(f"ledger value too long at {where} ({len(obj)} chars); the ledger holds metadata only")


# ---------------------------------------------------------------- the store
@dataclass(frozen=True)
class AdmittedObject:
    sha256: str
    size: int


class PrivateTextStore:
    """Content-addressed private store. See module docstring."""

    def __init__(self, root: Path | str, *, create: bool = False):
        root = Path(root).expanduser().resolve()
        g = git_root_of(root)
        if g is not None:
            raise StoreRefused("store root is inside a Git working tree; manual text must stay outside every repository")
        try:
            root.relative_to(ROOT.resolve())
            raise StoreRefused("store root is inside the project repository")
        except ValueError:
            pass
        marker = root / "STORE.json"
        if not marker.exists():
            if not create:
                raise StoreRefused("no store at this root (use create=True / the 'init' command)")
            root.mkdir(parents=True, exist_ok=True)
            for sub in ("objects", "ledger", "tmp"):
                (root / sub).mkdir(exist_ok=True)
            marker.write_text(json.dumps({"format": STORE_FORMAT, "schema_version": SCHEMA_VERSION,
                                          "created_at": now_iso()}, indent=2) + "\n", encoding="utf-8")
            self._restrict(root, directory=True)
        else:
            fmt = json.loads(marker.read_text(encoding="utf-8")).get("format")
            if fmt != STORE_FORMAT:
                raise StoreRefused("unknown store format")
        self.root = root

    # -- permissions: owner-only on POSIX. On Windows the ADR requires an ACL (icacls) applied by the
    #    operator and an encrypted volume; Python cannot portably set Windows ACLs without new dependencies.
    @staticmethod
    def _restrict(p: Path, *, directory: bool):
        if os.name == "posix":
            os.chmod(p, 0o700 if directory else 0o400)

    def _obj_path(self, sha: str) -> Path:
        if not SHA_RE.match(sha):
            raise StoreRefused("not a lowercase sha256")
        return self.root / "objects" / sha[:2] / sha

    def has(self, sha: str) -> bool:
        return self._obj_path(sha).is_file()

    def put_bytes(self, data: bytes) -> AdmittedObject:
        sha = sha256_bytes(data)
        dst = self._obj_path(sha)
        if dst.exists():
            self._read_verified(sha)  # existing object must still be intact; never overwrite
            return AdmittedObject(sha, len(data))
        dst.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.root / "tmp", prefix=".put-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            if sha256_file(Path(tmp)) != sha:
                raise IntegrityError(f"write verification failed for {sha[:12]}")
            os.replace(tmp, dst)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        self._restrict(dst, directory=False)
        return AdmittedObject(sha, len(data))

    def _read_verified(self, sha: str) -> bytes:
        p = self._obj_path(sha)
        if not p.is_file():
            raise KeyError(f"object {sha[:12]} not in store")
        data = p.read_bytes()
        if sha256_bytes(data) != sha:
            raise IntegrityError(f"object {sha[:12]} fails its hash; withheld")
        return data

    def verify_all(self) -> dict:
        ok, bad = 0, []
        for p in sorted((self.root / "objects").glob("*/*")):
            try:
                self._read_verified(p.name)
                ok += 1
            except (IntegrityError, StoreRefused):
                bad.append(p.name)
        return {"objects_ok": ok, "objects_bad": bad}

    # -- ledger (append-only metadata)
    def append_event(self, event: dict) -> dict:
        _check_ledger_values(event)
        event = {"event_id": "mml-ev-" + uuid.uuid4().hex[:16], "at": now_iso(), **event}
        with (self.root / "ledger" / "events.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return event

    def events(self) -> Iterator[dict]:
        p = self.root / "ledger" / "events.jsonl"
        if p.exists():
            with p.open(encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        yield json.loads(line)

    def renditions(self) -> dict[str, dict]:
        """rendition_id -> {'original_sha256', 'derived_sha256' (or None)} from admission events."""
        out: dict[str, dict] = {}
        for e in self.events():
            if e.get("kind") == "ADMIT_ORIGINAL":
                out.setdefault(e["rendition_id"], {"original_sha256": e["sha256"], "derived_sha256": None,
                                                   "filename": e.get("filename"), "derivation": None})
            elif e.get("kind") == "ADMIT_DERIVED":
                out[e["rendition_id"]]["derived_sha256"] = e["sha256"]
                out[e["rendition_id"]]["derivation"] = e.get("derivation", "PINNED_TOOLCHAIN")
        return out

    def state(self, subject_id: str, axis: str, default: str) -> str:
        val = default
        for e in self.events():
            if e.get("kind") == "STATE" and e.get("subject_id") == subject_id and e.get("axis") == axis:
                val = e["value"]
        return val

    def publication(self, rendition_id: str) -> Publication:
        if self.state("mml-layer", "publication", "LOCATOR_ONLY") == "WITHDRAWN":
            return Publication.WITHDRAWN  # whole-layer withdrawal wins over any per-rendition mode
        return Publication(self.state(rendition_id, "publication", "LOCATOR_ONLY"))

    # -- state changes this module may make
    RAISE_FORBIDDEN_AXES = {"edition_authentication", "authenticity_state", "legal_review"}

    def set_state(self, subject_id: str, axis: str, value: str, *, role: str, decision_ref: str | None = None,
                  evidence_ref: str | None = None) -> dict:
        if axis in self.RAISE_FORBIDDEN_AXES and value not in ("NONE", "UNVERIFIED", "EVIDENCE_RECORDED_NOT_AUTHENTICATED"):
            raise StateRefused(f"{axis} cannot be raised by this tool; only a recorded owner or Legal Reviewer act can")
        if re.search(r"(?i)current|in_force", value):
            raise StateRefused("no 'current' state exists")
        if axis == "publication":
            Publication(value)
            if value in (Publication.TEXT_ADMIN.value, Publication.TEXT_ALL_USERS.value) and not decision_ref:
                raise StateRefused("text publication needs a recorded owner access decision reference")
            if role != Role.ADMIN.value:
                raise StateRefused("only Admin changes publication")
        return self.append_event({"kind": "STATE", "subject_id": subject_id, "axis": axis, "value": value,
                                  "set_by_role": role, "decision_ref": decision_ref, "evidence_ref": evidence_ref})

    def withdraw_layer(self, *, role: str = "ADMIN", evidence_ref: str | None = None) -> dict:
        """One action withdraws the whole manual layer (directive §9)."""
        return self.set_state("mml-layer", "publication", "WITHDRAWN", role=role, evidence_ref=evidence_ref)

    # -- the only text read path
    def read_text(self, rendition_id: str, *, role: Role | str, purpose: Purpose | str) -> str:
        allowed, reason = may_read_text(Role(role), Purpose(purpose), self.publication(rendition_id))
        if not allowed:
            raise AccessDenied(f"{rendition_id}: {reason}")
        r = self.renditions().get(rendition_id)
        if not r or not r["derived_sha256"]:
            raise KeyError(f"{rendition_id}: no derived text admitted")
        return self._read_verified(r["derived_sha256"]).decode("utf-8")


# ---------------------------------------------------------------- metadata records
def rendition_id_for(sha: str) -> str:
    return "mml-rend-" + sha[:12]


def build_rendition_record(*, filename: str, sha: str, size: int, manifest_sha: str, admitted_from: str,
                           admitted_at: str | None, pages: int | None = None, lines: int | None = None,
                           derived: dict | None = None, pinned_commit: str | None = None) -> dict:
    """Metadata record with every state at its conservative default. No wording."""
    fmt = "PDF" if filename.lower().endswith(".pdf") else "DOC"
    admitted = admitted_from != "NOT_YET_ADMITTED"
    return {
        "schema_version": SCHEMA_VERSION,
        "record_kind": "manual_rendition",
        "rendition_id": rendition_id_for(sha),
        "work_id": WORK_BY_FILE.get(filename, "mml-work-vol3" if "vol 3" in filename else "mml-work-annotated-transcription"),
        "filename_as_supplied": filename,
        "format": fmt,
        "bytes": size,
        "pages": pages if fmt == "PDF" else None,
        "lines": lines if fmt == "DOC" else None,
        "source": {"sha256": sha, "manifest_path": MANIFEST_REL, "manifest_sha256": manifest_sha},
        "acquisition": {
            "source_class": "manual_user_upload",
            "carrier_provenance": "USER_SUPPLIED",
            "receipt_ref": RECEIPT_REL,
            "preserved_copy": {"location_class": "HF_PRIVATE_DATASET", "dataset_path": HF_DATASET_PATH + filename,
                               "pinned_commit": pinned_commit},
            "admitted_from": admitted_from,
            "admitted_at": admitted_at if admitted else None,
            "admitted_by_role": "ADMIN" if admitted else None,
            "integrity_check": "MANIFEST_MATCH" if admitted else "NOT_CHECKED",
        },
        "authority": {"document_authority": "UNVERIFIED_MANUAL", "review_status": "UNVERIFIED",
                      "copy_fidelity": "HASH_ONLY" if admitted else "NOT_CHECKED",
                      "amendment_chain_status": "NOT_CHECKED", "legal_review": "NONE",
                      "may_support_statement_of_law": False},
        "edition": {"edition_as_shown": None, "edition_authentication": "NONE", "decision_ref": None,
                    "evidence_ref": f"{EDITION_STATUS_REL}#{EDITION_ROW_BY_FILE[filename]}" if filename in EDITION_ROW_BY_FILE else None},
        "verification": {"authenticity_state": "UNVERIFIED", "decision_ref": None},
        "access": {"access_marking": "NOT_YET_ASSESSED", "marking_observed_60": None, "restricted_register": "NOT_DECIDED",
                   "decision_ref": None, "evidence_ref": ACCESS_EVIDENCE_REL},
        "publication": {"mode": "LOCATOR_ONLY", "decision_ref": None},
        "derived": derived,
        "provenance_refs": [MANIFEST_REL, RECEIPT_REL, DERIVED_MANIFEST_REL, EDITION_STATUS_REL],
    }


def check_rendition_invariants(rec: dict) -> list[str]:
    """Stdlib check of the safety-critical schema rules (used where jsonschema is unavailable)."""
    errs = []
    a = rec.get("authority", {})
    if a.get("document_authority") != "UNVERIFIED_MANUAL":
        errs.append("document_authority must be UNVERIFIED_MANUAL")
    if a.get("may_support_statement_of_law") is not False:
        errs.append("a manual can never support a statement of law")
    if a.get("legal_review") != "NONE":
        errs.append("legal_review must be NONE")
    e = rec.get("edition", {})
    if e.get("edition_authentication") != "NONE" and not e.get("decision_ref"):
        errs.append("edition authentication above NONE needs a decision_ref")
    v = rec.get("verification", {})
    if v.get("authenticity_state") == "AUTHENTICATED_BY_RECORDED_DECISION" and not v.get("decision_ref"):
        errs.append("authenticated state needs a decision_ref")
    p = rec.get("publication", {})
    if p.get("mode") in ("TEXT_ADMIN", "TEXT_ALL_USERS") and not p.get("decision_ref"):
        errs.append("text publication needs a decision_ref")
    if not SHA_RE.match(rec.get("source", {}).get("sha256", "")):
        errs.append("source.sha256 malformed")

    def walk(o, path):
        if isinstance(o, dict):
            for k, val in o.items():
                walk(val, f"{path}.{k}")
        elif isinstance(o, list):
            for i, val in enumerate(o):
                walk(val, f"{path}[{i}]")
        elif isinstance(o, str):
            if len(o) > MAX_LEDGER_STRING:
                errs.append(f"{path}: string too long for a metadata record")
            if re.match(r"^([A-Za-z]:[\\/]|/(home|Users|mnt|e|c)/)", o):
                errs.append(f"{path}: local absolute path")
    walk(rec, "$")
    return errs


# ---------------------------------------------------------------- admission
def admit_originals(store: PrivateTextStore, originals_dir: Path, *, manifest_path: Path | None = None,
                    admitted_from: str = "LOCAL_AUTHORISED_COPY", pinned_commit: str | None = None,
                    expected_names: Iterable[str] | None = None) -> list[dict]:
    """A1/A2: verify EVERY original against the manifest first (stop on any mismatch), then store bytes and
    append one admission event per file. Returns metadata records (no wording)."""
    manifest_path = manifest_path or (ROOT / MANIFEST_REL)
    rows = load_manifest(manifest_path)
    names = list(expected_names) if expected_names is not None else list(rows)
    manifest_sha = sha256_text_lf(manifest_path)
    checked = []
    for name in names:
        if name not in rows:
            raise ManifestMismatch(f"{name}: not in manifest")
        src = Path(originals_dir) / name
        if not src.is_file():
            raise ManifestMismatch(f"{name}: missing")
        got = sha256_file(src)
        if got != rows[name]["sha256"]:
            raise ManifestMismatch(f"{name}: sha256 {got[:12]} != manifest {rows[name]['sha256'][:12]}")
        checked.append((name, src))
    records = []
    for name, src in checked:
        obj = store.put_bytes(src.read_bytes())
        at = now_iso()
        rec = build_rendition_record(filename=name, sha=obj.sha256, size=obj.size, manifest_sha=manifest_sha,
                                     admitted_from=admitted_from, admitted_at=at, pinned_commit=pinned_commit)
        errs = check_rendition_invariants(rec)
        if errs:
            raise StoreRefused("; ".join(errs))
        store.append_event({"kind": "ADMIT_ORIGINAL", "rendition_id": rec["rendition_id"], "sha256": obj.sha256,
                            "bytes": obj.size, "filename": name, "admitted_from": admitted_from,
                            "manifest_sha256": manifest_sha, "set_by_role": "ADMIN"})
        records.append(rec)
    return records


def admit_derived(store: PrivateTextStore, rendition_id: str, derived_path: Path, *, tool_versions: dict,
                  locator_format: str) -> str:
    """A3: store a derived text rendition produced by the pinned toolchain. Returns its sha256."""
    if rendition_id not in store.renditions():
        raise StoreRefused(f"{rendition_id}: original not admitted")
    if git_root_of(Path(derived_path)) is not None:
        raise StoreRefused("derived text must not come from inside a Git working tree")
    data = Path(derived_path).read_bytes()
    data.decode("utf-8")  # must be UTF-8 (isolated-profile baseline)
    obj = store.put_bytes(data)
    store.append_event({"kind": "ADMIT_DERIVED", "rendition_id": rendition_id, "sha256": obj.sha256, "bytes": obj.size,
                        "locator_format": locator_format, "tool": EXTRACT_TOOL_REL, "tool_versions": tool_versions,
                        "set_by_role": "ADMIN"})
    return obj.sha256


LOCAL_DERIVATION = "LOCAL_EXTRACTION_UNPINNED"


def _tool_version(cmd: list[str]) -> str | None:
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    except FileNotFoundError:
        return None
    lines = [l.strip() for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    return lines[0][:80] if lines else None


def extract_local_derived(store: PrivateTextStore, rendition_id: str) -> str:
    """Derive text from the STORED original (not from any outside copy) with the tools available on this machine:
    ``pdftotext -layout`` for PDF and ``antiword -w 0`` for DOC. Working files live only in the store's tmp folder
    and are removed afterwards. Tool output (stderr) is discarded, never logged. The derivation is recorded as
    LOCAL_EXTRACTION_UNPINNED: its locators are NOT guaranteed to match the committed PILOT-01 indices, which
    need the pinned toolchain (pdftotext 24.02 + LibreOffice) of MML_REPRODUCIBILITY.md."""
    import subprocess
    r = store.renditions().get(rendition_id)
    if not r:
        raise StoreRefused(f"{rendition_id}: original not admitted")
    data = store._read_verified(r["original_sha256"])
    is_pdf = (r.get("filename") or "").lower().endswith(".pdf") or data[:5] == b"%PDF-"
    fd, src = tempfile.mkstemp(dir=store.root / "tmp", suffix=".pdf" if is_pdf else ".doc")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        cmd = ["pdftotext", "-layout", "-enc", "UTF-8", src, "-"] if is_pdf else ["antiword", "-w", "0", "-m", "UTF-8.txt", src]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode != 0 or not res.stdout:
            raise StoreRefused(f"{rendition_id}: extraction failed (exit {res.returncode}); tool output withheld")
        text = res.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    finally:
        os.unlink(src)
    obj = store.put_bytes(text.encode("utf-8"))
    tool = "pdftotext" if is_pdf else "antiword"
    store.append_event({"kind": "ADMIT_DERIVED", "rendition_id": rendition_id, "sha256": obj.sha256, "bytes": obj.size,
                        "derivation": LOCAL_DERIVATION, "locator_format": "PDF_FORMFEED_PAGES" if is_pdf else "DOC_PLAIN_LINES",
                        "tool": "pdftotext -layout -enc UTF-8" if is_pdf else "antiword -w 0 -m UTF-8.txt",
                        "tool_versions": {tool: _tool_version(["pdftotext", "-v"]) if is_pdf
                                          else "antiword (binary reports no version)"},
                        "set_by_role": "ADMIN"})
    return obj.sha256


def restrict_windows_acl(root: Path) -> list[str]:
    """Owner-only ACL on Windows: remove inherited entries and grant full control to the current account and
    SYSTEM (for backup) only. Returns the icacls arguments used (account names are not echoed)."""
    import subprocess
    if os.name != "nt":
        raise StoreRefused("Windows ACL restriction is only available on Windows")
    # The current account by SID (a display name can resolve to a different principal; seen in testing).
    who = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace")
    sid = who.stdout.strip().rsplit(",", 1)[-1].strip('"') if who.returncode == 0 else ""
    if not sid.startswith("S-1-"):
        raise StoreRefused("could not determine the current account SID")
    steps = [
        # 1. grant first (so removing inheritance can never lock the owner out); container+object inherit
        [str(root), "/grant:r", f"*{sid}:(OI)(CI)F", "/grant:r", "*S-1-5-18:(OI)(CI)F", "/Q"],
        # 2. drop inherited entries on the root only
        [str(root), "/inheritance:r", "/Q"],
        # 3. children carry no explicit entries: they inherit exactly the root's two entries
        [str(root / "*"), "/reset", "/T", "/C", "/Q"],
    ]
    for s in steps:
        res = subprocess.run(["icacls", *s], capture_output=True, text=True, errors="replace")
        if res.returncode != 0 and s[1] != "/reset":
            raise StoreRefused(f"icacls failed (exit {res.returncode})")
    (root / "STORE.json").read_bytes()  # the owner must still be able to read the store
    return ["grant <current account SID>:(OI)(CI)F and SYSTEM:(OI)(CI)F", "/inheritance:r on root", "children /reset (inherit)"]


def committed_records(manifest_path: Path | None = None, derived_manifest_path: Path | None = None) -> list[dict]:
    """Metadata records compiled ONLY from already-committed registers (no file is read). admitted_from is
    NOT_YET_ADMITTED; the derived block repeats the PILOT-01 derived manifest."""
    manifest_path = manifest_path or (ROOT / MANIFEST_REL)
    derived_manifest_path = derived_manifest_path or (ROOT / DERIVED_MANIFEST_REL)
    rows = load_manifest(manifest_path)
    dm = json.loads(derived_manifest_path.read_text(encoding="utf-8"))
    by_orig = {f["original"]: f for f in dm["files"]}
    msha = sha256_text_lf(manifest_path)
    out = []
    for name, r in rows.items():
        d = by_orig.get(name)
        derived = None
        if d and d["original_sha256"] == r["sha256"]:
            derived = {"derived_sha256": d["derived_sha256"], "locator_format": "PDF_PAGE" if d["kind"] == "pdf" else "DOC_LINE",
                       "tool": dm["tool"], "tool_versions": dm["tool_versions"], "derived_manifest_ref": DERIVED_MANIFEST_REL}
        rec = build_rendition_record(filename=name, sha=r["sha256"], size=int(r["bytes"]), manifest_sha=msha,
                                     admitted_from="NOT_YET_ADMITTED", admitted_at=None,
                                     pages=d.get("pages") if d else None, lines=d.get("lines") if d else None, derived=derived)
        out.append(rec)
    return out


# ---------------------------------------------------------------- CLI (prints counts, hashes, states only)
def _root(a) -> Path:
    r = a.root or os.environ.get(STORE_ENV)
    if not r:
        raise SystemExit(f"no store root: pass --root or set {STORE_ENV}")
    return Path(r)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help=f"store root outside every Git tree (or env {STORE_ENV})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    it = sub.add_parser("init")
    it.add_argument("--restrict-acl", action="store_true", help="Windows: owner-only ACL (current account + SYSTEM)")
    sub.add_parser("extract-derived", help="derive text from the stored originals with local tools (unpinned)")
    ad = sub.add_parser("admit", help="verify all originals against the manifest, then admit them")
    ad.add_argument("--originals", type=Path, required=True)
    ad.add_argument("--admitted-from", default="LOCAL_AUTHORISED_COPY", choices=["PINNED_DATASET_COMMIT", "LOCAL_AUTHORISED_COPY"])
    ad.add_argument("--pinned-commit", default=None)
    ad.add_argument("--records-out", type=Path, help="write metadata records (no wording) here")
    dv = sub.add_parser("admit-derived")
    dv.add_argument("--derived-dir", type=Path, required=True, help="output folder of mml_extract.py (outside Git)")
    dv.add_argument("--derived-manifest", type=Path, default=ROOT / DERIVED_MANIFEST_REL)
    sub.add_parser("verify", help="re-hash every object; report N of 8 manifest originals present")
    rc = sub.add_parser("committed-records", help="compile metadata records from committed registers only")
    rc.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)

    if a.cmd == "committed-records":
        recs = committed_records()
        a.out.write_text(json.dumps(recs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"records": len(recs), "out": a.out.name}))
        return 0
    store = PrivateTextStore(_root(a), create=(a.cmd == "init"))
    if a.cmd == "init":
        acl = restrict_windows_acl(store.root) if a.restrict_acl else None
        print(json.dumps({"store": "initialised", "format": STORE_FORMAT, "acl": acl}))
        return 0
    if a.cmd == "extract-derived":
        done = {rid: extract_local_derived(store, rid)[:12] for rid in store.renditions()}
        print(json.dumps({"derived_admitted": len(done), "derived_sha12": done}))
        return 0
    if a.cmd == "admit":
        try:
            recs = admit_originals(store, a.originals, admitted_from=a.admitted_from, pinned_commit=a.pinned_commit)
        except ManifestMismatch as exc:
            print(f"STOPPED: {exc}", file=sys.stderr)
            return 1
        if a.records_out:  # metadata only; safe to commit after review
            a.records_out.write_text(json.dumps(recs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"admitted": len(recs), "hashes": [r["source"]["sha256"][:12] for r in recs]}))
        return 0
    if a.cmd == "admit-derived":
        dm = json.loads(a.derived_manifest.read_text(encoding="utf-8"))
        rid = {r["original_sha256"]: rid for rid, r in store.renditions().items()}
        n = 0
        for f in dm["files"]:
            p = a.derived_dir / f["derived"]
            if sha256_file(p) != f["derived_sha256"]:
                print(f"MISMATCH derived {f['derived_sha256'][:12]} (re-run mml_extract.py --verify)", file=sys.stderr)
                return 3
            admit_derived(store, rid[f["original_sha256"]], p, tool_versions=dm["tool_versions"],
                          locator_format="PDF_PAGE" if f["kind"] == "pdf" else "DOC_LINE")
            n += 1
        print(json.dumps({"derived_admitted": n}))
        return 0
    if a.cmd == "verify":
        res = store.verify_all()
        want = {r["sha256"] for r in load_manifest().values()}
        present = {r["original_sha256"] for r in store.renditions().values()} & want
        print(json.dumps({"objects_ok": res["objects_ok"], "objects_bad": len(res["objects_bad"]),
                          "manifest_originals_admitted": f"{len(present)} of {len(want)}"}))
        return 0 if not res["objects_bad"] and len(present) == len(want) else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
