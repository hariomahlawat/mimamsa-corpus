"""Initial exclusion media for a new site (the register authority's signed initial exclusion update and trust list).

A new site uses the signed exclusion channel; Setup's LoadCorpus needs `-ExclusionMedia <dir>` holding TRUST_LIST.json
(the authority's public `register` key and its `trust_list` key), u.json (the initial exclusion_update) and u.sig (raw 64-byte Ed25519 over the
exact bytes of u.json). Issuing them is a REGISTER-AUTHORITY action (owner decision); this tool separates the steps so
that nobody but the authority ever handles its private key:

  prepare   (anyone)            the final, unsigned u.json bytes + a trust-list template + REQUEST.json (hashes to approve)
  sign      (register authority, on its own host)   u.sig from its private key file; never run by Setup or the build
  complete  (anyone)            fills the trust list with the authority's two PUBLIC keys, then verifies u.sig with the same
                                code the site runs (accept_exclusion_update) and writes the media folder
  verify    (anyone)            re-verifies a media folder

The initial update carries the release's pinned restricted-material register (register_json byte-for-byte; its sha256
must equal RELEASE.json restricted_material.config_sha256 when --release is given) and no withdrawals.

The `trust_list` key signs the next trust list when a key is lost or replaced (Setup step AcceptTrustList). It is a second key, kept
apart from the register key: a site installed without it could never replace a lost key, and the owner's sheet is not made for one.
"""
import argparse
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "app", "contract"))

PLACEHOLDER = "<REGISTER AUTHORITY PUBLIC KEY: 64 hex characters>"
PLACEHOLDER_LIST = "<TRUST LIST PUBLIC KEY: 64 hex characters>"


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def write_bytes(path, b):
    with open(path, "wb") as f:
        f.write(b)


def prepare(a):
    reg = open(a.register, "rb").read()
    if reg.startswith(b"\xef\xbb\xbf"):
        raise Refused("register file has a UTF-8 BOM")
    if a.release:
        pin = json.load(open(os.path.join(a.release, "RELEASE.json"), encoding="utf-8"))["restricted_material"]["config_sha256"]
        if pin != sha(reg):
            raise Refused(f"register sha256 {sha(reg)} is not the release's pinned register {pin}")
    from mimamsa_contract.restricted import register_from_bytes
    register_from_bytes(reg, "exclusion_update")          # the site refuses an invalid or empty register; so do we
    u = {"contract_version": "1.0.0", "record_kind": "exclusion_update", "sequence": 1, "issued_at": a.issued_at,
         "register_sha256": sha(reg), "register_json": reg.decode("utf-8"), "withdrawals": []}
    ub = json.dumps(u, sort_keys=True).encode("utf-8")
    trust = {"contract_version": "1.0.0", "record_kind": "trust_list", "sequence": 1, "issued_at": a.issued_at,
             "keys": [{"key_id": "<sha256 of the raw public key" + (", prefixed dev-" if a.holder == "DEVELOPMENT" else "") + ">",
                       "public_key_hex": h, "holder": a.holder, "purposes": [p],
                       "valid_until": a.valid_until, "revoked": False} for h, p in ((PLACEHOLDER, "register"), (PLACEHOLDER_LIST, "trust_list"))]}
    os.makedirs(a.out, exist_ok=False)
    write_bytes(os.path.join(a.out, "u.json"), ub)
    write_bytes(os.path.join(a.out, "TRUST_LIST.template.json"), json.dumps(trust, indent=2).encode("utf-8"))
    req = {"purpose": "initial exclusion media (register authority signature requested; NOT signed, NOT issued)",
           "u_json_sha256": sha(ub), "u_json_bytes": len(ub), "register_sha256": sha(reg),
           "register_items": [i.get("restriction_id") for i in json.loads(reg).get("items", [])],
           "sequence": 1, "withdrawals": 0, "holder": a.holder, "issued_at": a.issued_at, "valid_until": a.valid_until,
           "release": os.path.abspath(a.release) if a.release else None,
           "sign_with": "python tools/release/exclusion_media.py sign --request <this folder> --key-file <authority key> (authority host only)"}
    write_bytes(os.path.join(a.out, "REQUEST.json"), json.dumps(req, indent=2).encode("utf-8"))
    return req


def sign(a):
    # Register authority only. The key file holds the raw 32-byte Ed25519 private key (or 64 hex characters).
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = open(a.key_file, "rb").read()
    if len(raw) != 32:
        # the textual hex form only: a raw 32-byte key is used exactly as read (its bytes may be whitespace values)
        text = raw.strip()
        try:
            raw = bytes.fromhex(text.decode("ascii")) if len(text) == 64 else raw
        except (UnicodeDecodeError, ValueError):
            raise Refused("key file must hold a raw 32-byte Ed25519 private key or its 64-character hex form")
    if len(raw) != 32:
        raise Refused("key file must hold a raw 32-byte Ed25519 private key or its 64-character hex form")
    sk = Ed25519PrivateKey.from_private_bytes(raw)
    ub = open(os.path.join(a.request, "u.json"), "rb").read()
    want = json.load(open(os.path.join(a.request, "REQUEST.json"), encoding="utf-8"))["u_json_sha256"]
    if sha(ub) != want:
        raise Refused("u.json is not the approved request (sha256 differs); nothing was signed")
    write_bytes(os.path.join(a.request, "u.sig"), sk.sign(ub))
    from cryptography.hazmat.primitives import serialization
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"signed": sha(ub), "public_key_hex": pub.hex()}


def check(media, holder):
    from mimamsa_contract.exclusions import accept_exclusion_update
    from mimamsa_contract.trust import parse_trust_list
    trust = parse_trust_list(json.load(open(os.path.join(media, "TRUST_LIST.json"), encoding="utf-8")))
    ub = open(os.path.join(media, "u.json"), "rb").read()
    sig = open(os.path.join(media, "u.sig"), "rb").read()
    st = accept_exclusion_update(ub, sig, trust, 0, mode="development" if holder == "DEVELOPMENT" else "production")
    return {"ok": True, "sequence": st.sequence, "u_json_sha256": sha(ub), "register_sha256": sha(json.loads(ub)["register_json"].encode("utf-8")),
            "trust_list_sha256": sha(open(os.path.join(media, "TRUST_LIST.json"), "rb").read())}


def complete(a):
    req = json.load(open(os.path.join(a.request, "REQUEST.json"), encoding="utf-8"))
    t = json.load(open(os.path.join(a.request, "TRUST_LIST.template.json"), encoding="utf-8"))
    given = {"register": a.public_key_hex, "trust_list": a.trust_list_public_key_hex}
    if not any(k["purposes"] == ["trust_list"] for k in t["keys"]):
        raise Refused("this request has no trust_list key: prepare it again (the bytes to sign stay the same)")
    pubs = {p: bytes.fromhex(h) for p, h in given.items()}
    if any(len(b) != 32 for b in pubs.values()):
        raise Refused("public key must be 32 bytes (64 hex characters)")
    if pubs["register"] == pubs["trust_list"]:
        raise Refused("the trust_list key must be another key than the register key: it replaces that one when it is lost")
    for k in t["keys"]:
        pub = pubs[k["purposes"][0]]
        k["public_key_hex"] = pub.hex()
        k["key_id"] = ("dev-" if k["holder"] == "DEVELOPMENT" else "") + sha(pub)
    ub = open(os.path.join(a.request, "u.json"), "rb").read()
    if sha(ub) != req["u_json_sha256"]:
        raise Refused("u.json is not the approved request")
    os.makedirs(a.out, exist_ok=False)
    write_bytes(os.path.join(a.out, "TRUST_LIST.json"), json.dumps(t, indent=2).encode("utf-8"))
    write_bytes(os.path.join(a.out, "u.json"), ub)
    write_bytes(os.path.join(a.out, "u.sig"), open(a.signature, "rb").read())
    try:
        r = check(a.out, k["holder"])
    except Exception as e:
        for f in ("TRUST_LIST.json", "u.json", "u.sig"):
            os.remove(os.path.join(a.out, f))
        os.rmdir(a.out)
        raise Refused(f"signature does not verify against the given public key ({e}); no media written")
    if k["holder"] == "DEVELOPMENT":
        write_bytes(os.path.join(a.out, "TEST_ONLY.txt"), b"TEST MEDIA. Signed with a development key for an installation test. A production site refuses them. Never use them on any other site.\n")
    write_bytes(os.path.join(a.out, "MEDIA.json"), json.dumps(r, indent=2).encode("utf-8"))
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("prepare"); x.add_argument("--register", required=True); x.add_argument("--release")
    x.add_argument("--issued-at", required=True, help="RFC 3339 with offset, e.g. 2026-12-16T00:00:00Z")
    x.add_argument("--holder", choices=["OWNER", "OWNER_BACKUP_CUSTODIAN", "DEVELOPMENT"], default="OWNER")
    x.add_argument("--valid-until", default=None); x.add_argument("--out", required=True)
    x = s.add_parser("sign"); x.add_argument("--request", required=True); x.add_argument("--key-file", required=True)
    x = s.add_parser("complete"); x.add_argument("--request", required=True); x.add_argument("--public-key-hex", required=True, help="the register key")
    x.add_argument("--trust-list-public-key-hex", required=True, help="the second key, which signs the next trust list")
    x.add_argument("--signature", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("verify"); x.add_argument("--media", required=True)
    a = p.parse_args(argv)
    try:
        if a.cmd == "verify":
            holder = json.load(open(os.path.join(a.media, "TRUST_LIST.json"), encoding="utf-8"))["keys"][0]["holder"]
            r = check(a.media, holder)
        else:
            r = {"prepare": prepare, "sign": sign, "complete": complete}[a.cmd](a)
        print(json.dumps(r, indent=2))
        return 0
    except (Refused, OSError, ValueError, KeyError) as e:
        print(json.dumps({"refused": str(e)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
