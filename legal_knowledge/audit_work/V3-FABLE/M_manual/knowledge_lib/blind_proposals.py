"""Make the examiner's copy of a resolver's proposals: reasons and free-text notes removed, so the examiner tests the proposal and not the argument.

  python -I blind_proposals.py CORRECTIONS_PROPOSED.private.json exam/PROPOSALS_FOR_EXAMINER.private.json
"""
import json, os, sys

src, dst = sys.argv[1], sys.argv[2]
P = json.load(open(src, encoding="utf-8"))
out = {"stage": P.get("stage"), "proposals": [], "links": P.get("links") or {}}
for i, p in enumerate(P.get("proposals") or []):
    q = {k: v for k, v in p.items() if k not in ("reason", "question_for_legal_reviewer")}
    q["proposal_index_for_this_id"] = sum(1 for x in P["proposals"][:i] if x.get("id") == p.get("id"))
    q["has_question_for_legal_reviewer"] = bool(p.get("question_for_legal_reviewer"))
    if p.get("action") == "ESCALATE":
        q["question_for_legal_reviewer"] = p.get("question_for_legal_reviewer")   # the examiner must test whether the text answers it
    out["proposals"].append(q)
os.makedirs(os.path.dirname(dst), exist_ok=True)
json.dump(out, open(dst, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
print(len(out["proposals"]), "proposals;", sum(len(v or []) for v in out["links"].values()), "links")
