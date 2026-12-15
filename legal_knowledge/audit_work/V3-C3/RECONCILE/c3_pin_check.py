"""V3A-09 C3 pin-aware verification (Codex proposal C3-PIN-AWARE-PROPOSAL.md at 61917672; V3 successor).

The C3 frozen snapshot records the LF-normalised hashes of the ten inputs it was frozen from, at its ORIGINATING pin
(81837328). The working checkout's config/sources.yaml later changed (acquisition scopes, an allowed host), so comparing
the snapshot with the checkout conflates two different questions. They are verified separately here:

1. historical(): the snapshot's integrity at its immutable originating commit, read from git objects independently of
   the checkout: the snapshot file there is byte-identical to the committed one and matches its committed digest, and
   all ten inputs at that commit match the snapshot's expected hashes (existing LF policy). Nothing is regenerated, and
   no expected hash is ever updated.
2. current_binding(): a release's provenance binding of the CURRENT sources.yaml: S0 MIML_BINDING, S2
   MIML_PUBLIC_RECONCILE and S8 MIML_SIGNING_PUBLIC_RECONCILE record identical provenance_register_revisions, and their
   sources_yaml equals the LF hash of the sources.yaml at the candidate checkout.

Every failure is a distinct refusal code. This tool does not dispose of the C3 metadata, identity or authority findings.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO = HERE.parents[3]
SNAPSHOT_REL = "legal_knowledge/audit_work/V3-C3/RECONCILE/C3_FROZEN_METADATA.json"
# V3A-09 corrective commit that froze the snapshot (full id: corrective package 4.3) and the canonical content digest the
# snapshot recorded there. Both are immutable: nothing here is ever regenerated or updated.
HISTORICAL_PIN = "81837328aecc218be8f87b14af433c0972a9a088"
HISTORICAL_SNAPSHOT_SHA256 = "21246faf936271bfb1a97c58d3e765adbd88d259cfc36a85447ee5cf0e3f0453"
STAGE_RECORDS = ("S0/MIML_BINDING.json", "S2/MIML_PUBLIC_RECONCILE.json", "S8/MIML_SIGNING_PUBLIC_RECONCILE.json")


class C3PinError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code


def _lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _git(repo: Path, *args: str) -> bytes:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if r.returncode != 0:
        raise FileNotFoundError(r.stderr.decode("utf-8", "replace").strip())
    return r.stdout


def _input_path(label: str) -> str:
    return label if label.startswith("config/") else "legal_knowledge/audit_work/V3-C3/" + label


def historical(repo: Path = REPO, pin: str = HISTORICAL_PIN, snapshot_rel: str = SNAPSHOT_REL,
               expected_sha256: str = HISTORICAL_SNAPSHOT_SHA256) -> dict:
    """Verify the frozen snapshot and its ten inputs at the originating commit, and that the checkout's frozen snapshot
    exists and is that snapshot (its canonical content recomputed, not its declared hash). Returns a small report."""
    if not (isinstance(pin, str) and len(pin) == 40 and all(c in "0123456789abcdef" for c in pin)):
        raise C3PinError("HIST_PIN_NOT_FULL", "the originating commit must be named by its full 40-hex id")
    try:
        full = _git(repo, "rev-parse", "--verify", "--quiet", pin + "^{commit}").decode().strip()
    except FileNotFoundError as e:
        raise C3PinError("HIST_PIN_MISSING", f"originating commit {pin} is not available in this repository ({e})")
    if full != pin:
        raise C3PinError("HIST_PIN_MISSING", f"{pin} does not resolve to itself")
    try:
        snap_at = _git(repo, "show", f"{full}:{snapshot_rel}")
        digest_at = _git(repo, "show", f"{full}:{snapshot_rel}.sha256").decode("ascii").split()[0]
    except FileNotFoundError as e:
        raise C3PinError("HIST_PATH_MISSING", f"snapshot or digest absent at {full[:12]} ({e})")
    if full != HISTORICAL_PIN:
        raise C3PinError("HIST_PIN_MISMATCH", f"{full[:12]} is not the immutable originating commit {HISTORICAL_PIN[:12]}")
    import c3_reconcile as R                               # the reconciler's own snapshot verification
    try:
        snap = json.loads(snap_at)
        R.verify_snapshot(snap, expected_sha256)           # canonical content hash == recorded == immutable digest
    except (ValueError, R.ReconcileError) as e:
        raise C3PinError("HIST_SNAPSHOT_DIGEST_MISMATCH", f"snapshot at {full[:12]}: {e}")
    if digest_at != expected_sha256:
        raise C3PinError("HIST_SNAPSHOT_DIGEST_MISMATCH", f"the digest file at {full[:12]} is not the immutable digest")
    committed = Path(repo) / snapshot_rel
    try:
        cur = json.loads(committed.read_bytes())
        cur_digest = (Path(repo) / (snapshot_rel + ".sha256")).read_text(encoding="ascii").split()[0]
    except FileNotFoundError:
        raise C3PinError("HIST_CHECKOUT_SNAPSHOT_MISSING", "the checkout's frozen snapshot or its digest file is absent")
    except (ValueError, IndexError) as e:
        raise C3PinError("HIST_CHECKOUT_SNAPSHOT_MISMATCH", f"the checkout's frozen snapshot is unreadable ({type(e).__name__})")
    try:
        R.verify_snapshot(cur, expected_sha256)            # recomputed: a forged declared content_sha256 cannot pass
    except R.ReconcileError as e:
        raise C3PinError("HIST_CHECKOUT_SNAPSHOT_MISMATCH", f"the checkout's frozen snapshot: {e}")
    if cur_digest != expected_sha256:
        raise C3PinError("HIST_CHECKOUT_SNAPSHOT_MISMATCH", "the checkout's snapshot digest file is not the immutable digest")
    checked = {}
    for label, v in snap["inputs"].items():
        rel = _input_path(label)
        try:
            data = _git(repo, "show", f"{full}:{rel}")
        except FileNotFoundError as e:
            raise C3PinError("HIST_PATH_MISSING", f"{rel} absent at {full[:12]} ({e})")
        got = _lf_sha256(data)
        if got != v["sha256_lf"]:
            raise C3PinError("HIST_INPUT_MISMATCH", f"{label}: {got} at {full[:12]}, snapshot expects {v['sha256_lf']}")
        checked[label] = got
    return {"pin": full, "snapshot_sha256": digest_at, "inputs_verified": len(checked), "inputs": checked}


def current_binding(build_dir: Path, sources_yaml: Path) -> dict:
    """Verify one release build's S0/S2/S8 provenance binding against the candidate checkout's sources.yaml."""
    revs = {}
    for rel in STAGE_RECORDS:
        p = Path(build_dir) / rel
        if not p.exists():
            raise C3PinError("CURRENT_RECORD_MISSING", f"{rel} absent in {build_dir}")
        r = json.loads(p.read_text(encoding="utf-8")).get("provenance_register_revisions")
        if not isinstance(r, dict) or "sources_yaml" not in r:
            raise C3PinError("CURRENT_RECORD_MISSING", f"{rel} has no provenance_register_revisions.sources_yaml")
        revs[rel] = r
    first = next(iter(revs.values()))
    if any(r != first for r in revs.values()):
        raise C3PinError("CURRENT_BINDING_INCONSISTENT", "S0, S2 and S8 provenance_register_revisions differ")
    have = _lf_sha256(Path(sources_yaml).read_bytes())
    if first["sources_yaml"] != have:
        raise C3PinError("CURRENT_BINDING_INCONSISTENT", f"release binds sources.yaml {first['sources_yaml']}, checkout has {have}")
    return {"sources_yaml": have, "records": list(revs)}
