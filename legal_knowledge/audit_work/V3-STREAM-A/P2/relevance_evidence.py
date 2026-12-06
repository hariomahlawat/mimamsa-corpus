"""V3 Stream A P2-3: per-item relevance evidence for the route B HC/SC/other copies (owner decision 2026-12-06:
every item gets an item-level recorded review; keyword hits are evidence, never a decision).

For each non-AFT copy in ROUTE_B_REGISTER.jsonl: cover lines of page 1, the brief's keyword pass (counts), further
service signals (counts), and up to five context passages with page numbers, all taken from the G06-verified
derivative staged by build_route_b.py. Output goes to scratch (it carries judgment text); batches are cut for review.
Run: python -I relevance_evidence.py --repo <REPO> --stage <route B stage> --out <dir> [--batch 120]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

BRIEF = ["army act", "air force act", "navy act", "armed forces tribunal", "court martial", "court-martial",
         "summary of evidence", "disability pension", "entitlement rules", "invalided", "release medical board"]
BRIEF_RE = {k: re.compile(r"\b" + re.escape(k).replace(r"\ ", r"[\s-]+") + r"\b", re.I) for k in BRIEF}
BRIEF_RE["aft"] = re.compile(r"\bA\.?F\.?T\.?\b")
EXTRA = {"indian army": r"\bindian army\b", "chief of (the )?army staff": r"\bchief of (the )?army staff\b",
         "ministry of defence": r"\bministry of defen[cs]e\b", "ex-serviceman": r"\bex[\s-]?servicem[ae]n\b",
         "sepoy/havildar/naik": r"\b(sepoy|havildar|naik|lance naik|subedar)\b",
         "air force": r"\bair force\b", "navy": r"\bnavy\b|\bnaval\b",
         "bsf/crpf/itbp/cisf/ssb": r"\b(b\.?s\.?f|c\.?r\.?p\.?f|i\.?t\.?b\.?p|c\.?i\.?s\.?f|s\.?s\.?b)\b|border security force|central reserve police",
         "assam rifles": r"\bassam rifles\b", "territorial army": r"\bterritorial army\b",
         "pension regulations": r"\bpension regulations\b", "medical board": r"\bmedical board\b"}
EXTRA_RE = {k: re.compile(v, re.I) for k, v in EXTRA.items()}
MARK = re.compile(r"^\[\[page (\d+)\]\]\n", re.M)


def pages_of(text: str) -> dict[int, str]:
    ms = list(MARK.finditer(text))
    return {int(m.group(1)): text[m.end():(ms[i + 1].start() if i + 1 < len(ms) else len(text))] for i, m in enumerate(ms)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch", type=int, default=120)
    a = ap.parse_args()
    repo, stage, out = Path(a.repo), Path(a.stage), Path(a.out)
    reg = [json.loads(x) for x in open(repo / "legal_knowledge/audit_work/V3-STREAM-A/P2/ROUTE_B_REGISTER.jsonl", encoding="utf-8")]
    items = []
    for r in sorted(reg, key=lambda x: x["doc_id"]):
        if r["v7_doc_id"].startswith("AFT-GUW-"):
            continue
        p = stage / f"derivatives/{r['sha256'][:2]}/{r['sha256']}.txt"
        text = p.read_text(encoding="utf-8") if p.is_file() else ""
        pg = pages_of(text)
        cover = "\n".join([ln.strip() for ln in (pg.get(1) or "").splitlines() if ln.strip()][:30])[:1500]
        brief = {k: len(rx.findall(text)) for k, rx in BRIEF_RE.items()}
        extra = {k: len(rx.findall(text)) for k, rx in EXTRA_RE.items()}
        passages, seen = [], set()
        for k, rx in list(BRIEF_RE.items()) + list(EXTRA_RE.items()):
            for n in sorted(pg):
                m = rx.search(pg[n])
                if m and (n, m.start() // 400) not in seen:
                    seen.add((n, m.start() // 400))
                    s = max(0, m.start() - 250)
                    passages.append({"page": n, "signal": k, "text": re.sub(r"\s+", " ", pg[n][s:m.end() + 250])})
                    break
            if len(passages) >= 5:
                break
        items.append({"doc_id": r["doc_id"], "sha256": r["sha256"], "route_b_decision": r["decision"], "pages": r["pages"],
                      "cover": cover, "brief_keyword_counts": {k: v for k, v in brief.items() if v},
                      "other_signal_counts": {k: v for k, v in extra.items() if v}, "passages": passages,
                      "text_chars": len(text)})
    out.mkdir(parents=True, exist_ok=True)
    (out / "RELEVANCE_EVIDENCE.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    for b in range(0, len(items), a.batch):
        (out / f"batch_{b // a.batch + 1:02d}.jsonl").write_text(
            "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items[b:b + a.batch]), encoding="utf-8")
    nohit = sum(1 for i in items if not i["brief_keyword_counts"])
    print(json.dumps({"items": len(items), "batches": -(-len(items) // a.batch), "no_brief_keyword": nohit}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
