#!/usr/bin/env python3
"""MIML release gate (V3A-05): the strict manual-disclosure check every release/bundle path must pass.

Runs BOTH private detectors over a tree (a release bundle, an export, a log folder), after verifying each against
its private manifest and the committed pin (``miml_index_pin.verify``):

* the 9-word disclosure index: a run of ``fail_at`` (40) words or more FAILS; shorter runs are reported under
  ``diagnostic`` only;
* the 12-word residue fingerprints: ANY residue fingerprint FAILS (the owner decision of 2026-12-08: the 40-word
  gate is not a substitute for the 12-word residue);
* the structural and manual file-hash checks of the leak guard.

Archive members and SQLite text values are scanned (``miml_surfaces``); other binary units are counted under
``unscanned`` by extension. No allow-region, no diagnostic mode: the gate is PASS or it raises.

    python -I miml_release_gate.py --tree DIR [--root STORE] [--pin FILE] [--out REPORT.json]

Exit 0 PASS, 1 FAIL (findings), 2 UNVERIFIED (store, index, manifest, pin or coverage missing or wrong).
The report holds paths, counts, run lengths and hashes only; never words.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miml_disclosure_check as D  # noqa: E402
import miml_index_pin as P  # noqa: E402
import miml_leak_guard as G  # noqa: E402
import miml_store  # noqa: E402
import miml_surfaces  # noqa: E402

GATE_VERSION = "miml-release-gate-1"


class GateRefused(Exception):
    def __init__(self, code: str, message: str, report: dict):
        super().__init__(f"{code}: {message}")
        self.code, self.message, self.report = code, message, report


def run_gate(tree: Path, *, store_root=None, pin=None, fail_at: int = D.FAIL_AT, restricted_register=None) -> dict:
    """Return the PASS report, or raise GateRefused (code MIML_GATE_UNVERIFIED / MIML_GATE_FAILED)."""
    store_root = store_root or os.environ.get(miml_store.STORE_ENV)
    if fail_at > D.FAIL_AT:
        raise ValueError(f"the release gate threshold cannot exceed {D.FAIL_AT} words")
    report = {"gate_version": GATE_VERSION, "tree": Path(tree).name, "fail_at_words": fail_at}
    verified = {}
    for art in ("disclosure_index", "fingerprints"):
        try:
            verified[art] = P.verify(store_root, art, pin=pin, restricted_register=restricted_register)
            report[art] = verified[art]["record"]
        except P.IndexUnverified as exc:
            report[art] = P.unverified_record(art, exc)
    bad = [a for a in verified.keys() ^ {"disclosure_index", "fingerprints"}]
    if bad:
        report["gate"] = "UNVERIFIED"
        first = report[sorted(bad)[0]]
        raise GateRefused("MIML_GATE_UNVERIFIED", f"{sorted(bad)[0]}: {first['code']}: {first['message']}", report)
    grams, key9 = D.grams_of(verified["disclosure_index"]["parsed"]), verified["disclosure_index"]["key"]
    fps, key12 = set(verified["fingerprints"]["parsed"]["fingerprints"]), verified["fingerprints"]["key"]
    n12 = int(verified["fingerprints"]["parsed"]["n"])
    manual_hashes = G.known_manual_hashes()
    unscanned: dict = {}
    findings, runs, units = [], [], 0
    root = Path(tree)
    files = sorted(p for p in root.rglob("*") if p.is_file())
    for p in files:
        rel = p.relative_to(root).as_posix()
        try:
            for name, data in miml_surfaces.expand_path(p, rel, unscanned):
                units += 1
                findings += [f.__dict__ for f in G.scan_unit(name, data, fps=fps, key=key12, n=n12,
                                                             manual_hashes=manual_hashes, unscanned=unscanned)]
                if not miml_surfaces.is_binary(data):
                    r = D.scan_text(name, data.decode("utf-8", errors="replace"), grams, key9)
                    if r:
                        runs.append(r)
        except OSError:
            findings.append({"path": rel, "line": 1, "check": "NOT_SCANNED_UNREADABLE", "detail": "file could not be read"})
    failing9 = [r for r in runs if r["longest_run"] >= fail_at]
    for r in failing9:
        findings.append({"path": r["path"], "line": 0, "check": "MANUAL_PASSAGE_9GRAM",
                         "detail": f"run of {r['longest_run']} words (hashes {','.join(r['run_hashes'][:3])})"})
    report.update({"files": len(files), "units_scanned": units, "unscanned": unscanned,
                   "findings": sorted(findings, key=lambda f: (f["path"], f["line"], f["check"])),
                   "diagnostic": {"units_with_9gram_runs": len(runs),
                                  "by_class": {c: sum(1 for r in runs if r["class"] == c) for c in ("SHORT", "SENTENCE", "PASSAGE")}}})
    if findings:
        report["gate"] = "FAIL"
        raise GateRefused("MIML_GATE_FAILED", f"{len(findings)} manual-disclosure finding(s) in the release tree", report)
    report["gate"] = "PASS"
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="MIML release gate (paths, counts and hashes only)")
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--root", help=f"private store root (or env {miml_store.STORE_ENV})")
    ap.add_argument("--pin", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    try:
        rep, rc = run_gate(a.tree, store_root=a.root, pin=a.pin), 0
    except GateRefused as exc:
        rep, rc = exc.report, (2 if exc.code == "MIML_GATE_UNVERIFIED" else 1)
    if a.out:
        a.out.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rep.get(k) for k in ("gate", "files", "units_scanned", "unscanned")} |
                     {"findings": len(rep.get("findings", []))}))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
