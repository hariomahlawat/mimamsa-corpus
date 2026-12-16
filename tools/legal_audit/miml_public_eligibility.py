"""Public-comparison eligibility of a corpus document, derived only from EXISTING registers (owner instruction
2026-12-10, R2 gate-integration items 1/2/5; no parallel register).

One deterministic rule is shared by the corpus build (admission side) and by the MIML public comparison set
(``miml_public_reconcile.py``), so the two cannot drift apart again:

  * admission: the document has a crawler manifest record (``data/manifest.csv`` or
    ``data/manifest_additions/*_manifest.csv`` at the corpus revision) whose raw ``sha256`` and ``source_url`` equal
    the document's metadata record;
  * official source: ``source_url`` is https on a host listed under ``allowed_hosts`` in ``config/sources.yaml``;
  * no ``access_marking``;
  * not on the restricted-material register (``config/restricted_material.json``: doc_id, corpus path, text or raw
    sha256), read with the same loader the index builders use (``miml_index_pin.load_restricted``);
  * the raw file is not a C5 copy whose ``copy_evidence_class`` starts with ``PROVENANCE_UNDOCUMENTED`` in
    ``legal_knowledge/audit_work/SOURCE-LIBRARY-C5/registers/source_copy_register.csv`` (the excluded class, as in
    ``miml_index_pin.EXCLUDED_PUBLIC_CLASS_PREFIXES``).

``eligibility`` returns ``(True, "eligible")``, ``(False, reason)`` or ``(None, reason)`` when the registers cannot
decide (no metadata, no admission record, no raw hash). Restricted documents return ``(False, "restricted_register")``.
``load_basis`` records the sha256 of every register file it read (LF-normalised), so a result names its basis.
Pure functions on bytes and dicts: no network, no store access, no text output.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_index_pin  # noqa: E402

BASIS_FILES = {
    "sources_yaml": "config/sources.yaml",
    "restricted_register": miml_index_pin.RESTRICTED_REGISTER_REL,
    "c5_source_copy_register": "legal_knowledge/audit_work/SOURCE-LIBRARY-C5/registers/source_copy_register.csv",
}
# The register class behind the excluded public class prefix C5_PROVENANCE_UNDOCUMENTED (miml_index_pin).
UNDOCUMENTED_PREFIXES = ("PROVENANCE_UNDOCUMENTED",)
MANIFEST_RE = re.compile(r"^data/(manifest\.csv|manifest_additions/[^/]+_manifest\.csv)$")


def lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def allowed_hosts(sources_yaml: str) -> frozenset[str]:
    return frozenset(h.strip().strip("'\"") for lst in re.findall(r"^\s*allowed_hosts:\s*\[([^\]]*)\]", sources_yaml, re.M)
                     for h in lst.split(",") if h.strip())


def load_basis(repo: Path | str) -> dict:
    """The register state the rule reads, plus {name: sha256} of each register file."""
    repo = Path(repo)
    raw = {name: (repo / rel).read_bytes() for name, rel in BASIS_FILES.items()}
    c5 = frozenset(r["sha256"].lower() for r in csv.DictReader(io.StringIO(raw["c5_source_copy_register"].decode("utf-8")))
                   if (r.get("copy_evidence_class") or "").startswith(UNDOCUMENTED_PREFIXES) and r.get("sha256"))
    return {"hosts": allowed_hosts(raw["sources_yaml"].decode("utf-8")),
            "restricted": miml_index_pin.load_restricted(repo / BASIS_FILES["restricted_register"]),
            "c5_undocumented_raw_sha256": c5,
            "revisions": {name: lf_sha256(b) for name, b in sorted(raw.items())}}


def admission_records(manifest_files: dict[str, bytes]) -> dict[str, list[dict]]:
    """doc_id -> crawler manifest rows, from {corpus path: bytes} of the manifest files at a corpus revision."""
    out: dict[str, list[dict]] = {}
    for path in sorted(manifest_files):
        if not MANIFEST_RE.match(path):
            continue
        for r in csv.DictReader(io.StringIO(manifest_files[path].decode("utf-8"))):
            if r.get("doc_id"):
                out.setdefault(r["doc_id"], []).append({"manifest": path, "sha256": (r.get("sha256") or "").lower(),
                                                        "source_url": r.get("source_url") or ""})
    return out


def is_restricted(doc_id: str, text_sha256: str | None, meta: dict | None, basis: dict) -> bool:
    reg = basis["restricted"]
    if doc_id in reg["doc_ids"]:
        return True
    if miml_index_pin.is_restricted(f"data/text/{doc_id}.txt", text_sha256 or "", reg):
        return True
    raw = ((meta or {}).get("sha256") or "").lower()
    return bool(raw) and raw in reg["sha256"]


def eligibility(meta: dict | None, text_sha256: str | None, basis: dict, admission: list[dict] | None = None,
                *, doc_id: str | None = None) -> tuple[bool | None, str]:
    doc_id = doc_id or (meta or {}).get("doc_id") or ""
    if is_restricted(doc_id, text_sha256, meta, basis):
        return False, "restricted_register"
    if not meta:
        return None, "no_metadata_record"
    raw = (meta.get("sha256") or "").lower()
    url = meta.get("source_url") or ""
    if not raw:
        return None, "no_raw_sha256"
    if not any(a["sha256"] == raw and a["source_url"] == url for a in admission or ()):
        return None, "no_matching_admission_record"
    u = urlparse(url)
    if u.scheme != "https" or (u.hostname or "") not in basis["hosts"]:
        return False, "host_not_allow_listed"
    if meta.get("access_marking"):
        return False, "access_marking"
    if raw in basis["c5_undocumented_raw_sha256"]:
        return False, "c5_provenance_undocumented"
    return True, "eligible"
