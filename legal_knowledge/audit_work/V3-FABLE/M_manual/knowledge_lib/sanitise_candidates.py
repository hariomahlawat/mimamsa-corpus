"""Produce the Git copy of a candidate set from the private one (owner decision, 7 December 2026).

Stays in Git for every candidate: id, kind, neutral topic label, modality, basis, verdict, manual anchors (locators),
quotes of public law and public judgments, hashes, review-item ids, which extractors produced it, where two extractors
disagreed on a label, and AI review flags (reviewer, defect class, severity; never the explanation).
Stays in Git as text ONLY where the statement restates public law: the basis is one whose statements are public in
modality_rules.json AND the verdict is in the confirmed list.
Moves to the private store: every other statement (manual readings, advice, service practice, comparisons that describe
what the manual says), every free-text note and search note, the wording of review items, and quotes of editorial notes.
"""
import argparse, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sha = lambda s: hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]
ap = argparse.ArgumentParser()
ap.add_argument("--private", required=True); ap.add_argument("--public", required=True)
a = ap.parse_args()
MR = json.load(open(os.path.join(HERE, "modality_rules.json"), encoding="utf-8"))
CONF = set(MR["verdicts"]["confirmed"])
C = json.load(open(a.private, encoding="utf-8"))
out = {"note": "RESEARCH CANDIDATES, Git copy. Not legal advice, not legally reviewed, not authoritative. Statements appear only where they restate quoted public law; all manual-derived statements, notes and review-item wording are held in the private store and represented here by topic label and hash.",
       "stage": C.get("stage"), "format": 2, "revision": C.get("revision"),
       "private_file_sha256_16": hashlib.sha256(open(a.private, "rb").read()).hexdigest()[:16], "candidates": []}
n_pub = 0
WF = os.path.join(HERE, "WITHHELD_STATEMENTS.json")     # written by statement_wording_scan.py
WITHHELD = set(json.load(open(WF, encoding="utf-8"))["withheld"]) if os.path.exists(WF) else set()
for c in C["candidates"]:
    public = MR["bases"][c["modality_basis"]]["public_statement"] and c["verdict"] in CONF and c["id"] not in WITHHELD
    n_pub += public
    r = {"id": c["id"], "kind": c["kind"], "topic": c["topic"], "modality": c["modality"], "modality_basis": c["modality_basis"], "verdict": c["verdict"],
         "disclosure": "PUBLIC_LAW_STATEMENT" if public else "PRIVATE_MANUAL_DERIVED",
         "statement": c["statement"] if public else None, "statement_sha256_16": sha(c["statement"]),
         "actor": c.get("actor"), "time_limit": c.get("time_limit") if public else None, "form": c.get("form") if public else None,
         "manual": c.get("manual") or [],
         "authority": [{"src": x["src"], "unit": x["unit"], "quote": x["quote"]} for x in c.get("authority") or []],
         "judicial": [{"doc_id": x["doc_id"], "line": x["line"], "quote": x["quote"], "effect": x.get("effect")} for x in c.get("judicial") or []],
         "editorial_notes_cited": [{"rule": x.get("rule"), "status": "COMMENTARY_NOT_LAW", "quote_sha256_16": sha(x.get("quote"))} for x in c.get("editorial_notes_cited") or []],
         "review_item": (c.get("open_question") if re.fullmatch(r"OQ-[A-Z]+-\d+[A-Z]?", c.get("open_question") or "") else ("PRIVATE_TEXT:" + sha(c["open_question"]))) if c.get("open_question") else None,
         "has_private_note": bool(c.get("note") or c.get("searched")),
         "origin": c.get("origin"), "extractors": c.get("extractors"), "extractor_disagreement": c.get("extractor_disagreement"),
         "ai_review_status": c.get("ai_review_status"),
         "state": c.get("state"), "legal_validation": c.get("legal_validation", "NONE"), "duplicate_of": c.get("duplicate_of"), "queue_reason": c.get("queue_reason"),
         "links": [{"type": l.get("type"), "target": l.get("target"), **({"both": l["both"]} if "both" in l else {})} for l in c.get("links") or []],
         "review_question_sha256_16": sha(c.get("review_question")) if c.get("review_question") else None,
         "ai_review_flags": [{"reviewer": f["reviewer"], "defect": f["defect"], "severity": f["severity"], "confidence": f.get("confidence"),
                              "explanation_sha256_16": sha(f.get("explanation")), "disposition": f.get("disposition")} for f in c.get("ai_review_flags") or []]}
    out["candidates"].append(r)
oq = C.get("open_questions") or {}
out["review_items"] = [{"id": k, "status": "OPEN_FOR_COMPETENT_HUMAN_VALIDATION", "text_sha256_16": sha(v if isinstance(v, str) else json.dumps(v, sort_keys=True)),
                        "candidates": [c["id"] for c in C["candidates"] if c.get("open_question") == k]} for k, v in oq.items()]
out["revision_log"] = [{k: v for k, v in e.items() if k in ("revision", "candidate", "review", "changed", "why", "action", "decision")} for e in C.get("revision_log") or []]
import collections
out["counts_by_state"] = dict(collections.Counter(c.get("state") or "EXTRACTED_NOT_CONSOLIDATED" for c in out["candidates"]))
out["counts"] = {"candidates": len(out["candidates"]), "public_law_statements": n_pub, "private_manual_derived": len(out["candidates"]) - n_pub}
json.dump(out, open(a.public, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(out["counts"])
