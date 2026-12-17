"""Build the R1.1 development quotation-policy register (owner policy 2026-12-17: "Quotation by default, restriction by
demonstrated exception") for one built generation. Deterministic: same inputs, same bytes.

usage: build_dev_policy.py <generation S4 tree> <fable passage candidates.jsonl> <out.json> [army rules candidates.jsonl]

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
"""
import json, sys
from pathlib import Path

tree, cand_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
docs = {}
for line in (tree / "data/documents.jsonl").open(encoding="utf8"):
    d = json.loads(line); docs[d["doc_id"]] = d
quoting = {}
for line in (tree / "data/derived_text.jsonl").open(encoding="utf8"):
    t = json.loads(line); quoting.setdefault(t["doc_id"], []).append(bool(t.get("quoting_permitted")))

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

pages = []
if ARMY_RULES in docs:
    pages.append({"doc_id": ARMY_RULES, "sha256": docs[ARMY_RULES]["source_copy"]["sha256"], "page": 41,
                  "reason": "WORDING_DIFFERS_FROM_GAZETTE",
                  "evidence": "r.23(3) caution: held copy (page image and text) omits 'not' before 'obliged to say anything'; "
                              "S.R.O. 484 of 27 Nov 1954 Gazette page image prints it. Error in the source copy, not extraction; "
                              "wording preserved. Later amendments not excluded."})
for line in cand_path.open(encoding="utf8"):
    c = json.loads(line); did = c["doc_id"]
    if did not in docs: continue
    num = "numbers" in c["defect"] and not c["defect"].startswith("numbers none")
    pages.append({"doc_id": did, "sha256": docs[did]["source_copy"]["sha256"], "page": int(c["page"]),
                  "reason": "NUMBERS_DIFFER_FROM_PAGE_IMAGE" if num else "TEXT_DIFFERS_FROM_PAGE_IMAGE",
                  "evidence": "Fable passage candidate: " + c["evidence"] + "; " + c["defect"][:160]})
if len(sys.argv) > 4 and ARMY_RULES in docs:
    held = docs[ARMY_RULES]["source_copy"]["sha256"]
    byp = {}
    for line in Path(sys.argv[4]).open(encoding="utf8"):
        c = json.loads(line)
        if c["doc_id"] != ARMY_RULES or c["severity"] != "changes_meaning_or_reference": continue
        if c["source_copy_sha256"] != held: continue   # pinned to the exact copy compared
        byp.setdefault(int(c["page"]), []).append(c["provision"])
    for pg, provs in sorted(byp.items()):
        pages.append({"doc_id": ARMY_RULES, "sha256": held, "page": pg, "reason": "WORDING_DIFFERS_FROM_GAZETTE",
                      "evidence": "Held copy differs in meaning or reference from S.R.O. 484 of 1954 (Gazette page image) at "
                                  + ", ".join(sorted(set(provs))) + ". Error in the source copy, not extraction; wording preserved."})
seen = set(); pages = [p for p in pages if not ((p["doc_id"], p["page"]) in seen or seen.add((p["doc_id"], p["page"])))]
pages.sort(key=lambda p: (p["doc_id"], p["page"]))
reg = {"format": "mimamsa-quotation-policy/1",
       "owner_decision": "2026-12-17 owner: quotation by default, restriction by demonstrated exception; discovery-only "
                         "exceptional with a recorded reason; Army Rules 1954 conditionally quotable; quotation does not "
                         "establish applicability. Development register; B8 (2026-12-10) interplay recorded for owner confirmation.",
       "generation_source": str(tree.parent.parent.name), "document_authorisations": auth, "page_restrictions": pages}
out.write_text(json.dumps(reg, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf8", newline="\n")
import collections, hashlib
print(out, hashlib.sha256(out.read_bytes()).hexdigest())
print("authorised", len(auth), dict(collections.Counter((docs[a['doc_id']]['doc_type'], a['basis'][16:30]) for a in auth)))
print("pages", len(pages), dict(collections.Counter(p["reason"] for p in pages)))
