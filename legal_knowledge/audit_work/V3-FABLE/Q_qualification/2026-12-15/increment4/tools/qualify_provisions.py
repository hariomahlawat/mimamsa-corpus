"""Provision-level qualification of the Army Rules 1954 India Code compilation. Read-only; proposal evidence only.
Reuses the V3-C1 rule records (text spans, rule text separated from notes) and tests each rule span independently:
 P1 text binding: the held text hashes to the value the record names; the span hash is recomputed here.
 P2 bounded: the rule's own number heads the span and the next record in order starts after it ends (no overlap).
 P3 located in the original: the span's normalised words are found, in order, in the original PDF's own text layer on
    the pages the record names (native text; no OCR).
 P4 internal sequence: top-level sub-rule labels (1),(2),... run without a gap.
 P5 independent corroboration: share of the span's 6-word shingles found in the 1954 Gazette print (an OCR facsimile,
    used only as a witness, never as quotable text) and the length ratio of the matched Gazette stretch.
Usage: python -I qualify_provisions.py <cache_root> <v3c1_dir> <out.jsonl>"""
import sys, json, re, hashlib, glob, os, collections
from pathlib import Path
import fitz
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
c = Cache(sys.argv[1]); V = sys.argv[2]
DOC = "rules-army-rules-1954"; GAZ = "notification-army-rules-1954-s-r-o-484-1954"
m = json.loads(c.read(f"data/meta/{DOC}.json")); raw = c.read(m["raw_path"]); assert hashlib.sha256(raw).hexdigest() == m["sha256"]
text = c.read(f"data/text/{DOC}.txt"); text_sha = hashlib.sha256(text).hexdigest(); T = text.decode("utf-8")
pt = [p.get_text("text") for p in fitz.open(stream=raw, filetype="pdf")]
gm = json.loads(c.read(f"data/meta/{GAZ}.json")); gpt = [p.get_text("text") for p in fitz.open(stream=c.read(gm["raw_path"]), filetype="pdf")]
W = lambda s: re.findall(r"[a-z0-9]+", s.lower())
gw = W(" ".join(gpt[:58])); K = 6
gidx = collections.defaultdict(list)
for i in range(len(gw) - K + 1): gidx[tuple(gw[i:i + K])].append(i)
recs = [json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(V, "records", DOC, "*.json"))]
recs.sort(key=lambda r: r["order"])
out = open(sys.argv[3], "w", encoding="utf-8", newline="\n"); tally = collections.Counter()
for n, r in enumerate(recs):
    sp = r["source_provenance"]; o = {"provision_id": r["section_id"], "number": r["number"], "heading": (r.get("heading") or "")[:60],
         "source_doc_id": DOC, "original_sha256": m["sha256"], "derived_text_sha256": text_sha, "record_source": r["record_source"],
         "status_as_printed": r["status"], "page_start": r.get("page_start"), "page_end": r.get("page_end"), "legal_validity": "NOT_ASSESSED",
         "currency": "NOT_VERIFIED (amendment chain to the present not resolved)"}
    if r["record_source"] != "compilation" or not r.get("text"):
        o["provision_state"] = "NO_TEXT_IN_THIS_COPY"; tally[o["provision_state"]] += 1; out.write(json.dumps(o, sort_keys=True) + "\n"); continue
    a, b = sp["text_char_start"], sp["text_char_end"]; span = T[a:b]
    o["text_char_start"], o["text_char_end"] = a, b; o["span_sha256"] = hashlib.sha256(span.encode("utf-8")).hexdigest()
    p1 = sp["text_sha256"] == text_sha and sp["source_sha256"] == m["sha256"]
    nxt = next((x for x in recs[n + 1:] if x["record_source"] == "compilation" and x.get("text")), None)
    head = T[sp["unit_char_start"]:a]
    p2 = bool(re.search(rf"(?<!\d){re.escape(re.sub('[A-Za-z]', '', r['number']))}", head)) and (nxt is None or nxt["source_provenance"]["unit_char_start"] >= b)
    sw = W(re.sub(r"\[\[page \d+\]\]", " ", span)); pw = W(" ".join(pt[r["page_start"] - 1:r["page_end"]]))
    j = 0
    for w in pw:
        if j < len(sw) and w == sw[j]: j += 1
    p3 = j == len(sw)
    subs = [int(x["label_as_printed"].strip("()")) for x in r.get("clauses", []) if x["kind"] == "subrule" and x["level"] == 1 and x["label_as_printed"].strip("()").isdigit()]
    p4 = subs == list(range(1, len(subs) + 1)) if subs else None
    sh = [tuple(sw[i:i + K]) for i in range(len(sw) - K + 1)]
    hit = [gidx[s] for s in sh if s in gidx]; share = len(hit) / len(sh) if sh else None
    ratio = None
    if hit and share and share >= 0.5:
        pos = sorted(x[0] for x in hit if len(x) == 1) or sorted(x[0] for x in hit)
        lo, hi = pos[len(pos) // 20], pos[-1 - len(pos) // 20]; ratio = round((hi - lo + K) / max(1, len(sw)), 2)
    amended = bool(r.get("amendment_history")) or bool(re.search(r"\bSRO\b|S\.R\.O", span))
    o["checks"] = {"P1_text_bound": p1, "P2_bounded_by_own_and_next_heading": p2, "P3_span_found_in_order_in_original_pages": p3,
                   "P4_subrule_labels_unbroken": p4, "P5_share_of_shingles_in_1954_print": None if share is None else round(share, 2),
                   "P5_matched_stretch_length_ratio": ratio}
    o["carries_amendment_marker"] = amended; o["explanatory_note_items_excluded"] = len(r.get("explanatory_notes", []))
    o["words"] = len(sw); o["pages_spanned"] = r["page_end"] - r["page_start"] + 1
    core = p1 and p2 and p3 and p4 is not False
    multi = o["pages_spanned"] > 1
    corro = share is not None and share >= 0.8 and ratio is not None and 0.85 <= ratio <= 1.2
    if not core: st = "NOT_ESTABLISHED"
    elif not multi: st = "SPAN_COMPLETE_SINGLE_PAGE"
    elif corro: st = "SPAN_COMPLETE_CORROBORATED_BY_1954_PRINT"
    elif p4: st = "SPAN_COMPLETE_SUBRULE_SEQUENCE_ONLY"
    else: st = "SPAN_BOUNDED_MULTIPAGE_UNCORROBORATED"
    o["provision_state"] = st; tally[st] += 1; out.write(json.dumps(o, sort_keys=True) + "\n")
out.close()
for k, v in tally.most_common(): print(v, k)
