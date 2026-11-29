import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c16_b01_verify as b01


def test_transfer_checksum_verification_rejects_tamper_and_unlisted_file(tmp_path):
    package=tmp_path/"package";package.mkdir()
    allowed=package/"exchange";allowed.mkdir();(allowed/"GENERATION.json").write_bytes(b"good")
    digest=b01.sha(b"good")
    (package/"TRANSFER_SHA256SUMS").write_text(f"{digest}  exchange/GENERATION.json\n",encoding="utf-8")
    assert b01.verify_transfer_checksums(package)["files"]==1
    (allowed/"GENERATION.json").write_bytes(b"tampered")
    with pytest.raises(ValueError,match="checksum mismatch"):
        b01.verify_transfer_checksums(package)
    (allowed/"GENERATION.json").write_bytes(b"good");(package/"unlisted.bin").write_bytes(b"no")
    with pytest.raises(ValueError,match="exact package population"):
        b01.verify_transfer_checksums(package)


def test_copy_coverage_requires_exact_nonempty_identity_set_and_active_release():
    expected={("doc-a","a"*64)}
    copies=[{"doc_id":"doc-a","sha256":"a"*64,"outcome":"HELD","served":False}]
    result=b01.assess_copy_coverage(expected,copies,"R1","R1")
    assert result["exact_copy_coverage"] is True
    with pytest.raises(ValueError,match="copy identity coverage"):
        b01.assess_copy_coverage(expected,copies+[{"doc_id":"extra","sha256":"b"*64}],"R1","R1")
    with pytest.raises(ValueError,match="nonempty"):
        b01.assess_copy_coverage(set(),[],"R1","R1")
    with pytest.raises(ValueError,match="active release"):
        b01.assess_copy_coverage(expected,copies,"R1","other")


def test_expected_copy_keys_come_from_admission_subjects(tmp_path):
    path=tmp_path/"admissions.jsonl"
    path.write_text(json.dumps({"subject":{"doc_id":"doc-a","source_copy_sha256":"a"*64}})+"\n",encoding="utf-8")
    assert b01.expected_copy_keys(path)=={("doc-a","a"*64)}
