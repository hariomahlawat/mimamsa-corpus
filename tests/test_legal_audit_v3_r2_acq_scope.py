"""R2-ACQ (owner decision C1, 2026-12-10): archive.org storage nodes are reachable only item by item.

Offline: no request is sent. Checks the scope logic of the R2-ACQ fetch helper against the real config.
"""
import importlib.util
import pathlib
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
TOOLS = REPO / "legal_knowledge" / "audit_work" / "V3-STREAM-A" / "V3A_FIXES" / "R2_ACQ" / "tools"
CONFIG = REPO / "config" / "sources.yaml"
ITEM = "in.gazette.central.w.1956-04-21.100216"
GOOD = f"https://ia800804.us.archive.org/35/items/{ITEM}/100216.pdf"


def _run(tmp_path):
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location("acquire_r2", TOOLS / "acquire_r2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Run(tmp_path, CONFIG)


def test_config_scopes_are_items_not_hosts():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    arch = cfg["sources"]["archive"]
    assert arch["allowed_hosts"] == ["archive.org"]          # no storage node, no wildcard
    scopes = arch["item_scopes"]
    assert len(scopes) == 31                                 # 9 (R2-ACQ) + 13 (R2-ACQ2) + 9 (R2-ACQ3); exact set: test_legal_audit_v3_r2_acq3_scope.py
    for s in scopes:
        assert set(s) == {"identifier", "file", "md5", "size"}
        assert s["identifier"].startswith("in.gazette.central.w.19")
        assert 1956 <= int(s["identifier"].split(".")[4][:4]) <= 1989   # 1974 -> 1989 for R2-ACQ3 (each year pinned per item there)
        assert len(s["md5"]) == 32 and s["size"] > 0
    for h in cfg["sources"].values():
        assert not any("*" in x for x in h.get("allowed_hosts", []))


def test_node_refused_until_metadata_names_it(tmp_path):
    r = _run(tmp_path)
    assert r.check(GOOD) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"
    r.st["archive_nodes"][ITEM] = ["ia800804.us.archive.org"]
    assert r.check(GOOD) is None
    assert r.check(GOOD.replace("ia800804", "ia600804")) == "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"


def test_node_paths_outside_item_scope_refused(tmp_path):
    r = _run(tmp_path)
    r.st["archive_nodes"][ITEM] = ["ia800804.us.archive.org"]
    for url in (f"https://ia800804.us.archive.org/35/items/{ITEM}/100216_djvu.txt",
                f"https://ia800804.us.archive.org/35/items/{ITEM}/100216.pdf?x=1",
                "https://ia800804.us.archive.org/29/items/in.gazette.central.w.1978-02-25.48290/48290.pdf",
                "https://ia800804.us.archive.org/"):
        assert r.check(url) == "REFUSED_NODE_PATH_NOT_IN_ITEM_SCOPE", url
    assert r.check(GOOD.replace("https://", "http://")) == "REFUSED_NOT_HTTPS"


def test_other_hosts_unchanged(tmp_path):
    r = _run(tmp_path)
    assert r.check("https://indiankanoon.org/doc/1/") == "REFUSED_BLOCKED_HOST"
    assert r.check("https://egazette.nic.in/Default.aspx") == "REFUSED_HOST_NOT_ALLOW_LISTED"
    assert r.check("https://indianarmy.nic.in/") == "REFUSED_HOST_NOT_ALLOW_LISTED"
    assert r.check("https://egazette.gov.in/Default.aspx") is None
    assert r.check(f"https://archive.org/metadata/{ITEM}") is None


def test_metadata_registration_refuses_unscoped_item(tmp_path):
    r = _run(tmp_path)
    import pytest
    with pytest.raises(SystemExit):
        r.register_archive_metadata("in.gazette.central.w.1978-02-25.48290", b"{}")
    got = r.register_archive_metadata(ITEM, b'{"server":"ia800804.us.archive.org","d1":"ia600804.us.archive.org",'
                                            b'"d2":"evil.example.org","dir":"/35/items/x","files":[]}')
    assert got["nodes"] == ["ia600804.us.archive.org", "ia800804.us.archive.org"]
