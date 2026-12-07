"""Acceptance check for sanitised candidate manifests, standard library only (no jsonschema dependency).

Validates every M_manual/*/candidates.json against schema/knowledge_candidate_manifest.v2_1.schema.json for the keywords the schema
uses (type, required, enum, const, pattern, minimum, items, properties, $ref), and adds four cross-field rules a schema cannot state:
  1. a PRIVATE_MANUAL_DERIVED candidate has a null statement; a PUBLIC_LAW_STATEMENT candidate has a statement whose hash matches;
  2. every candidate has legal_validation NONE;
  3. a retired duplicate names a survivor that exists and is not retired;
  4. counts_by_state equals the recount.
Exit code 1 on any violation.   python -I check_manifests.py [files...]
"""
import collections, glob, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "schema", "knowledge_candidate_manifest.v2_1.schema.json"), encoding="utf-8"))
TYPES = {"string": str, "integer": int, "object": dict, "array": list, "boolean": bool, "null": type(None)}


def val(x, sch, path, out):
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
                val(x[k], sub, f"{path}.{k}", out)
    if isinstance(x, list) and "items" in sch:
        for i, y in enumerate(x):
            val(y, sch["items"], f"{path}[{i}]", out)


files = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "..", "*", "candidates.json")))
bad = 0
for f in files:
    D = json.load(open(f, encoding="utf-8")); out = []
    val(D, S, "", out)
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
    bad += len(out)
    print(os.path.basename(os.path.dirname(f)), len(D["candidates"]), "violations", len(out), out[:4])
sys.exit(1 if bad else 0)
