"""PORT of V3-FABLE/C_validation/verify_treatments.py at 9eb55bd5, logic unchanged (parity-tested), made importable.

Deterministic check of proposition-level judicial treatment records, and a committable sanitised copy.
  Q  every proposition and treatment quote is a whitespace-normalised substring of the stated line of the stated held text
  P  treatments point at propositions that exist; FOLLOWS/APPLIES edges come from a passage recorded as HOLDING
  F  field vocabulary (passage_is, treatment type)
  H  the quoted line is not inside a reporter's headnote, where one can be detected (acquired report scans only)
Evidence exists where stated; nothing about legal correctness.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

PASS = {"HOLDING", "OBITER", "SUMMARY_OF_EARLIER_CASE", "ARGUMENT_OF_COUNSEL", "QUOTATION_OF_STATUTE"}
TYPES = {"FOLLOWS", "APPLIES", "EXPLAINS", "QUALIFIES", "DISTINGUISHES", "DOUBTS", "DISAPPROVES", "OVERRULES",
         "CONTRARY_VIEW_EARLIER_CASE_NOT_NOTICED", "LIMITED_TO_FACTS"}
REPORT_NOTE = ("Deterministic checks only: the quoted words are on the stated line of the stated held text, and the record is well formed. "
               "Whether a passage is a holding, and whether one decision really follows, qualifies or departs from another, is an AI reading awaiting legal review.")
PUBLIC_NOTE = "Research candidates from an AI reading of held judgments. Evidence locators verified by program; legal_validation NONE. Not for production use."


def norm(s):
    return " ".join((s or "").split())


class HeldLines:
    """Read-only line access to held judgment text (corpus text/<doc>.txt, or acquired texts for 'acq:' ids)."""

    def __init__(self, corpus: str, acquired: str | None = None):
        self.corpus, self.acquired, self.cache = corpus, acquired, {}

    def __call__(self, doc):
        if doc not in self.cache:
            p = None
            if doc.startswith("acq:") and self.acquired:
                m = [f for f in os.listdir(self.acquired) if f.startswith(doc[4:]) and f.endswith(".txt")]
                p = os.path.join(self.acquired, m[0]) if m else None
            else:
                p = os.path.join(self.corpus, "text", doc + ".txt")
            self.cache[doc] = open(p, encoding="utf-8", errors="replace").read().split("\n") if p and os.path.exists(p) else None
        return self.cache[doc]


def quote_ok(lines, doc, line, quote):
    L = lines(doc or "")
    if L is None:
        return "Q:DOCUMENT_NOT_HELD"
    if not isinstance(line, int) or not (1 <= line <= len(L)):
        return "Q:LINE_OUT_OF_RANGE"
    if len(norm(quote)) < 25:
        return "Q:QUOTE_TOO_SHORT"
    if norm(quote) not in norm(L[line - 1]):
        return "Q:QUOTE_NOT_ON_LINE"
    return None


def headnote(lines, doc, line):
    if not doc.startswith("acq:"):
        return False
    L = lines(doc) or []
    start = next((i for i, l in enumerate(L) if re.search(r"Judgment of the Court was delivered|^\s*JUDGMENT\s*$|JURISDICTION\s*:", l)), None)
    return start is not None and line - 1 < start


def verify_family(D: dict, lines, default_name: str) -> tuple[dict, dict]:
    """Returns (public copy, report entry) for one family file."""
    fam = D.get("family") or default_name
    bad, props, treats = [], {}, []
    for p in D.get("propositions") or []:
        e = [x for x in [quote_ok(lines, p.get("doc_id"), p.get("line"), p.get("quote"))] if x]
        if p.get("passage_is") not in PASS:
            e.append("F:PASSAGE_IS")
        if not e and headnote(lines, p["doc_id"], p["line"]):
            e.append("H:QUOTE_IN_HEADNOTE")
        if e:
            bad.append({"id": p.get("pid"), "checks_failed": e})
        else:
            props[p["pid"]] = p
    for t in D.get("treatments") or []:
        e = [x for x in [quote_ok(lines, t.get("doc_id"), t.get("line"), t.get("quote"))] if x]
        if t.get("type") not in TYPES:
            e.append("F:TYPE")
        if t.get("from_pid") not in props:
            e.append("P:FROM_MISSING_OR_FAILED")
        elif t.get("type") in ("FOLLOWS", "APPLIES") and props[t["from_pid"]]["passage_is"] != "HOLDING":
            e.append("P:FOLLOWS_FROM_NON_HOLDING")
        if t.get("to_pid") and t["to_pid"] not in props:
            e.append("P:TO_MISSING_OR_FAILED")
        if not t.get("to_pid") and not t.get("to_case"):
            e.append("P:NO_TARGET")
        if e:
            bad.append({"id": t.get("tid"), "checks_failed": e})
        else:
            treats.append(t)
    cut = lambda r: {**r, "quote": norm(r["quote"])[:300]}  # noqa: E731
    pub = {"note": PUBLIC_NOTE, "family": fam, "title": D.get("title"), "legal_validation": "NONE", "anchors_read": D.get("anchors_read"),
           "propositions": [cut(p) for p in props.values()], "treatments": [cut(t) for t in treats],
           "amendments": D.get("amendments") or [], "missing": D.get("missing") or [], "unresolved": D.get("unresolved") or []}
    courts = collections.Counter((p.get("court") or "?").split("-")[0] for p in props.values())
    entry = {"title": D.get("title"), "propositions_submitted": len(D.get("propositions") or []), "propositions_passing": len(props),
             "by_passage_kind": dict(collections.Counter(p["passage_is"] for p in props.values())), "by_court": dict(courts),
             "distinct_judgments": len({p["doc_id"] for p in props.values()}),
             "treatments_submitted": len(D.get("treatments") or []), "treatments_passing": len(treats),
             "treatments_by_type": dict(collections.Counter(t["type"] for t in treats)),
             "treatments_to_cases_not_held": sum(1 for t in treats if not t.get("to_pid")),
             "amendments": len(D.get("amendments") or []), "missing": len(D.get("missing") or []), "unresolved": len(D.get("unresolved") or []), "failed": bad}
    return pub, entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True); ap.add_argument("--acquired"); ap.add_argument("--in", dest="inp", nargs="+", required=True)
    ap.add_argument("--out-dir", required=True); ap.add_argument("--report", required=True)
    a = ap.parse_args(argv)
    lines = HeldLines(a.corpus, a.acquired)
    rep = {"note": REPORT_NOTE, "families": {}}
    os.makedirs(a.out_dir, exist_ok=True)
    for f in a.inp:
        D = json.load(open(f, encoding="utf-8"))
        pub, entry = verify_family(D, lines, os.path.basename(f))
        fam = pub["family"]
        json.dump(pub, open(os.path.join(a.out_dir, f"{fam}.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
        rep["families"][fam] = entry
        print(fam, {k: v for k, v in entry.items() if k not in ("failed", "title")}, "failed", len(entry["failed"]))
    json.dump(rep, open(a.report, "w", encoding="utf-8", newline="\n"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
