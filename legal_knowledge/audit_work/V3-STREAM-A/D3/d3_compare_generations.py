"""V3 Stream A D-3: show that the D-3 successor differs from its predecessor (CG-...-95dfc4c6) only where intended.

Intended differences:
  identities   corpus_generation_id; processing-history notes gain the G06 rule 2.0 served/retained tag; the
               EXTRACT_TEXT step names the new producer commit. Everything else equal.
  admissions   every predecessor admission has a counterpart (doc, copy, revision) equal except ids, generation,
               supersession id and receipt references; the successor adds exactly one revision per copy whose G06
               binding changes (producer rule set streama-route-b-admission 1.2, owner decision Q2 of 2026-12-09; G06
               receipt naming the served derivative), and nothing else.
               The effective decision and eligibility of every copy are unchanged.
  receipts     matched by (copy, gate, revision): equal except generation, config, producer and, for G05 and G10, the
               identity-derived hashes; plus exactly one G06 revision-2 receipt (rule 2.0) per changed copy.
  texts        derivatives/, image_ocr/, page_ocr/ hold exactly the predecessor's bytes; producer_config/ is new.

    python -I d3_compare_generations.py --predecessor <stage> --successor <stage> --out <json>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path

TAGS = ("G06 rule 2.0: served derivative. ", "G06 rule 2.0: retained, not served. ")
ALLOWED_RECEIPT = {"config_sha256", "corpus_generation_id", "producer"}
RULE_SET_D3 = {"id": "streama-route-b-admission", "version": "1.2"}    # owner decision Q2 (2026-12-09)
IDENTITY_PAYLOAD = {"G05_IDENTITY_RECORD_VALID": {"identity_record_sha256"}, "G10_SCHEMA_VALID": {"copy_records_sha256"}}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strip_note(n: str | None) -> str | None:
    if n is None:
        return None
    for t in TAGS:
        if n.startswith(t):
            n = n[len(t):]
            if t == TAGS[1]:
                n = n.split("(revision 1 receipt). ", 1)[-1]
    return n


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
        for h in x["provenance"]["processing_history"]:
            h["note"] = strip_note(h.get("note"))
            h["tool"]["commit"] = None
        return x
    pk = {(i["doc_id"], i["source_copy"]["sha256"]): i for i in load(P, "identities.jsonl")}
    si = load(S, "identities.jsonl")
    c["identities_predecessor"], c["identities_successor"] = len(pk), len(si)
    for i in si:
        k = (i["doc_id"], i["source_copy"]["sha256"])
        c["identity_equal_except_intended" if k in pk and strip_i(i) == strip_i(pk[k]) else "identity_other_difference"] += 1

    def strip_a(x):
        x = json.loads(json.dumps(x))
        x["corpus_generation_id"] = x["admission_id"] = x["supersedes_admission_id"] = None
        for g in x["gates"]:
            if g.get("receipt"):
                g["receipt"]["receipt_sha256"] = g["receipt"]["config_sha256"] = None
        return x
    pa_all, sa_all = load(P, "admissions.jsonl"), load(S, "admissions.jsonl")
    pa = collections.defaultdict(list)
    for x in pa_all:
        pa[(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"], x["revision"])].append(strip_a(x))
    pkeys = set(pa)
    new_revs = []
    for x in sa_all:
        k = (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"], x["revision"])
        if k in pkeys:
            c["admission_equal_except_ids_generation_receipt_refs" if strip_a(x) in pa[k] else "admission_other_difference"] += 1
        else:
            new_revs.append(x)
    c["admission_predecessor_without_counterpart"] = len(pkeys - {(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"],
                                                                   x["revision"]) for x in sa_all})

    def effective(adms):
        sup = {x.get("supersedes_admission_id") for x in adms}
        return {(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]): x for x in adms if x["admission_id"] not in sup}
    pe, se = effective(pa_all), effective(sa_all)
    c["effective_decision_or_eligibility_changed"] = sum(1 for k in pe if (pe[k]["decision"], pe[k]["application_eligible"])
                                                         != (se[k]["decision"], se[k]["application_eligible"]))
    changed_copies = set()
    for x in new_revs:
        k = (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"])
        prev = pe.get(k)
        ok = (prev is not None and x["revision"] == prev["revision"] + 1 and x["rule_set"] == RULE_SET_D3
              and x["application_eligible"] and prev["application_eligible"] and x["decision"] == prev["decision"]
              and se[k] is x)
        if ok:
            # every gate but G06 identical to the predecessor's effective revision (ignoring receipt refs)
            pg = {g["gate_id"]: g for g in strip_a(prev)["gates"]}
            sg = {g["gate_id"]: g for g in strip_a(x)["gates"]}
            ok = all(pg[gid] == sg[gid] for gid in pg if gid != "G06_TEXT_DERIVATIVE_VERIFIED") \
                and sg["G06_TEXT_DERIVATIVE_VERIFIED"]["receipt"]["rule_version"] == "2.0"
        c["new_revision_g06_rule2" if ok else "new_revision_other"] += 1
        if ok:
            changed_copies.add(k[1])

    def rmap(d):
        m = {}
        for p in (d / "registers/receipts").iterdir():
            r = json.loads(p.read_bytes())
            m[(r["subject"]["source_copy_sha256"], r["gate_id"], r["revision"])] = r
        return m
    rp, rs = rmap(P), rmap(S)
    c["receipts_predecessor"], c["receipts_successor"] = len(rp), len(rs)
    c["receipt_predecessor_without_counterpart"] = len(set(rp) - set(rs))
    for k, r in rs.items():
        q = rp.get(k)
        if q is None:
            ok = (k[1] == "G06_TEXT_DERIVATIVE_VERIFIED" and k[2] == 2 and r["rule"]["version"] == "2.0" and k[0] in changed_copies
                  and r["supersedes_receipt_sha256"] is not None)
            c["receipt_new_g06_rule2" if ok else "receipt_other_difference"] += 1
            continue
        top = {f for f in set(r) | set(q) if r.get(f) != q.get(f)} - {"payload"}
        pay = {f for f in set(r["payload"]) | set(q["payload"]) if r["payload"].get(f) != q["payload"].get(f)}
        ok = top <= ALLOWED_RECEIPT and pay <= IDENTITY_PAYLOAD.get(r["gate_id"], set())
        c["receipt_equal_except_generation_config_producer_identity_hashes" if ok else "receipt_other_difference"] += 1

    def texts(d, sub):
        return {sha(p.read_bytes()): p.stem for p in (d / sub).rglob("*.txt")} if (d / sub).is_dir() else {}
    for sub in ("derivatives", "image_ocr", "page_ocr"):
        c[f"{sub}_equal"] = int(texts(P, sub) == texts(S, sub))
    c["producer_config_files"] = sum(1 for _ in (S / "producer_config").glob("*.json")) if (S / "producer_config").is_dir() else 0
    out = {"record_kind": "v3_streamA_d3_generation_comparison",
           "predecessor": json.loads((P / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"],
           "successor": json.loads((S / "exchange/GENERATION.json").read_bytes())["corpus_generation_id"],
           "counts": dict(sorted(c.items()))}
    out["only_intended_differences"] = (
        c["identity_other_difference"] == 0 and c["admission_other_difference"] == 0 and c["new_revision_other"] == 0
        and c["admission_predecessor_without_counterpart"] == 0 and c["effective_decision_or_eligibility_changed"] == 0
        and c["receipt_other_difference"] == 0 and c["receipt_predecessor_without_counterpart"] == 0
        and c["receipt_new_g06_rule2"] == c["new_revision_g06_rule2"]
        and c["derivatives_equal"] == 1 and c["image_ocr_equal"] == 1 and c["page_ocr_equal"] == 1)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0 if out["only_intended_differences"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
