"""Resolve authored anchors (span_anchors.json) into exact evidence spans (evidence/spans.jsonl).

For each anchor: find the start phrase in the corpus text, then the first end phrase after it, and record
  doc_id, text_sha256 (of the whole text file), page, line_start, line_end, char_start, char_end,
  quote (verbatim, including any OCR artefacts), quote_sha256, para, role, speaker.
Fails closed: wrong text hash, missing phrase, or a span longer than MAX_CHARS stops the build.

  python -I resolve_spans.py --text-dir <folder holding <doc_id>.txt>
  python -I resolve_spans.py --text-dir <folder> --verify      (re-check committed spans against the text)
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_CHARS = 1400
PAGE = re.compile(r"\[\[page (\d+)\]\]")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load(text_dir: Path, doc_id: str, want: str) -> str:
    b = (text_dir / f"{doc_id}.txt").read_bytes()
    if sha(b) != want:
        raise SystemExit(f"TEXT_HASH_MISMATCH {doc_id}")
    return b.decode("utf-8")


def locate(text: str, a: dict) -> dict:
    pos = -1
    for _ in range(a.get("occ", 1)):
        pos = text.find(a["start"], pos + 1)
        if pos < 0:
            raise SystemExit(f"START_NOT_FOUND {a['id']}")
    e = text.find(a["end"], pos)
    if e < 0:
        raise SystemExit(f"END_NOT_FOUND {a['id']}")
    end = e + len(a["end"])
    if end - pos > MAX_CHARS:
        raise SystemExit(f"SPAN_TOO_LONG {a['id']} {end - pos}")
    pages = [int(m.group(1)) for m in PAGE.finditer(text, 0, pos)]
    quote = text[pos:end]
    return {"page": pages[-1] if pages else None, "line_start": text.count("\n", 0, pos) + 1, "line_end": text.count("\n", 0, end) + 1,
            "char_start": pos, "char_end": end, "quote": quote, "quote_sha256": sha(quote.encode("utf-8"))}


def verify(text_dir: Path) -> int:
    bad = 0
    texts: dict[str, str] = {}
    for line in (HERE / "evidence" / "spans.jsonl").read_text(encoding="utf-8").splitlines():
        s = json.loads(line)
        if s["doc_id"] not in texts:
            b = (text_dir / f"{s['doc_id']}.txt").read_bytes()
            if sha(b) != s["text_sha256"]:
                print("TEXT_HASH_MISMATCH", s["doc_id"]); return 2
            texts[s["doc_id"]] = b.decode("utf-8")
        if texts[s["doc_id"]][s["char_start"]:s["char_end"]] != s["quote"] or sha(s["quote"].encode("utf-8")) != s["quote_sha256"]:
            bad += 1
            print("SPAN_MISMATCH", s["span_id"])
    print(json.dumps({"verified_against_text": True, "mismatches": bad}))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-dir", required=True, type=Path)
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if a.verify:
        return verify(a.text_dir)
    spec = json.loads((HERE / "span_anchors.json").read_bytes())
    texts = {k: load(a.text_dir, v["doc_id"], v["text_sha256"]) for k, v in spec["sources"].items()}
    out = []
    for an in spec["spans"]:
        src = spec["sources"][an["src"]]
        out.append({"span_id": an["id"], "doc_id": src["doc_id"], "text_sha256": src["text_sha256"], **locate(texts[an["src"]], an),
                    "para": an["para"], "role": an["role"], "speaker": an["speaker"]})
    (HERE / "evidence").mkdir(exist_ok=True)
    (HERE / "evidence" / "spans.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n" for s in out), encoding="utf-8")
    print(json.dumps({"spans": len(out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
