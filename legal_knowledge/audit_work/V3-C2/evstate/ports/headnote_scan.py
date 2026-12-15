"""PORT of V3-FABLE/M_manual/knowledge_lib/headnote_scan.py at 9eb55bd5, logic unchanged (parity-tested), made importable.

Find judicial quotes that sit in a reporter's headnote rather than in the judgment. Rule (deterministic, conservative):
in a held text that contains a judgment-start marker within its first 60% of lines AND prints a headnote before it, a
quote on a line before the first marker is a HEADNOTE quote. Texts with no marker are NOT_DETERMINABLE and not flagged.
Public output: candidate ids, doc ids and line numbers only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

MARK = re.compile(r"Judgment of the Court was delivered|Judgments? of the Court (was|were) delivered|^\s*J\s?U\s?D\s?G\s?M\s?E\s?N\s?T\s*$|^\s*O\s?R\s?D\s?E\s?R\s*$|JURISDICTION\s*:|, J\.\s*[-—:]|, C\.?J\.?I?\.?\s*[-—:]")
HEAD = re.compile(r"^\s*HELD\s*[:.]|^\s*HEADNOTE|^\s*Held\s*:")
NOTE = ("Quotes located before the judgment-start marker in a rendition that prints a headnote. Deterministic screen; a flagged quote must be re-anchored "
        "in the court's own reasoning or removed. An unflagged quote is not thereby shown to be a holding.")


def judgment_start(L: list[str]) -> int:
    """1-based line where the judgment proper starts, or 0 where no headnote can be determined."""
    i = next((n for n, l in enumerate(L) if MARK.search(l)), None)
    head = any(HEAD.search(l) for l in L[:i or 0])
    return (i + 1) if (i is not None and i < 0.6 * len(L) and head) else 0


class Starts:
    def __init__(self, corpus: str):
        self.corpus, self.cache = corpus, {}

    def __call__(self, doc):
        if doc not in self.cache:
            p = os.path.join(self.corpus, "text", doc + ".txt")
            self.cache[doc] = None if not os.path.exists(p) else judgment_start(open(p, encoding="utf-8", errors="replace").read().split("\n"))
        return self.cache[doc]


def scan_candidates(C: list[dict], start) -> dict:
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
                flagged.append({"id": c["id"], "doc_id": j["doc_id"], "line": j["line"], "judgment_starts_at_line": s,
                                "only_judicial_support": len(c["judicial"]) == 1, "state": c.get("state") or "EXTRACTED_NOT_CONSOLIDATED"})
    return {"judicial_quotes_on_active_candidates": total, "in_texts_without_a_detectable_headnote": nd, "flagged_in_headnote": len(flagged),
            "candidates_flagged": len({x["id"] for x in flagged}), "flagged": flagged}


def scan(corpus: str, knowledge: str) -> dict:
    start = Starts(corpus)
    rep = {"note": NOTE, "stages": {}}
    for stage in sorted(os.listdir(knowledge)):
        f = os.path.join(knowledge, stage, "candidates.private.json")
        if not os.path.exists(f):
            continue
        rep["stages"][stage] = scan_candidates(json.load(open(f, encoding="utf-8"))["candidates"], start)
        s = rep["stages"][stage]
        print(stage, s["judicial_quotes_on_active_candidates"], "quotes;", s["in_texts_without_a_detectable_headnote"], "not determinable;",
              s["flagged_in_headnote"], "in headnote;", s["candidates_flagged"], "candidates")
    rep["documents_with_headnote_detected"] = sorted(d for d, s in start.cache.items() if s)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True); ap.add_argument("--knowledge", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rep = scan(a.corpus, a.knowledge)
    json.dump(rep, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
