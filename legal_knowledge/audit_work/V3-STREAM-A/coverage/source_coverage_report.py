"""V3 evaluation interface: SOURCE COVERAGE reporting (owner direction 6, 2026-12-06).

Answers one question only: are the sources an evaluation question relies on present in the corpus, and in which state?
It does NOT evaluate answers or legal reasoning (a separate instrument), and it never reads a protected holdout: a set
whose `protected` is not false, or whose path names a holdout/blind/sealed/protected set, is refused before parsing.

Inputs
  --set        a source citation set (SOURCE_CITATION_SET.schema.json), e.g. the golden set's citation list
  --repo       repository root (MKR-1 outcome register, unopenable originals, C13 acquisition manifest, SA-F1 draft)
  --c15        optional: the cached Cycle 15 v7 records (MKR-2 C14/C15 candidates; doc_id, neutral citation, digest)
  --out-json / --out-md   the report (no local paths; only ids, statuses and citation strings from the set)

Statuses per citation (strongest wins; never inferred from title similarity alone):
  PRESENT_SERVED          in the MKR-1 release of record and served lexically
  PRESENT_NOT_SEARCHABLE  in MKR-1 but not lexically searchable (EXCLUDED_SOURCE_DEFECT or SERVED_NO_LEXICAL_PASSAGES)
  MKR2_CANDIDATE          in the approved MKR-2 candidate population (C14/C15, C13, C5 statutory subset); subject to H-G1/H-G2
  OBSERVED_LATER_RELEASE  held and inventoried (e.g. SA-F1 non-statutory C5, C12) but not scheduled for MKR-2
  AMBIGUOUS               more than one corpus identity matches; a reviewer must pick
  NOT_FOUND               identifiers were sufficient and nothing matched
  INSUFFICIENT_IDENTIFIER the citation carries no identifier this tool can match exactly (add a neutral citation, doc_id,
                          sha256 or a normalised instrument name)
Section-level presence is reported as INSTRUMENT_ONLY: the instrument is matched, the section record is not checked here.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
from pathlib import Path

PROTECTED_WORDS = ("holdout", "hold-out", "blind", "sealed", "protected")
STOP = {"the", "of", "and", "for", "in", "a", "an", "to", "act", "rules", "regulations", "regulation", "rule"}
RANK = ["PRESENT_SERVED", "PRESENT_NOT_SEARCHABLE", "MKR2_CANDIDATE", "OBSERVED_LATER_RELEASE"]


class Refused(Exception):
    pass


def tokens(s: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", (s or "").lower()) if t]


def nc_key(s: str | None) -> str | None:
    m = re.fullmatch(r"\s*(\d{4})\s*INSC\s*(\d+)\s*", s or "", re.I)
    return f"{m.group(1)}insc{int(m.group(2))}" if m else None


class Corpus:
    """Identities with a state, from committed registers (and optionally the cached C15 records)."""

    def __init__(self, repo: Path, c15: Path | None):
        self.ids: list[dict] = []
        o = json.loads((repo / "app/b1/evidence/c16_mkr1/OUTCOME_REGISTER.json").read_bytes())
        un = {x["doc_id"]: x["raw_sha256"] for x in json.loads((repo / "app/b1/evidence/c16_mkr1/UNOPENABLE_ORIGINALS.json").read_bytes())["items"]}
        for d in o["documents"]:
            st = "PRESENT_SERVED" if d["outcome"] == "SERVED" else "PRESENT_NOT_SEARCHABLE"
            self.ids.append({"source": "MKR-1", "doc_id": d["doc_id"], "doc_type": d.get("doc_type"), "sha256": d["original_sha256"] or un.get(d["doc_id"]),
                             "state": st, "outcome": d["outcome"], "text": d["doc_id"]})
        man = repo / "legal_knowledge/audit_work/C13-A7-ACQUISITION/acquisition/ACQUISITION_MANIFEST_C13.csv"
        if man.is_file():
            for r in csv.DictReader(open(man, encoding="utf-8")):
                if r.get("status") == "DOWNLOADED":
                    held = "HOLD" in (r.get("access_eligibility") or "").upper()
                    self.ids.append({"source": "C13", "doc_id": r["target_id"], "doc_type": None, "sha256": r.get("sha256") or None,
                                     "state": "OBSERVED_LATER_RELEASE" if held else "MKR2_CANDIDATE", "outcome": "HELD_MARKING" if held else None,
                                     "text": f"{r['target_id']} {r.get('description', '')}"})
        f1 = repo / "legal_knowledge/audit_work/V3-STREAM-A/SA_F1_DRAFT_DISPOSITIONS.json"
        if f1.is_file():
            for r in json.loads(f1.read_bytes())["rows"]:
                if r.get("in_handover_union"):
                    continue
                c5_statutory = r["collection"] == "c5_working_store" and r.get("kind") == "statute_or_gazette"
                self.ids.append({"source": "SA-F1:" + r["collection"], "doc_id": r.get("source_id"), "doc_type": None, "sha256": r["sha256"],
                                 "state": "MKR2_CANDIDATE" if c5_statutory else "OBSERVED_LATER_RELEASE", "outcome": None,
                                 "text": r.get("source_id") or ""})
        if c15 and c15.is_file():
            for line in c15.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.ids.append({"source": "C14/C15", "doc_id": r["doc_id"], "doc_type": None, "sha256": r.get("original_sha256"),
                                     "state": "MKR2_CANDIDATE", "outcome": None,
                                     "text": " ".join(str(x) for x in (r["doc_id"], r.get("neutral_citation") or "", r.get("title_metadata") or ""))})
        self.by_sha = collections.defaultdict(list)
        self.by_id = collections.defaultdict(list)
        for i in self.ids:
            if i["sha256"]:
                self.by_sha[i["sha256"]].append(i)
            if i["doc_id"]:
                self.by_id[i["doc_id"]].append(i)

    def match(self, c: dict) -> tuple[list[dict], str]:
        if c.get("sha256"):
            return self.by_sha.get(c["sha256"], []), "sha256"
        if c.get("doc_id"):
            return self.by_id.get(c["doc_id"], []), "doc_id"
        k = nc_key(c.get("neutral_citation"))
        if k:
            return [i for i in self.ids if k in "".join(tokens(i["text"])) or k in re.sub(r"[^a-z0-9]", "", i["text"].lower())], "neutral_citation"
        if c.get("instrument") and c["citation_type"] in ("act", "section", "rules", "regulations"):
            want = [t for t in tokens(c["instrument"]) if t not in STOP]
            if not want:
                return [], "none"
            # exact corpus slug first (act-army-1950, rules-army-1954, regs-...); token containment only as a fallback,
            # which is reported AMBIGUOUS whenever more than one identity matches
            j = "-".join(want)
            exact = [i for i in self.ids if i["doc_id"] in (f"act-{j}", f"rules-{j}", f"regs-{j}", f"regulations-{j}")]
            if exact:
                return exact, "instrument_slug"
            hits = [i for i in self.ids if set(want) <= set(tokens(i["text"]))]
            english = [i for i in hits if not (i["doc_id"] or "").endswith("-hi")]
            return (english or hits), "instrument_tokens"
        return [], "none"


def report(set_path: Path, corpus: Corpus) -> dict:
    low = str(set_path).lower()
    if any(w in low for w in PROTECTED_WORDS):
        raise Refused("PROTECTED_SET_REFUSED: the path names a protected set; this tool never reads one")
    s = json.loads(set_path.read_bytes())
    if s.get("protected") is not False or s.get("purpose") != "CORPUS_COVERAGE" or s.get("schema") != "mimamsa.v3.evaluation.source-citation-set/1":
        raise Refused("SET_REFUSED: not an unprotected CORPUS_COVERAGE source citation set")
    rows, per_q = [], {}
    for it in s["items"]:
        qs = []
        for c in it["citations"]:
            hits, how = corpus.match(c)
            if how == "none":
                status = "INSUFFICIENT_IDENTIFIER"
            elif not hits:
                status = "NOT_FOUND"
            else:
                best = min(RANK.index(h["state"]) for h in hits)
                top = [h for h in hits if RANK.index(h["state"]) == best]
                distinct = {(h["source"], h["doc_id"]) for h in top}
                status = RANK[best] if len(distinct) == 1 or how == "sha256" else "AMBIGUOUS"
            section_note = "INSTRUMENT_ONLY" if c["citation_type"] == "section" and status in RANK else None
            rows.append({"question_id": it["question_id"], "raw": c["raw"], "citation_type": c["citation_type"], "essential": c.get("essential", True),
                         "matched_by": how, "status": status, "section_level": section_note,
                         "matches": sorted({f"{h['source']}:{h['doc_id']}" for h in hits})[:10]})
            qs.append(rows[-1])
        ess = [r for r in qs if r["essential"]] or qs
        per_q[it["question_id"]] = ("COVERED_NOW" if all(r["status"] == "PRESENT_SERVED" for r in ess) else
                                    "COVERED_AFTER_MKR2" if all(r["status"] in ("PRESENT_SERVED", "MKR2_CANDIDATE") for r in ess) else
                                    "NEEDS_REVIEW" if any(r["status"] in ("AMBIGUOUS", "INSUFFICIENT_IDENTIFIER") for r in ess) else "GAP")
    return {"schema": "mimamsa.v3.evaluation.source-coverage-report/1", "set_id": s["set_id"], "purpose": "CORPUS_COVERAGE",
            "note": "Source presence only. Not an evaluation of answers or legal reasoning; no legal validation implied.",
            "citations": len(rows), "by_status": dict(collections.Counter(r["status"] for r in rows)),
            "questions": len(per_q), "question_coverage": dict(collections.Counter(per_q.values())),
            "per_question": per_q, "rows": rows}


def markdown(r: dict) -> str:
    out = [f"# Source coverage report: {r['set_id']}", "", r["note"], "",
           f"Citations: {r['citations']}. By status: " + ", ".join(f"{k} {v}" for k, v in sorted(r["by_status"].items())) + ".",
           f"Questions: {r['questions']}. " + ", ".join(f"{k} {v}" for k, v in sorted(r["question_coverage"].items())) + ".", "",
           "| Question | Citation | Status | Matched by | Matches |", "| --- | --- | --- | --- | --- |"]
    for x in r["rows"]:
        st = x["status"] + (f" ({x['section_level']})" if x["section_level"] else "")
        out.append(f"| {x['question_id']} | {x['raw']} | {st} | {x['matched_by']} | {'; '.join(x['matches']) or '-'} |")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, type=Path)
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--c15", type=Path)
    ap.add_argument("--out-json", required=True, type=Path)
    ap.add_argument("--out-md", type=Path)
    a = ap.parse_args()
    try:
        r = report(a.set, Corpus(a.repo, a.c15))
    except Refused as e:
        print(str(e))
        return 3
    a.out_json.write_text(json.dumps(r, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if a.out_md:
        a.out_md.write_text(markdown(r), encoding="utf-8")
    print(json.dumps({k: r[k] for k in ("citations", "by_status", "questions", "question_coverage")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
