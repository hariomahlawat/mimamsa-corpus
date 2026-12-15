"""WP-2: show that a successor generation differs from its predecessor only where intended.

Identities: equal except corpus_generation_id and provenance.processing_history. Admissions: equal except
corpus_generation_id, admission_id, supersedes_admission_id and the receipt references (receipt_sha256, config_sha256).
Receipts (matched by copy, gate, revision): equal except corpus_generation_id, config_sha256, producer and, for G05 and
G10, the identity-derived payload hashes. Derivatives: the successor's are named by their own sha256 and hold exactly the
predecessor's page-rederive bytes (as a set), plus identical image-OCR and page-OCR texts.

    python -I wp2_compare_generations.py --predecessor <stage> --successor <stage> --out <json>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path

ALLOWED_RECEIPT = {"config_sha256", "corpus_generation_id", "producer"}
IDENTITY_PAYLOAD = {"G05_IDENTITY_RECORD_VALID": {"identity_record_sha256"}, "G10_SCHEMA_VALID": {"copy_records_sha256"}}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("predecessor", "successor", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    P, S = Path(a.predecessor), Path(a.successor)
    load = lambda d, n: [json.loads(x) for x in (d / "exchange" / n).read_text(encoding="utf-8").splitlines() if x]  # noqa: E731
    c = collections.Counter()

    def strip_i(x):
        x = json.loads(json.dumps(x))
        x["corpus_generation_id"] = None
        x["provenance"]["processing_history"] = None
        return x
    pk = {(i["doc_id"], i["source_copy"]["sha256"]): i for i in load(P, "identities.jsonl")}
    si = load(S, "identities.jsonl")
    c["identities_predecessor"], c["identities_successor"] = len(pk), len(si)
    for i in si:
        k = (i["doc_id"], i["source_copy"]["sha256"])
        c["identity_equal_except_generation_and_history" if k in pk and strip_i(i) == strip_i(pk[k]) else "identity_other_difference"] += 1

    def strip_a(x):
        x = json.loads(json.dumps(x))
        x["corpus_generation_id"] = x["admission_id"] = x["supersedes_admission_id"] = None
        for g in x["gates"]:
            if g.get("receipt"):
                g["receipt"]["receipt_sha256"] = g["receipt"]["config_sha256"] = None
        return x
    pa = collections.defaultdict(list)
    for x in load(P, "admissions.jsonl"):
        pa[(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"], x["revision"])].append(strip_a(x))
    for x in load(S, "admissions.jsonl"):
        k = (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"], x["revision"])
        c["admission_equal_except_ids_generation_receipt_refs" if strip_a(x) in pa[k] else "admission_other_difference"] += 1

    def rmap(d):
        m = {}
        for p in (d / "registers/receipts").iterdir():
            r = json.loads(p.read_bytes())
            m[(r["subject"]["source_copy_sha256"], r["gate_id"], r["revision"])] = r
        return m
    rp, rs = rmap(P), rmap(S)
    c["receipt_keys_equal"] = int(set(rp) == set(rs))
    for k, r in rs.items():
        q = rp.get(k)
        if q is None:
            c["receipt_other_difference"] += 1
            continue
        top = {f for f in set(r) | set(q) if r.get(f) != q.get(f)} - {"payload"}
        pay = {f for f in set(r["payload"]) | set(q["payload"]) if r["payload"].get(f) != q["payload"].get(f)}
        ok = top <= ALLOWED_RECEIPT and pay <= IDENTITY_PAYLOAD.get(r["gate_id"], set())
        c["receipt_equal_except_generation_config_producer_identity_hashes" if ok else "receipt_other_difference"] += 1

    def texts(d, sub):
        return {sha(p.read_bytes()): p.stem for p in (d / sub).rglob("*.txt")}
    pd, sd = texts(P, "derivatives"), texts(S, "derivatives")
    c["derivative_contents_equal"] = int(set(pd) == set(sd))
    c["successor_derivatives_named_by_own_sha256"] = sum(1 for s, n in sd.items() if s == n)
    c["successor_derivatives_misnamed"] = sum(1 for s, n in sd.items() if s != n)
    c["predecessor_derivative_files"] = sum(1 for _ in (P / "derivatives").rglob("*.txt"))
    for sub in ("image_ocr", "page_ocr"):
        c[f"{sub}_equal"] = int(texts(P, sub) == texts(S, sub))
    out = {"record_kind": "v3_streamA_wp2_generation_comparison",
           "predecessor": json.loads((P / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"],
           "successor": json.loads((S / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"],
           "counts": dict(sorted(c.items()))}
    out["only_intended_differences"] = (c["identity_other_difference"] == 0 and c["admission_other_difference"] == 0
                                        and c["receipt_other_difference"] == 0 and c["receipt_keys_equal"] == 1
                                        and c["derivative_contents_equal"] == 1 and c["successor_derivatives_misnamed"] == 0
                                        and c["image_ocr_equal"] == 1 and c["page_ocr_equal"] == 1)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0 if out["only_intended_differences"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
