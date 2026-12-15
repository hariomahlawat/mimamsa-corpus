"""WP-1 R7 measurement (owner decision 2026-12-08: option C, measure on the full population before the check is added).

For every C16 PDF identity whose `embedded_images` is an empty list (G07 NOT_APPLICABLE, so no receipt and no site
comparison), recompute the PDF's image inventory with the site's own enumerator (`mimamsa_importer.pdf_images`) and
count how many would be refused by the proposed check (recomputed inventory non-empty while the identity lists none).
Read-only.

    python -I measure_r7.py <BUNDLE_DIR> <REPO_ROOT> <OUT_JSON> [<CAS_DIR> ...]
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path


def main() -> int:
    bundle, repo, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    cas_dirs = [Path(x) for x in sys.argv[4:]]   # optional content-addressed caches (<sha[:2]>/<sha>) for unbundled copies
    for sub in ("importer", "contract"):
        sys.path.insert(0, str(repo / "app" / sub))
    from mimamsa_importer import pdf_images

    idfile = next((bundle / "corpus-v2").rglob("*identities.jsonl"))
    originals = {p.name.split(".")[0]: p for p in (bundle / "originals").rglob("*") if p.is_file()}
    counts = collections.Counter()
    would_refuse, unreproducible = [], []
    with open(idfile, encoding="utf-8") as fh:
        for line in fh:
            ident = json.loads(line)
            sc = ident.get("source_copy") or {}
            if (sc.get("mime_type") or "").lower() != "application/pdf":
                continue
            imgs = ident.get("embedded_images")
            if imgs != []:
                counts["pdf_with_listed_images"] += 1
                continue
            counts["pdf_identity_lists_no_images"] += 1
            p = originals.get(sc["sha256"])
            for cas in cas_dirs:
                if p is not None:
                    break
                c = cas / sc["sha256"][:2] / sc["sha256"]
                p = c if c.is_file() else None
            if p is None:
                counts["original_not_in_bundle"] += 1
                continue
            data = p.read_bytes()
            if hashlib.sha256(data).hexdigest() != sc["sha256"]:
                counts["original_hash_mismatch"] += 1
                continue
            hashes = pdf_images.image_hashes(data)
            if hashes is None:
                counts["site_inventory_unreproducible"] += 1
                unreproducible.append({"doc_id": ident.get("doc_id"), "sha256": sc["sha256"]})
            elif hashes:
                counts["would_refuse_inventory_non_empty"] += 1
                would_refuse.append({"doc_id": ident.get("doc_id"), "sha256": sc["sha256"], "site_image_occurrences": len(hashes)})
            else:
                counts["consistent_empty"] += 1
    rec = {"record_kind": "v3_streamA_r7_full_population_measurement", "bundle_identities": idfile.name,
           "counts": dict(sorted(counts.items())), "would_refuse": would_refuse, "site_inventory_unreproducible": unreproducible}
    out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rec["counts"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
