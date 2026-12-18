"""Build the R1.1 development quotation-policy register (owner policy 2026-12-17: "Quotation by default, restriction by
demonstrated exception") for one built generation. Deterministic: same inputs, same bytes.

usage: build_dev_policy.py <generation S4 tree> <fable passage candidates.jsonl> <out.json> [army rules candidates.jsonl]
                          [--inspected <inspected copies .json>] [--passages] [--reconciliation <Astra reconciliation .jsonl>]

Every page restriction is pinned to the exact copy that was inspected, never to whatever copy the generation holds:
a candidate's own source_copy_sha256, else its entry in the --inspected map (config/quotation/inspected_copies_*.json),
else it is not emitted. When the generation holds a different (replacement) copy, the restriction is not transferred:
the defect was not demonstrated on that copy (quotation by default) and the page is listed as NEEDS_REINSPECTION.

Document authorisations (each an exact doc_id + sha256 of the built generation):
  - rules-army-rules-1954: OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION (owner: conditional quotation with
    attribution, commentary separation, amendment indicators and known defects identified);
  - every other copy whose ONLY refusal is that completeness is not established (completeness NOT_CHECKED, native text
    that the derivative permits quoting, integrity BYTE_VERIFIED, no access marking, eligible for all users):
    OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT.
  The app re-checks each at load time (QuotationPolicy.Apply) and lifts nothing else.
Page restrictions (demonstrated defects only):
  - Army Rules 1954 held copy p41, r.23(3): the held copy prints "You are obliged to say anything" where S.R.O. 484 of
    1954 (Gazette page image) prints "You are not obliged to say anything". An error in the source copy, not extraction:
    the wording is preserved, the page is not offered as a quotation;
  - Fable's passage candidates (pages compared with the page image by an independent AI reader, severity material);
  - Fable's Army Rules 1954 comparison with S.R.O. 484 of 1954 (optional 4th argument): every page of the exact held
    copy with a discrepancy of severity changes_meaning_or_reference. Errors in the source copy; the held wording is
    preserved and the page is shown as discovery with the restriction notice. Typing errors whose sense is unaffected
    and spelling variants are not restricted (quotation by default).
Passage restrictions (--passages; owner 2026-12-18: "Restrict only the demonstrably defective passage wherever
technically feasible"): a finding that records the exact held wording (the Army Rules comparison's original_context, the
p41 caution) is located on the pinned page body, split exactly as the app splits the derivative ([[page N]] markers), and
emitted as a mimamsa-quotation-policy/2 passage pinned to the page text's SHA-256 with code-point offsets. Only that
wording is withheld; the rest of the page stays quotable. A finding whose wording is not found exactly once on the page
stays a whole-page restriction (listed PASSAGE_NOT_LOCATED). Findings without recorded wording (Fable's page candidates)
stay whole-page.
Reconciliation (--reconciliation; Astra Batch 001 reconciled by Fable, records/ARMY_RULES_ASTRA_B001_RECONCILIATION_*.jsonl):
rows Astra added that are misleading_if_quoted are withheld by their astra_typed_reading; rows already in the comparison
only gain the Gazette page pointer (r.23(3)). Not misleading, or a different copy: nothing is restricted.
"""
import hashlib, json, re, sys
from pathlib import Path

args = sys.argv[1:]
PASSAGES = "--passages" in args
if PASSAGES: args.remove("--passages")
inspected = {}
if "--inspected" in args:
    i = args.index("--inspected"); inspected = json.loads(Path(args[i + 1]).read_text(encoding="utf8"))["copies"]
    del args[i:i + 2]
RECON = None
if "--reconciliation" in args:
    i = args.index("--reconciliation"); RECON = args[i + 1]; del args[i:i + 2]
tree, cand_path, out = Path(args[0]), Path(args[1]), Path(args[2])
ARMY_RULES_HELD = "48f52219121bf74d070bc832e4573f2f512b239e0a0441ba96b1daca2983a727"  # copy compared with S.R.O. 484 of 1954
docs = {}
for line in (tree / "data/documents.jsonl").open(encoding="utf8"):
    d = json.loads(line); docs[d["doc_id"]] = d
quoting, text_path = {}, {}
for line in (tree / "data/derived_text.jsonl").open(encoding="utf8"):
    t = json.loads(line); quoting.setdefault(t["doc_id"], []).append(bool(t.get("quoting_permitted")))
    text_path.setdefault(t["doc_id"], t.get("text_path"))   # the app serves the first derivative per document
MARK = re.compile(r"^\[\[page (\d+)\]\]\n", re.M)


def page_bodies(did, _cache={}):
    """Page bodies exactly as GenerationStore.PageSpans splits the derivative (one trailing newline dropped)."""
    if did not in _cache:
        rel = text_path.get(did); f = tree / rel if rel else None
        allt = f.read_text(encoding="utf-8-sig") if f and f.is_file() else ""
        marks, out = list(MARK.finditer(allt)), {}
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(allt)
            if end > m.end() and allt[end - 1] == "\n": end -= 1
            out[int(m.group(1))] = allt[m.end():end]
        _cache[did] = out
    return _cache[did]


def locate(body, wording):
    """(start, end) code-point span of wording found exactly once in body, else None. Tiers: exact; whitespace-tolerant;
    punctuation-tolerant (the comparison recorded context words with punctuation removed: 'change warrant order' for
    'change, warrant, order'). Each tier must hit exactly once; an ambiguous or absent wording is not located."""
    if not wording or not wording.strip(): return None
    words = wording.split()
    hits = []
    for pat in (re.escape(wording), r"\s+".join(map(re.escape, words)),
                r"(?<!\w)" + r"[\W_]+".join(re.escape(re.sub(r"^\W+|\W+$", "", w) or w) for w in words) + r"(?!\w)"):
        hits = [m.span() for m in re.finditer(pat, body)]
        if len(hits) == 1: break
    return hits[0] if len(hits) == 1 and 0 < hits[0][1] - hits[0][0] <= 2000 else None

ARMY_RULES = "rules-army-rules-1954"
auth = []
for did in sorted(docs):
    d = docs[did]; sc = d["source_copy"]; r = d.get("restriction") or {}
    if sc.get("completeness") != "NOT_CHECKED": continue
    if not quoting.get(did) or not all(quoting[did]): continue
    if (d["status_axes"].get("source_integrity") or {}).get("value") != "BYTE_VERIFIED": continue
    if r.get("access_marking") is not None or r.get("eligibility") != "ELIGIBLE_ALL_USERS": continue
    basis = "OWNER_2026-12-17_ARMY_RULES_CONDITIONAL_QUOTATION" if did == ARMY_RULES else "OWNER_2026-12-17_QUOTATION_BY_DEFAULT_NO_DEMONSTRATED_DEFECT"
    auth.append({"doc_id": did, "sha256": sc["sha256"], "basis": basis,
                 "evidence": "owner policy 2026-12-17; completeness not established is the only recorded refusal"})

pages, reinspect = [], []


def pinned(did, sha, page):
    """True when the generation holds the inspected copy; otherwise record the page for re-inspection."""
    if sha and docs[did]["source_copy"]["sha256"] == sha:
        return True
    reinspect.append({"doc_id": did, "page": page, "inspected_sha256": sha,
                      "generation_sha256": docs[did]["source_copy"]["sha256"],
                      "reason": "INSPECTED_COPY_NOT_IN_GENERATION" if sha else "INSPECTED_COPY_UNKNOWN"})
    return False


passages, unlocated = [], []


def restrict(entry, wording):
    """Withhold only the located wording when --passages; else (or when not located) restrict the page."""
    if PASSAGES:
        body = page_bodies(entry["doc_id"]).get(entry["page"])
        span = locate(body, wording) if body is not None else None
        if span:
            passages.append({"doc_id": entry["doc_id"], "sha256": entry["sha256"], "page": entry["page"],
                             "page_text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                             "start": span[0], "end": span[1], "reason": entry["reason"], "evidence": entry["evidence"]})
            return
        unlocated.append((entry["doc_id"], entry["page"]))
    pages.append(entry)


if ARMY_RULES in docs and pinned(ARMY_RULES, ARMY_RULES_HELD, 41):
    restrict({"doc_id": ARMY_RULES, "sha256": ARMY_RULES_HELD, "page": 41,
                  "reason": "WORDING_DIFFERS_FROM_GAZETTE",
                  "evidence": "r.23(3) caution: held copy (page image and text) omits 'not' before 'obliged to say anything'; "
                              "S.R.O. 484 of 27 Nov 1954 Gazette page image prints it. Error in the source copy, not extraction; "
                              "wording preserved. Later amendments not excluded."}, "You are obliged to say anything")
for line in cand_path.open(encoding="utf8"):
    c = json.loads(line); did = c["doc_id"]
    if did not in docs: continue
    num = "numbers" in c["defect"] and not c["defect"].startswith("numbers none")
    sha = c.get("source_copy_sha256") or (inspected.get(did) or {}).get("sha256")
    if not pinned(did, sha, int(c["page"])): continue
    pages.append({"doc_id": did, "sha256": sha, "page": int(c["page"]),
                  "reason": "NUMBERS_DIFFER_FROM_PAGE_IMAGE" if num else "TEXT_DIFFERS_FROM_PAGE_IMAGE",
                  "evidence": "Fable passage candidate: " + c["evidence"] + "; " + c["defect"][:160]})
if len(args) > 3 and ARMY_RULES in docs:
    held = ARMY_RULES_HELD
    byp = {}
    for line in Path(args[3]).open(encoding="utf8"):
        c = json.loads(line)
        if c["doc_id"] != ARMY_RULES or c["severity"] != "changes_meaning_or_reference": continue
        if c["source_copy_sha256"] != held: continue   # pinned to the exact copy compared
        byp.setdefault(int(c["page"]), []).append(c)
    for pg, cs in sorted(byp.items()):
        if not pinned(ARMY_RULES, held, pg): continue
        if PASSAGES:
            body = page_bodies(ARMY_RULES).get(pg)
            spans = [locate(body, c.get("original_context")) if body is not None else None for c in cs]
            if all(spans):   # every finding on the page located: withhold each passage, keep the rest of the page
                for c, sp in zip(cs, spans):
                    restrict({"doc_id": ARMY_RULES, "sha256": held, "page": pg, "reason": "WORDING_DIFFERS_FROM_GAZETTE",
                              "evidence": f"Held copy differs in meaning or reference from S.R.O. 484 of 1954 (Gazette page image) "
                                          f"at {c['provision']}. Error in the source copy, not extraction; wording preserved."},
                             c["original_context"])
                continue
            unlocated.append((ARMY_RULES, pg))
        provs = [c["provision"] for c in cs]
        pages.append({"doc_id": ARMY_RULES, "sha256": held, "page": pg, "reason": "WORDING_DIFFERS_FROM_GAZETTE",
                      "evidence": "Held copy differs in meaning or reference from S.R.O. 484 of 1954 (Gazette page image) at "
                                  + ", ".join(sorted(set(provs))) + ". Error in the source copy, not extraction; wording preserved."})
recon_log = []
if RECON and ARMY_RULES in docs:
    # Fable's reconciliation of Astra Batch 001 with the comparison (records/ARMY_RULES_ASTRA_B001_RECONCILIATION_*.jsonl).
    # Rows already in the comparison (category CORROBORATED / NOT_SAMPLED_BY_ASTRA) are restricted above from their
    # original_context; only the P0 caution gains the Gazette page pointer. Rows Astra added (NEW_BY_ASTRA,
    # CORROBORATED_PLUS_NEW_BY_ASTRA, GAZETTE_MISPRINT_..., any other) that are misleading_if_quoted are restricted here
    # from astra_typed_reading (" / " separates several readings; a reading equal to the comparison's span is skipped).
    # A reading of two or more words found more than once is withheld at every occurrence on the page (the finding names
    # that held wording); a one-word reading found more than once, or a reading not found, restricts the whole page.
    held = ARMY_RULES_HELD
    for line in Path(RECON).open(encoding="utf8"):
        c = json.loads(line)
        if c.get("doc_id") != ARMY_RULES or c.get("misleading_if_quoted") is not True: continue
        if c.get("typed_source_copy_sha256") != held: continue
        pg = int(c["typed_pdf_page"]); prov = c.get("provision") or c.get("fable_provision") or "?"
        ev = (f"Astra Batch 001 (independent AI reader, page images; reconciled by Fable, not human legal review) at {prov}: "
              f"{c.get('note') or ''} Gazette {c.get('gazette_doc_id')} PDF page {c.get('gazette_pdf_page')}. "
              f"Error or unincorporated change in the source copy, not extraction; held wording preserved.")[:1000]
        if c.get("category") in ("CORROBORATED", "NOT_SAMPLED_BY_ASTRA"):
            if pg == 41 and prov.startswith("r.23"):   # P0: point the notice at the Gazette page image
                for q in passages + pages:
                    if q["doc_id"] == ARMY_RULES and q["page"] == 41 and "PDF page" not in q["evidence"]:
                        q["evidence"] += f" Gazette {c.get('gazette_doc_id')} PDF page {c.get('gazette_pdf_page')}."
            continue
        if not pinned(ARMY_RULES, held, pg): continue
        entry = {"doc_id": ARMY_RULES, "sha256": held, "page": pg, "reason": "WORDING_DIFFERS_FROM_GAZETTE", "evidence": ev}
        readings = [r.strip() for r in (c.get("astra_typed_reading") or "").split(" / ") if r.strip()]
        readings = [r for r in readings if r != (c.get("fable_original_span") or "").strip()]
        body = page_bodies(ARMY_RULES).get(pg) if PASSAGES else None
        for r in readings or [None]:
            spans = [m.span() for m in re.finditer(r"\s+".join(map(re.escape, r.split())), body)] if (r and body) else []
            if PASSAGES and (len(spans) == 1 or (len(spans) > 1 and len(r.split()) >= 2)):
                for s, e in spans:
                    passages.append({**entry, "page_text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                                     "start": s, "end": e})
                recon_log.append((pg, prov, r, len(spans)))
            else:
                if PASSAGES: unlocated.append((ARMY_RULES, pg))
                pages.append(entry); recon_log.append((pg, prov, r, "WHOLE_PAGE"))
seen = set(); pages = [p for p in pages if not ((p["doc_id"], p["page"]) in seen or seen.add((p["doc_id"], p["page"])))]
pages.sort(key=lambda p: (p["doc_id"], p["page"]))
whole = {(p["doc_id"], p["page"]) for p in pages}
passages = [q for q in passages if (q["doc_id"], q["page"]) not in whole]   # a page restricted whole needs no passage
passages.sort(key=lambda q: (q["doc_id"], q["page"], q["start"]))
merged = []
for q in passages:   # overlapping findings on one page become one withheld span
    if merged and (merged[-1]["doc_id"], merged[-1]["page"]) == (q["doc_id"], q["page"]) and q["start"] < merged[-1]["end"]:
        m = merged[-1]; m["end"] = max(m["end"], q["end"])
        if q["evidence"] not in m["evidence"]: m["evidence"] += " | " + q["evidence"]
    else: merged.append(dict(q))
passages = merged
reg = {"format": "mimamsa-quotation-policy/2" if PASSAGES else "mimamsa-quotation-policy/1",
       "owner_decision": "2026-12-17 owner: quotation by default, restriction by demonstrated exception; discovery-only "
                         "exceptional with a recorded reason; Army Rules 1954 conditionally quotable; quotation does not "
                         "establish applicability. Development register; B8 (2026-12-10) interplay recorded for owner confirmation.",
       "generation_source": str(tree.parent.parent.name), "document_authorisations": auth, "page_restrictions": pages}
if PASSAGES: reg["passage_restrictions"] = passages
out.write_text(json.dumps(reg, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf8", newline="\n")
import collections
print(out, hashlib.sha256(out.read_bytes()).hexdigest())
print("authorised", len(auth), dict(collections.Counter((docs[a['doc_id']]['doc_type'], a['basis'][16:30]) for a in auth)))
print("pages", len(pages), dict(collections.Counter(p["reason"] for p in pages)))
if PASSAGES:
    print("passages", len(passages), "on", len({(q['doc_id'], q['page']) for q in passages}), "pages")
    if unlocated: print("PASSAGE_NOT_LOCATED (kept whole-page):", sorted(set(unlocated)))
for r in recon_log: print("reconciliation", r)
if reinspect:
    print("NEEDS_REINSPECTION (not transferred to the generation's copy):", len(reinspect))
    for r in reinspect: print("  ", json.dumps(r))
