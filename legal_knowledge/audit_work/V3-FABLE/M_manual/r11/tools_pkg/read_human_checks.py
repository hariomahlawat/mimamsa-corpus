"""Reads the result files saved by the check sheets. usage: read_human_checks.py <text_corrections.json> <results.json>...
Approves nothing. Refuses a result whose text or original is not the one in the register, an empty name, or a difference without a note."""
import collections, json, sys

E = {e["correction_id"]: e for e in json.load(open(sys.argv[1], encoding="utf-8"))["entries"]}
seen, bad, C = {}, [], collections.Counter()
for f in sys.argv[2:]:
    r = json.load(open(f, encoding="utf-8"))
    assert r["format"] == "mimamsa-human-page-check/1", f
    who = r["checked_by"].strip()
    if not who:
        bad.append((f, "no name"))
        continue
    for p in r["pages"]:
        i, e = p["correction_id"], E.get(p["correction_id"])
        if p["result"] == "NOT_CHECKED":
            C["not checked"] += 1
        elif not e or (e["source_copy_sha256"], e["corrected_page_text_sha256"], e["page"]) != (p["source_copy_sha256"], p["text_sha256"], p["page"]):
            bad.append((i, "not the registered text"))
        elif p["result"] == "DIFFERS" and not p["note"].strip():
            bad.append((i, "difference without a note"))
        else:
            if (i, who) in seen and seen[i, who]["result"] != p["result"]:
                bad.append((i, "two different results by one person; the later file counts"))
            seen[i, who] = p
            C[p["result"]] += 1
print(dict(C))
for b in bad:
    print("REFUSED OR TO CLEAR UP:", *b)
for (i, who), p in sorted(seen.items(), key=lambda x: (x[1]["doc_id"], x[1]["page"])):
    if p["result"] != "MATCHES_PAGE":
        print(p["doc_id"], "p.", p["page"], p["result"], "|", who, "|", p["note"])
