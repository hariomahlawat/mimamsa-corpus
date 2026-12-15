"""Progressive corpus qualification: four separate axes per held copy. Read-only; no network; single process.

Usage: python -I qualify.py <cache_root> <out_dir> [--served D3_SERVED_DERIVATIVES.jsonl] [--only PREFIX]

Axes (never merged into one score):
  file_integrity       bytes equal the pinned tree identity, the PDF opens, page count agrees with the metadata record
  source_completeness  the work's own printed structure, read from the ORIGINAL (not the derived text), accounts for
                       every physical page. ESTABLISHED only under a named rule; anything else stays NOT_ESTABLISHED.
  text_fidelity        the held derived text agrees, page for page, with a fresh read of the original's text layer
  legal_validity       NOT_ASSESSED, always. Nothing here bears on currency, authority or correctness of the law.
No text of any document is written to the output: identities, counts and rule outcomes only.
"""
import sys, re, json, hashlib, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache

TOOL = "fable-qualify/4"
PXN = re.compile(r"Page\s+(\d{1,4})\s+of\s+(\d{1,4})", re.I)
NUMLINE = re.compile(r"(?m)^[ \t]*(\d{1,4})[ \t]*$")
SECR = re.compile(r"(?m)^[ \t]*(?:\d{1,3}\*{0,3}\[)?(\d{1,3})[A-Z]{0,3}(?:[ \t]*[\u2014\u2013-][ \t]*(\d{1,3})[A-Z]{0,3})?\.[ \t]*\S")
DISPOSAL = re.compile(r"(appeals?|petitions?|writ petitions?|applications?|matters?|cases?|reference)[^.\n]{0,60}"
                      r"(dismissed|allowed|disposed of|answered|partly allowed|remanded)", re.I)
norm = lambda s: re.sub(r"\s+", "", s)
toks = lambda s: re.findall(r"\w+", s.lower())

def page_texts(pdf):
    return [p.get_text("text") for p in pdf]

def rule_sc1(pt):
    """SC-1: every physical page i prints 'Page i of N' and N equals the physical page count."""
    n = len(pt); seen = []
    for i, t in enumerate(pt, 1):
        h = [(int(a), int(b)) for a, b in PXN.findall(t)]
        seen.append(h)
        if (i, n) not in h: 
            near = sum(1 for x in seen if x) 
            return False, {"first_failing_page": i, "pages": n, "labels_on_failing_page": h[:3]}
    return True, {"pages": n, "declared_total": n}

def sc1_shape(pt):
    """For the review queue: how close a copy is to SC-1 (labels present but offset, or a page without a label)."""
    n = len(pt); lab = [[(int(a), int(b)) for a, b in PXN.findall(t)] for t in pt]
    have = sum(1 for x in lab if x)
    if not have: return None
    totals = collections.Counter(b for x in lab for _, b in x)
    return {"pages": n, "pages_with_label": have, "declared_totals": dict(totals.most_common(3)),
            "first_labels": [x[0] if x else None for x in lab[:3]], "last_label": lab[-1][0] if lab[-1] else None}

def rule_sc2(pt):
    """SC-2 (statute, official consolidated print): the first standalone number on each page is that page's own
    number, 1..N without a gap; the arrangement of sections is itself unbroken from 1 to its last number K; and
    every number 1..K occurs again as a heading in the body, which starts at the enacting formula. Both ends of
    the work are anchored: page 1 and the last section the arrangement names."""
    n = len(pt)
    for i, t in enumerate(pt, 1):
        m = NUMLINE.search(t[:200])
        if not m or int(m.group(1)) != i:
            return False, {"reason": "printed page number sequence not 1..N", "first_failing_page": i, "pages": n}
    arr = [i for i, t in enumerate(pt, 1) if re.search(r"ARRANGEMENT OF (SECTIONS|CLAUSES)", t)]
    if not arr: return False, {"reason": "no arrangement of sections", "pages": n}
    body = [i for i, t in enumerate(pt, 1) if i > arr[0] and re.search(r"(?i)\benacted\s+by\s+Parliament|it\s+is\s+(hereby\s+)?enacted\s+as\s+follows", t)]
    if not body: return False, {"reason": "enacting formula not found after the arrangement", "pages": n}
    b0 = body[0]
    def nums(pages):
        out = set()
        for i in pages:
            for m in SECR.finditer(pt[i - 1]):
                lo = int(m.group(1)); hi = int(m.group(2) or lo)
                if 0 < hi - lo < 40: out.update(range(lo, hi + 1))
                else: out.add(lo)
        return out
    in_arr = nums(range(arr[0], b0)); in_body = nums(range(b0, n + 1))
    if not in_arr: return False, {"reason": "arrangement not parsed", "pages": n}
    k = max(in_arr)
    miss_arr = [s for s in range(1, k + 1) if s not in in_arr]
    miss_body = [s for s in range(1, k + 1) if s not in in_body]
    if miss_arr or miss_body:
        return False, {"reason": "section numbers not all found in both arrangement and body", "last_section_in_arrangement": k,
                       "missing_in_arrangement": miss_arr[:20], "missing_in_body": miss_body[:20], "pages": n}
    tail = re.sub(r"\s+", " ", pt[-1]).strip()
    tail = re.sub(r"\s*IndiaCode$", "", tail)[-140:]
    if not (re.search(r"NEW DELHI\s*[;:,]", tail) and re.search(r"The \d{1,2}(st|nd|rd|th) [A-Z][a-z]+, (18|19|20)\d\d", tail)):
        return False, {"reason": "sections complete, but the end of the print is not anchored (no dated signature block closing the last page)",
                       "last_section_in_arrangement": k, "pages": n, "sections_verified": True}
    return True, {"pages": n, "printed_pages": f"1..{n}", "arrangement_pages": f"{arr[0]}..{b0 - 1}",
                  "last_section_in_arrangement": k, "body_first_page": b0,
                  "end_anchor": "dated signature block of the statement of objects and reasons closes the last page"}

def rule_sc3(pt):
    """SC-3 (law-report print): page 1 prints the report citation, its first page number and the bench line
    that opens a report (and page 2 does not: added after the probe accepted one copy with page 1 removed); each later page
    prints a number rising by exactly one per physical page; the last page ends with a disposal line and the page before it does
    not (added after the probe accepted three copies with the last page removed). Both ends
    are anchored against the report's own pagination. Needs at least three pages."""
    n = len(pt)
    if n < 3: return False, {"reason": "fewer than three pages; sequence too short to test", "pages": n}
    cited = set(int(x) for x in re.findall(r"S\.\s?C\.\s?R\.?\s+(\d{1,4})\b", pt[0]))
    cands = [set(int(x) for x in re.findall(r"(?<![\d/.\-])(\d{1,4})(?![\d/\-])", t[:260] + " " + t[-160:])) for t in pt]
    starts = [s for s in cited if all((s + i) in cands[i] for i in range(n))]
    if not starts: return False, {"reason": "no report citation on page 1 followed by a consecutive printed page sequence", "pages": n}
    bench = re.compile(r"J?J\.\s*\]")
    if not bench.search(pt[0]) or bench.search(pt[1]):
        return False, {"reason": "start not anchored: the bench line that opens a report is not on page 1 alone", "pages": n,
                       "report_first_page": starts[0]}
    if not DISPOSAL.search(re.sub(r"\s+", " ", pt[-1]).strip()[-160:]):
        return False, {"reason": "no disposal line at the end of the last page", "pages": n, "report_first_page": starts[0]}
    if DISPOSAL.search(re.sub(r"\s+", " ", pt[-2]).strip()[-160:]):
        return False, {"reason": "end not anchored: the page before the last also ends with a disposal line", "pages": n,
                       "report_first_page": starts[0]}
    return True, {"pages": n, "report_first_page": starts[0], "report_last_page": starts[0] + n - 1}

def fidelity(derived_pages, pt, method):
    if method == "ocr": return "OCR_DERIVED", {}
    if derived_pages is None: return "NO_DERIVED_TEXT", {}
    if len(derived_pages) != len(pt): return "PAGE_COUNT_DIFFERS", {"derived_pages": len(derived_pages), "original_pages": len(pt)}
    exact = 0; worst = 1.0; worst_page = None; big = 0
    for i, (a, b) in enumerate(zip(derived_pages, pt), 1):
        if norm(a) == norm(b): exact += 1; continue
        ca, cb = collections.Counter(toks(a)), collections.Counter(toks(b))
        tot = max(sum(ca.values()), sum(cb.values()), 1)
        r = sum((ca & cb).values()) / tot
        big = max(big, sum(((ca - cb) + (cb - ca)).values()))
        if r < worst: worst, worst_page = r, i
    d = {"pages": len(pt), "pages_identical_ignoring_whitespace": exact, "lowest_token_agreement": round(worst, 4),
         "lowest_page": worst_page}
    d["largest_token_difference_on_a_page"] = big
    if exact == len(pt): return "REDERIVED_IDENTICAL", d
    return ("REDERIVED_NEAR" if (worst >= 0.98 or big <= 3) else "DIVERGENT"), d

def main():
    cache = Cache(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    served = {}
    if "--served" in sys.argv:
        for l in Path(sys.argv[sys.argv.index("--served") + 1]).read_text(encoding="utf-8").splitlines():
            r = json.loads(l); served[r["doc_id"]] = r
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else ""
    ids = sorted(p[10:-5] for p in cache.index if p.startswith("data/meta/") and p[10:-5].startswith(only))
    recs = []
    for n_done, d in enumerate(ids):
        m = json.loads(cache.read(f"data/meta/{d}.json"))
        rec = {"doc_id": d, "original_sha256": m.get("sha256"), "corpus_revision": cache.rev, "tool": TOOL,
               "source": m.get("source"), "doc_type": m.get("doc_type"), "text_method": m.get("text_method"),
               "file_integrity": {"state": "NOT_CHECKED"}, "source_completeness": {"state": "NOT_ESTABLISHED", "rule": None},
               "text_fidelity": {"state": "NOT_CHECKED"}, "legal_validity": {"state": "NOT_ASSESSED"}}
        recs.append(rec)
        rp = m.get("raw_path")
        if not rp or not cache.has(rp) or not rp.lower().endswith(".pdf"):
            rec["file_integrity"] = {"state": "ORIGINAL_NOT_AVAILABLE_TO_THIS_RUN", "raw_path_kind": (rp or "").rsplit(".", 1)[-1][:6]}
            continue
        try: b = cache.read(rp)
        except Exception as e:
            rec["file_integrity"] = {"state": "MISMATCH", "detail": "object does not match pinned identity"}; continue
        if cache.sha(rp) != m.get("sha256"):
            rec["file_integrity"] = {"state": "MISMATCH", "detail": "metadata sha256 differs from pinned tree"}; continue
        try:
            pdf = fitz.open(stream=b, filetype="pdf"); pt = page_texts(pdf)
        except Exception as e:
            rec["file_integrity"] = {"state": "UNOPENABLE", "detail": type(e).__name__}; continue
        fi = {"bytes": len(b), "pages": len(pt), "metadata_page_count": m.get("page_count"),
              "eof_marker_in_tail": b"%%EOF" in b[-1024:], "encrypted": bool(pdf.is_encrypted),
              "repaired_on_open": bool(pdf.is_repaired)}
        ok = fi["eof_marker_in_tail"] and not fi["repaired_on_open"] and fi["pages"] == m.get("page_count") and fi["pages"] > 0
        fi["state"] = "VERIFIED" if ok else "ANOMALY"
        rec["file_integrity"] = fi
        tp = f"data/text/{d}.txt"; dp = None
        if cache.has(tp):
            t = cache.read(tp).decode("utf-8", "replace"); parts = re.split(r"\[\[page (\d+)\]\]\n?", t)
            dp = parts[2::2]; rec["derived_text_sha256"] = cache.sha(tp)
        st, det = fidelity(dp, pt, m.get("text_method")); rec["text_fidelity"] = {"state": st, **det}
        if d in served:
            rec["served_text_sha256"] = served[d].get("served_text_sha256")
            rec["served_text_is_this_derivative"] = served[d].get("served_text_sha256") == rec.get("derived_text_sha256")
        if not ok: 
            rec["source_completeness"]["reason"] = "file integrity not verified"; continue
        tried = {}
        for rid, fn, applies in (("SC-1", rule_sc1, True),
                                 ("SC-2", rule_sc2, m.get("doc_type") == "act"),
                                 ("SC-3", rule_sc3, d.startswith("sc-") or m.get("source") == "sci")):
            if not applies: continue
            good, ev = fn(pt)
            if good:
                rec["source_completeness"] = {"state": "ESTABLISHED", "rule": rid, "evidence": ev}; break
            tried[rid] = ev
        else:
            rec["source_completeness"]["rules_not_met"] = tried
            sh = sc1_shape(pt)
            if sh: rec["source_completeness"]["review_hint"] = {"kind": "PARTIAL_PAGE_X_OF_N", **sh}
        pdf.close()
        if n_done % 500 == 0: print(n_done, len(ids), flush=True)
    with open(out / "QUALIFICATION_RECORDS.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in recs: f.write(json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n")
    c = collections.Counter((r["source_completeness"]["state"], r["source_completeness"].get("rule"),
                             r["file_integrity"]["state"], r["text_fidelity"]["state"]) for r in recs)
    for k, v in sorted(c.items(), key=lambda kv: -kv[1]): print(v, k)

if __name__ == "__main__": main()
