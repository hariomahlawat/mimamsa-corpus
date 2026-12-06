"""Release bundle validation. Read-only and fail-closed: any error rejects the whole bundle.

Order (mirrors the offline importer, Security and Deployment Architecture §8.2):
  1 signature over the exact SHA256SUMS bytes, against the pinned trust list (purpose 'release'); nothing else in the
    bundle is read or parsed before this succeeds
  2 every checksum, every path (Windows and POSIX hazards, case collisions, links/reparse points); stop on failure
  3 manifest (duplicate keys rejected), schema, signer identity, compatibility, downgrade/replay, ledger pin
  4 restricted-material register
  5 every record against its schema and semantic rules, with bundle-wide cross-references
  6 cross-record consistency
Production mode (default) requires a trust list and refuses development keys. Development mode accepts a bare
trusted public key, dev- key ids and (with allow_unsigned_dev) an unsigned bundle.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import MappingProxyType

from . import CONTRACT_MAJOR
from .issues import Issue, ValidatedSnapshot, ValidationReport
from .paths import case_collisions, is_link_or_reparse, path_hazard
from .restricted import RestrictedConfigError, RestrictedRegister, load_register
from .rules import RESERVED_PATH_PREFIXES, BundleContext, record_issues, schema_issues
from .trust import TrustList, TrustedKey, fingerprint, verify_detached

SUMS = "SHA256SUMS"
SIG = "SHA256SUMS.sig"
MANIFEST = "RELEASE.json"
CHANGES = "CHANGES.json"
KIND_FOR_FILE = {
    "documents_jsonl": "document", "derived_text_jsonl": "derived_text", "candidates_jsonl": "candidate",
    "reviewed_records_jsonl": "reviewed_record", "appointments_jsonl": "appointment_record",
    "approvals_jsonl": "approval_record", "publication_records_jsonl": "publication_record",
}
# Context records are loaded first so that documents and candidates can resolve their references.
LOAD_ORDER = ["appointment_record", "approval_record", "reviewed_record", "document", "derived_text", "candidate", "publication_record"]
_SUM_LINE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")
MAX_SUMS_BYTES = 16 * 1024 * 1024
MAX_LINE_BYTES = 1024 * 1024
MAX_RECORDS = 5_000_000


class DuplicateKeyError(ValueError):
    pass


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise DuplicateKeyError(f"duplicate key {k!r}")
        d[k] = v
    return d


def strict_loads(text: str):
    return json.loads(text, object_pairs_hook=_no_dupes)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def key_fingerprint(public_key_raw: bytes) -> str:
    return fingerprint(public_key_raw)


def parse_sums(text: str) -> tuple[dict[str, str], list[str]]:
    entries, bad = {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        m = _SUM_LINE.match(line)
        if not m:
            bad.append(f"line {n}")
            continue
        digest, rel = m.group(1), m.group(2)
        if rel in entries:
            bad.append(f"duplicate {rel}")
        entries[rel] = digest
    return entries, bad


def _signature_step(root: Path, sums_bytes: bytes, report: ValidationReport, *, trust_list: TrustList | None,
                    trusted_public_key: bytes | None, mode: str, allow_unsigned_dev: bool, today=None,
                    sig_out: list | None = None) -> TrustedKey | None | bool:
    """Returns the verifying key, True for an accepted unsigned dev bundle, or None on failure (already reported).
    sums_bytes is the single read of SHA256SUMS; the same bytes are later parsed (no time-of-check/time-of-use gap).
    sig_out, when given, receives the single read of the signature bytes that were verified."""
    sig_path = root / SIG
    if mode == "production":
        if trust_list is None:
            report.add(Issue("TRUST_LIST_REQUIRED", "production validation needs the pinned trust list", SIG))
            return None
        trust = trust_list
    else:
        if trust_list is not None:
            trust = trust_list
        elif trusted_public_key is not None:
            fp = fingerprint(trusted_public_key)
            trust = TrustList(0, (TrustedKey("dev-" + fp, trusted_public_key, "DEVELOPMENT", frozenset({"release"}), False),))
        elif allow_unsigned_dev:
            report.add(Issue("SIGNATURE_NOT_VERIFIED", "no trusted key supplied; development mode only", SIG, "warning"))
            return True
        else:
            report.add(Issue("SIGNATURE_NOT_VERIFIED", "a trusted key or trust list is required", SIG))
            return None
    if not sig_path.is_file():
        report.add(Issue("SIGNATURE_MISSING", "SHA256SUMS.sig absent", SIG))
        return None
    sig = sig_path.read_bytes()
    if sig_out is not None:
        sig_out.append(sig)
    signer = verify_detached(sums_bytes, sig, trust, "release", mode, today)
    if signer is None:
        # Distinguish a dev key presented in production, for a clear message.
        if mode == "production" and verify_detached(sums_bytes, sig, trust, "release", "development", today):
            report.add(Issue("SIGNATURE_DEV_KEY_IN_PRODUCTION", "bundle signed with a development key; refused in production", SIG))
        else:
            report.add(Issue("SIGNATURE_INVALID", "signature does not verify over SHA256SUMS with any trusted release key", SIG))
        return None
    report.signature_verified = True
    return signer


def validate_bundle(root: Path | str, *, trust_list: TrustList | None = None, trusted_public_key: bytes | None = None,
                    mode: str = "production", allow_unsigned_dev: bool = False,
                    register: RestrictedRegister | None = None, app_version: str | None = None,
                    current_release_sequence: int | None = None, rollback: bool = False,
                    trusted_ledger_head: str | None = None, today=None, record_store=None) -> ValidationReport:
    """current_release_sequence is mandatory in production (0 for a first installation) unless rollback=True.
    today is the site's trusted date for key validity. Importers should copy the bundle into a private, ACL'd folder
    before calling this, so the verified bytes cannot change underneath.

    record_store (C16 S4-02): a `recordstore.RecordStore`. Step 5 then streams the record files one line at a time and
    keeps the validated lines on disk instead of in memory; the issue list is identical (tests/test_s4_streaming.py runs
    both on every fixture). Without it, this function is the unchanged in-memory reference.

    C16-IR97-02: with record_store, a report that passed every check carries `report.snapshot`, the immutable
    `ValidatedSnapshot` of the exact SHA256SUMS, signature and RELEASE.json bytes that were checked. Consumers must use
    it (never a fresh read of the media) and check component files against its sums when they read them."""
    root = Path(root)
    report = ValidationReport()
    if mode not in ("production", "development"):
        report.add(Issue("MODE_INVALID", "mode must be production or development"))
        return report
    if allow_unsigned_dev and mode != "development":
        report.add(Issue("MODE_INVALID", "allow_unsigned_dev is only valid in development mode"))
        return report
    try:
        reg = register or load_register()
    except RestrictedConfigError as exc:
        report.add(Issue("RESTRICTED_CONFIG_MISSING", str(exc)))
        return report

    sums_path, manifest_path = root / SUMS, root / MANIFEST
    if not sums_path.is_file() or not manifest_path.is_file():
        report.add(Issue("BUNDLE_INCOMPLETE", "RELEASE.json and SHA256SUMS are both required"))
        return report
    if sums_path.stat().st_size > MAX_SUMS_BYTES:
        report.add(Issue("SUMS_TOO_LARGE", "SHA256SUMS exceeds size cap", SUMS))
        return report
    if mode == "production" and current_release_sequence is None and not rollback:
        report.add(Issue("RELEASE_SEQUENCE_REQUIRED", "production validation needs the active release_sequence (0 on first install) or the explicit rollback path"))
        return report
    sums_bytes = sums_path.read_bytes()  # read once; these exact bytes are verified and then parsed

    # 1 signature: before anything else in the bundle is read
    sig_bytes: list = []
    signer = _signature_step(root, sums_bytes, report, trust_list=trust_list, trusted_public_key=trusted_public_key,
                             mode=mode, allow_unsigned_dev=allow_unsigned_dev, today=today, sig_out=sig_bytes)
    if signer is None:
        return report

    # 2 checksums and paths: stop on any failure, no record is parsed
    entries, bad = parse_sums(sums_bytes.decode("utf-8", errors="replace"))
    for b in bad:
        report.add(Issue("SUMS_MALFORMED", b, SUMS))
    on_disk = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        if is_link_or_reparse(p):
            report.add(Issue("SYMLINK_IN_BUNDLE", "symbolic links, junctions and reparse points are not allowed", rel))
            continue
        if p.is_file() and rel not in (SUMS, SIG):
            on_disk.add(rel)
    for rel in sorted(set(entries) | on_disk):
        reason = path_hazard(rel)
        if reason:
            report.add(Issue("PATH_HAZARD", f"unsafe path ({reason})", rel))
        if rel.casefold().startswith("sessions/"):
            report.add(Issue("WORKING_DOCUMENT_IN_BUNDLE", "working-session files (layer 9) are never exchanged", rel))
        if rel.casefold().startswith(RESERVED_PATH_PREFIXES):
            report.add(Issue("RESERVED_NAMESPACE", "path is in a reserved site-only namespace (agent/private/workflow/claim/policy state)", rel))
    for a, b in case_collisions(sorted(set(entries) | on_disk)):
        report.add(Issue("CASE_COLLISION", "paths differ only by case (alias on NTFS)", f"{a} | {b}"))
    for rel in sorted(on_disk - set(entries)):
        report.add(Issue("UNLISTED_FILE", "file present but not in SHA256SUMS", rel))
    manifest_bytes = None
    for rel, digest in sorted(entries.items()):
        fp = root / rel
        if path_hazard(rel) or not fp.is_file():
            if not path_hazard(rel):
                report.add(Issue("MISSING_FILE", "listed in SHA256SUMS but absent", rel))
            continue
        report.checked_files += 1
        if rel == MANIFEST:   # C16-IR97-02: read once; these exact bytes are checksummed here and parsed in step 3
            manifest_bytes = fp.read_bytes()
            got = hashlib.sha256(manifest_bytes).hexdigest()
        else:
            got = sha256_file(fp)
        if got != digest:
            report.add(Issue("CHECKSUM_MISMATCH", "sha256 differs from SHA256SUMS", rel))
    if MANIFEST not in entries:
        report.add(Issue("MANIFEST_NOT_COVERED", "RELEASE.json must be listed in SHA256SUMS", MANIFEST))
    if CHANGES not in entries:
        report.add(Issue("CHANGES_MISSING", "CHANGES.json must be present and listed", CHANGES))
    if report.errors:
        return report

    # 3 manifest: the checksummed bytes of step 2 (decoded as the text-mode read did, universal newlines)
    try:
        manifest = strict_loads(manifest_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n"))
    except (UnicodeDecodeError, json.JSONDecodeError, DuplicateKeyError) as exc:
        report.add(Issue("MANIFEST_UNREADABLE", str(exc)[:200], MANIFEST))
        return report
    report.extend(schema_issues("release_manifest", manifest, MANIFEST))
    declared = (manifest.get("signature") or {}).get("key_id", "")
    if isinstance(signer, TrustedKey):
        if declared.removeprefix("dev-") != signer.key_id.removeprefix("dev-"):
            report.add(Issue("SIGNATURE_KEY_MISMATCH", "manifest key_id is not the key that verified the signature", MANIFEST))
    if mode == "production" and declared.startswith("dev-"):
        report.add(Issue("SIGNATURE_DEV_KEY_IN_PRODUCTION", "dev- key id refused in production", MANIFEST))
    compat = manifest.get("compatibility") or {}
    if compat.get("contract_major") != CONTRACT_MAJOR:
        report.add(Issue("INCOMPATIBLE_CONTRACT", f"bundle contract major {compat.get('contract_major')} != {CONTRACT_MAJOR}", MANIFEST))
    if app_version and compat.get("min_app_version") and _ver(app_version) < _ver(compat["min_app_version"]):
        report.add(Issue("APP_TOO_OLD", f"app {app_version} < min_app_version {compat['min_app_version']}", MANIFEST))
    if compat.get("requires_migrations") and not manifest.get("migrations"):
        report.add(Issue("MIGRATIONS_DECLARED_MISSING", "requires_migrations is true but no migrations listed", MANIFEST))
    seq = manifest.get("release_sequence")
    if current_release_sequence is not None and isinstance(seq, int) and seq <= current_release_sequence and not rollback:
        report.add(Issue("DOWNGRADE_OR_REPLAY", f"release_sequence {seq} not newer than active {current_release_sequence}; use the rollback path", MANIFEST))
    ledger = manifest.get("auth_ledger_version")
    if isinstance(ledger, int) and ledger > 0:
        head = manifest.get("auth_ledger_head")
        pinned = bool(head and trusted_ledger_head and head == trusted_ledger_head)  # exact full-hash equality
        if not pinned:
            report.add(Issue("LEDGER_HEAD_UNVERIFIED", "auth_ledger_version > 0 requires auth_ledger_head matching the site's trusted ledger state", MANIFEST))
    rb = manifest.get("rollback") or {}
    if rb.get("supported") is False:
        report.add(Issue("ROLLBACK_UNSUPPORTED", "bundle declares rollback unsupported; importer must refuse without owner override", MANIFEST, "warning"))
    listed = {}
    for f in manifest.get("files", []):
        rel = f.get("path", "")
        listed[rel] = f
        if entries.get(rel) and entries[rel] != f.get("sha256"):
            report.add(Issue("MANIFEST_SUMS_DISAGREE", "manifest sha256 differs from SHA256SUMS", rel))
        if rel not in entries:
            report.add(Issue("MANIFEST_FILE_NOT_IN_SUMS", "manifest lists a file not covered by SHA256SUMS", rel))
    for m in manifest.get("migrations", []):
        if m.get("path") not in entries:
            report.add(Issue("MIGRATION_NOT_IN_SUMS", "migration script not covered by SHA256SUMS", m.get("path", "")))

    # 4 restricted-material register
    rm = manifest.get("restricted_material") or {}
    if rm.get("config_sha256") != reg.config_sha256:
        report.add(Issue("RESTRICTED_CONFIG_DRIFT", "bundle was built against a different restricted-material register", MANIFEST))
    missing_ids = reg.restriction_ids - set(rm.get("restriction_ids_applied", []))
    if missing_ids:
        report.add(Issue("RESTRICTED_IDS_NOT_APPLIED", f"register entries not applied: {sorted(missing_ids)}", MANIFEST))
    for rel, digest in entries.items():
        reason = reg.match(sha256=digest, path=rel)
        if reason:
            report.add(Issue("RESTRICTED_MATERIAL", f"bundle file must be excluded ({reason})", rel))
    hit = reg.deep_match(manifest)
    if hit:
        report.add(Issue("RESTRICTED_MATERIAL", f"manifest field {hit[0]} refers to restricted material", MANIFEST))

    # 5 records
    banner = manifest.get("candidate_banner") or {}
    if ledger == 0 and banner.get("required") is not True:
        report.add(Issue("BANNER_REQUIRED", "candidate banner must be required while AUTH-LEDGER is at version 0", MANIFEST))
    if record_store is not None:   # C16 S4-02: the same checks, the same issues in the same order, record payloads streamed (IR101-06: indexes still grow)
        records_streaming(root, listed, entries, manifest, ledger, reg, report, record_store)
        return _sealed(report, sums_bytes, manifest_bytes, sig_bytes, signer, entries)
    by_kind: dict[str, list[tuple[str, dict]]] = {k: [] for k in LOAD_ORDER}
    total = 0
    for rel, f in sorted(listed.items()):
        kind = KIND_FOR_FILE.get(f.get("kind"))
        if not kind or not (root / rel).is_file() or path_hazard(rel):
            continue
        with (root / rel).open("rb") as fh:
            for n, raw in enumerate(fh, 1):
                where = f"{rel}:{n}"
                if len(raw) > MAX_LINE_BYTES:
                    report.add(Issue("RECORD_TOO_LARGE", "JSONL line exceeds size cap", where))
                    continue
                if not raw.strip():
                    continue
                total += 1
                if total > MAX_RECORDS:
                    report.add(Issue("TOO_MANY_RECORDS", "record count cap exceeded", rel))
                    break
                try:
                    rec = strict_loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, DuplicateKeyError) as exc:
                    report.add(Issue("JSONL_MALFORMED", str(exc)[:200], where))
                    continue
                by_kind[kind].append((where, rec))
    ctx = BundleContext(ledger_version=ledger if isinstance(ledger, int) else None)
    for _, r in by_kind["appointment_record"]:
        ctx.appointments[r.get("appointment_id")] = r
    for _, r in by_kind["approval_record"]:
        ctx.approvals[r.get("approval_record_id")] = r
    for _, r in by_kind["reviewed_record"]:
        ctx.reviews[r.get("review_record_id")] = r
    for _, r in by_kind["document"]:
        ctx.doc_ids.add(r.get("doc_id"))
        ctx.copy_shas.add((r.get("source_copy") or {}).get("sha256"))
    for _, r in by_kind["derived_text"]:
        ctx.derivatives.add((r.get("source_copy_sha256"), (r.get("pipeline") or {}).get("name"),
                             (r.get("pipeline") or {}).get("version"), r.get("text_sha256")))
    for _, r in by_kind["candidate"]:
        cid = r.get("candidate_id")
        ctx.candidate_ids.add(cid)
        ex = r.get("extractor") or {}
        ctx.subject_commits.setdefault(cid, set()).add(ex.get("artefact_commit"))
        if ex.get("author_id"):
            ctx.subject_authors[cid] = ex["author_id"]
    pinned = manifest.get("pinned") or {}
    ctx.release_commits = {c for c in [pinned.get("tools_commit"), *(pinned.get("artefact_commits") or {}).values()] if c}
    for _, r in by_kind["document"]:
        gitc = ((r.get("provenance") or {}).get("git") or {}).get("commit")
        if gitc:
            for k in (r.get("doc_id"), (r.get("source_copy") or {}).get("sha256")):
                ctx.subject_commits.setdefault(k, set()).add(gitc)
    seen_docs: set = set()
    for kind in LOAD_ORDER:
        for where, rec in by_kind[kind]:
            report.checked_records += 1
            report.extend(record_issues(kind, rec, reg, where, ctx.ledger_version, ctx))
            if kind == "document":
                did = rec.get("doc_id")
                if did in seen_docs:
                    report.add(Issue("DUPLICATE_DOC_ID", f"{did} appears twice", where))
                seen_docs.add(did)
            elif kind == "candidate":
                if rec.get("source_doc_id") not in ctx.doc_ids:
                    report.add(Issue("DANGLING_CANDIDATE", "candidate refers to a document not in this bundle", where))
                for a in rec.get("anchors", []):
                    if a.get("source_copy_sha256") not in ctx.copy_shas:
                        report.add(Issue("DANGLING_ANCHOR", "anchor refers to a source copy not in this bundle", where))
    return report   # the in-memory reference does not re-hash record files while parsing them: no snapshot


def _sealed(report: ValidationReport, sums_bytes: bytes, manifest_bytes: bytes, sig_bytes: list, signer, entries: dict) -> ValidationReport:
    """Attach the validated snapshot (C16-IR97-02) to a report that passed every step; a failed report carries none.
    Only the streaming path seals: it hashes every record file while parsing it, so the records it stores are
    exactly the checksummed ones."""
    if report.ok:
        report.snapshot = ValidatedSnapshot(
            sums_bytes=sums_bytes, manifest_bytes=manifest_bytes, signature_bytes=sig_bytes[0] if sig_bytes else None,
            signer_key_id=signer.key_id if isinstance(signer, TrustedKey) else None,
            entries=MappingProxyType(dict(entries)))
    return report


def validate_reconstructed(root: Path | str, manifest: dict, entries: dict[str, str], *, register: RestrictedRegister | None = None,
                           record_store=None) -> ValidationReport:
    """C16 S4-01: the state-level checks of `validate_bundle` (steps 2, 4 and 5, and the manifest/checksum agreement of
    step 3) on a FULL state the site rebuilt from a signature-verified base release and a signature-verified DELTA.
    `entries` is the rebuilt state's path -> sha256 (computed while rebuilding); `manifest` the rebuilt v1 manifest.
    The transport-level checks (signature, signer identity, compatibility, sequence) ran on the signed delta itself."""
    root = Path(root)
    report = ValidationReport()
    try:
        reg = register or load_register()
    except RestrictedConfigError as exc:
        report.add(Issue("RESTRICTED_CONFIG_MISSING", str(exc)))
        return report
    on_disk = set()
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        if is_link_or_reparse(p):
            report.add(Issue("SYMLINK_IN_BUNDLE", "symbolic links, junctions and reparse points are not allowed", rel))
            continue
        if p.is_file():
            on_disk.add(rel)
    for rel in sorted(set(entries) | on_disk):
        reason = path_hazard(rel)
        if reason:
            report.add(Issue("PATH_HAZARD", f"unsafe path ({reason})", rel))
        if rel.casefold().startswith("sessions/"):
            report.add(Issue("WORKING_DOCUMENT_IN_BUNDLE", "working-session files (layer 9) are never exchanged", rel))
        if rel.casefold().startswith(RESERVED_PATH_PREFIXES):
            report.add(Issue("RESERVED_NAMESPACE", "path is in a reserved site-only namespace (agent/private/workflow/claim/policy state)", rel))
    for a, b in case_collisions(sorted(set(entries) | on_disk)):
        report.add(Issue("CASE_COLLISION", "paths differ only by case (alias on NTFS)", f"{a} | {b}"))
    for rel in sorted(on_disk - set(entries)):
        report.add(Issue("UNLISTED_FILE", "file present but not in the rebuilt state", rel))
    for rel, digest in sorted(entries.items()):
        fp = root / rel
        if path_hazard(rel) or not fp.is_file():
            if not path_hazard(rel):
                report.add(Issue("MISSING_FILE", "rebuilt state lists a file that is absent", rel))
            continue
        report.checked_files += 1
        if sha256_file(fp) != digest:
            report.add(Issue("CHECKSUM_MISMATCH", "sha256 differs from the rebuilt state", rel))
    if report.errors:
        return report
    listed = {}
    for f in manifest.get("files", []):
        rel = f.get("path", "")
        listed[rel] = f
        if entries.get(rel) and entries[rel] != f.get("sha256"):
            report.add(Issue("MANIFEST_SUMS_DISAGREE", "manifest sha256 differs from the rebuilt state", rel))
        if rel not in entries:
            report.add(Issue("MANIFEST_FILE_NOT_IN_SUMS", "manifest lists a file outside the rebuilt state", rel))
    rm = manifest.get("restricted_material") or {}
    if rm.get("config_sha256") != reg.config_sha256:
        report.add(Issue("RESTRICTED_CONFIG_DRIFT", "bundle was built against a different restricted-material register", MANIFEST))
    missing_ids = reg.restriction_ids - set(rm.get("restriction_ids_applied", []))
    if missing_ids:
        report.add(Issue("RESTRICTED_IDS_NOT_APPLIED", f"register entries not applied: {sorted(missing_ids)}", MANIFEST))
    for rel, digest in entries.items():
        reason = reg.match(sha256=digest, path=rel)
        if reason:
            report.add(Issue("RESTRICTED_MATERIAL", f"bundle file must be excluded ({reason})", rel))
    hit = reg.deep_match(manifest)
    if hit:
        report.add(Issue("RESTRICTED_MATERIAL", f"manifest field {hit[0]} refers to restricted material", MANIFEST))
    ledger = manifest.get("auth_ledger_version")
    banner = manifest.get("candidate_banner") or {}
    if ledger == 0 and banner.get("required") is not True:
        report.add(Issue("BANNER_REQUIRED", "candidate banner must be required while AUTH-LEDGER is at version 0", MANIFEST))
    if record_store is None:
        from .recordstore import RecordStore
        import tempfile
        with tempfile.TemporaryDirectory(prefix="mimamsa-records-") as d:
            with RecordStore(Path(d) / "records.sqlite") as store:
                records_streaming(root, listed, entries, manifest, ledger, reg, report, store)
    else:
        records_streaming(root, listed, entries, manifest, ledger, reg, report, record_store)
    return report


def _ctx_add(ctx: BundleContext, kind: str, rec: dict) -> None:
    """Pass-1 context, record by record. The reference builds the same context kind by kind; every member is a set or
    a last-wins mapping within one kind, read only by membership or lookup, so the result is the same."""
    if kind == "appointment_record":
        ctx.appointments[rec.get("appointment_id")] = rec
    elif kind == "approval_record":
        ctx.approvals[rec.get("approval_record_id")] = rec
    elif kind == "reviewed_record":
        ctx.reviews[rec.get("review_record_id")] = rec
    elif kind == "document":
        ctx.doc_ids.add(rec.get("doc_id"))
        ctx.copy_shas.add((rec.get("source_copy") or {}).get("sha256"))
        gitc = ((rec.get("provenance") or {}).get("git") or {}).get("commit")
        if gitc:
            for k in (rec.get("doc_id"), (rec.get("source_copy") or {}).get("sha256")):
                ctx.subject_commits.setdefault(k, set()).add(gitc)
    elif kind == "derived_text":
        ctx.derivatives.add((rec.get("source_copy_sha256"), (rec.get("pipeline") or {}).get("name"),
                             (rec.get("pipeline") or {}).get("version"), rec.get("text_sha256")))
    elif kind == "candidate":
        cid = rec.get("candidate_id")
        ctx.candidate_ids.add(cid)
        ex = rec.get("extractor") or {}
        ctx.subject_commits.setdefault(cid, set()).add(ex.get("artefact_commit"))
        if ex.get("author_id"):
            ctx.subject_authors[cid] = ex["author_id"]


def records_streaming(root: Path, listed: dict, entries: dict, manifest: dict, ledger, reg, report: ValidationReport, store) -> None:
    """Step 5 of `validate_bundle` without holding record payloads in memory (the cross-record BundleContext indexes do
    grow linearly with the population; recordstore.py "Scale"). Pass 1 reads each record file line by line (hashing the file as
    it goes: bytes that changed since step 2 are a CHECKSUM_MISMATCH, never silently used), reports the same
    line-level issues in the same order, stores each parsed line in `store` and builds the cross-record context. Pass 2
    replays the stored records in LOAD_ORDER, one at a time, through the same record rules."""
    ctx = BundleContext(ledger_version=ledger if isinstance(ledger, int) else None)
    total = 0
    for rel, f in sorted(listed.items()):
        kind = KIND_FOR_FILE.get(f.get("kind"))
        if not kind or not (root / rel).is_file() or path_hazard(rel):
            continue
        h, complete = hashlib.sha256(), True
        with (root / rel).open("rb") as fh:
            for n, raw in enumerate(fh, 1):
                h.update(raw)
                where = f"{rel}:{n}"
                if len(raw) > MAX_LINE_BYTES:
                    report.add(Issue("RECORD_TOO_LARGE", "JSONL line exceeds size cap", where))
                    continue
                if not raw.strip():
                    continue
                total += 1
                if total > MAX_RECORDS:
                    report.add(Issue("TOO_MANY_RECORDS", "record count cap exceeded", rel))
                    complete = False
                    break
                try:
                    rec = strict_loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, DuplicateKeyError) as exc:
                    report.add(Issue("JSONL_MALFORMED", str(exc)[:200], where))
                    continue
                key = rec.get("doc_id") if kind == "document" and isinstance(rec, dict) and isinstance(rec.get("doc_id"), str) else None
                store.add(kind, rel, n, raw, key)
                if isinstance(rec, dict):
                    _ctx_add(ctx, kind, rec)
                elif kind != "publication_record":   # the reference's context step fails on a non-object line the same way
                    raise AttributeError(f"'{type(rec).__name__}' object has no attribute 'get'")
        if complete and entries.get(rel) and h.hexdigest() != entries[rel]:
            report.add(Issue("CHECKSUM_MISMATCH", "sha256 differs from SHA256SUMS (changed while records were read)", rel))
    store.seal()
    pinned = manifest.get("pinned") or {}
    ctx.release_commits = {c for c in [pinned.get("tools_commit"), *(pinned.get("artefact_commits") or {}).values()] if c}
    seen_docs: set = set()
    for kind in LOAD_ORDER:
        for file, line, raw in store.iter_kind(kind):
            where = f"{file}:{line}"
            rec = strict_loads(raw.decode("utf-8"))
            report.checked_records += 1
            report.extend(record_issues(kind, rec, reg, where, ctx.ledger_version, ctx))
            if kind == "document":
                did = rec.get("doc_id")
                if did in seen_docs:
                    report.add(Issue("DUPLICATE_DOC_ID", f"{did} appears twice", where))
                seen_docs.add(did)
            elif kind == "candidate":
                if rec.get("source_doc_id") not in ctx.doc_ids:
                    report.add(Issue("DANGLING_CANDIDATE", "candidate refers to a document not in this bundle", where))
                for a in rec.get("anchors", []):
                    if a.get("source_copy_sha256") not in ctx.copy_shas:
                        report.add(Issue("DANGLING_ANCHOR", "anchor refers to a source copy not in this bundle", where))


def _ver(v: str) -> tuple[int, int, int]:
    core = v.split("-", 1)[0].split(".")
    return tuple(int(x) for x in (core + ["0", "0", "0"])[:3])  # type: ignore[return-value]
