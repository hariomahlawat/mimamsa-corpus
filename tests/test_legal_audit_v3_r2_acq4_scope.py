"""R2-ACQ4 (owner decision 2026-12-10 "Approve all three", item (b)): the committed target list is exactly the 7 core
statutes, each fetched only from its India Code bitstream as recorded in the committed corpus inventory, each a C5
PROVENANCE_UNDOCUMENTED copy; no host and no item scope is added. Offline: no request is sent."""
import csv
import json
import pathlib

import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
AUDIT = REPO / "legal_knowledge" / "audit_work"
CONFIG = REPO / "config" / "sources.yaml"
ACQ4 = AUDIT / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ4"
INVENTORY = AUDIT / "C10-RECONCILIATION" / "outputs" / "UNIFIED_CORPUS_INVENTORY.csv"
C5 = AUDIT / "SOURCE-LIBRARY-C5" / "registers" / "source_copy_register.csv"

DOC_IDS = {"act-army-1950", "rules-army-rules-1954", "act-armed-forces-tribunal-2007", "act-armed-forces-tribunal-2007-hi",
           "act-bnss-2023", "act-bsa-2023", "act-the-tribunals-reforms-act-2026"}


def _targets():
    return list(csv.DictReader((ACQ4 / "TARGETS_ACQ4.csv").open(encoding="utf-8")))


def test_targets_are_exactly_the_seven_statutes():
    t = _targets()
    assert {r["doc_id"] for r in t} == DOC_IDS and len(t) == 7


def test_each_target_is_its_inventory_bitstream_and_a_c5_undocumented_copy():
    inv = {r["sha256"]: r for r in csv.DictReader(INVENTORY.open(encoding="utf-8"))}
    c5 = {}
    for r in csv.DictReader(C5.open(encoding="utf-8")):
        c5.setdefault(r["sha256"], set()).add(r["copy_evidence_class"])
    for r in _targets():
        row = inv[r["corpus_raw_sha256"]]
        assert row["source_url"] == r["corpus_source_url"]
        assert r["corpus_source_url"] == f"https://indiacode.gov.in/server/api/core/bitstreams/{r['bitstream_uuid']}/content"
        assert int(row["bytes"]) == int(r["corpus_raw_bytes"])
        assert "PROVENANCE_UNDOCUMENTED_COPY" in c5[r["corpus_raw_sha256"]]


def test_no_host_or_scope_added_for_acq4():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert cfg["sources"]["indiacode"]["allowed_hosts"] == ["indiacode.gov.in", "www.indiacode.gov.in",
                                                             "www.indiacode.nic.in", "indiacode.nic.in"]
    assert len(cfg["sources"]["archive"]["item_scopes"]) == 31
    for s in cfg["sources"].values():
        assert "backend.indiacode.gov.in" not in s.get("allowed_hosts", [])


def test_plan_and_dry_run_stay_on_the_seven_bitstreams():
    uuids = {r["bitstream_uuid"] for r in _targets()}
    plan = list(csv.DictReader((ACQ4 / "PLAN_INDIACODE.csv").open(encoding="utf-8")))
    assert {r["host"] for r in plan} == {"indiacode.gov.in"}
    assert sum(int(r["max_requests"]) for r in plan) <= 150
    for line in (ACQ4 / "DRY_RUN.jsonl").read_text(encoding="utf-8").splitlines():
        x = json.loads(line)
        if x["status"] == "WOULD_FETCH":
            assert x["url"].startswith("https://indiacode.gov.in/server/api/core/bitstreams/")
            assert x["url"].split("/")[7] in uuids
        else:
            assert x["target"] == "negative" and x["status"].startswith("REFUSED")
