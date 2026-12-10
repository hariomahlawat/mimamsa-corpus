"""R2-ACQ2 (owner decision 2026-12-10, remaining 1958-1972 public Gazette instruments): the 13 added archive.org
item scopes are exactly the committed C13 pins, nothing wider. Offline: no request is sent."""
import csv
import importlib.util
import pathlib
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
AUDIT = REPO / "legal_knowledge" / "audit_work"
CONFIG = REPO / "config" / "sources.yaml"
R2_TOOLS = AUDIT / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ" / "tools"
ACQ2 = AUDIT / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ2"
NODES = AUDIT / "C13-A7-ACQUISITION" / "allowlist" / "ARCHIVE_ITEM_NODES.csv"

R2_ACQ_ITEMS = {"100216", "88375", "88376", "88383", "76274", "72289", "68684", "55730", "55738"}
R2_ACQ2_ITEMS = {"95784", "95984", "90633", "88377", "83271", "83272", "83273", "83284", "83285",
                 "73211", "75707", "63332", "59085"}


def _scopes():
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["sources"]["archive"]["item_scopes"]


def _run(tmp_path):
    sys.path.insert(0, str(R2_TOOLS))
    spec = importlib.util.spec_from_file_location("acquire_r2", R2_TOOLS / "acquire_r2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Run(tmp_path, CONFIG)


R2_ACQ3_ITEMS = {"85365", "83274", "79361", "68677", "46533", "41015", "30211", "30228", "25809"}   # R2-ACQ3 (P2), pinned there


def test_scope_set_is_exactly_r2_acq_plus_r2_acq2():
    got = {s["identifier"].rsplit(".", 1)[1] for s in _scopes()}
    assert got == R2_ACQ_ITEMS | R2_ACQ2_ITEMS | R2_ACQ3_ITEMS
    assert len(_scopes()) == len(got)                      # no duplicate entries


def test_acq2_scopes_equal_c13_pins_and_years():
    pins = {r["identifier"]: r for r in csv.DictReader(NODES.open(encoding="utf-8"))}
    for s in _scopes():
        if s["identifier"].rsplit(".", 1)[1] not in R2_ACQ2_ITEMS:
            continue
        p = pins[s["identifier"]]
        assert (s["file"], s["md5"], int(s["size"])) == (p["file"], p["file_md5"], int(p["file_size"]))
        assert s["identifier"].startswith("in.gazette.central.w.")
        assert 1958 <= int(s["identifier"].split(".")[4][:4]) <= 1972


def test_committed_target_list_matches_config():
    rows = list(csv.DictReader((ACQ2 / "TARGETS_ACQ2.csv").open(encoding="utf-8")))
    assert {r["numeric_id"] for r in rows} == R2_ACQ2_ITEMS
    sc = {(s["identifier"], s["file"]): s for s in _scopes()}
    for r in rows:
        s = sc[(r["identifier"], r["file"])]
        assert s["md5"] == r["md5"] and int(s["size"]) == int(r["size"])
        assert r["c9_held_state"] == "NOT_HELD"


def test_allowed_hosts_unchanged_no_node_no_wildcard():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert cfg["sources"]["archive"]["allowed_hosts"] == ["archive.org"]
    for s in cfg["sources"].values():
        for h in s.get("allowed_hosts", []):
            assert "*" not in h and not h.endswith(".us.archive.org") and not h.endswith(".ca.archive.org")


@pytest.mark.parametrize("ident,fn", [("in.gazette.central.w.1960-10-22.88377", "88377.pdf"),
                                      ("in.gazette.central.w.1972-02-19.59085", "59085.pdf")])
def test_new_items_need_metadata_named_node_and_exact_path(tmp_path, ident, fn):
    r = _run(tmp_path)
    url = f"https://ia802806.us.archive.org/27/items/{ident}/{fn}"
    assert r.check(url) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"
    r.st["archive_nodes"][ident] = ["ia802806.us.archive.org"]
    assert r.check(url) is None
    assert r.check(url.replace(fn, fn.replace(".pdf", "_djvu.txt"))) == "REFUSED_NODE_PATH_NOT_IN_ITEM_SCOPE"
    assert r.check(url.replace("ia802806", "ia902806")) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"


def test_items_outside_the_years_still_refused(tmp_path):
    r = _run(tmp_path)
    with pytest.raises(SystemExit):
        r.register_archive_metadata("in.gazette.central.w.1978-02-25.48290", b"{}")
    with pytest.raises(SystemExit):
        r.register_archive_metadata("in.gazette.central.w.1963-01-19.84713", b"{}")   # held research copy, not a target
    # (was 83274; R2-ACQ3 scoped 83274 under the owner's P2 decision; 84713 is another held, unscoped copy)
