"""Current qualified pool = increment 1 + increment 2, minus every copy whose text layer is not native text.
Usage: python -I build_pool.py <TEXT_LAYER_SCAN.jsonl> <out_dir> <subset.jsonl>..."""
import sys, json, collections
from pathlib import Path
scan = {json.loads(l)["doc_id"]: json.loads(l) for l in open(sys.argv[1], encoding="utf-8")}
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); pool, gone = [], []
for f in sys.argv[3:]:
    for l in open(f, encoding="utf-8"):
        r = json.loads(l); s = scan.get(r["doc_id"])
        if s is None or s["original_sha256"] != r["original_sha256"] or s["text_layer"] != "NATIVE_TEXT":
            gone.append({"doc_id": r["doc_id"], "original_sha256": r["original_sha256"], "completeness_rule": r["completeness_rule"],
                         "withdrawn_because": "TEXT_LAYER_" + (s["text_layer"] if s else "NOT_SCANNED"),
                         "invisible_share": s and s["invisible_share"], "source_completeness_still_established": True})
        else:
            r["text_layer"] = "NATIVE_TEXT"; pool.append(r)
for name, rows in (("QUALIFIED_POOL_CURRENT.jsonl", pool), ("WITHDRAWN_OCR_LAYER.jsonl", gone)):
    with open(out / name, "w", encoding="utf-8", newline="\n") as fh:
        for x in rows: fh.write(json.dumps(x, sort_keys=True, ensure_ascii=True) + "\n")
print(len(pool), collections.Counter(x["completeness_rule"] for x in pool)); print(len(gone), collections.Counter(x["completeness_rule"] for x in gone))
