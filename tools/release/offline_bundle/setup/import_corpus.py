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
    ap.add_argument("--exclusion-media", help="new site: the register authority's initial exclusion media "
                    "(TRUST_LIST.json with a `register` key, u.json, u.sig); the site uses the signed exclusion channel")
    ap.add_argument("--delta-base", choices=["active", "retained"], default="active",
                    help="DELTA base policy: the ACTIVE release (updates) or any retained generation (restore)")
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.src, "app", "importer"), os.path.join(a.src, "app", "contract"), a.libs]
    from mimamsa_contract.restricted import load_register
    from mimamsa_contract.trust import parse_trust_list
    from mimamsa_importer import configure_site, import_release
    from mimamsa_contract.exclusions import ExclusionStore

    gdir = os.path.join(a.site, "generations")
    # the importer's own working entries (".tmp-<id>" from an interrupted run) do not make a site "not new":
    # the next import quarantines an unrenamed generation itself
    published = [e for e in os.listdir(gdir) if not e.startswith(".")] if os.path.isdir(gdir) else []
    if not a.stage_only and published:
        print(json.dumps({"ok": False, "code": "SITE_NOT_NEW", "message": "the site already holds generations; use activation for updates"}))
        return 2
    os.makedirs(a.work, exist_ok=True)
    site = Path(a.site)
    if not a.stage_only:
        # the installed layout already holds site/exclusions, so the site runs the signed exclusion channel (as in the
        # accepted journeys): the register authority's trust list and initial signed update come from media
        if not a.exclusion_media:
            print(json.dumps({"ok": False, "code": "EXCLUSION_MEDIA_REQUIRED",
                              "message": "a new site needs the register authority's initial exclusion media (-ExclusionMedia)"}))
            return 2
        m = Path(a.exclusion_media)
        need = [n for n in ("TRUST_LIST.json", "u.json", "u.sig") if not (m / n).is_file()]
        if need:
            print(json.dumps({"ok": False, "code": "EXCLUSION_MEDIA_INCOMPLETE", "message": "missing " + ", ".join(need)}))
            return 2
        configure_site(site, exclusion_channel="signed")
        (site / "trust").mkdir(parents=True, exist_ok=True)
        site_trust_bytes = (m / "TRUST_LIST.json").read_bytes()
        site_trust = parse_trust_list(json.loads(site_trust_bytes))
        (site / "trust" / "TRUST_LIST.json").write_bytes(site_trust_bytes)
        store = ExclusionStore(site / "exclusions")
        try:
            store.effective_state(site_trust, mode=a.mode)          # resumed run: the initial update is already accepted
        except Exception:
            store.append((m / "u.json").read_bytes(), (m / "u.sig").read_bytes(), site_trust, mode=a.mode)
            store.effective_state(site_trust, mode=a.mode)          # fails closed if the accepted state is not healthy
    t = time.perf_counter()
    with open(a.trust, encoding="utf-8") as f:
        trust = parse_trust_list(json.load(f))
    # a signed-channel site supplies its accepted exclusion state to the import (as the accepted journeys do)
    exclusions = None
    if (site / "trust" / "TRUST_LIST.json").is_file() and (site / "exclusions").is_dir():
        with open(site / "trust" / "TRUST_LIST.json", encoding="utf-8") as f:
            exclusions = ExclusionStore(site / "exclusions").effective_state(parse_trust_list(json.load(f)), mode=a.mode)
    r = import_release(Path(a.release), site, trust_list=trust, mode=a.mode, register=load_register(a.register), exclusions=exclusions,
                       stage_only=a.stage_only, work_dir=Path(a.work),
                       base_bundle=Path(a.base) if a.base else None, delta_base=a.delta_base)
    ok = bool(r.staged if a.stage_only else r.activated) and not r.refused_reasons
    print(json.dumps({"ok": ok, "staged": r.staged, "activated": r.activated, "release_id": r.release_id, "refused": r.refused_reasons[:5],
                      "verified": {k: len(v) for k, v in r.verified.items()}, "seconds": round(time.perf_counter() - t, 1)}))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
