"""Leak-check indexes, fourth rebuild (PREPARED, NOT RUN): independently verified Gazette page texts that the Manual
also reproduces (PD-MIML-02).

Owner decision, 18 Dec 2026 evening: "Independently verified Gazette wording may be included in the public inventory,
even where identical wording appears in MIML. Public statutory material does not become restricted merely because a
textbook reproduces it. Establish independent Gazette provenance and retain page-level evidence. Preserve all existing
protections against disclosure of genuinely restricted Manual content."

Rule (a page row is added only when every condition holds; anything else is refused or listed as not added):
  - the page is one of the PD-MIML-02 pages (--pages; the 53 Gazette pages held on uncorrected text in exp18);
  - the copy is a Gazette notification (doc_type notification) whose recorded source_url is a Gazette of India copy
    (egazette.gov.in, or the archive.org in.gazette.* collection), and the source copy sha256 equals the register entry's;
  - the TC-1 register holds exactly one live APPROVED entry for (doc_id, page, copy) whose verification is independent
    (INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE or HUMAN_VERIFIED_AGAINST_PAGE_IMAGE) and whose discrepancies cite the
    named verification batch (--batch). Model output is never read directly: only the attributable approved register
    (astra_findings.py map -> approve) counts;
  - the row text is that entry's corrected_text, which must hash to corrected_page_text_sha256.
The base list (r6) is kept unchanged and only rows are added (class GAZETTE_VERIFIED_PAGE_TEXT, outside the corpus-text
scope of the reconcile). The gate, the eligibility rule, the allow-list, the 40-word limit and the restricted register are
unchanged. Prints ids, counts and hashes only (never page text).

    python -I -X utf8 leak_index_r7.py candidate --register R --documents D --pages P --batch B --base-tsv T --out DIR --tsv-out T2
    python -I -X utf8 leak_index_r7.py preserve --store S
"""
import argparse, csv, hashlib, io, json, re, shutil, sys
from pathlib import Path

BASE_SHA = "c533bfbd054c867468fb354afbab900bc8ca9a29b7bf90db92042d7bbfe2414a"   # the r6 list behind the current pins
ROOT = "PUBLIC_GAZETTE_PAGES_R7"
TAG = "2026-12-18-r6"
CLASS = "GAZETTE_VERIFIED_PAGE_TEXT"
INDEPENDENT = {"INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE", "HUMAN_VERIFIED_AGAINST_PAGE_IMAGE"}
GAZETTE_URL = re.compile(r"^https://(?:(?:www\.)?egazette\.gov\.in/|archive\.org/(?:download|details)/in\.gazette\.)")
h = lambda b: hashlib.sha256(b).hexdigest()


def put(p: Path, b: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_bytes() != b:
        raise SystemExit(f"refusing to overwrite a different file: {p.name}")
    p.write_bytes(b)


def live_approved(entries):
    """(doc_id, page, copy) -> [live APPROVED entries] (an APPROVED replacement retires its predecessor, as the loader)."""
    retired = {e["supersedes"] for e in entries if e.get("supersedes") and e["approval"]["state"] == "APPROVED"}
    out = {}
    for e in entries:
        if e["approval"]["state"] == "APPROVED" and e["correction_id"] not in retired:
            out.setdefault((e["doc_id"], e["page"], e["source_copy_sha256"]), []).append(e)
    return out


def decide(entries, docs, pages, batch):
    """(rows to add, not added {reason: [[doc, page]]}); pure, for tests."""
    live = live_approved(entries)
    add, skip = [], {}
    for doc, page in sorted(pages):
        d = docs.get(doc)
        url = ((d or {}).get("provenance") or {}).get("source_url") or ""
        copy = ((d or {}).get("source_copy") or {}).get("sha256")
        why = None
        if d is None:
            why = "DOCUMENT_NOT_IN_GENERATION"
        elif d.get("doc_type") != "notification" or not GAZETTE_URL.match(url):
            why = "NOT_A_GAZETTE_COPY"
        else:
            es = live.get((doc, page, copy), [])
            if len(es) != 1:
                why = "NO_SINGLE_LIVE_APPROVED_ENTRY" if not es else "SEVERAL_LIVE_APPROVED_ENTRIES"
            else:
                e = es[0]
                tb = e["corrected_text"].encode("utf-8")
                if e["verification"] not in INDEPENDENT:
                    why = "NOT_INDEPENDENTLY_VERIFIED"
                elif not any(str(x).startswith(f"{batch} ") for x in e.get("discrepancies") or []):
                    why = "NOT_FROM_THE_NAMED_BATCH"
                elif h(tb) != e["corrected_page_text_sha256"]:
                    why = "TEXT_HASH_MISMATCH"
                else:
                    add.append({"doc": doc, "page": page, "bytes": tb, "row": {
                        "class": CLASS, "path": f"<{ROOT}>/{doc}/p{page:04d}.txt", "sha256": h(tb), "bytes": str(len(tb)),
                        "provenance": json.dumps({"source_url": url, "source_copy_sha256": copy, "pdf_page": page,
                                                  "correction_id": e["correction_id"], "verification": e["verification"],
                                                  "verification_batch": batch, "approval": e["approval"]}, sort_keys=True)}})
        if why:
            skip.setdefault(why, []).append([doc, page])
    return add, skip


def candidate(a):
    raw = Path(a.base_tsv).read_bytes()
    if h(raw) != BASE_SHA:
        raise SystemExit("base list is not the one behind the current pins")
    base = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    pages = {(d, int(p)) for d, p in json.loads(Path(a.pages).read_text(encoding="utf-8"))}
    reg_raw = Path(a.register).read_bytes()
    entries = json.loads(reg_raw.decode("utf-8"))["entries"]
    docs_raw = Path(a.documents).read_bytes()
    docs = {d["doc_id"]: d for d in (json.loads(x) for x in docs_raw.decode("utf-8").splitlines() if x.strip())}
    add, skip = decide(entries, docs, pages, a.batch)
    have = {r["path"] for r in base}
    for x in add:
        if x["row"]["path"] in have:
            raise SystemExit(f"base list already holds {x['row']['path']}")
        put(Path(a.out) / x["doc"] / f"p{x['page']:04d}.txt", x["bytes"])
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=["class", "path", "sha256", "bytes", "provenance"], delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(base + [x["row"] for x in add])
    put(Path(a.tsv_out), s.getvalue().encode("utf-8"))
    print(json.dumps({"base_rows": len(base), "pages_considered": len(pages), "added": [[x["row"]["path"], x["row"]["sha256"]] for x in add],
                      "not_added": skip, "register_sha256": h(reg_raw), "documents_sha256": h(docs_raw), "batch": a.batch,
                      "total_rows": len(base) + len(add), "tsv_sha256": h(s.getvalue().encode("utf-8"))}, indent=1))


def preserve(a):
    out = []
    names = [f"{b}.json" for b in ("disclosure_index", "fingerprints", "disclosure_index.manifest", "fingerprints.manifest")]
    pairs = [(Path(a.store) / n, Path(a.store) / n.replace(".json", f".{TAG}.json")) for n in names]
    if any(d.exists() for _, d in pairs):
        raise SystemExit("refusing: a preserved copy exists")
    for s, d in pairs:
        shutil.copy2(s, d)
        if h(s.read_bytes()) != h(d.read_bytes()):
            raise SystemExit("copy differs")
        out.append({"from": s.name, "preserved_as": d.name, "sha256": h(d.read_bytes())})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidate")
    for x in ("--register", "--documents", "--pages", "--batch", "--base-tsv", "--out", "--tsv-out"): c.add_argument(x, required=True)
    sub.add_parser("preserve").add_argument("--store", required=True)
    a = ap.parse_args(); {"candidate": candidate, "preserve": preserve}[a.cmd](a)
