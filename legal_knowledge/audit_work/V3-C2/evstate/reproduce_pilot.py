"""K1/K2 acceptance: load the 55 pilot candidates into the review queue, re-verify every quote against held text with the
K2 verifier, and compare with the research verification file (V3-FABLE VERIFICATION.json, e9c5777f).

Compared: per-candidate Q and J counts, the modality-discipline result, the hash of every held section used, and the
hash of the held Rules document. Manual anchors (M) need the private manual store and are reported NOT_RUN here.

  python -I -m evstate.reproduce_pilot --corpus <held corpus data folder> [--out <report.json outside the repo>]

Read-only on the corpus. Prints counts and hashes only; exits 2 on any difference or any quote failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .candidates import Actor, ReviewQueue, knowledge_candidates_from_pilot
from .quote_verifier import FilesystemCorpusStore, QuoteVerifier, load_anchors, per_candidate_counts, requests_from_candidates, sha256

HERE = Path(__file__).resolve().parents[1]
FIX = HERE / "fixtures" / "fable_e9c5777f"


def reproduce(corpus: Path, anchors: Path = HERE / "config" / "unsplit_anchors.pilot.json") -> dict:
    cand_file = json.loads((FIX / "candidates.json").read_text(encoding="utf-8"))
    ref = json.loads((FIX / "VERIFICATION.json").read_text(encoding="utf-8"))
    store = FilesystemCorpusStore(corpus)
    verifier = QuoteVerifier(store, load_anchors(anchors))
    report = verifier.verify_all(requests_from_candidates(cand_file))
    counts = per_candidate_counts(report)

    queue = ReviewQueue(clock=lambda: "1970-01-01T00:00:00Z")
    loader = Actor("PROGRAM", "reproduce-pilot")
    for c in knowledge_candidates_from_pilot(cand_file):
        queue.propose(c, loader, verifier=verifier)
    d_ours = {e["candidate_id"]: e["checks"]["D_modality_discipline"]["result"] == "PASS" for e in queue.entries() if e["op"] == "PROPOSE"}

    diffs = []
    for row in ref["rows"]:
        cid = row["id"]
        ours = counts.get(cid, {"Q_quotes": "0/0", "J_judgment_quotes": "0/0"})
        for k in ("Q_quotes", "J_judgment_quotes"):
            if ours[k] != row["checks"][k]:
                diffs.append({"candidate": cid, "check": k, "research": row["checks"][k], "k2": ours[k]})
        if d_ours.get(cid) != row["checks"]["D_modality_discipline"]:
            diffs.append({"candidate": cid, "check": "D", "research": row["checks"]["D_modality_discipline"], "k2": d_ours.get(cid)})
    for prov, meta in ref["held_sections_used"].items():
        rec = store.provision("act-army-1950", prov)
        got = sha256(rec.text)[:16] if rec else None
        if got != meta["text_sha256_16"]:
            diffs.append({"held_section": prov, "research_sha256_16": meta["text_sha256_16"], "k2": got})
    rules = store.document("rules-army-rules-1954")
    got = rules.sha256[:16] if rules else None
    if got != ref["held_rules_document_sha256_16"]:
        diffs.append({"held_rules_document": True, "research_sha256_16": ref["held_rules_document_sha256_16"], "k2": got})
    return {"candidates": len(ref["rows"]), "loaded_into_queue": len(queue.candidate_ids()),
            "quotes": len(report.results), "quotes_verified": len(report.results) - len(report.failures),
            "failures": [{"request": f.request_id, "status": f.status} for f in report.failures],
            "differences_from_research_verification": diffs, "manual_anchor_check": "NOT_RUN (private manual store not used)",
            "reproduced": not diffs and not report.failures}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    r = reproduce(a.corpus)
    if a.out:
        a.out.write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(json.dumps(r, indent=1))
    return 0 if r["reproduced"] else 2


if __name__ == "__main__":
    sys.exit(main())
