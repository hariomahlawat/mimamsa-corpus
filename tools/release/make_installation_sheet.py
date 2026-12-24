"""Write the owner's installation sheet (docs/release/INSTALLATION_SHEET.md) for one bundle and one set of first exclusion media.

usage: make_installation_sheet.py --bundle <folder> --exclusion-media <folder> --site development|production --out <sheet.txt>
                                  [--base-bundle <folder> ...]

It repeats what the media say. The owner compares every key with the owner's own record before the sheet is issued, prints it, and
sends it by another route than the media. For a restore, give the present trust list and the latest exclusion
update as the exclusion media: the sheet then asks for that update or a later one. Revoked keys are left out. An expired key is listed, since
a computer with a wrong clock would still accept it, but it does not count as a key the site needs.

An update bundle leaves out the library's trust list when it did not change. Give the bundle it was made from as --base-bundle, and
the one before that as a second --base-bundle if that one left it out too.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


PURPOSES = ("register", "release", "trust_list")
CORPUS_LIST = "corpus/trust/trust_list.json"


def corpus_list(bundle: Path, bases: list) -> bytes:
    """The library's trust list of this bundle, or of the bundle it was made from, each bundle identified by the one after it."""
    for base in [*bases, None]:
        sums = {line[66:]: line[:64] for line in (bundle / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if line}
        name = CORPUS_LIST if (bundle / CORPUS_LIST).exists() else "BUNDLE.json"
        data = (bundle / name).read_bytes()
        if sums.get(name) != sha(data):
            raise SystemExit(f"BUNDLE_DAMAGED: {name} is not the file in the SHA256SUMS of {bundle}")
        if name == CORPUS_LIST:
            return data
        meta = json.loads(data)
        if base is None or not any(c["name"] == "corpus-trust" and c.get("unchanged_from_base") for c in meta["components"]):
            raise SystemExit(f"BASE_BUNDLE_NEEDED: {bundle} has no library trust list. Give the bundle it was made from with --base-bundle.")
        if sha((base / "SHA256SUMS").read_bytes()) != meta["applies_to"]["bundle_id"]:
            raise SystemExit(f"BASE_BUNDLE_OTHER: {bundle} was not made from {base}")
        bundle = base


def build(bundle: Path, media: Path, site: str, bases: list = ()) -> str:
    v = {"site": site, "bundle": sha((bundle / "SHA256SUMS").read_bytes())}
    for n in ("TRUST_LIST.json", "u.json", "u.sig"):
        v["exclusion." + n] = sha((media / n).read_bytes())
    v["exclusion.sequence"] = json.loads((media / "u.json").read_bytes())["sequence"]
    # each list has its own entries and needs its own keys: a key in the library's list cannot replace one in the exclusion list
    for group, name, data, need in (("exclusion", "TRUST_LIST.json", (media / "TRUST_LIST.json").read_bytes(), ("register", "trust_list")),
                                    ("corpus", "trust_list.json", corpus_list(bundle, bases), ("release",))):
        keys, own = {p: set() for p in PURPOSES}, set()
        for k in json.loads(data)["keys"]:
            if k["revoked"]:
                continue
            expired = (k.get("valid_until") or "9999") < datetime.date.today().isoformat()
            for p in k["purposes"]:
                if p not in keys:
                    raise SystemExit(f"PURPOSE_UNKNOWN: {p}")
                keys[p].add(sha(bytes.fromhex(k["public_key_hex"])))
                if not expired:
                    own.add(p)
        none = [p for p in need if p not in own]
        if none:
            raise SystemExit(f"KEY_MISSING: {name} has no usable key for {', '.join(none)}. A site whose exclusion list has no trust_list key "
                             "could never replace a lost key.")
        v.update({f"{group}.key.{p}": ", ".join(sorted(s)) for p, s in keys.items() if s})
    return "MIMAMSA INSTALLATION SHEET 1\n" + "".join(f"{k} = {x}\n" for k, x in v.items())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--exclusion-media", type=Path, required=True)
    ap.add_argument("--base-bundle", type=Path, action="append", default=[])
    ap.add_argument("--site", choices=["development", "production"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    for m in (a.bundle, a.exclusion_media, *a.base_bundle):
        if a.out.resolve().is_relative_to(m.resolve()):
            raise SystemExit("SHEET_ON_MEDIA: write the sheet somewhere else than the media it describes")
    a.out.write_text(build(a.bundle, a.exclusion_media, a.site, a.base_bundle), encoding="utf-8", newline="\n")
    print("written; compare every key with your own record before issuing it")
