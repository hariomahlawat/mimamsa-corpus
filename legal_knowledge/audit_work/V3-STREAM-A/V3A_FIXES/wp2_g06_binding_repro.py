"""V3A-02 reproduction against the fix (read-only): runs the build-side G06 binding checks of this branch over an
existing corrected MKR-2 build tree and joins the result with the WP-2 inventory.

    python -I wp2_g06_binding_repro.py --build <BUILD> --inventory <REPO>/legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_INVENTORY.jsonl \
        [--site-readback]

- S4: mimamsa_kbuild.release.g06_binding over <BUILD>/S4/tree (data/derived_text.jsonl and corpus-v2/admissions.jsonl).
- S5 (--site-readback): mimamsa_kbuild.stages.site_g06_binding over the build's reference site generation
  (<BUILD>/S5/site/generations/<id>); that site was imported before IR-1, so it shows what the read-back refuses.
Prints counts and set equalities only (no document text, no paths).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "app" / "kbuild"))
import mimamsa_kbuild  # noqa: E402,F401
from mimamsa_kbuild.release import g06_binding, parse_jsonl  # noqa: E402
from mimamsa_kbuild.stages import site_g06_binding  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, type=Path)
    ap.add_argument("--inventory", required=True, type=Path)
    ap.add_argument("--site-readback", action="store_true")
    a = ap.parse_args()
    tree = a.build / "S4" / "tree"
    adms = parse_jsonl((tree / "corpus-v2" / "admissions.jsonl").read_bytes())
    dts = parse_jsonl((tree / "data" / "derived_text.jsonl").read_bytes())
    inv = parse_jsonl(a.inventory.read_bytes())
    inv_keys = {(x["doc_id"], x.get("sha256") or x.get("source_copy_sha256")) for x in inv}
    b = g06_binding(dts, adms)
    unbound = {(r[0], r[1]) for r in b["unbound"]}
    out = {"s4": {"eligible_copies_serving_text": len(b["bound"]) + len(b["unbound"]), "bound": len(b["bound"]),
                  "unbound": len(unbound), "wp2_inventory": len(inv_keys), "unbound_equals_wp2_inventory": unbound == inv_keys}}
    if a.site_readback:
        gens = [p for p in (a.build / "S5" / "site" / "generations").iterdir() if p.is_dir() and not p.name.startswith(".")]
        assert len(gens) == 1, "expected one reference-site generation"
        r = site_g06_binding(gens[0])
        flagged = {i["doc_id"] for i in r["issues"]}
        out["s5_readback"] = {"served_c16_texts_checked": r["checked"], "issues": len(r["issues"]),
                              "codes": sorted({i["code"] for i in r["issues"]}),
                              "flagged_equals_wp2_inventory_doc_ids": flagged == {k[0] for k in inv_keys}}
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
