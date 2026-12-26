"""Record what the program answers on the build computer, for the comparison on the second computer (phase Q of Invoke-DQ1.ps1).

  python record_answers.py --questions q.json --replies <folder of <id>.json, as /api/research/ask gave them> --library <release id> --out answers.json [--count 20]

The file holds the questions, and of each answer the places it shows: document, page, position and the hash of the words, never the words.
It travels with the package, not in the repository. Invoke-DQ1.ps1 makes the same lines from the installed product (Shown-Places) and compares.
"""
import argparse
import hashlib
import json
from pathlib import Path

FORMAT = "mimamsa-dq1-answers/1"
LISTS = ("evidence", "further_provisions")          # passages with words
LINKS = ("remedy_links", "also_close")              # places without words


def digest(text) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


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
    ap.add_argument("--count", type=int, default=20)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit("--out exists")
    questions = json.loads(a.questions.read_text(encoding="utf-8"))
    ids = sorted(questions)
    ids = [ids[i * len(ids) // a.count] for i in range(a.count)] if a.count < len(ids) else ids      # spread over the list, not chosen
    rows = []
    for i in ids:
        reply = json.loads((a.replies / f"{i}.json").read_text(encoding="utf-8"))
        if reply["question"] != questions[i]:
            raise SystemExit(f"{i}: the reply is to another question")
        rows.append({"id": i, "question": questions[i], "places": places(reply)})
    a.out.write_text(json.dumps({"format": FORMAT, "library": a.library, "answers": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} answers, {sum(len(r['places']) for r in rows)} lines, sha256 {hashlib.sha256(a.out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
