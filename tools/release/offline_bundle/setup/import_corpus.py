"""Offline bundle: first corpus import into a NEW site (development trust only for development-signed media).

Run by Mimamsa-Setup.ps1 with the bundled Python, isolated (-I), with the importer source and the unpacked wheels on an
explicit path list. It uses the importer's public API exactly as the accepted R1 candidate site build did
(app/b1/build/c16_mkr1_site.py): configure_site, then import_release (FULL, activates the generation). One JSON line on
stdout; exit 0 imported, 2 refused, 1 usage.

  python -I import_corpus.py --src <app source dir> --libs <wheels dir> --site <site root> --release <corpus release dir>
                             --trust <trust_list.json> --register <restricted_material.json> --work <dir> --mode development
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    for k in ("src", "libs", "site", "release", "trust", "register", "work"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--mode", required=True, choices=["development"])  # production media are not issued yet
    ap.add_argument("--stage-only", action="store_true", help="update: write the generation, leave activation to the journal")
    ap.add_argument("--base", help="DELTA release: folder of its FULL base release media")
    ap.add_argument("--delta-base", choices=["active", "retained"], default="active",
                    help="DELTA base policy: the ACTIVE release (updates) or any retained generation (restore)")
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.src, "app", "importer"), os.path.join(a.src, "app", "contract"), a.libs]
    from mimamsa_contract.restricted import load_register
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import configure_site, import_release

    gdir = os.path.join(a.site, "generations")
    # the importer's own working entries (".tmp-<id>" from an interrupted run) do not make a site "not new":
    # the next import quarantines an unrenamed generation itself
    published = [e for e in os.listdir(gdir) if not e.startswith(".")] if os.path.isdir(gdir) else []
    if not a.stage_only and published:
        print(json.dumps({"ok": False, "code": "SITE_NOT_NEW", "message": "the site already holds generations; use activation for updates"}))
        return 2
    os.makedirs(a.work, exist_ok=True)
    if not a.stage_only:
        configure_site(Path(a.site), exclusion_channel="none")
    t = time.perf_counter()
    with open(a.trust, encoding="utf-8") as f:
        trust = parse_trust_list(json.load(f))
    r = import_release(Path(a.release), Path(a.site), trust_list=trust, mode=a.mode, register=load_register(a.register),
                       stage_only=a.stage_only, work_dir=Path(a.work),
                       base_bundle=Path(a.base) if a.base else None, delta_base=a.delta_base)
    ok = bool(r.staged if a.stage_only else r.activated) and not r.refused_reasons
    print(json.dumps({"ok": ok, "staged": r.staged, "activated": r.activated, "release_id": r.release_id, "refused": r.refused_reasons[:5],
                      "verified": {k: len(v) for k, v in r.verified.items()}, "seconds": round(time.perf_counter() - t, 1)}))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
