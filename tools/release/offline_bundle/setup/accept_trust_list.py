"""Setup step AcceptTrustList: replace the site's exclusion trust list by the owner's next one, for a lost or added key.

The new list must be signed by a trust_list key the site already trusts, carry a higher sequence and leave a usable trust_list and register
key. The exclusion list in force must still verify under it: a list that withdraws the key which signed that is refused, so that the site is
never left without exclusions. The owner adds the new key first, then an exclusion update signed by it, and withdraws the old key last.

  accept_trust_list.py --src <importer-src> --libs <python-libs> --site <site> --update <folder with TRUST_LIST.json, TRUST_LIST.sig>
                       --mode development|production

Prints one JSON line. Asked again with the list already in place, it says so and changes nothing.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

GUARD_SECONDS = 10.0


def exclusion_guard(site: Path):
    """The journal guard the activation tool holds while it accepts an exclusion update (WriterLease.UnderGuard): so no update signed by a
    key this list withdraws is accepted between the check and the replacement. The tool opens LOCK.guard shared with nobody, so an
    open file keeps it out on Windows; elsewhere .NET uses flock. Close the file to release it."""
    p = site / "journal" / "LOCK.guard"
    p.parent.mkdir(exist_ok=True)
    until = time.monotonic() + GUARD_SECONDS
    while True:
        try:
            f = open(p, "a+b")
            if sys.platform != "win32":
                import fcntl
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    f.close()
                    raise
            return f
        except OSError as e:
            if time.monotonic() >= until:
                raise RuntimeError("LOCK_CONTENDED: another program is changing the site's exclusions or its library") from e
            time.sleep(0.02)


def main():
    ap = argparse.ArgumentParser()
    for n in ("src", "libs", "site", "update"):
        ap.add_argument("--" + n, required=True)
    ap.add_argument("--mode", required=True, choices=["development", "production"])
    a = ap.parse_args()
    sys.path[:0] = [a.libs, os.path.join(a.src, "app", "importer"), os.path.join(a.src, "app", "contract")]
    from mimamsa_contract.exclusions import ExclusionStore
    from mimamsa_contract.trust import apply_trust_list_update, parse_trust_list

    from mimamsa_importer.siteops import site_lock

    place = Path(a.site) / "trust" / "TRUST_LIST.json"
    try:
        with exclusion_guard(Path(a.site)), site_lock(Path(a.site)):       # in the activation tool's order; two updates at once: the later one is compared with the list the earlier one left
            # what the site was installed as decides, not this command line: a development key never changes a production site's list
            kind = Path(a.site) / "SITE_KIND"
            said = kind.read_bytes().strip() if kind.exists() else b"" if (Path(a.site) / "control").exists() else b"development"      # a folder no installer made; an installed site has a control folder, and its lost file never means development
            if said not in (b"production", b"development", b"test"):
                raise ValueError("SITE_KIND does not say what this site is")
            if (said == b"production") != (a.mode == "production"):
                raise ValueError("the site is not a " + a.mode + " site")
            held = place.read_bytes()
            update, signature = ((Path(a.update) / n).read_bytes() for n in ("TRUST_LIST.json", "TRUST_LIST.sig"))
            already = held == update
            new = parse_trust_list(json.loads(update)) if already else apply_trust_list_update(parse_trust_list(json.loads(held)), update, signature, a.mode)
            if not any(new.usable("register", a.mode)):
                raise ValueError("it has no usable register key")
            ExclusionStore(Path(a.site) / "exclusions").effective_state(new, mode=a.mode)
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
    # as under exclusion.key.* on the owner's sheet
    keys = {p: sorted({hashlib.sha256(k.raw).hexdigest() for k in new.keys if not k.revoked and p in k.purposes}) for p in ("register", "release", "trust_list")}
    print(json.dumps({"ok": True, "already": already, "sequence": new.sequence, "sha256": hashlib.sha256(update).hexdigest(), "keys": keys}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
