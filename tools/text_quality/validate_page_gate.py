"""Validate the page-level OCR fallback gate (pipeline.extract.ocr_fallback) against Fable's native-text integrity
screen of 18 Dec 2026 and a random control sample of unflagged text-layer pages.

    python -I -X utf8 tools/text_quality/validate_page_gate.py <S4 tree> <screen.jsonl> <out.json> [--control N]

<S4 tree> is a kbuild S4 tree (data/documents.jsonl, data/derived_text.jsonl, originals/<sha256>.pdf): the gate runs on
the exact copies a generation serves. The screen is NATIVE_TEXT_INTEGRITY_SCREEN_2026-12-18.jsonl (Fable, commit
205eb5cd). Output: counts and identifiers only, never source text.

The gate reads the raw PyMuPDF text layer, as pipeline.extract does at ingestion. For every page it sends, the served
page text of the generation is also checked (Fable review, 18 Dec): a page whose raw layer is lost but whose served
text is sound (control and private-use characters under 2%, 30 or more letters, and at least half the document's median
readable words per page, so a clean header above a lost page does not pass) is reported as
RAW_LAYER_LOST_SERVED_TEXT_SOUND. At ingestion such a page is rightly sent to OCR (the extractor's own text would be
junk), but in the existing corpus it is already recovered and is neither a loss nor a vision-queue candidate.
"""
from __future__ import annotations

import collections
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.extract import ocr_fallback, page_text  # noqa: E402

EXPECT = {  # Fable finding -> should the gate send the page to OCR?
    "ENGLISH_TEXT_LOST_RECOVERABLE_BY_OCR": True,
    "TEXT_LOST_LITTLE_TEXT": True,
    "NON_ENGLISH_PAGE_TEXT_MISSING": True,
    "BLANK_PAGE_NO_LOSS": False,
    "SHORT_PAGE_LITTLE_INK": False,
    "OTHER_HEURISTIC_FLAG_NOT_EXAMINED": None,   # not examined by Fable: reported, not scored
    "HEADER_LINES_LOST_BODY_INTACT": None,       # body intact: reported, not scored
    "HINDI_TEXT_LEGACY_ENCODING": None,
}


MARK = re.compile(r"^\[\[page (\d+)\]\]\n", re.M)


def served_pages(tree: Path, text_path: str) -> dict[int, str]:
    allt = (tree / text_path).read_text(encoding="utf-8-sig")
    marks, out = list(MARK.finditer(allt)), {}
    for i, m in enumerate(marks):
        out[int(m.group(1))] = allt[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(allt)]
    return out


WORD = re.compile(r"[A-Za-z]{2,}")


def served_sound(text: str | None, median_words: float = 0.0) -> bool:
    if not text:
        return False
    bad = sum(1 for c in text if (unicodedata.category(c) in ("Cc", "Co") and c not in "\n\t\r") or c == "\ufffd")
    return (bad / len(text) < 0.02 and sum(c.isalpha() for c in text) >= 30
            and len(WORD.findall(text)) >= 0.5 * median_words)   # coverage: a clean header alone does not pass


def main(tree: Path, screen: Path, out: Path, control_n: int = 2000) -> int:
    docs = {}
    for line in (tree / "data" / "documents.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        sc = d.get("source_copy") or {}
        if sc.get("mime_type") == "application/pdf":
            docs[d["doc_id"]] = (sc["sha256"], d.get("text_method"))
    rows = [json.loads(l) for l in screen.open(encoding="utf-8")]
    flagged = {(r["doc_id"], r["page"]) for r in rows}
    pdf_pages, text_paths = [], {}
    for line in (tree / "data" / "derived_text.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        text_paths.setdefault(d["doc_id"], d.get("text_path"))
        if d["doc_id"] in docs:
            pdf_pages += [(d["doc_id"], p["page"]) for p in d["pages"]
                          if p.get("method") == "pdf_text" and (d["doc_id"], p["page"]) not in flagged]
    rng = random.Random(20261218)
    control = rng.sample(pdf_pages, min(control_n, len(pdf_pages)))
    jobs = [(r["doc_id"], r["page"], r["finding"]) for r in rows] + [(d, p, "CONTROL_UNFLAGGED") for d, p in control]
    by_doc = collections.defaultdict(list)
    for j in jobs:
        by_doc[j[0]].append(j)
    res, missing = [], []
    for doc_id, items in sorted(by_doc.items()):
        if doc_id not in docs:
            missing += [(doc_id, p) for _, p, _ in items]
            continue
        path = tree / "originals" / f"{docs[doc_id][0]}.pdf"
        served = None
        with pymupdf.open(path) as pdf:
            for _, page, finding in items:
                text, _ = page_text(pdf[page - 1])
                flags = ocr_fallback(pdf[page - 1], text)
                partial = [f for f in flags if f.startswith("partial:")]
                gate = [f for f in flags if not f.startswith("partial:")]
                if gate and served is None:
                    served = served_pages(tree, text_paths[doc_id]) if text_paths.get(doc_id) else {}
                    counts = sorted(len(WORD.findall(t)) for t in served.values())
                    median = counts[len(counts) // 2] if counts else 0
                res.append({"doc_id": doc_id, "page": page, "finding": finding, "gate": gate, "partial": partial,
                            "served_sound": bool(gate) and served_sound((served or {}).get(page), median)})
    summary = {}
    for finding in sorted({r["finding"] for r in res}):
        sel = [r for r in res if r["finding"] == finding]
        hit = [r for r in sel if r["gate"]]
        summary[finding] = {"pages": len(sel), "sent_to_ocr": len(hit), "expected": EXPECT.get(finding, False),
                            "partial_listed": sum(bool(r["partial"]) for r in sel),
                            "sent_served_text_sound": sum(r["served_sound"] for r in hit),
                            "flags": dict(collections.Counter(f for r in hit for f in r["gate"]))}
    lost = summary.get("ENGLISH_TEXT_LOST_RECOVERABLE_BY_OCR", {"pages": 0, "sent_to_ocr": 0})
    ctrl = summary.get("CONTROL_UNFLAGGED", {"pages": 0, "sent_to_ocr": 0})
    report = {
        "tool": "tools/text_quality/validate_page_gate.py", "tree_release": json.loads((tree / "RELEASE.json").read_text(
            encoding="utf-8")).get("release_id"), "screen_rows": len(rows), "control_seed": 20261218,
        "recall_lost_english": round(lost["sent_to_ocr"] / lost["pages"], 4) if lost["pages"] else None,
        "control_false_positive_rate": round(ctrl["sent_to_ocr"] / ctrl["pages"], 4) if ctrl["pages"] else None,
        "control_sent_served_text_unsound_rate": round((ctrl["sent_to_ocr"] - ctrl.get("sent_served_text_sound", 0))
                                                       / ctrl["pages"], 4) if ctrl["pages"] else None,
        "summary": summary, "missing_documents": len({d for d, _ in missing}),
        "lost_pages_not_sent": [[r["doc_id"], r["page"]] for r in res
                                if r["finding"] == "ENGLISH_TEXT_LOST_RECOVERABLE_BY_OCR" and not r["gate"]],
        "control_pages_sent": [[r["doc_id"], r["page"], r["gate"],
                                "RAW_LAYER_LOST_SERVED_TEXT_SOUND" if r["served_sound"] else "SERVED_TEXT_NOT_SOUND"]
                               for r in res if r["finding"] == "CONTROL_UNFLAGGED" and r["gate"]],
        "pages_sent": [[r["doc_id"], r["page"], r["finding"], r["gate"]] for r in res if r["gate"]],
    }
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("recall_lost_english", "control_false_positive_rate", "control_sent_served_text_unsound_rate", "missing_documents")}))
    for k, v in summary.items():
        print(f"{k:40s} {v['sent_to_ocr']:5d}/{v['pages']:<6d} partial={v['partial_listed']:<4d} served_sound={v['sent_served_text_sound']:<4d} expected={v['expected']} {v['flags']}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    n = int(a[a.index("--control") + 1]) if "--control" in a else 2000
    sys.exit(main(Path(a[0]), Path(a[1]), Path(a[2]), n))
