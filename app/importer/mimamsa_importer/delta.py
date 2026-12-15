"""Site-side DELTA knowledge release application (C16 Stage 4, S4-01; architecture sections 8.1 and 9).

A DELTA ships only what changed against a FULL base release (`mimamsa_kbuild.delta`). The site imports it by
rebuilding the FULL state the delta stands for and then running the unchanged import on that state, so the staged
generation is the one a FULL import of the same release stages (tests compare them byte for byte). The application
itself is the reference `mimamsa_kbuild.delta.apply` (one shared function, never a re-implementation) and the
full-state manifest is its exact inverse `delta.full_manifest` (S9 proves the inverse for every delta it signs).

Order (any failure refuses the whole bundle; no generation, vault object or index entry is written. The only site
write before D1 is the import reservation of the base (siteops.py), released or left for recovery on refusal):
  D0  the signed delta bundle has passed `validate_bundle` (signature, checksums, sequence: replay and downgrade are
      DOWNGRADE_OR_REPLAY there); its KNOWLEDGE_RELEASE.json passes the C16 manifest rules and component inventory
  D1  base: the generation `base_release_id` is retained on the site (C16_DELTA_BASE_NOT_RETAINED) and, under the
      default policy "active", is the ACTIVE generation (C16_DELTA_BASE_NOT_ACTIVE; arch 8.1 step 1)
  D2  binding: `base_manifest_sha256` equals the sha256 of the KNOWLEDGE_RELEASE.json bytes the site holds for that
      generation (C16_DELTA_BASE_MISMATCH). PROPOSED 2.1 definition (S3A 7.1): the sha256 of the base's signed
      KNOWLEDGE_RELEASE.json bytes, which its SHA256SUMS and signature cover
  D3  base media: the FULL base release (`base_bundle`) is required (C16_DELTA_BASE_NOT_RETAINED when absent); it must
      pass `validate_bundle` with its signature (C16_DELTA_BASE_INVALID), be FULL transport (C16_DELTA_BASE_NOT_FULL)
      and carry exactly the bound manifest bytes (C16_DELTA_BASE_MISMATCH)
  D4  `delta.apply` into the private work folder; the full-state manifest rebuilt; the state verified against it
      (exact file set C16_DELTA_STATE_MISMATCH, every file hash KR_INVENTORY, authoritative result digests and
      counts KR_RESULT_DIGEST)
  D5  the state-level contract checks on the rebuilt state (paths, checksums, restricted register, every record,
      streamed): C16_DELTA_STATE_INVALID plus the contract codes
Withdrawals stay enforced exactly as for a FULL import: the rebuilt state goes through the same C16 stage, so a copy
the site has withdrawn is materialised and MARKED (`locally_excluded`), never served (S3-C mark-not-drop), and the
response boundary applies the current exclusion state on every request.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from mimamsa_contract.bundle import validate_bundle, validate_reconstructed
from mimamsa_contract.issues import Issue, ValidatedSnapshot
from mimamsa_contract.recordstore import RecordStore

KR = "KNOWLEDGE_RELEASE.json"
POLICIES = ("active", "retained")


def _kdelta():
    kb = Path(__file__).resolve().parents[2] / "kbuild"
    if str(kb) not in sys.path:
        sys.path.insert(0, str(kb))
    from mimamsa_kbuild import delta
    return delta


def _crash(name: str) -> None:
    """The importer's crash-point hook (tests inject crashes here; a no-op in normal operation)."""
    from . import importer
    importer._crashpoint(name)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@dataclass
class DeltaState:
    refusals: list = field(default_factory=list)
    root: Path | None = None
    manifest: dict | None = None
    sums: dict | None = None
    info: dict | None = None


def _refuse(st: DeltaState, code: str, msg: str, where: str = "") -> DeltaState:
    st.refusals.append(Issue(code, msg, where))
    return st


def full_state(bundle: Path, site: Path, work: Path, *, store: RecordStore, active: dict | None, base_bundle, policy: str,
               trust_list, trusted_public_key, mode, register, today, snapshot: ValidatedSnapshot) -> DeltaState:
    """`snapshot` is the delta's own validated snapshot (C16-IR101-05): its RELEASE.json, SHA256SUMS entries and
    KNOWLEDGE_RELEASE.json (read through it, so checked against the signed sums at the moment of use) are the only
    delta inputs. The base media are bound the same way through the snapshot their own validation returns."""
    from mimamsa_contract.c16.rules import component_inventory_issues, record_issues
    from mimamsa_contract.restricted import load_register
    if policy not in POLICIES:
        raise ValueError("delta_base must be 'active' or 'retained'")
    st = DeltaState()
    bundle, site = Path(bundle), Path(site)
    reg = register or load_register()
    rel = snapshot.manifest()
    sums = dict(snapshot.entries)
    # D0 the delta manifest: the signed bytes (MediaChanged if the media no longer carry them)
    if KR not in sums:
        return _refuse(st, "KR_INVENTORY", "KNOWLEDGE_RELEASE.json is not the signed one", KR)
    km_bytes = snapshot.read(bundle, KR)
    try:
        km = json.loads(km_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        km = None
    if not isinstance(km, dict) or km.get("record_kind") != "knowledge_release_manifest":
        return _refuse(st, "KR_MANIFEST", "KNOWLEDGE_RELEASE.json is not a knowledge release manifest", KR)
    ki = record_issues(km, auth_ledger_version=rel.get("auth_ledger_version") or 0, register=reg)
    if not ki:
        ki = component_inventory_issues(km, sums)
    if ki:
        st.refusals += ki
        return st
    base_id, bms = km["base"]["base_release_id"], km["base"]["base_manifest_sha256"]
    # D1 the base generation on this site
    gdir = site / "generations" / str(base_id)
    try:
        base_gen = json.loads((gdir / "generation.json").read_text(encoding="utf-8"))
        held_km = (gdir / KR).read_bytes()
    except (OSError, ValueError):
        return _refuse(st, "C16_DELTA_BASE_NOT_RETAINED", "the delta's base release is not retained on this site (re-import it, or import a FULL release)", str(base_id))
    if policy == "active" and (active or {}).get("release_id") != base_id:
        return _refuse(st, "C16_DELTA_BASE_NOT_ACTIVE", "the delta's base is not the ACTIVE release (arch 8.1); import a FULL release", str(base_id))
    # D2 binding: base_manifest_sha256 = sha256 of the base's KNOWLEDGE_RELEASE.json bytes (proposed 2.1 definition)
    gen_km = ((base_gen.get("c16") or {}).get("knowledge_release") or {}).get("manifest_sha256")
    if _sha(held_km) != bms or gen_km != bms:
        return _refuse(st, "C16_DELTA_BASE_MISMATCH", "base_manifest_sha256 is not the manifest of the base the site holds", str(base_id))
    # D3 the base release media (FULL, signature verified, exactly the bound manifest)
    if base_bundle is None or not Path(base_bundle).is_dir():
        return _refuse(st, "C16_DELTA_BASE_NOT_RETAINED", "the base release media are not available to apply the delta", str(base_id))
    base_bundle = Path(base_bundle)
    with RecordStore(work / "base-records.sqlite") as bstore:
        brep = validate_bundle(base_bundle, trust_list=trust_list, trusted_public_key=trusted_public_key, mode=mode, register=register,
                               rollback=True, today=today, record_store=bstore)
    if not brep.ok:
        codes = sorted({i.code for i in brep.errors})
        return _refuse(st, "C16_DELTA_BASE_INVALID", "the base release media fail signed validation: " + ", ".join(codes), str(base_id))
    bsnap = brep.snapshot   # the base's validated snapshot: its RELEASE.json and KNOWLEDGE_RELEASE.json, never re-read
    base_km_bytes = bsnap.read(base_bundle, KR) if KR in bsnap.entries else b""
    if _sha(base_km_bytes) != bms:
        return _refuse(st, "C16_DELTA_BASE_MISMATCH", "the base release media are not the bound base release", str(base_id))
    base_km = json.loads(base_km_bytes.decode("utf-8"))
    if (base_km.get("base") or {}).get("mode") != "FULL" or base_km.get("release_id") != base_id:
        return _refuse(st, "C16_DELTA_BASE_NOT_FULL", "the base release media must be the FULL-transport base release", str(base_id))
    base_rel = bsnap.manifest()
    # D4 apply (the reference function) and verify the state against the rebuilt full-state manifest
    kd = _kdelta()
    root = work / "applied"
    state = kd.apply(base_bundle, base_km, bundle, km, root)
    _crash("delta_after_apply")
    full_m = kd.full_manifest(km, base_km)
    fi = kd.full_state_issues(root, full_m, state)
    if fi:
        st.refusals += [Issue(i["code"], i["message"], ",".join(i.get("paths", [])[:3])) for i in fi]
        return st
    full_bytes = kd.manifest_bytes(full_m)
    (root / KR).write_bytes(full_bytes)
    manifest = dict(rel, files=kd.full_release_files(rel, base_rel, state))
    entries = dict(state)
    entries[KR] = _sha(full_bytes)
    # D5 the state-level contract checks on the rebuilt state (records streamed into the import's record store)
    _crash("delta_after_state_verified")
    rrep = validate_reconstructed(root, manifest, entries, register=register, record_store=store)
    if not rrep.ok:
        st.refusals.append(Issue("C16_DELTA_STATE_INVALID", "the rebuilt full state fails the contract checks", str(km.get("release_id"))))
        st.refusals += rrep.errors
        return st
    _crash("delta_after_state_validated")
    st.root, st.manifest, st.sums = root, manifest, entries
    st.info = {"base_release_id": base_id, "base_manifest_sha256": bms, "delta_manifest_sha256": _sha(km_bytes),
               "full_manifest_sha256": _sha(full_bytes), "base_policy": policy,
               "shipped_files": sum(len(c["files"]) for c in km["components"]),
               "unchanged_from_base": sorted(a["kind"] for a in km["capability"]["accounting"] if a["status"] == "UNCHANGED_FROM_BASE")}
    return st
