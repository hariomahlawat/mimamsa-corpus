"""V3 S7: port the research glossary (V3-FABLE, commit 9eb55bd5) into the application's versioned glossary table.

Reads the source file from git (never a working copy), keeps every key and term exactly as written, and adds per-entry
provenance. Writes app/b1/src/Mimamsa.Core/Search/Data/military_glossary.v1.json. Re-running gives the same bytes.
  python -I port_glossary.py            (run from anywhere inside the repository)
"""
import hashlib, json, os, subprocess

SRC_COMMIT = "9eb55bd5d0d8c6b27fec474bb0a355561a0c59b1"
SRC_PATH = "legal_knowledge/audit_work/V3-FABLE/M_manual/retrieval/legal_glossary.json"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.check_output(["git", "-C", HERE, "rev-parse", "--show-toplevel"], text=True).strip()
blob = subprocess.check_output(["git", "-C", REPO, "show", f"{SRC_COMMIT}:{SRC_PATH}"])
src = json.loads(blob.decode("utf-8"))
entries = []
for i, (key, terms) in enumerate(src["entries"].items(), 1):
    entries.append({
        "id": f"G{i:03d}",
        "key": key,
        "terms": terms,
        "provenance": {
            "source": f"{SRC_PATH}@{SRC_COMMIT[:8]}",
            "source_key": key,
            "author": "V3-FABLE research agent",
            "basis": "general knowledge of service usage; not derived from the manual; written before any run on question set 2",
            "added_in_version": "1",
            "added": "2026-12-07",
            "review_state": "not legally reviewed",
        },
    })
out = {
    "glossary_id": "mimamsa-military-search-glossary",
    "version": "1",
    "state": "research aid for search only: adds search terms to a query. It states no law and is not legally reviewed.",
    "source": {"path": SRC_PATH, "commit": SRC_COMMIT, "blob_sha256": hashlib.sha256(blob).hexdigest(), "source_note": src["note"]},
    "matching": "An entry fires when every word of its key occurs in the query (application tokenizer, stop words dropped, light stemming). Its terms are added to the provision-list query; nothing is removed.",
    "corrections": "Append-only: a change is a new version of this file with the old entry kept and marked superseded.",
    "entries": entries,
}
dst = os.path.join(REPO, "app", "b1", "src", "Mimamsa.Core", "Search", "Data", "military_glossary.v1.json")
os.makedirs(os.path.dirname(dst), exist_ok=True)
with open(dst, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
    f.write("\n")
print(len(entries), "entries ->", os.path.relpath(dst, REPO))
