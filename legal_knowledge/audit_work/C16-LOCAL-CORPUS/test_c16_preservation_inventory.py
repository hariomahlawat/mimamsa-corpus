import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import c16_preservation_inventory as inventory


def test_authorised_rows_require_recoverable_exact_bytes_and_exclude_held(tmp_path):
    artifact=tmp_path/"text.txt";artifact.write_bytes(b"verified")
    row={"kind":"NATIVE_TEXT","identity_type":"representation_sha256","sha256":inventory.sha_file(artifact),
         "bytes":artifact.stat().st_size,"local_path":str(artifact),"preservation":"AUTHORISED_EXTERNAL_STORAGE",
         "external_authority_id":"OWNER-1"}
    assert inventory.verify_authorised_rows([row])==[row]
    with pytest.raises(ValueError,match="held or unassessed"):
        inventory.verify_authorised_rows([{**row,"preservation":"HELD_LOCAL"}])
    artifact.write_bytes(b"changed")
    with pytest.raises(ValueError,match="recoverability"):
        inventory.verify_authorised_rows([row])


def test_typed_remote_reconciliation_requires_type_hash_and_bytes():
    local=[{"identity_type":"original_sha256","sha256":"a"*64,"bytes":10}]
    matching=[{"identity_type":"original_sha256","sha256":"a"*64,"bytes":10,"path":"objects/a"}]
    assert inventory.reconcile_typed_remote(local,matching)[0]["remote_disposition"]=="REMOTE_IDENTICAL"
    wrong_type=[{"identity_type":"representation_sha256","sha256":"a"*64,"bytes":10,"path":"objects/a"}]
    wrong_bytes=[{"identity_type":"original_sha256","sha256":"a"*64,"bytes":11,"path":"objects/a"}]
    assert inventory.reconcile_typed_remote(local,wrong_type)[0]["remote_disposition"]=="UPLOAD_REQUIRED"
    assert inventory.reconcile_typed_remote(local,wrong_bytes)[0]["remote_disposition"]=="UPLOAD_REQUIRED"


def test_sanitised_summary_contains_no_local_paths_or_sensitive_metadata():
    rows=[{"kind":"ORIGINAL","identity_type":"original_sha256","sha256":"a"*64,"bytes":4,
           "local_path":"E:/private/client.pdf","preservation":"HELD_LOCAL","sensitive_metadata":{"client":"x"}}]
    summary=inventory.sanitised_summary(rows,"revision")
    encoded=str(summary)
    assert "private" not in encoded and "client" not in encoded
    assert summary["held"]["count"]==1
