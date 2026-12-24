"""Write the owner's installation sheet (docs/release/INSTALLATION_SHEET.md) for one bundle and one set of first exclusion media.

usage: make_installation_sheet.py --bundle <folder> --exclusion-media <folder> --site development|production --out <sheet.txt>

It repeats what the media say. The owner compares every key with the owner's own record before the sheet is issued, prints it, and
sends it by another route than the media. For a restore, give the present trust list and the latest exclusion
update as the exclusion media: the sheet then asks for that update or a later one. Revoked keys are left out. An expired key is listed, since
a computer with a wrong clock would still accept it, but it does not count as a key the site needs.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build(bundle: Path, media: Path, site: str) -> str:
    v = {"site": site, "bundle": sha((bundle / "SHA256SUMS").read_bytes())}
    for n in ("TRUST_LIST.json", "u.json", "u.sig"):
        v["exclusion." + n] = sha((media / n).read_bytes())
    v["exclusion.sequence"] = json.loads((media / "u.json").read_bytes())["sequence"]
    keys = {"register": set(), "release": set(), "trust_list": set()}
    for f, need in ((media / "TRUST_LIST.json", ("register", "trust_list")), (bundle / "corpus" / "trust" / "trust_list.json", ("release",))):
        own = set()      # each list needs its own keys: a key in the library's list cannot replace one in the exclusion list
        for k in json.loads(f.read_bytes())["keys"]:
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
            raise SystemExit(f"KEY_MISSING: {f.name} has no usable key for {', '.join(none)}. A site whose exclusion list has no trust_list key "
                             "could never replace a lost key.")
    v.update({"key." + p: ", ".join(sorted(s)) for p, s in keys.items()})
    return "MIMAMSA INSTALLATION SHEET 1\n" + "".join(f"{k} = {x}\n" for k, x in v.items())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--exclusion-media", type=Path, required=True)
    ap.add_argument("--site", choices=["development", "production"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    for m in (a.bundle, a.exclusion_media):
        if a.out.resolve().is_relative_to(m.resolve()):
            raise SystemExit("SHEET_ON_MEDIA: write the sheet somewhere else than the media it describes")
    a.out.write_text(build(a.bundle, a.exclusion_media, a.site), encoding="utf-8", newline="\n")
    print("written; compare every key with your own record before issuing it")
