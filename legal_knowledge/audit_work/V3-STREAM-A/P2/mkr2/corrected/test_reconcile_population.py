"""reconcile_population.py on a synthetic build tree: held documents (held-copies register, owner decision 2026-12-10)
are counted with their reason, a held document that is also bundled fails, an unexplained gap still fails, and a build
without a register reports exactly as before (no held keys).

    <PY> -B -m pytest -p no:cacheprovider legal_knowledge/audit_work/V3-STREAM-A/P2/mkr2/corrected/test_reconcile_population.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("reconcile_population.py")
REASON = "HELD_SOURCE_DAMAGED_REPAIRED_XREF"


def _tree(tmp: Path, *, selected, bundled, dropped=(), held=None, served=None) -> tuple[Path, Path]:
    b = tmp / "B-test"
    for d in ("S2", "S8/bundle/data", "S5/site/generations/g1/c16", "S9"):
        (b / d).mkdir(parents=True, exist_ok=True)
    canon = {"dropped": [{"doc_id": d, "reason": "PDF_UNOPENABLE"} for d in dropped], "completeness_flagged": []}
    if held is not None:
        canon["held"] = [{"doc_id": d, "sha256": s, "bytes": 1, "reason": REASON, "disposition": "HELD_PENDING_RECOVERY",
                          "complete_copy_sha256": None} for d, s in held]
        canon["held_register"] = {"tool": "mimamsa_kbuild.held_copies", "sha256": "f" * 64, "entries": len(held),
                                  "matched": len(held), "not_matched": []}
    (b / "S2/CONVERTED.json").write_text(json.dumps({"report": {"canonical": canon}}), encoding="utf-8")
    (b / "S8/bundle/data/documents.jsonl").write_text("".join(json.dumps({"doc_id": d}) + "\n" for d in bundled), encoding="utf-8")
    (b / "S5/site/generations/g1/c16/verdicts.json").write_text(json.dumps({"rows": []}), encoding="utf-8")
    n = len(bundled) if served is None else served
    (b / "S9/VERIFY.json").write_text(json.dumps({"checks": {"site_importer": {"served_documents": n}}}), encoding="utf-8")
    (b / "S5/REF_IMPORT.json").write_text(json.dumps({"c16_import": {"served_copies": []}}), encoding="utf-8")
    ids = tmp / "ids.txt"
    ids.write_text("\n".join(selected) + "\n", encoding="utf-8")
    return b, ids


def _run(b: Path, ids: Path, tmp: Path) -> tuple[int, dict]:
    out = tmp / "rec.json"
    p = subprocess.run([sys.executable, "-I", "-B", str(TOOL), str(b), str(ids), str(out)], capture_output=True, text=True)
    return p.returncode, json.loads(out.read_text(encoding="utf-8"))


def test_held_documents_are_counted_with_their_reason(tmp_path):
    b, ids = _tree(tmp_path, selected=["a", "b", "c", "d"], bundled=["a", "b"], dropped=["c"], held=[("d", "d" * 64)])
    rc, rec = _run(b, ids, tmp_path)
    assert rc == 0
    assert rec["states"] == {"DROPPED_AT_S2:PDF_UNOPENABLE": 1, "HELD_AT_S2:" + REASON: 1, "SERVED": 2}
    assert rec["held_at_s2"] == 1 and rec["held_register"]["matched"] == 1
    (h,) = [x for x in rec["not_served"] if x["doc_id"] == "d"]
    assert h["state"] == "HELD_AT_S2:" + REASON and h["sha256"] == "d" * 64
    assert rec["balance"] == "4 selected = 2 served + 2 not served"


def test_held_but_bundled_fails(tmp_path):
    b, ids = _tree(tmp_path, selected=["a", "d"], bundled=["a", "d"], held=[("d", "d" * 64)], served=1)
    rc, rec = _run(b, ids, tmp_path)
    assert rc == 1 and rec["states"].get("HELD_BUT_BUNDLED") == 1 and rec["held_at_s2"] == 0


def test_held_bytes_shipped_by_another_path_fail(tmp_path):
    b, ids = _tree(tmp_path, selected=["a", "d"], bundled=["a"], held=[("d", "d" * 64)])
    (b / "S8/bundle/originals").mkdir(parents=True)
    (b / "S8/bundle/originals" / ("d" * 64 + ".pdf")).write_bytes(b"%PDF-")
    rc, rec = _run(b, ids, tmp_path)
    assert rc == 1 and rec["states"].get("HELD_BUT_BUNDLED") == 1


def test_unexplained_gap_still_fails_and_no_register_adds_no_keys(tmp_path):
    b, ids = _tree(tmp_path, selected=["a", "d"], bundled=["a"])
    rc, rec = _run(b, ids, tmp_path)
    assert rc == 1 and rec["states"] == {"NOT_BUNDLED_UNEXPLAINED": 1, "SERVED": 1}
    assert "held_at_s2" not in rec and "held_register" not in rec
