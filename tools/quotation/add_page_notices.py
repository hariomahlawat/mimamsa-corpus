"""Add fixed page notices to a quotation register. Deterministic: same inputs, same bytes. A notice restricts nothing, authorises
nothing and changes no text; it is shown with every display of the pages it names.

usage: add_page_notices.py <register.json> <notices.json> <out.json>

Refused: a copy the register does not name by the same hash, a page named twice, a notice over 300 characters, a notice already there.
"""
import hashlib, json, sys
from pathlib import Path


def build(register, notices):
    if notices.get("format") != "mimamsa-page-notices/1": raise SystemExit("NOTICES_FORMAT")
    there = register.get("page_notices", [])   # a register may have none yet
    held = {(a["doc_id"], a["sha256"]) for a in register["document_authorisations"]} | {(n["doc_id"], n["sha256"]) for n in there}
    said = {(n["doc_id"], n["sha256"], p, n["notice"]) for n in there for p in n["pages"]}
    out = []
    for n in notices["page_notices"]:
        k = (n["doc_id"], n["sha256"])
        if k not in held: raise SystemExit(f"COPY_NOT_IN_REGISTER: {k[0]}")
        if not 0 < len(n["notice"]) <= 300: raise SystemExit(f"NOTICE_LENGTH: {k[0]}")
        pages = [p for a, b in n["page_ranges"] for p in range(a, b + 1)]
        if not pages or pages[0] < 1 or pages != sorted(set(pages)): raise SystemExit(f"PAGES: {k[0]}")
        if any((*k, p, n["notice"]) in said for p in pages): raise SystemExit(f"ALREADY_THERE: {k[0]}")
        out.append({"doc_id": k[0], "sha256": k[1], "pages": pages, "notice": n["notice"], "evidence": n["evidence"]})
    # first, so that it is read before the general notice on scanner text
    return {**register, "page_notices": out + there}


if __name__ == "__main__":
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    reg, notes, dst = map(Path, sys.argv[1:])
    data = (json.dumps(build(json.loads(reg.read_bytes()), json.loads(notes.read_bytes())), ensure_ascii=False, indent=1, sort_keys=False) + "\n").encode("utf-8")
    dst.write_bytes(data); print(hashlib.sha256(data).hexdigest())
