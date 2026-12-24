# Initial exclusion media: prepare (unsigned) -> sign (authority) -> complete (verified with the site's own check).
# Throwaway Ed25519 keys generated in the test's temp folder only.
import json
import os
import subprocess
import sys

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(REPO, "tools", "release", "exclusion_media.py")
REG = os.path.join(REPO, "config", "restricted_material.json")


def run(*args):
    p = subprocess.run([sys.executable, "-I", TOOL, *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def key(tmp, name="k"):
    sk = Ed25519PrivateKey.generate()
    raw = sk.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    (tmp / name).write_bytes(raw)
    return tmp / name, sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


@pytest.mark.parametrize("holder", ["OWNER", "DEVELOPMENT"])
def test_prepare_sign_complete_verify(tmp_path, holder):
    code, req = run("prepare", "--register", REG, "--issued-at", "2026-12-16T00:00:00Z", "--holder", holder, "--out", tmp_path / "req")
    assert code == 0, req
    assert not (tmp_path / "req" / "u.sig").exists()            # prepare never signs
    u = json.loads((tmp_path / "req" / "u.json").read_bytes())
    assert u["sequence"] == 1 and u["withdrawals"] == [] and u["register_json"] == open(REG, encoding="utf-8", newline="").read()
    kf, pub = key(tmp_path)
    code, s = run("sign", "--request", tmp_path / "req", "--key-file", kf)
    assert code == 0 and s["public_key_hex"] == pub, s
    code, m = run("complete", "--request", tmp_path / "req", "--public-key-hex", pub, "--signature", tmp_path / "req" / "u.sig", "--out", tmp_path / "media")
    assert code == 0 and m["ok"] and m["u_json_sha256"] == req["u_json_sha256"], m
    t = json.loads((tmp_path / "media" / "TRUST_LIST.json").read_text())
    assert t["keys"][0]["key_id"].startswith("dev-") == (holder == "DEVELOPMENT") and t["keys"][0]["purposes"] == ["register"]
    assert run("verify", "--media", tmp_path / "media")[0] == 0


def test_production_refuses_test_media_and_their_folder_says_test_only(tmp_path):
    # the owner allowed a test-only key for the installation test alone (24 December 2026)
    sys.path.insert(0, os.path.join(REPO, "app", "contract"))
    from mimamsa_contract.exclusions import ExclusionError, accept_exclusion_update
    from mimamsa_contract.trust import parse_trust_list
    hashes = set()
    for holder in ("DEVELOPMENT", "OWNER"):
        d = tmp_path / holder; d.mkdir()
        _, req = run("prepare", "--register", REG, "--issued-at", "2026-12-16T00:00:00Z", "--holder", holder, "--out", d / "req")
        hashes.add(req["u_json_sha256"])
        kf, pub = key(d)
        run("sign", "--request", d / "req", "--key-file", kf)
        assert run("complete", "--request", d / "req", "--public-key-hex", pub, "--signature", d / "req" / "u.sig", "--out", d / "media")[0] == 0
        m = d / "media"; trust = parse_trust_list(json.loads((m / "TRUST_LIST.json").read_text()))
        args = ((m / "u.json").read_bytes(), (m / "u.sig").read_bytes(), trust, 0)
        assert (m / "TEST_ONLY.txt").exists() == (holder == "DEVELOPMENT")
        if holder == "OWNER": assert accept_exclusion_update(*args, mode="production").sequence == 1
        else:
            with pytest.raises(ExclusionError, match="not signed by a trusted register key"): accept_exclusion_update(*args, mode="production")
    assert len(hashes) == 1      # the signed bytes do not depend on who holds the key


def test_complete_refuses_a_signature_from_another_key(tmp_path):
    run("prepare", "--register", REG, "--issued-at", "2026-12-16T00:00:00Z", "--out", tmp_path / "req")
    kf, _ = key(tmp_path, "a")
    _, other = key(tmp_path, "b")
    run("sign", "--request", tmp_path / "req", "--key-file", kf)
    code, m = run("complete", "--request", tmp_path / "req", "--public-key-hex", other, "--signature", tmp_path / "req" / "u.sig", "--out", tmp_path / "media")
    assert code == 2 and "does not verify" in m["refused"] and not (tmp_path / "media").exists()


def test_sign_refuses_a_changed_request(tmp_path):
    run("prepare", "--register", REG, "--issued-at", "2026-12-16T00:00:00Z", "--out", tmp_path / "req")
    p = tmp_path / "req" / "u.json"
    p.write_bytes(p.read_bytes().replace(b'"withdrawals": []', b'"withdrawals": [{"doc_id": "x", "reason": "y"}]'))
    kf, _ = key(tmp_path)
    code, m = run("sign", "--request", tmp_path / "req", "--key-file", kf)
    assert code == 2 and "not the approved request" in m["refused"] and not (tmp_path / "req" / "u.sig").exists()


def test_prepare_refuses_a_register_other_than_the_release_pin(tmp_path):
    rel = tmp_path / "rel"; rel.mkdir()
    (rel / "RELEASE.json").write_text(json.dumps({"restricted_material": {"config_sha256": "0" * 64}}))
    code, m = run("prepare", "--register", REG, "--release", rel, "--issued-at", "2026-12-16T00:00:00Z", "--out", tmp_path / "req")
    assert code == 2 and "pinned register" in m["refused"]


@pytest.mark.parametrize("seed", [b" " + bytes(range(1, 31)) + b"\n", b"\t" * 32])
def test_a_raw_key_whose_bytes_are_whitespace_values_signs(tmp_path, seed):
    # a raw 32-byte key is used exactly as read; only the hex form is whitespace-trimmed
    run("prepare", "--register", REG, "--issued-at", "2026-12-16T00:00:00Z", "--out", tmp_path / "req")
    sk = Ed25519PrivateKey.from_private_bytes(seed)
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    (tmp_path / "raw").write_bytes(seed)
    (tmp_path / "hex").write_bytes(seed.hex().encode() + b"\r\n")
    for kf in ("raw", "hex"):
        code, s = run("sign", "--request", tmp_path / "req", "--key-file", tmp_path / kf)
        assert code == 0 and s["public_key_hex"] == pub, (kf, s)
