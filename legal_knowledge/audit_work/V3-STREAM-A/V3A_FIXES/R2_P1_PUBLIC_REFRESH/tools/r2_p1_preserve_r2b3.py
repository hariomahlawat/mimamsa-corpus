"""Preserve the R2-B3 private indexes and their manifests before the P1 rebuild: byte copy (no parse, no content read)
to *.2026-12-10-r2b3.json, refuse if a target exists, verify sha256; print names, sizes and hashes only."""
import hashlib, os, shutil, sys, json
root = sys.argv[1]
out = []
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
for base in ("disclosure_index", "fingerprints", "disclosure_index.manifest", "fingerprints.manifest"):
    s, d = os.path.join(root, base + ".json"), os.path.join(root, base + ".2026-12-10-r2b3.json")
    if os.path.exists(d):
        raise SystemExit(f"refusing: {os.path.basename(d)} exists")
    hs = h(s); shutil.copy2(s, d)
    assert h(d) == hs
    out.append({"from": base + ".json", "preserved_as": os.path.basename(d), "bytes": os.path.getsize(d), "sha256": hs})
print(json.dumps(out, indent=1))
