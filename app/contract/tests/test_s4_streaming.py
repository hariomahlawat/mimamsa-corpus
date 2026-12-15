"""C16 S4-02: streaming record validation (record store on disk) against the in-memory reference.

Every `validate_bundle` call in test_bundle.py already runs both paths and compares the issue lists (conftest
`_streaming_differential`). The tests here cover what only the streaming path does."""
from __future__ import annotations

import json
from pathlib import Path

from mimamsa_contract import bundle as bmod
from mimamsa_contract.bundle import validate_bundle
from mimamsa_contract.recordstore import RecordStore

from test_bundle import make_bundle, owner_keys, trust  # noqa: F401  (fixtures)


def _issues(rep):
    return [(i.code, i.message, i.where, i.severity) for i in rep.issues]


def test_store_keeps_validated_lines_in_order_and_equals_the_reference(make_bundle, trust, register, tmp_path):
    root = make_bundle()
    ref = validate_bundle(root, trust_list=trust, register=register, current_release_sequence=0)   # differential-wrapped
    with RecordStore(tmp_path / "r.sqlite") as store:
        new = bmod.validate_bundle(root, trust_list=trust, register=register, current_release_sequence=0, record_store=store)
        assert _issues(new) == _issues(ref) and new.ok and new.checked_records == ref.checked_records > 0
        manifest = json.loads((root / "RELEASE.json").read_text(encoding="utf-8"))
        for f in manifest["files"]:
            if f["kind"] == "documents_jsonl":
                lines = [ln for ln in (root / f["path"]).read_bytes().splitlines(keepends=True) if ln.strip()]
                assert [raw for _, raw in store.iter_file(f["path"])] == lines


def test_bytes_changed_while_streaming_are_a_checksum_mismatch(make_bundle, trust, register, tmp_path, monkeypatch):
    """Step 2 hashed the file; if it changes before step 5 reads it, the streaming path refuses (the reference would
    have parsed the changed bytes). Simulated by changing the file right after step 2's hashing."""
    root = make_bundle()
    manifest = json.loads((root / "RELEASE.json").read_text(encoding="utf-8"))
    rel = next(f["path"] for f in manifest["files"] if f["kind"] == "documents_jsonl")
    real_sha = bmod.sha256_file
    seen = []

    def sha_then_change(p):
        out = real_sha(p)
        if Path(p).as_posix().endswith(rel) and not seen:
            seen.append(1)
            Path(p).write_bytes(Path(p).read_bytes() + b"\n")
        return out
    monkeypatch.setattr(bmod, "sha256_file", sha_then_change)
    with RecordStore(tmp_path / "r.sqlite") as store:
        rep = bmod.validate_bundle(root, trust_list=trust, register=register, current_release_sequence=0, record_store=store)
    assert ("CHECKSUM_MISMATCH", rel) in {(i.code, i.where) for i in rep.errors}


def test_reconstructed_state_checks_paths_hashes_register_and_records(make_bundle, trust, register, tmp_path):
    root = make_bundle()
    manifest = json.loads((root / "RELEASE.json").read_text(encoding="utf-8"))
    entries, _ = bmod.parse_sums((root / "SHA256SUMS").read_text(encoding="utf-8"))
    for n in ("SHA256SUMS", "SHA256SUMS.sig"):
        if (root / n).exists():
            (root / n).unlink()
    rep = bmod.validate_reconstructed(root, manifest, entries, register=register)
    assert rep.ok and rep.checked_records > 0
    (root / "stray.txt").write_bytes(b"x")
    assert "UNLISTED_FILE" in {i.code for i in bmod.validate_reconstructed(root, manifest, entries, register=register).errors}
