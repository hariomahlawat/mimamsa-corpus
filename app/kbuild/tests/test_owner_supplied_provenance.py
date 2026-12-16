"""A file the owner supplied is recorded as such: never as crawled, hosted by the Government or an archive facsimile."""
from __future__ import annotations

import pytest

from mimamsa_kbuild import real_corpus


@pytest.mark.parametrize("source,channel,carrier,authority", [
    ("manual_upload", "MANUAL_OWNER", "USER_SUPPLIED", "UNKNOWN"),
    ("indiacode", "CRAWLER", "GOVERNMENT_HOSTED_COPY", "GOVERNMENT_COMPILATION"),
    ("archive", "CRAWLER", "THIRD_PARTY_ARCHIVAL_FACSIMILE", "UNKNOWN"),
])
def test_channel_and_carrier_follow_the_source(source, channel, carrier, authority):
    bs = real_corpus._build_sample()
    rec = bs.document_record({"doc_id": "regulations-x", "doc_type": "regulations", "source": source, "text_method": "pdf_text",
                              "source_url": "urn:x"}, b"%PDF-", 1, "data/raw/x.pdf", "0" * 40)
    policy = rec["status_axes"]["source_authenticity"]["policy_v1"]
    assert rec["provenance"]["acquisition_channel"] == channel
    assert (policy["carrier_provenance"], policy["document_authority"]) == (carrier, authority)
    assert rec["corpus_status"] == "unknown" and rec["source_copy"]["completeness"] == "NOT_CHECKED"
