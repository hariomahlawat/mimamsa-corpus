"""PORT of V3-FABLE/M_manual/knowledge_lib/check_manifests.py at 9eb55bd5, logic unchanged (parity-tested), made importable.

Acceptance check for sanitised candidate manifests, standard library only. Validates a manifest against
knowledge_candidate_manifest.v2_1.schema.json for the keywords the schema uses (type, required, enum, const, pattern,
minimum, items, properties, $ref), plus four cross-field rules:
  1. a PRIVATE_MANUAL_DERIVED candidate has a null statement; a PUBLIC_LAW_STATEMENT candidate has a statement whose hash matches;
  2. every candidate has legal_validation NONE;
  3. a retired duplicate names a survivor that exists and is not retired;
  4. counts_by_state equals the recount.
Note: the research schema lists `modality_basis` "enum" as an object keyed by basis; membership is tested against its
keys, exactly as the research checker does (a strict JSON Schema validator would reject that schema; see REVIEW.md).
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "fixtures" / "fable_9eb55bd5" / "knowledge_candidate_manifest.v2_1.schema.json"
TYPES = {"string": str, "integer": int, "object": dict, "array": list, "boolean": bool, "null": type(None)}


def load_schema(path: Path = SCHEMA_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _val(S, x, sch, path, out):
    if "$ref" in sch:
        sch = S["$defs"][sch["$ref"].split("/")[-1]]
    t = sch.get("type")
    if t:
        ts = t if isinstance(t, list) else [t]
        if not any(isinstance(x, TYPES[k]) and not (k == "integer" and isinstance(x, bool)) for k in ts):
            out.append((path, f"type {t}")); return
    if "enum" in sch and x not in sch["enum"]:
        out.append((path, f"enum: {x!r}"))
    if "const" in sch and x != sch["const"]:
        out.append((path, f"const: {x!r}"))
    if "pattern" in sch and isinstance(x, str) and not re.search(sch["pattern"], x):
        out.append((path, f"pattern: {x!r}"))
    if "minimum" in sch and isinstance(x, int) and x < sch["minimum"]:
        out.append((path, "minimum"))
    if isinstance(x, dict):
        for r in sch.get("required", []):
            if r not in x:
                out.append((path, f"missing {r}"))
        for k, sub in (sch.get("properties") or {}).items():
            if k in x:
                _val(S, x[k], sub, f"{path}.{k}", out)
    if isinstance(x, list) and "items" in sch:
        for i, y in enumerate(x):
            _val(S, y, sch["items"], f"{path}[{i}]", out)


def check_manifest(D: dict, S: dict | None = None) -> list[tuple]:
    """All violations for one manifest, in the research checker's order."""
    S = S or load_schema()
    out: list[tuple] = []
    _val(S, D, S, "", out)
    C = {c["id"]: c for c in D["candidates"]}
    for c in D["candidates"]:
        p = c["id"]
        if c.get("disclosure") == "PRIVATE_MANUAL_DERIVED" and c.get("statement") is not None:
            out.append((p, "private statement present"))
        if c.get("disclosure") == "PUBLIC_LAW_STATEMENT" and (not c.get("statement") or hashlib.sha256(c["statement"].encode("utf-8")).hexdigest()[:16] != c.get("statement_sha256_16")):
            out.append((p, "statement hash"))
        if c.get("state") == "RETIRED_DUPLICATE" and (c.get("duplicate_of") not in C or (C[c["duplicate_of"]].get("state") or "").startswith("RETIRED")):
            out.append((p, "duplicate_of"))
    rec = collections.Counter(c.get("state") or "EXTRACTED_NOT_CONSOLIDATED" for c in D["candidates"])
    if dict(rec) != D.get("counts_by_state"):
        out.append(("counts_by_state", "recount differs"))
    return out


def report_line(name: str, D: dict, out: list[tuple]) -> str:
    """The line the research script prints for one file."""
    return f"{name} {len(D['candidates'])} violations {len(out)} {out[:4]}"


def main(argv=None) -> int:
    files = list(argv if argv is not None else sys.argv[1:])
    S, bad = load_schema(), 0
    for f in files:
        D = json.load(open(f, encoding="utf-8"))
        out = check_manifest(D, S)
        bad += len(out)
        print(report_line(os.path.basename(os.path.dirname(f)), D, out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
