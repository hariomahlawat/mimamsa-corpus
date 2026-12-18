"""Build an EXPERIMENT text-correction register (TC-1) from provisional page transcriptions, for an isolated development
measurement build only (section 14 of the owner's 18 Dec 2026 directive, relayed by the Fable session).

usage: experiment_register.py <generation S4 tree> <out register.json> <transcription root> <candidates.jsonl>...

Each candidate row names doc_id, source_copy_sha256, page and transcription_file (relative to <transcription root>) with
its transcription_sha256. An entry is written only when:
  - the generation holds that exact copy (source_copy_sha256 matches), so nothing is transferred to another copy;
  - the transcription file hashes to the candidate's transcription_sha256;
  - the doc may carry public text (TC-1 refuses Regulations and Manual sources) and the text holds no page marker;
  - the transcription differs from the page text this generation extracted (pinned by its sha256; "" for a missing page).
Every entry is state EXPERIMENT, verification NOT_INDEPENDENTLY_VERIFIED: never an approval. The register is accepted
only by a spec with signing_mode DEVELOPMENT and a release_id containing -exp- (text_corrections.experimental); any
other build that pins it is refused. Skipped rows are listed on stdout with the reason. Deterministic: same inputs,
same bytes. The register holds transcribed judgment text: keep it local; do not commit it.
"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "kbuild"))
from mimamsa_kbuild import text_corrections as tc  # noqa: E402

_MARK = re.compile(r"\[\[page (\d+)\]\]")


def main(argv):
    tree, out, root, cands = Path(argv[0]), Path(argv[1]), Path(argv[2]), [Path(p) for p in argv[3:]]
    docs, pages = {}, {}
    for line in (tree / "data/documents.jsonl").open(encoding="utf8"):
        d = json.loads(line)
        docs[d["doc_id"]] = d["source_copy"]["sha256"]
    for line in (tree / "data/derived_text.jsonl").open(encoding="utf8"):
        t = json.loads(line)
        pages[t["doc_id"]] = {p["page"]: p["text_sha256"] for p in t["pages"]}
    entries, skipped = [], collections.Counter()
    seen = set()
    for cf in cands:
        for line in cf.open(encoding="utf8"):
            c = json.loads(line)
            did, sha, page = c["doc_id"], c["source_copy_sha256"], int(c["page"])
            key = (did, page)
            if key in seen:
                skipped["DUPLICATE_PAGE"] += 1; continue
            if docs.get(did) != sha:
                skipped["COPY_NOT_IN_GENERATION"] += 1; continue
            if tc._NO_PUBLIC_TEXT.match(did):
                skipped["NO_PUBLIC_TEXT"] += 1; continue
            raw = (root / c["transcription_file"]).read_bytes()
            if hashlib.sha256(raw).hexdigest() != c["transcription_sha256"]:
                skipped["TRANSCRIPTION_HASH_DIFFERS"] += 1; continue
            text = raw.decode("utf-8").replace("\r\n", "\n").strip("\n")
            if not text.strip() or _MARK.search(text):
                skipped["EMPTY_OR_PAGE_MARKER"] += 1; continue
            orig = pages.get(did, {}).get(page, tc._sha(""))
            new = tc._sha(text)
            if new == orig:
                skipped["SAME_AS_EXTRACTED"] += 1; continue
            seen.add(key)
            entries.append({"correction_id": f"EXP18-{did}-p{page:04d}", "doc_id": did, "source_copy_sha256": sha, "page": page,
                            "original_page_text_sha256": orig, "corrected_text": text, "corrected_page_text_sha256": new,
                            "method": "CLAUDE_VISION_TRANSCRIPTION", "method_version": c.get("method") or "unspecified",
                            "verification": tc.UNVERIFIED,
                            "approval": {"state": tc.EXPERIMENT, "by": "Fable session (vision transcription, provisional)",
                                         "date": "2026-12-18", "basis": "Section 14: isolated development measurement only; not approved"},
                            "supersedes": None, "discrepancies": []})
    entries.sort(key=lambda e: (e["doc_id"], e["page"]))
    reg = {"record_kind": tc.RECORD_KIND, "format": tc.FORMAT,
           "owner_decision": "2026-12-18 owner directive section 14 (relayed by the Fable session): provisional vision "
                             "transcriptions measured in an isolated development build; EXPERIMENT entries are not approvals",
           "entries": entries}
    bad = tc.issues(reg)
    if bad:
        sys.exit(f"register invalid: {bad[:3]}")
    data = (json.dumps(reg, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    out.write_bytes(data)
    print(out, hashlib.sha256(data).hexdigest())
    print("entries", len(entries), "docs", len({e["doc_id"] for e in entries}), "skipped", dict(skipped))


if __name__ == "__main__":
    main(sys.argv[1:])
