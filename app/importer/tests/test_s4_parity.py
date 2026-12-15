"""C16 S4-02: the streaming importer against the frozen S3-A reference (in-memory records).

CI runs the WHOLE importer suite a second time with MIMAMSA_IMPORTER_PARITY=1 (app-ci.yml), so every import any test
makes, including every refusal fixture (DA, E, N, C16 contract negatives N01-N54 and X01-X35, receipt negatives,
classification, crash points), is compared with the reference: ImportResult field by field and the site tree byte for
byte. The tests here keep the hook itself honest and cover the refusal fixtures in the default run too."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "contract")]

from da_cases import REPLACEMENT, Harness, derived, document  # noqa: E402
from mimamsa_importer import parity, reference_s3a  # noqa: E402


@pytest.fixture
def hn(tmp_path):
    return Harness(tmp_path)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("MIMAMSA_IMPORTER_PARITY", "1")


def test_parity_hook_compares_and_detects_a_difference(hn, tmp_path, on, monkeypatch):
    site = tmp_path / "site"
    assert hn.run(hn.bundle(), site).activated              # compared: identical
    real = reference_s3a.import_release

    def drifted(*a, **k):
        r = real(*a, **k)
        r.unresolved.append({"kind": "document", "id": "x", "reasons": ["drift"]})
        return r
    monkeypatch.setattr(reference_s3a, "import_release", drifted)
    b2 = hn.bundle(docs=[document(REPLACEMENT)], copies=[REPLACEMENT], derived_recs=[], texts={})
    with pytest.raises(parity.ParityError):
        hn.run(b2, site)


@pytest.mark.parametrize("variant", ["control", "size", "page_count", "mime", "derivative_hash", "missing_text", "flipped"])
def test_refusals_and_quarantines_equal_the_reference(hn, tmp_path, on, variant):
    """A sample of the DA refusal fixtures under the hook in the default run (the full suite runs in CI with it)."""
    kw = {}
    if variant == "size":
        d = document()
        d["source_copy"]["bytes"] += 1
        kw = {"docs": [d]}
    elif variant == "page_count":
        d = document()
        d["source_copy"]["page_count"] = 9
        kw = {"docs": [d]}
    elif variant == "mime":
        d = document()
        d["source_copy"]["mime_type"] = "application/pdf"
        kw = {"docs": [d]}
    elif variant == "derivative_hash":
        t = derived()
        t["text_sha256"] = "0" * 64
        kw = {"derived_recs": [t]}
    elif variant == "missing_text":
        kw = {"texts": {}}
    elif variant == "flipped":
        kw = {"flip": True}
    hn.run(hn.bundle(**kw), tmp_path / "site")   # any difference raises ParityError
