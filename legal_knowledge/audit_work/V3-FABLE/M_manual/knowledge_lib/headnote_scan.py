"""Find judicial quotes that sit in a reporter's headnote rather than in the judgment.

Supreme Court Reports renditions print a headnote (catch-words, a summary under HELD, lists of cases) before the judgment. A quote from
there is the reporter's summary, not the court's words. The quote check cannot see this: the words are on the stated line.

Rule (deterministic, conservative): in a held text that contains a judgment-start marker within its first 60% of lines, a quote on a
line before the first marker is a HEADNOTE quote. Texts with no marker are reported as NOT_DETERMINABLE and not flagged.

Public output: candidate ids, doc ids and line numbers only.

  python -I headnote_scan.py --corpus <corpus data> --knowledge <private knowledge dir> --out HEADNOTE_SCAN.json
"""
import argparse, collections, json, os, re

MARK = re.compile(r"Judgment of the Court was delivered|Judgments? of the Court (was|were) delivered|^\s*J\s?U\s?D\s?G\s?M\s?E\s?N\s?T\s*$|^\s*O\s?R\s?D\s?E\s?R\s*$|JURISDICTION\s*:|, J\.\s*[-—:]|, C\.?J\.?I?\.?\s*[-—:]")
ap = argparse.ArgumentParser()
ap.add_argument("--corpus", required=True); ap.add_argument("--knowledge", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
cache = {}


def start(doc):
    if doc not in cache:
        p = os.path.join(a.corpus, "text", doc + ".txt")
        if not os.path.exists(p):
            cache[doc] = None
        else:
            L = open(p, encoding="utf-8", errors="replace").read().split("\n")
            i = next((n for n, l in enumerate(L) if MARK.search(l)), None)
            head = any(re.search(r"^\s*HELD\s*[:.]|^\s*HEADNOTE|^\s*Held\s*:", l) for l in L[:i or 0])
            # only a rendition that actually prints a headnote before the marker is treated as having one
            cache[doc] = (i + 1) if (i is not None and i < 0.6 * len(L) and head) else 0
    return cache[doc]


rep = {"note": "Quotes located before the judgment-start marker in a rendition that prints a headnote. Deterministic screen; a flagged quote must be re-anchored "
               "in the court's own reasoning or removed. An unflagged quote is not thereby shown to be a holding.", "stages": {}}
for stage in sorted(os.listdir(a.knowledge)):
    f = os.path.join(a.knowledge, stage, "candidates.private.json")
    if not os.path.exists(f):
        continue
    C = json.load(open(f, encoding="utf-8"))["candidates"]
    flagged, nd, total = [], 0, 0
    for c in C:
        if (c.get("state") or "").startswith("RETIRED"):
            continue
        for j in c.get("judicial") or []:
            total += 1
            s = start(j.get("doc_id") or "")
            if not s:
                nd += 1
            elif isinstance(j.get("line"), int) and j["line"] < s:
                flagged.append({"id": c["id"], "doc_id": j["doc_id"], "line": j["line"], "judgment_starts_at_line": s, "only_judicial_support": len(c["judicial"]) == 1,
                                "state": c.get("state") or "EXTRACTED_NOT_CONSOLIDATED"})
    rep["stages"][stage] = {"judicial_quotes_on_active_candidates": total, "in_texts_without_a_detectable_headnote": nd, "flagged_in_headnote": len(flagged),
                            "candidates_flagged": len({x["id"] for x in flagged}), "flagged": flagged}
    print(stage, total, "quotes;", nd, "not determinable;", len(flagged), "in headnote;", len({x["id"] for x in flagged}), "candidates")
rep["documents_with_headnote_detected"] = sorted(d for d, s in cache.items() if s)
json.dump(rep, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
