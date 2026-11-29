import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import c16_preservation_upload as upload


def test_upload_plan_requires_explicit_external_authority(tmp_path):
    row={"kind":"ORIGINAL","identity_type":"original_sha256","sha256":"a"*64,"bytes":4,
         "local_path":str(tmp_path/"a"),"preservation":"PENDING_EXTERNAL_STORAGE_ELIGIBILITY"}
    with pytest.raises(ValueError,match="external-storage authority"):
        upload.plan_batches([row],"generation",100)


def test_upload_batches_are_additive_content_addressed_and_restartable(tmp_path):
    paths=[];rows=[]
    for index,data in enumerate((b"aaaa",b"bb")):
        path=tmp_path/str(index);path.write_bytes(data);paths.append(path)
        digest=upload.sha_file(path)
        rows.append({"kind":"OCR_TEXT","identity_type":"representation_sha256","sha256":digest,"bytes":len(data),
                     "local_path":str(path),"preservation":"AUTHORISED_EXTERNAL_STORAGE","external_authority_id":"OWNER-1",
                     "remote_disposition":"UPLOAD_REQUIRED"})
    plan=upload.plan_batches(rows,"generation",4)
    assert len(plan["batches"])==2
    assert all(item["remote_path"].startswith("generation/objects/sha256/")
               for batch in plan["batches"] for item in batch["objects"])
    assert all(batch["state"]=="PENDING" for batch in plan["batches"])
