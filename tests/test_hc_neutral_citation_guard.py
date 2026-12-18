"""Owner-relayed rule (18 Dec 2026, P&H identity audit): a High Court neutral citation is taken only from the court
listing, never read from the judgment file (the P&H margin stamp is a small raster that is not reliably legible).
These tests pin the two paths that could otherwise fill it from stored text."""
from pipeline import judgments


def test_high_court_record_never_takes_neutral_citation_from_the_file():
    meta = {"dataset": "indian-high-court-judgments", "year": 2025, "court_key": "ph", "court_name": "Punjab and Haryana High Court",
            "filename": "PHHC011049532024_1_2025-01-13.pdf",
            "title": "CWP/20062/2024 of EXAMPLE PETITIONER Vs UNION OF INDIA",
            "index": {"decision_date": "2025-01-13", "case_id": "2025:PHHC:004512", "cnr": "PHHC011049532024"}}
    doc = judgments.build_doc({"fetched_at": "2026-12-01T00:00:00Z", "url": "https://example.invalid/x.pdf"}, meta, {})
    assert doc["neutral_citation"] is None
    assert doc["case_numbers"] == ["CWP/20062/2024"]


def test_metadata_overlays_cannot_set_neutral_citation():
    from app.kbuild.mimamsa_kbuild import metadata_overlays as mo
    assert "neutral_citation" not in mo.FIELDS
