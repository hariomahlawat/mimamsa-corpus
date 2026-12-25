"""Withhold pages with a demonstrated defect from quotation: adds page restrictions to a quotation register. Deterministic. Nothing is
authorised, and pages the list does not name keep their entries as they are.

  python add_page_restrictions.py --register R.json --defects D.json --out OUT.json

D.json: { "format": "mimamsa-page-defects/1", "kinds": { "<kind>": {"reason", "evidence"} },
          "documents": [ {"doc_id", "sha256", "kind", "pages": [..]} ] }

A page the register already restricts keeps that entry. Passage restrictions on a page that is now withheld whole give way to it."""
import argparse
import hashlib
import json
from pathlib import Path

REASONS = {"NUMBERS_DIFFER_FROM_PAGE_IMAGE", "WORDING_DIFFERS_FROM_GAZETTE", "TEXT_DIFFERS_FROM_PAGE_IMAGE", "TABLE_STRUCTURE_LOST"}


def add(reg: dict, defects: dict) -> tuple[dict, dict[str, int]]:
    if defects.get("format") != "mimamsa-page-defects/1":
        raise SystemExit("not a list of page defects")
    kinds = defects["kinds"]
    for k, v in kinds.items():
        if v["reason"] not in REASONS or not v["evidence"]:
            raise SystemExit(f"{k}: no known reason, or no evidence")
    have = {(e["doc_id"], e["sha256"], e["page"]) for e in reg["page_restrictions"]}
    named, new, kept = set(), [], 0
    for d in defects["documents"]:
        if not d["pages"] or any(type(p) is not int or p < 1 for p in d["pages"]):
            raise SystemExit(f"{d['doc_id']}: pages must be positive numbers")
        for p in d["pages"]:
            key = (d["doc_id"], d["sha256"], p)
            if key in named:
                raise SystemExit(f"{d['doc_id']} page {p} is named twice")
            named.add(key)
            if key in have:
                kept += 1
            else:
                new.append({"doc_id": key[0], "sha256": key[1], "page": p, **{k: kinds[d["kind"]][k] for k in ("reason", "evidence")}})
    out = {**reg, "page_restrictions": reg["page_restrictions"] + sorted(new, key=lambda e: (e["doc_id"], e["page"]))}
    n = {"named": len(named), "added": len(new), "already_restricted": kept}
    if "passage_restrictions" in reg:
        out["passage_restrictions"] = [e for e in reg["passage_restrictions"] if (e["doc_id"], e["sha256"], e["page"]) not in named]
        n["passages_given_way"] = len(reg["passage_restrictions"]) - len(out["passage_restrictions"])
    return out, n


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("register", "defects", "out"):
        ap.add_argument("--" + a, type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit("--out exists")
    out, n = add(*(json.loads(p.read_text(encoding="utf-8")) for p in (a.register, a.defects)))
    data = (json.dumps(out, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    a.out.write_bytes(data)
    print(json.dumps({**n, "sha256": hashlib.sha256(data).hexdigest()}))


if __name__ == "__main__":
    main()
