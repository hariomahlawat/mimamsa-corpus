"""Record what the program answers on the build computer, for the comparison on the second computer (phase Q of Invoke-DQ1.ps1).

  python record_answers.py --questions q.json --replies <folder of <id>.json, as /api/research/ask gave them> --library <release id>
      --program <folder with the Mimamsa.Web.dll that answered> --out answers.json [--count 20]

The file holds the questions, and of each answer the hash of the whole reply and the places it shows: document, page, position and the hash of
the words, never the words. The first line decides whether two answers are the same; the others say where a difference is.
It travels with the package, not in the repository. Invoke-DQ1.ps1 makes the same lines from the installed product (Shown-Places) and compares.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

FORMAT = "mimamsa-dq1-answers/1"
LISTS = ("evidence", "further_provisions")          # passages with words
CHANGING = ("response_id", "timings_ms", "pack")    # new in each reply: an id, the times, the reference of the evidence pack
PROGRAM = ("Mimamsa.Web.dll", "Mimamsa.Core.dll", "Mimamsa.Hybrid.dll")   # Hybrid holds the search by meaning
LINKS = ("remedy_links", "also_close")              # places without words


def digest(text) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def whole(body: str) -> str:
    """The reply as the program sent it, without what is new each time. Each of those must stand in it exactly once: a reply without a pack is no answer."""
    n = {}
    for k in CHANGING:
        body, n[k] = re.subn(rf'"{k}":(?:"[^"]*"|\{{[^{{}}]*\}}),?', "", body)
    return "whole " + (digest(body) if all(v == 1 for v in n.values()) else "not comparable: " + ", ".join(f"{k} {v}" for k, v in n.items()))


def places(reply: dict) -> list[str]:
    """One line for each passage and link, in the order shown. Kept equal to Shown-Places in Invoke-DQ1.ps1 (tests/test_dq1_driver.py)."""
    out = []
    for name in LISTS:
        for p in reply.get(name) or []:
            opening = p.get("opening") or {}
            out.append(f"{name} {p['doc_id']} {p['copy_sha256'][:12]} p{p['page']} {p['start']}-{p['end']} {digest(p['text'])} {digest(opening.get('text'))}")
    for name in LINKS:
        out += [f"{name} {p['doc_id']} p{p['page']} {p['number']}" for p in reply.get(name) or []]
    out.append("apart " + " ".join(reply.get("judgments_apart") or []))
    out.append("notes " + " ".join(digest(reply.get(k)) for k in ("service_note", "code_change_note", "editions_note")))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("questions", "replies", "out"):
        ap.add_argument("--" + n, type=Path, required=True)
    ap.add_argument("--library", required=True, help="the release id the replies came from")
    ap.add_argument("--program", type=Path, required=True, help="the folder of the program that gave the replies")
    ap.add_argument("--count", type=int, default=20, help="the trial accepts no fewer than 20")
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit("--out exists")
    questions = json.loads(a.questions.read_text(encoding="utf-8"))
    ids = sorted(questions)
    if len(ids) < a.count:
        raise SystemExit(f"{len(ids)} questions, {a.count} asked for")
    ids = [ids[i * len(ids) // a.count] for i in range(a.count)]      # spread over the list, not chosen
    rows = []
    for i in ids:
        body = (a.replies / f"{i}.json").read_bytes().decode("utf-8")      # as sent: no change of line ends
        reply, first = json.loads(body), whole(body)
        if "not comparable" in first:
            raise SystemExit(f"{i}: {first}")
        if reply["question"] != questions[i]:
            raise SystemExit(f"{i}: the reply is to another question")
        rows.append({"id": i, "question": questions[i], "places": [first, *places(reply)]})
    a.out.write_text(json.dumps({"format": FORMAT, "library": a.library, "program": {f: hashlib.sha256((a.program / f).read_bytes()).hexdigest() for f in PROGRAM}, "answers": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} answers, {sum(len(r['places']) for r in rows)} lines, sha256 {hashlib.sha256(a.out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
