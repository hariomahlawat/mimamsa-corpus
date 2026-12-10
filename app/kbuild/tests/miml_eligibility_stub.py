"""TEST STUB of C4's shared eligibility module (tools/legal_audit/miml_public_eligibility.py, c9ec86d0) for kbuild
builds over the CP-1 fixture, whose synthetic store and fixture mirror the real module cannot read. kbuild reaches it
only through the DEVELOPMENT-only MIMAMSA_MIML_ELIGIBILITY_MODULE override that conftest sets. Same return shape as
the real load_basis: {..., "revisions": {register name: sha256}}. MIMAMSA_TEST_ELIGIBILITY_BASIS (a JSON object)
replaces the revisions in tests that change a register."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def load_basis(repo) -> dict:
    if os.environ.get("MIMAMSA_TEST_ELIGIBILITY_BASIS"):
        return {"revisions": json.loads(os.environ["MIMAMSA_TEST_ELIGIBILITY_BASIS"])}
    reg = (Path(repo) / "config" / "restricted_material.json").read_bytes().replace(b"\r\n", b"\n")
    return {"revisions": {"restricted_register": hashlib.sha256(reg).hexdigest()}}
