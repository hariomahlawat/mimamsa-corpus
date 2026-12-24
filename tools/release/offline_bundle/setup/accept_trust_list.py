"""Setup step AcceptTrustList: replace the site's exclusion trust list by the owner's next one, for a lost or added key.

The new list must be signed by a trust_list key the site already trusts, carry a higher sequence and leave a usable trust_list and register
key. The exclusion list in force must still verify under it: a list that withdraws the key which signed that is refused, so that the site is
never left without exclusions. The owner adds the new key first, then an exclusion update signed by it, and withdraws the old key last.

  accept_trust_list.py --src <importer-src> --libs <python-libs> --site <site> --update <folder with TRUST_LIST.json, TRUST_LIST.sig>
                       --corpus <corpus trust list> --mode development|production

Prints one JSON line. Asked again with the list already in place, it says so and changes nothing.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    for n in ("src", "libs", "site", "update", "corpus"):
        ap.add_argument("--" + n, required=True)
    ap.add_argument("--mode", required=True, choices=["development", "production"])
    a = ap.parse_args()
    sys.path[:0] = [a.libs, os.path.join(a.src, "app", "importer"), os.path.join(a.src, "app", "contract")]
    from mimamsa_contract.exclusions import ExclusionStore
    from mimamsa_contract.trust import apply_trust_list_update, parse_trust_list

    from mimamsa_importer.siteops import site_lock

    place = Path(a.site) / "trust" / "TRUST_LIST.json"
    try:
        with site_lock(Path(a.site)):       # two updates at once: the later one is compared with the list the earlier one left
            held = place.read_bytes()
            update, signature = ((Path(a.update) / n).read_bytes() for n in ("TRUST_LIST.json", "TRUST_LIST.sig"))
            already = held == update
            new = parse_trust_list(json.loads(update)) if already else apply_trust_list_update(parse_trust_list(json.loads(held)), update, signature, a.mode)
            if not any(new.usable("register", a.mode)):
                raise ValueError("it has no usable register key")
            ExclusionStore(Path(a.site) / "exclusions").effective_state(new, mode=a.mode)
            corpus = parse_trust_list(json.loads(Path(a.corpus).read_bytes()))
            if not already:
                tmp = place.with_suffix(".tmp")
                with open(tmp, "wb") as f:
                    f.write(update)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, place)
    except Exception as e:      # whatever is wrong, the list in place stays
        print(json.dumps({"ok": False, "code": "TRUST_LIST_REFUSED", "message": f"{type(e).__name__}: {e}. The site keeps its present list."}))
        return 2
    # as on the owner's sheet: the keys of both lists together
    keys = {p: sorted({hashlib.sha256(k.raw).hexdigest() for t in (new, corpus) for k in t.keys if not k.revoked and p in k.purposes}) for p in ("register", "release", "trust_list")}
    print(json.dumps({"ok": True, "already": already, "sequence": new.sequence, "sha256": hashlib.sha256(update).hexdigest(), "keys": keys}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
