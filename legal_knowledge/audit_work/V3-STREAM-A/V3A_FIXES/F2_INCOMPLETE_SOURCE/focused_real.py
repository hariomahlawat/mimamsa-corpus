"""Focused, read-only check: classify the nine linked truncated originals and their two complete copies (sha256 from
the committed copy-link records) from a local S1 cache with the base and the fixed classifier. Prints classes only."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


old, new = load(sys.argv[1], "pc_old"), load(sys.argv[2], "pc_new")
cache, links = Path(sys.argv[3]), Path(sys.argv[4])
shas = {}
for line in links.read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    shas[r["truncated_copy"]["sha256"]] = "truncated"
    shas[r["complete_copy"]["sha256"]] = "complete"
for sha, role in sorted(shas.items(), key=lambda x: (x[1], x[0])):
    f = cache / sha
    if not f.exists():
        print(role, sha[:12], "NOT_IN_CACHE")
        continue
    data = f.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha
    a, b = old.classify(data), new.classify(data)
    print(role, sha[:12], len(data), "base:", a["class"], a["follows"], "| fix:", b["class"], b["follows"])
