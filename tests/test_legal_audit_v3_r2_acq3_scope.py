"""R2-ACQ3 (owner decision 2026-12-10 "Re-acquire and fix", proposal P2): the 9 added archive.org item scopes are
exactly the committed archive metadata pins of the 9 release facsimiles, nothing wider; no host is added; the
committed target list names exactly the 10 release doc_ids. Offline: no request is sent."""
import csv
import importlib.util
import json
import pathlib
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
AUDIT = REPO / "legal_knowledge" / "audit_work"
CONFIG = REPO / "config" / "sources.yaml"
R2_TOOLS = AUDIT / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ" / "tools"
ACQ3 = AUDIT / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ3"
SNAPS = [AUDIT / "ACQ-02" / "archive_org_metadata_snapshot_acq02.json", AUDIT / "ACQ-01" / "archive_org_metadata_snapshot.json"]
ROUTE_A = AUDIT / "V3-STREAM-A" / "P2" / "ROUTE_A_REGISTER.jsonl"

R2_ACQ3_ITEMS = {"85365", "83274", "79361", "68677", "46533", "41015", "30211", "30228", "25809"}
DOC_IDS = {
    "act-the-army-amendment-act-1992-no-37-of-1992-act-37-of-1992-f1e69a74",
    "notification-army-second-amendment-rules-1961-s-r-o-1-1961",
    "notification-army-amendment-rules-1964-s-r-o-126-1964",
    "notification-army-2nd-amendment-rules-1965-s-r-o-215-1965",
    "notification-army-amendment-rules-1968-ordinal-blank-as-printed-s-r-o-5-1968",
    "notification-army-amendment-rules-1979-s-r-o-188-1979",
    "notification-army-amendment-rules-1982-s-r-o-246-1982",
    "notification-army-amendment-rules-1987-s-r-o-169-1987",
    "notification-army-amendment-rules-1987-s-r-o-302-1987",
    "notification-army-amendment-rules-1989-s-r-o-332-1989",
}
BASE_HOSTS = {
    "indiacode": ["indiacode.gov.in", "www.indiacode.gov.in", "www.indiacode.nic.in", "indiacode.nic.in"],
    "egazette": ["egazette.gov.in"],
    "archive": ["archive.org"],
}


def _cfg():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def _scopes():
    return _cfg()["sources"]["archive"]["item_scopes"]


def _run(tmp_path):
    sys.path.insert(0, str(R2_TOOLS))
    spec = importlib.util.spec_from_file_location("acquire_r2", R2_TOOLS / "acquire_r2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Run(tmp_path, CONFIG)


def _pins():
    out = {}
    for p in SNAPS:
        for ident, v in json.loads(p.read_text(encoding="utf-8")).items():
            for f in v.get("pdf_files") or v.get("files") or []:
                out[(ident, f["name"])] = (f["md5"], int(f["size"]))
    return out


def test_acq3_scopes_equal_committed_archive_pins():
    pins = _pins()
    acq3 = [s for s in _scopes() if s["identifier"].rsplit(".", 1)[1] in R2_ACQ3_ITEMS]
    assert len(acq3) == 9
    for s in acq3:
        assert (s["md5"], int(s["size"])) == pins[(s["identifier"], s["file"])]
        assert s["file"] == s["identifier"].rsplit(".", 1)[1] + ".pdf"
        assert s["identifier"].startswith("in.gazette.central.w.")


def test_acq3_scopes_are_the_release_copies():
    reg = {json.loads(l)["sha256"]: json.loads(l) for l in ROUTE_A.open(encoding="utf-8")}
    rows = list(csv.DictReader((ACQ3 / "TARGETS_ACQ3.csv").open(encoding="utf-8")))
    assert {r["doc_id"] for r in rows} == DOC_IDS and len(rows) == 10
    sc = {(s["identifier"], s["file"]): s for s in _scopes()}
    for r in rows:
        assert reg[r["release_sha256"]]["doc_id"] == r["doc_id"]
        if r["route"] == "indiacode":
            assert r["identifier"] == "" and r["indiacode_bitstream"] == "8ce21d84-e1bb-4450-87e1-8f99a81f34a1"
            continue
        s = sc[(r["identifier"], r["file"])]
        assert s["md5"] == r["pin_md5"] == r["release_md5"] and int(s["size"]) == int(r["pin_size"]) == int(r["release_size"])


def test_no_host_added():
    cfg = _cfg()
    for k, hosts in BASE_HOSTS.items():
        assert cfg["sources"][k]["allowed_hosts"] == hosts
    for s in cfg["sources"].values():
        for h in s.get("allowed_hosts", []):
            assert "*" not in h and not h.endswith(".archive.org")
            assert h != "backend.indiacode.gov.in"


@pytest.mark.parametrize("ident,fn", [("in.gazette.central.w.1962-01-06.85365", "85365.pdf"),
                                      ("in.gazette.central.w.1989-12-02.25809", "25809.pdf")])
def test_new_items_need_metadata_named_node_and_exact_path(tmp_path, ident, fn):
    r = _run(tmp_path)
    url = f"https://ia601806.us.archive.org/3/items/{ident}/{fn}"
    assert r.check(url) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"
    r.st["archive_nodes"][ident] = ["ia601806.us.archive.org"]
    assert r.check(url) is None
    assert r.check(url.replace(fn, fn.replace(".pdf", "_djvu.txt"))) == "REFUSED_NODE_PATH_NOT_IN_ITEM_SCOPE"
    assert r.check(url.replace("ia601806", "ia901806")) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"


def test_neighbouring_unscoped_items_refused(tmp_path):
    r = _run(tmp_path)
    for ident in ("in.gazette.central.w.1987-05-23.30210", "in.gazette.central.w.1978-02-25.48290",
                  "in.gazette.central.e.1992-09-07.0"):
        with pytest.raises(SystemExit):
            r.register_archive_metadata(ident, b"{}")


def test_off_list_hosts_refused(tmp_path):
    r = _run(tmp_path)
    assert r.check("https://backend.indiacode.gov.in/server/api/core/items/x") == "REFUSED_HOST_NOT_ALLOW_LISTED"
    assert r.check("https://egazette.nic.in/Default.aspx") == "REFUSED_HOST_NOT_ALLOW_LISTED"
    assert r.check("https://indiankanoon.org/") == "REFUSED_BLOCKED_HOST"
    assert r.check("http://egazette.gov.in/Default.aspx") == "REFUSED_NOT_HTTPS"
