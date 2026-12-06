"""Check the route B v1 records through the build's own record logic and its SG-1 rule (no build is run).

For every staged record:
  * the original (from the verified cache) hashes to the record's sha256;
  * app/b1/build/build_sample.document_record and derived_record accept it unchanged (the conversion
    real_corpus.convert_canonical applies), and the text is in [[page N]] format within the physical pages;
  * release.legacy_issues against the route B exchange returns nothing (eligible admission for exactly that
    (doc_id, sha256), provenance pinned);
and, as negatives, the same rule refuses each record when (a) its doc_id is changed, (b) the admissions are those
of the superseded generation (exactly the records that generation did not admit are refused), or (c) the HF pin is
not a build input. The HF pin used here is a placeholder: the real revision is fixed by the P2-6 branch write.

    python -I check_route_b_v1.py --repo <repo> --v1 <records dir> --stage <route B stage> --cas <cache cas>
        --prior-stage <superseded route B stage> --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

PIN = ("hariomahlawat/mimamsa-corpus", "stream-a-mkr2-pending")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "v1", "stage", "cas", "prior-stage", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    repo = Path(a.repo)
    sys.path[:0] = [str(repo / "app" / "b1" / "build"), str(repo / "app" / "kbuild"), str(repo / "app" / "contract"),
                    str(repo / "app" / "importer"), str(repo)]
    import build_sample as bs
    from mimamsa_importer.importer import _split_pages
    from mimamsa_kbuild.release import legacy_issues

    def load(stage, name):
        return [json.loads(x) for x in (Path(stage) / "exchange" / name).read_text(encoding="utf-8").splitlines() if x]

    idents, adms = load(a.stage, "identities.jsonl"), load(a.stage, "admissions.jsonl")
    p_idents, p_adms = load(a.prior_stage, "identities.jsonl"), load(a.prior_stage, "admissions.jsonl")
    v7 = {i["source_copy"]["sha256"] for i in idents}
    docs, problems, by_type = [], [], Counter()
    for mp in sorted((Path(a.v1) / "data/meta").glob("*.json")):
        meta = json.loads(mp.read_text(encoding="utf-8"))
        h, did = meta["sha256"], meta["doc_id"]
        data = (Path(a.cas) / h[:2] / h).read_bytes()
        if hashlib.sha256(data).hexdigest() != h:
            problems.append({"doc_id": did, "problem": "original hash"})
            continue
        text = (Path(a.v1) / meta["text_path"]).read_bytes()
        phys = bs.pdf_pages(data)
        pages = _split_pages(text.decode("utf-8"))
        if phys is None or not pages or max(pages) > phys or min(pages) < 1:
            problems.append({"doc_id": did, "problem": "text not page format within the physical pages"})
            continue
        doc = bs.document_record(meta, data, phys, meta["raw_path"], PIN[1])
        doc.setdefault("provenance", {}).setdefault("hf", {}).update(repo=PIN[0], revision=PIN[1])
        bs.derived_record(meta, h, text, pages, phys, f"text/{did}.txt")
        by_type[doc["doc_type"]] += 1
        docs.append(doc)
    pins = {PIN}
    issues = legacy_issues(docs, idents, adms, pins, v7)
    neg_id = legacy_issues([dict(d, doc_id=d["doc_id"] + "-x") for d in docs], idents, adms, pins, v7)
    neg_prior = legacy_issues(docs, p_idents, p_adms, pins, v7)
    neg_pin = legacy_issues(docs, idents, adms, {(PIN[0], "other")}, v7)
    from mimamsa_kbuild.release import eligible_c16_keys
    prior_elig = eligible_c16_keys(p_adms)
    not_in_prior = {d["doc_id"] for d in docs if (d["doc_id"], d["source_copy"]["sha256"]) not in prior_elig}
    out = {"record_kind": "v3_streamA_route_b_v1_check", "records": len(docs), "by_doc_type": dict(by_type),
           "problems": problems, "sg1_issues": issues[:20],
           "negatives": {
               "doc_id_changed_refused": len({x["doc_id"] for x in neg_id}) == len(docs),
               "superseded_generation_refuses_exactly_its_unadmitted": {x["doc_id"] for x in neg_prior} == not_in_prior,
               "superseded_generation_refused": len(not_in_prior),
               "unpinned_revision_refused": len({x["doc_id"] for x in neg_pin}) == len(docs)}}
    out["all_ok"] = (not problems and not issues and out["negatives"]["doc_id_changed_refused"]
                     and out["negatives"]["superseded_generation_refuses_exactly_its_unadmitted"]
                     and bool(not_in_prior) and out["negatives"]["unpinned_revision_refused"])
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
