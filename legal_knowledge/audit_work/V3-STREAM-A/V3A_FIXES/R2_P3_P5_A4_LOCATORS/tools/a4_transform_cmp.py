"""Apply build_sample.py's exact a4 transform (lines 397-399) to the committed and regenerated version records; compare."""
import collections, hashlib, json, sys
from pathlib import Path
REPO = Path(sys.argv[1]); OLD = Path(sys.argv[2]); NEW = Path(sys.argv[3]); REL = Path(sys.argv[4])
sys.path.insert(0, str(REPO / "app/contract"))
from mimamsa_contract.restricted import load_register
register = load_register(REPO / "config" / "restricted_material.json")
def t(p):
    a4 = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    a4 = [x for x in a4 if not register.deep_match(x)]
    return a4, "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in a4).encode()
(o, ob), (n, nb) = t(OLD), t(NEW)
rel = REL.read_bytes()
fields = collections.Counter()
for x, y in zip(o, n):
    for k in set(x) | set(y):
        if x.get(k) != y.get(k):
            fields[k] += 1
print(json.dumps({"records_old": len(o), "records_new": len(n), "old_transform_equals_mkr2c_release_file": ob == rel,
                  "old_sha256": hashlib.sha256(ob).hexdigest(), "new_sha256": hashlib.sha256(nb).hexdigest(),
                  "release_file_sha256": hashlib.sha256(rel).hexdigest(), "changed_top_level_fields": dict(fields),
                  "records_changed": sum(1 for x, y in zip(o, n) if x != y)}, indent=1))
