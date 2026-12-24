"""Cut a quotation register to the copies one library holds (contract 2.2: a signed release refuses entries for copies it lacks).

  python cut_register.py --register R.json --documents <generation>/records/documents.jsonl --out CUT.json

An entry is left out only when the library does not hold its document. An entry for a held document with another copy hash stops
the cut: the register was then written for another copy and must be reviewed, not trimmed. Nothing is added or reworded."""
import argparse
import hashlib
import json
from pathlib import Path

PARTS = ("document_authorisations", "page_restrictions", "passage_restrictions", "page_notices")


def cut(reg: dict, held: dict[str, set[str]]) -> tuple[dict, dict[str, int]]:
    out, left = dict(reg), {}
    for part in PARTS:
        if part not in reg:
            continue
        wrong = [e["doc_id"] for e in reg[part] if e["doc_id"] in held and e["sha256"] not in held[e["doc_id"]]]
        if wrong:
            raise SystemExit(f"{part}: {len(wrong)} entries name another copy of a held document, first {wrong[0]}")
        out[part] = [e for e in reg[part] if e["doc_id"] in held]
        left[part] = len(reg[part]) - len(out[part])
    return out, left


def held_copies(lines) -> dict[str, set[str]]:
    held: dict[str, set[str]] = {}
    for d in (json.loads(x) for x in lines if x.strip()):
        held.setdefault(d["doc_id"], set()).add(d["source_copy"]["sha256"])
    return held


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for a in ("register", "documents", "out"):
        ap.add_argument("--" + a, type=Path, required=True)
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit("--out exists")
    with a.documents.open(encoding="utf-8") as f:
        out, left = cut(json.loads(a.register.read_text(encoding="utf-8")), held_copies(f))
    data = (json.dumps(out, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    a.out.write_bytes(data)
    print(json.dumps({"left_out": left, "sha256": hashlib.sha256(data).hexdigest()}))


if __name__ == "__main__":
    main()
