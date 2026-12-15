"""HTTPS-only fetching (require_https) and the DESW allow-list (HK-1, ported from PR #8 and PR #9).
DESW is prepared configuration only: downloads are not authorised. Offline."""
import socket

import pytest
import yaml

from crawler.cli import DISCOVERERS, main
from crawler.config import DEFAULT_CONFIG, check_config, load_config

EXPECTED = {
    "rules-entitlement-casualty-pensionary-awards-2023": "https://desw.gov.in/sites/default/files/Entitlement%20Rules%202023.pdf",
    "rules-entitlement-casualty-pensionary-awards-2023-alt": "https://desw.gov.in/sites/default/files/2026-10/Entitlement%20Rules%202023.pdf",
    "manual-guide-medical-officers-military-pensions-2023": "https://desw.gov.in/sites/default/files/2026-10/GMO%202023.pdf",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("network access attempted in an offline test")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def cfg():
    return load_config(DEFAULT_CONFIG)


def write_cfg(tmp_path, mutate):
    raw = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    mutate(raw)
    p = tmp_path / "sources.yaml"
    p.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return p


# ------------------------------------------------------------ require_https
def test_https_required_globally(cfg):
    assert cfg.defaults.get("require_https") is True
    for name in cfg.sources:
        assert cfg.requires_https(name), name


def test_plain_http_refused_for_every_source(cfg):
    for name in cfg.sources:
        for host in sorted(cfg.allowed_hosts(name)):
            assert cfg.is_url_allowed(name, f"https://{host}/x.pdf")[0], (name, host)
            ok, why = cfg.is_url_allowed(name, f"http://{host}/x.pdf")
            assert not ok and "HTTPS" in why, (name, host, why)


def test_source_cannot_switch_global_https_rule_off(tmp_path):
    c = load_config(write_cfg(tmp_path, lambda r: r["sources"]["desw"].__setitem__("require_https", False)))
    assert not c.is_url_allowed("desw", "http://desw.gov.in/x.pdf")[0]


def test_per_source_require_https_without_global_default(tmp_path):
    def m(r):
        r["defaults"].pop("require_https")
        r["sources"]["indiacode"].pop("require_https", None)
    c = load_config(write_cfg(tmp_path, m))
    assert not c.is_url_allowed("desw", "http://desw.gov.in/x.pdf")[0]          # source flag alone suffices
    assert c.is_url_allowed("indiacode", "http://indiacode.gov.in/x.pdf")[0]     # neither set: old behaviour


def test_non_boolean_require_https_is_a_config_error(tmp_path):
    c = load_config(write_cfg(tmp_path, lambda r: r["sources"]["desw"].__setitem__("require_https", "yes")))
    assert any("require_https" in e for e in check_config(c).errors)


def test_malformed_document_pin_is_a_config_error(tmp_path):
    c = load_config(write_cfg(tmp_path, lambda r: r["sources"]["desw"]["documents"][0].__setitem__("expected_sha256", "abc")))
    assert any("expected_sha256" in e for e in check_config(c).errors)


# ------------------------------------------------------------ DESW allow-list
def test_exact_documents(cfg):
    assert {d["doc_id"]: d["url"] for d in cfg.source("desw")["documents"]} == EXPECTED


def test_https_exact_host_only(cfg):
    assert cfg.allowed_hosts("desw") == {"desw.gov.in"}
    for url in EXPECTED.values():
        assert url.startswith("https://desw.gov.in/")
        assert cfg.is_url_allowed("desw", url)[0]
    for bad in ["http://desw.gov.in/x.pdf", "ftp://desw.gov.in/x.pdf", "https://www.desw.gov.in/x", "https://desw.gov.in.evil.com/x",
                "https://pcdapension.nic.in/x", "http://103.154.2.123/x.pdf"]:
        assert not cfg.is_url_allowed("desw", bad)[0], bad


def test_desw_is_disabled_and_not_authorised_for_download(cfg):
    src = cfg.source("desw")
    assert src.get("require_https") is True
    assert not src.get("enabled") and "desw" not in cfg.enabled_sources()
    assert src.get("download_authorised") is False and not cfg.download_authorised("desw")
    assert DISCOVERERS["desw"].__name__.endswith("direct")


def test_fetch_command_refuses_desw_before_any_request(tmp_path, capsys):
    rc = main(["--root", str(tmp_path), "fetch", "--source", "desw", "--yes-download"])
    assert rc == 3
    assert "download_authorised" in capsys.readouterr().err
    assert not (tmp_path / "state" / "crawl.sqlite").exists()
    assert not (tmp_path / "data").exists()


def test_config_ok(cfg):
    assert check_config(cfg).errors == []
