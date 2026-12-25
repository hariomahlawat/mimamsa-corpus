"""Do the program and the library belong together?

Some repairs of the program are right only with corrected pages in the library, and those pages only with the repair.
library_fit.json names both. It lies in the web project, so every published program carries it and says itself which repairs it
has. Findings:

  DOCUMENT_NOT_HELD     the program has the repair and the library lacks a document it needs
  PAGE_NOT_CORRECTED    the program has the repair and a page has another text than the accepted ones
  PROGRAM_LACKS_REPAIR  the library serves a corrected page and the program does not have the repair

Used by the evaluation build (tools/release/check_library_fit.py), the signed library build (S4) and the offline bundle.
Standard library only: the tools load this file by its path.
"""
import json
from pathlib import Path

FORMAT, RULES = "mimamsa-library-fit/1", "app/b1/src/Mimamsa.Web/library_fit.json"


def load(data: bytes) -> list[dict]:
    d = json.loads(data)
    if d.get("format") != FORMAT or not d.get("repairs") or not all(r.get("id") and r.get("documents") and all(r["documents"].values()) for r in d["repairs"]):
        raise ValueError("LIBRARY_FIT: the list of repairs is unreadable or empty")
    return d["repairs"]


def in_source(repairs: list[dict], repo: Path) -> set[str]:
    """The repairs that the source in `repo` has."""
    return {r["id"] for r in repairs if (repo / r["code"]).is_file() and r["marker"] in (repo / r["code"]).read_text(encoding="utf-8")}


def check(repairs: list[dict], has: set[str], records) -> list[tuple[str, str, int | None]]:
    """`records`: the lines of the library's records/derived_text.jsonl."""
    need = {d for r in repairs for d in r["documents"]}
    held: dict = {}
    for d in records:
        if d["doc_id"] in need:
            held.setdefault(d["doc_id"], []).append({p["page"]: p.get("text_sha256") for p in d["pages"]})
    found = []
    for r in repairs:
        on = r["id"] in has
        for doc, pages in r["documents"].items():
            if on and doc not in held:
                found.append(("DOCUMENT_NOT_HELD", doc, None))
            for copy in held.get(doc, []):
                for p, accepted in pages.items():
                    if (copy.get(int(p)) in accepted) != on:
                        found.append(("PAGE_NOT_CORRECTED" if on else "PROGRAM_LACKS_REPAIR", doc, int(p)))
    return sorted(set(found), key=lambda f: (f[0], f[1], f[2] or 0))
