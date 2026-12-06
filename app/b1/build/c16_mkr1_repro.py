"""C16 MKR-1 reproducibility comparison of two independent builds (owner §7: full-state checksums and signature bytes).

    <build venv>/python -I app/b1/build/c16_mkr1_repro.py --a <build1 dir> --b <build2 dir> --out <REPRODUCIBILITY.json>

Read-only. Compares, between the two build directories (each `<out-root>/build/<build_id>`):
  - every file of the signed S8 bundle, by relative path, size and SHA-256 (full state, not a sample);
  - the exact bytes of SHA256SUMS and SHA256SUMS.sig (signature bytes), RELEASE.json and KNOWLEDGE_RELEASE.json;
  - every stage's STAGE.json manifest (S0-S9) and the S9 VERIFY.json.
BUILD_RECORD.json is excluded by design (timings and budget; the engine documents it as not deterministic).
The JSON keeps the full-state digests of both builds so the evidence survives deletion of the temporary build trees.
Exit 0 when byte-identical, 2 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_state(root: Path) -> dict[str, tuple[int, str]]:
    return {p.relative_to(root).as_posix(): (p.stat().st_size, _sha(p)) for p in sorted(root.rglob("*")) if p.is_file()}


def state_digest(state: dict[str, tuple[int, str]]) -> str:
    body = "".join(f"{sha}  {size}  {path}\n" for path, (size, sha) in sorted(state.items()))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def compare(a: Path, b: Path) -> dict:
    sa, sb = tree_state(a / "S8" / "bundle"), tree_state(b / "S8" / "bundle")
    only_a, only_b = sorted(set(sa) - set(sb)), sorted(set(sb) - set(sa))
    differ = sorted(k for k in set(sa) & set(sb) if sa[k] != sb[k])
    exact = {}
    for rel in ("S8/bundle/SHA256SUMS", "S8/bundle/SHA256SUMS.sig", "S8/bundle/RELEASE.json",
                "S8/bundle/KNOWLEDGE_RELEASE.json", "S9/VERIFY.json", *[f"S{i}/STAGE.json" for i in range(10)]):
        pa, pb = a / rel, b / rel
        ha = _sha(pa) if pa.is_file() else None
        hb = _sha(pb) if pb.is_file() else None
        exact[rel] = {"a": ha, "b": hb, "identical": ha is not None and ha == hb}
    sig = (a / "S8" / "bundle" / "SHA256SUMS.sig").read_bytes()
    sig_b = (b / "S8" / "bundle" / "SHA256SUMS.sig").read_bytes()
    ok = not only_a and not only_b and not differ and all(v["identical"] for v in exact.values()) and sig == sig_b
    return {
        "record_kind": "c16_mkr1_reproducibility", "level": "FULL-CORPUS (development builds)",
        "build_a": str(a), "build_b": str(b),
        "bundle_files": {"a": len(sa), "b": len(sb)}, "bundle_bytes": {"a": sum(v[0] for v in sa.values()), "b": sum(v[0] for v in sb.values())},
        "full_state_sha256": {"a": state_digest(sa), "b": state_digest(sb)},
        "only_in_a": only_a[:50], "only_in_b": only_b[:50], "differing_files": differ[:50],
        "counts": {"only_in_a": len(only_a), "only_in_b": len(only_b), "differing": len(differ)},
        "exact_files": exact,
        "signature_bytes_hex": {"a": sig.hex(), "b": sig_b.hex(), "identical": sig == sig_b},
        "excluded": {"BUILD_RECORD.json": "timings and budget; not deterministic by design (engine.py)"},
        "byte_identical": ok,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=Path, required=True)
    ap.add_argument("--b", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = compare(a.a, a.b)
    a.out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("byte_identical", "counts", "bundle_files", "full_state_sha256")}, indent=1))
    return 0 if res["byte_identical"] else 2


if __name__ == "__main__":
    sys.exit(main())
